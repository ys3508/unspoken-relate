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
print("wrote", len(list(OUT.glob("*.json"))), "examples to", OUT)
