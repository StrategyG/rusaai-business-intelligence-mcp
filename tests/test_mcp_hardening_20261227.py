"""Regresi pengerasan MCP 27 Des 2026 (audit lokal Rp0).

Temuan: input promosi rusak menjatuhkan dispatcher (TypeError tak
tertangkap), rasio habit di luar 0..100, NaN lolos ke output, kunci
JSON duplikat/konstanta NaN diterima transport, KeyError argumen
hilang, kegagalan audit menjatuhkan transport alih-alih fail-closed.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp import promotion_tools as promo
from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.dispatcher import Dispatcher
from rusaai_bi_mcp.protocol import parse_strict_json


def call(dispatcher, name, arguments):
    return dispatcher.handle({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    })["result"]


class PromotionValidationTest(unittest.TestCase):
    def test_audit_rejects_malformed(self):
        for args in [
            {"promo_days": [0, 7], "observation_period_days": None},
            {"promo_days": [0, "7", 14], "observation_period_days": 180},
            {"promo_days": [True, 7, 14], "observation_period_days": 180},
            {"promo_days": [0, 7], "observation_period_days": 10**9},
            {"promo_days": [0, 999], "observation_period_days": 180},
        ]:
            self.assertEqual(
                promo.audit_promotion_predictability(args)["status"],
                "insufficient_data", args)

    def test_audit_valid_unchanged_and_dedupes(self):
        out = promo.audit_promotion_predictability(
            {"promo_days": list(range(0, 180, 7)) + [0, 7],
             "observation_period_days": 180})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["category"], "sangat_tinggi")
        self.assertEqual(out["promo_count"], 26)

    def test_habit_rejects_out_of_range_and_types(self):
        for args in [
            {"total_transactions": 100, "discounted_transactions": -50},
            {"total_transactions": 100, "discounted_transactions": 720},
            {"total_transactions": "100", "discounted_transactions": 50},
            {"total_transactions": float("nan"), "discounted_transactions": 50},
            {"total_transactions": True, "discounted_transactions": True},
            {"total_transactions": 0, "discounted_transactions": 0},
        ]:
            self.assertEqual(
                promo.calculate_promotion_habit_risk(args)["status"],
                "needs_evidence", args)
        ok = promo.calculate_promotion_habit_risk(
            {"total_transactions": 1000, "discounted_transactions": 720})
        self.assertEqual(ok["habit_risk_index"], 72)

    def test_trigger_rejects_nan_and_bad_types(self):
        for args in [
            {"provider": "x", "scale": "y", "aqi_value": float("nan")},
            {"provider": 123, "scale": "y"},
            {"provider": "x", "scale": "y", "pm25": -1},
        ]:
            self.assertEqual(
                promo.evaluate_same_day_trigger(args)["status"],
                "needs_evidence", args)

    def test_compliance_evidence_must_be_list_of_strings(self):
        out = promo.validate_marketing_compliance(
            {"message": "dijamin berhasil", "evidence_refs": "x",
             "consent_basis": "opt-in"})
        self.assertEqual(out["status"], "flagged")
        self.assertIn("guarantee_claim", out["violations"])
        self.assertIn("invalid_evidence_refs", out["violations"])
        bad = promo.validate_marketing_compliance(
            {"message": 123, "consent_basis": 123})
        self.assertIn("invalid_message", bad["violations"])
        self.assertIn("missing_consent_basis", bad["violations"])

    def test_ocean_funnel_type(self):
        self.assertEqual(promo.map_ocean_to_funnel({"funnel": 123})["status"],
                         "rejected")


class DispatcherRobustnessTest(unittest.TestCase):
    def test_malformed_tool_input_does_not_crash(self):
        d = build_dispatcher()
        for name, args in [
            ("calculate_promotion_habit_risk",
             {"total_transactions": "100", "discounted_transactions": 1}),
            ("get_dissertation", {}),
            ("inspect_source_rights", {}),
        ]:
            result = call(d, name, args)
            self.assertIn("isError", result, name)

    def test_non_dict_request_and_params(self):
        d = build_dispatcher()
        self.assertEqual(d.handle([1, 2])["error"]["code"], -32600)
        self.assertEqual(
            d.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                      "params": [1]})["error"]["code"], -32602)

    def test_handler_exception_becomes_internal_error(self):
        def boom(_args):
            raise RuntimeError("detail rahasia internal")
        d = Dispatcher(handlers={"business_diagnose": boom})
        result = call(d, "business_diagnose", {})
        self.assertTrue(result["isError"])
        self.assertEqual(result["structuredContent"]["code"], "internal_error")
        self.assertNotIn("rahasia", str(result))

    def test_non_finite_output_rejected(self):
        d = Dispatcher(handlers={
            "business_diagnose": lambda _a: {"x": float("nan")}})
        result = call(d, "business_diagnose", {})
        self.assertTrue(result["isError"])
        self.assertEqual(result["structuredContent"]["code"],
                         "invalid_tool_output")

    def test_audit_failure_fails_closed_without_crash(self):
        def bad_audit(_tool, _args, _status):
            raise OSError("disk penuh")
        d = Dispatcher(
            handlers={"business_diagnose": lambda _a: {"status": "ok"}},
            audit_hook=bad_audit)
        result = call(d, "business_diagnose", {})
        self.assertTrue(result["isError"])
        self.assertEqual(result["structuredContent"]["code"], "audit_failed")


class StrictJsonTest(unittest.TestCase):
    def test_rejects_constants_and_duplicate_keys(self):
        for text in ['{"a": NaN}', '{"a": Infinity}', '{"a": 1, "a": 2}']:
            with self.assertRaises(ValueError, msg=text):
                parse_strict_json(text)
        self.assertEqual(parse_strict_json('{"a": 1}'), {"a": 1})


if __name__ == "__main__":
    unittest.main()
