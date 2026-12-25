"""Perakitan dispatcher + handler domain.

Handler dipasang hanya sesudah modulnya teruji dari disk. Tool yang belum
punya handler tetap terdaftar di katalog dan menjawab
tool_not_implemented secara eksplisit.
"""

from __future__ import annotations

from .calculation import calculate_npv
from .context_policy_audit import TenantContext, require_scope
from pathlib import Path

from .data_gateway import CsvDataGateway
from .data_quality import assess_rows
from .dispatcher import Dispatcher
from .semantic import compute_kpi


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
) -> Dispatcher:
    audit_hook = None
    if audit_log is not None:

        def audit_hook(tool: str, arguments: dict, status: str) -> None:
            audit_log.append(
                tenant_id=authenticated_tenant_id or "unauthenticated",
                actor_id=actor_id,
                action=f"tools/call:{tool}:{status}",
                payload={"arguments": arguments},
            )

    return Dispatcher(
        audit_hook=audit_hook,
        handlers={
            "business_context_get": _make_business_context_get(authenticated_tenant_id),
            "investment_npv_calculate": _investment_npv_calculate,
            "kpi_analyze": _make_kpi_analyze(authenticated_tenant_id, data_dir),
        }
    )
