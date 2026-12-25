"""Unit test untuk modul backup database SQLite."""

from __future__ import annotations

import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))

from contextlib import closing
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import unittest
from unittest import mock

from rusaai_bi_mcp import backup


def _create_sample_db(db_path: Path, rows: list[tuple[int, str, int]]) -> None:
    """Membuat database SQLite uji berisi tabel ``sales`` dan baris awal."""
    with closing(sqlite3.connect(str(db_path))) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS sales ("
            "id INTEGER PRIMARY KEY, sku TEXT NOT NULL, qty INTEGER NOT NULL)"
        )
        conn.execute("DELETE FROM sales")
        conn.executemany(
            "INSERT INTO sales (id, sku, qty) VALUES (?, ?, ?)", rows
        )
        conn.commit()


def _read_rows(db_path: Path) -> list[tuple[int, str, int]]:
    """Membaca seluruh baris dari tabel ``sales`` terurut berdasarkan id."""
    with closing(sqlite3.connect(str(db_path))) as conn:
        return conn.execute(
            "SELECT id, sku, qty FROM sales ORDER BY id ASC"
        ).fetchall()


class TestSqliteBackup(unittest.TestCase):
    """Kumpulan pengujian unit untuk backup, restore, rotasi, dan SHA-256."""

    def test_backup_modify_and_restore(self) -> None:
        """Memastikan isi database kembali persis seperti saat backup dibuat."""
        initial_rows = [(1, "SKU-A", 10), (2, "SKU-B", 25)]
        modified_rows = [(1, "SKU-A", 999), (3, "SKU-C", 5)]

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src_db = root / "analytics.db"
            backup_dir = root / "backups" / "nested"
            _create_sample_db(src_db, initial_rows)

            backup_path = backup.backup_sqlite(str(src_db), str(backup_dir))
            backup_file = Path(backup_path)

            self.assertTrue(backup_file.is_file())
            self.assertEqual(backup_file.parent, backup_dir)
            self.assertRegex(
                backup_file.name,
                r"^analytics-\d{8}T\d{6}Z(?:-\d+)?\.db$",
            )

            _create_sample_db(src_db, modified_rows)
            self.assertEqual(_read_rows(src_db), modified_rows)

            backup.restore_sqlite(backup_path, str(src_db))
            self.assertEqual(_read_rows(src_db), initial_rows)

    def test_restore_creates_parent_directories(self) -> None:
        """Memastikan restore membuat direktori induk tujuan bila belum ada."""
        expected_rows = [(1, "SKU-X", 42)]

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src_db = root / "source.db"
            backup_dir = root / "backups"
            restored_db = root / "deep" / "dir" / "restored.db"
            _create_sample_db(src_db, expected_rows)

            backup_path = backup.backup_sqlite(str(src_db), str(backup_dir))
            backup.restore_sqlite(backup_path, str(restored_db))

            self.assertTrue(restored_db.is_file())
            self.assertEqual(_read_rows(restored_db), expected_rows)

    def test_rotation_keep_two_keeps_newest_only(self) -> None:
        """Memastikan rotasi keep=2 hanya menyisakan 2 file backup terbaru."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src_db = root / "ledger.db"
            backup_dir = root / "backups"
            backup_dir.mkdir()

            unrelated_file = backup_dir / "other-20260101T000000Z.db"
            unrelated_file.write_bytes(b"unrelated")

            created_paths: list[Path] = []
            for version in range(1, 5):
                _create_sample_db(src_db, [(version, f"V{version}", version * 10)])
                created = Path(
                    backup.backup_sqlite(str(src_db), str(backup_dir), keep=2)
                )
                created_paths.append(created)

            matching_files = [
                p
                for p in backup_dir.iterdir()
                if re.match(r"^ledger-\d{8}T\d{6}Z(?:-\d+)?\.db$", p.name)
            ]
            self.assertEqual(len(matching_files), 2)
            self.assertFalse(created_paths[0].exists())
            self.assertFalse(created_paths[1].exists())
            self.assertTrue(created_paths[2].exists())
            self.assertTrue(created_paths[3].exists())
            self.assertTrue(unrelated_file.exists())

    def test_backup_invalid_keep_raises_value_error(self) -> None:
        """Memastikan nilai keep < 1 atau bool memicu ValueError."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src_db = root / "data.db"
            _create_sample_db(src_db, [(1, "SKU-1", 1)])

            for invalid_keep in (0, -1, False):
                with self.assertRaises(ValueError):
                    backup.backup_sqlite(
                        str(src_db), str(root / "out"), keep=invalid_keep
                    )

    def test_backup_integrity_failure_cleans_up_and_raises(self) -> None:
        """Memastikan kegagalan integrity_check menghapus salinan dan raise RuntimeError."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            src_db = root / "inventory.db"
            backup_dir = root / "backups"
            _create_sample_db(src_db, [(1, "SKU-1", 3)])

            with mock.patch.object(
                backup, "_verify_sqlite_integrity", return_value=False
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "^backup_integrity_failed$"
                ):
                    backup.backup_sqlite(str(src_db), str(backup_dir))

            self.assertEqual(list(backup_dir.glob("*.db")), [])

    def test_restore_corrupted_backup_raises_runtime_error(self) -> None:
        """Memastikan file backup berisi bytes acak ditolak saat restore."""
        original_rows = [(1, "SAFE", 7)]

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            corrupt_db = root / "corrupt.db"
            target_db = root / "target.db"

            corrupt_db.write_bytes(os.urandom(4096))
            _create_sample_db(target_db, original_rows)

            with self.assertRaises(RuntimeError):
                backup.restore_sqlite(str(corrupt_db), str(target_db))

            self.assertEqual(_read_rows(target_db), original_rows)

    def test_sha256_file_matches_manual_calculation(self) -> None:
        """Memastikan hasil sha256_file identik dengan hitungan manual hashlib."""
        payload = b"RusaAi Business Intelligence MCP\n" * 4096
        expected_digest = hashlib.sha256(payload).hexdigest()

        with tempfile.TemporaryDirectory() as tmp_dir:
            sample_file = Path(tmp_dir) / "payload.bin"
            sample_file.write_bytes(payload)

            actual_digest = backup.sha256_file(str(sample_file))
            self.assertEqual(actual_digest, expected_digest)
            self.assertEqual(len(actual_digest), 64)


if __name__ == "__main__":
    unittest.main()