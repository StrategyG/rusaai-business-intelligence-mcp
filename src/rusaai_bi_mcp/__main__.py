"""Entrypoint stdio: satu request JSON-RPC per baris.

Handler domain dipasang di app.build_dispatcher sesudah modul
calculation/context-policy-audit terintegrasi dan teruji.
"""

from __future__ import annotations

import json
import sys

from .app import build_dispatcher
from .protocol import parse_strict_json


def main() -> int:
    dispatcher = build_dispatcher()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = parse_strict_json(line)
        except (ValueError, RecursionError):
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "parse error"},
            }
        else:
            response = dispatcher.handle(request)
        sys.stdout.write(json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
