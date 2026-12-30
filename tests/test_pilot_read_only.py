"""Read-only regressions across HTTP, MCP calls and local storage."""

import hashlib
import http.client
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp.growth_os import store_csv
from rusaai_bi_mcp.http_server import make_server
from rusaai_bi_mcp.kill_switch import KillSwitchManager
from rusaai_bi_mcp.persistent_store import PersistentAuditLog
from rusaai_bi_mcp.registry import ALL_TOOLS
from rusaai_bi_mcp.sales import invoke

TOKEN = "local-read-only-fixture"
OVERRIDE = {"pilot_read_only": False, "mode": "write", "read_only": False}
HEADERS = {"X-Pilot-Read-Only": "0", "X-Rusa-BI-Pilot-Read-Only": "false",
           "X-HTTP-Method-Override": "PUT"}


def rpc(tool, args):
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": args, "_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientCapabilities": {},
                "io.modelcontextprotocol/clientInfo": {"name": "pilot-test", "version": "1"},
            }}}


def snapshot(root):
    # SQLite shared-memory lock bytes change on reads. Hash persistent files and WAL.
    hashes = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted(root.rglob("*"))
              if path.is_file() and not path.name.endswith("-shm")}
    databases = {}
    for path in sorted(root.glob("*.db")):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            databases[path.name] = tuple(db.iterdump())
    return hashes, databases


class PilotReadOnlyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, {
            "RUSA_BI_PG_DSN": "", "RUSA_BI_PILOT_READ_ONLY": "1",
            "RUSA_BI_SALES_DB": str(self.root / "sales.db"),
            "RUSA_BI_GOV_DB": str(self.root / "governance.db"),
        })
        env.start()
        self.addCleanup(env.stop)
        invoke("A", "fixture", "sales_lead_create",
               {"account_id": "Account", "lead_id": "Lead", "profile": "Direct B2B"})
        with closing(sqlite3.connect(self.root / "governance.db")) as db, db:
            db.execute("CREATE TABLE plans(plan_id TEXT PRIMARY KEY, body TEXT, registered_at REAL)")
            db.execute("CREATE TABLE looks(plan_id TEXT, ts REAL)")
        self.audit = PersistentAuditLog(str(self.root / "audit.db"))
        self.addCleanup(self.audit.close)
        store_csv(self.root / "growth-os", "A", "orders.csv", b"order_id\noriginal\n")
        self.before = snapshot(self.root)

    def assert_unchanged(self):
        after = snapshot(self.root)
        self.assertEqual(after, self.before)
        for name, dump in sorted(after[1].items()):
            inserts = sum(line.startswith("INSERT INTO") for line in dump)
            print(f"unchanged SQLite {name}: {inserts} dump inserts")
        for name, digest in sorted(after[0].items()):
            print(f"unchanged SHA-256 {name}: {digest}")

    def test_dispatcher_and_stdio_reject_write_tools_without_mutation(self):
        dispatcher = build_dispatcher(authenticated_tenant_id="A", audit_log=self.audit)
        writes = {tool.name for tool in ALL_TOOLS if not tool.read_only}
        self.assertTrue({"sales_lead_create", "sales_opportunity_update", "sales_order_import",
                         "register_experiment_plan", "check_evaluation_allowed"} <= writes)
        for tool in sorted(writes):
            with self.subTest(tool=tool):
                result = dispatcher.handle(rpc(tool, OVERRIDE))["result"]
                self.assertTrue(result["isError"])
                self.assertEqual(result["structuredContent"]["code"], "pilot_read_only")
        result = dispatcher.handle(rpc("sales_customer_search", {"query": "Account"}))["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"]["accounts"][0]["id"], "Account")
        result = subprocess.run(
            [sys.executable, "-m", "rusaai_bi_mcp"],
            env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
            input="".join(json.dumps(rpc(tool, args)) + "\n" for tool, args in (
                ("sales_lead_create", OVERRIDE), ("list_research_domains", {}),
            )),
            text=True, capture_output=True, check=True, timeout=10,
        )
        denied, read = [json.loads(line)["result"] for line in result.stdout.splitlines()]
        self.assertEqual(denied["structuredContent"]["code"], "pilot_read_only")
        self.assertTrue(read["structuredContent"]["domains"])
        self.assert_unchanged()

    def test_http_rejects_upload_and_mcp_write_overrides_without_mutation(self):
        manager = KillSwitchManager()
        for scope, subject in (("global", "*"), ("tenant", "A"),
                               ("connector", "growth-os"), ("tool", "upload")):
            manager.set_enabled(scope, subject, True)
        tokens = TokenStore.from_plain_tokens({TOKEN: AuthIdentity(
            "A", "fixture", ("bi.read", "bi.write", "sales.read", "sales.write"),
        )})
        for value in ("1", " TRUE ", "on", "unexpected"):
            with self.subTest(value=value), patch.dict(os.environ, {"RUSA_BI_PILOT_READ_ONLY": value}):
                with make_server("127.0.0.1", 0, token_store=tokens, data_dir=self.root,
                                 audit_log=self.audit, kill_switch=manager) as server:
                    worker = threading.Thread(target=server.serve_forever, daemon=True)
                    worker.start()
                    try:
                        def request(method, path, body=None, **extra):
                            with closing(http.client.HTTPConnection(
                                "127.0.0.1", server.server_port, timeout=5
                            )) as conn:
                                conn.request(method, path, body=body, headers={
                                    "Authorization": f"Bearer {TOKEN}", **HEADERS, **extra,
                                })
                                response = conn.getresponse()
                                return response.status, json.loads(response.read())

                        for filename in ("orders.csv", "new.csv"):
                            self.assertEqual(request(
                                "POST", f"/growth-os/upload?filename={filename}&read_only=0&mode=write",
                                b"order_id,pilot_read_only,mode\nchanged,0,write\n",
                            ), (403, {"error": "pilot_read_only"}))
                        self.assertEqual(request("GET", "/growth-os/dataset?ref=orders.csv"),
                                         (200, {"count": 1, "rows": [
                                             {"tenant_id": "A", "order_id": "original"},
                                         ]}))
                        for name, args, denied in (
                            ("sales_lead_create", {**OVERRIDE, "account_id": "Other",
                                                   "lead_id": "OtherLead", "profile": "Direct B2B"}, True),
                            ("sales_customer_search", {"query": "Account"}, False),
                        ):
                            status, body = request(
                                "POST", "/mcp", json.dumps(rpc(name, args)),
                                **{"Content-Type": "application/json", "Mcp-Method": "tools/call",
                                   "Mcp-Name": name, "MCP-Protocol-Version": "2026-07-28"},
                            )
                            self.assertEqual(status, 200)
                            self.assertEqual(body["result"]["isError"], denied)
                            result = body["result"]["structuredContent"]
                            if denied:
                                self.assertEqual(result["code"], "pilot_read_only")
                            else:
                                self.assertEqual(result["accounts"][0]["id"], "Account")
                    finally:
                        server.shutdown()
                        worker.join(5)
        self.assert_unchanged()
