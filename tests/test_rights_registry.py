"""Unit test untuk modul rights_registry menggunakan unittest."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import unittest

from rusaai_bi_mcp.rights_registry import (
    STATUS_RESTRICTED,
    STATUS_UNKNOWN,
    STATUS_VERIFIED_ALLOWED,
    RightsRegistry,
    parse_rights_note,
)


class TestParseRightsNote(unittest.TestCase):
    """Pengujian cabang deteksi lisensi pada fungsi parse_rights_note."""

    def test_cc_by_nc_nd_case_insensitive(self) -> None:
        """Cabang CC BY-NC-ND mengembalikan RESTRICTED dan semua izin False."""
        note = "Licensed under cc by-nc-nd 4.0 International"
        result = parse_rights_note(note)

        self.assertEqual(result["license_id"], "CC-BY-NC-ND")
        self.assertFalse(result["commercial_allowed"])
        self.assertFalse(result["derivative_allowed"])
        self.assertFalse(result["indexing_allowed"])
        self.assertFalse(result["fulltext_storage_allowed"])
        self.assertTrue(result["attribution_required"])
        self.assertEqual(result["status"], STATUS_RESTRICTED)
        self.assertEqual(result["rights_note"], note)

    def test_cc_by_nc_without_nd(self) -> None:
        """Cabang CC BY-NC tanpa ND mengizinkan turunan tetapi tetap RESTRICTED."""
        note = "Creative Commons CC BY-NC 4.0"
        result = parse_rights_note(note)

        self.assertEqual(result["license_id"], "CC-BY-NC")
        self.assertFalse(result["commercial_allowed"])
        self.assertTrue(result["derivative_allowed"])
        self.assertFalse(result["indexing_allowed"])
        self.assertFalse(result["fulltext_storage_allowed"])
        self.assertTrue(result["attribution_required"])
        self.assertEqual(result["status"], STATUS_RESTRICTED)
        self.assertEqual(result["rights_note"], note)

    def test_cc_by_only_verified_allowed(self) -> None:
        """Cabang CC BY saja membuka semua izin dengan status VERIFIED_ALLOWED."""
        note = "Tersedia di bawah lisensi CC BY 4.0"
        result = parse_rights_note(note)

        self.assertEqual(result["license_id"], "CC-BY")
        self.assertTrue(result["commercial_allowed"])
        self.assertTrue(result["derivative_allowed"])
        self.assertTrue(result["indexing_allowed"])
        self.assertTrue(result["fulltext_storage_allowed"])
        self.assertTrue(result["attribution_required"])
        self.assertEqual(result["status"], STATUS_VERIFIED_ALLOWED)
        self.assertEqual(result["rights_note"], note)

    def test_non_commercial_without_cc_variations(self) -> None:
        """Frasa non-commercial dan noncommercial tanpa CC menjadi RESTRICTED."""
        for note in (
            "For non-commercial educational use only.",
            "NONCOMMERCIAL distribution permitted.",
        ):
            with self.subTest(note=note):
                result = parse_rights_note(note)
                self.assertIsNone(result["license_id"])
                self.assertFalse(result["commercial_allowed"])
                self.assertFalse(result["derivative_allowed"])
                self.assertFalse(result["indexing_allowed"])
                self.assertFalse(result["fulltext_storage_allowed"])
                self.assertFalse(result["attribution_required"])
                self.assertEqual(result["status"], STATUS_RESTRICTED)
                self.assertEqual(result["rights_note"], note)

    def test_unknown_license_and_empty_note(self) -> None:
        """Catatan kosong, hak cipta umum, atau varian CC tak didukung menjadi UNKNOWN."""
        for note in (
            "",
            "   ",
            "All rights reserved by the author.",
            "CC BY-ND 4.0",
            "CC BY-SA 4.0",
        ):
            with self.subTest(note=note):
                result = parse_rights_note(note)
                self.assertIsNone(result["license_id"])
                self.assertFalse(result["commercial_allowed"])
                self.assertFalse(result["derivative_allowed"])
                self.assertFalse(result["indexing_allowed"])
                self.assertFalse(result["fulltext_storage_allowed"])
                self.assertFalse(result["attribution_required"])
                self.assertEqual(result["status"], STATUS_UNKNOWN)
                self.assertEqual(result["rights_note"], note)


class TestRightsRegistry(unittest.TestCase):
    """Pengujian kelas RightsRegistry untuk lookup, ringkasan, dan kandidat."""

    def setUp(self) -> None:
        """Menyiapkan katalog contoh lintas seluruh kategori status."""
        self.records = [
            {"id": "dis-001", "rights_note": "CC BY 4.0"},
            {"id": "dis-002", "rights_note": "CC BY-NC-ND 4.0"},
            {"id": "dis-003", "rights_note": "CC BY-NC 4.0"},
            {"id": "dis-004", "rights_note": "Non-commercial research only"},
            {"id": "dis-005", "rights_note": "All rights reserved"},
            {"id": "dis-006", "rights_note": "cc by 3.0"},
        ]
        self.registry = RightsRegistry(self.records)

    def test_get_existing_and_missing(self) -> None:
        """Method get mengembalikan dict lengkap dengan dissertation_id atau None."""
        item = self.registry.get("dis-001")
        self.assertIsNotNone(item)
        assert item is not None
        self.assertEqual(item["dissertation_id"], "dis-001")
        self.assertEqual(item["license_id"], "CC-BY")
        self.assertEqual(item["status"], STATUS_VERIFIED_ALLOWED)

        # Pastikan mutasi hasil get tidak mengubah state internal registri.
        item["status"] = STATUS_UNKNOWN
        refetched = self.registry.get("dis-001")
        assert refetched is not None
        self.assertEqual(refetched["status"], STATUS_VERIFIED_ALLOWED)

        self.assertIsNone(self.registry.get("dis-999"))

    def test_summary_counts_and_ids(self) -> None:
        """Method summary menghitung jumlah dan daftar ID per status secara akurat."""
        summary = self.registry.summary()

        self.assertEqual(summary["total"], 6)
        self.assertEqual(
            summary["counts"],
            {
                STATUS_VERIFIED_ALLOWED: 2,
                STATUS_RESTRICTED: 3,
                STATUS_UNKNOWN: 1,
            },
        )
        self.assertEqual(
            summary["ids_by_status"],
            {
                STATUS_VERIFIED_ALLOWED: ["dis-001", "dis-006"],
                STATUS_RESTRICTED: ["dis-002", "dis-003", "dis-004"],
                STATUS_UNKNOWN: ["dis-005"],
            },
        )

    def test_summary_empty_registry(self) -> None:
        """Registri kosong tetap mengembalikan seluruh kunci status dengan nilai nol."""
        empty_registry = RightsRegistry([])
        self.assertEqual(
            empty_registry.summary(),
            {
                "total": 0,
                "counts": {
                    STATUS_VERIFIED_ALLOWED: 0,
                    STATUS_RESTRICTED: 0,
                    STATUS_UNKNOWN: 0,
                },
                "ids_by_status": {
                    STATUS_VERIFIED_ALLOWED: [],
                    STATUS_RESTRICTED: [],
                    STATUS_UNKNOWN: [],
                },
            },
        )
        self.assertEqual(empty_registry.commercial_candidates(), [])

    def test_commercial_candidates(self) -> None:
        """Method commercial_candidates hanya mengembalikan ID berstatus VERIFIED_ALLOWED."""
        self.assertEqual(
            self.registry.commercial_candidates(),
            ["dis-001", "dis-006"],
        )

    def test_missing_or_empty_id_raises_value_error(self) -> None:
        """Rekaman tanpa id valid memicu ValueError."""
        with self.assertRaises(ValueError):
            RightsRegistry([{"rights_note": "CC BY 4.0"}])
        with self.assertRaises(ValueError):
            RightsRegistry([{"id": "   ", "rights_note": "CC BY 4.0"}])

    def test_none_rights_note_treated_as_unknown(self) -> None:
        """Nilai rights_note None ditangani aman sebagai UNKNOWN."""
        registry = RightsRegistry([{"id": "dis-null", "rights_note": None}])
        item = registry.get("dis-null")
        assert item is not None
        self.assertEqual(item["status"], STATUS_UNKNOWN)
        self.assertEqual(item["rights_note"], "")


if __name__ == "__main__":
    unittest.main()