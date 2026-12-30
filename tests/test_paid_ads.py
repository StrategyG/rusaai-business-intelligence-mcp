import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from rusaai_bi_mcp.app import build_dispatcher
from rusaai_bi_mcp.paid_ads import (
    paid_ads_budget_pacing, paid_ads_calculate_metrics, paid_ads_detect_spend_anomaly,
    paid_ads_normalize, paid_ads_validate_draft,
)


METRICS = {"spend": 20, "revenue": 100, "conversions": "2.5", "impressions": 1000, "clicks": 50}
DRAFT = {"status": "paused", "budget_cap": 100, "human_approval": True}


def daily(*spend):
    return [{"date": f"2026-12-{day:02d}", "spend": value}
            for day, value in enumerate(spend, 1)]


class PaidAdsTest(unittest.TestCase):
    def test_normalization_all_eight_platforms(self):
        examples = {
            "meta": {"date_start": "2026-12-01", "adset_id": "group", "adset_name": "Group",
                     "effective_status": "PAUSED", "purchase_value": 100},
            "google": {"segments.date": "2026-12-01", "ad_group.id": "group",
                       "ad_group.name": "Group", "ad_group_ad.status": "PAUSED",
                       "metrics.cost_micros": 20_000_000, "metrics.conversions_value": 100},
            "tiktok": {"stat_time_day": "2026-12-01", "adgroup_id": "group",
                       "adgroup_name": "Group", "operation_status": "PAUSED", "cost": 20},
            "shopee": {"report_date": "2026-12-01", "product_ad_id": "ad",
                       "product_ad_name": "Ad", "expense": 20, "gmv": 100},
            "tokopedia": {"report_date": "2026-12-01", "topads_campaign_id": "campaign",
                          "product_ad_id": "ad", "product_ad_name": "Ad", "ad_cost": 20},
            "linkedin": {"report_date": "2026-12-01", "campaign_group_id": "campaign",
                         "linkedin_campaign_id": "group", "linkedin_campaign_name": "Group",
                         "creative_id": "ad", "creative_name": "Ad", "costInLocalCurrency": 20},
            "x": {"report_date": "2026-12-01", "line_item_id": "group", "line_item_name": "Group",
                  "promoted_tweet_id": "ad", "promoted_tweet_name": "Ad",
                  "billed_charge_local_micro": 20_000_000},
            "pinterest": {"report_date": "2026-12-01", "ad_group_id": "group", "ad_group_name": "Group",
                          "pin_promotion_id": "ad", "pin_promotion_name": "Ad",
                          "spend_in_micro_dollar": 20_000_000},
        }
        for platform, specific in examples.items():
            with self.subTest(platform=platform):
                result = paid_ads_normalize({"platform": platform, "rows": [{
                    **METRICS, "campaign_id": "campaign", "campaign_name": "Campaign",
                    "ad_id": "ad", "ad_name": "Ad", "status": "paused", "currency": "IDR",
                    **specific,
                }]})
                self.assertEqual(result["status"], "ok", result)
                row = result["rows"][0]
                self.assertEqual((row["platform"], row["campaign_id"], row["ad_id"], row["ad_name"],
                                  row["status"], row["date"], row["impressions"], row["clicks"],
                                  row["spend"], row["conversions"], row["revenue"]),
                                 (platform, "campaign", "ad", "Ad", "paused", "2026-12-01",
                                  1000, 50, "20", "2.5", "100"))
                if platform in {"shopee", "tokopedia"}:
                    self.assertIsNone(row["ad_set_id"])
                    self.assertIn("ad_set_id", row["missing"])
                else:
                    self.assertEqual((row["ad_set_id"], row["ad_set_name"]), ("group", "Group"))

    def test_google_only_uses_supplied_micros_and_maps_hierarchy(self):
        result = paid_ads_normalize({"platform": "google", "rows": [{
            "segments.date": "2026-12-01", "campaign.id": "007", "campaign.name": "Campaign",
            "ad_group.id": "group", "ad_group.name": "Group", "ad_group_ad.ad.id": "ad",
            "ad_group_ad.ad.name": "Ad", "metrics.impressions": 1000, "metrics.clicks": 20,
            "metrics.cost_micros": "20000001", "customer.currency_code": "usd",
        }]})
        row = result["rows"][0]
        self.assertEqual(result["status"], "ok")
        self.assertEqual((row["campaign_id"], row["ad_set_id"], row["ad_id"], row["spend"],
                          row["currency"]), ("007", "group", "ad", "20.000001", "USD"))
        self.assertIsNone(row["revenue"])
        self.assertIn("revenue", row["missing"])

    def test_csv_and_conflicting_or_missing_data(self):
        csv = "campaign_id,date,impressions,clicks,expense,spend,currency\nc,2026-12-01,100,101,10,11,IDR\n"
        result = paid_ads_normalize({"platform": "shopee", "csv": csv})
        self.assertEqual(result["status"], "needs_evidence")
        row = result["rows"][0]
        self.assertEqual(row["conflicts"], ["spend", "clicks_gt_impressions"])
        self.assertIsNone(row["spend"])
        self.assertIsNone(row["clicks"])
        self.assertIn("revenue", row["missing"])
        missing = paid_ads_normalize({"platform": "meta", "rows": [{"campaign_id": "c"}]})
        self.assertEqual(missing["status"], "needs_evidence")
        self.assertIn("date", missing["rows"][0]["missing"])

    def test_metrics_and_formulas(self):
        result = paid_ads_calculate_metrics(METRICS)
        expected = {"roas": "5.000000", "cpa": "8.000000", "cpc": "0.400000",
                    "cpm": "20.000000", "ctr": "0.050000"}
        self.assertEqual(result["status"], "ok")
        self.assertEqual({name: data["value"] for name, data in result["metrics"].items()}, expected)
        self.assertEqual(result["metrics"]["ctr"]["formula"], "clicks / impressions")

    def test_metrics_abstain_individually_for_zeros_missing_and_nonfinite(self):
        result = paid_ads_calculate_metrics({"spend": 0, "clicks": 0, "conversions": 0})
        self.assertEqual(result["status"], "needs_evidence")
        for metric in result["metrics"].values():
            self.assertIsNone(metric["value"])
            self.assertEqual(metric["status"], "needs_evidence")
        result = paid_ads_calculate_metrics({**METRICS, "revenue": float("inf")})
        self.assertIsNone(result["metrics"]["roas"]["value"])
        self.assertEqual(result["metrics"]["cpa"]["value"], "8.000000")
        json.dumps(result, allow_nan=False)

    def test_daily_and_total_pacing_without_silent_projection(self):
        result = paid_ads_budget_pacing({"rows": daily(25, 50), "daily_budget": 40,
                                        "total_budget": 120, "period_start": "2026-12-01",
                                        "period_end": "2026-12-03"})
        self.assertEqual(result["status"], "ok")
        self.assertIsNone(result["projection"])
        last = result["days"][-1]
        self.assertEqual((last["daily_remaining"], last["total_remaining"], last["cumulative_target"],
                          last["cumulative_pacing_ratio"]), ("-10", "45", "80.000000", "0.937500"))

    def test_total_pacing_explicit_projection(self):
        result = paid_ads_budget_pacing({"rows": daily(25, 50), "total_budget": 120,
                                        "period_start": "2026-12-01", "period_end": "2026-12-03",
                                        "projection": "observed_daily_average"})
        self.assertEqual(result["projection"], {"method": "observed_daily_average",
                                                "observed_days": 2, "period_days": 3,
                                                "projected_total_spend": "112.500000"})

    def test_pacing_abstains_without_budget_spend_or_complete_period_prefix(self):
        for args in ({"rows": daily(20)}, {"rows": daily(None), "daily_budget": 40},
                     {"rows": daily(20)[::-1], "total_budget": 120},
                     {"rows": daily(10, 20)[1:], "total_budget": 120,
                      "period_start": "2026-12-01", "period_end": "2026-12-03"},
                     {"rows": daily(10), "daily_budget": 0}):
            with self.subTest(args=args):
                self.assertEqual(paid_ads_budget_pacing(args)["status"], "needs_evidence")

    def test_draft_rejects_non_paused_missing_cap_and_unconfirmed_approval(self):
        for field, value, reason in (
            ("status", "active", "status:paused_required"),
            ("budget_cap", None, "budget_cap:positive_required"),
            ("budget_cap", 0, "budget_cap:positive_required"),
            ("human_approval", None, "human_approval:explicit_true_required"),
            ("human_approval", "true", "human_approval:explicit_true_required"),
        ):
            with self.subTest(field=field, value=value):
                draft = {key: item for key, item in DRAFT.items() if key != field or value is not None}
                if value is not None:
                    draft[field] = value
                result = paid_ads_validate_draft({"draft": draft})
                self.assertEqual(result["status"], "rejected")
                self.assertIn(reason, result["issues"])
                self.assertFalse(result["external_action_performed"])

    def test_paused_approved_draft_validates_without_mutation(self):
        draft = DRAFT.copy()
        result = paid_ads_validate_draft({"draft": draft})
        self.assertEqual(result["status"], "valid")
        self.assertEqual(result["required_draft_status"], "paused")
        self.assertFalse(result["external_action_performed"])
        self.assertEqual(draft, DRAFT)

    def test_anomaly_spike_drop_and_budget_breach(self):
        result = paid_ads_detect_spend_anomaly({"rows": daily(10, 10, 10, 20, 5), "daily_budget": 15})
        self.assertEqual(result["status"], "ok")
        first, _, _, spike, drop = result["days"]
        self.assertFalse(first["anomaly"])
        self.assertIsNone(first["median_ratio"])
        self.assertEqual(spike["reasons"], ["spend_spike", "daily_budget_breach"])
        self.assertEqual((spike["baseline_median"], spike["spend"], spike["daily_budget"],
                          spike["median_ratio"], spike["budget_ratio"]),
                         ("10", "20", "15", "2.000000", "1.333333"))
        self.assertEqual(drop["reasons"], ["spend_drop"])

    def test_anomaly_needs_evidence_for_insufficient_or_missing_series(self):
        for rows in (daily(1, 2, 3), daily(0, 0, 0, 2), daily(1, None, 3),
                     [daily(10)[0], daily(10, 20, 30)[2]]):
            with self.subTest(rows=rows):
                self.assertEqual(paid_ads_detect_spend_anomaly({"rows": rows})["status"],
                                 "needs_evidence")

    def test_all_tools_dispatch_and_stdio_in_pilot_read_only(self):
        examples = {
            "paid_ads_normalize": {"platform": "meta", "rows": [{
                "campaign_id": "c", "date": "2026-12-01", "currency": "IDR", **METRICS,
            }]},
            "paid_ads_calculate_metrics": METRICS,
            "paid_ads_budget_pacing": {"daily_budget": 15, "rows": daily(10, 20)},
            "paid_ads_validate_draft": {"draft": DRAFT},
            "paid_ads_detect_spend_anomaly": {"rows": daily(10, 10, 10, 20)},
        }
        with patch.dict(os.environ, {"RUSA_BI_PILOT_READ_ONLY": "1"}):
            dispatcher = build_dispatcher()
        catalog = {tool["name"]: tool for tool in
                   dispatcher.handle({"method": "tools/list"})["result"]["tools"]}
        self.assertEqual(len(catalog), 76)
        requests, expected = [], []
        for index, (name, arguments) in enumerate(examples.items(), 1):
            with self.subTest(tool=name):
                self.assertTrue(catalog[name]["annotations"]["readOnlyHint"])
                self.assertEqual(catalog[name]["outputSchema"]["type"], "object")
                request = {"jsonrpc": "2.0", "id": index, "method": "tools/call",
                           "params": {"name": name, "arguments": arguments}}
                result = dispatcher.handle(request)
                self.assertEqual(result, dispatcher.handle(request))
                self.assertFalse(result["result"]["isError"])
                self.assertIn(result["result"]["structuredContent"]["status"], {"ok", "valid"})
                requests.append(json.dumps(request))
                expected.append(result)
        root = Path(__file__).resolve().parents[1]
        process = subprocess.run(
            [sys.executable, "-m", "rusaai_bi_mcp"], cwd=root,
            env={**os.environ, "PYTHONPATH": str(root / "src"), "RUSA_BI_PILOT_READ_ONLY": "1"},
            input="\n".join(requests) + "\n", text=True, capture_output=True, check=True, timeout=10,
        )
        self.assertEqual([json.loads(line) for line in process.stdout.splitlines()], expected)
