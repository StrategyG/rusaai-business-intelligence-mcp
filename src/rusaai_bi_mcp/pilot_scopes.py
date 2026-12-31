"""Scoped tool loading per layar Pilot Seller.

Konsolidasi 2027-01-01 (kritik Gemini Neon + ChatGPT): 76 tool aktif
tidak diekspos sekaligus ke UI/agen. Setiap layar pilot hanya memuat
5-8 tool penopangnya. Tool di luar scope tetap terdaftar dan dapat
dipanggil lewat Advanced, tidak dihapus.
"""

from __future__ import annotations

PILOT_SCREENS: dict[str, tuple[str, ...]] = {
    "dashboard": (
        "business_context_get",
        "kpi_analyze",
        "financial_performance_analyze",
        "sales_pipeline_report",
        "marketing_connector_status",
        "risk_assess",
    ),
    "produk": (
        "product_rank",
        "inventory_demand_forecast",
        "price_elasticity_estimate",
        "break_even_sensitivity_analyze",
        "calculate_profit",
    ),
    "sales_analytics": (
        "sales_performance_report",
        "sales_margin_report",
        "sales_forecast",
        "funnel_attribution_analyze",
        "conversion_compare",
        "reconcile_orders",
        "sales_anomaly_detect",
    ),
    "marketing_center": (
        "marketing_list_connectors",
        "marketing_connector_status",
        "marketing_normalize_insights",
        "marketing_audit_utm",
        "marketing_detect_creative_fatigue",
        "paid_ads_calculate_metrics",
        "paid_ads_budget_pacing",
        "ad_budget_allocate",
    ),
    "ai_assistant": (
        "business_diagnose",
        "executive_decision_brief",
        "search_evidence",
        "evidence_graph",
        "market_trends",
    ),
    "activity_integration": (
        "marketing_connector_status",
        "marketing_list_connectors",
        "distribution_validate",
        "sales_followup_queue",
        "check_evaluation_allowed",
    ),
}


def tools_for_screen(screen: str) -> tuple[str, ...]:
    """Tool scope satu layar pilot; layar tak dikenal ditolak."""
    try:
        return PILOT_SCREENS[screen]
    except KeyError:
        raise ValueError(f"unknown_pilot_screen:{screen}") from None


def pilot_tool_names() -> tuple[str, ...]:
    """Gabungan unik tool penopang 6 layar pilot, urutan stabil."""
    seen: list[str] = []
    for tools in PILOT_SCREENS.values():
        for name in tools:
            if name not in seen:
                seen.append(name)
    return tuple(seen)
