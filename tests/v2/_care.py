"""Synthetic care scenarios for Phase 5. Everything is invented and labelled synthetic.

Built on the temporal-memory world (`_mem`, release synthetic:mem1, days D01-D16). Adds:
- `help-btn`: a **synthetic** help-signal channel (property `synthetic_help_signal`) placed in
  home-a's bathroom. It stands for the spec's fixture B posture/help signal; it is not a fall
  detector and its rule is a synthetic development rule, not a clinical one.
- observation requests about D16 for the bathroom help signal and the kitchen;
- the temporal-memory request `kc` (kitchen counts; a drop on D12-D16 gives a sustained change);
- a care request `care-a` reading them under policy synthetic-care@0.1;
- synthetic actors: carer-1 (caregiver), clin-1 (clinician), inst-1 (installer), sandbox (notifier).
"""
from __future__ import annotations

import _mem as M
from unspoken.observability import requests as RQ

A, B, ID = M.A, M.B, M.ID
EPISODE = "home-a-ep1"


def help_channel(days=range(1, 17)) -> list[dict]:
    out = [M.channel("help-btn", "home-a", "synthetic_help_signal", "synthetic_help_signal"),
           M.place("help-btn-p", "help-btn", "bathroom")]
    for a, b in M.runs(set(days)):
        out += M.verified("help-btn", a, b)
    return out


def help_signal(n=16, hhmm="10:00", i=0, avail=None) -> dict:
    return M.det("help-btn", "home-a", n, i, hhmm, avail=avail)


def obs_request(key, prop, space, *, home="home-a", day=16, first=17, registered=None) -> dict:
    return RQ.record(dataset_id="synthetic", release=M.REL, origin="SYNTHETIC_LAB", key=key, household=home,
                     property=prop, spatial_scope=space, window=(M.ts(day), M.ts(day + 1)), first_cutoff=M.ts(first),
                     registered_at=M.ts(registered or first))


def care_request(key="care-a", sources=("help-bath", "kc"), *, home="home-a", policy=("synthetic-care", "0.1"),
                 episode=EPISODE, first=17, registered=None) -> dict:
    return M.r("request", key, subject_scope={"kind": "household", "key": home}, request_kind="care_decision",
               state="active", rule_version="care/0.1-synthetic", policy_id=policy[0], policy_version=policy[1],
               sources=list(sources), episode_key=episode, first_cutoff=M.ts(first),
               available_at=M.ts(registered or first), availability_basis="fixture")


def event(key, case_key, kind, actor, *, at="17:00", day=17, occurred=None, home="home-a", **kw) -> dict:
    return M.r("care_event", key, subject_scope={"kind": "household", "key": home}, case_key=case_key, event=kind,
               actor_id=actor, occurred_at=M.ts(day, occurred or at), available_at=M.ts(day, at),
               availability_basis="fixture", **kw)


def verification(key, placement_key, channel_key, space, *, verifier="inst-1", method="on_site_inspection",
                 home="home-a", frm=1, at=16, hhmm="12:00") -> dict:
    return M.r("placement_verification", key, subject_scope={"kind": "household", "key": home},
               placement_key=placement_key, channel_key=channel_key, spatial_scope=space, method=method,
               verifier_id=verifier, valid_from=M.ts(frm), available_at=M.ts(at, hhmm), availability_basis="fixture",
               state="active")


ACTORS = [M.grant("carer-1", ("acknowledge", "verify", "record_outcome"), role="caregiver"),
          M.grant("clin-1", ("approve_baseline", "acknowledge", "verify", "record_outcome", "cancel_by_policy")),
          M.grant("inst-1", ("verify_placement",), role="installer"),
          M.grant("sandbox", ("record_notification",), role="operator")]


def world(extra=(), *, kitchen=None, help_days=range(1, 17), signal=True, sources=("help-bath", "kc"),
          policy=("synthetic-care", "0.1"), actors=True, **kw) -> M.World:
    recs = M.base(kitchen=kitchen if kitchen is not None else {n: 2 for n in range(12, 17)})
    recs += help_channel(help_days) + ([help_signal()] if signal else [])
    recs += [obs_request("help-bath", "synthetic_help_signal", "bathroom"),
             obs_request("kitchen-d16", "presence", "kitchen"), M.memory_request("kc")]
    recs += (ACTORS if actors else []) + list(extra)
    recs += [care_request(sources=sources, policy=policy)]
    return M.World(recs, care=True, **kw)


def view(w: M.World, grant=None, scope=A, key="care-a", as_of=None) -> dict:
    return w.care.read(grant or w.read, ID + "request:" + key, scope, as_of=as_of)


def case_key(cls: str, gen: int = 1, episode=EPISODE) -> str:
    return f"{episode}:{cls}#{gen}"
