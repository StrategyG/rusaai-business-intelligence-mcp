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
from .pilot_mode import pilot_read_only_enabled
from .registry import ALL_TOOLS, get_tool

Handler = Callable[[dict], dict]
SUPPORTED_VERSIONS = ("2026-07-28",)


class Dispatcher:
    def __init__(
        self,
        handlers: dict[str, Handler] | None = None,
        audit_hook: Callable[[str, dict, str], None] | None = None,
        *, pilot_read_only: bool | None = None,
    ) -> None:
        # audit_hook(tool, arguments, status): dipanggil untuk setiap
        # tools/call (sukses maupun gagal). Kegagalan hook = fail-closed:
        # hasil tool tidak dikembalikan tanpa jejak audit.
        self._pilot_read_only = (pilot_read_only_enabled() if pilot_read_only is None
                                 else pilot_read_only)
        self._audit_hook = None if self._pilot_read_only else audit_hook
        self._handlers: dict[str, Handler] = dict(handlers or {})
        for name in self._handlers:
            if get_tool(name) is None:
                raise ValueError(f"handler untuk tool di luar katalog P0: {name}")

    def implemented(self) -> tuple[str, ...]:
        return tuple(t.name for t in ALL_TOOLS if t.name in self._handlers)

    def handle(self, request: dict) -> dict:
        if not isinstance(request, dict):
            return self._error(None, -32600, "request harus object")
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}
        if not isinstance(params, dict):
            return self._error(req_id, -32602, "params harus object",
                               {"code": "invalid_params"})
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
            elif method == "resources/list":
                result = {"resultType": "complete", "ttlMs": 0,
                          "cacheScope": "private", "resources": RESOURCES}
            elif method == "resources/read":
                result = self._read_resource(params)
            elif method == "prompts/list":
                result = {"resultType": "complete", "ttlMs": 0,
                          "cacheScope": "private", "prompts": PROMPTS}
            elif method == "prompts/get":
                result = self._get_prompt(params)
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
            "capabilities": {"tools": {"listChanged": False}, "resources": {"listChanged": False}, "prompts": {"listChanged": False}},
            "instructions": (
                f"Business Intelligence MCP: {len(self.implemented())} tool terpasang. "
"tool tanpa evidence menjawab needs_evidence, tidak mengarang. "
                "Data contoh belum data organisasi nyata."
            ),
            "_meta": {
                "io.modelcontextprotocol/serverInfo": {
                    "name": "rusaai-business-intelligence-mcp",
                    "version": __version__,
                }
            },
        }

    def _read_resource(self, params: dict) -> dict:
        uri = params.get("uri")
        if uri not in _RESOURCE_TEXT:
            raise ValueError(f"resource tidak dikenal: {uri}")
        mime = next(r["mimeType"] for r in RESOURCES if r["uri"] == uri)
        return {"resultType": "complete", "ttlMs": 0, "cacheScope": "private",
                "contents": [{"uri": uri, "mimeType": mime,
                              "text": _RESOURCE_TEXT[uri]}]}

    def _get_prompt(self, params: dict) -> dict:
        name = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            raise ValueError("arguments harus object")
        known = {p["name"] for p in PROMPTS}
        if name not in known:
            raise ValueError(f"prompt tidak dikenal: {name}")
        question = args.get("question", "")
        text = (
            f"Pertanyaan: {question}\n"
            "Gunakan tool MCP. Pisahkan bukti, inferensi, asumsi. "
            "Tanpa evidence jawab needs_evidence, jangan mengarang angka "
            "atau kutipan. Rekomendasi pending approval manusia."
        )
        return {"resultType": "complete", "description": name,
                "messages": [{"role": "user",
                              "content": {"type": "text", "text": text}}]}

    def _call(self, params: dict) -> dict:
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or get_tool(name) is None:
            raise UnknownToolError(str(name))
        if not isinstance(arguments, dict):
            raise ValueError("arguments harus object")
        if self._pilot_read_only and not get_tool(name).read_only:
            return self._tool_error("pilot_read_only", "Mode pilot hanya mengizinkan baca")
        handler = self._handlers.get(name)
        if handler is None:
            if not self._audit(name, arguments, "not_implemented"):
                return self._tool_error("audit_failed", "audit gagal; hasil ditahan")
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
        except Exception:  # handler rusak tidak boleh menjatuhkan transport
            self._audit(name, arguments, "error")
            return self._tool_error("internal_error",
                                    "tool gagal internal; detail tidak dibocorkan")
        if not isinstance(output, dict):
            self._audit(name, arguments, "invalid_output")
            raise ToolError("invalid_tool_output", f"output {name} harus object")
        try:
            text = json.dumps(output, ensure_ascii=False, sort_keys=True,
                              allow_nan=False)
        except (TypeError, ValueError):
            self._audit(name, arguments, "invalid_output")
            return self._tool_error("invalid_tool_output",
                                    "output tool bukan JSON finite")
        if not self._audit(name, arguments, "ok"):
            # Fail-closed: tanpa jejak audit, hasil tidak dikembalikan.
            return self._tool_error("audit_failed", "audit gagal; hasil ditahan")
        return {
            "resultType": "complete",
            "content": [{"type": "text", "text": text}],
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

    def _audit(self, name: str, arguments: dict, status: str) -> bool:
        if self._audit_hook is None:
            return True
        try:
            self._audit_hook(name, arguments, status)
        except Exception:
            return False
        return True

    @staticmethod
    def _error(req_id: Any, code: int, message: str, data: dict | None = None) -> dict:
        error: dict[str, Any] = {"code": code, "message": message}
        if data:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": req_id, "error": error}


RESOURCES = [
    {"uri": "sme-marketplace://catalog/summary", "name": "Ringkasan katalog disertasi",
     "mimeType": "application/json"},
    {"uri": "sme-marketplace://taxonomy/research-domains", "name": "8 domain riset",
     "mimeType": "application/json"},
    {"uri": "sme-marketplace://policies/rights", "name": "Kebijakan hak sumber",
     "mimeType": "text/plain"},
    {"uri": "sme-marketplace://system/capabilities", "name": "Kapabilitas server",
     "mimeType": "application/json"},
]

_RESOURCE_TEXT = {
    "sme-marketplace://catalog/summary": json.dumps(
        {"records": 37, "document_status": "CATALOG_ONLY",
         "rights": {"VERIFIED_ALLOWED": 0, "RESTRICTED": 4, "UNKNOWN": 33}}),
    "sme-marketplace://taxonomy/research-domains": json.dumps(
        ["SME E-Commerce & Marketplace", "Business Intelligence & Analytics",
         "Digital Marketing", "Financial Management & Profitability",
         "Supply Chain & Inventory", "Customer Intelligence",
         "AI & Decision Support System", "Strategic Management"]),
    "sme-marketplace://policies/rights": (
        "UNKNOWN bukan izin. Ingestion full-text ditolak sampai hak "
        "terverifikasi per item. Metadata katalog saja yang aktif."),
    "sme-marketplace://system/capabilities": json.dumps(
        {"tools": len(ALL_TOOLS), "protocol": "2026-07-28",
         "limitations": ["data contoh/sintetis", "full-text tertutup hak"]}),
}

PROMPTS = [
    {"name": "research_question_analysis",
     "description": "Analisis pertanyaan riset berbasis katalog, pisahkan bukti/inferensi/asumsi",
     "arguments": [{"name": "question", "required": True}]},
    {"name": "sme_marketplace_diagnosis",
     "description": "Diagnosis bisnis marketplace: needs_evidence bila data belum ada",
     "arguments": [{"name": "question", "required": True},
                   {"name": "period", "required": True}]},
    {"name": "evidence_based_business_recommendation",
     "description": "Rekomendasi hanya dari evidence terlampir, pending approval manusia",
     "arguments": [{"name": "question", "required": True}]},
]
