"""Fitur Room RusaAi: setiap AI berdiskusi via CLI, tanpa API.

Room adalah ruang percakapan persisten. RusaAi moderatornya:
- Peserta OTOMATIS masuk lewat CLI: Antigravity (`agy -p`, login akun user)
  dan model lokal Qwen (Ollama). Mereka membaca transkrip Room lalu bicara.
- Peserta MANUAL (ChatGPT, Claude, Gemini, DeepSeek, Qwen web, Perplexity)
  masuk lewat impor: RusaAi membuat paket prompt berisi transkrip Room,
  user menempel ke web gratisnya, jawaban diimpor sebagai pesan Room.
- User sendiri bisa bicara di Room sebagai pemilik bisnis.
- Setiap pesan tercatat berurutan di room.json + transkrip.md yang bisa
  dibaca manusia. Tidak ada API, tidak ada scraping, tidak ada multi-akun.

Peran tiap peserta mengikuti registry: pengusul, peneliti, pengkritik,
sintesis. Produsen tidak meloloskan hasil sendiri: sintesis/QC terpisah.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from .adapters import AdapterError, buat_adapter
from .moderator import PERAN_SISTEM, RuangDiskusi, redaksi
from .registry import by_id

PESERTA_DEFAULT = ["deepseek", "gemini", "chatgpt", "claude",
                   "antigravity", "qwen_lokal"]
OTOMATIS = {"antigravity", "qwen_lokal"}  # jalur CLI/lokal, tanpa API


class Room:
    def __init__(self, folder: str | Path, adapters: dict | None = None):
        self.folder = Path(folder)
        self.state_file = self.folder / "room.json"
        self.adapters = adapters or {}

    # -- state ------------------------------------------------------------
    def _simpan(self, state: dict):
        self.folder.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False))
        self._tulis_transkrip(state)

    def _muat(self) -> dict:
        return json.loads(self.state_file.read_text())

    def _tulis_transkrip(self, state: dict):
        baris = [f"# Room: {state['nama']}", "", f"**Topik:** {state['topik']}",
                 "", "**Peserta:** " + ", ".join(
                     f"{by_id(p).nama} ({by_id(p).peran_diskusi})"
                     for p in state["peserta"]), ""]
        for m in state["pesan"]:
            baris += [f"## [{m['no']}] {m['pengirim']} — {m['peran']}",
                      "", m["isi"], ""]
        (self.folder / "transkrip.md").write_text("\n".join(baris))

    # -- buat & gabung ------------------------------------------------------
    def buat(self, nama: str, topik: str,
             peserta: list[str] | None = None) -> dict:
        peserta = peserta or PESERTA_DEFAULT
        for pid in peserta:
            by_id(pid)  # validasi peserta dikenal
        state = {"nama": nama, "topik": topik, "peserta": peserta,
                 "pesan": [], "dibuat": datetime.now(timezone.utc).isoformat()}
        self._simpan(state)
        self.tambah_pesan("RusaAi", "moderator",
                          f"Room '{nama}' dibuka. Topik: {topik}\n"
                          "Aturan: bicara bergiliran sesuai peran, pisahkan "
                          "Hasil/Bukti/Asumsi/Risiko, jangan mengarang angka, "
                          "kritik ditujukan ke asumsi bukan ke peserta.")
        return self.status()

    def gabung(self, provider_id: str) -> dict:
        by_id(provider_id)
        state = self._muat()
        if provider_id not in state["peserta"]:
            state["peserta"].append(provider_id)
            self._simpan(state)
            self.tambah_pesan("RusaAi", "moderator",
                              f"{by_id(provider_id).nama} bergabung ke Room "
                              f"sebagai {by_id(provider_id).peran_diskusi}.")
        return self.status()

    # -- pesan --------------------------------------------------------------
    def tambah_pesan(self, pengirim: str, peran: str, isi: str) -> dict:
        state = self._muat()
        pesan = {"no": len(state["pesan"]) + 1, "pengirim": pengirim,
                 "peran": peran, "isi": isi.strip(),
                 "waktu": datetime.now(timezone.utc).isoformat()}
        state["pesan"].append(pesan)
        self._simpan(state)
        return pesan

    def _konteks(self, state: dict, maks_pesan: int = 12) -> str:
        potong = state["pesan"][-maks_pesan:]
        transkrip = "\n\n".join(
            f"[{m['no']}] {m['pengirim']} ({m['peran']}):\n{m['isi']}"
            for m in potong)
        return (f"Topik Room: {state['topik']}\n\nTranskrip diskusi sejauh ini:\n"
                f"{transkrip}\n\nSekarang giliran Anda bicara. Tanggapi peserta "
                "sebelumnya sesuai peran Anda, jangan mengulang yang sudah "
                "disepakati, tandai klaim yang belum terbukti.")

    def bicara_otomatis(self, provider_id: str) -> dict:
        """Peserta CLI/lokal membaca Room lalu bicara sendiri."""
        if provider_id not in OTOMATIS:
            raise AdapterError(
                f"{provider_id} bukan peserta otomatis CLI; gunakan paket "
                "manual (room-paket) lalu room-impor")
        state = self._muat()
        if provider_id not in state["peserta"]:
            raise AdapterError(f"{provider_id} belum bergabung ke Room")
        p = by_id(provider_id)
        adapter = self.adapters.get(provider_id) or buat_adapter(p)
        jawaban = adapter.tanya(PERAN_SISTEM[p.peran_diskusi],
                                redaksi(self._konteks(state)))
        return self.tambah_pesan(p.nama, p.peran_diskusi, jawaban)

    def paket_manual(self, provider_id: str) -> Path:
        """Paket prompt berisi transkrip Room untuk AI web gratis."""
        state = self._muat()
        p = by_id(provider_id)
        isi = (f"=== TEMPEL KE {p.nama} WEB (akun gratis Anda, tanpa API) ===\n"
               f"[Peran Anda di Room RusaAi]\n{PERAN_SISTEM[p.peran_diskusi]}\n\n"
               f"{redaksi(self._konteks(state))}\n\n"
               f"=== SALIN JAWABAN KE FILE, LALU: room-impor <folder> "
               f"{provider_id} <file> ===\n")
        f = self.folder / f"paket-room-{provider_id}-{len(state['pesan'])}.txt"
        f.write_text(isi)
        return f

    def impor(self, provider_id: str, file_jawaban: str | Path) -> dict:
        p = by_id(provider_id)
        isi = Path(file_jawaban).read_text().strip()
        if not isi:
            raise ValueError("File jawaban kosong")
        return self.tambah_pesan(p.nama, p.peran_diskusi, isi)

    def bicara_user(self, isi: str) -> dict:
        return self.tambah_pesan("User", "pemilik", isi)

    # -- giliran & kesimpulan -------------------------------------------------
    def giliran(self) -> list[dict]:
        """Satu putaran: semua peserta otomatis bicara bergiliran.

        Peserta manual dilewati dan dilaporkan, bukan dipalsukan.
        """
        state = self._muat()
        hasil = []
        for pid in state["peserta"]:
            if pid in OTOMATIS:
                try:
                    m = self.bicara_otomatis(pid)
                    hasil.append({"provider": pid, "status": "OK",
                                  "no": m["no"]})
                except AdapterError as e:
                    hasil.append({"provider": pid, "status": "BLOCKED",
                                  "alasan": str(e)})
            else:
                hasil.append({"provider": pid, "status": "MANUAL",
                              "alasan": "menunggu paket tempel + impor"})
        return hasil

    def simpulkan(self) -> Path:
        state = self._muat()
        # QC hanya menilai pesan SINTESIS terakhir, bukan gabungan semua
        # pesan (perbaikan hasil rapat 27 Des: gabungan mudah PASS palsu).
        sintesis = [m for m in state["pesan"] if m["peran"] == "sintesis"]
        if sintesis:
            qc = RuangDiskusi.qc_output(sintesis[-1]["isi"])
            status = "PASS" if qc["lengkap"] else "NOT VERIFIED"
        else:
            qc = {"lengkap": False, "alasan": "belum ada pesan sintesis"}
            status = "NOT VERIFIED"
        f = self.folder / "KESIMPULAN-ROOM.txt"
        f.write_text(
            f"Room: {state['nama']}\nTopik: {state['topik']}\n"
            f"Peserta: {', '.join(state['peserta'])}\n"
            f"Total pesan: {len(state['pesan'])}\n"
            f"STATUS QC: {status}\nQC: {json.dumps(qc, ensure_ascii=False)}\n\n"
            "Kesimpulan final disusun moderator dari transkrip.md; kritik "
            "yang belum terjawab wajib tetap dicatat di output final.\n")
        return f

    def status(self) -> dict:
        state = self._muat()
        return {"nama": state["nama"], "topik": state["topik"],
                "peserta": [{"id": pid, "nama": by_id(pid).nama,
                             "peran": by_id(pid).peran_diskusi,
                             "jalur": "otomatis-cli" if pid in OTOMATIS
                             else "manual-web"}
                            for pid in state["peserta"]],
                "total_pesan": len(state["pesan"]),
                "pesan_terakhir": state["pesan"][-1]["pengirim"]
                if state["pesan"] else None}
