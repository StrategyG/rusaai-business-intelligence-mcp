"""Test lapisan konektor marketing read-only (tanpa OAuth/token/API langsung)."""
import unittest

from rusaai_bi_mcp import marketing_insights as mi
from rusaai_bi_mcp.errors import ToolError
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


class MarketingConnectorsTest(unittest.TestCase):
    def test_registry_covers_all_platforms_read_only(self):
        self.assertEqual({c.platform for c in CONNECTOR_REGISTRY}, EXPECTED_PLATFORMS)
        for spec in CONNECTOR_REGISTRY:
            self.assertLessEqual(set(spec.field_mapping), set(CANONICAL_FIELDS))
            self.assertTrue(spec.required_env_vars)

    def test_list_connectors_defaults_not_configured(self):
        result = marketing_list_connectors({})
        self.assertEqual(result["total"], len(EXPECTED_PLATFORMS))
        self.assertEqual(result["configured_count"], 0)
        self.assertEqual(result["not_configured_count"], result["total"])
        self.assertIs(result["secrets_stored"], False)
        self.assertEqual(result["mode"], "read_only")
        for conn in result["connectors"]:
            self.assertEqual(conn["status"], "not_configured")
            self.assertEqual(conn["mode"], "read_only")
            self.assertIs(conn["consent_required"], True)
            self.assertEqual(conn["missing_env_vars"], list(conn["required_env_vars"]))

    def test_list_connectors_configured_by_env_names_only(self):
        result = marketing_list_connectors({
            "connectors": {"meta_ads": ["META_ADS_ACCESS_TOKEN", "META_ADS_AD_ACCOUNT_ID"]},
            "configured_env_vars": ["X_BEARER_TOKEN"],
        })
        by_platform = {c["platform"]: c for c in result["connectors"]}
        self.assertEqual(by_platform["meta_ads"]["status"], "configured")
        self.assertEqual(by_platform["meta_ads"]["missing_env_vars"], [])
        self.assertEqual(by_platform["x"]["status"], "configured")
        self.assertEqual(by_platform["ga4"]["status"], "not_configured")
        self.assertEqual(result["configured_count"], 2)

    def test_connector_status_partial_missing(self):
        result = marketing_connector_status({
            "platform": "ga4",
            "configured_env_vars": ["GA4_PROPERTY_ID", "GA4_CLIENT_EMAIL"],
        })
        self.assertEqual(result["platform"], "ga4")
        self.assertEqual(result["status"], "not_configured")
        self.assertEqual(result["missing_env_vars"], ["GA4_PRIVATE_KEY"])
        self.assertIs(result["secrets_stored"], False)
        self.assertIn("impressions", result["canonical_schema"])

    def test_connector_status_unknown_platform_rejected(self):
        with self.assertRaises(ToolError) as exc:
            marketing_connector_status({"platform": "myspace"})
        self.assertEqual(exc.exception.code, "invalid_arguments")

    def test_secret_values_rejected(self):
        with self.assertRaises(ToolError) as exc:
            marketing_list_connectors({"access_token": "nilai-rahasia"})
        self.assertEqual(exc.exception.code, "invalid_arguments")

    def test_invalid_env_name_rejected(self):
        with self.assertRaises(ToolError) as exc:
            marketing_list_connectors({"configured_env_vars": ["bukan-env-var"]})
        self.assertEqual(exc.exception.code, "invalid_arguments")

    def test_tools_registered(self):
        names = {t.name for t in ALL_TOOLS}
        self.assertIn("marketing_list_connectors", names)
        self.assertIn("marketing_connector_status", names)
        self.assertEqual(len(ALL_TOOLS), 76)

    def test_normalize_google_ads_and_ga4(self):
        gads = mi.marketing_normalize_insights({"platform": "google_ads", "rows": [{
            "date": "2026-12-01", "customer_id": "123", "campaign_id": "c1",
            "ad_group_id": "ag1", "impressions": 1000, "clicks": 50,
            "cost_micros": 250000, "conversions": 5, "conversions_value": 500000,
            "currency": "IDR",
        }]})
        rec = gads["rows"][0]
        self.assertEqual(rec["impressions"], 1000)
        self.assertEqual(rec["clicks"], 50)
        self.assertEqual(rec["spend"], "250000")
        self.assertEqual(rec["conversions"], 5)
        self.assertEqual(rec["revenue"], "500000")
        ga4 = mi.marketing_normalize_insights({"platform": "ga4", "rows": [{
            "date": "2026-12-01", "screenPageViews": 800, "engagementEvents": 120,
            "conversions": 9, "totalRevenue": 750000, "currency": "IDR",
        }]})
        grec = ga4["rows"][0]
        self.assertEqual(grec["impressions"], 800)
        self.assertEqual(grec["clicks"], 120)
        self.assertEqual(grec["revenue"], "750000")

    def test_normalize_meta_ads_alias(self):
        result = mi.marketing_normalize_insights({"platform": "meta_ads", "rows": [{
            "date_start": "2026-12-01", "account_id": "act_1", "campaign_id": "c1",
            "ad_id": "a1", "impressions": 2000, "clicks": 80, "spend": 100000,
            "purchase_roas": 300000, "currency": "IDR",
        }]})
        rec = result["rows"][0]
        self.assertEqual(rec["impressions"], 2000)
        self.assertEqual(rec["spend"], "100000")


if __name__ == "__main__":
    unittest.main()
