"""Uji konformansi memakai klien MCP Python SDK resmi (bukan dependensi repo).

Jalankan di venv terpisah: pip install mcp, lalu
python scripts/conformance_sdk_client.py
Memulai server HTTP lokal repo ini, lalu klien SDK resmi melakukan
discover, list_tools, dan call_tool kpi_analyze.
"""

from __future__ import annotations

import asyncio
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.auth import AuthIdentity, TokenStore  # noqa: E402
from rusaai_bi_mcp.http_server import make_server  # noqa: E402

TOKEN = "token-contoh-konformansi-bukan-rahasia"
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


async def main() -> int:
    store = TokenStore.from_plain_tokens(
        {TOKEN: AuthIdentity("koperasi-01", "sdk-client", ("bi.read",))}
    )
    server = make_server(
        "127.0.0.1", 0, token_store=store, data_dir=EXAMPLES
    )
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/mcp"
    print(f"server: {url}")
    try:
        import httpx2
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {TOKEN}"}
        ) as http_client:
            async with streamable_http_client(url, http_client=http_client) as (
                read,
                write,
            ):
                async with ClientSession(read, write) as session:
                    discover = await session.discover()
                    print("discover:", discover)
                    tools = await session.list_tools()
                    print("tools:", [t.name for t in tools.tools])
                    result = await session.call_tool(
                        "kpi_analyze",
                        {
                            "tenant_id": "koperasi-01",
                            "metric_id": "revenue_net_monthly",
                            "period": "2026-12",
                            "dataset_ref": "contoh-transaksi.csv",
                        },
                    )
                    print("call isError:", result.is_error)
                    print("structured:", result.structured_content)
                    ok = (
                        not result.is_error
                        and result.structured_content["kpi"]["value_idr"] == 4_000_000
                    )
                    print("CONFORMANCE", "PASS" if ok else "FAIL")
                    return 0 if ok else 1
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
