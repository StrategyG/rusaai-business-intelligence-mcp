"""Unit test untuk modul semantic.py menggunakan unittest standar."""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import dataclasses
import random
from typing import Any
import unittest

from rusaai_bi_mcp.semantic import METRICS, MetricDefinition, compute_kpi, get_metric


class TestSemanticLayer(unittest.TestCase):
    """Pengujian registry metrik dan fungsi compute_kpi."""

    def setUp(self) -> None:
        """Menyiapkan dataset contoh 2 bulan untuk verifikasi hitung tangan."""
        self.two_month_rows: list[dict[str, Any]] = [
            # Bulan 2026-01: completed=800_000, refunded=100_000 -> net=700_000
            # row_count=6, included_count=3, cancelled=2, pending=1
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-05",
                "amount_idr": 500_000,
                "status": "completed",
                "unit": "retail",
            },
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-10",
                "amount_idr": 300_000,
                "status": "completed",
                "unit": "retail",
            },
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-12",
                "amount_idr": 100_000,
                "status": "refunded",
                "unit": "retail",
            },
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-15",
                "amount_idr": 250_000,
                "status": "cancelled",
                "unit": "online",
            },
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-20",
                "amount_idr": 150_000,
                "status": "pending",
                "unit": "online",
            },
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-25",
                "amount_idr": 50_000,
                "status": "cancelled",
                "unit": "retail",
            },
            # Bulan 2026-02: completed=600_000, refunded=0 -> net=600_000
            # row_count=3, included_count=2, cancelled=0, pending=1
            {
                "tenant_id": "t_rusa",
                "date": "2026-02-01",
                "amount_idr": 400_000,
                "status": "completed",
                "unit": "retail",
            },
            {
                "tenant_id": "t_rusa",
                "date": "2026-02-14",
                "amount_idr": 200_000,
                "status": "completed",
                "unit": "online",
            },
            {
                "tenant_id": "t_rusa",
                "date": "2026-02-20",
                "amount_idr": 100_000,
                "status": "pending",
                "unit": "online",
            },
        ]

    def test_registry_contains_exact_single_metric_and_frozen(self) -> None:
        """Registry METRICS berisi tepat satu metrik dan dataclass bersifat frozen."""
        self.assertEqual(list(METRICS.keys()), ["revenue_net_monthly"])
        metric = get_metric("revenue_net_monthly")
        self.assertIsInstance(metric, MetricDefinition)
        self.assertEqual(metric.formula_version, "kpi-v1")
        self.assertEqual(metric.unit, "IDR")
        self.assertEqual(metric.owner_role, "finance_owner")
        self.assertEqual(metric.grain, "month")

        with self.assertRaises(dataclasses.FrozenInstanceError):
            metric.unit = "USD"  # type: ignore[misc]

    def test_two_months_hand_calculated_refund_and_exclusions(self) -> None:
        """Memverifikasi hasil hitung tangan 2 bulan, pengurangan refund, dan pengecualian."""
        jan = compute_kpi("revenue_net_monthly", self.two_month_rows, "2026-01")
        self.assertEqual(jan["metric_id"], "revenue_net_monthly")
        self.assertEqual(jan["period"], "2026-01")
        self.assertEqual(jan["value_idr"], 700_000)
        self.assertEqual(jan["row_count"], 6)
        self.assertEqual(jan["included_count"], 3)
        self.assertEqual(jan["excluded_counts"], {"cancelled": 2, "pending": 1})
        self.assertIsNone(jan["target_idr"])
        self.assertIsNone(jan["variance_idr"])
        self.assertIsNone(jan["variance_pct"])
        self.assertEqual(jan["caveats"], ["refunds_deducted"])

        feb = compute_kpi("revenue_net_monthly", self.two_month_rows, "2026-02")
        self.assertEqual(feb["period"], "2026-02")
        self.assertEqual(feb["value_idr"], 600_000)
        self.assertEqual(feb["row_count"], 3)
        self.assertEqual(feb["included_count"], 2)
        self.assertEqual(feb["excluded_counts"], {"cancelled": 0, "pending": 1})
        self.assertEqual(feb["caveats"], [])

    def test_empty_period_returns_zero_and_factual_caveat(self) -> None:
        """Periode tanpa baris menghasilkan value_idr 0 dan caveat no_rows_in_period."""
        mar = compute_kpi("revenue_net_monthly", self.two_month_rows, "2026-03")
        self.assertEqual(mar["value_idr"], 0)
        self.assertEqual(mar["row_count"], 0)
        self.assertEqual(mar["included_count"], 0)
        self.assertEqual(mar["excluded_counts"], {"cancelled": 0, "pending": 0})
        self.assertEqual(mar["caveats"], ["no_rows_in_period"])
        self.assertNotIn(
            "fixture_or_source_data_quality_not_guaranteed",
            mar["caveats"],
        )

    def test_variance_and_variance_pct(self) -> None:
        """Memverifikasi variance_idr dan variance_pct untuk target positif, nol, dan None."""
        # 700_000 vs target 600_000 -> +100_000, 100_000 / 600_000 = 0.1667
        res_above = compute_kpi(
            "revenue_net_monthly",
            self.two_month_rows,
            "2026-01",
            target=600_000,
        )
        self.assertEqual(res_above["target_idr"], 600_000)
        self.assertEqual(res_above["variance_idr"], 100_000)
        self.assertEqual(res_above["variance_pct"], 0.1667)

        # 600_000 vs target 800_000 -> -200_000, -200_000 / 800_000 = -0.25
        res_below = compute_kpi(
            "revenue_net_monthly",
            self.two_month_rows,
            "2026-02",
            target=800_000,
        )
        self.assertEqual(res_below["target_idr"], 800_000)
        self.assertEqual(res_below["variance_idr"], -200_000)
        self.assertEqual(res_below["variance_pct"], -0.25)

        # target = 0 -> variance_idr terhitung, variance_pct None
        res_zero_target = compute_kpi(
            "revenue_net_monthly",
            self.two_month_rows,
            "2026-02",
            target=0,
        )
        self.assertEqual(res_zero_target["target_idr"], 0)
        self.assertEqual(res_zero_target["variance_idr"], 600_000)
        self.assertIsNone(res_zero_target["variance_pct"])

    def test_invalid_metric_and_period_rejected(self) -> None:
        """Metric tidak dikenal dan format period invalid ditolak dengan ValueError."""
        with self.assertRaisesRegex(ValueError, "^unknown_metric$"):
            get_metric("gross_margin_monthly")

        with self.assertRaisesRegex(ValueError, "^unknown_metric$"):
            compute_kpi("unknown_kpi", self.two_month_rows, "2026-01")

        invalid_periods: list[Any] = [
            "2026-00",
            "2026-13",
            "2026-1",
            "26-01",
            "2026-01-01",
            "2026/01",
            "2026-01\n",
            202601,
        ]
        for bad_period in invalid_periods:
            with self.subTest(period=bad_period):
                with self.assertRaisesRegex(ValueError, "^invalid_period$"):
                    compute_kpi(
                        "revenue_net_monthly",
                        self.two_month_rows,
                        bad_period,
                    )

    def test_invalid_rows_rejected_only_when_in_period(self) -> None:
        """Baris invalid pada periode target ditolak; baris di luar periode diabaikan."""
        # Bool bukan int valid
        bool_row = [
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-01",
                "amount_idr": True,
                "status": "completed",
                "unit": "retail",
            }
        ]
        with self.assertRaisesRegex(ValueError, "^invalid_row$"):
            compute_kpi("revenue_net_monthly", bool_row, "2026-01")

        # Status tidak dikenal
        bad_status_row = [
            {
                "tenant_id": "t_rusa",
                "date": "2026-01-01",
                "amount_idr": 100_000,
                "status": "processing",
                "unit": "retail",
            }
        ]
        with self.assertRaisesRegex(ValueError, "^invalid_row$"):
            compute_kpi("revenue_net_monthly", bad_status_row, "2026-01")

        # Baris invalid di luar periode diabaikan
        result = compute_kpi("revenue_net_monthly", bad_status_row, "2026-02")
        self.assertEqual(result["value_idr"], 0)
        self.assertEqual(result["row_count"], 0)

    def test_deterministic_across_shuffled_row_orders(self) -> None:
        """Pengacakan urutan baris menghasilkan output yang persis sama."""
        baseline = compute_kpi(
            "revenue_net_monthly",
            self.two_month_rows,
            "2026-01",
            target=600_000,
        )
        rng = random.Random(42)
        for _ in range(10):
            shuffled = list(self.two_month_rows)
            rng.shuffle(shuffled)
            result = compute_kpi(
                "revenue_net_monthly",
                shuffled,
                "2026-01",
                target=600_000,
            )
            self.assertEqual(result, baseline)


if __name__ == "__main__":
    unittest.main()