import unittest
from datetime import datetime, timedelta, timezone

from rusaai_bi_mcp.metric_governance import (
    DuplicateMetricError, FreshnessStatus, LineageCycleError,
    MetricDefinition, MetricRegistry, MetricValidationError)
from rusaai_bi_mcp.kill_switch import (
    AuditCallbackError, KillSwitchManager, Operation)


def make(metric_id="revenue", version="1.0", active=True, upstream=()):
    return MetricDefinition(metric_id, "Revenue", version, "net revenue",
                            "IDR", "day", "bi", "orders", active, upstream,
                            timedelta(hours=1))


class MetricTests(unittest.TestCase):
    def test_register_and_active(self):
        r = MetricRegistry(); r.register(make())
        self.assertEqual(r.get_active("revenue").version, "1.0")

    def test_duplicate_active_rejected(self):
        r = MetricRegistry(); r.register(make())
        with self.assertRaises(DuplicateMetricError):
            r.register(make(version="2.0"))

    def test_empty_field_rejected(self):
        with self.assertRaises(MetricValidationError):
            MetricRegistry().register(make(metric_id=" "))

    def test_cycle_rejected_and_rolled_back(self):
        r = MetricRegistry()
        r.register(make("a", upstream=("b",)))
        with self.assertRaises(LineageCycleError):
            r.register(make("b", upstream=("a",)))
        self.assertIsNone(r.get_active("b"))

    def test_trace_origins(self):
        r = MetricRegistry()
        r.register(make("raw"))
        r.register(make("mid", upstream=("raw",)))
        r.register(make("top", upstream=("mid",)))
        self.assertEqual(r.trace_origins("top"), ["raw"])

    def test_freshness(self):
        now = datetime.now(timezone.utc); m = make()
        self.assertIs(MetricRegistry.freshness(m, now, now), FreshnessStatus.FRESH)
        self.assertIs(MetricRegistry.freshness(
            m, now - timedelta(minutes=90), now), FreshnessStatus.LATE)
        self.assertIs(MetricRegistry.freshness(
            m, now - timedelta(hours=3), now), FreshnessStatus.EXPIRED)


class KillSwitchTests(unittest.TestCase):
    def enabled_manager(self):
        ks = KillSwitchManager()
        for level, subj in (("global", "*"), ("tenant", "t1"),
                            ("connector", "shopee"), ("tool", "upload")):
            ks.set_enabled(level, subj, True)
        return ks

    def test_write_unknown_denied_read_allowed(self):
        ks = KillSwitchManager()
        self.assertFalse(ks.is_allowed(Operation.WRITE, "t1", "c", "x"))
        self.assertTrue(ks.is_allowed(Operation.READ, "t1", "c", "x"))

    def test_all_enabled_write_allowed(self):
        self.assertTrue(self.enabled_manager().is_allowed(
            Operation.WRITE, "t1", "shopee", "upload"))

    def test_any_level_disabled_denies_both(self):
        ks = self.enabled_manager()
        ks.set_enabled("tenant", "t1", False)
        self.assertFalse(ks.is_allowed(Operation.READ, "t1", "shopee", "upload"))
        self.assertFalse(ks.is_allowed(Operation.WRITE, "t1", "shopee", "upload"))

    def test_audit_callback_failure_raises(self):
        def boom(_):
            raise RuntimeError("audit down")
        ks = KillSwitchManager([boom])
        with self.assertRaises(AuditCallbackError):
            ks.is_allowed(Operation.READ, "t1", "c", "x")


if __name__ == "__main__":
    unittest.main()
