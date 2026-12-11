"""Same-subject retrieval of comparable earlier episodes (C03, Phase 7E).

Given one change record, the household's own earlier change records of the same construct,
property and spaces are retrieved and compared key by key. The comparison is exact: a
(key, direction) pair is shared or it is not. There are no similarity scores and no thresholds.

Rules:
- Same subject only. The household of the change is the only one read. The grant must cover it,
  and another household's change is refused. No record of another person or household is joined,
  so there is no cross-person matching.
- Knowledge horizon. An earlier record is used only if its journal position (`knowledge_seq`)
  is at or before the current change's, and only its latest version as of then.
- Earlier means the whole earlier monitoring period ended by the start of the current one.
- An earlier record that is not an observed pattern change is reported with its status. It is
  never treated as evidence that nothing happened then: `not_assessable` periods stay unknown.
- The result is descriptive. It names no cause and predicts nothing.
"""
from __future__ import annotations

import json

from ..governance.gateway import Grant

RULE = "episodes/0.1-synthetic"
STATEMENT = ("descriptive comparison with the same household's own earlier change records; "
             "not a prediction, not a cause, not a clinical finding")
U = "_utc"


def _pairs(rec: dict) -> set[tuple[str, str]]:
    s = rec["sustained"]
    s = json.loads(s) if isinstance(s, str) else (s or [])
    return {(x["key"], x["direction"]) for x in s}


def comparable_episodes(store, grant: Grant, scope_id: str, change_id: str) -> dict:
    cur = store.get(grant, [change_id], scope_ids=[scope_id]).get(change_id)
    if cur is None or cur.get("label") != "ChangeRecord" or cur.get("scope_id") != scope_id:
        raise LookupError(f"no change record {change_id} in this household")
    horizon = cur["knowledge_seq"]
    start = cur["event_start" + U]
    rows = store.select(grant, "ChangeRecord", [("scope_id", "=", scope_id)], scope_ids=[scope_id])
    latest: dict[str, dict] = {}
    for r in rows:
        if r["logical_id"] == cur["logical_id"] or r["knowledge_seq"] > horizon:
            continue
        if any(r[k] != cur[k] for k in ("construct", "property", "spatial_scope")) or \
                sorted(r["spaces"]) != sorted(cur["spaces"]):
            continue
        if r["event_end" + U] > start:
            continue
        if r["logical_id"] not in latest or r["version"] > latest[r["logical_id"]]["version"]:
            latest[r["logical_id"]] = r
    mine = _pairs(cur)
    episodes, other = [], []
    for r in sorted(latest.values(), key=lambda r: (r["event_start" + U], r["id"])):
        if r["status"] != "observed_pattern_change":
            other.append({"id": r["id"], "status": r["status"], "reasons": r["reasons"],
                          "period": [str(r["event_start" + U]), str(r["event_end" + U])],
                          "meaning": "earlier period without an observed pattern change; "
                                     "not_assessable periods stay unknown"})
            continue
        theirs = _pairs(r)
        shared = sorted(mine & theirs)
        match = "same_pattern" if theirs == mine else "partial" if shared else "different"
        episodes.append({"id": r["id"], "period": [str(r["event_start" + U]), str(r["event_end" + U])],
                         "match": match, "shared": [list(p) for p in shared],
                         "only_current": [list(p) for p in sorted(mine - theirs)],
                         "only_earlier": [list(p) for p in sorted(theirs - mine)],
                         "baseline_id": r["baseline_id"]})
    return {"rule": RULE, "statement": STATEMENT, "subject": scope_id, "change_id": change_id,
            "current_pattern": [list(p) for p in sorted(mine)], "knowledge_horizon": {"knowledge_seq": horizon},
            "comparable_episodes": episodes, "earlier_without_pattern_change": other,
            "status": ("comparable_episodes_found" if any(e["match"] != "different" for e in episodes)
                       else "no_comparable_episode_in_recorded_history")}
