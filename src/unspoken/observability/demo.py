"""Synthetic observability walkthrough. Every answer printed here is computed by the engine.

    python -m unspoken.observability.demo [fixture-dir]

Builds a Relate store from `fixtures/synthetic/observability-day/day.jsonl`, asks five scoped
questions, then lets late evidence (`late.jsonl`) arrive, runs the revision worker, and shows
that only the affected answer changed while the earlier answer stays readable as it was
known. Finally it rebuilds a SQLite control store from the same journal, runs the same engine
and compares content hashes. Temporary files only; nothing is sent anywhere.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
import tempfile
from pathlib import Path

from ..governance.gateway import Actor, Gateway, Resource
from ..journal.journal import Journal
from ..store.base import Store
from ..store.ingest import Ingestor, catch_up
from .engine import Engine, WindowRequest
from .revision import Reviser

ROOT = Path(__file__).resolve().parents[3]
HOME = "synthetic:obs1:household:home-a"
KINDS = frozenset({"registry", "observation", "coverage", "context_fact", "derived", "queue"})
T0 = dt.datetime(2026, 3, 3, tzinfo=dt.timezone.utc)


def _clock():
    n = [0]

    def tick():
        n[0] += 1
        return T0 + dt.timedelta(seconds=n[0])
    return tick


def _grant(gw, store, role, action):
    return gw.authorise(Actor(role, role), action, Resource(store.store_id, store.mode, store.role,
                                                           record_kinds=KINDS | ({"label"} if role == "system_ingest" else set())))


def _line(a: dict) -> str:
    return (f"v{a.get('version', '-')}  result={a['result']:<12} capability={a['capability']:<18} "
            f"communication={a['communication_status']:<12} proposition={a['status']}")


def main(fixture_dir: str | None = None) -> int:
    fx = Path(fixture_dir) if fixture_dir else ROOT / "fixtures" / "synthetic" / "observability-day"
    tmp = Path(tempfile.mkdtemp(prefix="unspoken-obs-demo-"))
    try:
        gw = Gateway(clock=lambda: T0)
        store = Store.open("relate", tmp / "main.rl", gateway=gw, mode="SYNTHETIC_LAB", store_id="main")
        journal = Journal(tmp / "main.journal", clock=_clock())
        ing = Ingestor(store, journal, gw, _grant(gw, store, "system_ingest", "write"))
        read, write = _grant(gw, store, "system_engine", "read"), _grant(gw, store, "system_engine", "write")
        outcomes = [ing.offer(json.loads(x)).outcome for x in (fx / "day.jsonl").read_text().splitlines()]
        print(f"ingested day.jsonl: {outcomes.count('accepted')} accepted of {len(outcomes)}")
        engine = Engine(store, read, write)
        reviser = Reviser(store, engine, read, write)
        reviser.run()

        def q(start, end, cutoff, space="kitchen", predicate="detected_in_scope"):
            return WindowRequest(HOME, "presence", space, f"2026-03-02T{start}:00Z", f"2026-03-02T{end}:00Z",
                                 f"2026-03-02T{cutoff}:00Z", predicate)

        questions = [("observed motion", q("07:00", "08:00", "12:00")),
                     ("verified, nothing received", q("08:00", "09:00", "12:00")),
                     ("known outage", q("10:00", "11:00", "12:00")),
                     ("heartbeat only", q("11:00", "12:00", "12:00")),
                     ("hall, same hour as the outage", q("10:00", "11:00", "12:00", space="hall")),
                     ("resident inactive? (silence)", q("11:00", "12:00", "12:00", predicate="resident_inactive"))]
        print("\n1. Scoped questions, knowledge cut-off 12:00")
        for name, rq in questions:
            print(f"   {name:<32} {_line(engine.assess(rq, read))}")

        late = [ing.offer(json.loads(x)).outcome for x in (fx / "late.jsonl").read_text().splitlines()]
        print(f"\n2. Late evidence arrives (kitchen detection at 08:40, known at 12:30): {late}")
        n = reviser.run()
        for entry in reviser.log[-n:]:
            if entry.get("affected"):
                print(f"   change {entry['change']}: affected {len(entry['affected'])} assessment(s), "
                      f"wrote {entry['written']}")
        print("   unaffected assessments kept their single version:",
              all(len(engine.history(rq, read)) == 1 for name, rq in questions if name != "verified, nothing received"))

        rq = questions[1][1]
        print("\n3. Current answer and history for kitchen 08:00-09:00")
        print("   current                ", _line(engine.stored(rq, read)))
        then = engine.stored(rq, read, as_of="2026-03-02T12:00:00Z")
        print("   stored, as known 12:00 ", _line(then))
        print("   recomputed as of 12:00 ", _line(engine.evaluate(rq, read)))

        print("\n4. SQLite control rebuilt from the same journal, same engine")
        ctl = Store.open("sqlite", tmp / "ctl.db", gateway=gw, mode="SYNTHETIC_LAB", store_id="ctl")
        catch_up(ctl, journal, _grant(gw, ctl, "system_ingest", "write"))
        cr, cw = _grant(gw, ctl, "system_engine", "read"), _grant(gw, ctl, "system_engine", "write")
        cengine = Engine(ctl, cr, cw)
        Reviser(ctl, cengine, cr, cw).run()
        for _, rq0 in questions:                      # same questions at the same cut-off
            cengine.assess(rq0, cr)
        Reviser(ctl, cengine, cr, cw).run()
        # The control saw the late record before its first questions, so its version history
        # differs; the comparison is of answers, not of histories.
        same = all(engine.evaluate(rq0.at(c), read) == cengine.evaluate(rq0.at(c), cr)
                   for _, rq0 in questions for c in ("2026-03-02T12:00:00Z", "2026-03-02T12:30:00Z"))
        print("   identical answers on Relate and SQLite at cut-offs 12:00 and 12:30:", same)
        ctl.close()
        store.close()
        journal.close()
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
