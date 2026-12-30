"""Live PostgreSQL 16 and threaded HTTP integration."""

import http.client
import json
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import psycopg

from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp.http_server import make_server
from rusaai_bi_mcp.kill_switch import KillSwitchManager


class PostgresGrowthHTTPTest(unittest.TestCase):
    def test_tenant_isolation_and_context_cleanup_on_reused_connection(self):
        manager = KillSwitchManager()
        for scope, subject in (("global", "*"), ("tenant", "A"), ("tenant", "B"),
                               ("connector", "growth-os"), ("tool", "upload")):
            manager.set_enabled(scope, subject, True)
        tokens = TokenStore.from_plain_tokens({
            f"fixture-{tenant}": AuthIdentity(tenant, "actor", ("bi.read", "bi.write"))
            for tenant in ("A", "B")
        })
        connections = []
        connect = psycopg.connect

        def track_connection(*args, **kwargs):
            connection = connect(*args, **kwargs)
            connections.append(connection)
            return connection

        with tempfile.TemporaryDirectory() as root, patch.object(
            psycopg, "connect", side_effect=track_connection
        ), patch.dict(os.environ, {"RUSA_BI_PILOT_READ_ONLY": "0"}):
            with make_server("127.0.0.1", 0, token_store=tokens, data_dir=root,
                             kill_switch=manager) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                self.addCleanup(thread.join, 5)
                try:
                    def request(method, path, tenant=None, body=None):
                        headers = {"Authorization": f"Bearer fixture-{tenant}"} if tenant else {}
                        with closing(http.client.HTTPConnection(
                            "127.0.0.1", server.server_port, timeout=10
                        )) as conn:
                            conn.request(method, path, body=body, headers=headers)
                            response = conn.getresponse()
                            return response.status, json.loads(response.read())

                    upload = "/growth-os/upload?filename=private.csv"
                    status, meta = request("POST", upload, "B",
                                           b"tenant_id,order_id,buyer_name\nA,only-B,private\n")
                    self.assertEqual((status, meta["tenant_id"]), (200, "B"))
                    self.assertEqual(meta["dropped_pii_columns"], ["buyer_name"])
                    dataset = "/growth-os/dataset?ref=private.csv"
                    self.assertEqual(request("GET", dataset + "&tenant_id=B", "A"),
                                     (200, {"count": 0, "rows": []}))
                    self.assertEqual(request("GET", dataset + "&tenant_id=B"),
                                     (401, {"error": "unauthorized"}))
                    status, meta = request("POST", upload, "A", b"order_id\nonly-A\n")
                    self.assertEqual((status, meta["tenant_id"]), (200, "A"))

                    with ThreadPoolExecutor(max_workers=4) as pool:
                        tenants = ("A", "B") * 4
                        for tenant, response in zip(tenants, pool.map(
                            lambda tenant: request("GET", dataset, tenant), tenants
                        )):
                            self.assertEqual(response, (200, {"count": 1, "rows": [
                                {"tenant_id": tenant, "order_id": f"only-{tenant}"}
                            ]}))
                    self.assertFalse((Path(root) / "growth-os").exists())
                    self.assertEqual(len(connections), 1)
                    conn = connections[0]
                    self.assertEqual(conn.execute(
                        "SELECT NULLIF(current_setting('app.tenant_id', true), ''), "
                        "current_user, row_security_active('growth_datasets')"
                    ).fetchone(), (None, "growth_http_test", True))
                    self.assertEqual(conn.execute(
                        "SELECT count(*) FROM growth_datasets"
                    ).fetchone(), (0,))
                finally:
                    server.shutdown()
            self.assertTrue(connections[0].closed)
