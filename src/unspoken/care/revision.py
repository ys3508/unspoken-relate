"""Care revision: the part of a change that concerns decisions and care cases.

Plugged into the revision worker (`observability.revision.Reviser(extensions=[..., CareHandler])`),
after the memory handler. It writes in the same transaction that completes the change:

- a care request (`MonitorRequest`, care_decision) gets its first decision version;
- after any pass that wrote a new version of a source answer (`after`), the decisions resting on
  it are recomputed, and their cases reconciled (open, keep, reopen, supersede);
- a placement verification (or revocation) recomputes only the decisions citing that placement;
- (policy 0.3) a coverage verification, or a functional-observation context fact, recomputes
  only the decisions whose policy reads it;
- a care event moves (or is refused by) exactly one case; a notification event moves exactly one
  notification; an authority grant moves nothing by itself (it is read when an act is judged).
"""
from __future__ import annotations

from ..governance.gateway import Grant
from ..observability.watch import change_seq
from ..store.base import Store
from .engine import CareEngine


class CareHandler:
    def __init__(self, store: Store, care: CareEngine, read_grant: Grant) -> None:
        self.store, self.care, self._r = store, care, read_grant

    def owns(self, assessment: dict, requests: dict[str, dict]) -> bool:
        return False                                   # assessments stay with observability / memory

    def revise(self, change: dict, m) -> tuple[list, list, dict]:
        return [], [], {}                              # decisions follow their inputs in `after`

    def after(self, change: dict, scope: str, nodes: list) -> tuple[list, list, dict]:
        subject = self.store.get(self._r, [change["subject_id"]], scope_ids=None).get(change["subject_id"])
        horizon = subject["recorded_at_utc"] if subject else None
        trigger = f"change:{change['kind']}:{change['subject_id']}"
        n, e, acc = self.care.after_inputs(scope, nodes, seq=change_seq(change["id"]), horizon=horizon,
                                           trigger=trigger)
        if subject and subject.get("label") == "ContextFact" and subject.get("predicate") == "functional_observation" \
                and subject.get("scope_id") == scope:
            # Policy 0.3 reads verified functional observations directly (never a hypothesis).
            pending = {x.props.get("logical_id", x.id) for x in list(nodes) + n}
            n2, e2, a2 = self.care.after_evidence(subject, "functional_review", seq=change_seq(change["id"]),
                                                  trigger=trigger)
            n2 = [x for x in n2 if x.props.get("logical_id", x.id) not in pending]
            n, e = n + n2, e + [x for x in e2 if any(x.src == m.id for m in n2)]
            if a2:
                acc = {**acc, "care": {**acc.get("care", {}), **a2["care"]}}
        return n, e, acc

    def request(self, change: dict, node: dict) -> tuple[list, list, dict] | None:
        trigger = f"change:{change['kind']}:{node['id']}"
        seq = change_seq(change["id"])
        if node.get("request_kind") == "care_decision":
            if node["state"] != "active" or node["version"] != 1:
                return [], [], {"request": node["state"]}
            return self.care.for_request(node, seq=seq, trigger=trigger)
        if "case_key" in node and "event" in node:                 # CareAction / Outcome
            return self.care.apply_event(node, seq=seq, trigger=trigger)
        if node.get("label") == "CoverageVerification":
            return self.care.after_evidence(node, "coverage_verification", seq=seq, trigger=trigger)
        if "placement_id" in node and "method" in node:            # PlacementVerification
            return self.care.after_verification(node, seq=seq, trigger=trigger)
        if "operations" in node and "actor_id" in node:            # ConsentGrant
            return [], [], {"grant": node["state"]}
        return None
