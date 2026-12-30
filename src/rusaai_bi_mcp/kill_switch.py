"""Layered kill switch: global / tenant / connector / tool, fail-closed write.

Design by ChatGPT (temporary chat, high reasoning) 2026-12-31; implemented and
QC'd by Muse. Stdlib only. Unknown status never means enabled for WRITE.
Audit callback failure raises instead of granting permission.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from threading import RLock


class Operation(str, Enum):
    READ = "read"
    WRITE = "write"


class AuditCallbackError(RuntimeError):
    pass


@dataclass(frozen=True)
class AuditEvent:
    timestamp: datetime
    action: str
    scope: str
    subject: str
    operation: str = ""
    allowed: object = None
    reason: str = ""


LEVELS = ("global", "tenant", "connector", "tool")


class KillSwitchManager:
    def __init__(self, audit_callbacks=()):
        self._lock = RLock()
        self._state = {level: {} for level in LEVELS}  # subject -> bool
        self._callbacks = list(audit_callbacks)

    def _audit(self, event):
        errors = []
        for cb in self._callbacks:
            try:
                cb(event)
            except Exception as exc:  # fail closed: never grant on audit error
                errors.append(str(exc))
        if errors:
            raise AuditCallbackError(";".join(errors))

    def set_enabled(self, level, subject, enabled, reason=""):
        if level not in LEVELS:
            raise ValueError(f"unknown_level:{level}")
        with self._lock:
            self._state[level][subject] = bool(enabled)
        self._audit(AuditEvent(datetime.now(timezone.utc),
                               "enable" if enabled else "disable",
                               level, subject, reason=reason))

    def _level_allows(self, level, subject, operation):
        state = self._state[level].get(subject)
        if state is False:
            return False
        if state is None and operation is Operation.WRITE:
            return False  # unknown != enabled for write
        return True

    def is_allowed(self, operation, tenant="", connector="", tool=""):
        subjects = {"global": "*", "tenant": tenant,
                    "connector": connector, "tool": tool}
        with self._lock:
            allowed = all(self._level_allows(level, subjects[level], operation)
                          for level in LEVELS)
        self._audit(AuditEvent(datetime.now(timezone.utc), "check", "all",
                               f"{tenant}/{connector}/{tool}",
                               operation=operation.value, allowed=allowed))
        return allowed
