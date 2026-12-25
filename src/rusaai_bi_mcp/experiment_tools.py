"""Stdlib-only experimentation and incrementality analysis tools."""

from __future__ import annotations

import math
from typing import Any

Z_ALPHA_TABLE: dict[float, float] = {
    0.01: 2.576,
    0.05: 1.96,
    0.1: 1.645,
}

Z_POWER_TABLE: dict[float, float] = {
    0.8: 0.84,
    0.9: 1.28,
}


def _is_valid_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_valid_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _normal_two_tailed_p_value(z_score: float) -> float:
    """Two-tailed p-value from standard normal distribution using math.erfc."""
    return math.erfc(abs(z_score) / math.sqrt(2.0))


def design_ab_test(args: dict[str, Any]) -> dict[str, Any]:
    """Calculate required A/B test sample size per group (two-proportion normal approx)."""
    if not isinstance(args, dict):
        return {"status": "needs_evidence", "errors": ["args harus berupa dict."]}

    errors: list[str] = []
    baseline_rate = args.get("baseline_rate")
    mde = args.get("minimum_detectable_effect")
    alpha = args.get("alpha", 0.05)
    power = args.get("power", 0.8)

    if not _is_valid_number(baseline_rate) or not (0.0 < float(baseline_rate) < 1.0):
        errors.append("baseline_rate harus angka di antara 0 dan 1 (eksklusif).")

    if not _is_valid_number(mde) or float(mde) == 0.0:
        errors.append("minimum_detectable_effect harus angka non-nol.")

    if not _is_valid_number(alpha) or float(alpha) not in Z_ALPHA_TABLE:
        errors.append(f"alpha tidak didukung. Pilihan valid: {sorted(Z_ALPHA_TABLE.keys())}.")

    if not _is_valid_number(power) or float(power) not in Z_POWER_TABLE:
        errors.append(f"power tidak didukung. Pilihan valid: {sorted(Z_POWER_TABLE.keys())}.")

    if errors:
        return {"status": "needs_evidence", "errors": errors}

    p1 = float(baseline_rate)
    delta = float(mde)
    p2 = p1 + delta
    if not (0.0 < p2 < 1.0):
        return {
            "status": "needs_evidence",
            "errors": [
                "baseline_rate + minimum_detectable_effect harus berada di antara 0 dan 1 (eksklusif)."
            ],
        }

    alpha_val = float(alpha)
    power_val = float(power)
    z_alpha = Z_ALPHA_TABLE[alpha_val]
    z_beta = Z_POWER_TABLE[power_val]

    p_bar = (p1 + p2) / 2.0
    numerator = (
        z_alpha * math.sqrt(2.0 * p_bar * (1.0 - p_bar))
        + z_beta * math.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))
    ) ** 2
    n_per_group = math.ceil(numerator / (delta ** 2))

    return {
        "status": "ok",
        "sample_size_per_group": n_per_group,
        "total": n_per_group * 2,
        "assumptions": {
            "baseline_rate": p1,
            "target_rate": round(p2, 6),
            "minimum_detectable_effect": delta,
            "alpha": alpha_val,
            "power": power_val,
            "z_alpha": z_alpha,
            "z_beta": z_beta,
            "test_type": "two_sided_two_proportion_normal_approximation",
        },
        "approval_required": True,
    }


def evaluate_ab_test(args: dict[str, Any]) -> dict[str, Any]:
    """Evaluate two-proportion A/B test results using normal approximation z-test."""
    if not isinstance(args, dict):
        return {"status": "needs_evidence", "errors": ["args harus berupa dict."]}

    errors: list[str] = []
    c_conv = args.get("control_conversions")
    c_vis = args.get("control_visitors")
    t_conv = args.get("treatment_conversions")
    t_vis = args.get("treatment_visitors")
    alpha = args.get("alpha", 0.05)

    for name, val in [
        ("control_conversions", c_conv),
        ("control_visitors", c_vis),
        ("treatment_conversions", t_conv),
        ("treatment_visitors", t_vis),
    ]:
        if not _is_valid_int(val):
            errors.append(f"{name} harus bilangan bulat (int).")

    if not _is_valid_number(alpha) or float(alpha) not in Z_ALPHA_TABLE:
        errors.append(f"alpha tidak didukung. Pilihan valid: {sorted(Z_ALPHA_TABLE.keys())}.")

    if not errors:
        if c_vis <= 0 or t_vis <= 0:
            errors.append("control_visitors dan treatment_visitors harus lebih dari 0.")
        if c_conv < 0 or t_conv < 0:
            errors.append("control_conversions dan treatment_conversions tidak boleh negatif.")
        if c_conv > c_vis:
            errors.append("control_conversions tidak boleh melebihi control_visitors.")
        if t_conv > t_vis:
            errors.append("treatment_conversions tidak boleh melebihi treatment_visitors.")

    if errors:
        return {"status": "needs_evidence", "errors": errors}

    alpha_val = float(alpha)
    z_crit = Z_ALPHA_TABLE[alpha_val]

    control_rate = c_conv / c_vis
    treatment_rate = t_conv / t_vis
    absolute_lift = treatment_rate - control_rate
    relative_lift = (absolute_lift / control_rate) if control_rate > 0.0 else None

    p_pool = (c_conv + t_conv) / (c_vis + t_vis)
    se_pooled = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / c_vis + 1.0 / t_vis))
    z_score = (absolute_lift / se_pooled) if se_pooled > 0.0 else 0.0
    p_value = _normal_two_tailed_p_value(z_score)

    se_diff = math.sqrt(
        (control_rate * (1.0 - control_rate) / c_vis)
        + (treatment_rate * (1.0 - treatment_rate) / t_vis)
    )
    margin_of_error = z_crit * se_diff
    ci_lower = absolute_lift - margin_of_error
    ci_upper = absolute_lift + margin_of_error

    # SRM gate (kritik ChatGPT): alokasi menyimpang -> BLOCKED
    total_vis = c_vis + t_vis
    expected = total_vis / 2.0
    srm_chi2 = ((c_vis - expected) ** 2 + (t_vis - expected) ** 2) / expected
    srm_p = math.erfc(math.sqrt(srm_chi2 / 2.0))
    if srm_p < 0.001:
        return {"status": "blocked", "reason": "sample_ratio_mismatch",
                "srm_p_value": round(srm_p, 6),
                "note": "Alokasi menyimpang dari 50:50; perbaiki randomisasi/data dulu."}
    if min(c_conv, t_conv, c_vis - c_conv, t_vis - t_conv) < 5:
        return {"status": "needs_evidence", "reason": "rare_events",
                "note": "Sel <5: aproksimasi normal tidak valid; pakai exact test."}
    verdict = "significant" if p_value < alpha_val else "not_significant"

    return {
        "status": "ok",
        "control_rate": round(control_rate, 6),
        "treatment_rate": round(treatment_rate, 6),
        "absolute_lift": round(absolute_lift, 6),
        "relative_lift": round(relative_lift, 6) if relative_lift is not None else None,
        "z_score": round(z_score, 6),
        "p_value": round(p_value, 6),
        "confidence_interval_diff": [round(ci_lower, 6), round(ci_upper, 6)],
        "alpha": alpha_val,
        "verdict": verdict,
        "srm_p_value": round(srm_p, 6),
        "fixed_horizon_only": True,
        "warning": (
            "Peringatan: Kenaikan CTR atau conversion rate bukan bukti bahwa "
            "margin/profitabilitas ikut naik. Verifikasi dampak terhadap margin bersih."
        ),
    }


def calculate_incremental_lift(args: dict[str, Any]) -> dict[str, Any]:
    """Calculate normalized Incremental Contribution Margin (ICM) per customer and total."""
    if not isinstance(args, dict):
        return {"status": "needs_evidence", "errors": ["args harus berupa dict."]}

    errors: list[str] = []
    t_margin = args.get("treatment_margin")
    c_margin = args.get("control_margin")
    t_size = args.get("treatment_size")
    c_size = args.get("control_size")

    for name, val in [
        ("treatment_margin", t_margin),
        ("control_margin", c_margin),
    ]:
        if not _is_valid_number(val):
            errors.append(f"{name} harus berupa angka valid.")

    for name, val in [
        ("treatment_size", t_size),
        ("control_size", c_size),
    ]:
        if not _is_valid_int(val) or val <= 0:
            errors.append(f"{name} harus bilangan bulat positif (> 0).")

    if errors:
        return {"status": "needs_evidence", "errors": errors}

    t_margin_per_cust = float(t_margin) / t_size
    c_margin_per_cust = float(c_margin) / c_size
    icm_per_customer = t_margin_per_cust - c_margin_per_cust
    total_icm = icm_per_customer * t_size

    causal = bool(args.get("randomized_itt"))
    return {
        "status": "ok",
        "measure": "causal_incremental_margin" if causal else "observed_margin_difference",
        "treatment_margin_per_customer": round(t_margin_per_cust, 6),
        "control_margin_per_customer": round(c_margin_per_cust, 6),
        "icm_per_customer": round(icm_per_customer, 6),
        "total_icm": round(total_icm, 6),
    }