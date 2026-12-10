"""Hypothesis revision: plugged into the revision worker after the care handler.

`Reviser(extensions=[MemoryHandler, CareHandler, HypothesisHandler])`. It owns no assessment and no
request; it only reacts, in `after`, to what the pass wrote (ChangeRecord and CareCase versions) and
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
        return None                                   # requests and care events belong to other handlers

    def after(self, change: dict, scope: str, nodes: list) -> tuple[list, list, dict]:
        subject = self.store.get(self._r, [change["subject_id"]], scope_ids=None).get(change["subject_id"])
        horizon = subject["recorded_at_utc"] if subject else None
        return self.engine.after(change, scope, nodes, horizon=horizon)
