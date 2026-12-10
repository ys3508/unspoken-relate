"""Synthetic walkthrough of temporal memory, run on the real engines (no preset answers).

    python -m unspoken.memory.demo

Uses fixtures/synthetic/memory-days in temporary Relate and SQLite stores. Prints what the
engines decide: day summaries with their coverage, the household-level reference baseline, the
change record and its candidate, the abstention of a resident-level request, a late detection
that revises only what rests on it, an approval, an as-known-at read, and Relate/SQLite parity.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import tempfile
from pathlib import Path

from ..governance.gateway import Actor, Gateway, Resource
from ..journal.journal import Journal
from ..store.base import Store
from ..store.ingest import Ingestor, catch_up
from ..observability.engine import Engine
from ..observability.revision import Reviser
from .engine import MemoryEngine
from .revision import MemoryHandler

ROOT = Path(__file__).resolve().parents[3] / "fixtures" / "synthetic" / "memory-days"
A, B = "synthetic:mem1:household:home-a", "synthetic:mem1:household:home-b"
REQ = "synthetic:mem1:request:"


def _rows(name):
    return [json.loads(x) for x in (ROOT / name).read_text().splitlines() if x.strip()]


KINDS = frozenset({"registry", "observation", "coverage", "context_fact", "derived", "queue"})
T0 = dt.datetime(2026, 3, 18, tzinfo=dt.timezone.utc)      # the journal's own clock: one tick per entry


def _clock():
    n = [0]

    def tick():
        n[0] += 1
        return T0 + dt.timedelta(seconds=n[0])
    return tick


def _grant(gw, store, role, action):
    return gw.authorise(Actor(role, role), action, Resource(store.store_id, store.mode, store.role,
                                                           record_kinds=KINDS | ({"label"} if role == "system_ingest" else set())))


def _side(store, gw):
    r, w = _grant(gw, store, "system_engine", "read"), _grant(gw, store, "system_engine", "write")
    obs = Engine(store, r, w)
    mem = MemoryEngine(store, obs, r, w)
    return mem, Reviser(store, obs, r, w, extensions=[MemoryHandler(store, mem, r)]), r


def _strip(objs):
    return {k: {f: v for f, v in o.items() if f != "computed_at"} for k, o in objs.items()}


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="unspoken-memory-demo-"))
    try:
        gw = Gateway(clock=lambda: T0)
        journal = Journal(tmp / "main.journal", clock=_clock())
        store = Store.open("relate", tmp / "main.rl", gateway=gw, mode="SYNTHETIC_LAB", store_id="main")
        ing = Ingestor(store, journal, gw, _grant(gw, store, "system_ingest", "write"))
        out = [ing.offer(x).outcome for x in _rows("days.jsonl")]
        print(f"ingested days.jsonl: {out.count('accepted')} accepted of {len(out)}")
        mem, rev, read = _side(store, gw)
        rev.run(limit=10_000)

        k = mem.objects(read, REQ + "kitchen-count", A)
        days = sorted((o for o in k.values() if o["label"] == "Feature"), key=lambda o: o["window"][0])
        print("\n1. Kitchen day summaries, household level (count only inside verified time)")
        for o in days:
            print(f"   {o['window'][0][:10]}  {o['completeness']:<8} eligible={str(o['eligible']):<5} "
                  f"count={(o['values'] or {}).get('count')}  verified_h={o['verified_seconds'] / 3600:g}"
                  + (f"  unusable={[u[3] for u in o['unusable']]}" if o["unusable"] else ""))
        d = mem.objects(read, REQ + "door-count", A)
        d14 = [o for o in d.values() if o["label"] == "Feature" and o["window"][0].startswith("2026-03-14")][0]
        print(f"   door 2026-03-14: {d14['completeness']} count={d14['values']['count']} (a verified zero)")

        ref = [o for o in k.values() if o.get("stage") == "reference"][0]
        ch = [o for o in k.values() if o["label"] == "ChangeRecord"][0]
        cand = [o for o in k.values() if o.get("stage") == "candidate"]
        print("\n2. Reference baseline, change record, candidate")
        print(f"   reference v{ref['version']} {ref['status']} support={ref['support_days']} days "
              f"interval={ref['intervals']['count']['low']:g}-{ref['intervals']['count']['high']:g} "
              f"attribution={ref['attribution']} method={ref['method']}")
        print(f"   change v{ch['version']} {ch['status']} sustained={[(s['key'], s['direction'], len(s['days'])) for s in ch['sustained']]} "
              f"cause={ch['cause']}")
        print(f"   day classes: {[x['class'] for x in ch['days']]}")
        if cand:
            print(f"   candidate v{cand[0]['version']} {cand[0]['status']} method={cand[0]['method']} "
                  f"interval={cand[0]['intervals']['count']['low']:g}-{cand[0]['intervals']['count']['high']:g} (not approved)")
        p = mem.objects(read, REQ + "kitchen-personal", A)
        pref = [o for o in p.values() if o.get("stage") == "reference"][0]
        print(f"   resident-level request: {pref['status']}")

        print("\n3. A late kitchen detection for 2026-03-05 (known 2026-03-17 09:00)")
        before = {lid: o["version"] for r_ in ("kitchen-count", "door-count") for lid, o in
                  mem.objects(read, REQ + r_, A).items()}
        b_before = {lid: o["version"] for lid, o in mem.objects(read, REQ + "lounge-count", B).items()}
        print("  ", [ing.offer(x).outcome for x in _rows("late.jsonl")])
        rev.run(limit=10_000)
        after = {lid: o for r_ in ("kitchen-count", "door-count") for lid, o in mem.objects(read, REQ + r_, A).items()}
        moved = sorted((o["label"], o.get("stage") or o["window"][0][:10], before[lid], o["version"])
                       for lid, o in after.items() if o["version"] != before[lid])
        print(f"   new versions: {moved}")
        print(f"   other memory objects unchanged: {len(after) - len(moved)} of {len(after)}; home-b unchanged: "
              f"{ {lid: o['version'] for lid, o in mem.objects(read, REQ + 'lounge-count', B).items()} == b_before}")
        then = [o for o in mem.objects(read, REQ + "kitchen-count", A, as_of="2026-03-17T00:00:00Z").values()
                if o.get("stage") == "reference"][0]
        print(f"   as known at 2026-03-17 00:00: reference v{then['version']} support={then['support_days']} "
              f"(today: {then['current_freshness']})")

        print("\n4. Approval of the exact candidate version (journalled)")
        k = mem.objects(read, REQ + "kitchen-count", A)
        cand = [o for o in k.values() if o.get("stage") == "candidate"][0]
        appr = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic",
                "release": "mem1", "entity_type": "request", "source_key": "approve-kitchen",
                "subject_scope": {"kind": "household", "key": "home-a"}, "request_kind": "baseline_approval",
                "state": "active", "rule_version": "mem/0.1-unvalidated", "target_key": cand["id"].split("@")[0],
                "target_version": cand["version"], "approver_role": "clinician",
                "available_at": "2026-03-17T12:00:00Z", "availability_basis": "fixture"}
        # Since Phase 5 an approval needs a named synthetic approver holding `approve_baseline` for
        # the household (never an authenticated person); the grant is journalled first.
        grant = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic",
                 "release": "mem1", "entity_type": "authority_grant", "source_key": "grant-clin-1",
                 "subject_scope": {"kind": "household", "key": "home-a"}, "actor_id": "clin-1",
                 "actor_role": "clinician", "operations": ["approve_baseline"],
                 "effective_from": "2026-03-17T00:00:00Z", "available_at": "2026-03-17T00:00:00Z",
                 "availability_basis": "fixture", "authentication": "synthetic_unauthenticated", "state": "active"}
        appr["approver_id"] = "clin-1"
        print("  ", ing.offer(grant).outcome, ing.offer(appr).outcome, "(synthetic approver clin-1)")
        rev.run(limit=10_000)
        k = mem.objects(read, REQ + "kitchen-count", A)
        app = [o for o in k.values() if o.get("stage") == "approved"][0]
        ref2 = [o for o in k.values() if o.get("stage") == "reference"][0]
        print(f"   approved from {app['approved_from'].split(':')[-1]}; reference still v{ref2['version']}")

        print("\n5. SQLite control rebuilt from the same journal, same engines")
        ctl = Store.open("sqlite", tmp / "ctl.db", gateway=gw, mode="SYNTHETIC_LAB", store_id="ctl")
        catch_up(ctl, journal, _grant(gw, ctl, "system_ingest", "write"))
        cmem, crev, cread = _side(ctl, gw)
        crev.run(limit=10_000)
        same = all(_strip(mem.objects(read, REQ + r_, s)) == _strip(cmem.objects(cread, REQ + r_, s))
                   for r_, s in (("kitchen-count", A), ("door-count", A), ("lounge-count", B), ("kitchen-personal", A)))
        print(f"   identical memory on Relate and SQLite: {same}")
        ctl.close()
        store.close()
        journal.close()
        return 0 if same else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
