"""Demo RusaAi sebagai host MCP: spawn server stdio, discover, list, call.

Meniru cara RusaAi (chat orchestrator) memakai MCP ini: proses server
dijalankan sebagai subprocess, komunikasi JSON-RPC per baris dengan
envelope MCP 2026-07-28. Tool katalog riset tidak butuh tenant;
tool BI berdata butuh transport HTTP terautentikasi (lihat pilot).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientCapabilities": {},
    "io.modelcontextprotocol/clientInfo": {"name": "RusaAi", "version": "demo"},
}


def main() -> int:
    proc = subprocess.Popen(
        [sys.executable, "-m", "rusaai_bi_mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"},
    )
    seq = 0

    def rpc(method: str, params: dict | None = None) -> dict:
        nonlocal seq
        seq += 1
        req = {"jsonrpc": "2.0", "id": seq, "method": method,
               "params": {**(params or {}), "_meta": META}}
        proc.stdin.write(json.dumps(req) + "\n")
        proc.stdin.flush()
        return json.loads(proc.stdout.readline())

    try:
        discover = rpc("server/discover")["result"]
        print("discover:", discover["supportedVersions"],
              discover["_meta"]["io.modelcontextprotocol/serverInfo"])
        tools = rpc("tools/list")["result"]["tools"]
        print(f"tools: {len(tools)}")
        search = rpc("tools/call", {
            "name": "search_dissertations",
            "arguments": {"query": "marketplace seller performance", "limit": 3},
        })["result"]["structuredContent"]
        for item in search["items"]:
            print(" ", item["id"], item["author"], item["year"],
                  item["document_status"])
        rights = rpc("tools/call", {
            "name": "inspect_source_rights",
            "arguments": {"dissertation_id": "D010"},
        })["result"]["structuredContent"]
        print("rights D010:", rights["status"],
              "ingestion_allowed:", rights["ingestion_allowed"])
        diag = rpc("tools/call", {
            "name": "business_diagnose",
            "arguments": {"question": "kenapa omzet turun", "period": "2026-12"},
        })["result"]["structuredContent"]
        print("diagnose:", diag["status"], "facts:", diag["facts"])
        print("RUSAAI MCP DEMO PASS")
        return 0
    finally:
        proc.stdin.close()
        proc.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
