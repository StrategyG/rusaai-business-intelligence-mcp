import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rusaai_bi_mcp.app import build_dispatcher


class SellerTest(unittest.TestCase):
    def check_tool(self, name, args, expected, thin, invalid):
        dispatcher = build_dispatcher()

        def call(data):
            return dispatcher.handle(
                {
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": data},
                }
            )["result"]["structuredContent"]

        result = call(args)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result, call(args))
        for key, value in expected.items():
            if isinstance(value, float):
                self.assertAlmostEqual(result[key], value)
            else:
                self.assertEqual(result[key], value)
        for data in [{}, args | thin]:
            self.assertEqual(call(data)["status"], "needs_evidence")
        for patch in [invalid, dict(tenant_id="another")] + [
            {next(iter(args)): x} for x in (True, float("inf"), float("nan"), -1)
        ]:
            with self.subTest(patch=patch):
                self.assertEqual(call(args | patch)["code"], "invalid_params")

    def test_cohort(self):
        self.check_tool(
            "cohort_retention_analyze",
            dict(cohorts=[dict(size=8, returning=[4, 2]), dict(size=2, returning=[0])]),
            dict(
                months=[
                    dict(month=1, eligible=10, returning=4, retention=0.4),
                    dict(month=2, eligible=8, returning=2, retention=0.25),
                ]
            ),
            dict(cohorts=[]),
            dict(cohorts=[dict(size=1, returning=[2])]),
        )

    def test_clv(self):
        self.check_tool(
            "customer_lifetime_value_estimate",
            dict(
                customers=10,
                revenue=5000,
                variable_cost=3000,
                observed_months=2,
                lifetime_months=6,
                cac=80,
            ),
            dict(net_clv=520),
            dict(customers=1),
            dict(variable_cost=-1),
        )

    def test_price(self):
        self.check_tool(
            "price_elasticity_estimate",
            dict(observations=[dict(price=p, units=80 // p) for p in [1, 2, 4, 8]]),
            dict(elasticity=-1.0, r_squared=1.0),
            dict(observations=[dict(price=2, units=5)] * 5),
            dict(observations=[dict(price=0, units=1)]),
        )

    def test_churn(self):
        self.check_tool(
            "churn_risk_score",
            dict(gaps_days=[3, 5, 7, 9, 11], days_since_order=9),
            dict(score=60),
            dict(gaps_days=[2]),
            dict(gaps_days=[True]),
        )

    def test_inventory(self):
        self.check_tool(
            "inventory_demand_forecast",
            dict(daily_units=list(range(1, 15)), lead_days=2, on_hand=3, in_transit=2),
            dict(lead_demand=10, order_units=5),
            dict(daily_units=[1]),
            dict(daily_units=[-2]),
        )

    def test_ads(self):
        self.check_tool(
            "ad_budget_allocate",
            dict(
                budget=100,
                channels=[
                    dict(spend=10, contribution_before_ads=v, cap=60)
                    for v in [15, 30, 8]
                ],
            ),
            dict(allocations=[40, 60, 0], unspent=0),
            dict(channels=[]),
            dict(channels=[dict(spend=0, contribution_before_ads=1, cap=5)]),
        )

    def test_funnel(self):
        self.check_tool(
            "funnel_attribution_analyze",
            dict(
                channels=[
                    dict(visits=10, carts=4, orders=2),
                    dict(visits=2, carts=0, orders=0),
                ]
            ),
            dict(
                channels=[
                    dict(order_share=1, cart_rate=0.4, checkout_rate=0.5, lost_carts=2),
                    dict(order_share=0, cart_rate=0, checkout_rate=None, lost_carts=0),
                ]
            ),
            dict(channels=[]),
            dict(channels=[dict(visits=2, carts=3, orders=1)]),
        )

    def test_anomaly(self):
        self.check_tool(
            "sales_anomaly_detect",
            dict(history=list(range(7)), current=20),
            dict(anomaly=True, baseline=3, modified_z=5.733162875),
            dict(history=[1] * 7),
            dict(history=[float("nan")]),
        )

    def test_simulation(self):
        self.check_tool(
            "scenario_monte_carlo_simulate",
            dict(daily_units=[1, 2] * 7, days=1, price=10, unit_cost=3, fixed_cost=9),
            dict(seed=42, p05=-2, p95=5, trials=2000),
            dict(daily_units=[1] * 14),
            dict(days=91),
        )

    def test_break_even(self):
        self.check_tool(
            "break_even_sensitivity_analyze",
            dict(
                fixed_cost=101,
                scenarios=[dict(price=15, unit_cost=5), dict(price=5, unit_cost=6)],
            ),
            dict(scenarios=[dict(margin=10, units=11), dict(margin=-1, units=None)]),
            dict(scenarios=[]),
            dict(scenarios=[dict(price=1, unit_cost=-1)]),
        )
