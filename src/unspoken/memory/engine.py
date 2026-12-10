"""Temporal memory engine: coverage-aware period summaries, baselines and change records,
persisted as versioned graph nodes that rest on observability assessments.

Dependency chain, all `DEPENDS_ON` edges in the graph:

    Observation / CoverageWindow / DeviceStatus / Placement
        <- ObservationAssessment          (one per space and day, Phase 2 engine)
        <- Feature                        (period summary, one per day of a memory request)
        <- RoutineVersion stage=reference (eligible reference days)
        <- ChangeRecord                   (monitoring days against the reference)
        <- RoutineVersion stage=candidate (days of a sustained change only)
    RoutineVersion stage=approved  <- candidate version + a journalled approval request

Every object carries its cut-off (`cutoff`, the available-at axis), `known_by` (the recorded-at
axis) and its actual computation time (runtime metadata, outside the content). All reads go
through the Phase 2 engine and `View` with the engine's grant, so withdrawal and erasure apply.

A memory request is a journalled `request` of kind `memory`. The revision worker answers it
and keeps it current; recomputation is per affected day, and a new version is written only
for an object whose content changed. Unaffected days, other constructs and other households
keep their versions.
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass

from ..contracts import ids, timebase
from ..contracts.errors import ContractError
from ..contracts.jsonio import canon_value, content_hash
from ..governance.gateway import Grant
from ..observability.engine import Engine as ObsEngine
from ..observability.engine import WindowRequest
from ..store.base import Store
from ..store.ops import EdgeOp, NodeOp
from ..store.view import View
from . import logic as L

U = "_utc"
DAY = dt.timedelta(days=1)
# Content that makes two versions of a memory object the same object. Dependencies are named by
# version id, so an object whose inputs were revised is itself revised: its chain stays exact.
SEMANTIC = {
    "Feature": ("completeness", "eligible", "values", "verified_seconds", "missing", "unusable", "reasons",
                "supporting_ids", "disputed_ids", "assessment_ids"),
    "RoutineVersion": ("status", "stage", "method", "intervals", "support_days", "source_ids", "eligible_ids",
                       "excluded", "attribution", "approved_from", "activation", "inactive_reason"),
    "ChangeRecord": ("status", "reasons", "days", "sustained", "alternative_explanations", "baseline_id",
                     "summary_ids", "candidate_id", "comparison"),
}
JSON_PROPS = ("values", "missing", "unusable", "intervals", "excluded", "days", "sustained", "params")


def _roles(label: str, content: dict) -> dict[str, list[str]]:
    """Typed evidence roles of a memory object (Phase 4, provisional). Every target is also a
    DEPENDS_ON target or a version the object names; roles add meaning, not dependencies."""
    if label == "Feature":
        return {"SUMMARISES": content.get("assessment_ids") or []}
    if label == "RoutineVersion":
        out = {"BASELINE_FROM": content.get("eligible_ids") or [],
               "EXCLUDED": [x[0] for x in (content.get("excluded") or [])]}
        if content.get("approved_from"):
            out["APPROVED_FROM"] = [content["approved_from"]]
        if content.get("approval_grant_id"):
            out["AUTHORISED_BY"] = [content["approval_grant_id"]]    # who was authorised to approve
        return out
    if label == "ChangeRecord":
        return {"CONTEXT_FOR": content.get("context_ids") or [],     # Phase 5: cited context, typed
                "COMPARED_AGAINST": [content["baseline_id"]] if content.get("baseline_id") else [],
                "MONITORED": content.get("summary_ids") or []}
    return {}


def _utc(v) -> dt.datetime:
    return v if isinstance(v, dt.datetime) else timebase.parse("utc", v, "time")


@dataclass(frozen=True)
class MemoryRequest:
    id: str                    # the MonitorRequest version id
    logical_id: str
    scope_id: str
    property: str
    spaces: tuple[str, ...]
    construct: str
    attribution: str
    ref: tuple[dt.datetime, dt.datetime]
    mon: tuple[dt.datetime, dt.datetime]
    first_cutoff: dt.datetime
    rule_version: str
    known_by: dt.datetime

    @classmethod
    def of(cls, node: dict) -> "MemoryRequest":
        r = cls(node["id"], node["logical_id"], node["scope_id"], node["property"], tuple(sorted(node["spaces"])),
                node["construct"], node["attribution"], (node["window_start" + U], node["window_end" + U]),
                (node["monitor_start" + U], node["monitor_end" + U]), node["first_cutoff" + U],
                node["rule_version"], node["recorded_at_utc"])
        r.check()
        return r

    def check(self) -> None:
        if self.rule_version != L.RULE_VERSION:
            raise ContractError("unknown_rule_version", self.rule_version)
        for t in (*self.ref, *self.mon):
            if (t.hour, t.minute, t.second, t.microsecond) != (0, 0, 0, 0):
                raise ContractError("bad_window", "memory periods are whole UTC days")
        if not (self.ref[0] < self.ref[1] <= self.mon[0] < self.mon[1]):
            raise ContractError("bad_window", "reference days must precede monitoring days")

    def days(self, which: str) -> list[dt.datetime]:
        a, b = self.ref if which == "reference" else self.mon
        out, d = [], a
        while d < b:
            out.append(d)
            d += DAY
        return out

    def oid(self, kind: str, *parts) -> str:
        ns, rel = ids.release_of(self.scope_id)
        return ids.make(ns, rel, kind, content_hash([self.logical_id, *[canon_value(p) for p in parts]])[:32])


class MemoryEngine:
    def __init__(self, store: Store, obs: ObsEngine, read_grant: Grant, write_grant: Grant) -> None:
        self.store, self.obs, self._r, self._w = store, obs, read_grant, write_grant

    # ------------------------------------------------------------------ one day
    def day(self, req: MemoryRequest, day: dt.datetime, cutoff, known_by, seq: int | None = None
            ) -> tuple[dict, list[dict]]:
        """The summary of one day and the observability answers it rests on (not yet written)."""
        start, end = day, day + DAY
        per_space, detections, answers = {}, {}, []
        view = View(self.store, self._r, known_by=known_by)
        for space in req.spaces:
            q = WindowRequest(req.scope_id, req.property, space, canon_value(start), canon_value(end),
                              canon_value(cutoff), known_by=canon_value(known_by), knowledge_seq=seq)
            a = self.obs.evaluate(q, self._r)
            answers.append(a)
            moved = self._relocated(view, req, space, start, end, cutoff)
            verified = [(_utc(x), _utc(y)) for x, y in a["counts"]["verified_subwindows"]]
            unusable, missing = [], []
            for seg in a["segments"]:
                s0, s1 = _utc(seg["start"]), _utc(seg["end"])
                if seg["capability"] == "verified_available":
                    continue
                if s0 >= cutoff:
                    missing.append((s0, s1, "not_yet_known"))
                elif seg["capability"] == "unavailable":
                    unusable.append((s0, s1, "unavailable"))
                elif moved and not seg.get("applicable_channels"):
                    missing.append((s0, s1, "device_relocation"))
                else:
                    missing.append((s0, s1, seg["capability"]))
            n = a["counts"]
            for kind in ("invalid", "declared_missing", "unusable"):
                if n.get(kind):                      # records that say the data here is not clean (G-01)
                    unusable.append((start, end, "records_" + kind))
            # G1-R11: a detection that meets an explicit negative at the same moment is disputed
            # (Phase 2 answers `unresolved`). Both records stay cited through the assessment; the
            # disputed detection is not an activity fact, and the day cannot be a baseline value.
            disputed = sorted({d for d, _ in n.get("conflicts", [])})
            if disputed:
                unusable.append((start, end, "conflicting_evidence"))
            per_space[space] = {"verified": verified, "unusable": unusable, "missing": missing,
                                "disputed": disputed}
            undisputed = [i for i in a["supporting_ids"] if i not in disputed]
            obs = self.store.get(self._r, undisputed, scope_ids=[req.scope_id]) if undisputed else {}
            detections[space] = [{"id": i, "at": o["event_start" + U]} for i, o in sorted(obs.items())]
        s = L.summarise_day(req.construct, list(req.spaces), start, end, per_space, detections)
        return s, answers

    def _relocated(self, view: View, req: MemoryRequest, space: str, start, end, cutoff) -> bool:
        """A channel of this property that served this space during the reference period is
        placed elsewhere during the day: the space lost its sensor, the routine did not change."""
        for c in view.channels(req.scope_id, as_of=canon_value(cutoff)):
            if c["detectable_property"] != req.property:
                continue
            before = view.placements(c["id"], as_of=canon_value(cutoff), event_from=canon_value(req.ref[0]),
                                     event_to=canon_value(req.ref[1]))
            now = view.placements(c["id"], as_of=canon_value(cutoff), event_from=canon_value(start),
                                  event_to=canon_value(end))
            if any(p["spatial_scope"] == space for p in before) and any(p["spatial_scope"] != space for p in now):
                return True
        return False

    # ------------------------------------------------------------------ writing
    def _latest(self, label: str, logical_id: str, scope_id: str) -> dict | None:
        rows = self.store.select(self._r, label, [("logical_id", "=", logical_id)], scope_ids=[scope_id])
        return max(rows, key=lambda r: r["version"]) if rows else None

    def _node(self, label: str, logical_id: str, req: MemoryRequest, content: dict, *, window, cutoff, known_by,
              deps: list[str], trigger: str, pending: dict[str, dict], seq: int) -> tuple[dict, list[NodeOp], list[EdgeOp]]:
        """Version `content` as `label` unless the latest stored (or pending in this batch)
        version already says the same. Returns the node that stands, plus what to write."""
        prev = pending.get(logical_id) or self._latest(label, logical_id, req.scope_id)
        props = {k: (json.dumps(v, sort_keys=True, default=canon_value) if k in JSON_PROPS else v)
                 for k, v in content.items()}
        if prev is not None and not prev.get("stale") and all(
                canon_value(prev.get(k)) == canon_value(props.get(k)) for k in SEMANTIC[label]):
            return prev, [], []
        if prev is not None and prev["cutoff" + U] > cutoff:
            raise ContractError("older_cutoff", "a later memory version cannot know less than an earlier one")
        version = 1 if prev is None else prev["version"] + 1
        nid = ids.node_id(logical_id, version)
        ns, rel = ids.release_of(req.scope_id)
        now = self.obs._clock()
        node = {"id": nid, "logical_id": logical_id, "version": version, "origin": self.store.mode,
                "dataset_id": ns, "release": rel, "recorded_at_utc": now, "computed_at_utc": now,
                "scope_id": req.scope_id, "scope_kind": "household", "request_id": req.id,
                "request_key": req.logical_id, "construct": req.construct, "property": req.property,
                "spaces": list(req.spaces), "spatial_scope": "+".join(req.spaces), "rule_version": L.RULE_VERSION,
                "trigger": trigger, "event_start_utc": window[0], "event_end_utc": window[1], "cutoff_utc": cutoff,
                "known_by_utc": known_by, "knowledge_seq": seq, **props}
        edges = [EdgeOp("DEPENDS_ON", nid, d) for d in sorted(set(deps))] + [EdgeOp("MEMORY_OF", nid, req.scope_id),
                                                                            EdgeOp("ANSWERS", nid, req.id)]
        edges += [EdgeOp(role, nid, t) for role, ts in _roles(label, content).items() for t in sorted(set(ts))]
        if prev is not None:
            edges.append(EdgeOp("SUPERSEDES", nid, prev["id"]))
        pending[logical_id] = node
        return node, [NodeOp(label, nid, node)], edges

    def _summary_dict(self, node: dict) -> dict:
        return {"id": node["id"], "eligible": node["eligible"], "completeness": node["completeness"],
                "values": json.loads(node["values"]), "reasons": list(node["reasons"]),
                "day": node["event_start" + U]}

    # ------------------------------------------------------------------ answering
    def compute(self, req: MemoryRequest, *, cutoff, known_by, trigger: str, days: list[dt.datetime] | None = None,
                seq: int | None = None) -> tuple[list[NodeOp], list[EdgeOp], dict]:
        """(Re)compute `days` (default: every day) and then the objects that rest on them.
        Returns the nodes and edges to write and a short account of what was decided."""
        nodes, edges, pending = [], [], {}
        written: list[str] = []
        # Knowledge horizon (OBS-R14): the change being processed, or the applied head for an
        # ad hoc computation (read first, so anything applied meanwhile counts as unread).
        seq = seq if seq is not None else self.store.applied_seq

        def keep(label, lid, content, **kw):
            node, n, e = self._node(label, lid, req, content, pending=pending, trigger=trigger, seq=seq, **kw)
            nodes.extend(n)
            edges.extend(e)
            written.extend(x.id for x in n)
            return node

        if req.attribution != "household":
            # Household sensors cannot say which resident acted (spec C03; observability A06).
            ref = keep("RoutineVersion", req.oid("mem_baseline", "reference"),
                       {"stage": "reference", "status": "attribution_unavailable", "method": "none", "intervals": {},
                        "support_days": 0, "source_ids": [], "eligible_ids": [], "excluded": [],
                        "attribution": req.attribution, "approved_from": None, "params": L.PARAMS},
                       window=req.ref, cutoff=cutoff, known_by=known_by, deps=[])
            keep("ChangeRecord", req.oid("mem_change"),
                 {"status": "not_assessable", "reasons": ["attribution_unavailable"], "days": [], "sustained": [],
                  "alternative_explanations": [], "cause": "not_assessed", "baseline_id": ref["id"],
                  "summary_ids": [], "candidate_id": None, "context_ids": [], "comparison": "reference"},
                 window=req.mon, cutoff=cutoff, known_by=known_by, deps=[ref["id"]])
            return nodes, edges, {"written": written}

        all_days = req.days("reference") + req.days("monitoring")
        todo = set(all_days if days is None else days)
        summaries: dict[dt.datetime, dict] = {}
        for d in all_days:
            lid = req.oid("mem_summary", d)
            if d not in todo:
                stored = self._latest("Feature", lid, req.scope_id)
                if stored is not None:
                    summaries[d] = stored
                    continue
            s, answers = self.day(req, d, cutoff, known_by, seq)
            a_ids = []
            for a in answers:
                batch, node = self.obs.batch_for(a, trigger=trigger, request_id=req.id)
                if batch is not None:
                    nodes.extend(batch.nodes)
                    edges.extend(batch.edges)
                    written.extend(n.id for n in batch.nodes)
                a_ids.append(node["id"])
            content = {**{k: s[k] for k in ("completeness", "eligible", "values", "verified_seconds", "missing",
                                            "unusable", "reasons", "supporting_ids", "disputed_ids")},
                       "assessment_ids": sorted(a_ids), "period_seconds": s["period_seconds"]}
            summaries[d] = keep("Feature", lid, content, window=(d, d + DAY), cutoff=cutoff, known_by=known_by,
                                deps=a_ids)
        ref_s = [self._summary_dict(summaries[d]) for d in req.days("reference")]
        mon_s = [self._summary_dict(summaries[d]) for d in req.days("monitoring")]
        b = L.baseline(ref_s, stage="reference", attribution="household")
        ref = keep("RoutineVersion", req.oid("mem_baseline", "reference"),
                   {**{k: b[k] for k in ("stage", "status", "method", "intervals", "support_days", "source_ids",
                                         "eligible_ids", "excluded", "attribution", "params")}, "approved_from": None},
                   window=req.ref, cutoff=cutoff, known_by=known_by, deps=b["source_ids"])
        context = self._context(req, cutoff, known_by)
        ch = L.change(mon_s, b, context)
        cand_id = None
        if ch["status"] == "observed_pattern_change":
            cb = L.baseline(L.candidate_days(ch, mon_s), stage="candidate", attribution="household")
            cand = keep("RoutineVersion", req.oid("mem_baseline", "candidate"),
                        {**{k: cb[k] for k in ("stage", "status", "method", "intervals", "support_days", "source_ids",
                                               "eligible_ids", "excluded", "attribution", "params")},
                         "approved_from": None},
                        window=req.mon, cutoff=cutoff, known_by=known_by, deps=cb["source_ids"])
            cand_id = cand["id"]
        keep("ChangeRecord", req.oid("mem_change"),
             {**{k: ch[k] for k in ("status", "reasons", "days", "sustained", "alternative_explanations", "cause")},
              "baseline_id": ref["id"], "summary_ids": [s["id"] for s in mon_s], "candidate_id": cand_id,
              "context_ids": [c["id"] for c in context], "comparison": "reference"},
             window=req.mon, cutoff=cutoff, known_by=known_by,
             deps=[ref["id"]] + [s["id"] for s in mon_s] + [c["id"] for c in context])
        # Baseline policy: the reference comparison above always continues (long-term change
        # tracking). An approved baseline is the comparison baseline only while it is active and
        # still rests on the current candidate version; a revised candidate deactivates it and is
        # never approved automatically.
        appr = self._latest("RoutineVersion", req.oid("mem_baseline", "approved"), req.scope_id)
        if appr is not None:
            # The approval side was known no earlier than the approval itself.
            cutoff, known_by = max(cutoff, appr["cutoff" + U]), max(known_by, appr["known_by_utc"])
        if appr is not None and appr.get("activation", "active") == "active" and appr["approved_from"] != cand_id:
            body = {k: json.loads(appr[k]) if k in JSON_PROPS else appr[k]
                    for k in ("method", "intervals", "support_days", "source_ids", "eligible_ids", "excluded",
                              "attribution", "params", "approved_from", "approval_id", "status", "stage")}
            appr = keep("RoutineVersion", appr["logical_id"],
                        {**body, "activation": "inactive", "inactive_reason": "candidate_revised"},
                        window=(appr["event_start" + U], appr["event_end" + U]), cutoff=cutoff, known_by=known_by,
                        deps=[appr["approved_from"]] + ([cand_id] if cand_id else []))
        if appr is not None:
            self._compare_approved(req, appr, mon_s, context, keep, cutoff=cutoff, known_by=known_by)
        return nodes, edges, {"written": written, "change": ch["status"]}

    def _compare_approved(self, req: MemoryRequest, appr: dict, mon_s: list[dict], context: list[dict], keep, *,
                          cutoff, known_by) -> dict:
        """The comparison against the approved baseline: descriptive, like the reference one;
        not assessable while that baseline is inactive."""
        if appr.get("activation", "active") != "active":
            ch = {"status": "not_assessable", "reasons": ["approved_baseline_inactive"], "days": [], "sustained": [],
                  "alternative_explanations": [], "cause": "not_assessed"}
        else:
            ch = L.change(mon_s, {"status": appr["status"], "intervals": json.loads(appr["intervals"])
                                  if isinstance(appr["intervals"], str) else appr["intervals"]}, context)
        return keep("ChangeRecord", req.oid("mem_change", "approved"),
                    {**{k: ch[k] for k in ("status", "reasons", "days", "sustained", "alternative_explanations",
                                           "cause")},
                     "baseline_id": appr["id"], "summary_ids": [s["id"] for s in mon_s], "candidate_id": None,
                     "context_ids": [c["id"] for c in context], "comparison": "approved"},
                    window=req.mon, cutoff=cutoff, known_by=known_by,
                    deps=[appr["id"]] + [s["id"] for s in mon_s] + [c["id"] for c in context])

    def _context(self, req: MemoryRequest, cutoff, known_by) -> list[dict]:
        view = View(self.store, self._r, known_by=known_by)
        rows = view.context(req.scope_id, as_of=canon_value(cutoff))
        return [c for c in rows if c["predicate"] == "household_composition"
                and c["valid_from" + U] < req.mon[1]]

    def approve(self, req: MemoryRequest, approval: dict, *, trigger: str, seq: int | None = None
                ) -> tuple[list[NodeOp], list[EdgeOp], dict]:
        """An approved baseline from exactly the named candidate version, or nothing."""
        target = approval["target_key"]
        version = approval["target_version"]
        node = self.store.get(self._r, [ids.node_id(target, version)], scope_ids=[req.scope_id]).get(
            ids.node_id(target, version))
        latest = self._latest("RoutineVersion", target, req.scope_id)
        if node is None or node.get("stage") != "candidate" or node.get("status") != "established" \
                or latest is None or latest["id"] != node["id"] or latest.get("stale"):
            return [], [], {"refused": "approval_target_invalid"}
        if approval.get("approver_role") == "system":
            # The system that produced the candidate cannot approve it.
            return [], [], {"refused": "approval_by_producer"}
        # Synthetic authority (Phase 5, owner ruling): the approver must hold approve_baseline for
        # this household, effective when the approval was made, and not revoked as known then.
        from ..care.authority import authorise
        grants = self.store.select(self._r, "ConsentGrant", [("scope_id", "=", req.scope_id)],
                                   scope_ids=[req.scope_id])
        grant, why = authorise(grants, actor_id=approval.get("approver_id") or "", operation="approve_baseline",
                               scope_id=req.scope_id, at=approval["available_at" + U],
                               known_at=approval["available_at" + U])
        if grant is None:
            return [], [], {"refused": "approver_not_authorised:" + why}
        if target in self._pending(req.scope_id):
            # A change that can revise this candidate is still open (pending, in flight or parked):
            # the version named may already be out of date, so it cannot be activated now.
            return [], [], {"refused": "approval_target_pending"}
        pending: dict = {}
        cutoff = max(node["cutoff" + U], approval["available_at" + U])
        known_by = max(node["known_by_utc"], approval["recorded_at_utc"])
        content = {k: json.loads(node[k]) if k in JSON_PROPS else node[k]
                   for k in ("method", "intervals", "support_days", "source_ids", "eligible_ids", "excluded",
                             "attribution", "params")}
        seq = max(node["knowledge_seq"], seq if seq is not None else self.store.applied_seq)
        # The approved baseline is the activation record: versioned, naming the exact candidate
        # version and the journalled approval.
        out, n, e = self._node("RoutineVersion", req.oid("mem_baseline", "approved"), req,
                               {**content, "stage": "approved", "status": "established", "approved_from": node["id"],
                                "approval_id": approval["id"], "activation": "active", "inactive_reason": None,
                                "approval_grant_id": grant["id"]},
                               window=(node["event_start" + U], node["event_end" + U]), cutoff=cutoff,
                               known_by=known_by, deps=[node["id"]], trigger=trigger, pending=pending, seq=seq)
        e.append(EdgeOp("ANSWERS", out["id"], approval["id"]))
        nodes, edges = list(n), list(e)

        def keep(label, lid, content, **kw):
            got, n2, e2 = self._node(label, lid, req, content, pending=pending, trigger=trigger, seq=seq, **kw)
            nodes.extend(n2)
            edges.extend(e2)
            return got
        mon_s = [self._summary_dict(s) for s in (self._latest("Feature", req.oid("mem_summary", d), req.scope_id)
                                                 for d in req.days("monitoring")) if s is not None]
        self._compare_approved(req, out, mon_s, self._context(req, cutoff, known_by), keep,
                               cutoff=cutoff, known_by=known_by)
        return nodes, edges, {"written": [x.id for x in nodes]}

    # ------------------------------------------------------------------ reading
    def objects(self, grant: Grant, req_logical_id: str, scope_id: str, *, as_of=None) -> dict[str, dict]:
        """The memory of one request as it stood for cut-offs up to `as_of` (default: newest),
        read with the caller's grant. Stale or pending objects are marked, never served as
        current; historical reads report today's standing separately (closure A3)."""
        out = {}
        pend = self._pending(scope_id)
        for label in ("Feature", "RoutineVersion", "ChangeRecord"):
            rows = self.store.select(grant, label, [("request_key", "=", req_logical_id)], scope_ids=[scope_id])
            by: dict[str, list] = {}
            for r in rows:
                by.setdefault(r["logical_id"], []).append(r)
            for lid, vs in by.items():
                vs.sort(key=lambda r: r["version"])
                newest = vs[-1]
                pick = vs if as_of is None else [r for r in vs if r["cutoff" + U] <= _utc(as_of)]
                if not pick:
                    continue
                r = pick[-1]
                today = ("superseded" if r["version"] < newest["version"] else "stale" if r.get("stale")
                         else "pending_revision" if lid in pend else "current")
                body = {k: (json.loads(r[k]) if k in JSON_PROPS and r.get(k) is not None else r.get(k))
                        for k in SEMANTIC[label] + ("cause", "params", "approval_id", "context_ids", "period_seconds")
                        if k in r}
                head = {"label": label, "id": r["id"], "version": r["version"], "stage": r.get("stage"),
                        "cutoff": canon_value(r["cutoff" + U]),
                        "window": [canon_value(r["event_start" + U]), canon_value(r["event_end" + U])],
                        "rule_version": r["rule_version"]}
                if as_of is not None:
                    out[lid] = {**head, **body, "historical": True, "current_freshness": today}
                elif today == "current":
                    out[lid] = {**head, **body, "freshness": "current"}
                else:
                    out[lid] = {**head, "freshness": today, "withheld_values": body}
        return out

    def _pending(self, scope_id: str) -> set[str]:
        from ..governance.gateway import AccessDenied
        from ..observability.watch import Match, change_seq, open_changes
        rows = self.store.select(self._r, "Feature", [("scope_id", "=", scope_id)], scope_ids=[scope_id])
        hit: set[str] = set()
        for c in open_changes(self.store, self._r):
            try:
                m = Match(self.store, self._r, c["subject_id"])
            except AccessDenied:
                continue
            for r in rows:
                seq = change_seq(c["id"])
                if seq is not None and r.get("knowledge_seq") is not None and seq <= r["knowledge_seq"] and (
                        m.node.get("available_at" + U) is None or m.node["available_at" + U] <= r["cutoff" + U]):
                    continue
                if m.hits(r, spaces_of=lambda r: set(r["spaces"])):
                    hit.add(r["logical_id"])
        # Whatever rests on a pending summary is pending too: follow the graph.
        ids_ = [r["id"] for r in rows if r["logical_id"] in hit]
        for d in self.store.dependents(ids_):
            hit.add(d.split("@")[0])
        return hit
