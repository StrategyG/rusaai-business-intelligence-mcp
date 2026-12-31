"""Local, deterministic subsets of the S01–S16 design."""

import re
from collections import Counter
from datetime import datetime
from decimal import Decimal, localcontext

from .marketing_insights import _day, _need, _rounded, _rows

MAX_AMOUNT = 10**12
MONTH = re.compile(r"[0-9]{4}-(?:0[1-9]|1[0-2])")
UTC_MINUTE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}Z")
ORDER_STATES = {"pending", "completed", "cancelled", "returned", "approved", "settled"}
PROFIT_FIELDS = ("revenue_idr", "refunds_idr", "cogs_idr", "fees_idr", "ads_idr", "fixed_costs_idr")


def _label(value):
    return isinstance(value, str) and 0 < len(value) <= 128 and value == value.strip()


def _integer(value, *, minimum=0):
    return type(value) is int and minimum <= value <= MAX_AMOUNT


def market_trends(args):
    """Compare adjacent monthly observations of one named metric."""
    rows = _rows(args)
    if not _label(args.get("metric")) or not _label(args.get("unit")):
        return _need("metric", "unit")
    if not rows or len(rows) < 2:
        return _need("at least two monthly rows")
    observations = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            return _need(f"rows[{index}]")
        period, value = row.get("period"), row.get("value")
        if not isinstance(period, str) or not MONTH.fullmatch(period) or not _day(period + "-01"):
            return _need(f"rows[{index}].period (YYYY-MM)")
        if period in observations:
            return _need(f"rows[{index}].period (duplicate)")
        if not _integer(value):
            return _need(f"rows[{index}].value (nonnegative integer)")
        observations[period] = value
    ordered = sorted(observations.items())

    def month_index(period):
        return int(period[:4]) * 12 + int(period[5:])

    if any(month_index(right[0]) - month_index(left[0]) != 1
           for left, right in zip(ordered, ordered[1:])):
        return _need("monthly series must be consecutive")
    comparisons = []
    with localcontext(prec=40):
        for (previous, before), (current, after) in zip(ordered, ordered[1:]):
            delta = after - before
            comparisons.append({
                "from_period": previous, "to_period": current, "before": before,
                "after": after, "absolute_change": delta,
                "relative_change": _rounded(Decimal(delta) / before) if before else None,
                "relative_change_status": "ok" if before else "needs_evidence",
                "missing_or_invalid": [] if before else ["positive baseline value"],
            })
    return {"status": "ok", "metric": args["metric"], "unit": args["unit"],
            "comparisons": comparisons}


def product_rank(args):
    """Rank comparable SKUs on a single explicitly supplied metric."""
    rows = _rows(args)
    direction = args.get("direction")
    if not _label(args.get("metric")) or not _label(args.get("unit")):
        return _need("metric", "unit")
    if direction not in ("ascending", "descending"):
        return _need("direction (ascending or descending)")
    if not rows or len(rows) < 2:
        return _need("at least two comparable products")
    products = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not _label(row.get("product_id")):
            return _need(f"rows[{index}].product_id")
        product, value = row["product_id"], row.get("value")
        if product in products:
            return _need(f"rows[{index}].product_id (duplicate)")
        if not _integer(value, minimum=-MAX_AMOUNT):
            return _need(f"rows[{index}].value (integer)")
        products[product] = value
    order = sorted(products.items(), key=lambda item: (
        item[1] if direction == "ascending" else -item[1], item[0]
    ))
    ranks = {value: index for index, value in enumerate(dict.fromkeys(
        value for _, value in order
    ), 1)}
    return {"status": "ok", "metric": args["metric"], "unit": args["unit"],
            "direction": direction, "ranking": [
                {"product_id": product, "value": value, "rank": ranks[value]}
                for product, value in order
            ]}


def distribution_validate(args):
    """Check an in-memory manual distribution schedule for collisions."""
    rows = _rows(args)
    if rows is None:
        return _need("rows (1..1000 planned slots)")
    ids, slots = Counter(), Counter()
    validated = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            return _need(f"rows[{index}]")
        item, channel, slot = (row.get(field) for field in ("item_id", "channel", "send_at"))
        if not _label(item) or not _label(channel):
            return _need(f"rows[{index}].item_id or channel")
        if not isinstance(slot, str) or not UTC_MINUTE.fullmatch(slot):
            return _need(f"rows[{index}].send_at (YYYY-MM-DDTHH:MMZ)")
        try:
            datetime.strptime(slot, "%Y-%m-%dT%H:%MZ")
        except ValueError:
            return _need(f"rows[{index}].send_at (valid UTC minute)")
        channel = channel.casefold()
        ids[item] += 1
        slots[(channel, slot)] += 1
        validated.append((item, channel, slot))
    issues = []
    for index, (item, channel, slot) in enumerate(validated):
        if ids[item] > 1:
            issues.append({"row": index, "code": "duplicate_item_id", "item_id": item})
        if slots[(channel, slot)] > 1:
            issues.append({"row": index, "code": "channel_slot_collision",
                           "channel": channel, "send_at": slot})
    return {"status": "invalid" if issues else "ok", "checked": len(validated),
            "issues": issues, "external_action_performed": False}


def conversion_compare(args):
    """Compare two observed conversion rates without an experiment inference."""
    periods = []
    for field in ("baseline", "comparison"):
        row = args.get(field)
        if not isinstance(row, dict):
            return _need(field)
        label, visits, conversions = (row.get(key) for key in ("label", "visits", "conversions"))
        if not _label(label):
            return _need(f"{field}.label")
        if not _integer(visits, minimum=1):
            return _need(f"{field}.visits (positive integer)")
        if not _integer(conversions) or conversions > visits:
            return _need(f"{field}.conversions (integer 0..visits)")
        periods.append((label, visits, conversions))
    if periods[0][0] == periods[1][0]:
        return _need("distinct baseline and comparison labels")
    with localcontext(prec=40):
        rates = [Decimal(conversions) / visits for _, visits, conversions in periods]
        return {"status": "ok", "observations": [
            {"label": label, "visits": visits, "conversions": conversions, "rate": _rounded(rate)}
            for (label, visits, conversions), rate in zip(periods, rates)
        ], "change_percentage_points": _rounded(100 * (rates[1] - rates[0])),
                "inference": "descriptive_only"}


def reconcile_orders(args):
    """Reconcile two caller-supplied sets by exact ID, status and IDR amount."""
    reports = {}
    for field in ("reported", "ledger"):
        rows = _rows(args, field)
        if rows is None:
            return _need(f"{field} (1..1000 orders)")
        orders = {}
        for index, row in enumerate(rows):
            prefix = f"{field}[{index}]"
            if not isinstance(row, dict) or not _label(row.get("order_id")):
                return _need(f"{prefix}.order_id")
            order, amount, state = (row.get(key) for key in ("order_id", "amount_idr", "status"))
            if order in orders:
                return _need(f"{prefix}.order_id (duplicate)")
            if not _integer(amount):
                return _need(f"{prefix}.amount_idr")
            if not isinstance(state, str) or state not in ORDER_STATES:
                return _need(f"{prefix}.status")
            orders[order] = {"amount_idr": amount, "status": state}
        reports[field] = orders
    reported, ledger = (reports[field] for field in ("reported", "ledger"))
    items = []
    for order in sorted(reported.keys() | ledger.keys()):
        left, right = reported.get(order), ledger.get(order)
        if left is None or right is None:
            differences = ["missing_reported" if left is None else "missing_ledger"]
        else:
            differences = [field for field in ("amount_idr", "status") if left[field] != right[field]]
        items.append({"order_id": order, "reported": left, "ledger": right, "differences": differences})
    return {"status": "ok", "matched": sum(not item["differences"] for item in items), "orders": items}


def calculate_profit(args):
    """Compute observed contribution and operating profit in whole rupiah."""
    missing = [field for field in PROFIT_FIELDS if not _integer(args.get(field))]
    if missing:
        return _need(*missing)
    values = {field: args[field] for field in PROFIT_FIELDS}
    net_revenue = values["revenue_idr"] - values["refunds_idr"]
    contribution = net_revenue - sum(values[field] for field in ("cogs_idr", "fees_idr", "ads_idr"))
    return {"status": "ok", "inputs": values, "net_revenue_idr": net_revenue,
            "contribution_idr": contribution, "operating_profit_idr": contribution - values["fixed_costs_idr"]}


def evidence_graph(args):
    """Summarize supplied claim/evidence references without assessing truth."""
    ids = {}
    for field in ("claim_ids", "evidence_ids"):
        values = _rows(args, field)
        if not values or any(not _label(value) for value in values):
            return _need(f"{field} (1..1000 nonblank IDs)")
        if len(set(values)) != len(values):
            return _need(f"{field} (duplicate ID)")
        ids[field] = set(values)
    links = _rows(args, "links")
    if not links:
        return _need("links (at least one claim/evidence reference)")
    indexed = {claim: set() for claim in ids["claim_ids"]}
    for index, link in enumerate(links):
        if not isinstance(link, dict):
            return _need(f"links[{index}]")
        claim, evidence = link.get("claim_id"), link.get("evidence_id")
        if not _label(claim) or claim not in indexed:
            return _need(f"links[{index}].claim_id (unknown or invalid)")
        if not _label(evidence) or evidence not in ids["evidence_ids"]:
            return _need(f"links[{index}].evidence_id (unknown or invalid)")
        indexed[claim].add(evidence)
    unlinked = sorted(claim for claim, evidence in indexed.items() if not evidence)
    return {"status": "needs_evidence" if unlinked else "ok", "claims": [
        {"claim_id": claim, "evidence_ids": sorted(indexed[claim])} for claim in sorted(indexed)
    ], "claims_without_links": unlinked, "verification": "references_only"}
