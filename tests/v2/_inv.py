"""Synthetic long-history households for the research-derived investigations (R28). Invented and
labelled synthetic; no participant data, no clinical claim.

home-a has a 21-day reference (2026-02-10 to 2026-03-03) and 14 monitoring days (to 2026-03-17)
in which the kitchen presence count drops (memory request `kc`): exactly the declared minimums
(investigation.CONFIG), so the default world sits on the boundary. Optional parts:
  prior        "normal" | "low" | None: the same kitchen series one year earlier (request `kc-prev`)
  door         None | "steady" | "drops": a second kitchen channel (contact sensor)
  comms        None | "ok" | "failed": communication status for the kitchen channels
  gap_days     monitoring days without verified coverage (an incomplete week)
The care world (help button, care request) and the Phase 6 actors are the usual ones; analyst-1
holds run_investigation.
"""
from __future__ import annotations

import datetime as dt

import _care as C
import _hyp as H
import _mem as M

UTC = dt.timezone.utc
REF0, MON0, END = (dt.datetime(2026, 2, 10, tzinfo=UTC), dt.datetime(2026, 3, 3, tzinfo=UTC),
                   dt.datetime(2026, 3, 17, tzinfo=UTC))
# One year earlier: a 10-day reference and 18 monitoring days, all inside the same-season window
# [2025-02-17, 2025-03-31) (the change interval one year earlier, +/- 14 days).
PREV0, PREV_MON, PREV_END = (dt.datetime(2025, 2, 17, tzinfo=UTC), dt.datetime(2025, 2, 27, tzinfo=UTC),
                             dt.datetime(2025, 3, 17, tzinfo=UTC))
DAY = dt.timedelta(days=1)
ANALYST = M.grant("analyst-1", ("run_investigation",), role="operator", key="grant-analyst-1-home-a")
ANALYST_2 = M.grant("analyst-2", ("run_investigation",), role="operator", key="grant-analyst-2-home-a")
REQUESTERS = H.PHASE6_GRANTS


def iso(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def days(a: dt.datetime, b: dt.datetime) -> list[dt.datetime]:
    out, t = [], a
    while t < b:
        out.append(t)
        t += DAY
    return out


def channel_days(ch: str, space: str, modality: str, prop: str, spans, counts, *, gap=frozenset(), tag=""):
    """Channel, placement from the first day, one verified coverage record and one complete-receipt
    record per run of covered days, and `counts(day)` detections per day."""
    first = min(a for a, _ in spans)
    out = [M.channel(ch, "home-a", prop, modality),
           M.r("placement", ch + "-p", channel_key=ch, spatial_scope=space, extent="full", valid_from=iso(first),
               available_at=iso(first), availability_basis="fixture", verification_state="independently_verified",
               source_role="operator")]
    for a, b in spans:
        run = None
        for d in days(a, b) + [None]:
            if d is not None and d not in gap:
                run = (run[0], d + DAY) if run else (d, d + DAY)
                continue
            if run:
                s, e = run
                k = f"{ch}{tag}-{s:%Y%m%d}-{e:%Y%m%d}"
                out += [M.r("coverage", k + "-cov", channel_key=ch, status="verified_available",
                            basis="fixture_declared", event_start=iso(s), event_end=iso(e), available_at=iso(e),
                            availability_basis="fixture"),
                        M.r("device_status", k + "-cmp", channel_key=ch, dimension="completeness", state="ok",
                            basis="device_report", event_start=iso(s), event_end=iso(e), available_at=iso(e),
                            availability_basis="fixture")]
                run = None
        for d in days(a, b):
            for i, hhmm in enumerate(M.times(counts(d), 6)):
                t = d + dt.timedelta(hours=int(hhmm[:2]), minutes=int(hhmm[3:]))
                out.append(M.r("observation", f"{ch}-{d:%Y%m%d}-{i:02d}", channel_key=ch,
                               subject_scope={"kind": "household", "key": "home-a"}, event_start=iso(t),
                               event_end=iso(t), precision="second", available_at=iso(d + DAY),
                               availability_basis="fixture", result="detected", quality="ok",
                               source_pointer={"kind": "fixture"}))
    return out


def memory_request(key, ws, we, ms, me):
    return M.r("request", key, subject_scope={"kind": "household", "key": "home-a"}, request_kind="memory",
               state="active", rule_version="mem/0.1-unvalidated", property="presence", spaces=["kitchen"],
               construct="detection_count", attribution="household", window_start=iso(ws), window_end=iso(we),
               monitor_start=iso(ms), monitor_end=iso(me), first_cutoff=iso(me), available_at=iso(me),
               availability_basis="fixture")


def comms(ch: str, state: str) -> list[dict]:
    """Communication status over the monitoring period; `failed` marks one interrupted day."""
    if state == "ok":
        return [M.r("device_status", f"{ch}-comm", channel_key=ch, dimension="communication", state="ok",
                    basis="device_report", event_start=iso(MON0), event_end=iso(END), available_at=iso(END),
                    availability_basis="fixture")]
    bad = MON0 + 5 * DAY
    return [M.r("device_status", f"{ch}-comm-a", channel_key=ch, dimension="communication", state="ok",
                basis="device_report", event_start=iso(MON0), event_end=iso(bad), available_at=iso(bad + DAY),
                availability_basis="fixture"),
            M.r("device_status", f"{ch}-comm-b", channel_key=ch, dimension="communication", state="failed",
                basis="device_report", event_start=iso(bad), event_end=iso(bad + DAY), available_at=iso(bad + DAY),
                availability_basis="fixture"),
            M.r("device_status", f"{ch}-comm-c", channel_key=ch, dimension="communication", state="ok",
                basis="device_report", event_start=iso(bad + DAY), event_end=iso(END), available_at=iso(END),
                availability_basis="fixture")]


def channel_independence(key="chan-indep", a="kitchen-pir", b="kitchen-door"):
    return M.r("independence_verification", key, subject_scope={"kind": "household", "key": "home-a"},
               source_kind="channel", source_a=a, source_b=b, method="documented_separate_provenance",
               verifier_id="audit-1", valid_from=iso(REF0), available_at=iso(END), availability_basis="fixture",
               state="active")


def kitchen(d: dt.datetime) -> int:
    if d >= MON0:
        return 2
    return (6, 7, 8, 7)[d.toordinal() % 4]


def records(*, prior=None, door=None, comms_state=None, gap_days=(), extra=(), signal=False, analysts=True):
    spans = [(REF0, END)] + ([(PREV0, PREV_END)] if prior else [])
    prev_count = (lambda d: 2) if prior == "low" else (lambda d: (6, 7, 8, 7)[d.toordinal() % 4])
    count = lambda d: kitchen(d) if d >= REF0 else prev_count(d)
    gap = frozenset(MON0 + n * DAY for n in gap_days)
    out = [M.r("release", M.REL, time_basis="utc", licence_status="synthetic, MIT", access_class="synthetic",
               study_setting="hand-authored long-history investigation fixture"),
           M.r("household", "home-a", composition_status="single_occupant"),
           M.r("household", "home-b", composition_status="multi_occupant")]
    out += channel_days("kitchen-pir", "kitchen", "motion", "presence", spans, count, gap=gap)
    if door:
        dc = (lambda d: 1 if d >= MON0 else 4) if door == "drops" else (lambda d: 4)
        out += channel_days("kitchen-door", "kitchen", "contact", "door_open", [(REF0, END)], dc)
    if comms_state:
        out += comms("kitchen-pir", comms_state) + (comms("kitchen-door", "ok") if door else [])
    out += C.help_channel() + ([C.help_signal()] if signal else [])
    out += [C.obs_request("help-bath", "synthetic_help_signal", "bathroom"),
            memory_request("kc", REF0, MON0, MON0, END)]
    if prior:
        out.append(memory_request("kc-prev", PREV0, PREV_MON, PREV_MON, PREV_END))
    out += H.HYP_ACTORS + REQUESTERS + ([ANALYST, ANALYST_2] if analysts else []) + list(extra)
    out += [C.care_request()]
    return out


def world(**kw) -> M.World:
    return M.World(records(**kw), care=True, hypothesis=True)


def change_key(w) -> str:
    """The 2026 change (the prior year's request may describe its own)."""
    crs = [n for n in w.nodes("ChangeRecord") if n["scope_id"] == H.A and n["event_end_utc"] == END]
    keys = sorted({n["logical_id"] for n in crs})
    assert len(keys) == 1, keys
    return keys[0]


def view(w, grant=None, as_of=None) -> dict:
    return w.hyp.read(grant or w.read, change_key(w), H.A, as_of=as_of)


def evreq(key, request_key, event, actor, *, at: dt.datetime, **kw) -> dict:
    return M.r("evidence_request", key, subject_scope={"kind": "household", "key": "home-a"},
               request_key=request_key, event=event, actor_id=actor, occurred_at=iso(at), available_at=iso(at),
               availability_basis="fixture", **kw)


def run_investigation(w, kind, *, actor="analyst-1", key="inv", at=END + dt.timedelta(hours=18), accept=True,
                      executor=None):
    """request (carer-3) -> accept (inst-2) -> execute: the journalled lifecycle, each event its own pass."""
    rec = view(w)["recommendation"]
    w.offer(evreq(f"{key}-1", key, "request", "carer-3", at=at, recommendation_id=[rec["id"]],
                  candidate_kind=kind, change_key=change_key(w), candidate_actor=actor))
    w.run()
    first = request(w, key)
    if first is None:            # a refused first request writes no version; the journal keeps the event
        return {"state": None, "refused": w.reviser.log[-1].get("refused")}
    if accept:
        w.offer(evreq(f"{key}-2", key, "accept", "inst-2", at=at + dt.timedelta(minutes=10)))
        w.run()
    w.offer(evreq(f"{key}-3", key, "execute", executor or actor, at=at + dt.timedelta(minutes=20)))
    w.run()
    return request(w, key)


def request(w, key):
    got = [r for r in w.hyp.evidence_requests(w.read, change_key(w), H.A) if r.get("request_key") == key]
    return got[0] if got else None
