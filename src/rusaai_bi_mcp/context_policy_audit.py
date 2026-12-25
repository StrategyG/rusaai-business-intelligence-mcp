# Provenance: modul awal ditulis Gemini Neon (penalaran Tinggi) 25 Des 2026
# atas pembagian tugas Phase 0; diintegrasikan dan diuji ulang oleh Muse.
from __future__ import annotations

import copy
import threading
from dataclasses import dataclass
import hashlib
import hmac
import json
from typing import Any

_TOKEN_VERSION = "v1"
_GENESIS_HASH = "0" * 64
_HEX_CHARS = frozenset("0123456789abcdef")


def _canonical_json(data: Any) -> str:
    """Menghasilkan JSON kanonis deterministik dengan sort_keys dan menolak NaN/Infinity."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _normalize_scope(scope: str | tuple[str, ...]) -> str | list[str]:
    """Memvalidasi dan menormalkan nilai scope untuk pengikatan token."""
    if isinstance(scope, str):
        if not scope.strip():
            raise ValueError("scope_required")
        return scope
    if isinstance(scope, tuple) and all(
        isinstance(item, str) and bool(item.strip()) for item in scope
    ):
        return list(scope)
    raise ValueError("invalid_scope")


def _is_non_negative_int(value: Any) -> bool:
    """Memeriksa apakah nilai berupa int non-negatif dan bukan bool."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _build_token_signature(
    secret: bytes,
    *,
    actor_id: str,
    action: str,
    payload: dict[str, Any],
    normalized_scope: str | list[str],
    policy_version: str,
    expires_at_epoch: int,
) -> str:
    """Menghitung tanda tangan HMAC-SHA256 atas seluruh atribut token persetujuan."""
    payload_canonical = _canonical_json(payload).encode("utf-8")
    payload_hash = hashlib.sha256(payload_canonical).hexdigest()

    signing_document = {
        "v": _TOKEN_VERSION,
        "actor_id": actor_id,
        "action": action,
        "payload_sha256": payload_hash,
        "scope": normalized_scope,
        "policy_version": policy_version,
        "expires_at_epoch": expires_at_epoch,
    }
    signing_bytes = _canonical_json(signing_document).encode("utf-8")
    return hmac.new(secret, signing_bytes, hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class TenantContext:
    """Konteks tenant dan aktor tanpa fallback default."""

    tenant_id: str
    actor_id: str
    roles: tuple[str, ...]
    unit_scope: tuple[str, ...] = ()
    data_classification: str = "internal"

    def __post_init__(self) -> None:
        if not isinstance(self.tenant_id, str) or not self.tenant_id.strip():
            raise ValueError("tenant_id_required")
        if not isinstance(self.actor_id, str) or not self.actor_id.strip():
            raise ValueError("actor_id_required")
        if not isinstance(self.roles, tuple) or any(
            not isinstance(role, str) or not role.strip() for role in self.roles
        ):
            raise ValueError("roles_must_be_tuple_of_non_empty_str")
        if not isinstance(self.unit_scope, tuple) or any(
            not isinstance(unit, str) or not unit.strip() for unit in self.unit_scope
        ):
            raise ValueError("unit_scope_must_be_tuple_of_non_empty_str")
        if (
            not isinstance(self.data_classification, str)
            or not self.data_classification.strip()
        ):
            raise ValueError("data_classification_required")


def require_scope(context: TenantContext, unit: str) -> None:
    """Memastikan unit berada dalam unit_scope konteks tenant jika unit_scope tidak kosong."""
    if not isinstance(context, TenantContext):
        raise ValueError("invalid_tenant_context")
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError("unit_required")
    if context.unit_scope and unit not in context.unit_scope:
        raise PermissionError("unit_out_of_scope")


@dataclass(frozen=True)
class PolicyDecision:
    """Hasil evaluasi kebijakan akses atau eksekusi aksi."""

    allowed: bool
    reason: str
    policy_version: str
    requires_human_approval: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.allowed, bool):
            raise ValueError("allowed_must_be_bool")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason_required")
        if not isinstance(self.policy_version, str) or not self.policy_version.strip():
            raise ValueError("policy_version_required")
        if not isinstance(self.requires_human_approval, bool):
            raise ValueError("requires_human_approval_must_be_bool")


def make_approval_token(
    secret: bytes,
    actor_id: str,
    action: str,
    payload: dict[str, Any],
    scope: str | tuple[str, ...],
    policy_version: str,
    expires_at_epoch: int,
) -> str:
    """Membuat token persetujuan terikat HMAC-SHA256 terhadap aktor, aksi, payload, scope, versi, dan kedaluwarsa."""
    if not isinstance(secret, bytes) or len(secret) == 0:
        raise ValueError("secret_required")
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ValueError("actor_id_required")
    if not isinstance(action, str) or not action.strip():
        raise ValueError("action_required")
    if not isinstance(payload, dict):
        raise ValueError("payload_must_be_dict")
    normalized_scope = _normalize_scope(scope)
    if not isinstance(policy_version, str) or not policy_version.strip():
        raise ValueError("policy_version_required")
    if not _is_non_negative_int(expires_at_epoch):
        raise ValueError("invalid_expires_at_epoch")

    signature = _build_token_signature(
        secret,
        actor_id=actor_id,
        action=action,
        payload=payload,
        normalized_scope=normalized_scope,
        policy_version=policy_version,
        expires_at_epoch=expires_at_epoch,
    )
    return f"{_TOKEN_VERSION}.{expires_at_epoch}.{signature}"


def verify_approval_token(
    secret: bytes,
    token: str,
    actor_id: str,
    action: str,
    payload: dict[str, Any],
    scope: str | tuple[str, ...],
    policy_version: str,
    now_epoch: int,
) -> bool:
    """Memverifikasi token persetujuan HMAC-SHA256 secara konstan; mengembalikan False jika tidak valid."""
    if not isinstance(secret, bytes) or len(secret) == 0:
        return False
    if not isinstance(token, str):
        return False
    if not isinstance(actor_id, str) or not actor_id.strip():
        return False
    if not isinstance(action, str) or not action.strip():
        return False
    if not isinstance(payload, dict):
        return False
    if not isinstance(policy_version, str) or not policy_version.strip():
        return False
    if not _is_non_negative_int(now_epoch):
        return False

    parts = token.split(".")
    if len(parts) != 3:
        return False
    version, expires_raw, provided_sig = parts
    if version != _TOKEN_VERSION:
        return False
    if not expires_raw.isascii() or not expires_raw.isdigit():
        return False
    expires_at_epoch = int(expires_raw)
    if str(expires_at_epoch) != expires_raw:
        return False
    if len(provided_sig) != 64 or any(ch not in _HEX_CHARS for ch in provided_sig):
        return False

    try:
        normalized_scope = _normalize_scope(scope)
        expected_sig = _build_token_signature(
            secret,
            actor_id=actor_id,
            action=action,
            payload=payload,
            normalized_scope=normalized_scope,
            policy_version=policy_version,
            expires_at_epoch=expires_at_epoch,
        )
    except (TypeError, ValueError):
        return False

    signature_matches = hmac.compare_digest(provided_sig, expected_sig)
    not_expired = now_epoch <= expires_at_epoch
    return signature_matches and not_expired


class AuditChain:
    """Rantai audit in-memory berbasis hash berantai yang mendeteksi manipulasi."""

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []

    @staticmethod
    def _compute_hash(prev_hash: str, canonical_event: str) -> str:
        """Menghitung SHA-256 dari prev_hash digabung JSON kanonis event."""
        return hashlib.sha256(
            (prev_hash + canonical_event).encode("utf-8")
        ).hexdigest()

    def append(self, event: dict[str, Any]) -> dict[str, Any]:
        """Menambahkan event baru ke rantai audit dan mengembalikan salinan entri."""
        if not isinstance(event, dict):
            raise TypeError("event_must_be_dict")

        event_copy = copy.deepcopy(event)
        canonical_event = _canonical_json(event_copy)
        seq = len(self._entries) + 1
        prev_hash = self._entries[-1]["hash"] if self._entries else _GENESIS_HASH
        entry_hash = self._compute_hash(prev_hash, canonical_event)

        entry: dict[str, Any] = {
            "seq": seq,
            "event": event_copy,
            "prev_hash": prev_hash,
            "hash": entry_hash,
        }
        self._entries.append(entry)
        return copy.deepcopy(entry)

    def verify(self) -> bool:
        """Memverifikasi integritas seluruh entri dan tautan hash pada rantai audit."""
        expected_prev_hash = _GENESIS_HASH
        for expected_seq, entry in enumerate(self._entries, start=1):
            if not isinstance(entry, dict):
                return False
            if set(entry.keys()) != {"seq", "event", "prev_hash", "hash"}:
                return False

            seq = entry["seq"]
            event = entry["event"]
            prev_hash = entry["prev_hash"]
            recorded_hash = entry["hash"]

            if isinstance(seq, bool) or seq != expected_seq:
                return False
            if not isinstance(event, dict):
                return False
            if not isinstance(prev_hash, str) or prev_hash != expected_prev_hash:
                return False
            if not isinstance(recorded_hash, str):
                return False

            try:
                canonical_event = _canonical_json(event)
            except (TypeError, ValueError):
                return False

            expected_hash = self._compute_hash(prev_hash, canonical_event)
            if not hmac.compare_digest(recorded_hash, expected_hash):
                return False

            expected_prev_hash = recorded_hash

        return True

    def export_jsonl(self) -> str:
        """Ekspor rantai sebagai JSON Lines untuk penyimpanan eksternal."""
        return "\n".join(_canonical_json(e) for e in self._entries)

    @classmethod
    def import_jsonl(cls, text: str) -> "AuditChain":
        """Impor JSON Lines dan tolak rantai yang integritasnya rusak."""
        chain = cls()
        entries = []
        for line in text.splitlines():
            if line.strip():
                entries.append(json.loads(line))
        chain._entries = entries
        if not chain.verify():
            raise ValueError("audit_chain_integrity_failed")
        return chain

    def events(self) -> list[dict[str, Any]]:
        """Mengembalikan salinan mendalam seluruh entri rantai audit."""
        return copy.deepcopy(self._entries)


class ApprovalLedger:
    """Konsumsi approval token satu kali (anti-replay) dalam satu proses.

    HMAC saja tidak mencegah pemakaian ulang. Ledger ini menandai hash
    token yang sudah dikonsumsi secara atomik. Batas jujur: in-memory,
    tidak bertahan restart dan tidak lintas proses — persistensi wajib
    sebelum operasi sensitif produksi.
    """

    def __init__(self) -> None:
        self._consumed: set[str] = set()
        self._lock = threading.Lock()

    def consume(self, secret: bytes, token: str, **verify_kwargs) -> bool:
        """Verifikasi lalu tandai token terpakai; pemakaian kedua ditolak."""
        if not verify_approval_token(secret, token, **verify_kwargs):
            return False
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._lock:
            if token_hash in self._consumed:
                return False
            self._consumed.add(token_hash)
            return True
