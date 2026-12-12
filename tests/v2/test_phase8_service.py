"""Phase 8 backend: product interfaces, application service and HTTP transport.

Everything runs the real engines on the synthetic Phase 8 bundle (the Phase 7 judge household).
Sessions build an in-memory Relate store each (about 9 s), so the classes share as few sessions
as the properties allow. Store files live in temporary directories only.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import _hyp as H
import _inv as I
import _mem as M
from make_phase8_bundle import build
from unspoken.hypothesis import investigation as INV
from test_science_engine import adoption
from test_science_engine import adoption

from unspoken.product import graph as GQ
from unspoken.product import manifest as MF
from unspoken.product import whatif_schemas as WS
from unspoken.service import app as APP
from unspoken.service.bundle import Bundle, BundleError
from unspoken.whatif.branch import KINDS

A, B = M.A, M.B
TMP: Path | None = None
BUNDLE: Path | None = None
FRONTEND_NEEDS = {  # frontend/assets/platform/capabilities.js on v2/frontend-integration (2f7e134)
    "observation_assessment", "coverage", "monitoring_summary", "memory_objects", "baseline_approval", "hypotheses",
    "hypothesis_history", "evidence_requests", "evidence_request_command", "lineage", "receipt", "shared_ancestry",
    "care", "care_case_history", "care_policy", "care_event_command", "version_history", "revision_compare",
    "science_registry", "science_applicability", "inference_check", "what_if", "self_audit", "capability_plan",
    "comparable_episodes", "as_of", "label_audit", "graph_query"}


def setUpModule():
    global TMP, BUNDLE
    TMP = Path(tempfile.mkdtemp(prefix="unspoken-p8-"))
    BUNDLE = TMP / "bundle"
    build(BUNDLE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def change_key(host) -> str:
    keys = host.call(lambda: sorted({n["change_key"] for n in host.store.select(host.engine_grant(), "Hypothesis", [],
                                                                                 scope_ids=None)
                                     if n["scope_id"] == A}))
    assert len(keys) == 1, keys
    return keys[0]


def canon(x) -> str:
    return json.dumps(x, sort_keys=True, default=str)


# ============================================================================ contracts
class Contracts(unittest.TestCase):
    def test_the_manifest_serves_every_frontend_kind_and_all_eighteen_capabilities(self):
        m = MF.manifest(has_registry=True, commands=list(APP.ALL_COMMANDS), mode="ephemeral")
        self.assertEqual(len(m["capabilities"]), 18)
        self.assertTrue(all(c["available"] for c in m["capabilities"]))
        self.assertEqual(FRONTEND_NEEDS - set(m["implemented"]), set())
        self.assertEqual(m["not_implemented"], [])
        self.assertEqual(len({(r["method"], r["path"]) for r in m["routes"].values()}), len(m["routes"]))

    def test_without_a_science_release_the_science_kinds_are_listed_as_not_implemented(self):
        m = MF.manifest(has_registry=False, commands=list(APP.ALL_COMMANDS), mode="ephemeral")
        self.assertEqual({x["kind"] for x in m["not_implemented"]},
                         {"science_registry", "science_applicability", "inference_check"})
        caps = {c["id"]: c["available"] for c in m["capabilities"]}
        self.assertFalse(caps["science_graph"])
        self.assertTrue(caps["observability"])

    def test_one_input_schema_per_whatif_kind_and_roles_are_presentation_only(self):
        s = WS.all_schemas()
        self.assertEqual(set(s), set(KINDS))
        self.assertEqual(len(s), 11)
        for k, sch in s.items():
            self.assertEqual(sch["x-unspoken-role-semantics"], "presentation_only")
            roles = [v.get("x-unspoken-role") for v in sch["properties"]["params"]["properties"].values()]
            self.assertTrue(all(r in WS.ROLES for r in roles if r is not None), k)

    def test_server_validation_refuses_malformed_operations_and_ignores_roles(self):
        ok = [{"kind": "baseline", "params": {}}, {"kind": "horizon_replay", "params": {"seq": 3}},
              {"kind": "modality_ablation", "params": {"modality": "motion"}},
              {"kind": "scoped_removal", "params": {"keys": [["observation", "k1"]]}},
              {"kind": "source_ablation", "params": {"reporter": "carer-1"}},
              {"kind": "substitution", "params": {"key": ["coverage_verification", "cv1"],
                                                  "fields": {"finding": "coverage_confirmed"}}},
              {"kind": "context_variation", "params": {"records": [H.fact("w1", "routine_change")]}},
              {"kind": "additive", "params": {"records": [M.det("kitchen-pir", "home-a", 16, 50, "21:30")]}}]
        for op in ok:
            self.assertEqual(WS.validate(op)[0], op["kind"])
        bad = [({"kind": "horizon_replay", "params": {}}, "operation_schema_violation"),
               ({"kind": "horizon_replay", "params": {"seq": 0}}, "operation_schema_violation"),
               ({"kind": "nope", "params": {}}, "unknown_operation"),
               ({"kind": "source_ablation", "params": {}}, "operation_schema_violation"),
               ({"kind": "substitution", "params": {"key": ["coverage_verification", "cv1"],
                                                    "fields": {"source_key": "x"}}}, "operation_schema_violation"),
               ({"kind": "context_variation", "params": {"records": [M.det("kitchen-pir", "home-a", 16, 51, "21:31")]}},
                "operation_schema_violation"),
               ({"kind": "additive", "params": {"records": [{"entity_type": "observation"}]}},
                "operation_schema_violation"),
               ({"kind": "baseline", "params": {"x": 1}}, "operation_schema_violation")]
        for op, code in bad:
            with self.assertRaises(WS.InvalidOperation) as cm:
                WS.validate(op)
            self.assertEqual(cm.exception.code, code, op)

    def test_a_bundle_with_a_changed_file_is_refused(self):
        d = TMP / "tampered"
        shutil.copytree(BUNDLE, d)
        try:
            Bundle(d)
            with (d / "household.records.jsonl").open("a") as f:
                f.write("\n")
            with self.assertRaises(BundleError):
                Bundle(d)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_contract_negotiation(self):
        from unspoken.product import versions as V
        self.assertTrue(V.accepts(None)[0])
        self.assertTrue(V.accepts("unspoken.read/0.3-provisional, unspoken.product/0.1")[0])
        self.assertTrue(V.accepts("unspoken.read/0.9")[0])                 # minor: additive, served
        self.assertFalse(V.accepts("unspoken.read/1.0")[0])               # major: refused
        self.assertTrue(V.accepts("something.else/4")[0])                 # no served family named


class GraphWithholding(unittest.TestCase):
    """Another household's versions are never named or counted, and cannot be inferred from the
    limits either: a walk gives exactly the result it would give if those cross-household edges
    did not exist (no store needed: a stub with the store's read semantics, AccessDenied for the
    other household). History: P8M12 (withheld count zeroed) survived the first mutation run and
    was then caught by this class's first version, which asserted the count; the Phase 8 graph
    privacy review then removed the count itself, and this class asserted its absence.
    Gate 3 (G3-08, engine correction fae6a2b, carried here): the engine now has one category for
    ends the caller cannot read, whether foreign or nonexistent, so the graph reports that one
    count and marks the result incomplete. This class now asserts that a foreign end and a
    nonexistent end give byte-identical results, and that limits are unaffected by either."""

    class Stub:
        NODES = {"a1": {"label": "Hypothesis", "version": 1, "scope": "A"},
                 "a2": {"label": "Observation", "version": 1, "scope": "A"},
                 "a3": {"label": "Observation", "version": 1, "scope": "A"},
                 "0b": {"label": "Observation", "version": 1, "scope": "B"},    # sorts before a2
                 "0c": {"label": "Observation", "version": 1, "scope": "B"}}

        def __init__(self, edges):
            self.EDGES = edges

        def get(self, grant, ids, *, scope_ids):
            from unspoken.governance.gateway import AccessDenied
            if any(self.NODES[i]["scope"] not in scope_ids for i in ids if i in self.NODES):
                raise AccessDenied("scope_not_granted", "other household")
            return {i: dict(self.NODES[i]) for i in ids if i in self.NODES}

        def get_in_scope(self, grant, ids, scope_id):
            return {i: dict(self.NODES[i]) for i in ids if i in self.NODES and self.NODES[i]["scope"] == scope_id}

        def edges_from(self, grant, ids, types, *, scope_ids):
            self.get(grant, list(ids), scope_ids=scope_ids)
            return [(s_, d_) for s_, d_ in self.EDGES if s_ in ids]

        def edges_to(self, grant, ids, types, *, scope_ids):
            self.get(grant, list(ids), scope_ids=scope_ids)
            return [(s_, d_) for s_, d_ in self.EDGES if d_ in ids]

    OWN = [("a1", "a2"), ("a2", "a3")]
    FOREIGN = [("a1", "0b"), ("a2", "0c"), ("0b", "a3")]

    def walk(self, edges, **kw):
        return GQ.expand(self.Stub(edges), None, "a1", "A", "DEPENDS_ON", **kw)

    MISSING = [("a1", "0x"), ("a2", "0y"), ("0x", "a3")]        # same shape, ends that do not exist

    def test_foreign_and_nonexistent_ends_are_one_category(self):
        foreign, missing = self.walk(self.OWN + self.FOREIGN), self.walk(self.OWN + self.MISSING)
        self.assertEqual([n["id"] for n in foreign["nodes"]], ["a1", "a2", "a3"])
        self.assertEqual(canon(foreign), canon(missing))
        for leak in ("0b", "0c", "withheld"):
            self.assertNotIn(leak, canon(foreign))
        # honest: the result says something was not available, not what or why
        self.assertEqual((foreign["inputs_not_available_to_caller"], foreign["complete"]), (2, False))
        own = self.walk(self.OWN)
        self.assertEqual((own["inputs_not_available_to_caller"], own["complete"]), (0, True))
        self.assertEqual((foreign["nodes"], foreign["edges"], foreign["truncated"]),
                         (own["nodes"], own["edges"], own["truncated"]))

    def test_limits_cannot_reveal_other_households_edges(self):
        # fan-out 1: the foreign edge sorts first and must not take the slot or mark "fanout"
        f, m, o = (self.walk(self.OWN + x, fanout=1) for x in (self.FOREIGN, self.MISSING, []))
        self.assertEqual(canon(f), canon(m))
        self.assertEqual((f["nodes"], f["edges"], f["truncated"]), (o["nodes"], o["edges"], o["truncated"]))
        # depth 1: an unreadable end just past the limit is neither counted nor marked "depth"
        below = lambda end: self.walk([("a1", "a2"), ("a2", end)], depth=1)
        self.assertEqual(canon(below("0c")), canon(below("0y")))
        self.assertEqual(below("0c"), self.walk([("a1", "a2")], depth=1))
        # depth 1 with an unreadable end inside the limit: counted (and identical for both kinds),
        # while the probe past the limit still adds nothing (P8M19 survived until this case existed)
        inside = lambda end: self.walk(self.OWN + [("a1", end), ("a2", "0c")], depth=1)
        self.assertEqual(canon(inside("0b")), canon(inside("0x")))
        self.assertEqual((inside("0b")["inputs_not_available_to_caller"], inside("0b")["complete"],
                          inside("0b")["truncated"]), (1, False, ["depth"]))
        # reverse walks (dependants) follow the same rule
        dep = lambda extra: GQ.dependants(self.Stub(self.OWN + extra), None, "a3", "A")
        self.assertEqual(canon(dep(self.FOREIGN)), canon(dep(self.MISSING)))

    def test_a_requested_id_of_another_household_is_answered_as_missing(self):
        answers = []
        for i in ("0b", "zz"):
            with self.assertRaises(LookupError) as cm:
                GQ.expand(self.Stub(self.OWN), None, i, "A", "DEPENDS_ON")
            answers.append(str(cm.exception).replace(i, "<id>"))
        self.assertEqual(answers[0], answers[1])


# ============================================================================ service (one session)
class ServiceReads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)
        cls.tok = cls.svc.create_session()["data"]["token"]
        cls.host = cls.svc.sessions[cls.tok].host
        cls.ck = change_key(cls.host)

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def as_(self, actor):
        self.svc.select_actor(self.tok, actor)

    def test_reads_equal_the_direct_engine_call_and_carry_provenance(self):
        self.as_("clin-1")
        v = self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})
        h = self.host
        direct = h.call(lambda: h.rt.hyp.read(h.read_grant(self.svc.bundle.actors["clin-1"], A), self.ck, A))
        self.assertEqual(canon(v["data"]), canon(direct))
        self.assertEqual(v["contract"], "unspoken.read/0.3-provisional")
        self.assertTrue(v["synthetic"])
        p = v["provenance"]
        for k in ("api", "read", "ingest", "phase7", "receipt", "graph_schema", "science_release", "engine",
                  "fixture"):
            self.assertIn(k, p)
        self.assertEqual(p["science_release"]["release"], "synthetic-sci-s9")

    def test_no_actor_no_read_and_an_actor_never_reaches_another_household(self):
        self.as_("carer-b")
        with self.assertRaises(APP.Refused) as cm:
            self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})
        self.assertEqual(cm.exception.code, "scope_not_granted")
        self.as_("carer-1")
        with self.assertRaises(APP.Refused):
            self.svc.read(self.tok, "hypotheses", {"scope": B, "change_key": self.ck})

    def test_the_label_partition_is_reachable_only_as_the_offline_scorer(self):
        self.as_("scorer-1")
        out = self.svc.read(self.tok, "label_audit", {"scope": A})
        self.assertEqual(out["kind"], "label_audit")
        for actor in ("clin-1", "carer-1", "researcher-1"):
            self.as_(actor)
            with self.assertRaises(APP.Refused) as cm:
                self.svc.read(self.tok, "label_audit", {"scope": A})
            self.assertIn(cm.exception.code, ("label_partition", "record_kind_not_granted"), actor)

    def test_science_reads_use_the_household_modalities_not_the_clients(self):
        self.as_("researcher-1")
        out = self.svc.read(self.tok, "science_applicability", {"scope": A, "scenario": "S9", "property": "presence",
                                                                "modalities": "radar"})
        self.assertEqual(out["data"]["modalities"], ["motion_pir"])
        claims = self.svc.read(self.tok, "science_registry", {"scope": A, "query": "claims", "scenario": "S9"})
        self.assertEqual(claims["data"]["release"]["release"], "synthetic-sci-s9")
        self.assertTrue(claims["data"]["result"])

    def test_a_retracted_boundary_is_served_as_history_not_as_a_restriction(self):
        """Gate 3 G3-09 (fae6a2b) through ProductAPI and HTTP: the registry read reports a retracted
        product constraint as `retracted`, not `enforced`, and the inference check no longer blocks
        on it. The engine decides; the service only carries its answer."""
        from test_science_engine import RetractionSemantics as RS
        self.as_("researcher-1")
        reg = self.host.call(lambda: RS.release([("S9", "retract")]))    # opened on the store's owner thread
        self.addCleanup(lambda: self.host.call(reg.close))
        live = self.svc.read(self.tok, "science_registry", {"scope": A, "query": "boundaries", "scenario": "S9", "modality": "motion_pir"})
        cur = [b for b in live["data"]["result"] if b.get("boundary_kind") == "product_constraint"]
        self.assertTrue(cur and all(b["enforced"] and not b["retracted"] for b in cur))
        old, self.host.product.registry = self.host.product.registry, reg
        self.addCleanup(setattr, self.host.product, "registry", old)
        out = self.svc.read(self.tok, "science_registry", {"scope": A, "query": "boundaries", "scenario": "S9", "modality": "motion_pir"})
        pcs = [b for b in out["data"]["result"] if b.get("boundary_kind") == "product_constraint"]
        self.assertTrue(pcs)
        self.assertTrue(all(b["retracted"] and not b["enforced"] for b in pcs))
        self.assertTrue(all(b["review_status"] == "RETRACTED_OR_SUPERSEDED" for b in pcs))
        chk = self.svc.read(self.tok, "inference_check", {"scope": A, "property": "activity",
                                                         "promotion": "diagnosis", "modalities": "motion"})
        self.assertTrue(chk["data"]["result"]["allowed"])

    def test_whatif_runs_isolated_and_refuses_invalid_and_foreign_operations(self):
        self.as_("carer-1")
        before = self.host.call(lambda: len(self.host.journal))
        rep = self.svc.post(self.tok, "what_if", {"scope": A, "operation": {"kind": "baseline", "params": {}}})
        self.assertEqual((rep["status"], rep["data"]["status"]), ("hypothetical_result", "reported"))
        self.assertTrue(all(rep["data"]["isolation"].values()))
        bad = self.svc.post(self.tok, "what_if", {"scope": A, "operation": {"kind": "horizon_replay", "params": {}}})
        self.assertEqual((bad["status"], bad["data"]["reason"]), ("refusal", "operation_schema_violation"))
        self.assertEqual(self.host.call(lambda: len(self.host.journal)), before)

    def test_typed_graph_queries(self):
        self.as_("clin-1")
        v = self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})["data"]
        hid = v["hypotheses"][0]["id"]
        lin = self.svc.post(self.tok, "graph:lineage", {"scope": A, "version_id": hid})["data"]
        self.assertEqual(lin["subject"], hid)
        self.assertTrue(lin["nodes"] and lin["edges"])
        ids_ = {n["id"] for n in lin["nodes"]}
        self.assertTrue(all(e["from"] in ids_ and e["to"] in ids_ for e in lin["edges"]))
        engine = self.host.call(lambda: __import__("unspoken.trace.lineage", fromlist=["x"]).lineage(
            self.host.store, self.host.read_grant(self.svc.bundle.actors["clin-1"], A), hid, A))
        self.assertEqual(ids_, set(engine["nodes"]))
        self.assertEqual(lin["inputs_not_available_to_caller"], engine["inputs_not_available_to_caller"])
        self.assertEqual(lin["complete"], engine["inputs_not_available_to_caller"] == 0)
        hist = self.svc.post(self.tok, "graph:version_history", {"scope": A, "version_id": hid})["data"]
        self.assertIn(hid, [n["id"] for n in hist["versions"]])
        dep = self.svc.post(self.tok, "graph:dependants", {"scope": A, "version_id": v["hypotheses"][0]["change_id"], "depth": 2})
        self.assertEqual(dep["data"]["limits"]["depth"], 2)
        self.assertIn("complete", dep["data"])
        with self.assertRaises(APP.BadRequest):
            self.svc.post(self.tok, "graph:dependants", {"scope": A, "version_id": hid, "depth": 99})
        with self.assertRaises(APP.BadRequest):
            self.svc.post(self.tok, "graph:expand", {"scope": A, "version_id": hid, "rel": "MATCH"})
        self.as_("carer-b")
        with self.assertRaises(APP.Refused):
            self.svc.post(self.tok, "graph:lineage", {"scope": A, "version_id": hid})

    def test_another_households_id_is_indistinguishable_from_a_missing_one(self):
        """A version of home A, asked for by home B's caregiver in home B, gets exactly the answer a
        nonexistent id gets: no existence, no count, no other status or message."""
        self.as_("clin-1")
        hid = self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})["data"]["hypotheses"][0]["id"]
        missing = hid.rsplit(":", 1)[0] + ":ffffffffffffffffffffffffffffffff@1"
        self.as_("carer-b")

        def answer(call):
            try:
                call()
            except APP.ServiceError as e:
                return type(e).__name__, e.status, e.code, e.message, e.extra
            return "answered"
        posts = [("graph:lineage", {}), ("graph:expand", {"rel": "DEPENDS_ON"}), ("graph:dependants", {}),
                 ("graph:version_history", {}), ("graph:scientific_context", {}), ("graph:observability_path", {})]
        for op, extra in posts:
            got = [answer(lambda v=v: self.svc.post(self.tok, op, {"scope": B, "version_id": v, **extra}))
                   for v in (hid, missing)]
            self.assertEqual(got[0], got[1], op)
            self.assertEqual(got[0][:3], ("NotFound", 404, "not_found_in_scope"), op)
        got = [answer(lambda v=v: self.svc.post(self.tok, "graph:revision_compare",
                                                {"scope": B, "version_a": v, "version_b": v}))
               for v in (hid, missing)]
        self.assertEqual(got[0], got[1], "revision_compare")
        self.assertEqual(got[0][:3], ("NotFound", 404, "not_found_in_scope"), "revision_compare")
        other = [("graph:historical_compare", lambda v: {"version_id": v, "as_of_a": "2026-03-10T00:00:00Z",
                                                          "as_of_b": "2026-03-18T00:00:00Z"}),
                 ("graph:shared_ancestry", lambda v: {"version_ids": [v, v]})]
        for op, body in other:
            got = [answer(lambda v=v: self.svc.post(self.tok, op, {"scope": B, **body(v)})) for v in (hid, missing)]
            self.assertEqual(got[0], got[1], op)
            self.assertEqual(got[0][:3], ("NotFound", 404, "not_found_in_scope"), op)
        for kind in ("lineage", "receipt", "explain"):
            got = [answer(lambda v=v: self.svc.read(self.tok, kind, {"scope": B, "version_id": v}))
                   for v in (hid, missing)]
            self.assertEqual(got[0], got[1], kind)
            self.assertEqual(got[0][:3], ("NotFound", 404, "not_found_in_scope"), kind)


# ============================================================================ capability availability (R34)
class CapabilityAvailability(unittest.TestCase):
    """Implemented, authorized, prerequisites and eligible are four separate answers, each from the
    mechanism that really decides it (manifest, gateway grant, engine authority, household records)."""

    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)
        cls.tok = cls.svc.create_session()["data"]["token"]
        cls.host = cls.svc.sessions[cls.tok].host
        cls.ck = change_key(cls.host)

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def avail(self, actor, scope=A, at=None):
        self.svc.select_actor(self.tok, actor)
        return self.svc.capability_availability(self.tok, scope, at)["data"]

    def test_the_four_answers_are_separate(self):
        inv = self.avail("analyst-1")["kinds"]["investigation_execute"]
        # authorized by the engine's journalled grant, but nothing to investigate yet
        self.assertEqual((inv["implemented"], inv["authorized"], inv["operations_held"]),
                         (True, True, ["run_investigation"]))
        self.assertEqual((inv["prerequisites"]["status"], inv["eligible"]), ("unmet", False))
        other = self.avail("carer-1")["kinds"]["investigation_execute"]
        self.assertEqual((other["implemented"], other["authorized"], other["eligible"]), (True, False, False))
        # not authorized: the household's records are not consulted, so nothing about them is said
        self.assertEqual(other["prerequisites"], {"status": "not_evaluated"})
        appr = self.avail("clin-1")["kinds"]["baseline_approval"]
        self.assertEqual((appr["authorized"], appr["operations_held"]), (True, ["approve_baseline"]))

    def test_read_authorization_matches_the_real_reads(self):
        for actor in ("carer-1", "ops-1", "scorer-1"):
            kinds = self.avail(actor)["kinds"]
            for kind in ("hypotheses", "coverage", "label_audit"):
                try:
                    self.svc.read(self.tok, kind, {"scope": A, "change_key": self.ck})
                    refused = False
                except APP.Refused:
                    refused = True
                except APP.ServiceError:
                    refused = False                       # a missing parameter is not a refusal
                self.assertEqual(kinds[kind]["authorized"], not refused, (actor, kind))

    def test_command_authorization_is_the_engines(self):
        from unspoken.care import authority as AU
        from unspoken.service import availability as AV
        d = self.avail("analyst-1")
        at = dt.datetime.fromisoformat(d["evaluated_at"])
        grants = self.host.call(lambda: self.host.store.select(self.host.engine_grant(), "ConsentGrant", [],
                                                               scope_ids=[A]))
        for actor in ("analyst-1", "clin-1", "carer-3", "ops-1", "researcher-1"):
            kinds = self.avail(actor)["kinds"]
            for kind, ops in AV.COMMAND_OPERATIONS.items():
                held = [op for op in ops if AU.authorise(grants, actor_id=actor, operation=op, scope_id=A,
                                                         at=at, known_at=at)[0] is not None]
                self.assertEqual(kinds[kind]["authorized"], bool(held), (actor, kind))
        self.assertEqual(d["evaluated_at_basis"], "household_latest_record")

    def test_time_matters_and_is_reported(self):
        early = self.avail("analyst-1", at="2026-02-15T00:00:00Z")      # before the grant was recorded
        self.assertEqual(early["evaluated_at_basis"], "caller")
        self.assertFalse(early["kinds"]["investigation_execute"]["authorized"])
        self.assertTrue(self.avail("analyst-1")["kinds"]["investigation_execute"]["authorized"])

    def test_another_household_is_refused_and_nothing_changes(self):
        before = self.host.call(lambda: len(self.host.journal))
        for scope in (B, "synthetic:mem1:household:does-not-exist"):
            with self.assertRaises(APP.Refused) as cm:
                self.avail("carer-1", scope=scope)
            self.assertEqual(cm.exception.code, "scope_not_granted")
        caps = self.avail("carer-1")["capabilities"]
        self.assertEqual(len(caps), 18)
        self.assertTrue(all(set(c) >= {"implemented", "authorized", "eligible", "eligible_parts"} for c in caps))
        self.assertEqual(self.host.call(lambda: len(self.host.journal)), before)


# ============================================================================ revision states (R35)
class RevisionStates(unittest.TestCase):
    """All six states, produced by the engine's own mechanisms (journal, ingest, queue, Reviser);
    the service only reads them. Each step names the engine call that produced the state."""

    def test_the_six_states_follow_the_engine(self):
        from unspoken.store.base import MAX_ATTEMPTS
        from unspoken.store.ingest import catch_up
        svc = APP.Service(BUNDLE)
        try:
            tok = svc.create_session()["data"]["token"]
            h = svc.sessions[tok].host
            ing = lambda: h.rt.ingestor
            rec = H.fact("p8-rs1", "routine_change", by="carer-1", at=17, hhmm="20:10")

            def crash_between_journal_and_store():
                real = h.store.apply
                h.store.apply = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("simulated crash"))
                try:
                    ing().offer(rec)
                except RuntimeError:
                    pass
                finally:
                    h.store.apply = real
                return len(h.journal)
            seq = h.call(crash_between_journal_and_store)
            st = h.call(lambda: h.revision_of(seq))
            self.assertEqual((st["state"], st["note"]), ("accepted", "journalled_not_yet_applied"))

            # recovery: the engine's catch_up applies the journalled entry; its changes are queued
            h.call(lambda: catch_up(h.store, h.journal, ing()._grant))
            st = h.call(lambda: h.revision_of(seq))
            self.assertEqual(st["state"], "pending")
            self.assertGreater(st["changes"], 0)
            mine = lambda: [r for r in h.store.queue(h.engine_grant()) if r["id"].startswith(f"chg:{seq:010d}:")]

            def fail_mine_once():
                w = h.rt.write
                claimed = h.store.queue_claim(w, "p8-test", limit=10_000)
                out = []
                for r in claimed:
                    if r["id"].startswith(f"chg:{seq:010d}:"):
                        out.append(h.store.queue_fail(w, r["id"], "simulated_failure"))
                    else:
                        h.store.queue_fail(w, r["id"], "not_this_test")
                return out
            self.assertTrue(all(x == "pending" for x in h.call(fail_mine_once)))
            st = h.call(lambda: h.revision_of(seq))
            self.assertEqual(st["state"], "retryable")
            for _ in range(MAX_ATTEMPTS):
                if h.call(lambda: all(r["status"] == "failed" for r in mine())):
                    break
                h.call(fail_mine_once)
            st = h.call(lambda: h.revision_of(seq))
            self.assertEqual(st["state"], "failed")
            self.assertTrue(st["parked"])
            self.assertEqual(sorted(st["parked"]), sorted(r["id"] for r in h.call(mine)))

            # completed, then superseded by an accepted correction of the same logical record
            rec2 = H.fact("p8-rs2", "routine_change", by="carer-1", at=17, hhmm="20:20")
            o2 = h.call(lambda: ing().offer(rec2))
            self.assertEqual(h.call(lambda: h.revision_of(o2.seq))["state"], "pending")
            h.call(h.drain)
            st2 = h.call(lambda: h.revision_of(o2.seq))
            self.assertEqual(st2["state"], "completed")
            self.assertEqual((st2["logical_id"], st2["version"]), (o2.logical_id, o2.version))
            o3 = h.call(lambda: ing().correct({**rec2, "value_text": "corrected", "supersedes_version": o2.version}))
            self.assertEqual(o3.outcome, "corrected")
            h.call(h.drain)
            st2 = h.call(lambda: h.revision_of(o2.seq))
            self.assertEqual((st2["state"], st2["note"]), ("superseded", f"superseded_by_version:{o3.version}"))
            self.assertEqual(h.call(lambda: h.revision_of(o3.seq))["state"], "completed")
            # the parked changes stay failed (a later success never hides them)
            self.assertEqual(h.call(lambda: h.revision_of(seq))["state"], "failed")
        finally:
            svc.close()


# ============================================================================ crash recovery (R38)
class CrashRecovery(unittest.TestCase):
    """Real process kills (SIGKILL) of a persistent service at three points, then a restart on the
    same files. Recovery uses only the engine's durable state (journal, store, queue) and the
    two-phase command log. Checks idempotency, recovery, queue integrity and withholding."""

    CMD = {"command_id": "cmd-p8-crash-0001", "kind": "context_report"}

    def kill_at(self, point: str) -> Path:
        import os
        import signal
        import subprocess
        import sys
        d = TMP / f"crash-{point}"
        shutil.rmtree(d, ignore_errors=True)
        body = {**self.CMD, "_actor": "carer-1",
                "record": H.fact("p8-crash", "routine_change", by="carer-1", at=17, hhmm="21:00")}
        env = {**os.environ, "PYTHONPATH": str(Path(APP.__file__).resolve().parents[2])}
        child = subprocess.Popen([sys.executable, str(Path(__file__).with_name("p8_crash_child.py")), str(BUNDLE),
                                  str(d), point, json.dumps(body)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 text=True, env=env, cwd=str(Path(__file__).parent))
        reached = threading.Event()

        def watch():
            for line in child.stdout:
                if line.strip() == "CRASH_POINT_REACHED":
                    reached.set()
                    return
        threading.Thread(target=watch, daemon=True).start()
        try:
            self.assertTrue(reached.wait(600), f"the child never reached {point}")
        finally:
            child.send_signal(signal.SIGKILL)
            child.wait(60)
            child.stdout.close()
        self.assertEqual(child.returncode, -signal.SIGKILL)
        return d

    def restart_and_resend(self, d: Path, *, replayed: bool, intent_left: bool = True):
        svc = APP.Service(BUNDLE, mode="persistent", data_dir=d)
        try:
            rec = svc.recovery
            # a kill before the done row leaves an intent, resolved from the journal; a kill during a
            # later revision finds the command already recorded, so nothing is left to resolve
            self.assertEqual(rec["intents_resolved"], [self.CMD["command_id"]] if intent_left else [])
            self.assertEqual(rec["intents_abandoned"], [])
            self.assertEqual(rec["journal_entries_replayed"] >= 1, replayed)
            h = svc.shared
            n = h.call(lambda: len(h.journal))
            tok = svc.create_session()["data"]["token"]
            svc.select_actor(tok, "carer-1")
            body = {**self.CMD, "record": H.fact("p8-crash", "routine_change", by="carer-1", at=17, hhmm="21:00")}
            out = svc.command(tok, body, wait_ms=10_000)["data"]
            self.assertTrue(out["repeated_request"])
            self.assertEqual(out["outcome"], "accepted")
            self.assertEqual(h.call(lambda: len(h.journal)), n)          # executed exactly once
            entry = h.call(lambda: h.journal.entry(out["journal_seq"]))
            self.assertEqual((entry.outcome, entry.logical_id), ("accepted", out["revision_detail"]["logical_id"]))
            self.assertEqual(out["revision"], "completed")
            q = h.call(h.queue_metrics)["by_status"]
            self.assertEqual((q["pending"], q["in_flight"], q["failed"]), (0, 0, 0))
            ids_ = h.call(lambda: [r["id"] for r in h.store.queue(h.engine_grant())])
            self.assertEqual(len(ids_), len(set(ids_)))                    # no change duplicated
            self.assertTrue(svc.ready()["ready"])
            return rec
        finally:
            svc.close()

    def test_killed_after_the_journal_append_before_the_store_write(self):
        d = self.kill_at("after_journal")
        self.restart_and_resend(d, replayed=True)

    def test_killed_after_the_engine_before_the_command_log_row(self):
        d = self.kill_at("before_command_done")
        self.restart_and_resend(d, replayed=False)

    def test_killed_during_a_revision(self):
        from unspoken.service.host import StoreHost
        d = self.kill_at("during_revision")
        # inspect before any drain: the claimed change is back to pending and reads withhold values
        h = StoreHost(Bundle(BUNDLE), name="household", directory=d, drain_on_open=False)
        try:
            self.assertGreater(h.recovery["in_flight_changes_requeued"], 0)
            q = h.call(h.queue_metrics)["by_status"]
            self.assertEqual(q["in_flight"], 0)
            self.assertGreater(q["pending"], 0)
            clin = Bundle(BUNDLE).actors["clin-1"]
            ck = change_key(h)
            view = h.call(lambda: h.product.read("hypotheses", h.read_grant(clin, A), ck, A))
            self.assertIn("pending_revision", json.dumps(view))
        finally:
            h.close()
        rec = self.restart_and_resend(d, replayed=False, intent_left=False)
        # the inspection open above already put the claimed change back to pending; this open drains it
        self.assertEqual(rec["in_flight_changes_requeued"], 0)
        self.assertGreater(rec["changes_drained_on_open"], 0)


# ============================================================================ commands (own session)
class Commands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)
        cls.tok = cls.svc.create_session()["data"]["token"]
        cls.host = cls.svc.sessions[cls.tok].host
        cls.ck = change_key(cls.host)

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def cmd(self, actor, cid, kind, record=None, **kw):
        self.svc.select_actor(self.tok, actor)
        body = {"command_id": cid, "kind": kind, **({"record": record} if record is not None else {}), **kw}
        return self.svc.command(self.tok, body, wait_ms=10_000)

    def test_a_journalled_command_revises_and_is_idempotent(self):
        rec = H.fact("p8-r1", "routine_change", by="carer-1", at=17, hhmm="20:00")
        n0 = self.host.call(lambda: len(self.host.journal))
        out = self.cmd("carer-1", "cmd-p8-0001", "context_report", rec)["data"]
        self.assertEqual(out["outcome"], "accepted")
        self.assertEqual(out["revision"], "completed")
        self.assertGreater(out["revision_detail"]["changes"], 0)
        again = self.cmd("carer-1", "cmd-p8-0001", "context_report", rec)["data"]
        self.assertTrue(again["repeated_request"])
        self.assertEqual(again["journal_seq"], out["journal_seq"])
        self.assertEqual(self.host.call(lambda: len(self.host.journal)), n0 + 1)
        with self.assertRaises(APP.Conflict):
            self.cmd("carer-1", "cmd-p8-0001", "context_report", {**rec, "value_text": "other"})
        st = self.svc.command_status(self.tok, "cmd-p8-0001")["data"]
        self.assertEqual((st["outcome"], st["revision"]), ("accepted", "completed"))

    def test_a_record_naming_another_actor_or_household_is_refused_before_the_engine(self):
        n0 = self.host.call(lambda: len(self.host.journal))
        with self.assertRaises(APP.Refused) as cm:
            self.cmd("carer-1", "cmd-p8-0002", "context_report", H.fact("p8-r2", "routine_change", by="carer-2"))
        self.assertEqual(cm.exception.code, "record_actor_is_not_the_session_actor")
        with self.assertRaises(APP.Refused):
            self.cmd("carer-b", "cmd-p8-0003", "context_report",
                     H.fact("p8-r3", "routine_change", by="carer-b", home="home-a"))
        with self.assertRaises(APP.Invalid):
            self.cmd("carer-1", "cmd-p8-0004", "care_event_command", H.fact("p8-r4", "routine_change"))
        self.assertEqual(self.host.call(lambda: len(self.host.journal)), n0)

    def test_an_ingest_refusal_is_a_422_with_the_ingest_code_and_is_recorded(self):
        rec = H.fact("p8-r5", "routine_change", by="carer-1")
        rec.pop("predicate")
        with self.assertRaises(APP.Invalid) as cm:
            self.cmd("carer-1", "cmd-p8-0005", "context_report", rec)
        self.assertEqual(cm.exception.code, "record_rejected")
        self.assertTrue(cm.exception.extra["refusal"])
        st = self.svc.command_status(self.tok, "cmd-p8-0005")["data"]
        self.assertEqual(st["outcome"], "rejected")

    def test_science_adoption_is_a_governed_journalled_command(self):
        reg_hash = self.svc.bundle.science_release()["registry_hash"]
        self.svc.select_actor(self.tok, "clin-1")
        before = self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})["data"]
        with self.assertRaises(APP.Refused):         # the record names sci-1, the session actor is clin-1
            self.cmd("clin-1", "cmd-p8-0006", "science_adoption", adoption(reg_hash))
        out = self.cmd("sci-1", "cmd-p8-0007", "science_adoption", adoption(reg_hash))["data"]
        self.assertEqual((out["outcome"], out["revision"]), ("accepted", "completed"))
        self.svc.select_actor(self.tok, "clin-1")
        after = self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})["data"]
        self.assertNotEqual(canon(before["hypotheses"]), canon(after["hypotheses"]))
        self.assertTrue(any(x.get("science_context") for x in after["hypotheses"]))

    def test_requeue_is_explicit_and_scoped(self):
        out = self.cmd("ops-1", "cmd-p8-0008", "requeue_change", change_id="chg:0000000001:0", reason="test")["data"]
        self.assertEqual(out["outcome"], "refused")
        self.assertTrue(out["reason"].startswith(("not_parked", "unknown_change")))

    def test_privacy_commands_need_the_households_resident(self):
        with self.assertRaises(APP.Refused):
            self.cmd("carer-1", "cmd-p8-0009", "withdraw_consent", scope=A)


class Privacy(unittest.TestCase):
    """Withdrawal through the service: later reads of that household are refused (own session)."""

    def test_withdrawal_stops_reads_and_whatif(self):
        svc = APP.Service(BUNDLE)
        try:
            tok = svc.create_session()["data"]["token"]
            ck = change_key(svc.sessions[tok].host)
            svc.select_actor(tok, "resident-a")
            out = svc.command(tok, {"command_id": "cmd-p8-priv-1", "kind": "withdraw_consent", "scope": A})["data"]
            self.assertEqual(out["outcome"], "applied")
            for actor in ("clin-1", "carer-1"):
                svc.select_actor(tok, actor)
                with self.assertRaises(APP.Refused) as cm:
                    svc.read(tok, "hypotheses", {"scope": A, "change_key": ck})
                self.assertEqual(cm.exception.code, "consent_withdrawn")
            svc.select_actor(tok, "carer-1")
            with self.assertRaises(APP.Refused) as cm:     # the gateway refuses the grant itself
                svc.post(tok, "what_if", {"scope": A, "operation": {"kind": "baseline", "params": {}}})
            self.assertEqual(cm.exception.code, "consent_withdrawn")
        finally:
            svc.close()


# ============================================================================ sessions and modes
class Sessions(unittest.TestCase):
    def test_ttl_is_an_idle_timeout(self):
        clock = [1000.0]
        svc = APP.Service(BUNDLE, ttl_seconds=60, max_sessions=2, now=lambda: clock[0])
        try:
            active = svc.create_session()["data"]["token"]
            idle = svc.create_session()["data"]["token"]
            for _ in range(4):                       # used every 40 s for 160 s: never expires
                clock[0] += 40
                svc.session(active)
            self.assertIn(active, svc.sessions)
            self.assertNotIn(idle, svc.sessions)     # unused for 160 s: expired and its slot freed
            svc.create_session()                     # capacity is available again
            clock[0] += 61
            with self.assertRaises(APP.SessionInvalid):
                svc.session(active)                  # idle longer than the TTL: expired
        finally:
            svc.close()

    def test_expiry_reset_isolation_and_capacity(self):
        clock = [1000.0]
        svc = APP.Service(BUNDLE, ttl_seconds=60, max_sessions=2, now=lambda: clock[0])
        try:
            t1 = svc.create_session()["data"]["token"]
            t2 = svc.create_session()["data"]["token"]
            with self.assertRaises(APP.Unavailable):
                svc.create_session()
            h1, h2 = svc.sessions[t1].host, svc.sessions[t2].host
            self.assertIsNot(h1, h2)
            svc.select_actor(t1, "carer-1")
            svc.command(t1, {"command_id": "cmd-p8-iso-1", "kind": "context_report",
                             "record": H.fact("p8-iso", "routine_change", by="carer-1")})
            n1, n2 = h1.call(lambda: len(h1.journal)), h2.call(lambda: len(h2.journal))
            self.assertEqual(n1, n2 + 1)                              # the other session's store is untouched
            with self.assertRaises(APP.NotFound):
                svc.command_status(t2, "cmd-p8-iso-1")                 # and so is its command log
            svc.reset(t1)
            h1b = svc.sessions[t1].host
            self.assertEqual(h1b.call(lambda: len(h1b.journal)), n2)
            self.assertIsNone(svc.sessions[t1].actor)
            clock[0] += 61
            with self.assertRaises(APP.SessionInvalid):
                svc.session(t1)
            self.assertEqual(svc.sessions, {})
        finally:
            svc.close()

    def test_persistent_store_outlives_sessions_and_the_process(self):
        data = TMP / "persistent"
        svc = APP.Service(BUNDLE, mode="persistent", data_dir=data)
        try:
            tok = svc.create_session()["data"]["token"]
            with self.assertRaises(APP.Refused):
                svc.reset(tok)
            svc.select_actor(tok, "carer-1")
            out = svc.command(tok, {"command_id": "cmd-p8-per-1", "kind": "context_report",
                                    "record": H.fact("p8-per", "routine_change", by="carer-1")})["data"]
            n = svc.shared.call(lambda: len(svc.shared.journal))
        finally:
            svc.close()
        svc = APP.Service(BUNDLE, mode="persistent", data_dir=data)
        try:
            self.assertTrue(svc.shared.reopened)
            self.assertEqual(svc.shared.call(lambda: len(svc.shared.journal)), n)
            tok = svc.create_session()["data"]["token"]
            st = svc.command_status(tok, "cmd-p8-per-1")["data"]
            self.assertEqual((st["outcome"], st["journal_seq"]), ("accepted", out["journal_seq"]))
            svc.select_actor(tok, "carer-1")
            again = svc.command(tok, {"command_id": "cmd-p8-per-1", "kind": "context_report",
                                      "record": H.fact("p8-per", "routine_change", by="carer-1")})["data"]
            self.assertTrue(again["repeated_request"])
            self.assertEqual(svc.shared.call(lambda: len(svc.shared.journal)), n)
            self.assertTrue(svc.ready()["ready"])
        finally:
            svc.close()


# ============================================================================ D-03: what the engine did with a request
class RequestEffect(unittest.TestCase):
    """A request event the ingestor accepts can still be refused by the engine. The command must
    say so: `request_not_opened` with the engine's own refusal code, never a bare `completed`."""

    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)
        cls.tok = cls.svc.create_session()["data"]["token"]
        cls.h = cls.svc.sessions[cls.tok].host
        cls.ck = change_key(cls.h)
        cls.svc.select_actor(cls.tok, "clin-1")
        cls.rec = cls.svc.read(cls.tok, "hypotheses", {"scope": A, "change_key": cls.ck})["data"]["recommendation"]
        cls.svc.select_actor(cls.tok, "carer-3")

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def request(self, cid, kind):
        return self.svc.command(self.tok, {"command_id": cid, "kind": "evidence_request_command", "record": H.evreq(
            cid, "rq-" + cid, "request", "carer-3", recommendation_id=[self.rec["id"]], candidate_kind=kind,
            change_key=self.ck, family="H5")}, wait_ms=60_000)["data"]

    def test_a_refused_request_is_reported_as_not_opened_with_the_engines_code(self):
        r = self.request("cmd-d03-refused", "no_such_candidate")
        self.assertEqual((r["outcome"], r["revision"]), ("accepted", "completed"))   # journalled, revision done
        d = r["revision_detail"]
        self.assertEqual(d["note"], "request_not_opened")
        e = d["request_effect"]
        self.assertEqual((e["applied"], e["request_version"]), (False, None))
        self.assertEqual(e["refusal"], "candidate_not_executable_in_recommendation")
        self.assertEqual(e["refusal_source"], "revision_log_this_process")
        reqs = self.svc.sessions[self.tok].host.call(
            lambda: self.h.store.select(self.h.engine_grant(), "EvidenceRequest", [("request_key", "=", "rq-cmd-d03-refused")],
                                        scope_ids=[A]))
        self.assertEqual(reqs, [])                         # and the engine really opened nothing
        # after a restart the code is no longer known: said, not guessed
        saved = list(self.h.rt.reviser.log)
        self.h.rt.reviser.log.clear()
        try:
            later = self.svc.command_status(self.tok, "cmd-d03-refused")["data"]["revision_detail"]
        finally:
            self.h.rt.reviser.log.extend(saved)
        self.assertEqual(later["note"], "request_not_opened")
        self.assertEqual((later["request_effect"]["refusal"], later["request_effect"]["refusal_source"]),
                         (None, "not_recorded"))

    def test_an_opened_request_names_its_version(self):
        r = self.request("cmd-d03-opened", "verify_device_coverage")
        d = r["revision_detail"]
        self.assertNotEqual(d.get("note"), "request_not_opened")
        e = d["request_effect"]
        self.assertTrue(e["applied"])
        self.assertEqual(e["state"], "REQUESTED")
        self.assertTrue(e["request_version"].endswith("@1"))
        self.assertIsNone(e["refusal"])


# ============================================================================ scenarios (D-04)
class Scenarios(unittest.TestCase):
    """A session may be built from the bundle's second synthetic household (`investigations`, the
    R28 long-history world). The default stays the judge household. In the investigations household
    the four research-derived investigations are executable, and each runs to a recorded finding
    through ordinary service commands (request, accept, execute), each by its own actor."""

    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def test_a_the_default_is_unchanged_and_the_scenarios_are_listed(self):
        v = self.svc.version()["data"]["bundle"]
        self.assertEqual([(x["key"], x["default"]) for x in v["scenarios"]], [("judge", True), ("investigations", False), ("retraction", False)])
        d = self.svc.create_session()["data"]
        try:
            self.assertEqual(d["scenario"]["key"], "judge")
            self.assertEqual(d["fixture"], self.svc.bundle.fixture())
            self.assertEqual(d["fixture"]["sha256"], self.svc.bundle.sums["household.records.jsonl"])
        finally:
            self.svc.end(d["token"])
        for bad in ("no-such-scenario", ["investigations"], 7):
            with self.assertRaises(APP.NotFound) as e:
                self.svc.create_session(bad)
            self.assertEqual(e.exception.code, "unknown_scenario")

    def test_b_the_four_investigations_run_through_the_service(self):
        svc = self.svc
        env = svc.create_session("investigations")
        tok, d = env["data"]["token"], env["data"]
        try:
            self.assertEqual((d["scenario"]["key"], d["fixture"]["scenario"]), ("investigations", "investigations"))
            self.assertEqual(env["provenance"]["fixture"]["scenario"], "investigations")
            h = svc.sessions[tok].host
            crs = h.call(lambda: [n for n in h.store.select(h.engine_grant(), "ChangeRecord", [], scope_ids=[A])
                                  if n["event_end_utc"] == I.END])
            ck = sorted({n["logical_id"] for n in crs})
            self.assertEqual(len(ck), 1, ck)
            ck = ck[0]
            svc.select_actor(tok, "analyst-1")
            read = svc.read(tok, "hypotheses", {"scope": A, "change_key": ck})
            self.assertEqual(read["provenance"]["fixture"]["scenario"], "investigations")
            rec = read["data"]["recommendation"]
            cands = {c["kind"]: c for c in rec["candidates"] if c["kind"] in INV.KINDS and c.get("actor") in ("analyst-1", None)}
            self.assertEqual(sorted(cands), sorted(INV.KINDS))
            for kind, c in cands.items():
                self.assertEqual((c["eligibility"], c["actor"], c["evidence_class"], c["new_source"]),
                                 ("executable_now", "analyst-1", "analysis_of_authorised_records", False), kind)
            at = I.END + dt.timedelta(hours=18)
            for i, kind in enumerate(sorted(INV.KINDS)):
                key, t0 = f"scn-inv-{i}", at + dt.timedelta(hours=i)
                for n, (event, actor, extra) in enumerate((
                        ("request", "carer-3", {"recommendation_id": [rec["id"]], "candidate_kind": kind,
                                                "change_key": ck, "candidate_actor": "analyst-1"}),
                        ("accept", "inst-2", {}), ("execute", "analyst-1", {}))):
                    svc.select_actor(tok, actor)
                    cid = f"cmd-{key}-{event}"
                    r = svc.command(tok, {"command_id": cid, "kind": "evidence_request_command", "record": I.evreq(
                        cid, key, event, actor, at=t0 + dt.timedelta(minutes=10 * n), **extra)}, wait_ms=120_000)["data"]
                    self.assertEqual((r["outcome"], r["revision"]), ("accepted", "completed"), (kind, event, r))
                    self.assertNotEqual(r["revision_detail"].get("note"), "request_not_opened", (kind, event))
                    self.assertTrue(r["revision_detail"]["request_effect"]["applied"], (kind, event))
                svc.select_actor(tok, "analyst-1")
                reqs = [x for x in svc.read(tok, "evidence_requests", {"scope": A, "change_key": ck})["data"]
                        if x.get("request_key") == key]
                self.assertEqual(len(reqs), 1, kind)
                self.assertEqual([(x["event"], x["state"]) for x in reqs[0]["history"]],
                                 [("request", "REQUESTED"), ("accept", "ACCEPTED"), ("execute", "FULFILLED")], kind)
            svc.select_actor(tok, "analyst-1")
            found = svc.read(tok, "investigation_findings", {"scope": A, "change_key": ck})["data"]
            self.assertEqual(sorted(f["investigation_kind"] for f in found), sorted(INV.KINDS))
            for f in found:
                self.assertEqual((f["evidence_class"], f["new_source"], f["executed_by"]),
                                 ("derived_analytical_finding", False, "analyst-1"), f["investigation_kind"])
            # a reset rebuilds the same scenario, from its records, with nothing carried over
            r = svc.reset(tok)["data"]
            self.assertEqual(r["scenario"]["key"], "investigations")
            svc.select_actor(tok, "analyst-1")
            self.assertEqual(svc.read(tok, "investigation_findings", {"scope": A, "change_key": ck})["data"], [])
        finally:
            svc.end(tok)

    def test_c_persistent_mode_serves_only_the_default(self):
        d = Path(tempfile.mkdtemp(prefix="unspoken-scn-"))
        svc = APP.Service(BUNDLE, mode="persistent", data_dir=d / "data")
        try:
            with self.assertRaises(APP.Refused) as e:
                svc.create_session("investigations")
            self.assertEqual(e.exception.code, "scenario_not_available_in_persistent_mode")
            tok = svc.create_session("judge")["data"]["token"]
            svc.end(tok)
        finally:
            svc.close(); shutil.rmtree(d, ignore_errors=True)


class ScienceRetraction(unittest.TestCase):
    """D-10: the `retraction` scenario's science release contains one governed correction that
    retracted the S9 motion-PIR product constraint. Through the service: the registry shows the
    constraint as retracted and not enforced (the default release does not); after the household
    adopts that release (sci-1, an ordinary command), the engine's recommendation cites it only as
    history (`science_context.retracted_boundaries`). Semantics are the engine's (Gate 3)."""

    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def s9_motion(self, tok):
        self.svc.select_actor(tok, "clin-1")
        rows = self.svc.read(tok, "science_registry", {"scope": A, "query": "boundaries", "scenario": "S9",
                                                       "modality": "motion_pir"})["data"]["result"]
        return [b for b in rows if b["boundary_kind"] == "product_constraint" and b.get("modality") == "motion_pir"]

    def adopt_and_read(self, tok):
        env = self.svc._session_view(self.svc.sessions[tok])
        rel = self.svc.provenance(self.svc.sessions[tok].host.scenario)["science_release"]
        self.svc.select_actor(tok, "sci-1")
        r = self.svc.command(tok, {"command_id": f"cmd-adopt-{env['scenario']['key']}", "kind": "science_adoption",
                                   "record": {**adoption(rel["registry_hash"]), "registry_release": rel["release"]}},
                             wait_ms=120_000)["data"]
        self.assertEqual((r["outcome"], r["revision"]), ("accepted", "completed"), r)
        h = self.svc.sessions[tok].host
        self.svc.select_actor(tok, "clin-1")
        return self.svc.read(tok, "hypotheses", {"scope": A, "change_key": change_key(h)})["data"]["recommendation"]

    def test_the_retraction_is_history_not_a_restriction(self):
        svc = self.svc
        d = svc.create_session("retraction")
        tok = d["data"]["token"]
        base = svc.create_session()["data"]["token"]
        try:
            rel, default_rel = d["provenance"]["science_release"], svc.provenance()["science_release"]
            self.assertEqual(rel["release"], "synthetic-sci-s9-retraction")
            self.assertNotEqual(rel["registry_hash"], default_rel["registry_hash"])
            self.assertEqual(d["data"]["fixture"]["sha256"], svc.bundle.fixture()["sha256"])   # the same household
            mine, theirs = self.s9_motion(tok), self.s9_motion(base)
            self.assertEqual([(b["retracted"], b["enforced"], b["review_status"]) for b in mine],
                             [(True, False, "RETRACTED_OR_SUPERSEDED")])
            self.assertEqual([b["retracted"] for b in theirs], [False])
            rec = self.adopt_and_read(tok)
            ctx = rec.get("science_context") or {}
            self.assertEqual([x["scenario"] for x in ctx.get("retracted_boundaries", [])], ["S9"])
            self.assertEqual(ctx["retracted_boundaries"][0]["ref"], mine[0]["id"])
            rec0 = self.adopt_and_read(base)
            self.assertNotIn("retracted_boundaries", rec0.get("science_context") or {})
            self.assertIn("science_context", rec0)
        finally:
            svc.end(tok); svc.end(base)


# ============================================================================ four-way parity (R44)
class Parity(unittest.TestCase):
    """One fixed scenario set through engine, ProductAPI, service and HTTP (`p8_parity.py`): the
    data must be identical in every layer (only a receipt's call-time `generated_at` is removed).
    The browser replays the recorded HTTP requests on the frontend side."""

    def test_engine_product_service_and_http_agree(self):
        import p8_parity as PP
        from unspoken.http.server import serve
        svc = APP.Service(BUNDLE)
        httpd = serve(svc, "127.0.0.1", 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            rows = PP.run(svc, PP.http_caller(httpd.server_address[1]))
        finally:
            httpd.shutdown()
            httpd.server_close()
            svc.close()
        self.assertEqual(len(rows), 13)
        bad = [r["scenario"] for r in rows if not r["agree"] or "http_layer" not in r]
        self.assertEqual(bad, [])
        # the matrix is not vacuous: different questions give different answers
        self.assertGreater(len({r["engine"] for r in rows}), 10)


# ============================================================================ staging (hosted, cross-origin)
class HostedStaging(unittest.TestCase):
    """What an externally hosted frontend needs: an explicit origin allow-list (no wildcard), the
    contract headers readable from the browser, and configuration from the environment."""
    STAGING, LOCAL = "https://staging.example.test", "http://localhost:5173"

    @classmethod
    def setUpClass(cls):
        from unspoken.http.server import serve
        cls.svc = APP.Service(BUNDLE)
        cls.httpd = serve(cls.svc, "127.0.0.1", 0, allow_origin=f"{cls.STAGING}, {cls.LOCAL}/")
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.svc.close()

    def raw(self, method, path, origin=None, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              **({"Origin": origin} if origin else {})})
        try:
            # A POST /session builds a household (about 20 s alone, longer on a loaded machine); the
            # client limit matches the gateway's upstream limit (240 s) instead of failing on load.
            with urllib.request.urlopen(req, timeout=240) as r:
                return r.status, dict(r.headers)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, dict(e.headers)

    def test_each_allowed_origin_is_echoed_and_others_get_no_cors_headers(self):
        for o in (self.STAGING, self.LOCAL):
            st, h = self.raw("GET", "/api/1/version", o)
            self.assertEqual((st, h.get("Access-Control-Allow-Origin")), (200, o))
            exposed = {x.strip() for x in h["Access-Control-Expose-Headers"].split(",")}
            self.assertEqual(exposed, {"X-Request-Id", "X-Api-Contract"})
            self.assertIn("Origin", h.get("Vary", ""))
        for o in ("https://evil.example.test", "https://staging.example.test.evil.test", None):
            st, h = self.raw("GET", "/api/1/version", o)
            self.assertEqual(st, 200)                  # the data is public; the browser may not read it
            self.assertNotIn("Access-Control-Allow-Origin", h)
            self.assertNotIn("Access-Control-Expose-Headers", h)

    def test_preflight_is_answered_only_for_an_allowed_origin(self):
        st, h = self.raw("OPTIONS", "/api/1/session", self.STAGING)
        self.assertEqual(st, 204)
        self.assertEqual(h.get("Access-Control-Allow-Origin"), self.STAGING)
        self.assertIn("Authorization", h.get("Access-Control-Allow-Headers", ""))
        st, h = self.raw("OPTIONS", "/api/1/session", "https://evil.example.test")
        self.assertEqual(st, 403)
        self.assertNotIn("Access-Control-Allow-Origin", h)

    def test_a_session_works_from_the_allowed_origin(self):
        st, h = self.raw("POST", "/api/1/session", self.STAGING)
        self.assertEqual((st, h.get("Access-Control-Allow-Origin")), (200, self.STAGING))

    def test_configuration_comes_from_the_environment_and_flags_override_it(self):
        from unspoken.http import server as SV
        env = {"UNSPOKEN_BUNDLE": "/b", "PORT": "10000", "UNSPOKEN_HOST": "0.0.0.0",
               "UNSPOKEN_ALLOW_ORIGIN": self.STAGING, "UNSPOKEN_TTL": "600", "UNSPOKEN_MAX_SESSIONS": "4"}
        a = SV.parse_args([], env)
        self.assertEqual((a.bundle, a.port, a.host, a.allow_origin, a.ttl, a.max_sessions, a.mode),
                         ("/b", 10000, "0.0.0.0", self.STAGING, 600, 4, "ephemeral"))
        self.assertEqual(SV.parse_args(["--port", "9000"], env).port, 9000)
        self.assertEqual(SV.parse_args([], {"UNSPOKEN_BUNDLE": "/b", "UNSPOKEN_PORT": "9100"}).port, 9100)
        self.assertEqual(SV.parse_args([], {"UNSPOKEN_BUNDLE": "/b"}).host, "127.0.0.1")   # local by default
        for bad in ({"UNSPOKEN_BUNDLE": "/b", "UNSPOKEN_ALLOW_ORIGIN": "*"},
                    {"UNSPOKEN_BUNDLE": "/b", "UNSPOKEN_ALLOW_ORIGIN": f"{self.STAGING},*"},
                    {"UNSPOKEN_BUNDLE": "/b", "UNSPOKEN_MODE": "persistent"},
                    {}):
            import contextlib, io
            with self.assertRaises((SystemExit, ValueError)), contextlib.redirect_stderr(io.StringIO()):
                SV.parse_args([], bad)


# ============================================================================ HTTP
class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from unspoken.http.server import serve
        cls.svc = APP.Service(BUNDLE)
        cls.httpd = serve(cls.svc, "127.0.0.1", 0)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        st, s = cls.call("POST", "/api/1/session")
        cls.tok = s["data"]["token"]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.svc.close()

    @classmethod
    def call(cls, method, path, body=None, tok=None, headers=None):
        req = urllib.request.Request(f"http://127.0.0.1:{cls.port}{path}", method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              **({"Authorization": "Bearer " + tok} if tok else {}),
                                              **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read())

    def test_discovery_and_errors(self):
        st, v = self.call("GET", "/api/1/version")
        self.assertEqual((st, v["contract"], v["kind"], v["synthetic"]), (200, "unspoken.api/1", "version", True))
        self.assertEqual(v["identity"], "synthetic_unauthenticated")
        st, c = self.call("GET", "/api/1/capabilities")
        self.assertEqual(c["data"]["routes"]["hypotheses"], {"method": "GET", "path": "/api/1/read/hypotheses"})
        st, e = self.call("GET", "/api/1/version", headers={"Accept-Contract": "unspoken.read/1.0"})
        self.assertEqual((st, e["error"]["code"]), (406, "unsupported_contract"))
        self.assertIn("unspoken.read/0.3-provisional", e["error"]["supported"])
        self.assertEqual(self.call("GET", "/api/1/read/hypotheses?scope=x")[0], 401)
        self.assertEqual(self.call("GET", "/api/1/nope", tok=self.tok)[0], 404)
        self.assertEqual(self.call("GET", "/health")[0], 200)
        self.assertEqual(self.call("GET", "/ready")[0], 200)

    def test_zoned_time_windows_over_http(self):
        """Window reads (observation_assessment, coverage, monitoring_summary) accept any zoned ISO
        time: Z, an unencoded +01:00 (RFC 3986: "+" is a plus), or %2B01:00. One instant gives one
        answer, equal to the direct engine call. No zone is refused; an inverted window is refused
        by the engine (bad_window)."""
        st, _ = self.call("POST", "/api/1/session/actor", {"actor_id": "clin-1"}, tok=self.tok)
        self.assertEqual(st, 200)
        forms = [("2026-03-10T00:00:00Z", "2026-03-11T00:00:00Z", "2026-03-12T00:00:00Z"),
                 ("2026-03-10T01:00:00+01:00", "2026-03-10T19:00:00-05:00", "2026-03-12T01:00:00+01:00"),
                 ("2026-03-10T01:00:00%2B01:00", "2026-03-10T19:00:00-05:00", "2026-03-12T01:00:00%2B01:00")]
        h = self.svc.sessions[self.tok].host
        g = h.read_grant(self.svc.bundle.actors["clin-1"], A)
        for kind, extra in (("coverage", "&property=presence&space=kitchen"),
                            ("observation_assessment", "&property=presence&space=kitchen"),
                            ("monitoring_summary", "")):
            got = []
            for a, b, c in forms:
                st, r = self.call("GET", f"/api/1/read/{kind}?scope={A}{extra}&start={a}&end={b}&cutoff={c}",
                                  tok=self.tok)
                self.assertEqual(st, 200, (kind, a, r))
                got.append(canon(r["data"]))
            self.assertEqual(len(set(got)), 1, kind)
            args = (("presence", "kitchen") if extra else ()) + ("2026-03-10T00:00:00+00:00", "2026-03-11T00:00:00+00:00",
                                                                 "2026-03-12T00:00:00+00:00")
            direct = h.call(lambda: h.product.read(kind, g, A, *args))
            self.assertEqual(got[0], canon(direct["data"] if isinstance(direct, dict) and "data" in direct else direct))
        st, e = self.call("GET", f"/api/1/read/coverage?scope={A}&property=presence&space=kitchen"
                                 "&start=2026-03-10T00:00:00&end=2026-03-11T00:00:00Z&cutoff=2026-03-12T00:00:00Z", tok=self.tok)
        self.assertEqual((st, e["error"]["code"]), (400, "time_without_zone"))
        st, e = self.call("GET", f"/api/1/read/coverage?scope={A}&property=presence&space=kitchen"
                                 "&start=2026-03-11T00:00:00Z&end=2026-03-10T00:00:00Z&cutoff=2026-03-12T00:00:00Z", tok=self.tok)
        self.assertEqual((st, e["error"]["code"]), (400, "bad_window"))

    def test_session_read_command_and_conflict_over_http(self):
        self.assertEqual(self.call("POST", "/api/1/session/actor", {"actor_id": "carer-1"}, tok=self.tok)[0], 200)
        st, e = self.call("GET", f"/api/1/read/hypotheses?scope={B}&change_key=x", tok=self.tok)
        self.assertEqual((st, e["error"]["code"]), (403, "scope_not_granted"))
        body = {"command_id": "cmd-p8-http-1", "kind": "context_report",
                "record": H.fact("p8-http", "routine_change", by="carer-1")}
        st, out = self.call("POST", "/api/1/command?wait_ms=10000", body, tok=self.tok)
        self.assertEqual((st, out["data"]["outcome"], out["data"]["revision"]), (200, "accepted", "completed"))
        st, e = self.call("POST", "/api/1/command", {**body, "record": {**body["record"], "value_text": "x"}},
                          tok=self.tok)
        self.assertEqual((st, e["error"]["code"]), (409, "command_conflict"))
        bad = copy.deepcopy(body)
        bad["command_id"] = "cmd-p8-http-2"
        bad["record"].pop("predicate")
        st, e = self.call("POST", "/api/1/command", bad, tok=self.tok)
        self.assertEqual((st, e["error"]["code"]), (422, "record_rejected"))
        st, w = self.call("POST", "/api/1/what_if", {"scope": A, "operation": {"kind": "baseline", "params": {}}},
                          tok=self.tok)
        self.assertEqual((st, w["data"]["status"]), (200, "reported"))
        st, g = self.call("POST", "/api/1/graph/dependants", {"scope": A, "version_id": "x", "depth": 99}, tok=self.tok)
        self.assertEqual(st, 400)
        self.assertTrue(GQ.MAX_DEPTH < 99)


if __name__ == "__main__":
    unittest.main()
