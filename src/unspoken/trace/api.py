"""Read-only interface for the product UI (contract `unspoken.read/0.3-provisional`).

A thin facade over the engines' existing reads. It adds no reasoning and writes nothing.
Every response is an envelope:

    {"contract": "unspoken.read/0.3-provisional", "kind": <endpoint>, "synthetic": bool,
     "data": <payload>}

`synthetic` is true only for a SYNTHETIC_LAB store; the UI must show that label. Every read uses
the caller's grant and one household scope. A refusal raises `AccessDenied` (no grant, another
household, consent withdrawn) or `LookupError` (no such version, or it no longer exists, for
example after erasure); the UI shows these states and never fills them in.

0.2 adds Phase 5 care reads: `care` (decision, cases, notifications of one care request),
`care_case_history` and `care_policy`. Writes are never made here: the UI's synthetic commands
are journalled ingest records (see docs/v2/care/command-interface.md).

0.3 adds Phase 6 reads (provisional): `hypotheses` (the competing hypotheses and the next best
evidence for one observed change) and `hypothesis_history`. Every earlier endpoint is unchanged
apart from the contract string. Additive within 0.3 (Phase 6 completion): `evidence_requests`. Hypothesis and recommendation receipts come from `receipt`.

Future modules (scientific evidence, what-if) are not served. `capabilities()` lists them as
`not_implemented`.
"""
from __future__ import annotations

from typing import Any

from ..contracts import enums as E
from ..governance.gateway import Grant
from ..observability.engine import WindowRequest
from .lineage import lineage, shared_ancestry
from .receipt import receipt

CONTRACT = "unspoken.read/0.3-provisional"
FRESHNESS = ("current", "pending_revision", "stale", "superseded", "not_fit_for_current_use")
FUTURE = ("scientific_evidence", "what_if")


class ReadAPI:
    def __init__(self, store, obs, mem, journal=None, *, clock=None, care=None, hypothesis=None) -> None:
        self.store, self.obs, self.mem, self.journal, self.clock = store, obs, mem, journal, clock
        self.care = care
        self.hypothesis = hypothesis
        if hypothesis is not None and mem is not None:
            mem.hypothesis = hypothesis         # receipt fitness reads the hypothesis pending rules

    def _env(self, kind: str, data: Any) -> dict:
        return {"contract": CONTRACT, "kind": kind, "synthetic": self.store.mode in E.SYNTHETIC_MODES, "data": data}

    @staticmethod
    def _req(scope_id, prop, space, start, end, cutoff) -> WindowRequest:
        return WindowRequest(scope_id, prop, space, start, end, cutoff)

    # ---------------------------------------------------------------- what is implemented
    def capabilities(self) -> dict:
        return self._env("capabilities", {
            "implemented": ["observation_assessment", "assessment_history", "coverage", "monitoring_summary",
                            "memory_objects", "lineage", "shared_ancestry", "receipt"]
                           + (["care", "care_case_history", "care_policy"] if self.care is not None else [])
                           + (["hypotheses", "hypothesis_history", "evidence_requests", "investigation_findings"]
                              if self.hypothesis is not None else []),
            "not_implemented": list(FUTURE), "freshness_states": list(FRESHNESS)})

    # ---------------------------------------------------------------- observations and coverage
    def observation_assessment(self, grant: Grant, scope_id, prop, space, start, end, cutoff, *, as_of=None) -> dict:
        """The stored answer to one scoped question (Phase 2). None if it was never asked."""
        return self._env("observation_assessment",
                         self.obs.stored(self._req(scope_id, prop, space, start, end, cutoff), grant, as_of=as_of))

    def assessment_history(self, grant: Grant, scope_id, prop, space, start, end, cutoff) -> dict:
        return self._env("assessment_history",
                         self.obs.history(self._req(scope_id, prop, space, start, end, cutoff), grant))

    def explain(self, grant: Grant, version_id: str, scope_id: str) -> dict:
        return self._env("explain", self.obs.explain(version_id, grant, scope_id))

    def coverage(self, grant: Grant, scope_id, prop, space, start, end, cutoff) -> dict:
        """Technical coverage only: what could be observed. Never a statement about safety."""
        return self._env("coverage", self.obs.coverage(self._req(scope_id, prop, space, start, end, cutoff), grant))

    def monitoring_summary(self, grant: Grant, scope_id, start, end, cutoff) -> dict:
        return self._env("monitoring_summary", self.obs.monitoring_summary(scope_id, start, end, cutoff, grant))

    # ---------------------------------------------------------------- memory
    def memory_objects(self, grant: Grant, request_logical_id: str, scope_id: str, *, as_of=None) -> dict:
        """Day summaries (Feature), baselines (RoutineVersion) and change records of one memory
        request. Current read: non-current objects carry `freshness` and `withheld_values` only.
        Historical read (`as_of`): values as stored, with today's `current_freshness`."""
        return self._env("memory_objects", self.mem.objects(grant, request_logical_id, scope_id, as_of=as_of))

    # ---------------------------------------------------------------- TRACE
    def lineage(self, grant: Grant, version_id: str, scope_id: str) -> dict:
        return self._env("lineage", lineage(self.store, grant, version_id, scope_id))

    def shared_ancestry(self, grant: Grant, version_ids: list[str], scope_id: str) -> dict:
        return self._env("shared_ancestry", shared_ancestry(self.store, grant, version_ids, scope_id))

    def receipt(self, grant: Grant, version_id: str, scope_id: str) -> dict:
        return self._env("receipt", receipt(self.store, grant, version_id, scope_id, obs=self.obs, mem=self.mem, care=self.care,
                                            journal=self.journal, clock=self.clock))

    # ---------------------------------------------------------------- care (Phase 5)
    def care_view(self, grant: Grant, request_logical_id: str, scope_id: str, *, as_of=None) -> dict:
        """The decision, cases and sandbox notifications of one care request. Current read:
        values only for current objects. Historical read (`as_of`): as stored, labelled
        `historical`, with today's `current_freshness`. Policies are synthetic development
        policies; no field is a clinical finding."""
        return self._env("care", self.care.read(grant, request_logical_id, scope_id, as_of=as_of))

    def care_case_history(self, grant: Grant, case_key: str, scope_id: str) -> dict:
        """Every version of one care case, oldest first, refused acts included."""
        return self._env("care_case_history", self.care.case_history(grant, case_key, scope_id))

    def care_policy(self, policy_id: str, version: str) -> dict:
        """The published table of one registered policy (no household data)."""
        from ..care.policy import POLICIES
        p = POLICIES.get(f"{policy_id}@{version}")
        if p is None:
            raise LookupError(f"no policy {policy_id}@{version}")
        return self._env("care_policy", {**p.table(), "policy_hash": p.hash})

    # ---------------------------------------------------------------- hypotheses (Phase 6)
    def hypotheses(self, grant: Grant, change_key: str, scope_id: str, *, as_of=None) -> dict:
        """Competing hypotheses (H1-H6) and the next best evidence for one observed change
        (`change_key`: the ChangeRecord's logical id). Current read: values only for current
        versions; others carry freshness and no values. Historical read (`as_of`): as stored,
        labelled `historical`, with today's `current_freshness`. Rules are synthetic development
        rules; nothing here is a diagnosis, a probability or a care decision."""
        return self._env("hypotheses", self.hypothesis.read(grant, change_key, scope_id, as_of=as_of))

    def hypothesis_history(self, grant: Grant, logical_id: str, scope_id: str) -> dict:
        """Every version of one hypothesis or recommendation, oldest first, with its trigger."""
        return self._env("hypothesis_history", self.hypothesis.history(grant, logical_id, scope_id))

    def evidence_requests(self, grant: Grant, change_key: str, scope_id: str) -> dict:
        """The evidence requests made on one observed change's recommendations: state, history,
        the exact recommendation version acted on and the exact evidence versions supplied.
        `is_evidence` is always false: a request is never evidence. A request whose event is
        still queued reads `pending_revision` with values withheld. (0.3, additive.)"""
        return self._env("evidence_requests", self.hypothesis.evidence_requests(grant, change_key, scope_id))

    def investigation_findings(self, grant: Grant, change_key: str, scope_id: str, *, as_of=None) -> dict:
        """Phase 7 R28: the recorded results of executed research-derived investigations for one
        observed change, with their inputs, configuration and limitations. `is_new_evidence` is
        always false: a finding is derived from records already held. Pending revision withholds
        values; a historical read (`as_of`) labels its findings historical. `as_of` refers to when
        the execute-derived finding became available (the execute event's `available_at` and
        `recorded_at`), not to the observation period it investigated. (0.3, additive.)"""
        return self._env("investigation_findings",
                         self.hypothesis.investigation_findings(grant, change_key, scope_id, as_of=as_of))

    @staticmethod
    def error(exc: Exception) -> dict:
        """The envelope for a refused or impossible read. No content of the refused object."""
        kind = {"AccessDenied": "access_denied", "LookupError": "not_found"}.get(type(exc).__name__, "error")
        return {"contract": CONTRACT, "kind": "error", "error": {"type": kind, "code": getattr(exc, "code", None)}}
