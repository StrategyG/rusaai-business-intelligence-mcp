"""Unit test untuk PersistentAuditLog dan PersistentApprovalLedger."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from rusaai_bi_mcp.persistent_store import (
    GENESIS_PREV_HASH,
    PersistentApprovalLedger,
    PersistentAuditLog,
)


def _read_all_db_bytes(db_file: Path) -> bytes:
    """Membaca seluruh byte file DB utama beserta file pendamping WAL/SHM bila ada."""
    chunks: list[bytes] = []
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{db_file}{suffix}")
        if candidate.exists():
            chunks.append(candidate.read_bytes())
    return b"".join(chunks)


class TestPersistentAuditLog(unittest.TestCase):
    """Pengujian integritas rantai, ketahanan restart, dan kerahasiaan payload audit."""

    def test_append_three_events_verify_and_persist_after_restart(self) -> None:
        """Menambah 3 event harus verify True dan tetap valid setelah tutup-buka ulang."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "nested" / "audit.db"
            log = PersistentAuditLog(str(db_path))
            try:
                ev1 = log.append("t1", "u1", "query_kpi", {"metric": "revenue", "b": 2, "a": 1})
                ev2 = log.append("t1", "u2", "export_report", {"format": "csv"})
                ev3 = log.append("t2", "u3", "approve_budget", {"amount": 500000})

                self.assertEqual(ev1["seq"], 1)
                self.assertEqual(ev1["prev_hash"], GENESIS_PREV_HASH)
                self.assertEqual(ev2["prev_hash"], ev1["event_hash"])
                self.assertEqual(ev3["prev_hash"], ev2["event_hash"])
                self.assertEqual(log.count(), 3)
                self.assertTrue(log.verify())
            finally:
                log.close()

            reopened = PersistentAuditLog(str(db_path))
            try:
                self.assertEqual(reopened.count(), 3)
                self.assertTrue(reopened.verify())
            finally:
                reopened.close()

    def test_direct_sqlite_tamper_action_breaks_verify(self) -> None:
        """Manipulasi kolom action langsung via sqlite3 harus membuat verify False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "audit_tamper.db"
            log = PersistentAuditLog(str(db_path))
            try:
                log.append("t1", "u1", "create_order", {"id": 1})
                log.append("t1", "u1", "approve_order", {"id": 1})
                log.append("t1", "u2", "close_order", {"id": 1})
                self.assertTrue(log.verify())
            finally:
                log.close()

            raw_conn = sqlite3.connect(str(db_path))
            try:
                raw_conn.execute(
                    "UPDATE audit_events SET action = ? WHERE seq = 2",
                    ("bypass_order",),
                )
                raw_conn.commit()
            finally:
                raw_conn.close()

            reopened = PersistentAuditLog(str(db_path))
            try:
                self.assertFalse(reopened.verify())
            finally:
                reopened.close()

    def test_seq_gap_breaks_verify(self) -> None:
        """Penghapusan baris di tengah rantai membuat celah seq dan verify False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "audit_gap.db"
            log = PersistentAuditLog(str(db_path))
            try:
                log.append("t1", "u1", "step_1", {"step": 1})
                log.append("t1", "u1", "step_2", {"step": 2})
                log.append("t1", "u1", "step_3", {"step": 3})
            finally:
                log.close()

            raw_conn = sqlite3.connect(str(db_path))
            try:
                raw_conn.execute("DELETE FROM audit_events WHERE seq = 2")
                raw_conn.commit()
            finally:
                raw_conn.close()

            reopened = PersistentAuditLog(str(db_path))
            try:
                self.assertFalse(reopened.verify())
            finally:
                reopened.close()

    def test_raw_payload_not_present_in_db_file_bytes(self) -> None:
        """String rahasia pada payload mentah tidak boleh muncul di byte file DB."""
        secret_value = "RAHASIA_PAYLOAD_KLIEN_99887766"
        payload = {"secret_note": secret_value, "amount": 1250000}
        expected_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
                "utf-8"
            )
        ).hexdigest()

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "audit_secret.db"
            log = PersistentAuditLog(str(db_path))
            try:
                event = log.append("t1", "u1", "sensitive_op", payload)
                self.assertEqual(event["payload_hash"], expected_hash)
            finally:
                log.close()

            raw_bytes = _read_all_db_bytes(db_path)
            self.assertNotIn(secret_value.encode("utf-8"), raw_bytes)
            self.assertIn(expected_hash.encode("utf-8"), raw_bytes)

    def test_memory_mode_and_concurrent_appends(self) -> None:
        """Mode :memory: bekerja dan penulisan paralel tetap menjaga rantai valid."""
        log = PersistentAuditLog(":memory:")
        try:
            self.assertTrue(log.verify())
            self.assertEqual(log.count(), 0)

            errors: list[Exception] = []

            def worker(idx: int) -> None:
                try:
                    for j in range(5):
                        log.append("t_mem", f"worker_{idx}", "batch_op", {"w": idx, "j": j})
                except Exception as exc:
                    errors.append(exc)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(errors, [])
            self.assertEqual(log.count(), 20)
            self.assertTrue(log.verify())
        finally:
            log.close()


class TestPersistentApprovalLedger(unittest.TestCase):
    """Pengujian konsumsi sekali pakai, anti-replay lintas restart, dan keamanan token."""

    def test_consume_once_anti_replay_and_restart(self) -> None:
        """Konsumsi pertama True, kedua False, termasuk setelah tutup-buka ulang."""
        token = "approval-token-rahasia-001"
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "nested_ledger" / "approvals.db"
            ledger = PersistentApprovalLedger(str(db_path))
            try:
                self.assertTrue(ledger.consume_once(token, "actor_1", "payout_approve"))
                self.assertFalse(ledger.consume_once(token, "actor_1", "payout_approve"))
                self.assertEqual(ledger.count(), 1)
            finally:
                ledger.close()

            reopened = PersistentApprovalLedger(str(db_path))
            try:
                self.assertFalse(reopened.consume_once(token, "actor_2", "payout_approve"))
                self.assertEqual(reopened.count(), 1)
                self.assertTrue(
                    reopened.consume_once("approval-token-baru-002", "actor_2", "payout_approve")
                )
                self.assertEqual(reopened.count(), 2)
            finally:
                reopened.close()

    def test_raw_token_not_stored_in_db(self) -> None:
        """Token mentah tidak boleh tersimpan di tabel maupun byte file DB."""
        raw_token = "TOKEN_MENTAH_SUPER_RAHASIA_XYZ123"
        expected_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "approvals_secret.db"
            ledger = PersistentApprovalLedger(str(db_path))
            try:
                self.assertTrue(ledger.consume_once(raw_token, "admin_1", "delete_tenant"))
            finally:
                ledger.close()

            raw_bytes = _read_all_db_bytes(db_path)
            self.assertNotIn(raw_token.encode("utf-8"), raw_bytes)

            raw_conn = sqlite3.connect(str(db_path))
            try:
                rows = raw_conn.execute(
                    "SELECT token_hash, actor_id, action FROM consumed_approvals"
                ).fetchall()
            finally:
                raw_conn.close()

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][0], expected_hash)
            self.assertEqual(rows[0][1], "admin_1")
            self.assertEqual(rows[0][2], "delete_tenant")

    def test_empty_token_raises_value_error(self) -> None:
        """Token kosong atau hanya spasi harus memicu ValueError."""
        ledger = PersistentApprovalLedger(":memory:")
        try:
            with self.assertRaises(ValueError):
                ledger.consume_once("", "actor_1", "approve")
            with self.assertRaises(ValueError):
                ledger.consume_once("   ", "actor_1", "approve")
            self.assertEqual(ledger.count(), 0)
        finally:
            ledger.close()

    def test_concurrent_consume_once_only_single_winner(self) -> None:
        """Konsumsi token yang sama secara bersamaan hanya boleh menghasilkan satu True."""
        ledger = PersistentApprovalLedger(":memory:")
        try:
            results: list[bool] = []
            results_lock = threading.Lock()
            barrier = threading.Barrier(6)

            def worker(idx: int) -> None:
                barrier.wait()
                ok = ledger.consume_once("shared-race-token", f"actor_{idx}", "transfer")
                with results_lock:
                    results.append(ok)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(results.count(True), 1)
            self.assertEqual(results.count(False), 5)
            self.assertEqual(ledger.count(), 1)
        finally:
            ledger.close()


if __name__ == "__main__":
    unittest.main()