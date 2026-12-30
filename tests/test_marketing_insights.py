import json
import unittest
from unittest.mock import patch

from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.marketing_insights import (
    marketing_audit_utm,
    marketing_calculate_cac_ltv_payback,
    marketing_detect_creative_fatigue,
    marketing_normalize_insights,
)


DAY = "2026-12-01"
VALID_UTM = {"utm_source": "meta", "utm_medium": "paid-social",
             "utm_campaign": "paid-social-launch", "utm_content": "creative_a"}
COHORT = {"spend": "120", "new_customers": 4, "currency": "IDR", "horizon_months": 2,
          "months": [{"month": 1, "revenue": "100", "contribution_margin_rate": "0.5"},
                     {"month": 2, "revenue": "160", "contribution_margin_rate": "0.5"}]}


def fatigue_rows():
    return [
        {"ad_id": "ad-a", "date": DAY, "impressions": 1000, "clicks": 100,
         "spend": "100", "currency": "IDR", "frequency": "2"},
        {"ad_id": "ad-a", "date": "2026-12-02", "impressions": 1000, "clicks": 80,
         "spend": "120", "currency": "IDR", "frequency": "2.4"},
    ]


class MarketingInsightsTest(unittest.TestCase):
    def assert_normalized(self, platform, row):
        result = marketing_normalize_insights({"platform": platform, "rows": [row]})
        self.assertEqual(result["status"], "ok")
        item = result["rows"][0]
        for field, expected in {
            "platform": platform, "account_id": "account", "ad_id": "creative",
            "date": DAY, "impressions": 1000, "clicks": 20,
            "spend": "100.25", "revenue": "200", "conversions": 2,
            "currency": "IDR", "utm_source": platform,
        }.items():
            self.assertEqual(item[field], expected, field)
        self.assertIsNone(item["campaign_id"])
        self.assertIn("campaign_id", item["missing"])

    def test_meta(self):
        self.assert_normalized("meta", {
            "date_start": DAY, "account_id": "account", "ad_id": "creative",
            "impressions": "1000", "clicks": 20, "spend": "100.25",
            "purchase_value": "200", "conversions": 2, "account_currency": "IDR",
            "utm_source": "meta",
        })

    def test_youtube(self):
        self.assert_normalized("youtube", {
            "day": DAY, "channel_id": "account", "video_id": "creative",
            "thumbnail_impressions": 1000, "thumbnail_clicks": 20, "ad_cost": 100.25,
            "estimated_revenue": "200", "conversions": 2, "currency": "IDR",
            "utm_source": "youtube",
        })

    def test_tiktok(self):
        self.assert_normalized("tiktok", {
            "stat_time_day": DAY, "advertiser_id": "account", "ad_id": "creative",
            "impressions": 1000, "clicks": 20, "cost": "100.25",
            "purchase_value": "200", "conversion": 2, "currency": "IDR",
            "utm_source": "tiktok",
        })

    def test_shopee(self):
        self.assert_normalized("shopee", {
            "report_date": DAY, "shop_id": "account", "product_ad_id": "creative",
            "impressions": 1000, "clicks": 20, "expense": "100.25",
            "gmv": 200, "orders": "2", "currency": "IDR", "utm_source": "shopee",
        })

    def test_csv_matches_dict_and_rejects_duplicate_columns(self):
        row = {"day": DAY, "thumbnail_impressions": "1000", "thumbnail_clicks": "0"}
        expected = marketing_normalize_insights({"platform": "youtube", "rows": [row]})
        text = ",".join(row) + "\n" + ",".join(row.values()) + "\n"
        self.assertEqual(marketing_normalize_insights({"platform": "youtube", "csv": text}), expected)
        result = marketing_normalize_insights({"platform": "youtube",
                                               "csv": f"day,day\n{DAY},{DAY}\n"})
        self.assertEqual(result["status"], "needs_evidence")

    def test_missing_invalid_and_conflicting_insights_abstain(self):
        result = marketing_normalize_insights({"platform": "tiktok", "rows": [
            {"date": DAY, "impressions": 100, "spend": 12, "cost": 13, "conversions": False},
            {"date": DAY, "impressions": 10, "clicks": 20, "spend": 5},
        ]})
        self.assertEqual(result["status"], "needs_evidence")
        first, second = result["rows"]
        self.assertIn("clicks", first["missing"])
        self.assertIn("spend", first["conflicts"])
        self.assertIn("conversions", first["invalid"])
        self.assertIsNone(first["spend"])
        self.assertIsNone(second["clicks"])
        self.assertIn("currency", second["missing"])
        self.assertIn("clicks_gt_impressions", second["conflicts"])

    def test_utm_clean_rows_and_identical_duplicates(self):
        row = {**VALID_UTM, "link_id": "same"}
        result = marketing_audit_utm({"rows": [row, row]})
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["rows"][0]["utm"]["utm_campaign"], "paid-social-launch")

    def test_utm_invalid_and_duplicate_conflict(self):
        result = marketing_audit_utm({"rows": [
            {**VALID_UTM, "link_id": "same"},
            {"link_id": "same", "utm_source": " Shopee ", "utm_medium": "Paid Social",
             "utm_campaign": "Bad! campaign"},
        ]})
        self.assertEqual(result["status"], "invalid")
        first, second = result["rows"]
        self.assertIn("duplicate_link_conflict", first["issues"])
        self.assertEqual(second["utm"]["utm_medium"], "paid-social")
        self.assertIn("source_medium_mismatch", second["issues"])
        self.assertIn("campaign_medium_prefix_mismatch", second["issues"])
        self.assertIn("utm_campaign:invalid_slug", second["issues"])
        self.assertIn("utm_medium:casing_or_whitespace", second["issues"])

    def test_utm_missing_and_explicit_blank_abstain(self):
        result = marketing_audit_utm({"rows": [{"utm_source": " ", "utm_term": ""}]})
        self.assertEqual(result["status"], "needs_evidence")
        self.assertEqual(result["rows"][0]["missing"],
                         ["utm_source", "utm_medium", "utm_campaign", "utm_term"])

    def test_fatigue_detected_at_inclusive_thresholds(self):
        result = marketing_detect_creative_fatigue({"rows": fatigue_rows()})
        creative = result["creatives"][0]
        self.assertTrue(creative["fatigue_signal"])
        self.assertEqual(creative["evidence"]["ctr"], {
            "before": "0.100000", "after": "0.080000", "relative_change": "-0.200000",
            "threshold": "-0.2", "triggered": True,
        })
        self.assertTrue(all(metric["triggered"] for metric in creative["evidence"].values()))

    def test_fatigue_no_signal_with_improving_metrics(self):
        rows = fatigue_rows()
        rows[1].update(clicks=120, spend="90", frequency="1.5")
        creative = marketing_detect_creative_fatigue({"rows": rows})["creatives"][0]
        self.assertEqual(creative["status"], "ok")
        self.assertFalse(creative["fatigue_signal"])

    def test_fatigue_rejects_low_sample_gaps_mixed_scope_and_duplicates(self):
        first, second = fatigue_rows()
        for invalid in ({**second, "impressions": 99}, {**second, "date": "2026-12-03"},
                        {**second, "account_id": "other"}, first):
            with self.subTest(row=invalid):
                result = marketing_detect_creative_fatigue({"rows": [first, invalid]})
                self.assertEqual(result["status"], "needs_evidence")
                self.assertTrue(result["creatives"][0]["missing_or_invalid"])

    def test_fatigue_does_not_compare_costs_across_currencies(self):
        rows = fatigue_rows()
        rows[1]["currency"] = "USD"
        creative = marketing_detect_creative_fatigue({"rows": rows})["creatives"][0]
        self.assertEqual(set(creative["evidence"]), {"ctr", "frequency"})
        self.assertEqual(creative["unavailable"]["cpm"], "matching currency required")

    def test_cac_ltv_and_observed_payback(self):
        result = marketing_calculate_cac_ltv_payback(COHORT)
        self.assertEqual((result["cac"], result["observed_contribution_ltv"],
                          result["payback_month"]), ("30.000000", "32.500000", 2))
        result = marketing_calculate_cac_ltv_payback({**COHORT, "spend": "131"})
        self.assertFalse(result["payback_reached"])
        self.assertIsNone(result["payback_month"])

    def test_cac_missing_customers_or_horizon_abstains(self):
        for args in ({**COHORT, "new_customers": None, "conversions": 4},
                     {**COHORT, "months": COHORT["months"][:1]},
                     {**COHORT, "months": [COHORT["months"][0]] * 2}):
            with self.subTest(args=args):
                result = marketing_calculate_cac_ltv_payback(args)
                self.assertEqual(result["status"], "needs_evidence")
                self.assertTrue(result["missing_or_invalid"])
                self.assertNotIn("observed_contribution_ltv", result)

    def test_registration_dispatch_and_determinism_in_read_only_mode(self):
        with patch.dict("os.environ", {"RUSA_BI_PILOT_READ_ONLY": "1"}):
            dispatcher = build_dispatcher()
        listed = dispatcher.handle({"method": "tools/list"})["result"]["tools"]
        catalog = {tool["name"]: tool for tool in listed}
        examples = {
            "marketing_normalize_insights": {
                "platform": "meta", "rows": [{"date_start": DAY, "impressions": 10, "clicks": 1}],
            },
            "marketing_audit_utm": {"rows": [VALID_UTM]},
            "marketing_detect_creative_fatigue": {"rows": fatigue_rows()},
            "marketing_calculate_cac_ltv_payback": COHORT,
        }
        for name, args in examples.items():
            with self.subTest(tool=name):
                self.assertTrue(catalog[name]["annotations"]["readOnlyHint"])
                request = {"id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}
                first, second = (dispatcher.handle(request) for _ in range(2))
                self.assertEqual(json.dumps(first, allow_nan=False), json.dumps(second, allow_nan=False))
                self.assertFalse(first["result"]["isError"])
                self.assertEqual(first["result"]["structuredContent"]["status"], "ok")
