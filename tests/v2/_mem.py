"""A synthetic multi-day household world for the temporal-memory tests. Everything is invented.

Release `synthetic:mem1` (utc). Days D01-D16 are 2026-03-01..16 (UTC days).
home-a (single occupant): kitchen and hall motion, front-door contact (`door_open`).
home-b (multi-occupant): lounge motion.
Reference D01-D10, monitoring D11-D16. See docs/v2/temporal-memory-scenarios.md.
"""
from __future__ import annotations

import _support as S
from unspoken.governance.gateway import ConsentGrant
from unspoken.memory.engine import MemoryEngine
from unspoken.memory.revision import MemoryHandler
from unspoken.observability.engine import Engine
from unspoken.observability.revision import Reviser

REL = "mem1"
A, B = "synthetic:mem1:household:home-a", "synthetic:mem1:household:home-b"
ID = "synthetic:mem1:"
REF_KITCHEN = [6, 7, 6, 8, 7, 6, 7, 8, 6, 7]       # detections per reference day, D01-D10
NORMAL_KITCHEN = 7


def day(n: int) -> str:
    return f"2026-03-{n:02d}"


def ts(n: int, hhmm: str = "00:00") -> str:
    """D<n> at hh:mm; D17 00:00 is the end of the world."""
    return f"{day(n)}T{hhmm}:00Z"


def r(entity_type: str, key: str, **kw) -> dict:
    return {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": REL,
            "entity_type": entity_type, "source_key": key, **kw}


def channel(key, home, prop="presence", modality="motion"):
    return r("channel", key, modality=modality, detectable_property=prop,
             subject_scope={"kind": "household", "key": home})


def place(key, ch, space, frm=1, to=None):
    extra = {"valid_to": ts(to)} if to else {}
    return r("placement", key, channel_key=ch, spatial_scope=space, extent="full", valid_from=ts(frm),
             available_at=ts(frm), availability_basis="fixture", verification_state="independently_verified",
             source_role="operator", **extra)


def cov(ch, n, status="verified_available", a="00:00", b=None, avail=None, basis="fixture_declared", tag=""):
    end = ts(n + 1) if b is None else ts(n, b)
    return r("coverage", f"{ch}-cov-{n:02d}{tag}", channel_key=ch, status=status, basis=basis,
             event_start=ts(n, a), event_end=end, available_at=avail or end, availability_basis="fixture")


def complete(ch, n, state="ok", a="00:00", b=None, tag="", dimension="completeness"):
    end = ts(n + 1) if b is None else ts(n, b)
    return r("device_status", f"{ch}-{dimension}-{n:02d}{tag}", channel_key=ch, dimension=dimension, state=state,
             basis="device_report", event_start=ts(n, a), event_end=end, available_at=end,
             availability_basis="fixture")


def det(ch, home, n, i, hhmm, avail=None):
    return r("observation", f"{ch}-{n:02d}-{i:02d}", channel_key=ch, subject_scope={"kind": "household", "key": home},
             event_start=ts(n, hhmm), event_end=ts(n, hhmm), precision="second",
             available_at=avail or ts(n + 1), availability_basis="fixture", result="detected", quality="ok",
             source_pointer={"kind": "fixture"})


def times(k: int, start_h: int = 6) -> list[str]:
    """k distinct daytime clock times, deterministic."""
    return [f"{start_h + (i * 13) // k:02d}:{(i * 7) % 60:02d}" for i in range(k)]


CHANNELS = {"kitchen": ("kitchen-pir", "home-a", "presence", "motion", "kitchen"),
            "hall": ("hall-pir", "home-a", "presence", "motion", "hall"),
            "door": ("front-door", "home-a", "door_open", "contact", "front_door"),
            "lounge": ("lounge-pir", "home-b", "presence", "motion", "lounge")}


def runs(days: set[int]) -> list[tuple[int, int]]:
    """Maximal runs [a, b] of consecutive days in D01-D16."""
    out, cur = [], None
    for n in range(1, 17):
        if n in days:
            cur = (cur[0], n) if cur else (n, n)
        elif cur:
            out.append(cur)
            cur = None
    return out + ([cur] if cur else [])


def verified(ch, a, b):
    """Verified coverage and complete receipt for days D<a>..D<b>, as one record each."""
    end = ts(b + 1)
    return [r("coverage", f"{ch}-cov-{a:02d}-{b:02d}", channel_key=ch, status="verified_available",
              basis="fixture_declared", event_start=ts(a), event_end=end, available_at=end,
              availability_basis="fixture"),
            r("device_status", f"{ch}-completeness-{a:02d}-{b:02d}", channel_key=ch, dimension="completeness",
              state="ok", basis="device_report", event_start=ts(a), event_end=end, available_at=end,
              availability_basis="fixture")]


def base(channels=("kitchen",), kitchen: dict[int, int] | None = None,
         skip: dict[str, set[int]] | None = None) -> list[dict]:
    """The routine for the named channels. `kitchen` overrides the kitchen count of a day;
    `skip[channel]` leaves that channel without default coverage on those days (the scenario
    supplies its own records for them)."""
    kitchen = kitchen or {}
    skip = skip or {}
    out = [r("release", REL, time_basis="utc", licence_status="synthetic, MIT", access_class="synthetic",
             study_setting="hand-authored temporal-memory fixture"),
           r("household", "home-a", composition_status="single_occupant"),
           r("household", "home-b", composition_status="multi_occupant")]
    for name in channels:
        ch, home, prop, modality, space = CHANNELS[name]
        out += [channel(ch, home, prop, modality), place(ch + "-p", ch, space)]
        for a, b in runs(set(range(1, 17)) - skip.get(ch, set())):
            out += verified(ch, a, b)
        for n in range(1, 17):
            if name == "kitchen":
                k = kitchen.get(n, REF_KITCHEN[n - 1] if n <= 10 else NORMAL_KITCHEN)
            else:
                k = {"hall": 4, "door": 2 + n % 2, "lounge": 5}[name]
            out += [det(ch, home, n, i, t) for i, t in enumerate(times(k, 6 if name == "kitchen" else 7))]
    return out


def memory_request(key, *, home="home-a", prop="presence", spaces=("kitchen",), construct="detection_count",
                   attribution="household", first=17, registered=None):
    return r("request", key, subject_scope={"kind": "household", "key": home}, request_kind="memory", state="active",
             rule_version="mem/0.1-unvalidated", property=prop, spaces=list(spaces), construct=construct,
             attribution=attribution, window_start=ts(1), window_end=ts(11), monitor_start=ts(11),
             monitor_end=ts(17), first_cutoff=ts(first), available_at=ts(registered or first),
             availability_basis="fixture")


def approval(key, target, version, *, at=17, home="home-a", approver="clin-1"):
    return r("request", key, subject_scope={"kind": "household", "key": home}, request_kind="baseline_approval",
             state="active", rule_version="mem/0.1-unvalidated", target_key=target, target_version=version,
             approver_role="clinician", approver_id=approver, available_at=ts(at, "12:00"),
             availability_basis="fixture")


def grant(actor="clin-1", ops=("approve_baseline",), *, home="home-a", role="clinician", frm=1, at=None,
          to=None, key=None):
    """A synthetic authority grant (never an authenticated identity)."""
    extra = {"effective_to": ts(to)} if to else {}
    return r("authority_grant", key or f"grant-{actor}-{home}", subject_scope={"kind": "household", "key": home},
             actor_id=actor, actor_role=role, operations=list(ops), effective_from=ts(frm),
             available_at=ts(at or frm), availability_basis="fixture", authentication="synthetic_unauthenticated",
             state="active", **extra)


def revoke(g: dict, at: str) -> dict:
    return {**g, "state": "revoked", "available_at": at, "supersedes_version": 1}


class World:
    def __init__(self, records: list[dict], kind: str = "relate", *, care: bool = False, hypothesis: bool = False,
                 **env_kw) -> None:
        self.env = S.Env(kind, **env_kw)
        out = self.env.load(S.registry_first(records))
        bad = [(o.outcome, o.reason) for o in out if o.outcome not in ("accepted", "corrected")]
        assert not bad, bad[:3]
        self.read, self.write = self.env.engine(), self.env.engine_write()
        self.obs = Engine(self.env.store, self.read, self.write)
        self.memory = MemoryEngine(self.env.store, self.obs, self.read, self.write)
        ext = [MemoryHandler(self.env.store, self.memory, self.read)]
        self.care = None
        if care:
            from unspoken.care.engine import CareEngine
            from unspoken.care.revision import CareHandler
            self.care = CareEngine(self.env.store, self.obs, self.read, self.write, memory=self.memory)
            ext.append(CareHandler(self.env.store, self.care, self.read))
            self.memory.care = self.care          # lets TRACE fitness reach the care read rules
        self.hyp = None
        if hypothesis:
            from unspoken.hypothesis.engine import HypothesisEngine
            from unspoken.hypothesis.revision import HypothesisHandler
            self.hyp = HypothesisEngine(self.env.store, self.obs, self.read, self.write, memory=self.memory)
            ext.append(HypothesisHandler(self.env.store, self.hyp, self.read))
            self.memory.hypothesis = self.hyp     # lets TRACE fitness reach the hypothesis read rules
        self.reviser = Reviser(self.env.store, self.obs, self.read, self.write, extensions=ext)
        self.reviser.run(limit=10_000)

    def offer(self, *records) -> list:
        return [self.env.ingestor.offer(x) for x in records]

    def run(self) -> int:
        return self.reviser.run(limit=10_000)

    def caregiver(self, scope=A, actor="carer-1"):
        self.env.gw.add_consent(ConsentGrant(scope, "care", frozenset(S.ONLINE), S.T0.replace(year=2020),
                                             actor_id=actor))
        return self.env.grant("caregiver", kinds=S.ONLINE, scopes=[scope], purpose="care", actor_id=actor)

    def memory_of(self, key, grant=None, scope=A, as_of=None) -> dict[str, dict]:
        return self.memory.objects(grant or self.read, ID + "request:" + key, scope, as_of=as_of)

    def nodes(self, label) -> list[dict]:
        return sorted(self.env.store.select(self.read, label, [], scope_ids=None), key=lambda n: n["id"])

    def close(self) -> None:
        self.env.close()
