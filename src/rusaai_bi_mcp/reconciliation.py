"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Modul rekonsiliasi CSV independen untuk RusaAi Business Intelligence MCP.

Modul ini menyediakan jalur perhitungan yang sepenuhnya terpisah dari
semantic layer untuk memverifikasi akurasi KPI pendapatan bersih (net IDR)
yang dihasilkan oleh server menggunakan pustaka standar Python (csv + Decimal).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import io
from typing import Any

REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {"tenant_id", "date", "amount_idr", "status", "unit", "transaction_id"}
)


@dataclass
class _MonthAccumulator:
    """Akumulator internal per bulan berbasis Decimal sebelum konversi ke int."""

    completed_idr: Decimal = Decimal("0")
    refunded_idr: Decimal = Decimal("0")
    completed_count: int = 0
    refunded_count: int = 0
    excluded_count: int = 0


def _parse_period(date_str: str, row_number: int) -> str:
    """Memvalidasi tanggal berformat YYYY-MM-DD dan mengembalikan periode YYYY-MM."""
    cleaned = date_str.strip()
    if len(cleaned) != 10 or cleaned[4] != "-" or cleaned[7] != "-":
        raise ValueError(
            f"Baris {row_number}: format tanggal harus YYYY-MM-DD, diterima {date_str!r}."
        )
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"Baris {row_number}: tanggal tidak valid {date_str!r}."
        ) from exc
    return f"{parsed.year:04d}-{parsed.month:02d}"


def _parse_amount_idr(raw_amount: str, row_number: int) -> Decimal:
    """Mem-parsing nominal IDR ke Decimal non-negatif yang terbatas (finite)."""
    cleaned = raw_amount.strip()
    if not cleaned:
        raise ValueError(f"Baris {row_number}: kolom amount_idr kosong.")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(
            f"Baris {row_number}: nilai amount_idr tidak valid {raw_amount!r}."
        ) from exc
    if not amount.is_finite():
        raise ValueError(
            f"Baris {row_number}: nilai amount_idr harus berupa angka terbatas."
        )
    if amount < Decimal("0"):
        raise ValueError(
            f"Baris {row_number}: nilai amount_idr tidak boleh negatif ({raw_amount!r})."
        )
    return amount


def _decimal_to_idr_int(value: Decimal) -> int:
    """Membulatkan nilai Decimal ke integer rupiah menggunakan ROUND_HALF_UP."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def reconcile_csv(csv_text: str, tenant_id: str) -> dict[str, Any]:
    """Menghitung rekonsiliasi transaksi bulanan dari teks CSV untuk satu tenant.

    Hanya baris dengan ``tenant_id`` yang cocok yang dihitung ke agregasi bulanan.
    Status ``completed`` menambah ``completed_idr``, status ``refunded`` menambah
    ``refunded_idr``, dan status lainnya dihitung sebagai ``excluded_count`` pada
    bulan terkait. Duplikat ``transaction_id`` dalam tenant yang sama dicatat
    secara terurut naik tanpa menghapus baris dari agregasi agar dampak data
    mentah tetap terlihat saat audit.

    Args:
        csv_text: Isi berkas CSV dengan header wajib ``tenant_id,date,amount_idr,
            status,unit,transaction_id``.
        tenant_id: Pengenal tenant target yang akan direkonsiliasi.

    Returns:
        Kamus hasil rekonsiliasi berisi ``tenant_id``, ``months`` (terurut
        kronologis berdasarkan ``YYYY-MM``), ``total_net_idr``,
        ``other_tenant_rows``, dan ``duplicate_transaction_ids``.

    Raises:
        TypeError: Jika ``csv_text`` atau ``tenant_id`` bukan ``str``.
        ValueError: Jika ``tenant_id`` kosong, header CSV tidak lengkap, atau
            format tanggal/nominal pada baris tenant target tidak valid.
    """
    if not isinstance(csv_text, str):
        raise TypeError("csv_text harus bertipe str.")
    if not isinstance(tenant_id, str):
        raise TypeError("tenant_id harus bertipe str.")

    target_tenant = tenant_id.strip()
    if not target_tenant:
        raise ValueError("tenant_id tidak boleh kosong.")

    normalized_csv = csv_text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(normalized_csv))
    if reader.fieldnames is None:
        raise ValueError("Header CSV tidak ditemukan.")

    missing_columns = sorted(REQUIRED_COLUMNS - set(reader.fieldnames))
    if missing_columns:
        raise ValueError(
            f"Kolom CSV wajib tidak ditemukan: {', '.join(missing_columns)}."
        )

    monthly_acc: dict[str, _MonthAccumulator] = {}
    other_tenant_rows = 0
    seen_tx_ids: set[str] = set()
    duplicate_tx_ids: set[str] = set()

    for row_number, row in enumerate(reader, start=2):
        # Lewati baris kosong penuh (misalnya trailing newline berlebih).
        if all((value or "").strip() == "" for key, value in row.items() if key is not None):
            continue

        row_tenant = (row.get("tenant_id") or "").strip()
        if row_tenant != target_tenant:
            other_tenant_rows += 1
            continue

        tx_id = (row.get("transaction_id") or "").strip()
        if tx_id:
            if tx_id in seen_tx_ids:
                duplicate_tx_ids.add(tx_id)
            else:
                seen_tx_ids.add(tx_id)

        period = _parse_period(row.get("date") or "", row_number)
        bucket = monthly_acc.setdefault(period, _MonthAccumulator())

        status = (row.get("status") or "").strip().lower()
        if status == "completed":
            amount = _parse_amount_idr(row.get("amount_idr") or "", row_number)
            bucket.completed_idr += amount
            bucket.completed_count += 1
        elif status == "refunded":
            amount = _parse_amount_idr(row.get("amount_idr") or "", row_number)
            bucket.refunded_idr += amount
            bucket.refunded_count += 1
        else:
            bucket.excluded_count += 1

    months_result: dict[str, dict[str, int]] = {}
    total_net_idr = 0

    for period in sorted(monthly_acc.keys()):
        acc = monthly_acc[period]
        completed_int = _decimal_to_idr_int(acc.completed_idr)
        refunded_int = _decimal_to_idr_int(acc.refunded_idr)
        net_int = completed_int - refunded_int
        total_net_idr += net_int

        months_result[period] = {
            "completed_idr": completed_int,
            "refunded_idr": refunded_int,
            "net_idr": net_int,
            "completed_count": acc.completed_count,
            "refunded_count": acc.refunded_count,
            "excluded_count": acc.excluded_count,
        }

    return {
        "tenant_id": target_tenant,
        "months": months_result,
        "total_net_idr": total_net_idr,
        "other_tenant_rows": other_tenant_rows,
        "duplicate_transaction_ids": sorted(duplicate_tx_ids),
    }


def compare_kpi(
    reconciled: dict[str, Any],
    period: str,
    server_value_idr: int,
) -> dict[str, Any]:
    """Membandingkan nilai KPI bersih dari server terhadap hasil rekonsiliasi.

    Jika ``period`` tidak ditemukan pada ``reconciled["months"]``, nilai ekspektasi
    otomatis ditetapkan sebesar ``0``. Selisih dihitung sebagai
    ``server_value_idr - expected_net_idr``.

    Args:
        reconciled: Kamus hasil keluaran ``reconcile_csv``.
        period: Periode bulanan berformat ``YYYY-MM``.
        server_value_idr: Nilai KPI pendapatan bersih (IDR) yang dilaporkan server.

    Returns:
        Kamus hasil perbandingan berisi ``period``, ``expected_net_idr``,
        ``server_value_idr``, ``match``, dan ``difference_idr``.

    Raises:
        TypeError: Jika tipe argumen tidak sesuai (termasuk ``bool`` untuk
            ``server_value_idr``).
        ValueError: Jika ``period`` kosong.
    """
    if not isinstance(reconciled, dict):
        raise TypeError("reconciled harus bertipe dict.")
    if not isinstance(period, str):
        raise TypeError("period harus bertipe str.")
    if not isinstance(server_value_idr, int) or isinstance(server_value_idr, bool):
        raise TypeError("server_value_idr harus bertipe int.")

    target_period = period.strip()
    if not target_period:
        raise ValueError("period tidak boleh kosong.")

    months = reconciled.get("months")
    month_data = months.get(target_period) if isinstance(months, dict) else None
    if isinstance(month_data, dict) and "net_idr" in month_data:
        expected_net_idr = int(month_data["net_idr"])
    else:
        expected_net_idr = 0

    difference_idr = server_value_idr - expected_net_idr
    return {
        "period": target_period,
        "expected_net_idr": expected_net_idr,
        "server_value_idr": server_value_idr,
        "match": difference_idr == 0,
        "difference_idr": difference_idr,
    }