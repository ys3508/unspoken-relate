"""Regression tests for the independent foundation audit (docs/v2/review/).

Each class names the finding it pins (AUD-nn in docs/v2/review/foundation-independent-audit.md).
Every test failed on the baseline commit 499a22e (run against its src/), except the five whose
docstrings say they pin behaviour that was already right or a positive requirement. All values
are synthetic.
"""
import dataclasses
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import _support as S
from unspoken.contracts import ids, records, timebase
from unspoken.contracts.errors import ContractError
from unspoken.governance import holdout, privacy
from unspoken.governance.export import export_snapshot
from unspoken.governance.gateway import AccessDenied, Actor, ConsentGrant, Gateway, Grant, Resource
from unspoken.journal.journal import Journal
from unspoken.store.base import Store, StoreError
from unspoken.store.ops import Batch, EdgeOp, NodeOp
from unspoken.store.view import View
from unspoken.store.writer import SchemaViolation

HERE = Path(__file__).resolve().parent
LATE = "2026-01-06T00:00:00Z"
KM = "synthetic:v1:channel:kitchen-motion"
HOME_A_IDS = [S.HOME_A, KM, "synthetic:v1:channel:kitchen-temp", S.OBS + "km-0700", "synthetic:v1:label:ref-001",
              "synthetic:v1:context:visitor-am", S.OBS + S.CANARY]


def code(fn, *a, **kw) -> str:
    """The outcome of a call: the refusal code of an intended rejection, "allowed" for an
    acceptance, or "unexpected:<type>" for any other exception. A crash is therefore a failed
    assertion against the expected refusal, never mistaken for one (Gate 1 closure)."""
    try:
        fn(*a, **kw)
    except (AccessDenied, ContractError, SchemaViolation, StoreError, holdout.HoldoutGuardError) as e:
        return getattr(e, "code", type(e).__name__)
    except Exception as e:                                   # noqa: BLE001 - classified, not hidden
        return f"unexpected:{type(e).__name__}"
    return "allowed"


def admin(env):
    return env.grant("system_engine", "admin", kinds=())


class Loaded(unittest.TestCase):
    def setUp(self):
        self.env = S.Env()
        self.env.load()

    def tearDown(self):
        self.env.close()


class ReadsAreCheckedAgainstWhatTheyFind(Loaded):
    """AUD-01. A read limited to one household returned another household's records."""

    def setUp(self):
        super().setUp()
        kinds = frozenset({"observation", "coverage", "registry"})
        self.env.gw.add_consent(ConsentGrant(S.HOME_A, "care", kinds, S.T0, actor_id="carer-1"))
        self.carer = self.env.grant("caregiver", kinds=kinds, scopes=[S.HOME_A], purpose="care", actor_id="carer-1")

    def test_select_and_get_cannot_reach_another_household(self):
        st = self.env.store
        self.assertEqual(code(st.select, self.carer, "Observation", [("scope_id", "=", S.HOME_B)], scope_ids=[S.HOME_A]),
                         "scope_not_granted")
        self.assertEqual(code(st.select, self.carer, "Observation", [], scope_ids=[S.HOME_A]), "scope_not_granted")
        self.assertEqual(code(st.get, self.carer, [S.OBS + "hm-0800@1"], scope_ids=[S.HOME_A]), "scope_not_granted")
        self.assertEqual(code(st.get, self.carer, [S.HOME_B], scope_ids=[S.HOME_A]), "scope_not_granted")
        cov_b = self.env.ingestor.offer(S.rec("coverage", "hm-cov", channel_key="hall-motion", event_start=S.DAY + "07:00:00Z",
                                              event_end=S.DAY + "08:00:00Z", available_at=S.DAY + "08:00:00Z",
                                              availability_basis="fixture", status="unknown", basis="none"))
        self.assertEqual(code(st.get, self.carer, [cov_b.node_id], scope_ids=[S.HOME_A]), "scope_not_granted")

    def test_own_household_and_non_subject_metadata_are_still_readable(self):
        """Positive requirement: the fix must not block legitimate reads."""
        st = self.env.store
        rows = st.select(self.carer, "Observation", [("scope_id", "=", S.HOME_A)], scope_ids=[S.HOME_A])
        self.assertEqual(len(rows), 6)
        got = st.get(self.carer, [S.HOME_A, S.OBS + "km-0700@1", "synthetic:v1:release:v1"], scope_ids=[S.HOME_A])
        self.assertEqual(len(got), 3)
        self.assertEqual(len(View(st, self.carer).coverage(KM, as_of=LATE)), 2)

    def test_a_record_whose_subject_is_unknown_is_not_released_to_a_scoped_reader(self):
        self.env.store.apply(self.env.engine_write(), S.assessment("a1", [S.OBS + "km-0900@1"]))
        derived = self.env.grant("system_engine", kinds={"derived"}, scopes=[S.HOME_A])
        self.assertEqual(code(self.env.store.get, derived, ["synthetic:v1:assessment:a1@1"], scope_ids=[S.HOME_A]),
                         "scope_not_granted")


@S.file_store
class WithdrawalStopsEveryRead(Loaded):
    """AUD-02, AUD-06, AUD-07. Withdrawn subjects were readable through unscoped reads and
    exports, the withdrawal was not in the journal, and its effect depended on the clock."""

    def _withdraw(self):
        privacy.withdraw_consent(self.env.store, self.env.journal, self.env.gw, admin(self.env), S.HOME_A)

    def test_unscoped_reads_dump_and_export_leave_the_subject_out(self):
        self._withdraw()
        st, eng = self.env.store, self.env.engine()
        self.assertEqual(st.select(eng, "Observation", [("scope_id", "=", S.HOME_A)], scope_ids=None), [])
        self.assertEqual(st.get(eng, [S.OBS + "km-0700@1", S.HOME_A], scope_ids=None), {})
        self.assertEqual([r["id"] for r in st.select(eng, "Observation", [], scope_ids=None)], [S.OBS + "hm-0800@1"])
        self.assertNotIn("home-a", json.dumps(st.dump(eng, include_labels=False)))
        export_snapshot(st, self.env.grant("researcher", "export"), self.env.tmp / "out")
        text = (self.env.tmp / "out" / "snapshot.json").read_text(encoding="utf-8")
        self.assertNotIn("home-a", text)
        self.assertIn("home-b", text)
        self.assertEqual(len(st._b.select("Observation", [("scope_id", "=", S.HOME_A)])), 6)   # nothing deleted

    def test_the_withdrawal_is_journalled_and_every_rebuild_keeps_it(self):
        self._withdraw()
        entry = list(self.env.journal.entries())[-1]
        self.assertEqual((entry.outcome, entry.logical_id), ("withdrawal", S.HOME_A))
        self._withdraw()                                                     # repeating it records nothing new
        self.assertEqual(list(self.env.journal.entries())[-1].seq, entry.seq)
        for kind in ("relate", "sqlite"):
            gw = Gateway(clock=lambda: S.T0)
            twin = S.Env(kind, tmp=self.env.tmp, name="twin-" + kind, journal=self.env.journal, gateway=gw)
            try:
                if kind == "sqlite":
                    twin.replay()
                self.assertTrue(gw.is_withdrawn(S.HOME_A), kind)
                self.assertEqual(code(View(twin.store, twin.engine()).observations, S.HOME_A, as_of=LATE),
                                 "consent_withdrawn", kind)
                self.assertEqual(twin.hash(labels=True), self.env.hash(labels=True), kind)
            finally:
                twin.close()

    def test_a_rebuild_in_a_process_that_already_knows_the_withdrawal_still_works(self):
        self._withdraw()
        twin = S.Env(tmp=self.env.tmp, name="twin", journal=self.env.journal, gateway=self.env.gw)
        try:
            self.assertEqual(twin.store.applied_seq, len(self.env.journal))
            self.assertEqual(twin.store._dump(True, hide_withdrawn=False), self.env.store._dump(True, hide_withdrawn=False))
        finally:
            twin.close()

    def test_a_withdrawal_on_record_holds_whatever_the_clock_says(self):
        self._withdraw()
        self.env.store.close()
        early = Gateway(clock=lambda: S.T0 - dt.timedelta(days=365))
        self.env.store = Store.open("relate", self.env.path, gateway=early, mode="SYNTHETIC_LAB", store_id="main")
        grant = early.authorise(Actor("e", "system_engine"), "read", Resource("main", "SYNTHETIC_LAB", record_kinds=S.ONLINE))
        self.assertEqual(code(View(self.env.store, grant).observations, S.HOME_A, as_of=LATE), "consent_withdrawn")

    def test_a_kill_after_the_journal_entry_is_finished_on_restart(self):
        tmp = Path(tempfile.mkdtemp(prefix="unspoken-withdraw-"))
        self.assertEqual(child("withdraw", tmp, "-"), 9)
        env = S.Env(tmp=tmp)
        try:
            self.assertEqual(env.store.applied_seq, len(env.journal))
            self.assertTrue(env.gw.is_withdrawn(S.HOME_A))
            self.assertEqual([m["scope_id"] for m in env.store._b.privacy_marks()], [S.HOME_A])
        finally:
            env.close()


class GrantsCannotBeEdited(Loaded):
    """AUD-08. A copy of any grant with its fields changed kept the seal and was accepted."""

    def test_a_changed_copy_of_a_grant_is_refused(self):
        eng = self.env.engine()
        st = self.env.store
        for forged in (dataclasses.replace(eng, actor=Actor("x", "researcher"), action="export"),
                       dataclasses.replace(eng, resource=dataclasses.replace(eng.resource, record_kinds=S.ALL)),
                       Grant(eng.actor, "export", eng.resource, eng.policy_version, eng.issued_at, eng._seal),
                       Grant(eng.actor, eng.action, eng.resource, eng.policy_version, eng.issued_at, object())):
            self.assertEqual(code(export_snapshot, st, forged, self.env.tmp / "x"), "no_valid_grant")
            self.assertEqual(code(st.select, forged, "Observation", [], scope_ids=None), "no_valid_grant")
        self.assertFalse((self.env.tmp / "x").exists())
        self.assertEqual(len(st.select(dataclasses.replace(eng), "Observation", [], scope_ids=None)), 7)  # an exact copy is the same grant

    def test_a_grant_from_one_gateway_is_refused_by_another(self):
        """Pins behaviour that was already right."""
        other = Gateway(clock=lambda: S.T0)
        g = other.authorise(Actor("e", "system_engine"), "read", Resource("main", "SYNTHETIC_LAB", record_kinds=S.ONLINE))
        self.assertEqual(code(self.env.store.select, g, "Observation", [], scope_ids=None), "no_valid_grant")


@S.file_store
class StoreAndJournalMustBelongTogether(Loaded):
    """AUD-09, AUD-10. A store ahead of its journal accepted records and silently dropped them;
    a privacy operation on a store behind its journal skipped other subjects' records."""

    def test_a_store_ahead_of_its_journal_is_refused(self):
        self.env.journal.close()
        self.env.store.close()
        path = self.env.tmp / "main.journal"
        path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:10]))
        self.assertEqual(code(S.Env, tmp=self.env.tmp), "StoreError")
        try:
            S.Env(tmp=self.env.tmp)
        except StoreError as e:
            self.assertIn("do not belong together", str(e))
        self.env.store = Store.open("relate", self.env.path, gateway=self.env.gw, mode="SYNTHETIC_LAB", store_id="main")
        self.env.journal = Journal(path, clock=S.JournalClock(10))

    def test_privacy_operations_need_a_store_level_with_its_journal(self):
        real = Store.apply

        def lose(store, grant, batch, **kw):
            if batch.seq == 18:
                return None
            return real(store, grant, batch, **kw)
        with mock.patch.object(Store, "apply", lose):
            self.env.ingestor.offer(S.obs("hb-late", "12:00:00Z", "13:00:00Z", "13:00:00Z", channel_key="hall-motion",
                                          subject_scope={"kind": "household", "key": "home-b"}))
        n = len(self.env.journal)
        self.assertEqual(code(privacy.withdraw_consent, self.env.store, self.env.journal, self.env.gw, admin(self.env),
                              S.HOME_A), "StoreError")
        self.assertEqual(code(privacy.erase_scope, self.env.store, self.env.journal, self.env.gw, admin(self.env), S.HOME_A),
                         "StoreError")
        self.assertEqual(len(self.env.journal), n)                 # refused before anything was written
        self.assertFalse(self.env.gw.is_withdrawn(S.HOME_A))
        self.assertEqual(self.env.replay(), 1)                     # the record is still there to be applied
        self.assertEqual(len(self.env.store._b.select("Observation", [("logical_id", "=", S.OBS + "hb-late")])), 1)

    def test_a_privacy_operation_must_use_the_stores_own_gateway(self):
        other = Gateway(clock=lambda: S.T0)
        g = other.authorise(Actor("e", "system_engine"), "admin", Resource("main", "SYNTHETIC_LAB"))
        self.assertEqual(code(privacy.withdraw_consent, self.env.store, self.env.journal, other, g, S.HOME_A),
                         "no_valid_grant")


@S.file_store
class ErasureLeavesNoCopyBehind(unittest.TestCase):
    """AUD-04, AUD-05, AUD-19, AUD-23. Canary values in quarantined bodies and torn tails, stale
    comparator stores and caller-held logs."""

    def setUp(self):
        self.env = S.Env()
        self.env.load(S.fixture_records() + [S.CANARY_RECORD])

    def tearDown(self):
        self.env.close()

    def _erase(self, **kw):
        return privacy.erase_scope(self.env.store, self.env.journal, self.env.gw, admin(self.env), S.HOME_A, **kw)

    def _bytes(self) -> bytes:
        return b"".join(p.read_bytes() for p in sorted(self.env.tmp.iterdir()) if p.is_file())

    def test_the_canary_is_in_the_files_before_and_nowhere_after(self):
        """Pins the baseline's file-level result with a canary; the checks around it are new."""
        self.assertIn(S.CANARY.encode(), self.env.path.read_bytes())
        self._erase()
        everything = self._bytes()
        for needle in (S.CANARY, "home-a", "km-0700", "kitchen", "visitor", "ref-001"):
            self.assertNotIn(needle.encode(), everything, needle)
        self.assertEqual(sorted(p.name for p in self.env.tmp.iterdir()), ["main.journal", "main.journal.lock", "main.rl",
                                                                          "main.rl.lock"])

    def test_quarantined_registry_bodies_are_erased_too(self):
        out = self.env.ingestor.offer(S.rec("household", "home-a", composition_status="multi_occupant"))
        self.assertEqual(out.outcome, "quarantined")
        self.env.ingestor.offer(S.rec("channel", "kitchen-motion", modality="motion", detectable_property="door",
                                      subject_scope={"kind": "household", "key": "home-a"}))
        self._erase()
        self.assertNotIn(b'"home-a"', self.env.journal.path.read_bytes())
        self.assertNotIn(b'"kitchen-motion"', self.env.journal.path.read_bytes())
        self.assertEqual(self.env.journal.verify(), self.env.journal.head)

    def test_a_torn_tail_naming_the_subject_is_erased_and_redaction_does_not_bring_it_back(self):
        self.env.journal.close()
        self.env.store.close()
        with open(self.env.journal.path, "ab") as f:
            f.write(b'{"body":{"source_key":"' + S.CANARY.encode() + b'","subject_scope":{"key":"home-a","kind":"household"}')
        self.env = S.Env(tmp=self.env.tmp)
        self.assertEqual(len(self.env.journal.torn_files()), 1)
        self._erase()
        self.assertEqual(self.env.journal.torn_files(), [])
        self.assertNotIn(S.CANARY.encode(), self._bytes())

    def test_redaction_keeps_an_unrelated_torn_tail_once(self):
        """Pre-existing: every redaction wrote the set-aside tail again under a new name."""
        self.env.journal.close()
        self.env.store.close()
        with open(self.env.journal.path, "ab") as f:
            f.write(b'{"body":{"unrelated":true')
        self.env = S.Env(tmp=self.env.tmp)
        self._erase()
        self.assertEqual(len(self.env.journal.torn_files()), 1)

    def test_a_comparator_built_before_the_erasure_is_refused_not_silently_updated(self):
        ctl = S.Env("sqlite", tmp=self.env.tmp, name="ctl", journal=self.env.journal, gateway=self.env.gw)
        try:
            ctl.replay()
            self._erase()
            self.assertEqual(code(ctl.replay), "StoreError")
        finally:
            ctl.close()
        for p in self.env.tmp.glob("ctl.db*"):
            p.unlink()
        fresh = S.Env("sqlite", tmp=self.env.tmp, name="ctl", journal=self.env.journal, gateway=self.env.gw)
        try:
            fresh.replay()
            self.assertEqual(fresh.hash(labels=True), self.env.hash(labels=True))
            self.assertFalse(any(S.CANARY.encode() in p.read_bytes() for p in self.env.tmp.glob("ctl.db*")))
        finally:
            fresh.close()

    def test_a_copy_of_the_authoritative_store_made_before_the_erasure_is_refused(self):
        self.env.store.checkpoint()
        self.env.replay()                                           # records where it is level with the journal
        shutil.copy(self.env.path, self.env.tmp / "backup.rl")
        self._erase()
        self.env.store.close()
        shutil.copy(self.env.tmp / "backup.rl", self.env.path)
        self.env.store = Store.open("relate", self.env.path, gateway=self.env.gw, mode="SYNTHETIC_LAB", store_id="main")
        self.assertEqual(code(self.env.replay), "StoreError")

    def test_files_the_caller_names_are_checked_as_well(self):
        log = self.env.tmp / "reads.jsonl"
        View(self.env.store, self.env.engine(), log_path=log).observations(S.HOME_A, as_of=LATE)
        with self.assertRaises(privacy.ErasureIncomplete):
            self._erase(extra_paths=[log])
        self.assertEqual(self.env.store._b.select("Observation", [("scope_id", "=", S.HOME_A)]), [])

    def test_a_second_erasure_of_the_same_subject_changes_nothing(self):
        """Pins behaviour that was already right."""
        self._erase()
        head, h = self.env.journal.head, self.env.hash(labels=True)
        self.assertEqual(self._erase(), {"n_nodes": 0, "n_edges": 0})
        self.assertEqual((self.env.journal.head, self.env.hash(labels=True)), (head, h))


class DirectoryStoresAreNotErased(unittest.TestCase):
    """AUD-24. Erasure of a directory-mode store failed in compaction after the journal was
    redacted, leaving a pending erasure that failed again on every restart."""

    def test_erasure_is_refused_before_anything_is_written(self):
        tmp = Path(tempfile.mkdtemp(prefix="unspoken-dir-"))
        gw = Gateway(clock=lambda: S.T0)
        store = Store.open("relate", tmp / "dirstore", gateway=gw, mode="SYNTHETIC_LAB", store_id="d")
        journal = Journal(tmp / "d.journal", clock=S.JournalClock())
        try:
            self.assertTrue((tmp / "dirstore").is_dir())
            from unspoken.store.ingest import Ingestor
            ing = Ingestor(store, journal, gw, gw.authorise(Actor("i", "system_ingest"), "write",
                                                            Resource("d", "SYNTHETIC_LAB", record_kinds=S.ALL)))
            for r in S.fixture_records():
                ing.offer(r)
            n = len(journal)
            g = gw.authorise(Actor("e", "system_engine"), "admin", Resource("d", "SYNTHETIC_LAB"))
            self.assertEqual(code(privacy.erase_scope, store, journal, gw, g, S.HOME_A), "StoreError")
            self.assertEqual((len(journal), store._b.meta().get("erasure_pending")), (n, None))
        finally:
            store.close()
            journal.close()
            shutil.rmtree(tmp, ignore_errors=True)


def child(*args) -> int:
    return subprocess.run([sys.executable, str(HERE / "_child.py"), *map(str, args)], cwd=HERE,
                          capture_output=True, timeout=180).returncode


class ErasureSurvivesACrashAtEveryStep(unittest.TestCase):
    """AUD-03. Fault injection with real processes: the child dies at one step of an erasure;
    the parent restarts from the files. With `lost_store`, the store file is also deleted before
    the restart, so the store is rebuilt from the journal: on the baseline that brought the
    erased subject back."""

    POINTS = ("intent", "store", "marker", "redacted", "compacted")

    @classmethod
    def setUpClass(cls):
        ref = S.Env()
        ref.load(S.fixture_records() + [S.CANARY_RECORD])
        privacy.erase_scope(ref.store, ref.journal, ref.gw, admin(ref), S.HOME_A)
        cls.reference = ref.hash(labels=True)
        ref.close()

    def _check(self, point: str, lost_store: bool):
        tmp = Path(tempfile.mkdtemp(prefix=f"unspoken-erase-{point}-"))
        try:
            self.assertEqual(child("erase", tmp, point), 9)
            if lost_store:
                for p in tmp.glob("main.rl*"):
                    p.unlink()
            env = S.Env(tmp=tmp)
            try:
                j = env.journal
                self.assertIsNone(j.pending_erasure())
                self.assertFalse(env.store._b.meta().get("erasure_pending"))
                self.assertEqual(env.store.applied_seq, len(j))
                self.assertEqual(j.verify(), j.head)
                self.assertEqual([e.outcome for e in j.entries()].count("erasure"), 1)
                self.assertEqual(env.store._b.select("Observation", [("scope_id", "=", S.HOME_A)]), [])
                self.assertEqual(len(env.store._b.select("Observation", [("scope_id", "=", S.HOME_B)])), 1)
                self.assertEqual(env.hash(labels=True), self.reference)
                for p in tmp.iterdir():
                    if p.is_file():
                        for needle in (S.CANARY, "home-a", "km-0700"):
                            self.assertNotIn(needle.encode(), p.read_bytes(), (p.name, needle))
                twin = S.Env("sqlite", tmp=tmp, name="twin", journal=j, gateway=env.gw)
                try:
                    twin.replay()
                    self.assertEqual(twin.hash(labels=True), self.reference)
                finally:
                    twin.close()
                self.assertEqual(env.ingestor.offer(S.obs("after", "12:00:00Z", "13:00:00Z", "13:00:00Z",
                                                          channel_key="hall-motion",
                                                          subject_scope={"kind": "household", "key": "home-b"})).outcome,
                                 "accepted")
            finally:
                env.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_restart_with_the_store(self):
        for point in self.POINTS:
            with self.subTest(point=point):
                self._check(point, lost_store=False)

    def test_restart_with_the_store_rebuilt_from_the_journal(self):
        for point in self.POINTS:
            with self.subTest(point=point):
                self._check(point, lost_store=True)


class ContractsRefuseWhatAStoreCannotHold(Loaded):
    """AUD-11, AUD-17, AUD-21, AUD-22."""

    def test_each_bad_value_ends_in_one_rejected_entry_and_ingest_continues(self):
        bad = {"bad_type:source_pointer.row_end": S.obs("b1", "12:00:00Z", "13:00:00Z", "13:00:00Z",
                                                        source_pointer={"kind": "file", "file_sha256": "a" * 64,
                                                                        "row_start": 1, "row_end": 2 ** 70}),
               "bad_type:value_num": S.obs("b2", "12:00:00Z", "13:00:00Z", "13:00:00Z", channel_key="kitchen-temp",
                                           unit="degC", value_num=10 ** 400),
               "bad_type:value_text": S.obs("b3", "12:00:00Z", "13:00:00Z", "13:00:00Z", value_text="a\ud800b"),
               "bad_type:supersedes_version": S.obs("km-0700", "07:00:00Z", "08:00:00Z", "08:00:00Z",
                                                    supersedes_version=2 ** 64)}
        for text in ("a\x00b", "a\x1b[2Jb", "a\u2028b", "a\x85b", "a\rb"):
            bad.setdefault("bad_type:value_text " + repr(text),
                           S.obs("b4", "12:00:00Z", "13:00:00Z", "13:00:00Z", value_text=text))
        for reason, record in bad.items():
            n = len(self.env.journal)
            try:
                out = self.env.ingestor.offer(record)
            except Exception as e:                           # noqa: BLE001
                self.fail(f"{reason}: ingest crashed with {type(e).__name__} instead of rejecting the record")
            self.assertEqual((out.outcome, out.reason), ("rejected", reason.split(" ")[0]), reason)
            self.assertEqual(len(self.env.journal), n + 1, reason)
        self.assertEqual(self.env.ingestor.offer(S.obs("ok", "12:00:00Z", "13:00:00Z", "13:00:00Z")).outcome, "accepted")
        self.assertEqual(self.env.store.applied_seq, len(self.env.journal))

    def test_the_write_layer_also_bounds_integers(self):
        node = self.env.store.get(self.env.engine(), [S.OBS + "km-0700@1"], scope_ids=None)[S.OBS + "km-0700@1"]
        props = {k: v for k, v in node.items() if k not in ("label", "labels")}
        props.update(id=S.OBS + "km-0700@9", version=9, source_row_start=2 ** 63)
        self.assertEqual(code(self.env.store._validate, Batch(0, (NodeOp("Observation", props["id"], props),))),
                         "property_type")

    def test_a_trailing_newline_is_not_a_second_spelling_of_an_identifier(self):
        self.assertEqual(code(ids.parse, "synthetic:v1:household:home-a\n"), "bad_id")
        self.assertEqual(code(ids.split_node_id, "synthetic:v1:household:home-a@1\n"), "bad_id")
        for field, value in (("source_key", "home-a\n"), ("dataset_id", "synthetic\n"), ("release", "v1\n")):
            out = self.env.ingestor.offer({**S.rec("household", "home-c"), field: value})
            self.assertEqual(out.outcome, "rejected", field)
        self.assertEqual(code(records._check, "sha256", "x", "a" * 64 + "\n"), "bad_type:x")

    def test_a_day_is_written_one_way(self):
        self.assertEqual(code(timebase.parse, "day", "2026-W01-1"), "ambiguous_time:time")
        self.assertEqual(code(timebase.parse, "day", "2026-005"), "ambiguous_time:time")
        self.assertEqual(timebase.parse("day", "2026-01-05"), dt.date(2026, 1, 5))


class KnownAtTimeCannotBeRewritten(Loaded):
    """AUD-12, AUD-15, AUD-16. Future knowledge entering past as-of answers or derived nodes."""

    def test_a_correction_known_before_the_original_is_quarantined_and_history_is_kept(self):
        view = View(self.env.store, self.env.engine())
        before = view.observations(S.HOME_A, as_of=S.DAY + "13:00:00Z")
        early = S.obs("km-1100", "11:00:00Z", "12:00:00Z", "12:30:00Z", result="not_detected", supersedes_version=1)
        out = self.env.ingestor.correct(early)
        self.assertEqual((out.outcome, out.reason), ("quarantined", "correction_known_before_original"))
        self.assertEqual(view.observations(S.HOME_A, as_of=S.DAY + "13:00:00Z"), before)
        same = S.obs("km-1100", "11:00:00Z", "12:00:00Z", "15:00:00Z", result="not_detected", supersedes_version=1)
        self.assertEqual(self.env.ingestor.correct(same).outcome, "corrected")

    def test_observed_coverage_cannot_be_known_before_its_window_ends(self):
        cov = lambda key, status, avail, basis="fixture_declared": S.rec(
            "coverage", key, channel_key="kitchen-motion", event_start=S.DAY + "12:00:00Z", event_end=S.DAY + "20:00:00Z",
            available_at=S.DAY + avail, availability_basis="fixture", status=status, basis=basis)
        for status in ("verified_available", "partial"):
            out = self.env.ingestor.offer(cov("c-" + status, status, "12:00:00Z"))
            self.assertEqual((out.outcome, out.reason), ("quarantined", "available_before_event"), status)
        self.assertEqual(self.env.ingestor.offer(cov("c-late", "verified_available", "20:00:00Z")).outcome, "accepted")
        self.assertEqual(self.env.ingestor.offer(cov("c-plan", "unavailable", "12:00:00Z", "operator_record")).outcome,
                         "accepted")

    def test_a_derived_node_needs_a_cutoff_in_the_family_of_its_evidence(self):
        g, st = self.env.engine_write(), self.env.store
        no_cut = S.assessment("n1", [S.OBS + "km-1100@1"], cutoff=None)
        self.assertEqual(code(st.apply, g, no_cut), "missing_cutoff")
        local = S.assessment("n2", [S.OBS + "km-0700@1"])
        node = local.nodes[0]
        props = {k: v for k, v in node.props.items() if k != "cutoff_utc"} | {"cutoff_local": dt.datetime(2026, 1, 6)}
        local = Batch(0, (NodeOp(node.label, node.id, props),), local.edges)
        self.assertEqual(code(st.apply, g, local), "time_type_mismatch")
        self.assertEqual(code(st.apply, g, S.assessment("n3", [])), "allowed")           # nothing to depend on

    def test_a_derived_node_cannot_rest_on_a_derived_node_with_a_later_cutoff(self):
        g, st = self.env.engine_write(), self.env.store
        ten = dt.datetime(2026, 1, 5, 10, tzinfo=dt.timezone.utc)
        st.apply(g, S.assessment("late", [S.OBS + "km-1100@1"]))
        self.assertEqual(code(st.apply, g, S.assessment("early", ["synthetic:v1:assessment:late@1"], cutoff=ten)),
                         "evidence_after_cutoff")

    def test_equivalent_instants_with_different_offsets_give_one_answer(self):
        """Pins behaviour that was already right (Relate compares offsets unequally; we normalise)."""
        view = View(self.env.store, self.env.engine())
        z = view.observations(S.HOME_A, as_of=S.DAY + "09:00:00Z")
        for same in ("2026-01-05T14:00:00+05:00", "2026-01-05T01:00:00-08:00", "2026-01-05T09:00:00.000000+00:00"):
            self.assertEqual(view.observations(S.HOME_A, as_of=same), z, same)
        self.assertNotEqual(view.observations(S.HOME_A, as_of="2026-01-05T00:59:59-08:00"), z)


class FiltersAreTypedOnBothEngines(Loaded):
    """AUD-13. A filter value of the wrong type matched nothing in Relate and something in SQLite."""

    def test_a_mistyped_filter_value_is_refused_on_both_engines(self):
        ctl = S.Env("sqlite", tmp=self.env.tmp, name="ctl", journal=self.env.journal, gateway=self.env.gw)
        try:
            ctl.replay()
            nine = dt.datetime(2026, 1, 5, 9, tzinfo=dt.timezone.utc)
            for e in (self.env, ctl):
                st, g = e.store, e.engine()
                for value in (dt.datetime(2026, 1, 5, 9), "2026-01-05T09:00:00Z", dt.date(2026, 1, 5),
                              nine.astimezone(dt.timezone(dt.timedelta(hours=1)))):
                    self.assertIn(code(st.select, g, "Observation", [("available_at_utc", "<=", value)], scope_ids=None),
                                  ("time_type_mismatch", "property_type"), (e.kind, value))
                self.assertEqual(code(st.select, g, "Observation", [("version", "=", "1")], scope_ids=None), "property_type")
                self.assertEqual(code(st.select, g, "Observation", [("result", "in", "detected")], scope_ids=None),
                                 "property_type")
            same = [[r["id"] for r in e.store.select(e.engine(), "Observation", [("available_at_utc", "<=", nine),
                                                                                 ("result", "in", ["detected"])],
                                                     scope_ids=None)] for e in (self.env, ctl)]
            self.assertEqual(same[0], same[1])
            self.assertEqual(len(same[0]), 4)
        finally:
            ctl.close()


class RawQueriesCannotWrite(Loaded):
    """AUD-14. A raw query could delete records or drop constraints without a journal entry."""

    def test_writes_and_schema_changes_are_refused_and_change_nothing(self):
        raw, h = self.env.grant("researcher", "raw_query"), self.env.hash(labels=True)
        for q in ("MATCH (n:Observation) DETACH DELETE n", "CREATE (:Node:Household {id: 'x'})",
                  "MATCH (m:StoreMeta) SET m.applied_seq = 0", "DROP CONSTRAINT ty_Observation_result"):
            self.assertEqual(code(self.env.store.raw_query, raw, q), "raw_query_read_only", q)
        self.assertEqual(self.env.hash(labels=True), h)
        self.assertEqual(self.env.store._b.missing_constraints(), [])
        self.assertEqual(self.env.store.applied_seq, 17)
        self.assertEqual(self.env.store.raw_query(raw, "MATCH (n:Household) RETURN count(n) AS n")[0]["n"], 2)


class HoldoutGuardFollowsLinksAndNames(unittest.TestCase):
    """AUD-18. Fabricated file names only; nothing is read."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="unspoken-guard2-"))
        self.raw = self.tmp / "cognitive_errors" / "RawData"
        self.raw.mkdir(parents=True)
        (self.raw / "ZZ901.txt").write_text("invented line\n", encoding="utf-8")
        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop(holdout.ENV_ALLOWLIST, None)

    def test_links_suffixes_archives_and_case_do_not_get_through(self):
        (self.tmp / "innocent.txt").symlink_to(self.raw / "ZZ901.txt")
        (self.tmp / "mydata").symlink_to(self.raw)
        other = self.tmp / "other" / "RawData"
        other.mkdir(parents=True)
        with zipfile.ZipFile(self.tmp / "bundle.zip", "w") as z:
            z.writestr("x/RawData/ZZ901.txt", "invented line\n")
        cases = {self.tmp / "innocent.txt": "no_allowlist", self.tmp / "mydata" / "ZZ901.txt": "no_allowlist",
                 other / "ZZ901.txt.gz": "no_allowlist", self.tmp / "bundle.zip": "archive_needs_dataset_id"}
        for path, want in cases.items():
            self.assertEqual(code(holdout.check, path), want, path)
        self.assertEqual(code(holdout.check, self.tmp / "x.csv", dataset_id="CASAS-Scripted"), "no_allowlist")
        self.assertEqual(code(holdout.check, self.tmp / "bundle.zip", dataset_id="synthetic"), "allowed")

    def test_a_listed_session_opens_through_a_directory_link_but_not_under_another_name(self):
        listing = self.tmp / "allow.txt"
        listing.write_text(holdout.HEADER + "\nZZ901\n", encoding="utf-8")
        allow = holdout.Allowlist.load(listing)
        (self.tmp / "mydata").symlink_to(self.raw)
        (self.tmp / "innocent.txt").symlink_to(self.raw / "ZZ901.txt")
        self.assertEqual(code(holdout.check, self.tmp / "mydata" / "ZZ901.txt", allowlist=allow), "allowed")
        self.assertEqual(code(holdout.check, self.tmp / "innocent.txt", allowlist=allow), "not_on_allowlist")
        self.assertEqual(code(holdout.check, self.raw / "ZZ901.txt.bak", allowlist=allow), "allowed")


if __name__ == "__main__":
    unittest.main()
