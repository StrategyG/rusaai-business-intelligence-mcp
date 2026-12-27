"""Katalog AI yang dimoderatori RusaAi.

kelas_gratis:
  A = gratis penuh / lokal / open (tanpa kuota langganan)
  B = freemium Rp0 dengan kuota
  C = gratis tetapi NON-KOMERSIAL (hanya draf/QC, dilarang untuk output bisnis)

jalur:
  api_openai = API resmi format OpenAI-compatible (kunci dari environment user)
  api_claude = API resmi Anthropic
  lokal      = jalan di perangkat user / Colab (Ollama)
  manual_web = tidak ada API gratis resmi untuk otomasi; RusaAi membuat paket
               prompt, user menempel ke web AI gratis miliknya, jawaban diimpor
               kembali. TANPA scraping, TANPA bot menyamar, TANPA multi-akun.

Catatan jujur: kuota gratis web != kuota gratis API. Status tiap provider
NOT VERIFIED sampai kunci/akun user diuji live.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    id: str
    nama: str
    kategori: str
    kelas_gratis: str          # A / B / C
    jalur: str                 # api_openai / api_claude / lokal / manual_web
    peran_diskusi: str         # pengusul / pengkritik / peneliti / sintesis / produksi
    env_kunci: str = ""        # nama env var kunci API (nilai tidak pernah disimpan)
    base_url: str = ""
    model_default: str = ""
    komersial_ok: bool = True  # False = hasil gratisnya dilarang untuk bisnis
    catatan: str = ""


PROVIDERS = [
    # --- Chat / reasoning: peserta inti ruang diskusi ---
    Provider("gemini", "Gemini", "reasoning", "B", "api_openai", "peneliti",
             "GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/",
             "gemini-2.5-flash", True, "Juga bisa manual_web lewat gemini.google.com"),
    Provider("chatgpt", "ChatGPT", "reasoning", "B", "api_openai", "pengkritik",
             "OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4o-mini", True,
             "Peran tetap: kritik QC / pendapat kedua"),
    Provider("claude", "Claude", "reasoning", "B", "api_claude", "pengkritik",
             "ANTHROPIC_API_KEY", "https://api.anthropic.com/v1", "claude-sonnet-4-5", True),
    Provider("deepseek", "DeepSeek", "reasoning", "B", "api_openai", "pengusul",
             "DEEPSEEK_API_KEY", "https://api.deepseek.com/v1", "deepseek-chat", True),
    Provider("qwen", "Qwen", "reasoning", "B", "api_openai", "pengusul",
             "DASHSCOPE_API_KEY", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
             "qwen-plus", True),
    Provider("grok", "Grok", "reasoning", "B", "api_openai", "pengusul",
             "XAI_API_KEY", "https://api.x.ai/v1", "grok-3-mini", True),
    Provider("perplexity", "Perplexity", "riset", "B", "api_openai", "peneliti",
             "PERPLEXITY_API_KEY", "https://api.perplexity.ai", "sonar", True),
    # Peserta otomatis TANPA API: CLI resmi dengan login akun user sendiri.
    Provider("antigravity", "Antigravity CLI (agy)", "reasoning/coding", "B",
             "cli_akun", "pengkritik", "", "", "gemini-helium", True,
             "Login PASS 27 Des 2026 di Colab v11 dragnodoom8, agy 1.6.4 di "
             "/root/.local/bin/agy; 8 model helium/hydrogen, Argon tidak ada; "
             "kuota trial NOT VERIFIED; hanya jalan di runtime tempat login"),
    # --- Lokal / open: tulang punggung Rp0 dan data privat ---
    Provider("qwen_lokal", "Qwen lokal (Ollama)", "lokal", "A", "lokal", "sintesis",
             "", "http://localhost:11434", "qwen2.5:3b", True,
             "Data privat bisnis hanya boleh ke sini"),
    Provider("whisper_lokal", "Whisper lokal", "transkripsi", "A", "lokal", "produksi",
             "", "", "whisper", True),
    Provider("stable_diffusion", "Stable Diffusion lokal/Colab", "gambar", "A", "lokal",
             "produksi", "", "", "", True),
    Provider("n8n", "n8n self-host", "otomasi", "A", "lokal", "produksi", "", "", "", True),
    # --- Produksi konten: manual_web (akun gratis user, tanpa otomasi web) ---
    Provider("flow", "Google Flow (Veo/Imagen)", "video/gambar", "B", "manual_web",
             "produksi", "", "", "", True,
             "50 kredit gratis/hari; jalur resmi video produksi"),
    Provider("capcut", "CapCut (Seedance/edit)", "video/edit", "B", "manual_web",
             "produksi", "", "", "", True,
             "Generate tetap butuh persetujuan cakupan+jumlah+cap"),
    Provider("notebooklm", "Gemini Notebook", "riset", "B", "manual_web", "peneliti",
             "", "", "", True, "100 notebook, 50 sumber/notebook versi gratis"),
    Provider("adobe_express", "Adobe Express", "gambar/desain", "B", "manual_web",
             "produksi", "", "", "", True),
    Provider("leonardo", "Leonardo AI", "gambar", "B", "manual_web", "produksi",
             "", "", "", True, "Lisensi komersial hasil gratis NOT VERIFIED"),
    Provider("ideogram", "Ideogram", "gambar", "B", "manual_web", "produksi",
             "", "", "", True, "Lisensi komersial hasil gratis NOT VERIFIED"),
    Provider("canva", "Canva Free", "desain", "B", "manual_web", "produksi",
             "", "", "", True, "Hanya Free; jangan perbaiki pembayaran langganan lama"),
    Provider("vidiq", "vidIQ Free", "analitik", "B", "manual_web", "peneliti",
             "", "", "", True),
    # --- Gratis tapi NON-KOMERSIAL: moderator wajib memblokir untuk bisnis ---
    Provider("elevenlabs", "ElevenLabs Free", "suara", "C", "manual_web", "produksi",
             "", "", "", False,
             "10.000 kredit/bln, TANPA lisensi komersial; draf/QC dengar saja"),
    Provider("suno", "Suno Free", "musik", "C", "manual_web", "produksi",
             "", "", "", False,
             "50 kredit/hari, TANPA hak komersial; jangan untuk monetisasi"),
    Provider("piper_id", "Piper Indonesia lokal", "suara", "C", "lokal", "produksi",
             "", "", "", False, "Sintesis komersial suara Indonesia dilarang lisensi"),
]

# Dikeluarkan permanen dari moderasi:
DILARANG = {
    "dreamina": "Dilarang user untuk generate video produksi (11 Des 2026)",
    "midjourney": "Tidak ada tier gratis",
}


def by_id(pid: str) -> Provider:
    for p in PROVIDERS:
        if p.id == pid:
            return p
    raise KeyError(f"Provider tidak dikenal: {pid}")


def peserta_diskusi(komersial: bool = True) -> list[Provider]:
    """Peserta ruang diskusi teks. Mode komersial membuang kelas C."""
    peran = {"pengusul", "pengkritik", "peneliti", "sintesis"}
    return [p for p in PROVIDERS
            if p.peran_diskusi in peran and (p.komersial_ok or not komersial)]


def boleh_untuk_bisnis(p: Provider) -> bool:
    return p.komersial_ok and p.kelas_gratis != "C"
