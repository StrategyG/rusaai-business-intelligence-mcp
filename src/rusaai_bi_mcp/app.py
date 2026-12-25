"""Perakitan dispatcher + handler domain.

Handler dipasang hanya sesudah modulnya teruji dari disk. Tool yang belum
punya handler tetap terdaftar di katalog dan menjawab
tool_not_implemented secara eksplisit.
"""

from __future__ import annotations

from .calculation import calculate_npv
from .context_policy_audit import TenantContext, require_scope
from .dispatcher import Dispatcher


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


def build_dispatcher(authenticated_tenant_id: str | None = None) -> Dispatcher:
    return Dispatcher(
        handlers={
            "business_context_get": _make_business_context_get(authenticated_tenant_id),
            "investment_npv_calculate": _investment_npv_calculate,
        }
    )
