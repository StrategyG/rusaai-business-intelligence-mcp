"""Dispatcher JSON-RPC internal Phase 0.

Adapter ini BUKAN klaim kepatuhan MCP 2026-07-28. Ia menyediakan
server/discover, tools/list, dan tools/call agar kontrak tool dapat
diuji sebelum ADR transport/SDK ditetapkan (PRD §19.3).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import __version__
from .errors import ToolError, ToolNotImplementedError, UnknownToolError
from .registry import P0_TOOLS, get_tool

Handler = Callable[[dict], dict]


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
        return tuple(t.name for t in P0_TOOLS if t.name in self._handlers)

    def handle(self, request: dict) -> dict:
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}
        try:
            if method == "server/discover":
                result = self._discover()
            elif method == "tools/list":
                result = {"tools": [t.as_dict() for t in P0_TOOLS]}
            elif method == "tools/call":
                result = self._call(params)
            else:
                return self._error(req_id, -32601, f"method tidak dikenal: {method}")
        except ToolError as exc:
            return self._error(req_id, -32000, exc.message, {"code": exc.code})
        except PermissionError as exc:
            return self._error(req_id, -32001, str(exc), {"code": str(exc)})
        except ValueError as exc:
            return self._error(req_id, -32602, str(exc), {"code": "invalid_params"})
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _discover(self) -> dict:
        return {
            "server": {
                "name": "rusaai-business-intelligence-mcp",
                "version": __version__,
            },
            "protocol": {
                "baseline": "2026-07-28",
                "compliance": "NOT_VERIFIED",
                "note": "Adapter JSON-RPC internal Phase 0; ADR SDK/protokol belum ditetapkan.",
            },
            "capabilities": {"tools": {"count": len(P0_TOOLS), "implemented": list(self.implemented())}},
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
            raise ToolNotImplementedError(name)
        try:
            output = handler(arguments)
        except Exception:
            self._audit(name, arguments, "error")
            raise
        if not isinstance(output, dict):
            self._audit(name, arguments, "invalid_output")
            raise ToolError("invalid_tool_output", f"output {name} harus object")
        self._audit(name, arguments, "ok")
        return {"tool": name, "output": output}

    def _audit(self, name: str, arguments: dict, status: str) -> None:
        if self._audit_hook is not None:
            self._audit_hook(name, arguments, status)

    @staticmethod
    def _error(req_id: Any, code: int, message: str, data: dict | None = None) -> dict:
        error: dict[str, Any] = {"code": code, "message": message}
        if data:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": req_id, "error": error}
