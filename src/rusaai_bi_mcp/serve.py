"""Entrypoint deployment: konfigurasi dari environment, tanpa rahasia di kode.

Env:
  RUSA_BI_HOST (default 127.0.0.1), RUSA_BI_PORT (default 8765)
  RUSA_BI_TOKENS_FILE: JSON {sha256_token_hex: {tenant_id, actor_id,
    scopes, expires_at?}} — hanya hash, token mentah tidak pernah di disk.
  RUSA_BI_DATA_DIR, RUSA_BI_AUDIT_DB
  RUSA_BI_TLS_CERT, RUSA_BI_TLS_KEY (wajib untuk host non-loopback)
  RUSA_BI_ALLOWED_ORIGINS, RUSA_BI_ALLOWED_HOSTS (koma-terpisah)
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .auth import AuthIdentity, TokenStore
from .http_server import make_server
from .persistent_store import PersistentAuditLog


def load_token_store(path: str) -> TokenStore:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not raw:
        raise ValueError("tokens file harus object hash->identitas non-kosong")
    mapping = {}
    for token_hash, ident in raw.items():
        mapping[token_hash] = AuthIdentity(
            tenant_id=ident["tenant_id"],
            actor_id=ident["actor_id"],
            scopes=tuple(ident.get("scopes", ())),
            expires_at=ident.get("expires_at"),
        )
    return TokenStore(mapping)


def _csv_env(name: str) -> frozenset[str] | None:
    value = os.environ.get(name, "").strip()
    if not value:
        return None
    return frozenset(part.strip() for part in value.split(",") if part.strip())


def main() -> None:
    host = os.environ.get("RUSA_BI_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT") or os.environ.get("RUSA_BI_PORT", "8765"))
    tokens_file = os.environ.get("RUSA_BI_TOKENS_FILE")
    tokens_json = os.environ.get("RUSA_BI_TOKENS_JSON")
    if tokens_json and not tokens_file:
        import tempfile
        fd, tokens_file = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as fh:
            fh.write(tokens_json)
    if not tokens_file:
        raise SystemExit("RUSA_BI_TOKENS_FILE atau RUSA_BI_TOKENS_JSON wajib diisi")
    audit_db = os.environ.get("RUSA_BI_AUDIT_DB")
    for _path in (audit_db, os.environ.get("RUSA_BI_DATA_DIR")):
        if _path:
            Path(_path).parent.mkdir(parents=True, exist_ok=True) if _path == audit_db else Path(_path).mkdir(parents=True, exist_ok=True)
    audit_log = PersistentAuditLog(audit_db) if audit_db else None
    server = make_server(
        host,
        port,
        token_store=load_token_store(tokens_file),
        data_dir=os.environ.get("RUSA_BI_DATA_DIR") or None,
        allowed_origins=_csv_env("RUSA_BI_ALLOWED_ORIGINS") or frozenset(),
        allowed_hosts=_csv_env("RUSA_BI_ALLOWED_HOSTS"),
        audit_log=audit_log,
        tls_certfile=os.environ.get("RUSA_BI_TLS_CERT") or None,
        tls_keyfile=os.environ.get("RUSA_BI_TLS_KEY") or None,
        tls_terminated_by_proxy=os.environ.get("RUSA_BI_TLS_TERMINATED_BY_PROXY") == "1",
    )
    scheme = "https" if os.environ.get("RUSA_BI_TLS_CERT") else "http"
    print(f"rusaai-bi-mcp {scheme}://{host}:{server.server_address[1]}/mcp", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if audit_log is not None:
            audit_log.close()


if __name__ == "__main__":
    main()
