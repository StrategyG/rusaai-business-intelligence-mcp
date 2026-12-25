import sys; sys.path.insert(0, "src")
"""Unit tests for experiment_tools.py with manually verifiable values."""

import unittest

from rusaai_bi_mcp.experiment_tools import (
    calculate_incremental_lift,
    design_ab_test,
    evaluate_ab_test,
)


class TestExperimentTools(unittest.TestCase):
    def test_design_ab_test_default_alpha_power(self) -> None:
        # Manual verification:
        # p1 = 0.10, p2 = 0.12, p_bar = 0.11, z_a = 1.96, z_b = 0.84
        # num = (1.96 * sqrt(2*0.11*0.89) + 0.84 * sqrt(0.09 + 0.1056))^2
        #     = (1.96 * 0.4424929378 + 0.84 * 0.4422668877)^2
        #     = (0.8672861581 + 0.3715041857)^2 = 1.5346015157
        # n = ceil(1.5346015157 / 0.0004) = ceil(3836.5038) = 3837
        res = design_ab_test(
            {
                "baseline_rate": 0.10,
                "minimum_detectable_effect": 0.02,
            }
        )
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["sample_size_per_group"], 3837)
        self.assertEqual(res["total"], 7674)
        self.assertTrue(res["approval_required"])
        self.assertEqual(res["assumptions"]["alpha"], 0.05)
        self.assertEqual(res["assumptions"]["power"], 0.8)

    def test_design_ab_test_custom_alpha_power(self) -> None:
        res = design_ab_test(
            {
                "baseline_rate": 0.10,
                "minimum_detectable_effect": 0.02,
                "alpha": 0.01,
                "power": 0.9,
            }
        )
        self.assertEqual(res["status"], "ok")
        self.assertGreater(res["sample_size_per_group"], 3837)
        self.assertEqual(res["total"], res["sample_size_per_group"] * 2)

    def test_design_ab_test_invalid_inputs(self) -> None:
        res_bad_rate = design_ab_test(
            {"baseline_rate": 1.2, "minimum_detectable_effect": 0.05}
        )
        self.assertEqual(res_bad_rate["status"], "needs_evidence")

        res_bad_alpha = design_ab_test(
            {"baseline_rate": 0.1, "minimum_detectable_effect": 0.02, "alpha": 0.03}
        )
        self.assertEqual(res_bad_alpha["status"], "needs_evidence")

    def test_evaluate_ab_test_significant(self) -> None:
        # Manual verification:
        # c = 100/1000 (0.10), t = 150/1000 (0.15)
        # absolute_lift = 0.05, relative_lift = 0.50
        # p_pool = 250/2000 = 0.125
        # se_pooled = sqrt(0.125 * 0.875 * 0.002) = 0.0147901995
        # z = 0.05 / 0.0147901995 = 3.380617 -> p_value ~ 0.000723 (< 0.05)
        res = evaluate_ab_test(
            {
                "control_conversions": 100,
                "control_visitors": 1000,
                "treatment_conversions": 150,
                "treatment_visitors": 1000,
            }
        )
        self.assertEqual(res["status"], "ok")
        self.assertAlmostEqual(res["control_rate"], 0.10, places=6)
        self.assertAlmostEqual(res["treatment_rate"], 0.15, places=6)
        self.assertAlmostEqual(res["relative_lift"], 0.50, places=6)
        self.assertAlmostEqual(res["z_score"], 3.380617, places=4)
        self.assertLess(res["p_value"], 0.05)
        self.assertEqual(res["verdict"], "significant")
        self.assertIn("margin", res["warning"].lower())

    def test_evaluate_ab_test_not_significant(self) -> None:
        res = evaluate_ab_test(
            {
                "control_conversions": 100,
                "control_visitors": 1000,
                "treatment_conversions": 105,
                "treatment_visitors": 1000,
            }
        )
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["verdict"], "not_significant")

    def test_evaluate_ab_test_invalid(self) -> None:
        res = evaluate_ab_test(
            {
                "control_conversions": 120,
                "control_visitors": 100,
                "treatment_conversions": 50,
                "treatment_visitors": 100,
            }
        )
        self.assertEqual(res["status"], "needs_evidence")

    def test_calculate_incremental_lift_valid(self) -> None:
        # Manual verification:
        # treatment: 12000 / 200 = 60.0 per customer
        # control: 5000 / 100 = 50.0 per customer
        # icm_per_customer = 60.0 - 50.0 = 10.0
        # total_icm = 10.0 * 200 = 2000.0
        res = calculate_incremental_lift(
            {
                "treatment_margin": 12000.0,
                "control_margin": 5000.0,
                "treatment_size": 200,
                "control_size": 100,
            }
        )
        self.assertEqual(res["status"], "ok")
        self.assertAlmostEqual(res["icm_per_customer"], 10.0, places=6)
        self.assertAlmostEqual(res["total_icm"], 2000.0, places=6)

    def test_calculate_incremental_lift_invalid(self) -> None:
        res = calculate_incremental_lift(
            {
                "treatment_margin": 1000.0,
                "control_margin": 500.0,
                "treatment_size": 0,
                "control_size": 100,
            }
        )
        self.assertEqual(res["status"], "needs_evidence")


if __name__ == "__main__":
    unittest.main()