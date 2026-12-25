"""Unit test untuk modul research_catalog menggunakan unittest stdlib."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import copy
import unittest
from typing import Any

from rusaai_bi_mcp.research_catalog import (
    DOCUMENT_STATUS_CATALOG_ONLY,
    RESEARCH_DOMAINS,
    RIGHTS_DENIAL_REASON,
    ResearchCatalog,
)


def _sample_records() -> list[dict[str, Any]]:
    """Membuat katalog contoh berisi 3 rekaman disertasi untuk pengujian."""
    return [
        {
            "id": "DIS-001",
            "title": "Optimasi Konversi Toko Marketplace UMKM",
            "author": "Rina Pratama",
            "year": 2024,
            "university": "Universitas Indonesia",
            "country": "Indonesia",
            "degree": "PhD",
            "primary_category": "1. SME E-Commerce & Marketplace",
            "secondary_categories": ["3. Digital Marketing"],
            "relevance": "Tinggi untuk optimasi konversi seller UMKM.",
            "abstract_summary": (
                "Analisis faktor konversi dan retensi pelanggan pada toko marketplace."
            ),
            "methodology_summary": "Regresi panel pada data transaksi UMKM.",
            "repository_url": "https://repo.example.edu/dis-001",
            "pdf_files": ["https://repo.example.edu/dis-001.pdf"],
            "rights_note": "CC BY 4.0 - Metadata publik",
        },
        {
            "id": "DIS-002",
            "title": "Dashboard Analitik untuk Pengambilan Keputusan Bisnis",
            "author": "Budi Santoso",
            "year": 2022,
            "university": "Institut Teknologi Bandung",
            "country": "Indonesia",
            "degree": "PhD",
            "primary_category": "2. Business Intelligence & Analytics",
            "secondary_categories": [
                "7. AI & Decision Support System",
                "1. SME E-Commerce & Marketplace",
            ],
            "relevance": "Tinggi untuk arsitektur BI dan keputusan operasional.",
            "abstract_summary": (
                "Penerapan pipeline analitik dan optimasi inventori bagi UMKM."
            ),
            "methodology_summary": "Studi kasus campuran dan evaluasi KPI marketplace.",
            "repository_url": "https://repo.example.edu/dis-002",
            "pdf_files": [],
            "rights_note": "All rights reserved - Hanya metadata",
        },
        {
            "id": "DIS-003",
            "title": "Strategi Harga dan Profitabilitas Rantai Pasok",
            "author": "Citra Wijaya",
            "year": 2023,
            "university": "National University of Singapore",
            "country": "Singapore",
            "degree": "PhD",
            "primary_category": "4. Financial Management & Profitability",
            "secondary_categories": ["5. Supply Chain & Inventory"],
            "relevance": "Tinggi untuk margin dan efisiensi rantai pasok.",
            "abstract_summary": (
                "Studi margin, elastisitas harga, dan profitabilitas operasional."
            ),
            "methodology_summary": "Simulasi Monte Carlo pada data laporan keuangan.",
            "repository_url": "https://repo.example.edu/dis-003",
            "pdf_files": ["https://repo.example.edu/dis-003.pdf"],
            "rights_note": "Open metadata - Verifikasi hak full-text diperlukan",
        },
    ]


class TestResearchCatalog(unittest.TestCase):
    """Pengujian fungsionalitas utama dan validasi ResearchCatalog."""

    def setUp(self) -> None:
        """Menyiapkan instance katalog contoh sebelum tiap pengujian."""
        self.catalog = ResearchCatalog(_sample_records())

    def test_research_domains_constant_exact_eight(self) -> None:
        """Memastikan konstanta RESEARCH_DOMAINS berisi tepat 8 domain."""
        self.assertEqual(len(RESEARCH_DOMAINS), 8)
        self.assertEqual(
            RESEARCH_DOMAINS,
            (
                "SME E-Commerce & Marketplace",
                "Business Intelligence & Analytics",
                "Digital Marketing",
                "Financial Management & Profitability",
                "Supply Chain & Inventory",
                "Customer Intelligence",
                "AI & Decision Support System",
                "Strategic Management",
            ),
        )

    def test_search_ranking_weights_and_tie_breaking(self) -> None:
        """Menguji bobot skor title (3), author+primary (2), abstract+method (1), dan urutan tahun."""
        # 'marketplace': DIS-001 cocok di title (3) + primary (2) + abstract (1) = 6;
        # DIS-002 cocok di methodology (1) = 1.
        results = self.catalog.search(query="Marketplace!")
        self.assertEqual([r["id"] for r in results], ["DIS-001", "DIS-002"])
        self.assertEqual(results[0]["score"], 6)
        self.assertEqual(results[1]["score"], 1)
        self.assertEqual(results[0]["document_status"], DOCUMENT_STATUS_CATALOG_ONLY)
        self.assertTrue(results[0]["has_pdf_link"])
        self.assertFalse(results[1]["has_pdf_link"])

        # 'analytics' hanya cocok di primary_category DIS-002 (bobot 2).
        analytics_results = self.catalog.search(query="analytics")
        self.assertEqual(len(analytics_results), 1)
        self.assertEqual(analytics_results[0]["id"], "DIS-002")
        self.assertEqual(analytics_results[0]["score"], 2)

        # 'data' cocok di methodology DIS-001 (2024, skor 1) dan DIS-003 (2023, skor 1).
        tie_results = self.catalog.search(query="data")
        self.assertEqual([r["id"] for r in tie_results], ["DIS-001", "DIS-003"])
        self.assertEqual([r["score"] for r in tie_results], [1, 1])

        # Query kosong mengembalikan semua rekaman dengan skor 0 urut tahun menurun.
        empty_query_results = self.catalog.search(query="")
        self.assertEqual(
            [r["id"] for r in empty_query_results],
            ["DIS-001", "DIS-003", "DIS-002"],
        )
        self.assertTrue(all(r["score"] == 0 for r in empty_query_results))

    def test_search_domain_and_year_filters_and_limit_validation(self) -> None:
        """Menguji filter domain (abaikan awalan nomor), filter tahun, dan validasi limit."""
        # Cocok primary (DIS-001) dan secondary (DIS-002), abaikan awalan '1. '
        domain_results = self.catalog.search(domain="sme e-commerce")
        self.assertEqual([r["id"] for r in domain_results], ["DIS-001", "DIS-002"])

        # Cocok secondary saja (DIS-002)
        ai_results = self.catalog.search(domain="decision support")
        self.assertEqual([r["id"] for r in ai_results], ["DIS-002"])

        # Filter rentang tahun inklusif
        year_results = self.catalog.search(year_from=2023, year_to=2024)
        self.assertEqual([r["id"] for r in year_results], ["DIS-001", "DIS-003"])

        # Batas limit valid
        limited_results = self.catalog.search(limit=2)
        self.assertEqual(len(limited_results), 2)

        # Validasi limit tidak valid
        for invalid_limit in (0, -5, 51, True, False):
            with self.assertRaises(ValueError):
                self.catalog.search(limit=invalid_limit)  # type: ignore[arg-type]

    def test_get_record_and_defensive_copy(self) -> None:
        """Menguji pengambilan rekaman tunggal, status PDF, salinan aman, dan ID hilang."""
        found_with_pdf = self.catalog.get("DIS-001")
        self.assertIsNotNone(found_with_pdf)
        assert found_with_pdf is not None
        self.assertEqual(found_with_pdf["document_status"], DOCUMENT_STATUS_CATALOG_ONLY)
        self.assertTrue(found_with_pdf["has_pdf_link"])

        # Mutasi hasil get tidak boleh mengubah data internal katalog
        found_with_pdf["title"] = "Judul Diubah"
        found_with_pdf["pdf_files"].clear()
        refetched = self.catalog.get("DIS-001")
        assert refetched is not None
        self.assertEqual(refetched["title"], "Optimasi Konversi Toko Marketplace UMKM")
        self.assertTrue(refetched["has_pdf_link"])

        found_without_pdf = self.catalog.get("DIS-002")
        assert found_without_pdf is not None
        self.assertFalse(found_without_pdf["has_pdf_link"])

        self.assertIsNone(self.catalog.get("DIS-999"))

    def test_domains_count(self) -> None:
        """Menguji agregasi jumlah rekaman per domain dari kategori primer dan sekunder."""
        counts = {item["domain"]: item["count"] for item in self.catalog.domains()}
        self.assertEqual(len(counts), 8)
        self.assertEqual(counts["SME E-Commerce & Marketplace"], 2)
        self.assertEqual(counts["Business Intelligence & Analytics"], 1)
        self.assertEqual(counts["Digital Marketing"], 1)
        self.assertEqual(counts["Financial Management & Profitability"], 1)
        self.assertEqual(counts["Supply Chain & Inventory"], 1)
        self.assertEqual(counts["Customer Intelligence"], 0)
        self.assertEqual(counts["AI & Decision Support System"], 1)
        self.assertEqual(counts["Strategic Management"], 0)

    def test_rights_always_disallows_ingestion(self) -> None:
        """Menguji endpoint rights selalu mengembalikan ingestion_allowed=False."""
        rights_info = self.catalog.rights("DIS-001")
        self.assertEqual(
            rights_info,
            {
                "dissertation_id": "DIS-001",
                "rights_note": "CC BY 4.0 - Metadata publik",
                "document_status": DOCUMENT_STATUS_CATALOG_ONLY,
                "ingestion_allowed": False,
                "reason": RIGHTS_DENIAL_REASON,
            },
        )
        self.assertIsNone(self.catalog.rights("TIDAK-ADA"))

    def test_validation_duplicate_id_and_missing_required_fields(self) -> None:
        """Menguji ValueError untuk ID duplikat dan field wajib kosong."""
        # ID duplikat
        duplicated = _sample_records()
        duplicated[1]["id"] = "DIS-001"
        with self.assertRaises(ValueError):
            ResearchCatalog(duplicated)

        # Field wajib kosong: id, title, author, repository_url
        for field in ("id", "title", "author", "repository_url"):
            broken = copy.deepcopy(_sample_records())
            broken[0][field] = "   "
            with self.assertRaises(ValueError):
                ResearchCatalog(broken)


if __name__ == "__main__":
    unittest.main()