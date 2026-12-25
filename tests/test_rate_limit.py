"""Unit test untuk modul rate_limit.py."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import math
import threading
import unittest

from rusaai_bi_mcp.rate_limit import SlidingWindowRateLimiter


class FakeClock:
    """Jam buatan deterministik yang dapat dimajukan secara manual."""

    def __init__(self, initial: float = 0.0) -> None:
        self._now = float(initial)

    def __call__(self) -> float:
        return self._now

    def advance(self, seconds: float) -> None:
        """Memajukan waktu buatan sebesar ``seconds`` detik."""
        self._now += float(seconds)


class TestSlidingWindowRateLimiter(unittest.TestCase):
    """Pengujian SlidingWindowRateLimiter."""

    def test_constructor_validation(self) -> None:
        """Konstruktor menolak parameter batas, jendela, atau clock yang tidak valid."""
        for bad_max in (0, -1, -100, True, False, 2.5):
            with self.subTest(bad_max=bad_max):
                with self.assertRaises(ValueError):
                    SlidingWindowRateLimiter(bad_max, 10.0)  # type: ignore[arg-type]

        for bad_window in (0, 0.0, -5.0, math.nan, math.inf, -math.inf, True):
            with self.subTest(bad_window=bad_window):
                with self.assertRaises(ValueError):
                    SlidingWindowRateLimiter(5, bad_window)  # type: ignore[arg-type]

        with self.assertRaises(TypeError):
            SlidingWindowRateLimiter(5, 10.0, clock="bukan-callable")  # type: ignore[arg-type]

    def test_limit_reached_then_allowed_after_window(self) -> None:
        """Permintaan ditolak saat batas tercapai dan lolos lagi sesudah jendela lewat."""
        clock = FakeClock(initial=100.0)
        limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=10.0, clock=clock)

        self.assertEqual(limiter.remaining("tenant-a"), 3)
        self.assertTrue(limiter.allow("tenant-a"))  # t=100
        self.assertEqual(limiter.remaining("tenant-a"), 2)

        clock.advance(2.0)  # t=102
        self.assertTrue(limiter.allow("tenant-a"))
        self.assertEqual(limiter.remaining("tenant-a"), 1)

        clock.advance(3.0)  # t=105
        self.assertTrue(limiter.allow("tenant-a"))
        self.assertEqual(limiter.remaining("tenant-a"), 0)

        # Batas tercapai -> ditolak tanpa dicatat
        clock.advance(1.0)  # t=106
        self.assertFalse(limiter.allow("tenant-a"))
        self.assertEqual(limiter.remaining("tenant-a"), 0)

        # Pada t=110, permintaan t=100 kedaluwarsa (10 detik berlalu), t=102 & t=105 masih aktif
        clock.advance(4.0)  # t=110
        self.assertEqual(limiter.remaining("tenant-a"), 1)
        self.assertTrue(limiter.allow("tenant-a"))  # t=110
        self.assertEqual(limiter.remaining("tenant-a"), 0)
        self.assertFalse(limiter.allow("tenant-a"))

        # Pada t=120, seluruh permintaan lama sudah lewat
        clock.advance(10.0)  # t=120
        self.assertEqual(limiter.remaining("tenant-a"), 3)
        self.assertTrue(limiter.allow("tenant-a"))
        self.assertEqual(limiter.remaining("tenant-a"), 2)

    def test_rejected_request_is_not_recorded(self) -> None:
        """Permintaan yang ditolak tidak memperpanjang pemblokiran pada jendela geser."""
        clock = FakeClock(initial=0.0)
        limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=10.0, clock=clock)

        self.assertTrue(limiter.allow("k1"))  # t=0
        clock.advance(9.0)  # t=9
        self.assertFalse(limiter.allow("k1"))  # ditolak, tidak dicatat

        clock.advance(1.0)  # t=10 -> permintaan t=0 sudah kedaluwarsa
        self.assertEqual(limiter.remaining("k1"), 1)
        self.assertTrue(limiter.allow("k1"))

    def test_keys_are_isolated(self) -> None:
        """Konsumsi kuota pada satu kunci tidak memengaruhi kunci lainnya."""
        clock = FakeClock(initial=0.0)
        limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0, clock=clock)

        self.assertTrue(limiter.allow("tenant-1"))
        self.assertTrue(limiter.allow("tenant-1"))
        self.assertFalse(limiter.allow("tenant-1"))
        self.assertEqual(limiter.remaining("tenant-1"), 0)

        self.assertEqual(limiter.remaining("tenant-2"), 2)
        self.assertTrue(limiter.allow("tenant-2"))
        self.assertEqual(limiter.remaining("tenant-2"), 1)

    def test_expired_keys_evicted_from_memory_on_access(self) -> None:
        """Kunci yang seluruh timestamp-nya kedaluwarsa dihapus dari dict internal saat akses."""
        clock = FakeClock(initial=0.0)
        limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=5.0, clock=clock)

        # Kunci belum pernah dipakai tidak boleh menambah entri di dict
        self.assertEqual(limiter.remaining("unknown-key"), 2)
        self.assertNotIn("unknown-key", limiter._buckets)

        self.assertTrue(limiter.allow("ephemeral-key"))
        self.assertIn("ephemeral-key", limiter._buckets)

        clock.advance(5.0)
        self.assertEqual(limiter.remaining("ephemeral-key"), 2)
        self.assertNotIn("ephemeral-key", limiter._buckets)

    def test_invalid_key_raises_value_error(self) -> None:
        """Kunci kosong atau bukan str memicu ValueError."""
        limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=5.0, clock=FakeClock())
        for bad_key in ("", None, 123):
            with self.subTest(bad_key=bad_key):
                with self.assertRaises(ValueError):
                    limiter.allow(bad_key)  # type: ignore[arg-type]
                with self.assertRaises(ValueError):
                    limiter.remaining(bad_key)  # type: ignore[arg-type]

    def test_thread_safety_under_concurrent_access(self) -> None:
        """Akses paralel dari banyak thread tetap menghormati batas max_requests secara persis."""
        clock = FakeClock(initial=50.0)
        max_allowed = 15
        thread_count = 20
        attempts_per_thread = 5
        limiter = SlidingWindowRateLimiter(
            max_requests=max_allowed,
            window_seconds=60.0,
            clock=clock,
        )

        barrier = threading.Barrier(thread_count)
        results: list[bool] = []
        results_lock = threading.Lock()

        def worker() -> None:
            barrier.wait()
            local_results = [limiter.allow("shared-key") for _ in range(attempts_per_thread)]
            with results_lock:
                results.extend(local_results)

        threads = [threading.Thread(target=worker) for _ in range(thread_count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(len(results), thread_count * attempts_per_thread)
        self.assertEqual(sum(1 for allowed in results if allowed), max_allowed)
        self.assertEqual(limiter.remaining("shared-key"), 0)


if __name__ == "__main__":
    unittest.main()