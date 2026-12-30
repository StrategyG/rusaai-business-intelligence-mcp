"""RusaAI Growth OS v1 — cloud-only single-stack web console + CSV PII Guard.

Stdlib only. Tenant identity always comes from the authenticated token;
client-supplied tenant_id in CSV rows is overwritten, never trusted.
PII columns are dropped and residual PII patterns redacted BEFORE disk.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from pathlib import Path

PII_COLUMNS = frozenset({
    "buyer_name", "customer_name", "nama_pembeli", "no_hp", "phone",
    "telepon", "email", "alamat", "address", "nik", "npwp", "ktp",
})
_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"(?<!\d)(?:\+62|62|0)8\d{7,12}(?!\d)"), "[phone]"),
    (re.compile(r"(?<!\d)\d{16}(?!\d)"), "[nik]"),
    (re.compile(r"(?<!\d)\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}(?!\d)"), "[npwp]"),
]
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.csv$")
MAX_CSV_BYTES = 16 * 1024 * 1024
MAX_ROWS = 100_000


class GrowthOSError(ValueError):
    """400-class rejection with a stable machine-readable code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def redact_cell(value: str) -> str:
    for pattern, replacement in _PATTERNS:
        value = pattern.sub(replacement, value)
    return value


def sanitize_csv(raw: bytes, tenant_id: str) -> tuple[bytes, dict]:
    """Drop PII columns, redact residual PII, force tenant_id from token."""
    if not tenant_id or not tenant_id.strip():
        raise GrowthOSError("empty_tenant")
    if len(raw) > MAX_CSV_BYTES:
        raise GrowthOSError("csv_too_large")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise GrowthOSError("csv_not_utf8") from None
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise GrowthOSError("csv_no_header")
    kept = [f for f in reader.fieldnames if f.strip().lower() not in PII_COLUMNS]
    dropped = [f for f in reader.fieldnames if f.strip().lower() in PII_COLUMNS]
    if "tenant_id" not in kept:
        kept = ["tenant_id", *kept]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=kept)
    writer.writeheader()
    rows = 0
    for row in reader:
        rows += 1
        if rows > MAX_ROWS:
            raise GrowthOSError("csv_too_many_rows")
        clean = {k: redact_cell(str(row.get(k) or "")) for k in kept}
        clean["tenant_id"] = tenant_id  # token wins, always
        writer.writerow(clean)
    if rows == 0:
        raise GrowthOSError("csv_no_rows")
    return out.getvalue().encode("utf-8"), {
        "rows": rows, "dropped_pii_columns": dropped, "tenant_id": tenant_id,
    }


def tenant_dir(root: Path, tenant_id: str) -> Path:
    digest = hashlib.sha256(tenant_id.encode("utf-8")).hexdigest()[:32]
    return Path(root) / digest


def store_csv(root: Path, tenant_id: str, filename: str, raw: bytes) -> dict:
    if not _SAFE_NAME.match(filename or "") or ".." in filename:
        raise GrowthOSError("bad_filename")
    clean, meta = sanitize_csv(raw, tenant_id)
    directory = tenant_dir(root, tenant_id)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / filename
    if target.is_symlink() or directory.is_symlink():
        raise GrowthOSError("symlink_rejected")
    if target.resolve().parent != directory.resolve():
        raise GrowthOSError("path_escape")
    target.write_bytes(clean)
    return {**meta, "dataset_ref": filename,
            "sha256": hashlib.sha256(clean).hexdigest()}


def read_dataset(root: Path, tenant_id: str, dataset_ref: str) -> list[dict]:
    """IDOR guard: another tenant's ref resolves inside own dir -> 0 rows."""
    if not _SAFE_NAME.match(dataset_ref or "") or ".." in dataset_ref:
        raise GrowthOSError("bad_filename")
    if not tenant_id or not tenant_id.strip():
        raise GrowthOSError("empty_tenant")
    directory = tenant_dir(root, tenant_id)
    target = directory / dataset_ref
    if target.is_symlink() or directory.is_symlink():
        raise GrowthOSError("symlink_rejected")
    if not target.is_file():
        return []
    rows = list(csv.DictReader(io.StringIO(target.read_text(encoding="utf-8"))))
    return [r for r in rows if r.get("tenant_id") == tenant_id]


def require_scope(scopes, needed: str) -> None:
    if needed not in scopes:
        raise GrowthOSError("insufficient_scope")


CONSOLE_HTML = """<!doctype html><html lang="id"><head><meta charset="utf-8">
<title>RusaAI Growth OS</title></head><body>
<h1>RusaAI Growth OS</h1>
<p>58 tool aktif terbukti dari katalog rancangan 68 &middot; 289+ test &middot;
gerbang 10/13 &middot; belum production-ready &middot; analis, bukan auditor.</p>
<p>Unggah CSV marketplace: scope bi.write wajib, kolom PII dibuang dan
disamarkan sebelum menyentuh disk, tenant dipaksa dari token.</p>
</body></html>"""

CSP = ("default-src 'none'; style-src 'unsafe-inline'; "
       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
