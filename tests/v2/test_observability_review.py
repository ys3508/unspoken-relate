"""Regression and acceptance tests from the independent Phase 2 observability audit.

Finding ids (OBS-Rnn) refer to docs/v2/review/observability/observability-independent-audit.md.
Synthetic data only.

- Classes without a decorator pin defects fixed on this branch. Each failed on the baseline
  a1cbaad (run against its src/; see observability-test-results.md).
- Tests marked `expectedFailure` are acceptance tests for defects reproduced here but owned by
  parallel work (durable assessment requests, pending-revision protection, historical
  freshness, temporal metadata). They fail today by design. When that work lands, they must
  start passing, and unittest then reports an "unexpected success" that fails the suite until
  the decorator is removed: the signal that the requirement is met.

Gate 1 integration (branch v2/gate1-integration): all eight acceptance tests now pass and their
decorators were removed after checking the reason (docs/v2/review/gate1-integration.md, R09-R14
table). Three were adapted to the new API, with their original assertions kept: RegistryKnownAt
(the late channel declares `available_at`), DurableRequests (a journalled request; Devin's ad hoc
scenario is kept as its own test), HistoricalFreshness (current fitness asserted separately).
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _obs as O
import _support as S
from unspoken.governance import privacy
from unspoken.observability import logic as L
from unspoken.observability.engine import Engine
from unspoken.observability.revision import Reviser
from unspoken.store import schema as SC
from unspoken.store.base import Store, StoreError
from unspoken.store.view import View

HERE = Path(__file__).resolve().parent
VER = [O.cov("k-v", "kitchen-pir", "verified_available", "08:00", "09:00"),
       O.status("k-c", "kitchen-pir", "completeness", "ok", "08:00", "09:00")]
LATE_OBS = O.ob("k-0840", "kitchen-pir", "home-a", "08:40", avail="10:00")
OBS = O.ID + "observation:"


def triple(a):
    return a.get("result"), a.get("capability"), a.get("status")


class Both:
    """A world per test, run on Relate and on a SQLite control built from the same journal."""
    KIND = "relate"
    EXTRA: list = []

    def world(self, extra):
        self.src = O.World(extra=extra)
        self.addCleanup(self.src.close)
        if self.KIND == "relate":
            return self.src.engine, self.src.read, self.src.env
        ctl = S.Env("sqlite", tmp=self.src.env.tmp, name="ctl", journal=self.src.env.journal, gateway=self.src.env.gw)
        ctl.replay()
        self.addCleanup(ctl.store.close)
        return Engine(ctl.store, ctl.engine(), ctl.engine_write()), ctl.engine(), ctl

    def evaluate(self, extra, *req, **kw):
        eng, g, _ = self.world(extra)
        return eng.evaluate(O.req(*req, **kw), g)


class SemanticsBoth(Both):
    # OBS-R01 ---------------------------------------------------------------------------
    def test_a_channel_with_no_known_placement_is_not_evidence_about_a_space(self):
        extra = VER + [O.channel("mystery-pir", "home-a"), O.ob("m-0810", "mystery-pir", "home-a", "08:10")]
        eng, g, _ = self.world(extra)
        kitchen = eng.evaluate(O.req("08:00", "09:00", "12:00"), g)
        self.assertNotIn(OBS + "m-0810@1", kitchen["supporting_ids"])
        self.assertEqual(triple(kitchen), ("not_detected", "verified_available", "contradicted"))
        garage = eng.evaluate(O.req("08:00", "09:00", "12:00", space="garage"), g)
        self.assertEqual(triple(garage), ("no_record", "unknown", "unresolved"))
        self.assertEqual(garage["supporting_ids"], [])
        self.assertIn(OBS + "m-0810@1", garage["context_ids"])                  # read, counted, cited
        self.assertEqual(garage["counts"]["outside_scope_or_unplaced"], 1)

    def test_a_conflicting_placement_does_not_place_the_channel(self):
        extra = VER + [O.place("k-p2", "kitchen-pir", "hall"), O.ob("k-0810", "kitchen-pir", "home-a", "08:10")]
        a = self.evaluate(extra, "08:00", "09:00", "12:00")
        self.assertNotEqual(a["status"], "supported")
        self.assertEqual(a["supporting_ids"], [])

    # OBS-R02 ---------------------------------------------------------------------------
    def test_invalid_missing_or_imputed_records_block_a_negative_under_verified_coverage(self):
        cases = {"invalid": (dict(result="invalid"), "invalid", "insufficient_evidence"),
                 "declared_missing": (dict(result="no_record", end="08:50"), "no_record", "source_not_collected"),
                 "imputed": (dict(quality="imputed", result="not_detected"), "no_record", "insufficient_evidence"),
                 "suspect": (dict(quality="suspect", result="not_detected"), "no_record", "insufficient_evidence")}
        for name, (kw, result, reason) in cases.items():
            with self.subTest(name):
                a = self.evaluate(VER + [O.ob("k-x", "kitchen-pir", "home-a", "08:10", **kw)], "08:00", "09:00", "12:00")
                self.assertEqual(triple(a), (result, "verified_available", "unresolved"))
                self.assertIn(reason, a["uncertainty_reasons"])
                self.assertEqual(a["contradicting_ids"], [])
                self.assertIn(OBS + "k-x@1", a["context_ids"])

    def test_a_clean_negative_still_contradicts(self):
        a = self.evaluate(VER + [O.ob("k-n", "kitchen-pir", "home-a", "08:10", result="not_detected")],
                          "08:00", "09:00", "12:00")
        self.assertEqual(triple(a), ("not_detected", "verified_available", "contradicted"))

    # OBS-R03 ---------------------------------------------------------------------------
    def test_every_counted_observation_is_in_the_lineage(self):
        extra = VER + [O.ob("k-det", "kitchen-pir", "home-a", "08:05"),
                       O.ob("k-neg", "kitchen-pir", "home-a", "08:30", result="not_detected", end="08:40"),
                       O.ob("h-0815", "hall-pir", "home-a", "08:15")]
        eng, g, env = self.world(extra)
        for predicate in ("detected_in_scope", "resident_inactive"):
            a = eng.assess(O.req("08:00", "09:00", "12:00", predicate=predicate), g)
            cited = set(a["supporting_ids"] + a["contradicting_ids"] + a["coverage_basis_ids"] + a["context_ids"])
            for key in ("k-det", "k-neg", "h-0815"):
                self.assertIn(OBS + key + "@1", cited, (predicate, key))
            deps = {d for _, d in env.store.edges_from(g, [a["id"]], ("DEPENDS_ON",), scope_ids=[O.A])}
            self.assertEqual(deps, cited)
            n = a["counts"]
            self.assertEqual(n["received_detections"] + n["explicit_negatives"] + n["outside_scope_or_unplaced"], 3)

    # OBS-R04 ---------------------------------------------------------------------------
    def test_explain_never_presents_a_stale_or_replaced_version_as_current(self):
        eng, g, env = self.world(VER)
        q = O.req("08:00", "09:00", "09:30")
        v1 = eng.assess(q, g)
        self.assertEqual((eng.explain(v1["id"], g, O.A)["status"], eng.explain(v1["id"], g, O.A)["freshness"]),
                         ("contradicted", "current"))
        env.store.mark_stale_ids(env.engine_write(), [v1["id"]], "test")
        ex = eng.explain(v1["id"], g, O.A)
        self.assertEqual((ex["freshness"], ex["status"], ex["stale_status"]), ("stale", None, "contradicted"))
        v2 = eng.assess(q.at(O.t("12:00")), g)
        ex = eng.explain(v1["id"], g, O.A)
        self.assertEqual((ex["superseded_by"], ex["status"]), (v2["id"], None))
        fresh = eng.explain(v2["id"], g, O.A)
        self.assertEqual((fresh["freshness"], fresh["status"]), ("current", v2["status"]))
        self.assertNotIn("superseded_by", fresh)

    # OBS-R06 ---------------------------------------------------------------------------
    def test_a_correction_that_moves_an_event_takes_the_old_version_out_of_its_window(self):
        self.world([O.ob("k-mv", "kitchen-pir", "home-a", "08:10")])
        self.src.env.ingestor.correct(O.ob("k-mv", "kitchen-pir", "home-a", "10:10", avail="11:00", supersedes_version=1))
        env = self.src.env if self.KIND == "relate" else self._replayed()
        v = View(env.store, env.engine())
        win = lambda a, b, t: [r["id"] for r in v.observations(O.A, as_of=O.t(t), event_from=O.t(a), event_to=O.t(b))]
        self.assertEqual(win("08:00", "09:00", "12:00"), [])
        self.assertEqual(win("10:00", "11:00", "12:00"), [OBS + "k-mv@2"])
        self.assertEqual(win("08:00", "09:00", "10:30"), [OBS + "k-mv@1"])    # before the correction was known
        self.assertEqual(win("10:00", "11:00", "10:30"), [])

    def test_a_corrected_placement_interval_takes_the_old_version_out_of_its_window(self):
        self.world([])
        self.src.env.ingestor.correct(O.place("kitchen-pir-p", "kitchen-pir", "kitchen", "12:00", avail="12:30",
                                              supersedes_version=1))
        env = self.src.env if self.KIND == "relate" else self._replayed()
        v = View(env.store, env.engine())
        rows = lambda t: [r["id"] for r in v.placements(O.KP, as_of=O.t(t), event_from=O.t("08:00"), event_to=O.t("09:00"))]
        self.assertEqual(rows("13:00"), [])
        self.assertEqual(rows("12:00"), [O.ID + "placement:kitchen-pir-p@1"])

    def _replayed(self):
        ctl = S.Env("sqlite", tmp=self.src.env.tmp, name="ctl2", journal=self.src.env.journal, gateway=self.src.env.gw)
        ctl.replay()
        self.addCleanup(ctl.store.close)
        return ctl


class SemanticsRelate(SemanticsBoth, unittest.TestCase):
    KIND = "relate"


class SemanticsSqlite(SemanticsBoth, unittest.TestCase):
    KIND = "sqlite"


class IndependentVerification(unittest.TestCase):
    """OBS-R05. A populated verification field is not enough (pure rule, no store)."""

    def fact(self, **kw):
        return {"id": "c1", "predicate": "detected_in_scope", "value_text": "kitchen",
                "verification_state": "independently_verified", "source_role": "caregiver", "property": "presence", **kw}

    def test_authority_space_property_and_state_are_all_required(self):
        self.assertTrue(L.verifies(self.fact(), "detected_in_scope", "kitchen", "presence"))
        for bad in (dict(source_role="resident"), dict(source_role="system"), dict(source_role="fixture"),
                    dict(property="door_open"), dict(property=None), dict(value_text="hall"),
                    dict(verification_state="source_reported")):
            self.assertFalse(L.verifies(self.fact(**bad), "detected_in_scope", "kitchen", "presence"), bad)

    def test_through_the_store_no_context_fact_can_name_its_property_yet(self):
        w = O.World(extra=VER + [O.ob("k-0810", "kitchen-pir", "home-a", "08:10"),
                                 O.context("vc", "home-a", "detected_in_scope", "kitchen", "08:12")])
        try:
            a = w.engine.evaluate(O.req("08:00", "09:00", "12:00"), w.read)
            self.assertEqual(a["status"], "supported")                       # not independently_verified
            self.assertIn(O.ID + "context:vc@1", a["context_ids"])          # considered and cited
        finally:
            w.close()


@S.file_store
class FoundationInterfaces(unittest.TestCase):
    """OBS-R07 and OBS-R08."""

    def test_a_store_of_another_schema_version_is_refused_by_name(self):
        env = S.Env()
        try:
            env.store._b.set_meta("schema", "unspoken-graph/1")       # what a /1 store looks like:
            for name in ("ex_ObservationAssessment_status", "ty_Placement_extent"):    # no Phase 2 constraints
                env.store._b._c.execute(f"DROP CONSTRAINT {name}")
            env.store.checkpoint()
            env.store.close()
            # Gate 1 closure: the refusal must be the intended StoreError naming the version; any
            # other exception (e.g. a constraint self-check failing first) is a failed assertion.
            try:
                Store.open("relate", env.path, gateway=env.gw, mode="SYNTHETIC_LAB", store_id="main")
                self.fail("a store of another schema version was opened")
            except StoreError as e:
                self.assertIn("schema='unspoken-graph/1'", str(e))
            except Exception as e:                                       # noqa: BLE001
                self.fail(f"refused with {type(e).__name__} instead of a named schema mismatch: {e}")
            env.store = Store.open("sqlite", env.tmp / "x.db", gateway=env.gw, mode="SYNTHETIC_LAB", store_id="x")
        finally:
            env.close()

    def test_erasure_reaches_every_active_label_that_names_a_subject_or_channel(self):
        """Includes a label registered after the erasure code was written, as Phase 3 will."""
        queried: list[str] = []
        env = S.Env()
        env.load()                                    # home-a has channels, so channel-linked labels apply
        future = SC.LabelSpec("FutureDerived", ("Evidence", "Derived", "Versioned"), {"scope_id": ("str", True, None)})
        patch = mock.patch.dict(SC.LABELS, {"FutureDerived": future})
        patch.start()
        self.addCleanup(patch.stop)
        try:
            real = env.store._b.select
            env.store._b.select = lambda label, where: queried.append(label) or real(label, where)
            privacy._subject_nodes(env.store, S.HOME_A)
        finally:
            env.store._b.select = real
            env.close()
        want = {name for name, spec in SC.LABELS.items() if spec.status == "active"
                and ({"scope_id", "channel_id"} & set(spec.properties()))}
        self.assertEqual(want - set(queried), set())


def child(*args) -> int:
    return subprocess.run([sys.executable, str(HERE / "_obs_child.py"), *map(str, args)], cwd=HERE,
                          capture_output=True, timeout=300).returncode


@S.file_store
class RevisionSurvivesAKill(unittest.TestCase):
    """6.4 interrupted revision with a real process: the child dies inside the revision
    transaction; the parent reopens the files. Pins behaviour that was already right."""

    def test_the_change_is_requeued_and_applied_exactly_once(self):
        tmp = Path(tempfile.mkdtemp(prefix="unspoken-obs-kill-"))
        try:
            self.assertEqual(child("revise", tmp), 9)
            env = S.Env(tmp=tmp)
            try:
                eng = Engine(env.store, env.engine(), env.engine_write())
                rev = Reviser(env.store, eng, env.engine(), env.engine_write())
                self.assertEqual(env.store.recovered_changes, 1)
                q = O.req("08:00", "09:00", "09:30")
                self.assertEqual([h["version"] for h in eng.history(q, env.engine())], [1])   # nothing half-written
                rev.run()
                hist = eng.history(q, env.engine())
                self.assertEqual([(h["version"], h["status"]) for h in hist], [(1, "superseded"), (2, "supported")])
                self.assertEqual(rev.run(), 0)
                self.assertEqual(len(env.store.queue(env.engine(), "pending")), 0)
            finally:
                env.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------------------------ acceptance
# Requirements for work owned elsewhere. Each reproduces the defect today.

class RegistryKnownAt(unittest.TestCase):
    """OBS-R09 (temporal metadata). A historical answer must not use a channel that was not
    known at its cut-off. Registry records have no known-at time in the release's basis."""

    def answer_before_and_after_a_late_channel(self, **kw):
        w = O.World(extra=VER)
        self.addCleanup(w.close)
        q = O.req("08:00", "09:00", "09:30", **kw)
        before = w.engine.evaluate(q, w.read)
        # Integration (gate 1): the channel states when it became known, in the release's
        # basis (`available_at`, added to the contract for OBS-R09). Without it a channel
        # belongs to the release's initial registry; the original test could not express this.
        w.offer({**O.channel("new-pir", "home-a", prop=kw.get("prop", "presence")),
                 "available_at": O.t("10:00"), "availability_basis": "fixture"})
        self.world_ = w
        return before, w.engine.evaluate(q, w.read)

    def test_a_channel_registered_later_does_not_change_an_all_mode_history(self):
        before, after = self.answer_before_and_after_a_late_channel(combine="all")
        self.assertEqual(triple(after), triple(before))
        self.assertNotIn(O.ID + "channel:new-pir", after["registry_ids"])
        # From the time it became known, the channel is part of the answer.
        later = self.world_.engine.evaluate(O.req("08:00", "09:00", "10:30", combine="all"), self.world_.read)
        self.assertIn(O.ID + "channel:new-pir", later["registry_ids"])
        self.assertNotEqual(triple(later), triple(before))

    def test_a_channel_registered_later_does_not_change_a_not_applicable_history(self):
        before, after = self.answer_before_and_after_a_late_channel(prop="temperature")
        self.assertEqual(triple(after), triple(before))
        later = self.world_.engine.evaluate(O.req("08:00", "09:00", "10:30", prop="temperature"), self.world_.read)
        self.assertNotEqual(later["capability"], before["capability"])

    def test_registering_a_channel_queues_a_revision_of_what_it_can_change(self):
        w = O.World(extra=VER)
        self.addCleanup(w.close)
        w.reviser.run()
        q = O.req("08:00", "09:00", "10:30", combine="all")
        v1 = w.engine.assess(q, w.read)
        w.offer({**O.channel("new-pir", "home-a"), "available_at": O.t("10:00"), "availability_basis": "fixture"})
        self.assertEqual(w.engine.stored(q, w.read)["freshness"], "pending_revision")   # not current meanwhile
        w.reviser.run()
        now = w.engine.stored(q, w.read)
        self.assertEqual((now["version"], now["freshness"]), (2, "current"))
        self.assertIn(O.ID + "channel:new-pir", now["registry_ids"])
        self.assertGreater(now["knowledge_seq"], v1["knowledge_seq"])


class PendingRevision(Both):
    """OBS-R10 (pending-revision protection). Between the commit of a fact that matches an
    assessment's scoped watch and the worker's completion, that assessment must not be served
    as current."""

    def test_a_matching_pending_change_makes_the_stored_answer_not_current(self):
        eng, g, env = self.world(VER)
        q = O.req("08:00", "09:00", "09:30")
        eng.assess(q, g)
        self.src.offer(LATE_OBS)
        if self.KIND == "sqlite":
            env.replay()
        self.assertTrue(env.store.queue(g, "pending"))
        self.assertNotEqual(eng.stored(q, g)["freshness"], "current")


class PendingRevisionRelate(PendingRevision, unittest.TestCase):
    KIND = "relate"


class PendingRevisionSqlite(PendingRevision, unittest.TestCase):
    KIND = "sqlite"


class RevisionFailures(unittest.TestCase):
    """OBS-R11 (pending-revision protection). If finding the affected assessments fails, the
    candidates must still be shown as not current."""

    def test_a_failed_discovery_still_marks_the_candidates(self):
        w = O.World(extra=VER)
        self.addCleanup(w.close)
        w.reviser.run()
        q = O.req("08:00", "09:00", "09:30")
        w.engine.assess(q, w.read)
        w.offer(LATE_OBS)
        w.reviser.affected = mock.Mock(side_effect=RuntimeError("index down"))
        w.reviser.run()
        self.assertTrue(w.env.store.queue(w.read, "failed"))       # parked after its attempts
        got = w.engine.stored(q, w.read)
        self.assertEqual(got["freshness"], "pending_revision")
        self.assertIsNone(got["status"])                           # values withheld, not served


class HistoricalFreshness(unittest.TestCase):
    """OBS-R12 (historical freshness). An as-of read shows what was known then; whether it is
    fit for current use is a separate field. Today a later stale mark hides the old answer."""

    def test_an_as_of_read_keeps_the_answer_known_then(self):
        w = O.World(extra=VER)
        self.addCleanup(w.close)
        w.reviser.run()
        q = O.req("08:00", "09:00", "09:30")
        w.engine.assess(q, w.read)
        w.env.ingestor.correct(O.cov("k-v", "kitchen-pir", "unavailable", "08:00", "09:00", avail="10:30",
                                     basis="operator_record", supersedes_version=1))
        w.reviser.run()
        then = w.engine.stored(q, w.read, as_of=O.t("09:30"))
        self.assertEqual((then["version"], then["result"], then["status"]), (1, "not_detected", "contradicted"))
        # Fitness for current use is a separate field: the answer known then is not current now.
        self.assertTrue(then["historical"])
        self.assertIn(then["current_freshness"], ("superseded", "stale"))
        now = w.engine.stored(q, w.read)
        self.assertEqual(now["freshness"], "current")
        self.assertNotEqual(now["version"], 1)


class DurableRequests(unittest.TestCase):
    """OBS-R13 (durable assessment requests). A store rebuilt from the journal must recover
    the assessments it held and keep revising them, without the questions being asked again."""

    def test_a_rebuilt_store_still_revises_what_was_asked(self):
        # Integration (gate 1): "what was asked" is a journalled request (closure A1). An ad hoc
        # `assess` is not durable by design; see the next test.
        w = O.World(extra=VER)
        self.addCleanup(w.close)
        w.offer(O.request("watch-k", "kitchen", "08:00", "09:00", "09:30"))
        w.reviser.run()
        env2 = S.Env("relate", tmp=w.env.tmp, name="rebuilt", journal=w.env.journal, gateway=w.env.gw)
        self.addCleanup(env2.store.close)
        eng = Engine(env2.store, env2.engine(), env2.engine_write())
        rev = Reviser(env2.store, eng, env2.engine(), env2.engine_write())
        rev.run()
        w.offer(LATE_OBS)
        env2.replay()
        rev.run()
        hist = eng.history(O.req("08:00", "09:00", "09:30"), env2.engine())
        self.assertEqual([h["version"] for h in hist], [1, 2])

    def test_an_ad_hoc_answer_is_not_claimed_after_a_rebuild(self):
        """Devin's original scenario: an ad hoc stored answer. It is not restored, and nothing
        stale stands in its place: the rebuilt store has no answer until one is asked."""
        w = O.World(extra=VER)
        self.addCleanup(w.close)
        w.reviser.run()
        q = O.req("08:00", "09:00", "09:30")
        w.engine.assess(q, w.read)
        env2 = S.Env("relate", tmp=w.env.tmp, name="rebuilt", journal=w.env.journal, gateway=w.env.gw)
        self.addCleanup(env2.store.close)
        eng = Engine(env2.store, env2.engine(), env2.engine_write())
        Reviser(env2.store, eng, env2.engine(), env2.engine_write()).run()
        self.assertIsNone(eng.stored(q, env2.engine()))


class KnowledgeHorizon(unittest.TestCase):
    """OBS-R14 (temporal metadata). Two versions may share a cut-off yet rest on different
    evidence when a fact declared as known earlier arrives later. Each version must record how
    far into the journal it read, so a receipt can say which of them it means."""

    def test_versions_with_one_cutoff_carry_distinct_journal_positions(self):
        w = O.World(extra=VER)
        self.addCleanup(w.close)
        w.reviser.run()
        q = O.req("08:00", "09:00", "09:30")
        w.engine.assess(q, w.read)
        w.offer(O.ob("k-neg", "kitchen-pir", "home-a", "08:20", result="not_detected", avail="12:00"))
        w.reviser.run()
        w.offer(LATE_OBS)
        w.reviser.run()
        rows = sorted(w.assessments(), key=lambda n: n["version"])
        same = [n for n in rows if n["cutoff_utc"] == rows[-1]["cutoff_utc"]]
        self.assertEqual(len(same), 2)                                   # reproduces the ambiguity
        self.assertLess(same[0]["knowledge_seq"], same[1]["knowledge_seq"])


if __name__ == "__main__":
    unittest.main()
