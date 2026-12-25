from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dataclasses import FrozenInstanceError
import unittest

from rusaai_bi_mcp.context_policy_audit import (
    AuditChain,
    PolicyDecision,
    TenantContext,
    make_approval_token,
    require_scope,
    verify_approval_token,
)


class TestTenantContextAndPolicy(unittest.TestCase):
    """Pengujian unit untuk TenantContext, require_scope, dan PolicyDecision."""

    def test_empty_tenant_or_actor_rejected(self) -> None:
        """Menolak tenant_id atau actor_id kosong tanpa fallback default."""
        for bad_tenant in ("", "   "):
            with self.assertRaisesRegex(ValueError, "tenant_id_required"):
                TenantContext(tenant_id=bad_tenant, actor_id="user-1", roles=("analyst",))

        for bad_actor in ("", "   "):
            with self.assertRaisesRegex(ValueError, "actor_id_required"):
                TenantContext(tenant_id="tenant-a", actor_id=bad_actor, roles=("analyst",))

    def test_tenant_context_and_policy_decision_are_frozen(self) -> None:
        """Memastikan TenantContext dan PolicyDecision immutable."""
        ctx = TenantContext(
            tenant_id="tenant-a",
            actor_id="user-1",
            roles=("finance",),
            unit_scope=("unit-jkt",),
        )
        self.assertEqual(ctx.data_classification, "internal")
        with self.assertRaises(FrozenInstanceError):
            ctx.tenant_id = "tenant-b"  # type: ignore[misc]

        decision = PolicyDecision(
            allowed=True,
            reason="within_threshold",
            policy_version="pol-v1",
        )
        self.assertFalse(decision.requires_human_approval)
        with self.assertRaises(FrozenInstanceError):
            decision.allowed = False  # type: ignore[misc]

    def test_require_scope_allows_valid_or_empty_and_rejects_cross_unit(self) -> None:
        """Menolak unit di luar unit_scope dan mengizinkan unit valid atau scope kosong."""
        scoped_ctx = TenantContext(
            tenant_id="tenant-a",
            actor_id="user-1",
            roles=("finance",),
            unit_scope=("unit-jkt", "unit-sby"),
        )
        require_scope(scoped_ctx, "unit-jkt")
        with self.assertRaisesRegex(PermissionError, "unit_out_of_scope"):
            require_scope(scoped_ctx, "unit-bdg")

        unscoped_ctx = TenantContext(
            tenant_id="tenant-a",
            actor_id="admin-1",
            roles=("admin",),
            unit_scope=(),
        )
        require_scope(unscoped_ctx, "unit-bdg")


class TestApprovalToken(unittest.TestCase):
    """Pengujian unit untuk pembuatan dan verifikasi token persetujuan HMAC-SHA256."""

    def setUp(self) -> None:
        self.secret = b"super-secret-signing-key-32bytes"
        self.actor_id = "approver-01"
        self.action = "approve_negative_discount_rate"
        self.payload = {"project": "alpha", "rate": -0.05, "meta": {"a": 1, "b": 2}}
        self.scope = "tenant-a:unit-jkt"
        self.policy_version = "pol-2026-01"
        self.expires_at = 1_766_650_000

    def test_valid_token_passes_including_canonical_key_order_and_boundary(self) -> None:
        """Token valid lolos pada saat belum kedaluwarsa dan tahan perbedaan urutan kunci JSON."""
        token = make_approval_token(
            secret=self.secret,
            actor_id=self.actor_id,
            action=self.action,
            payload=self.payload,
            scope=self.scope,
            policy_version=self.policy_version,
            expires_at_epoch=self.expires_at,
        )
        reordered_payload = {"meta": {"b": 2, "a": 1}, "rate": -0.05, "project": "alpha"}

        self.assertTrue(
            verify_approval_token(
                secret=self.secret,
                token=token,
                actor_id=self.actor_id,
                action=self.action,
                payload=reordered_payload,
                scope=self.scope,
                policy_version=self.policy_version,
                now_epoch=self.expires_at - 10,
            )
        )
        self.assertTrue(
            verify_approval_token(
                secret=self.secret,
                token=token,
                actor_id=self.actor_id,
                action=self.action,
                payload=self.payload,
                scope=self.scope,
                policy_version=self.policy_version,
                now_epoch=self.expires_at,
            )
        )

    def test_expired_tampered_or_mismatched_token_rejected(self) -> None:
        """Menolak token kedaluwarsa, payload diubah, atribut beda, secret beda, atau format rusak."""
        token = make_approval_token(
            secret=self.secret,
            actor_id=self.actor_id,
            action=self.action,
            payload=self.payload,
            scope=self.scope,
            policy_version=self.policy_version,
            expires_at_epoch=self.expires_at,
        )

        # Kedaluwarsa (now > expiry)
        self.assertFalse(
            verify_approval_token(
                self.secret,
                token,
                self.actor_id,
                self.action,
                self.payload,
                self.scope,
                self.policy_version,
                now_epoch=self.expires_at + 1,
            )
        )
        # Payload diubah
        self.assertFalse(
            verify_approval_token(
                self.secret,
                token,
                self.actor_id,
                self.action,
                {"project": "alpha", "rate": -0.06, "meta": {"a": 1, "b": 2}},
                self.scope,
                self.policy_version,
                now_epoch=self.expires_at - 1,
            )
        )
        # Actor beda
        self.assertFalse(
            verify_approval_token(
                self.secret,
                token,
                "approver-02",
                self.action,
                self.payload,
                self.scope,
                self.policy_version,
                now_epoch=self.expires_at - 1,
            )
        )
        # Action beda
        self.assertFalse(
            verify_approval_token(
                self.secret,
                token,
                self.actor_id,
                "other_action",
                self.payload,
                self.scope,
                self.policy_version,
                now_epoch=self.expires_at - 1,
            )
        )
        # Scope beda
        self.assertFalse(
            verify_approval_token(
                self.secret,
                token,
                self.actor_id,
                self.action,
                self.payload,
                "tenant-a:unit-sby",
                self.policy_version,
                now_epoch=self.expires_at - 1,
            )
        )
        # Policy version beda
        self.assertFalse(
            verify_approval_token(
                self.secret,
                token,
                self.actor_id,
                self.action,
                self.payload,
                self.scope,
                "pol-2026-02",
                now_epoch=self.expires_at - 1,
            )
        )
        # Secret beda
        self.assertFalse(
            verify_approval_token(
                b"wrong-secret",
                token,
                self.actor_id,
                self.action,
                self.payload,
                self.scope,
                self.policy_version,
                now_epoch=self.expires_at - 1,
            )
        )
        # Format token rusak (harus False, bukan exception)
        for malformed in ("", "bad", "v2.123." + "a" * 64, "v1.abc." + "a" * 64, "v1.100.short"):
            self.assertFalse(
                verify_approval_token(
                    self.secret,
                    malformed,
                    self.actor_id,
                    self.action,
                    self.payload,
                    self.scope,
                    self.policy_version,
                    now_epoch=10,
                )
            )


class TestAuditChain(unittest.TestCase):
    """Pengujian unit untuk rantai audit in-memory tamper-evident."""

    def test_valid_chain_and_external_mutation_isolation(self) -> None:
        """Memastikan rantai valid dan mutasi eksternal tidak merusak rantai internal."""
        chain = AuditChain()
        self.assertTrue(chain.verify())

        raw_event = {"action": "calculate_npv", "details": {"amount": 1000}}
        e1 = chain.append(raw_event)
        e2 = chain.append({"action": "export_report", "details": {"ok": True}})

        self.assertEqual(e1["seq"], 1)
        self.assertEqual(e2["seq"], 2)
        self.assertEqual(e2["prev_hash"], e1["hash"])

        # Mutasi dari luar pada input, nilai balik append(), dan events()
        raw_event["details"]["amount"] = 999999
        e1["event"]["details"]["amount"] = 888888
        exported = chain.events()
        exported[0]["event"]["details"]["amount"] = 777777

        self.assertTrue(chain.verify())
        self.assertEqual(chain.events()[0]["event"]["details"]["amount"], 1000)

    def test_non_dict_event_rejected(self) -> None:
        """Menolak event selain dict."""
        chain = AuditChain()
        with self.assertRaises(TypeError):
            chain.append(["not", "a", "dict"])  # type: ignore[arg-type]

    def test_internal_tampering_detected_by_verify(self) -> None:
        """Mendeteksi manipulasi internal pada event atau hash melalui verify() == False."""
        chain = AuditChain()
        chain.append({"action": "step_1", "value": 10})
        chain.append({"action": "step_2", "value": 20})
        self.assertTrue(chain.verify())

        # Manipulasi isi internal secara langsung
        chain._entries[0]["event"]["value"] = 999
        self.assertFalse(chain.verify())


if __name__ == "__main__":
    unittest.main()