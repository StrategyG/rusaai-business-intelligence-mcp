"""Join guard sintesis lintas sumber (debat Gemini x ChatGPT 25 Des).

Join berhasil teknis != sintesis benar. Sebelum dua dataset digabung:
cek keunikan key, duplikasi, missing key, grain, satuan, periode,
definisi metrik (kotor != bersih), dan rekonsiliasi total. Definisi
beda tidak digabung diam-diam: tolak atau beri batasan eksplisit.
Stdlib saja, deterministik, fail-closed.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence


def _keys(rows: Sequence[Mapping[str, Any]], key: str) -> list[Any]:
    return [r.get(key) for r in rows]


def validate_join(left: Sequence[Mapping[str, Any]],
                  right: Sequence[Mapping[str, Any]], *, key: str,
                  left_meta: Mapping[str, Any],
                  right_meta: Mapping[str, Any]) -> dict[str, Any]:
    """meta wajib: grain, unit, period, metric_definition.

    Return {allowed, violations[], warnings[]}. Satu pelanggaran
    kritis -> allowed False.
    """
    v: list[str] = []
    w: list[str] = []
    for nama, meta in (("left", left_meta), ("right", right_meta)):
        for field in ("grain", "unit", "period", "metric_definition"):
            if not meta.get(field):
                v.append("%s meta %s hilang" % (nama, field))
    if v:
        return {"allowed": False, "violations": v, "warnings": w}
    for field in ("grain", "unit", "period", "metric_definition"):
        if left_meta[field] != right_meta[field]:
            v.append("%s beda: %r != %r (definisi beda tidak digabung "
                     "diam-diam)" % (field, left_meta[field], right_meta[field]))
    for nama, rows in (("left", left), ("right", right)):
        ks = _keys(rows, key)
        if any(k is None or str(k).strip() == "" for k in ks):
            v.append("%s: missing key %r" % (nama, key))
        seen, dup = set(), set()
        for k in ks:
            (dup if k in seen else seen).add(k)
        if dup:
            v.append("%s: key duplikat %s (cardinality tidak aman)"
                     % (nama, sorted(map(str, dup))[:5]))
    lk, rk = set(map(str, _keys(left, key))), set(map(str, _keys(right, key)))
    if lk - rk:
        w.append("key left tanpa pasangan right: %s" % sorted(lk - rk)[:5])
    if rk - lk:
        w.append("key right tanpa pasangan left: %s" % sorted(rk - lk)[:5])
    # Rekonsiliasi: total nilai numerik kedua sisi dicatat untuk audit.
    def total(rows):
        return sum(float(r["value"]) for r in rows
                   if isinstance(r.get("value"), (int, float)))
    return {"allowed": not v, "violations": v, "warnings": w,
            "reconciliation": {"left_total": total(left),
                               "right_total": total(right),
                               "left_rows": len(left), "right_rows": len(right)}}
