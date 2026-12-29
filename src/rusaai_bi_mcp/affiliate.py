"""Offline review of one affiliate claim per dossier. Never authorizes execution."""

import hashlib
import json
from datetime import date

from .context_policy_audit import AuditChain


# Each stage includes every preceding record. All fields are nonblank strings.
STAGES = {
    "G0": {"product": "id owner category", "policy": "id source owner expires rights"},
    "G1": {"evidence": "id product_id source observed metric result data_qc"},
    "G2": {"claim": "id evidence_id text status policy_id"},
    "G3": {"content": "id product_id claim_id channel disclosure content_qc"},
    "G4": {"review": "reviewer approval plan_id"},
    "G5": {"memo": "owner content_id rationale decision"},
}


def _issue(gate, records, today):
    if gate not in tuple(STAGES) or not isinstance(records, dict):
        return "invalid_request"
    required = {}
    for stage, fields in STAGES.items():
        required.update(fields)
        if stage == gate:
            break
    if records.keys() != required.keys():
        return "record_set"
    for name, fields in required.items():
        record = records[name]
        if not isinstance(record, dict) or record.keys() != set(fields.split()):
            return name + ".schema"
        for key, value in record.items():
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                return name + ".value"
            if key.endswith("_id") and key != "plan_id":
                target = key.removesuffix("_id")
                if value != records[target]["id"]:
                    return name + ".link"
    try:
        if date.fromisoformat(records["policy"]["expires"]) < today:
            return "expired_policy"
        if "evidence" in records and date.fromisoformat(records["evidence"]["observed"]) > today:
            return "future_evidence"
    except ValueError:
        return "invalid_date"
    for name, field, expected in (
        ("policy", "rights", "allowed"),
        ("evidence", "data_qc", "pass"),
        ("claim", "status", "supported"),
        ("content", "content_qc", "pass"),
        ("review", "approval", "approved"),
        ("memo", "decision", "scale"),
    ):
        if name in records and records[name][field] != expected:
            return name + "." + field
    return None


def check_gate(gate: str, records: dict, audit: AuditChain) -> dict:
    """Check JSON input, append a redacted event or propagate audit failure."""
    today = date.today()
    issue = _issue(gate, records, today)
    payload = json.dumps(records, sort_keys=True, separators=(",", ":"))
    event = {
        "type": "affiliate_review_v1",
        "date": today.isoformat(),
        "gate": gate if gate in tuple(STAGES) else "invalid",
        "sha256": hashlib.sha256(payload.encode()).hexdigest(),
        "status": "needs_evidence" if issue else "ready_for_review",
        "reason": issue,
        "execute": False,
    }
    return audit.append(event)["event"]
