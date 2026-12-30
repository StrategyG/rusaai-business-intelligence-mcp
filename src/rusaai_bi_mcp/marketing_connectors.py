"""Read-only marketing connector registry (no live calls, no secrets).

Layer ini hanya mendefinisikan adapter metadata: registry konektor,
pemetaan field per platform ke skema kanonis tunggal, dan validasi
konfigurasi berbasis NAMA env var (bukan nilai token/rahasia). Koneksi
live ke platform mana pun tetap membutuhkan OAuth/token/API dengan
consent pengguna per platform; modul ini tidak menyimpan rahasia apa pun
dan tidak melakukan scraping atau panggilan jaringan.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .errors import ToolError

CANONICAL_FIELDS = (
    "impressions", "clicks", "spend", "revenue", "conversions",
    "ctr", "cpc", "cpm", "conversion_rate", "roas",
)

_ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
_SECRET_HINTS = ("token", "secret", "password", "passwd", "api_key", "apikey", "credential", "private_key")


@dataclass(frozen=True)
class ConnectorSpec:
    platform: str
    display_name: str
    channel: str
    required_env_vars: tuple[str, ...]
    field_mapping: dict[str, str]


def _m(**mapping: str) -> dict[str, str]:
    return {k: mapping[k] for k in CANONICAL_FIELDS if k in mapping}


CONNECTOR_REGISTRY: tuple[ConnectorSpec, ...] = (
    ConnectorSpec("meta_ads", "Meta Ads", "paid", ("META_ADS_ACCESS_TOKEN", "META_ADS_AD_ACCOUNT_ID"), _m(impressions="impressions", clicks="clicks", spend="spend", revenue="purchase_roas", conversions="actions:offsite_conversion", ctr="ctr", cpc="cpc", cpm="cpm", conversion_rate="conversion_rate", roas="purchase_roas")),
    ConnectorSpec("google_ads", "Google Ads", "paid", ("GOOGLE_ADS_CLIENT_ID", "GOOGLE_ADS_CLIENT_SECRET", "GOOGLE_ADS_REFRESH_TOKEN", "GOOGLE_ADS_CUSTOMER_ID"), _m(impressions="impressions", clicks="clicks", spend="cost_micros", revenue="conversions_value", conversions="conversions", ctr="ctr", cpc="average_cpc", cpm="cost_per_mille", conversion_rate="conversion_rate", roas="conversion_value_per_cost")),
    ConnectorSpec("ga4", "Google Analytics 4", "analytics", ("GA4_PROPERTY_ID", "GA4_CLIENT_EMAIL", "GA4_PRIVATE_KEY"), _m(impressions="screenPageViews", clicks="engagementEvents", conversions="conversions", revenue="totalRevenue", conversion_rate="engagementRate")),
    ConnectorSpec("search_console", "Google Search Console", "analytics", ("GSC_SITE_URL", "GSC_CLIENT_EMAIL", "GSC_PRIVATE_KEY"), _m(impressions="impressions", clicks="clicks", ctr="ctr", conversion_rate="position")),
    ConnectorSpec("youtube", "YouTube", "organic", ("YOUTUBE_API_KEY", "YOUTUBE_CHANNEL_ID"), _m(impressions="views", clicks="likes", conversions="subscribersGained")),
    ConnectorSpec("tiktok_ads", "TikTok Ads", "paid", ("TIKTOK_ADS_ACCESS_TOKEN", "TIKTOK_ADS_ADVERTISER_ID"), _m(impressions="impressions", clicks="clicks", spend="spend", revenue="conversion", conversions="conversions", ctr="ctr", cpc="cpc", cpm="cpm", conversion_rate="conversion_rate", roas="roas")),
    ConnectorSpec("tiktok_organic", "TikTok Organic", "organic", ("TIKTOK_ORGANIC_ACCESS_TOKEN", "TIKTOK_ORGANIC_OPEN_ID"), _m(impressions="video_views", clicks="likes", conversions="followers")),
    ConnectorSpec("shopee_ads", "Shopee Ads", "paid", ("SHOPEE_ADS_ACCESS_TOKEN", "SHOPEE_SHOP_ID"), _m(impressions="impression", clicks="click", spend="cost", revenue="revenue", conversions="conversion", ctr="ctr", cpc="cpc", conversion_rate="conversion_rate", roas="roas")),
    ConnectorSpec("shopee_affiliate", "Shopee Affiliate", "affiliate", ("SHOPEE_AFFILIATE_ACCESS_TOKEN", "SHOPEE_AFFILIATE_ID"), _m(impressions="clicks", clicks="clicks", revenue="commission", conversions="orders")),
    ConnectorSpec("tokopedia", "Tokopedia", "marketplace", ("TOKOPEDIA_ACCESS_TOKEN", "TOKOPEDIA_SHOP_ID"), _m(impressions="product_views", clicks="clicks", revenue="revenue", conversions="orders")),
    ConnectorSpec("linkedin", "LinkedIn", "paid", ("LINKEDIN_ACCESS_TOKEN", "LINKEDIN_AD_ACCOUNT_ID"), _m(impressions="impressions", clicks="clicks", spend="costInUsd", conversions="conversions", ctr="clickThroughRate", cpc="cpcInUsd")),
    ConnectorSpec("x", "X (Twitter)", "organic", ("X_BEARER_TOKEN",), _m(impressions="impression_count", clicks="engagement", conversions="followers")),
    ConnectorSpec("pinterest", "Pinterest", "paid", ("PINTEREST_ACCESS_TOKEN", "PINTEREST_AD_ACCOUNT_ID"), _m(impressions="impressions", clicks="clicks", spend="spend", conversions="conversions", ctr="ctr", cpc="cpc", cpm="cpm", conversion_rate="conversion_rate")),
    ConnectorSpec("whatsapp_business", "WhatsApp Business", "messaging", ("WHATSAPP_BUSINESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID"), _m(impressions="messages_sent", clicks="messages_read", conversions="messages_delivered")),
    ConnectorSpec("email", "Email", "email", ("EMAIL_PROVIDER_API_KEY", "EMAIL_FROM_ADDRESS"), _m(impressions="delivered", clicks="clicks", conversions="conversions", conversion_rate="open_rate")),
)

REGISTRY_BY_PLATFORM = {c.platform: c for c in CONNECTOR_REGISTRY}


def _reject_secret_keys(value: object, path: str = "arguments") -> None:
    if isinstance(value, dict):
        for key, sub in value.items():
            low = str(key).lower()
            if any(hint in low for hint in _SECRET_HINTS) and not str(key).endswith("_ENV") and "ENV" not in str(key).upper().split("_")[-2:]:
                raise ToolError("invalid_arguments", f"{path}.{key} tidak boleh berisi token/rahasia; cukup nama env var.")
            _reject_secret_keys(sub, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for i, sub in enumerate(value):
            _reject_secret_keys(sub, f"{path}[{i}]")


def _validate_env_names(names: object, label: str) -> set[str]:
    if names is None:
        return set()
    if not isinstance(names, (list, tuple)) or not all(isinstance(n, str) for n in names):
        raise ToolError("invalid_arguments", f"{label} harus berupa daftar nama env var (string).")
    for name in names:
        if not _ENV_NAME.match(name):
            raise ToolError("invalid_arguments", f"Nama env var tidak valid: {name!r}. Gunakan hanya nama (mis. META_ADS_ACCESS_TOKEN), bukan nilainya.")
    return set(names)


def _configured_sets(arguments: dict) -> tuple[set[str], dict[str, set[str]]]:
    if not isinstance(arguments, dict):
        raise ToolError("invalid_arguments", "arguments harus berupa objek.")
    _reject_secret_keys(arguments)
    global_names = _validate_env_names(arguments.get("configured_env_vars"), "configured_env_vars")
    per_platform: dict[str, set[str]] = {}
    raw = arguments.get("connectors") or arguments.get("configured") or {}
    if not isinstance(raw, dict):
        raise ToolError("invalid_arguments", "connectors harus berupa objek platform -> daftar nama env var.")
    for platform, names in raw.items():
        if platform not in REGISTRY_BY_PLATFORM:
            raise ToolError("invalid_arguments", f"Platform tidak dikenal: {platform}. Pilihan: {', '.join(sorted(REGISTRY_BY_PLATFORM))}.")
        per_platform[platform] = _validate_env_names(names, f"connectors.{platform}")
    return global_names, per_platform


def connector_status(spec: ConnectorSpec, present: set[str]) -> dict:
    missing = [v for v in spec.required_env_vars if v not in present]
    return {
        "platform": spec.platform,
        "display_name": spec.display_name,
        "channel": spec.channel,
        "mode": "read_only",
        "status": "configured" if not missing else "not_configured",
        "required_env_vars": list(spec.required_env_vars),
        "missing_env_vars": missing,
        "consent_required": True,
        "live_connection": "requires_user_oauth_or_token_consent_per_platform",
        "canonical_schema": list(CANONICAL_FIELDS),
        "field_mapping": dict(spec.field_mapping),
    }


def marketing_list_connectors(arguments: dict) -> dict:
    global_names, per_platform = _configured_sets(arguments or {})
    connectors = [
        connector_status(spec, per_platform.get(spec.platform, global_names))
        for spec in CONNECTOR_REGISTRY
    ]
    configured = sum(1 for c in connectors if c["status"] == "configured")
    return {
        "connectors": connectors,
        "total": len(connectors),
        "configured_count": configured,
        "not_configured_count": len(connectors) - configured,
        "canonical_schema": list(CANONICAL_FIELDS),
        "secrets_stored": False,
        "mode": "read_only",
        "note": "Tanpa OAuth/token/API langsung koneksi live belum terhubung; status hanya memvalidasi nama env var yang tersedia, tanpa menyimpan token/rahasia.",
    }


def marketing_connector_status(arguments: dict) -> dict:
    if not isinstance(arguments, dict) or not arguments.get("platform"):
        raise ToolError("invalid_arguments", "platform wajib diisi.")
    platform = str(arguments["platform"])
    spec = REGISTRY_BY_PLATFORM.get(platform)
    if spec is None:
        raise ToolError("invalid_arguments", f"Platform tidak dikenal: {platform}. Pilihan: {', '.join(sorted(REGISTRY_BY_PLATFORM))}.")
    global_names, per_platform = _configured_sets(arguments)
    present = per_platform.get(platform, global_names)
    result = connector_status(spec, present)
    result["secrets_stored"] = False
    result["note"] = "Koneksi live butuh consent pengguna per platform (OAuth/token/API); adapter ini read-only."
    return result
