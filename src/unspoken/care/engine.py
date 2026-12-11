"""Care decision engine (C05) and decision revision (C06). Synthetic development only.

A **care request** (`MonitorRequest`, request_kind `care_decision`) names a policy and the
monitoring requests it reads (observation questions and temporal-memory requests). Its answer is a
`DecisionVersion`: the action classes the policy recommends at one knowledge cut-off, each with
its basis (exact input versions), plus ABSTAIN reasons, limitations and the placement basis.

Revision reuses the Phase 2/3 machinery: the decision is recomputed in the same worker pass
(and the same transaction) that wrote a new version of one of its inputs (`after`), or when a
placement verification arrives. A recomputation that says the same writes nothing.

Care cases are (episode, action class); each opens, reopens, is superseded or is acted on as
`CareCase` versions (see `lifecycle`). Notifications are `Notification` versions in a sandbox.

Engineering choices recorded for review (not care policy):
- A newer decision that still recommends a class keeps that class's open case (a
  `decision_revised` version); a case is SUPERSEDED (L8) only when the newer decision no longer
  recommends its class. An open URGENT_VERIFY is never superseded that way: it stays open and
  records that the decision changed (I2).
- A closed (RESOLVED/UNRESOLVED) case is REOPENED (L7) when a newer decision recommends its class
  on a basis that includes exact input versions the case had not relied on and that entered the
  journal after the case's closure horizon (`lifecycle.reopen_evidence`; Gate 2 owner direction:
  journal position and version identity, not recorded or event time). The rule and the evidence
  versions are recorded on the reopening version.
- A permanently closed case (SUPERSEDED, CANCELLED_BY_POLICY, CANCELLED_ADMINISTRATIVELY) is never
  reopened; if a newer decision still recommends its class, a successor case opens (fail-safe).
- RECORD and ABSTAIN are recorded in the decision; they open no case and send nothing.
"""
from __future__ import annotations

import json

from ..contracts import enums as E
from ..contracts import ids
from ..contracts.jsonio import canon_value, content_hash
from ..governance.gateway import AccessDenied, Grant
from ..observability.requests import window_request
from ..observability.watch import latest
from ..store.base import Store
from ..store.ops import EdgeOp, NodeOp
from . import authority as A
from . import lifecycle as LC
from .policy import POLICIES, Policy, PolicyRefused, decide, resolve

U = "_utc"
DECISION_SEMANTIC = ("action_classes", "actions", "input_ids", "abstain_reasons", "limitations", "placement_basis",
                     "context_ids", "policy_hash")


def _max(*xs):
    xs = [x for x in xs if x is not None]
    return max(xs) if xs else None


class CareEngine:
    def __init__(self, store: Store, obs, read_grant: Grant, write_grant: Grant, memory=None) -> None:
        self.store, self.obs, self._r, self._w, self.memory = store, obs, read_grant, write_grant, memory

    # ------------------------------------------------------------------ store reads
    def _sel(self, label: str, scope: str, where=()) -> list[dict]:
        return self.store.select(self._r, label, [("scope_id", "=", scope), *where], scope_ids=[scope])

    def _latest(self, label: str, lid: str, scope: str, pending: dict) -> dict | None:
        if lid in pending:
            return pending[lid]
        rows = self._sel(label, scope, [("logical_id", "=", lid)])
        return max(rows, key=lambda r: r["version"]) if rows else None

    def care_requests(self, scope: str, known_by=None) -> list[dict]:
        where = [("recorded_at_utc", "<=", known_by)] if known_by is not None else []
        return [r for r in latest(self._sel("MonitorRequest", scope, where)) if r.get("request_kind") == "care_decision"]

    def grants(self, scope: str) -> list[dict]:
        return self._sel("ConsentGrant", scope)

    # ------------------------------------------------------------------ inputs
    def _inputs(self, req: dict, pending: dict[str, dict], known_by) -> tuple[list[dict], list[dict], list[str]]:
        """(policy inputs, the stored rows behind them, missing sources)."""
        ns, rel = ids.release_of(req["scope_id"])
        scope = req["scope_id"]
        where = [("recorded_at_utc", "<=", known_by)] if known_by is not None else []
        reqs = {r["logical_id"]: r for r in latest(self._sel("MonitorRequest", scope, where))}
        inputs, rows, missing = [], [], []
        for key in req["sources"]:
            src = reqs.get(ids.make(ns, rel, "request", key))
            if src is None or src["state"] != "active":
                missing.append(f"source_unavailable:{key}")
                continue
            if src["request_kind"] == "observation_assessment":
                rk = window_request(src).key
                cands = [p for p in pending.values() if p.get("_label") == "ObservationAssessment"
                         and p.get("request_key") == rk]
                stored = self._sel("ObservationAssessment", scope, [("request_key", "=", rk)])
                best = max(cands + stored, key=lambda r: r["version"], default=None)
                if best is None:
                    missing.append(f"source_unanswered:{key}")
                    continue
                rows.append(best)
                inputs.append({"kind": "observation_assessment", "id": best["id"], "property": best["property"],
                               "status": best["status"], "result": best["result"], "capability": best["capability"],
                               "supporting_ids": list(best.get("supporting_ids") or []),
                               "contradicting_ids": list(best.get("contradicting_ids") or []),
                               "coverage_basis_ids": list(best.get("coverage_basis_ids") or []),
                               "uncertainty_reasons": list(best.get("uncertainty_reasons") or []),
                               "context_ids": list(best.get("context_ids") or []),
                               "spaces": [best["spatial_scope"]], "window_end": best["event_end" + U],
                               "window_start": best["event_start" + U]})
            elif src["request_kind"] == "memory":
                stored = self._sel("ChangeRecord", scope, [("request_key", "=", src["logical_id"])])
                cands = [p for p in pending.values() if p.get("_label") == "ChangeRecord"
                         and p.get("request_key") == src["logical_id"]]
                by: dict[str, dict] = {}
                for r in stored + cands:
                    if r["logical_id"] not in by or r["version"] > by[r["logical_id"]]["version"]:
                        by[r["logical_id"]] = r
                if not by:
                    missing.append(f"source_unanswered:{key}")
                    continue
                for r in sorted(by.values(), key=lambda r: r["id"]):
                    reasons = json.loads(r["reasons"]) if isinstance(r.get("reasons"), str) else (r.get("reasons") or [])
                    if r["comparison"] == "approved" and "approved_baseline_inactive" in reasons:
                        continue                  # not the active comparison: cited by memory, not decided on
                    rows.append(r)
                    inputs.append({"kind": "change_record", "id": r["id"], "status": r["status"],
                                   "comparison": r["comparison"], "reasons": reasons,
                                   "context_ids": list(r.get("context_ids") or []), "spaces": list(r["spaces"]),
                                   "window_start": r["event_start" + U], "window_end": r["event_end" + U]})
            else:
                missing.append(f"source_kind_not_decidable:{key}")
        return inputs, rows, missing

    def _placements(self, scope: str, inputs: list[dict], *, cutoff, known_by) -> tuple[dict[str, str], list[str]]:
        """Placement id -> provenance status for the placements in the inputs' coverage basis.
        A verification counts if it was available by the decision's cut-off and recorded by its
        knowledge horizon; nothing later leaks into the decision."""
        ids_ = sorted({p for x in inputs for p in x.get("coverage_basis_ids", [])})
        nodes = self.store.get(self._r, ids_, scope_ids=None) if ids_ else {}
        pls = {i: n for i, n in nodes.items() if "extent" in n and "spatial_scope" in n}
        if not pls:
            return {}, []
        vers = [v for v in self._sel("PlacementVerification", scope) if v["recorded_at_utc"] <= known_by]
        grants = [g for g in self.grants(scope) if g["recorded_at_utc"] <= known_by]
        out, used = {}, []
        for x in inputs:
            for pid in x.get("coverage_basis_ids", []):
                if pid not in pls:
                    continue
                status, vid, _ = A.placement_status(pls[pid], vers, grants, at=x["window_end"], known_at=cutoff)
                if self.store.mode not in E.SYNTHETIC_MODES and status == "fixture_assumption":
                    status = "unverified"
                out[pid] = status
                if vid:
                    used.append(vid)
        return out, sorted(set(used))

    def _evidence_extras(self, pol: Policy, scope: str, inputs: list[dict], *, cutoff, known_by) -> list[str]:
        """Policy 0.3: attach to each input the authorised coverage findings of `coverage_impaired`
        for the channels behind it, and (memory inputs) the authorised, independently verified
        functional observations reporting a change in its interval. Read directly from the
        verifications and context facts, never from a hypothesis. Returns every record read."""
        if not (pol.coverage_verification or pol.functional_review):
            return []
        grants = [g for g in self.grants(scope) if g["recorded_at_utc"] <= known_by]
        read: list[str] = []
        if pol.coverage_verification:
            vers = [v for v in self._sel("CoverageVerification", scope) if v["recorded_at_utc"] <= known_by]
            read += [v["id"] for v in vers if v["available_at" + U] <= cutoff]
            pls = []
            for ch in self._sel("Channel", scope):
                pls += self.store.select(self._r, "Placement", [("channel_id", "=", ch["id"])], scope_ids=[scope])
            pls = [p for p in latest([p for p in pls if p["recorded_at_utc"] <= known_by])]
            for x in inputs:
                start, end = x["window_start"], x["window_end"]
                pairs = {(p["channel_id"], p["spatial_scope"]) for p in pls if p["spatial_scope"] in x["spaces"]
                         and p["valid_from" + U] < end and (p.get("valid_to" + U) is None or start < p["valid_to" + U])}
                imp = []
                for ch, sp in sorted(pairs):
                    st, vids, _ = A.coverage_status(ch, sp, start, end, vers, grants, known_at=cutoff)
                    if st == "impaired":
                        imp += vids
                if imp:
                    x["coverage_impaired_ids"] = sorted(set(imp))
        if pol.functional_review:
            facts = [f for f in latest([f for f in self._sel("ContextFact", scope, [("predicate", "=",
                                                                                         "functional_observation")])
                                        if f["recorded_at_utc"] <= known_by]) if f["available_at" + U] <= cutoff]
            read += [f["id"] for f in facts]
            for x in inputs:
                if x["kind"] != "change_record":
                    continue
                ok = []
                for f in facts:
                    if f["value_text"] != "present" or f["verification_state"] != "independently_verified":
                        continue
                    if not (f["valid_from" + U] < x["window_end"] and (f.get("valid_to" + U) is None
                                                                      or x["window_start"] < f["valid_to" + U])):
                        continue
                    g, _ = A.authorise(grants, actor_id=f.get("reported_by") or "", operation="record_functional_observation",
                                       scope_id=scope, at=f["available_at" + U], known_at=f["available_at" + U])
                    if g is not None:
                        ok.append(f["id"])
                if ok:
                    x["functional_ids"] = sorted(ok)
        return sorted(set(read))

    def policy_requests(self, scope: str, flag: str, known_by) -> list[dict]:
        """Active care requests of the household whose policy has `flag` set."""
        out = []
        for req in self.care_requests(scope, known_by):
            if req["state"] != "active":
                continue
            try:
                pol = resolve(req["policy_id"], req["policy_version"], self.store.mode)
            except PolicyRefused:
                continue
            if getattr(pol, flag):
                out.append(req)
        return out

    def after_evidence(self, node: dict, flag: str, *, seq: int, trigger: str) -> tuple[list, list, dict]:
        """A coverage verification (or a functional observation) changes only the decisions whose
        policy reads it; a decision whose content does not change writes nothing."""
        scope = node["scope_id"]
        out_n, out_e, acc = [], [], {}
        for req in self.policy_requests(scope, flag, node["recorded_at_utc"]):
            prev = self._latest("DecisionVersion", self._oid(req, "decision"), scope, {})
            if prev is None:
                continue
            n, e, a = self.decide(req, cutoff=_max(prev["cutoff" + U], node["available_at" + U]),
                                  known_by=_max(prev["known_by_utc"], node["recorded_at_utc"]), seq=seq,
                                  trigger=trigger, pending={})
            out_n += n
            out_e += e
            acc[req["logical_id"]] = a
        return out_n, out_e, ({"care": acc} if acc else {})

    # ------------------------------------------------------------------ decide
    def decide(self, req: dict, *, cutoff, known_by, seq: int, trigger: str, pending: dict[str, dict]
               ) -> tuple[list[NodeOp], list[EdgeOp], dict]:
        try:
            pol = resolve(req["policy_id"], req["policy_version"], self.store.mode)
        except PolicyRefused as e:
            return [], [], {"refused": e.code}          # fail closed: no decision under an unknown policy
        inputs, rows, missing = self._inputs(req, pending, known_by)
        cutoff = _max(cutoff, *(r.get("cutoff" + U) for r in rows))
        known_by = _max(known_by, *(r.get("known_by_utc") for r in rows))
        seq = _max(seq, *(r.get("knowledge_seq") for r in rows))
        placement, verifications = self._placements(req["scope_id"], inputs, cutoff=cutoff, known_by=known_by)
        extras = self._evidence_extras(pol, req["scope_id"], inputs, cutoff=cutoff, known_by=known_by)
        out = decide(pol, inputs, placement)
        if missing:
            out["abstain_reasons"] = sorted(set(out["abstain_reasons"]) | set(missing))
        context = sorted({c for x in inputs for c in x.get("context_ids", [])})
        content = {"action_classes": out["action_classes"], "actions": out["actions"],
                   "input_ids": sorted(r["id"] for r in rows), "abstain_reasons": out["abstain_reasons"],
                   "limitations": out["limitations"], "placement_basis": out["placement_basis"],
                   "context_ids": context, "policy_hash": pol.hash}
        lid = self._oid(req, "decision")
        prev = self._latest("DecisionVersion", lid, req["scope_id"], pending)
        nodes, edges = [], []
        if prev is not None and not prev.get("stale") and all(
                _sem(prev.get(k)) == _sem(content[k]) for k in DECISION_SEMANTIC):
            return [], [], {"decision": "unchanged", "decision_id": prev["id"]}
        if prev is not None and prev["cutoff" + U] > cutoff:
            cutoff = prev["cutoff" + U]                  # a newer version never knows less
        deps = content["input_ids"] + verifications + sorted({p for p in placement}) + extras
        node, n, e = self._version("DecisionVersion", lid, req, pol, content, prev, cutoff=cutoff, known_by=known_by,
                                   seq=seq, trigger=trigger, deps=deps, pending=pending)
        nodes += n
        edges += e
        basis = sorted({b for a in out["actions"].values() for b in a["basis_ids"]} & set(content["input_ids"] + extras))
        edges += [EdgeOp("ACTION_BASIS", node["id"], b) for b in basis]
        edges += [EdgeOp("CONTEXT_FOR", node["id"], c) for c in context]
        n2, e2, acc = self._reconcile(req, pol, node, prev, pending=pending, trigger=trigger)
        return nodes + n2, edges + e2, {"decision": node["id"], **acc}

    # ------------------------------------------------------------------ cases
    def _case_lid(self, req: dict, cls: str, gen: int) -> str:
        return self._oid(req, "care_case", cls, gen)

    def current_case(self, req: dict, cls: str, pending: dict) -> dict | None:
        """The latest case of the newest generation for (episode, class)."""
        gen, found = 1, None
        while True:
            c = self._latest("CareCase", self._case_lid(req, cls, gen), req["scope_id"], pending)
            if c is None:
                return found
            found, gen = c, gen + 1

    def _reconcile(self, req: dict, pol: Policy, dec: dict, prev_dec: dict | None, *, pending: dict, trigger: str
                   ) -> tuple[list, list, dict]:
        nodes, edges, acc = [], [], {"cases": []}
        actions = _norm(dec["actions"])
        for cls in pol.case_classes:
            cur = self.current_case(req, cls, pending)
            basis = actions.get(cls, {}).get("basis_ids", [])
            if cls in dec["action_classes"]:
                if cur is None or cur["state"] in LC.PERMANENT:
                    gen = 1 if cur is None else _gen(cur) + 1
                    n, e = self._case(req, pol, cls, gen, prev=None, state="OPEN", from_state=None, event="open",
                                      event_id=dec["id"], dec=dec, basis=basis, pending=pending, trigger=trigger,
                                      predecessor=cur["case_key"] if cur else None)
                    nodes += n
                    edges += e
                    n, e = self._notify(req, pol, cls, dec, n[0].props, pending, trigger)
                    nodes += n
                    edges += e
                elif cur["state"] in LC.OPEN_STATES:
                    if cur["decision_id"] != dec["id"]:
                        n, e = self._case(req, pol, cls, _gen(cur), prev=cur, state=cur["state"],
                                          from_state=cur["state"], event="decision_revised", event_id=dec["id"],
                                          dec=dec, basis=basis, pending=pending, trigger=trigger)
                        nodes += n
                        edges += e
                else:                                     # RESOLVED / UNRESOLVED: L7 on material new evidence
                    bnodes = self._nodes(basis, req["scope_id"], pending)
                    new, under, rule = LC.reopen_assessment(
                        cur, bnodes, underlying=self._underlying(bnodes, req["scope_id"], pending),
                        prior_underlying=set().union(*[u or set() for u in self._underlying(
                            self._nodes(list(cur["basis_ids"]), req["scope_id"], pending), req["scope_id"],
                            pending).values()]),
                        entered=self._entered(req["scope_id"], pending))
                    if rule is not None:
                        n, e = self._case(req, pol, cls, _gen(cur), prev=cur, state="REOPENED",
                                          from_state=cur["state"], event="new_material_evidence", event_id=dec["id"],
                                          dec=dec, basis=basis, pending=pending, trigger=trigger,
                                          extra={"reopen_rule": rule, "reopen_evidence_ids": new,
                                                 "reopen_underlying_ids": under})
                        nodes += n
                        edges += e
                        n, e = self._notify(req, pol, cls, dec, n[0].props, pending, trigger)
                        nodes += n
                        edges += e
            elif cur is not None and cur["state"] in LC.OPEN_STATES and cur["decision_id"] != dec["id"]:
                if cls == "URGENT_VERIFY":
                    # I2: an urgent verification is never closed by a later decision; it stays open.
                    n, e = self._case(req, pol, cls, _gen(cur), prev=cur, state=cur["state"],
                                      from_state=cur["state"], event="decision_no_longer_recommends", event_id=dec["id"],
                                      dec=dec, basis=list(cur["basis_ids"]), pending=pending, trigger=trigger)
                else:
                    n, e = self._case(req, pol, cls, _gen(cur), prev=cur, state="SUPERSEDED",
                                      from_state=cur["state"], event="superseding_decision", event_id=dec["id"],
                                      dec=dec, basis=list(cur["basis_ids"]), pending=pending, trigger=trigger,
                                      successor=dec["id"])
                nodes += n
                edges += e
        acc["cases"] = [x.id for x in nodes if x.label == "CareCase"]
        acc["notifications"] = [x.id for x in nodes if x.label == "Notification"]
        return nodes, edges, acc

    def _case(self, req, pol, cls, gen, *, prev, state, from_state, event, event_id, dec, basis, pending, trigger,
              predecessor=None, successor=None, applied=True, refusal=None, actor=None, grant=None, cutoff=None,
              known_by=None, seq=None, extra_deps=(), extra=None) -> tuple[list, list]:
        lid = self._case_lid(req, cls, gen)
        content = {"case_key": f"{req['episode_key']}:{cls}#{gen}", "action_class": cls, "state": state,
                   "from_state": from_state, "event": event, "event_id": event_id, "applied": applied,
                   "refusal": refusal, "actor_id": actor["actor_id"] if actor else None,
                   "actor_role": actor["actor_role"] if actor else None, "grant_id": grant["id"] if grant else None,
                   "basis_ids": sorted(basis), "decision_id": dec["id"],
                   "case_scope": list(prev["case_scope"]) if prev else self._case_scope(dec, cls, pending),
                   "predecessor": predecessor if prev is None else prev.get("predecessor"),
                   "successor": successor,
                   "obligations": _obligations(cls, state, pol)}
        if state == "UNRESOLVED" and prev is not None and prev.get("unresolved_reason"):
            content["unresolved_reason"] = prev["unresolved_reason"]     # stays until the case moves on
        content.update(extra or {})
        node, n, e = self._version("CareCase", lid, req, pol, content, prev,
                                   cutoff=_max(cutoff, dec["cutoff" + U], prev and prev["cutoff" + U]),
                                   known_by=_max(known_by, dec["known_by_utc"], prev and prev["known_by_utc"]),
                                   seq=_max(seq, dec["knowledge_seq"], prev and prev["knowledge_seq"]),
                                   trigger=trigger, deps=list(extra_deps), pending=pending)
        # DECIDED_BY, not DEPENDS_ON: a newer decision version must not make a case's recorded
        # history stale; reconciliation (above) decides what a new decision does to a case.
        e.append(EdgeOp("DECIDED_BY", node["id"], dec["id"]))
        return n, e

    def _nodes(self, ids_: list[str], scope: str, pending: dict) -> list[dict]:
        """Stored versions by id, including those written earlier in this pass."""
        here = {p["id"]: p for p in pending.values() if p.get("id") in ids_}
        rest = [i for i in ids_ if i not in here]
        got = self.store.get(self._r, rest, scope_ids=[scope]) if rest else {}
        return [here.get(i) or got[i] for i in ids_ if i in here or i in got]

    REFS = ("input_ids", "supporting_ids", "contradicting_ids", "coverage_basis_ids")

    def _underlying(self, nodes: list[dict], scope: str, pending: dict, limit: int = 5000
                    ) -> dict[str, set[str] | None]:
        """id -> the acquired evidence versions (label family Evidence, not Derived) a version rests
        on, through DEPENDS_ON (stored) or its recorded input lists (written in this pass). None
        when the lineage cannot be traced completely."""
        from ..trace.lineage import DERIVED
        here = {p["id"]: p for p in pending.values() if p.get("id")}
        out: dict[str, set[str] | None] = {}
        for top in nodes:
            acc, todo, seen, ok = set(), [top], set(), True
            while todo and ok:
                n = todo.pop()
                if n["id"] in seen:
                    continue
                seen.add(n["id"])
                if len(seen) > limit:
                    ok = False
                    break
                label = n.get("label") or n.get("_label")
                if label not in DERIVED:
                    if "Evidence" in (n.get("labels") or ["Evidence"]):
                        acc.add(n["id"])
                    continue
                if n["id"] in here:
                    kids = sorted({i for k in self.REFS for i in (_norm(n.get(k)) or [])})
                else:
                    kids = sorted({d for _, d in self.store.edges_from(self._r, [n["id"]], ("DEPENDS_ON",),
                                                                        scope_ids=[scope])})
                if not kids:
                    ok = False
                    break
                got = self._nodes(kids, scope, pending)
                if len(got) != len(set(kids)):
                    ok = False                       # an input is unavailable (erased, outside scope)
                    break
                todo += got
            out[top["id"]] = acc if ok else None
        return out

    def _entered(self, scope: str, pending: dict) -> "_Entered":
        return _Entered(self, scope, pending)

    def _case_scope(self, dec: dict, cls: str, pending: dict) -> list[str]:
        """What a verification must cover to resolve the case: the spaces of its basis inputs
        (stored, or written earlier in this pass)."""
        return sorted(_norm(dec["actions"]).get(cls, {}).get("spaces", [])) or ["household"]

    def _notify(self, req, pol, cls, dec, case, pending, trigger) -> tuple[list, list]:
        nodes, edges = [], []
        for role in sorted(pol.recipients.get(cls, [])):
            # Idempotency key: (decision version, channel, recipient role). A replay of the same
            # input makes no new decision version, so no new notification either.
            key = f"{dec['id']}|sandbox|{role}|{case['case_key']}"
            lid = self._oid(req, "notification", key)
            if self._latest("Notification", lid, req["scope_id"], pending) is not None:
                continue
            content = {"notification_key": key, "case_key": case["case_key"], "channel": "sandbox",
                       "recipient_role": role, "state": "QUEUED", "event_id": dec["id"], "decision_id": dec["id"]}
            _, n, e = self._version("Notification", lid, req, pol, content, None, cutoff=dec["cutoff" + U],
                                    known_by=dec["known_by_utc"], seq=dec["knowledge_seq"], trigger=trigger,
                                    deps=[], pending=pending)
            e.append(EdgeOp("FOR_DECISION", n[0].id, dec["id"]))
            nodes += n
            edges += e
        return nodes, edges

    # ------------------------------------------------------------------ care events
    def apply_event(self, ev: dict, *, seq: int, trigger: str) -> tuple[list, list, dict]:
        scope = ev["scope_id"]
        pending: dict = {}
        grants = self.grants(scope)
        if ev["event"].startswith("notification_"):
            return self._notification_event(ev, grants, seq=seq, trigger=trigger)
        case = self._case_by_key(scope, ev["case_key"])
        if case is None:
            return [], [], {"refused": "unknown_case"}
        req = self._request_of(case)
        try:
            pol = resolve(case["policy_id"], case["policy_version"], self.store.mode)
        except PolicyRefused as e:
            return [], [], {"refused": e.code}
        dec = self.store.get(self._r, [case["decision_id"]], scope_ids=[scope])[case["decision_id"]]
        op = LC.OPERATION.get(ev["event"])
        grant, why = A.authorise(grants, actor_id=ev["actor_id"], operation=op or "", scope_id=scope,
                                 at=ev["occurred_at" + U], known_at=ev["available_at" + U]) if op else (None, "not_a_care_event")
        evidence = sorted(ev.get("evidence_ids") or [])
        if grant is None:
            new_state, refusal = case["state"], "not_authorised:" + why
        elif ev["event"] == "verified_outcome" and ev["occurred_at" + U] < _opened_at(self, case):
            new_state, refusal = case["state"], "outcome_before_case_opened"     # L4: after the case opened
        elif ev["event"] == "administrative_cancel" and not self._in_household(evidence, scope):
            new_state, refusal = case["state"], "cancel_evidence_not_found"      # supporting evidence must exist here
        elif ev["event"] == "administrative_cancel" and ev.get("reason") in pol.admin_cancel.get(case["action_class"], []) \
                and (why_not := self._cancel_insufficient(ev, case, evidence, grants)) is not None:
            new_state, refusal = case["state"], why_not                          # Phase 7G: reason not established
        else:
            new_state, refusal = LC.apply_care_event(case["state"], case["action_class"], ev, pol,
                                                     opened_scope=list(case["case_scope"]))
        extra = {}
        if refusal is None and new_state == "UNRESOLVED" and case["state"] != "UNRESOLVED":
            extra["unresolved_reason"] = LC.unresolved_reason(ev, list(case["case_scope"]))
        if refusal is None and new_state == "CANCELLED_ADMINISTRATIVELY":
            extra.update(cancel_reason=ev["reason"], cancel_evidence_ids=evidence)
        actor = {"actor_id": ev["actor_id"], "actor_role": grant["actor_role"] if grant else None}
        n, e = self._case(req, pol, case["action_class"], _gen(case), prev=case, state=new_state,
                          from_state=case["state"], event=ev["event"], event_id=ev["id"], dec=dec,
                          basis=list(case["basis_ids"]), pending=pending, trigger=trigger,
                          applied=refusal is None, refusal=refusal, actor=actor, grant=grant,
                          cutoff=ev["available_at" + U], known_by=ev["recorded_at_utc"], seq=seq, extra_deps=[ev["id"]],
                          extra=extra)
        e.append(EdgeOp("APPLIED_EVENT", n[0].id, ev["id"]))
        if grant is not None:
            e.append(EdgeOp("AUTHORISED_BY", n[0].id, grant["id"]))
        if refusal is None and ev["event"] == "escalate":
            n2, e2 = self._escalate(req, pol, case, n[0].props, ev, dec, seq=seq, trigger=trigger, pending=pending)
            n, e = n + n2, e + e2
        return n, e, {"case": n[0].id, "state": new_state, "refusal": refusal}

    def _cancel_insufficient(self, ev: dict, case: dict, evidence: list[str], grants: list[dict]) -> str | None:
        """Phase 7G: does the named evidence establish the cancellation reason for this case?"""
        scope = case["scope_id"]
        nodes = list(self.store.get(self._r, evidence, scope_ids=[scope]).values())
        others = []
        for lid in {n["logical_id"] for n in nodes if n.get("label") == "CareCase"}:
            rows = [r for r in self._sel("CareCase", scope, [("logical_id", "=", lid)])
                    if r["known_by_utc"] <= ev["recorded_at_utc"]]
            if rows:
                c = max(rows, key=lambda r: r["version"])
                others.append({**c, "opened_at_utc": _opened_at(self, c)})
        return LC.cancellation_evidence(ev["reason"], {**case, "opened_at_utc": _opened_at(self, case)}, nodes,
                                        case_channels=self._case_channels(case), other_cases=others,
                                        grants=grants, at=ev["occurred_at" + U], known_at=ev["available_at" + U])

    def _case_channels(self, case: dict) -> set[str]:
        """Channels behind a case's basis: the basis versions' own channel, or the channels of the
        observations and placements they rest on (one hop, exact versions)."""
        scope = case["scope_id"]
        basis = self.store.get(self._r, list(case["basis_ids"]), scope_ids=[scope])
        refs = set()
        for n in basis.values():
            refs |= set(_norm(n.get("supporting_ids")) or []) | set(_norm(n.get("coverage_basis_ids")) or []) \
                | set(_norm(n.get("contradicting_ids")) or [])
        under = self.store.get(self._r, sorted(refs), scope_ids=[scope]) if refs else {}
        return {n["channel_id"] for n in list(basis.values()) + list(under.values()) if n.get("channel_id")}

    def _in_household(self, ids_: list[str], scope: str) -> bool:
        """Every id names a stored, readable version of this household. Another household's id is
        treated as not found, and nothing about it is disclosed."""
        if not ids_:
            return False
        try:
            return len(self.store.get(self._r, ids_, scope_ids=[scope])) == len(set(ids_))
        except AccessDenied:
            return False

    def _escalate(self, req, pol, case, version, ev, dec, *, seq, trigger, pending) -> tuple[list, list]:
        """A synthetic escalation: one sandbox notification per role the policy names. Nothing is
        sent; the case stays UNRESOLVED with its outstanding obligation."""
        nodes, edges = [], []
        for role in sorted(pol.escalation.get(case["action_class"], [])):
            key = f"{ev['id']}|sandbox|{role}|{case['case_key']}|escalation"
            lid = self._oid(req, "notification", key)
            if self._latest("Notification", lid, req["scope_id"], pending) is not None:
                continue
            content = {"notification_key": key, "case_key": case["case_key"], "channel": "sandbox",
                       "recipient_role": role, "state": "QUEUED", "event_id": ev["id"], "decision_id": dec["id"]}
            _, n, e = self._version("Notification", lid, req, pol, content, None, cutoff=version["cutoff_utc"],
                                    known_by=version["known_by_utc"], seq=version["knowledge_seq"], trigger=trigger,
                                    deps=[], pending=pending)
            e.append(EdgeOp("FOR_DECISION", n[0].id, dec["id"]))
            nodes += n
            edges += e
        return nodes, edges

    def _notification_event(self, ev, grants, *, seq, trigger):
        scope = ev["scope_id"]
        rows = self._sel("Notification", scope, [("notification_key", "=", ev["notification_key"])])
        if not rows:
            return [], [], {"refused": "unknown_notification"}
        cur = max(rows, key=lambda r: r["version"])
        grant, why = A.authorise(grants, actor_id=ev["actor_id"], operation="record_notification", scope_id=scope,
                                 at=ev["occurred_at" + U], known_at=ev["available_at" + U])
        if grant is None:
            return [], [], {"refused": "not_authorised:" + why}
        new, refusal = LC.apply_notification_event(cur["state"], ev)
        if refusal:
            return [], [], {"refused": refusal}
        req = self._request_of(cur)
        pol = resolve(cur["policy_id"], cur["policy_version"], self.store.mode)
        content = {k: cur[k] for k in ("notification_key", "case_key", "channel", "recipient_role", "decision_id")}
        content.update(state=new, event_id=ev["id"])
        _, n, e = self._version("Notification", cur["logical_id"], req, pol, content, cur,
                                cutoff=_max(cur["cutoff" + U], ev["available_at" + U]),
                                known_by=_max(cur["known_by_utc"], ev["recorded_at_utc"]),
                                seq=_max(cur["knowledge_seq"], seq), trigger=trigger,
                                deps=[ev["id"]], pending={})
        e.append(EdgeOp("FOR_DECISION", n[0].id, cur["decision_id"]))
        return n, e, {"notification": n[0].id, "state": new}

    def _case_by_key(self, scope: str, case_key: str) -> dict | None:
        rows = self._sel("CareCase", scope, [("case_key", "=", case_key)])
        return max(rows, key=lambda r: r["version"]) if rows else None

    def _request_of(self, row: dict) -> dict:
        return self.store.get(self._r, [row["request_id"]], scope_ids=[row["scope_id"]])[row["request_id"]]

    # ------------------------------------------------------------------ writing
    def _oid(self, req: dict, kind: str, *parts) -> str:
        ns, rel = ids.release_of(req["scope_id"])
        return ids.make(ns, rel, kind, content_hash([req["logical_id"], *[canon_value(p) for p in parts]])[:32])

    def _version(self, label, lid, req, pol: Policy, content, prev, *, cutoff, known_by, seq, trigger, deps, pending
                 ) -> tuple[dict, list[NodeOp], list[EdgeOp]]:
        version = 1 if prev is None else prev["version"] + 1
        nid = ids.node_id(lid, version)
        ns, rel = ids.release_of(req["scope_id"])
        now = self.obs._clock()
        props = {k: (json.dumps(v, sort_keys=True) if k == "actions" else v) for k, v in content.items()
                 if v is not None}
        node = {"id": nid, "logical_id": lid, "version": version, "origin": self.store.mode, "dataset_id": ns,
                "release": rel, "recorded_at_utc": now, "computed_at_utc": now, "scope_id": req["scope_id"],
                "scope_kind": "household", "request_id": req["id"], "request_key": req["logical_id"],
                "episode_key": req["episode_key"], "policy_id": pol.policy_id, "policy_version": pol.version,
                "policy_status": pol.status, "policy_hash": pol.hash, "rule_version": pol.key, "trigger": trigger,
                "cutoff_utc": cutoff, "known_by_utc": known_by, "knowledge_seq": seq, **props}
        edges = [EdgeOp("DEPENDS_ON", nid, d) for d in sorted(set(deps))] + [EdgeOp("ANSWERS", nid, req["id"])]
        if prev is not None:
            edges.append(EdgeOp("SUPERSEDES", nid, prev["id"]))
        pending[lid] = {**node, "_label": label}
        return node, [NodeOp(label, nid, node)], edges

    # ------------------------------------------------------------------ revision entry points
    def for_request(self, req: dict, *, seq: int, trigger: str, pending=None) -> tuple[list, list, dict]:
        return self.decide(req, cutoff=req["first_cutoff" + U], known_by=req["recorded_at_utc"], seq=seq,
                           trigger=trigger, pending=dict(pending or {}))

    def after_inputs(self, scope: str, nodes: list[NodeOp], *, seq: int, trigger: str, horizon=None
                     ) -> tuple[list, list, dict]:
        """Recompute the decisions whose source requests just got a new answer in this pass.
        `horizon`: when the change's fact was recorded; a care request recorded later in the
        journal is not known to this pass (it gets its own first decision when its change runs)."""
        pending = {}
        for x in nodes:
            pending[x.props.get("logical_id", x.id)] = {**x.props, "_label": x.label}
        touched = {p.get("request_key") for p in pending.values()
                   if p["_label"] in ("ObservationAssessment", "ChangeRecord")}
        if not touched:
            return [], [], {}
        out_n, out_e, acc = [], [], {}
        ns_rel = ids.release_of(scope)
        for req in self.care_requests(scope, horizon):
            if req["state"] != "active":
                continue
            keys = set()
            reqs = {r["logical_id"]: r for r in latest(self._sel("MonitorRequest", scope))}
            for k in req["sources"]:
                src = reqs.get(ids.make(*ns_rel, "request", k))
                if src is None:
                    continue
                keys.add(window_request(src).key if src["request_kind"] == "observation_assessment"
                         else src["logical_id"])
            if not keys & touched:
                continue
            prev = self._latest("DecisionVersion", self._oid(req, "decision"), scope, {})
            known = _max(*(p.get("known_by_utc") for p in pending.values()))
            n, e, a = self.decide(req, cutoff=prev["cutoff" + U] if prev else req["first_cutoff" + U],
                                  known_by=_max(known, horizon, prev and prev["known_by_utc"]), seq=seq,
                                  trigger=trigger, pending=pending)
            out_n += n
            out_e += e
            acc[req["logical_id"]] = a
        return out_n, out_e, ({"care": acc} if acc else {})

    def after_verification(self, ver: dict, *, seq: int, trigger: str) -> tuple[list, list, dict]:
        """A placement verification (or its revocation) can change decisions that rest on
        assessments citing that placement: recompute those, nothing else."""
        scope = ver["scope_id"]
        out_n, out_e, acc = [], [], {}
        for req in self.care_requests(scope, ver["recorded_at_utc"]):
            if req["state"] != "active":
                continue
            prev = self._latest("DecisionVersion", self._oid(req, "decision"), scope, {})
            if prev is None:
                continue
            rows = self.store.get(self._r, list(prev["input_ids"]), scope_ids=None)
            cited = {p for r in rows.values() for p in (r.get("coverage_basis_ids") or [])}
            if not any(c.split("@")[0] == ver["placement_id"] for c in cited):
                continue
            n, e, a = self.decide(req, cutoff=_max(prev["cutoff" + U], ver["available_at" + U]),
                                  known_by=_max(prev["known_by_utc"], ver["recorded_at_utc"]), seq=seq,
                                  trigger=trigger, pending={})
            out_n += n
            out_e += e
            acc[req["logical_id"]] = a
        return out_n, out_e, ({"care": acc} if acc else {})

    # ------------------------------------------------------------------ reading
    def _pending(self, scope: str, decision: dict | None) -> dict[str, str]:
        """logical id -> why it is not current yet (closure A2, applied to care objects).

        A decision is pending while any of its inputs is pending (the observability and memory
        rules), or while a placement verification of its household waits in the queue. A case or
        notification is pending while a care event naming it waits, and with its decision."""
        from ..governance.gateway import AccessDenied
        from ..observability.watch import open_changes
        out: dict[str, str] = {}
        if decision is None:
            return out
        inputs = self.store.get(self._r, list(decision["input_ids"]), scope_ids=None)
        oa = [r for r in inputs.values() if "capability" in r]
        latest_oa = []
        for r in oa:
            rows = self._sel("ObservationAssessment", scope, [("logical_id", "=", r["logical_id"])])
            latest_oa.append(max(rows, key=lambda x: x["version"]))
        if self.obs._pending(latest_oa):
            out[decision["logical_id"]] = "input_pending"
        if self.memory is not None and any(r.get("logical_id") in self.memory._pending(scope)
                                           for r in inputs.values() if "comparison" in r):
            out[decision["logical_id"]] = "input_pending"
        for c in open_changes(self.store, self._r):
            try:
                n = self.store.get(self._r, [c["subject_id"]], scope_ids=[scope]).get(c["subject_id"])
            except AccessDenied:
                continue
            if n is None:
                continue
            if "placement_id" in n and "method" in n:
                out[decision["logical_id"]] = "placement_verification_pending"
            pol = POLICIES.get(f"{decision['policy_id']}@{decision['policy_version']}")
            if pol is not None and n.get("scope_id") == scope:
                if pol.coverage_verification and n["label"] == "CoverageVerification":
                    out[decision["logical_id"]] = "coverage_verification_pending"
                if pol.functional_review and n["label"] == "ContextFact" and n.get("predicate") == "functional_observation":
                    out[decision["logical_id"]] = "functional_observation_pending"
            if "case_key" in n and "event" in n:
                out["case:" + n["case_key"]] = "care_event_pending"
                if n.get("notification_key"):
                    out["notification:" + n["notification_key"]] = "notification_event_pending"
        return out

    def read(self, grant: Grant, req_logical_id: str, scope: str, *, as_of=None) -> dict:
        """The decision, cases and notifications of one care request, read with the caller's
        grant. Current read: values only for current objects; others carry their freshness and
        no values. Historical read (`as_of`): the versions with cut-offs up to it, labelled
        historical, with today's standing alongside (never mixed)."""
        from ..memory.engine import _utc
        cut = _utc(as_of) if as_of is not None else None

        def pick(rows):
            by: dict[str, list] = {}
            for r in rows:
                by.setdefault(r["logical_id"], []).append(r)
            for lid, vs in sorted(by.items()):
                vs.sort(key=lambda r: r["version"])
                chosen = vs if cut is None else [r for r in vs if r["cutoff" + U] <= cut]
                if chosen:
                    yield lid, chosen[-1], vs[-1]

        dec_rows = self.store.select(grant, "DecisionVersion", [("request_key", "=", req_logical_id)],
                                     scope_ids=[scope])
        newest_dec = max(dec_rows, key=lambda r: r["version"]) if dec_rows else None
        pend = self._pending(scope, newest_dec)

        def view(label, r, newest, pend_key):
            today = ("superseded" if r["version"] < newest["version"] else "stale" if r.get("stale")
                     else "pending_revision" if pend_key in pend else "current")
            head = {"label": label, "id": r["id"], "version": r["version"], "cutoff": canon_value(r["cutoff" + U]),
                    "computed_at": canon_value(r["computed_at_utc"]), "policy": r["rule_version"],
                    "policy_status": r["policy_status"]}
            body = {k: _norm(r[k]) for k in r if k in BODY.get(label, ())}
            if cut is not None:
                return {**head, **body, "historical": True, "current_freshness": today}
            if today == "current":
                return {**head, **body, "freshness": "current"}
            return {**head, "freshness": today, "withheld_values": True}

        out = {"decision": None, "cases": {}, "notifications": {}}
        for lid, r, newest in pick(dec_rows):
            out["decision"] = view("DecisionVersion", r, newest, lid)
        for lid, r, newest in pick(self.store.select(grant, "CareCase", [("request_key", "=", req_logical_id)],
                                                     scope_ids=[scope])):
            v = view("CareCase", r, newest, "case:" + r["case_key"])
            if cut is None and v.get("freshness") == "current":
                # R30: a case's state is lifecycle history; its basis may since have been corrected.
                # A superseded basis is named, so a closed case is never read as resting on
                # evidence that is still current. Whether that reopens the case is the
                # lifecycle's rule (new material evidence of need), not this read's.
                gone = self._superseded_basis(grant, list(_norm(r["basis_ids"]) or []), scope)
                if gone:
                    v = {**v, "basis_superseded": gone, "basis_fit_for_current_use": False}
            if newest_dec is not None and newest_dec["logical_id"] in pend and v.get("freshness") == "current":
                v = {**{k: v[k] for k in ("label", "id", "version", "cutoff", "computed_at", "policy",
                                          "policy_status")},
                     "freshness": "pending_revision", "withheld_values": True}
            out["cases"][r["case_key"]] = v
        for lid, r, newest in pick(self.store.select(grant, "Notification", [("request_key", "=", req_logical_id)],
                                                     scope_ids=[scope])):
            out["notifications"][r["notification_key"]] = view("Notification", r, newest,
                                                               "notification:" + r["notification_key"])
        return out

    def _superseded_basis(self, grant: Grant, ids_: list[str], scope: str) -> dict[str, str]:
        """{basis id: newest version id} for basis versions a later version has replaced."""
        out = {}
        for i in sorted(ids_):
            n = self.store.get(grant, [i], scope_ids=[scope]).get(i)
            if n is None or n.get("logical_id") is None:
                continue
            rows = self.store.select(grant, n["label"], [("logical_id", "=", n["logical_id"])], scope_ids=[scope])
            newest = max(rows, key=lambda x: x["version"], default=None)
            if newest is not None and newest["version"] > n["version"]:
                out[i] = newest["id"]
        return out

    def case_history(self, grant: Grant, case_key: str, scope: str) -> list[dict]:
        """Every version of one case, oldest first: the immutable event rows (I3)."""
        rows = self.store.select(grant, "CareCase", [("case_key", "=", case_key)], scope_ids=[scope])
        return [{k: _norm(r[k]) for k in r if k in BODY["CareCase"] + ("id", "version")}
                for r in sorted(rows, key=lambda r: r["version"])]


BODY = {"DecisionVersion": ("action_classes", "actions", "input_ids", "abstain_reasons", "limitations",
                            "placement_basis", "context_ids", "episode_key"),
        "CareCase": ("case_key", "action_class", "state", "from_state", "event", "event_id", "applied", "refusal",
                     "actor_id", "actor_role", "grant_id", "basis_ids", "decision_id", "case_scope", "predecessor",
                     "successor", "obligations", "unresolved_reason", "reopen_rule", "reopen_evidence_ids",
                     "reopen_underlying_ids",
                     "cancel_reason", "cancel_evidence_ids"),
        "Notification": ("notification_key", "case_key", "channel", "recipient_role", "state", "decision_id")}


def _norm(v):
    return json.loads(v) if isinstance(v, str) and v[:1] in "{[" else v


def _sem(v) -> str:
    return json.dumps(_norm(v), sort_keys=True, default=canon_value)


def _gen(case: dict) -> int:
    return int(case["case_key"].rsplit("#", 1)[1])


def _obligations(cls: str, state: str, pol: Policy) -> list[str]:
    if state in LC.OPEN_STATES:
        return {"URGENT_VERIFY": ["urgent_verification_open"], "REVIEW": ["human_review_open"],
                "COVERAGE_LOST": ["coverage_check_open"]}.get(cls, [])
    if state == "UNRESOLVED" and cls == "URGENT_VERIFY":
        # An unsuccessful verification does not remove the obligation (owner direction, Gate 2).
        return ["urgent_verification_outstanding"] + ([] if pol.escalation.get(cls) else ["escalation_rule_pending"])
    return []


class _Entered:
    """id -> journal recording time of an acquired evidence version (monotonic journal time,
    G1-R05), read lazily."""

    def __init__(self, engine, scope, pending):
        self.e, self.scope, self.pending = engine, scope, pending

    def get(self, i, default=None):
        n = self.e._nodes([i], self.scope, self.pending)
        return n[0].get("recorded_at_utc") if n else default


def _opened_at(engine: CareEngine, case: dict):
    """When the case (this generation) was opened: its first version's cut-off."""
    first = engine.store.get(engine._r, [ids.node_id(case["logical_id"], 1)], scope_ids=[case["scope_id"]])
    return first[ids.node_id(case["logical_id"], 1)]["cutoff" + U]
