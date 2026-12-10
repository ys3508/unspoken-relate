"""Development tests for governance: T02, T21, T23, the gateway and the four privacy operations."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _support as S
from unspoken.contracts.errors import ContractError
from unspoken.governance import holdout, privacy
from unspoken.governance.export import export_snapshot
from unspoken.governance.gateway import AccessDenied, Actor, ConsentGrant, Gateway, Resource
from unspoken.store.base import Store
from unspoken.store.ops import Batch, EdgeOp, NodeOp
from unspoken.store.view import View
from unspoken.store.writer import SchemaViolation

LATE = "2026-01-06T00:00:00Z"


def denied(fn, *a, **kw) -> str:
    try:
        fn(*a, **kw)
    except AccessDenied as e:
        return e.code
    return "allowed"


class IdentityCollision(unittest.TestCase):
    """T02. Subjects of different datasets are never joined, and no field can say they are one."""

    def setUp(self):
        self.env = S.Env()
        self.env.load()

    def tearDown(self):
        self.env.close()

    def test_record_of_another_dataset_is_refused(self):
        other = {**S.rec("household", "home-a"), "dataset_id": "otherset"}
        out = self.env.ingestor.offer(other)
        self.assertEqual((out.outcome, out.reason), ("rejected", "unregistered_release"))
        release = {**S.fixture_records()[0], "dataset_id": "otherset"}
        out = self.env.ingestor.offer(release)
        self.assertEqual((out.outcome, out.reason), ("rejected", "mode_mismatch"))

    def test_no_field_can_assert_two_subjects_are_the_same(self):
        for key in ("same_as", "resident_id", "linked_participant"):
            out = self.env.ingestor.offer({**S.rec("participant", "p-one"), key: "synthetic:v1:household:home-a"})
            self.assertEqual((out.outcome, out.reason), ("rejected", "unknown_key"), key)

    def test_observation_on_another_households_channel_is_quarantined(self):
        wrong = S.obs("km-wrong", "12:00:00Z", "13:00:00Z", "13:00:00Z", channel_key="hall-motion")
        out = self.env.ingestor.offer(wrong)
        self.assertEqual((out.outcome, out.reason), ("quarantined", "conflicting_mapping"))

    def test_write_layer_refuses_a_cross_namespace_edge_or_reference(self):
        core = {"origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "v1", "recorded_at_utc": S.T0}
        ch = "synthetic:v1:channel:x"
        node = NodeOp("Channel", ch, {"id": ch, **core, "modality": "motion", "detectable_property": "presence",
                                      "scope_id": "otherset:v1:household:home-a", "scope_kind": "household"})
        with self.assertRaises(SchemaViolation) as ctx:
            self.env.store._validate(Batch(0, (node,)))
        self.assertEqual(ctx.exception.code, "identity_scope")
        alien = "otherset:v1:household:home-a"
        with self.assertRaises(SchemaViolation) as ctx:
            self.env.store._validate(Batch(0, (NodeOp("Household", alien, {"id": alien, **core}),)))
        self.assertIn(ctx.exception.code, ("mode_mismatch", "identity_scope"))


class GovernanceGate(unittest.TestCase):
    """T21. Nothing leaves a non-synthetic store: no export, no model payload, no share, no raw query."""

    def test_blocked_modes_cannot_be_opened(self):
        gw = Gateway(clock=lambda: S.T0)
        for mode in ("LIVE_CARE", "PROSPECTIVE_PILOT"):
            with self.assertRaises(ContractError) as ctx:
                Store.open("relate", None, gateway=gw, mode=mode, store_id="x")
            self.assertEqual(ctx.exception.code, "mode_blocked")

    def test_replay_store_blocks_every_way_out(self):
        env = S.Env(mode="RESEARCH_REPLAY")
        try:
            for role in ("researcher", "system_engine", "caregiver", "resident"):
                for action in ("export", "llm_query", "share", "raw_query", "branch", "backup"):
                    self.assertNotEqual(denied(env.grant, role, action), "allowed", (role, action))
            self.assertEqual(denied(env.grant, "researcher", "export"), "non_synthetic_export_blocked")
            self.assertEqual(denied(env.grant, "researcher", "raw_query"), "raw_query_blocked")
            self.assertFalse(any(d["allow"] for d in env.gw.decisions if d["action"] != "write"))
        finally:
            env.close()

    def test_replay_store_takes_only_declared_replay_assumptions(self):
        """Invented records in a made-up non-synthetic namespace; no real data is involved."""
        env = S.Env(mode="RESEARCH_REPLAY")
        try:
            base = {"origin": "RESEARCH_REPLAY", "dataset_id": "devreplay"}
            fx = [{**r, **base} for r in S.fixture_records()[:4]]
            self.assertEqual([o.outcome for o in env.load(fx)], ["accepted"] * 4)
            for basis, want in (("fixture", "rejected"), ("measured", "rejected"), ("replay_assumption", "accepted")):
                out = env.ingestor.offer({**S.obs("k-" + basis, "07:00:00Z", "08:00:00Z", "08:00:00Z"), **base,
                                          "availability_basis": basis})
                self.assertEqual(out.outcome, want, basis)
            synthetic = env.ingestor.offer(S.fixture_records()[0])
            self.assertEqual((synthetic.outcome, synthetic.reason), ("rejected", "mode_mismatch"))
        finally:
            env.close()

    def test_synthetic_export_passes_the_gate_and_leaves_labels_behind(self):
        env = S.Env()
        try:
            env.load()
            self.assertEqual(denied(export_snapshot, env.store, env.engine(), env.tmp / "out"), "grant_mismatch")
            grant = env.grant("researcher", "export")
            manifest = export_snapshot(env.store, grant, env.tmp / "out")
            text = (env.tmp / "out" / "snapshot.json").read_text(encoding="utf-8")
            self.assertFalse(manifest["includes_labels"])
            self.assertNotIn("LabelRecord", text)
            self.assertNotIn("ref-001", text)
            self.assertIn("km-0700", text)
            self.assertEqual(denied(export_snapshot, env.store, grant, env.tmp / "out"), "export_would_overwrite")
        finally:
            env.close()

    def test_raw_query_only_for_a_researcher_on_a_synthetic_store(self):
        env = S.Env()
        try:
            env.load()
            rows = env.store.raw_query(env.grant("researcher", "raw_query"), "MATCH (n:Household) RETURN count(n) AS n")
            self.assertEqual(rows[0]["n"], 2)
            self.assertEqual(denied(env.grant, "system_engine", "raw_query"), "raw_query_blocked")
            self.assertEqual(denied(env.store.raw_query, env.engine(), "MATCH (n) RETURN n"), "grant_mismatch")
        finally:
            env.close()


class HoldoutGuard(unittest.TestCase):
    """T23. Without an explicit development list, no scripted-CASAS raw file is opened."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="unspoken-guard-"))
        self.raw = self.tmp / "casas-scripted" / "RawData"
        self.raw.mkdir(parents=True)
        for stem in ("ZZ901", "ZZ902"):
            (self.raw / (stem + ".txt")).write_text("invented line\n", encoding="utf-8")
        self.env_patch = mock.patch.dict(os.environ, {}, clear=False)
        self.env_patch.start()
        os.environ.pop(holdout.ENV_ALLOWLIST, None)

    def tearDown(self):
        self.env_patch.stop()

    def _code(self, fn, *a, **kw) -> str:
        try:
            result = fn(*a, **kw)
            if hasattr(result, "close"):
                result.close()
        except holdout.HoldoutGuardError as e:
            return e.code
        return "allowed"

    def test_default_is_refusal_and_the_file_is_never_opened(self):
        with mock.patch("builtins.open") as opened:
            self.assertEqual(self._code(holdout.guarded_open, self.raw / "ZZ901.txt"), "no_allowlist")
            opened.assert_not_called()

    def test_recognised_by_dataset_id_or_by_path(self):
        plain = self.tmp / "plain.txt"
        plain.write_text("x", encoding="utf-8")
        self.assertEqual(self._code(holdout.check, plain), "allowed")
        self.assertEqual(self._code(holdout.check, plain, dataset_id="casas-scripted-2024"), "no_allowlist")
        self.assertEqual(self._code(holdout.check, Path("data/raw/casas_zenodo/anything.csv")), "no_allowlist")
        self.assertEqual(self._code(holdout.check, Path("x/cognitive_errors/RawData/ZZ903.txt")), "no_allowlist")

    def test_only_listed_sessions_open(self):
        listing = self.tmp / "allow.txt"
        listing.write_text(holdout.HEADER + "\nZZ901\n", encoding="utf-8")
        os.environ[holdout.ENV_ALLOWLIST] = str(listing)
        self.assertEqual(self._code(holdout.guarded_open, self.raw / "ZZ901.txt"), "allowed")
        with mock.patch("builtins.open") as opened:
            allow = holdout.Allowlist(frozenset({"ZZ901"}), "0" * 64)
            self.assertEqual(self._code(holdout.guarded_open, self.raw / "ZZ902.txt", allowlist=allow), "not_on_allowlist")
            opened.assert_not_called()

    def test_broken_configuration_fails_closed(self):
        os.environ[holdout.ENV_ALLOWLIST] = str(self.tmp / "missing.txt")
        self.assertEqual(self._code(holdout.check, self.raw / "ZZ901.txt"), "allowlist_missing")
        bad = self.tmp / "bad.txt"
        bad.write_text("ZZ901\n", encoding="utf-8")
        os.environ[holdout.ENV_ALLOWLIST] = str(bad)
        self.assertEqual(self._code(holdout.check, self.raw / "ZZ901.txt"), "allowlist_format")

    def test_source_files_are_read_only(self):
        self.assertEqual(self._code(holdout.guarded_open, self.tmp / "plain.txt", "w"), "read_only")


class GatewayRules(unittest.TestCase):
    def setUp(self):
        self.env = S.Env()
        self.env.load()

    def tearDown(self):
        self.env.close()

    def test_every_store_call_needs_a_grant_from_this_gateway(self):
        other = Gateway(clock=lambda: S.T0)
        forged = other.authorise(Actor("engine", "system_engine"), "read",
                                 Resource("main", "SYNTHETIC_LAB", record_kinds=S.ONLINE))
        view = View(self.env.store, forged)
        self.assertEqual(denied(view.observations, S.HOME_A, as_of=LATE), "no_valid_grant")
        self.assertEqual(denied(View(self.env.store, None).observations, S.HOME_A, as_of=LATE), "no_valid_grant")
        elsewhere = self.env.gw.authorise(Actor("engine", "system_engine"), "read",
                                          Resource("another-store", "SYNTHETIC_LAB", record_kinds=S.ONLINE))
        self.assertEqual(denied(View(self.env.store, elsewhere).observations, S.HOME_A, as_of=LATE), "grant_mismatch")
        self.assertEqual(denied(self.env.store.apply, self.env.engine(), S.assessment("a", [])), "grant_mismatch")

    def test_roles(self):
        g = self.env.grant
        self.assertEqual(denied(g, "caregiver", "write"), "role_cannot_write")
        self.assertEqual(denied(g, "researcher", "read", purpose="curiosity"), "purpose_not_permitted")
        self.assertEqual(denied(g, "device_admin", "read", kinds={"observation"}), "device_admin_scope")
        self.assertEqual(denied(g, "device_admin", "read", kinds={"coverage"}), "allowed")
        self.assertEqual(denied(g, "caregiver", "read", kinds={"observation"}), "subject_scope_required")
        self.assertEqual(denied(g, "nobody", "read"), "unknown_role_action_or_resource")
        admin = g("device_admin", "read", kinds={"coverage", "registry"})
        view = View(self.env.store, admin)
        self.assertEqual(len(view.coverage("synthetic:v1:channel:kitchen-motion", as_of=LATE)), 2)
        self.assertEqual(denied(view.observations, S.HOME_A, as_of=LATE), "record_kind_not_granted")

    def test_labels_are_a_separate_partition(self):
        self.assertEqual(denied(self.env.grant, "system_engine", "read", kinds=S.ALL), "label_partition")
        self.assertEqual(denied(self.env.grant, "researcher", "read", kinds={"label"}), "label_partition")
        self.assertEqual(denied(View(self.env.store, self.env.engine()).labels, S.HOME_A), "record_kind_not_granted")
        scorer = self.env.grant("offline_scorer", kinds={"label"}, purpose="offline_scoring")
        self.assertEqual(len(View(self.env.store, scorer).labels(S.HOME_A)), 1)

    def test_every_decision_is_logged_without_subject_identifiers(self):
        self.assertEqual(denied(self.env.grant, "caregiver", "read", kinds={"observation"}, scopes=[S.HOME_A],
                                purpose="care"), "no_consent")
        last = self.env.gw.decisions[-1]
        self.assertEqual((last["allow"], last["code"], last["n_scopes"]), (False, "no_consent", 1))
        self.assertNotIn("home-a", json.dumps(last))


@S.file_store
class PrivacyOperations(unittest.TestCase):
    """Owner decision 2: four operations with four different effects."""

    def setUp(self):
        self.now = [S.T0]
        self.gw = Gateway(clock=lambda: self.now[0])
        self.env = S.Env(gateway=self.gw)
        self.env.load()
        self.care = dict(kinds={"observation", "coverage", "context_fact", "registry"}, scopes=[S.HOME_A], purpose="care",
                         actor_id="carer-1")
        self.gw.add_consent(ConsentGrant(S.HOME_A, "care", frozenset(self.care["kinds"]), S.T0, actor_id="carer-1"))

    def tearDown(self):
        self.env.close()

    def _admin(self):
        return self.env.grant("system_engine", "admin", kinds=())

    def test_consent_is_per_actor_per_subject_per_purpose(self):
        view = View(self.env.store, self.env.grant("caregiver", **self.care))
        self.assertEqual(len(view.observations(S.HOME_A, as_of=LATE)), 6)
        self.assertEqual(denied(view.observations, S.HOME_B, as_of=LATE), "scope_not_granted")
        self.assertEqual(denied(self.env.grant, "caregiver", **{**self.care, "scopes": [S.HOME_B]}), "no_consent")
        self.assertEqual(denied(self.env.grant, "caregiver", **{**self.care, "actor_id": "carer-2"}), "no_consent")
        self.assertEqual(denied(self.env.grant, "caregiver", **{**self.care, "purpose": "marketing"}), "no_consent")

    def test_revoke_access_stops_one_actor_and_nothing_else(self):
        view = View(self.env.store, self.env.grant("caregiver", **self.care))
        before = self.env.hash()
        self.assertEqual(self.gw.revoke_access(S.HOME_A, actor_id="carer-1"), 1)
        self.assertEqual(denied(view.observations, S.HOME_A, as_of=LATE), "no_consent")   # the old grant is dead too
        self.assertEqual(len(View(self.env.store, self.env.engine()).observations(S.HOME_A, as_of=LATE)), 6)
        self.assertEqual(self.env.hash(), before)
        self.assertEqual(self.env.ingestor.offer(S.obs("km-1200", "12:00:00Z", "13:00:00Z", "13:00:00Z")).outcome,
                         "accepted")

    def test_withdraw_consent_stops_processing_and_survives_a_restart(self):
        before, stored = self.env.hash(), self.env.store._dump(True, hide_withdrawn=False)
        privacy.withdraw_consent(self.env.store, self.env.journal, self.gw, self._admin(), S.HOME_A)
        engine = View(self.env.store, self.env.engine())
        self.assertEqual(denied(engine.observations, S.HOME_A, as_of=LATE), "consent_withdrawn")
        self.assertEqual(len(engine.observations(S.HOME_B, as_of=LATE)), 1)
        out = self.env.ingestor.offer(S.obs("km-1200", "12:00:00Z", "13:00:00Z", "13:00:00Z"))
        self.assertEqual((out.outcome, out.reason), ("rejected", "consent_withdrawn"))
        self.assertIsNone(list(self.env.journal.entries())[-1].body)        # the refused record is not kept
        self.assertEqual(self.env.store._dump(True, hide_withdrawn=False), stored)   # nothing was deleted
        self.assertNotEqual(self.env.hash(), before)        # but even a whole-store read leaves the subject out
        self.env.store.close()
        fresh = Gateway(clock=lambda: S.T0 + dt.timedelta(days=1))
        store = Store.open("relate", self.env.path, gateway=fresh, mode="SYNTHETIC_LAB", store_id="main")
        self.env.store = store
        grant = fresh.authorise(Actor("engine", "system_engine"), "read",
                                Resource("main", "SYNTHETIC_LAB", record_kinds=S.ONLINE))
        self.assertEqual(denied(View(store, grant).observations, S.HOME_A, as_of=LATE), "consent_withdrawn")

    def test_correct_record_keeps_both_versions(self):
        fixed = S.obs("km-0900", "09:00:00Z", "10:00:00Z", "16:00:00Z", supersedes_version=1)
        self.assertEqual(self.env.ingestor.correct(S.obs("km-0900", "09:00:00Z", "10:00:00Z", "16:00:00Z")).reason,
                         "missing_key:supersedes_version")
        out = self.env.ingestor.correct(fixed)
        self.assertEqual((out.outcome, out.version), ("corrected", 2))
        view = View(self.env.store, self.env.engine())
        at = lambda t: {r["logical_id"]: (r["version"], r["result"]) for r in view.observations(S.HOME_A, as_of=t)}
        self.assertEqual(at(S.DAY + "15:59:00Z")[S.OBS + "km-0900"], (1, "no_record"))   # history is still answerable
        self.assertEqual(at(S.DAY + "16:00:00Z")[S.OBS + "km-0900"], (2, "detected"))
        stale = self.env.ingestor.correct(fixed | {"result": "not_detected"})
        self.assertEqual((stale.outcome, stale.reason), ("quarantined", "stale_correction"))

    def test_erasure_removes_the_subject_from_store_and_journal(self):
        g = self.env.engine_write()
        self.env.store.apply(g, S.assessment("a1", [S.OBS + "km-0900@1", S.OBS + "hm-0800@1"]))
        home_b_before = View(self.env.store, self.env.engine()).observations(S.HOME_B, as_of=LATE)
        result = privacy.erase_scope(self.env.store, self.env.journal, self.gw, self._admin(), S.HOME_A)
        # household, 2 channels, 6 observations, 2 coverage windows, context fact, label, its label process
        self.assertEqual(result["n_nodes"], 14)
        raw = self.env.grant("researcher", "raw_query")
        left = self.env.store.raw_query(raw, "MATCH (n:Node) RETURN n.id AS id, labels(n) AS l, properties(n) AS p")
        text = json.dumps([[r["id"], sorted(r["p"])] + [str(v) for v in r["p"].values()] for r in left])
        for gone in ("home-a", "kitchen", "km-0", "visitor", "ref-001"):
            self.assertNotIn(gone, text, gone)
        journal_bytes = self.env.journal.path.read_bytes()
        for gone in (b"home-a", b"kitchen", b"km-0", b"visitor", b"ref-001"):
            self.assertNotIn(gone, journal_bytes, gone)
        self.assertEqual(self.env.journal.verify(), self.env.journal.head)
        store_bytes = self.env.path.read_bytes()                 # the store file itself, after its rewrite
        for gone in (b"home-a", b"km-0900", b"visitor", b"ref-001"):
            self.assertNotIn(gone, store_bytes, gone)
        self.assertFalse(list(self.env.tmp.glob("*.compact*")))
        tomb = [r for r in left if "Tombstone" in r["l"]]
        self.assertEqual(len(tomb), 1)
        self.assertEqual(sorted(tomb[0]["p"]), ["dataset_id", "id", "n_edges", "n_nodes", "origin", "reason",
                                               "recorded_at_utc", "release"])
        a1 = self.env.store.get(self.env.engine(), ["synthetic:v1:assessment:a1@1"], scope_ids=None)
        self.assertEqual(a1["synthetic:v1:assessment:a1@1"]["stale_reason"], "evidence_erased")
        self.assertEqual(View(self.env.store, self.env.engine()).observations(S.HOME_B, as_of=LATE), home_b_before)
        self.assertEqual(self.env.store.applied_seq, len(self.env.journal))

    def test_a_store_rebuilt_from_the_journal_after_erasure_matches(self):
        privacy.erase_scope(self.env.store, self.env.journal, self.gw, self._admin(), S.HOME_A)
        for kind in ("relate", "sqlite"):
            twin = S.Env(kind, tmp=self.env.tmp, name="rebuilt-" + kind, journal=self.env.journal, gateway=self.gw)
            try:
                if kind == "sqlite":
                    twin.replay()
                self.assertEqual(twin.hash(labels=True), self.env.hash(labels=True), kind)
            finally:
                twin.close()

    def test_an_interrupted_erasure_is_finished_on_the_next_start(self):
        with mock.patch.object(self.env.journal, "redact", side_effect=OSError("power lost")):
            with self.assertRaises(OSError):
                privacy.erase_scope(self.env.store, self.env.journal, self.gw, self._admin(), S.HOME_A)
        self.assertIn(b"home-a", self.env.journal.path.read_bytes())      # the journal still remembers
        self.env.replay()                                                 # what every start does first
        self.assertNotIn(b"home-a", self.env.journal.path.read_bytes())
        self.assertFalse(self.env.store._b.meta().get("erasure_pending"))
        self.assertEqual(self.env.store.applied_seq, len(self.env.journal))

    def test_delete_alone_leaves_the_values_in_the_relate_file(self):
        """Pins why erasure rewrites the file. If this starts failing, Relate reclaims deletes."""
        gone = privacy._subject_nodes(self.env.store, S.HOME_A)
        self.env.store._b.write(delete_ids=gone)
        self.env.store.checkpoint()
        self.assertEqual(self.env.store._b.get_nodes(gone), {})
        self.assertIn(b"home-a", self.env.path.read_bytes())
        self.assertTrue(self.env.store.compact())
        self.assertNotIn(b"home-a", self.env.path.read_bytes())

    def test_compaction_keeps_content_queue_and_stale_marks(self):
        g = self.env.engine_write()
        self.env.store.apply(g, S.assessment("a1", [S.OBS + "km-0900@1"]))
        self.env.store.queue_claim(g, "w1", limit=2)
        self.env.store.mark_stale(g, [S.OBS + "km-0900@1"], "coverage_changed")
        for env in (self.env,):
            before = (env.hash(labels=True), env.store.queue(env.engine()), env.store.applied_seq,
                      env.store.dump(env.engine(), include_labels=False))
            self.assertTrue(env.store.compact())
            after = (env.hash(labels=True), env.store.queue(env.engine()), env.store.applied_seq,
                     env.store.dump(env.engine(), include_labels=False))
            self.assertEqual(before, after)
            self.assertEqual(env.store._b.missing_constraints(), [])
            self.assertEqual(env.ingestor.offer(S.obs("km-1200", "12:00:00Z", "13:00:00Z", "13:00:00Z")).outcome,
                             "accepted")

    def test_erasure_of_real_data_is_not_enabled(self):
        env = S.Env(mode="RESEARCH_REPLAY")
        try:
            admin = env.grant("system_engine", "admin", kinds=())
            self.assertEqual(denied(privacy.erase_scope, env.store, env.journal, env.gw, admin,
                                    "devreplay:v1:household:home-a"), "pending_governance_review")
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
