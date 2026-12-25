"""Regresi dari kritik pendapat kedua ChatGPT (25 Des 2026)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.calculation import calculate_npv
from rusaai_bi_mcp.context_policy_audit import (
    ApprovalLedger,
    AuditChain,
    make_approval_token,
)


def call(dispatcher, name, arguments):
    return dispatcher.handle(
        {"id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    )


class TenantSpoofingTest(unittest.TestCase):
    def test_authenticated_tenant_cannot_read_other_tenant(self):
        dispatcher = build_dispatcher(authenticated_tenant_id="tenant-a")
        resp = call(dispatcher, "business_context_get", {"tenant_id": "tenant-b"})
        self.assertEqual(resp["result"]["structuredContent"]["code"], "cross_tenant_access_denied")
        self.assertIn("cross_tenant_access_denied", resp["result"]["structuredContent"]["code"])

    def test_authenticated_tenant_reads_own_context_verified(self):
        dispatcher = build_dispatcher(authenticated_tenant_id="tenant-a")
        resp = call(dispatcher, "business_context_get", {"tenant_id": "tenant-a"})
        self.assertTrue(resp["result"]["structuredContent"]["identity_verified"])

    def test_unauthenticated_context_marked_unverified(self):
        dispatcher = build_dispatcher()
        resp = call(dispatcher, "business_context_get", {"tenant_id": "tenant-a"})
        output = resp["result"]["structuredContent"]
        self.assertFalse(output["identity_verified"])
        self.assertTrue(any("bukan bukti hak akses" in x for x in output["limitations"]))


class ApprovalReplayTest(unittest.TestCase):
    def test_token_consumed_once_only(self):
        secret = b"test-secret"
        kwargs = dict(
            actor_id="bendahara",
            action="approve_investment",
            payload={"amount": 1000},
            scope="keuangan",
            policy_version="pol-v1",
        )
        token = make_approval_token(secret, expires_at_epoch=2000, **kwargs)
        ledger = ApprovalLedger()
        self.assertTrue(ledger.consume(secret, token, now_epoch=1000, **kwargs))
        self.assertFalse(ledger.consume(secret, token, now_epoch=1000, **kwargs))


class AuditPersistenceTest(unittest.TestCase):
    def test_export_import_roundtrip_and_tamper_rejected(self):
        chain = AuditChain()
        chain.append({"tool": "kpi_analyze", "tenant": "a"})
        chain.append({"tool": "risk_assess", "tenant": "a"})
        restored = AuditChain.import_jsonl(chain.export_jsonl())
        self.assertTrue(restored.verify())
        tampered = chain.export_jsonl().replace("kpi_analyze", "kpi_hacked!")
        with self.assertRaises(ValueError):
            AuditChain.import_jsonl(tampered)


class CurrencyRegistryTest(unittest.TestCase):
    def test_unknown_currency_code_rejected(self):
        with self.assertRaises(ValueError):
            calculate_npv("ABC", 1, [-100, 110], 0.1)

    def test_supported_currency_ok(self):
        result = calculate_npv("IDR", 1, [-100, 110], 0.1)
        self.assertEqual(result["npv"], 0.0)


if __name__ == "__main__":
    unittest.main()
