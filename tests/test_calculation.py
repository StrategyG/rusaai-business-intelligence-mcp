from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from decimal import Decimal
import math
import unittest

from rusaai_bi_mcp.calculation import calculate_npv


class TestCalculateNPV(unittest.TestCase):
    """Pengujian unit untuk calculation engine NPV."""

    def test_golden_npv_manual_calculation(self) -> None:
        """Golden test NPV yang dihitung manual dengan pecahan eksak."""
        # Hitungan manual:
        # currency = "IDR", periods = 3, discount_rate = 0.1 (1 + r = 1.1)
        # cash_flows = [-1000, 400, 400, 500]
        # t=0: PV0 = -1000 / (1.1)^0 = -1000            = -1331000 / 1331
        # t=1: PV1 =   400 / (1.1)^1 =  400 / 1.1       =  484000 / 1331
        # t=2: PV2 =   400 / (1.1)^2 =  400 / 1.21      =  440000 / 1331
        # t=3: PV3 =   500 / (1.1)^3 =  500 / 1.331     =  500000 / 1331
        # NPV  = (-1331000 + 484000 + 440000 + 500000) / 1331
        #      = 93000 / 1331
        #      = 69.8722764838467317806160781...
        # Pembulatan 2 desimal (ROUND_HALF_UP) = 69.87
        result = calculate_npv(
            currency="IDR",
            periods=3,
            cash_flows=[-1000, 400, 400, 500],
            discount_rate=0.1,
        )

        self.assertEqual(result["currency"], "IDR")
        self.assertEqual(result["periods"], 3)
        self.assertEqual(result["period_convention"], "regular_interval")
        self.assertEqual(result["formula_version"], "npv-v1")
        self.assertEqual(result["npv"], 69.87)
        self.assertEqual(result["scenarios"], [])
        self.assertEqual(result["warnings"], [])
        self.assertEqual(len(result["calculation_trace"]), 4)

        expected_exact = Decimal("93000") / Decimal("1331")
        self.assertLess(abs(Decimal(result["npv_raw"]) - expected_exact), Decimal("1e-24"))

    def test_round_half_up_exact_boundary(self) -> None:
        """Memastikan pembulatan menggunakan ROUND_HALF_UP (1.005 -> 1.01)."""
        # Hitungan manual:
        # t=0: PV0 = 0
        # t=1: PV1 = 1.25625 / 1.25 = 1.005 (eksak)
        # ROUND_HALF_UP ke 2 desimal -> 1.01 (ROUND_HALF_EVEN akan menghasilkan 1.00)
        result = calculate_npv(
            currency="USD",
            periods=1,
            cash_flows=[0, 1.25625],
            discount_rate=0.25,
        )
        self.assertEqual(result["npv_raw"], "1.005")
        self.assertEqual(result["npv"], 1.01)

    def test_t0_not_discounted(self) -> None:
        """Memastikan arus kas t=0 tidak didiskontokan meski discount_rate tinggi."""
        result = calculate_npv(
            currency="USD",
            periods=2,
            cash_flows=[500, 0, 0],
            discount_rate=0.5,
        )
        t0_trace = result["calculation_trace"][0]
        self.assertEqual(t0_trace["t"], 0)
        self.assertEqual(t0_trace["cash_flow"], 500)
        self.assertEqual(t0_trace["discount_factor"], "1")
        self.assertEqual(t0_trace["present_value"], "500")
        self.assertEqual(result["npv"], 500.0)
        self.assertEqual(result["npv_raw"], "500")

    def test_negative_discount_rate_warning_not_rejected(self) -> None:
        """Memastikan discount_rate negatif menghasilkan warning dan tetap dihitung."""
        # Hitungan manual:
        # t=0: -100
        # t=1: 90 / (1 - 0.1) = 90 / 0.9 = 100
        # NPV = 0
        result = calculate_npv(
            currency="EUR",
            periods=1,
            cash_flows=[-100, 90],
            discount_rate=-0.1,
        )
        self.assertEqual(result["npv"], 0.0)
        self.assertEqual(
            result["warnings"],
            ["negative_discount_rate_requires_policy_approval"],
        )

    def test_scenarios_evaluation(self) -> None:
        """Memastikan perhitungan multi-skenario berjalan sesuai arus kas masing-masing."""
        # discount_rate = 0.25 -> (1.25)^1 = 1.25, (1.25)^2 = 1.5625
        # base: -1000 + 625/1.25 + 781.25/1.5625 = -1000 + 500 + 500 = 0
        # bull: -1000 + 750/1.25 + 937.5/1.5625  = -1000 + 600 + 600 = 200
        # bear: -1000 + 500/1.25 + 625/1.5625    = -1000 + 400 + 400 = -200
        result = calculate_npv(
            currency="IDR",
            periods=2,
            cash_flows=[-1000, 625, 781.25],
            discount_rate=0.25,
            scenarios=[
                {"scenario_id": "bull", "label": "Optimis", "cash_flows": [-1000, 750, 937.5]},
                {"scenario_id": "bear", "cash_flows": [-1000, 500, 625]},
            ],
        )
        self.assertEqual(result["npv"], 0.0)
        self.assertEqual(
            result["scenarios"],
            [
                {"scenario_id": "bull", "npv": 200.0, "npv_raw": "200"},
                {"scenario_id": "bear", "npv": -200.0, "npv_raw": "-200"},
            ],
        )

    def test_reject_wrong_cash_flows_length(self) -> None:
        """Menolak cash_flows yang panjangnya bukan periods + 1."""
        with self.assertRaisesRegex(
            ValueError, "cash_flows_length_must_equal_periods_plus_1"
        ):
            calculate_npv("IDR", 2, [-1000, 500], 0.1)

        with self.assertRaisesRegex(
            ValueError, "cash_flows_length_must_equal_periods_plus_1"
        ):
            calculate_npv("IDR", 2, [-1000, 500, 500, 500], 0.1)

    def test_reject_nan_and_infinity(self) -> None:
        """Menolak nilai NaN dan Infinity pada cash_flows, discount_rate, dan skenario."""
        for bad_val in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                calculate_npv("USD", 1, [-100, bad_val], 0.1)
            with self.assertRaises(ValueError):
                calculate_npv("USD", 1, [-100, 150], bad_val)
            with self.assertRaises(ValueError):
                calculate_npv(
                    "USD",
                    1,
                    [-100, 150],
                    0.1,
                    scenarios=[{"scenario_id": "s1", "cash_flows": [-100, bad_val]}],
                )

    def test_reject_invalid_currency_format(self) -> None:
        """Menolak kode mata uang huruf kecil, campuran, panjang salah, atau newline."""
        for invalid_currency in ("idr", "Idr", "US", "USDX", "USD\n", "123", ""):
            with self.assertRaisesRegex(ValueError, "invalid_currency_format"):
                calculate_npv(invalid_currency, 1, [-100, 120], 0.1)

    def test_reject_invalid_periods(self) -> None:
        """Menolak periods 0, negatif, > 30, non-int, dan bool."""
        for invalid_periods in (0, -1, 31):
            with self.assertRaisesRegex(ValueError, "periods_out_of_range"):
                calculate_npv("IDR", invalid_periods, [-100, 120], 0.1)

        for non_int_periods in (1.5, True, False, "2"):
            with self.assertRaisesRegex(ValueError, "periods_must_be_int"):
                calculate_npv("IDR", non_int_periods, [-100, 120], 0.1)  # type: ignore[arg-type]

    def test_reject_bool_as_number(self) -> None:
        """Menolak bool pada cash_flows, discount_rate, dan skenario."""
        with self.assertRaisesRegex(ValueError, "cash_flow_must_be_number"):
            calculate_npv("IDR", 1, [True, 100], 0.1)  # type: ignore[list-item]

        with self.assertRaisesRegex(ValueError, "discount_rate_must_be_number"):
            calculate_npv("IDR", 1, [-100, 120], False)  # type: ignore[arg-type]

        with self.assertRaisesRegex(ValueError, "scenario_cash_flow_must_be_number"):
            calculate_npv(
                "IDR",
                1,
                [-100, 120],
                0.1,
                scenarios=[{"scenario_id": "s1", "cash_flows": [-100, True]}],
            )

    def test_reject_duplicate_or_empty_scenario_id(self) -> None:
        """Menolak scenario_id duplikat atau kosong."""
        with self.assertRaisesRegex(ValueError, "duplicate_scenario_id"):
            calculate_npv(
                "IDR",
                1,
                [-100, 120],
                0.1,
                scenarios=[
                    {"scenario_id": "base", "cash_flows": [-100, 120]},
                    {"scenario_id": "base", "cash_flows": [-100, 130]},
                ],
            )

        with self.assertRaisesRegex(ValueError, "scenario_id_required"):
            calculate_npv(
                "IDR",
                1,
                [-100, 120],
                0.1,
                scenarios=[{"scenario_id": "   ", "cash_flows": [-100, 120]}],
            )

    def test_reject_discount_rate_out_of_range(self) -> None:
        """Menolak discount_rate di luar rentang -0.99 hingga 5."""
        for bad_rate in (-0.991, -1.0, 5.01):
            with self.assertRaisesRegex(ValueError, "discount_rate_out_of_range"):
                calculate_npv("IDR", 1, [-100, 120], bad_rate)


if __name__ == "__main__":
    unittest.main()