"""Mode TANPA API (keputusan user 27 Des 2026: tidak mau menggunakan API).

RusaAi tetap moderator ruang diskusi, tetapi penghubung ke AI web gratis
adalah user sendiri:
  1. RusaAi membuat paket prompt per AI (ronde 1: usulan/riset)
  2. User menempel paket ke akun gratisnya (ChatGPT/Gemini/Claude/DeepSeek
     web), menyalin jawabannya ke file jawaban
  3. RusaAi mengimpor jawaban, membuat paket ronde 2 (kritik), dst.
  4. Sintesis akhir disusun RusaAi dari seluruh transkrip + QC deterministik

Tanpa kunci API, tanpa scraping, tanpa bot, tanpa multi-akun.
Model lokal (Ollama/Qwen) tetap boleh ikut karena bukan API berbayar dan
jalan di perangkat user.
"""
import json
from pathlib import Path

from .moderator import PERAN_SISTEM, RuangDiskusi, redaksi
from .registry import by_id

# Peserta web gratis tanpa API: (provider_id, peran ronde)
PESERTA_WEB = [
    ("deepseek", "pengusul"),
    ("qwen", "pengusul"),
    ("gemini", "peneliti"),
    ("perplexity", "peneliti"),
    ("chatgpt", "pengkritik"),
    ("claude", "pengkritik"),
    ("antigravity", "pengkritik"),  # otomatis via CLI bila login tersedia
]

RONDE = ["1-usulan", "2-kritik", "3-revisi", "4-sintesis"]


class SesiManual:
    def __init__(self, folder: str | Path):
        self.folder = Path(folder)
        self.state_file = self.folder / "sesi.json"

    # -- state ------------------------------------------------------------
    def _simpan(self, state: dict):
        self.folder.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False))

    def _muat(self) -> dict:
        return json.loads(self.state_file.read_text())

    # -- alur -------------------------------------------------------------
    def mulai(self, tugas: str, komersial: bool = True) -> list[Path]:
        state = {"tugas": tugas, "komersial": komersial,
                 "ronde": "1-usulan", "jawaban": {}}
        self._simpan(state)
        return self._buat_paket(state)

    def _peserta_ronde(self, ronde: str):
        if ronde == "1-usulan":
            return [(pid, peran) for pid, peran in PESERTA_WEB
                    if peran in ("pengusul", "peneliti")]
        if ronde == "2-kritik":
            return [(pid, peran) for pid, peran in PESERTA_WEB
                    if peran == "pengkritik"]
        if ronde == "3-revisi":
            return [("deepseek", "pengusul")]
        return [("chatgpt", "sintesis")]  # moderator web bila lokal tidak ada

    def _bahan(self, state: dict, ronde: str) -> str:
        tugas = redaksi(state["tugas"])
        jawab = state["jawaban"]
        if ronde == "1-usulan":
            return f"Tugas:\n{tugas}"
        usulan = "\n\n".join(f"--- {k} ---\n{v}" for k, v in jawab.items()
                             if k.startswith("1-usulan:"))
        if ronde == "2-kritik":
            return (f"Tugas:\n{tugas}\n\nUsulan peserta:\n{usulan}\n\n"
                    "Kritik kegagalan, asumsi lemah, dan klaim tanpa buktinya.")
        kritik = "\n\n".join(f"--- {k} ---\n{v}" for k, v in jawab.items()
                             if k.startswith("2-kritik:"))
        if ronde == "3-revisi":
            return (f"Tugas:\n{tugas}\n\nUsulan:\n{usulan}\n\nKritik:\n{kritik}\n\n"
                    "Perbaiki usulan. Jawab tiap kritik: diterima/ditolak + alasan.")
        revisi = "\n\n".join(f"--- {k} ---\n{v}" for k, v in jawab.items()
                             if k.startswith("3-revisi:"))
        return (f"Tugas:\n{tugas}\n\nUsulan:\n{usulan}\n\nKritik:\n{kritik}\n\n"
                f"Revisi:\n{revisi}\n\nSusun output final moderator.")

    def _buat_paket(self, state: dict) -> list[Path]:
        ronde = state["ronde"]
        berkas = []
        for pid, peran in self._peserta_ronde(ronde):
            p = by_id(pid)
            isi = (f"=== TEMPEL KE {p.nama} WEB (akun gratis Anda, tanpa API) ===\n"
                   f"[Peran Anda dalam ruang diskusi RusaAi]\n{PERAN_SISTEM[peran]}\n\n"
                   f"{self._bahan(state, ronde)}\n\n"
                   f"=== SALIN JAWABAN {p.nama} KE FILE: jawaban-{ronde}-{pid}.txt ===\n")
            f = self.folder / f"paket-{ronde}-{pid}.txt"
            f.write_text(isi)
            berkas.append(f)
        return berkas

    def impor(self, provider_id: str, file_jawaban: str | Path) -> str:
        state = self._muat()
        isi = Path(file_jawaban).read_text().strip()
        if not isi:
            raise ValueError("File jawaban kosong")
        kunci = f"{state['ronde']}:{provider_id}"
        state["jawaban"][kunci] = isi
        self._simpan(state)
        return kunci

    def jalankan_otomatis(self, adapter=None) -> str:
        """Antigravity CLI menjawab ronde ini sendiri (tanpa API, tanpa tempel).

        Hanya berhasil di runtime tempat agy sudah login (Colab v11).
        Di mesin lain melempar AdapterError dengan alasan jujur.
        """
        from .adapters import buat_adapter
        state = self._muat()
        ronde = state["ronde"]
        peran = dict(self._peserta_ronde(ronde)).get("antigravity")
        if peran is None:
            # Di luar ronde kritik, Antigravity tetap boleh ikut sebagai
            # pengkritik/sintesis tambahan atas permintaan user.
            peran = "pengkritik" if ronde != "4-sintesis" else "sintesis"
        a = adapter or buat_adapter(by_id("antigravity"))
        jawaban = a.tanya(PERAN_SISTEM[peran], self._bahan(state, ronde))
        state["jawaban"][f"{ronde}:antigravity"] = jawaban
        self._simpan(state)
        return jawaban

    def lanjut(self) -> tuple[str, list[Path]]:
        """Naik ronde bila minimal 1 jawaban ronde ini sudah diimpor."""
        state = self._muat()
        ronde = state["ronde"]
        ada = [k for k in state["jawaban"] if k.startswith(ronde + ":")]
        if not ada:
            raise ValueError(f"Belum ada jawaban ronde {ronde} yang diimpor")
        idx = RONDE.index(ronde)
        if idx == len(RONDE) - 1:
            return "selesai", [self._tulis_final(state)]
        state["ronde"] = RONDE[idx + 1]
        self._simpan(state)
        return state["ronde"], self._buat_paket(state)

    def _tulis_final(self, state: dict) -> Path:
        final = "\n\n".join(v for k, v in state["jawaban"].items()
                            if k.startswith("4-sintesis:"))
        qc = RuangDiskusi.qc_output(final)
        status = "PASS" if qc["lengkap"] else "NOT VERIFIED"
        f = self.folder / "OUTPUT-FINAL.txt"
        f.write_text(f"STATUS QC: {status}\nQC: {json.dumps(qc, ensure_ascii=False)}\n\n"
                     f"{final}\n")
        return f

    def status(self) -> dict:
        state = self._muat()
        return {"tugas": state["tugas"], "ronde_sekarang": state["ronde"],
                "jawaban_terimpor": sorted(state["jawaban"].keys())}
