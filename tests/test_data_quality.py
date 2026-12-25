"""Unit test untuk modul data_quality.py menggunakan unittest standar."""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typing import Any
import unittest

from rusaai_bi_mcp.data_quality import assess_rows


def _make_clean_row(**overrides: Any) -> dict[str, Any]:
    """Membuat satu baris data valid standar dengan opsi override field."""
    row: dict[str, Any] = {
        "tenant_id": "t_rusa",
        "date": "2026-01-15",
        "amount_idr": 250_000,
        "status": "completed",
        "unit": "retail",
    }
    row.update(overrides)
    return row


class TestDataQuality(unittest.TestCase):
    """Pengujian aturan pemeriksaan kualitas data pada assess_rows."""

    def test_clean_data_passes(self) -> None:
        """Dataset bersih (termasuk tanggal tahun kabisat valid) berstatus pass."""
        rows = [
            _make_clean_row(date="2024-02-29", status="completed"),
            _make_clean_row(date="2026-01-16", status="refunded", amount_idr=50_000),
            _make_clean_row(date="2026-01-17", status="cancelled", amount_idr=10_000),
            _make_clean_row(date="2026-01-18", status="pending", amount_idr=20_000),
        ]
        report = assess_rows(rows)
        self.assertEqual(report["row_count"], 4)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["quality_status"], "pass")

    def test_empty_rows_passes(self) -> None:
        """Daftar baris kosong menghasilkan row_count 0 dan status pass."""
        report = assess_rows([])
        self.assertEqual(report["row_count"], 0)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["quality_status"], "pass")

    def test_missing_column_fails(self) -> None:
        """Kolom wajib yang hilang terdeteksi sebagai missing_column (fail)."""
        row_missing = _make_clean_row()
        del row_missing["unit"]
        report = assess_rows([_make_clean_row(), row_missing])

        self.assertEqual(report["quality_status"], "fail")
        self.assertEqual(len(report["issues"]), 1)
        self.assertEqual(report["issues"][0]["code"], "missing_column")
        self.assertEqual(report["issues"][0]["count"], 1)
        self.assertIn("unit", report["issues"][0]["detail"])

    def test_invalid_date_fails(self) -> None:
        """Tanggal kalender tidak nyata atau format salah terdeteksi sebagai invalid_date (fail)."""
        rows = [
            _make_clean_row(date="2025-02-29"),  # Bukan tahun kabisat
            _make_clean_row(date="2026-04-31"),  # April hanya 30 hari
            _make_clean_row(date="20260115"),    # Tidak berformat YYYY-MM-DD
        ]
        report = assess_rows(rows)
        self.assertEqual(report["quality_status"], "fail")
        self.assertEqual(len(report["issues"]), 1)
        self.assertEqual(report["issues"][0]["code"], "invalid_date")
        self.assertEqual(report["issues"][0]["count"], 3)

    def test_invalid_amount_fails(self) -> None:
        """amount_idr bertipe bool, float, atau string terdeteksi sebagai invalid_amount (fail)."""
        rows = [
            _make_clean_row(amount_idr=True),
            _make_clean_row(amount_idr=False),
            _make_clean_row(amount_idr=100.5),
            _make_clean_row(amount_idr="100000"),
        ]
        report = assess_rows(rows)
        self.assertEqual(report["quality_status"], "fail")
        self.assertEqual(len(report["issues"]), 1)
        self.assertEqual(report["issues"][0]["code"], "invalid_amount")
        self.assertEqual(report["issues"][0]["count"], 4)

    def test_unknown_status_warns(self) -> None:
        """Status di luar daftar valid terdeteksi sebagai unknown_status (warn)."""
        rows = [
            _make_clean_row(status="settled"),
            _make_clean_row(date="2026-01-16", status="completed"),
        ]
        report = assess_rows(rows)
        self.assertEqual(report["quality_status"], "warn")
        self.assertEqual(len(report["issues"]), 1)
        self.assertEqual(report["issues"][0]["code"], "unknown_status")
        self.assertEqual(report["issues"][0]["count"], 1)

    def test_empty_tenant_fails(self) -> None:
        """tenant_id kosong, spasi saja, atau None terdeteksi sebagai empty_tenant (fail)."""
        rows = [
            _make_clean_row(tenant_id=""),
            _make_clean_row(date="2026-01-16", tenant_id="   "),
            _make_clean_row(date="2026-01-17", tenant_id=None),
        ]
        report = assess_rows(rows)
        self.assertEqual(report["quality_status"], "fail")
        self.assertEqual(len(report["issues"]), 1)
        self.assertEqual(report["issues"][0]["code"], "empty_tenant")
        self.assertEqual(report["issues"][0]["count"], 3)

    def test_duplicate_rows_warns(self) -> None:
        """Baris duplikat persis (terlepas urutan kunci dict) terdeteksi sebagai duplicate_rows (warn)."""
        row_a = _make_clean_row()
        row_a_reordered_keys = {
            "unit": "retail",
            "status": "completed",
            "amount_idr": 250_000,
            "date": "2026-01-15",
            "tenant_id": "t_rusa",
        }
        report = assess_rows([row_a, row_a_reordered_keys])
        self.assertEqual(report["quality_status"], "warn")
        self.assertEqual(len(report["issues"]), 1)
        self.assertEqual(report["issues"][0]["code"], "duplicate_rows")
        self.assertEqual(report["issues"][0]["count"], 1)

    def test_fail_overrides_warn_and_preserves_deterministic_issue_order(self) -> None:
        """Status fail mengalahkan warn dan urutan issues mengikuti urutan pemeriksaan baku."""
        dup_row = _make_clean_row(status="mystery_status")
        missing_row = _make_clean_row(date="2026-02-30", amount_idr=True, tenant_id="")
        del missing_row["unit"]

        rows = [dup_row, dict(dup_row), missing_row]
        report = assess_rows(rows)

        self.assertEqual(report["row_count"], 3)
        self.assertEqual(report["quality_status"], "fail")
        self.assertEqual(
            [issue["code"] for issue in report["issues"]],
            [
                "missing_column",
                "invalid_date",
                "invalid_amount",
                "unknown_status",
                "empty_tenant",
                "duplicate_rows",
            ],
        )


if __name__ == "__main__":
    unittest.main()