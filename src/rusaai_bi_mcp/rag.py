"""RAG lokal tergerbang hak: BM25 stdlib, sitasi wajib, tanpa karangan.

Hanya dokumen yang benar-benar ada di disk lokal yang diindeks.
Jawaban = potongan teks sumber + sitasi (dokumen, halaman, sha256).
Tanpa potongan relevan: needs_evidence. Hak komersial tidak diasumsikan:
hasil ditandai rights_status dari katalog.
"""

from __future__ import annotations

import hashlib
import math
import re
import subprocess
from collections import Counter
from pathlib import Path

TOKEN = re.compile(r"[a-z0-9]+")
STOP = set("yang dan di ke dari untuk pada adalah ini itu dengan atau the of and to in a an for on is are".split())


def _tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP and len(t) > 2]


def extract_pages(pdf: Path) -> list[str]:
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                         capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise ValueError(f"pdftotext gagal: {pdf.name}")
    return out.stdout.split("\f")


class LocalRag:
    def __init__(self, docs_dir: str | Path, rights: dict[str, str] | None = None):
        self.rights = rights or {}
        self.chunks: list[dict] = []
        for pdf in sorted(Path(docs_dir).glob("*.pdf")):
            doc_id = pdf.name.split("_")[0]
            sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
            for page_no, page in enumerate(extract_pages(pdf), start=1):
                text = " ".join(page.split())
                if len(text) < 80:
                    continue
                for i in range(0, len(text), 900):
                    piece = text[i:i + 900]
                    if len(piece) < 80:
                        continue
                    self.chunks.append({
                        "doc_id": doc_id, "file": pdf.name, "page": page_no,
                        "sha256": sha, "text": piece,
                        "tokens": Counter(_tokens(piece)),
                    })
        self.df: Counter = Counter()
        for c in self.chunks:
            for t in c["tokens"]:
                self.df[t] += 1
        self.avg_len = (sum(sum(c["tokens"].values()) for c in self.chunks)
                        / max(1, len(self.chunks)))

    def search(self, query: str, limit: int = 5) -> dict:
        q = _tokens(query)
        n = len(self.chunks)
        scored = []
        for c in self.chunks:
            length = sum(c["tokens"].values())
            score = 0.0
            for t in q:
                tf = c["tokens"].get(t, 0)
                if not tf:
                    continue
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / self.avg_len))
            matched = sum(1 for t in set(q) if c["tokens"].get(t))
            if score > 0 and matched >= max(1, (len(set(q)) + 1) // 2):
                scored.append((score, c))
        scored.sort(key=lambda x: -x[0])
        hits = [{
            "doc_id": c["doc_id"], "file": c["file"], "page": c["page"],
            "sha256": c["sha256"], "score": round(s, 3),
            "excerpt": c["text"][:500],
            "rights_status": self.rights.get(c["doc_id"], "UNKNOWN"),
            "citation": f"[{c['doc_id']} p.{c['page']} sha256:{c['sha256'][:12]}]",
        } for s, c in scored[:limit]]
        return {
            "status": "ok" if hits else "needs_evidence",
            "query": query, "chunks_indexed": n, "hits": hits,
            "limitations": [
                "Hanya dokumen lokal terunduh yang diindeks",
                "Hak komersial belum terverifikasi; penggunaan lokal/riset",
                "Excerpt adalah teks sumber, bukan sintesis model",
            ],
        }
