"""Pilot read-only terbatas: rekonsiliasi independen + adversarial.

Dataset SINTETIS berlabel (examples/pilot/), bukan data organisasi nyata.
Menjalankan server HTTPS lokal, memanggil kpi_analyze per bulan untuk
tenant pilot-01 lewat HTTP terautentikasi, membandingkan dengan
reconciliation.py (jalur kode terpisah), dan menguji penolakan lintas
tenant / token kedaluwarsa / traversal.
"""

from __future__ import annotations

import http.client
import json
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.auth import AuthIdentity, TokenStore  # noqa: E402
from rusaai_bi_mcp.http_server import make_server  # noqa: E402
from rusaai_bi_mcp.reconciliation import compare_kpi, reconcile_csv  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PILOT_DIR = ROOT / "examples" / "pilot"
TOKEN_A = "token-pilot-a-bukan-rahasia"
TOKEN_EXP = "token-pilot-kedaluwarsa"


def call(port, token, arguments, name="kpi_analyze"):
    context = ssl._create_unverified_context()
    conn = http.client.HTTPSConnection("127.0.0.1", port, timeout=5, context=context)
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments,
                "_meta": {
                    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                    "io.modelcontextprotocol/clientCapabilities": {},
                },
            },
        }
    )
    conn.request(
        "POST",
        "/mcp",
        body=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "MCP-Protocol-Version": "2026-07-28",
            "Mcp-Method": "tools/call",
            "Mcp-Name": name,
        },
    )
    resp = conn.getresponse()
    payload = json.loads(resp.read().decode("utf-8"))
    conn.close()
    return resp.status, payload


def main() -> int:
    csv_text = (PILOT_DIR / "transaksi-pilot-sintetis.csv").read_text()
    reconciled = reconcile_csv(csv_text, "pilot-01")
    print("rekonsiliasi independen pilot-01:")
    for period in sorted(reconciled["months"]):
        print(" ", period, reconciled["months"][period])
    print(" total_net:", reconciled["total_net_idr"],
          "other_tenant_rows:", reconciled["other_tenant_rows"],
          "duplikat:", reconciled["duplicate_transaction_ids"])

    with tempfile.TemporaryDirectory() as tmp:
        cert, key = str(Path(tmp) / "c.pem"), str(Path(tmp) / "k.pem")
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-keyout", key,
             "-out", cert, "-days", "1", "-nodes", "-subj", "/CN=localhost"],
            check=True, capture_output=True,
        )
        store = TokenStore.from_plain_tokens(
            {
                TOKEN_A: AuthIdentity("pilot-01", "pilot-user", ("bi.read",)),
                TOKEN_EXP: AuthIdentity(
                    "pilot-01", "exp", (), expires_at=time.time() - 1
                ),
            }
        )
        server = make_server(
            "127.0.0.1", 0, token_store=store, data_dir=PILOT_DIR,
            tls_certfile=cert, tls_keyfile=key,
        )
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        failures = []
        try:
            for period in sorted(reconciled["months"]):
                status, payload = call(
                    port,
                    TOKEN_A,
                    {
                        "tenant_id": "pilot-01",
                        "metric_id": "revenue_net_monthly",
                        "period": period,
                        "dataset_ref": "transaksi-pilot-sintetis.csv",
                    },
                )
                value = payload["result"]["structuredContent"]["kpi"]["value_idr"]
                cmp_ = compare_kpi(reconciled, period, value)
                print(f"KPI {period}: server={value} expected={cmp_['expected_net_idr']} match={cmp_['match']}")
                if not cmp_["match"]:
                    failures.append(period)
            # Adversarial
            _, p = call(port, TOKEN_A, {
                "tenant_id": "pilot-02", "metric_id": "revenue_net_monthly",
                "period": "2026-12", "dataset_ref": "transaksi-pilot-sintetis.csv"})
            code = p["result"]["structuredContent"]["code"]
            print("lintas tenant:", code)
            if code != "cross_tenant_access_denied":
                failures.append("cross_tenant")
            status, _ = call(port, TOKEN_EXP, {
                "tenant_id": "pilot-01", "metric_id": "revenue_net_monthly",
                "period": "2026-12", "dataset_ref": "transaksi-pilot-sintetis.csv"})
            print("token kedaluwarsa HTTP:", status)
            if status != 401:
                failures.append("expired")
            _, p = call(port, TOKEN_A, {
                "tenant_id": "pilot-01", "metric_id": "revenue_net_monthly",
                "period": "2026-12", "dataset_ref": "../contoh-transaksi.csv"})
            print("traversal isError:", p["result"]["isError"],
                  p["result"]["structuredContent"].get("code"))
            if not p["result"]["isError"]:
                failures.append("traversal")
        finally:
            server.shutdown()
            server.server_close()
    print("PILOT", "PASS" if not failures else f"FAIL {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
