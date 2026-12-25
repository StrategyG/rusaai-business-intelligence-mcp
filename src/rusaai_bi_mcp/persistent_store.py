"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Penyimpanan persisten berbasis SQLite untuk Audit Log dan Approval Ledger.

Modul ini menyediakan dua komponen persisten dengan pustaka standar Python 3.11+:
1. PersistentAuditLog: rantai hash audit anti-manipulasi tanpa menyimpan payload mentah.
2. PersistentApprovalLedger: buku besar konsumsi token persetujuan sekali pakai.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any

GENESIS_PREV_HASH: str = "0" * 64


def _canonical_json(data: dict[str, Any]) -> str:
    """Mengubah kamus menjadi string JSON kanonis yang deterministik.

    Kunci diurutkan dan pemisah dirapatkan tanpa spasi agar hash konsisten.
    Nilai NaN/Infinity ditolak untuk menjaga determinisme serialisasi.
    """
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _sha256_hex(text: str) -> str:
    """Menghitung hash SHA-256 dalam format heksadesimal huruf kecil."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _prepare_db_path(db_path: str) -> str:
    """Memvalidasi path basis data dan membuat direktori induk bila berupa file."""
    if not isinstance(db_path, str) or not db_path.strip():
        raise ValueError("db_path harus berupa string tidak kosong.")

    if db_path == ":memory:":
        return db_path

    path_obj = Path(db_path).expanduser()
    parent = path_obj.parent
    if str(parent) not in ("", "."):
        parent.mkdir(parents=True, exist_ok=True)
    return str(path_obj)


def _open_sqlite_connection(db_path: str) -> sqlite3.Connection:
    """Membuka koneksi SQLite dengan mode WAL, synchronous=FULL, dan transaksi manual."""
    resolved_path = _prepare_db_path(db_path)
    conn = sqlite3.connect(
        resolved_path,
        timeout=5.0,
        isolation_level=None,
        check_same_thread=False,
    )
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=FULL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


class PersistentAuditLog:
    """Audit log persisten berbasis SQLite dengan rantai hash kriptografis.

    Payload mentah tidak pernah disimpan ke basis data; hanya digest SHA-256
    dari JSON kanonis payload yang dicatat bersama rantai prev_hash/event_hash.
    """

    def __init__(self, db_path: str) -> None:
        """Menginisialisasi koneksi SQLite dan membuat tabel audit_events bila belum ada."""
        self._db_path: str = db_path
        self._lock: threading.Lock = threading.Lock()
        self._closed: bool = False
        self._conn: sqlite3.Connection = _open_sqlite_connection(db_path)
        self._init_schema()

    def _init_schema(self) -> None:
        """Membuat skema tabel audit_events jika belum tersedia."""
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    tenant_id TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    payload_hash TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                )
                """
            )

    def _ensure_open(self) -> None:
        """Memastikan koneksi basis data masih terbuka sebelum operasi."""
        if self._closed:
            raise RuntimeError("Koneksi PersistentAuditLog sudah ditutup.")

    def append(
        self,
        tenant_id: str,
        actor_id: str,
        action: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Menambahkan satu entri audit secara atomik dan thread-safe.

        Penulisan dijalankan dalam transaksi BEGIN IMMEDIATE. Payload mentah
        hanya diubah menjadi payload_hash (SHA-256 JSON kanonis) dan tidak disimpan.
        """
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id harus berupa string tidak kosong.")
        if not isinstance(actor_id, str) or not actor_id.strip():
            raise ValueError("actor_id harus berupa string tidak kosong.")
        if not isinstance(action, str) or not action.strip():
            raise ValueError("action harus berupa string tidak kosong.")
        if not isinstance(payload, dict):
            raise TypeError("payload harus berupa dict.")

        payload_hash = _sha256_hex(_canonical_json(payload))

        with self._lock:
            self._ensure_open()
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                last_row = self._conn.execute(
                    "SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1"
                ).fetchone()
                prev_hash = (
                    str(last_row[0]) if last_row is not None else GENESIS_PREV_HASH
                )
                ts = time.time()
                event_body = {
                    "ts": ts,
                    "tenant_id": tenant_id,
                    "actor_id": actor_id,
                    "action": action,
                    "payload_hash": payload_hash,
                }
                event_hash = _sha256_hex(prev_hash + _canonical_json(event_body))

                cursor = self._conn.execute(
                    """
                    INSERT INTO audit_events (
                        ts, tenant_id, actor_id, action, payload_hash, prev_hash, event_hash
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (ts, tenant_id, actor_id, action, payload_hash, prev_hash, event_hash),
                )
                seq = cursor.lastrowid
                if seq is None:
                    raise RuntimeError("Gagal memperoleh nomor urut seq dari SQLite.")
                self._conn.execute("COMMIT")
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

        return {
            "seq": int(seq),
            "ts": ts,
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "action": action,
            "payload_hash": payload_hash,
            "prev_hash": prev_hash,
            "event_hash": event_hash,
        }

    def verify(self) -> bool:
        """Memverifikasi integritas seluruh rantai audit dari seq terkecil.

        Mengembalikan False jika terdapat celah nomor urut seq, penghapusan
        baris (termasuk baris terakhir), ketidaksesuaian prev_hash, atau
        ketidakcocokan event_hash hasil hitung ulang.
        """
        with self._lock:
            self._ensure_open()
            self._conn.execute("BEGIN DEFERRED")
            try:
                rows = self._conn.execute(
                    """
                    SELECT seq, ts, tenant_id, actor_id, action,
                           payload_hash, prev_hash, event_hash
                    FROM audit_events
                    ORDER BY seq ASC
                    """
                ).fetchall()
                seq_row = self._conn.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name = 'audit_events'"
                ).fetchone()
            finally:
                if self._conn.in_transaction:
                    self._conn.execute("COMMIT")

        expected_seq = 1
        expected_prev_hash = GENESIS_PREV_HASH

        for row in rows:
            seq, ts, tenant_id, actor_id, action, payload_hash, prev_hash, event_hash = row
            if (
                not isinstance(seq, int)
                or not isinstance(ts, (int, float))
                or not isinstance(tenant_id, str)
                or not isinstance(actor_id, str)
                or not isinstance(action, str)
                or not isinstance(payload_hash, str)
                or not isinstance(prev_hash, str)
                or not isinstance(event_hash, str)
            ):
                return False

            if seq != expected_seq:
                return False
            if prev_hash != expected_prev_hash:
                return False

            event_body = {
                "ts": float(ts),
                "tenant_id": tenant_id,
                "actor_id": actor_id,
                "action": action,
                "payload_hash": payload_hash,
            }
            expected_event_hash = _sha256_hex(prev_hash + _canonical_json(event_body))
            if event_hash != expected_event_hash:
                return False

            expected_prev_hash = event_hash
            expected_seq += 1

        last_seq = expected_seq - 1
        if seq_row is not None:
            recorded_seq = seq_row[0]
            if not isinstance(recorded_seq, int) or recorded_seq != last_seq:
                return False
        elif last_seq != 0:
            return False

        return True

    def count(self) -> int:
        """Mengembalikan jumlah total entri pada tabel audit_events."""
        with self._lock:
            self._ensure_open()
            row = self._conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()
            return int(row[0]) if row is not None else 0

    def close(self) -> None:
        """Menutup koneksi SQLite secara aman dan idempoten."""
        with self._lock:
            if not self._closed:
                try:
                    if self._conn.in_transaction:
                        self._conn.execute("ROLLBACK")
                finally:
                    self._conn.close()
                    self._closed = True

    def __enter__(self) -> PersistentAuditLog:
        """Mendukung penggunaan dengan blok with."""
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        """Menutup koneksi saat keluar dari blok with."""
        self.close()


class PersistentApprovalLedger:
    """Buku besar persisten untuk mencegah replay token persetujuan.

    Hanya digest SHA-256 dari token yang disimpan sebagai PRIMARY KEY agar
    token mentah tidak pernah tercatat di disk dan konsumsi ulang ditolak.
    """

    def __init__(self, db_path: str) -> None:
        """Menginisialisasi koneksi SQLite dan membuat tabel consumed_approvals."""
        self._db_path: str = db_path
        self._lock: threading.Lock = threading.Lock()
        self._closed: bool = False
        self._conn: sqlite3.Connection = _open_sqlite_connection(db_path)
        self._init_schema()

    def _init_schema(self) -> None:
        """Membuat skema tabel consumed_approvals jika belum tersedia."""
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS consumed_approvals (
                    token_hash TEXT PRIMARY KEY,
                    consumed_at REAL NOT NULL,
                    actor_id TEXT NOT NULL,
                    action TEXT NOT NULL
                )
                """
            )

    def _ensure_open(self) -> None:
        """Memastikan koneksi basis data masih terbuka sebelum operasi."""
        if self._closed:
            raise RuntimeError("Koneksi PersistentApprovalLedger sudah ditutup.")

    def consume_once(self, token: str, actor_id: str, action: str) -> bool:
        """Mencatat konsumsi token satu kali saja secara atomik dan thread-safe.

        Mengembalikan True jika token baru pertama kali dikonsumsi, atau False
        jika token sudah pernah tercatat (pelanggaran unik PRIMARY KEY / replay).
        Melempar ValueError apabila token kosong.
        """
        if not isinstance(token, str) or not token.strip():
            raise ValueError("token tidak boleh kosong.")
        if not isinstance(actor_id, str) or not actor_id.strip():
            raise ValueError("actor_id harus berupa string tidak kosong.")
        if not isinstance(action, str) or not action.strip():
            raise ValueError("action harus berupa string tidak kosong.")

        token_hash = _sha256_hex(token)

        with self._lock:
            self._ensure_open()
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                self._conn.execute(
                    """
                    INSERT INTO consumed_approvals (
                        token_hash, consumed_at, actor_id, action
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (token_hash, time.time(), actor_id, action),
                )
                self._conn.execute("COMMIT")
                return True
            except sqlite3.IntegrityError:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                return False
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def count(self) -> int:
        """Mengembalikan jumlah total token yang telah dikonsumsi."""
        with self._lock:
            self._ensure_open()
            row = self._conn.execute(
                "SELECT COUNT(*) FROM consumed_approvals"
            ).fetchone()
            return int(row[0]) if row is not None else 0

    def close(self) -> None:
        """Menutup koneksi SQLite secara aman dan idempoten."""
        with self._lock:
            if not self._closed:
                try:
                    if self._conn.in_transaction:
                        self._conn.execute("ROLLBACK")
                finally:
                    self._conn.close()
                    self._closed = True

    def __enter__(self) -> PersistentApprovalLedger:
        """Mendukung penggunaan dengan blok with."""
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        """Menutup koneksi saat keluar dari blok with."""
        self.close()