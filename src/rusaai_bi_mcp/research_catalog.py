"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Modul katalog metadata riset untuk server MCP.

Menyediakan pencarian deterministik berbasis skor token, filter domain dan tahun,
ringkasan jumlah rekaman per domain, serta informasi status hak dokumen
(metadata-only pada tahap MVP).
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterable, Mapping
from typing import Any

RESEARCH_DOMAINS: tuple[str, ...] = (
    "SME E-Commerce & Marketplace",
    "Business Intelligence & Analytics",
    "Digital Marketing",
    "Financial Management & Profitability",
    "Supply Chain & Inventory",
    "Customer Intelligence",
    "AI & Decision Support System",
    "Strategic Management",
)

DOCUMENT_STATUS_CATALOG_ONLY: str = "CATALOG_ONLY"
RIGHTS_DENIAL_REASON: str = (
    "full-text belum diverifikasi haknya; katalog metadata saja"
)

_CATEGORY_PREFIX_RE: re.Pattern[str] = re.compile(r"^\s*\d+\.\s*")
_NON_ALNUM_RE: re.Pattern[str] = re.compile(r"[^0-9a-z]+")


def _strip_category_prefix(category: str) -> str:
    """Menghapus awalan nomor seperti '1. ' pada label kategori."""
    return _CATEGORY_PREFIX_RE.sub("", category.strip())


def _tokenize(text: str) -> list[str]:
    """Memecah teks menjadi token lowercase berdasarkan pemisah non-alfanumerik."""
    return [token for token in _NON_ALNUM_RE.split(text.lower()) if token]


def _has_pdf_link(record: Mapping[str, Any]) -> bool:
    """Menentukan apakah rekaman memiliki minimal satu tautan PDF non-kosong."""
    pdf_files = record.get("pdf_files")
    if not isinstance(pdf_files, (list, tuple)):
        return False
    return any(
        (isinstance(item, str) and bool(item.strip()))
        or (isinstance(item, dict) and bool(str(item.get("url", "")).strip()))
        for item in pdf_files
    )


def _extract_year(record: Mapping[str, Any]) -> int | None:
    """Mengambil nilai tahun bertipe integer (bukan bool) dari rekaman."""
    year = record.get("year")
    if isinstance(year, bool) or not isinstance(year, int):
        return None
    return year


def _record_categories(record: Mapping[str, Any]) -> list[str]:
    """Mengumpulkan kategori primer dan sekunder yang valid sebagai list string."""
    categories: list[str] = []
    primary = record.get("primary_category")
    if isinstance(primary, str) and primary.strip():
        categories.append(primary)

    secondary = record.get("secondary_categories")
    if isinstance(secondary, (list, tuple)):
        for item in secondary:
            if isinstance(item, str) and item.strip():
                categories.append(item)
    return categories


def _matches_domain(record: Mapping[str, Any], domain: str) -> bool:
    """Memeriksa kecocokan substring case-insensitive pada kategori primer/sekunder."""
    target = _strip_category_prefix(domain).lower()
    if not target:
        return True
    for category in _record_categories(record):
        normalized_category = _strip_category_prefix(category).lower()
        if target in normalized_category:
            return True
    return False


def _score_record(record: Mapping[str, Any], query_tokens: list[str]) -> int:
    """Menghitung skor relevansi token query terhadap field berbobot.

    Bobot pencocokan per token unik:
    - title: 3
    - author + primary_category: 2
    - abstract_summary + methodology_summary: 1
    """
    if not query_tokens:
        return 0

    title_tokens = set(_tokenize(str(record.get("title", ""))))

    primary_cat = _strip_category_prefix(str(record.get("primary_category", "")))
    author_primary_text = f"{record.get('author', '')} {primary_cat}"
    author_primary_tokens = set(_tokenize(author_primary_text))

    abstract_methodology_text = (
        f"{record.get('abstract_summary', '')} "
        f"{record.get('methodology_summary', '')}"
    )
    abstract_methodology_tokens = set(_tokenize(abstract_methodology_text))

    score = 0
    for token in query_tokens:
        if token in title_tokens:
            score += 3
        if token in author_primary_tokens:
            score += 2
        if token in abstract_methodology_tokens:
            score += 1
    return score


class ResearchCatalog:
    """Katalog metadata disertasi dan riset dalam memori (read-only metadata)."""

    def __init__(self, records: Iterable[Mapping[str, Any]]) -> None:
        """Inisialisasi katalog dengan validasi integritas rekaman.

        Args:
            records: Koleksi rekaman metadata riset.

        Raises:
            ValueError: Jika rekaman bukan mapping, ID kosong/duplikat, atau
                field wajib (title, author, repository_url) kosong.
        """
        validated_records: list[dict[str, Any]] = []
        index_by_id: dict[str, dict[str, Any]] = {}

        for idx, raw_record in enumerate(records):
            if not isinstance(raw_record, Mapping):
                raise ValueError(f"Rekaman pada indeks {idx} harus berupa dict/mapping.")

            record_copy = copy.deepcopy(dict(raw_record))
            record_id = record_copy.get("id")
            if not isinstance(record_id, str) or not record_id.strip():
                raise ValueError(f"Rekaman pada indeks {idx} memiliki 'id' kosong.")

            normalized_id = record_id.strip()
            if normalized_id in index_by_id:
                raise ValueError(f"ID rekaman duplikat ditemukan: '{normalized_id}'.")

            for required_field in ("title", "author", "repository_url"):
                value = record_copy.get(required_field)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(
                        f"Rekaman '{normalized_id}' memiliki field wajib "
                        f"'{required_field}' yang kosong."
                    )

            validated_records.append(record_copy)
            index_by_id[normalized_id] = record_copy

        self._records: list[dict[str, Any]] = validated_records
        self._index_by_id: dict[str, dict[str, Any]] = index_by_id

    @staticmethod
    def _enrich_record(
        record: Mapping[str, Any],
        *,
        score: int | None = None,
    ) -> dict[str, Any]:
        """Membuat salinan rekaman dengan metadata status dokumen dan tautan PDF."""
        result = copy.deepcopy(dict(record))
        if score is not None:
            result["score"] = score
        result["document_status"] = DOCUMENT_STATUS_CATALOG_ONLY
        result["has_pdf_link"] = _has_pdf_link(record)
        return result

    def search(
        self,
        query: str = "",
        domain: str | None = None,
        year_from: int | None = None,
        year_to: int | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Mencari rekaman katalog dengan skoring token, filter domain, dan filter tahun.

        Args:
            query: Kata kunci pencarian (kosong berarti semua rekaman yang lolos filter).
            domain: Substring domain untuk filter kategori primer/sekunder (opsional).
            year_from: Batas bawah tahun inklusif (opsional).
            year_to: Batas atas tahun inklusif (opsional).
            limit: Jumlah maksimum hasil (1 hingga 50).

        Returns:
            Daftar salinan rekaman yang diperkaya dengan score, document_status,
            dan has_pdf_link, diurutkan menurut score menurun lalu year menurun.

        Raises:
            ValueError: Jika limit berada di luar rentang 1..50 atau bukan integer.
        """
        if isinstance(limit, bool) or not isinstance(limit, int) or not (1 <= limit <= 50):
            raise ValueError("Parameter 'limit' harus berupa integer dalam rentang 1..50.")

        unique_query_tokens = list(dict.fromkeys(_tokenize(query)))
        has_query = bool(unique_query_tokens)

        matched: list[tuple[int, int, str, dict[str, Any]]] = []
        for record in self._records:
            if domain is not None and domain.strip():
                if not _matches_domain(record, domain):
                    continue

            record_year = _extract_year(record)
            if year_from is not None:
                if record_year is None or record_year < year_from:
                    continue
            if year_to is not None:
                if record_year is None or record_year > year_to:
                    continue

            score = _score_record(record, unique_query_tokens)
            if has_query and score == 0:
                continue

            sort_year = record_year if record_year is not None else -10**9
            matched.append((score, sort_year, str(record["id"]), record))

        matched.sort(key=lambda item: (-item[0], -item[1], item[2]))

        return [
            self._enrich_record(record, score=score)
            for score, _, _, record in matched[:limit]
        ]

    def get(self, dissertation_id: str) -> dict[str, Any] | None:
        """Mengambil satu rekaman katalog berdasarkan ID disertasi.

        Args:
            dissertation_id: Pengenal unik disertasi.

        Returns:
            Salinan rekaman dengan document_status dan has_pdf_link, atau None
            bila ID tidak ditemukan.
        """
        if not isinstance(dissertation_id, str):
            return None
        record = self._index_by_id.get(dissertation_id.strip())
        if record is None:
            return None
        return self._enrich_record(record)

    def domains(self) -> list[dict[str, Any]]:
        """Menghitung jumlah rekaman yang cocok pada tiap domain resmi.

        Returns:
            Daftar dict berisi 'domain' dan 'count' sesuai urutan RESEARCH_DOMAINS.
        """
        summary: list[dict[str, Any]] = []
        for domain_name in RESEARCH_DOMAINS:
            count = sum(
                1 for record in self._records if _matches_domain(record, domain_name)
            )
            summary.append({"domain": domain_name, "count": count})
        return summary

    def rights(self, dissertation_id: str) -> dict[str, Any] | None:
        """Mengembalikan status hak dokumen untuk ID disertasi tertentu.

        Pada MVP katalog, ingestion_allowed selalu False karena verifikasi hak
        full-text belum dilakukan.

        Args:
            dissertation_id: Pengenal unik disertasi.

        Returns:
            Informasi hak dan status ingestion, atau None bila ID tidak ditemukan.
        """
        if not isinstance(dissertation_id, str):
            return None
        record = self._index_by_id.get(dissertation_id.strip())
        if record is None:
            return None

        return {
            "dissertation_id": str(record["id"]),
            "rights_note": str(record.get("rights_note", "")),
            "document_status": DOCUMENT_STATUS_CATALOG_ONLY,
            "ingestion_allowed": False,
            "reason": RIGHTS_DENIAL_REASON,
        }