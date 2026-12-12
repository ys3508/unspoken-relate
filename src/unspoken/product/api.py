"""The engine-level product interface (Phase 8A, ADR-02), contract `unspoken.product/0.1-provisional`.

Before Phase 8, science, What-if, the audits, capability planning, comparable episodes and graph
queries were module functions only (`trace.api.FUTURE`). A transport layer that called them
directly would assemble product behaviour itself. `ProductAPI` promotes them to engine-level
methods on one household runtime, next to the existing `ReadAPI`, so the application service
and HTTP transport only route and serialise.

Rules:
- Every method takes the caller's grant, issued by this household's gateway (the service issues
  it, never the client), and one household scope. Engine reads enforce scope, consent,
  withdrawal, erasure, the label partition and the knowledge horizon; nothing here allows more.
- `ReadAPI` envelopes are passed through unchanged except for an added `provenance` block (R34).
- Nothing here reasons, ranks, fills in a refused value or writes to the household store. What-if
  runs in its own branch store (`whatif.engine`). Commands are not here: they are journalled
  ingest records submitted through the service.
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Callable

from ..audit import labels as LA
from ..audit import selfaudit as SA
from ..capability import planning as P
from ..contracts import enums as E
from ..governance.gateway import AccessDenied, Grant
from ..memory import episodes as EP
from ..science import reasoning as SR
from ..science import registry as RG
from ..trace.api import FRESHNESS, ReadAPI
from ..whatif import branch as WB
from ..whatif import engine as W
from . import graph as GQ
from . import versions as V
from . import whatif_schemas as WS

SCIENCE_QUERIES = ("claims", "explain", "candidate_explanations", "evidence_candidates", "boundaries")
PLAN_FIELDS = {"id": str, "modality": str, "property": str, "spaces": list, "feasibility": str,
               "privacy_intrusion": str, "cost_band": str, "evidence_quality": str}
PLAN_LEVELS = ("low", "medium", "high", "unknown")


class InvalidRequest(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class ProductAPI:
    def __init__(self, runtime, *, registry=None, registry_release: dict | None = None,
                 provenance: Callable[[], dict] | None = None, clock=None) -> None:
        """`runtime`: a `whatif.runtime.Runtime` (store, journal, gateway and every engine).
        `registry`: the adopted science release store (read-only), or None."""
        self.rt = runtime
        self.store, self.journal, self.gw = runtime.store, runtime.journal, runtime.gw
        self.registry, self.registry_release = registry, registry_release
        self.read_api = ReadAPI(self.store, runtime.obs, runtime.memory, self.journal, clock=clock,
                                care=runtime.care, hypothesis=runtime.hyp)
        self._prov = provenance or (lambda: V.provenance(engine=V.engine_commit(), science_release=registry_release,
                                                          fixture=None))

    # ---------------------------------------------------------------- envelopes
    @property
    def synthetic(self) -> bool:
        return self.store.mode in E.SYNTHETIC_MODES

    def env(self, kind: str, data: Any, *, status: str = "engine_result") -> dict:
        return {"contract": V.PRODUCT, "kind": kind, "synthetic": self.synthetic, "status": status, "data": data,
                "provenance": self._prov()}

    def passthrough(self, envelope: dict) -> dict:
        """A ReadAPI envelope, unchanged apart from the added provenance block."""
        return {**envelope, "provenance": self._prov()}

    def _check(self, grant: Grant, scope_id: str, kinds=frozenset({"derived"})) -> None:
        """The caller's grant must be this gateway's and cover the scope (refusal raised, never hidden)."""
        self.gw.verify(grant, "read", store_id=self.store.store_id, mode=self.store.mode,
                       record_kinds=frozenset(kinds), scope_ids=frozenset({scope_id}))

    # ---------------------------------------------------------------- ReadAPI (unchanged semantics)
    def read(self, kind: str, *args, **kw) -> dict:
        method = {"observation_assessment": self.read_api.observation_assessment,
                  "assessment_history": self.read_api.assessment_history, "explain": self.read_api.explain,
                  "coverage": self.read_api.coverage, "monitoring_summary": self.read_api.monitoring_summary,
                  "memory_objects": self.read_api.memory_objects, "lineage": self.read_api.lineage,
                  "shared_ancestry": self.read_api.shared_ancestry, "receipt": self.read_api.receipt,
                  "care": self.read_api.care_view, "care_case_history": self.read_api.care_case_history,
                  "hypotheses": self.read_api.hypotheses, "hypothesis_history": self.read_api.hypothesis_history,
                  "evidence_requests": self.read_api.evidence_requests,
                  "investigation_findings": self.read_api.investigation_findings}.get(kind)
        if method is None:
            raise InvalidRequest(f"unknown_read:{kind}")
        return self.passthrough(method(*args, **kw))

    def care_policy(self, policy_id: str, version: str) -> dict:
        return self.passthrough(self.read_api.care_policy(policy_id, version))

    # ---------------------------------------------------------------- science (R41: read-only)
    def _registry(self):
        if self.registry is None:
            return None
        return self.registry

    def science_registry(self, grant: Grant, scope_id: str, query: str, **p) -> dict:
        """Browse the adopted, release-pinned registry. Unreviewed items are labelled by the
        registry itself (`review_depth`, status). No registry: `registry_unavailable`."""
        self._check(grant, scope_id)
        reg = self._registry()
        if reg is None:
            return self.env("science_registry", {"status": "registry_unavailable", "query": query},
                            status="unavailable")
        if query not in SCIENCE_QUERIES:
            raise InvalidRequest(f"unknown_science_query:{query}")
        if query == "explain":
            data = RG.explain_scientific_context(reg, _req(p, "object_id"))
        elif query == "boundaries":
            data = RG.get_boundaries(reg, modality=p.get("modality"), prop=p.get("prop"), scenario=p.get("scenario"))
        elif query == "claims":
            data = RG.claims(reg, _req(p, "scenario"), layer=p.get("layer"))
        elif query == "candidate_explanations":
            data = RG.get_candidate_explanations(reg, _req(p, "scenario"),
                                                 include_unreviewed=bool(p.get("include_unreviewed")))
        else:
            data = RG.get_evidence_candidates(reg, _req(p, "scenario"),
                                              include_unreviewed=bool(p.get("include_unreviewed")))
        return self.env("science_registry", {"query": query, "release": self.registry_release, "result": data})

    def _household_modalities(self, grant: Grant, scope_id: str) -> set[str]:
        chans = self.store.select(grant, "Channel", [("scope_id", "=", scope_id)], scope_ids=[scope_id])
        return SR.registry_modalities({c.get("modality") for c in chans if c.get("modality")})

    def science_applicability(self, grant: Grant, scope_id: str, scenario: str, *, prop: str | None = None) -> dict:
        """Is a registry scenario applicable to this household's actual sensing? Modalities come
        from the household's channels, never from the client."""
        self._check(grant, scope_id, {"registry"})
        if self._registry() is None:
            return self.env("science_applicability", {"status": "registry_unavailable"}, status="unavailable")
        mods = self._household_modalities(grant, scope_id)
        status, reason = SR.scenario_applicability(self.registry, scenario, modalities=mods, prop=prop)
        return self.env("science_applicability", {"scenario": scenario, "modalities": sorted(mods), "property": prop,
                                                  "result": [status, reason], "release": self.registry_release})

    def inference_check(self, grant: Grant, scope_id: str, *, prop: str | None, promotion: str) -> dict:
        self._check(grant, scope_id, {"registry"})
        if self._registry() is None:
            return self.env("inference_check", {"status": "registry_unavailable"}, status="unavailable")
        mods = self._household_modalities(grant, scope_id)
        return self.env("inference_check", {"modalities": sorted(mods), "release": self.registry_release,
                                            "result": SR.inference_check(self.registry, modalities=mods, prop=prop,
                                                                         promotion=promotion)})

    # ---------------------------------------------------------------- What-if (R42)
    @staticmethod
    def whatif_schemas() -> dict:
        return {"contract": V.WHATIF_SCHEMAS, "kinds": list(WB.KINDS), "schemas": WS.all_schemas(),
                "roles": list(WS.ROLES), "role_semantics": "presentation_only"}

    def what_if(self, grant: Grant, scope_id: str, operation: dict) -> dict:
        """Validate the operation on the server, then run it in an isolated branch store. A refused
        or invalid operation is a refusal envelope, never an empty success."""
        try:
            kind, params = WS.validate(operation)
        except WS.InvalidOperation as e:
            return self.env("whatif_report", {"status": "refused", "reason": e.code, "detail": e.detail},
                            status="refusal")
        rep = W.what_if(self.store, self.journal, self.gw, grant, scope_id, WB.Operation(kind, params),
                        science=getattr(self.rt.hyp, "science", None))
        status = "hypothetical_result" if rep.get("status") == "reported" else "refusal" \
            if rep.get("status") == "refused" else rep.get("status", "error")
        return self.env("whatif_report", rep, status=status)

    # ---------------------------------------------------------------- audits, planning, episodes
    def self_audit(self, grant: Grant, scope_id: str, *, cutoff: dt.datetime) -> dict:
        return self.env("self_audit", SA.self_audit(self.store, grant, scope_id, cutoff=cutoff,
                                                    registry=self._registry()))

    def capability_plan(self, grant: Grant, scope_id: str, candidates: list[dict], *, cutoff: dt.datetime,
                        evidence_quality: dict | None = None) -> dict:
        """Pareto profile of candidate sensors against this household's own audited sensing
        questions. Candidates are hypothetical; potential capability is never evidence."""
        for c in candidates if isinstance(candidates, list) else [None]:
            if not isinstance(c, dict) or not {"id", "modality", "property"} <= set(c) \
                    or set(c) - set(PLAN_FIELDS) \
                    or any(not isinstance(c[k], PLAN_FIELDS[k]) for k in c):
                raise InvalidRequest("invalid_capability_candidate")
        audit = SA.self_audit(self.store, grant, scope_id, cutoff=cutoff, registry=self._registry())
        plan = P.plan(candidates, audit["sensing_questions"], evidence_quality=evidence_quality)
        return self.env("capability_plan", {"questions": audit["sensing_questions"], "plan": plan,
                                            "statement": "hypothetical capability; not evidence"})

    def comparable_episodes(self, grant: Grant, scope_id: str, change_id: str) -> dict:
        return self.env("comparable_episodes", EP.comparable_episodes(self.store, grant, scope_id, change_id))

    def label_audit(self, grant: Grant, scope_id: str) -> dict:
        """Offline scorer only: the gateway's label partition refuses every other role."""
        return self.env("label_audit", LA.label_audit(self.store, grant, scope_id))

    # ---------------------------------------------------------------- typed graph queries (R40)
    def graph(self, grant: Grant, scope_id: str, operation: str, /, **p) -> dict:
        # `operation` is positional-only: hypothetical_diff's body carries its own `operation` (the
        # What-if operation), which must reach `p` (Gate 4 F4-11).
        if operation not in GQ.OPERATIONS:
            raise InvalidRequest(f"unknown_graph_operation:{operation}")
        s, g = self.store, grant
        if operation == "lineage":
            data = GQ.lineage(s, g, _req(p, "version_id"), scope_id)
        elif operation == "expand":
            data = GQ.expand(s, g, _req(p, "version_id"), scope_id, _req(p, "rel"), depth=p.get("depth"),
                             fanout=p.get("fanout"))
        elif operation == "dependants":
            data = GQ.dependants(s, g, _req(p, "version_id"), scope_id, depth=p.get("depth"), fanout=p.get("fanout"))
        elif operation == "shared_ancestry":
            data = GQ.shared_ancestry(s, g, list(_req(p, "version_ids")), scope_id)
        elif operation == "version_history":
            data = GQ.version_history(s, g, _req(p, "version_id"), scope_id)
        elif operation == "scientific_context":
            data = GQ.scientific_context(s, g, _req(p, "version_id"), scope_id)
        elif operation == "observability_path":
            data = GQ.observability_path(s, g, _req(p, "version_id"), scope_id)
        elif operation == "revision_compare":
            data = GQ.revision_compare(s, g, _req(p, "version_a"), _req(p, "version_b"), scope_id)
        elif operation == "historical_compare":
            data = GQ.historical_compare(s, g, _req(p, "version_id"), scope_id, _req(p, "as_of_a"),
                                         _req(p, "as_of_b"))
        else:   # hypothetical_diff: the comparison of a What-if report, computed by the engine
            rep = self.what_if(g, scope_id, _req(p, "operation"))
            d = rep["data"]
            data = {"operation": "hypothetical_diff", "status": d.get("status"), "result_kind": d.get("result_kind"),
                    "comparison": d.get("comparison"), "hypothetical_records": d.get("hypothetical_records"),
                    "reason": d.get("reason"), "isolation": d.get("isolation"),
                    "statement": "a hypothetical branch, never actual history"}
        return self.env("graph_query", data)

    # ---------------------------------------------------------------- discovery
    def freshness_states(self) -> list[str]:
        return list(FRESHNESS)


def _req(p: dict, key: str):
    if p.get(key) in (None, "", []):
        raise InvalidRequest(f"missing_parameter:{key}")
    return p[key]


def refusal(exc: Exception) -> dict:
    """Error body without any content of the refused object (R37: no disclosure of other households)."""
    if isinstance(exc, AccessDenied):
        return {"type": "access_denied", "code": exc.code}
    if isinstance(exc, LookupError):
        return {"type": "not_found", "code": "not_found"}
    return {"type": "invalid_request", "code": getattr(exc, "code", "invalid_request")}
