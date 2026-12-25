"""Pemeriksaan kualitas data deterministik untuk RusaAi BI MCP."""
# Provenance: modul awal ditulis Gemini Neon (penalaran Tinggi) 25 Des 2026
# atas pembagian tugas vertical slice; diintegrasikan dan diuji ulang oleh Muse.


from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from datetime import date
import math
import re
from typing import Any

DEFAULT_REQUIRED_COLUMNS: tuple[str, ...] = (
    "tenant_id",
    "date",
    "amount_idr",
    "status",
    "unit",
)
VALID_STATUSES: frozenset[str] = frozenset(
    {"completed", "refunded", "cancelled", "pending"}
)
_DATE_PATTERN: re.Pattern[str] = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
    re.ASCII,
)
_FAIL_CODES: frozenset[str] = frozenset(
    {"missing_column", "invalid_date", "invalid_amount", "empty_tenant", "duplicate_transaction_id"}
)
_WARN_CODES: frozenset[str] = frozenset({"unknown_status", "duplicate_rows"})


def _is_valid_calendar_date(value: Any) -> bool:
    """Memvalidasi string tanggal berformat YYYY-MM-DD pada kalender nyata."""
    if not isinstance(value, str) or _DATE_PATTERN.fullmatch(value) is None:
        return False
    year_str, month_str, day_str = value.split("-")
    try:
        date(int(year_str), int(month_str), int(day_str))
    except ValueError:
        return False
    return True


def _is_valid_int(value: Any) -> bool:
    """Memeriksa apakah nilai bertipe int murni (bukan bool)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _freeze_value(value: Any) -> Any:
    """Mengubah nilai Python menjadi representasi hashable dan type-safe.

    Membedakan tipe nilai yang setara secara numerik di Python (misalnya ``1``
    vs ``True`` vs ``1.0``) serta menangani container nested agar deteksi
    duplikat persis bersifat deterministik.
    """
    type_name = type(value).__qualname__
    if isinstance(value, dict):
        frozen_items = tuple(
            sorted(
                ((_freeze_value(k), _freeze_value(v)) for k, v in value.items()),
                key=lambda pair: (repr(pair[0]), repr(pair[1])),
            )
        )
        return (type_name, frozen_items)
    if isinstance(value, (list, tuple)):
        return (type_name, tuple(_freeze_value(item) for item in value))
    if isinstance(value, (set, frozenset)):
        frozen_elems = tuple(
            sorted((_freeze_value(item) for item in value), key=repr)
        )
        return (type_name, frozen_elems)
    if isinstance(value, float) and math.isnan(value):
        return (type_name, "NaN")
    try:
        hash(value)
    except TypeError:
        return (type_name, repr(value))
    return (type_name, value)


def assess_rows(
    rows: list[dict[str, Any]],
    required_columns: Sequence[str] = DEFAULT_REQUIRED_COLUMNS,
) -> dict[str, Any]:
    """Menilai kualitas baris data dan mengembalikan ringkasan isu secara deterministik.

    Urutan pemeriksaan dan urutan keluaran ``issues`` selalu tetap:
    1. ``missing_column`` (fail)
    2. ``invalid_date`` (fail)
    3. ``invalid_amount`` (fail)
    4. ``unknown_status`` (warn)
    5. ``empty_tenant`` (fail)
    6. ``duplicate_rows`` (warn)

    Args:
        rows: Daftar baris data (list of dict) yang akan diaudit.
        required_columns: Urutan nama kolom wajib pada setiap baris.

    Returns:
        Dictionary dengan kunci ``row_count``, ``issues`` (list of dict
        berisi ``code``, ``count``, ``detail``), dan ``quality_status``
        (``"pass"``, ``"warn"``, atau ``"fail"``).

    Raises:
        ValueError: Jika ``rows`` bukan list atau terdapat elemen bukan dict.
    """
    if not isinstance(rows, list):
        raise ValueError("invalid_row")

    req_cols = tuple(required_columns)

    missing_column_rows = 0
    missing_column_names: set[str] = set()
    invalid_date_count = 0
    invalid_amount_count = 0
    unknown_status_count = 0
    unknown_status_values: set[str] = set()
    empty_tenant_count = 0
    row_signatures: Counter[Any] = Counter()

    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid_row")

        missing_in_row = [col for col in req_cols if col not in row]
        if missing_in_row:
            missing_column_rows += 1
            missing_column_names.update(missing_in_row)

        if "date" in row and not _is_valid_calendar_date(row["date"]):
            invalid_date_count += 1

        if "amount_idr" in row and not _is_valid_int(row["amount_idr"]):
            invalid_amount_count += 1

        if "status" in row:
            status_val = row["status"]
            if not isinstance(status_val, str) or status_val not in VALID_STATUSES:
                unknown_status_count += 1
                unknown_status_values.add(repr(status_val))

        if "tenant_id" in row:
            tenant_val = row["tenant_id"]
            if not isinstance(tenant_val, str) or tenant_val.strip() == "":
                empty_tenant_count += 1

        row_signatures[_freeze_value(row)] += 1

    tx_ids = [r["transaction_id"] for r in rows if isinstance(r, dict) and r.get("transaction_id")]
    duplicate_tx_count = len(tx_ids) - len(set(tx_ids))

    duplicate_count = sum(
        freq - 1 for freq in row_signatures.values() if freq > 1
    )

    issues: list[dict[str, Any]] = []

    if missing_column_rows > 0:
        cols_str = ", ".join(sorted(missing_column_names))
        issues.append(
            {
                "code": "missing_column",
                "count": missing_column_rows,
                "detail": (
                    f"Kolom wajib hilang pada {missing_column_rows} baris: "
                    f"{cols_str}"
                ),
            }
        )

    if invalid_date_count > 0:
        issues.append(
            {
                "code": "invalid_date",
                "count": invalid_date_count,
                "detail": (
                    f"{invalid_date_count} baris memiliki tanggal tidak valid "
                    "(harus YYYY-MM-DD kalender nyata)"
                ),
            }
        )

    if invalid_amount_count > 0:
        issues.append(
            {
                "code": "invalid_amount",
                "count": invalid_amount_count,
                "detail": (
                    f"{invalid_amount_count} baris memiliki amount_idr bukan "
                    "integer murni (atau bernilai bool)"
                ),
            }
        )

    if unknown_status_count > 0:
        statuses_str = ", ".join(sorted(unknown_status_values))
        issues.append(
            {
                "code": "unknown_status",
                "count": unknown_status_count,
                "detail": (
                    f"{unknown_status_count} baris memiliki status di luar "
                    f"daftar yang dikenal: {statuses_str}"
                ),
            }
        )

    if empty_tenant_count > 0:
        issues.append(
            {
                "code": "empty_tenant",
                "count": empty_tenant_count,
                "detail": (
                    f"{empty_tenant_count} baris memiliki tenant_id kosong "
                    "atau bukan string non-kosong"
                ),
            }
        )

    if duplicate_tx_count > 0:
        issues.append(
            {
                "code": "duplicate_transaction_id",
                "count": duplicate_tx_count,
                "detail": (
                    f"{duplicate_tx_count} transaction_id muncul lebih dari "
                    "sekali; deduplikasi tidak aman, KPI ditahan"
                ),
            }
        )

    if duplicate_count > 0:
        issues.append(
            {
                "code": "duplicate_rows",
                "count": duplicate_count,
                "detail": (
                    f"Ditemukan {duplicate_count} baris duplikat persis "
                    "terhadap baris sebelumnya"
                ),
            }
        )

    detected_codes = {issue["code"] for issue in issues}
    if detected_codes & _FAIL_CODES:
        quality_status = "fail"
    elif detected_codes & _WARN_CODES:
        quality_status = "warn"
    else:
        quality_status = "pass"

    return {
        "row_count": len(rows),
        "issues": issues,
        "quality_status": quality_status,
    }