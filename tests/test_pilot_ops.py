import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from load_local import benchmark
from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.seller_data import run, snapshot
from rusaai_bi_mcp.serve import load_token_store
from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp import governance_tools as gov


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "datasets"
        self.file = self.base / "seller.csv"
        self.file.write_text(
            'date,amount_idr,status,unit\n2026-02-01,500,completed,shop\n"broken\n2026-02-03,70,refunded,shop\n2026-02-29,1,completed,x\n2026-02-01,-1,completed,x\n2026-02-01,1,unknown,x\n'
        )

    def call(self, tenant="a", tool="kpi_analyze", **extra):
        args = dict(period="2026-02", dataset_ref="seller.csv")
        if tool == "kpi_analyze":
            args["metric_id"] = "revenue_net_monthly"
        else:
            args["currency"] = "IDR"
        return build_dispatcher(tenant, self.root).handle(
            dict(
                id=1,
                method="tools/call",
                params=dict(name=tool, arguments=args | extra),
            )
        )["result"]["structuredContent"]

    def test_csv(self):
        report = run("import", self.root, "a", self.file)
        self.assertEqual([r["row"] for r in report["rejected"]], [3, 5, 6, 7])
        self.assertEqual(report["accepted"], 2)
        self.assertEqual(self.call()["kpi"]["value_idr"], 430)
        self.assertEqual(
            self.call(tool="financial_performance_analyze")["kpi"]["value_idr"], 430
        )

    def test_json_duplicate_keys(self):
        f = self.base / "source.json"
        row = '{"date":"2026-02-02","amount_idr":15,"status":"completed","unit":"x"}'
        f.write_text("[" + row + "," + row[:-1] + ',"amount_idr":2}]')
        report = run("import", self.root, "a", f)
        self.assertEqual(report["rejected"], [{"row": 2, "reason": "columns"}])
        self.assertEqual(self.call()["kpi"]["value_idr"], 15)

    def test_json_minimized(self):
        f = self.base / "source.json"
        row = dict(date="2026-02-02", amount_idr=23, status="completed", unit="store")
        f.write_text(
            json.dumps(
                [
                    row,
                    row | dict(tenant_id="b"),
                    row | dict(amount_idr=True),
                    row | dict(phone="private"),
                    row | dict(amount_idr=float("nan")),
                    row | dict(unit=[]),
                ]
            )
        )
        report = run("import", self.root, "a", f)
        self.assertEqual(len(report["rejected"]), 5)
        self.assertNotIn("private", str(report) + snapshot(self.root, "a").read_text())
        self.assertEqual(self.call()["kpi"]["value_idr"], 23)

    def test_isolation(self):
        run("import", self.root, "a", self.file)
        self.assertEqual(self.call("b")["status"], "needs_evidence")
        self.assertEqual(self.call(period="2026-03")["status"], "needs_evidence")
        self.assertEqual(
            self.call("b", "financial_performance_analyze", tenant_id="a")["code"],
            "cross_tenant_access_denied",
        )
        self.assertEqual(
            self.call("b", dataset_ref=snapshot(self.root, "a").name)["code"],
            "invalid_params",
        )
        with self.assertRaises(ValueError):
            run("import", self.root, "../bad", self.file)

    def test_preserve_good_snapshot(self):
        run("import", self.root, "a", self.file)
        with self.assertRaises(FileExistsError):
            run("import", self.root, "a", self.file)
        self.file.write_text("date,amount_idr,status,unit\nbad\n")
        with self.assertRaises(ValueError):
            run("import", self.root, "a", self.file, replace=True)
        self.assertEqual(self.call()["kpi"]["value_idr"], 430)

    def test_restore(self):
        report = run("import", self.root, "a", self.file)
        backup = self.base / "copy.snapshot"
        digest = run("backup", self.root, "a", backup)["sha256"]
        self.assertEqual(digest, report["sha256"])
        self.root = self.base / "new"
        with self.assertRaises(ValueError):
            run("restore", self.root, "b", backup, digest=digest)
        run("restore", self.root, "a", backup, digest=digest)
        self.assertEqual(self.call()["kpi"]["value_idr"], 430)
        backup.write_bytes(backup.read_bytes().replace(b"500", b"600"))
        with self.assertRaises(ValueError):
            run("restore", self.root, "a", backup, digest=digest, replace=True)
        self.assertEqual(self.call()["kpi"]["value_idr"], 430)

    def test_token_config(self):
        identity = dict(
            tenant_id="a", actor_id="test", scopes=["bi.read"], expires_at=2000000000
        )
        for patch_data in (
            dict(scopes="*"),
            dict(scopes=["*"]),
            dict(expires_at=None),
            dict(expires_at=float("inf")),
        ):
            self.file.write_text(json.dumps({"a" * 64: identity | patch_data}))
            with self.assertRaises(ValueError):
                load_token_store(self.file)
        with self.assertRaises(TypeError):
            TokenStore({"a" * 64: AuthIdentity("a", "test", (), float("nan"))})

    def test_plan_scope(self):
        args = dict(
            hypothesis="checkout conversion",
            primary_metric="conversion",
            mde=0.02,
            alpha=0.05,
            power=0.8,
            allocation=dict(control=0.5, treatment=0.5),
            unit="user_id",
            sample_size_per_group=5000,
        )
        with patch.dict(os.environ, RUSA_BI_GOV_DB=str(self.base / "gov.db")):
            pid = gov.register_plan_persistent(args, "a")["plan_id"]
            check = dict(plan_id=pid, current_sample_per_group=5000)
            self.assertEqual(
                gov.check_evaluation_persistent(check, "b")["reason"], "plan_not_found"
            )
            self.assertFalse(gov.register_plan_persistent(args, "b")["already_existed"])
            with self.assertRaises(ValueError):
                gov.check_evaluation_persistent(check, "a")
            check["primary_metric"] = "conversion"
            for tenant in ("a", "b"):
                self.assertEqual(
                    gov.check_evaluation_persistent(check, tenant)["server_looks"], 1
                )

    def test_load_and_limit(self):
        result = benchmark()
        self.assertEqual(result["errors"], 0)
        self.assertGreater(result["p95_ms"], 0)
        self.assertEqual(result["probe_121"], 429)

    def test_deployment_contract(self):
        docker = (ROOT / "Dockerfile").read_text()
        self.assertIn("USER 10001:10001", docker)
        self.assertIn("HEALTHCHECK", docker)
        self.assertIn("research_catalog.json", docker)
        compose = (ROOT / "compose.yaml").read_text()
        self.assertIn("read_only: true", compose)
        self.assertNotIn(":8765", compose)
        self.assertIn(
            "ssl_protocols TLSv1.2 TLSv1.3;", (ROOT / "deploy/nginx.conf").read_text()
        )
