"""Data gateway CSV terkontrol untuk vertical slice Phase 0/1.

Sumber pertama sesuai default PRD §30: CSV terkontrol. Gateway menegakkan:
- path hanya di dalam direktori data yang dikonfigurasi server (anti
  path traversal; dataset_ref dari pemanggil tidak dipercaya bebas),
- kolom wajib persis, batas jumlah baris,
- isolasi tenant: hanya baris tenant terautentikasi yang keluar,
- lineage: SHA-256 file + nama sumber; freshness: tanggal data terakhir.
"""

from __future__ import annotations

from .seller_data import snapshot, read_bytes
import csv
import hashlib
from pathlib import Path

REQUIRED_COLUMNS = ("tenant_id", "date", "amount_idr", "status", "unit")
OPTIONAL_COLUMNS = ("transaction_id",)
MAX_ROWS = 100_000


class CsvDataGateway:
    def __init__(self, data_dir: str | Path) -> None:
        self._data_dir = Path(data_dir).resolve()

    def load(self, dataset_ref: str, *, authenticated_tenant_id: str) -> dict:
        if not authenticated_tenant_id or not authenticated_tenant_id.strip():
            raise PermissionError("authenticated_tenant_required")
        if not isinstance(dataset_ref, str) or not dataset_ref.strip():
            raise ValueError("dataset_ref_required")
        if dataset_ref == "seller.csv":
            path = snapshot(self._data_dir, authenticated_tenant_id)
            if path.is_symlink():
                raise PermissionError("dataset_outside_data_dir")
            if not path.exists():
                return {"rows": [], "source": {"dataset_ref": dataset_ref}}
        else:
            path = (self._data_dir / dataset_ref).resolve()
        if self._data_dir not in path.parents and path != self._data_dir:
            raise PermissionError("dataset_outside_data_dir")
        if (dataset_ref != "seller.csv" and path.suffix.lower() != ".csv") or not path.is_file():
            raise ValueError("dataset_not_found")

        # Satu snapshot byte: hash dan parsing memakai byte yang sama,
        # sehingga lineage tidak bisa menunjuk file yang berbeda.
        raw = read_bytes(path)
        lineage_hash = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(text.splitlines())
        header = tuple(reader.fieldnames or ())
        if header not in (REQUIRED_COLUMNS, REQUIRED_COLUMNS + OPTIONAL_COLUMNS):
            raise ValueError(
                f"invalid_columns: wajib {','.join(REQUIRED_COLUMNS)}"
                f" (+ opsional {','.join(OPTIONAL_COLUMNS)})"
            )

        rows: list[dict] = []
        total_rows = 0
        other_tenant_rows = 0
        for record in reader:
            total_rows += 1
            if total_rows > MAX_ROWS:
                raise ValueError("row_limit_exceeded")
            if record["tenant_id"] != authenticated_tenant_id:
                other_tenant_rows += 1
                continue
            try:
                amount = int(record["amount_idr"])
            except (TypeError, ValueError):
                raise ValueError("invalid_amount_idr") from None
            rows.append(
                {
                    "tenant_id": record["tenant_id"],
                    "date": record["date"],
                    "amount_idr": amount,
                    "status": record["status"],
                    "unit": record["unit"],
                    **(
                        {"transaction_id": record["transaction_id"]}
                        if "transaction_id" in record and record["transaction_id"]
                        else {}
                    ),
                }
            )

        last_date = max((r["date"] for r in rows), default=None)
        return {
            "rows": rows,
            "source": {
                "dataset_ref": dataset_ref,
                "sha256": lineage_hash,
                "total_rows_in_file": total_rows,
                "rows_for_tenant": len(rows),
                "other_tenant_rows_excluded": other_tenant_rows,
                "freshness_last_date": last_date,
            },
        }
