"""Unit test untuk modul rekonsiliasi independen reconciliation.py."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import unittest

from rusaai_bi_mcp.reconciliation import compare_kpi, reconcile_csv


SAMPLE_CSV = """\
tenant_id,date,amount_idr,status,unit,transaction_id
tenant_a,2026-01-05,150000,completed,outlet_1,TX-009
tenant_a,2026-01-10,50000,refunded,outlet_1,TX-002
tenant_a,2026-01-15,200000,completed,outlet_2,TX-009
tenant_a,2026-01-20,75000,pending,outlet_1,TX-003
tenant_a,2026-01-25,30000,cancelled,outlet_2,TX-004
tenant_a,2026-02-03,300000.00,completed,outlet_1,TX-002
tenant_a,2026-02-14,120000,refunded,outlet_2,TX-005
tenant_a,2026-02-18,45000,failed,outlet_1,TX-006
tenant_b,2026-01-08,500000,completed,outlet_b1,TX-003
tenant_b,2026-01-12,100000,refunded,outlet_b1,TX-B01
tenant_b,2026-02-02,250000,completed,outlet_b1,TX-B01
tenant_b,2026-02-20,80000,void,outlet_b2,TX-B02
"""


class TestReconciliation(unittest.TestCase):
    """Pengujian rekonsiliasi CSV lintas tenant, status, duplikat, dan KPI."""

    def test_reconcile_tenant_a_manual_values_and_sorted_duplicates(self) -> None:
        """Memverifikasi hitungan manual tenant_a pada 2 bulan dan semua status.

        Rincian hitung manual tenant_a:
        - 2026-01: completed = 150000 + 200000 = 350000 (2), refunded = 50000 (1),
          net = 300000, excluded (pending, cancelled) = 2.
        - 2026-02: completed = 300000 (1), refunded = 120000 (1),
          net = 180000, excluded (failed) = 1.
        - total_net_idr = 300000 + 180000 = 480000.
        - other_tenant_rows = 4 baris milik tenant_b.
        - duplicate_transaction_ids dalam tenant_a: TX-009 dan TX-002 -> terurut
          ["TX-002", "TX-009"]. TX-003 yang muncul juga di tenant_b tidak
          dihitung sebagai duplikat tenant_a.
        """
        result = reconcile_csv(SAMPLE_CSV, "tenant_a")

        self.assertEqual(result["tenant_id"], "tenant_a")
        self.assertEqual(result["other_tenant_rows"], 4)
        self.assertEqual(result["total_net_idr"], 480_000)
        self.assertEqual(result["duplicate_transaction_ids"], ["TX-002", "TX-009"])
        self.assertEqual(
            result["months"],
            {
                "2026-01": {
                    "completed_idr": 350_000,
                    "refunded_idr": 50_000,
                    "net_idr": 300_000,
                    "completed_count": 2,
                    "refunded_count": 1,
                    "excluded_count": 2,
                },
                "2026-02": {
                    "completed_idr": 300_000,
                    "refunded_idr": 120_000,
                    "net_idr": 180_000,
                    "completed_count": 1,
                    "refunded_count": 1,
                    "excluded_count": 1,
                },
            },
        )

    def test_reconcile_tenant_b_isolation_and_duplicates(self) -> None:
        """Memverifikasi isolasi tenant_b dan deteksi duplikat khusus tenant_b.

        Rincian hitung manual tenant_b:
        - 2026-01: completed = 500000 (1), refunded = 100000 (1), net = 400000,
          excluded = 0.
        - 2026-02: completed = 250000 (1), refunded = 0 (0), net = 250000,
          excluded (void) = 1.
        - total_net_idr = 650000, other_tenant_rows = 8, duplicate = ["TX-B01"].
        """
        result = reconcile_csv(SAMPLE_CSV, "tenant_b")

        self.assertEqual(result["tenant_id"], "tenant_b")
        self.assertEqual(result["other_tenant_rows"], 8)
        self.assertEqual(result["total_net_idr"], 650_000)
        self.assertEqual(result["duplicate_transaction_ids"], ["TX-B01"])
        self.assertEqual(
            result["months"],
            {
                "2026-01": {
                    "completed_idr": 500_000,
                    "refunded_idr": 100_000,
                    "net_idr": 400_000,
                    "completed_count": 1,
                    "refunded_count": 1,
                    "excluded_count": 0,
                },
                "2026-02": {
                    "completed_idr": 250_000,
                    "refunded_idr": 0,
                    "net_idr": 250_000,
                    "completed_count": 1,
                    "refunded_count": 0,
                    "excluded_count": 1,
                },
            },
        )

    def test_reconcile_unknown_tenant(self) -> None:
        """Memverifikasi tenant yang tidak ada di CSV menghasilkan agregasi kosong."""
        result = reconcile_csv(SAMPLE_CSV, "tenant_z")

        self.assertEqual(result["tenant_id"], "tenant_z")
        self.assertEqual(result["months"], {})
        self.assertEqual(result["total_net_idr"], 0)
        self.assertEqual(result["other_tenant_rows"], 12)
        self.assertEqual(result["duplicate_transaction_ids"], [])

    def test_compare_kpi_match_and_mismatch(self) -> None:
        """Memverifikasi compare_kpi untuk kondisi cocok, selisih positif, dan negatif."""
        reconciled = reconcile_csv(SAMPLE_CSV, "tenant_a")

        matched = compare_kpi(reconciled, "2026-01", 300_000)
        self.assertEqual(
            matched,
            {
                "period": "2026-01",
                "expected_net_idr": 300_000,
                "server_value_idr": 300_000,
                "match": True,
                "difference_idr": 0,
            },
        )

        overstated = compare_kpi(reconciled, "2026-02", 200_000)
        self.assertEqual(
            overstated,
            {
                "period": "2026-02",
                "expected_net_idr": 180_000,
                "server_value_idr": 200_000,
                "match": False,
                "difference_idr": 20_000,
            },
        )

        understated = compare_kpi(reconciled, "2026-02", 150_000)
        self.assertEqual(
            understated,
            {
                "period": "2026-02",
                "expected_net_idr": 180_000,
                "server_value_idr": 150_000,
                "match": False,
                "difference_idr": -30_000,
            },
        )

    def test_compare_kpi_missing_period_defaults_to_zero(self) -> None:
        """Memverifikasi periode yang tidak ada menghasilkan expected_net_idr = 0."""
        reconciled = reconcile_csv(SAMPLE_CSV, "tenant_a")

        missing_match = compare_kpi(reconciled, "2026-03", 0)
        self.assertEqual(
            missing_match,
            {
                "period": "2026-03",
                "expected_net_idr": 0,
                "server_value_idr": 0,
                "match": True,
                "difference_idr": 0,
            },
        )

        missing_mismatch = compare_kpi(reconciled, "2026-03", 50_000)
        self.assertEqual(
            missing_mismatch,
            {
                "period": "2026-03",
                "expected_net_idr": 0,
                "server_value_idr": 50_000,
                "match": False,
                "difference_idr": 50_000,
            },
        )

    def test_validation_errors(self) -> None:
        """Memverifikasi penolakan input tidak valid pada CSV dan compare_kpi."""
        missing_col_csv = "tenant_id,date,amount_idr,status,unit\ntenant_a,2026-01-01,1000,completed,u1\n"
        with self.assertRaises(ValueError):
            reconcile_csv(missing_col_csv, "tenant_a")

        bad_date_csv = (
            "tenant_id,date,amount_idr,status,unit,transaction_id\n"
            "tenant_a,2026/01/01,1000,completed,u1,TX-1\n"
        )
        with self.assertRaises(ValueError):
            reconcile_csv(bad_date_csv, "tenant_a")

        negative_amount_csv = (
            "tenant_id,date,amount_idr,status,unit,transaction_id\n"
            "tenant_a,2026-01-01,-1000,completed,u1,TX-1\n"
        )
        with self.assertRaises(ValueError):
            reconcile_csv(negative_amount_csv, "tenant_a")

        reconciled = reconcile_csv(SAMPLE_CSV, "tenant_a")
        with self.assertRaises(TypeError):
            compare_kpi(reconciled, "2026-01", True)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()