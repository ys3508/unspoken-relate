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
import _mem as M
import _support as S
from unspoken.journal.journal import Journal
from test_care import replayed
from test_gate2_closure import URG, case, offer, world
from unspoken.care import lifecycle as LC
from unspoken.trace.receipt import receipt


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

    def test_a_genuine_correction_after_closure_reopens_and_names_the_new_version(self):
        w = resolved(self)
        closed_at = horizon(w)
        w.env.journal._clock = lambda: S.T0 - dt.timedelta(days=30)           # and the clock rolled back
        # A genuine correction (new version of the case's own evidence, entered after closure).
        fix = {**C.help_signal(hhmm="10:01"), "supersedes_version": 1, "available_at": M.ts(17, "19:00")}
        self.assertEqual([o.outcome for o in w.offer(fix)], ["corrected"])
        w.run()
        c = case(w)
        self.assertEqual((c["state"], c.get("reopen_rule")), ("REOPENED", LC.REOPEN_RULE_UNDERLYING))
        self.assertTrue(c["reopen_underlying_ids"] and all(i.endswith("@2") for i in c["reopen_underlying_ids"]))
        new = w.env.store.get(w.read, c["reopen_underlying_ids"], scope_ids=None)
        self.assertTrue(all(n["recorded_at_utc"] > closed_at for n in new.values()))
        self.assert_invariant(w)

    def test_a_correction_that_withdraws_support_revises_the_assessment_but_reopens_nothing(self):
        w = resolved(self)
        basis = list(case(w)["basis_ids"])
        self.rc_before = receipt(w.env.store, w.read, case(w)["id"], C.A, obs=w.obs, mem=w.memory, care=w.care,
                                 journal=w.env.journal)
        fix = {**C.help_signal(), "quality": "suspect", "supersedes_version": 1, "available_at": M.ts(17, "19:00")}
        self.assertEqual([o.outcome for o in w.offer(fix)], ["corrected"])
        w.run()
        lid = basis[0].rsplit("@", 1)[0]
        asm = sorted((n["version"], n["status"]) for n in
                     w.env.store.select(w.read, "ObservationAssessment", [], scope_ids=None) if n["logical_id"] == lid)
        self.assertEqual(asm, [(1, "supported"), (2, "unresolved")])      # the derived output is revised
        c = case(w)
        self.assertEqual(c["state"], "RESOLVED")                         # no new material evidence of need
        self.assertEqual(c["basis_ids"], basis)                          # the closed version is not rewritten
        # R30: history is kept, but the superseded basis is never shown as currently valid.
        self.assertIn("basis_superseded", c, "a superseded basis must be named on the current read")
        gone = c["basis_superseded"]                   # the assessment and the corrected observation
        self.assertEqual(gone[basis[0]], f"{lid}@2")
        self.assertTrue(set(gone) <= set(basis) and len(gone) == 2 and all(v.endswith("@2") for v in gone.values()))
        self.assertIs(c["basis_fit_for_current_use"], False)
        rc = receipt(w.env.store, w.read, c["id"], C.A, obs=w.obs, mem=w.memory, care=w.care, journal=w.env.journal)
        self.assertEqual(rc["receipt_id"], self.rc_before["receipt_id"])  # same explanation identity
        self.assertEqual(rc["current_standing"]["fitness"], "not_fit_for_current_use")
        self.assertIn("superseded_inputs", rc["current_standing"]["reasons"])
        self.assertEqual(rc["current_standing"]["inputs_superseded"][basis[0]], f"{lid}@2")
        self.assertIn("historical_conclusion", rc)
        self.assertNotIn("conclusion", rc)
        self.assert_invariant(w)

    def test_before_any_correction_the_closed_case_rests_on_current_evidence(self):
        w = resolved(self)
        c = case(w)
        self.assertNotIn("basis_superseded", c)
        rc = receipt(w.env.store, w.read, c["id"], C.A, obs=w.obs, mem=w.memory, care=w.care, journal=w.env.journal)
        self.assertNotIn("inputs_superseded", rc["current_standing"])


class PersistentRestart(unittest.TestCase):
    """The journal is a file. After a restart its last recorded time is read back from the file,
    so a clock that is behind after the restart still cannot place a new entry before it, and a
    store rebuilt from the reopened journal carries the journal's own times."""

    def test_reopened_journal_keeps_time_order_under_a_rolled_back_clock(self):
        w = resolved(self)
        path = w.env.journal.path
        before = [(e.seq, e.recorded_at) for e in w.env.journal.entries()]
        w.env.journal.close()
        back = S.T0 - dt.timedelta(days=365)
        j = Journal(path, clock=lambda: back)                                  # restart, clock a year behind
        self.addCleanup(j.close)
        self.assertEqual([(e.seq, e.recorded_at) for e in j.entries()], before)
        e = j.append(outcome="rejected", reason="restart_probe")
        self.assertGreater(e.recorded_at, before[-1][1])
        self.assertEqual(e.seq, before[-1][0] + 1)
        # A caller-supplied earlier time (the erasure marker reuses its intent's time) is moved too.
        e2 = j.append(outcome="rejected", reason="restart_probe", recorded_at=back)
        self.assertGreater(e2.recorded_at, e.recorded_at)
        j.verify()
        twin = S.Env("relate", tmp=w.env.tmp, name="restarted", journal=j, gateway=w.env.gw, in_memory=True)
        self.addCleanup(twin.store.close)
        twin.replay()
        by_entry = {(x.logical_id, x.version): x.recorded_at for x in j.entries() if x.outcome in ("accepted", "corrected")}
        nodes = twin.store.select(twin.engine(), "Observation", [], scope_ids=None)
        self.assertTrue(nodes)
        self.assertTrue(all(n["recorded_at_utc"] == by_entry[(n["logical_id"], n["version"])] for n in nodes))


if __name__ == "__main__":
    unittest.main()
