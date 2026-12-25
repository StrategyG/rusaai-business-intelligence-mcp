"""Unit test untuk modul analysis_tools.py menggunakan unittest stdlib."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import json
import math
import unittest
from typing import Any

from rusaai_bi_mcp.analysis_tools import (
    FIVE_FORCES_FACTORS,
    PESTEL_FACTORS,
    business_diagnose,
    business_model_analyze,
    operational_efficiency_analyze,
    risk_assess,
    strategic_environment_analyze,
)


class AnalysisToolsTestCase(unittest.TestCase):
    """Pengujian jalur tanpa evidence, dengan evidence, dan validasi input."""

    def _assert_valid_mcp_result(self, result: dict[str, Any]) -> None:
        """Memastikan hasil berupa dict JSON-serializable dengan field status."""
        self.assertIsInstance(result, dict)
        self.assertIn("status", result)
        self.assertIsInstance(result["status"], str)
        serialized = json.dumps(result)
        self.assertIsInstance(serialized, str)

    # --- business_diagnose ---

    def test_business_diagnose_without_evidence(self) -> None:
        result = business_diagnose(
            {
                "question": "Mengapa margin turun?",
                "period": "2026-Q3",
            }
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "needs_evidence")
        self.assertEqual(result["question"], "Mengapa margin turun?")
        self.assertEqual(result["period"], "2026-Q3")
        self.assertIsNone(result["objective"])
        self.assertEqual(result["facts"], [])
        self.assertEqual(
            result["hypotheses"],
            [{"statement": "penyebab belum terbukti", "evidence_refs": []}],
        )
        self.assertEqual(
            result["data_gaps"],
            ["dataset operasional periode 2026-Q3", "definisi KPI terkait"],
        )
        self.assertTrue(len(result["next_steps"]) > 0)

    def test_business_diagnose_with_evidence(self) -> None:
        result = business_diagnose(
            {
                "question": "Mengapa konversi turun?",
                "period": "2026-11",
                "objective": "Menjaga konversi minimal 3%",
                "evidence_refs": ["s3://reports/conv-2026-11.csv", "doc:kpi-v2"],
            }
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "evidence_linked")
        self.assertEqual(result["objective"], "Menjaga konversi minimal 3%")
        self.assertEqual(
            result["facts"],
            [
                {
                    "statement": "evidence terlampir",
                    "evidence_refs": ["s3://reports/conv-2026-11.csv", "doc:kpi-v2"],
                }
            ],
        )
        self.assertEqual(
            result["hypotheses"],
            [{"statement": "penyebab belum terbukti", "evidence_refs": []}],
        )
        self.assertEqual(result["data_gaps"], [])

    def test_business_diagnose_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            business_diagnose("bukan-dict")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            business_diagnose({"period": "2026-Q3"})
        with self.assertRaises(ValueError):
            business_diagnose({"question": "   ", "period": "2026-Q3"})
        with self.assertRaises(ValueError):
            business_diagnose({"question": "Valid", "period": ""})
        with self.assertRaises(ValueError):
            business_diagnose(
                {
                    "question": "Valid",
                    "period": "2026-Q3",
                    "evidence_refs": "harus-list",
                }
            )
        with self.assertRaises(ValueError):
            business_diagnose(
                {
                    "question": "Valid",
                    "period": "2026-Q3",
                    "evidence_refs": ["ok", ""],
                }
            )

    # --- business_model_analyze ---

    def test_business_model_analyze_without_evidence(self) -> None:
        result = business_model_analyze(
            {"elements": ["Value Proposition", "Revenue Streams"]}
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "needs_evidence")
        self.assertEqual(
            result["elements"],
            [
                {
                    "element": "Value Proposition",
                    "evidence_status": "unknown",
                    "evidence_refs": [],
                },
                {
                    "element": "Revenue Streams",
                    "evidence_status": "unknown",
                    "evidence_refs": [],
                },
            ],
        )
        self.assertEqual(len(result["gaps"]), 2)

    def test_business_model_analyze_with_evidence_list_and_partial_map(self) -> None:
        full_result = business_model_analyze(
            {
                "elements": ["Channels", "Cost Structure"],
                "evidence_refs": ["doc:bmc-audit-2026"],
            }
        )
        self._assert_valid_mcp_result(full_result)
        self.assertEqual(full_result["status"], "evidence_linked")
        self.assertEqual(full_result["gaps"], [])
        self.assertTrue(
            all(
                item["evidence_status"] == "evidence_linked"
                for item in full_result["elements"]
            )
        )

        partial_result = business_model_analyze(
            {
                "elements": ["Channels", "Cost Structure"],
                "evidence_refs": {"Channels": ["doc:channel-log"]},
            }
        )
        self._assert_valid_mcp_result(partial_result)
        self.assertEqual(partial_result["status"], "needs_evidence")
        self.assertEqual(partial_result["elements"][0]["evidence_status"], "evidence_linked")
        self.assertEqual(partial_result["elements"][1]["evidence_status"], "unknown")
        self.assertEqual(len(partial_result["gaps"]), 1)

    def test_business_model_analyze_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            business_model_analyze({})
        with self.assertRaises(ValueError):
            business_model_analyze({"elements": []})
        with self.assertRaises(ValueError):
            business_model_analyze({"elements": ["Valid", "   "]})
        with self.assertRaises(ValueError):
            business_model_analyze({"elements": ["Valid"], "evidence_refs": 123})
        with self.assertRaises(ValueError):
            business_model_analyze(
                {"elements": ["Valid"], "evidence_refs": {"Valid": [""]}}
            )

    # --- strategic_environment_analyze ---

    def test_strategic_environment_analyze_without_evidence(self) -> None:
        result = strategic_environment_analyze(
            {
                "industry": "E-Commerce",
                "market": "Indonesia",
            }
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "needs_evidence")
        self.assertIsNone(result["as_of"])
        self.assertEqual(len(result["pestel"]), 6)
        self.assertEqual(len(result["five_forces"]), 5)
        self.assertEqual(
            [item["factor"] for item in result["pestel"]],
            list(PESTEL_FACTORS),
        )
        self.assertEqual(
            [item["factor"] for item in result["five_forces"]],
            list(FIVE_FORCES_FACTORS),
        )
        for item in result["pestel"] + result["five_forces"]:
            self.assertEqual(item["assessment"], "unknown")
            self.assertIsNone(item["source_date"])

    def test_strategic_environment_analyze_with_evidence(self) -> None:
        result = strategic_environment_analyze(
            {
                "industry": "E-Commerce",
                "market": "Indonesia",
                "as_of": "2026-12-01",
                "evidence_refs": ["report:bps-2026", "report:market-q4"],
            }
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "evidence_linked")
        self.assertEqual(result["as_of"], "2026-12-01")
        self.assertEqual(
            result["evidence_refs"],
            ["report:bps-2026", "report:market-q4"],
        )
        for item in result["pestel"] + result["five_forces"]:
            self.assertEqual(item["assessment"], "unknown")
            self.assertEqual(item["source_date"], "2026-12-01")

    def test_strategic_environment_analyze_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            strategic_environment_analyze({"industry": "Retail"})
        with self.assertRaises(ValueError):
            strategic_environment_analyze({"industry": "", "market": "Indonesia"})
        with self.assertRaises(ValueError):
            strategic_environment_analyze(
                {"industry": "Retail", "market": "Indonesia", "as_of": 2026}
            )
        with self.assertRaises(ValueError):
            strategic_environment_analyze(
                {
                    "industry": "Retail",
                    "market": "Indonesia",
                    "evidence_refs": ["valid", ""],
                }
            )

    # --- operational_efficiency_analyze ---

    def test_operational_efficiency_analyze_without_metrics(self) -> None:
        result = operational_efficiency_analyze(
            {"process_id": "PROC-01", "period": "2026-12"}
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "needs_evidence")
        self.assertIsNone(result["summary"])
        self.assertTrue(len(result["data_gaps"]) > 0)

        empty_result = operational_efficiency_analyze(
            {"process_id": "PROC-01", "period": "2026-12", "metrics": {}}
        )
        self.assertEqual(empty_result["status"], "needs_evidence")

    def test_operational_efficiency_analyze_with_metrics(self) -> None:
        result = operational_efficiency_analyze(
            {
                "process_id": "PROC-01",
                "period": "2026-12",
                "metrics": {"step_b": 0.2, "step_a": 0.1, "step_c": 0.6},
            }
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "computed_from_input")
        self.assertEqual(list(result["metrics"].keys()), ["step_a", "step_b", "step_c"])
        self.assertEqual(result["summary"]["count"], 3)
        self.assertEqual(result["summary"]["total"], 0.9)
        self.assertEqual(result["summary"]["mean"], 0.3)
        self.assertEqual(result["summary"]["max"], 0.6)
        self.assertEqual(result["summary"]["min"], 0.1)
        self.assertIn("belum tervalidasi", result["caveat"].lower())

    def test_operational_efficiency_analyze_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            operational_efficiency_analyze({"period": "2026-12"})
        with self.assertRaises(ValueError):
            operational_efficiency_analyze(
                {"process_id": "PROC-01", "period": "2026-12", "metrics": [1, 2]}
            )
        with self.assertRaises(ValueError):
            operational_efficiency_analyze(
                {
                    "process_id": "PROC-01",
                    "period": "2026-12",
                    "metrics": {"flag": True},
                }
            )
        with self.assertRaises(ValueError):
            operational_efficiency_analyze(
                {
                    "process_id": "PROC-01",
                    "period": "2026-12",
                    "metrics": {"nan_val": math.nan},
                }
            )
        with self.assertRaises(ValueError):
            operational_efficiency_analyze(
                {
                    "process_id": "PROC-01",
                    "period": "2026-12",
                    "metrics": {" a ": 1, "a": 2},
                }
            )

    # --- risk_assess ---

    def test_risk_assess_without_risks(self) -> None:
        result = risk_assess({"objective": "Keberlanjutan pasokan bahan baku"})
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "needs_evidence")
        self.assertEqual(result["risks"], [])
        self.assertTrue(len(result["data_gaps"]) > 0)

        empty_result = risk_assess(
            {"objective": "Keberlanjutan pasokan bahan baku", "risks": []}
        )
        self.assertEqual(empty_result["status"], "needs_evidence")

    def test_risk_assess_with_risks_scoring_and_sorting(self) -> None:
        result = risk_assess(
            {
                "objective": "Peluncuran lini produk",
                "risks": [
                    {"name": "LowBoundary", "likelihood": 1, "impact": 4},
                    {"name": "MediumLowBoundary", "likelihood": 1, "impact": 5},
                    {"name": "BetaTie", "likelihood": 2, "impact": 5},
                    {"name": "AlphaTie", "likelihood": 5, "impact": 2},
                    {"name": "HighBoundary", "likelihood": 3, "impact": 4},
                    {"name": "MaxRisk", "likelihood": 5, "impact": 5},
                ],
            }
        )
        self._assert_valid_mcp_result(result)
        self.assertEqual(result["status"], "computed_from_input")
        self.assertEqual(
            [(r["name"], r["score"], r["level"]) for r in result["risks"]],
            [
                ("MaxRisk", 25, "high"),
                ("HighBoundary", 12, "high"),
                ("AlphaTie", 10, "medium"),
                ("BetaTie", 10, "medium"),
                ("MediumLowBoundary", 5, "medium"),
                ("LowBoundary", 4, "low"),
            ],
        )

    def test_risk_assess_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            risk_assess({})
        with self.assertRaises(ValueError):
            risk_assess({"objective": "Valid", "risks": "bukan-list"})
        with self.assertRaises(ValueError):
            risk_assess({"objective": "Valid", "risks": ["bukan-dict"]})
        with self.assertRaises(ValueError):
            risk_assess(
                {
                    "objective": "Valid",
                    "risks": [{"name": "", "likelihood": 2, "impact": 2}],
                }
            )
        with self.assertRaises(ValueError):
            risk_assess(
                {
                    "objective": "Valid",
                    "risks": [{"name": "R1", "likelihood": 0, "impact": 3}],
                }
            )
        with self.assertRaises(ValueError):
            risk_assess(
                {
                    "objective": "Valid",
                    "risks": [{"name": "R1", "likelihood": 3, "impact": 6}],
                }
            )
        with self.assertRaises(ValueError):
            risk_assess(
                {
                    "objective": "Valid",
                    "risks": [{"name": "R1", "likelihood": True, "impact": 3}],
                }
            )
        with self.assertRaises(ValueError):
            risk_assess(
                {
                    "objective": "Valid",
                    "risks": [{"name": "R1", "likelihood": 2.5, "impact": 3}],
                }
            )


if __name__ == "__main__":
    unittest.main()