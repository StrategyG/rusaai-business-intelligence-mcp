"""Dispatcher MCP 2026-07-28 (stateless).

Bentuk hasil mengikuti revisi 2026-07-28: server/discover wajib,
resultType pada setiap hasil, ttlMs/cacheScope pada hasil list/discover,
tools/call mengembalikan content + structuredContent, error eksekusi
tool sebagai isError (bukan error JSON-RPC), tool tidak dikenal sebagai
error protokol -32602. Validasi envelope _meta dan header HTTP ada di
protocol.py dan ditegakkan lapisan transport; dispatcher internal tetap
dapat dipanggil tanpa envelope untuk pengujian unit.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from . import __version__
from .errors import ToolError, UnknownToolError
from .registry import ALL_TOOLS, get_tool

Handler = Callable[[dict], dict]
SUPPORTED_VERSIONS = ("2026-07-28",)


class Dispatcher:
    def __init__(
        self,
        handlers: dict[str, Handler] | None = None,
        audit_hook: Callable[[str, dict, str], None] | None = None,
    ) -> None:
        # audit_hook(tool, arguments, status): dipanggil untuk setiap
        # tools/call (sukses maupun gagal). Kegagalan hook = fail-closed:
        # hasil tool tidak dikembalikan tanpa jejak audit.
        self._audit_hook = audit_hook
        self._handlers: dict[str, Handler] = dict(handlers or {})
        for name in self._handlers:
            if get_tool(name) is None:
                raise ValueError(f"handler untuk tool di luar katalog P0: {name}")

    def implemented(self) -> tuple[str, ...]:
        return tuple(t.name for t in ALL_TOOLS if t.name in self._handlers)

    def handle(self, request: dict) -> dict:
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}
        try:
            if method == "server/discover":
                result = self._discover()
            elif method == "tools/list":
                result = {
                    "resultType": "complete",
                    "ttlMs": 0,
                    "cacheScope": "private",
                    "tools": [t.as_dict() for t in ALL_TOOLS],
                }
            elif method == "tools/call":
                result = self._call(params)
            elif method == "ping":
                result = {"resultType": "complete"}
            else:
                return self._error(req_id, -32601, f"method tidak dikenal: {method}")
        except UnknownToolError as exc:
            return self._error(req_id, -32602, exc.message, {"code": exc.code})
        except ToolError as exc:
            return self._error(req_id, -32000, exc.message, {"code": exc.code})
        except ValueError as exc:
            return self._error(req_id, -32602, str(exc), {"code": "invalid_params"})
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _discover(self) -> dict:
        return {
            "resultType": "complete",
            "ttlMs": 0,
            "cacheScope": "private",
            "supportedVersions": list(SUPPORTED_VERSIONS),
            "capabilities": {"tools": {"listChanged": False}},
            "instructions": (
                "Business Intelligence MCP: 7 dari 16 tool terpasang (3 BI P0 + 4 katalog riset) "
                "(business_context_get, kpi_analyze, investment_npv_calculate); "
                "tool lain menjawab isError tool_not_implemented. "
                "Data contoh belum data organisasi nyata."
            ),
            "_meta": {
                "io.modelcontextprotocol/serverInfo": {
                    "name": "rusaai-business-intelligence-mcp",
                    "version": __version__,
                }
            },
        }

    def _call(self, params: dict) -> dict:
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(name, str) or get_tool(name) is None:
            raise UnknownToolError(str(name))
        if not isinstance(arguments, dict):
            raise ValueError("arguments harus object")
        handler = self._handlers.get(name)
        if handler is None:
            self._audit(name, arguments, "not_implemented")
            return self._tool_error(
                "tool_not_implemented", f"tool {name} belum diimplementasikan"
            )
        try:
            output = handler(arguments)
        except PermissionError as exc:
            self._audit(name, arguments, "error")
            return self._tool_error(str(exc), str(exc))
        except ValueError as exc:
            self._audit(name, arguments, "error")
            return self._tool_error("invalid_params", str(exc))
        if not isinstance(output, dict):
            self._audit(name, arguments, "invalid_output")
            raise ToolError("invalid_tool_output", f"output {name} harus object")
        self._audit(name, arguments, "ok")
        return {
            "resultType": "complete",
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(output, ensure_ascii=False, sort_keys=True),
                }
            ],
            "structuredContent": output,
            "isError": False,
        }

    @staticmethod
    def _tool_error(code: str, message: str) -> dict:
        payload = {"code": code, "message": message}
        return {
            "resultType": "complete",
            "content": [
                {"type": "text", "text": json.dumps(payload, ensure_ascii=False)}
            ],
            "structuredContent": payload,
            "isError": True,
        }

    def _audit(self, name: str, arguments: dict, status: str) -> None:
        if self._audit_hook is not None:
            self._audit_hook(name, arguments, status)

    @staticmethod
    def _error(req_id: Any, code: int, message: str, data: dict | None = None) -> dict:
        error: dict[str, Any] = {"code": code, "message": message}
        if data:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": req_id, "error": error}
