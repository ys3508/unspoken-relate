"""Phase 4 TRACE (provisional): exact lineage, receipts, selective invalidation. Synthetic only.

Worlds are built on Relate (the SQLite control cannot ingest; it is replayed from the same
journal), and parity is checked against that control. Receipts are computed, not stored, so
no new persistent object type is introduced: authorisation, erasure, pending and history are
checked on the receipt reads instead.
"""
import unittest

import _mem as M
import _support as S
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.memory.engine import MemoryEngine
from unspoken.memory.revision import MemoryHandler
from unspoken.observability.engine import Engine
from unspoken.observability.revision import Reviser
from unspoken.trace.lineage import lineage, shared_ancestry
from unspoken.trace.receipt import receipt, replay_receipt

KC = M.memory_request("kc")
HALL = M.memory_request("hall", spaces=("hall",))
LATE = M.det("kitchen-pir", "home-a", 5, 50, "21:00", avail=M.ts(17, "09:00"))


def feature(w, n, key="kc", **kw):
    objs = w.memory_of(key, **kw)
    return next(o for o in objs.values() if o["label"] == "Feature" and o["window"][0].startswith(M.day(n)))


def change(w, key="kc"):
    return next(o for o in w.memory_of(key).values() if o["label"] == "ChangeRecord" and o.get("comparison",
                                                                                               "reference") == "reference")


def rc(w, vid, scope=M.A, grant=None):
    return receipt(w.env.store, grant or w.read, vid, scope, obs=w.obs, mem=w.memory, journal=w.env.journal)


class LineageAndReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = M.World(M.base(("kitchen", "hall")) + [KC, HALL])

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_lineage_names_exact_versions_with_roles_and_no_horizon_breach(self):
        ch = change(self.w)
        lin = lineage(self.w.env.store, self.w.read, ch["id"], M.A)
        self.assertEqual(lin["horizon_breaches"], [])
        versioned = [i for i, n in lin["nodes"].items() if n["version"] is not None]
        self.assertTrue(versioned and all(i.endswith("@%d" % lin["nodes"][i]["version"]) for i in versioned))
        self.assertTrue(all(n["label"] == "Channel" for i, n in lin["nodes"].items() if n["version"] is None))
        self.assertTrue(all("recorded_at" not in n for n in lin["nodes"].values()
                            if n["label"] in ("Feature", "ObservationAssessment", "RoutineVersion")))
        labels_roles = {(n["label"], r) for n in lin["nodes"].values() for r in n["roles"]}
        for want in (("RoutineVersion", "derived_input"), ("Feature", "derived_input"),
                     ("ObservationAssessment", "derived_input"), ("Observation", "direct_support"),
                     ("CoverageWindow", "coverage"), ("Channel", "registry")):
            self.assertIn(want, labels_roles)
        # Only kitchen detections support it; hall detections are cited as context (outside the
        # kitchen), never followed or counted.
        by_role = lambda r: {n.get("channel_id") for n in lin["nodes"].values()
                             if n["label"] == "Observation" and r in n["roles"]}
        self.assertEqual(by_role("direct_support"), {M.ID + "channel:kitchen-pir"})
        self.assertEqual(by_role("context"), {M.ID + "channel:hall-pir"})

    def test_a_receipt_explains_a_current_version_from_stored_objects(self):
        f = feature(self.w, 3)
        r = rc(self.w, f["id"])
        self.assertEqual((r["kind"], r["current_standing"], r["lineage_access"]),
                         ("historical_assessment", {"fitness": "current"}, "complete"))
        self.assertEqual(r["conclusion"]["values"], f["values"])
        self.assertEqual(r["subject"]["id"], f["id"])
        support = {c["id"] for c in r["evidence"]["contributions"]["direct_support"]}
        self.assertEqual(support, set(f["supporting_ids"]))                      # exactly the counted detections
        self.assertEqual(r["times"]["physical_receipt_time"], "not_recorded")
        self.assertEqual(r["configuration"]["rule_version"], "mem/0.1-unvalidated")
        self.assertIsNotNone(r["knowledge_horizon"]["knowledge_seq"])
        self.assertEqual(r["receipt_id"], rc(self.w, f["id"])["receipt_id"])    # deterministic

    def test_shared_channel_is_not_independent_and_separate_channels_are(self):
        k3, k4, h3 = feature(self.w, 3)["id"], feature(self.w, 4)["id"], feature(self.w, 3, key="hall")["id"]
        pairs = {(p["a"], p["b"]): p for p in shared_ancestry(self.w.env.store, self.w.read, [k3, k4, h3], M.A)["pairs"]}
        same = pairs[(k3, k4)]
        self.assertFalse(same["independent_direct_sources"])     # different observation ids, one channel
        self.assertEqual(same["shared_direct_channels"], [M.ID + "channel:kitchen-pir"])
        self.assertEqual(same["shared_evidence"] and same["shared_by_role"].get("direct_support"), None)
        other = pairs[(k3, h3)]
        self.assertTrue(other["independent_direct_sources"])     # positive control: another sensor
        self.assertEqual(other["shared_direct_channels"], [])
        self.assertEqual(other["shares_coverage_basis"], bool(other["shared_by_role"].get("coverage")))

    def test_another_household_cannot_read_a_receipt(self):
        g = self.w.caregiver(M.B, actor="carer-b")
        with self.assertRaises(AccessDenied) as e:                       # a refusal, not "not found"
            rc(self.w, feature(self.w, 3)["id"], scope=M.A, grant=g)
        self.assertEqual(e.exception.code, "scope_not_granted")
        # Named under a household the caller may read, but not the record's own: answered exactly as
        # for an id that does not exist, so the answer does not confirm it exists (Gate 3, G3-08).
        # (Until the G3-08 correction this was a scope_not_granted refusal carrying a count.)
        fid = feature(self.w, 3)["id"]
        missing = fid.rsplit(":", 1)[0] + ":0000000000000000000000000000dead@1"
        answers = []
        for i in (fid, missing):
            with self.assertRaises(LookupError) as e:
                rc(self.w, i, scope=M.B)
            answers.append((type(e.exception), str(e.exception).replace(i, "<id>")))
        self.assertEqual(answers[0], answers[1])

    def test_a_replay_is_labelled_as_a_replay(self):
        from unspoken.observability.engine import WindowRequest
        q = WindowRequest(M.A, "presence", "kitchen", M.ts(3), M.ts(4), M.ts(17))
        r = replay_receipt(self.w.obs.evaluate(q, self.w.read))
        self.assertEqual(r["kind"], "replay")
        self.assertIn("not a record", r["note"])


class SelectiveInvalidation(unittest.TestCase):
    def test_a_late_detection_changes_only_the_receipts_resting_on_it_and_history_stays_exact(self):
        w = M.World(M.base() + [KC])
        try:
            d5, d7 = feature(w, 5), feature(w, 7)
            before = {d: rc(w, f["id"]) for d, f in ((5, d5), (7, d7))}
            w.offer(LATE)
            # Before the worker runs: the affected receipt is not current, its values withheld.
            pend = rc(w, d5["id"])
            self.assertEqual(pend["current_standing"]["fitness"], "pending_revision")
            self.assertNotIn("conclusion", pend)
            self.assertEqual(rc(w, d7["id"])["current_standing"], {"fitness": "current"})
            w.run()
            new5 = feature(w, 5)
            self.assertNotEqual(new5["id"], d5["id"])
            old = rc(w, d5["id"])                                  # the exact old version, explained as history
            self.assertEqual(old["current_standing"]["fitness"], "superseded")
            self.assertEqual(old["current_standing"]["superseded_by"], new5["id"])
            self.assertEqual(old["historical_conclusion"]["values"], d5["values"])
            late_id = M.ID + "observation:kitchen-pir-05-50@1"
            self.assertNotIn(late_id, {c["id"] for c in old["evidence"]["contributions"]["direct_support"]})
            self.assertEqual(old["receipt_id"], before[5]["receipt_id"])          # history unchanged
            cur = rc(w, new5["id"])
            self.assertIn(late_id, {c["id"] for c in cur["evidence"]["contributions"]["direct_support"]})
            self.assertNotEqual(cur["receipt_id"], before[5]["receipt_id"])
            # The unaffected day: same version, same receipt, still current.
            self.assertEqual(feature(w, 7)["id"], d7["id"])
            same = rc(w, d7["id"])
            self.assertEqual((same["receipt_id"], same["current_standing"]),
                             (before[7]["receipt_id"], {"fitness": "current"}))
        finally:
            w.close()

    def test_a_stale_input_makes_the_receipt_unfit_for_current_use(self):
        w = M.World(M.base(kitchen={n: 12 for n in range(12, 17)}) + [KC])
        try:
            ch = change(w)
            day = feature(w, 13)
            w.env.store.mark_stale_ids(w.env.engine_write(), [day["id"]], "revision_failed")
            r = rc(w, ch["id"])
            self.assertEqual(r["current_standing"]["fitness"], "not_fit_for_current_use")
            self.assertEqual(r["current_standing"]["inputs_stale"], [day["id"]])
            self.assertEqual(r["current_standing"]["reasons"], ["stale_inputs"])
            self.assertNotIn("conclusion", r)
            self.assertIn("historical_conclusion", r)
        finally:
            w.close()

    def test_a_disputed_detection_is_reported_as_disputed(self):
        t = M.times(M.REF_KITCHEN[2])[0]
        neg = M.r("observation", "neg-03", channel_key="kitchen-pir", subject_scope={"kind": "household", "key": "home-a"},
                  event_start=M.ts(3, t), event_end=M.ts(3, t), precision="second", available_at=M.ts(4),
                  availability_basis="fixture", result="not_detected", quality="ok", source_pointer={"kind": "fixture"})
        w = M.World(M.base() + [neg, KC])
        try:
            r = rc(w, feature(w, 3)["id"])
            self.assertEqual(r["missing_disputed_unavailable"]["disputed_ids"], [M.ID + "observation:kitchen-pir-03-00@1"])
            self.assertIn("conflicting_evidence", r["conclusion"]["reasons"])
            a = next(c for c in r["evidence"]["contributions"]["derived_input"] if c["label"] == "ObservationAssessment")
            ar = rc(w, a["id"])
            self.assertEqual(ar["missing_disputed_unavailable"]["conflicts"],
                             [[M.ID + "observation:kitchen-pir-03-00@1", M.ID + "observation:neg-03@1"]])
        finally:
            w.close()


class ErasureAndParity(unittest.TestCase):
    def test_erasure_leaves_no_erased_identifier_in_other_receipts_and_reproducibility_is_not_claimed(self):
        w = M.World(M.base(("kitchen", "lounge")) + [KC, M.memory_request("lounge", home="home-b", spaces=("lounge",))])
        try:
            b_day = feature(w, 3, key="lounge", scope=M.B)
            before = rc(w, b_day["id"], scope=M.B)
            self.assertEqual(before["reproducibility"], "reproducible_from_journal_prefix")
            a_day = feature(w, 3)["id"]
            admin = w.env.grant("system_engine", "admin", kinds=())
            privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, admin, M.A)
            with self.assertRaises((AccessDenied, LookupError)):
                rc(w, a_day)
            after = rc(w, b_day["id"], scope=M.B)
            self.assertNotIn("home-a", repr(after))
            self.assertEqual(after["receipt_id"], before["receipt_id"])
            # Journal entries below its horizon were redacted: recomputation is no longer claimed.
            self.assertEqual(after["reproducibility"], "not_verified:journal_entries_redacted")
        finally:
            w.close()

    def test_withdrawn_consent_refuses_receipts_of_that_household_only(self):
        w = M.World(M.base(("kitchen", "lounge")) + [KC, M.memory_request("lounge", home="home-b", spaces=("lounge",))])
        try:
            a_day, b_day = feature(w, 3)["id"], feature(w, 3, key="lounge", scope=M.B)["id"]
            b_before = rc(w, b_day, scope=M.B)["receipt_id"]
            admin = w.env.grant("system_engine", "admin", kinds=())
            privacy.withdraw_consent(w.env.store, w.env.journal, w.env.gw, admin, M.A)
            try:                                             # a refusal, not "not found" or a crash
                rc(w, a_day)
                self.fail("a receipt of a withdrawn household was served")
            except AccessDenied as e:
                self.assertEqual(e.code, "consent_withdrawn")
            except Exception as e:                           # noqa: BLE001
                self.fail(f"withdrawn household answered with {type(e).__name__}, not a consent refusal")
            after = rc(w, b_day, scope=M.B)
            self.assertEqual((after["receipt_id"], after["current_standing"]), (b_before, {"fitness": "current"}))
        finally:
            w.close()

    def test_relate_and_sqlite_give_the_same_receipt(self):
        w = M.World(M.base() + [KC])
        try:
            ctl = S.Env("sqlite", tmp=w.env.tmp, name="ctl", journal=w.env.journal, gateway=w.env.gw)
            try:
                ctl.replay()
                obs = Engine(ctl.store, ctl.engine(), ctl.engine_write())
                mem = MemoryEngine(ctl.store, obs, ctl.engine(), ctl.engine_write())
                Reviser(ctl.store, obs, ctl.engine(), ctl.engine_write(),
                        extensions=[MemoryHandler(ctl.store, mem, ctl.engine())]).run(limit=10_000)
                ids_ = {o["label"] + o["id"].split("@")[0]: o["id"] for o in w.memory_of("kc").values()}
                ctl_ids = {o["label"] + o["id"].split("@")[0]: o["id"]
                           for o in mem.objects(ctl.engine(), M.ID + "request:kc", M.A).values()}
                self.assertEqual(ids_, ctl_ids)
                # Runtime-only fields differ by design: when the receipt was generated, when each
                # store computed its version, and the store's own id.
                def same(r):
                    out = {k: v for k, v in r.items() if k not in ("generated_at", "times")}
                    out["knowledge_horizon"] = {**r["knowledge_horizon"],
                                                "journal": {**r["knowledge_horizon"]["journal"], "store_id": None}}
                    return out
                picked = [ids_[k] for k in sorted(ids_) if k.startswith(("ChangeRecord", "RoutineVersion", "Feature"))]
                self.assertGreaterEqual(len(picked), 3)
                for vid in picked[:3] + picked[-2:]:
                    a = rc(w, vid)
                    b = receipt(ctl.store, ctl.engine(), vid, M.A, obs=obs, mem=mem, journal=ctl.journal)
                    self.assertEqual(same(a), same(b), vid)
            finally:
                ctl.store.close()
        finally:
            w.close()


class ExclusionAndHorizon(unittest.TestCase):
    def test_an_excluded_day_is_cited_with_its_reason_and_never_traced_into(self):
        w = M.World(M.base(skip={"kitchen-pir": {4}}) + [KC])
        try:
            ref = next(o for o in w.memory_of("kc").values() if o["label"] == "RoutineVersion" and o["stage"] == "reference")
            d4 = feature(w, 4)
            lin = lineage(w.env.store, w.read, ref["id"], M.A)
            self.assertEqual(lin["nodes"][d4["id"]]["roles"], ["excluded"])
            for a in d4["assessment_ids"]:
                self.assertNotIn(a, lin["nodes"])                     # its inputs did not shape the baseline
            r = rc(w, ref["id"])
            ex = {e["id"]: e for e in r["evidence"]["excluded"]}
            self.assertEqual(ex[d4["id"]]["completeness"], "none")
            self.assertTrue(ex[d4["id"]]["reasons"])
        finally:
            w.close()

    def test_evidence_beyond_the_horizon_is_reported_not_hidden(self):
        from unspoken.trace import lineage as LN
        import datetime as dt
        t = lambda h: dt.datetime(2026, 3, 1, h, tzinfo=dt.timezone.utc)
        subject = {"id": "s@1", "label": "Feature", "known_by_utc": t(10), "cutoff_utc": t(10)}
        raw = {"s@1": subject,
               "o@1": {"id": "o@1", "label": "Observation", "recorded_at_utc": t(11), "available_at_utc": t(9)},
               "c@1": {"id": "c@1", "label": "Observation", "recorded_at_utc": t(9), "available_at_utc": t(12)},
               "x@1": {"id": "x@1", "label": "Observation", "recorded_at_utc": t(9), "available_at_utc": t(12)}}
        nodes = {"o@1": {"roles": ["direct_support"]}, "c@1": {"roles": ["direct_support"]},
                 "x@1": {"roles": ["context"]}}
        self.assertEqual(LN._breaches(subject, raw, nodes),
                         [{"id": "o@1", "reason": "recorded_after_known_by"},
                          {"id": "c@1", "reason": "available_after_cutoff"}])


class ReadContractExamples(unittest.TestCase):
    """The generated examples carry the contract's required fields and enum values."""

    def test_examples_follow_the_schema(self):
        import json
        import pathlib
        root = pathlib.Path(__file__).parents[2]
        schema = json.loads((root / "schemas/read-0.3-provisional.schema.json").read_text())["$defs"]
        files = sorted((root / "docs/v2/trace/examples").glob("*.json"))
        self.assertGreaterEqual(len(files), 18)
        kinds = schema["envelope"]["properties"]["kind"]["enum"]
        rec = schema["receipt"]
        fresh = schema["freshness"]["enum"]
        for f in files:
            d = json.loads(f.read_text())
            self.assertEqual(d["contract"], "unspoken.read/0.3-provisional", f.name)
            if d["kind"] == "error":
                self.assertIn(d["error"]["type"], schema["error"]["properties"]["error"]["properties"]["type"]["enum"])
                continue
            self.assertIn(d["kind"], kinds, f.name)
            self.assertIs(d["synthetic"], True, f.name)
            if d["kind"] == "receipt":
                r = d["data"]
                for k in rec["required"]:
                    self.assertIn(k, r, (f.name, k))
                self.assertEqual(("conclusion" in r) + ("historical_conclusion" in r), 1, f.name)
                self.assertIn(r["current_standing"]["fitness"], fresh, f.name)
                self.assertIn(r["reproducibility"], rec["properties"]["reproducibility"]["enum"], f.name)
                self.assertEqual(r["times"]["physical_receipt_time"], "not_recorded")
                # Only a current receipt shows a conclusion.
                self.assertEqual("conclusion" in r, r["current_standing"]["fitness"] == "current", f.name)
            if d["kind"] == "care":
                c = d["data"]
                for part in [c["decision"], *c["cases"].values(), *c["notifications"].values()]:
                    if part is None:
                        continue
                    st = part.get("freshness") or part.get("current_freshness")
                    self.assertIn(st, fresh, f.name)
                    if part.get("freshness") not in (None, "current"):
                        self.assertNotIn("state", part, f.name)
                        self.assertNotIn("action_classes", part, f.name)
                    self.assertEqual(part["policy_status"], "synthetic_development", f.name)
                for n in c["notifications"].values():
                    if "channel" in n:
                        self.assertEqual(n["channel"], "sandbox", f.name)
            if d["kind"] == "memory_objects":
                for o in d["data"].values():
                    st = o.get("freshness") or o.get("current_freshness")
                    self.assertIn(st, fresh, f.name)
                    if o.get("freshness") not in (None, "current"):
                        self.assertNotIn("values", o, f.name)
