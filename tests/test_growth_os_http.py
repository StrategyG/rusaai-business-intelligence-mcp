import hashlib
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp.growth_os import GrowthOSError, sanitize_csv, store_csv
from rusaai_bi_mcp.http_server import make_server
from rusaai_bi_mcp.kill_switch import KillSwitchManager

CSV = (b"order_id,buyer_name,no_hp,tenant_id,revenue\n"
       b"1,Budi,081234567890,jahat,1000\n")


def store():
    def ident(tenant, scopes):
        return AuthIdentity(tenant_id=tenant, actor_id="a", scopes=scopes,
                            expires_at=4102444800)
    return TokenStore({
        hashlib.sha256(b"tok-a").hexdigest(): ident("tenant-a", ("bi.read", "bi.write")),
        hashlib.sha256(b"tok-b").hexdigest(): ident("tenant-b", ("bi.read", "bi.write")),
        hashlib.sha256(b"tok-r").hexdigest(): ident("tenant-a", ("bi.read",)),
    })


class GrowthOSDriverTest(unittest.TestCase):
    def test_configured_postgres_without_driver_fails_at_startup(self):
        with patch.dict("sys.modules", {"psycopg": None}), patch.dict(
            "os.environ", {"RUSA_BI_PG_DSN": "fixture-dsn"}
        ):
            with self.assertRaisesRegex(RuntimeError, "RUSA_BI_PG_DSN requires psycopg 3"):
                make_server("127.0.0.1", 0, token_store=store())


class GrowthOSHTTPTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.manager = KillSwitchManager()
        self.events = []
        self.start_server()

    def start_server(self, pilot="0", audit=None):
        with patch.dict("os.environ", {"RUSA_BI_PILOT_READ_ONLY": pilot}):
            self.server = make_server(
                "127.0.0.1", 0, token_store=store(), data_dir=self.tmp.name,
                kill_switch=self.manager,
                kill_switch_audit=self.events.append if audit is None else audit,
            )
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def enable_upload(self):
        for scope, subject in (("global", "*"), ("tenant", "tenant-a"),
                               ("connector", "growth-os"), ("tool", "upload")):
            self.manager.set_enabled(scope, subject, True)

    def upload(self):
        return self.req("POST", "/growth-os/upload?filename=orders.csv", CSV, "tok-a")

    def dataset(self):
        return self.req("GET", "/growth-os/dataset?ref=orders.csv", token="tok-a")

    def assert_denied(self, response, reason, status=403):
        self.assertEqual(response[0], status)
        self.assertEqual(json.loads(response[2]), {"error": reason})

    def req(self, method, path, body=None, token=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, dict(resp.getheaders()), data

    def test_console_security_headers(self):
        status, headers, body = self.req("GET", "/growth-os")
        self.assertEqual(status, 200)
        self.assertIn(b"Growth OS", body)
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertIn("default-src 'none'", headers.get("Content-Security-Policy", ""))

    def test_upload_401_without_token_403_read_only(self):
        path = "/growth-os/upload?filename=orders.csv"
        self.assertEqual(self.req("POST", path, CSV)[0], 401)
        self.assertEqual(self.req("POST", path, CSV, "tok-r")[0], 403)

    def test_upload_then_idor_over_http(self):
        self.enable_upload()
        status, _, body = self.req(
            "POST", "/growth-os/upload?filename=orders.csv", CSV, "tok-a")
        self.assertEqual(status, 200, body)
        meta = json.loads(body)
        self.assertEqual(meta["rows"], 1)
        self.assertIn("buyer_name", meta["dropped_pii_columns"])
        status, _, body = self.req(
            "GET", "/growth-os/dataset?ref=orders.csv", token="tok-a")
        self.assertEqual(json.loads(body)["count"], 1)
        status, _, body = self.req(
            "GET", "/growth-os/dataset?ref=orders.csv", token="tok-b")
        self.assertEqual(json.loads(body)["count"], 0)  # IDOR: no_tenant_rows

    def test_global_tenant_and_tool_decisions(self):
        self.enable_upload()
        self.manager.set_enabled("tool", "dataset", True)
        self.assertEqual(self.upload()[0], 200)
        self.assertEqual(self.dataset()[0], 200)
        self.assertEqual([event.allowed for event in self.events], [True, True])
        for scope, subject in (("global", "*"), ("tenant", "tenant-a"),
                               ("connector", "growth-os")):
            with self.subTest(scope=scope):
                self.manager.set_enabled(scope, subject, False)
                self.assert_denied(self.dataset(), "kill_switch_denied")
                self.assert_denied(self.upload(), "kill_switch_denied")
                self.assertEqual([event.allowed for event in self.events[-2:]], [False, False])
                self.manager.set_enabled(scope, subject, True)
        for tool, request in (("dataset", self.dataset), ("upload", self.upload)):
            with self.subTest(tool=tool):
                self.manager.set_enabled("tool", tool, False)
                self.assert_denied(request(), "kill_switch_denied")

    def test_unknown_rejects_upload_without_side_effects(self):
        self.assert_denied(self.upload(), "kill_switch_denied")
        self.assertFalse((Path(self.tmp.name) / "growth-os").exists())
        self.assertEqual(self.dataset()[0], 200)
        self.assertEqual([event.allowed for event in self.events], [False, True])

    def test_pilot_read_only_overrides_enabled_upload(self):
        self.enable_upload()
        self.start_server(pilot="1")
        self.assert_denied(self.upload(), "pilot_read_only")
        self.assertEqual(self.events[-1].reason, "pilot_read_only")
        self.assertFalse((Path(self.tmp.name) / "growth-os").exists())
        self.assertEqual(self.dataset()[0], 200)

    def test_policy_and_audit_failures_are_closed(self):
        self.enable_upload()

        def broken_audit(event):
            raise RuntimeError("private audit detail")

        with patch.object(self.manager, "is_allowed", side_effect=RuntimeError):
            for request in (self.upload, self.dataset):
                self.assert_denied(request(), "kill_switch_unavailable", 503)
            self.assertEqual(self.events[-1].reason, "kill_switch_unavailable")
        self.start_server(audit=broken_audit)
        for request in (self.upload, self.dataset):
            self.assert_denied(request(), "kill_switch_unavailable", 503)
        self.assertFalse((Path(self.tmp.name) / "growth-os").exists())

    def test_empty_tenant_and_zero_rows_rejected(self):
        with self.assertRaises(GrowthOSError):
            sanitize_csv(CSV, "")
        with self.assertRaises(GrowthOSError):
            sanitize_csv(b"order_id,revenue\n", "tenant-a")

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store_csv(root, "tenant-a", "orders.csv", CSV)
            from rusaai_bi_mcp.growth_os import tenant_dir
            target = tenant_dir(root, "tenant-a") / "orders.csv"
            target.unlink()
            target.symlink_to("/etc/passwd")
            with self.assertRaises(GrowthOSError):
                store_csv(root, "tenant-a", "orders.csv", CSV)


if __name__ == "__main__":
    unittest.main()
