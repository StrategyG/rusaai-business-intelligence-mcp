"""Adapter koneksi RusaAi ke tiap AI.

Hanya jalur sah:
- API resmi dengan kunci milik user dari environment (tidak pernah dari chat,
  tidak pernah disimpan ke file/log).
- Model lokal via Ollama di perangkat user.
- Manual web: RusaAi menyusun paket prompt; user menempel sendiri ke akun
  gratisnya; jawaban diimpor kembali. Tidak ada scraping/bot/multi-akun.
"""
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request

from .registry import Provider


class AdapterError(Exception):
    pass


class BaseAdapter:
    def __init__(self, provider: Provider):
        self.p = provider
        self.panggilan = 0  # penghitung kuota sesi

    def tersedia(self) -> tuple[bool, str]:
        raise NotImplementedError

    def tanya(self, sistem: str, pesan: str) -> str:
        raise NotImplementedError


def _post_json(url: str, payload: dict, headers: dict, timeout: int = 120) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise AdapterError(f"{url} HTTP {e.code}") from e
    except Exception as e:  # jaringan/timeout
        raise AdapterError(f"{url}: {type(e).__name__}") from e


class OpenAICompatibleAdapter(BaseAdapter):
    """Gemini, ChatGPT, DeepSeek, Qwen, Grok, Perplexity (format sama)."""

    def tersedia(self):
        if not os.environ.get(self.p.env_kunci):
            return False, f"env {self.p.env_kunci} belum diisi user"
        return True, "kunci terdeteksi (belum diuji live)"

    def tanya(self, sistem, pesan):
        ok, alasan = self.tersedia()
        if not ok:
            raise AdapterError(alasan)
        self.panggilan += 1
        data = _post_json(
            self.p.base_url.rstrip("/") + "/chat/completions",
            {"model": os.environ.get(f"RUSA_MODEL_{self.p.id.upper()}",
                                     self.p.model_default),
             "messages": [{"role": "system", "content": sistem},
                          {"role": "user", "content": pesan}]},
            {"Authorization": f"Bearer {os.environ[self.p.env_kunci]}"})
        return data["choices"][0]["message"]["content"]


class ClaudeAdapter(BaseAdapter):
    def tersedia(self):
        if not os.environ.get(self.p.env_kunci):
            return False, f"env {self.p.env_kunci} belum diisi user"
        return True, "kunci terdeteksi (belum diuji live)"

    def tanya(self, sistem, pesan):
        ok, alasan = self.tersedia()
        if not ok:
            raise AdapterError(alasan)
        self.panggilan += 1
        data = _post_json(
            self.p.base_url.rstrip("/") + "/messages",
            {"model": self.p.model_default, "max_tokens": 2048,
             "system": sistem,
             "messages": [{"role": "user", "content": pesan}]},
            {"x-api-key": os.environ[self.p.env_kunci],
             "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in data.get("content", []))


class OllamaAdapter(BaseAdapter):
    """Model lokal (Qwen dll). Satu-satunya jalur untuk data privat."""

    def tersedia(self):
        host = os.environ.get("OLLAMA_HOST", self.p.base_url)
        try:
            with urllib.request.urlopen(host + "/api/tags", timeout=3) as r:
                model = [m["name"] for m in json.loads(r.read())["models"]]
            return True, f"Ollama hidup, model: {', '.join(model) or 'kosong'}"
        except Exception:
            return False, "Ollama tidak terdeteksi di perangkat ini"

    def tanya(self, sistem, pesan):
        host = os.environ.get("OLLAMA_HOST", self.p.base_url)
        self.panggilan += 1
        data = _post_json(host + "/api/chat",
                          {"model": os.environ.get("RUSA_MODEL_LOKAL",
                                                   self.p.model_default),
                           "stream": False,
                           "messages": [{"role": "system", "content": sistem},
                                        {"role": "user", "content": pesan}]},
                          {})
        return data["message"]["content"]


class ManualWebAdapter(BaseAdapter):
    """AI gratis tanpa API otomasi (Flow, CapCut, NotebookLM, ElevenLabs...).

    RusaAi tidak mengotomasi web mereka. Adapter ini menghasilkan paket
    prompt siap tempel dan menerima jawaban yang diimpor user.
    """

    def tersedia(self):
        return True, "manual: paket prompt untuk akun gratis user"

    def paket_prompt(self, sistem: str, pesan: str) -> str:
        return (f"=== TEMPEL KE {self.p.nama} (akun gratis Anda) ===\n"
                f"[Peran]\n{sistem}\n\n[Tugas]\n{pesan}\n"
                f"=== SESUDAH MENJAWAB, IMPOR JAWABANNYA KE RUSAAI ===\n")

    def tanya(self, sistem, pesan):
        raise AdapterError(
            f"{self.p.nama} jalur manual_web: gunakan paket_prompt(), "
            "bukan panggilan otomatis")


class AntigravityCLIAdapter(BaseAdapter):
    """Peserta otomatis tanpa API: CLI resmi `agy`, login akun user sendiri.

    Hanya bekerja di mesin/runtime tempat user sudah login (terbukti:
    Colab v11 dragnodoom8, agy 1.6.4). Di mesin lain statusnya BELUM,
    bukan pura-pura terhubung. Wrapper lama 1.5.31 tidak dipakai.
    """

    def _bin(self) -> str | None:
        kandidat = [os.environ.get("RUSA_AGY_BIN", ""),
                    "/root/.local/bin/agy", shutil.which("agy") or ""]
        for k in kandidat:
            if k and os.path.isfile(k) and os.access(k, os.X_OK):
                return k
        return None

    def tersedia(self):
        b = self._bin()
        if not b:
            return False, "agy tidak ada di mesin ini (login ada di Colab v11)"
        try:
            r = subprocess.run([b, "login", "--status"], capture_output=True,
                               text=True, timeout=20)
        except Exception as e:
            return False, f"cek login agy gagal: {type(e).__name__}"
        if r.returncode != 0:
            return False, "agy belum login di mesin ini"
        return True, "agy login terdeteksi (akun tidak ditampilkan)"

    def tanya(self, sistem, pesan):
        ok, alasan = self.tersedia()
        if not ok:
            raise AdapterError(alasan)
        self.panggilan += 1
        prompt = f"[Peran]\n{sistem}\n\n[Tugas]\n{pesan}"
        try:
            r = subprocess.run([self._bin(), "-p", prompt], capture_output=True,
                               text=True, timeout=300)
        except subprocess.TimeoutExpired as e:
            raise AdapterError("agy timeout 300 detik") from e
        if r.returncode != 0:
            raise AdapterError(f"agy exit {r.returncode}: {r.stderr.strip()[:200]}")
        jawaban = r.stdout.strip()
        if not jawaban:
            raise AdapterError("agy menjawab kosong")
        return jawaban


def buat_adapter(p: Provider) -> BaseAdapter:
    if p.jalur == "api_openai":
        return OpenAICompatibleAdapter(p)
    if p.jalur == "api_claude":
        return ClaudeAdapter(p)
    if p.jalur == "cli_akun":
        return AntigravityCLIAdapter(p)
    if p.jalur == "lokal" and p.id == "qwen_lokal":
        return OllamaAdapter(p)
    if p.jalur == "lokal":
        return ManualWebAdapter(p)  # alat lokal: RusaAi beri paket tugasnya
    return ManualWebAdapter(p)
