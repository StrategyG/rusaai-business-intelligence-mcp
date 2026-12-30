"""Entrypoint deployment: konfigurasi dari environment, tanpa rahasia di kode.

Env:
  RUSA_BI_HOST (default 127.0.0.1), RUSA_BI_PORT (default 8765)
  RUSA_BI_TOKENS_FILE: JSON {sha256_token_hex: {tenant_id, actor_id,
    scopes, expires_at}} — hanya hash, token mentah tidak pernah di disk.
  RUSA_BI_DATA_DIR, RUSA_BI_AUDIT_DB
  RUSA_BI_TLS_CERT, RUSA_BI_TLS_KEY (wajib untuk host non-loopback)
  RUSA_BI_ALLOWED_ORIGINS, RUSA_BI_ALLOWED_HOSTS (koma-terpisah)
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from .auth import AuthIdentity, TokenStore
from .http_server import make_server
from .pilot_mode import pilot_read_only_enabled
from .persistent_store import PersistentAuditLog


def load_token_store(path: str) -> TokenStore:
    from .protocol import parse_strict_json
    raw = parse_strict_json(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not raw:
        raise ValueError("tokens file harus object hash->identitas non-kosong")
    mapping = {}
    for token_hash, ident in raw.items():
        if (not isinstance(ident, dict) or not isinstance(ident.get("scopes"), list)
                or not ident["scopes"] or any(s not in ("bi.read", "bi.write", "research.read", "sales.read", "sales.write") for s in ident["scopes"])
                or ident.get("expires_at") is None):
            raise ValueError("explicit read scopes and expiry required")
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
    logging.getLogger("rusaai_bi_mcp.http_server").setLevel(logging.INFO)
    logging.basicConfig(level=logging.WARNING)
    host = os.environ.get("RUSA_BI_HOST", "127.0.0.1")
    port = int(os.environ.get("RUSA_BI_PORT", "8765"))
    tokens_file = os.environ.get("RUSA_BI_TOKENS_FILE")
    if not tokens_file:
        raise SystemExit("RUSA_BI_TOKENS_FILE wajib diisi")
    audit_db = os.environ.get("RUSA_BI_AUDIT_DB")
    audit_log = (PersistentAuditLog(audit_db)
                 if audit_db and not pilot_read_only_enabled() else None)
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
