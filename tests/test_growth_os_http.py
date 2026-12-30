import hashlib
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp.growth_os import GrowthOSError, sanitize_csv, store_csv
from rusaai_bi_mcp.http_server import make_server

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


class GrowthOSHTTPTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = make_server("127.0.0.1", 0, token_store=store(),
                                  data_dir=self.tmp.name)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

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
