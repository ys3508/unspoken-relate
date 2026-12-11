import sys, os, json, datetime as dt
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
root = os.environ["ROOT"]; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
R = {}
def probe(name):
    def d(fn):
        try: R[name] = fn()
        except Exception as x: R[name] = f"ERROR {type(x).__name__}: {str(x)[:140]}"
    return d
from test_science_engine import registry, REL
from unspoken.science import governance as G, registry as RG
def refuse(fn):
    try: return f"ACCEPTED {str(fn())[:80]}"
    except Exception as x: return f"refused:{getattr(x, 'code', None) or str(x)[:80]}"
@probe("A1 synthetic-fixture review cannot gain policy approval")
def _():
    reg = registry()
    G.grant_authority(reg, release=REL, actor_id="rv", operations=["review_scientific_claim"], effective_from="2026-01-01")
    G.grant_authority(reg, release=REL, actor_id="ap", operations=["approve_policy_scope"], effective_from="2026-01-01")
    for key in ("SE-R05", "SE-R11", "SE-R12"):
        it = next(i for i in reg.nodes("ReconciliationItem") if i["item_key"] == key)
        G.review(reg, subject_id=it["id"], reviewer_id="rv", conclusion="resolved", eligible_uses=[], sections=["s"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-01", release=REL)
    claim = sorted(reg.nodes("ScientificClaim", {"scenario_key": "S9", "layer": "MEASUREMENT"}), key=lambda n: n["id"])[0]
    wrong_depth = refuse(lambda: G.review(reg, subject_id=claim["id"], reviewer_id="rv", conclusion="approved_for_scope", eligible_uses=["policy_consideration"], sections=["s"], review_depth="FULL_TEXT", limitations="x", at="2026-06-02", release=REL))
    out = G.review(reg, subject_id=claim["id"], reviewer_id="rv", conclusion="approved_for_scope", eligible_uses=["policy_consideration"], sections=["s"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-02", release=REL)
    appr = refuse(lambda: G.approve_policy_scope(reg, subject_id=out["subject_id"], approver_id="ap", scope="care", at="2026-06-03", release=REL))
    self_appr = refuse(lambda: G.approve_policy_scope(reg, subject_id=out["subject_id"], approver_id="rv", scope="care", at="2026-06-03", release=REL))
    return {"non-synthetic depth on synthetic content": wrong_depth, "policy approval of synthetic review": appr, "approval by reviewer": self_appr}
@probe("A3 superseded (retracted) version stays retrievable")
def _():
    reg = registry(); G.grant_authority(reg, release=REL, actor_id="ed", operations=["record_correction"], effective_from="2026-01-01")
    c = sorted(reg.nodes("ScientificClaim"), key=lambda n: n["id"])[0]
    G.record_correction(reg, subject_id=c["id"], actor_id="ed", reason="probe", at="2026-06-03", release=REL, retract=True)
    old = RG.explain_scientific_context(reg, c["id"]); vers = sorted(n["id"] for n in reg.nodes("ScientificClaim") if n["id"].split("@")[0] == c["id"].split("@")[0])
    return {"versions": vers, "old version explainable": bool(old), "old status": (old.get("object") or old).get("review_status") if isinstance(old, dict) else None}
import _mem as M, _hyp as H
from unspoken.audit import selfaudit as SA
from unspoken.capability import planning as P
from unspoken.whatif import branch as B, engine as W
CUT = dt.datetime(2026, 3, 17, tzinfo=dt.timezone.utc)
w = M.World(M.base(("kitchen", "hall")) + [M.memory_request("mreq")], care=True, hypothesis=True, in_memory=True)
@probe("F1 self-audit writes nothing")
def _():
    h = w.env.hash(); rep = SA.self_audit(w.env.store, w.read, M.A, cutoff=CUT)
    return {"unchanged": w.env.hash() == h, "gap kinds": sorted({g["kind"] for g in rep["gaps"]}), "resident statement": "no statement about the resident" in rep["statement"]}
@probe("F2 planning ↔ What-if capability consistency")
def _():
    rep = SA.self_audit(w.env.store, w.read, M.A, cutoff=CUT); q = rep["sensing_questions"]
    cand = {"id": "kitchen-extra", "modality": "motion", "property": "presence", "spaces": ["kitchen"], "feasibility": "high", "privacy_intrusion": "medium", "cost_band": "low"}
    plan = P.plan([cand], q)["candidates"][0]
    recs = P.capability_records(cand, release=M.REL, home="home-a", valid_from=M.ts(17, "20:00"), cover_from=M.ts(17, "20:00"), cover_to=M.ts(18))
    b = W.fingerprint(w.env.store, w.env.journal, w.env.gw)
    wi = W.what_if(w.env.store, w.env.journal, w.env.gw, w.caregiver(M.A), M.A, B.Operation("capability", {"records": recs}))
    placed = sorted({r.get("spatial_scope") for r in recs if r.get("entity_type") == "placement"})
    return {"plan unresolved": plan.get("unresolved_coverage"), "plan spaces": cand["spaces"], "whatif status": wi.get("status"),
            "whatif added kinds": sorted({k[0] for k in wi.get("changes", {}).get("added", [])}), "placement spaces": placed,
            "spaces consistent": placed == cand["spaces"], "authoritative unchanged": W.fingerprint(w.env.store, w.env.journal, w.env.gw) == b}
w.close()
hw = H.world(H.PHASE6_GRANTS, in_memory=True)
@probe("E2 request/accept is not evidence; unrelated fulfilment does not qualify")
def _():
    v = H.view(hw); rec = v["recommendation"]; ck = v["change_key"]
    n0 = len(hw.nodes("Hypothesis"))
    o1 = hw.offer(H.evreq("p1", "rq-p", "request", "carer-3", recommendation_id=[rec["id"]], candidate_kind="verify_device_coverage", change_key=ck, family="H5")); hw.run()
    o2 = hw.offer(H.evreq("p2", "rq-p", "accept", "inst-2", at="18:10")); hw.run()
    n1 = len(hw.nodes("Hypothesis"))
    hw.offer(H.fact("unrel", "routine_change", by="carer-1", hhmm="18:15")); hw.run()
    o3 = hw.offer(H.evreq("p3", "rq-p", "fulfil", "inst-2", at="18:30", evidence_ids=[H.ID + "context:unrel@1"])); hw.run()
    r = [x for x in hw.hyp.evidence_requests(hw.read, ck, H.A) if "rq-p" in x["id"]]
    r = r[0] if r else {}
    return {"outcomes": [o[0].outcome for o in (o1, o2, o3)], "hypothesis versions unchanged by request/accept": n0 == n1, "state": r.get("state"),
            "is_evidence": r.get("is_evidence"), "assessment": [(a["id"].split(":")[-1], a.get("qualified")) for a in r.get("evidence_assessment", [])],
            "H5 presence": H.fam(H.view(hw), "H5").get("presence_status")}
@probe("E4 NBE determinism")
def _():
    a, b = H.view(hw)["recommendation"], H.view(hw)["recommendation"]
    return {"identical reads": json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str), "status": a.get("status")}
hw.close()
@probe("E4 abstention without authorised actors")
def _():
    nw = H.world(actors=False, in_memory=True)
    try: r = H.view(nw)["recommendation"]; return {"status": r.get("status"), "reason": r.get("abstain_reason")}
    finally: nw.close()
for k, v in R.items(): print(k, "=>", json.dumps(v, default=str)[:330])
