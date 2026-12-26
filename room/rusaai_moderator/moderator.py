"""Ruang diskusi di belakang layar, dimoderatori RusaAi.

Alur 4 ronde (produsen tidak meloloskan hasil sendiri):
  Ronde 1 USULAN   : pengusul + peneliti menjawab tugas secara mandiri
                     (tidak melihat jawaban satu sama lain -> anti ikut-ikutan)
  Ronde 2 KRITIK   : pengkritik menyerang usulan: asumsi, kegagalan, klaim
                     tanpa bukti. Bukan konfirmasi.
  Ronde 3 REVISI   : pengusul memperbaiki berdasarkan kritik
  Ronde 4 SINTESIS : moderator (model lokal bila ada, jika tidak pengkritik
                     terkuat yang tersedia) menyusun output final + daftar
                     klaim yang masih belum terbukti.

Gerbang deterministik (bukan pendapat AI):
  - Lisensi: mode komersial membuang provider kelas C (ElevenLabs/Suno/Piper)
  - Privasi: email/telepon/pola kunci API diredaksi sebelum keluar perangkat;
             data bertanda PRIVAT hanya boleh ke model lokal
  - Kuota: batas panggilan per provider per diskusi (hemat tier gratis)
  - QC: output wajib memuat bagian Hasil / Bukti / Asumsi / Risiko;
        klaim angka tanpa sumber ditandai BELUM TERBUKTI
"""
import re
from dataclasses import dataclass, field

from .adapters import AdapterError, BaseAdapter, ManualWebAdapter, buat_adapter
from .registry import Provider, boleh_untuk_bisnis, peserta_diskusi

POLA_RAHASIA = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL-DIREDAKSI]"),
    (re.compile(r"\b(?:\+62|08)\d{8,13}\b"), "[TELEPON-DIREDAKSI]"),
    (re.compile(r"\b(?:sk-|AIza|ghp_|xai-)[A-Za-z0-9_\-]{10,}"), "[KUNCI-DIREDAKSI]"),
]

PERAN_SISTEM = {
    "pengusul": ("Anda pengusul dalam ruang diskusi RusaAi. Beri usulan konkret "
                 "yang bisa dieksekusi. Pisahkan: Hasil / Bukti / Asumsi / Risiko. "
                 "Jangan mengarang angka; tandai yang belum terbukti."),
    "peneliti": ("Anda peneliti dalam ruang diskusi RusaAi. Sajikan fakta dan "
                 "bukti yang relevan beserta sumbernya. Pisahkan fakta terbukti "
                 "dari dugaan. Jangan mengarang sitasi."),
    "pengkritik": ("Anda pengkritik dalam ruang diskusi RusaAi. Tugas Anda mencari "
                   "kegagalan: asumsi lemah, klaim tanpa bukti, risiko lisensi/"
                   "biaya/privasi. Bukan memberi konfirmasi. Sebut perbaikan "
                   "yang dituntut untuk tiap kritik."),
    "sintesis": ("Anda moderator RusaAi. Susun output final dari usulan, kritik, "
                 "dan revisi. Wajib ada bagian: Hasil / Bukti / Asumsi / Risiko / "
                 "Belum Terbukti. Kritik yang tidak terjawab harus tetap dicatat, "
                 "tidak boleh dihapus diam-diam."),
}


def redaksi(teks: str) -> str:
    for pola, ganti in POLA_RAHASIA:
        teks = pola.sub(ganti, teks)
    return teks


@dataclass
class Giliran:
    ronde: str
    provider: str
    peran: str
    isi: str
    status: str = "OK"  # OK / MANUAL / GAGAL / DIBLOKIR


@dataclass
class HasilDiskusi:
    tugas: str
    komersial: bool
    transkrip: list[Giliran] = field(default_factory=list)
    output_final: str = ""
    paket_manual: list[str] = field(default_factory=list)
    qc: dict = field(default_factory=dict)
    status: str = "NOT VERIFIED"  # PASS / FAIL / BLOCKED / NOT VERIFIED


class RuangDiskusi:
    def __init__(self, komersial: bool = True, maks_panggilan: int = 3,
                 adapters: dict[str, BaseAdapter] | None = None):
        self.komersial = komersial
        self.maks_panggilan = maks_panggilan
        self.peserta: list[Provider] = peserta_diskusi(komersial)
        self.adapters = adapters or {p.id: buat_adapter(p) for p in self.peserta}

    # -- gerbang ---------------------------------------------------------
    def _boleh_kirim(self, p: Provider, teks: str) -> tuple[bool, str]:
        if self.komersial and not boleh_untuk_bisnis(p):
            return False, f"{p.nama} kelas {p.kelas_gratis} non-komersial: diblokir untuk bisnis"
        if "PRIVAT:" in teks and p.jalur != "lokal":
            return False, "data PRIVAT hanya boleh ke model lokal"
        a = self.adapters[p.id]
        if a.panggilan >= self.maks_panggilan:
            return False, f"kuota sesi {p.nama} habis ({self.maks_panggilan} panggilan)"
        return True, ""

    def _tanya(self, hasil: HasilDiskusi, ronde: str, p: Provider,
               pesan: str) -> str | None:
        boleh, alasan = self._boleh_kirim(p, pesan)
        if not boleh:
            hasil.transkrip.append(Giliran(ronde, p.id, p.peran_diskusi, alasan, "DIBLOKIR"))
            return None
        a = self.adapters[p.id]
        sistem = PERAN_SISTEM[p.peran_diskusi]
        pesan_aman = redaksi(pesan)
        if isinstance(a, ManualWebAdapter):
            hasil.paket_manual.append(a.paket_prompt(sistem, pesan_aman))
            hasil.transkrip.append(Giliran(ronde, p.id, p.peran_diskusi,
                                           "paket prompt manual dibuat", "MANUAL"))
            return None
        ok, alasan = a.tersedia()
        if not ok:
            hasil.transkrip.append(Giliran(ronde, p.id, p.peran_diskusi, alasan, "GAGAL"))
            return None
        try:
            jawaban = a.tanya(sistem, pesan_aman)
        except AdapterError as e:
            hasil.transkrip.append(Giliran(ronde, p.id, p.peran_diskusi, str(e), "GAGAL"))
            return None
        hasil.transkrip.append(Giliran(ronde, p.id, p.peran_diskusi, jawaban, "OK"))
        return jawaban

    # -- QC deterministik -------------------------------------------------
    @staticmethod
    def qc_output(teks: str) -> dict:
        bagian = {b: (b.lower() in teks.lower())
                  for b in ["Hasil", "Bukti", "Asumsi", "Risiko"]}
        angka_tanpa_sumber = len(re.findall(
            r"\b\d[\d.,]*\s*(?:%|juta|ribu|kredit|hari|bulan)\b", teks))
        return {"bagian_wajib": bagian,
                "lengkap": all(bagian.values()),
                "klaim_angka_perlu_sumber": angka_tanpa_sumber}

    # -- alur utama -------------------------------------------------------
    def diskusi(self, tugas: str) -> HasilDiskusi:
        hasil = HasilDiskusi(tugas=tugas, komersial=self.komersial)
        pengusul = [p for p in self.peserta if p.peran_diskusi in ("pengusul", "peneliti")]
        pengkritik = [p for p in self.peserta if p.peran_diskusi == "pengkritik"]
        moderator = next((p for p in self.peserta if p.peran_diskusi == "sintesis"), None)
        if "PRIVAT:" in tugas and moderator:
            # Data privat: hanya model lokal yang boleh mengusulkan juga.
            pengusul = [moderator]
            pengkritik = []
            for p in self.peserta:
                if p.jalur != "lokal":
                    hasil.transkrip.append(Giliran(
                        "0-gerbang", p.id, p.peran_diskusi,
                        "data PRIVAT hanya boleh ke model lokal", "DIBLOKIR"))

        # Ronde 1: usulan mandiri
        usulan: dict[str, str] = {}
        for p in pengusul:
            j = self._tanya(hasil, "1-usulan", p, f"Tugas:\n{tugas}")
            if j:
                usulan[p.id] = j
        if not usulan:
            # Fallback sah: paket prompt untuk ditempel user sendiri ke
            # web AI gratis miliknya (ChatGPT/Gemini/Claude versi web).
            for p in pengusul + pengkritik:
                if p.jalur.startswith("api"):
                    hasil.paket_manual.append(
                        f"=== TEMPEL KE {p.nama} WEB (akun gratis Anda) ===\n"
                        f"[Peran]\n{PERAN_SISTEM[p.peran_diskusi]}\n\n"
                        f"[Tugas]\n{redaksi(tugas)}\n"
                        "=== IMPOR JAWABANNYA KEMBALI KE RUSAAI ===\n")
            hasil.status = "BLOCKED"
            hasil.output_final = (
                "Belum ada AI peserta yang bisa dipanggil otomatis. "
                "Isi kunci API gratis Anda ke environment, jalankan Ollama lokal, "
                "atau pakai paket manual yang dibuat RusaAi.")
            return hasil

        gabungan = "\n\n".join(f"--- Usulan {k} ---\n{v}" for k, v in usulan.items())

        # Ronde 2: kritik silang
        kritik: dict[str, str] = {}
        for p in pengkritik:
            j = self._tanya(hasil, "2-kritik", p,
                            f"Tugas:\n{tugas}\n\nUsulan peserta:\n{gabungan}\n\n"
                            "Kritik kegagalan dan klaim tanpa buktinya.")
            if j:
                kritik[p.id] = j
        gabungan_kritik = "\n\n".join(f"--- Kritik {k} ---\n{v}" for k, v in kritik.items())

        # Ronde 3: revisi oleh pengusul pertama yang berhasil
        revisi = ""
        if kritik and pengusul:
            p0 = next(p for p in pengusul if p.id in usulan)
            revisi = self._tanya(
                hasil, "3-revisi", p0,
                f"Tugas:\n{tugas}\n\nUsulan awal:\n{gabungan}\n\n"
                f"Kritik:\n{gabungan_kritik}\n\nPerbaiki usulan Anda. "
                "Jawab tiap kritik: diterima/ditolak beserta alasan.") or ""

        # Ronde 4: sintesis moderator
        bahan = (f"Tugas:\n{tugas}\n\nUsulan:\n{gabungan}\n\nKritik:\n"
                 f"{gabungan_kritik or '(tidak ada pengkritik tersedia)'}\n\n"
                 f"Revisi:\n{revisi or '(tidak ada)'}")
        final = None
        if moderator:
            final = self._tanya(hasil, "4-sintesis", moderator, bahan)
        if not final and pengkritik:  # fallback: pengkritik menyintesis
            final = self._tanya(hasil, "4-sintesis", pengkritik[0], bahan)
        hasil.output_final = final or revisi or gabungan
        hasil.qc = self.qc_output(hasil.output_final)
        hasil.status = "PASS" if (final and hasil.qc["lengkap"]) else "NOT VERIFIED"
        return hasil
