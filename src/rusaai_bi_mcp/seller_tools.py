"""Pure seller calculations. Counts and money use whole units."""

from fractions import Fraction
from math import ceil, log
from random import Random
from statistics import median, linear_regression, correlation

SELLER_SCHEMAS = {}
SELLER_HANDLERS = {}


def integer(minimum=0, maximum=10**12):
    return dict(type="integer", minimum=minimum, maximum=maximum)


def series(items):
    return dict(type="array", items=items, maxItems=1000)


def record(**fields):
    return dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )


COUNT = integer()
POS = integer(1)


def contribution_margin(price, unit_cost):
    return price - unit_cost


def validate(value, schema, path="arguments"):
    """Validate supplied fields even when other required evidence is absent."""
    missing = []
    kind = schema["type"]
    if kind == "object":
        fields = schema["properties"]
        if type(value) != dict or value.keys() - fields.keys():
            raise ValueError(f"{path}: unexpected field or invalid object")
        for key, child in fields.items():
            if key not in value:
                missing.append(f"{path}.{key}")
            else:
                missing.extend(validate(value[key], child, f"{path}.{key}"))
    elif kind == "string":
        import re
        if (type(value) != str or ("enum" in schema and value not in schema["enum"])
                or ("pattern" in schema and not re.fullmatch(schema["pattern"], value))):
            raise ValueError(f"{path}: invalid string")
    elif kind == "array":
        if type(value) != list or len(value) > schema["maxItems"]:
            raise ValueError(f"{path}: expected bounded array")
        for i, item in enumerate(value):
            missing.extend(validate(item, schema["items"], f"{path}[{i}]"))
    elif type(value) != int or not schema["minimum"] <= value <= schema["maximum"]:
        raise ValueError(f"{path}: integer outside contract")
    return missing


def need(reason):
    return dict(status="needs_evidence", reason=reason)


def seller(**fields):
    schema = record(**fields)

    def register(fn):
        def handler(args):
            missing = validate(args, schema)
            if missing:
                return need("missing " + missing[0])
            return {"status": "ok", **fn(**args)}

        SELLER_SCHEMAS[fn.__name__] = (fn.__doc__, schema)
        SELLER_HANDLERS[fn.__name__] = handler
        return fn

    return register


@seller(cohorts=series(record(size=POS, returning=series(COUNT))))
def cohort_retention_analyze(cohorts):
    """Distinct returning buyers per cohort from month 1. Omit unobserved tails."""
    for row in cohorts:
        if any(n > row["size"] for n in row["returning"]):
            raise ValueError("returning exceeds cohort")
    months = []
    for i in range(max((len(r["returning"]) for r in cohorts), default=0)):
        eligible = [r for r in cohorts if len(r["returning"]) > i]
        base = sum(r["size"] for r in eligible)
        buyers = sum(r["returning"][i] for r in eligible)
        months.append(
            dict(month=i + 1, eligible=base, returning=buyers, retention=buyers / base)
        )
    return dict(months=months) if months else need("observed repeat month")


@seller(
    customers=POS,
    revenue=COUNT,
    variable_cost=COUNT,
    observed_months=POS,
    lifetime_months=POS,
    cac=COUNT,
)
def customer_lifetime_value_estimate(
    customers, revenue, variable_cost, observed_months, lifetime_months, cac
):
    """Project contribution per buyer from complete active customer-month exposure and assumed lifetime. CAC per buyer."""
    if customers < 2:
        return need("at least two fully observed customers")
    monthly = (revenue - variable_cost) / (customers * observed_months)
    return dict(monthly_contribution=monthly, net_clv=monthly * lifetime_months - cac)


@seller(observations=series(record(price=POS, units=POS)))
def price_elasticity_estimate(observations):
    """Log-log OLS for equal exposure windows without stockouts. Association only."""
    x = [log(r["price"]) for r in observations]
    y = [log(r["units"]) for r in observations]
    if len(x) < 4 or len(set(x)) < 3:
        return need("four windows and three prices")
    if len(set(y)) == 1:
        return dict(elasticity=0, r_squared=None)
    return dict(
        elasticity=linear_regression(x, y).slope, r_squared=correlation(x, y) ** 2
    )


@seller(gaps_days=series(POS), days_since_order=COUNT)
def churn_risk_score(gaps_days, days_since_order):
    """Percent of prior inter-order gaps strictly shorter than current inactivity. Not a probability."""
    if len(gaps_days) < 5:
        return need("five completed order gaps")
    return dict(
        score=100 * sum(g < days_since_order for g in gaps_days) / len(gaps_days),
        median_gap=median(gaps_days),
    )


@seller(
    daily_units=series(COUNT),
    lead_days=integer(1, 365),
    on_hand=COUNT,
    in_transit=COUNT,
)
def inventory_demand_forecast(daily_units, lead_days, on_hand, in_transit):
    """Consecutive days through yesterday. Weekday means and lead-time shortfall including inbound due."""
    if len(daily_units) < 14:
        return need("two complete weeks")
    recent = daily_units[::-1]
    samples = [recent[offset::7] for offset in range(6, -1, -1)]
    weekdays = [Fraction(sum(s), len(s)) for s in samples]
    demand = sum(weekdays[i % 7] for i in range(lead_days))
    return dict(
        next_week=list(map(float, weekdays)),
        lead_demand=float(demand),
        order_units=max(0, ceil(demand) - on_hand - in_transit),
    )


@seller(
    budget=POS,
    channels=series(record(spend=POS, contribution_before_ads=COUNT, cap=COUNT)),
)
def ad_budget_allocate(budget, channels):
    """Maximize projected net contribution under caps assuming constant returns. Output in input order."""
    if len(channels) < 2:
        return need("two measured channels")
    returns = [Fraction(c["contribution_before_ads"], c["spend"]) for c in channels]
    allocations = [0] * len(channels)
    for i in sorted(range(len(channels)), key=returns.__getitem__, reverse=True):
        if returns[i] <= 1:
            break
        allocations[i] = min(budget, channels[i]["cap"])
        budget -= allocations[i]
    return dict(allocations=allocations, unspent=budget)


@seller(channels=series(record(visits=COUNT, carts=COUNT, orders=COUNT)))
def funnel_attribution_analyze(channels):
    """Mutually exclusive last-touch sessions with nested stages. Descriptive order shares in input order."""
    if any(not c["orders"] <= c["carts"] <= c["visits"] for c in channels):
        raise ValueError("invalid funnel")
    total = sum(c["orders"] for c in channels)
    if len(channels) < 2 or not total or any(not c["visits"] for c in channels):
        return need("two visited channels and converted sessions")
    return dict(
        channels=[
            dict(
                order_share=c["orders"] / total,
                cart_rate=c["carts"] / c["visits"],
                checkout_rate=c["orders"] / c["carts"] if c["carts"] else None,
                lost_carts=c["carts"] - c["orders"],
            )
            for c in channels
        ]
    )


@seller(history=series(COUNT), current=COUNT)
def sales_anomaly_detect(history, current):
    """Modified z score against comparable historical windows. Flag absolute score above 3.5."""
    if len(history) < 7:
        return need("seven historical windows")
    center = median(history)
    mad = median(abs(x - center) for x in history)
    if not mad:
        return need("nonzero median absolute deviation")
    score = 0.67448975 * (current - center) / mad
    return dict(baseline=center, modified_z=score, anomaly=abs(score) > 3.5)


@seller(
    daily_units=series(COUNT),
    days=integer(1, 90),
    price=POS,
    unit_cost=COUNT,
    fixed_cost=COUNT,
)
def scenario_monte_carlo_simulate(daily_units, days, price, unit_cost, fixed_cost):
    """IID daily demand bootstrap. Fixed cost for whole horizon, nearest-rank profit percentiles."""
    if len(daily_units) < 14 or len(set(daily_units)) < 2:
        return need("14 days with varying demand")
    rng = Random(42)
    profits = sorted(
        sum(rng.choices(daily_units, k=days)) * (price - unit_cost) - fixed_cost
        for _ in range(2000)
    )
    return dict(
        seed=42,
        trials=len(profits),
        p05=profits[99],
        p50=profits[999],
        p95=profits[1899],
        loss_rate=sum(p < 0 for p in profits) / len(profits),
    )


@seller(fixed_cost=COUNT, scenarios=series(record(price=POS, unit_cost=COUNT)))
def break_even_sensitivity_analyze(fixed_cost, scenarios):
    """Compare distinct price/cost pairs. Null means fixed costs cannot be recovered."""
    if len({tuple(sorted(r.items())) for r in scenarios}) < 2:
        return need("two distinct scenarios")
    margins = [contribution_margin(r["price"], r["unit_cost"]) for r in scenarios]
    return dict(
        scenarios=[
            dict(
                margin=m,
                units=(
                    0
                    if not fixed_cost
                    else ceil(Fraction(fixed_cost, m)) if m > 0 else None
                ),
            )
            for m in margins
        ]
    )
