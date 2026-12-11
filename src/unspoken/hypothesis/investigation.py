"""Research-derived investigations (Phase 7 R28): prerequisites, execution and result recording.

The owner research names four household investigations: multi-week trend, same-season
comparison, sensor-health review and cross-sensor consistency (nbe.py §7). This module holds
their declared configuration, their prerequisites and their analyses. Everything here is pure:
the hypothesis engine reads the household's records at the knowledge horizon (`data`), and
records what this module returns.

Lifecycle (the existing evidence-request lifecycle, requests.py; nothing parallel):
    candidate (recommendation) -> request -> accept -> execute
`execute` is journalled like every request event. The engine re-reads the records at the
event's horizon and re-checks the prerequisites:
  - prerequisites unmet: the request becomes UNOBTAINABLE, with the unmet prerequisite as the
    reason; no finding is written;
  - prerequisites met: the analysis runs, and one InvestigationFinding version is written with
    every input version it read (DEPENDS_ON). The request becomes FULFILLED by that finding.

What a finding is, and is not:
  - Its evidence class is `derived_analytical_finding`. It is a new analysis, not new underlying
    evidence: `new_source` and `independent_corroboration` are always false. Its inputs were
    already assessed, and its lineage names them, so it cannot corroborate the evidence it
    re-reads.
  - Its outcome (support / contradict / inconclusive) answers the candidate's own question (its
    `outcomes` text), never a hypothesis's state. Hypotheses list the finding under
    `analytical_findings`; their presence and relationship states do not change because of it
    (an executed investigation does not resolve a proposition).
  - Telemetry establishes communication availability only, never verified sensing coverage.
    Agreement between channels does not establish their independence: a concurrent change
    contradicts a single-channel artefact only if an authorised IndependenceVerification covers
    the channel pair; otherwise it is inconclusive.

Thresholds are development configuration (CONFIG), declared, versioned and unvalidated. A
deployment can supply another configuration; every prerequisite result and finding names the
configuration it used. Values are not lowered to make a synthetic household pass.
"""
from __future__ import annotations

import datetime as dt

RULE_VERSION = "investigation/0.1-synthetic"
EVIDENCE_CLASS = "derived_analytical_finding"
KINDS = ("multi_week_trend_review", "seasonal_baseline_comparison", "sensor_health_log_review",
         "cross_sensor_consistency_check")
CONFIG = {
    "id": "nbe-investigation-thresholds", "version": "0.1-development", "status": "development_unvalidated",
    "values": {
        "min_baseline_days": 21,          # eligible reference days behind the change's baseline
        "min_change_days": 14,            # monitoring days in the change record
        "min_season_days": 14,            # eligible day summaries of the same series one year earlier
        "season_half_window_days": 14,    # the same-season window: the change interval one year earlier, +/- this
        "min_channels": 2,                # channels placed in the change's spaces during it
        "week_days": 7,
        "min_eligible_per_week": 4,       # fewer eligible days in a complete week: coverage gap, inconclusive
        "persist_fraction": 0.5,          # departure share in every complete week for "persists"
        "return_fraction": 0.2,           # departure share in the last complete week for "returned"
        "recurrence_fraction": 0.5,       # same-direction departure share one year earlier for "recurs"
        "novel_fraction": 0.2,            # ... at most this for "absent in the same season"
        "concurrent_ratio": 0.5,          # a channel changed if its departure/reference rate ratio is outside [r, 1/r]
    }}
CONFIG_KEYS = ("id", "version", "status", "values")
SOURCE_OVERLAP = {"multi_week_trend_review": "reanalysis_of_existing_observations",
                  "seasonal_baseline_comparison": "reanalysis_of_existing_observations",
                  "cross_sensor_consistency_check": "reanalysis_of_existing_observations",
                  "sensor_health_log_review": "analysis_of_existing_device_records"}
DAY = dt.timedelta(days=1)


def validate_config(cfg: dict | None) -> dict:
    """A deployment configuration must be complete and say what it is. Raises ValueError."""
    cfg = cfg or CONFIG
    missing = [k for k in CONFIG_KEYS if k not in cfg] + [k for k in CONFIG["values"] if k not in cfg.get("values", {})]
    if missing:
        raise ValueError(f"investigation_config_incomplete:{','.join(missing)}")
    return cfg


def config_ref(cfg: dict) -> str:
    return f"{cfg['id']}@{cfg['version']}"


# --------------------------------------------------------------------------- prerequisites
def prerequisites(data: dict, cfg: dict) -> dict[str, dict]:
    """{kind: {"unmet": [...], "config": ref, "data_available": bool}} from the gathered records.
    Every unmet prerequisite names its numbers."""
    v = cfg["values"]
    n_base, n_change = data["baseline_days"], len(data["change_days"])
    trend = ([f"comparable_history:baseline_days={n_base}<{v['min_baseline_days']}"]
             if n_base < v["min_baseline_days"] else []) \
        + ([f"comparable_history:change_days={n_change}<{v['min_change_days']}"]
           if n_change < v["min_change_days"] else [])
    n_season = len(data["season"])
    season = [f"same_season_history:eligible_days={n_season}<{v['min_season_days']}"] \
        if n_season < v["min_season_days"] else []
    n_ch = len(data["channels"])
    cross = [f"second_channel:channels_covering_the_spaces={n_ch}<{v['min_channels']}"] \
        if n_ch < v["min_channels"] else []
    health = [] if data["statuses"] else ["device_status_records:none_for_the_channels_behind_the_change"]
    ref = config_ref(cfg)
    return {k: {"unmet": u, "config": ref} for k, u in (
        ("multi_week_trend_review", trend), ("seasonal_baseline_comparison", season),
        ("sensor_health_log_review", health), ("cross_sensor_consistency_check", cross))}


# --------------------------------------------------------------------------- analyses
def analyse(kind: str, data: dict, cfg: dict) -> dict:
    """{"outcome", "reason", "measures", "input_ids"} for one investigation. Called only when its
    prerequisites are met. Outcomes answer the candidate's own question."""
    return {"multi_week_trend_review": _trend, "seasonal_baseline_comparison": _season,
            "sensor_health_log_review": _health, "cross_sensor_consistency_check": _cross}[kind](data, cfg["values"])


def _trend(data, v):
    start = data["interval"][0]
    weeks: dict[int, list] = {}
    for d in data["change_days"]:
        weeks.setdefault((d["day"] - start) // (v["week_days"] * DAY), []).append(d)
    complete = sorted(i for i, ds in weeks.items() if len(ds) == v["week_days"])
    rows = []
    for i in complete:
        eligible = [d for d in weeks[i] if d["class"] in ("within_reference", "departure")]
        dep = sum(1 for d in eligible if d["class"] == "departure")
        rows.append({"week": i, "eligible_days": len(eligible), "departure_days": dep,
                     "departure_share": round(dep / len(eligible), 4) if eligible else None})
    ids_ = sorted({data["change_id"], data["baseline_id"], *(d["id"] for d in data["change_days"])})
    out = {"measures": {"complete_weeks": rows, "baseline_days": data["baseline_days"]}, "input_ids": ids_}
    if len(rows) < 2:
        return {**out, "outcome": "inconclusive", "reason": "fewer_than_two_complete_weeks"}
    gaps = [r["week"] for r in rows if r["eligible_days"] < v["min_eligible_per_week"]]
    if gaps:
        return {**out, "outcome": "inconclusive", "reason": f"coverage_gap_in_weeks:{gaps}"}
    if all(r["departure_share"] >= v["persist_fraction"] for r in rows):
        return {**out, "outcome": "support", "reason": "departure_persists_in_every_complete_week"}
    if rows[-1]["departure_share"] <= v["return_fraction"]:
        return {**out, "outcome": "contradict", "reason": "within_reference_in_the_last_complete_week"}
    return {**out, "outcome": "inconclusive", "reason": "departure_varies_between_weeks"}


def _season(data, v):
    dirs = {(s["key"], s["direction"]) for s in data["sustained"]}
    ids_ = sorted({data["change_id"], data["baseline_id"], *(f["id"] for f in data["season"])})
    hits, rows = 0, []
    for f in data["season"]:
        same = []
        for key, direction in sorted(dirs):
            iv, y = data["intervals"].get(key), (f["values"] or {}).get(key)
            if iv is None or y is None:
                continue
            got = "lower" if y < iv["low"] else "higher" if y > iv["high"] else "within"
            if got == direction:
                same.append(key)
        hits += bool(same)
        rows.append({"id": f["id"], "same_direction_keys": same})
    share = round(hits / len(rows), 4) if rows else None
    out = {"measures": {"season_days": len(rows), "same_direction_days": hits, "recurrence_share": share,
                        "directions": sorted(f"{k}:{d}" for k, d in dirs)}, "input_ids": ids_}
    if not dirs:
        return {**out, "outcome": "inconclusive", "reason": "no_sustained_direction_to_compare"}
    if share >= v["recurrence_fraction"]:
        return {**out, "outcome": "contradict", "reason": "same_direction_departure_in_the_same_season"}
    if share <= v["novel_fraction"]:
        return {**out, "outcome": "support", "reason": "no_same_direction_departure_in_the_same_season"}
    return {**out, "outcome": "inconclusive", "reason": "partial_recurrence_in_the_same_season"}


def _health(data, v):
    start, end = data["interval"]
    ids_ = sorted(s["id"] for s in data["statuses"])
    rows, interrupted, fully_ok = [], [], True
    for ch in data["channels"]:
        mine = sorted((s for s in data["statuses"] if s["channel_id"] == ch), key=lambda s: s["start"])
        bad = [s["id"] for s in mine if s["state"] != "ok"]
        covered, t = dt.timedelta(0), start
        for s in mine:
            a, b = max(s["start"], t), min(s["end"], end)
            if b > a:
                covered += b - a
                t = b
        share = round(covered / (end - start), 4) if end > start else None
        rows.append({"channel_id": ch, "records": len(mine), "not_ok": len(bad), "covered_share": share})
        interrupted += bad
        fully_ok = fully_ok and not bad and share == 1.0
    out = {"measures": {"channels": rows, "dimension": "communication"}, "input_ids": ids_}
    if interrupted:
        return {**out, "outcome": "support", "reason": "communication_interruption_recorded"}
    if fully_ok:
        return {**out, "outcome": "contradict", "reason": "uninterrupted_communication_recorded"}
    return {**out, "outcome": "inconclusive", "reason": "communication_records_incomplete"}


def _cross(data, v):
    ref_days = set(data["reference_days"])
    dep_days = {d["day"] for d in data["change_days"] if d["class"] == "departure"}
    r = v["concurrent_ratio"]
    rows, ids_ = [], {data["change_id"], data["baseline_id"]}
    for ch in data["channels"]:
        obs = [o for o in data["observations"] if o["channel_id"] == ch]
        ids_ |= {o["id"] for o in obs if o["day"] in ref_days | dep_days}
        ref = sum(1 for o in obs if o["day"] in ref_days) / len(ref_days) if ref_days else None
        dep = sum(1 for o in obs if o["day"] in dep_days) / len(dep_days) if dep_days else None
        ratio = None if not ref or dep is None else round(dep / ref, 4)
        moved = None if ratio is None else "lower" if ratio < r else "higher" if ratio > 1 / r else "unchanged"
        rows.append({"channel_id": ch, "reference_rate": ref, "departure_rate": dep, "ratio": ratio, "change": moved})
    out = {"measures": {"channels": rows, "reference_days": len(ref_days), "departure_days": len(dep_days),
                        "independence": data["channel_independence"]},
           "input_ids": sorted(ids_ | set(data["channel_independence"].values()) - {None})}
    moves = {x["change"] for x in rows}
    if None in moves or not dep_days:
        return {**out, "outcome": "inconclusive", "reason": "rates_not_computable"}
    if moves == {"unchanged"}:
        return {**out, "outcome": "inconclusive", "reason": "no_channel_level_change"}
    if len(moves) == 1:
        if data["channel_independence"] and all(data["channel_independence"].values()):
            return {**out, "outcome": "contradict", "reason": "concurrent_change_across_verified_independent_channels"}
        return {**out, "outcome": "inconclusive", "reason": "concurrent_change_but_channel_independence_not_verified"}
    return {**out, "outcome": "inconclusive", "reason": "change_confined_to_some_channels"}
