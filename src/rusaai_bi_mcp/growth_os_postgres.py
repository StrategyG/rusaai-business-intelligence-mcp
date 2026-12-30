"""Optional PostgreSQL storage for sanitized Growth OS datasets."""

import csv
import hashlib
import io
from contextlib import contextmanager
from threading import Lock

from .growth_os import GrowthOSError, sanitize_csv, validate_dataset_ref


class GrowthStorageUnavailable(RuntimeError):
    """Safe storage failure without database or DSN details."""


class PostgresGrowthStore:
    def __init__(self, dsn: str) -> None:
        try:
            import psycopg
        except ImportError:
            raise RuntimeError("RUSA_BI_PG_DSN requires psycopg 3") from None
        self._driver = psycopg
        self._dsn = dsn
        self._lock = Lock()
        self._connection = None
        self._closed = False

    @contextmanager
    def _transaction(self, tenant_id: str):
        if not tenant_id or not tenant_id.strip():
            raise GrowthOSError("empty_tenant")
        with self._lock:
            if self._closed:
                raise GrowthStorageUnavailable()
            try:
                if self._connection is None:
                    self._connection = self._driver.connect(
                        self._dsn, autocommit=True, connect_timeout=5,
                    )
                with self._connection.transaction():
                    self._connection.execute(
                        "SELECT set_config('app.tenant_id', %s, true), "
                        "set_config('statement_timeout', '5000', true)",
                        (tenant_id,),
                    )
                    yield self._connection
            except (self._driver.Error, ValueError):
                self._disconnect()
                raise GrowthStorageUnavailable() from None

    def _disconnect(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._disconnect()

    def read_dataset(self, tenant_id: str, ref: str) -> list[dict]:
        validate_dataset_ref(ref)
        with self._transaction(tenant_id) as connection:
            row = connection.execute(
                "SELECT csv_payload FROM growth_datasets "
                "WHERE tenant_id = %s AND dataset_ref = %s",
                (tenant_id, ref),
            ).fetchone()
        return list(csv.DictReader(io.StringIO(row[0]))) if row and row[0] else []

    def store_csv(self, tenant_id: str, filename: str, raw: bytes) -> dict:
        validate_dataset_ref(filename)
        clean, meta = sanitize_csv(raw, tenant_id)
        digest = hashlib.sha256(clean).hexdigest()
        with self._transaction(tenant_id) as connection:
            connection.execute(
                """
                INSERT INTO growth_datasets
                    (tenant_id, dataset_ref, sha256, row_count, csv_payload)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (tenant_id, dataset_ref) DO UPDATE SET
                    sha256 = EXCLUDED.sha256, row_count = EXCLUDED.row_count,
                    csv_payload = EXCLUDED.csv_payload
                """,
                (tenant_id, filename, digest, meta["rows"], clean.decode("utf-8")),
            )
        return {**meta, "dataset_ref": filename, "sha256": digest}
