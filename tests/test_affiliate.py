import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rusaai_bi_mcp.affiliate import AuditChain, STAGES, check_gate


class AffiliateTest(unittest.TestCase):
    def setUp(self):
        self.audit = AuditChain()
        self.data = {
            "product": dict(id="p", owner="seller", category="books"),
            "policy": dict(id="r", source="terms-v1", owner="legal",
                           expires="2099-01-01", rights="allowed"),
            "evidence": dict(id="e", product_id="p", source="snapshot-1",
                             observed="2020-01-01", metric="pages", result="30", data_qc="pass"),
            "claim": dict(id="c", evidence_id="e", text="30 pages", status="supported", policy_id="r"),
            "content": dict(id="a", product_id="p", claim_id="c", channel="web",
                            disclosure="affiliate link", content_qc="pass"),
            "review": dict(reviewer="editor", approval="approved", plan_id="plan-1"),
            "memo": dict(owner="seller", content_id="a", rationale="target met", decision="scale"),
        }

    def test_stages(self):
        records = {}
        for gate, fields in STAGES.items():
            records.update({name: self.data[name] for name in fields})
            event = check_gate(gate, records, self.audit)
            self.assertEqual(event["status"], "ready_for_review")
            self.assertFalse(event["execute"])

    def test_abstain(self):
        for name, field, value in [
            ("policy", "expires", "2000-01-01"), ("policy", "expires", "bad"),
            ("policy", "rights", "unknown"), ("evidence", "observed", "2099-01-01"),
            ("evidence", "data_qc", "needs_evidence"), ("claim", "status", "unverified"),
            ("claim", "evidence_id", "wrong"), ("content", "product_id", "other"),
            ("content", "content_qc", "fail"), ("content", "disclosure", " "),
            ("review", "approval", True), ("review", "approval", "pending"),
            ("memo", "decision", "stop"), ("memo", "decision", "revise"),
        ]:
            with self.subTest(field=field, value=value):
                data = dict(self.data, **{name: {**self.data[name], field: value}})
                event = check_gate("G5", data, self.audit)
                self.assertEqual(event["status"], "needs_evidence")
                self.assertFalse(event["execute"])

    def test_schema(self):
        for gate, data in [("G6", {}), ("G5", {}), ("G0", self.data),
                           ("G5", dict(self.data, claim={})), ("G5", dict(self.data, review=None))]:
            self.assertEqual(check_gate(gate, data, self.audit)["status"], "needs_evidence")

    def test_trail(self):
        event = check_gate("G5", self.data, self.audit)
        self.assertEqual(event, check_gate("G5", dict(reversed(self.data.items())), self.audit))
        self.data["claim"]["text"] = "private text"
        self.assertNotEqual(event["sha256"], check_gate("G5", self.data, self.audit)["sha256"])
        self.assertNotIn("private text", self.audit.export_jsonl())
        self.assertTrue(self.audit.verify())

    def test_audit_failure(self):
        audit = Mock()
        audit.append.side_effect = OSError()
        with self.assertRaises(OSError):
            check_gate("G5", self.data, audit)
