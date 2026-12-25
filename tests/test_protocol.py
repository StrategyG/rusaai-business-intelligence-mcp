"""Unit test untuk modul protocol.py pada proyek RusaAi Business Intelligence MCP."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import unittest
from typing import Any

from rusaai_bi_mcp.protocol import (
    ERROR_HEADER_MISMATCH,
    ERROR_INVALID_PARAMS,
    ERROR_UNSUPPORTED_PROTOCOL_VERSION,
    META_CLIENT_CAPABILITIES_KEY,
    META_CLIENT_INFO_KEY,
    META_PROTOCOL_VERSION_KEY,
    SUPPORTED_VERSIONS,
    ProtocolError,
    validate_envelope,
    validate_http_headers,
)


def _buat_request_valid(
    method: str = "tools/call",
    extra_params: dict[str, Any] | None = None,
    protocol_version: str = "2026-07-28",
    client_capabilities: dict[str, Any] | None = None,
    client_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Membuat contoh payload request JSON-RPC 2.0 MCP yang valid untuk pengujian."""
    meta: dict[str, Any] = {
        META_PROTOCOL_VERSION_KEY: protocol_version,
        META_CLIENT_CAPABILITIES_KEY: (
            {} if client_capabilities is None else client_capabilities
        ),
    }
    if client_info is not None:
        meta[META_CLIENT_INFO_KEY] = client_info

    params: dict[str, Any] = {"_meta": meta}
    if extra_params:
        params.update(extra_params)

    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    }


class TestValidateEnvelope(unittest.TestCase):
    """Kumpulan pengujian untuk fungsi validate_envelope."""

    def test_envelope_valid_lolos(self) -> None:
        """Envelope lengkap dengan clientInfo harus lolos dan mengembalikan field ternormalisasi."""
        request = _buat_request_valid(
            method="tools/call",
            extra_params={"name": "hitung_npv", "arguments": {"rate": 0.1}},
            client_capabilities={"sampling": {}},
            client_info={"name": "rusa-cli", "version": "1.0.0"},
        )

        hasil = validate_envelope(request)

        self.assertEqual(hasil["method"], "tools/call")
        self.assertEqual(hasil["params"]["name"], "hitung_npv")
        self.assertEqual(hasil["protocol_version"], "2026-07-28")
        self.assertEqual(hasil["client_capabilities"], {"sampling": {}})
        self.assertEqual(
            hasil["client_info"],
            {"name": "rusa-cli", "version": "1.0.0"},
        )

    def test_envelope_valid_tanpa_client_info_lolos(self) -> None:
        """Envelope tanpa clientInfo opsional harus lolos dengan client_info bernilai None."""
        request = _buat_request_valid(method="server/discover")

        hasil = validate_envelope(request)

        self.assertEqual(hasil["method"], "server/discover")
        self.assertIsNone(hasil["client_info"])

    def test_versi_lama_2025_11_25_ditolak_32022(self) -> None:
        """Versi protokol lama 2025-11-25 harus ditolak dengan kode error -32022."""
        request = _buat_request_valid(
            method="server/discover",
            protocol_version="2025-11-25",
        )

        with self.assertRaises(ProtocolError) as ctx:
            validate_envelope(request)

        err = ctx.exception
        self.assertEqual(err.code, ERROR_UNSUPPORTED_PROTOCOL_VERSION)
        self.assertEqual(
            err.data,
            {
                "supportedVersions": list(SUPPORTED_VERSIONS),
                "requestedVersion": "2025-11-25",
            },
        )

    def test_meta_hilang_ditolak_32602(self) -> None:
        """Request tanpa params._meta harus ditolak dengan kode error -32602."""
        request: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "server/discover",
            "params": {},
        }

        with self.assertRaises(ProtocolError) as ctx:
            validate_envelope(request)

        self.assertEqual(ctx.exception.code, ERROR_INVALID_PARAMS)

    def test_params_hilang_default_kosong_dan_gagal_meta_32602(self) -> None:
        """Request tanpa field params memakai default {} sehingga gagal validasi _meta (-32602)."""
        request: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "server/discover",
        }

        with self.assertRaises(ProtocolError) as ctx:
            validate_envelope(request)

        self.assertEqual(ctx.exception.code, ERROR_INVALID_PARAMS)

    def test_client_capabilities_hilang_ditolak_32602(self) -> None:
        """Request dengan _meta tanpa clientCapabilities harus ditolak dengan kode error -32602."""
        request: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "server/discover",
            "params": {
                "_meta": {
                    META_PROTOCOL_VERSION_KEY: "2026-07-28",
                }
            },
        }

        with self.assertRaises(ProtocolError) as ctx:
            validate_envelope(request)

        self.assertEqual(ctx.exception.code, ERROR_INVALID_PARAMS)

    def test_jsonrpc_atau_method_tidak_valid_ditolak_32602(self) -> None:
        """Field jsonrpc salah atau method kosong harus ditolak dengan kode -32602."""
        bad_jsonrpc = _buat_request_valid()
        bad_jsonrpc["jsonrpc"] = "1.0"
        with self.assertRaises(ProtocolError) as ctx_ver:
            validate_envelope(bad_jsonrpc)
        self.assertEqual(ctx_ver.exception.code, ERROR_INVALID_PARAMS)

        bad_method = _buat_request_valid(method="   ")
        with self.assertRaises(ProtocolError) as ctx_method:
            validate_envelope(bad_method)
        self.assertEqual(ctx_method.exception.code, ERROR_INVALID_PARAMS)


class TestValidateHttpHeaders(unittest.TestCase):
    """Kumpulan pengujian untuk fungsi validate_http_headers."""

    def test_header_cocok_lolos_case_insensitive(self) -> None:
        """Header cocok termasuk variasi huruf besar/kecil harus lolos untuk tools/call."""
        envelope = validate_envelope(
            _buat_request_valid(
                method="tools/call",
                extra_params={"name": "audit_margin"},
            )
        )
        headers = {
            "mcp-protocol-version": "2026-07-28",
            "MCP-METHOD": "tools/call",
            "mCp-NaMe": "audit_margin",
        }

        validate_http_headers(headers, envelope)

    def test_header_cocok_untuk_prompts_get_dan_resources_read(self) -> None:
        """Header Mcp-Name cocok dengan params.name (prompts/get) dan params.uri (resources/read)."""
        env_prompt = validate_envelope(
            _buat_request_valid(
                method="prompts/get",
                extra_params={"name": "ringkasan_kpi"},
            )
        )
        validate_http_headers(
            {
                "MCP-Protocol-Version": "2026-07-28",
                "Mcp-Method": "prompts/get",
                "Mcp-Name": "ringkasan_kpi",
            },
            env_prompt,
        )

        env_resource = validate_envelope(
            _buat_request_valid(
                method="resources/read",
                extra_params={"uri": "rusa://kpi/revenue-monthly"},
            )
        )
        validate_http_headers(
            {
                "MCP-Protocol-Version": "2026-07-28",
                "Mcp-Method": "resources/read",
                "Mcp-Name": "rusa://kpi/revenue-monthly",
            },
            env_resource,
        )

    def test_header_versi_beda_ditolak_32020(self) -> None:
        """Header MCP-Protocol-Version yang berbeda dari _meta harus ditolak -32020."""
        envelope = validate_envelope(_buat_request_valid(method="server/discover"))
        headers = {
            "MCP-Protocol-Version": "2025-11-25",
            "Mcp-Method": "server/discover",
        }

        with self.assertRaises(ProtocolError) as ctx:
            validate_http_headers(headers, envelope)

        self.assertEqual(ctx.exception.code, ERROR_HEADER_MISMATCH)

    def test_mcp_method_beda_ditolak_32020(self) -> None:
        """Header Mcp-Method yang tidak sama dengan method JSON-RPC harus ditolak -32020."""
        envelope = validate_envelope(_buat_request_valid(method="server/discover"))
        headers = {
            "MCP-Protocol-Version": "2026-07-28",
            "Mcp-Method": "tools/list",
        }

        with self.assertRaises(ProtocolError) as ctx:
            validate_http_headers(headers, envelope)

        self.assertEqual(ctx.exception.code, ERROR_HEADER_MISMATCH)

    def test_tools_call_tanpa_mcp_name_ditolak_32020(self) -> None:
        """Metode tools/call tanpa header Mcp-Name harus ditolak -32020."""
        envelope = validate_envelope(
            _buat_request_valid(
                method="tools/call",
                extra_params={"name": "hitung_npv"},
            )
        )
        headers = {
            "MCP-Protocol-Version": "2026-07-28",
            "Mcp-Method": "tools/call",
        }

        with self.assertRaises(ProtocolError) as ctx:
            validate_http_headers(headers, envelope)

        self.assertEqual(ctx.exception.code, ERROR_HEADER_MISMATCH)

    def test_resources_read_mcp_name_tidak_cocok_uri_ditolak_32020(self) -> None:
        """Metode resources/read dengan Mcp-Name berbeda dari params.uri harus ditolak -32020."""
        envelope = validate_envelope(
            _buat_request_valid(
                method="resources/read",
                extra_params={"uri": "rusa://kpi/2026"},
            )
        )
        headers = {
            "MCP-Protocol-Version": "2026-07-28",
            "Mcp-Method": "resources/read",
            "Mcp-Name": "rusa://kpi/2025",
        }

        with self.assertRaises(ProtocolError) as ctx:
            validate_http_headers(headers, envelope)

        self.assertEqual(ctx.exception.code, ERROR_HEADER_MISMATCH)

    def test_server_discover_tanpa_mcp_name_lolos(self) -> None:
        """Metode selain tools/call, prompts/get, dan resources/read boleh tanpa Mcp-Name."""
        envelope = validate_envelope(_buat_request_valid(method="server/discover"))
        headers = {
            "MCP-Protocol-Version": "2026-07-28",
            "Mcp-Method": "server/discover",
        }

        validate_http_headers(headers, envelope)


if __name__ == "__main__":
    unittest.main()