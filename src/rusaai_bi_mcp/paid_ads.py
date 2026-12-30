"""Read-only analysis of paid-ad reports supplied by the caller."""

from decimal import Decimal, localcontext
from statistics import median

from .marketing_insights import (
    _day, _input_rows, _insight_value, _need, _number, _rounded, _rows, _text,
)

PLATFORM_ALIASES = {
    "meta": {"date_start": "date", "adset_id": "ad_set_id", "adset_name": "ad_set_name",
             "effective_status": "status", "purchase_value": "revenue", "account_currency": "currency"},
    "google": {"segments.date": "date", "campaign.id": "campaign_id", "campaign.name": "campaign_name",
               "ad_group.id": "ad_set_id", "ad_group.name": "ad_set_name",
               "ad_group_ad.ad.id": "ad_id", "ad_group_ad.ad.name": "ad_name",
               "ad_group_ad.status": "status", "metrics.impressions": "impressions",
               "metrics.clicks": "clicks", "metrics.cost_micros": "spend",
               "metrics.conversions": "conversions", "metrics.conversions_value": "revenue",
               "customer.currency_code": "currency"},
    "tiktok": {"stat_time_day": "date", "adgroup_id": "ad_set_id", "adgroup_name": "ad_set_name",
               "operation_status": "status", "cost": "spend", "conversion": "conversions",
               "purchase_value": "revenue"},
    "shopee": {"report_date": "date", "product_ad_id": "ad_id", "product_ad_name": "ad_name",
               "expense": "spend", "orders": "conversions", "gmv": "revenue"},
    "tokopedia": {"report_date": "date", "topads_campaign_id": "campaign_id",
                  "topads_campaign_name": "campaign_name", "product_ad_id": "ad_id",
                  "product_ad_name": "ad_name", "ad_cost": "spend",
                  "orders": "conversions", "sales_value": "revenue"},
    "linkedin": {"report_date": "date", "campaign_group_id": "campaign_id",
                 "campaign_group_name": "campaign_name", "linkedin_campaign_id": "ad_set_id",
                 "linkedin_campaign_name": "ad_set_name", "creative_id": "ad_id",
                 "creative_name": "ad_name", "costInLocalCurrency": "spend",
                 "externalWebsiteConversions": "conversions"},
    "x": {"report_date": "date", "line_item_id": "ad_set_id", "line_item_name": "ad_set_name",
          "promoted_tweet_id": "ad_id", "promoted_tweet_name": "ad_name", "billed_charge_local_micro": "spend"},
    "pinterest": {"report_date": "date", "ad_group_id": "ad_set_id", "ad_group_name": "ad_set_name",
                  "pin_promotion_id": "ad_id", "pin_promotion_name": "ad_name",
                  "spend_in_micro_dollar": "spend", "total_conversions": "conversions",
                  "conversion_value": "revenue"},
}
MICRO_FIELDS = {"metrics.cost_micros", "billed_charge_local_micro", "spend_in_micro_dollar"}
FIELDS = ("campaign_id", "campaign_name", "ad_set_id", "ad_set_name", "ad_id", "ad_name",
          "status", "date", "impressions", "clicks", "spend", "conversions", "revenue", "currency")
REQUIRED_FIELDS = {"campaign_id", "date", "impressions", "clicks", "spend", "currency"}
STATUSES = {"active": "active", "enabled": "active", "enable": "active", "paused": "paused",
            "pause": "paused", "disabled": "disabled", "disable": "disabled",
            "archived": "archived", "deleted": "deleted", "removed": "deleted"}
METRIC_FORMULAS = {
    "roas": "revenue / spend",
    "cpa": "spend / conversions",
    "cpc": "spend / clicks",
    "cpm": "1000 * spend / impressions",
    "ctr": "clicks / impressions",
}
ANOMALY_RULES = {"baseline_days": 7, "minimum_baseline_days": 3, "spike_ratio": "2",
                 "drop_ratio": "0.5", "budget_breach_ratio": "1 (strictly greater)"}


def _normalized_value(key, field, value):
    if field == "status":
        return STATUSES.get(value.strip().lower()) if isinstance(value, str) else None
    if field == "conversions":
        number = _number(value)
        return _text(number) if number is not None else None
    if key in MICRO_FIELDS:
        number = _number(value)
        return (_text(number / 1_000_000) if number is not None
                and number == number.to_integral_value() else None)
    return _insight_value(field, value)


def _normalize_row(platform, row):
    record = {"platform": platform, **dict.fromkeys(FIELDS)}
    missing, invalid, conflicts = [], [], []
    if not isinstance(row, dict):
        invalid.append("row")
        row = {}
    for field in FIELDS:
        keys = [field, *(key for key, target in PLATFORM_ALIASES[platform].items() if target == field)]
        supplied = [(key, row[key]) for key in keys if key in row and row[key] is not None
                    and not (isinstance(row[key], str) and not row[key].strip())]
        if not supplied:
            missing.append(field)
            continue
        values = [_normalized_value(key, field, value) for key, value in supplied]
        if None in values:
            invalid.append(field)
        elif any(value != values[0] for value in values):
            conflicts.append(field)
        else:
            record[field] = values[0]
    if (record["clicks"] is not None and record["impressions"] is not None
            and record["clicks"] > record["impressions"]):
        record["clicks"] = None
        conflicts.append("clicks_gt_impressions")
    return {**record, "status_evidence": "needs_evidence" if REQUIRED_FIELDS.intersection(missing)
            or invalid or conflicts else "ok", "missing": missing, "invalid": invalid,
            "conflicts": conflicts}


def paid_ads_normalize(args):
    platform = args.get("platform")
    if not isinstance(platform, str) or platform not in PLATFORM_ALIASES:
        return _need("platform (" + ", ".join(PLATFORM_ALIASES) + ")")
    rows = _input_rows(args)
    if rows is None:
        return _need("rows or csv (exactly one, 1..1000 valid rows)")
    result = [_normalize_row(platform, row) for row in rows]
    return {"status": "ok" if all(row["status_evidence"] == "ok" for row in result)
            else "needs_evidence", "rows": result}


def paid_ads_calculate_metrics(args):
    values = {field: _number(args.get(field))
              for field in ("spend", "revenue", "conversions", "impressions", "clicks")}
    for field in ("impressions", "clicks"):
        value = values[field]
        if value is not None and value != value.to_integral_value():
            values[field] = None
    inputs = {"roas": ("revenue", "spend", 1), "cpa": ("spend", "conversions", 1),
              "cpc": ("spend", "clicks", 1), "cpm": ("spend", "impressions", 1000),
              "ctr": ("clicks", "impressions", 1)}
    metrics = {}
    with localcontext(prec=50):
        for metric, (numerator, denominator, multiplier) in inputs.items():
            a, b = values[numerator], values[denominator]
            issues = [field for field in (numerator, denominator) if values[field] is None]
            if b == 0:
                issues.append(f"{denominator}:zero")
            if metric == "ctr" and a is not None and b is not None and a > b:
                issues.append("clicks_gt_impressions")
            metrics[metric] = {"formula": METRIC_FORMULAS[metric],
                               "status": "needs_evidence" if issues else "ok",
                               "value": None if issues else _rounded(a * multiplier / b),
                               "missing_or_invalid": issues}
    return {"status": "needs_evidence" if any(metric["value"] is None for metric in metrics.values())
            else "ok", "metrics": metrics}


def _daily_spend(args):
    rows = _rows(args)
    if rows is None:
        return None, ["rows (1..1000 daily observations)"]
    days, issues = {}, []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            issues.append(f"rows[{index}]")
            continue
        day, spend = _day(row.get("date")), _number(row.get("spend"))
        if day is None:
            issues.append(f"rows[{index}].date")
        elif day in days:
            issues.append(f"rows[{index}].date:duplicate")
        else:
            days[day] = spend
        if spend is None:
            issues.append(f"rows[{index}].spend")
    ordered = sorted(days.items())
    if any((right[0] - left[0]).days != 1 for left, right in zip(ordered, ordered[1:])):
        issues.append("rows:missing_daily_observation")
    return ordered, issues


def paid_ads_budget_pacing(args):
    days, issues = _daily_spend(args)
    daily, total = _number(args.get("daily_budget")), _number(args.get("total_budget"))
    if "daily_budget" in args and not daily:
        issues.append("daily_budget:positive_required")
    if "total_budget" in args and not total:
        issues.append("total_budget:positive_required")
    if daily is None and total is None:
        issues.append("daily_budget or total_budget")
    start, end = _day(args.get("period_start")), _day(args.get("period_end"))
    projection = args.get("projection")
    if projection is not None and projection != "observed_daily_average":
        issues.append("projection:observed_daily_average_required")
    if total is not None or projection is not None or "period_start" in args or "period_end" in args:
        if start is None or end is None or start > end:
            issues.append("period_start and period_end (ordered dates)")
        elif days and (days[0][0] != start or days[-1][0] > end):
            issues.append("rows:complete_prefix_of_period_required")
    if issues:
        return _need(*issues)

    cumulative = Decimal(0)
    result = []
    with localcontext(prec=50):
        for day, spend in days:
            cumulative += spend
            record = {"date": day.isoformat(), "spend": _text(spend),
                      "cumulative_spend": _text(cumulative)}
            if daily is not None:
                record.update(daily_budget=_text(daily), daily_remaining=_text(daily - spend),
                              daily_utilization=_rounded(spend / daily))
            if total is not None:
                elapsed = (day - start).days + 1
                duration = (end - start).days + 1
                target = total * elapsed / duration
                record.update(total_budget=_text(total), total_remaining=_text(total - cumulative),
                              cumulative_target=_rounded(target),
                              cumulative_pacing_ratio=_rounded(cumulative / target))
            result.append(record)
        forecast = None
        if projection == "observed_daily_average":
            duration = (end - start).days + 1
            forecast = {"method": projection, "observed_days": len(days), "period_days": duration,
                        "projected_total_spend": _rounded(cumulative * duration / len(days))}
    return {"status": "ok", "days": result, "projection": forecast}


def paid_ads_validate_draft(args):
    draft = args.get("draft")
    draft = draft if isinstance(draft, dict) else {}
    cap = _number(draft.get("budget_cap"))
    issues = []
    if draft.get("status") != "paused":
        issues.append("status:paused_required")
    if cap is None or cap <= 0:
        issues.append("budget_cap:positive_required")
    approved = draft.get("human_approval") is True
    if not approved:
        issues.append("human_approval:explicit_true_required")
    return {"status": "valid" if not issues else "rejected", "issues": issues,
            "human_approval_declared": approved, "required_draft_status": "paused",
            "external_action_performed": False,
            "notice": "Draf harus tetap paused. Validator tidak melakukan perubahan. "
                      "Persetujuan manusia wajib diverifikasi sebelum tindakan eksternal."}


def paid_ads_detect_spend_anomaly(args):
    days, issues = _daily_spend(args)
    budget = _number(args.get("daily_budget"))
    if "daily_budget" in args and not budget:
        issues.append("daily_budget:positive_required")
    if issues:
        return _need(*issues)

    result = []
    with localcontext(prec=50):
        for index, (day, spend) in enumerate(days):
            history = [amount for _, amount in days[max(0, index - ANOMALY_RULES["baseline_days"]):index]]
            baseline = median(history) if len(history) >= ANOMALY_RULES["minimum_baseline_days"] else None
            relative = spend / baseline if baseline else None
            budget_ratio = spend / budget if budget is not None else None
            reasons = []
            if baseline and spend >= baseline * Decimal(ANOMALY_RULES["spike_ratio"]):
                reasons.append("spend_spike")
            if baseline and spend <= baseline * Decimal(ANOMALY_RULES["drop_ratio"]):
                reasons.append("spend_drop")
            if budget is not None and spend > budget:
                reasons.append("daily_budget_breach")
            evaluable = relative is not None or budget_ratio is not None
            result.append({"date": day.isoformat(), "status": "ok" if evaluable else "needs_evidence",
                           "spend": _text(spend), "daily_budget": _text(budget) if budget else None,
                           "baseline_days": len(history), "baseline_median": _text(baseline) if baseline is not None else None,
                           "median_ratio": _rounded(relative) if relative is not None else None,
                           "budget_ratio": _rounded(budget_ratio) if budget_ratio is not None else None,
                           "anomaly": bool(reasons) if evaluable else None, "reasons": reasons,
                           "unavailable": (["positive median from at least three prior days required"]
                                           if relative is None else [])})
    return {"status": "ok" if any(day["status"] == "ok" for day in result) else "needs_evidence",
            "thresholds": ANOMALY_RULES.copy(), "days": result}
