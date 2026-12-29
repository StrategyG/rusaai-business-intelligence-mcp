from __future__ import annotations

import copy
import hashlib
import json
import math
from typing import Any

REQUIRED_PLAN_FIELDS = (
    "hypothesis",
    "primary_metric",
    "mde",
    "alpha",
    "power",
    "allocation",
    "unit",
    "sample_size_per_group",
)

ALLOWED_STOPPING_RULES = frozenset(
    {
        "fixed_horizon",
        "group_sequential",
        "alpha_spending",
        "always_valid",
    }
)

ALLOWED_LOOK_CORRECTIONS = frozenset(
    {
        "obrien_fleming",
        "pocock",
        "alpha_spending",
        "lan_demets",
        "bonferroni",
        "holm",
        "always_valid",
    }
)

ALLOWED_ADJUSTMENT_METHODS = frozenset({"holm", "bonferroni", "bh"})


def _is_real_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _require_non_empty_str(args: dict[str, Any], field: str) -> str:
    if field not in args:
        raise ValueError(f"Field wajib '{field}' tidak ditemukan.")
    value = args[field]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Field '{field}' harus berupa string tidak kosong.")
    return value.strip()


def _validate_allocation(allocation: Any) -> Any:
    if isinstance(allocation, dict):
        if len(allocation) < 2:
            raise ValueError("Field 'allocation' dict minimal memiliki 2 grup.")
        normalized: dict[str, float] = {}
        for key, weight in allocation.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError("Nama grup pada 'allocation' harus string tidak kosong.")
            clean_key = key.strip()
            if clean_key in normalized:
                raise ValueError(f"Duplikasi nama grup pada 'allocation': '{clean_key}'.")
            if not _is_real_number(weight) or float(weight) <= 0.0:
                raise ValueError(
                    f"Proporsi grup '{clean_key}' pada 'allocation' harus angka > 0."
                )
            normalized[clean_key] = float(weight)
        if not math.isclose(sum(normalized.values()), 1.0, rel_tol=0.0, abs_tol=1e-6):
            raise ValueError("Total proporsi pada 'allocation' harus sama dengan 1.0.")
        return {k: normalized[k] for k in sorted(normalized)}

    if isinstance(allocation, (list, tuple)):
        if len(allocation) < 2:
            raise ValueError("Field 'allocation' list/tuple minimal memiliki 2 proporsi.")
        weights: list[float] = []
        for weight in allocation:
            if not _is_real_number(weight) or float(weight) <= 0.0:
                raise ValueError("Semua nilai pada 'allocation' harus angka > 0.")
            weights.append(float(weight))
        if not math.isclose(sum(weights), 1.0, rel_tol=0.0, abs_tol=1e-6):
            raise ValueError("Total proporsi pada 'allocation' harus sama dengan 1.0.")
        return weights

    if _is_real_number(allocation):
        ratio = float(allocation)
        if not (0.0 < ratio < 1.0):
            raise ValueError("Field 'allocation' skalar harus berada di antara 0 dan 1.")
        return ratio

    raise ValueError(
        "Field 'allocation' harus berupa dict, list/tuple proporsi (jumlah=1), atau float (0, 1)."
    )


def register_experiment_plan(args: dict[str, Any], store: dict[str, Any]) -> dict[str, Any]:
    """Mendaftarkan dan mengunci rencana eksperimen dengan plan_id SHA-256 kanonik."""
    if not isinstance(args, dict):
        raise ValueError("Parameter 'args' harus berupa dict.")
    if not isinstance(store, dict):
        raise ValueError("Parameter 'store' harus berupa dict.")

    missing = [field for field in REQUIRED_PLAN_FIELDS if field not in args]
    if missing:
        raise ValueError(f"Field wajib belum lengkap: {', '.join(missing)}.")

    hypothesis = _require_non_empty_str(args, "hypothesis")
    primary_metric = _require_non_empty_str(args, "primary_metric")
    unit = _require_non_empty_str(args, "unit")

    mde = args["mde"]
    if not _is_real_number(mde) or float(mde) <= 0.0:
        raise ValueError("Field 'mde' harus berupa angka finite > 0.")

    alpha = args["alpha"]
    if not _is_real_number(alpha) or not (0.0 < float(alpha) < 1.0):
        raise ValueError("Field 'alpha' harus berupa angka di rentang (0, 1).")

    power = args["power"]
    if not _is_real_number(power) or not (0.0 < float(power) < 1.0):
        raise ValueError("Field 'power' harus berupa angka di rentang (0, 1).")

    sample_size_per_group = args["sample_size_per_group"]
    if not _is_strict_int(sample_size_per_group) or sample_size_per_group <= 0:
        raise ValueError("Field 'sample_size_per_group' harus berupa integer > 0.")

    allocation = _validate_allocation(args["allocation"])

    raw_stopping_rule = args.get("stopping_rule", "fixed_horizon")
    if not isinstance(raw_stopping_rule, str) or not raw_stopping_rule.strip():
        raise ValueError("Field 'stopping_rule' harus berupa string tidak kosong.")
    stopping_rule = raw_stopping_rule.strip().lower()
    if stopping_rule not in ALLOWED_STOPPING_RULES:
        allowed = ", ".join(sorted(ALLOWED_STOPPING_RULES))
        raise ValueError(
            f"Field 'stopping_rule' tidak valid: '{stopping_rule}'. Pilihan: {allowed}."
        )

    canonical_plan: dict[str, Any] = {
        "allocation": allocation,
        "alpha": float(alpha),
        "hypothesis": hypothesis,
        "mde": float(mde),
        "power": float(power),
        "primary_metric": primary_metric,
        "sample_size_per_group": sample_size_per_group,
        "stopping_rule": stopping_rule,
        "unit": unit,
    }

    canonical_json = json.dumps(
        canonical_plan,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    plan_id = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    if plan_id in store:
        existing = store[plan_id]
        return {
            "plan_id": plan_id,
            "status": existing.get("status", "locked"),
            "already_registered": True,
            "plan": copy.deepcopy(existing["plan"]),
        }

    store[plan_id] = {
        "plan_id": plan_id,
        "status": "locked",
        "canonical_json": canonical_json,
        "plan": copy.deepcopy(canonical_plan),
    }

    return {
        "plan_id": plan_id,
        "status": "locked",
        "already_registered": False,
        "plan": copy.deepcopy(canonical_plan),
    }


def check_evaluation_allowed(args: dict[str, Any], store: dict[str, Any]) -> dict[str, Any]:
    """Memeriksa apakah evaluasi eksperimen diizinkan berdasarkan plan terkunci."""
    if not isinstance(args, dict):
        raise ValueError("Parameter 'args' harus berupa dict.")
    if not isinstance(store, dict):
        raise ValueError("Parameter 'store' harus berupa dict.")

    plan_id = args.get("plan_id")
    if not isinstance(plan_id, str) or not plan_id.strip():
        return {
            "allowed": False,
            "status": "rejected",
            "plan_id": plan_id,
            "reasons": ["plan_not_found"],
            "messages": ["Field 'plan_id' kosong atau tidak valid."],
            "details": {},
        }
    plan_id = plan_id.strip()

    primary_metric = _require_non_empty_str(args, "primary_metric")

    if "current_sample_per_group" not in args:
        raise ValueError("Field wajib 'current_sample_per_group' tidak ditemukan.")
    current_sample_per_group = args["current_sample_per_group"]
    if not _is_strict_int(current_sample_per_group) or current_sample_per_group < 0:
        raise ValueError("Field 'current_sample_per_group' harus berupa integer >= 0.")

    if "looks_so_far" not in args:
        raise ValueError("Field wajib 'looks_so_far' tidak ditemukan.")
    looks_so_far = args["looks_so_far"]
    if not _is_strict_int(looks_so_far) or looks_so_far < 1:
        raise ValueError("Field 'looks_so_far' harus berupa integer >= 1.")

    record = store.get(plan_id)
    if record is None or not isinstance(record, dict) or "plan" not in record:
        return {
            "allowed": False,
            "status": "rejected",
            "plan_id": plan_id,
            "reasons": ["plan_not_found"],
            "messages": [f"Plan '{plan_id}' tidak ditemukan di store."],
            "details": {
                "evaluated_primary_metric": primary_metric,
                "current_sample_per_group": current_sample_per_group,
                "looks_so_far": looks_so_far,
            },
        }

    if record.get("status") != "locked":
        return {
            "allowed": False,
            "status": "rejected",
            "plan_id": plan_id,
            "reasons": ["plan_not_locked"],
            "messages": [f"Plan '{plan_id}' tidak berstatus locked."],
            "details": {
                "plan_status": record.get("status"),
            },
        }

    plan = record["plan"]
    planned_metric = plan["primary_metric"]
    planned_sample = plan["sample_size_per_group"]
    planned_alpha = plan["alpha"]

    correction_method_raw = args.get("correction_method")
    correction_method: str | None = None
    if correction_method_raw is not None:
        if not isinstance(correction_method_raw, str) or not correction_method_raw.strip():
            raise ValueError("Field 'correction_method' harus berupa string tidak kosong.")
        correction_method = correction_method_raw.strip().lower()
        if correction_method not in ALLOWED_LOOK_CORRECTIONS:
            allowed = ", ".join(sorted(ALLOWED_LOOK_CORRECTIONS))
            raise ValueError(
                f"Field 'correction_method' tidak valid: '{correction_method}'. Pilihan: {allowed}."
            )

    adjusted_alpha = args.get("adjusted_alpha")
    has_valid_adjusted_alpha = False
    if adjusted_alpha is not None:
        if not _is_real_number(adjusted_alpha) or not (0.0 < float(adjusted_alpha) < 1.0):
            raise ValueError("Field 'adjusted_alpha' harus berupa angka di rentang (0, 1).")
        has_valid_adjusted_alpha = float(adjusted_alpha) < float(planned_alpha)

    correction_applied = bool(
        args.get("correction_applied", False)
        or args.get("alpha_spending_applied", False)
        or (correction_method is not None)
        or has_valid_adjusted_alpha
    )

    reasons: list[str] = []
    messages: list[str] = []

    if primary_metric != planned_metric:
        reasons.append("metric_mismatch")
        messages.append(
            f"Metrik evaluasi '{primary_metric}' berbeda dari primary_metric plan '{planned_metric}'."
        )

    if current_sample_per_group < planned_sample:
        reasons.append("peeking_insufficient_sample")
        messages.append(
            f"Indikasi peeking: sampel saat ini ({current_sample_per_group}) "
            f"kurang dari target rencana ({planned_sample})."
        )

    if looks_so_far > 1 and not correction_applied:
        reasons.append("multiple_looks_without_correction")
        messages.append(
            f"Ditemukan {looks_so_far} kali pengecekan (looks_so_far > 1) tanpa koreksi multiple looks."
        )

    allowed = len(reasons) == 0
    return {
        "allowed": allowed,
        "status": "approved" if allowed else "rejected",
        "plan_id": plan_id,
        "reasons": reasons,
        "messages": messages,
        "details": {
            "planned_primary_metric": planned_metric,
            "evaluated_primary_metric": primary_metric,
            "planned_sample_per_group": planned_sample,
            "current_sample_per_group": current_sample_per_group,
            "looks_so_far": looks_so_far,
            "correction_applied": correction_applied,
            "correction_method": correction_method,
            "stopping_rule": plan["stopping_rule"],
        },
    }


def adjust_multiple_testing(args: dict[str, Any]) -> dict[str, Any]:
    """Menyesuaikan p-values untuk multiple testing (holm, bonferroni, atau bh)."""
    if not isinstance(args, dict):
        raise ValueError("Parameter 'args' harus berupa dict.")

    if "p_values" not in args:
        raise ValueError("Field wajib 'p_values' tidak ditemukan.")
    raw_p_values = args["p_values"]
    if not isinstance(raw_p_values, (list, tuple)) or len(raw_p_values) == 0:
        raise ValueError("Field 'p_values' harus berupa list/tuple tidak kosong.")

    p_values: list[float] = []
    for idx, p_val in enumerate(raw_p_values):
        if not _is_real_number(p_val) or not (0.0 <= float(p_val) <= 1.0):
            raise ValueError(
                f"Nilai p_values[{idx}] tidak valid ({p_val!r}); harus di rentang [0.0, 1.0]."
            )
        p_values.append(float(p_val))

    method_raw = _require_non_empty_str(args, "method").lower()
    if method_raw not in ALLOWED_ADJUSTMENT_METHODS:
        allowed = ", ".join(sorted(ALLOWED_ADJUSTMENT_METHODS))
        raise ValueError(f"Metode '{method_raw}' tidak didukung. Pilihan: {allowed}.")

    alpha = args.get("alpha", 0.05)
    if not _is_real_number(alpha) or not (0.0 < float(alpha) < 1.0):
        raise ValueError("Field 'alpha' harus berupa angka di rentang (0, 1).")
    alpha_f = float(alpha)

    m = len(p_values)
    adjusted: list[float] = [0.0] * m

    if method_raw == "bonferroni":
        adjusted = [min(1.0, p_val * m) for p_val in p_values]
    elif method_raw == "holm":
        indexed = sorted(enumerate(p_values), key=lambda item: item[1])
        running_max = 0.0
        for rank_zero, (orig_idx, p_val) in enumerate(indexed):
            raw_adj = (m - rank_zero) * p_val
            running_max = max(running_max, raw_adj)
            adjusted[orig_idx] = min(1.0, running_max)
    elif method_raw == "bh":
        indexed = sorted(enumerate(p_values), key=lambda item: item[1])
        running_min = 1.0
        for rank_one in range(m, 0, -1):
            orig_idx, p_val = indexed[rank_one - 1]
            raw_adj = (m / rank_one) * p_val
            running_min = min(running_min, raw_adj)
            adjusted[orig_idx] = min(1.0, running_min)

    significant = [adj <= alpha_f for adj in adjusted]

    return {
        "method": method_raw,
        "alpha": alpha_f,
        "num_tests": m,
        "raw_p_values": p_values,
        "adjusted_p_values": adjusted,
        "significant": significant,
    }

# --- Persistensi + timestamp + looks server-side (kritik ChatGPT) ---
import os as _os, sqlite3 as _sq, time as _time

def _gov_db():
    path = _os.environ.get("RUSA_BI_GOV_DB", "/tmp/rusa_bi_governance.db")
    con = _sq.connect(path)
    con.execute("CREATE TABLE IF NOT EXISTS plans(plan_id TEXT PRIMARY KEY, body TEXT, registered_at REAL)")
    con.execute("CREATE TABLE IF NOT EXISTS looks(plan_id TEXT, ts REAL)")
    return con

def _storage_key(tenant, pid):
    if not tenant or not isinstance(pid, str) or len(pid) != 64:
        raise ValueError("tenant and plan id required")
    return hashlib.sha256(tenant.encode()).hexdigest() + ":" + pid


def register_plan_persistent(args: dict, tenant=None) -> dict:
    from contextlib import closing

    store = {}
    pid = register_experiment_plan(args, store)["plan_id"]
    key = _storage_key(tenant, pid)
    with closing(_gov_db()) as con, con:
        cur = con.execute("INSERT OR IGNORE INTO plans VALUES(?,?,?)",
                          (key, json.dumps(store[pid]), _time.time()))
        row = con.execute("SELECT registered_at FROM plans WHERE plan_id=?", (key,)).fetchone()
        return {"status": "locked", "plan_id": pid, "registered_at": row[0],
                "already_existed": cur.rowcount == 0}


def check_evaluation_persistent(args: dict, tenant=None) -> dict:
    from contextlib import closing

    pid = args.get("plan_id")
    key = _storage_key(tenant, pid)
    with closing(_gov_db()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT body, registered_at FROM plans WHERE plan_id=?", (key,)).fetchone()
        if not row:
            return {"status": "blocked", "reason": "plan_not_found"}
        looks = 1 + con.execute("SELECT COUNT(*) FROM looks WHERE plan_id=?", (key,)).fetchone()[0]
        result = check_evaluation_allowed({**args, "looks_so_far": looks}, {pid: json.loads(row[0])})
        con.execute("INSERT INTO looks VALUES(?,?)", (key, _time.time()))
        return {**result, "server_looks": looks, "registered_at": row[1]}
