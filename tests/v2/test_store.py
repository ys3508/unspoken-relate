"""Development tests for the storage foundation: T09 (ingest part), T16, V2-05 to V2-10."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _support as S
from unspoken.contracts.jsonio import canon_value
from unspoken.governance.gateway import AccessDenied
from unspoken.store.base import MAX_ATTEMPTS, Store, StoreError
from unspoken.store.ingest import Ingestor
from unspoken.store.ops import Batch, EdgeOp
from unspoken.store.view import View
from unspoken.store.writer import SchemaViolation

HERE = Path(__file__).resolve().parent
LATE = "2026-01-06T00:00:00Z"
KM = "synthetic:v1:channel:kitchen-motion"


def child(*args) -> int:
    return subprocess.run([sys.executable, str(HERE / "_child.py"), *map(str, args)], cwd=HERE,
                          capture_output=True, timeout=120).returncode


def violation(fn, *a, **kw) -> str:
    try:
        fn(*a, **kw)
    except SchemaViolation as e:
        return e.code
    return "accepted"


@S.file_store
class Loaded(unittest.TestCase):
    def setUp(self):
        self.env = S.Env()
        self.outcomes = self.env.load()
        self.view = View(self.env.store, self.env.engine())

    def tearDown(self):
        self.env.close()


class AsOfReads(Loaded):
    def test_fixture_loads(self):
        self.assertEqual([o.outcome for o in self.outcomes], ["accepted"] * 17)

    def test_known_at_time_decides_what_is_visible(self):
        ids = lambda t, **kw: [r["id"][len(S.OBS):] for r in self.view.observations(S.HOME_A, as_of=S.DAY + t, **kw)]
        self.assertEqual(ids("07:59:59Z"), [])
        self.assertEqual(ids("09:00:00Z"), ["km-0700@1", "km-0800@1", "kt-0800@1"])
        self.assertNotIn("km-1100@1", ids("14:59:59Z"))            # happened at 11:00, known only at 15:00
        self.assertIn("km-1100@1", ids("15:00:00Z"))
        self.assertEqual(ids("23:00:00Z", event_from=S.DAY + "09:00:00Z", event_to=S.DAY + "11:00:00Z"),
                         ["km-0900@1", "km-1000@1"])
        self.assertEqual(ids("23:00:00Z", channel_id="synthetic:v1:channel:kitchen-temp"), ["kt-0800@1"])

    def test_no_record_is_stored_as_such_and_coverage_says_unknown(self):
        gap = self.view.observations(S.HOME_A, as_of=LATE, event_from=S.DAY + "09:00:00Z", event_to=S.DAY + "11:00:00Z")
        self.assertEqual({r["result"] for r in gap}, {"no_record"})
        cov = self.view.coverage(KM, as_of=LATE, event_from=S.DAY + "09:00:00Z", event_to=S.DAY + "11:00:00Z")
        self.assertEqual([(c["status"], c["basis"]) for c in cov], [("unknown", "none")])

    def test_context_is_invisible_before_it_was_reported(self):
        self.assertEqual(self.view.context(S.HOME_A, as_of=S.DAY + "11:59:59Z"), [])
        self.assertEqual(len(self.view.context(S.HOME_A, as_of=S.DAY + "12:00:00Z")), 1)

    def test_households_stay_apart(self):
        self.assertEqual([r["id"] for r in self.view.observations(S.HOME_B, as_of=LATE)], [S.OBS + "hm-0800@1"])

    def test_read_log_records_exactly_what_was_returned(self):
        rows = self.view.observations(S.HOME_A, as_of=S.DAY + "09:00:00Z")
        self.view.context(S.HOME_A, as_of=S.DAY + "09:00:00Z")
        log = self.view.read_log
        self.assertEqual([r["query"] for r in log], ["observations", "context"])
        self.assertEqual(log[0]["returned"], [r["id"] for r in rows])
        self.assertEqual(log[1]["returned"], [])
        self.assertEqual((log[0]["role"], log[0]["store_id"]), ("system_engine", "main"))


class DuplicateAndRetry(Loaded):
    """T09, ingest part: offering a record again has no effect at all."""

    def test_second_offer_of_everything_changes_nothing(self):
        before, queue = self.env.hash(labels=True), self.env.store.queue(self.env.engine())
        again = self.env.load()
        self.assertEqual({o.outcome for o in again}, {"duplicate"})
        self.assertEqual(self.env.hash(labels=True), before)
        self.assertEqual(self.env.store.queue(self.env.engine()), queue)
        self.assertEqual(len(self.env.journal), 34)

    def test_replaying_the_journal_into_a_current_store_is_a_no_op(self):
        before = self.env.hash(labels=True)
        self.assertEqual(self.env.replay(), 0)
        self.assertEqual(self.env.hash(labels=True), before)

    def test_an_already_applied_batch_is_ignored_and_a_gap_is_refused(self):
        g = self.env.grant("system_ingest", "write")
        self.env.store.apply(g, Batch(seq=3))
        with self.assertRaises(StoreError):
            self.env.store.apply(g, Batch(seq=self.env.store.applied_seq + 2))


@S.file_store
class SingleOwner(unittest.TestCase):
    """V2-05."""

    def test_second_open_is_refused_in_process_and_across_processes(self):
        for kind in ("relate", "sqlite"):
            env = S.Env(kind)
            try:
                with self.assertRaises(StoreError):
                    Store.open(kind, env.path, gateway=env.gw, mode="SYNTHETIC_LAB", store_id="main")
                self.assertEqual(child("open", env.tmp, kind), 3, kind)
            finally:
                env.close()

    def test_a_store_keeps_the_identity_it_was_created_with(self):
        env = S.Env()
        path, gw = env.path, env.gw
        env.store.close()
        for mode, store_id in (("RESEARCH_REPLAY", "main"), ("SYNTHETIC_LAB", "other")):
            with self.assertRaises(StoreError):
                Store.open("relate", path, gateway=gw, mode=mode, store_id=store_id)
        env.store = Store.open("relate", path, gateway=gw, mode="SYNTHETIC_LAB", store_id="main")
        env.close()

    def test_the_control_store_does_not_take_ingest(self):
        env = S.Env("sqlite")
        try:
            self.assertEqual(env.store.role, "engineering_control")
            with self.assertRaises(StoreError):
                Ingestor(env.store, env.journal, env.gw, env.grant("system_ingest", "write"))
        finally:
            env.close()


class DependenciesAndCycles(Loaded):
    """V2-06, and the evidence-dependency checks."""

    def setUp(self):
        super().setUp()
        self.g = self.env.engine_write()
        self.env.store.apply(self.g, S.assessment("a1", [S.OBS + "km-0900@1"]))
        self.env.store.apply(self.g, S.assessment("a2", ["synthetic:v1:assessment:a1@1"]))

    def test_cycle_closing_edges_are_refused(self):
        v = self.env.store._validate
        a1, a2 = "synthetic:v1:assessment:a1@1", "synthetic:v1:assessment:a2@1"
        self.assertEqual(violation(v, Batch(0, (), (EdgeOp("DEPENDS_ON", a1, a2),))), "illegal_cycle")
        self.assertEqual(violation(v, Batch(0, (), (EdgeOp("DERIVED_FROM", a1, a2),))), "illegal_cycle")
        self.assertEqual(violation(v, Batch(0, (), (EdgeOp("DEPENDS_ON", a1, a1),))), "illegal_cycle")
        loop = S.assessment("a3", ["synthetic:v1:assessment:a4@1"])
        back = S.assessment("a4", ["synthetic:v1:assessment:a3@1"])
        both = Batch(0, loop.nodes + back.nodes, loop.edges + back.edges)
        self.assertEqual(violation(v, both), "illegal_cycle")
        self.assertEqual(violation(v, Batch(0, (), (EdgeOp("SUPERSEDES", a1, a2),))), "version_chain")

    def test_audit_query_finds_no_cycle(self):
        rows = self.env.store.raw_query(self.env.grant("researcher", "raw_query"),
                                        "MATCH (n:Node)-[:DEPENDS_ON|DERIVED_FROM|SUPERSEDES*1..8]->(n) RETURN count(*) AS n")
        self.assertEqual(rows[0]["n"], 0)

    def test_an_assessment_cannot_rest_on_evidence_known_after_its_cutoff(self):
        import datetime as dt
        ten = dt.datetime(2026, 1, 5, 10, tzinfo=dt.timezone.utc)
        late = S.assessment("a5", [S.OBS + "km-1100@1"], cutoff=ten)       # known only at 15:00
        self.assertEqual(violation(self.env.store.apply, self.g, late), "evidence_after_cutoff")
        self.env.store.apply(self.g, S.assessment("a5", [S.OBS + "km-0900@1"], cutoff=ten))

    def test_a_derived_node_cannot_depend_on_a_label_or_be_a_fact(self):
        label = "synthetic:v1:label:ref-001@1"
        self.assertEqual(violation(self.env.store.apply, self.g, S.assessment("a6", [label])), "relationship_direction")
        household = Batch(0, (S.NodeOp("Household", "synthetic:v1:household:x", {
            "id": "synthetic:v1:household:x", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "v1",
            "recorded_at_utc": S.T0}),))
        self.assertEqual(violation(self.env.store.apply, self.g, household), "fact_without_journal")
        self.env.store.apply(self.g, S.assessment("a7", []))

    def test_a_correction_marks_everything_downstream_stale_and_keeps_history(self):
        fixed = S.obs("km-0900", "09:00:00Z", "10:00:00Z", "16:00:00Z", supersedes_version=1)
        self.assertEqual(self.env.ingestor.correct(fixed).outcome, "corrected")
        got = self.env.store.get(self.env.engine(), ["synthetic:v1:assessment:a1@1", "synthetic:v1:assessment:a2@1",
                                                     S.OBS + "km-0900@1", S.OBS + "km-0900@2"], scope_ids=None)
        for a in ("a1", "a2"):
            node = got[f"synthetic:v1:assessment:{a}@1"]
            self.assertTrue(node["stale"], a)
            self.assertEqual(node["stale_reason"], "superseded_by:" + S.OBS + "km-0900@2")
        self.assertEqual(got[S.OBS + "km-0900@1"]["result"], "no_record")       # the old fact is still there
        self.assertEqual(self.env.store._b.out_edges(["synthetic:v1:assessment:a1@1"], ("DEPENDS_ON",)),
                         [("synthetic:v1:assessment:a1@1", S.OBS + "km-0900@1")])   # and so is the old dependency
        last = self.env.store.queue(self.env.engine())[-1]
        self.assertEqual((last["kind"], last["subject_id"], last["status"]), ("correction", S.OBS + "km-0900@2", "pending"))


class LabelSeparation(Loaded):
    """V2-07."""

    def test_no_directed_path_reaches_a_label(self):
        g = self.env.engine_write()
        self.env.store.apply(g, S.assessment("a1", [S.OBS + "km-0900@1"]))
        raw = self.env.grant("researcher", "raw_query")
        for source in ("Derived", "Evidence", "Scope", "Channel"):
            rows = self.env.store.raw_query(raw, f"MATCH (a:{source})-[*1..6]->(l:Label) RETURN count(*) AS n")
            self.assertEqual(rows[0]["n"], 0, source)

    def test_a_label_raises_no_change_event(self):
        subjects = [c["subject_id"] for c in self.env.store.queue(self.env.engine())]
        # 7 observations, 2 coverage windows, 1 context fact, and (gate 1, OBS-R09) one registry
        # change per channel: 3.
        self.assertEqual(len(subjects), 13)
        self.assertEqual(sum(":channel:" in s for s in subjects), 3)
        self.assertFalse(any(":label:" in s for s in subjects))

    def test_online_reads_and_hashes_never_include_labels(self):
        with self.assertRaises(AccessDenied):
            self.view.labels(S.HOME_A)
        with self.assertRaises(AccessDenied):
            self.env.store.content_hash(self.env.engine(), include_labels=True)
        with self.assertRaises(AccessDenied):
            self.env.store.select(self.env.engine(), "LabelRecord", [], scope_ids=None)
        dump = self.env.store.dump(self.env.engine(), include_labels=False)
        self.assertFalse(any("Label" in n["labels"] for n in dump["nodes"]))
        self.assertFalse(any(":label" in e[1] or ":label" in e[2] for e in dump["edges"]))
        self.assertNotEqual(self.env.hash(labels=True), self.env.hash(labels=False))


@S.file_store
class DurabilityAndRecovery(unittest.TestCase):
    """T16 and V2-08. The reference is a run that was never interrupted."""

    @classmethod
    def setUpClass(cls):
        ref = S.Env()
        ref.load()
        cls.reference, cls.reference_queue = ref.hash(labels=True), ref.store.queue(ref.engine())
        ref.close()

    def test_committed_records_survive_a_kill(self):
        tmp = Path(tempfile.mkdtemp(prefix="unspoken-kill-"))
        self.assertEqual(child("kill", tmp, 9), 9)
        env = S.Env(tmp=tmp)
        try:
            self.assertEqual((len(env.journal), env.store.applied_seq, env.ingestor.replayed), (9, 9, 0))
            env.load(S.fixture_records()[9:])
            self.assertEqual(env.hash(labels=True), self.reference)
        finally:
            env.close()

    def test_a_record_journalled_but_not_stored_is_applied_once_on_restart(self):
        tmp = Path(tempfile.mkdtemp(prefix="unspoken-gap-"))
        self.assertEqual(child("gap", tmp, 9), 9)
        env = S.Env(tmp=tmp)
        try:
            self.assertEqual((len(env.journal), env.ingestor.replayed, env.store.applied_seq), (9, 1, 9))
            self.assertEqual(env.replay(), 0)                                   # a second recovery does nothing
            env.load(S.fixture_records()[9:])
            self.assertEqual(env.hash(labels=True), self.reference)
            self.assertEqual(env.store.queue(env.engine()), self.reference_queue)
        finally:
            env.close()

    def test_a_failed_write_leaves_no_trace(self):
        src = S.Env()                                     # the SQLite control is built from its journal
        ctl = None
        try:
            src.load()
            ctl = S.Env("sqlite", tmp=src.tmp, name="ctl", journal=src.journal, gateway=src.gw)
            ctl.replay()
            for env in (src, ctl):
                before, queue = env.hash(), env.store.queue(env.engine())
                bad = S.assessment("a1", [S.OBS + "km-0900@1"])
                with self.assertRaises(Exception):
                    env.store._b.write(nodes=[(("Node", "AssessmentVersion", "Evidence", "Derived", "Versioned"),
                                               bad.nodes[0].props)],
                                       edges=[("DEPENDS_ON", bad.nodes[0].id, "synthetic:v1:observation:absent@1")],
                                       changes=[{"id": "chg:x", "kind": "observation", "subject_id": "x",
                                                 "status": "pending", "attempts": 0}], applied_seq=99)
                self.assertEqual(env.hash(), before, env.kind)
                self.assertEqual(env.store.queue(env.engine()), queue, env.kind)
                self.assertEqual(env.store.applied_seq, 17, env.kind)
                self.assertEqual(env.store._b.get_nodes([bad.nodes[0].id]), {}, env.kind)
        finally:
            if ctl:
                ctl.close()
            src.close()


class RebuildAndParity(Loaded):
    """V2-09 and V2-10: one journal, two engines, the same content and the same answers."""

    def setUp(self):
        super().setUp()
        self.env.ingestor.correct(S.obs("km-0900", "09:00:00Z", "10:00:00Z", "16:00:00Z", supersedes_version=1))
        self.env.ingestor.offer(S.obs("q1", "12:00:00", "13:00:00Z", "13:00:00Z"))      # a quarantined entry
        self.twins = [S.Env(kind, tmp=self.env.tmp, name="twin-" + kind, journal=self.env.journal, gateway=self.env.gw)
                      for kind in ("relate", "sqlite")]
        self.twins[1].replay()

    def tearDown(self):
        for t in self.twins:
            t.close()
        super().tearDown()

    def test_rebuild_gives_the_same_content_hash_on_both_engines(self):
        for twin in self.twins:
            self.assertEqual(twin.hash(labels=True), self.env.hash(labels=True), twin.kind)
            self.assertEqual(twin.hash(), self.env.hash(), twin.kind)
            self.assertEqual(twin.store.applied_seq, len(self.env.journal))
        self.assertNotEqual(self.twins[0].path.read_bytes(), self.env.path.read_bytes())   # bytes differ; content does not
        self.assertEqual(self.twins[1].store._b.meta()["journal_head"], self.env.journal.head)

    def test_every_view_method_returns_the_same_on_both_engines(self):
        times = [S.DAY + t for t in ("06:00:00Z", "09:00:00Z", "12:00:00Z", "15:00:00Z", "16:00:00Z")] + [LATE]
        logs = []
        for env in (self.env, self.twins[1]):
            view, out = View(env.store, env.engine()), []
            for t in times:
                for home in (S.HOME_A, S.HOME_B):
                    out.append(view.observations(home, as_of=t))
                    out.append(view.context(home, as_of=t))
                out.append(view.observations(S.HOME_A, as_of=t, event_from=S.DAY + "08:30:00Z", event_to=S.DAY + "10:00:00Z"))
                out.append(view.coverage(KM, as_of=t))
            out.append(view.channels(S.HOME_A))
            scorer = View(env.store, env.grant("offline_scorer", kinds={"label"}, purpose="offline_scoring"))
            out.append(scorer.labels(S.HOME_A))
            logs.append((canon_value(out), view.receipt_basis(), [r["returned"] for r in view.read_log]))
        self.assertEqual(logs[0][0], logs[1][0])
        self.assertEqual(logs[0][1], logs[1][1])
        self.assertEqual(logs[0][2], logs[1][2])
        self.assertTrue(any(logs[0][2]))

    def test_queue_and_stale_marks_behave_the_same_on_both_engines(self):
        seen = []
        for env in (self.env, self.twins[1]):
            g = env.engine_write()
            env.store.apply(g, S.assessment("b1", [S.OBS + "km-1000@1"]))
            first = env.store.queue_claim(g, "w1", limit=2)
            env.store.apply(g, S.assessment("b2", ["synthetic:v1:assessment:b1@1"]), done_change=first[0]["id"])
            env.store.queue_fail(g, first[1]["id"], "transient")
            stale = env.store.mark_stale(g, [S.OBS + "km-1000@1"], "coverage_changed")
            seen.append((env.store.queue(env.engine()), stale,
                         env.store.dump(env.engine(), include_labels=False)))
        self.assertEqual(seen[0], seen[1])


class RevisionQueue(Loaded):
    def setUp(self):
        super().setUp()
        self.g = self.env.engine_write()

    def _status(self):
        counts = {}
        for c in self.env.store.queue(self.env.engine()):
            counts[c["status"]] = counts.get(c["status"], 0) + 1
        return counts

    def test_changes_are_ordered_and_claimed_once(self):
        first = self.env.store.queue_claim(self.g, "w1", limit=3)
        second = self.env.store.queue_claim(self.g, "w2", limit=3)
        self.assertEqual(len({c["id"] for c in first + second}), 6)
        self.assertEqual([c["id"] for c in first + second], sorted(c["id"] for c in first + second))
        self.assertEqual(self._status(), {"in_flight": 6, "pending": 7})       # 13 changes (3 registry)

    def test_result_and_completion_are_one_transaction(self):
        # Gate 1: the three channel registrations come first in journal order; an assessment
        # cannot depend on a registry node, so complete them and take the first evidence change.
        for c in self.env.store.queue_claim(self.g, "w0", limit=3):
            self.assertEqual(c["kind"], "registry")
            self.env.store.queue_complete(self.g, c["id"])
        change = self.env.store.queue_claim(self.g, "w1")[0]
        batch = S.assessment("a1", [change["subject_id"]])
        self.env.store.apply(self.g, batch, done_change=change["id"])
        self.assertEqual(self._status(), {"done": 4, "pending": 9})
        with self.assertRaises(SchemaViolation):                 # a retry of finished work cannot write twice
            self.env.store.apply(self.g, batch, done_change=change["id"])
        other = S.assessment("a2", [change["subject_id"]])
        with self.assertRaises(Exception):                       # and cannot ride on a change that is not held
            self.env.store.apply(self.g, other, done_change=change["id"])
        self.assertEqual(self.env.store.get(self.env.engine(), [other.nodes[0].id], scope_ids=None), {})

    def test_a_worker_that_dies_gives_its_changes_back_on_restart(self):
        held = self.env.store.queue_claim(self.g, "w1", limit=4)
        self.env.store.close()                                   # the process ends with four changes in flight
        store = Store.open("relate", self.env.path, gateway=self.env.gw, mode="SYNTHETIC_LAB", store_id="main")
        self.env.store = store
        self.assertEqual(store.recovered_changes, 4)
        self.assertEqual(self._status(), {"pending": 13})                       # 3 registry changes
        again = store.queue_claim(self.env.engine_write(), "w2", limit=4)
        self.assertEqual([c["id"] for c in again], [c["id"] for c in held])
        self.assertEqual({c["attempts"] for c in again}, {2})

    def test_a_change_that_keeps_failing_is_parked_and_stays_visible(self):
        target = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            change = self.env.store.queue_claim(self.g, "w1")[0]
            target = target or change["id"]
            self.assertEqual((change["id"], change["attempts"]), (target, attempt))
            status = self.env.store.queue_fail(self.g, target, "rule_error")
        self.assertEqual(status, "failed")
        parked = self.env.store.queue(self.env.engine(), "failed")
        self.assertEqual([(c["id"], c["last_error"]) for c in parked], [(target, "rule_error")])
        self.assertNotEqual(self.env.store.queue_claim(self.g, "w1")[0]["id"], target)


if __name__ == "__main__":
    unittest.main()
