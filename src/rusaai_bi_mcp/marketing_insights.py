"""Deterministic marketing analysis of caller-supplied data."""

import csv
import io
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from fractions import Fraction

MAX_ROWS = 1000
UTM_FIELDS = ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content")
REQUIRED_UTM = UTM_FIELDS[:3]
FIELDS = ("account_id", "campaign_id", "ad_id", "date", "impressions", "clicks",
          "spend", "conversions", "revenue", "currency", "frequency", *UTM_FIELDS)
COUNTS = {"impressions", "clicks", "conversions"}
NUMERIC = COUNTS | {"spend", "revenue", "frequency"}
REQUIRED_INSIGHT = {"date", "impressions", "clicks"}
PLATFORM_FIELDS = {
    "meta": {"date_start": "date", "account_currency": "currency", "purchase_value": "revenue"},
    "youtube": {"day": "date", "channel_id": "account_id", "video_id": "ad_id",
                "thumbnail_impressions": "impressions", "thumbnail_clicks": "clicks",
                "ad_cost": "spend", "estimated_revenue": "revenue"},
    "tiktok": {"stat_time_day": "date", "advertiser_id": "account_id",
               "cost": "spend", "conversion": "conversions", "purchase_value": "revenue"},
    "shopee": {"report_date": "date", "shop_id": "account_id", "product_ad_id": "ad_id",
               "expense": "spend", "orders": "conversions", "gmv": "revenue"},
}
SLUG = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
CURRENCY = re.compile(r"[A-Z]{3}")
NUMBER = re.compile(r"[0-9]{1,13}(?:\.[0-9]{1,6})?")
FATIGUE_THRESHOLDS = {"ctr": Decimal("-0.20"), "frequency": Decimal("0.20"),
                      "cpm": Decimal("0.20"), "cpc": Decimal("0.20")}
MIN_IMPRESSIONS = 1000


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        return None
    try:
        text = str(value).strip()
        number = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    if not number.is_finite() or not 0 <= number <= 10**12:
        return None
    if not NUMBER.fullmatch(format(number, "f") if isinstance(value, float) else text):
        return None
    return number


def _text(number):
    return format(number.normalize(), "f")


def _rounded(number):
    if isinstance(number, Fraction):
        number = Decimal(number.numerator) / Decimal(number.denominator)
    return format(number.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP), "f")


def _day(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def _need(*fields):
    return {"status": "needs_evidence", "missing_or_invalid": list(fields)}


def _rows(args, field="rows"):
    rows = args.get(field)
    return rows if isinstance(rows, list) and 1 <= len(rows) <= MAX_ROWS else None


def _input_rows(args):
    if ("rows" in args) == ("csv" in args):
        return None
    if "rows" in args:
        return _rows(args)
    text = args["csv"]
    if not isinstance(text, str) or len(text) > 500_000:
        return None
    try:
        reader = csv.DictReader(io.StringIO(text.removeprefix("\ufeff")), strict=True)
        if not reader.fieldnames or any(not field for field in reader.fieldnames):
            return None
        if len(set(reader.fieldnames)) != len(reader.fieldnames):
            return None
        # Bound materialization even if a tiny CSV row is repeated many times.
        rows = []
        for row in reader:
            if None in row or len(rows) >= MAX_ROWS:
                return None
            rows.append(row)
        return rows or None
    except csv.Error:
        return None


def _insight_value(field, value):
    if field in NUMERIC:
        number = _number(value)
        if number is None:
            return None
        if field in COUNTS:
            return int(number) if number == number.to_integral_value() else None
        return _text(number)
    if not isinstance(value, str) or not value.strip():
        return None
    trimmed = value.strip()
    if field == "date":
        return trimmed if _day(trimmed) else None
    if field == "currency":
        code = trimmed.upper()
        return code if CURRENCY.fullmatch(code) else None
    return trimmed


def _normalize_row(platform, row):
    normalized = dict.fromkeys(FIELDS)
    if not isinstance(row, dict):
        return {**normalized, "platform": platform, "status": "needs_evidence",
                "missing": list(FIELDS), "invalid": ["row"], "conflicts": []}
    aliases = PLATFORM_FIELDS[platform]
    missing, invalid, conflicts = [], [], []
    for field in FIELDS:
        keys = [field, *(key for key, target in aliases.items() if target == field)]
        supplied = [row[key] for key in keys if key in row and row[key] not in (None, "")]
        if not supplied or all(isinstance(value, str) and not value.strip() for value in supplied):
            missing.append(field)
            continue
        converted = [_insight_value(field, value) for value in supplied]
        if None in converted:
            invalid.append(field)
        elif any(value != converted[0] for value in converted):
            conflicts.append(field)
        else:
            normalized[field] = converted[0]
    if (normalized["clicks"] is not None and normalized["impressions"] is not None
            and normalized["clicks"] > normalized["impressions"]):
        normalized["clicks"] = None
        conflicts.append("clicks_gt_impressions")
    needs = REQUIRED_INSIGHT.intersection(missing) or invalid or conflicts
    if (normalized["spend"] is not None or normalized["revenue"] is not None) and not normalized["currency"]:
        needs = True
    return {**normalized, "platform": platform, "status": "needs_evidence" if needs else "ok",
            "missing": missing, "invalid": invalid, "conflicts": conflicts}


def marketing_normalize_insights(args):
    platform = args.get("platform")
    if not isinstance(platform, str) or platform not in PLATFORM_FIELDS:
        return _need("platform (meta, youtube, tiktok, shopee, meta_ads, google_ads, ga4, search_console, tiktok_ads, tiktok_organic, shopee_ads, shopee_affiliate, tokopedia, linkedin, x, pinterest, whatsapp_business, email)")
    rows = _input_rows(args)
    if rows is None:
        return _need("rows or csv (exactly one, 1..1000 valid rows)")
    normalized = [_normalize_row(platform, row) for row in rows]
    return {"status": "ok" if all(row["status"] == "ok" for row in normalized)
            else "needs_evidence", "rows": normalized}


def _utm_row(row):
    if not isinstance(row, dict):
        row = {}
    values = dict.fromkeys(UTM_FIELDS)
    missing, issues = [], []
    for field in UTM_FIELDS:
        value = row.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            if field in REQUIRED_UTM or field in row:
                missing.append(field)
            continue
        if not isinstance(value, str):
            issues.append(f"{field}:not_string")
            continue
        normalized = re.sub(r"\s+", "-", value.strip().lower())
        values[field] = normalized
        if value != normalized:
            issues.append(f"{field}:casing_or_whitespace")
        if len(normalized) > 80 or not SLUG.fullmatch(normalized):
            issues.append(f"{field}:invalid_slug")
    source, medium, campaign = (values[field] for field in REQUIRED_UTM)
    if medium is not None and medium not in {"paid-social", "organic-social", "marketplace", "email", "cpc"}:
        issues.append("utm_medium:unsupported")
    if source in {"meta", "youtube", "tiktok", "shopee"} and medium is not None:
        allowed = {"marketplace", "cpc"} if source == "shopee" else {"paid-social", "organic-social", "cpc"}
        if medium not in allowed:
            issues.append("source_medium_mismatch")
    if campaign and medium and not campaign.startswith(medium + "-"):
        issues.append("campaign_medium_prefix_mismatch")
    return {"utm": values, "missing": missing, "issues": issues}


def marketing_audit_utm(args):
    rows = _rows(args)
    if rows is None:
        return _need("rows (1..1000)")
    results = [_utm_row(row) for row in rows]
    links = defaultdict(list)
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or "link_id" not in row:
            continue
        key = row["link_id"]
        if not isinstance(key, str) or not key.strip():
            results[index]["issues"].append("link_id:invalid")
        else:
            links[key.strip()].append(index)
    for indices in links.values():
        signatures = {tuple(results[index]["utm"].values()) for index in indices}
        if len(signatures) > 1:
            for index in indices:
                results[index]["issues"].append("duplicate_link_conflict")
    status = "needs_evidence" if any(row["missing"] for row in results) else (
        "invalid" if any(row["issues"] for row in results) else "ok"
    )
    return {"status": status, "rows": results}


def _daily_metrics(row, impressions):
    clicks = _number(row.get("clicks"))
    if clicks is not None and (clicks > impressions or clicks != clicks.to_integral_value()):
        clicks = None
    spend = _number(row.get("spend"))
    frequency = _number(row.get("frequency"))
    return {
        "ctr": Fraction(clicks) / Fraction(impressions) if clicks is not None else None,
        "frequency": Fraction(frequency) if frequency and frequency >= 1 else None,
        "cpm": Fraction(spend) * 1000 / Fraction(impressions) if spend is not None else None,
        "cpc": Fraction(spend) / Fraction(clicks) if spend is not None and clicks else None,
    }


def _compare_creative(rows):
    for field in ("platform", "account_id", "campaign_id"):
        first = rows[0].get(field)
        if any(row.get(field) != first for row in rows):
            return _need(f"consistent {field} for each creative")
    days = [_day(row.get("date")) for row in rows]
    if any(day is None for day in days):
        return _need("date (YYYY-MM-DD)")
    if len(set(days)) != len(days):
        return _need("one row per creative and date")
    if len(days) < 2:
        return _need("two consecutive daily observations")
    earlier, later = sorted(zip(days, rows), key=lambda pair: pair[0])[-2:]
    if (later[0] - earlier[0]).days != 1:
        return _need("two consecutive daily observations")
    impressions = [_number(pair[1].get("impressions")) for pair in (earlier, later)]
    if any(value is None or value < MIN_IMPRESSIONS or value != value.to_integral_value()
           for value in impressions):
        return _need("impressions (integer >= 1000 per day)")
    before, after = [_daily_metrics(pair[1], count)
                     for pair, count in zip((earlier, later), impressions)]
    currency = earlier[1].get("currency")
    same_currency = (isinstance(currency, str) and CURRENCY.fullmatch(currency)
                     and currency == later[1].get("currency"))
    evidence, unavailable = {}, {}
    for metric, threshold in FATIGUE_THRESHOLDS.items():
        left, right = before[metric], after[metric]
        if metric in {"cpm", "cpc"} and not same_currency:
            unavailable[metric] = "matching currency required"
        elif left is None or right is None or left == 0:
            unavailable[metric] = {
                "ctr": "valid clicks and positive baseline CTR required",
                "frequency": "frequency >= 1 on both days required",
                "cpm": "valid spend and positive baseline CPM required",
                "cpc": "valid spend, positive clicks and positive baseline CPC required",
            }[metric]
        else:
            delta = (right - left) / left
            triggered = delta <= threshold if threshold < 0 else delta >= threshold
            evidence[metric] = {"before": _rounded(left), "after": _rounded(right),
                                "relative_change": _rounded(delta),
                                "threshold": _text(threshold), "triggered": triggered}
    return {"status": "ok" if evidence else "needs_evidence",
            "dates": [earlier[0].isoformat(), later[0].isoformat()],
            "impressions": [int(value) for value in impressions],
            "fatigue_signal": any(item["triggered"] for item in evidence.values()) if evidence else None,
            "evidence": evidence, "unavailable": unavailable}


def marketing_detect_creative_fatigue(args):
    rows = _rows(args)
    if rows is None:
        return _need("rows (1..1000)")
    creatives = defaultdict(list)
    for row in rows:
        key = row.get("creative_id", row.get("ad_id")) if isinstance(row, dict) else None
        if not isinstance(key, str) or not key.strip():
            return _need("creative_id or ad_id on each row")
        if "creative_id" in row and "ad_id" in row and row["creative_id"] != row["ad_id"]:
            return _need("matching creative_id and ad_id when both supplied")
        creatives[key.strip()].append(row)
    with localcontext(prec=40):
        results = [{"creative_id": key, **_compare_creative(group)}
                   for key, group in sorted(creatives.items())]
    return {"status": "ok" if all(item["status"] == "ok" for item in results)
            else "needs_evidence", "creatives": results}


def marketing_calculate_cac_ltv_payback(args):
    spend = _number(args.get("spend"))
    customers = args.get("new_customers")
    currency = args.get("currency")
    horizon = args.get("horizon_months")
    months = args.get("months")
    missing = []
    if spend is None:
        missing.append("spend")
    if type(customers) is not int or not 1 <= customers <= 10**12:
        missing.append("new_customers (positive integer)")
    if not isinstance(currency, str) or not CURRENCY.fullmatch(currency):
        missing.append("currency (three uppercase letters)")
    if type(horizon) is not int or not 1 <= horizon <= 120:
        missing.append("horizon_months (integer 1..120)")
    if not isinstance(months, list) or not months or len(months) != horizon:
        missing.append("months (one observed entry per horizon month)")
    if missing:
        return _need(*missing)
    observed = {}
    for index, row in enumerate(months):
        if not isinstance(row, dict):
            missing.append(f"months[{index}]")
            continue
        month = row.get("month")
        revenue = _number(row.get("revenue"))
        margin = _number(row.get("contribution_margin_rate"))
        if type(month) is not int or not 1 <= month <= horizon or month in observed:
            missing.append(f"months[{index}].month (unique, within horizon)")
        elif revenue is None:
            missing.append(f"months[{index}].revenue")
        elif margin is None or margin > 1:
            missing.append(f"months[{index}].contribution_margin_rate (0..1)")
        else:
            observed[month] = (revenue, margin)
    if missing:
        return _need(*missing)
    cumulative = Decimal(0)
    payback = 0 if spend == 0 else None
    evidence = []
    with localcontext(prec=40):
        for month, (revenue, margin) in sorted(observed.items()):
            cumulative += revenue * margin
            evidence.append({"month": month, "cumulative_contribution": _text(cumulative)})
            if payback is None and cumulative >= spend:
                payback = month
        return {"status": "ok", "currency": currency, "horizon_months": horizon,
                "cac": _rounded(spend / customers), "observed_contribution_ltv": _rounded(cumulative / customers),
                "payback_month": payback, "payback_reached": payback is not None,
                "evidence": evidence}


# Lapisan konektor marketing (marketing_connectors): alias nama platform
# registry dan pemetaan field platform baru ke skema kanonis FIELDS.
PLATFORM_FIELDS.update({
    "meta_ads": PLATFORM_FIELDS["meta"],
    "tiktok_ads": PLATFORM_FIELDS["tiktok"],
    "shopee_ads": PLATFORM_FIELDS["shopee"],
    "google_ads": {"date": "date", "customer_id": "account_id", "campaign_id": "campaign_id", "ad_group_id": "ad_id", "impressions": "impressions", "clicks": "clicks", "cost_micros": "spend", "conversions": "conversions", "conversions_value": "revenue", "currency": "currency"},
    "ga4": {"date": "date", "screenPageViews": "impressions", "engagementEvents": "clicks", "conversions": "conversions", "totalRevenue": "revenue", "currency": "currency"},
    "search_console": {"date": "date", "page": "campaign_id", "query": "ad_id"},
    "tiktok_organic": {"date": "date", "open_id": "account_id", "video_id": "ad_id", "video_views": "impressions", "likes": "clicks"},
    "shopee_affiliate": {"date": "date", "affiliate_id": "account_id", "clicks": "clicks", "orders": "conversions", "commission": "revenue", "currency": "currency"},
    "tokopedia": {"date": "date", "shop_id": "account_id", "product_id": "ad_id", "product_views": "impressions", "clicks": "clicks", "orders": "conversions", "revenue": "revenue", "currency": "currency"},
    "linkedin": {"date": "date", "account_id": "account_id", "campaign_id": "campaign_id", "impressions": "impressions", "clicks": "clicks", "costInUsd": "spend", "currency": "currency"},
    "x": {"date": "date", "impression_count": "impressions", "engagement": "clicks"},
    "pinterest": {"date": "date", "ad_account_id": "account_id", "campaign_id": "campaign_id", "impressions": "impressions", "clicks": "clicks", "spend": "spend", "conversions": "conversions", "currency": "currency"},
    "whatsapp_business": {"date": "date", "phone_number_id": "account_id", "messages_sent": "impressions", "messages_read": "clicks", "messages_delivered": "conversions"},
    "email": {"date": "date", "provider": "account_id", "campaign_id": "campaign_id", "delivered": "impressions", "clicks": "clicks", "conversions": "conversions", "currency": "currency"},
})
