from __future__ import annotations

import hashlib
import unittest

from rusaai_bi_mcp.governance_tools import (
    adjust_multiple_testing,
    check_evaluation_allowed,
    register_experiment_plan,
)


class TestGovernanceTools(unittest.TestCase):
    def setUp(self) -> None:
        self.store: dict = {}
        self.base_plan_args = {
            "hypothesis": "Checkout satu langkah meningkatkan conversion rate",
            "primary_metric": "checkout_conversion_rate",
            "mde": 0.02,
            "alpha": 0.05,
            "power": 0.8,
            "allocation": {"control": 0.5, "treatment": 0.5},
            "unit": "user_id",
            "sample_size_per_group": 5000,
        }

    # --- 1. register_experiment_plan ---

    def test_register_plan_locks_and_matches_canonical_sha256(self) -> None:
        result = register_experiment_plan(self.base_plan_args, self.store)

        expected_canonical = (
            '{"allocation":{"control":0.5,"treatment":0.5},'
            '"alpha":0.05,'
            '"hypothesis":"Checkout satu langkah meningkatkan conversion rate",'
            '"mde":0.02,'
            '"power":0.8,'
            '"primary_metric":"checkout_conversion_rate",'
            '"sample_size_per_group":5000,'
            '"stopping_rule":"fixed_horizon",'
            '"unit":"user_id"}'
        )
        expected_id = hashlib.sha256(expected_canonical.encode("utf-8")).hexdigest()

        self.assertEqual(result["plan_id"], expected_id)
        self.assertEqual(len(result["plan_id"]), 64)
        self.assertEqual(result["status"], "locked")
        self.assertFalse(result["already_registered"])
        self.assertEqual(result["plan"]["stopping_rule"], "fixed_horizon")
        self.assertIn(expected_id, self.store)
        self.assertEqual(self.store[expected_id]["status"], "locked")

    def test_register_same_plan_returns_same_id_regardless_of_key_order(self) -> None:
        first = register_experiment_plan(self.base_plan_args, self.store)

        reordered_args = {
            "unit": "user_id",
            "sample_size_per_group": 5000,
            "allocation": {"treatment": 0.5, "control": 0.5},
            "power": 0.8,
            "alpha": 0.05,
            "mde": 0.02,
            "primary_metric": "checkout_conversion_rate",
            "hypothesis": "Checkout satu langkah meningkatkan conversion rate",
            "stopping_rule": "fixed_horizon",
        }
        second = register_experiment_plan(reordered_args, self.store)

        self.assertEqual(first["plan_id"], second["plan_id"])
        self.assertTrue(second["already_registered"])
        self.assertEqual(len(self.store), 1)

    def test_register_different_plan_produces_different_id(self) -> None:
        first = register_experiment_plan(self.base_plan_args, self.store)

        modified_args = dict(self.base_plan_args)
        modified_args["mde"] = 0.03
        second = register_experiment_plan(modified_args, self.store)

        self.assertNotEqual(first["plan_id"], second["plan_id"])
        self.assertEqual(len(self.store), 2)

    def test_register_plan_store_is_protected_from_external_mutation(self) -> None:
        result = register_experiment_plan(self.base_plan_args, self.store)
        result["plan"]["primary_metric"] = "hacked_metric"
        stored_metric = self.store[result["plan_id"]]["plan"]["primary_metric"]
        self.assertEqual(stored_metric, "checkout_conversion_rate")

    def test_register_plan_missing_required_field_raises(self) -> None:
        incomplete = dict(self.base_plan_args)
        del incomplete["power"]
        with self.assertRaises(ValueError):
            register_experiment_plan(incomplete, self.store)

    def test_register_plan_invalid_allocation_sum_raises(self) -> None:
        bad_alloc = dict(self.base_plan_args)
        bad_alloc["allocation"] = {"control": 0.6, "treatment": 0.6}
        with self.assertRaises(ValueError):
            register_experiment_plan(bad_alloc, self.store)

    # --- 2. check_evaluation_allowed ---

    def test_check_allowed_when_sample_met_metric_matches_single_look(self) -> None:
        reg = register_experiment_plan(self.base_plan_args, self.store)
        res = check_evaluation_allowed(
            {
                "plan_id": reg["plan_id"],
                "current_sample_per_group": 5000,
                "primary_metric": "checkout_conversion_rate",
                "looks_so_far": 1,
            },
            self.store,
        )
        self.assertTrue(res["allowed"])
        self.assertEqual(res["status"], "approved")
        self.assertEqual(res["reasons"], [])

    def test_check_rejected_when_plan_not_found(self) -> None:
        res = check_evaluation_allowed(
            {
                "plan_id": "nonexistent_plan_id",
                "current_sample_per_group": 5000,
                "primary_metric": "checkout_conversion_rate",
                "looks_so_far": 1,
            },
            self.store,
        )
        self.assertFalse(res["allowed"])
        self.assertEqual(res["status"], "rejected")
        self.assertEqual(res["reasons"], ["plan_not_found"])

    def test_check_rejected_when_metric_mismatch(self) -> None:
        reg = register_experiment_plan(self.base_plan_args, self.store)
        res = check_evaluation_allowed(
            {
                "plan_id": reg["plan_id"],
                "current_sample_per_group": 5200,
                "primary_metric": "average_order_value",
                "looks_so_far": 1,
            },
            self.store,
        )
        self.assertFalse(res["allowed"])
        self.assertIn("metric_mismatch", res["reasons"])

    def test_check_rejected_when_peeking_insufficient_sample(self) -> None:
        reg = register_experiment_plan(self.base_plan_args, self.store)
        res = check_evaluation_allowed(
            {
                "plan_id": reg["plan_id"],
                "current_sample_per_group": 3200,
                "primary_metric": "checkout_conversion_rate",
                "looks_so_far": 1,
            },
            self.store,
        )
        self.assertFalse(res["allowed"])
        self.assertIn("peeking_insufficient_sample", res["reasons"])

    def test_check_rejected_when_multiple_looks_without_correction(self) -> None:
        reg = register_experiment_plan(self.base_plan_args, self.store)
        res = check_evaluation_allowed(
            {
                "plan_id": reg["plan_id"],
                "current_sample_per_group": 5000,
                "primary_metric": "checkout_conversion_rate",
                "looks_so_far": 3,
            },
            self.store,
        )
        self.assertFalse(res["allowed"])
        self.assertIn("multiple_looks_without_correction", res["reasons"])

    def test_check_collects_all_violations_simultaneously(self) -> None:
        reg = register_experiment_plan(self.base_plan_args, self.store)
        res = check_evaluation_allowed(
            {
                "plan_id": reg["plan_id"],
                "current_sample_per_group": 1000,
                "primary_metric": "click_through_rate",
                "looks_so_far": 2,
            },
            self.store,
        )
        self.assertFalse(res["allowed"])
        self.assertEqual(
            set(res["reasons"]),
            {
                "metric_mismatch",
                "peeking_insufficient_sample",
                "multiple_looks_without_correction",
            },
        )

    def test_check_allowed_when_multiple_looks_with_correction_and_sample_met(self) -> None:
        reg = register_experiment_plan(self.base_plan_args, self.store)
        res = check_evaluation_allowed(
            {
                "plan_id": reg["plan_id"],
                "current_sample_per_group": 5000,
                "primary_metric": "checkout_conversion_rate",
                "looks_so_far": 3,
                "correction_method": "obrien_fleming",
            },
            self.store,
        )
        self.assertTrue(res["allowed"])
        self.assertEqual(res["reasons"], [])
        self.assertTrue(res["details"]["correction_applied"])

    # --- 3. adjust_multiple_testing (nilai hitung manual) ---

    def test_adjust_bonferroni_manual_values(self) -> None:
        # m = 4; p_adj[i] = min(1.0, 4 * p[i])
        # [0.01*4=0.04, 0.02*4=0.08, min(1.0, 0.30*4=1.20)=1.0, 0.005*4=0.02]
        res = adjust_multiple_testing(
            {"p_values": [0.01, 0.02, 0.30, 0.005], "method": "bonferroni"}
        )
        expected_adj = [0.04, 0.08, 1.0, 0.02]
        expected_sig = [True, False, False, True]

        self.assertEqual(res["method"], "bonferroni")
        self.assertEqual(res["alpha"], 0.05)
        self.assertEqual(res["significant"], expected_sig)
        for actual, expected in zip(res["adjusted_p_values"], expected_adj):
            self.assertAlmostEqual(actual, expected, places=12)

    def test_adjust_holm_manual_values_with_monotonicity(self) -> None:
        # Input: [0.01, 0.04, 0.03, 0.005], m = 4
        # Urut naik: (idx3: 0.005), (idx0: 0.01), (idx2: 0.03), (idx1: 0.04)
        # Step-down:
        #   rank0 (idx3): 4 * 0.005 = 0.02 -> cummax = 0.02
        #   rank1 (idx0): 3 * 0.010 = 0.03 -> cummax = 0.03
        #   rank2 (idx2): 2 * 0.030 = 0.06 -> cummax = 0.06
        #   rank3 (idx1): 1 * 0.040 = 0.04 -> cummax = max(0.06, 0.04) = 0.06
        # Urutan asli [idx0, idx1, idx2, idx3] = [0.03, 0.06, 0.06, 0.02]
        res = adjust_multiple_testing(
            {"p_values": [0.01, 0.04, 0.03, 0.005], "method": "holm"}
        )
        expected_adj = [0.03, 0.06, 0.06, 0.02]
        expected_sig = [True, False, False, True]

        self.assertEqual(res["method"], "holm")
        self.assertEqual(res["significant"], expected_sig)
        for actual, expected in zip(res["adjusted_p_values"], expected_adj):
            self.assertAlmostEqual(actual, expected, places=12)

    def test_adjust_bh_manual_values_with_monotonicity(self) -> None:
        # Input: [0.03, 0.036, 0.20, 0.004], m = 4
        # Urut naik: k=1 (idx3: 0.004), k=2 (idx0: 0.03), k=3 (idx1: 0.036), k=4 (idx2: 0.20)
        # Raw (m/k)*p:
        #   k=4 (idx2): (4/4) * 0.200 = 0.200 -> cummin = 0.200
        #   k=3 (idx1): (4/3) * 0.036 = 0.048 -> cummin = 0.048
        #   k=2 (idx0): (4/2) * 0.030 = 0.060 -> cummin = min(0.048, 0.060) = 0.048
        #   k=1 (idx3): (4/1) * 0.004 = 0.016 -> cummin = min(0.048, 0.016) = 0.016
        # Urutan asli [idx0, idx1, idx2, idx3] = [0.048, 0.048, 0.200, 0.016]
        res = adjust_multiple_testing(
            {"p_values": [0.03, 0.036, 0.20, 0.004], "method": "bh"}
        )
        expected_adj = [0.048, 0.048, 0.2, 0.016]
        expected_sig = [True, True, False, True]

        self.assertEqual(res["method"], "bh")
        self.assertEqual(res["significant"], expected_sig)
        for actual, expected in zip(res["adjusted_p_values"], expected_adj):
            self.assertAlmostEqual(actual, expected, places=12)

    def test_adjust_tied_p_values_holm_and_bh(self) -> None:
        # Tied [0.02, 0.02], m = 2:
        # Holm -> [0.04, 0.04]; BH -> [0.02, 0.02]
        holm = adjust_multiple_testing({"p_values": [0.02, 0.02], "method": "holm"})
        bh = adjust_multiple_testing({"p_values": [0.02, 0.02], "method": "bh"})

        for actual, expected in zip(holm["adjusted_p_values"], [0.04, 0.04]):
            self.assertAlmostEqual(actual, expected, places=12)
        for actual, expected in zip(bh["adjusted_p_values"], [0.02, 0.02]):
            self.assertAlmostEqual(actual, expected, places=12)

    def test_adjust_invalid_inputs_raise(self) -> None:
        with self.assertRaises(ValueError):
            adjust_multiple_testing({"p_values": [], "method": "holm"})
        with self.assertRaises(ValueError):
            adjust_multiple_testing({"p_values": [0.05, 1.1], "method": "bh"})
        with self.assertRaises(ValueError):
            adjust_multiple_testing({"p_values": [0.05], "method": "tukey"})


if __name__ == "__main__":
    unittest.main()