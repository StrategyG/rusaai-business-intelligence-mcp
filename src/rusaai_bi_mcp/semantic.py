"""Lapisan semantik dan kalkulasi KPI deterministik untuk RusaAi BI MCP."""
# Provenance: modul awal ditulis Gemini Neon (penalaran Tinggi) 25 Des 2026
# atas pembagian tugas vertical slice; diintegrasikan dan diuji ulang oleh Muse.


from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

VALID_STATUSES: frozenset[str] = frozenset(
    {"completed", "refunded", "cancelled", "pending"}
)
_PERIOD_PATTERN: re.Pattern[str] = re.compile(
    r"[0-9]{4}-(0[1-9]|1[0-2])",
    re.ASCII,
)


@dataclass(frozen=True)
class MetricDefinition:
    """Definisi immutable untuk sebuah metrik bisnis pada registry semantik."""

    metric_id: str
    name: str
    formula: str
    formula_version: str
    unit: str
    owner_role: str
    grain: str
    description: str


METRICS: dict[str, MetricDefinition] = {
    "revenue_net_monthly": MetricDefinition(
        metric_id="revenue_net_monthly",
        name="Pendapatan Bersih Bulanan",
        formula=(
            "sum(amount_idr where status=completed) - "
            "sum(amount_idr where status=refunded)"
        ),
        formula_version="kpi-v1",
        unit="IDR",
        owner_role="finance_owner",
        grain="month",
        description=(
            "Total nominal transaksi berstatus completed dikurangi nominal "
            "transaksi berstatus refunded pada periode bulanan (YYYY-MM)."
        ),
    ),
}


def get_metric(metric_id: str) -> MetricDefinition:
    """Mengambil definisi metrik dari registry berdasarkan metric_id.

    Args:
        metric_id: Pengenal unik metrik pada registry METRICS.

    Returns:
        Objek MetricDefinition yang sesuai.

    Raises:
        ValueError: Jika metric_id tidak terdaftar (pesan: "unknown_metric").
    """
    if not isinstance(metric_id, str) or metric_id not in METRICS:
        raise ValueError("unknown_metric")
    return METRICS[metric_id]


def _is_valid_int(value: Any) -> bool:
    """Memeriksa apakah nilai bertipe int murni (bukan bool)."""
    return isinstance(value, int) and not isinstance(value, bool)


def compute_kpi(
    metric_id: str,
    rows: list[dict[str, Any]],
    period: str,
    target: int | None = None,
) -> dict[str, Any]:
    """Menghitung nilai KPI bulanan secara deterministik dari daftar baris data.

    Hanya baris dengan ``date[:7] == period`` yang ikut dievaluasi; baris di
    luar periode diabaikan. Transaksi ``completed`` menambah nilai,
    ``refunded`` mengurangi nilai, sedangkan ``cancelled`` dan ``pending``
    dikecualikan dari kalkulasi namun dicatat jumlahnya di ``excluded_counts``.

    Args:
        metric_id: Pengenal metrik yang terdaftar pada METRICS.
        rows: Daftar baris transaksi (list of dict) yang sudah difilter tenant.
        period: Periode bulanan berformat ``YYYY-MM`` dengan bulan ``01``–``12``.
        target: Nilai target opsional dalam IDR (int non-bool) atau None.

    Returns:
        Dictionary hasil kalkulasi KPI beserta metadata metrik, jumlah baris,
        varians terhadap target, dan daftar caveat faktual.

    Raises:
        ValueError:
            - ``"unknown_metric"`` jika ``metric_id`` tidak dikenal.
            - ``"invalid_period"`` jika ``period`` tidak sesuai pola ``YYYY-MM``.
            - ``"invalid_row"`` jika ``rows`` bukan list of dict atau baris
              dalam periode memiliki ``amount_idr`` bukan int (atau bool)
              maupun ``status`` tidak dikenal.
            - ``"invalid_target"`` jika ``target`` bukan None dan bukan int murni.
    """
    metric = get_metric(metric_id)

    if not isinstance(period, str) or _PERIOD_PATTERN.fullmatch(period) is None:
        raise ValueError("invalid_period")

    if not isinstance(rows, list):
        raise ValueError("invalid_row")

    if target is not None and not _is_valid_int(target):
        raise ValueError("invalid_target")

    completed_sum = 0
    refunded_sum = 0
    row_count = 0
    included_count = 0
    refunded_count = 0
    cancelled_count = 0
    pending_count = 0

    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid_row")

        row_date = row.get("date")
        if not isinstance(row_date, str) or row_date[:7] != period:
            continue

        if "amount_idr" not in row or "status" not in row:
            raise ValueError("invalid_row")

        amount = row["amount_idr"]
        status = row["status"]

        if not _is_valid_int(amount):
            raise ValueError("invalid_row")

        if not isinstance(status, str) or status not in VALID_STATUSES:
            raise ValueError("invalid_row")

        row_count += 1
        if status == "completed":
            completed_sum += amount
            included_count += 1
        elif status == "refunded":
            refunded_sum += amount
            included_count += 1
            refunded_count += 1
        elif status == "cancelled":
            cancelled_count += 1
        elif status == "pending":
            pending_count += 1

    value_idr = completed_sum - refunded_sum

    variance_idr: int | None
    variance_pct: float | None
    if target is None:
        variance_idr = None
        variance_pct = None
    else:
        variance_idr = value_idr - target
        if target == 0:
            variance_pct = None
        else:
            raw_pct = round(variance_idr / target, 4)
            variance_pct = 0.0 if raw_pct == 0.0 else raw_pct

    caveats: list[str] = []
    if row_count == 0:
        caveats.append("no_rows_in_period")
    if refunded_count > 0:
        caveats.append("refunds_deducted")

    return {
        "metric_id": metric.metric_id,
        "period": period,
        "value_idr": value_idr,
        "formula": metric.formula,
        "formula_version": metric.formula_version,
        "unit": metric.unit,
        "owner_role": metric.owner_role,
        "grain": metric.grain,
        "row_count": row_count,
        "included_count": included_count,
        "excluded_counts": {
            "cancelled": cancelled_count,
            "pending": pending_count,
        },
        "target_idr": target,
        "variance_idr": variance_idr,
        "variance_pct": variance_pct,
        "caveats": caveats,
    }