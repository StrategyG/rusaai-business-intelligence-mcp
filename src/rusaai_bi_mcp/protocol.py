"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Validasi protokol stateless dan header Streamable HTTP MCP 2026-07-28.

Modul ini menyediakan validasi envelope JSON-RPC 2.0 beserta metadata wajib
`_meta` dan pencocokan header HTTP untuk server RusaAi Business Intelligence MCP
menggunakan pustaka standar Python 3.11+ saja.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

SUPPORTED_VERSIONS: tuple[str, ...] = ("2026-07-28",)

ERROR_HEADER_MISMATCH: int = -32020
ERROR_MISSING_REQUIRED_CLIENT_CAPABILITY: int = -32021
ERROR_UNSUPPORTED_PROTOCOL_VERSION: int = -32022
ERROR_INVALID_PARAMS: int = -32602

META_PROTOCOL_VERSION_KEY: str = "io.modelcontextprotocol/protocolVersion"
META_CLIENT_CAPABILITIES_KEY: str = "io.modelcontextprotocol/clientCapabilities"
META_CLIENT_INFO_KEY: str = "io.modelcontextprotocol/clientInfo"

_METHOD_NAME_FIELD: dict[str, str] = {
    "tools/call": "name",
    "prompts/get": "name",
    "resources/read": "uri",
}


class ProtocolError(Exception):
    """Pengecualian untuk pelanggaran protokol MCP berbasis kode error JSON-RPC.

    Atribut:
        code: Kode error integer sesuai spesifikasi JSON-RPC/MCP.
        message: Pesan kesalahan yang menjelaskan penyebab kegagalan validasi.
        data: Informasi tambahan opsional berbentuk dictionary atau ``None``.
    """

    def __init__(
        self,
        code: int,
        message: str,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Inisialisasi objek ProtocolError.

        Args:
            code: Kode error integer JSON-RPC/MCP.
            message: Pesan deskriptif kesalahan.
            data: Payload detail tambahan opsional.
        """
        self.code: int = code
        self.message: str = message
        self.data: dict[str, Any] | None = data
        super().__init__(message)

    def to_jsonrpc_error(self) -> dict[str, Any]:
        """Mengonversi error menjadi representasi objek error JSON-RPC 2.0.

        Returns:
            Dictionary berisi ``code``, ``message``, dan ``data`` bila tersedia.
        """
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
        }
        if self.data is not None:
            payload["data"] = self.data
        return payload


def validate_envelope(request: dict[str, Any]) -> dict[str, Any]:
    """Memvalidasi envelope permintaan JSON-RPC 2.0 stateless MCP 2026-07-28.

    Memeriksa bidang ``jsonrpc``, ``method``, ``params``, dan ``params._meta``
    termasuk versi protokol yang didukung serta kemampuan klien wajib.

    Args:
        request: Objek dictionary permintaan JSON-RPC 2.0 yang sudah diparsing.

    Returns:
        Dictionary ternormalisasi berisi kunci ``method``, ``params``,
        ``protocol_version``, ``client_capabilities``, dan ``client_info``.

    Raises:
        ProtocolError:
            - Kode ``-32602`` jika struktur envelope, ``params``, atau ``_meta``
              tidak valid atau kehilangan field wajib.
            - Kode ``-32022`` jika versi protokol pada ``_meta`` tidak didukung.
    """
    if not isinstance(request, dict):
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            "Request JSON-RPC harus berupa objek dictionary.",
        )

    if request.get("jsonrpc") != "2.0":
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            "Field 'jsonrpc' wajib bernilai persis '2.0'.",
        )

    method = request.get("method")
    if not isinstance(method, str) or not method.strip():
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            "Field 'method' wajib berupa string non-kosong.",
        )

    if "params" not in request:
        params: dict[str, Any] = {}
    else:
        raw_params = request["params"]
        if not isinstance(raw_params, dict):
            raise ProtocolError(
                ERROR_INVALID_PARAMS,
                "Field 'params' harus berupa objek dictionary.",
            )
        params = raw_params

    meta = params.get("_meta")
    if not isinstance(meta, dict):
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            "Field 'params._meta' wajib ada dan berupa objek dictionary.",
        )

    protocol_version = meta.get(META_PROTOCOL_VERSION_KEY)
    if not isinstance(protocol_version, str) or not protocol_version.strip():
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            f"Field '{META_PROTOCOL_VERSION_KEY}' pada '_meta' wajib berupa string non-kosong.",
        )

    if protocol_version not in SUPPORTED_VERSIONS:
        raise ProtocolError(
            ERROR_UNSUPPORTED_PROTOCOL_VERSION,
            f"Versi protokol '{protocol_version}' tidak didukung.",
            {
                "supportedVersions": list(SUPPORTED_VERSIONS),
                "requestedVersion": protocol_version,
            },
        )

    client_capabilities = meta.get(META_CLIENT_CAPABILITIES_KEY)
    if not isinstance(client_capabilities, dict):
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            f"Field '{META_CLIENT_CAPABILITIES_KEY}' pada '_meta' wajib ada dan berupa dictionary.",
        )

    client_info = meta.get(META_CLIENT_INFO_KEY)
    if client_info is not None and not isinstance(client_info, dict):
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            f"Field '{META_CLIENT_INFO_KEY}' pada '_meta' harus berupa dictionary atau None.",
        )

    return {
        "method": method,
        "params": params,
        "protocol_version": protocol_version,
        "client_capabilities": client_capabilities,
        "client_info": client_info,
    }


def validate_http_headers(
    headers: Mapping[str, str],
    envelope: dict[str, Any],
) -> None:
    """Memvalidasi kesesuaian header Streamable HTTP POST terhadap envelope MCP.

    Pencocokan nama header dilakukan secara case-insensitive. Header
    ``MCP-Protocol-Version`` dan ``Mcp-Method`` selalu diwajibkan. Header
    ``Mcp-Name`` diwajibkan khusus untuk metode ``tools/call``,
    ``prompts/get``, dan ``resources/read``.

    Args:
        headers: Pemetaan header HTTP (misalnya dict atau objek header WSGI/HTTP).
        envelope: Hasil kembalian valid dari :func:`validate_envelope`.

    Raises:
        ProtocolError:
            - Kode ``-32602`` jika tipe argumen ``headers`` atau ``envelope`` salah.
            - Kode ``-32020`` jika header wajib tidak ada, duplikat dengan nilai
              konflik, atau tidak cocok dengan isi ``envelope``.
    """
    if not isinstance(headers, Mapping) or not isinstance(envelope, dict):
        raise ProtocolError(
            ERROR_INVALID_PARAMS,
            "Argumen 'headers' harus berupa Mapping dan 'envelope' harus berupa dictionary.",
        )

    normalized_headers: dict[str, str] = {}
    for key, value in headers.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ProtocolError(
                ERROR_HEADER_MISMATCH,
                "Semua nama dan nilai header HTTP harus berupa string.",
            )
        lower_key = key.lower()
        if lower_key in normalized_headers and normalized_headers[lower_key] != value:
            raise ProtocolError(
                ERROR_HEADER_MISMATCH,
                f"Header duplikat dengan nilai berbeda terdeteksi untuk '{lower_key}'.",
                {"header": lower_key},
            )
        normalized_headers[lower_key] = value

    expected_version = envelope.get("protocol_version")
    header_version = normalized_headers.get("mcp-protocol-version")
    if header_version is None or header_version != expected_version:
        raise ProtocolError(
            ERROR_HEADER_MISMATCH,
            "Header 'MCP-Protocol-Version' wajib ada dan harus sama dengan versi pada '_meta'.",
            {
                "header": "MCP-Protocol-Version",
                "expected": expected_version,
                "actual": header_version,
            },
        )

    expected_method = envelope.get("method")
    header_method = normalized_headers.get("mcp-method")
    if header_method is None or header_method != expected_method:
        raise ProtocolError(
            ERROR_HEADER_MISMATCH,
            "Header 'Mcp-Method' wajib ada dan harus sama dengan method JSON-RPC.",
            {
                "header": "Mcp-Method",
                "expected": expected_method,
                "actual": header_method,
            },
        )

    if isinstance(expected_method, str) and expected_method in _METHOD_NAME_FIELD:
        target_field = _METHOD_NAME_FIELD[expected_method]
        params = envelope.get("params")
        expected_name = params.get(target_field) if isinstance(params, dict) else None
        header_name = normalized_headers.get("mcp-name")

        if (
            header_name is None
            or not isinstance(expected_name, str)
            or not expected_name
            or header_name != expected_name
        ):
            raise ProtocolError(
                ERROR_HEADER_MISMATCH,
                f"Header 'Mcp-Name' wajib ada dan harus sama dengan params.{target_field} "
                f"untuk metode '{expected_method}'.",
                {
                    "header": "Mcp-Name",
                    "method": expected_method,
                    "expected": expected_name,
                    "actual": header_name,
                },
            )

def parse_strict_json(text: str):
    """Parse JSON menolak NaN/Infinity dan kunci duplikat.

    json.loads bawaan menerima konstanta non-JSON (NaN/Infinity) dan
    kunci duplikat (nilai terakhir menang diam-diam) — keduanya bisa
    menyelundupkan nilai yang tidak terlihat peninjau/gerbang scope.
    Raise ValueError/RecursionError; pemanggil memetakan ke parse_error.
    """
    def _pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"kunci JSON duplikat: {key}")
            obj[key] = value
        return obj

    def _constant(name):
        raise ValueError(f"konstanta JSON tidak valid: {name}")

    def _finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("angka JSON di luar rentang berhingga")
        return number

    return json.loads(text, object_pairs_hook=_pairs,
                      parse_constant=_constant, parse_float=_finite_float)
