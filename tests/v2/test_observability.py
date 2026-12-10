"""Development tests for the observability engine (Phase 2). Synthetic data only.

These are public engineering tests written from `docs/v2_update/observability-engine-spec.md`
§13 (OBS-A01 to OBS-A17); they are not hidden acceptance cases and carry no answer key. Each
test asserts the persisted state, the returned answer or a side effect, not a self-report.
"""
import json
import unittest

import _obs as O
import _support as S
from unspoken.contracts.errors import ContractError
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.observability.engine import Engine, WindowRequest
from unspoken.observability.revision import Reviser
from unspoken.store.base import MAX_ATTEMPTS, Store
from unspoken.store.ops import Batch, EdgeOp, NodeOp
from unspoken.store.writer import SchemaViolation

SCENARIO = [
    # kitchen, home-a
    O.cov("k-v-07", "kitchen-pir", "verified_available", "07:00", "09:00"),
    O.status("k-c-07", "kitchen-pir", "completeness", "ok", "07:00", "09:00"),
    O.ob("k-0720", "kitchen-pir", "home-a", "07:20"),
    O.ob("k-0800", "kitchen-pir", "home-a", "08:00", result="not_detected"),   # explicit negative at 08:00
    O.cov("k-u-10", "kitchen-pir", "unavailable", "10:00", "11:00", basis="device_report", reason="outage"),
    O.status("k-hb-11", "kitchen-pir", "communication", "ok", "11:00", "12:00"),
    O.cov("k-v-12", "kitchen-pir", "verified_available", "12:00", "14:00"),
    O.status("k-link-12a", "kitchen-pir", "communication", "failed", "12:00", "12:30"),
    O.status("k-link-12b", "kitchen-pir", "communication", "ok", "12:30", "14:00"),
    O.ob("k-1500", "kitchen-pir", "home-a", "15:00", result="invalid"),
    O.ob("k-1600", "kitchen-pir", "home-a", "16:00", end="17:00", result="no_record"),
    O.ob("k-1630", "kitchen-pir", "home-a", "16:30", quality="imputed"),
    O.cov("k-v-18", "kitchen-pir", "verified_available", "18:00", "19:00"),
    O.cov("k-u-18", "kitchen-pir", "unavailable", "18:00", "19:00", basis="device_report"),
    O.status("k-c-18", "kitchen-pir", "completeness", "ok", "18:00", "19:00"),
    # hall, home-a: healthy while the kitchen is out
    O.cov("h-v-10", "hall-pir", "verified_available", "10:00", "11:00"),
    O.status("h-c-10", "hall-pir", "completeness", "ok", "10:00", "11:00"),
    # den, home-a: covers part of the room only
    O.channel("den-pir", "home-a"), O.place("den-pir-p", "den-pir", "den", extent="partial"),
    O.cov("d-v-07", "den-pir", "verified_available", "07:00", "08:00"),
    O.status("d-c-07", "den-pir", "completeness", "ok", "07:00", "08:00"),
    # lounge, home-b: several occupants
    O.cov("l-v-07", "lounge-pir", "verified_available", "07:00", "08:00"),
    O.status("l-c-07", "lounge-pir", "completeness", "ok", "07:00", "08:00"),
    O.ob("l-0710", "lounge-pir", "home-b", "07:10"),
]
LATE = "23:00"


class Scenarios:
    """Run on both stores: Relate (authoritative) and SQLite (built from the same journal)."""
    KIND = "relate"

    @classmethod
    def setUpClass(cls):
        cls.src = O.World(extra=SCENARIO)
        if cls.KIND == "relate":
            cls.w = cls.src
        else:
            cls.ctl = S.Env("sqlite", tmp=cls.src.env.tmp, name="ctl", journal=cls.src.env.journal,
                            gateway=cls.src.env.gw)
            cls.ctl.replay()
            cls.w = type("W", (), {})()
            cls.w.env, cls.w.read, cls.w.write = cls.ctl, cls.ctl.engine(), cls.ctl.engine_write()
            cls.w.engine = Engine(cls.ctl.store, cls.w.read, cls.w.write)

    @classmethod
    def tearDownClass(cls):
        if cls.KIND != "relate":
            cls.ctl.store.close()
        cls.src.close()

    def assess(self, start, end, **kw):
        a = self.w.engine.assess(O.req(start, end, kw.pop("cutoff", LATE), **kw), self.w.read)
        node = self.w.env.store.get(self.w.read, [a["id"]], scope_ids=[kw.get("scope", O.A)])[a["id"]]
        return a, node

    def triple(self, node):
        return node["result"], node["capability"], node["status"]

    # 1 ------------------------------------------------------------------------------------
    def test_valid_detection(self):
        a, n = self.assess("07:00", "08:00")
        self.assertEqual(self.triple(n), ("detected", "verified_available", "supported"))
        self.assertEqual(n["supporting_ids"], [O.ID + "observation:k-0720@1"])
        self.assertIn(O.ID + "coverage:k-v-07@1", n["coverage_basis_ids"])

    # 2 ------------------------------------------------------------------------------------
    def test_not_detected_needs_verified_complete_coverage(self):
        a, n = self.assess("08:00", "09:00")
        self.assertEqual(self.triple(n), ("not_detected", "verified_available", "contradicted"))
        self.assertEqual(n["aggregate_completeness"], "complete")
        self.assertEqual(n["contradicting_ids"], [O.ID + "observation:k-0800@1"])

    # 3 ------------------------------------------------------------------------------------
    def test_no_record_with_unknown_coverage(self):
        a, n = self.assess("09:00", "10:00")
        self.assertEqual(self.triple(n), ("no_record", "unknown", "unresolved"))
        self.assertIn("coverage_gap", n["uncertainty_reasons"])
        self.assertIn("verified_measurement_coverage", n["missing_requirements"])

    def test_three_empty_windows_are_distinguishable(self):
        got = {w: self.triple(self.assess(*w)[1])[:2] for w in (("08:00", "09:00"), ("09:00", "10:00"), ("10:00", "11:00"))}
        self.assertEqual(got, {("08:00", "09:00"): ("not_detected", "verified_available"),
                               ("09:00", "10:00"): ("no_record", "unknown"),
                               ("10:00", "11:00"): ("no_record", "unavailable")})

    # 4 ------------------------------------------------------------------------------------
    def test_known_outage(self):
        a, n = self.assess("10:00", "11:00")
        self.assertEqual(self.triple(n), ("no_record", "unavailable", "unresolved"))
        self.assertIn(O.ID + "coverage:k-u-10@1", n["coverage_basis_ids"])

    # 5 ------------------------------------------------------------------------------------
    def test_heartbeat_is_communication_only(self):
        a, n = self.assess("11:00", "12:00")
        self.assertEqual(n["communication_status"], "connected")
        self.assertEqual(self.triple(n), ("no_record", "unknown", "unresolved"))
        self.assertIn(O.ID + "device_status:k-hb-11@1", n["coverage_basis_ids"])

    # 6 ------------------------------------------------------------------------------------
    def test_partial_spatial_coverage(self):
        a, n = self.assess("07:00", "08:00", space="den")
        self.assertEqual(n["capability"], "partial")
        self.assertEqual(n["result"], "no_record")          # a partial view cannot support a negative
        self.assertEqual(n["status"], "unresolved")

    # 7 ------------------------------------------------------------------------------------
    def test_one_failed_device_leaves_an_independent_one_alone(self):
        _, kitchen = self.assess("10:00", "11:00")
        _, hall = self.assess("10:00", "11:00", space="hall")
        self.assertEqual(kitchen["capability"], "unavailable")
        self.assertEqual(hall["capability"], "verified_available")
        self.assertEqual(hall["result"], "not_detected")

    # 8 ------------------------------------------------------------------------------------
    def test_reconnect_does_not_restore_history(self):
        a, n = self.assess("12:00", "14:00")
        self.assertEqual(n["communication_status"], "mixed")
        self.assertEqual(n["aggregate_completeness"], "unknown")
        self.assertEqual(self.triple(n), ("no_record", "unknown", "unresolved"))
        self.assertIn("complete_receipt", n["missing_requirements"])
        segs = json.loads(n["segments"])
        self.assertEqual([(s["start"][11:16], s["communication"]) for s in segs],
                         [("12:00", "disconnected"), ("12:30", "connected")])

    # 9 ------------------------------------------------------------------------------------
    def test_household_signal_is_not_a_resident_action(self):
        _, fact = self.assess("07:00", "08:00", scope=O.B, space="lounge")
        self.assertEqual(self.triple(fact), ("detected", "verified_available", "supported"))
        for predicate in ("resident_inactive", "resident_location_now", "resident_safe", "fall_occurred",
                          "health_concern"):
            _, n = self.assess("07:00", "08:00", scope=O.B, space="lounge", predicate=predicate)
            self.assertEqual(n["status"], "unresolved", predicate)
            self.assertIn("attribution_unknown", n["uncertainty_reasons"])
            self.assertIn("actor_identity", n["missing_requirements"])
            self.assertEqual((n["supporting_ids"], n["contradicting_ids"]), ([], []))
            self.assertIn(O.ID + "observation:l-0710@1", n["context_ids"])

    def test_silence_is_not_resident_inactivity(self):
        _, n = self.assess("09:00", "10:00", predicate="resident_inactive")
        self.assertEqual(n["status"], "unresolved")
        self.assertNotIn(n["status"], ("supported", "independently_verified"))

    # 10 -----------------------------------------------------------------------------------
    def test_incomplete_day_keeps_segments_and_never_fills_zero(self):
        a, n = self.assess("00:00", "23:00")
        self.assertEqual(n["capability"], "partial")
        counts = json.loads(n["counts"])
        self.assertEqual(sum(counts["durations_s"].values()), 23 * 3600)
        self.assertEqual(counts["received_detections"], 1)
        segs = json.loads(n["segments"])
        self.assertTrue(all(a["end"] == b["start"] for a, b in zip(segs, segs[1:])))
        self.assertEqual({s["capability"] for s in segs}, {"verified_available", "unavailable", "unknown"})
        self.assertEqual([[x[11:16] for x in w] for w in counts["verified_subwindows"]], [["07:00", "09:00"]])

    def test_invalid_and_missing_are_distinct(self):
        _, inv = self.assess("15:00", "16:00")
        _, miss = self.assess("16:00", "17:00")
        self.assertEqual(inv["result"], "invalid")
        self.assertEqual(miss["result"], "no_record")
        self.assertIn("source_not_collected", miss["uncertainty_reasons"])
        counts = json.loads(miss["counts"])
        self.assertEqual((counts["declared_missing"], counts["unusable"], counts["received_detections"]), (1, 1, 0))

    def test_conflicting_coverage_is_kept_not_resolved_by_order(self):
        _, n = self.assess("18:00", "19:00")
        self.assertEqual(self.triple(n), ("no_record", "unknown", "unresolved"))
        self.assertIn("conflicting_evidence", n["uncertainty_reasons"])
        self.assertTrue({O.ID + "coverage:k-v-18@1", O.ID + "coverage:k-u-18@1"} <= set(n["coverage_basis_ids"]))

    def test_an_instant_at_the_window_start_belongs_to_that_window(self):
        a = self.w.engine.evaluate(O.req("08:00", "09:00", LATE), self.w.read)
        b = self.w.engine.evaluate(O.req("07:00", "08:00", LATE), self.w.read)
        self.assertIn(O.ID + "observation:k-0800@1", a["contradicting_ids"])
        self.assertNotIn(O.ID + "observation:k-0800@1", b["contradicting_ids"] + b["context_ids"])

    def test_dependencies_are_graph_edges(self):
        a, n = self.assess("07:00", "08:00")
        edges = set(self.w.env.store.edges_from(self.w.read, [n["id"]], ("DEPENDS_ON",), scope_ids=[O.A]))
        want = set(n["supporting_ids"] + n["contradicting_ids"] + n["coverage_basis_ids"] + n["context_ids"])
        self.assertEqual({d for _, d in edges}, want)
        self.assertTrue(want)

    def test_bad_requests_are_refused(self):
        with self.assertRaises(ContractError) as e:
            self.w.engine.evaluate(O.req("09:00", "09:00", LATE), self.w.read)
        self.assertEqual(e.exception.code, "bad_window")
        with self.assertRaises(ContractError):
            self.w.engine.evaluate(O.req("09:00", "10:00", LATE, predicate="resident_ok"), self.w.read)


class ScenariosRelate(Scenarios, unittest.TestCase):
    KIND = "relate"


class ScenariosSqlite(Scenarios, unittest.TestCase):
    KIND = "sqlite"


# ----------------------------------------------------------------------------------- 11-15
REV_BASE = [
    O.cov("k-v-08", "kitchen-pir", "verified_available", "08:00", "09:00"),
    O.status("k-c-08", "kitchen-pir", "completeness", "ok", "08:00", "09:00"),
    O.cov("h-v-08", "hall-pir", "verified_available", "08:00", "09:00"),
    O.status("h-c-08", "hall-pir", "completeness", "ok", "08:00", "09:00"),
]
LATE_OBS = O.ob("k-0840", "kitchen-pir", "home-a", "08:40", avail="10:00")


@S.file_store
class Revision(unittest.TestCase):
    def setUp(self):
        self.w = O.World(extra=REV_BASE)
        self.w.reviser.run()                          # drain the queue the fixture raised
        self.k = self.w.engine.assess(O.req("08:00", "09:00", "09:30"), self.w.read)
        self.h = self.w.engine.assess(O.req("08:00", "09:00", "09:30", space="hall"), self.w.read)
        self.k10 = self.w.engine.assess(O.req("10:00", "11:00", "11:30"), self.w.read)

    def tearDown(self):
        self.w.close()

    def nodes(self):
        return {n["id"]: n for n in self.w.assessments()}

    # 12, 13, 15 ---------------------------------------------------------------------------
    def test_late_event_revises_only_what_it_concerns(self):
        before = self.nodes()
        self.assertEqual(self.k["result"], "not_detected")
        self.assertEqual(self.w.offer(LATE_OBS)[0].outcome, "accepted")
        self.w.reviser.run()
        after = self.nodes()
        new = sorted(set(after) - set(before))
        self.assertEqual(new, [self.k["logical_id"] + "@2"])
        v2 = after[new[0]]
        self.assertEqual((v2["result"], v2["status"]), ("detected", "supported"))
        self.assertEqual(v2["supporting_ids"], [O.ID + "observation:k-0840@1"])
        self.assertEqual(v2["cutoff_utc"].isoformat()[11:16], "10:00")
        for k in before:                               # nothing earlier was rewritten
            self.assertEqual({p: v for p, v in after[k].items() if p not in ("stale", "stale_reason")},
                             {p: v for p, v in before[k].items() if p not in ("stale", "stale_reason")})
        self.assertEqual([self.w.reviser.log[-1]["affected"]], [[self.k["id"]]])

    def test_history_is_what_was_known(self):
        self.w.offer(LATE_OBS)
        self.w.reviser.run()
        req = O.req("08:00", "09:00", "09:30")
        then = self.w.engine.stored(req, self.w.read, as_of=O.t("09:30"))
        self.assertEqual((then["version"], then["result"]), (1, "not_detected"))
        again = self.w.engine.evaluate(req, self.w.read)            # recomputed as of 09:30
        self.assertEqual(again["result"], "not_detected")
        hist = self.w.engine.history(req, self.w.read)
        self.assertEqual([(h["version"], h["status"]) for h in hist], [(1, "superseded"), (2, "supported")])
        self.assertEqual(hist[0]["original_status"], "contradicted")
        self.assertEqual(self.w.engine.stored(req, self.w.read)["status"], "supported")

    # 14 -----------------------------------------------------------------------------------
    def test_no_future_information_in_a_historical_answer(self):
        self.w.offer(LATE_OBS)
        a = self.w.engine.evaluate(O.req("08:00", "09:00", "09:59"), self.w.read)
        every = json.dumps(a)
        self.assertNotIn("k-0840", every)
        nid = "synthetic:obs1:obs_assessment:leak@1"
        props = {**self.w.assessments()[0], "id": nid, "logical_id": "synthetic:obs1:obs_assessment:leak", "version": 1}
        props = {k: v for k, v in props.items() if k not in ("label", "labels", "stale", "stale_reason")}
        bad = Batch(seq=0, nodes=(NodeOp("ObservationAssessment", nid, props),),
                    edges=(EdgeOp("DEPENDS_ON", nid, O.ID + "observation:k-0840@1"),))
        props["cutoff_utc"] = props["event_end_utc"]
        with self.assertRaises(SchemaViolation) as e:
            self.w.env.store.apply(self.w.write, bad)
        self.assertEqual(e.exception.code, "evidence_after_cutoff")

    # 7 (OBS-A07): a fact with no existing edge still reaches the assessment through the watch
    def test_new_coverage_fact_reaches_assessment_by_scoped_watch(self):
        self.assertEqual(self.k10["capability"], "unknown")
        self.assertFalse(any(O.ID + "coverage:k-u-10" in d for d in self.k10["coverage_basis_ids"]))
        self.w.offer(O.cov("k-u-10", "kitchen-pir", "unavailable", "10:00", "11:00", avail="12:00",
                           basis="device_report"))
        self.w.reviser.run()
        now = self.w.engine.stored(O.req("10:00", "11:00", "11:30"), self.w.read)
        self.assertEqual((now["version"], now["capability"]), (2, "unavailable"))
        self.assertEqual(self.w.reviser.log[-1]["affected"], [self.k10["id"]])

    def test_correction_revises_through_dependency(self):
        out = self.w.env.ingestor.correct(O.cov("k-v-08", "kitchen-pir", "unavailable", "08:00", "09:00",
                                                avail="10:30", basis="operator_record", supersedes_version=1))
        self.assertEqual(out.outcome, "corrected")
        self.assertTrue(self.nodes()[self.k["id"]].get("stale"))          # the store marked it at once
        self.w.reviser.run()
        now = self.w.engine.stored(O.req("08:00", "09:00", "09:30"), self.w.read)
        self.assertEqual((now["version"], now["capability"], now["freshness"]), (2, "unavailable", "current"))

    # 11 -----------------------------------------------------------------------------------
    def test_duplicate_event_changes_nothing(self):
        self.w.offer(LATE_OBS)
        self.w.reviser.run()
        n0, q0 = self.nodes(), self.w.env.store.queue(self.w.read)
        self.assertEqual(self.w.offer(LATE_OBS)[0].outcome, "duplicate")
        self.w.reviser.run()
        self.assertEqual(self.nodes().keys(), n0.keys())
        self.assertEqual(len(self.w.env.store.queue(self.w.read)), len(q0))

    # OBS-A08: a crash between claim and completion is retried once, with no duplicate version
    def test_crash_after_claim_is_recovered_without_duplicates(self):
        self.w.offer(LATE_OBS)
        claimed = self.w.env.store.queue_claim(self.w.write, "dies", 1)
        self.assertTrue(claimed)
        env = self.w.env
        env.store.close()
        env.store = Store.open("relate", env.path, gateway=env.gw, mode=env.mode, store_id=env.name)
        self.w.engine = Engine(env.store, self.w.read, self.w.write)
        self.w.reviser = Reviser(env.store, self.w.engine, self.w.read, self.w.write)
        self.assertEqual([c["status"] for c in env.store.queue(self.w.read) if c["id"] == claimed[0]["id"]], ["pending"])
        self.w.reviser.run()
        self.w.reviser.handle({**claimed[0], "status": "in_flight"})      # a second delivery of the same change
        self.assertEqual(self.w.reviser.log[-1]["skipped"], "not_in_flight")
        versions = [n["version"] for n in self.w.assessments() if n["logical_id"] == self.k["logical_id"]]
        self.assertEqual(versions, [1, 2])

    # OBS-A09 ------------------------------------------------------------------------------
    def test_failed_revision_is_visible_as_stale(self):
        self.w.offer(LATE_OBS)
        real = self.w.engine.evaluate
        self.w.engine.evaluate = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
        self.w.reviser.run(limit=1)
        req = O.req("08:00", "09:00", "09:30")
        shown = self.w.engine.stored(req, self.w.read)
        self.assertEqual(shown["freshness"], "stale")
        self.assertIsNone(shown["result"])
        self.assertIsNone(shown["capability"])
        self.assertEqual(shown["withheld_values"]["result"], "not_detected")
        self.w.engine.evaluate = real
        self.w.reviser.run()
        fixed = self.w.engine.stored(req, self.w.read)
        self.assertEqual((fixed["freshness"], fixed["result"], fixed["version"]), ("current", "detected", 2))

    def test_failures_are_parked_after_max_attempts_and_stay_stale(self):
        self.w.offer(LATE_OBS)
        self.w.engine.evaluate = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
        for _ in range(MAX_ATTEMPTS + 1):
            self.w.reviser.run()
        failed = self.w.env.store.queue(self.w.read, "failed")
        self.assertEqual(len(failed), 1)
        self.assertEqual(self.w.engine.stored(O.req("08:00", "09:00", "09:30"), self.w.read)["freshness"], "stale")

    def test_rebuild_from_journal_recomputes_the_same_assessments(self):
        """Assessments are derived, not journalled. A Relate store rebuilt from the journal and
        asked the same questions at the same cut-offs gives node-for-node the same versions;
        only `trigger` (what caused the computation) can differ."""
        self.w.offer(LATE_OBS)
        self.w.reviser.run()
        orig = {n["id"]: n for n in self.w.assessments()}
        env2 = S.Env("relate", tmp=self.w.env.tmp, name="rebuilt", journal=self.w.env.journal, gateway=self.w.env.gw)
        try:
            self.assertEqual(env2.store.select(env2.engine(), "ObservationAssessment", [], scope_ids=None), [])
            eng = Engine(env2.store, env2.engine(), env2.engine_write())
            for n in sorted(orig.values(), key=lambda n: (n["logical_id"], n["version"])):
                eng.assess(WindowRequest.of(n), env2.engine())
            again = {n["id"]: n for n in env2.store.select(env2.engine(), "ObservationAssessment", [], scope_ids=None)}
            # Runtime metadata (when this process computed and wrote it) is excluded: closure A4.
            strip = lambda n: {k: v for k, v in n.items()
                               if k not in ("trigger", "stale", "stale_reason", "recorded_at_utc", "computed_at_utc")}
            self.assertEqual(sorted(again), sorted(orig))
            self.assertEqual({i: strip(n) for i, n in again.items()}, {i: strip(n) for i, n in orig.items()})
        finally:
            env2.store.close()

    def test_explain_lists_exactly_the_evidence_used(self):
        ex = self.w.engine.explain(self.k["id"], self.w.read, O.A)
        used = set(ex["evidence"])
        roles = set(sum(ex["roles"].values(), []))
        self.assertEqual(used, roles)
        self.assertEqual(ex["rule_version"], "obs/0.1")
        self.assertNotIn(O.ID + "coverage:h-v-08@1", used)


# --------------------------------------------------------------------------------------- 16
class Authorization(unittest.TestCase):
    def setUp(self):
        self.w = O.World(extra=SCENARIO)

    def tearDown(self):
        self.w.close()

    def test_caregiver_reads_own_household_only(self):
        g = self.w.caregiver(O.A)
        self.assertEqual(self.w.engine.evaluate(O.req("07:00", "08:00", LATE), g)["result"], "detected")
        with self.assertRaises(AccessDenied):
            self.w.engine.evaluate(O.req("07:00", "08:00", LATE, scope=O.B, space="lounge"), g)

    def test_revocation_is_a_denial_not_an_empty_window(self):
        g = self.w.caregiver(O.A)
        self.w.reviser.run()                     # no change left open: the stored answer is current
        self.w.engine.assess(O.req("07:00", "08:00", LATE), self.w.read)
        self.assertEqual(self.w.engine.stored(O.req("07:00", "08:00", LATE), g)["result"], "detected")
        self.w.env.gw.revoke_access(O.A, actor_id="carer-1")
        for call in (lambda: self.w.engine.evaluate(O.req("07:00", "08:00", LATE), g),
                     lambda: self.w.engine.stored(O.req("07:00", "08:00", LATE), g),
                     lambda: self.w.engine.stored(O.req("07:00", "08:00", LATE), g, as_of=LATE),
                     lambda: self.w.engine.monitoring_summary(O.A, O.t("07:00"), O.t("08:00"), O.t(LATE), g)):
            with self.assertRaises(AccessDenied):
                call()

    def test_withdrawn_consent_stops_the_engine_too(self):
        privacy.withdraw_consent(self.w.env.store, self.w.env.journal, self.w.env.gw,
                                 self.w.env.grant("system_engine", "admin"), O.A)
        with self.assertRaises(AccessDenied):
            self.w.engine.evaluate(O.req("07:00", "08:00", LATE), self.w.read)

    def test_other_namespace_and_time_basis_are_refused(self):
        with self.assertRaises((ContractError, AccessDenied)):
            self.w.engine.evaluate(WindowRequest("synthetic:obs9:household:home-a", "presence", "kitchen",
                                                 O.t("07:00"), O.t("08:00"), O.t(LATE)), self.w.read)
        out = self.w.offer({**O.r("release", "obs2", time_basis="local_wall_clock", licence_status="synthetic",
                                  access_class="synthetic", study_setting="local time fixture"), "release": "obs2"},
                           {**O.r("household", "home-z"), "release": "obs2"})
        self.assertEqual([o.outcome for o in out], ["accepted", "accepted"])
        with self.assertRaises(ContractError) as e:
            self.w.engine.evaluate(WindowRequest("synthetic:obs2:household:home-z", "presence", "kitchen",
                                                 O.t("07:00"), O.t("08:00"), O.t(LATE)), self.w.read)
        self.assertEqual(e.exception.code, "unsupported_time_basis")

    def test_erasure_removes_assessments_of_the_subject(self):
        self.w.engine.assess(O.req("07:00", "08:00", LATE), self.w.read)
        self.w.engine.assess(O.req("07:00", "08:00", LATE, scope=O.B, space="lounge"), self.w.read)
        privacy.erase_scope(self.w.env.store, self.w.env.journal, self.w.env.gw,
                            self.w.env.grant("system_engine", "admin"), O.A)
        left = {n["scope_id"] for n in self.w.assessments()}
        self.assertEqual(left, {O.B})
        names = {n["label"] for n in self.w.env.store._b.all_nodes() if n.get("channel_id") in (O.KP, O.HP)
                 or n.get("scope_id") == O.A}
        self.assertEqual(names, set())


# --------------------------------------------------------------------------------------- 17
class Parity(unittest.TestCase):
    """Same journal, same engine, same requests and the same revision run on both stores."""

    def test_relate_and_sqlite_agree(self):
        src = O.World(extra=REV_BASE + SCENARIO[:4])
        try:
            ctl_env = S.Env("sqlite", tmp=src.env.tmp, name="ctl", journal=src.env.journal, gateway=src.env.gw)
            ctl_env.replay()
            sides = [src.engine, Engine(ctl_env.store, ctl_env.engine(), ctl_env.engine_write())]
            revisers = [src.reviser, Reviser(ctl_env.store, sides[1], ctl_env.engine(), ctl_env.engine_write())]
            for r in revisers:
                r.run()
            reqs = [O.req("07:00", "08:00", "09:30"), O.req("08:00", "09:00", "09:30"),
                    O.req("08:00", "09:00", "09:30", space="hall"), O.req("10:00", "11:00", "11:30"),
                    O.req("00:00", "12:00", "11:30"), O.req("08:00", "09:00", "09:30", predicate="resident_inactive")]
            outs = [[e.assess(q, g) for q in reqs] for e, g in zip(sides, (src.read, ctl_env.engine()))]
            self.assertEqual(outs[0], outs[1])
            src.offer(LATE_OBS, O.cov("k-u-10", "kitchen-pir", "unavailable", "10:00", "11:00", avail="12:00",
                                      basis="device_report"))
            ctl_env.replay()
            for r in revisers:
                r.run()
            self.assertEqual([x["written"] for x in revisers[0].log], [x["written"] for x in revisers[1].log])
            self.assertEqual(src.env.hash(), ctl_env.hash())        # facts and derived assessments alike
            hist = [[[{k: v for k, v in h.items() if k != "computed_at"} for h in e.history(q, g)] for q in reqs]
                    for e, g in zip(sides, (src.read, ctl_env.engine()))]
            self.assertEqual(hist[0], hist[1])
            ctl_env.store.close()
        finally:
            src.close()


class Demo(unittest.TestCase):
    def test_walkthrough_runs_on_the_real_engine(self):
        import contextlib
        import io
        from unspoken.observability import demo
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(demo.main(), 0)
        out = buf.getvalue()
        self.assertIn("identical answers on Relate and SQLite at cut-offs 12:00 and 12:30: True", out)
        self.assertIn("unaffected assessments kept their single version: True", out)


if __name__ == "__main__":
    unittest.main()
