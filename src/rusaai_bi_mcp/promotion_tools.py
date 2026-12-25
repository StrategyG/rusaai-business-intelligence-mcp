"""Promotion Intelligence (PRD MKT-MCP-001) MVP deterministik stdlib.

Modul A: Ljung-Box + indeks prediktabilitas + habit risk.
Modul B: konteks AQI dari input (provider/scale wajib, tanpa ambang WHO palsu).
Modul C: pemetaan OCEAN sebagai hipotesis provisional, profiling ditolak.
Tidak ada eksekusi kampanye; approval_required selalu True.
"""

from __future__ import annotations

import math
from datetime import date, timedelta


def _autocorr(x: list[float], lag: int) -> float:
    n = len(x)
    mean = sum(x) / n
    denom = sum((v - mean) ** 2 for v in x)
    if denom == 0:
        return 0.0
    return sum((x[t] - mean) * (x[t - lag] - mean) for t in range(lag, n)) / denom


def _chi2_sf(x: float, df: int) -> float:
    # Aproksimasi Wilson-Hilferty untuk survival function chi-square.
    if x <= 0:
        return 1.0
    z = ((x / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))
    return 0.5 * math.erfc(z / math.sqrt(2))


def audit_promotion_predictability(args: dict) -> dict:
    days = args.get("promo_days")  # daftar offset hari promo, mis. [0,7,14,...]
    period = int(args.get("observation_period_days", 0))
    if not isinstance(days, list) or period < 28:
        return {"status": "insufficient_data", "approval_required": True,
                "limitations": ["butuh promo_days dan observasi >=28 hari"]}
    series = [0.0] * period
    for d in days:
        if isinstance(d, int) and 0 <= d < period:
            series[d] = 1.0
    n = period
    lags = [l for l in (7, 14, 21) if l < n]
    q = n * (n + 2) * sum(_autocorr(series, l) ** 2 / (n - l) for l in lags)
    p = _chi2_sf(q, len(lags))
    intervals = [b - a for a, b in zip(sorted(days), sorted(days)[1:])]
    regularity = 0.0
    if len(intervals) >= 2:
        mean_i = sum(intervals) / len(intervals)
        var = sum((i - mean_i) ** 2 for i in intervals) / len(intervals)
        regularity = max(0.0, 1 - (math.sqrt(var) / mean_i if mean_i else 1))
    index = round(100 * (0.6 * regularity + 0.4 * min(1.0, abs(_autocorr(series, 7)))))
    return {
        "status": "ok", "module": "A", "observation_period_days": period,
        "promo_count": int(sum(series)),
        "ljung_box": {"statistic": round(q, 3), "lags": lags,
                      "p_value_approx": round(p, 4),
                      "interpretation": ("systematic_temporal_pattern" if p < 0.05
                                         else "insufficient_evidence_of_autocorrelation"),
                      "note": "p>=0.05 bukan bukti jadwal acak"},
        "predictability_index": index,
        "category": ("sangat_tinggi" if index >= 80 else "tinggi" if index >= 60
                     else "sedang" if index >= 30 else "rendah"),
        "recommendation": (["test_variable_promotion_days", "test_non_discount_rewards"]
                           if index >= 60 else ["monitor"]),
        "approval_required": True,
    }


def calculate_promotion_habit_risk(args: dict) -> dict:
    total = args.get("total_transactions")
    discounted = args.get("discounted_transactions")
    if not total or discounted is None:
        return {"status": "needs_evidence", "diagnostic_only": True, "not_effectiveness_proof": True, "approval_required": True}
    ratio = discounted / total
    risk = round(100 * ratio)
    return {"status": "ok", "module": "A",
            "discount_transaction_ratio": round(ratio, 4),
            "full_price_ratio": round(1 - ratio, 4),
            "habit_risk_index": risk,
            "segment_risk": "high" if risk >= 60 else "medium" if risk >= 30 else "low",
            "limitations": ["indeks awal dari satu indikator, bobot belum tervalidasi"],
            "approval_required": True}


def evaluate_same_day_trigger(args: dict) -> dict:
    provider, scale = args.get("provider"), args.get("scale")
    if not provider or not scale:
        return {"status": "needs_evidence", "approval_required": True,
                "limitations": ["provider dan scale AQI wajib; AQI>100 bukan ambang WHO universal"]}
    return {"status": "ok", "module": "B", "provider": provider, "scale": scale,
            "aqi_value": args.get("aqi_value"), "pm25": args.get("pm25"),
            "category": args.get("category"),
            "trigger_candidate": args.get("category") in ("unhealthy", "very_unhealthy", "buruk"),
            "ethical_validation": "no_fear_claims_no_health_claims",
            "limitations": ["hubungan AQI-penjualan belum dibuktikan lokal; eksperimen wajib"],
            "approval_required": True}


OCEAN = {
    "openness": ("product_discovery", "demonstration_video"),
    "conscientiousness": ("structured_product_information", "comparison_video"),
    "extraversion": ("community_participation", "interactive_content"),
    "agreeableness": ("social_value_story", "customer_story"),
    "neuroticism": ("clarity_and_reassurance", "faq_content"),
}


def map_ocean_to_funnel(args: dict) -> dict:
    if args.get("personal_profiling"):
        return {"status": "rejected", "reason": "personal_profiling_not_allowed",
                "approval_required": True}
    funnel = args.get("funnel", "consideration")
    return {"status": "ok", "module": "C", "funnel": funnel,
            "trait_hypotheses": [
                {"trait": t, "message_strategy": s, "content_format": f,
                 "evidence_status": "provisional", "experiment_required": True}
                for t, (s, f) in OCEAN.items()],
            "personal_profiling_allowed": False,
            "limitations": ["hipotesis kreatif, bukan aturan psikologis; "
                            "sintesis 190 studi belum terverifikasi"],
            "approval_required": True}


def validate_marketing_compliance(args: dict) -> dict:
    """Bagian Muse: gerbang kepatuhan kampanye (PRD G01)."""
    text = str(args.get("message", "")).lower()
    violations = []
    for term, code in [("terakhir", "false_urgency"), ("hanya hari ini", "false_urgency"),
                       ("stok hampir habis", "unverified_scarcity"),
                       ("menyembuhkan", "health_claim"), ("mengobati stres", "health_claim"),
                       ("dijamin", "guarantee_claim")]:
        if term in text and not args.get("evidence_refs"):
            violations.append(code)
    if args.get("personal_profiling"):
        violations.append("personal_profiling")
    if not args.get("consent_basis"):
        violations.append("missing_consent_basis")
    return {"status": "flagged" if violations else "screening_passed_not_legal_approval",
            "violations": sorted(set(violations)),
            "approval_required": True}
