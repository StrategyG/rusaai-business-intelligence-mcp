"""Perakitan dispatcher + handler domain.

Handler dipasang hanya sesudah modulnya teruji dari disk. Tool yang belum
punya handler tetap terdaftar di katalog dan menjawab
tool_not_implemented secara eksplisit.
"""

from __future__ import annotations

from .calculation import calculate_npv
from . import design_tools as _design
from . import paid_ads as _paid_ads
from . import marketing_insights as _marketing, marketing_connectors as _mconnectors
from .pilot_mode import pilot_read_only_enabled
from .context_policy_audit import TenantContext, require_scope
from pathlib import Path
from .seller_tools import SELLER_HANDLERS
from .sales import sales_handlers

from .data_gateway import CsvDataGateway
from .data_quality import assess_rows
from .dispatcher import Dispatcher
from .semantic import compute_kpi
from .research_catalog import ResearchCatalog
from .rights_registry import RightsRegistry
from . import analysis_tools as _analysis
from . import decision_tools as _decision
from . import promotion_tools as _promo
from . import experiment_tools as _exp
from . import governance_tools as _gov
_GOV_STORE: dict = {}
import json as _json


def _make_business_context_get(authenticated_tenant_id: str | None):
    """Handler konteks dengan batas identitas.

    Tenant dari argumen TIDAK dipercaya sebagai identitas. Bila lapisan
    autentikasi server sudah menetapkan tenant, argumen yang berbeda
    ditolak (cross-tenant). Bila belum ada autentikasi, hasil ditandai
    identity_verified=False dan tidak boleh dipakai untuk akses data.
    """

    def handler(arguments: dict) -> dict:
        requested = arguments.get("tenant_id")
        if authenticated_tenant_id is not None and requested != authenticated_tenant_id:
            raise PermissionError("cross_tenant_access_denied")
        result = _business_context_get(arguments)
        result["identity_verified"] = authenticated_tenant_id is not None
        if authenticated_tenant_id is None:
            result["limitations"].append(
                "identitas tenant belum diverifikasi lapisan autentikasi; "
                "argumen tenant bukan bukti hak akses"
            )
        return result

    return handler


def _business_context_get(arguments: dict) -> dict:
    """Validasi konteks tenant dari argumen; belum ada sumber data organisasi.

    Jujur soal batas: belum terhubung ke data gateway, jadi yang
    dikembalikan adalah konteks terotorisasi dari permintaan itu sendiri
    beserta limitations, bukan data organisasi rekaan.
    """
    tenant_id = arguments.get("tenant_id")
    actor_id = arguments.get("actor_id") or "unknown-actor"
    raw_roles = arguments.get("roles") or []
    if not isinstance(raw_roles, list):
        raise ValueError("roles_must_be_array")
    roles = tuple(raw_roles)
    unit = arguments.get("unit")
    unit_scope = (unit,) if isinstance(unit, str) and unit.strip() else ()
    context = TenantContext(
        tenant_id=tenant_id,
        actor_id=actor_id,
        roles=roles,
        unit_scope=unit_scope,
    )
    if unit:
        require_scope(context, unit)
    return {
        "tenant_id": context.tenant_id,
        "actor_id": context.actor_id,
        "roles": list(context.roles),
        "unit_scope": list(context.unit_scope),
        "data_classification": context.data_classification,
        "provenance": "request_arguments",
        "freshness": "not_connected",
        "limitations": [
            "data gateway organisasi belum terhubung (Phase 0)",
            "identitas/role belum diverifikasi Policy Engine",
        ],
    }


def _investment_npv_calculate(arguments: dict) -> dict:
    return calculate_npv(
        currency=arguments.get("currency"),
        periods=arguments.get("periods"),
        cash_flows=arguments.get("cash_flows"),
        discount_rate=arguments.get("discount_rate"),
        scenarios=arguments.get("scenarios"),
        formula_version=arguments.get("formula_version") or "npv-v1",
    )


def _make_kpi_analyze(authenticated_tenant_id: str | None, data_dir: str | Path | None):
    """Vertical slice: CSV gateway -> data quality -> semantic KPI.

    Tanpa tenant terautentikasi atau direktori data server, tool menolak:
    argumen pemanggil tidak pernah menjadi bukti identitas.
    """

    def handler(arguments: dict) -> dict:
        if authenticated_tenant_id is None:
            raise PermissionError("authenticated_tenant_required")
        if data_dir is None:
            raise PermissionError("data_gateway_not_configured")
        requested = arguments.get("tenant_id")
        if requested is not None and requested != authenticated_tenant_id:
            raise PermissionError("cross_tenant_access_denied")
        gateway = CsvDataGateway(data_dir)
        loaded = gateway.load(
            arguments.get("dataset_ref"),
            authenticated_tenant_id=authenticated_tenant_id,
        )
        if not loaded["rows"]:
            return {"status": "needs_evidence", "reason": "no_tenant_rows"}
        # Legacy multi-tenant CSV: expose only the caller's evidence.
        if arguments.get("dataset_ref") != "seller.csv":
            import hashlib
            source = loaded["source"]
            source.pop("total_rows_in_file")
            source.pop("other_tenant_rows_excluded")
            canonical = _json.dumps(loaded["rows"], sort_keys=True, separators=(",", ":"))
            source["sha256"] = hashlib.sha256(canonical.encode()).hexdigest()
            source["hash_scope"] = "tenant_rows"
        quality = assess_rows(loaded["rows"])
        if quality["quality_status"] == "fail":
            return {
                "status": "data_quality_fail",
                "data_quality": quality,
                "source": loaded["source"],
                "limitations": ["KPI tidak dihitung dari data yang gagal quality gate"],
            }
        kpi = compute_kpi(
            arguments.get("metric_id"),
            loaded["rows"],
            arguments.get("period"),
            target=arguments.get("target_idr"),
        )
        if not kpi["row_count"]:
            return {"status": "needs_evidence", "reason": "no_rows_in_period"}
        return {
            "status": "ok",
            "tenant_id": authenticated_tenant_id,
            "kpi": kpi,
            "data_quality": quality,
            "source": loaded["source"],
            "evidence_refs": [f"sha256:{loaded['source']['sha256']}"],
        }

    return handler


def build_dispatcher(
    authenticated_tenant_id: str | None = None,
    data_dir: str | Path | None = None,
    audit_log=None,
    actor_id: str = "unknown",
    *, pilot_read_only: bool | None = None,
) -> Dispatcher:
    if pilot_read_only is None:
        pilot_read_only = pilot_read_only_enabled()
    audit_hook = None
    if audit_log is not None:

        def audit_hook(tool: str, arguments: dict, status: str) -> None:
            audit_log.append(
                tenant_id=authenticated_tenant_id or "unauthenticated",
                actor_id=actor_id,
                action=f"tools/call:{tool}:{status}",
                payload={"arguments": arguments},
            )

    catalog = _load_research_catalog()
    rights_registry = RightsRegistry(_catalog_records())

    def _search(args):
        items = catalog.search(
            query=args.get("query", ""),
            domain=args.get("domain"),
            year_from=args.get("year_from"),
            year_to=args.get("year_to"),
            limit=args.get("limit", 10),
        )
        return {"total": len(items), "items": items,
                "warnings": ["Metadata katalog saja (CATALOG_ONLY); full-text belum terverifikasi."]}

    def _get(args):
        if not isinstance(args.get("dissertation_id"), str) or not args["dissertation_id"].strip():
            raise ValueError("dissertation_id_required")
        rec = catalog.get(args["dissertation_id"])
        if rec is None:
            raise ValueError("dissertation_not_found")
        return rec

    def _evidence(args):
        if not isinstance(args.get("query"), str) or not args["query"].strip():
            raise ValueError("query_required")
        limit = args.get("limit", 5)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 20:
            raise ValueError("limit_must_be_integer_1_20")
        # The catalog exposes metadata only. A mounted PDF and its filename
        # do not establish provenance or permission to disclose source text.
        return {"status": "needs_evidence", "hits": [],
                "limitations": ["Full-text dinonaktifkan sampai sumber dan izin terverifikasi"]}

    def _rights(args):
        if not isinstance(args.get("dissertation_id"), str) or not args["dissertation_id"].strip():
            raise ValueError("dissertation_id_required")
        rec = rights_registry.get(args["dissertation_id"])
        if rec is None:
            raise ValueError("dissertation_not_found")
        rec = dict(rec)
        rec["document_status"] = "CATALOG_ONLY"
        rec["ingestion_allowed"] = bool(rec.get("indexing_allowed"))
        return rec

    return Dispatcher(
        audit_hook=audit_hook,
        pilot_read_only=pilot_read_only,
        handlers={
            "business_diagnose": _analysis.business_diagnose,
            "business_model_analyze": _analysis.business_model_analyze,
            "strategic_environment_analyze": _analysis.strategic_environment_analyze,
            "financial_performance_analyze": _make_financial(authenticated_tenant_id, data_dir),
            "market_research_synthesize": _make_market(catalog),
            "operational_efficiency_analyze": _analysis.operational_efficiency_analyze,
            "risk_assess": _analysis.risk_assess,
            "investment_business_case_create": _decision.investment_business_case_create,
            "executive_decision_brief": _decision.executive_decision_brief,
            "search_dissertations": _search,
            "get_dissertation": _get,
            "list_research_domains": lambda args: {"domains": catalog.domains()},
            "inspect_source_rights": _rights,
            "search_evidence": _evidence,
            "audit_promotion_predictability": _promo.audit_promotion_predictability,
            "calculate_promotion_habit_risk": _promo.calculate_promotion_habit_risk,
            "evaluate_same_day_trigger": _promo.evaluate_same_day_trigger,
            "map_ocean_to_funnel": _promo.map_ocean_to_funnel,
            "design_ab_test": _exp.design_ab_test,
            "evaluate_ab_test": _exp.evaluate_ab_test,
            "calculate_incremental_lift": _exp.calculate_incremental_lift,
            "validate_marketing_compliance": _promo.validate_marketing_compliance,
            "register_experiment_plan": lambda args: _gov.register_plan_persistent(args, authenticated_tenant_id),
            "check_evaluation_allowed": lambda args: _gov.check_evaluation_persistent(args, authenticated_tenant_id),
            "adjust_multiple_testing": _gov.adjust_multiple_testing,
            "business_context_get": _make_business_context_get(authenticated_tenant_id),
            **SELLER_HANDLERS,
            **sales_handlers(authenticated_tenant_id, actor_id, read_only=pilot_read_only),
            "investment_npv_calculate": _investment_npv_calculate,
            "marketing_normalize_insights": _marketing.marketing_normalize_insights,
            "marketing_audit_utm": _marketing.marketing_audit_utm,
            "marketing_detect_creative_fatigue": _marketing.marketing_detect_creative_fatigue,
            "marketing_calculate_cac_ltv_payback": _marketing.marketing_calculate_cac_ltv_payback, "marketing_list_connectors": _mconnectors.marketing_list_connectors, "marketing_connector_status": _mconnectors.marketing_connector_status,
            "paid_ads_normalize": _paid_ads.paid_ads_normalize,
            "paid_ads_calculate_metrics": _paid_ads.paid_ads_calculate_metrics,
            "paid_ads_budget_pacing": _paid_ads.paid_ads_budget_pacing,
            "paid_ads_validate_draft": _paid_ads.paid_ads_validate_draft,
            "paid_ads_detect_spend_anomaly": _paid_ads.paid_ads_detect_spend_anomaly,
            "market_trends": _design.market_trends,
            "product_rank": _design.product_rank,
            "distribution_validate": _design.distribution_validate,
            "conversion_compare": _design.conversion_compare,
            "reconcile_orders": _design.reconcile_orders,
            "calculate_profit": _design.calculate_profit,
            "evidence_graph": _design.evidence_graph,
            "kpi_analyze": _make_kpi_analyze(authenticated_tenant_id, data_dir),
        }
    )


_CATALOG_CACHE = None


def _load_research_catalog() -> ResearchCatalog:
    """Muat katalog riset dari data/research_catalog.json (metadata saja)."""
    global _CATALOG_CACHE
    if _CATALOG_CACHE is None:
        path = Path(__file__).resolve().parents[2] / "data" / "research_catalog.json"
        data = _json.loads(path.read_text(encoding="utf-8"))
        _CATALOG_CACHE = ResearchCatalog(data["records"])
    return _CATALOG_CACHE


def _catalog_records() -> list:
    path = Path(__file__).resolve().parents[2] / "data" / "research_catalog.json"
    return _json.loads(path.read_text(encoding="utf-8"))["records"]


def _make_financial(authenticated_tenant_id, data_dir):
    kpi_handler = _make_kpi_analyze(authenticated_tenant_id, data_dir)

    def handler(arguments: dict) -> dict:
        if arguments.get("currency") not in (None, "IDR"):
            raise ValueError("currency_not_supported_yet")
        result = kpi_handler({
            "metric_id": "revenue_net_monthly",
            "tenant_id": arguments.get("tenant_id"),
            "period": arguments.get("period"),
            "dataset_ref": arguments.get("dataset_ref"),
        })
        result["analysis"] = "financial_performance"
        result["limitations"] = [
            "hanya revenue net dari dataset; margin/laba butuh data biaya",
        ]
        return result

    return handler


def _make_market(catalog):
    def handler(arguments: dict) -> dict:
        question = arguments.get("question", "")
        items = catalog.search(query=question, limit=5)
        return {
            "status": "catalog_evidence" if items else "needs_evidence",
            "question": question,
            "scope": arguments.get("scope"),
            "sources": [
                {"id": i["id"], "author": i["author"], "year": i["year"],
                 "document_status": i["document_status"]}
                for i in items
            ],
            "limitations": [
                "sintesis dari metadata katalog saja, bukan full-text",
                "temuan tanpa sumber ditandai unknown",
            ],
        }

    return handler
