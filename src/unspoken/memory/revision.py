"""Memory revision: the part of a change that concerns temporal memory.

Plugged into the Phase 2 revision worker (`observability.revision.Reviser(extensions=...)`),
so one durable change is completed once, in one transaction, for both kinds of derived state.

Which memory objects a change reaches:
- the day summaries (`Feature`) that `watch.Match` matches: same household, overlapping day,
  property of the fact's channel, one of the summary's spaces (or any space for a placement),
  or a `DEPENDS_ON` path to the fact or the version it corrects;
- then, through the graph, what rests on those summaries: the baselines and change record of
  the same request. Nothing else is recomputed, and an object whose content is unchanged gets
  no new version.

Each change is computed at cut-off max(stored cut-off, the fact's available_at) and reads only
what had been recorded when the change arrived (`known_by`), as in Phase 2: the result depends
on the journal, not on when the worker ran.
"""
from __future__ import annotations

from ..governance.gateway import Grant
from ..store.base import Store
from ..observability.watch import Match, change_seq, latest
from .engine import MemoryEngine, MemoryRequest

U = "_utc"


class MemoryHandler:
    def __init__(self, store: Store, memory: MemoryEngine, read_grant: Grant) -> None:
        self.store, self.memory, self._r = store, memory, read_grant

    def _requests(self, scope: str, known_by) -> dict[str, dict]:
        where = [("scope_id", "=", scope)] + ([("recorded_at_utc", "<=", known_by)] if known_by else [])
        return {r["logical_id"]: r for r in latest(self.store.select(self._r, "MonitorRequest", where,
                                                                     scope_ids=[scope]))}

    def owns(self, assessment: dict, requests: dict[str, dict]) -> bool:
        """An observability answer made for a memory request is revised with its day summary."""
        rid = (assessment.get("request_id") or "").split("@")[0]
        return requests.get(rid, {}).get("request_kind") == "memory"

    def revise(self, change: dict, m: Match) -> tuple[list, list, dict]:
        if m.scope is None:
            return [], [], {}
        reqs = self._requests(m.scope, m.known_by)
        rows = latest(self.store.select(self._r, "Feature", [("scope_id", "=", m.scope)], scope_ids=[m.scope]))
        by_req: dict[str, list[dict]] = {}
        for r in rows:
            q = reqs.get(r["request_key"])
            if q is None or q["state"] != "active":
                continue                              # retired or erased: history kept, not revised
            if m.hits(r, spaces_of=lambda r: set(r["spaces"])):
                by_req.setdefault(r["request_key"], []).append(r)
        nodes, edges, log = [], [], {}
        known = m.node.get("available_at" + U)
        for lid in sorted(by_req):
            hit = by_req[lid]
            req = MemoryRequest.of(reqs[lid])
            stored = [r for r in rows if r["request_key"] == lid]
            cutoff = max([r["cutoff" + U] for r in stored] + ([known] if known else []))
            kb = max(x for x in [r.get("known_by_utc") for r in stored] + [m.known_by] if x is not None)
            n, e, acc = self.memory.compute(req, cutoff=cutoff, known_by=kb,
                                            trigger=f"change:{change['kind']}:{change['subject_id']}",
                                            days=[r["event_start" + U] for r in hit],
                                            seq=max(x for x in [r.get("knowledge_seq") for r in stored]
                                                    + [change_seq(change["id"])] if x is not None))
            nodes += n
            edges += e
            log[lid] = {"days": sorted(r["logical_id"] for r in hit), "written": acc["written"]}
        return nodes, edges, log

    def request(self, change: dict, node: dict) -> tuple[list, list, dict] | None:
        """A memory request is answered in full; an approval makes an approved baseline."""
        kind = node.get("request_kind")
        if kind == "memory":
            if node["state"] != "active" or node["version"] != 1:
                return [], [], {"request": node["state"]}
            req = MemoryRequest.of(node)
            n, e, acc = self.memory.compute(req, cutoff=req.first_cutoff, known_by=req.known_by,
                                            trigger=f"change:request:{node['id']}", seq=change_seq(change["id"]))
            return n, e, {"request": "answered", **acc}
        if kind == "baseline_approval":
            target = node["target_key"]
            owner = self.store.select(self._r, "RoutineVersion", [("logical_id", "=", target)], scope_ids=None)
            if not owner:
                return [], [], {"refused": "approval_target_invalid"}
            if any(o["scope_id"] != node["scope_id"] for o in owner):
                # An approval names its subject; it cannot activate another household's baseline.
                return [], [], {"refused": "approval_scope_mismatch"}
            reqs = self._requests(node["scope_id"], node["recorded_at_utc"])
            q = reqs.get(owner[0]["request_key"])
            if q is None or q["state"] != "active":
                return [], [], {"refused": "approval_target_invalid"}
            return self.memory.approve(MemoryRequest.of(q), node, trigger=f"change:request:{node['id']}",
                                       seq=change_seq(change["id"]))
        return None
