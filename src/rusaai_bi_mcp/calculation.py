# Provenance: modul awal ditulis Gemini Neon (penalaran Tinggi) 25 Des 2026
# atas pembagian tugas Phase 0; diintegrasikan dan diuji ulang oleh Muse.
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, localcontext
import math
import re
from typing import Any

_CURRENCY_PATTERN = re.compile(r"\A[A-Z]{3}\Z")
_MIN_PERIODS = 1
_MAX_PERIODS = 30
_MIN_DISCOUNT_RATE = Decimal("-0.99")
_MAX_DISCOUNT_RATE = Decimal("5")
_DECIMAL_PRECISION = 28
_TWO_DECIMAL_PLACES = Decimal("0.01")
_NEGATIVE_RATE_WARNING = "negative_discount_rate_requires_policy_approval"

# Registry mata uang aplikasi (subset ISO 4217 yang didukung Phase 0).
# Pola 3 huruf saja tidak membuktikan kode mata uang sah (PRD Lampiran A).
SUPPORTED_CURRENCIES = frozenset({
    "IDR", "USD", "EUR", "SGD", "JPY", "AUD", "GBP", "CNY", "MYR", "THB",
    "PHP", "VND", "KRW", "INR", "AED", "SAR", "CHF", "CAD", "NZD", "HKD",
    "TWD", "BND", "KHR", "LAK", "MMK", "PKR", "BDT", "LKR", "NPR", "QAR",
    "KWD", "BHD", "OMR", "TRY", "ZAR", "BRL", "MXN", "SEK", "NOK", "DKK",
    "PLN", "RUB", "UAH", "EGP", "NGN", "KES", "XAU", "XAG",
})


def _validate_finite_number(
    value: Any,
    *,
    type_error_code: str,
    finite_error_code: str,
) -> Decimal:
    """Memvalidasi angka int/float (bukan bool) yang finite dan mengonversi ke Decimal."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(type_error_code)
    if not math.isfinite(value):
        raise ValueError(finite_error_code)
    return Decimal(str(value))


def _validate_cash_flows(
    cash_flows: Any,
    *,
    expected_length: int,
    list_error_code: str,
    length_error_code: str,
    type_error_code: str,
    finite_error_code: str,
) -> list[Decimal]:
    """Memvalidasi daftar arus kas dan mengembalikannya sebagai daftar Decimal."""
    if not isinstance(cash_flows, list):
        raise ValueError(list_error_code)
    if len(cash_flows) != expected_length:
        raise ValueError(length_error_code)
    return [
        _validate_finite_number(
            cf,
            type_error_code=type_error_code,
            finite_error_code=finite_error_code,
        )
        for cf in cash_flows
    ]


def _compute_npv_series(
    raw_cash_flows: list[int | float],
    cf_decimals: list[Decimal],
    rate_dec: Decimal,
) -> tuple[float, str, list[dict[str, Any]]]:
    """Menghitung NPV, nilai Decimal penuh, dan jejak perhitungan per periode."""
    with localcontext() as ctx:
        ctx.prec = _DECIMAL_PRECISION
        one = Decimal("1")
        one_plus_r = one + rate_dec
        npv_dec = Decimal("0")
        trace: list[dict[str, Any]] = []

        for t, (cf_raw, cf_dec) in enumerate(zip(raw_cash_flows, cf_decimals)):
            if t == 0:
                discount_factor = one
                present_value = cf_dec
            else:
                divisor = one_plus_r**t
                discount_factor = one / divisor
                present_value = cf_dec / divisor

            npv_dec += present_value
            trace.append(
                {
                    "t": t,
                    "cash_flow": cf_raw,
                    "discount_factor": str(discount_factor),
                    "present_value": str(present_value),
                }
            )

        npv_rounded = npv_dec.quantize(_TWO_DECIMAL_PLACES, rounding=ROUND_HALF_UP)
        npv_float = 0.0 if npv_rounded == 0 else float(npv_rounded)
        return npv_float, str(npv_dec), trace


def calculate_npv(
    currency: str,
    periods: int,
    cash_flows: list[int | float],
    discount_rate: int | float,
    scenarios: list[dict[str, Any]] | None = None,
    formula_version: str = "npv-v1",
) -> dict[str, Any]:
    """Menghitung Net Present Value (NPV) deterministik beserta skenario dan jejak hitung."""
    if not isinstance(currency, str) or not _CURRENCY_PATTERN.fullmatch(currency):
        raise ValueError("invalid_currency_format")
    if currency not in SUPPORTED_CURRENCIES:
        raise ValueError("unsupported_currency_code")

    if isinstance(periods, bool) or not isinstance(periods, int):
        raise ValueError("periods_must_be_int")
    if periods < _MIN_PERIODS or periods > _MAX_PERIODS:
        raise ValueError("periods_out_of_range")

    if not isinstance(formula_version, str) or not formula_version.strip():
        raise ValueError("invalid_formula_version")

    expected_length = periods + 1
    cf_decimals = _validate_cash_flows(
        cash_flows,
        expected_length=expected_length,
        list_error_code="cash_flows_must_be_list",
        length_error_code="cash_flows_length_must_equal_periods_plus_1",
        type_error_code="cash_flow_must_be_number",
        finite_error_code="cash_flow_must_be_finite",
    )

    rate_dec = _validate_finite_number(
        discount_rate,
        type_error_code="discount_rate_must_be_number",
        finite_error_code="discount_rate_must_be_finite",
    )
    if rate_dec < _MIN_DISCOUNT_RATE or rate_dec > _MAX_DISCOUNT_RATE:
        raise ValueError("discount_rate_out_of_range")

    warnings: list[str] = []
    if rate_dec < Decimal("0"):
        warnings.append(_NEGATIVE_RATE_WARNING)

    npv_float, npv_raw, calculation_trace = _compute_npv_series(
        cash_flows,
        cf_decimals,
        rate_dec,
    )

    scenario_results: list[dict[str, Any]] = []
    if scenarios is not None:
        if not isinstance(scenarios, list):
            raise ValueError("scenarios_must_be_list")

        seen_scenario_ids: set[str] = set()
        for scenario in scenarios:
            if not isinstance(scenario, dict):
                raise ValueError("scenario_must_be_dict")

            raw_scenario_id = scenario.get("scenario_id")
            if not isinstance(raw_scenario_id, str) or not raw_scenario_id.strip():
                raise ValueError("scenario_id_required")

            scenario_id = raw_scenario_id.strip()
            if scenario_id in seen_scenario_ids:
                raise ValueError("duplicate_scenario_id")
            seen_scenario_ids.add(scenario_id)

            if "label" in scenario and scenario["label"] is not None:
                if not isinstance(scenario["label"], str):
                    raise ValueError("scenario_label_must_be_str")

            scenario_cfs = scenario.get("cash_flows")
            scenario_cf_decimals = _validate_cash_flows(
                scenario_cfs,
                expected_length=expected_length,
                list_error_code="scenario_cash_flows_must_be_list",
                length_error_code="scenario_cash_flows_length_must_equal_periods_plus_1",
                type_error_code="scenario_cash_flow_must_be_number",
                finite_error_code="scenario_cash_flow_must_be_finite",
            )

            sc_npv, sc_npv_raw, _ = _compute_npv_series(
                scenario_cfs,
                scenario_cf_decimals,
                rate_dec,
            )
            scenario_results.append(
                {
                    "scenario_id": scenario_id,
                    "npv": sc_npv,
                    "npv_raw": sc_npv_raw,
                }
            )

    return {
        "currency": currency,
        "periods": periods,
        "period_convention": "regular_interval",
        "discount_rate": discount_rate,
        "cash_flows": list(cash_flows),
        "formula_version": formula_version,
        "npv": npv_float,
        "npv_raw": npv_raw,
        "scenarios": scenario_results,
        "calculation_trace": calculation_trace,
        "warnings": warnings,
    }