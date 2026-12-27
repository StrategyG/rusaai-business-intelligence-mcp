"""Uji transport HTTP terautentikasi (server nyata di port acak lokal)."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import http.client
import json
import threading
import unittest
from pathlib import Path

from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp.http_server import make_server
from rusaai_bi_mcp.rate_limit import SlidingWindowRateLimiter

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
TOKEN_A = "token-contoh-tenant-a-bukan-rahasia"
TOKEN_B = "token-contoh-tenant-b-bukan-rahasia"


class HttpServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store = TokenStore.from_plain_tokens(
            {
                TOKEN_A: AuthIdentity("koperasi-01", "actor-a", ("bi.read",)),
                TOKEN_B: AuthIdentity("koperasi-02", "actor-b", ("bi.read",)),
            }
        )
        cls.server = make_server(
            "127.0.0.1",
            0,
            token_store=store,
            data_dir=EXAMPLES,
            rate_limiter=SlidingWindowRateLimiter(100, 60.0),
        )
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _post(self, payload, token=None, origin=None, content_type="application/json", conformant=True):
        if conformant:
            payload = dict(payload)
            params = dict(payload.get("params") or {})
            params["_meta"] = {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientCapabilities": {},
                "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "1"},
            }
            payload["params"] = params
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": content_type}
        if conformant:
            headers["MCP-Protocol-Version"] = "2026-07-28"
            headers["Mcp-Method"] = payload.get("method", "")
            name = (payload.get("params") or {}).get("name")
            if name:
                headers["Mcp-Name"] = name
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if origin is not None:
            headers["Origin"] = origin
        conn.request("POST", "/mcp", body=json.dumps(payload), headers=headers)
        resp = conn.getresponse()
        body = json.loads(resp.read().decode("utf-8"))
        conn.close()
        return resp.status, body

    def _kpi_call(self, tenant_arg="koperasi-01"):
        return {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "kpi_analyze",
                "arguments": {
                    "tenant_id": tenant_arg,
                    "metric_id": "revenue_net_monthly",
                    "period": "2026-12",
                    "dataset_ref": "contoh-transaksi.csv",
                },
            },
        }

    def test_healthz(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/healthz")
        resp = conn.getresponse()
        self.assertEqual(resp.status, 200)
        resp.read()
        conn.close()

    def test_tanpa_token_ditolak(self):
        status, body = self._post(self._kpi_call())
        self.assertEqual(status, 401)

    def test_token_salah_ditolak(self):
        status, _ = self._post(self._kpi_call(), token="salah")
        self.assertEqual(status, 401)

    def test_token_tenant_a_dapat_kpi(self):
        status, body = self._post(self._kpi_call(), token=TOKEN_A)
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["structuredContent"]["kpi"]["value_idr"], 4_000_000)

    def test_token_b_tidak_bisa_minta_tenant_a(self):
        status, body = self._post(self._kpi_call("koperasi-01"), token=TOKEN_B)
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["structuredContent"]["code"], "cross_tenant_access_denied")

    def test_origin_asing_ditolak(self):
        status, _ = self._post(
            self._kpi_call(), token=TOKEN_A, origin="https://jahat.example"
        )
        self.assertEqual(status, 403)

    def test_token_kedaluwarsa_ditolak(self):
        import time as _time
        from rusaai_bi_mcp.auth import AuthIdentity as _AI, TokenStore as _TS
        store = _TS.from_plain_tokens(
            {"tok-exp": _AI("koperasi-01", "a", (), expires_at=_time.time() - 1)}
        )
        self.assertIsNone(store.authenticate("Bearer tok-exp"))

    def test_tanpa_envelope_ditolak(self):
        status, body = self._post(self._kpi_call(), token=TOKEN_A, conformant=False)
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], -32602)

    def test_search_evidence_butuh_research_read(self):
        # Token hanya bi.read tidak boleh mengakses RAG riset.
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "search_evidence",
                "arguments": {"query": "crm"},
            },
        }
        status, body = self._post(payload, token=TOKEN_A)
        self.assertEqual(status, 403)
        self.assertEqual(body["required"], "research.read")

    def test_content_type_salah_ditolak(self):
        status, _ = self._post(
            self._kpi_call(), token=TOKEN_A, content_type="text/plain"
        )
        self.assertEqual(status, 415)


if __name__ == "__main__":
    unittest.main()
