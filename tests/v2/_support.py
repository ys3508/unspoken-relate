"""Shared helpers for the V2 development tests. Everything here is synthetic."""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from unspoken.governance.gateway import Actor, Gateway, Resource   # noqa: E402
from unspoken.journal.journal import Journal                       # noqa: E402
from unspoken.store.base import Store                              # noqa: E402
from unspoken.store.ingest import Ingestor, catch_up               # noqa: E402
from unspoken.store.ops import Batch, EdgeOp, NodeOp               # noqa: E402

FIXTURE = ROOT / "fixtures" / "synthetic" / "kitchen-morning" / "records.jsonl"
T0 = dt.datetime(2026, 2, 1, tzinfo=dt.timezone.utc)
ALL = frozenset({"registry", "observation", "coverage", "context_fact", "label", "derived", "queue"})
ONLINE = ALL - {"label"}
HOME_A, HOME_B = "synthetic:v1:household:home-a", "synthetic:v1:household:home-b"
OBS = "synthetic:v1:observation:"
DAY = "2026-01-05T"


# A synthetic value that occurs nowhere else, so a byte scan for it is unambiguous.
CANARY = "CANARY-7f3c-erasure-probe"


REGISTRY = ("release", "platform", "household", "participant", "channel")


def registry_first(records: list[dict]) -> list[dict]:
    """An initial synthetic world: registry records first, in their own order, then the rest.
    A channel without `available_at` is accepted only in a release's initial registry (owner
    ruling, gate 1); runtime registrations are offered later, with `available_at`."""
    return [r for r in records if r.get("entity_type") in REGISTRY] + \
           [r for r in records if r.get("entity_type") not in REGISTRY]


def fixture_records() -> list[dict]:
    return [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]


def rec(entity_type: str, key: str, **kw) -> dict:
    base = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "v1",
            "entity_type": entity_type, "source_key": key}
    return {**base, **kw}


def obs(key: str, start: str, end: str, avail: str, result: str = "detected", **kw) -> dict:
    return rec("observation", key, **{"channel_key": "kitchen-motion",
               "subject_scope": {"kind": "household", "key": "home-a"}, "event_start": DAY + start,
               "event_end": DAY + end, "precision": "hour_window", "available_at": DAY + avail,
               "availability_basis": "fixture", "result": result, "quality": "ok",
               "source_pointer": {"kind": "fixture"}, **kw})


CANARY_RECORD = obs(CANARY, "12:00:00Z", "13:00:00Z", "13:00:00Z", value_text=CANARY)


class JournalClock:
    """One tick per journal entry, so a rebuilt or resumed run stamps the same times."""

    def __init__(self, start: int = 0) -> None:
        self.n = start

    def __call__(self) -> dt.datetime:
        self.n += 1
        return T0 + dt.timedelta(seconds=self.n)



def file_store(cls):
    """Class decorator: these tests need a real store file (bytes on disk, restart, kill,
    copying the file), so they use the file store even when the run defaults to in-memory Relate
    (UNSPOKEN_TEST_STORE=memory). Applies to setUp, the test and cleanups."""
    orig = cls.run

    def run(self, result=None):
        old = os.environ.get("UNSPOKEN_TEST_STORE")
        os.environ["UNSPOKEN_TEST_STORE"] = "file"
        try:
            return orig(self, result)
        finally:
            if old is None:
                os.environ.pop("UNSPOKEN_TEST_STORE", None)
            else:
                os.environ["UNSPOKEN_TEST_STORE"] = old
    cls.run = run
    return cls

class Env:
    """A store with its journal and gateway in a temporary directory."""

    def __init__(self, kind: str = "relate", mode: str = "SYNTHETIC_LAB", *, tmp: Path | None = None,
                 name: str = "main", journal: Journal | None = None, gateway: Gateway | None = None,
                 in_memory: bool | None = None) -> None:
        self.owns_tmp = tmp is None
        self.tmp = tmp or Path(tempfile.mkdtemp(prefix="unspoken-test-"))
        self.kind, self.mode, self.name = kind, mode, name
        self.gw = gateway or Gateway(clock=lambda: T0)
        # In-memory Relate (relate.connect(":memory:")) for tests whose property does not need a
        # file: durability, restart, recovery and physical erasure tests keep a file store.
        # Default: file, unless UNSPOKEN_TEST_STORE=memory or the test asks for memory.
        if in_memory is None:
            in_memory = os.environ.get("UNSPOKEN_TEST_STORE") == "memory"
        self.in_memory = bool(in_memory and kind == "relate")
        self.path = None if self.in_memory else self.tmp / (name + (".rl" if kind == "relate" else ".db"))
        self.store = Store.open(kind, self.path, gateway=self.gw, mode=mode, store_id=name)
        self.owns_journal = journal is None
        self.journal = journal or Journal(self.tmp / (name + ".journal"),
                                          clock=JournalClock(self._journal_len(self.tmp / (name + ".journal"))))
        try:
            self.ingestor = Ingestor(self.store, self.journal, self.gw, self.grant("system_ingest", "write")) \
                if self.store.role == "authoritative" else None
        except BaseException:
            self.store.close()
            if self.owns_journal:
                self.journal.close()
            raise

    @staticmethod
    def _journal_len(path: Path) -> int:
        return len(path.read_bytes().splitlines()) if path.exists() else 0

    def grant(self, role: str, action: str = "read", *, kinds=ONLINE, scopes=None, purpose: str = "",
              actor_id: str | None = None):
        if role == "system_ingest":
            kinds = ALL
        if role == "researcher" and not purpose:
            purpose = "engineering_test"
        resource = Resource(self.name, self.mode, self.store.role if hasattr(self, "store") else "authoritative",
                            record_kinds=frozenset(kinds), scope_ids=None if scopes is None else frozenset(scopes),
                            purpose=purpose)
        return self.gw.authorise(Actor(actor_id or role, role), action, resource)

    def load(self, records=None) -> list:
        return [self.ingestor.offer(r) for r in (records if records is not None else fixture_records())]

    def replay(self) -> int:
        return catch_up(self.store, self.journal, self.grant("system_ingest", "write"))

    def engine(self):
        return self.grant("system_engine", "read")

    def engine_write(self):
        return self.grant("system_engine", "write")

    def hash(self, labels: bool = False) -> str:
        if labels:
            return self.store.content_hash(self.grant("offline_scorer", kinds=ALL, purpose="offline_scoring"))
        return self.store.content_hash(self.engine(), include_labels=False)

    def close(self) -> None:
        self.store.close()
        if self.owns_journal:
            self.journal.close()
        if self.owns_tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)


def assessment(key: str, depends_on: list[str], *, version: int = 1, cutoff=T0, supersedes: bool = False) -> Batch:
    """A derived node as a later module will write it: only identity, cut-off and dependencies.
    The default cut-off, T0, is after everything the fixture makes known."""
    logical = f"synthetic:v1:assessment:{key}"
    nid = f"{logical}@{version}"
    props = {"id": nid, "logical_id": logical, "version": version, "origin": "SYNTHETIC_LAB",
             "dataset_id": "synthetic", "release": "v1", "recorded_at_utc": T0, "rule_version": "dev-rule/0"}
    if cutoff is not None:
        props["cutoff_utc"] = cutoff
    edges = [EdgeOp("DEPENDS_ON", nid, d) for d in depends_on]
    if supersedes:
        edges.append(EdgeOp("SUPERSEDES", nid, f"{logical}@{version - 1}"))
    return Batch(seq=0, nodes=(NodeOp("AssessmentVersion", nid, props),), edges=tuple(edges))
