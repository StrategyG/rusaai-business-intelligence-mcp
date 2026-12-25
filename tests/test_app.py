import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.app import build_dispatcher


def call(dispatcher, name, arguments):
    return dispatcher.handle(
        {"id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    )


class AppTest(unittest.TestCase):
    def setUp(self):
        self.dispatcher = build_dispatcher()

    def test_two_tools_implemented(self):
        self.assertEqual(
            self.dispatcher.implemented(),
            ("business_context_get", "kpi_analyze", "investment_npv_calculate",
             "search_dissertations", "get_dissertation", "list_research_domains",
             "inspect_source_rights"),
        )

    def test_npv_golden_via_dispatcher(self):
        # -1000 + 600/1.1 + 600/1.21 = -1000 + 545.4545.. + 495.8677.. = 41.32
        resp = call(
            self.dispatcher,
            "investment_npv_calculate",
            {"currency": "IDR", "periods": 2, "cash_flows": [-1000, 600, 600], "discount_rate": 0.1},
        )
        self.assertEqual(resp["result"]["structuredContent"]["npv"], 41.32)

    def test_npv_invalid_rejected(self):
        resp = call(
            self.dispatcher,
            "investment_npv_calculate",
            {"currency": "IDR", "periods": 2, "cash_flows": [-1000, 600], "discount_rate": 0.1},
        )
        self.assertEqual(resp["result"]["structuredContent"]["code"], "invalid_params")

    def test_context_requires_tenant(self):
        resp = call(self.dispatcher, "business_context_get", {"tenant_id": "  "})
        self.assertEqual(resp["result"]["structuredContent"]["code"], "invalid_params")

    def test_context_honest_limitations(self):
        resp = call(
            self.dispatcher,
            "business_context_get",
            {"tenant_id": "koperasi-01", "actor_id": "bendahara", "unit": "keuangan"},
        )
        output = resp["result"]["structuredContent"]
        self.assertEqual(output["tenant_id"], "koperasi-01")
        self.assertEqual(output["freshness"], "not_connected")
        self.assertTrue(output["limitations"])


if __name__ == "__main__":
    unittest.main()
