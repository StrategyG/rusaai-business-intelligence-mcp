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

    def test_read_only_upload_preserves_postgres_snapshot(self):
        import hashlib

        manager = KillSwitchManager()
        for scope, subject in (("global", "*"), ("tenant", "A"),
                               ("connector", "growth-os"), ("tool", "upload")):
            manager.set_enabled(scope, subject, True)
        tokens = TokenStore.from_plain_tokens({
            "fixture-A": AuthIdentity("A", "actor", ("bi.read", "bi.write")),
        })
        tables = ("growth_tenants", "growth_datasets", "growth_orders", "growth_audit")

        def snapshot(admin):
            rows = {table: admin.execute(
                f"SELECT to_jsonb(t)::text FROM {table} AS t ORDER BY 1"
            ).fetchall() for table in tables}
            return ({table: len(values) for table, values in rows.items()},
                    hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest())

        # PGHOST/PGPORT/PGDATABASE select the disposable database; HTTP uses the
        # separate restricted login supplied in RUSA_BI_PG_DSN.
        with psycopg.connect(user="postgres", autocommit=True) as admin:
            admin.execute(
                "INSERT INTO growth_datasets "
                "(tenant_id, dataset_ref, sha256, row_count, csv_payload) "
                "VALUES ('A', 'readonly.csv', 'fixture', 1, %s)",
                ("tenant_id,order_id\nA,original\n",),
            )
            before = snapshot(admin)
            with patch.dict(os.environ, {"RUSA_BI_PILOT_READ_ONLY": "1"}), make_server(
                "127.0.0.1", 0, token_store=tokens, kill_switch=manager,
            ) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    def request(method, path, body=None):
                        with closing(http.client.HTTPConnection(
                            "127.0.0.1", server.server_port, timeout=5,
                        )) as conn:
                            conn.request(method, path, body, headers={
                                "Authorization": "Bearer fixture-A",
                                "X-Pilot-Read-Only": "0",
                                "X-HTTP-Method-Override": "PATCH",
                            })
                            response = conn.getresponse()
                            return response.status, json.loads(response.read())

                    for filename in ("readonly.csv", "new-readonly.csv"):
                        self.assertEqual(request(
                            "POST", f"/growth-os/upload?filename={filename}&mode=write&read_only=0",
                            b"order_id,mode\nchanged,write\n",
                        ), (403, {"error": "pilot_read_only"}))
                    self.assertEqual(request("GET", "/growth-os/dataset?ref=readonly.csv"),
                                     (200, {"count": 1, "rows": [
                                         {"tenant_id": "A", "order_id": "original"},
                                     ]}))
                finally:
                    server.shutdown()
                    worker.join(5)
            after = snapshot(admin)
            self.assertEqual(before, after)
            print(f"unchanged PostgreSQL snapshot: {after}")
