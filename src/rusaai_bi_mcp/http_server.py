"""Transport HTTP terautentikasi untuk dispatcher internal.

Envelope _meta dan header routing MCP 2026-07-28 ditegakkan
(protocol.py). Belum diuji dengan klien MCP resmi pihak ketiga.
Yang ditegakkan di sini:
- Bearer token wajib; tenant diturunkan dari token, bukan argumen klien.
- Origin (bila ada) wajib ada di allowlist; tanpa allowlist, Origin
  apa pun ditolak (anti DNS-rebinding dasar).
- Batas ukuran body, Content-Type JSON, rate limit per tenant.
- Respons JSON-RPC yang sama dengan dispatcher stdio.
TLS langsung didukung (cert/key, minimum TLS 1.2); HTTP polos
ditolak untuk host non-loopback.
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from .app import build_dispatcher
from .sales import SALES
from .pilot_mode import pilot_read_only_enabled
from .auth import AuthIdentity, TokenStore
from .protocol import (ProtocolError, parse_strict_json,
                       validate_envelope, validate_http_headers)
from .growth_os import CONSOLE_HTML, CSP, GrowthOSError, read_dataset, store_csv
from .kill_switch import AuditEvent, KillSwitchManager, Operation
from .growth_os_postgres import GrowthStorageUnavailable, PostgresGrowthStore
from .rate_limit import SlidingWindowRateLimiter

LOGGER = logging.getLogger(__name__)


class MCPHTTPServer(ThreadingHTTPServer):
    growth_store: PostgresGrowthStore | None = None

    def server_close(self):
        try:
            super().server_close()
        finally:
            if self.growth_store is not None:
                self.growth_store.close()

    def handle_error(self, request, client_address):
        LOGGER.error("mcp_http request_failed")


MAX_BODY_BYTES = 1_000_000


def validate_tls_certfile(certfile: str, *, now=None) -> dict:
    """Validasi lokal sertifikat TLS: bisa dibaca, belum kedaluwarsa.

    Mengembalikan {"not_after": iso, "days_left": int}. Raise ValueError
    bila kedaluwarsa/tidak terbaca. Tidak memvalidasi rantai kepercayaan
    CA publik (itu tugas klien/ACME); sertifikat produksi tetap BLOCKED
    sampai diterbitkan CA tepercaya untuk domain nyata.
    """
    try:
        info = ssl._ssl._test_decode_cert(certfile)
    except Exception as exc:
        raise ValueError(f"sertifikat TLS tidak terbaca: {exc}") from exc
    not_after = datetime.datetime.strptime(
        info["notAfter"], "%b %d %H:%M:%S %Y %Z"
    ).replace(tzinfo=datetime.timezone.utc)
    current = now or datetime.datetime.now(datetime.timezone.utc)
    days_left = (not_after - current).days
    if days_left < 0:
        raise ValueError("sertifikat TLS kedaluwarsa")
    return {"not_after": not_after.isoformat(), "days_left": days_left}


# Tool riset wajib scope research.read; sisanya bi.read (deny-by-default).
RESEARCH_TOOLS = frozenset(
    {
        "search_dissertations",
        "get_dissertation",
        "list_research_domains",
        "inspect_source_rights",
        "search_evidence",
    }
)


def _log_growth_os_decision(event: AuditEvent) -> None:
    LOGGER.info("growth_os kill_switch operation=%s allowed=%s reason=%s",
                event.operation, event.allowed, event.reason)


def make_server(
    host: str,
    port: int,
    *,
    token_store: TokenStore,
    data_dir: str | Path | None = None,
    allowed_origins: frozenset[str] = frozenset(),
    allowed_hosts: frozenset[str] | None = None,
    rate_limiter: SlidingWindowRateLimiter | None = None,
    audit_log=None,
    tls_certfile: str | None = None,
    tls_keyfile: str | None = None,
    tls_terminated_by_proxy: bool = False,
    oauth_validator=None,
    resource_url: str | None = None,
    kill_switch: KillSwitchManager | None = None,
    kill_switch_audit: Callable[[AuditEvent], None] = _log_growth_os_decision,
) -> ThreadingHTTPServer:
    limiter = rate_limiter or SlidingWindowRateLimiter(120, 60.0)

    manager = kill_switch if kill_switch is not None else KillSwitchManager()
    pilot_read_only = pilot_read_only_enabled()

    dsn = os.environ.get("RUSA_BI_PG_DSN", "").strip()
    pg_store = PostgresGrowthStore(dsn) if dsn else None
    dataset_root = Path(data_dir or ".") / "growth-os"

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 10

        def log_message(self, format, *args):  # noqa: A002 - jangan log header/token
            pass

        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.close_connection = True
            LOGGER.info("mcp_http status=%d", status)
            self.wfile.write(body)

        def _allow_growth_os(self, identity: AuthIdentity, operation: Operation, tool: str) -> bool:
            allowed = False
            reason = "pilot_read_only"
            if not (pilot_read_only and operation is Operation.WRITE):
                try:
                    allowed = manager.is_allowed(
                        operation, tenant=identity.tenant_id, connector="growth-os", tool=tool,
                    ) is True
                    reason = "enabled" if allowed else "kill_switch_denied"
                except Exception:
                    reason = "kill_switch_unavailable"
            event = AuditEvent(
                datetime.datetime.now(datetime.timezone.utc), "http_check", "all",
                f"{identity.tenant_id}/growth-os/{tool}", operation.value, allowed, reason,
            )
            try:
                kill_switch_audit(event)
            except Exception:
                LOGGER.error("growth_os kill_switch audit_failed")
                self._send(503, {"error": "kill_switch_unavailable"})
                return False
            if not allowed:
                self._send(503 if reason == "kill_switch_unavailable" else 403,
                           {"error": reason})
            return allowed

        def do_GET(self):  # noqa: N802
            if self.path == "/.well-known/oauth-protected-resource" and oauth_validator is not None:
                self._send(200, {
                    "resource": resource_url,
                    "authorization_servers": [oauth_validator.issuer],
                    "bearer_methods_supported": ["header"],
                })
            elif self.path == "/growth-os":
                body = CONSOLE_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Security-Policy", CSP)
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.close_connection = True
                self.wfile.write(body)
            elif self.path.partition("?")[0] == "/growth-os/dataset":
                identity = token_store.authenticate(self.headers.get("Authorization"))
                if identity is None:
                    self._send(401, {"error": "unauthorized"})
                    return
                if "bi.read" not in identity.scopes:
                    self._send(403, {"error": "insufficient_scope", "required": "bi.read"})
                    return
                from urllib.parse import parse_qs, urlparse
                if not self._allow_growth_os(identity, Operation.READ, "dataset"):
                    return
                ref = (parse_qs(urlparse(self.path).query).get("ref") or [""])[0]
                try:
                    rows = (pg_store.read_dataset(identity.tenant_id, ref) if pg_store
                            else read_dataset(dataset_root, identity.tenant_id, ref))
                except GrowthOSError as exc:
                    self._send(400, {"error": exc.code})
                    return
                except GrowthStorageUnavailable:
                    self._send(503, {"error": "growth_storage_unavailable"})
                    return
                self._send(200, {"rows": rows, "count": len(rows)})
            elif self.path == "/healthz":
                self._send(200, {"status": "ok"})
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):  # noqa: N802
            if "Transfer-Encoding" in self.headers or any(
                len(self.headers.get_all(h, [])) > 1
                for h in ("Authorization", "Content-Length", "Host", "Origin", "Content-Type")
            ):
                self._send(400, {"error": "ambiguous_headers"})
                return
            if self.path.partition("?")[0] == "/growth-os/upload":
                identity = token_store.authenticate(self.headers.get("Authorization"))
                if identity is None:
                    self._send(401, {"error": "unauthorized"})
                    return
                if "bi.write" not in identity.scopes:
                    self._send(403, {"error": "insufficient_scope", "required": "bi.write"})
                    return
                if pilot_read_only and not self._allow_growth_os(identity, Operation.WRITE, "upload"):
                    return
                if not limiter.allow(identity.tenant_id):
                    self._send(429, {"error": "rate_limited"})
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    self._send(400, {"error": "invalid_content_length"})
                    return
                if length <= 0 or length > 16 * 1024 * 1024:
                    self._send(413, {"error": "body_too_large_or_empty"})
                    return
                from urllib.parse import parse_qs, urlparse
                name = (parse_qs(urlparse(self.path).query).get("filename") or [""])[0]
                raw = self.rfile.read(length)
                if not self._allow_growth_os(identity, Operation.WRITE, "upload"):
                    return
                try:
                    meta = (pg_store.store_csv(identity.tenant_id, name, raw) if pg_store
                            else store_csv(dataset_root, identity.tenant_id, name, raw))
                except GrowthOSError as exc:
                    self._send(400, {"error": exc.code})
                    return
                except GrowthStorageUnavailable:
                    self._send(503, {"error": "growth_storage_unavailable"})
                    return
                self._send(200, meta)
                return
            if self.path != "/mcp":
                self._send(404, {"error": "not_found"})
                return
            if allowed_hosts is not None:
                host = (self.headers.get("Host") or "").split(":")[0].lower()
                if host not in allowed_hosts:
                    self._send(403, {"error": "host_denied"})
                    return
            origin = self.headers.get("Origin")
            if origin is not None and origin not in allowed_origins:
                self._send(403, {"error": "origin_denied"})
                return
            identity = token_store.authenticate(self.headers.get("Authorization"))
            if identity is None and oauth_validator is not None:
                identity = _oauth_identity(oauth_validator, self.headers.get("Authorization"))
            if identity is None:
                self._send(401, {"error": "unauthorized"})
                return
            if not limiter.allow(identity.tenant_id):
                self._send(429, {"error": "rate_limited"})
                return
            content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip()
            if content_type != "application/json":
                self._send(415, {"error": "content_type_must_be_application_json"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self._send(400, {"error": "invalid_content_length"})
                return
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send(413, {"error": "body_too_large_or_empty"})
                return
            raw = self.rfile.read(length)
            try:
                request = parse_strict_json(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError):
                self._send(400, {"error": "parse_error"})
                return
            if not isinstance(request, dict):
                self._send(400, {"error": "request_must_be_object"})
                return
            try:
                envelope = validate_envelope(request)
                validate_http_headers(dict(self.headers.items()), envelope)
            except ProtocolError as exc:
                self._send(
                    400,
                    {
                        "jsonrpc": "2.0",
                        "id": request.get("id"),
                        "error": {
                            "code": exc.code,
                            "message": exc.message,
                            "data": exc.data,
                        },
                    },
                )
                return
            if request.get("method") == "tools/call":
                tool_name = (request.get("params") or {}).get("name", "")
                required = (
                    "research.read" if tool_name in RESEARCH_TOOLS else "bi.read"
                )
                if tool_name in SALES:
                    required = "sales.write" if SALES[tool_name][2] else "sales.read"
                if required not in identity.scopes and "*" not in identity.scopes:
                    self._send(403, {"error": "insufficient_scope", "required": required})
                    return
            dispatcher = build_dispatcher(
                authenticated_tenant_id=identity.tenant_id,
                data_dir=data_dir,
                audit_log=audit_log,
                actor_id=identity.actor_id,
                pilot_read_only=pilot_read_only,
            )
            self._send(200, dispatcher.handle(request))

    # Validasi sebelum bind: penolakan tidak boleh membocorkan soket
    # yang sudah terikat (ResourceWarning + port tertahan).
    if bool(tls_certfile) != bool(tls_keyfile):
        raise ValueError("tls_certfile dan tls_keyfile wajib berpasangan")
    if (
        not tls_certfile
        and host not in ("127.0.0.1", "localhost", "::1")
        and not tls_terminated_by_proxy
    ):
        raise ValueError(
            "HTTP polos hanya untuk loopback; host non-loopback wajib TLS"
        )
    server = MCPHTTPServer((host, port), Handler)
    server.growth_store = pg_store
    if tls_certfile and tls_keyfile:
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            validate_tls_certfile(tls_certfile)
            context.load_cert_chain(tls_certfile, tls_keyfile)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        except Exception:
            server.server_close()
            raise
    return server


def _oauth_identity(validator, authorization: str | None):
    """Validasi JWT OAuth; gagal -> None (401), tanpa membocorkan sebab."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    try:
        from .oauth_resource import identity_from_claims

        claims = validator.validate(authorization[7:].strip())
        ident = identity_from_claims(claims)
    except Exception:
        return None
    return AuthIdentity(
        tenant_id=ident["tenant_id"],
        actor_id=ident["actor_id"],
        scopes=tuple(ident["scopes"]),
    )
