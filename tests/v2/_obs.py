"""A small synthetic household world for the observability tests. Everything is invented.

Release `synthetic:obs1` (utc). Two households: home-a (single occupant) with a kitchen and a
hall motion channel, home-b (multiple occupants) with a lounge channel. Day D = 2026-03-02.
"""
from __future__ import annotations

import _support as S
from unspoken.governance.gateway import ConsentGrant
from unspoken.observability.engine import Engine, WindowRequest
from unspoken.observability.revision import Reviser

D = "2026-03-02T"
REL = "obs1"
A, B = "synthetic:obs1:household:home-a", "synthetic:obs1:household:home-b"
KP, HP, LP = ("synthetic:obs1:channel:kitchen-pir", "synthetic:obs1:channel:hall-pir",
              "synthetic:obs1:channel:lounge-pir")
ID = "synthetic:obs1:"


def r(entity_type: str, key: str, **kw) -> dict:
    return {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": REL,
            "entity_type": entity_type, "source_key": key, **kw}


def t(hhmm: str) -> str:
    return f"{D}{hhmm}:00Z"


def channel(key: str, home: str, prop: str = "presence") -> dict:
    return r("channel", key, modality="motion", detectable_property=prop, subject_scope={"kind": "household", "key": home})


def place(key: str, ch: str, space: str, frm: str = "00:00", to: str | None = None, *, avail: str | None = None,
          extent: str = "full", verification: str = "independently_verified", **kw) -> dict:
    extra = {"valid_to": t(to)} if to else {}
    return r("placement", key, channel_key=ch, spatial_scope=space, extent=extent, valid_from=t(frm),
             available_at=t(avail or frm), availability_basis="fixture", verification_state=verification,
             source_role="operator", **extra, **kw)


def cov(key: str, ch: str, status: str, start: str, end: str, avail: str | None = None, basis: str = "fixture_declared",
        **kw) -> dict:
    return r("coverage", key, channel_key=ch, status=status, basis=basis, event_start=t(start), event_end=t(end),
             available_at=t(avail or end), availability_basis="fixture", **kw)


def status(key: str, ch: str, dimension: str, state: str, start: str, end: str, avail: str | None = None,
           basis: str = "device_report", **kw) -> dict:
    return r("device_status", key, channel_key=ch, dimension=dimension, state=state, basis=basis,
             event_start=t(start), event_end=t(end), available_at=t(avail or end), availability_basis="fixture", **kw)


def ob(key: str, ch: str, home: str, at: str, avail: str | None = None, result: str = "detected",
       quality: str = "ok", end: str | None = None, **kw) -> dict:
    return r("observation", key, channel_key=ch, subject_scope={"kind": "household", "key": home},
             event_start=t(at), event_end=t(end or at), precision="second" if end is None else "hour_window",
             available_at=t(avail or (end or at)), availability_basis="fixture", result=result, quality=quality,
             source_pointer={"kind": "fixture"}, **kw)


def context(key: str, home: str, predicate: str, value: str, at: str, avail: str | None = None,
            verification: str = "independently_verified") -> dict:
    return r("context_fact", key, subject_scope={"kind": "household", "key": home}, predicate=predicate,
             value_text=value, valid_from=t(at), available_at=t(avail or at), availability_basis="fixture",
             verification_state=verification, source_role="caregiver")


def request(key: str, space: str, start: str, end: str, first: str, registered: str | None = None, *,
            home: str = "home-a", prop: str = "presence", predicate: str = "detected_in_scope") -> dict:
    """A durable monitoring request (closure A1)."""
    return r("request", key, subject_scope={"kind": "household", "key": home}, request_kind="observation_assessment",
             state="active", rule_version="obs/0.1", property=prop, spatial_scope=space, predicate=predicate,
             combine="union", window_start=t(start), window_end=t(end), first_cutoff=t(first),
             available_at=t(registered or first), availability_basis="fixture")


def base() -> list[dict]:
    return [r("release", REL, time_basis="utc", licence_status="synthetic, MIT", access_class="synthetic",
              study_setting="hand-authored observability fixture"),
            r("household", "home-a", composition_status="single_occupant"),
            r("household", "home-b", composition_status="multi_occupant"),
            channel("kitchen-pir", "home-a"), channel("hall-pir", "home-a"), channel("lounge-pir", "home-b"),
            place("kitchen-pir-p", "kitchen-pir", "kitchen"), place("hall-pir-p", "hall-pir", "hall"),
            place("lounge-pir-p", "lounge-pir", "lounge")]


def req(start: str, end: str, cutoff: str, *, scope: str = A, space: str = "kitchen", prop: str = "presence",
        predicate: str = "detected_in_scope", combine: str = "union") -> WindowRequest:
    return WindowRequest(scope, prop, space, t(start), t(end), t(cutoff), predicate, combine)


class World:
    """An Env with the base registry loaded, an engine and a reviser."""

    def __init__(self, kind: str = "relate", extra: list[dict] | None = None, **env_kw) -> None:
        self.env = S.Env(kind, **env_kw)
        if self.env.ingestor is not None:
            out = self.env.load(S.registry_first(base() + (extra or [])))
            bad = [(o.outcome, o.reason) for o in out if o.outcome != "accepted"]
            assert not bad, bad
        self.read, self.write = self.env.engine(), self.env.engine_write()
        self.engine = Engine(self.env.store, self.read, self.write)
        self.reviser = Reviser(self.env.store, self.engine, self.read, self.write)

    def offer(self, *records) -> list:
        return [self.env.ingestor.offer(x) for x in records]

    def caregiver(self, scope: str = A, kinds=S.ONLINE, actor: str = "carer-1"):
        self.env.gw.add_consent(ConsentGrant(scope, "care", frozenset(kinds), S.T0.replace(year=2020), actor_id=actor))
        return self.env.grant("caregiver", kinds=kinds, scopes=[scope], purpose="care", actor_id=actor)

    def assessments(self) -> list[dict]:
        return sorted(self.env.store.select(self.read, "ObservationAssessment", [], scope_ids=None),
                      key=lambda n: n["id"])

    def close(self) -> None:
        self.env.close()
