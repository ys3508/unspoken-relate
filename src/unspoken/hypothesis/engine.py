"""Phase 6 engine: competing hypotheses and next best evidence, in the graph.

For one observed change (the latest version of a ChangeRecord) it reads, as known at the
change's knowledge horizon:
  - the household's context facts overlapping the change interval (and who reported them),
  - the grants (who may report context, verify, observe),
  - the placements of the channels in the change's spaces and their verifications,
  - the open urgent care cases of the household (care obligations constrain, never support),
calls the pure rules, and writes versioned derived nodes:

  Hypothesis (one per family H1-H6)       DEPENDS_ON the ChangeRecord version and every context fact,
                                          placement and verification it read. Typed roles:
                                          ABOUT_CHANGE, FACTOR_SUPPORTED_BY, FACTOR_CONTRADICTED_BY,
                                          LINK_SUPPORTED_BY, LINK_CONTRADICTED_BY, SENSING_BASIS,
                                          CONTEXT_FOR (consulted, not counted), EXCLUDED_CONTEXT.
  EvidenceRecommendation (one per change) DEPENDS_ON the Hypothesis versions. TESTS the hypotheses its
                                          recommended candidates can test; CONSTRAINED_BY the open
                                          urgent cases (cited, never followed, never support).

Execution order inside one revision pass (the worker's `after` hooks, extensions in order
memory -> care -> hypothesis): observation assessments -> memory -> ChangeRecord -> care
decisions -> hypotheses -> next best evidence. Care decisions do not read hypotheses: no owner-
approved rule lets a hypothesis change a care action (reported as an open policy requirement),
and that keeps the dependency graph acyclic. A version is written only when its content changed.
Cut-off and knowledge horizon follow the observability rule: never earlier than the inputs'.
"""
from __future__ import annotations

import datetime as dt
import json

from ..care import authority as A
from ..care import lifecycle as LC
from ..contracts import enums as E
from ..contracts import ids
from ..contracts.jsonio import canon_value, content_hash
from ..governance.gateway import Grant
from ..observability.watch import change_seq, latest
from ..store.base import Store
from ..store.ops import EdgeOp, NodeOp
from . import independence as I
from . import investigation as INV
from . import nbe as N
from . import requests as Q
from . import rules as R

U = "_utc"
HYP_SEMANTIC = ("applicability", "applicability_reason", "factor", "presence_status", "presence_reason",
                "relationship_status", "relationship_reason", "conflict", "requirements", "gaps", "contributions",
                "independence", "input_ids", "spaces", "relationship_scope", "science_context", "analytical_findings")
REQ_BODY = ("request_key", "state", "from_state", "event", "event_id", "applied", "refusal", "actor_id", "grant_id",
            "change_key", "recommendation_id", "candidate_kind", "family", "fulfilled_by", "reason",
            "candidate_actor", "requested_at_utc", "evidence_assessment", "outcomes")
REC_SEMANTIC = ("status", "recommended", "candidates", "selection", "hypothesis_ids", "care_case_ids",
                "abstain_reason", "science_context")
JSON_FIELDS = ("requirements", "gaps", "contributions", "independence", "recommended", "candidates", "selection",
               "relationship_scope", "science_context", "analytical_findings")
UNAVAILABLE_PREDICATE = "evidence_unavailable"     # value_text names a candidate kind (synthetic availability)
PART_EDGE = {("presence", "supports"): "FACTOR_SUPPORTED_BY", ("presence", "contradicts"): "FACTOR_CONTRADICTED_BY",
             ("relationship", "supports"): "LINK_SUPPORTED_BY",
             ("relationship", "contradicts"): "LINK_CONTRADICTED_BY"}


def _max(*xs):
    xs = [x for x in xs if x is not None]
    return max(xs) if xs else None


def _norm(v):
    return json.loads(v) if isinstance(v, str) and v[:1] in "{[" else v


def _sem(v) -> str:
    return json.dumps(_norm(v), sort_keys=True, default=canon_value)


def _known_derived(rows: list[dict], known_by) -> list[dict]:
    """Latest version of each derived record known at `known_by`. Derived records carry the
    journal horizon they were computed at (`known_by_utc`); their `recorded_at_utc` is the
    runtime clock and is never compared with a journal horizon."""
    return latest([r for r in rows if known_by is None or (r.get("known_by_utc") or r["recorded_at_utc"]) <= known_by])


def _known(rows: list[dict], known_by) -> list[dict]:
    """Latest version of each logical record among those recorded by `known_by`."""
    return latest([r for r in rows if known_by is None or r["recorded_at_utc"] <= known_by])


class HypothesisEngine:
    def __init__(self, store: Store, obs, read_grant: Grant, write_grant: Grant, memory=None) -> None:
        self.store, self.obs, self._r, self._w, self.memory = store, obs, read_grant, write_grant, memory

    # ------------------------------------------------------------------ reads
    def _sel(self, label: str, scope: str, where=()) -> list[dict]:
        return self.store.select(self._r, label, [("scope_id", "=", scope), *where], scope_ids=[scope])

    def _latest(self, label: str, lid: str, scope: str, pending: dict) -> dict | None:
        if lid in pending:
            return pending[lid]
        rows = self._sel(label, scope, [("logical_id", "=", lid)])
        return max(rows, key=lambda r: r["version"]) if rows else None

    def changes(self, scope: str, pending: dict | None = None) -> list[dict]:
        """Latest version of every ChangeRecord of the household (pending ones of this pass first)."""
        by = {r["logical_id"]: r for r in latest(self._sel("ChangeRecord", scope))}
        for p in (pending or {}).values():
            if p.get("_label") == "ChangeRecord" and p.get("scope_id") == scope:
                if p["logical_id"] not in by or p["version"] >= by[p["logical_id"]]["version"]:
                    by[p["logical_id"]] = p
        return [by[k] for k in sorted(by)]

    def _composition(self, scope: str) -> str:
        node = self.store.get(self._r, [scope], scope_ids=[scope]).get(scope) or {}
        return node.get("composition_status") or "unknown"

    def _coverage(self, scope: str, pls: list[dict], start, end, *, cutoff, known_by) -> tuple[dict, list]:
        """"channel|space" -> coverage verification status over the change interval, as known at
        the cut-off (authorised verifier, labelled fixture assumptions never verified)."""
        vers = [v for v in self._sel("CoverageVerification", scope) if v["recorded_at_utc"] <= known_by]
        grants = [g for g in self._sel("ConsentGrant", scope) if g["recorded_at_utc"] <= known_by]
        out, used = {}, []
        for ch, sp in sorted({(p["channel_id"], p["spatial_scope"]) for p in pls}):
            st, vids, why = A.coverage_status(ch, sp, start, end, vers, grants, known_at=cutoff)
            if self.store.mode not in E.SYNTHETIC_MODES and st == "fixture_assumption":
                st = "unverified"
            out[f"{ch}|{sp}"] = {"status": st, "ids": vids, "reason": why}
            used += [v["id"] for v in vers if v["channel_id"] == ch and v["spatial_scope"] == sp
                     and v["available_at" + U] <= cutoff]
        return out, sorted(set(used))

    def _day_coverage(self, scope: str, pls: list[dict], day_ids: list[str], *, cutoff, known_by
                      ) -> tuple[dict, list]:
        """Phase 7G: departure day id -> coverage verification status of every channel behind the
        change on that day: impaired if any channel was found impaired, confirmed if every channel
        was confirmed for the whole day, else unverified (authority.coverage_status per channel)."""
        if not day_ids or not pls:
            return {}, []
        days = self.store.get(self._r, list(day_ids), scope_ids=[scope])
        vers = [v for v in self._sel("CoverageVerification", scope) if v["recorded_at_utc"] <= known_by]
        grants = [g for g in self._sel("ConsentGrant", scope) if g["recorded_at_utc"] <= known_by]
        out, used = {}, set()
        pairs = sorted({(p["channel_id"], p["spatial_scope"]) for p in pls})
        for d in day_ids:
            n = days.get(d)
            if n is None:
                continue
            s, e = n["event_start" + U], n["event_end" + U]
            sts = [A.coverage_status(ch, sp, s, e, vers, grants, known_at=cutoff) for ch, sp in pairs]
            if self.store.mode not in E.SYNTHETIC_MODES:
                sts = [("unverified" if st == "fixture_assumption" else st, i, w) for st, i, w in sts]
            ids_ = sorted({i for _, vids, _ in sts for i in vids})
            used |= set(ids_)
            if any(st == "impaired" for st, _, _ in sts):
                out[d] = {"status": "impaired", "ids": sorted({i for st, v, _ in sts if st == "impaired" for i in v})}
            elif all(st == "confirmed" for st, _, _ in sts):
                out[d] = {"status": "confirmed", "ids": ids_}
            else:
                out[d] = {"status": "unverified", "ids": []}
        return out, sorted(used)

    def _independence_check(self, scope: str, *, cutoff, known_by):
        vers = [v for v in self._sel("IndependenceVerification", scope) if v["recorded_at_utc"] <= known_by]
        grants = [g for g in self._sel("ConsentGrant", scope) if g["recorded_at_utc"] <= known_by]
        read = sorted(v["id"] for v in vers if v["available_at" + U] <= cutoff)

        def verify(a, b, at):
            return A.independence_verification("reporter", a, b, at, vers, grants, scope_id=scope, known_at=cutoff)
        return verify, read

    def _placements(self, scope: str, spaces: list[str], start, end, *, cutoff, known_by
                    ) -> tuple[dict, dict, list]:
        """Placements in the change's spaces during its interval, and their verification status
        at the interval's end as known at the cut-off (Phase 5 provenance contract)."""
        rows = []
        for ch in self._sel("Channel", scope):
            rows += self.store.select(self._r, "Placement", [("channel_id", "=", ch["id"])], scope_ids=[scope])
        pls = [p for p in _known(rows, known_by) if p["spatial_scope"] in spaces
               and R._overlaps(start, end, p["valid_from" + U], p.get("valid_to" + U))]
        vers = [v for v in self._sel("PlacementVerification", scope) if v["recorded_at_utc"] <= known_by]
        grants = [g for g in self._sel("ConsentGrant", scope) if g["recorded_at_utc"] <= known_by]
        status, verified, used = {}, {}, []
        for p in pls:
            st, vid, _ = A.placement_status(p, vers, grants, at=end, known_at=cutoff)
            if self.store.mode not in E.SYNTHETIC_MODES and st == "fixture_assumption":
                st = "unverified"
            status[p["id"]] = st
            used.append(p["id"])
            if vid:
                used.append(vid)
                if st == "independently_verified":
                    verified[p["id"]] = vid
        self._last_pls = pls
        return status, verified, sorted(set(used))

    def _context(self, scope: str, *, cutoff, known_by) -> list[dict]:
        rows = _known(self._sel("ContextFact", scope), known_by)
        return [r for r in rows if r["available_at" + U] <= cutoff and r["predicate"] in
                R.CONTEXT_PREDICATES + (UNAVAILABLE_PREDICATE,)]

    def _urgent(self, scope: str, pending: dict, known_by) -> list[dict]:
        # Derived rows carry computation time in recorded_at; their knowledge horizon is known_by.
        by = {r["logical_id"]: r for r in latest([c for c in self._sel("CareCase", scope)
                                                   if known_by is None or c["known_by_utc"] <= known_by])}
        for p in pending.values():
            if p.get("_label") == "CareCase" and p.get("scope_id") == scope:
                if p["logical_id"] not in by or p["version"] >= by[p["logical_id"]]["version"]:
                    by[p["logical_id"]] = p
        # Gate 2 direction 3: an UNRESOLVED urgent case keeps its obligation outstanding, so it
        # still comes first; only a resolution or a permanent closure ends it.
        return sorted((c for c in by.values() if c["action_class"] == "URGENT_VERIFY"
                       and (c["state"] in LC.OPEN_STATES
                            or "urgent_verification_outstanding" in (c.get("obligations") or []))),
                      key=lambda c: c["case_key"])

    # ------------------------------------------------------------------ assess one change
    def assess(self, cr: dict, *, cutoff, known_by, seq, trigger: str, pending: dict
               ) -> tuple[list[NodeOp], list[EdgeOp], dict]:
        scope = cr["scope_id"]
        cutoff = _max(cutoff, cr["cutoff" + U])
        known_by = _max(known_by, cr.get("known_by_utc"))
        seq = _max(seq, cr.get("knowledge_seq"))
        start, end = cr["event_start" + U], cr["event_end" + U]
        days = _norm(cr.get("days")) or []
        change = {"id": cr["id"], "status": cr["status"], "construct": cr.get("construct"),
                  "spaces": list(cr.get("spaces") or []), "interval": (start, end), "scope_id": scope,
                  "sensing_days": {d["id"]: d["class"] for d in days if isinstance(d, dict)},
                  "departure_days": sorted(d["id"] for d in days if isinstance(d, dict) and d.get("class") == "departure"),
                  "source_id": cr["id"]}
        facts = self._context(scope, cutoff=cutoff, known_by=known_by)
        # Only context overlapping the change interval is read: other context is irrelevant to it,
        # and reading it would version the hypotheses for nothing (REV-02).
        hyp_facts = [f for f in facts if f["predicate"] != UNAVAILABLE_PREDICATE
                     and R._overlaps(start, end, f["valid_from" + U], f.get("valid_to" + U))]
        grants = [g for g in self._sel("ConsentGrant", scope) if g["recorded_at_utc"] <= known_by]
        placements, pv, pl_used = self._placements(scope, change["spaces"], start, end, cutoff=cutoff,
                                                     known_by=known_by)
        coverage, cov_used = self._coverage(scope, self._last_pls, start, end, cutoff=cutoff, known_by=known_by)
        verify, ind_read = self._independence_check(scope, cutoff=cutoff, known_by=known_by)
        self._verify = verify
        day_cov, day_cov_used = self._day_coverage(scope, self._last_pls, change["departure_days"], cutoff=cutoff,
                                                   known_by=known_by)
        cov_used = sorted(set(cov_used) | set(day_cov_used))
        a = R.assess(change, hyp_facts, grants, composition=self._composition(scope), placements=placements,
                     placement_verifications=pv, coverage=coverage, day_coverage=day_cov)
        # Scientific context is read after the personal assessment and never feeds it (7B).
        self._sci = self._science_context(scope, cr, change, grants, known_by=known_by)
        fmap = {f["id"]: f for f in hyp_facts}
        consulted = {fam: sorted(f["id"] for f in hyp_facts if fam in R.families_of(f)) for fam in R.FAMILIES}
        nodes, edges, hyp_nodes = [], [], []
        findings = self._findings(scope, cr["logical_id"], known_by, pending)
        fitness = {f["id"]: self._finding_fitness(f, cr, known_by, pending) for f in findings}
        for fam in a["families"]:
            extra = (pl_used + cov_used) if fam["family"] == "H5" else []
            if any(f["predicate"] in R.FACTOR_PREDICATES or f["predicate"] in R.RELATION_PREDICATES
                   for f in hyp_facts if fam["family"] in R.families_of(f)):
                extra = extra + ind_read          # read when its facts' reporters are compared
            n, e, node = self._hypothesis(cr, a, fam, fmap, consulted[fam["family"]],
                                          extra, cutoff=cutoff, known_by=known_by,
                                          seq=seq, trigger=trigger, pending=pending,
                                          findings=self._analytical(findings, fam["family"], fitness))
            nodes += n
            edges += e
            hyp_nodes.append(node)
        # Families not produced (no change to explain) keep no current hypothesis: nothing is written.
        n, e, rec = self._recommend(cr, a, hyp_nodes, fmap, facts, grants, cutoff=cutoff, known_by=known_by,
                                    seq=seq, trigger=trigger, pending=pending)
        return nodes + n, edges + e, {"hypotheses": [h["id"] for h in hyp_nodes], "recommendation": rec}

    # ------------------------------------------------------------------ scientific context (7B)
    science = None          # {registry content hash: RegistryStore}, given by the runtime
    nbe_contracts = None    # deployment-added NBE kinds (nbe.validate_contracts), or None
    investigation_config = None   # deployment thresholds (investigation.validate_config); None: INV.CONFIG

    def _science_context(self, scope, cr, change, grants, *, known_by) -> dict | None:
        """The household's adopted registry release as known at `known_by`, or None.
        Adoption is a `science_adoption` request; its adopter needs an `adopt_science_release`
        grant. A release is used only if the loaded registry has exactly the adopted hash."""
        rows = [r for r in self._sel("MonitorRequest", scope) if r.get("request_kind") == "science_adoption"
                and (known_by is None or r["recorded_at_utc"] <= known_by)]
        cur = {r["logical_id"]: r for r in sorted(rows, key=lambda r: r["version"])}
        active = sorted((r for r in cur.values() if r["state"] == "active"), key=lambda r: r["recorded_at_utc"])
        if not active:
            return None
        ad = active[-1]
        head = {"role": "scientific_context", "contributes": False, "adoption_id": ad["id"],
                "registry_release": ad["registry_release"], "registry_hash": ad["registry_hash"]}
        refused = self.adoption_refusal(ad, grants, scope)
        if refused:
            return {**head, "status": refused}
        reg = self.science[ad["registry_hash"]]
        from ..science import reasoning as SR
        chans = self._sel("Channel", scope)
        ctx = SR.context_for_change(reg, {"status": cr["status"], "spaces": change["spaces"],
                                          "property": cr.get("property"),
                                          "channel_modalities": sorted({c["modality"] for c in chans})})
        from ..science import registry as RG
        ev = [{"ref": e["id"], "scenario": e["scenario_key"], "text": e["text"],
               "eligibility": "not_mapped_to_an_executable_kind",
               "reason": "registry candidates inform; only the household's authorised kinds are executable"}
              for sc in ctx["scenarios"] if sc["applicability"] != "not_applicable"
              for e in RG.get_evidence_candidates(reg, sc["scenario"]) if e["usable"]]
        return {**head, "status": "applied", "rule": ctx["rule"], "review_basis": ctx["review_basis"],
                "modalities": ctx["modalities"],
                "scenarios": ctx["scenarios"], "boundaries": [b["object_id"] for b in ctx["boundaries"]],
                "blocked_promotions": ctx["blocked_promotions"], "families": ctx["families"],
                "boundary_details": ctx["boundary_details"],
                **({"retracted_boundaries": ctx["retracted_boundaries"]} if ctx.get("retracted_boundaries") else {}),
                "evidence_candidates": sorted(ev, key=lambda e: e["ref"]), "spaces": change["spaces"]}

    def _get(self, ids_: list[str], scope: str, pending: dict | None) -> dict[str, dict]:
        """Named versions, this pass's unwritten versions included (they are not stored yet)."""
        here = {p["id"]: p for p in (pending or {}).values() if p.get("id") in set(ids_)}
        rest = [i for i in ids_ if i not in here]
        return {**(self.store.get(self._r, rest, scope_ids=[scope]) if rest else {}), **here}

    def _investigation_data(self, scope: str, cr: dict, *, known_by, cutoff=None, pls=None, pending=None) -> dict:
        """The household records the research-derived investigations read (investigation.py), as
        known at `known_by` and available by `cutoff`: the change's days, its baseline, the same
        series one year earlier, the channels in its spaces, their communication status, and (with
        two or more channels) their observations. Latest known version of each record only."""
        cfg = INV.validate_config(self.investigation_config)
        cutoff = cutoff or cr["cutoff" + U]
        start, end = cr["event_start" + U], cr["event_end" + U]
        day = lambda t: t.replace(hour=0, minute=0, second=0, microsecond=0)
        avail = lambda r: r.get("available_at" + U) is None or r["available_at" + U] <= cutoff
        base = self._get([cr["baseline_id"]], scope, pending).get(cr["baseline_id"]) if cr.get("baseline_id") else None
        days = [d for d in (_norm(cr.get("days")) or []) if isinstance(d, dict)]
        summ = self._get([d["id"] for d in days], scope, pending)
        change_days = sorted(({"id": d["id"], "class": d["class"], "day": day(summ[d["id"]]["event_start" + U])}
                              for d in days if d["id"] in summ), key=lambda d: d["day"])
        ref_ids = list(_norm((base or {}).get("eligible_ids")) or [])
        ref = self._get(ref_ids, scope, pending)
        year = dt.timedelta(days=365)
        half = dt.timedelta(days=cfg["values"]["season_half_window_days"])
        lo, hi = start - year - half, end - year + half
        series = (cr.get("spatial_scope"), cr.get("property"), cr.get("construct"))
        season = sorted(({"id": f["id"], "values": _norm(f.get("values"))}
                         for f in _known_derived(self._sel("Feature", scope) + [
                             p for p in (pending or {}).values() if p.get("_label") == "Feature"], known_by)
                         if f.get("eligible") and (f.get("spatial_scope"), f.get("property"), f.get("construct")) == series
                         and lo <= f["event_start" + U] < hi), key=lambda f: f["id"])
        if pls is None:
            self._placements(scope, list(cr.get("spaces") or []), start, end, cutoff=cutoff, known_by=known_by)
            pls = self._last_pls
        chans = sorted({p["channel_id"] for p in pls})
        statuses = [{"id": s["id"], "channel_id": ch, "state": s["state"], "start": s["event_start" + U],
                     "end": s.get("event_end" + U) or end}
                    for ch in chans for s in _known(self.store.select(
                        self._r, "DeviceStatus", [("channel_id", "=", ch)], scope_ids=[scope]), known_by)
                    if s.get("dimension") == "communication" and avail(s)
                    and R._overlaps(start, end, s["event_start" + U], s.get("event_end" + U))]
        observations, independence = [], {}
        if len(chans) >= 2:
            wanted = {d["day"] for d in change_days} | {day(n["event_start" + U]) for n in ref.values()}
            for ch in chans:
                observations += [{"id": o["id"], "channel_id": ch, "day": day(o["event_start" + U])}
                                 for o in _known(self.store.select(self._r, "Observation", [("channel_id", "=", ch)],
                                                                   scope_ids=[scope]), known_by)
                                 if avail(o) and o.get("result") == "detected" and day(o["event_start" + U]) in wanted]
            vers = [v for v in self._sel("IndependenceVerification", scope) if v["recorded_at_utc"] <= known_by]
            grants = [g for g in self._sel("ConsentGrant", scope) if g["recorded_at_utc"] <= known_by]
            for k, a in enumerate(chans):
                for b in chans[k + 1:]:
                    # Channel verifications name channels by their source key (ingest contract).
                    independence[f"{a}|{b}"] = A.independence_verification(
                        "channel", ids.parse(a).key, ids.parse(b).key, start, vers, grants, scope_id=scope,
                        known_at=cutoff)
        return {"interval": (start, end), "change_id": cr["id"], "baseline_id": cr.get("baseline_id"),
                "baseline_days": int((base or {}).get("support_days") or 0), "change_days": change_days,
                "intervals": _norm((base or {}).get("intervals")) or {}, "sustained": _norm(cr.get("sustained")) or [],
                "reference_days": sorted({day(n["event_start" + U]) for n in ref.values()}), "season": season,
                "channels": chans, "statuses": statuses, "observations": observations,
                "channel_independence": independence}

    def _findings(self, scope: str, change_key: str, known_by, pending: dict | None = None) -> list[dict]:
        """InvestigationFinding versions for one change known at `known_by`, this pass's included."""
        rows = _known_derived(self._sel("InvestigationFinding", scope, [("change_key", "=", change_key)]), known_by)
        rows += [p for p in (pending or {}).values() if p.get("_label") == "InvestigationFinding"
                 and p.get("change_key") == change_key and p.get("scope_id") == scope]
        return sorted({r["id"]: r for r in rows}.values(), key=lambda r: r["id"])

    def _prerequisites(self, scope: str, cr: dict, *, known_by, cutoff=None, pending=None) -> dict[str, dict]:
        """The research-derived kinds' prerequisites (investigation.py) and whether this version
        of the change was already investigated. {kind: {"unmet", "config", ["investigated" or
        "previous_finding"]}}."""
        cfg = INV.validate_config(self.investigation_config)
        out = INV.prerequisites(self._investigation_data(scope, cr, known_by=known_by, cutoff=cutoff,
                                                         pls=getattr(self, "_last_pls", None), pending=pending), cfg)
        for f in self._findings(scope, cr["logical_id"], known_by, pending):
            k = f["investigation_kind"]
            if k in out:
                out[k]["investigated" if f["change_id"] == cr["id"] else "previous_finding"] = f["id"]
        return out

    def adoption_refusal(self, ad: dict, grants: list[dict], scope: str) -> str | None:
        """Why one `science_adoption` request cannot take effect, or None when it does: the adopter's
        `adopt_science_release` grant when the adoption was made, the exact registry loaded, and the
        release admissible for this store. The one rule for both reasoning and command outcomes."""
        g, why = A.authorise(grants, actor_id=ad["adopted_by"], operation="adopt_science_release", scope_id=scope,
                             at=ad["available_at" + U], known_at=ad["available_at" + U])
        if g is None:
            return f"adoption_not_authorised:{why}"
        reg = (self.science or {}).get(ad["registry_hash"])
        if reg is None or reg.content_hash() != ad["registry_hash"]:
            return "registry_unavailable"
        from ..science import governance as SG
        refused = SG.adoption_admissible(reg, self.store_mode())
        return f"adoption_refused:{refused}" if refused else None

    def store_mode(self) -> str:
        """The household store's mode (SYNTHETIC_LAB, RESEARCH_REPLAY, WHAT_IF)."""
        return self.store.mode

    def _family_science(self, family: str) -> dict | None:
        sci = getattr(self, "_sci", None)
        if sci is None:
            return None
        out = {k: v for k, v in sci.items() if k not in ("families", "evidence_candidates", "spaces",
                                                          "boundary_details", "retracted_boundaries")}
        if sci["status"] == "applied":
            f = sci["families"][family]
            from ..science import reasoning as SR
            out.update(candidate_propositions=SR.candidate_propositions(
                           f["templates"], family=family, spaces=sci["spaces"], requirements=R.REQUIREMENTS[family],
                           blocked=sci["blocked_promotions"]) if family != "H6" else [],
                       templates=f["templates"], rationale=f["rationale"],
                       cited=sorted({r["object_id"] for r in f["refs"]} | {x["ref"] for x in f["rationale"]}
                                    | set(sci["boundaries"] if family == "H5" else ())))
        return out

    def _nbe_science(self, cands: list[dict], suitability=None, changed=False) -> dict | None:
        sci = getattr(self, "_sci", None)
        if sci is None:
            return None
        if sci["status"] != "applied":
            return {k: v for k, v in sci.items() if k in ("role", "contributes", "adoption_id", "registry_release",
                                                          "registry_hash", "status")}
        from ..science import reasoning as SR
        return SR.nbe_context(sci, cands, suitability=suitability, selection_changed=changed)

    def _with_rationale(self, req: dict, family: str) -> dict:
        """Science may add a rationale to a requirement; it never changes what is required."""
        sci = self._family_science(family)
        if not sci or sci["status"] != "applied" or not sci.get("rationale"):
            return req
        return {**req, "scientific_rationale": [{"text": r["text"], "ref": r["ref"],
                                                 **({"review_basis": r["review_basis"]} if "review_basis" in r else {})}
                                                for r in sci["rationale"]]}

    def _independence(self, ids_: list[str], fmap: dict[str, dict], labels: dict[str, str]) -> dict:
        facts = [fmap[i] for i in ids_ if i in fmap]
        pairs = I.reporter_pairs(facts, getattr(self, "_verify", None))
        others = [i for i in ids_ if i not in fmap]
        for i, x in enumerate(sorted(ids_)):
            for y in sorted(ids_)[i + 1:]:
                if x in fmap and y in fmap:
                    continue
                pairs.append({"a": x, "b": y, "category": "independence_unknown",
                              "basis": "different_evidence_kinds_lineage_not_compared"})
        circular = I.circular({i: [labels.get(i, "")] for i in ids_})
        return {"pairs": pairs, **I.groups(sorted(ids_), pairs), "circular": circular,
                "non_fact_inputs": sorted(others)}

    def _finding_fitness(self, f: dict, cr: dict, known_by, pending: dict | None = None) -> dict:
        """Whether a finding is fit for current use as known at `known_by`: it must be about this
        version of the change, and no input may have been replaced by a later version (R30).
        One read per input label; this pass's unwritten versions count."""
        replaced = []
        for label, ids_ in sorted((_norm(f.get("input_labels")) or {}).items()):
            lids = {i.rsplit("@", 1)[0]: int(i.rsplit("@", 1)[1]) for i in ids_ if "@" in i}
            newest: dict[str, int] = {}
            rows = self.store.select(self._r, label, [("logical_id", "in", sorted(lids))],
                                     scope_ids=[cr["scope_id"]]) if lids else []
            rows += [p for p in (pending or {}).values() if p.get("_label") == label and p.get("logical_id") in lids]
            for r in rows:
                if r["logical_id"] in lids and (r.get("known_by_utc") or r["recorded_at_utc"]) <= known_by:
                    newest[r["logical_id"]] = max(newest.get(r["logical_id"], 0), r["version"])
            replaced += sorted(f"{lid}@{v}" for lid, v in lids.items() if newest.get(lid, v) > v)
        why = (["change_record_revised"] if f["change_id"] != cr["id"] else []) + \
            (["inputs_superseded"] if replaced else [])
        return {"fit_for_current_use": not why, **({"not_fit_because": why} if why else {}),
                **({"inputs_superseded": replaced} if replaced else {})}

    @staticmethod
    def _analytical(findings: list[dict], family: str, fitness: dict) -> list[dict]:
        """The executed investigations that bear on one family's question, as listed on its
        hypothesis. They never count toward its state (a derived finding is not new evidence and
        an executed investigation resolves nothing). A finding about an earlier version of the
        change, or resting on a replaced input, is listed as not fit for current use; it keeps its
        identity and its history (R30)."""
        out = []
        for f in findings:
            tests = [t for t in (_norm(f["tests"]) or []) if t[0] == family]
            if tests:
                out.append({"id": f["id"], "kind": f["investigation_kind"], "tests": tests, "outcome": f["outcome"],
                            "answer": f["answer"], "reason": f["reason"], "evidence_class": f["evidence_class"], "new_source": False,
                            "independent_corroboration": False, "counts_toward_state": False,
                            "limitations": f["limitations"], "config": f["config"], "inputs": len(f["input_ids"]),
                            **fitness[f["id"]]})
        return out

    def _hypothesis(self, cr, a, fam, fmap, consulted, pl_used, *, cutoff, known_by, seq, trigger, pending,
                    findings=()):
        scope = cr["scope_id"]
        lid = self._oid(cr, "hypothesis", fam["family"])
        prop = fam.get("proposition")
        contributions = [c for c in a["contributions"] if c["family"] == fam["family"]]
        gaps = [g for g in a["gaps"] if g["family"] == fam["family"]]
        counted = sorted({c["evidence_id"] for c in contributions if c["role"] in
                          ("supports", "contradicts", "coverage_basis") and c["family"] == fam["family"]})
        labels = {i: ("ContextFact" if i in fmap else "ChangeRecord" if i == cr["id"] else
                      "CoverageVerification" if ":coverage_verification:" in i else "PlacementVerification")
                  for i in counted}
        content = {"family_key": fam["key"], "applicability": fam["applicability"],
                   "applicability_reason": fam["applicability_reason"],
                   "factor": prop["factor"] if prop else None,
                   "presence_status": prop["presence"]["status"] if prop else None,
                   "presence_reason": prop["presence"]["reason"] if prop else None,
                   "relationship_status": prop["relationship"]["status"] if prop else None,
                   "relationship_reason": prop["relationship"]["reason"] if prop else None,
                   "relationship_scope": prop["relationship"].get("scope") if prop else None,
                   "conflict": bool(prop and (prop["presence"]["conflict"] or prop["relationship"]["conflict"])),
                   "requirements": self._with_rationale(prop["requirements"], fam["family"]) if prop else None,
                   "science_context": self._family_science(fam["family"]),
                   "gaps": gaps, "contributions": contributions,
                   "independence": self._independence(counted, fmap, labels),
                   "input_ids": sorted({cr["id"], *consulted, *pl_used, *(f["id"] for f in findings)}),
                   "spaces": list(cr.get("spaces") or []),
                   "analytical_findings": list(findings) or None}
        prev = self._latest("Hypothesis", lid, scope, pending)
        if prev is not None and not prev.get("stale") and prev["change_id"] == cr["id"] and all(
                _sem(prev.get(k)) == _sem(content[k]) for k in HYP_SEMANTIC):
            return [], [], prev
        if prev is not None and prev["cutoff" + U] > cutoff:
            cutoff = prev["cutoff" + U]                       # a newer version never knows less
        node, nodes, edges = self._version("Hypothesis", lid, cr, prev, {**content, "family": fam["family"],
                                           "event_start_utc": cr["event_start" + U],
                                           "event_end_utc": cr["event_end" + U]},
                                           cutoff=cutoff, known_by=known_by, seq=seq, trigger=trigger,
                                           deps=content["input_ids"], pending=pending)
        nid = node["id"]
        edges.append(EdgeOp("ABOUT_CHANGE", nid, cr["id"]))
        if prop:
            for part in R.PARTS:
                for e in prop[part]["supporting"]:
                    edges.append(EdgeOp("SENSING_BASIS" if e == cr["id"] else PART_EDGE[(part, "supports")], nid, e))
                for e in prop[part]["contradicting"]:
                    edges.append(EdgeOp(PART_EDGE[(part, "contradicts")], nid, e))
        for d in content["input_ids"]:
            if ":coverage_verification:" in d:
                edges.append(EdgeOp("COVERAGE_VERIFIED_BY", nid, d))
        for p_ in content["independence"]["pairs"]:
            if p_.get("verification_id"):
                edges.append(EdgeOp("INDEPENDENCE_VERIFIED_BY", nid, p_["verification_id"]))
        for c in contributions:
            if c["role"] == "unverified":
                edges.append(EdgeOp("CONTEXT_FOR", nid, c["evidence_id"]))
            elif c["role"] == "excluded":
                edges.append(EdgeOp("EXCLUDED_CONTEXT", nid, c["evidence_id"]))
        return nodes, sorted(set(edges), key=lambda e: (e.type, e.src, e.dst)), node

    def _recommend(self, cr, a, hyp_nodes, fmap, facts, grants, *, cutoff, known_by, seq, trigger, pending):
        scope = cr["scope_id"]
        urgent = self._urgent(scope, pending, known_by)
        unavailable = frozenset(f["value_text"] for f in facts if f["predicate"] == UNAVAILABLE_PREDICATE
                                and f["valid_from" + U] <= cutoff
                                and (f.get("valid_to" + U) is None or f["valid_to" + U] > cutoff))
        prereq = self._prerequisites(scope, cr, known_by=known_by, cutoff=cutoff, pending=pending)
        cands = N.candidates(a, grants=grants, scope_id=scope, now=cutoff, facts=fmap, prerequisites=prereq,
                             urgent_cases=[{"case_key": c["case_key"], "case_scope": list(c.get("case_scope") or [])}
                                           for c in urgent], unavailable=unavailable,
                             contracts=N.validate_contracts(self.nbe_contracts))
        sel = N.select(cands)
        suit, changed = None, False
        sci = getattr(self, "_sci", None)
        if sci is not None and sci["status"] == "applied":
            from ..science import reasoning as SR
            cands, suit = SR.nbe_suitability(sci, cands, N.validate_contracts(self.nbe_contracts))
            narrowed = N.select(cands)
            changed = [k for k in ("status", "recommended", "deferred", "excluded") if narrowed[k] != sel[k]]
            sel = narrowed
        by_fam = {h["family"]: h["id"] for h in hyp_nodes}
        rec_ids = {(r["kind"], r.get("actor")) for r in sel["recommended"]}
        tests = sorted({by_fam[t[0]] for c in cands if (c["kind"], c.get("actor")) in rec_ids
                        for t in c.get("tests", []) if t[0] in by_fam})
        content = {"status": sel["status"], "recommended": sel["recommended"], "candidates": sel["candidates"],
                   "selection": {k: sel[k] for k in ("tied", "operational_order", "deferred", "excluded",
                                                     "rule_version") + (("abstain_detail",) if "abstain_detail" in sel
                                                                        else ())},
                   "hypothesis_ids": sorted(h["id"] for h in hyp_nodes),
                   "care_case_ids": [c["id"] for c in urgent], "abstain_reason": sel.get("abstain_reason"),
                   "science_context": self._nbe_science(cands, suit, changed)}
        lid = self._oid(cr, "evidence_recommendation")
        prev = self._latest("EvidenceRecommendation", lid, scope, pending)
        if prev is not None and not prev.get("stale") and prev["change_id"] == cr["id"] and all(
                _sem(prev.get(k)) == _sem(content[k]) for k in REC_SEMANTIC):
            return [], [], prev["id"]
        if prev is not None and prev["cutoff" + U] > cutoff:
            cutoff = prev["cutoff" + U]
        node, nodes, edges = self._version("EvidenceRecommendation", lid, cr, prev, content, cutoff=cutoff,
                                           known_by=known_by, seq=seq, trigger=trigger,
                                           deps=content["hypothesis_ids"], pending=pending)
        edges += [EdgeOp("TESTS", node["id"], h) for h in tests]
        edges += [EdgeOp("CONSTRAINED_BY", node["id"], c) for c in content["care_case_ids"]]
        return nodes, edges, node["id"]

    # ------------------------------------------------------------------ versions
    def _oid(self, cr: dict, kind: str, *parts) -> str:
        ns, rel = ids.release_of(cr["scope_id"])
        return ids.make(ns, rel, kind, content_hash([cr["logical_id"], *parts])[:32])

    def _version(self, label, lid, cr, prev, content, *, cutoff, known_by, seq, trigger, deps, pending
                 ) -> tuple[dict, list[NodeOp], list[EdgeOp]]:
        version = 1 if prev is None else prev["version"] + 1
        nid = ids.node_id(lid, version)
        ns, rel = ids.release_of(cr["scope_id"])
        now = self.obs._clock()
        props = {k: (json.dumps(v, sort_keys=True, default=canon_value) if k in JSON_FIELDS else v)
                 for k, v in content.items() if v is not None}
        rule = R.RULE_VERSION if label == "Hypothesis" else N.RULE_VERSION
        node = {"id": nid, "logical_id": lid, "version": version, "origin": self.store.mode, "dataset_id": ns,
                "release": rel, "recorded_at_utc": now, "computed_at_utc": now, "scope_id": cr["scope_id"],
                "scope_kind": "household", "change_id": cr["id"], "change_key": cr["logical_id"],
                "rule_version": rule, "trigger": trigger, "cutoff_utc": cutoff, "known_by_utc": known_by,
                "knowledge_seq": seq, **props}
        edges = [EdgeOp("DEPENDS_ON", nid, d) for d in sorted(set(deps))]
        if prev is not None:
            edges.append(EdgeOp("SUPERSEDES", nid, prev["id"]))
        pending[lid] = {**node, "_label": label}
        return node, [NodeOp(label, nid, node)], edges

    # ------------------------------------------------------------------ evidence requests
    def request_lid(self, scope: str, request_key: str) -> str:
        ns, rel = ids.release_of(scope)
        return ids.make(ns, rel, "evidence_request", content_hash([scope, request_key])[:32])

    def apply_request_event(self, ev: dict, *, seq: int, trigger: str) -> tuple[list, list, dict]:
        """One evidence request event: a new EvidenceRequest version (applied or refused)."""
        scope = ev["scope_id"]
        lid = self.request_lid(scope, ev["request_key"])
        prev = self._latest("EvidenceRequest", lid, scope, {})
        grants = [g for g in self._sel("ConsentGrant", scope) if g["recorded_at_utc"] <= ev["recorded_at_utc"]]
        rec_id = (list(ev.get("recommendation_id") or []) or [None])[0] if prev is None else prev["recommendation_id"]
        # Scoped reads only (Phase 7G): an object of another household is absent here, so the
        # refusal cannot reveal that it exists.
        rec = self._in_scope([rec_id], scope).get(rec_id) if rec_id else None
        if rec is not None and rec.get("label") != "EvidenceRecommendation":
            rec = None
        if rec is not None:
            rec = {**rec, "candidates": _norm(rec.get("candidates"))}
        evidence, change, latest_v = {}, None, {}
        if ev["event"] == "fulfil" and prev is not None:
            evidence = self._in_scope(list(ev.get("evidence_ids") or []), scope)
            for n in evidence.values():
                rows = self.store.select(self._r, n["label"], [("logical_id", "=", n["logical_id"])],
                                         scope_ids=[scope])
                latest_v[n["logical_id"]] = max([r["version"] for r in rows
                                                 if r["recorded_at_utc"] <= ev["recorded_at_utc"]] or [0])
            change = self._request_change(scope, prev["change_key"], ev["recorded_at_utc"])
        if ev["event"] == "execute" and prev is not None:
            change = self._request_change(scope, prev["change_key"], ev["recorded_at_utc"])
        nxt, refusal, assessed = Q.judge(ev, prev, grants, recommendation=rec, evidence=evidence, change=change,
                                         latest=latest_v)
        finding_ops, finding_edges, unmet = [], [], None
        if ev["event"] == "execute" and refusal is None:
            nxt, finding_ops, finding_edges, assessed, unmet = self._execute(ev, prev, rec, grants, seq=seq,
                                                                             trigger=trigger)
        if prev is None and refusal is not None:
            return [], [], {"evidence_request": None, "refused": refusal}
        g = None
        if refusal is None:
            g, _ = A.authorise(grants, actor_id=ev["actor_id"], operation=Q.OPERATION[ev["event"]], scope_id=scope,
                               at=ev["occurred_at" + U], known_at=ev["available_at" + U])
        version = 1 if prev is None else prev["version"] + 1
        nid = ids.node_id(lid, version)
        ns, rel = ids.release_of(scope)
        now = self.obs._clock()
        fulfilled = ([o.id for o in finding_ops] if ev["event"] == "execute" else sorted(ev.get("evidence_ids") or [])) \
            if nxt == "FULFILLED" else list((prev or {}).get("fulfilled_by") or [])
        node = {"id": nid, "logical_id": lid, "version": version, "origin": self.store.mode, "dataset_id": ns,
                "release": rel, "recorded_at_utc": now, "computed_at_utc": now, "scope_id": scope,
                "scope_kind": "household", "rule_version": Q.RULE_VERSION, "trigger": trigger,
                "cutoff_utc": _max(ev["available_at" + U], prev and prev["cutoff" + U]),
                "known_by_utc": _max(ev["recorded_at_utc"], prev and prev["known_by_utc"]), "knowledge_seq": seq,
                "request_key": ev["request_key"], "state": nxt or prev["state"], "event": ev["event"],
                "event_id": ev["id"], "applied": refusal is None, "actor_id": ev["actor_id"],
                "change_key": prev["change_key"] if prev else ev["change_key"], "recommendation_id": rec_id,
                "candidate_kind": prev["candidate_kind"] if prev else ev["candidate_kind"],
                "requested_at_utc": prev["requested_at_utc"] if prev else ev["available_at" + U],
                "fulfilled_by": fulfilled,
                **({"candidate_actor": (prev or ev).get("candidate_actor")} if (prev or ev).get("candidate_actor")
                   else {}),
                **({"evidence_assessment": json.dumps(assessed, sort_keys=True)} if assessed else {}),
                **({"outcomes": sorted({a["outcome"] for a in assessed if a["qualified"]})}
                   if nxt == "FULFILLED" and refusal is None else {}),
                **({"from_state": prev["state"]} if prev else {}),
                **({"refusal": refusal} if refusal else {}),
                **({"grant_id": g["id"]} if g else {}),
                **({"family": (prev or ev).get("family")} if (prev or ev).get("family") else {}),
                **({"reason": f"prerequisite:{unmet[0]}"} if unmet else
                   {"reason": ev["reason"]} if ev.get("reason") else {})}
        edges = [EdgeOp("DEPENDS_ON", nid, ev["id"]), EdgeOp("APPLIED_REQUEST_EVENT", nid, ev["id"]),
                 EdgeOp("FOR_RECOMMENDATION", nid, rec_id)]
        if prev is not None:
            edges.append(EdgeOp("SUPERSEDES", nid, prev["id"]))
        edges += [EdgeOp("FULFILLED_BY", nid, i) for i in (fulfilled if nxt == "FULFILLED" else [])]
        for o in finding_ops:
            o.props["request_id"] = nid
        return finding_ops + [NodeOp("EvidenceRequest", nid, node)], finding_edges + edges, \
            {"evidence_request": nid, "state": node["state"], "refusal": refusal,
             **({"investigation_finding": finding_ops[0].id} if finding_ops else {}),
             **({"unmet_prerequisites": unmet} if unmet else {})}

    def _execute(self, ev: dict, prev: dict, rec: dict | None, grants: list[dict], *, seq: int, trigger: str):
        """Run one accepted investigation (investigation.py) at the event's horizon: the records
        known when the event was recorded and available by its time. Unmet prerequisites:
        UNOBTAINABLE, no finding. Met: one InvestigationFinding version with every input version.
        Returns (state, finding nodes, finding edges, assessment, unmet prerequisites)."""
        scope, kind = ev["scope_id"], prev["candidate_kind"]
        known_by, cutoff = ev["recorded_at_utc"], ev["available_at" + U]
        rows = [r for r in self.store.select(self._r, "ChangeRecord", [("logical_id", "=", prev["change_key"])],
                                             scope_ids=[scope]) if (r.get("known_by_utc") or r["recorded_at_utc"]) <= known_by]
        cr = max(rows, key=lambda r: r["version"])
        cfg = INV.validate_config(self.investigation_config)
        data = self._investigation_data(scope, cr, known_by=known_by, cutoff=cutoff)
        unmet = INV.prerequisites(data, cfg)[kind]["unmet"]
        if unmet:
            return "UNOBTAINABLE", [], [], [], unmet
        res = INV.analyse(kind, data, cfg)
        cand = next((c for c in (rec or {}).get("candidates") or [] if c["kind"] == kind
                     and c.get("actor") == prev.get("candidate_actor")), None) or {}
        contract = N.DISCRIMINATION[kind]
        g, _ = A.authorise(grants, actor_id=ev["actor_id"], operation="run_investigation", scope_id=scope,
                           at=ev["occurred_at" + U], known_at=cutoff)
        ns, rel = ids.release_of(scope)
        lid = ids.make(ns, rel, "investigation_finding", content_hash([scope, ev["request_key"]])[:32])
        fid = ids.node_id(lid, 1)
        labels: dict[str, list] = {}
        for n in self.store.get(self._r, res["input_ids"], scope_ids=[scope]).values():
            labels.setdefault(n["label"], []).append(n["id"])
        sci = _norm((rec or {}).get("science_context")) or None
        now = self.obs._clock()
        node = {"id": fid, "logical_id": lid, "version": 1, "origin": self.store.mode, "dataset_id": ns, "release": rel,
                "recorded_at_utc": now, "computed_at_utc": now, "scope_id": scope, "scope_kind": "household",
                "rule_version": INV.RULE_VERSION, "trigger": trigger, "cutoff_utc": cutoff, "known_by_utc": known_by,
                "knowledge_seq": seq, "event_start_utc": cr["event_start" + U], "event_end_utc": cr["event_end" + U],
                "change_id": cr["id"], "change_key": cr["logical_id"], "request_key": ev["request_key"],
                "request_id": None, "event_id": ev["id"], "investigation_kind": kind,
                "tests": json.dumps(cand.get("tests") or [list(t) for t in contract["tests"]]),
                "outcome": res["outcome"], "reason": res["reason"],
                "answer": contract[{"support": "support", "contradict": "contradict"}.get(res["outcome"], "unresolved")],
                "measures": json.dumps(res["measures"], sort_keys=True, default=canon_value),
                "input_ids": res["input_ids"], "input_labels": json.dumps({k: sorted(v) for k, v in labels.items()},
                                                                          sort_keys=True),
                "evidence_class": INV.EVIDENCE_CLASS, "new_source": False, "independent_corroboration": False,
                "source_overlap": INV.SOURCE_OVERLAP[kind], "limitations": contract["cannot_establish"],
                "config": INV.config_ref(cfg), "config_status": cfg["status"],
                "config_values": json.dumps(cfg["values"], sort_keys=True), "executed_by": ev["actor_id"],
                "grant_id": g["id"] if g else None,
                **({"scientific_narrowing": json.dumps(cand["scientific_narrowing"], sort_keys=True)}
                   if cand.get("scientific_narrowing") else {}),
                **({"science_basis": json.dumps({k: sci.get(k) for k in ("adoption_id", "registry_hash", "suitability_rule",
                                                                     "review_basis") if sci.get(k)}, sort_keys=True)}
                   if sci and sci.get("registry_hash") else {})}
        edges = [EdgeOp("DEPENDS_ON", fid, i) for i in res["input_ids"]] + [EdgeOp("DEPENDS_ON", fid, ev["id"])]
        assessed = [{"id": fid, "received": True, "relevant": True, "qualified": True, "outcome": res["outcome"],
                     "reason": None, "evidence_class": INV.EVIDENCE_CLASS, "new_source": False}]
        return "FULFILLED", [NodeOp("InvestigationFinding", fid, node)], edges, assessed, None

    def _in_scope(self, ids_: list[str], scope: str) -> dict[str, dict]:
        """The named nodes that belong to this household. A node of another household is treated
        exactly like a missing one (the store's scoped read refuses it; that refusal is not passed
        on), so nothing downstream can tell the two apart."""
        from ..governance.gateway import AccessDenied
        out = {}
        for i in ids_:
            try:
                n = self.store.get(self._r, [i], scope_ids=[scope]).get(i)
            except AccessDenied:
                continue
            if n is not None and n.get("scope_id") == scope:
                out[i] = n
        return out

    def _request_change(self, scope: str, change_key: str, known_by) -> dict | None:
        """The interval, spaces and channels of the change a request is about, as known at the event
        (latest ChangeRecord version recorded by then; channels placed in its spaces during it)."""
        rows = [r for r in self.store.select(self._r, "ChangeRecord", [("logical_id", "=", change_key)],
                                             scope_ids=[scope])
                if (r.get("known_by_utc") or r["recorded_at_utc"]) <= known_by]   # derived: knowledge horizon
        if not rows:
            return None
        cr = max(rows, key=lambda r: r["version"])
        start, end = cr["event_start" + U], cr["event_end" + U]
        spaces = list(cr.get("spaces") or [])
        self._placements(scope, spaces, start, end, cutoff=known_by, known_by=known_by)
        return {"interval": (start, end), "spaces": spaces,
                "channels": sorted({p["channel_id"] for p in self._last_pls})}

    def evidence_requests(self, grant: Grant, change_key: str, scope: str) -> list[dict]:
        """Every evidence request for one observed change: latest version, with its history.
        A request whose event is still queued reads pending_revision, values withheld."""
        from ..governance.gateway import AccessDenied
        from ..observability.watch import open_changes
        rows = self.store.select(grant, "EvidenceRequest", [("change_key", "=", change_key)], scope_ids=[scope])
        queued = set()
        for c in open_changes(self.store, self._r):
            try:
                n = self.store.get(self._r, [c["subject_id"]], scope_ids=[scope]).get(c["subject_id"])
            except AccessDenied:
                continue
            if n is not None and n["label"] == "EvidenceRequestEvent" and n.get("scope_id") == scope:
                queued.add(self.request_lid(scope, n["request_key"]))
        by: dict[str, list] = {}
        for r in rows:
            by.setdefault(r["logical_id"], []).append(r)
        out = []
        for lid, vs in sorted(by.items()):
            vs.sort(key=lambda r: r["version"])
            r = vs[-1]
            head = {"label": "EvidenceRequest", "id": r["id"], "version": r["version"],
                    "cutoff": canon_value(r["cutoff" + U]), "computed_at": canon_value(r["computed_at_utc"]),
                    "rule_version": r["rule_version"], "is_evidence": False}
            if lid in queued:
                out.append({**head, "freshness": "pending_revision", "withheld_values": True})
                continue
            body = {k: _norm(r[k]) for k in REQ_BODY if k in r and k != "requested_at_utc"}
            if r.get("requested_at_utc") is not None:
                body["requested_at"] = canon_value(r["requested_at_utc"])
            out.append({**head, "freshness": "current", **body,
                        "history": [{"version": v["version"], "event": v["event"], "state": v["state"],
                                     "applied": v["applied"], **({"refusal": v["refusal"]} if v.get("refusal") else {})}
                                    for v in vs]})
        return out

    def investigation_findings(self, grant: Grant, change_key: str, scope: str, *, as_of=None) -> list[dict]:
        """The recorded results of executed investigations for one observed change, read with the
        caller's grant. Each names its inputs, its configuration and what it cannot establish; a
        finding is never new evidence (investigation.py).
          - Current read: while the change's hypotheses are pending revision, values are withheld
            (`pending_revision`); otherwise `current`, with whether the finding is fit for current
            use (it must be about the newest version of the change, with no input replaced).
          - Historical read (`as_of`): the findings with cut-offs up to it, as in `read`, labelled
            historical, with today's fitness alongside (`current_fit_for_use`)."""
        from ..memory.engine import _utc
        cut = _utc(as_of) if as_of is not None else None
        rows = [r for r in self.store.select(grant, "InvestigationFinding", [("change_key", "=", change_key)],
                                             scope_ids=[scope]) if cut is None or r["cutoff" + U] <= cut]
        if not rows:
            return []
        hyp = {h["logical_id"] for h in self._sel("Hypothesis", scope, [("change_key", "=", change_key)])}
        pending = sorted(set(self.pending(scope)) & hyp)
        crs = self._sel("ChangeRecord", scope, [("logical_id", "=", change_key)])
        cr = max(crs, key=lambda c: c["version"]) if crs else None
        never = dt.datetime.max.replace(tzinfo=dt.timezone.utc)
        out = []
        for r in sorted(rows, key=lambda r: r["id"]):
            head = {"label": "InvestigationFinding", "id": r["id"], "version": r["version"],
                    "cutoff": canon_value(r["cutoff" + U]), "computed_at": canon_value(r["computed_at_utc"]),
                    "rule_version": r["rule_version"], "is_new_evidence": False}
            if cut is None and pending:
                out.append({**head, "freshness": "pending_revision", "withheld_values": True})
                continue
            fit = self._finding_fitness(r, cr, never) if cr is not None else \
                {"fit_for_current_use": False, "not_fit_because": ["change_record_unavailable"]}
            body = {k: _norm(r[k]) for k in FINDING_BODY if k in r}
            if cut is None:
                out.append({**head, "freshness": "current", **body, **fit})
            else:
                out.append({**head, "historical": True, **body,
                            "current_fit_for_use": fit["fit_for_current_use"],
                            **({"current_not_fit_because": fit["not_fit_because"]} if "not_fit_because" in fit else {})})
        return out

    # ------------------------------------------------------------------ revision entry point
    def after(self, change: dict, scope: str, nodes: list[NodeOp], *, horizon=None) -> tuple[list, list, dict]:
        """Selective revision after one pass. Which changes are reassessed:
          - a ChangeRecord version written in this pass: that change;
          - a context fact: the changes whose interval overlaps the fact's validity;
          - a grant or a placement verification: the household's changes (authority and placement
            are read per household); content that does not change writes nothing;
          - a care case version in this pass: the household's recommendations (obligations).
        Other households are never read."""
        pending = {x.props.get("logical_id", x.id): {**x.props, "_label": x.label} for x in nodes}
        seq = change_seq(change["id"])
        subject = self.store.get(self._r, [change["subject_id"]], scope_ids=None).get(change["subject_id"])
        targets: dict[str, str] = {}
        for p in pending.values():
            if p["_label"] == "ChangeRecord" and p.get("scope_id") == scope:
                targets[p["logical_id"]] = "change_record_revised"
        for p in pending.values():
            if p["_label"] == "InvestigationFinding" and p.get("scope_id") == scope:
                targets.setdefault(p["change_key"], "investigation_finding_recorded")
        crs = {c["logical_id"]: c for c in self.changes(scope, pending)}
        lbl = (subject or {}).get("label")
        if lbl == "ContextFact" and subject.get("scope_id") == scope and \
                subject["predicate"] in R.CONTEXT_PREDICATES + (UNAVAILABLE_PREDICATE,):
            for lid, c in crs.items():
                if subject["predicate"] == UNAVAILABLE_PREDICATE or R._overlaps(
                        c["event_start" + U], c["event_end" + U], subject["valid_from" + U],
                        subject.get("valid_to" + U)):
                    targets.setdefault(lid, "context_changed")
        elif lbl in ("ConsentGrant", "PlacementVerification", "CoverageVerification", "IndependenceVerification") \
                and subject.get("scope_id") == scope:
            for lid in crs:
                targets.setdefault(lid, f"{lbl}_changed")
        elif lbl == "MonitorRequest" and subject.get("request_kind") == "science_adoption" \
                and subject.get("scope_id") == scope:
            # Every change of the household is reassessed; a hypothesis whose scientific context
            # is unchanged writes nothing (selective by content).
            for lid in crs:
                targets.setdefault(lid, "science_adoption_changed")
        if any(p["_label"] == "CareCase" and p.get("scope_id") == scope for p in pending.values()):
            for lid in crs:
                targets.setdefault(lid, "care_obligation_changed")
        if not targets:
            return [], [], {}
        known = _max(horizon, *(p.get("known_by_utc") for p in pending.values()),
                     subject and subject.get("recorded_at_utc"))
        avail = subject.get("available_at" + U) if subject else None
        out_n, out_e, acc = [], [], {}
        for lid in sorted(targets):
            cr = crs.get(lid)
            if cr is None:
                continue
            prev = self._latest("EvidenceRecommendation", self._oid(cr, "evidence_recommendation"), scope, {})
            cut = _max(cr["cutoff" + U], prev and prev["cutoff" + U],
                       avail if targets[lid] != "change_record_revised" else None)
            n, e, a = self.assess(cr, cutoff=cut, known_by=_max(known, prev and prev["known_by_utc"]), seq=seq,
                                  trigger=f"change:{change['kind']}:{change['subject_id']}", pending=pending)
            out_n += n
            out_e += e
            acc[lid] = {"why": targets[lid], **a}
        return out_n, out_e, ({"hypothesis": acc} if acc else {})

    # ------------------------------------------------------------------ reading
    def pending(self, scope: str) -> dict[str, str]:
        """logical id -> why it is not current yet. Hypotheses and recommendations rest on memory
        objects (their pending set already follows DEPENDS_ON to dependants), and on context,
        grants, placement verifications and care events of the household still in the queue."""
        from ..governance.gateway import AccessDenied
        from ..observability.watch import open_changes
        out: dict[str, str] = {}
        if self.memory is not None:
            for lid in self.memory._pending(scope):
                out[lid] = "input_pending"
        mine = [r for lbl in ("Hypothesis", "EvidenceRecommendation") for r in latest(self._sel(lbl, scope))]
        for c in open_changes(self.store, self._r):
            try:
                n = self.store.get(self._r, [c["subject_id"]], scope_ids=[scope]).get(c["subject_id"])
            except AccessDenied:
                continue
            if n is None or n.get("scope_id") != scope:
                continue
            relevant = (n["label"] == "ContextFact" and n["predicate"] in R.CONTEXT_PREDICATES
                        + (UNAVAILABLE_PREDICATE,)) or n["label"] in ("ConsentGrant", "PlacementVerification",
                                                                      "CoverageVerification",
                                                                      "IndependenceVerification",
                                                                      "CareAction", "Outcome") \
                or (n["label"] == "EvidenceRequestEvent" and n.get("event") == "execute")
            if not relevant:
                continue
            seq = change_seq(c["id"])
            for r in mine:
                if c["status"] != "failed" and seq is not None and r.get("knowledge_seq") is not None \
                        and seq <= r["knowledge_seq"]:
                    continue                      # already read by this version
                if n["label"] in ("CareAction", "Outcome") and r["label"] == "Hypothesis":
                    continue                      # care events move obligations, never hypotheses
                out.setdefault(r["logical_id"], f"{n['label']}_pending")
        return out

    def read(self, grant: Grant, change_key: str, scope: str, *, as_of=None) -> dict:
        """Hypotheses and next best evidence for one observed change, with the caller's grant.
        Current read: values only for current versions. Historical read (`as_of`): the versions with
        cut-offs up to it, labelled historical, with today's standing alongside."""
        from ..memory.engine import _utc
        cut = _utc(as_of) if as_of is not None else None
        pend = self.pending(scope)
        out = {"change_key": change_key, "hypotheses": [], "recommendation": None}
        for label in ("Hypothesis", "EvidenceRecommendation"):
            rows = self.store.select(grant, label, [("change_key", "=", change_key)], scope_ids=[scope])
            by: dict[str, list] = {}
            for r in rows:
                by.setdefault(r["logical_id"], []).append(r)
            for lid, vs in sorted(by.items()):
                vs.sort(key=lambda r: r["version"])
                chosen = vs if cut is None else [r for r in vs if r["cutoff" + U] <= cut]
                if not chosen:
                    continue
                r, newest = chosen[-1], vs[-1]
                v = self._view(label, r, newest, pend, cut)
                if label == "Hypothesis":
                    out["hypotheses"].append(v)
                else:
                    out["recommendation"] = v
        out["hypotheses"].sort(key=lambda h: h.get("family") or h["id"])
        return out

    def _view(self, label, r, newest, pend, cut) -> dict:
        today = ("superseded" if r["version"] < newest["version"] else "stale" if r.get("stale")
                 else "pending_revision" if r["logical_id"] in pend else "current")
        head = {"label": label, "id": r["id"], "version": r["version"], "family": r.get("family"),
                "cutoff": canon_value(r["cutoff" + U]), "known_by": canon_value(r["known_by_utc"]),
                "knowledge_seq": r.get("knowledge_seq"), "computed_at": canon_value(r["computed_at_utc"]),
                "rule_version": r["rule_version"], "change_id": r["change_id"]}
        body = {k: _norm(r[k]) for k in r if k in BODY[label]}
        if cut is not None:
            return {**head, **body, "historical": True, "current_freshness": today}
        if today == "current":
            return {**head, **body, "freshness": "current"}
        return {**head, "freshness": today, "withheld_values": True,
                **({"pending_reason": pend[r["logical_id"]]} if today == "pending_revision" else {})}

    def history(self, grant: Grant, logical_id: str, scope: str) -> list[dict]:
        rows = []
        for label in ("Hypothesis", "EvidenceRecommendation"):
            rows += self.store.select(grant, label, [("logical_id", "=", logical_id)], scope_ids=[scope])
        return [{"id": r["id"], "version": r["version"], "cutoff": canon_value(r["cutoff" + U]),
                 "trigger": r["trigger"], "change_id": r["change_id"],
                 **{k: _norm(r[k]) for k in r if k in BODY[r["label"]]}} for r in sorted(rows, key=lambda r: r["version"])]


FINDING_BODY = ("change_id", "change_key", "request_key", "request_id", "investigation_kind", "tests", "outcome",
                "answer", "reason", "measures", "input_ids", "evidence_class", "new_source", "independent_corroboration",
                "source_overlap", "limitations", "config", "config_status", "config_values", "executed_by", "grant_id",
                "scientific_narrowing", "science_basis")
BODY = {"Hypothesis": ("family", "family_key", "applicability", "applicability_reason", "factor", "presence_status",
                       "presence_reason", "relationship_status", "relationship_reason", "conflict", "requirements",
                       "gaps", "contributions", "independence", "input_ids", "spaces", "relationship_scope",
                       "science_context", "analytical_findings"),
        "EvidenceRecommendation": ("status", "recommended", "candidates", "selection", "hypothesis_ids",
                                   "care_case_ids", "abstain_reason", "science_context")}
