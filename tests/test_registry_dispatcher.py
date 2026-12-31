import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.dispatcher import Dispatcher
from rusaai_bi_mcp.registry import P0_NAMES, P0_TOOLS

EXPECTED_P0 = (
    "business_context_get",
    "business_diagnose",
    "business_model_analyze",
    "strategic_environment_analyze",
    "kpi_analyze",
    "financial_performance_analyze",
    "investment_npv_calculate",
    "market_research_synthesize",
    "operational_efficiency_analyze",
    "risk_assess",
    "investment_business_case_create",
    "executive_decision_brief",
)


class RegistryTest(unittest.TestCase):
    def test_exactly_12_p0_in_prd_order(self):
        self.assertEqual(P0_NAMES, EXPECTED_P0)
        self.assertEqual(len(set(P0_NAMES)), 12)

    def test_every_tool_has_schema_and_description(self):
        for tool in P0_TOOLS:
            self.assertTrue(tool.description)
            self.assertEqual(tool.input_schema["type"], "object")
            self.assertFalse(tool.input_schema["additionalProperties"])


class DispatcherTest(unittest.TestCase):
    def setUp(self):
        self.dispatcher = Dispatcher(
            handlers={"investment_npv_calculate": lambda args: {"npv": 1.0, "echo": args}}
        )

    def test_discover_2026_07_28_shape(self):
        resp = self.dispatcher.handle({"id": 1, "method": "server/discover"})
        result = resp["result"]
        self.assertEqual(result["supportedVersions"], ["2026-07-28"])
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual(result["cacheScope"], "private")
        self.assertIn("tools", result["capabilities"])

    def test_tools_list_deterministic(self):
        resp = self.dispatcher.handle({"id": 2, "method": "tools/list"})
        names = [t["name"] for t in resp["result"]["tools"]]
        self.assertEqual(tuple(names), EXPECTED_P0 + ("search_dissertations", "get_dissertation", "list_research_domains", "inspect_source_rights", "search_evidence", "audit_promotion_predictability", "calculate_promotion_habit_risk", "evaluate_same_day_trigger", "map_ocean_to_funnel", "design_ab_test", "evaluate_ab_test", "calculate_incremental_lift", "validate_marketing_compliance", "register_experiment_plan", "check_evaluation_allowed", "adjust_multiple_testing") + (
            "cohort_retention_analyze", "customer_lifetime_value_estimate",
            "price_elasticity_estimate", "churn_risk_score",
            "inventory_demand_forecast", "ad_budget_allocate",
            "funnel_attribution_analyze", "sales_anomaly_detect",
            "scenario_monte_carlo_simulate", "break_even_sensitivity_analyze",
            "sales_customer_search", "sales_customer_360", "sales_lead_create",
            "sales_lead_qualify", "sales_lead_assign", "sales_opportunity_create",
            "sales_opportunity_update", "sales_pipeline_report", "sales_activity_log",
            "sales_followup_queue", "sales_followup_draft", "sales_next_best_action",
            "sales_quote_draft", "sales_quote_validate", "sales_quote_request_approval",
            "sales_order_import", "sales_order_reconcile", "sales_forecast",
            "sales_performance_report", "sales_margin_report",
            "marketing_normalize_insights", "marketing_audit_utm",
            "marketing_detect_creative_fatigue", "marketing_calculate_cac_ltv_payback", "marketing_list_connectors", "marketing_connector_status",
            "paid_ads_normalize", "paid_ads_calculate_metrics", "paid_ads_budget_pacing",
            "paid_ads_validate_draft", "paid_ads_detect_spend_anomaly",
            "market_trends", "product_rank", "distribution_validate", "conversion_compare",
            "reconcile_orders", "calculate_profit", "evidence_graph",
        ))

    def test_call_implemented_tool(self):
        resp = self.dispatcher.handle(
            {"id": 3, "method": "tools/call", "params": {"name": "investment_npv_calculate", "arguments": {"x": 1}}}
        )
        self.assertEqual(resp["result"]["structuredContent"]["npv"], 1.0)

    def test_call_unimplemented_tool_is_explicit(self):
        resp = self.dispatcher.handle(
            {"id": 4, "method": "tools/call", "params": {"name": "kpi_analyze", "arguments": {}}}
        )
        self.assertEqual(resp["result"]["structuredContent"]["code"], "tool_not_implemented")

    def test_unknown_tool_and_method(self):
        resp = self.dispatcher.handle(
            {"id": 5, "method": "tools/call", "params": {"name": "tidak_ada", "arguments": {}}}
        )
        self.assertEqual(resp["error"]["data"]["code"], "unknown_tool")
        resp = self.dispatcher.handle({"id": 6, "method": "aneh"})
        self.assertEqual(resp["error"]["code"], -32601)

    def test_handler_outside_catalog_rejected(self):
        with self.assertRaises(ValueError):
            Dispatcher(handlers={"tool_liar": lambda args: {}})


if __name__ == "__main__":
    unittest.main()
