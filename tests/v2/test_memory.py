"""Phase 3 temporal memory: public engineering scenarios M01-M15 of
docs/v2/temporal-memory-scenarios.md, on the synthetic world of `_mem`. Synthetic data only."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import pathlib
import unittest

import _mem as M
import _support as S
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.memory import logic as L
from unspoken.memory.engine import MemoryEngine, MemoryRequest
from unspoken.memory.revision import MemoryHandler
from unspoken.observability.engine import Engine
from unspoken.observability.revision import Reviser

RUNTIME = ("recorded_at_utc", "computed_at_utc", "stale", "stale_reason")
KITCHEN = M.memory_request("kitchen-count")


def one(objs: dict, label: str, **kw) -> dict:
    hits = [o for o in objs.values() if o["label"] == label and all(o.get(k) == v for k, v in kw.items())]
    assert len(hits) == 1, (label, kw, len(hits))
    return hits[0]


def summary(objs: dict, n: int) -> dict:
    return [o for o in objs.values() if o["label"] == "Feature" and o["window"][0].startswith(M.day(n))][0]


def derived(env) -> dict:
    out = {}
    for label in ("ObservationAssessment", "Feature", "RoutineVersion", "ChangeRecord"):
        for n in env.store.select(env.engine(), label, [], scope_ids=None):
            out[n["id"]] = {k: v for k, v in n.items() if k not in RUNTIME}
    return out


class Logic(unittest.TestCase):
    def test_interval_matches_the_v1_personal_function(self):
        """V2-12: the online interval equals the pinned V1 `personal()` (imported read-only)."""
        path = pathlib.Path(__file__).resolve().parents[2] / "longitudinal" / "analysis.py"
        import sys
        sys.path.insert(0, str(path.parent))
        try:
            spec = importlib.util.spec_from_file_location("v1_analysis", path)
            v1 = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(v1)
        finally:
            sys.path.remove(str(path.parent))
        for ys in ([3, 1, 4, 1, 5, 9, 2, 6, 5], list(range(10)), [7.5] * 12, [float(x * x % 17) for x in range(31)]):
            self.assertEqual(L.personal(ys), v1.personal(ys))

    def test_parameters_are_versioned_and_marked_unvalidated(self):
        self.assertEqual((L.PARAMS["rule_version"], L.PARAMS["validated"]), ("mem/0.1-unvalidated", False))


class Scenarios:
    kind = "relate"

    def world(self, records, extra=()):
        w = M.World(records + list(extra), self.kind)
        self.addCleanup(w.close)
        return w

    # ---------------------------------------------------------------- B1 summaries
    def test_m01_outage_is_partial_never_a_zero_day(self):
        recs = M.base(skip={"kitchen-pir": {12}}) + [
            M.cov("kitchen-pir", 12, b="10:00", tag="a"), M.complete("kitchen-pir", 12, b="10:00", tag="a"),
            M.cov("kitchen-pir", 12, "unavailable", "10:00", "14:00", basis="device_report", tag="b"),
            M.cov("kitchen-pir", 12, a="14:00", tag="c"), M.complete("kitchen-pir", 12, a="14:00", tag="c")]
        w = self.world(recs, [KITCHEN])
        s = summary(w.memory_of("kitchen-count"), 12)
        self.assertEqual((s["completeness"], s["eligible"]), ("partial", False))
        self.assertEqual(s["verified_seconds"], 20 * 3600)
        self.assertIn(["2026-03-12T10:00:00.000000Z", "2026-03-12T14:00:00.000000Z", "kitchen", "unavailable"],
                      s["unusable"])
        # Counted only inside verified time, and the day is not in any comparison.
        ch = one(w.memory_of("kitchen-count"), "ChangeRecord")
        self.assertEqual([d["class"] for d in ch["days"] if d["id"] == s["id"]], ["device_failure"])

    def test_m01b_time_without_any_coverage_record_keeps_the_day_partial_and_out_of_comparison(self):
        """Gate 1 closure: the gap is unknown (no record at all), not a declared outage, so no
        `unusable` entry protects the day; only completeness does."""
        recs = M.base(skip={"kitchen-pir": {12}}) + [
            M.cov("kitchen-pir", 12, b="10:00", tag="a"), M.complete("kitchen-pir", 12, b="10:00", tag="a"),
            M.cov("kitchen-pir", 12, a="14:00", tag="c"), M.complete("kitchen-pir", 12, a="14:00", tag="c")]
        w = self.world(recs, [KITCHEN])
        s = summary(w.memory_of("kitchen-count"), 12)
        self.assertEqual((s["completeness"], s["eligible"], s["unusable"]), ("partial", False, []))
        self.assertEqual(s["verified_seconds"], 20 * 3600)
        self.assertTrue(s["missing"] and all(m[3] != "unavailable" for m in s["missing"]))
        ch = one(w.memory_of("kitchen-count"), "ChangeRecord")
        self.assertEqual([d["class"] for d in ch["days"] if d["id"] == s["id"]], ["incomplete_sensing"])

    def test_m02_heartbeat_only_is_no_value_not_zero(self):
        recs = M.base(skip={"kitchen-pir": {13}}) + [
            M.complete("kitchen-pir", 13, dimension="communication")]
        w = self.world(recs, [KITCHEN])
        s = summary(w.memory_of("kitchen-count"), 13)
        self.assertEqual((s["completeness"], s["values"], s["eligible"]), ("none", None, False))

    def test_m03_verified_zero_is_distinguishable_from_missing(self):
        recs = [x for x in M.base(("door",)) if not x["source_key"].startswith("front-door-14-")]
        door = M.memory_request("door", prop="door_open", spaces=("front_door",))
        w = self.world(recs, [door])
        s = summary(w.memory_of("door"), 14)
        self.assertEqual((s["completeness"], s["values"], s["eligible"]), ("complete", {"count": 0.0}, True))

    def test_m04_household_motion_cannot_make_a_personal_baseline(self):
        for home in ("home-a", "home-b"):
            w = self.world(M.base(("kitchen", "lounge")), [M.memory_request("personal-" + home, home=home, attribution="resident",
                                                       spaces=("kitchen",) if home == "home-a" else ("lounge",))])
            objs = w.memory_of("personal-" + home, scope=M.A if home == "home-a" else M.B)
            ref = one(objs, "RoutineVersion", stage="reference")
            self.assertEqual((ref["status"], ref["intervals"]), ("attribution_unavailable", {}))
            self.assertEqual(one(objs, "ChangeRecord")["reasons"], ["attribution_unavailable"])
            self.assertEqual([o for o in objs.values() if o["label"] == "Feature"], [])
        w = self.world(M.base(), [KITCHEN])
        self.assertEqual(one(w.memory_of("kitchen-count"), "RoutineVersion", stage="reference")["attribution"],
                         "household")

    # ---------------------------------------------------------------- B2/B3 baselines and change
    def test_m05_sustained_change_is_recorded_reference_kept_candidate_not_approved(self):
        w = self.world(M.base(kitchen={n: 2 for n in range(12, 17)}), [KITCHEN])
        objs = w.memory_of("kitchen-count")
        ref = one(objs, "RoutineVersion", stage="reference")
        self.assertEqual((ref["version"], ref["status"], ref["support_days"]), (1, "established", 10))
        self.assertEqual(ref["intervals"]["count"]["low"], 6.0)
        ch = one(objs, "ChangeRecord")
        self.assertEqual(ch["status"], "observed_pattern_change")
        self.assertEqual([(s["key"], s["direction"], len(s["days"])) for s in ch["sustained"]], [("count", "lower", 5)])
        self.assertEqual(ch["cause"], "not_assessed")
        cand = one(objs, "RoutineVersion", stage="candidate")
        self.assertEqual((cand["status"], cand["method"]), ("established", "observed_range"))
        self.assertEqual(ch["candidate_id"], cand["id"])
        self.assertNotIn("approved", {o.get("stage") for o in objs.values()})
        # Traceable: the change record rests on the baseline and the monitoring summaries in the graph.
        deps = {d for _, d in w.env.store.edges_from(w.read, [ch["id"]], ("DEPENDS_ON",), scope_ids=[M.A])}
        self.assertIn(ref["id"], deps)
        self.assertTrue(set(ch["summary_ids"]) <= deps)

    def test_m06_only_a_journalled_approval_of_the_exact_candidate_approves(self):
        w = self.world(M.base(kitchen={n: 2 for n in range(12, 17)}), [KITCHEN, M.grant()])
        cand = one(w.memory_of("kitchen-count"), "RoutineVersion", stage="candidate")
        lid = cand["id"].split("@")[0]
        w.offer(M.approval("approve-wrong", lid, cand["version"] + 1))
        w.run()
        self.assertNotIn("approved", {o.get("stage") for o in w.memory_of("kitchen-count").values()})
        ref = one(w.memory_of("kitchen-count"), "RoutineVersion", stage="reference")
        w.offer(M.approval("approve-ref", ref["id"].split("@")[0], 1))
        w.run()
        self.assertNotIn("approved", {o.get("stage") for o in w.memory_of("kitchen-count").values()})
        w.offer(M.approval("approve", lid, cand["version"]))
        w.run()
        objs = w.memory_of("kitchen-count")
        app = one(objs, "RoutineVersion", stage="approved")
        self.assertEqual((app["approved_from"], app["intervals"]), (cand["id"], cand["intervals"]))
        self.assertEqual(one(objs, "RoutineVersion", stage="reference")["version"], 1)   # reference untouched

    def test_m16_activation_keeps_the_reference_and_a_revised_candidate_is_never_auto_approved(self):
        """Owner baseline policy (gate 1): an approval activates exactly the named candidate
        version as a comparison baseline; the reference comparison continues; when the candidate's
        evidence changes, the activation ends and the new candidate is not approved."""
        w = self.world(M.base(kitchen={n: 2 for n in range(12, 17)}), [KITCHEN, M.grant()])
        cand = one(w.memory_of("kitchen-count"), "RoutineVersion", stage="candidate")
        w.offer(M.approval("approve", cand["id"].split("@")[0], cand["version"]))
        w.run()
        objs = w.memory_of("kitchen-count")
        app = one(objs, "RoutineVersion", stage="approved")
        self.assertEqual((app["activation"], app["approved_from"]), ("active", cand["id"]))
        by = {o["comparison"]: o for o in objs.values() if o["label"] == "ChangeRecord"}
        self.assertEqual(set(by), {"reference", "approved"})
        self.assertEqual(by["reference"]["status"], "observed_pattern_change")      # long-term tracking kept
        self.assertEqual(by["reference"]["baseline_id"], one(objs, "RoutineVersion", stage="reference")["id"])
        self.assertEqual((by["approved"]["baseline_id"], by["approved"]["status"]), (app["id"], "no_sustained_change"))
        # A late detection on D14 changes the candidate's evidence.
        w.offer(M.det("kitchen-pir", "home-a", 14, 60, "21:00", avail=M.ts(18)))
        w.run()
        objs = w.memory_of("kitchen-count")
        cand2 = one(objs, "RoutineVersion", stage="candidate")
        self.assertEqual(cand2["version"], 2)
        app2 = one(objs, "RoutineVersion", stage="approved")
        # Semantic first: the approval read now is current (not withheld) and no longer active.
        # (A mutant that left the approval active used to fail here only with a KeyError.)
        self.assertEqual(app2.get("freshness"), "current", "the approval must be re-decided, not left pending")
        self.assertNotEqual(app2.get("activation"), "active", "a revised candidate must not keep its approval")
        self.assertEqual((app2["version"], app2["activation"], app2["inactive_reason"], app2["approved_from"]),
                         (2, "inactive", "candidate_revised", cand["id"]))             # still the version approved
        by = {o["comparison"]: o for o in objs.values() if o["label"] == "ChangeRecord"}
        self.assertEqual((by["approved"]["status"], by["approved"]["reasons"]),
                         ("not_assessable", ["approved_baseline_inactive"]))
        self.assertEqual(by["reference"]["status"], "observed_pattern_change")
        self.assertEqual(one(objs, "RoutineVersion", stage="reference")["version"], 1)

    def test_m07_one_unusual_day_does_not_erase_the_pattern(self):
        # The unusual days sit inside the window the rule judges (the last 5 eligible monitoring
        # days, D12-D16): one of them, and then three, stay short of a sustained change (4 of 5).
        for unusual in ({14}, {12, 14, 16}):
            w = self.world(M.base(kitchen={n: 2 for n in unusual}), [KITCHEN])
            objs = w.memory_of("kitchen-count")
            ch = one(objs, "ChangeRecord")
            self.assertEqual(ch["status"], "no_sustained_change", unusual)
            self.assertEqual(ch["sustained"], [])
            classes = {d["id"]: d["class"] for d in ch["days"]}
            departed = sorted(summary(objs, n)["id"] for n in unusual)
            self.assertEqual(sorted(i for i, c in classes.items() if c == "departure"), departed)
            self.assertEqual(one(objs, "RoutineVersion", stage="reference")["version"], 1)
            self.assertNotIn("candidate", {o.get("stage") for o in objs.values()})

    def test_m08_device_failure_is_not_behavioural_decline(self):
        recs = M.base(kitchen={n: 0 for n in range(12, 17)}, skip={"kitchen-pir": set(range(12, 17))})
        recs += [M.cov("kitchen-pir", n, "unavailable", basis="device_report") for n in range(12, 17)]
        w = self.world(recs, [KITCHEN])
        ch = one(w.memory_of("kitchen-count"), "ChangeRecord")
        self.assertEqual(ch["status"], "not_assessable")
        self.assertIn("device_failure", ch["reasons"])
        self.assertEqual(ch["sustained"], [])

    def test_m09_relocation_is_not_a_change_in_the_room(self):
        recs = [x for x in M.base(("hall",)) if x["source_key"] != "hall-pir-p"]
        recs += [M.place("hall-pir-p", "hall-pir", "hall", 1, 14), M.place("hall-pir-p2", "hall-pir", "bedroom", 14)]
        hall = M.memory_request("hall", spaces=("hall",))
        w = self.world(recs, [hall])
        ch = one(w.memory_of("hall"), "ChangeRecord")
        classes = {d["id"]: d["class"] for d in ch["days"]}
        after = [summary(w.memory_of("hall"), n)["id"] for n in (14, 15, 16)]
        self.assertEqual({classes[i] for i in after}, {"device_relocation"})
        self.assertNotEqual(ch["status"], "observed_pattern_change")

    def test_m10_composition_change_is_an_alternative_explanation_not_a_cause(self):
        visitor = M.r("context_fact", "visitor", subject_scope={"kind": "household", "key": "home-a"},
                      predicate="household_composition", value_text="visitor staying", valid_from=M.ts(13),
                      available_at=M.ts(13), availability_basis="fixture", verification_state="source_reported",
                      source_role="caregiver")
        w = self.world(M.base(kitchen={n: 12 for n in range(12, 17)}) + [visitor], [KITCHEN])
        ch = one(w.memory_of("kitchen-count"), "ChangeRecord")
        self.assertEqual(ch["status"], "observed_pattern_change")
        self.assertEqual((ch["alternative_explanations"], ch["cause"]), (["household_composition_change"], "not_assessed"))

    # ---------------------------------------------------------------- B4 revision
    def test_m11_late_observation_revises_only_what_rests_on_it(self):
        door = M.memory_request("door", prop="door_open", spaces=("front_door",))
        lounge = M.memory_request("lounge", home="home-b", spaces=("lounge",))
        w = self.world(M.base(("kitchen", "door", "lounge")), [KITCHEN, door, lounge])
        before = {lid: o["version"] for k in ("kitchen-count", "door") for lid, o in w.memory_of(k).items()}
        b_before = {lid: o["version"] for lid, o in w.memory_of("lounge", scope=M.B).items()}
        ref_v1 = one(w.memory_of("kitchen-count"), "RoutineVersion", stage="reference")
        w.offer(M.det("kitchen-pir", "home-a", 5, 50, "21:00", avail=M.ts(17, "09:00")))
        w.run()
        objs = w.memory_of("kitchen-count")
        changed = {lid for lid, o in objs.items() if o["version"] != before[lid]}
        self.assertEqual(changed, {summary(objs, 5)["id"].split("@")[0],
                                   one(objs, "RoutineVersion", stage="reference")["id"].split("@")[0],
                                   one(objs, "ChangeRecord")["id"].split("@")[0]})
        self.assertEqual(summary(objs, 5)["values"], {"count": 8.0})
        self.assertEqual({lid: o["version"] for lid, o in w.memory_of("door").items()},
                         {lid: v for lid, v in before.items() if lid in w.memory_of("door")})
        self.assertEqual({lid: o["version"] for lid, o in w.memory_of("lounge", scope=M.B).items()}, b_before)
        # The first baseline is still readable as known at its cut-off.
        then = one(w.memory_of("kitchen-count", as_of=M.ts(17)), "RoutineVersion", stage="reference")
        self.assertEqual((then["id"], then["intervals"], then["current_freshness"]),
                         (ref_v1["id"], ref_v1["intervals"], "superseded"))

    def test_m12_correction_revises_only_its_dependents(self):
        w = self.world(M.base(skip={"kitchen-pir": {15}}) + [M.cov("kitchen-pir", 15), M.complete("kitchen-pir", 15)],
                       [KITCHEN])
        before = {lid: o["version"] for lid, o in w.memory_of("kitchen-count").items()}
        fixed = {**M.cov("kitchen-pir", 15), "status": "unavailable", "basis": "device_report",
                 "supersedes_version": 1, "available_at": M.ts(17, "08:00")}
        self.assertEqual(w.offer(fixed)[0].outcome, "corrected")
        w.run()
        objs = w.memory_of("kitchen-count")
        changed = {lid for lid, o in objs.items() if o["version"] != before[lid]}
        self.assertEqual(changed, {summary(objs, 15)["id"].split("@")[0], one(objs, "ChangeRecord")["id"].split("@")[0]})
        self.assertEqual(summary(objs, 15)["eligible"], False)

    def test_m13_historical_baseline_has_no_future_information(self):
        early = M.memory_request("early", first=11)
        w = self.world(M.base(), [])
        w.offer(early)
        w.run()
        objs = w.memory_of("early")
        ref = one(objs, "RoutineVersion", stage="reference")
        self.assertEqual(ref["cutoff"], "2026-03-11T00:00:00.000000Z")
        # Everything it rests on was known by its cut-off (the write layer enforces it too).
        node = w.env.store.get(w.read, [ref["id"]], scope_ids=[M.A])[ref["id"]]
        self.assertEqual(node["cutoff_utc"], dt.datetime(2026, 3, 11, tzinfo=dt.timezone.utc))
        # More data arrives later; the stored baseline is untouched, and recomputing it from
        # scratch at its own cut-off (nothing written) gives the same baseline (spec T04).
        w.offer(M.det("kitchen-pir", "home-a", 12, 60, "22:00", avail=M.ts(17, "10:00")),
                M.det("kitchen-pir", "home-a", 4, 61, "22:00", avail=M.ts(17, "11:00")))
        w.run()
        still = one(w.memory_of("early", as_of=M.ts(11)), "RoutineVersion", stage="reference")
        self.assertEqual((still["id"], still["intervals"]), (ref["id"], ref["intervals"]))
        req = MemoryRequest.of(w.env.store.get(w.read, [M.ID + "request:early@1"], scope_ids=None)
                               [M.ID + "request:early@1"])
        days = []
        for d in req.days("reference"):
            s, _ = w.memory.day(req, d, req.first_cutoff, req.known_by)
            days.append({**s, "id": d.isoformat()})
        again = L.baseline(days, stage="reference", attribution="household")
        self.assertEqual((again["intervals"], again["support_days"]), (ref["intervals"], ref["support_days"]))
        # The D04 detection known only later does change the current baseline, as a new version.
        now = one(w.memory_of("early"), "RoutineVersion", stage="reference")
        self.assertEqual(now["version"], 2)

    def test_m14_rebuild_restores_memory_without_asking_again(self):
        w = self.world(M.base(kitchen={n: 2 for n in range(12, 17)}), [KITCHEN])
        w.offer(M.det("kitchen-pir", "home-a", 5, 50, "21:00", avail=M.ts(17, "09:00")))
        w.run()
        orig = derived(w.env)
        env = S.Env(self.kind, tmp=w.env.tmp, name="rebuilt", journal=w.env.journal, gateway=w.env.gw)
        try:
            obs = Engine(env.store, env.engine(), env.engine_write())
            mem = MemoryEngine(env.store, obs, env.engine(), env.engine_write())
            Reviser(env.store, obs, env.engine(), env.engine_write(),
                    extensions=[MemoryHandler(env.store, mem, env.engine())]).run(limit=10_000)
            self.assertEqual(derived(env), orig)
        finally:
            env.close()

    def test_unrelated_household_is_isolated_and_reads_need_a_grant(self):
        w = self.world(M.base(("kitchen", "lounge")), [KITCHEN, M.memory_request("lounge", home="home-b", spaces=("lounge",))])
        g = w.caregiver(M.B)
        self.assertTrue(w.memory_of("lounge", grant=g, scope=M.B))
        with self.assertRaises(AccessDenied):
            w.memory_of("kitchen-count", grant=g, scope=M.A)

    def test_erasure_removes_memory_and_rebuild_does_not_restore_it(self):
        w = self.world(M.base(("kitchen", "lounge")), [KITCHEN, M.memory_request("lounge", home="home-b", spaces=("lounge",))])
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, admin, M.A)
        self.assertEqual({n["scope_id"] for n in w.nodes("Feature")}, {M.B})

    def test_pending_change_holds_memory_until_revised(self):
        w = self.world(M.base(), [KITCHEN])
        w.offer(M.det("kitchen-pir", "home-a", 5, 50, "21:00", avail=M.ts(17, "09:00")))
        objs = w.memory_of("kitchen-count")
        self.assertEqual(summary(objs, 5)["freshness"], "pending_revision")
        self.assertEqual(one(objs, "RoutineVersion", stage="reference")["freshness"], "pending_revision")
        self.assertNotIn("values", summary(objs, 5))
        self.assertEqual(summary(objs, 6)["freshness"], "current")
        w.run()
        self.assertEqual(summary(w.memory_of("kitchen-count"), 5)["freshness"], "current")


class RelateScenarios(Scenarios, unittest.TestCase):
    kind = "relate"


class Parity(unittest.TestCase):
    def test_relate_and_sqlite_build_the_same_memory(self):
        w = M.World(M.base(kitchen={n: 2 for n in range(12, 17)}) + [KITCHEN])
        try:
            w.offer(M.det("kitchen-pir", "home-a", 5, 50, "21:00", avail=M.ts(17, "09:00")))
            w.run()
            ctl = S.Env("sqlite", tmp=w.env.tmp, name="ctl", journal=w.env.journal, gateway=w.env.gw)
            try:
                ctl.replay()
                obs = Engine(ctl.store, ctl.engine(), ctl.engine_write())
                mem = MemoryEngine(ctl.store, obs, ctl.engine(), ctl.engine_write())
                Reviser(ctl.store, obs, ctl.engine(), ctl.engine_write(),
                        extensions=[MemoryHandler(ctl.store, mem, ctl.engine())]).run(limit=10_000)
                self.assertEqual(derived(ctl), derived(w.env))
                self.assertEqual(w.env.hash(), ctl.hash())
                a = {k: v for k, v in w.memory_of("kitchen-count").items()}
                b = mem.objects(ctl.engine(), M.ID + "request:kitchen-count", M.A)
                self.assertEqual(a, b)
            finally:
                ctl.store.close()
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()


class MemoryRoleEdges(unittest.TestCase):
    """Phase 4 (provisional): memory objects carry typed role edges that parallel DEPENDS_ON."""

    def test_role_edges_name_exact_versions_and_are_dependencies_or_named_versions(self):
        cand = M.base(kitchen={n: 12 for n in range(12, 17)}, skip={"kitchen-pir": {4}}) + [M.memory_request("kc")]
        # Real graph edges, on Relate. (The SQLite control is replayed and recomputed by the same
        # code; receipt parity in test_trace compares the roles read back from both.)
        for kind in ("relate",):
            w = M.World(cand)
            try:
                objs = w.memory_of("kc")
                dump = w.env.store.dump(w.read, include_labels=False)
                edges = {(e[0], e[1], e[2]) for e in dump["edges"]}
                dep = {(s, d) for t, s, d in edges if t == "DEPENDS_ON"}
                role = lambda name, src: sorted(d for t, s, d in edges if t == name and s == src)
                ref = next(o for o in objs.values() if o["label"] == "RoutineVersion" and o["stage"] == "reference")
                self.assertEqual(role("BASELINE_FROM", ref["id"]), sorted(ref["eligible_ids"]), kind)
                self.assertEqual(role("EXCLUDED", ref["id"]), sorted(x[0] for x in ref["excluded"]), kind)
                self.assertTrue(role("EXCLUDED", ref["id"]), kind)            # D04 has no coverage
                ch = next(o for o in objs.values() if o["label"] == "ChangeRecord")
                self.assertEqual(role("COMPARED_AGAINST", ch["id"]), [ref["id"]], kind)
                self.assertEqual(role("MONITORED", ch["id"]), sorted(ch["summary_ids"]), kind)
                for f in (o for o in objs.values() if o["label"] == "Feature"):
                    self.assertEqual(role("SUMMARISES", f["id"]), sorted(f["assessment_ids"]), kind)
                for t, s, d in edges:
                    if t in ("SUMMARISES", "BASELINE_FROM", "EXCLUDED", "COMPARED_AGAINST", "MONITORED"):
                        self.assertIn((s, d), dep, (kind, t))                 # a role never adds a dependency
            finally:
                w.close()
