import sys, os, json
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
root = os.environ["ROOT"]; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
import _hyp as H, _mem as M
from unspoken.trace import lineage as L
hw = H.world(H.PHASE6_GRANTS, in_memory=True)
v = H.view(hw); rec = v["recommendation"]; ck = v["change_key"]
n0 = len(hw.nodes("Hypothesis"))
hw.offer(H.evreq("p1", "rq-p", "request", "carer-3", recommendation_id=[rec["id"]], candidate_kind="verify_device_coverage", change_key=ck, family="H5")); hw.run()
hw.offer(H.evreq("p2", "rq-p", "accept", "inst-2", at="18:10")); hw.run()
n1 = len(hw.nodes("Hypothesis"))
hw.offer(H.fact("unrel", "routine_change", by="carer-1", hhmm="18:15")); hw.run()
out = hw.offer(H.evreq("p3", "rq-p", "fulfil", "inst-2", at="18:30", evidence_ids=[H.ID + "context:unrel@1"]))[0]; hw.run()
reqs = hw.hyp.evidence_requests(hw.read, ck, H.A)
print("[E2] request/accept moved hypotheses:", n0 != n1, "| fulfil outcome:", out.outcome, out.reason,
      "| requests:", [(r["id"].split(":")[-1], r["state"], r.get("is_evidence"), [(a["id"].split(":")[-1], a.get("qualified")) for a in r.get("evidence_assessment", [])]) for r in reqs])
print("[E2] H5 after unrelated fulfilment:", H.fam(H.view(hw), "H5").get("presence_status"))
fs = sorted([n for n in hw.env.store.select(hw.read, "Feature", [("scope_id", "=", H.A)], scope_ids=[H.A]) if "kitchen" in n.get("spaces", [])], key=lambda n: n["id"])[:2]
sa = L.shared_ancestry(hw.env.store, hw.read, [f["id"] for f in fs], H.A)
print("[E3] pair keys:", {k: v for k, v in sa["pairs"][0].items() if k not in ("shared_evidence", "shared_by_role", "a", "b")})
hw.close()
