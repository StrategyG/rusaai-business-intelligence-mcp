"""Tool keputusan deterministik: business case draft + executive brief.

Tidak mengarang angka: NPV dihitung calculation engine dari input
pemanggil; brief hanya merangkai opsi/evidence yang diberikan dan
selalu berstatus pending tanpa approval manusia.
"""

from __future__ import annotations

from .calculation import calculate_npv


def investment_business_case_create(args: dict) -> dict:
    options = args.get("options")
    if not isinstance(options, list) or not options:
        raise ValueError("options wajib list non-kosong")
    evaluated = []
    for opt in options:
        if isinstance(opt, dict) and "cash_flows" in opt:
            npv = calculate_npv(
                currency=opt.get("currency", "IDR"),
                periods=opt.get("periods", len(opt["cash_flows"]) - 1),
                cash_flows=opt["cash_flows"],
                discount_rate=opt.get("discount_rate", 0.1),
            )
            evaluated.append(
                {"name": opt.get("name", "opsi"), "npv": npv["npv"],
                 "currency": npv["currency"], "status": "computed_from_input"}
            )
        else:
            evaluated.append(
                {"name": str(opt), "npv": None, "status": "needs_cash_flow_input"}
            )
    return {
        "status": "draft",
        "approval_status": "pending_human_approval",
        "options": evaluated,
        "limitations": [
            "draft, bukan approval investasi",
            "NPV dari input pemanggil, belum tervalidasi sumber keuangan",
        ],
    }


def executive_decision_brief(args: dict) -> dict:
    question = args.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question wajib")
    refs = args.get("analysis_refs") or []
    return {
        "status": "pending" if refs else "needs_evidence",
        "question": question,
        "analysis_refs": refs,
        "evidence_status": "linked" if refs else "none",
        "recommendation": None,
        "approval_status": "pending_human_approval",
        "limitations": [
            "brief tidak membuat rekomendasi tanpa analysis_refs",
            "keputusan akhir milik approver manusia",
        ],
    }
