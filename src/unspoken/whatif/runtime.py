"""The engine stack as product code (Phase 7D).

What-if must run the same engines as the actual store, not a simulator: the observation engine,
memory, care, hypothesis and the revision worker. This is the one place that wires them;
before Phase 7 the wiring lived only in the test harness.
"""
from __future__ import annotations

from ..governance.gateway import Actor, Gateway, Resource
from ..journal.journal import Journal
from ..observability.engine import Engine
from ..observability.revision import Reviser
from ..memory.engine import MemoryEngine
from ..memory.revision import MemoryHandler
from ..store.base import Store
from ..store.ingest import Ingestor

ALL_KINDS = frozenset({"registry", "observation", "coverage", "context_fact", "derived", "label", "queue"})
ONLINE_KINDS = ALL_KINDS - {"label"}          # engines never read outcome labels


class Runtime:
    """One store, its journal and gateway, and every engine over them."""

    def __init__(self, store: Store, journal: Journal, gateway: Gateway, *, care: bool = True,
                 hypothesis: bool = True, science=None) -> None:
        self.store, self.journal, self.gw = store, journal, gateway
        self.read = self.grant("system_engine", "read")
        self.write = self.grant("system_engine", "write")
        self.ingestor = Ingestor(store, journal, gateway, self.grant("system_ingest", "write", kinds=ALL_KINDS))
        self.obs = Engine(store, self.read, self.write)
        self.memory = MemoryEngine(store, self.obs, self.read, self.write)
        ext = [MemoryHandler(store, self.memory, self.read)]
        self.care = self.hyp = None
        if care:
            from ..care.engine import CareEngine
            from ..care.revision import CareHandler
            self.care = CareEngine(store, self.obs, self.read, self.write, memory=self.memory)
            ext.append(CareHandler(store, self.care, self.read))
            self.memory.care = self.care
        if hypothesis:
            from ..hypothesis.engine import HypothesisEngine
            from ..hypothesis.revision import HypothesisHandler
            self.hyp = HypothesisEngine(store, self.obs, self.read, self.write, memory=self.memory)
            if science is not None:
                self.hyp.science = dict(science)
            ext.append(HypothesisHandler(store, self.hyp, self.read))
            self.memory.hypothesis = self.hyp
        self.reviser = Reviser(store, self.obs, self.read, self.write, extensions=ext)

    def grant(self, role: str, action: str, *, kinds=ONLINE_KINDS, scopes=None, purpose: str = ""):
        resource = Resource(self.store.store_id, self.store.mode, self.store.role, record_kinds=frozenset(kinds),
                            scope_ids=None if scopes is None else frozenset(scopes), purpose=purpose)
        return self.gw.authorise(Actor(role, role), action, resource)

    def offer(self, *records) -> list:
        return [self.ingestor.offer(r) for r in records]

    def run(self, limit: int = 100_000) -> int:
        return self.reviser.run(limit=limit)
