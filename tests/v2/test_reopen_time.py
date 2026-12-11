"""Reopening and time (Phase 7 reconciliation, item 3).

`reopen_assessment` compares each evidence version's journal recording time (`recorded_at_utc`)
with the case's closure horizon (`known_by_utc`), not its journal sequence: evidence nodes do not
store their sequence. This is safe because of one invariant, kept by `Journal.append`
(G1-R05): recording times strictly increase with sequence, whatever the clock does. So for any
two entries, time order and sequence order agree, and "entered after the horizon" means "has a
later journal position". These tests check that invariant on the store, and the reopening
behaviour under a clock stepped back, a frozen clock, a duplicate offer and a rebuild.
"""
import datetime as dt
import unittest

import _care as C
import _support as S
from test_care import replayed
from test_gate2_closure import URG, case, offer, world
from unspoken.care import lifecycle as LC


def resolved(test):
    w = world(sources=("help-bath",))
    test.addCleanup(w.close)
    offer(test, w, C.event("sv", URG, "start_verification", "carer-1"),
          C.event("out", URG, "verified_outcome", "carer-1", at="18:00", verification_scope=["bathroom"],
                  source_kind="direct_observation", outcome="safe_verified"))
    test.assertEqual(case(w)["state"], "RESOLVED")
    return w


def horizon(w):
    """The closed case version's closure horizon, as stored."""
    cid = case(w)["id"]
    return w.env.store.get(w.read, [cid], scope_ids=None)[cid]["known_by_utc"]


def evidence_times(w):
    """(seq, recorded_at) of every applied journal entry, and every stored evidence version's
    recorded time against its entry."""
    entries = [e for e in w.env.journal.entries() if e.outcome in ("accepted", "corrected")]
    by_version = {(e.logical_id, e.version): e for e in entries}
    nodes = w.env.store.select(w.read, "Observation", [], scope_ids=None)
    return entries, [(n["recorded_at_utc"], by_version[(n["logical_id"], n["version"])].recorded_at) for n in nodes]


class TimeOrderIsJournalOrder(unittest.TestCase):
    def assert_invariant(self, w):
        entries, pairs = evidence_times(w)
        times = [e.recorded_at for e in w.env.journal.entries()]
        self.assertTrue(all(a < b for a, b in zip(times, times[1:])), "recording time must strictly increase")
        self.assertTrue(pairs and all(a == b for a, b in pairs), "an evidence version's time is its entry's time")

    def test_clock_stepped_back_still_reopens_new_evidence_and_keeps_order(self):
        w = resolved(self)
        closed_at = horizon(w)
        w.env.journal._clock = lambda: S.T0 - dt.timedelta(days=30)           # clock rolled back
        offer(self, w, C.help_signal(hhmm="20:00", i=1))
        c = case(w)
        self.assertEqual((c["state"], c.get("reopen_rule")), ("REOPENED", LC.REOPEN_RULE_UNDERLYING))
        new = w.env.store.get(w.read, c["reopen_underlying_ids"], scope_ids=None)
        self.assertTrue(all(n["recorded_at_utc"] > closed_at for n in new.values()))
        self.assert_invariant(w)

    def test_a_frozen_clock_gives_distinct_ordered_times(self):
        w = resolved(self)
        frozen = horizon(w)
        w.env.journal._clock = lambda: frozen                                  # every tick the same instant
        offer(self, w, C.help_signal(hhmm="20:00", i=1), C.help_signal(hhmm="20:05", i=2))
        self.assertEqual(case(w)["state"], "REOPENED")
        self.assert_invariant(w)

    def test_duplicate_offer_after_rollback_reopens_nothing(self):
        w = resolved(self)
        w.env.journal._clock = lambda: S.T0 - dt.timedelta(days=30)
        self.assertEqual([o.outcome for o in w.offer(C.help_signal())], ["duplicate"])
        w.run()
        self.assertEqual(case(w)["state"], "RESOLVED")
        self.assert_invariant(w)

    def test_rebuild_from_the_journal_recomputes_without_new_reopening(self):
        w = resolved(self)
        offer(self, w, C.help_signal(hhmm="20:00", i=1))
        want = {k: (c["state"], c.get("reopen_rule"), c.get("reopen_underlying_ids")) for k, c in C.view(w)["cases"].items()}
        twin = S.Env("relate", tmp=w.env.tmp, name="twin", journal=w.env.journal, gateway=w.env.gw)
        try:
            twin.replay()
            care, r = replayed(twin)
            got = {k: (c["state"], c.get("reopen_rule"), c.get("reopen_underlying_ids"))
                   for k, c in care.read(r, C.ID + "request:care-a", C.A)["cases"].items()}
            self.assertEqual(got, want)
        finally:
            twin.store.close()


if __name__ == "__main__":
    unittest.main()
