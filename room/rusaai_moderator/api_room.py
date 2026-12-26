"""Fitur Room API: seluruh AI berdiskusi via API resmi (keputusan user
27 Des 2026 00:57 WIB, menggantikan larangan API 00:23 WIB untuk fitur ini).

Rancangan hasil rapat Meja Audit Keputusan:
1. Jawaban independen: pengusul dan pengkritik menjawab tanpa melihat
   jawaban satu sama lain (anti-anchoring).
2. Kritik bukti tandingan: tiap peserta menerima jawaban lawan dan wajib
   mengkritik dengan bukti, bukan sekadar setuju.
3. Sintesis moderator: peserta sintesis menyoroti pertentangan dan kritik
   belum terjawab, menghasilkan dokumen keputusan.
4. QC rubrik enam dimensi dicatat; status hanya berubah dari bukti.

Kunci API hanya dari environment user (BYOA), tidak pernah dari chat,
tidak disimpan ke berkas/log. Data bertanda PRIVAT diblokir ke API eksternal.
Peserta kelas C non-komersial diblokir untuk mode bisnis.
"""
from __future__ import annotations

import json
from pathlib import Path

from .adapters import AdapterError, buat_adapter
from .moderator import redaksi
from .registry import by_id, boleh_untuk_bisnis
from .room import Room

PERAN_SISTEM = {
    "pengusul": (
        "Anda peserta Room RusaAi peran PENGUSUL. Susun rancangan yang bisa "
        "dieksekusi. Pisahkan Hasil/Bukti/Asumsi/Risiko. Jangan mengarang "
        "angka atau klaim hasil. Bahasa Indonesia."),
    "pengkritik": (
        "Anda peserta Room RusaAi peran PENGKRITIK KERAS. Serang asumsi "
        "terlemah, cari mode kegagalan, tuntut perbaikan spesifik dan uji "
        "yang membuktikannya. Pisahkan Hasil/Bukti/Asumsi/Risiko. Bahasa "
        "Indonesia."),
    "sintesis": (
        "Anda moderator sintesis Room RusaAi. Soroti titik pertentangan antar "
        "peserta, kritik yang belum terjawab, lalu putuskan rancangan final: "
        "keputusan, tugas, pemilik, tenggat. Pisahkan "
        "Hasil/Bukti/Asumsi/Risiko. Bahasa Indonesia."),
}

DIMENSI_QC = [
    "problem_completeness", "design_completeness", "technical_feasibility",
    "stakeholder_alignment", "evidence_traceability", "risk_validation",
]


class ApiRoomError(Exception):
    pass


class ApiRoom:
    """Room diskusi antar-AI lewat API resmi, persisten di folder Room."""

    def __init__(self, folder, pengusul="gemini", pengkritik="chatgpt",
                 sintesis="qwen_lokal", komersial=True, adapters=None):
        self.folder = Path(folder)
        self.room = Room(self.folder)
        self.komersial = komersial
        self.peserta = {"pengusul": pengusul, "pengkritik": pengkritik,
                        "sintesis": sintesis}
        self.adapters = adapters or {}
        for peran, pid in self.peserta.items():
            p = by_id(pid)
            if komersial and not boleh_untuk_bisnis(p):
                raise ApiRoomError(
                    f"{p.nama} kelas {p.kelas_gratis} non-komersial, "
                    "diblokir untuk mode bisnis")
            if pid not in self.adapters:
                self.adapters[pid] = buat_adapter(p)

    def status_peserta(self) -> list[dict]:
        hasil = []
        for peran, pid in self.peserta.items():
            p = by_id(pid)
            ok, alasan = self.adapters[pid].tersedia()
            hasil.append({"peran": peran, "id": pid, "nama": p.nama,
                          "jalur": p.jalur, "env_kunci": p.env_kunci,
                          "siap": ok, "keterangan": alasan})
        return hasil

    def _tanya(self, peran: str, pesan: str) -> str:
        if "PRIVAT:" in pesan and by_id(self.peserta[peran]).jalur != "lokal":
            raise ApiRoomError(
                "data PRIVAT hanya boleh ke model lokal, diblokir ke API")
        adapter = self.adapters[self.peserta[peran]]
        ok, alasan = adapter.tersedia()
        if not ok:
            raise ApiRoomError(f"{peran} ({self.peserta[peran]}): {alasan}")
        jawaban = adapter.tanya(PERAN_SISTEM[peran], redaksi(pesan))
        if not jawaban or not jawaban.strip():
            raise ApiRoomError(f"{peran} mengembalikan jawaban kosong")
        return jawaban.strip()

    def jalankan(self, topik: str) -> dict:
        """Satu diskusi penuh: independen -> kritik -> sintesis -> QC."""
        if "PRIVAT:" in topik:
            raise ApiRoomError(
                "topik mengandung PRIVAT; pisahkan data privat sebelum Room API")
        status = self.status_peserta()
        belum = [s for s in status if not s["siap"]]
        if belum:
            nama = ", ".join(f"{s['peran']}={s['id']} ({s['keterangan']})"
                             for s in belum)
            raise ApiRoomError(f"peserta belum siap: {nama}")

        # Ronde 1: independen, peserta tidak melihat jawaban lawan.
        usulan = self._tanya(
            "pengusul",
            f"Topik keputusan bisnis:\n{topik}\n\nSusun rancangan terbaik Anda.")
        self.room.tambah_pesan(
            f"{by_id(self.peserta['pengusul']).nama} (API)", "pengusul", usulan)
        kritik_awal = self._tanya(
            "pengkritik",
            f"Topik keputusan bisnis:\n{topik}\n\nTanpa melihat usulan siapa "
            "pun, serang asumsi terlemah pendekatan apa pun untuk topik ini.")
        self.room.tambah_pesan(
            f"{by_id(self.peserta['pengkritik']).nama} (API)", "pengkritik",
            kritik_awal)

        # Ronde 2: kritik bukti tandingan atas jawaban lawan.
        kritik_usulan = self._tanya(
            "pengkritik",
            f"Topik:\n{topik}\n\nUsulan pengusul:\n{usulan}\n\nKritik usulan "
            "ini dengan bukti tandingan; tiap kritik sertai perbaikan dan uji.")
        self.room.tambah_pesan(
            f"{by_id(self.peserta['pengkritik']).nama} (API)", "pengkritik",
            kritik_usulan)
        jawaban_kritik = self._tanya(
            "pengusul",
            f"Topik:\n{topik}\n\nUsulan Anda:\n{usulan}\n\nKritik pengkritik:\n"
            f"{kritik_usulan}\n\nJawab tiap kritik: terima dan perbaiki, atau "
            "tolak dengan alasan dan bukti.")
        self.room.tambah_pesan(
            f"{by_id(self.peserta['pengusul']).nama} (API)", "pengusul",
            jawaban_kritik)

        # Ronde 3: sintesis moderator.
        sintesis = self._tanya(
            "sintesis",
            f"Topik:\n{topik}\n\nUsulan:\n{usulan}\n\nKritik awal:\n"
            f"{kritik_awal}\n\nKritik atas usulan:\n{kritik_usulan}\n\n"
            f"Jawaban pengusul:\n{jawaban_kritik}\n\nSusun sintesis final.")
        self.room.tambah_pesan(
            f"{by_id(self.peserta['sintesis']).nama} (API)", "sintesis",
            sintesis)

        kesimpulan = self.room.simpulkan()
        laporan = {
            "topik": topik,
            "peserta": status,
            "total_pesan": self.room.status()["total_pesan"],
            "kesimpulan": str(kesimpulan),
            "qc_rubrik_enam_dimensi": {d: None for d in DIMENSI_QC},
            "catatan_qc": ("Rubrik diisi penilai yang tidak memproduksi "
                           "rancangan; lulus total >=24/30 tanpa dimensi 0."),
        }
        (self.folder / "LAPORAN-ROOM-API.json").write_text(
            json.dumps(laporan, ensure_ascii=False, indent=2),
            encoding="utf-8")
        return laporan
