"""Comparing what the engines concluded in two stores (Phase 7D).

A projection keeps, for every derived object of one household, the semantic content of its
latest version. It drops what is about the run rather than the conclusion: journal positions,
journal and computation times, triggers, version numbers inside ids, origin. Two stores that
reached the same conclusions from the same evidence give equal projections, however many
revision passes each took.
"""
from __future__ import annotations

import json
import re

from ..store import schema as S

RUN_PROPS = {"id", "version", "recorded_at_utc", "known_by_utc", "knowledge_seq", "computed_at_utc", "trigger",
             "origin", "stale", "stale_reason", "release_seq", "labels", "label", "event_id", "change_id"}
_VER = re.compile(r"@\d+")
# The knowledge time of a conclusion: a later cutoff with the same content is a re-statement at a
# later time, not a different conclusion. Reported apart from semantic changes, never hidden.
TIME_FIELDS = {"cutoff_utc"}


def _norm(v):
    if isinstance(v, str):
        if v[:1] in "{[":
            try:
                return _norm(json.loads(v))
            except ValueError:
                pass
        return _VER.sub("", v)
    if isinstance(v, list):
        return [_norm(x) for x in v]
    if isinstance(v, dict):
        return {k: _norm(x) for k, x in v.items() if k not in RUN_PROPS}
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def projection(store, grant, scope_id: str) -> dict[str, dict]:
    """'Label|logical_id' -> semantic content of the latest version, for derived objects."""
    latest: dict[str, dict] = {}
    for label, spec in S.LABELS.items():
        if "Derived" not in getattr(spec, "supers", ()):
            continue
        try:
            rows = store.select(grant, label, [("scope_id", "=", scope_id)], scope_ids=[scope_id])
        except Exception:                      # a label without scope_id is not household content
            continue
        for r in rows:
            k = f"{label}|{r['logical_id']}"
            if k not in latest or r["version"] > latest[k]["version"]:
                latest[k] = r
    return {k: {p: _norm(v) for p, v in sorted(r.items()) if p not in RUN_PROPS and v is not None}
            for k, r in sorted(latest.items())}


def diff(a: dict[str, dict], b: dict[str, dict]) -> dict:
    """Objects only in a, only in b, and changed fields (a value -> b value)."""
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    changed = {}
    for k in sorted(set(a) & set(b)):
        fields = {f: {"actual": a[k].get(f), "hypothetical": b[k].get(f)}
                  for f in sorted(set(a[k]) | set(b[k])) if a[k].get(f) != b[k].get(f)}
        if fields:
            changed[k] = fields
    zero = lambda: {"only_actual": 0, "only_hypothetical": 0, "changed": 0, "changed_knowledge_time_only": 0}
    by_label: dict[str, dict] = {}
    for k in only_a:
        by_label.setdefault(k.split("|")[0], zero())["only_actual"] += 1
    for k in only_b:
        by_label.setdefault(k.split("|")[0], zero())["only_hypothetical"] += 1
    time_only = sorted(k for k, f in changed.items() if set(f) <= TIME_FIELDS)
    for k in changed:
        by_label.setdefault(k.split("|")[0], zero())["changed_knowledge_time_only" if k in time_only else "changed"] += 1
    return {"only_actual": only_a, "only_hypothetical": only_b, "changed": changed, "by_label": by_label,
            "changed_knowledge_time_only": time_only,
            "semantically_identical": not (only_a or only_b or set(changed) - set(time_only)),
            "identical": not (only_a or only_b or changed)}
