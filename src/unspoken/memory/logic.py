"""Temporal memory: pure, deterministic rules (Phase 3). No store access here.

Inputs are observability answers (one per space and day) and the detections they rest on;
outputs are period summaries, baseline intervals and change classifications. Everything that
is a number chosen for development is in PARAMS, versioned and marked unvalidated.

What this module never does:
- turn a period without verified coverage into zero activity;
- attribute household activity to a resident;
- name a cause, a diagnosis or a risk (sleep, nutrition, medication, falls, decline).
"""
from __future__ import annotations

import datetime as dt
from typing import Any

RULE_VERSION = "mem/0.1-unvalidated"
PARAMS = {
    "rule_version": RULE_VERSION,
    "validated": False,
    "min_reference_days": 10,           # V1 personal() needs >= 9 values for a defined interval
    "min_candidate_days": 4,            # a candidate is provisional; below 9 days its interval is the observed range
    "interval_method": "v1_personal_order_statistic",
    "sustained_window": 5,              # the last N eligible monitoring days
    "sustained_min_outside": 4,         # at least this many outside the interval, same direction
    "min_monitoring_days": 5,
    "time_blocks_h": (0, 6, 12, 18, 24),
}
CONSTRUCTS = ("detection_count", "room_transitions", "time_of_day", "room_share")
DAY = dt.timedelta(days=1)


# --------------------------------------------------------------------------- intervals
def personal(ys: list[float]) -> tuple[float, float]:
    """The V1 personal interval (`longitudinal/analysis.py:personal`), restated so that the
    online code does not import the research package; V2-12 checks they agree."""
    k = (len(ys) + 1) // 10
    ordered = sorted(ys)
    return ordered[k - 1], ordered[-k]


# --------------------------------------------------------------------------- summaries
def _secs(a: dt.datetime, b: dt.datetime) -> float:
    return (b - a).total_seconds()


def _block(t: dt.datetime) -> str:
    edges = PARAMS["time_blocks_h"]
    for lo, hi in zip(edges, edges[1:]):
        if lo <= t.hour < hi:
            return f"{lo:02d}-{hi:02d}"
    raise AssertionError(t)


def summarise_day(construct: str, spaces: list[str], start: dt.datetime, end: dt.datetime,
                  per_space: dict[str, dict], detections: dict[str, list[dict]]) -> dict:
    """One period summary.

    `per_space[space]` is the observability answer for that space and window: `capability`,
    `verified` (list of [a, b) stretches), `unusable` and `missing` (lists of [a, b, reason]).
    `detections[space]` are the eligible detected observations (`at`, `id`), already restricted
    by observability to channels that applied to the space.

    Values count only what happened inside verified time. A construct over several spaces
    needs all of them verified at the same time; anything else is reported as partial with
    the uncovered time listed, never filled."""
    total = _secs(start, end)
    stretches = _intersect([per_space[s]["verified"] for s in spaces])
    verified_s = float(sum(_secs(a, b) for a, b in stretches))
    inside = lambda t: any(a <= t < b for a, b in stretches)
    dets = sorted(((d["at"], s, d["id"]) for s in spaces for d in detections.get(s, []) if inside(d["at"])))
    missing = sorted({(a, b, s, why) for s in spaces for a, b, why in per_space[s]["missing"]})
    unusable = sorted({(a, b, s, why) for s in spaces for a, b, why in per_space[s]["unusable"]})
    if verified_s == 0:
        completeness, values = "none", None
    else:
        completeness = "complete" if verified_s == total else "partial"
        values = _values(construct, spaces, dets)
    # Verified coverage says the channel could have recorded; an invalid, declared-missing or
    # imputed/suspect record inside it says the record set is not clean. Such a day is reported,
    # never used as a baseline or monitoring value (Spec §7: invalid or missing is not activity).
    eligible = completeness == "complete" and not unusable
    reasons = sorted({why for *_, why in unusable} | {why for *_, why in missing})
    return {"construct": construct, "spaces": sorted(spaces), "completeness": completeness, "eligible": eligible,
            "values": values, "verified_seconds": verified_s, "period_seconds": total,
            "verified_stretches": [[a, b] for a, b in stretches],
            "missing": [[a, b, s, why] for a, b, s, why in missing],
            "unusable": [[a, b, s, why] for a, b, s, why in unusable],
            "reasons": reasons if not eligible else [],
            "supporting_ids": sorted(i for *_, i in dets),
            # Detections contradicted by an explicit negative at the same moment: cited, not counted.
            "disputed_ids": sorted({i for s in spaces for i in per_space[s].get("disputed", [])})}


def _intersect(lists: list[list]) -> list[tuple]:
    out = [tuple(x) for x in lists[0]]
    for other in lists[1:]:
        nxt = []
        for a, b in out:
            for c, d in other:
                lo, hi = max(a, c), min(b, d)
                if lo < hi:
                    nxt.append((lo, hi))
        out = nxt
    return sorted(out)


def _values(construct: str, spaces: list[str], dets: list[tuple]) -> dict[str, float]:
    if construct == "detection_count":
        return {"count": float(len(dets))}
    if construct == "room_transitions":
        return {"transitions": float(sum(1 for x, y in zip(dets, dets[1:]) if x[1] != y[1]))}
    if construct == "time_of_day":
        edges = PARAMS["time_blocks_h"]
        out = {f"{lo:02d}-{hi:02d}": 0.0 for lo, hi in zip(edges, edges[1:])}
        for t, _, _ in dets:
            out[_block(t)] += 1
        return out
    if construct == "room_share":
        n = len(dets)
        # With no detection at all in verified time the shares are undefined, not equal.
        return {s: (sum(1 for d in dets if d[1] == s) / n) for s in sorted(spaces)} if n else {}
    raise ValueError(construct)


# --------------------------------------------------------------------------- baselines
def baseline(summaries: list[dict], *, stage: str, attribution: str) -> dict:
    """An interval per value key from eligible summaries only. Too few eligible days gives
    `insufficient_history` and no interval: the baseline abstains rather than guess.

    A reference uses the V1 order statistic and needs `min_reference_days`. A candidate needs
    only `min_candidate_days`; with fewer than 9 days its interval is the observed range,
    which it says (`method`), and it stays a candidate until approved."""
    eligible = [s for s in summaries if s["eligible"] and s["values"] is not None]
    keys = sorted({k for s in eligible for k in s["values"]})
    n = len(eligible)
    need = PARAMS["min_reference_days"] if stage == "reference" else PARAMS["min_candidate_days"]
    method = PARAMS["interval_method"] if n >= 9 else "observed_range"
    out = {"stage": stage, "attribution": attribution, "support_days": n, "params": dict(PARAMS), "method": method,
           "source_ids": sorted(s["id"] for s in summaries), "eligible_ids": sorted(s["id"] for s in eligible),
           "excluded": sorted([s["id"], s["completeness"]] for s in summaries if not s["eligible"])}
    if n < need:
        return {**out, "status": "insufficient_history", "intervals": {}}
    intervals, undefined = {}, []
    for k in keys:
        # A value can be undefined on an eligible day (room_share with no detection at all). Such a
        # day neither supports nor contradicts that key; the key needs `need` defined days itself.
        ys = [s["values"][k] for s in eligible if s["values"].get(k) is not None]
        if len(ys) < need:
            undefined.append(k)
            continue
        lo, hi = personal(ys) if len(ys) >= 9 else (min(ys), max(ys))
        intervals[k] = {"low": lo, "high": hi, "median": sorted(ys)[len(ys) // 2], "n": len(ys)}
    if not intervals:
        # Nothing to compare against: never "established" with an empty interval set, which would
        # make every later day look within the reference.
        return {**out, "status": "insufficient_history", "intervals": {}, "undefined_keys": undefined}
    return {**out, "status": "established", "intervals": intervals, "undefined_keys": undefined}


# --------------------------------------------------------------------------- change
def classify_day(summary: dict, ref: dict, context: dict) -> dict:
    """One monitoring day against the reference. Non-eligible days are classified by what made
    them so; they never count as a departure."""
    if not summary["eligible"]:
        why = set(summary["reasons"])
        if "device_relocation" in why:
            kind = "device_relocation"
        elif why & {"unavailable", "device_failure"}:
            kind = "device_failure"
        elif "conflicting_evidence" in why:
            kind = "conflicting_evidence"          # G1-R11: the records disagree; not a sensing gap
        elif summary["completeness"] == "none" and not why:
            kind = "insufficient_evidence"
        else:
            kind = "incomplete_sensing"
        return {"id": summary["id"], "class": kind, "keys": {}}
    keys = {}
    for k, iv in ref["intervals"].items():
        y = (summary["values"] or {}).get(k)
        if y is None:
            keys[k] = "undefined"
        elif y < iv["low"]:
            keys[k] = "lower"
        elif y > iv["high"]:
            keys[k] = "higher"
        else:
            keys[k] = "within"
    out = {"lower", "higher"} & set(keys.values())
    if not out and keys and set(keys.values()) == {"undefined"}:
        # Verified, but nothing the reference describes can be computed for this day.
        return {"id": summary["id"], "class": "value_undefined", "keys": keys}
    return {"id": summary["id"], "class": "departure" if out else "within_reference", "keys": keys}


def change(monitoring: list[dict], ref: dict, context: list[dict]) -> dict:
    """A descriptive change record over the monitoring days (oldest first)."""
    explanations = sorted({c["predicate"] for c in context if c["predicate"] == "household_composition"})
    alt = ["household_composition_change"] if explanations else []
    if ref["status"] != "established":
        return {"status": "not_assessable", "reasons": ["insufficient_reference_history"], "days": [],
                "sustained": [], "alternative_explanations": alt, "cause": "not_assessed"}
    days = [classify_day(s, ref, {}) for s in monitoring]
    eligible = [d for d in days if d["class"] in ("within_reference", "departure")]
    not_assessed = sorted({d["class"] for d in days if d["class"] not in ("within_reference", "departure")})
    if len(eligible) < PARAMS["min_monitoring_days"]:
        return {"status": "not_assessable", "reasons": ["insufficient_eligible_days"] + not_assessed, "days": days,
                "sustained": [], "alternative_explanations": alt, "cause": "not_assessed"}
    last = eligible[-PARAMS["sustained_window"]:]
    sustained = []
    for k in sorted(ref["intervals"]):
        for direction in ("lower", "higher"):
            hits = [d["id"] for d in last if d["keys"].get(k) == direction]
            if len(hits) >= PARAMS["sustained_min_outside"]:
                sustained.append({"key": k, "direction": direction, "days": hits})
    status = "observed_pattern_change" if sustained else "no_sustained_change"
    return {"status": status, "reasons": not_assessed, "days": days, "sustained": sustained,
            "alternative_explanations": alt, "cause": "not_assessed"}


def candidate_days(record: dict, monitoring: list[dict]) -> list[dict]:
    """The eligible days of a sustained change: the only source of a candidate baseline."""
    ids = {i for s in record["sustained"] for i in s["days"]}
    return [s for s in monitoring if s["id"] in ids]


def iso(t: Any) -> Any:
    return t.isoformat().replace("+00:00", "Z") if isinstance(t, dt.datetime) else t
