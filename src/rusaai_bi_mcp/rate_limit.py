"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Modul pembatas laju (rate limiter) jendela geser untuk RusaAi Business Intelligence MCP.

Implementasi bersifat thread-safe, mendukung injeksi clock untuk pengujian
deterministik, serta membersihkan timestamp kedaluwarsa dan kunci kosong saat akses.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
import math
import threading
import time

__all__ = ["SlidingWindowRateLimiter"]


class SlidingWindowRateLimiter:
    """Pembatas laju berbasis algoritma sliding window log per kunci.

    Setiap kunci memiliki antrean timestamp tersendiri. Saat diakses, seluruh
    timestamp yang sudah melewati ``window_seconds`` dibuang; bila antrean
    menjadi kosong, kunci dihapus dari kamus internal untuk membatasi memori.
    """

    def __init__(
        self,
        max_requests: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Menginisialisasi pembatas laju jendela geser.

        Args:
            max_requests: Jumlah maksimum permintaan per jendela (wajib ``>= 1``).
            window_seconds: Durasi jendela geser dalam detik (wajib ``> 0`` dan berhingga).
            clock: Fungsi pemasok waktu monotonik dalam detik.

        Raises:
            ValueError: Jika ``max_requests < 1`` atau ``window_seconds <= 0``/tidak berhingga.
            TypeError: Jika ``clock`` tidak dapat dipanggil.
        """
        if isinstance(max_requests, bool) or not isinstance(max_requests, int) or max_requests < 1:
            raise ValueError("max_requests harus bilangan bulat >= 1")
        if (
            isinstance(window_seconds, bool)
            or not isinstance(window_seconds, (int, float))
            or not math.isfinite(window_seconds)
            or window_seconds <= 0
        ):
            raise ValueError("window_seconds harus angka berhingga > 0")
        if not callable(clock):
            raise TypeError("clock harus berupa fungsi callable")

        self._max_requests: int = max_requests
        self._window_seconds: float = float(window_seconds)
        self._clock: Callable[[], float] = clock
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    @property
    def max_requests(self) -> int:
        """Mengembalikan batas maksimum permintaan dalam satu jendela."""
        return self._max_requests

    @property
    def window_seconds(self) -> float:
        """Mengembalikan durasi jendela geser dalam detik."""
        return self._window_seconds

    def _validate_key(self, key: str) -> None:
        """Memvalidasi bahwa kunci rate limit berupa string non-kosong."""
        if not isinstance(key, str) or not key:
            raise ValueError("key_required")

    def _prune_locked(self, key: str, now: float) -> deque[float] | None:
        """Membuang timestamp kedaluwarsa untuk ``key``; wajib dipanggil di dalam lock.

        Menghapus ``key`` dari ``self._buckets`` apabila tidak ada lagi timestamp aktif.
        """
        bucket = self._buckets.get(key)
        if bucket is None:
            return None

        cutoff = now - self._window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if not bucket:
            del self._buckets[key]
            return None
        return bucket

    def allow(self, key: str) -> bool:
        """Memeriksa dan mencatat permintaan untuk ``key`` bila masih di bawah batas.

        Jika jumlah permintaan aktif dalam jendela geser sudah mencapai batas,
        mengembalikan ``False`` tanpa mencatat timestamp baru.

        Args:
            key: Kunci pembatasan laju (misalnya ``tenant_id`` atau ``actor_id``).

        Returns:
            ``True`` jika permintaan diizinkan, ``False`` jika ditolak.

        Raises:
            ValueError: Jika ``key`` bukan string non-kosong.
        """
        self._validate_key(key)
        with self._lock:
            now = float(self._clock())
            bucket = self._prune_locked(key, now)
            if bucket is not None and len(bucket) >= self._max_requests:
                return False

            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket
            bucket.append(now)
            return True

    def remaining(self, key: str) -> int:
        """Menghitung sisa kuota permintaan yang tersedia untuk ``key`` saat ini.

        Sekaligus membersihkan timestamp kedaluwarsa dan menghapus kunci bila kosong.

        Args:
            key: Kunci pembatasan laju.

        Returns:
            Jumlah permintaan yang masih diizinkan dalam jendela aktif saat ini.

        Raises:
            ValueError: Jika ``key`` bukan string non-kosong.
        """
        self._validate_key(key)
        with self._lock:
            now = float(self._clock())
            bucket = self._prune_locked(key, now)
            used = len(bucket) if bucket is not None else 0
            return max(0, self._max_requests - used)