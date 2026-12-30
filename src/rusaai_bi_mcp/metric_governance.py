"""Metric governance: canonical versioned definitions, freshness SLA, lineage.

Design by ChatGPT (temporary chat, high reasoning) 2026-12-31; implemented and
QC'd by Muse. Stdlib only.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from threading import RLock


class MetricValidationError(ValueError):
    pass


class DuplicateMetricError(MetricValidationError):
    pass


class LineageCycleError(ValueError):
    pass


class FreshnessStatus(str, Enum):
    FRESH = "segar"
    LATE = "terlambat"
    EXPIRED = "kedaluwarsa"


@dataclass(frozen=True)
class MetricDefinition:
    metric_id: str
    name: str
    version: str
    definition: str
    unit: str
    grain: str
    owner: str
    source: str
    active: bool = True
    upstream: tuple = ()
    sla: timedelta = timedelta(hours=1)

    def validate(self):
        for f in ("metric_id", "name", "version", "definition", "unit",
                  "grain", "owner", "source"):
            if not str(getattr(self, f)).strip():
                raise MetricValidationError(f"empty_field:{f}")
        if self.sla <= timedelta(0):
            raise MetricValidationError("sla_must_be_positive")
        if self.metric_id in self.upstream:
            raise LineageCycleError("self_reference")


class MetricRegistry:
    """One active canonical definition per metric_id; lineage is a DAG."""

    def __init__(self):
        self._lock = RLock()
        self._by_id_version = {}
        self._active = {}

    def register(self, metric: MetricDefinition):
        metric.validate()
        with self._lock:
            key = (metric.metric_id, metric.version)
            if key in self._by_id_version:
                raise DuplicateMetricError(f"duplicate_version:{key}")
            if metric.active and metric.metric_id in self._active:
                raise DuplicateMetricError(
                    f"active_definition_exists:{metric.metric_id}")
            self._by_id_version[key] = metric
            if metric.active:
                self._active[metric.metric_id] = metric
            try:
                self._check_cycles()
            except LineageCycleError:
                del self._by_id_version[key]
                self._active.pop(metric.metric_id, None)
                raise
            return metric

    def get_active(self, metric_id):
        with self._lock:
            return self._active.get(metric_id)

    def list_active(self):
        with self._lock:
            return [self._active[k] for k in sorted(self._active)]

    def _check_cycles(self):
        graph = {m.metric_id: list(m.upstream)
                 for m in self._by_id_version.values()}
        visiting, done = set(), set()

        def visit(node):
            if node in done:
                return
            if node in visiting:
                raise LineageCycleError(f"cycle:{node}")
            visiting.add(node)
            for up in graph.get(node, []):
                visit(up)
            visiting.discard(node)
            done.add(node)

        for node in graph:
            visit(node)

    def trace_origins(self, metric_id):
        """Earliest upstream sources (nodes without upstream), sorted."""
        with self._lock:
            graph = {m.metric_id: list(m.upstream)
                     for m in self._by_id_version.values()}
        origins, seen = set(), set()

        def walk(node):
            if node in seen:
                return
            seen.add(node)
            ups = graph.get(node, [])
            if not ups:
                origins.add(node)
            for up in ups:
                walk(up)

        walk(metric_id)
        return sorted(origins)

    @staticmethod
    def freshness(metric: MetricDefinition, updated_at: datetime,
                  now: datetime = None) -> FreshnessStatus:
        now = now or datetime.now(timezone.utc)
        age = now - updated_at
        if age <= metric.sla:
            return FreshnessStatus.FRESH
        if age <= metric.sla * 2:
            return FreshnessStatus.LATE
        return FreshnessStatus.EXPIRED
