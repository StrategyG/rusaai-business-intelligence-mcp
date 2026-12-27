"""TLS langsung + larangan HTTP polos non-loopback."""

from __future__ import annotations

import http.client
import json
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp.http_server import make_server, validate_tls_certfile

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
TOKEN = "token-contoh-tls-bukan-rahasia"


class TlsTest(unittest.TestCase):
    def test_http_polos_non_loopback_ditolak(self):
        store = TokenStore.from_plain_tokens(
            {TOKEN: AuthIdentity("koperasi-01", "a", ())}
        )
        with self.assertRaises(ValueError):
            make_server("0.0.0.0", 0, token_store=store, data_dir=EXAMPLES)

    def test_https_discover(self):
        with tempfile.TemporaryDirectory() as tmp:
            cert = str(Path(tmp) / "cert.pem")
            key = str(Path(tmp) / "key.pem")
            subprocess.run(
                [
                    "openssl", "req", "-x509", "-newkey", "rsa:2048",
                    "-keyout", key, "-out", cert, "-days", "1", "-nodes",
                    "-subj", "/CN=localhost",
                ],
                check=True,
                capture_output=True,
            )
            store = TokenStore.from_plain_tokens(
                {TOKEN: AuthIdentity("koperasi-01", "a", ())}
            )
            server = make_server(
                "127.0.0.1",
                0,
                token_store=store,
                data_dir=EXAMPLES,
                tls_certfile=cert,
                tls_keyfile=key,
            )
            port = server.server_address[1]
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                context = ssl._create_unverified_context()
                conn = http.client.HTTPSConnection(
                    "127.0.0.1", port, timeout=5, context=context
                )
                body = json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "server/discover",
                        "params": {
                            "_meta": {
                                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                                "io.modelcontextprotocol/clientCapabilities": {},
                            }
                        },
                    }
                )
                conn.request(
                    "POST",
                    "/mcp",
                    body=body,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {TOKEN}",
                        "MCP-Protocol-Version": "2026-07-28",
                        "Mcp-Method": "server/discover",
                    },
                )
                # Server mengirim "Connection: close"; http.client menutup
                # soket begitu respons diterima (conn.sock menjadi None).
                # Tangkap versi TLS sesudah request terkirim, sebelum
                # getresponse().
                self.assertIsNotNone(conn.sock)
                tls_version = conn.sock.version()
                resp = conn.getresponse()
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(resp.status, 200)
                self.assertEqual(
                    payload["result"]["supportedVersions"], ["2026-07-28"]
                )
                self.assertGreaterEqual(tls_version, "TLSv1.2")
                conn.close()
            finally:
                server.shutdown()
                server.server_close()


    def test_validate_certfile_expiry(self):
        import datetime
        with tempfile.TemporaryDirectory() as tmp:
            cert = str(Path(tmp) / "cert.pem"); key = str(Path(tmp) / "key.pem")
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-keyout",key,
                            "-out",cert,"-days","30","-nodes","-subj","/CN=localhost"],
                           check=True, capture_output=True)
            info = validate_tls_certfile(cert)
            self.assertGreaterEqual(info["days_left"], 28)
            future = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=60)
            with self.assertRaises(ValueError):
                validate_tls_certfile(cert, now=future)
            with self.assertRaises(ValueError):
                validate_tls_certfile(str(Path(tmp) / "tidak-ada.pem"))


if __name__ == "__main__":
    unittest.main()
