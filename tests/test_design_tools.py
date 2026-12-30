import json
import os
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.design_tools import (
    calculate_profit, conversion_compare, distribution_validate, evidence_graph,
    market_trends, product_rank, reconcile_orders,
)
from rusaai_bi_mcp.registry import DESIGN_TOOLS


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_DESIGNS = """
market_snapshot market_trends market_gap product_passport product_rank product_compare
competitor_snapshot competitor_benchmark competitor_gaps audience_segments audience_fit audience_brief
content_brief content_variants content_qc distribution_plan distribution_validate distribution_record_manual
funnel_report conversion_diagnose conversion_compare performance_score performance_baseline performance_validate
ingest_report reconcile_orders attribution_report calculate_profit profit_scenario profit_break_even
screen_integrity integrity_case review_integrity plan_experiment evaluate_experiment recommend_action
learning_train learning_compare learning_promote evidence_search evidence_verify evidence_graph
policy_check approval_status audit_query save_checkpoint restore_checkpoint job_status
""".split()
EXAMPLES = {
    "market_trends": {"metric": "orders", "unit": "orders", "rows": [
        {"period": "2026-12", "value": 10}, {"period": "2027-01", "value": 12},
    ]},
    "product_rank": {"metric": "margin", "unit": "IDR", "direction": "descending", "rows": [
        {"product_id": "a", "value": 8}, {"product_id": "b", "value": 10},
    ]},
    "distribution_validate": {"rows": [
        {"item_id": "p1", "channel": "email", "send_at": "2026-12-01T09:00Z"},
    ]},
    "conversion_compare": {
        "baseline": {"label": "nov", "visits": 100, "conversions": 10},
        "comparison": {"label": "dec", "visits": 100, "conversions": 12},
    },
    "reconcile_orders": {
        "reported": [{"order_id": "a", "amount_idr": 100, "status": "settled"}],
        "ledger": [{"order_id": "a", "amount_idr": 95, "status": "settled"}],
    },
    "calculate_profit": {"revenue_idr": 100, "refunds_idr": 10, "cogs_idr": 30,
                         "fees_idr": 5, "ads_idr": 5, "fixed_costs_idr": 20},
    "evidence_graph": {"claim_ids": ["c1"], "evidence_ids": ["e1"],
                       "links": [{"claim_id": "c1", "evidence_id": "e1"}]},
}


class DesignToolsTest(unittest.TestCase):
    def test_mapping_accounts_for_each_design_and_known_baseline_references(self):
        document = (ROOT / "docs" / "mapping-48-tools.md").read_text(encoding="utf-8")
        rows = [line.split("|")[1:-1] for line in document.splitlines()
                if line.startswith("| ") and line.split("|")[1].strip().isdigit()]
        self.assertEqual([row[1].strip(" `") for row in rows], EXPECTED_DESIGNS)
        self.assertEqual([int(row[0]) for row in rows], list(range(1, 49)))
        counts = Counter(row[2].strip() for row in rows)
        self.assertEqual(counts, {"Penuh": 4, "Sebagian": 22, "Celah": 22})
        self.assertIn("4 penuh, 22 sebagian, 22 celah = 48", document)
        baseline = set(build_dispatcher().implemented()) - {tool.name for tool in DESIGN_TOOLS}
        self.assertEqual(len(baseline), 69)
        for row in rows:
            self.assertEqual(len(row), 6)
            refs = row[3].split("`")[1::2]
            self.assertTrue(set(refs) <= baseline, row)
            if not refs:
                self.assertEqual(row[3].strip(), "Tidak ada")
            self.assertIn(".py::", row[4])
        implemented = {row[1].strip(" `") for row in rows
                       if row[5].strip() != "Gunakan tool aktif."
                       and not row[5].strip().startswith("Tetap terbuka.")}
        self.assertEqual(implemented, {tool.name for tool in DESIGN_TOOLS})

    def test_market_trend_sorts_and_compares_consecutive_months(self):
        args = EXAMPLES["market_trends"]
        result = market_trends({**args, "rows": args["rows"][::-1]})
        comparison = result["comparisons"][0]
        self.assertEqual((comparison["absolute_change"], comparison["relative_change"]),
                         (2, "0.200000"))
        result = market_trends({**args, "rows": [{**args["rows"][0], "value": 0}, args["rows"][1]]})
        self.assertIsNone(result["comparisons"][0]["relative_change"])
        self.assertEqual(result["comparisons"][0]["relative_change_status"], "needs_evidence")
        result = market_trends({**args, "rows": [args["rows"][0], {"period": "2027-02", "value": 1}]})
        self.assertEqual(result["status"], "needs_evidence")

    def test_product_rank_ties_and_missing_values(self):
        args = EXAMPLES["product_rank"]
        result = product_rank({**args, "rows": args["rows"] + [{"product_id": "c", "value": 10}]})
        self.assertEqual([(row["product_id"], row["rank"]) for row in result["ranking"]],
                         [("b", 1), ("c", 1), ("a", 2)])
        self.assertEqual(product_rank({**args, "rows": args["rows"] + [{"product_id": "c"}]})["status"],
                         "needs_evidence")

    def test_distribution_collision_and_invalid_calendar_date(self):
        row = EXAMPLES["distribution_validate"]["rows"][0]
        result = distribution_validate({"rows": [row, {**row, "channel": "EMAIL"}]})
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(Counter(item["code"] for item in result["issues"]),
                         {"duplicate_item_id": 2, "channel_slot_collision": 2})
        self.assertFalse(result["external_action_performed"])
        self.assertEqual(distribution_validate({"rows": [
            {**row, "send_at": "2026-02-30T09:00Z"},
        ]})["status"], "needs_evidence")

    def test_conversion_compare_no_inference_or_zero_denominator(self):
        args = EXAMPLES["conversion_compare"]
        result = conversion_compare(args)
        self.assertEqual(result["change_percentage_points"], "2.000000")
        self.assertEqual(result["inference"], "descriptive_only")
        for row in ({"visits": 0}, {"visits": 5, "conversions": 6}):
            self.assertEqual(conversion_compare({**args, "baseline": {**args["baseline"], **row}})["status"],
                             "needs_evidence")

    def test_reconcile_orders_detects_missing_rows_mismatches_and_duplicates(self):
        args = EXAMPLES["reconcile_orders"]
        original = args["ledger"][0]
        result = reconcile_orders({
            **args, "ledger": [{**original, "status": "returned"}, {**original, "order_id": "b"}],
        })
        self.assertEqual([row["differences"] for row in result["orders"]],
                         [["amount_idr", "status"], ["missing_reported"]])
        self.assertIsNone(result["orders"][1]["reported"])
        self.assertEqual(reconcile_orders({**args, "ledger": [original, original]})["status"],
                         "needs_evidence")

    def test_profit_requires_each_cost_and_reports_negative_profit(self):
        args = EXAMPLES["calculate_profit"]
        result = calculate_profit(args)
        self.assertEqual((result["net_revenue_idr"], result["contribution_idr"],
                          result["operating_profit_idr"]), (90, 50, 30))
        self.assertEqual(calculate_profit({**args, "fixed_costs_idr": 70})["operating_profit_idr"], -20)
        invalid = calculate_profit({**args, "ads_idr": False})
        self.assertEqual(invalid, {"status": "needs_evidence", "missing_or_invalid": ["ads_idr"]})

    def test_graph_resolves_ids_without_claim_verification(self):
        args = EXAMPLES["evidence_graph"]
        result = evidence_graph({**args, "claim_ids": ["c2", "c1"], "links": args["links"] * 2})
        self.assertEqual(result["status"], "needs_evidence")
        self.assertEqual(result["claims_without_links"], ["c2"])
        self.assertEqual(result["claims"][0]["evidence_ids"], ["e1"])
        self.assertEqual(result["verification"], "references_only")
        self.assertEqual(evidence_graph({**args, "links": [
            {"claim_id": "c1", "evidence_id": "unknown"}
        ]})["status"], "needs_evidence")

    def test_all_new_tools_dispatch_and_run_via_stdio_in_read_only_mode(self):
        with patch.dict(os.environ, {"RUSA_BI_PILOT_READ_ONLY": "1"}):
            dispatcher = build_dispatcher()
        catalog = {tool["name"]: tool for tool in dispatcher.handle({"method": "tools/list"})["result"]["tools"]}
        self.assertEqual(len(catalog), 76)
        requests, expected = [], []
        for index, (name, args) in enumerate(EXAMPLES.items(), 1):
            with self.subTest(tool=name):
                self.assertTrue(catalog[name]["annotations"]["readOnlyHint"])
                request = {"jsonrpc": "2.0", "id": index, "method": "tools/call",
                           "params": {"name": name, "arguments": args}}
                response = dispatcher.handle(request)
                self.assertEqual(response, dispatcher.handle(request))
                self.assertFalse(response["result"]["isError"])
                self.assertEqual(response["result"]["structuredContent"]["status"], "ok")
                self.assertEqual(dispatcher.handle({
                    **request, "params": {"name": name, "arguments": {}},
                })["result"]["structuredContent"]["status"], "needs_evidence")
                requests.append(json.dumps(request))
                expected.append(response)
        process = subprocess.run(
            [sys.executable, "-m", "rusaai_bi_mcp"], cwd=ROOT, input="\n".join(requests) + "\n",
            env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "RUSA_BI_PILOT_READ_ONLY": "1"},
            text=True, capture_output=True, check=True, timeout=10,
        )
        self.assertEqual([json.loads(line) for line in process.stdout.splitlines()], expected)
