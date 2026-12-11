"""Hypothesis revision: plugged into the revision worker after the care handler.

`Reviser(extensions=[MemoryHandler, CareHandler, HypothesisHandler])`. It owns no assessment and no
request except evidence request events; otherwise it only reacts, in `after`, to what the pass wrote (ChangeRecord and CareCase versions) and
to the change's subject (context fact, grant, placement verification). Its versions commit in the
same transaction as the change. No new revision mechanism: the worker, queue, staleness and
transaction are the existing ones.
"""
from __future__ import annotations

from ..governance.gateway import Grant
from ..store.base import Store
from .engine import HypothesisEngine


class HypothesisHandler:
    def __init__(self, store: Store, engine: HypothesisEngine, read_grant: Grant) -> None:
        self.store, self.engine, self._r = store, engine, read_grant

    def owns(self, assessment: dict, requests: dict[str, dict]) -> bool:
        return False

    def revise(self, change: dict, m) -> tuple[list, list, dict]:
        return [], [], {}

    def request(self, change: dict, node: dict):
        """Evidence request events (this handler's own), and the two Phase 6 verifications: those
        derive nothing by themselves; `after` reassesses the household's changes that read them.
        Everything else (requests, care events) belongs to other handlers."""
        from ..observability.watch import change_seq
        if node.get("label") == "EvidenceRequestEvent":
            return self.engine.apply_request_event(node, seq=change_seq(change["id"]),
                                                   trigger=f"change:{change['kind']}:{node['id']}")
        if node.get("label") in ("CoverageVerification", "IndependenceVerification"):
            return [], [], {"verification": node["state"]}
        if node.get("label") == "MonitorRequest" and node.get("request_kind") == "science_adoption":
            return [], [], {"science_adoption": node["state"]}
        return None

    def after(self, change: dict, scope: str, nodes: list) -> tuple[list, list, dict]:
        subject = self.store.get(self._r, [change["subject_id"]], scope_ids=None).get(change["subject_id"])
        horizon = subject["recorded_at_utc"] if subject else None
        return self.engine.after(change, scope, nodes, horizon=horizon)
