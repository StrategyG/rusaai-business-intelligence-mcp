"""Local-only authenticated KPI benchmark including SQLite audit."""

import http.client
import json
import math
import secrets
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rusaai_bi_mcp.auth import AuthIdentity, TokenStore
from rusaai_bi_mcp.http_server import make_server
from rusaai_bi_mcp.persistent_store import PersistentAuditLog
from rusaai_bi_mcp.seller_data import run


def benchmark():
    token = secrets.token_urlsafe()
    store = TokenStore.from_plain_tokens(
        {token: AuthIdentity("pilot", "bench", ("bi.read",))}
    )
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + token,
        "MCP-Protocol-Version": "2026-07-28",
        "Mcp-Method": "tools/call",
        "Mcp-Name": "kpi_analyze",
    }
    params = {
        "name": "kpi_analyze",
        "arguments": {
            "dataset_ref": "seller.csv",
            "period": "2026-01",
            "metric_id": "revenue_net_monthly",
        },
        "_meta": {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientCapabilities": {},
            "io.modelcontextprotocol/clientInfo": {"name": "load", "version": "1"},
        },
    }
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = root / "input.csv"
        source.write_text(
            "date,amount_idr,status,unit\n"
            + "".join(f"2026-01-01,{i},completed,shop\n" for i in range(1, 101))
        )
        run("import", root / "datasets", "pilot", source)
        audit = PersistentAuditLog(str(root / "audit.db"))
        server = make_server(
            "127.0.0.1",
            0,
            token_store=store,
            data_dir=root / "datasets",
            audit_log=audit,
        )

        def request(i):
            start = time.perf_counter()
            conn = http.client.HTTPConnection(*server.server_address, timeout=10)
            try:
                conn.request(
                    "POST",
                    "/mcp",
                    json.dumps(
                        dict(jsonrpc="2.0", id=i, method="tools/call", params=params)
                    ),
                    headers,
                )
                response = conn.getresponse()
                body = json.loads(response.read())
                if (
                    response.status == 200
                    and body["result"]["structuredContent"]["kpi"]["value_idr"] != 5050
                ):
                    return 0, 0
                return response.status, (time.perf_counter() - start) * 1000
            except (OSError, http.client.HTTPException, KeyError, ValueError):
                return 0, 0
            finally:
                conn.close()

        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            with ThreadPoolExecutor(4) as pool:
                start = time.perf_counter()
                results = list(pool.map(request, range(120)))
                duration = time.perf_counter() - start
            times = sorted(t for status, t in results if status == 200)
            if audit.count() != len(times) or not audit.verify():
                raise RuntimeError("audit mismatch")
            return dict(
                requests=120,
                errors=120 - len(times),
                success_rps=round(len(times) / duration, 3),
                p95_ms=(
                    round(times[math.ceil(0.95 * len(times)) - 1], 3) if times else None
                ),
                probe_121=request(120)[0],
            )
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
            audit.close()


if __name__ == "__main__":
    result = benchmark()
    print(json.dumps(result))
    sys.exit(int(bool(result["errors"]) or result["probe_121"] != 429))
