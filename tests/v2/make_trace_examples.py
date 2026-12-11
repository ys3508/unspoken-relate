"""Write the frontend contract's example responses by running the real engines on a synthetic
world. Not a test module. Every value comes from the implementation; nothing is hand-written.

    python tests/v2/make_trace_examples.py <out-dir>
"""
import datetime as dt
import json
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).parent), str(pathlib.Path(__file__).parents[2] / "src")]
import _care as C  # noqa: E402
import _mem as M  # noqa: E402
from unspoken.governance import privacy  # noqa: E402
from unspoken.governance.gateway import AccessDenied  # noqa: E402
from unspoken.trace.api import ReadAPI  # noqa: E402

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
CLOCK = lambda: dt.datetime(2026, 3, 18, 12, 0, tzinfo=dt.timezone.utc)   # fixed: examples reproducible


def dump(name, obj):
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n")


kc = M.memory_request("kc")
hall = M.memory_request("hall", spaces=("hall",))
w = M.World(M.base(("kitchen", "hall", "lounge"), kitchen={n: 12 for n in range(12, 17)}, skip={"hall-pir": {4}})
            + [kc, hall, M.memory_request("lounge", home="home-b", spaces=("lounge",))])
api = ReadAPI(w.env.store, w.obs, w.memory, w.env.journal, clock=CLOCK)
g = w.read
objs = w.memory_of("kc")
pick = lambda label, **kw: next(o for o in objs.values() if o["label"] == label and all(o.get(k) == v for k, v in kw.items()))
day = lambda n, key="kc": next(o for o in w.memory_of(key).values()
                              if o["label"] == "Feature" and o["window"][0].startswith(M.day(n)))
ch, ref, d5, d12 = pick("ChangeRecord", comparison="reference"), pick("RoutineVersion", stage="reference"), day(5), day(12)

dump("01_capabilities", api.capabilities())
dump("02_memory_objects_current", api.memory_objects(g, M.ID + "request:kc", M.A))
dump("03_receipt_change_record_current", api.receipt(g, ch["id"], M.A))
hall_ref = next(o for o in w.memory_of("hall").values() if o["label"] == "RoutineVersion" and o["stage"] == "reference")
dump("04_receipt_baseline_with_excluded_day", api.receipt(g, hall_ref["id"], M.A))
dump("05_lineage_day_summary", api.lineage(g, d12["id"], M.A))
dump("06_explain_observation_assessment", api.explain(g, d12["assessment_ids"][0], M.A))
dump("07_coverage_day", api.coverage(g, M.A, "presence", "kitchen", M.ts(4), M.ts(5), M.ts(17)))
dump("08_monitoring_summary", api.monitoring_summary(g, M.A, M.ts(12), M.ts(13), M.ts(17)))
dump("09_shared_ancestry", api.shared_ancestry(g, [day(3)["id"], day(5)["id"], day(3, "hall")["id"]], M.A))

w.offer(M.det("kitchen-pir", "home-a", 5, 50, "21:00", avail=M.ts(17, "09:00")))
dump("10_memory_objects_pending_revision", api.memory_objects(g, M.ID + "request:kc", M.A))
dump("11_receipt_pending_revision", api.receipt(g, d5["id"], M.A))
w.run()
dump("12_receipt_superseded_history", api.receipt(g, d5["id"], M.A))
dump("13_receipt_revised_current", api.receipt(g, day(5)["id"], M.A))
dump("14_memory_objects_historical_as_of", api.memory_objects(g, M.ID + "request:kc", M.A, as_of=M.ts(17)))

objs = w.memory_of("kc")                                  # fresh: after the revision
w.env.store.mark_stale_ids(w.env.engine_write(), [day(13)["id"]], "revision_failed")
dump("15_receipt_stale_input", api.receipt(g, pick("ChangeRecord", comparison="reference")["id"], M.A))

b_day = next(o for o in w.memory_of("lounge", scope=M.B).values() if o["label"] == "Feature")
other = w.caregiver(M.B, actor="carer-b")
try:
    api.receipt(other, ch["id"], M.A)
except (AccessDenied, LookupError) as e:
    dump("16_error_other_household", api.error(e))
privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, w.env.grant("system_engine", "admin", kinds=()), M.A)
try:
    api.receipt(g, ch["id"], M.A)
except (AccessDenied, LookupError) as e:
    dump("17_error_after_erasure", api.error(e))
dump("18_receipt_other_household_after_erasure", api.receipt(g, b_day["id"], M.B))
w.close()

# ---- Phase 5 care reads (synthetic policy synthetic-care@0.1; nothing is sent) ----------------
URG = C.case_key("URGENT_VERIFY")
cw = C.world(signal=False, sources=("help-bath", "kc"))
capi = ReadAPI(cw.env.store, cw.obs, cw.memory, cw.env.journal, clock=CLOCK, care=cw.care)
req = C.ID + "request:care-a"
dump("19_capabilities_with_care", capi.capabilities())
dump("20_care_review_only", capi.care_view(cw.read, req, C.A))
cw.offer(C.help_signal(avail=M.ts(17, "09:00")))
dump("21_care_pending_revision", capi.care_view(cw.read, req, C.A))
cw.run()
dump("22_care_urgent_verify_open", capi.care_view(cw.read, req, C.A))
dump("23_care_historical_as_of", capi.care_view(cw.read, req, C.A, as_of=M.ts(17)))
cw.offer(C.event("ack", URG, "acknowledge", "carer-1", at="10:00"),
         C.event("ack-sys", URG, "acknowledge", "system", at="10:05"),
         C.event("sv", URG, "start_verification", "carer-1", at="10:10"),
         C.event("out", URG, "verified_outcome", "carer-1", at="10:40", verification_scope=["bathroom"],
                 source_kind="direct_observation", outcome="safe_verified"))
cw.run()
dump("24_care_case_history", capi.care_case_history(cw.read, URG, C.A))
dec = cw.care.read(cw.read, req, C.A)["decision"]
dump("25_receipt_care_decision", capi.receipt(cw.read, dec["id"], C.A))
dump("26_care_policy", capi.care_policy("synthetic-care", "0.1"))
cw.close()

# ---- Phase 6 hypotheses and next best evidence (rules hyp/0.1 and nbe/0.1, unvalidated) ----------
import _hyp as H  # noqa: E402

hw = H.world()
hapi = ReadAPI(hw.env.store, hw.obs, hw.memory, hw.env.journal, clock=CLOCK, care=hw.care, hypothesis=hw.hyp)
ck = sorted({n["change_key"] for n in hw.nodes("Hypothesis")})[0]
dump("27_capabilities_with_hypotheses", hapi.capabilities())
dump("28_hypotheses_ambiguous_change", hapi.hypotheses(hw.read, ck, H.A))
hw.offer(H.fact("r1", "routine_change", by="carer-1"))
dump("29_hypotheses_pending_revision", hapi.hypotheses(hw.read, ck, H.A))
hw.run()
hw.offer(H.fact("r2", "routine_change", by="carer-1", frm=12), H.fact("r3", "routine_change", "absent", by="carer-2"),
         H.fact("v1", "visitor_present", by="carer-1"), H.fact("x1", "environment_change", by="neighbour-9"))
hw.run()
dump("30_hypotheses_conflict_shared_source_unverified", hapi.hypotheses(hw.read, ck, H.A))
dump("31_hypotheses_historical_as_of", hapi.hypotheses(hw.read, ck, H.A, as_of=M.ts(17, "06:00")))
h2 = next(h for h in hw.hyp.read(hw.read, ck, H.A)["hypotheses"] if h["family"] == "H2")
dump("32_hypothesis_history", hapi.hypothesis_history(hw.read, h2["id"].split("@")[0], H.A))
dump("33_receipt_hypothesis", hapi.receipt(hw.read, h2["id"], H.A))
rec = hw.hyp.read(hw.read, ck, H.A)["recommendation"]
dump("34_receipt_evidence_recommendation", hapi.receipt(hw.read, rec["id"], H.A))
try:
    hapi.hypotheses(hw.caregiver(M.B, actor="carer-b"), ck, H.A)
except AccessDenied as e:
    dump("35_error_hypotheses_other_household", ReadAPI.error(e))
hw.close()

uw = H.world(signal=True)
uapi = ReadAPI(uw.env.store, uw.obs, uw.memory, uw.env.journal, clock=CLOCK, care=uw.care, hypothesis=uw.hyp)
dump("36_hypotheses_urgent_obligation_first", uapi.hypotheses(uw.read, ck, H.A))
uw.close()

nw = H.world(extra=[M.grant("carer-1", ("report_context",), role="caregiver"),
                    H.fact("u1", "household_unoccupied", "true", by="carer-1", state="independently_verified",
                           frm=10, to=17, at=16)], actors=False)
napi = ReadAPI(nw.env.store, nw.obs, nw.memory, nw.env.journal, clock=CLOCK, care=nw.care, hypothesis=nw.hyp)
dump("37_hypotheses_not_applicable_and_unauthorised_candidates", napi.hypotheses(nw.read, ck, H.A))
nw.close()

aw = H.world(actors=False)
aapi = ReadAPI(aw.env.store, aw.obs, aw.memory, aw.env.journal, clock=CLOCK, care=aw.care, hypothesis=aw.hyp)
dump("38_hypotheses_abstain", aapi.hypotheses(aw.read, ck, H.A))
aw.close()

# ---- Phase 6 completion: coverage verification, verified independence, evidence requests ---------
pw = H.world(extra=H.PHASE6_GRANTS, policy=("synthetic-care", "0.3"))
papi = ReadAPI(pw.env.store, pw.obs, pw.memory, pw.env.journal, clock=CLOCK, care=pw.care, hypothesis=pw.hyp)
prec = pw.hyp.read(pw.read, ck, H.A)["recommendation"]
pw.offer(H.evreq("e1", "rq-1", "request", "carer-3", recommendation_id=[prec["id"]],
                 candidate_kind="verify_device_coverage", change_key=ck, family="H5"))
pw.run()
pw.offer(H.evreq("e2", "rq-1", "accept", "inst-2", at="18:10"))
dump("39_evidence_requests_pending", papi.evidence_requests(pw.read, ck, H.A))
pw.run()
cv = H.ID + "coverage_verification:cv1@1"
pw.offer(H.coverage_ver("cv1", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="18:20"))
pw.run()
pw.offer(H.evreq("e3", "rq-1", "fulfil", "inst-2", at="18:30", evidence_ids=[cv]))
pw.run()
dump("40_evidence_requests_fulfilled", papi.evidence_requests(pw.read, ck, H.A))
dump("41_hypotheses_coverage_verified_impairment", papi.hypotheses(pw.read, ck, H.A))
pw.offer(H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", by="carer-2"),
         H.independence_ver("iv1"))
pw.run()
dump("42_hypotheses_verified_independent_reporters", papi.hypotheses(pw.read, ck, H.A))
dump("43_care_policy_03_coverage_lost_from_verification", papi.care_view(pw.read, H.ID + "request:care-a", H.A))
dump("44_care_policy_03", papi.care_policy("synthetic-care", "0.3"))
req_id = papi.evidence_requests(pw.read, ck, H.A)["data"][0]["id"]
dump("45_receipt_evidence_request", papi.receipt(pw.read, req_id, H.A))
pw.close()

# ---- Phase 7 R28: research-derived investigation lifecycle (long-history household) ---------------
import _inv as I  # noqa: E402

iw = I.world(door="steady", comms_state="ok")
iapi = ReadAPI(iw.env.store, iw.obs, iw.memory, iw.env.journal, clock=CLOCK, hypothesis=iw.hyp)
ik, it = I.change_key(iw), I.END + dt.timedelta(hours=18)
dump("46_hypotheses_investigations_executable", iapi.hypotheses(iw.read, ik, H.A))
I.run_investigation(iw, "multi_week_trend_review", key="trend", at=it)
I.run_investigation(iw, "sensor_health_log_review", key="health", at=it + dt.timedelta(hours=1))
dump("47_evidence_requests_investigation_executed", iapi.evidence_requests(iw.read, ik, H.A))
dump("48_investigation_findings", iapi.investigation_findings(iw.read, ik, H.A))
dump("49_hypotheses_with_analytical_findings", iapi.hypotheses(iw.read, ik, H.A))
ifid = iapi.investigation_findings(iw.read, ik, H.A)["data"][0]["id"]
dump("50_receipt_investigation_finding", iapi.receipt(iw.read, ifid, H.A))
iw.offer(M.r("observation", "kitchen-pir-late-1", channel_key="kitchen-pir",
             subject_scope={"kind": "household", "key": "home-a"},
             event_start=I.iso(I.MON0 + 3 * I.DAY + dt.timedelta(hours=20)),
             event_end=I.iso(I.MON0 + 3 * I.DAY + dt.timedelta(hours=20)), precision="second",
             available_at=I.iso(it + dt.timedelta(hours=8)), availability_basis="fixture", result="detected",
             quality="ok", source_pointer={"kind": "fixture"}))
dump("51_investigation_findings_pending_revision", iapi.investigation_findings(iw.read, ik, H.A))
iw.run()
dump("52_investigation_findings_not_fit_after_correction", iapi.investigation_findings(iw.read, ik, H.A))
dump("53_investigation_findings_historical", iapi.investigation_findings(iw.read, ik, H.A, as_of=I.iso(it + dt.timedelta(minutes=30))))
iw.close()
print("wrote", len(list(OUT.glob("*.json"))), "examples to", OUT)
