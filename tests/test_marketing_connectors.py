"""Test lapisan konektor marketing read-only (tanpa OAuth/token/API langsung)."""
import pytest

from rusaai_bi_mcp import marketing_insights as mi
from rusaai_bi_mcp.errors import MCPError
from rusaai_bi_mcp.marketing_connectors import (
    CANONICAL_FIELDS,
    CONNECTOR_REGISTRY,
    marketing_connector_status,
    marketing_list_connectors,
)
from rusaai_bi_mcp.registry import ALL_TOOLS

EXPECTED_PLATFORMS = {
    "meta_ads", "google_ads", "ga4", "search_console", "youtube",
    "tiktok_ads", "tiktok_organic", "shopee_ads", "shopee_affiliate",
    "tokopedia", "linkedin", "x", "pinterest", "whatsapp_business", "email",
}


def test_registry_covers_all_platforms_read_only():
    assert {c.platform for c in CONNECTOR_REGISTRY} == EXPECTED_PLATFORMS
    for spec in CONNECTOR_REGISTRY:
        assert set(spec.field_mapping) <= set(CANONICAL_FIELDS)
        assert spec.required_env_vars


def test_list_connectors_defaults_not_configured():
    result = marketing_list_connectors({})
    assert result["total"] == len(EXPECTED_PLATFORMS)
    assert result["configured_count"] == 0
    assert result["not_configured_count"] == result["total"]
    assert result["secrets_stored"] is False
    assert result["mode"] == "read_only"
    for conn in result["connectors"]:
        assert conn["status"] == "not_configured"
        assert conn["mode"] == "read_only"
        assert conn["consent_required"] is True
        assert conn["missing_env_vars"] == list(conn["required_env_vars"])


def test_list_connectors_configured_by_env_names_only():
    result = marketing_list_connectors({
        "connectors": {"meta_ads": ["META_ADS_ACCESS_TOKEN", "META_ADS_AD_ACCOUNT_ID"]},
        "configured_env_vars": ["X_BEARER_TOKEN"],
    })
    by_platform = {c["platform"]: c for c in result["connectors"]}
    assert by_platform["meta_ads"]["status"] == "configured"
    assert by_platform["meta_ads"]["missing_env_vars"] == []
    assert by_platform["x"]["status"] == "configured"
    assert by_platform["ga4"]["status"] == "not_configured"
    assert result["configured_count"] == 2


def test_connector_status_partial_missing():
    result = marketing_connector_status({
        "platform": "ga4",
        "configured_env_vars": ["GA4_PROPERTY_ID", "GA4_CLIENT_EMAIL"],
    })
    assert result["platform"] == "ga4"
    assert result["status"] == "not_configured"
    assert result["missing_env_vars"] == ["GA4_PRIVATE_KEY"]
    assert result["secrets_stored"] is False
    assert "impressions" in result["canonical_schema"]


def test_connector_status_unknown_platform_rejected():
    with pytest.raises(MCPError) as exc:
        marketing_connector_status({"platform": "myspace"})
    assert exc.value.code == "invalid_arguments"


def test_secret_values_rejected():
    with pytest.raises(MCPError) as exc:
        marketing_list_connectors({"access_token": "nilai-rahasia"})
    assert exc.value.code == "invalid_arguments"


def test_invalid_env_name_rejected():
    with pytest.raises(MCPError) as exc:
        marketing_list_connectors({"configured_env_vars": ["bukan-env-var"]})
    assert exc.value.code == "invalid_arguments"


def test_tools_registered():
    names = {t.name for t in ALL_TOOLS}
    assert "marketing_list_connectors" in names
    assert "marketing_connector_status" in names
    assert len(ALL_TOOLS) == 64


def test_normalize_google_ads_and_ga4():
    gads = mi.marketing_normalize_insights({"platform": "google_ads", "records": [{
        "date": "2026-12-01", "customer_id": "123", "campaign_id": "c1",
        "ad_group_id": "ag1", "impressions": 1000, "clicks": 50,
        "cost_micros": 250000, "conversions": 5, "conversions_value": 500000,
        "currency": "IDR",
    }]})
    rec = gads["records"][0]
    assert rec["impressions"] == 1000
    assert rec["clicks"] == 50
    assert rec["spend"] == 250000
    assert rec["conversions"] == 5
    assert rec["revenue"] == 500000
    ga4 = mi.marketing_normalize_insights({"platform": "ga4", "records": [{
        "date": "2026-12-01", "screenPageViews": 800, "engagementEvents": 120,
        "conversions": 9, "totalRevenue": 750000, "currency": "IDR",
    }]})
    grec = ga4["records"][0]
    assert grec["impressions"] == 800
    assert grec["clicks"] == 120
    assert grec["revenue"] == 750000


def test_normalize_meta_ads_alias():
    result = mi.marketing_normalize_insights({"platform": "meta_ads", "records": [{
        "date_start": "2026-12-01", "account_id": "act_1", "campaign_id": "c1",
        "ad_id": "a1", "impressions": 2000, "clicks": 80, "spend": 100000,
        "purchase_roas": 300000, "currency": "IDR",
    }]})
    rec = result["records"][0]
    assert rec["impressions"] == 2000
    assert rec["spend"] == 100000
