"""Regression tests from the independent Phase 3 / Gate 1 audit (docs/v2/review/temporal-memory/).

Finding ids G1-Rnn refer to temporal-memory-independent-audit.md. Synthetic data only. Memory
scenarios run on the Relate store and on a SQLite control rebuilt from the same journal, with
the same engines and worker. Each test failed on the reviewed baseline b49062e, except where a
docstring says it pins behaviour that was already right.
"""
import datetime as dt
import unittest

import _mem as M
import _obs as O
import _support as S
from unspoken.journal.journal import Journal
from unspoken.memory import logic as L
from unspoken.memory.engine import MemoryEngine
from unspoken.memory.revision import MemoryHandler
from unspoken.observability.engine import Engine
from unspoken.observability.revision import Reviser
from unspoken.store.view import View

UTC = dt.timezone.utc


def objs_both(w: M.World, key: str) -> list[dict]:
    """The memory of one request on Relate and on a SQLite control replayed from its journal."""
    ctl = S.Env("sqlite", tmp=w.env.tmp, name="ctl", journal=w.env.journal, gateway=w.env.gw)
    try:
        ctl.replay()
        obs = Engine(ctl.store, ctl.engine(), ctl.engine_write())
        mem = MemoryEngine(ctl.store, obs, ctl.engine(), ctl.engine_write())
        Reviser(ctl.store, obs, ctl.engine(), ctl.engine_write(),
                extensions=[MemoryHandler(ctl.store, mem, ctl.engine())]).run(limit=10_000)
        return [w.memory_of(key), mem.objects(ctl.engine(), M.ID + "request:" + key, M.A)]
    finally:
        ctl.store.close()


def features(objs: dict) -> dict[str, dict]:
    return {o["window"][0][:10]: o for o in objs.values() if o["label"] == "Feature"}


def one(objs: dict, label: str, **kw):
    hits = [o for o in objs.values() if o["label"] == label and all(o.get(k) == v for k, v in kw.items())]
    return hits[0] if len(hits) == 1 else None


def bad_record(n: int, key: str, **kw) -> dict:
    return M.r("observation", key, channel_key="kitchen-pir", subject_scope={"kind": "household", "key": "home-a"},
               event_start=M.ts(n, "15:00"), event_end=M.ts(n, "15:00"), precision="second",
               available_at=M.ts(n + 1), availability_basis="fixture", result=kw.pop("result", "not_detected"),
               quality=kw.pop("quality", "ok"), source_pointer={"kind": "fixture"}, **kw)


class UnusableRecordsAreNotBaselineValues(unittest.TestCase):
    """G1-R01 (P0). An invalid, declared-missing or imputed/suspect record inside verified time
    left the day eligible, so its count entered the baseline."""

    def test_such_a_day_is_reported_but_never_eligible(self):
        recs = M.base() + [bad_record(3, "inv", result="invalid"), bad_record(4, "imp", quality="imputed"),
                           bad_record(5, "sus", quality="suspect"), bad_record(6, "nr", result="no_record"),
                           M.memory_request("kc")]
        w = M.World(recs)
        try:
            for objs in objs_both(w, "kc"):
                f = features(objs)
                for d, why in (("03", "records_invalid"), ("04", "records_unusable"), ("05", "records_unusable"),
                               ("06", "records_declared_missing")):
                    day = f[f"2026-03-{d}"]
                    self.assertEqual((day["completeness"], day["eligible"]), ("complete", False), d)
                    self.assertIn(why, day["reasons"], d)
                self.assertTrue(f["2026-03-07"]["eligible"])                       # a clean day is unaffected
                ref = one(objs, "RoutineVersion", stage="reference")
                self.assertEqual(ref["support_days"], 6)                           # 10 reference days - 4
                self.assertEqual(ref["status"], "insufficient_history")            # below min_reference_days
        finally:
            w.close()


class UndefinedValuesDoNotDisableComparison(unittest.TestCase):
    """G1-R02 (P1). One verified reference day with no detection made every room_share key
    undefined: the baseline was 'established' with no interval, and every later day read as
    within the reference."""

    def day(self, i, values):
        return {"id": f"s{i}", "eligible": True, "completeness": "complete", "values": values, "reasons": []}

    def test_a_key_needs_its_own_defined_days_and_an_empty_baseline_is_not_established(self):
        ref = [self.day(i, {"kitchen": 0.6, "hall": 0.4}) for i in range(9)] + [self.day(9, {})]
        b = L.baseline(ref, stage="reference", attribution="household")
        self.assertEqual(b["status"], "insufficient_history")       # 9 defined days < min_reference_days
        self.assertEqual(b["intervals"], {})
        self.assertEqual(L.change([self.day(20 + i, {"kitchen": 1.0, "hall": 0.0}) for i in range(5)], b, [])["status"],
                         "not_assessable")
        ref = [self.day(i, {"kitchen": 0.6 + i / 100, "hall": 0.4 - i / 100}) for i in range(10)] + [self.day(10, {})]
        b = L.baseline(ref, stage="reference", attribution="household")
        self.assertEqual((b["status"], sorted(b["intervals"]), b["intervals"]["kitchen"]["n"]),
                         ("established", ["hall", "kitchen"], 10))
        mon = [self.day(20 + i, {"kitchen": 1.0, "hall": 0.0}) for i in range(5)]
        self.assertEqual(L.change(mon, b, [])["status"], "observed_pattern_change")

    def test_a_day_with_every_key_undefined_is_not_counted_as_within_the_reference(self):
        b = L.baseline([self.day(i, {"kitchen": 0.5, "hall": 0.5}) for i in range(10)], stage="reference",
                       attribution="household")
        self.assertEqual(L.classify_day(self.day(30, {}), b, {})["class"], "value_undefined")
        mon = [self.day(40 + i, {}) for i in range(5)]
        self.assertEqual(L.change(mon, b, [])["status"], "not_assessable")

    def test_time_of_day_and_room_share_classify_per_key(self):
        """Pins correct multi-key behaviour (these constructs had no test)."""
        t = lambda h: dt.datetime(2026, 3, 1, h, tzinfo=UTC)
        dets = [(t(1), "kitchen", "a"), (t(7), "hall", "b"), (t(7), "kitchen", "c"), (t(19), "kitchen", "d")]
        self.assertEqual(L._values("time_of_day", ["kitchen", "hall"], dets),
                         {"00-06": 1.0, "06-12": 2.0, "12-18": 0.0, "18-24": 1.0})
        self.assertEqual(L._values("room_share", ["kitchen", "hall"], dets), {"hall": 0.25, "kitchen": 0.75})
        self.assertEqual(L._values("room_transitions", ["kitchen", "hall"], dets), {"transitions": 2.0})
        ref = [self.day(i, {"00-06": 0.0, "06-12": 5.0 + i % 2, "12-18": 2.0, "18-24": 1.0}) for i in range(10)]
        b = L.baseline(ref, stage="reference", attribution="household")
        mon = [self.day(20 + i, {"00-06": 4.0, "06-12": 5.0, "12-18": 2.0, "18-24": 1.0}) for i in range(5)]
        ch = L.change(mon, b, [])
        self.assertEqual([(s["key"], s["direction"]) for s in ch["sustained"]], [("00-06", "higher")])


class PlacementTrust(unittest.TestCase):
    """G1-R03 (owner ruling). A reported (`source_reported`) placement established verified
    coverage and placed the channel for its detections."""

    def test_a_reported_placement_is_context_not_coverage_or_a_spatial_fact(self):
        extra = [O.place("kitchen-pir-p", "kitchen-pir", "kitchen", verification="source_reported"),
                 O.cov("k-v", "kitchen-pir", "verified_available", "08:00", "09:00"),
                 O.status("k-c", "kitchen-pir", "completeness", "ok", "08:00", "09:00"),
                 O.ob("k-0810", "kitchen-pir", "home-a", "08:10")]
        base = [x for x in O.base() if x["source_key"] != "kitchen-pir-p"]
        env = S.Env()
        try:
            out = env.load(S.registry_first(base + extra))
            self.assertTrue(all(o.outcome == "accepted" for o in out))
            eng = Engine(env.store, env.engine(), env.engine_write())
            ctl = S.Env("sqlite", tmp=env.tmp, name="ctl", journal=env.journal, gateway=env.gw)
            ctl.replay()
            try:
                for e, g in ((eng, env.engine()), (Engine(ctl.store, ctl.engine(), ctl.engine_write()), ctl.engine())):
                    a = e.evaluate(O.req("08:00", "09:00", "12:00"), g)
                    self.assertNotEqual(a["capability"], "verified_available")
                    self.assertIn("verified_placement", a["missing_requirements"])
                    self.assertEqual(a["supporting_ids"], [])
                    self.assertIn(O.ID + "placement:kitchen-pir-p@1", a["coverage_basis_ids"])   # kept as context
            finally:
                ctl.store.close()
        finally:
            env.close()


class RegistryKnownAt(unittest.TestCase):
    """G1-R04 (owner ruling). A channel registered after the release's first evidence, without
    `available_at`, became known at every historical cut-off."""

    def test_a_runtime_registration_must_say_when_it_became_known(self):
        w = O.World(extra=[O.cov("k-v", "kitchen-pir", "verified_available", "08:00", "09:00")])
        try:
            late = w.offer(O.channel("new-pir", "home-a"))[0]
            self.assertEqual((late.outcome, late.reason), ("rejected", "registry_known_at_required"))
            ok = w.offer({**O.channel("new-pir", "home-a"), "available_at": O.t("10:00"),
                          "availability_basis": "fixture"})[0]
            self.assertEqual(ok.outcome, "accepted")
            self.assertEqual(w.offer(O.channel("kitchen-pir", "home-a"))[0].outcome, "duplicate")
            v = View(w.env.store, w.read)
            self.assertNotIn(O.ID + "channel:new-pir", [c["id"] for c in v.channels(O.A, as_of=O.t("09:30"))])
        finally:
            w.close()

    def test_the_initial_registry_needs_no_known_at(self):
        """Positive control: registry records before any evidence are the initial registry."""
        env = S.Env()
        try:
            self.assertTrue(all(o.outcome == "accepted" for o in env.load()))
        finally:
            env.close()


class KnowledgeHorizon(unittest.TestCase):
    """G1-R05 (P0). `known_by` (recorded time) bounds what is read, `knowledge_seq` (journal
    position) is what a version cites. With a clock that steps back or repeats, an entry before
    the cited position could be invisible to the read, so the citation was decorative."""

    def test_recorded_times_strictly_increase_with_the_journal_position(self):
        times = [10, 10, 5, 12, 12, 3]
        clock = iter(dt.datetime(2026, 2, 1, 0, 0, s, tzinfo=UTC) for s in times)
        env = S.Env(journal=None)
        try:
            j = Journal(env.tmp / "skew.journal", clock=lambda: next(clock))
            for i in range(len(times)):
                j.append(outcome="rejected", reason=f"r{i}", recorded_at=j.now())
            rec = [e.recorded_at for e in j.entries()]
            self.assertEqual(rec, sorted(set(rec)))                  # strictly increasing
            for e in j.entries():                                    # bound by time == bound by position
                self.assertEqual([x.seq for x in j.entries() if x.recorded_at <= e.recorded_at],
                                 list(range(1, e.seq + 1)))
            # Gate 1 closure: a caller-supplied earlier or equal time (as the erasure marker passes
            # its intent's time) cannot break the order either.
            j.append(outcome="rejected", reason="explicit", recorded_at=rec[0])
            rec = [e.recorded_at for e in j.entries()]
            self.assertEqual(rec, sorted(set(rec)))
            j.close()
        finally:
            env.close()


class IngestTimesUnderAClockStepBack(unittest.TestCase):
    """Gate 1 closure (G1-R05): ingest stamps a stored node with `Journal.now()` before it
    appends the entry. With a clock that repeats or steps back, the store and the journal must
    still record the same, strictly increasing time; otherwise `known_by` bounds a different
    prefix in the store than `knowledge_seq` names in the journal."""

    def test_the_store_and_the_journal_record_the_same_increasing_time(self):
        env = S.Env()
        env.load()
        try:
            base = S.T0 + dt.timedelta(days=30)
            ticks = iter([base + dt.timedelta(seconds=x) for x in (10, 10, 5, 12, 12, 3)])
            env.journal._clock = lambda: next(ticks)
            first = len(env.journal)
            for i in range(6):                                   # whole-hour windows (hour_window precision)
                a, b = f"{12 + i:02d}:00:00Z", f"{13 + i:02d}:00:00Z"
                out = env.ingestor.offer(S.obs(f"skew{i}", a, b, b))
                self.assertEqual((out.outcome, out.reason), ("accepted", ""))
            entries = [e for e in env.journal.entries() if e.seq > first]
            times = [e.recorded_at for e in entries]
            self.assertEqual(times, sorted(set(times)))                       # strictly increasing
            nodes = env.store.get(env.engine(), [S.OBS + f"skew{i}@1" for i in range(6)], scope_ids=None)
            self.assertEqual(len(nodes), 6)
            for e in entries:
                n = nodes[S.OBS + f"{e.logical_id.rsplit(':', 1)[1]}@1"]
                self.assertEqual(n["recorded_at_utc"], e.recorded_at, e.seq)  # the store agrees with the journal
        finally:
            env.close()


class ApprovalAndActivation(unittest.TestCase):
    """G1-R06 to R08. Approval must name a current candidate of the same household, and the
    producer cannot approve its own output."""

    RECS = M.base(kitchen={n: 2 for n in range(12, 17)}) + [M.memory_request("kc"), M.grant()]

    def setUp(self):
        self.w = M.World(self.RECS)
        self.addCleanup(self.w.close)
        self.cand = one(self.w.memory_of("kc"), "RoutineVersion", stage="candidate")
        self.assertIsNotNone(self.cand)

    def approve(self, **kw):
        a = M.approval("ap", self.cand["id"].split("@")[0], self.cand["version"], **{k: v for k, v in kw.items()
                                                                                    if k != "role"})
        if "role" in kw:
            a["approver_role"] = kw["role"]
        self.assertEqual(self.w.offer(a)[0].outcome, "accepted")
        self.w.run()
        return self.w.reviser.log[-1]

    def test_r06_a_candidate_with_an_open_change_cannot_be_approved(self):
        self.w.offer(M.det("kitchen-pir", "home-a", 14, 60, "21:00", avail=M.ts(18)))
        h = self.w.reviser.extensions[0]
        real, h.revise = h.revise, (lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
        for _ in range(4):
            self.w.run()                                              # the change is parked: still open
        h.revise = real
        self.assertEqual(self.approve(at=19).get("refused"), "approval_target_pending")
        self.assertIsNone(one(self.w.memory_of("kc"), "RoutineVersion", stage="approved"))

    def test_r07_an_approval_cannot_activate_another_households_baseline(self):
        log = self.approve(home="home-b")
        self.assertEqual(log.get("refused"), "approval_scope_mismatch")
        self.assertEqual(self.w.env.store.queue(self.w.read, "failed"), [])        # refused, not parked
        self.assertIsNone(one(self.w.memory_of("kc"), "RoutineVersion", stage="approved"))

    def test_r08_the_system_cannot_approve_its_own_candidate(self):
        self.assertEqual(self.approve(role="system").get("refused"), "approval_by_producer")
        self.assertIsNone(one(self.w.memory_of("kc"), "RoutineVersion", stage="approved"))

    def test_an_approval_of_the_current_candidate_still_activates(self):
        """Positive control."""
        self.approve()
        app = one(self.w.memory_of("kc"), "RoutineVersion", stage="approved")
        self.assertEqual((app["activation"], app["approved_from"]), ("active", self.cand["id"]))


if __name__ == "__main__":
    unittest.main()


class ConflictingDetectionInMemory(unittest.TestCase):
    """G1-R11 (gate 1 closure). A detection that meets an explicit negative at the same moment
    is `unresolved` in Phase 2, but memory still counted it and kept the day eligible, so it
    entered the reference baseline. Reproduced on Relate and SQLite before the fix."""

    def test_a_disputed_detection_is_cited_not_counted_and_its_day_is_not_a_baseline_value(self):
        t = M.times(M.REF_KITCHEN[2])[0]                       # the first D03 detection
        disputed = M.ID + "observation:kitchen-pir-03-00@1"
        neg = bad_record(3, "neg-03")
        neg["event_start"] = neg["event_end"] = M.ts(3, t)
        w = M.World(M.base() + [neg, M.memory_request("kc")])
        try:
            for objs in objs_both(w, "kc"):
                f = features(objs)
                d3 = f["2026-03-03"]
                self.assertEqual((d3["completeness"], d3["eligible"]), ("complete", False))
                self.assertIn("conflicting_evidence", d3["reasons"])
                self.assertEqual(d3["disputed_ids"], [disputed])
                self.assertNotIn(disputed, d3["supporting_ids"])
                self.assertEqual(d3["values"], {"count": float(M.REF_KITCHEN[2] - 1)})   # not zero, not 6
                # Both records keep their provenance in the assessment the summary rests on.
                a = w.env.store.get(w.read, d3["assessment_ids"], scope_ids=[M.A])
                a = next(iter(a.values()))
                self.assertEqual(a["status"], "unresolved")
                self.assertIn(disputed, a["supporting_ids"])
                self.assertIn(M.ID + "observation:neg-03@1", a["contradicting_ids"])
                # Unaffected days and the baseline: D03 is excluded, nothing else.
                self.assertTrue(f["2026-03-04"]["eligible"])
                self.assertEqual(f["2026-03-04"]["disputed_ids"], [])
                ref = one(objs, "RoutineVersion", stage="reference")
                self.assertEqual(ref["support_days"], 9)
                self.assertNotIn(d3["id"], ref["eligible_ids"])
        finally:
            w.close()

    def test_a_correction_of_the_negative_revises_only_the_affected_summary(self):
        t = M.times(M.REF_KITCHEN[2])[0]
        neg = bad_record(3, "neg-03")
        neg["event_start"] = neg["event_end"] = M.ts(3, t)
        w = M.World(M.base() + [neg, M.memory_request("kc")])
        try:
            before = {lid: o["version"] for lid, o in w.memory_of("kc").items()}
            fixed = {**neg, "event_start": M.ts(3, "23:00"), "event_end": M.ts(3, "23:00"),
                     "supersedes_version": 1, "available_at": M.ts(17, "08:00")}
            self.assertEqual(w.offer(fixed)[0].outcome, "corrected")
            w.run()
            objs = w.memory_of("kc")
            changed = {lid for lid, o in objs.items() if o["version"] != before[lid]}
            d3 = features(objs)["2026-03-03"]
            self.assertEqual(changed, {d3["id"].split("@")[0],
                                       one(objs, "RoutineVersion", stage="reference")["id"].split("@")[0],
                                       one(objs, "ChangeRecord")["id"].split("@")[0]})
            self.assertEqual((d3["eligible"], d3["disputed_ids"], d3["values"]),
                             (True, [], {"count": float(M.REF_KITCHEN[2])}))
            self.assertEqual(one(objs, "RoutineVersion", stage="reference")["support_days"], 10)
        finally:
            w.close()
