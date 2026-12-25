"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Modul backup, restore, rotasi, dan verifikasi integritas database SQLite."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

_TIMESTAMP_FORMAT = "%Y%m%dT%H%M%SZ"
_COPY_CHUNK_SIZE = 64 * 1024


def _backup_pattern(stem: str) -> re.Pattern[str]:
    """Menyusun pola regex untuk mencocokkan nama file backup berdasarkan stem."""
    return re.compile(rf"^{re.escape(stem)}-(\d{{8}}T\d{{6}}Z)(?:-(\d+))?\.db$")


def _list_matching_backups(
    dest_directory: Path, stem: str
) -> list[tuple[str, int, Path]]:
    """Mencari seluruh file backup di direktori tujuan yang cocok dengan pola stem.

    Args:
        dest_directory: Direktori penyimpanan file backup.
        stem: Nama dasar file database sumber tanpa ekstensi.

    Returns:
        Daftar tuple berisi ``(timestamp_utc, nomor_sufiks, path_file)``.
    """
    pattern = _backup_pattern(stem)
    matches: list[tuple[str, int, Path]] = []
    for entry in dest_directory.iterdir():
        if not entry.is_file():
            continue
        found = pattern.match(entry.name)
        if found is None:
            continue
        ts_part = found.group(1)
        suffix_part = int(found.group(2)) if found.group(2) is not None else 0
        matches.append((ts_part, suffix_part, entry))
    return matches


def _build_backup_path(dest_directory: Path, stem: str, timestamp: str) -> Path:
    """Menentukan path file backup unik dengan sufiks numerik jika terjadi bentrok.

    Args:
        dest_directory: Direktori tujuan backup.
        stem: Nama dasar file database sumber tanpa ekstensi.
        timestamp: Stempel waktu UTC berformat ``YYYYMMDDTHHMMSSZ``.

    Returns:
        Path file tujuan yang belum digunakan.
    """
    existing_same_ts = [
        suffix
        for ts, suffix, _ in _list_matching_backups(dest_directory, stem)
        if ts == timestamp
    ]
    if not existing_same_ts:
        candidate = dest_directory / f"{stem}-{timestamp}.db"
        if not candidate.exists():
            return candidate
        next_suffix = 1
    else:
        next_suffix = max(existing_same_ts) + 1

    while True:
        candidate = dest_directory / f"{stem}-{timestamp}-{next_suffix}.db"
        if not candidate.exists():
            return candidate
        next_suffix += 1


def _verify_sqlite_integrity(db_path: Path) -> bool:
    """Memeriksa integritas file SQLite menggunakan ``PRAGMA integrity_check``.

    Args:
        db_path: Path file database SQLite yang akan diverifikasi.

    Returns:
        ``True`` jika hasil pemeriksaan tepat satu baris bernilai ``"ok"``,
        ``False`` jika file rusak atau gagal dibuka.
    """
    if not db_path.is_file():
        return False
    try:
        with closing(sqlite3.connect(str(db_path))) as conn:
            rows = conn.execute("PRAGMA integrity_check").fetchall()
    except sqlite3.Error:
        return False
    return len(rows) == 1 and len(rows[0]) == 1 and rows[0][0] == "ok"


def _rotate_backups(dest_directory: Path, stem: str, keep: int) -> None:
    """Menyimpan ``keep`` salinan terbaru berpola sama dan menghapus sisanya.

    Args:
        dest_directory: Direktori tempat file backup disimpan.
        stem: Nama dasar file database sumber tanpa ekstensi.
        keep: Jumlah maksimal file backup terbaru yang dipertahankan.
    """
    backups = _list_matching_backups(dest_directory, stem)
    backups.sort(key=lambda item: (item[0], item[1]), reverse=True)
    for _, _, obsolete_path in backups[keep:]:
        obsolete_path.unlink(missing_ok=True)


def backup_sqlite(src_path: str, dest_dir: str, keep: int = 7) -> str:
    """Menyalin database SQLite secara konsisten dengan verifikasi dan rotasi.

    Database sumber disalin memakai ``sqlite3.Connection.backup()`` ke
    ``dest_dir`` dengan nama ``<stem>-<UTC YYYYMMDDTHHMMSSZ>.db`` (ditambah
    sufiks numerik ``-N`` jika terjadi bentrok). Setelah selesai, salinan
    diverifikasi dengan ``PRAGMA integrity_check == "ok"``, lalu dilakukan
    rotasi agar hanya tersisa ``keep`` salinan terbaru berpola nama sama.

    Args:
        src_path: Path file database SQLite sumber.
        dest_dir: Path direktori tujuan penyimpanan salinan backup.
        keep: Jumlah salinan terbaru yang disimpan (wajib ``>= 1``).

    Returns:
        Path string menuju file backup yang berhasil dibuat.

    Raises:
        ValueError: Jika ``keep < 1`` atau bertipe ``bool``.
        FileNotFoundError: Jika ``src_path`` tidak ditemukan.
        RuntimeError: Jika verifikasi integritas salinan gagal
            (``RuntimeError("backup_integrity_failed")``).
    """
    if isinstance(keep, bool) or keep < 1:
        raise ValueError("Parameter keep harus bernilai >= 1.")

    src = Path(src_path)
    if not src.is_file():
        raise FileNotFoundError(f"Database sumber tidak ditemukan: {src_path}")

    dest_directory = Path(dest_dir)
    dest_directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime(_TIMESTAMP_FORMAT)
    backup_file = _build_backup_path(dest_directory, src.stem, timestamp)

    try:
        with (
            closing(sqlite3.connect(str(src))) as src_conn,
            closing(sqlite3.connect(str(backup_file))) as dst_conn,
        ):
            src_conn.backup(dst_conn)
    except Exception:
        backup_file.unlink(missing_ok=True)
        raise

    if not _verify_sqlite_integrity(backup_file):
        backup_file.unlink(missing_ok=True)
        raise RuntimeError("backup_integrity_failed")

    _rotate_backups(dest_directory, src.stem, keep)
    return str(backup_file)


def restore_sqlite(backup_path: str, dest_path: str) -> None:
    """Memulihkan database SQLite dari file backup secara atomik.

    Integritas file backup diperiksa terlebih dahulu menggunakan
    ``PRAGMA integrity_check``. Jika valid, direktori induk ``dest_path`` akan
    dibuat bila belum ada, lalu data disalin ke file sementara di direktori
    tujuan dan dipindahkan secara atomik dengan ``os.replace``.

    Args:
        backup_path: Path file backup SQLite yang akan dipulihkan.
        dest_path: Path file database tujuan.

    Raises:
        FileNotFoundError: Jika ``backup_path`` tidak ditemukan.
        RuntimeError: Jika file backup gagal melewati pemeriksaan integritas.
    """
    src = Path(backup_path)
    if not src.is_file():
        raise FileNotFoundError(f"File backup tidak ditemukan: {backup_path}")

    if not _verify_sqlite_integrity(src):
        raise RuntimeError("backup_integrity_failed")

    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=dst.parent,
            prefix=f".{dst.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            with src.open("rb") as src_file:
                shutil.copyfileobj(src_file, tmp_file, length=_COPY_CHUNK_SIZE)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())

        os.replace(tmp_path, dst)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)

    for sidecar_suffix in ("-wal", "-shm"):
        Path(f"{dst}{sidecar_suffix}").unlink(missing_ok=True)


def sha256_file(path: str | Path) -> str:
    """Menghitung digest SHA-256 heksadesimal dari suatu file.

    Args:
        path: Path menuju file target.

    Returns:
        String heksadesimal huruf kecil sepanjang 64 karakter.

    Raises:
        FileNotFoundError: Jika file tidak ditemukan.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")

    with file_path.open("rb") as file_obj:
        return hashlib.file_digest(file_obj, "sha256").hexdigest()