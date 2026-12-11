"""R28: the complete research-derived investigation lifecycle on the engine path.

Synthetic long-history households (_inv.py): the journalled request -> accept -> execute events
run through the revision worker, the hypothesis engine records findings, and the reads, TRACE
and the recommendation are checked as a caller sees them. Synthetic verification of declared
development rules only: no outcome here is scientific support for anything."""
from __future__ import annotations

import datetime as dt
import unittest

import _hyp as H
import _inv as I
import _mem as M
from test_science_engine import ADOPTER, adoption, registry
from unspoken.governance import privacy
from unspoken.hypothesis import investigation as INV
from unspoken.hypothesis import nbe as N
from unspoken.trace.api import ReadAPI

T = I.END + dt.timedelta(hours=18)
HOUR = dt.timedelta(hours=1)


def research(rec: dict, actor="analyst-1") -> dict[str, dict]:
    return {c["kind"]: c for c in rec["candidates"] if c["kind"] in INV.KINDS and c.get("actor") in (actor, None)}


def fams(v: dict) -> dict[str, dict]:
    return {h["family"]: h for h in v["hypotheses"]}


class CompleteLifecycle(unittest.TestCase):
    """Prerequisites met (at the exact thresholds), authorised execution, recording, lineage,
    qualification, selective revision, historical reconstruction, correction and re-investigation."""

    @classmethod
    def setUpClass(cls):
        cls.w = I.world(prior="normal", door="steady", comms_state="ok")
        cls.api = ReadAPI(cls.w.env.store, cls.w.obs, cls.w.memory, cls.w.env.journal)

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_the_lifecycle(self):
        w = self.w
        before = I.view(w)
        rec0 = before["recommendation"]
        # 1. Prerequisites met: each investigation is an executable analysis of records already held,
        #    never a new source, under the declared configuration.
        for kind, c in research(rec0).items():
            self.assertEqual((c["eligibility"], c["actor"], c["evidence_class"], c["new_source"], c["config"]),
                             ("executable_now", "analyst-1", "analysis_of_authorised_records", False,
                              "nbe-investigation-thresholds@0.1-development"), kind)
            self.assertNotIn("unmet_prerequisites", c)
        self.assertEqual(research(rec0)["sensor_health_log_review"]["source_overlap"],
                         "analysis_of_existing_device_records")
        self.assertEqual(research(rec0)["multi_week_trend_review"]["source_overlap"],
                         "reanalysis_of_existing_observations")
        # A candidate is not an execution: nothing is recorded yet.
        self.assertEqual(w.hyp.investigation_findings(w.read, I.change_key(w), H.A), [])

        # 2. Authorised execution through the evidence request lifecycle.
        req = I.run_investigation(w, "multi_week_trend_review", key="trend", at=T)
        self.assertEqual([(h["event"], h["state"], h["applied"]) for h in req["history"]],
                         [("request", "REQUESTED", True), ("accept", "ACCEPTED", True),
                          ("execute", "FULFILLED", True)])
        (fid,) = req["fulfilled_by"]
        self.assertEqual(req["outcomes"], ["support"])
        (assessed,) = req["evidence_assessment"]
        self.assertEqual({k: assessed[k] for k in ("id", "qualified", "evidence_class", "new_source")},
                         {"id": fid, "qualified": True, "evidence_class": "derived_analytical_finding",
                          "new_source": False})

        # 3. The recorded result and its lineage.
        (f,) = w.hyp.investigation_findings(w.read, I.change_key(w), H.A)
        self.assertEqual((f["id"], f["investigation_kind"], f["outcome"], f["reason"]),
                         (fid, "multi_week_trend_review", "support", "departure_persists_in_every_complete_week"))
        self.assertEqual((f["evidence_class"], f["new_source"], f["independent_corroboration"], f["is_new_evidence"]),
                         ("derived_analytical_finding", False, False, False))
        self.assertEqual((f["executed_by"], f["config"], f["config_values"]["min_baseline_days"]),
                         ("analyst-1", "nbe-investigation-thresholds@0.1-development", 21))
        self.assertEqual([w_["eligible_days"] for w_ in f["measures"]["complete_weeks"]], [7, 7])
        cr = max((n for n in w.nodes("ChangeRecord") if n["logical_id"] == I.change_key(w)), key=lambda n: n["version"])
        self.assertIn(cr["id"], f["input_ids"])
        self.assertIn(cr["baseline_id"], f["input_ids"])
        self.assertEqual(len(f["input_ids"]), 2 + 14)                      # the change, its baseline, 14 days
        lin = self.api.lineage(w.read, fid, H.A)["data"]
        labels = {n["label"] for n in lin["nodes"].values()}
        self.assertTrue({"ChangeRecord", "RoutineVersion", "Feature", "Observation", "EvidenceRequestEvent"} <= labels)
        rc = self.api.receipt(w.read, fid, H.A)["data"]
        self.assertEqual(rc["current_standing"]["fitness"], "current")
        self.assertIs(rc["conclusion"]["new_source"], False)

        # 4. Selective revision. The tested families get a version listing the finding; their
        #    states do not change; untested families are not revised.
        after = I.view(w)
        b, a = fams(before), fams(after)
        for fam in ("H1", "H2"):
            self.assertEqual(a[fam]["version"], b[fam]["version"] + 1, fam)
            (entry,) = a[fam]["analytical_findings"]
            self.assertEqual({k: entry[k] for k in ("id", "outcome", "counts_toward_state", "new_source",
                                                    "independent_corroboration", "fit_for_current_use")},
                             {"id": fid, "outcome": "support", "counts_toward_state": False, "new_source": False,
                              "independent_corroboration": False, "fit_for_current_use": True}, fam)
            self.assertEqual(entry["answer"], N.DISCRIMINATION["multi_week_trend_review"]["support"])
            for k in ("presence_status", "presence_reason", "relationship_status", "gaps", "contributions"):
                self.assertEqual(a[fam].get(k), b[fam].get(k), (fam, k))
            self.assertIn(fid, a[fam]["input_ids"])
        for fam in ("H3", "H4", "H5", "H6"):
            self.assertEqual(a[fam]["version"], b[fam]["version"], fam)
            self.assertNotIn("analytical_findings", a[fam])
        trend = research(after["recommendation"])["multi_week_trend_review"]
        self.assertEqual((trend["eligibility"], trend["reason"], trend["finding_id"], trend["priority_class"]),
                         ("not_currently_executable", "already_investigated", fid, 3))
        self.assertNotIn("multi_week_trend_review", {r["kind"] for r in after["recommendation"]["recommended"]})

        # 5. Historical reconstruction: as of before the execution, no finding and the candidate
        #    still executable; the request's history is kept.
        past = I.view(w, as_of=I.iso(T))
        self.assertTrue(all("analytical_findings" not in h for h in past["hypotheses"]))
        self.assertEqual(research(past["recommendation"])["multi_week_trend_review"]["eligibility"], "executable_now")
        self.assertEqual(w.hyp.investigation_findings(w.read, I.change_key(w), H.A, as_of=I.iso(T)), [])

        # 6. The other three investigations: each outcome as recorded, never a hypothesis state.
        got = {}
        for n, kind in enumerate(("seasonal_baseline_comparison", "sensor_health_log_review",
                                  "cross_sensor_consistency_check")):
            r = I.run_investigation(w, kind, key=f"k{n}", at=T + (n + 1) * HOUR)
            got[kind] = (r["state"], r["outcomes"])
        self.assertEqual(got, {"seasonal_baseline_comparison": ("FULFILLED", ["support"]),
                               "sensor_health_log_review": ("FULFILLED", ["contradict"]),
                               "cross_sensor_consistency_check": ("FULFILLED", ["inconclusive"])})
        found = {f["investigation_kind"]: f for f in w.hyp.investigation_findings(w.read, I.change_key(w), H.A)}
        self.assertEqual(found["cross_sensor_consistency_check"]["reason"], "change_confined_to_some_channels")
        self.assertEqual(found["sensor_health_log_review"]["measures"]["dimension"], "communication")
        self.assertIn("communication availability only", found["sensor_health_log_review"]["limitations"])
        h = fams(I.view(w))
        self.assertEqual(sorted(e["kind"] for e in h["H5"]["analytical_findings"]),
                         ["cross_sensor_consistency_check", "sensor_health_log_review"])
        self.assertEqual(h["H5"]["presence_status"], fams(before)["H5"]["presence_status"])
        self.assertEqual([e["kind"] for e in h["H4"]["analytical_findings"]], ["seasonal_baseline_comparison"])

        # 7. A correction of an input: the change is revised, the finding is no longer fit for
        #    current use (kept, with its history), and the investigation is offered again.
        late = T + 10 * HOUR
        w.offer(M.r("observation", "kitchen-pir-late-1", channel_key="kitchen-pir",
                    subject_scope={"kind": "household", "key": "home-a"},
                    event_start=I.iso(I.MON0 + 3 * I.DAY + 20 * HOUR), event_end=I.iso(I.MON0 + 3 * I.DAY + 20 * HOUR),
                    precision="second", available_at=I.iso(late), availability_basis="fixture", result="detected",
                    quality="ok", source_pointer={"kind": "fixture"}))
        w.run()
        v = I.view(w)
        old = next(e for e in fams(v)["H2"]["analytical_findings"] if e["id"] == fid)
        self.assertEqual((old["fit_for_current_use"], old["not_fit_because"]),
                         (False, ["change_record_revised", "inputs_superseded"]))
        self.assertIn(cr["id"], old["inputs_superseded"])
        again = research(v["recommendation"])["multi_week_trend_review"]
        self.assertEqual((again["eligibility"], again["previous_finding"]), ("executable_now", fid))
        self.assertEqual(self.api.receipt(w.read, fid, H.A)["data"]["current_standing"]["fitness"], "stale")
        r = I.run_investigation(w, "multi_week_trend_review", key="trend-2", at=late + HOUR)
        self.assertEqual(r["state"], "FULFILLED")
        fit = {e["id"]: e["fit_for_current_use"] for e in fams(I.view(w))["H2"]["analytical_findings"]
               if e["kind"] == "multi_week_trend_review"}
        self.assertEqual(fit, {fid: False, r["fulfilled_by"][0]: True})
        seasonal = [e for e in fams(I.view(w))["H2"]["analytical_findings"] if e["kind"] == "seasonal_baseline_comparison"]
        self.assertEqual([e["not_fit_because"] for e in seasonal], [["change_record_revised", "inputs_superseded"]])


class RefusalsAndUnmetPrerequisites(unittest.TestCase):
    """Nothing is fabricated: refused events change no state, unmet prerequisites record no
    finding, withdrawal and erasure are honoured."""

    @classmethod
    def setUpClass(cls):
        cls.w = I.world(door="steady", comms_state="ok",
                        extra=[M.revoke(I.ANALYST_2, I.iso(I.END + 12 * HOUR)),
                               M.grant("carer-1", ("run_investigation",), role="caregiver", key="grant-carer-1-inv")])

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def last(self, r):
        return r["history"][-1]

    def test_a_candidate_with_unmet_prerequisites_cannot_be_requested(self):
        c = research(I.view(self.w)["recommendation"])["seasonal_baseline_comparison"]
        self.assertEqual((c["eligibility"], c["unmet_prerequisites"], c["evidence_class"]),
                         ("requires_external_availability", ["same_season_history:eligible_days=0<14"],
                          "request_for_unavailable_records"))
        r = I.run_investigation(self.w, "seasonal_baseline_comparison", key="u1", at=T)
        self.assertEqual(r, {"state": None, "refused": "candidate_not_executable_in_recommendation"})

    def test_execution_needs_acceptance_the_candidate_actor_and_authority(self):
        r = I.run_investigation(self.w, "multi_week_trend_review", key="u2", accept=False, at=T + HOUR)
        self.assertEqual((r["state"], self.last(r)["refusal"]), ("REQUESTED", "transition_not_allowed:REQUESTED->execute"))
        # carer-1 holds run_investigation too, but is not the actor the request names.
        r = I.run_investigation(self.w, "multi_week_trend_review", key="u3", executor="carer-1", at=T + 2 * HOUR)
        self.assertEqual((r["state"], self.last(r)["refusal"]), ("ACCEPTED", "executor_is_not_the_candidate_actor"))
        # Withdrawn authority: analyst-2 was authorised at the recommendation's cut-off, not at execution.
        r = I.run_investigation(self.w, "multi_week_trend_review", key="u4", actor="analyst-2", at=T + 3 * HOUR)
        self.assertEqual((r["state"], self.last(r)["refusal"], r["fulfilled_by"]),
                         ("ACCEPTED", "actor_not_authorised:grant_revoked", []))

    def test_an_investigation_is_never_fulfilled_by_supplied_evidence(self):
        w = self.w
        rec = I.view(w)["recommendation"]
        w.offer(I.evreq("u5-1", "u5", "request", "carer-3", at=T + 4 * HOUR, recommendation_id=[rec["id"]],
                        candidate_kind="sensor_health_log_review", change_key=I.change_key(w),
                        candidate_actor="analyst-1"))
        w.run()
        w.offer(I.evreq("u5-2", "u5", "accept", "inst-2", at=T + 4 * HOUR + dt.timedelta(minutes=5)))
        w.run()
        w.offer(I.evreq("u5-3", "u5", "fulfil", "inst-2", at=T + 4 * HOUR + dt.timedelta(minutes=10),
                        evidence_ids=[rec["id"]]))
        w.run()
        r = I.request(w, "u5")
        self.assertEqual((r["state"], self.last(r)["refusal"]), ("ACCEPTED", "investigation_is_fulfilled_by_execution"))

    def test_only_an_investigation_can_be_executed(self):
        r = I.run_investigation(self.w, "clarify_routine_change", key="u6", actor="carer-1", at=T + 5 * HOUR)
        self.assertEqual((r["state"], self.last(r)["refusal"]), ("ACCEPTED", "candidate_not_an_investigation"))

    def test_prerequisites_are_rechecked_at_execution(self):
        w = self.w
        stricter = {**INV.CONFIG, "version": "test-baseline-22",
                    "values": {**INV.CONFIG["values"], "min_baseline_days": 22}}
        w.hyp.investigation_config = stricter
        try:
            r = I.run_investigation(w, "multi_week_trend_review", key="u7", at=T + 6 * HOUR)
        finally:
            w.hyp.investigation_config = None
        self.assertEqual((r["state"], r["reason"], r["fulfilled_by"], self.last(r)["applied"]),
                         ("UNOBTAINABLE", "prerequisite:comparable_history:baseline_days=21<22", [], True))
        self.assertEqual([f for f in w.hyp.investigation_findings(w.read, I.change_key(w), H.A)
                          if f["request_key"] == "u7"], [])

    def test_z_erasure_removes_findings(self):
        w = self.w
        r = I.run_investigation(w, "sensor_health_log_review", key="u8", at=T + 7 * HOUR)
        self.assertEqual(r["state"], "FULFILLED")
        self.assertTrue([n for n in w.nodes("InvestigationFinding") if n["scope_id"] == H.A])
        privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, w.env.grant("system_engine", "admin", kinds=()), H.A)
        self.assertEqual([n["id"] for n in w.nodes("InvestigationFinding") if n["scope_id"] == H.A], [])


class ContradictionsAndUrgency(unittest.TestCase):
    """The same season one year earlier shows the same drop; every kitchen channel dropped and
    their independence is verified; communication was interrupted; an urgent help signal is open."""

    @classmethod
    def setUpClass(cls):
        cls.w = I.world(prior="low", door="drops", comms_state="failed", signal=True,
                        extra=[I.channel_independence()])

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_outcomes_and_the_urgent_obligation(self):
        w = self.w
        rec = I.view(w)["recommendation"]
        self.assertEqual((rec["status"], rec["recommended"][0]["kind"]), ("urgent_obligation_first", N.URGENT_KIND))
        got = {}
        for n, kind in enumerate(("seasonal_baseline_comparison", "cross_sensor_consistency_check",
                                  "sensor_health_log_review")):
            r = I.run_investigation(w, kind, key=f"c{n}", at=T + n * HOUR)
            got[kind] = (r["state"], r["outcomes"])
        self.assertEqual(got, {"seasonal_baseline_comparison": ("FULFILLED", ["contradict"]),
                               "cross_sensor_consistency_check": ("FULFILLED", ["contradict"]),
                               "sensor_health_log_review": ("FULFILLED", ["support"])})
        found = {f["investigation_kind"]: f for f in w.hyp.investigation_findings(w.read, I.change_key(w), H.A)}
        self.assertEqual(found["cross_sensor_consistency_check"]["reason"],
                         "concurrent_change_across_verified_independent_channels")
        indep = found["cross_sensor_consistency_check"]["measures"]["independence"]
        self.assertTrue(all(indep.values()))
        self.assertTrue(set(indep.values()) <= set(found["cross_sensor_consistency_check"]["input_ids"]))
        self.assertEqual(found["seasonal_baseline_comparison"]["measures"]["recurrence_share"], 1.0)
        after = I.view(w)["recommendation"]
        self.assertEqual((after["status"], after["recommended"][0]["kind"]), ("urgent_obligation_first", N.URGENT_KIND))
        self.assertEqual({f["presence_status"] for f in I.view(w)["hypotheses"]}, {"unresolved"})


class ScientificQualification(unittest.TestCase):
    """An admitted boundary narrows what an investigation answers; the finding records the
    narrowed question and the scientific basis, and does not reach the narrowed-away family."""

    def test_the_finding_answers_only_the_suitable_question(self):
        reg = registry()
        self.addCleanup(reg.close)
        h = reg.content_hash()
        w = I.world(extra=[ADOPTER])
        self.addCleanup(w.close)
        w.hyp.science = {h: reg}
        w.offer(adoption(h))
        w.run()
        before = fams(I.view(w))
        c = research(I.view(w)["recommendation"])["multi_week_trend_review"]
        self.assertEqual((c["tests"], [u["part"] for u in c["scientific_narrowing"]]),
                         ([["H2", "presence"]], [["H1", "presence"]]))
        r = I.run_investigation(w, "multi_week_trend_review", key="s1", at=T + 2 * HOUR)
        (f,) = w.hyp.investigation_findings(w.read, I.change_key(w), H.A)
        self.assertEqual((r["state"], f["tests"]), ("FULFILLED", [["H2", "presence"]]))
        self.assertEqual([u["part"] for u in f["scientific_narrowing"]], [["H1", "presence"]])
        self.assertEqual(f["science_basis"]["registry_hash"], h)
        after = fams(I.view(w))
        self.assertEqual(after["H1"]["version"], before["H1"]["version"])
        self.assertNotIn("analytical_findings", after["H1"])
        self.assertEqual([e["id"] for e in after["H2"]["analytical_findings"]], [f["id"]])


if __name__ == "__main__":
    unittest.main()
