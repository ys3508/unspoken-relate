"""Phase 2 closure: durable requests (A1), fail-closed reads before revision (A2), historical
freshness (A3) and runtime versus knowledge time (A4). Synthetic data only."""
from __future__ import annotations

import datetime as dt
import unittest

import _obs as O
import _support as S
from unspoken.contracts.jsonio import canon_value
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.observability import requests as RQ
from unspoken.observability.engine import Engine
from unspoken.observability.revision import Reviser

FACTS = [
    O.cov("k-v-08", "kitchen-pir", "verified_available", "08:00", "09:00"),
    O.status("k-c-08", "kitchen-pir", "completeness", "ok", "08:00", "09:00"),
    O.cov("h-v-08", "hall-pir", "verified_available", "08:00", "09:00"),
    O.status("h-c-08", "hall-pir", "completeness", "ok", "08:00", "09:00"),
    O.cov("l-v-08", "lounge-pir", "verified_available", "08:00", "09:00"),
    O.status("l-c-08", "lounge-pir", "completeness", "ok", "08:00", "09:00"),
]
KITCHEN = O.request("kitchen-0809", "kitchen", "08:00", "09:00", "09:30")
HALL = O.request("hall-0809", "hall", "08:00", "09:00", "09:30")
LOUNGE = O.request("lounge-0809", "lounge", "08:00", "09:00", "09:30", home="home-b")
LATE_OBS = O.ob("k-0840", "kitchen-pir", "home-a", "08:40", avail="10:00")
HALL_OUT = O.cov("h-u-08", "hall-pir", "unavailable", "08:30", "09:00", avail="11:00", basis="device_report")
RUNTIME = ("recorded_at_utc", "computed_at_utc", "stale", "stale_reason")


def T(hhmm: str) -> dt.datetime:
    return dt.datetime.fromisoformat(O.t(hhmm).replace("Z", "+00:00"))


def derived(env) -> dict[str, dict]:
    rows = env.store.select(env.engine(), "ObservationAssessment", [], scope_ids=None)
    return {n["id"]: {k: v for k, v in n.items() if k not in RUNTIME} for n in rows}


def reqs(env) -> list[dict]:
    return sorted(env.store.select(env.engine(), "MonitorRequest", [], scope_ids=None), key=lambda n: n["id"])


def kitchen_q(w):
    return RQ.window_request(w.env.store.get(w.read, [O.ID + "request:kitchen-0809@1"], scope_ids=None)
                             [O.ID + "request:kitchen-0809@1"])


class Requests(unittest.TestCase):
    """A1. A monitoring request is journalled; the worker answers it and keeps it current; a
    store rebuilt from the journal reconstructs answers and obligations unasked."""

    def setUp(self):
        self.w = O.World(extra=FACTS)

    def tearDown(self):
        self.w.close()

    def rebuilt(self, name="rebuilt"):
        env = S.Env("relate", tmp=self.w.env.tmp, name=name, journal=self.w.env.journal, gateway=self.w.env.gw)
        eng = Engine(env.store, env.engine(), env.engine_write())
        return env, Reviser(env.store, eng, env.engine(), env.engine_write()), eng

    def test_registration_is_a_journalled_request_answered_by_the_worker(self):
        out = self.w.offer(KITCHEN)[0]
        self.assertEqual(out.outcome, "accepted")
        self.assertIn(out.seq, [e.seq for e in self.w.env.journal.entries(after_seq=0)])
        self.assertEqual(self.w.assessments(), [])            # nothing computed at ingest time
        self.w.reviser.run()
        [a] = self.w.assessments()
        rid = O.ID + "request:kitchen-0809@1"
        self.assertEqual((a["request_id"], a["result"], a["version"]), (rid, "not_detected", 1))
        self.assertEqual(a["cutoff_utc"], T("09:30"))
        req = self.w.env.store.get(self.w.read, [rid], scope_ids=None)[rid]
        self.assertEqual(a["known_by_utc"], req["recorded_at_utc"])
        self.assertEqual(self.w.env.store.edges_from(self.w.read, [a["id"]], ("ANSWERS",), scope_ids=[O.A]),
                         [(a["id"], rid)])

    def test_the_request_is_kept_current_by_new_evidence(self):
        self.w.offer(KITCHEN, HALL)
        self.w.reviser.run()
        self.w.offer(LATE_OBS)
        self.w.reviser.run()
        k = [r for r in RQ.requests(self.w.env.store, self.w.read, O.A) if r["spatial_scope"] == "kitchen"][0]
        chain = RQ.answers(self.w.env.store, self.w.read, k)
        self.assertEqual([(a["version"], a["result"]) for a in chain], [(1, "not_detected"), (2, "detected")])
        hall = [a for a in self.w.assessments() if a["spatial_scope"] == "hall"]
        self.assertEqual([a["version"] for a in hall], [1])     # the hall answer was not touched

    def test_rebuild_reconstructs_answers_and_obligations_without_asking_again(self):
        # Original run: the worker runs after every step.
        for rec in (KITCHEN, HALL, LOUNGE, LATE_OBS, HALL_OUT):
            self.w.offer(rec)
            self.w.reviser.run()
        self.w.offer(RQ.retirement(HALL, retired_at=O.t("11:30")))
        self.w.reviser.run()
        orig, orig_reqs = derived(self.w.env), reqs(self.w.env)
        # kitchen v1, v2 (late detection); hall v1, v2 (outage); lounge v1
        self.assertEqual(sorted((a["spatial_scope"], a["version"]) for a in orig.values()),
                         [("hall", 1), ("hall", 2), ("kitchen", 1), ("kitchen", 2), ("lounge", 1)])
        env, rev, eng = self.rebuilt()
        try:
            self.assertEqual(derived(env), {})              # derived answers are not journalled...
            self.assertEqual([{k: v for k, v in n.items() if k not in RUNTIME} for n in reqs(env)],
                             [{k: v for k, v in n.items() if k not in RUNTIME} for n in orig_reqs])
            rev.run()                                        # ...the worker alone restores them
            self.assertEqual(derived(env), orig)
            active = RQ.requests(env.store, env.engine(), O.A, state="active")
            self.assertEqual([r["spatial_scope"] for r in active], ["kitchen"])
            # The obligation survives the rebuild: new evidence still revises the kitchen answer.
            env.ingestor.offer(O.ob("k-0850", "kitchen-pir", "home-a", "08:50", avail="12:00"))
            rev.run()
            self.assertEqual(max(a["version"] for a in derived(env).values() if a["spatial_scope"] == "kitchen"), 3)
        finally:
            env.close()

    def test_the_answer_does_not_depend_on_when_the_worker_ran(self):
        """Same journal, worker run late: every version reads only what had been recorded when
        its change arrived, so a late worker writes what a prompt one did."""
        for rec in (KITCHEN, HALL, LATE_OBS, HALL_OUT):
            self.w.offer(rec)
            self.w.reviser.run()
        prompt = derived(self.w.env)
        env, rev, _ = self.rebuilt()
        try:
            rev.run()                                        # one late run over the whole queue
            self.assertEqual(derived(env), prompt)
        finally:
            env.close()

    def test_a_retired_request_keeps_its_history_and_is_no_longer_revised(self):
        self.w.offer(KITCHEN)
        self.w.reviser.run()
        self.assertEqual(self.w.offer(RQ.retirement(KITCHEN, retired_at=O.t("09:45")))[0].outcome, "corrected")
        self.w.offer(LATE_OBS)
        self.w.reviser.run()
        self.assertEqual([(a["version"], a["result"]) for a in self.w.assessments()], [(1, "not_detected")])
        self.assertEqual(RQ.requests(self.w.env.store, self.w.read, O.A)[0]["state"], "retired")

    def test_a_request_cannot_be_changed_only_retired(self):
        self.w.offer(KITCHEN)
        moved = {**KITCHEN, "spatial_scope": "hall", "supersedes_version": 1, "available_at": O.t("10:00")}
        self.assertEqual(self.w.offer(moved)[0].reason, "request_change_not_retirement")
        moved_and_retired = {**moved, "state": "retired"}     # retiring cannot also change the question
        self.assertEqual(self.w.offer(moved_and_retired)[0].reason, "request_change_not_retirement")
        self.assertEqual(self.w.offer(RQ.retirement(KITCHEN, retired_at=O.t("10:00")))[0].outcome, "corrected")
        early = O.request("early", "kitchen", "08:00", "09:00", "12:00", "10:00")
        self.assertEqual(self.w.offer(early)[0].reason, "cutoff_after_registration")

    def test_a_one_off_historical_query_leaves_no_obligation(self):
        self.w.engine.evaluate(O.req("08:00", "09:00", "09:30"), self.w.read)
        self.assertEqual((self.w.assessments(), reqs(self.w.env)), ([], []))

    def test_requests_are_read_with_the_callers_grant(self):
        self.w.offer(KITCHEN, LOUNGE)
        g = self.w.caregiver(O.B)
        self.assertEqual([r["spatial_scope"] for r in RQ.requests(self.w.env.store, g, O.B)], ["lounge"])
        with self.assertRaises(AccessDenied):
            RQ.requests(self.w.env.store, g, O.A)

    def test_erasure_removes_requests_and_a_rebuild_does_not_restore_them(self):
        self.w.offer(KITCHEN, LOUNGE)
        self.w.reviser.run()
        admin = self.w.env.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(self.w.env.store, self.w.env.journal, self.w.env.gw, admin, O.A)
        self.assertEqual([n["scope_id"] for n in reqs(self.w.env)], [O.B])
        env, rev, _ = self.rebuilt("after-erasure")
        try:
            rev.run()
            self.assertEqual([n["scope_id"] for n in reqs(env)], [O.B])
            self.assertEqual({a["scope_id"] for a in derived(env).values()}, {O.B})
        finally:
            env.close()

    def test_withdrawal_is_not_undone_by_a_rebuild(self):
        self.w.offer(KITCHEN, LOUNGE)
        admin = self.w.env.grant("system_engine", "admin", kinds=())
        privacy.withdraw_consent(self.w.env.store, self.w.env.journal, self.w.env.gw, admin, O.A)
        env, rev, eng = self.rebuilt("after-withdrawal")
        try:
            rev.run()
            self.assertEqual({a["scope_id"] for a in derived(env).values()}, {O.B})   # A never answered
            with self.assertRaises(AccessDenied):
                RQ.requests(env.store, env.engine(), O.A)
        finally:
            env.close()


@S.file_store
class PendingRevision(unittest.TestCase):
    """A2. Between "evidence committed" and "revised answer committed" a matched answer is not
    served as current."""

    def setUp(self):
        self.w = O.World(extra=FACTS)
        self.w.offer(KITCHEN, HALL)
        self.w.reviser.run()

    def tearDown(self):
        self.w.close()

    def test_an_answer_reached_by_scoped_watch_is_pending_until_revised(self):
        q = kitchen_q(self.w)
        self.assertEqual(self.w.engine.stored(q, self.w.read)["freshness"], "current")
        self.w.offer(LATE_OBS)                               # committed, queued, worker not run
        now = self.w.engine.stored(q, self.w.read)
        self.assertEqual((now["freshness"], now["result"], now["status"]), ("pending_revision", None, None))
        self.assertEqual(now["withheld_values"]["result"], "not_detected")
        self.assertTrue(now["pending_change"].startswith("chg:"))
        hall = [r for r in RQ.requests(self.w.env.store, self.w.read, O.A) if r["spatial_scope"] == "hall"][0]
        hall_q = RQ.window_request(self.w.env.store.get(self.w.read, [hall["id"]], scope_ids=None)[hall["id"]])
        self.assertEqual(self.w.engine.stored(hall_q, self.w.read)["freshness"], "current")   # unrelated: served
        self.w.reviser.run()
        after = self.w.engine.stored(q, self.w.read)
        self.assertEqual((after["freshness"], after["result"], after["version"]), ("current", "detected", 2))

    def test_an_interrupted_worker_leaves_the_answer_pending_after_restart(self):
        q = kitchen_q(self.w)
        self.w.offer(LATE_OBS)
        claimed = self.w.env.store.queue_claim(self.w.write, "doomed-worker", 1)
        self.assertEqual(len(claimed), 1)
        self.w.env.store.close()                             # the process dies holding the change
        env = S.Env("relate", tmp=self.w.env.tmp, name="main", journal=self.w.env.journal, gateway=self.w.env.gw)
        self.w.env.store = env.store
        self.assertEqual(env.store.recovered_changes, 1)
        eng = Engine(env.store, env.engine(), env.engine_write())
        self.assertEqual(eng.stored(q, env.engine())["freshness"], "pending_revision")
        Reviser(env.store, eng, env.engine(), env.engine_write()).run()
        self.assertEqual(eng.stored(q, env.engine())["result"], "detected")

    def test_a_stale_answer_is_withheld_even_with_no_change_open(self):
        """Staleness alone fails closed: no open change is needed to withhold a stale answer."""
        q = kitchen_q(self.w)
        [a] = [n for n in self.w.assessments() if n["spatial_scope"] == "kitchen"]
        self.w.env.store.mark_stale_ids(self.w.write, [a["id"]], "test:dependency_superseded")
        self.assertEqual(self.w.env.store.queue(self.w.read, "pending"), [])
        now = self.w.engine.stored(q, self.w.read)
        self.assertEqual((now["freshness"], now.get("result"), now.get("stale_reason")),
                         ("stale", None, "test:dependency_superseded"))

    def test_a_change_already_read_does_not_hold_an_answer(self):
        """The answer's own inputs, still queued, do not make it pending: it already read them."""
        w = O.World()
        try:
            w.offer(*FACTS, KITCHEN)
            claimed = w.env.store.queue_claim(w.write, "w", 100)     # every change open, none done
            [req] = [c for c in claimed if c["kind"] == "request"]
            w.reviser.handle(req)                                    # only the request is answered
            self.assertGreater(len(w.env.store.queue(w.read, "in_flight")), len(FACTS) - 1)
            self.assertEqual(w.engine.stored(kitchen_q(w), w.read)["freshness"], "current")
        finally:
            w.close()


class HistoricalFreshness(unittest.TestCase):
    """A3. What was known at T1 stays readable as it was; how it stands today is separate."""

    def setUp(self):
        self.w = O.World(extra=FACTS)
        self.w.offer(KITCHEN)
        self.w.reviser.run()
        self.q = kitchen_q(self.w)

    def tearDown(self):
        self.w.close()

    def test_valid_at_t1_invalidated_at_t2_still_reads_as_known_at_t1(self):
        self.w.offer(LATE_OBS)                                         # T2: new evidence
        then = self.w.engine.stored(self.q, self.w.read, as_of=O.t("09:45"))
        self.assertEqual((then["historical"], then["version"], then["result"], then["status"]),
                         (True, 1, "not_detected", "contradicted"))
        self.assertEqual(then["current_freshness"], "pending_revision")
        self.assertIsNone(self.w.engine.stored(self.q, self.w.read)["result"])   # current, before recomputation
        self.w.reviser.run()
        now = self.w.engine.stored(self.q, self.w.read)
        self.assertEqual((now["version"], now["result"], now["freshness"]), (2, "detected", "current"))
        then = self.w.engine.stored(self.q, self.w.read, as_of=O.t("09:45"))
        self.assertEqual((then["version"], then["result"], then["current_freshness"]),
                         (1, "not_detected", "superseded"))

    def test_a_stale_mark_does_not_rewrite_the_past(self):
        fixed = {**FACTS[0], "status": "unavailable", "supersedes_version": 1, "available_at": O.t("12:00")}
        self.assertEqual(self.w.offer(fixed)[0].outcome, "corrected")    # stale through dependency
        now = self.w.engine.stored(self.q, self.w.read)
        self.assertEqual((now["freshness"], now["result"]), ("stale", None))
        then = self.w.engine.stored(self.q, self.w.read, as_of=O.t("09:45"))
        self.assertEqual((then["result"], then["capability"], then["current_freshness"]),
                         ("not_detected", "verified_available", "stale"))

    def test_historical_reads_obey_current_withdrawal(self):
        g = self.w.caregiver(O.A)
        self.assertEqual(self.w.engine.stored(self.q, g, as_of=O.t("09:45"))["version"], 1)
        admin = self.w.env.grant("system_engine", "admin", kinds=())
        privacy.withdraw_consent(self.w.env.store, self.w.env.journal, self.w.env.gw, admin, O.A)
        with self.assertRaises(AccessDenied):
            self.w.engine.stored(self.q, g, as_of=O.t("09:45"))


class RuntimeTime(unittest.TestCase):
    """A4. Knowledge time says what an answer could know; runtime metadata says when this
    process computed it. A replay today is stamped today."""

    def test_computation_time_is_recorded_apart_from_the_cutoff(self):
        w = O.World(extra=FACTS)
        try:
            when = dt.datetime(2031, 5, 6, 7, 8, 9, tzinfo=dt.timezone.utc)
            eng = Engine(w.env.store, w.read, w.write, clock=lambda: when)
            eng.assess(O.req("08:00", "09:00", "09:30"), w.read)
            [a] = w.assessments()
            self.assertEqual((a["computed_at_utc"], a["recorded_at_utc"]), (when, when))
            self.assertEqual(a["cutoff_utc"], T("09:30"))
            h1 = w.env.hash()
            other = Engine(w.env.store, w.read, w.write, clock=lambda: when + dt.timedelta(days=1))
            fixed = {**FACTS[0], "status": "unavailable", "supersedes_version": 1, "available_at": O.t("12:00")}
            w.offer(fixed)
            other.assess(O.req("08:00", "09:00", "12:00"), w.read)
            v2 = [n for n in w.assessments() if n["version"] == 2][0]
            self.assertEqual(v2["computed_at_utc"], when + dt.timedelta(days=1))
            self.assertNotEqual(h1, w.env.hash())             # the content changed, not just the clock
        finally:
            w.close()

    def test_runtime_metadata_is_not_part_of_the_content(self):
        hashes = []
        for day in (1, 2):
            w = O.World(extra=FACTS)
            try:
                eng = Engine(w.env.store, w.read, w.write,
                             clock=lambda d=day: dt.datetime(2030, 1, d, tzinfo=dt.timezone.utc))
                eng.assess(O.req("08:00", "09:00", "09:30"), w.read)
                hashes.append(w.env.hash())
            finally:
                w.close()
        self.assertEqual(hashes[0], hashes[1])


class Parity(unittest.TestCase):
    def test_relate_and_sqlite_reconstruct_the_same_requests_and_answers(self):
        w = O.World(extra=FACTS)
        try:
            for rec in (KITCHEN, HALL, LOUNGE, LATE_OBS, HALL_OUT):
                w.offer(rec)
                w.reviser.run()
            ctl = S.Env("sqlite", tmp=w.env.tmp, name="ctl", journal=w.env.journal, gateway=w.env.gw)
            try:
                ctl.replay()
                eng = Engine(ctl.store, ctl.engine(), ctl.engine_write())
                Reviser(ctl.store, eng, ctl.engine(), ctl.engine_write()).run()
                self.assertEqual(derived(ctl), derived(w.env))
                self.assertEqual(w.env.hash(), ctl.hash())
            finally:
                ctl.store.close()
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()


class Gate1Integration(unittest.TestCase):
    """Interfaces settled when the closure was merged with the Phase 2 audit (gate 1)."""

    def test_the_second_version_query_respects_known_by(self):
        """OBS-R06 picks the newest version before the window; that second query must not see a
        correction recorded after `known_by` (merge requirement 2 of the audit)."""
        from unspoken.store.view import View
        w = O.World(extra=[O.ob("k-mv", "kitchen-pir", "home-a", "08:10")])
        self.addCleanup(w.close)
        v1 = w.env.store.get(w.read, [O.ID + "observation:k-mv@1"], scope_ids=[O.A])[O.ID + "observation:k-mv@1"]
        w.env.ingestor.correct(O.ob("k-mv", "kitchen-pir", "home-a", "10:10", avail="11:00", supersedes_version=1))
        then = View(w.env.store, w.read, known_by=v1["recorded_at_utc"])
        got = then.observations(O.A, as_of=O.t("12:00"), event_from=O.t("08:00"), event_to=O.t("09:00"))
        self.assertEqual([r["id"] for r in got], [O.ID + "observation:k-mv@1"])
        now = View(w.env.store, w.read)
        self.assertEqual(now.observations(O.A, as_of=O.t("12:00"), event_from=O.t("08:00"), event_to=O.t("09:00")), [])

    def test_roles_and_registry_inputs_are_typed_edges(self):
        """I-06: evidence roles and the registry entries read are queryable in the graph."""
        w = O.World(extra=[O.cov("k-v", "kitchen-pir", "verified_available", "08:00", "09:00"),
                           O.status("k-c", "kitchen-pir", "completeness", "ok", "08:00", "09:00"),
                           O.ob("k-0810", "kitchen-pir", "home-a", "08:10")])
        self.addCleanup(w.close)
        a = w.engine.assess(O.req("08:00", "09:00", "09:30"), w.read)
        edges = lambda t: {d for _, d in w.env.store.edges_from(w.read, [a["id"]], (t,), scope_ids=[O.A])}
        self.assertEqual(edges("SUPPORTED_BY"), set(a["supporting_ids"]))
        self.assertEqual(edges("COVERAGE_BASIS"), set(a["coverage_basis_ids"]))
        # Every presence channel of the household was considered (the hall one is not placed in
        # the kitchen); the lounge one belongs to another household and is not.
        presence = [O.ID + "channel:hall-pir", O.ID + "channel:kitchen-pir"]
        self.assertEqual(edges("READ_REGISTRY"), set(presence))
        self.assertEqual(a["registry_ids"], presence)
        deps = edges("DEPENDS_ON")
        self.assertTrue(edges("SUPPORTED_BY") | edges("COVERAGE_BASIS") <= deps)
        self.assertIsInstance(a["knowledge_seq"], int)

    def test_an_unverified_or_unknown_extent_placement_does_not_establish_a_spatial_fact(self):
        """Owner boundary (gate 1): the detection is counted and cited, never `supported`."""
        for kw in ({"verification": "unverified"}, {"extent": "unknown"}):
            # A channel whose only placement is the doubtful one (no conflict with another).
            w = O.World(extra=[O.channel("odd-pir", "home-a"),
                               O.place("odd-p", "odd-pir", "kitchen", "08:00", "09:00", **kw),
                               O.ob("o-0810", "odd-pir", "home-a", "08:10")])
            self.addCleanup(w.close)
            a = w.engine.evaluate(O.req("08:00", "09:00", "09:30"), w.read)
            self.assertNotIn(O.ID + "observation:o-0810@1", a["supporting_ids"], kw)
            self.assertNotEqual(a["status"], "supported", kw)
            self.assertIn(O.ID + "observation:o-0810@1", a["context_ids"])
