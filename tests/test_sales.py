import os, sys, sqlite3, tempfile, unittest
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.sales import today, SALES


class SalesTest(unittest.TestCase):
    def setUp(self):
        self.path = self.enterContext(tempfile.TemporaryDirectory()) + "/sales.db"
        self.enterContext(patch.dict(os.environ, RUSA_BI_SALES_DB=self.path))
        self.d = build_dispatcher("A", actor_id="agent")
        self.lead = dict(lead_id="Lead", account_id="Acct", profile="Direct B2B")
        self.order = dict(
            order_id="Order",
            account_id="Acct",
            amount=100,
            cost=60,
            sold_on=(today() - timedelta(days=1)).isoformat(),
        )
        self.call("lead_create", **self.lead)

    def call(self, name, fail=False, **args):
        r = self.d.handle(
            dict(method="tools/call", params=dict(name="sales_" + name, arguments=args))
        )["result"]
        self.assertEqual(r["isError"], fail, r)
        payload = r["structuredContent"]
        self.assertNotEqual(payload.get("code"), "internal_error")
        return payload

    def opp(self):
        self.call("lead_qualify", lead_id="Lead", decision="qualified")
        return self.call("opportunity_create", lead_id="Lead", amount=100)["id"]

    def quote(self, key):
        return self.call("quote_draft", opportunity_id=key, qty=2, price=50, sku="Sku")[
            "quote_id"
        ]

    def activity(self):
        return self.call("activity_log", lead_id="Lead", kind="call", due="2026-02-01")[
            "followup_id"
        ]

    def test_catalog(self):
        self.assertEqual(len(SALES), 20)
        self.assertEqual(len(set(self.d.implemented())), 62)

    def test_search(self):
        self.assertEqual(
            self.call("customer_search", query="Ac")["accounts"],
            [dict(id="Acct", profile="Direct B2B")],
        )

    def test_360(self):
        self.opp()
        self.assertEqual(
            self.call("customer_360", account_id="Acct")["opportunities"][0]["amount"],
            100,
        )

    def test_lead(self):
        self.assertTrue(self.call("lead_create", **self.lead)["duplicate"])
        self.call("lead_create", True, **(self.lead | dict(account_id="Other")))
        self.assertFalse(self.call("customer_search", query="Other")["accounts"])

    def test_profiles(self):
        for i, p in enumerate(["B2C", "Marketplace Seller"]):
            self.call("lead_create", account_id=f"A{i}", lead_id=f"L{i}", profile=p)
        self.call(
            "lead_create",
            True,
            **(self.lead | dict(profile="other", account_id="X", lead_id="X")),
        )

    def test_qualify(self):
        self.assertEqual(
            self.call("lead_qualify", lead_id="Lead", decision="disqualified")[
                "qualified"
            ],
            0,
        )

    def test_assign(self):
        self.assertEqual(
            self.call("lead_assign", lead_id="Lead", owner="Rep")["owner"], "Rep"
        )

    def test_opportunity(self):
        self.assertEqual(
            self.call("opportunity_create", lead_id="Lead", amount=50)["status"],
            "needs_evidence",
        )
        self.assertTrue(self.opp())

    def test_version(self):
        args = dict(opportunity_id=self.opp(), version=1, amount=120, stage="proposal")
        self.assertEqual(self.call("opportunity_update", **args)["version"], 2)
        self.assertEqual(
            self.call("opportunity_update", True, **args)["message"], "version_conflict"
        )

    def test_pipeline(self):
        self.opp()
        self.assertEqual(
            self.call("pipeline_report")["stages"],
            [dict(n=1, amount=100, stage="open")],
        )

    def test_activity(self):
        self.call(
            "activity_log", True, lead_id="Lead", kind="meeting", due="2026-02-30"
        )
        self.assertTrue(self.activity())

    def test_queue(self):
        key = self.activity()
        self.assertFalse(self.call("followup_queue", through="2026-01-31")["items"])
        self.assertEqual(
            self.call("followup_queue", through="2026-02-01")["items"][0]["id"], key
        )

    def test_draft(self):
        key = self.activity()
        self.assertIs(self.call("followup_draft", followup_id=key)["execute"], False)
        self.call("followup_draft", True, followup_id=key, execute=True)

    def test_action(self):
        self.call("lead_assign", lead_id="Lead", owner="Rep")
        self.opp()
        self.assertEqual(
            self.call("next_best_action", lead_id="Lead")["status"], "needs_evidence"
        )
        self.assertEqual(
            self.activity(), self.call("next_best_action", lead_id="Lead")["id"]
        )

    def test_quote(self):
        self.assertEqual(
            self.call("quote_validate", quote_id=self.quote(self.opp()))["total"], 100
        )

    def test_validate(self):
        key = self.opp()
        q = self.quote(key)
        self.call(
            "opportunity_update",
            opportunity_id=key,
            version=1,
            stage="proposal",
            amount=100,
        )
        self.assertFalse(self.call("quote_validate", quote_id=q)["valid"])
        self.call("quote_request_approval", True, quote_id=q)

    def test_replay(self):
        q = self.quote(self.opp())
        self.assertEqual(
            self.call("quote_request_approval", quote_id=q)["state"], "pending"
        )
        self.d = build_dispatcher("A")
        self.call("quote_request_approval", True, quote_id=q)

    def test_concurrent_import(self):
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(
                sum(
                    pool.map(
                        lambda _: self.call("order_import", **self.order)["duplicate"],
                        range(4),
                    )
                ),
                3,
            )
        self.call("order_import", True, **(self.order | dict(cost=1)))
        self.assertEqual(self.call("performance_report")["orders"], 1)

    def test_reconcile(self):
        self.call("order_import", **self.order)
        self.assertEqual(
            self.call("order_reconcile", order_id="Order", expected_amount=90)[
                "difference"
            ],
            10,
        )

    def test_forecast(self):
        for i in range(1, 15):
            self.call(
                "order_import",
                **(
                    self.order
                    | dict(
                        order_id=f"O{i}",
                        sold_on=(today() - timedelta(days=i)).isoformat(),
                    )
                ),
            )
            if i == 13:
                self.assertEqual(self.call("forecast")["mode"], "BASELINE_ONLY")
        self.assertEqual(self.call("forecast")["next_week"], [1] * 7)

    def test_performance(self):
        self.call("order_import", **self.order)
        self.assertEqual(self.call("performance_report")["revenue"], 100)

    def test_margin(self):
        self.assertEqual(self.call("margin_report")["status"], "needs_evidence")
        self.call("order_import", **self.order)
        self.assertEqual(self.call("margin_report")["margin"], 40)

    def test_tenant(self):
        q = self.quote(self.opp())
        self.call("order_import", **self.order)
        self.d = build_dispatcher("B")
        self.assertFalse(self.call("customer_search", query="Acct")["accounts"])
        self.assertFalse(self.call("pipeline_report")["stages"])
        self.call("quote_request_approval", True, quote_id=q)
        self.call("customer_360", True, account_id="Acct")
        self.call("lead_assign", True, lead_id="Lead", owner="Rep")
        self.call("customer_search", True, query="Acct", tenant_id="A")
        self.assertFalse(self.call("lead_create", **self.lead)["duplicate"])
        self.assertFalse(self.call("order_import", **self.order)["duplicate"])
        self.d = build_dispatcher()
        self.call("pipeline_report", True)

    def test_audit(self):
        self.call("lead_create", True, **self.lead, email="private@example.org")
        self.call("order_import", True, **(self.order | dict(amount=True)))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(
                db.execute(
                    "SELECT actor,status FROM sales_audit ORDER BY rowid"
                ).fetchall(),
                [("agent", "ok"), ("agent", "rejected"), ("agent", "rejected")],
            )
            self.assertNotIn("private@", str(list(db.iterdump())))
