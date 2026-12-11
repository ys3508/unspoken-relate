import sys, os, json
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
sys.path.insert(0, "/Users/sissi/Desktop/unspoken-gate3-review/tests/v2")
import _mem as M, _support as S
from unspoken.whatif import branch as B, engine as W
from unspoken.governance.gateway import AccessDenied
R = {}
w = M.World(M.base(("kitchen", "hall", "lounge")) + [M.memory_request("mreq")], care=True, hypothesis=True, in_memory=True)
e = w.env; g = w.caregiver(M.A)
fp = lambda: W.fingerprint(e.store, e.journal, e.gw)
run = lambda op, grant=g, scope=M.A: W.what_if(e.store, e.journal, e.gw, grant, scope, op)
# D1 failed substitution
b0 = fp(); r = run(B.Operation("substitution", {"key": ["context_fact", "no-such-record"], "fields": {"value": "x"}}))
R["D1 failed substitution"] = (r.get("status"), r.get("reason"), "comparison" in r, fp() == b0)
# D2 isolation across kinds
iso = {}
for op in (B.Operation("baseline"), B.Operation("source_ablation", {"channel_key": "hall-pir"}), B.Operation("modality_ablation", {"modality": "motion"}),
           B.Operation("horizon_replay", {"seq": 20}), B.Operation("capability", {})):
    b = fp(); rr = run(op); iso[op.kind] = (rr.get("status"), rr.get("result_kind"), fp() == b)
R["D2/D5/F1 isolation, replay label, capability"] = iso
# D3 another household's grant
gb = w.caregiver(M.B, actor="carer-b"); b = fp(); r = run(B.Operation("baseline"), grant=gb, scope=M.A)
R["D3 foreign grant"] = (r.get("status"), r.get("reason"), fp() == b)
# D4 withdrawn subject
e.gw.withdraw_consent(M.A, e.journal) if "journal" in e.gw.withdraw_consent.__code__.co_varnames else e.gw.withdraw_consent(M.A)
try: r = run(B.Operation("baseline")); R["D4 withdrawn"] = (r.get("status"), r.get("reason"))
except AccessDenied as x: R["D4 withdrawn"] = ("raised AccessDenied", getattr(x, "code", ""))
# E1 foreign vs nonexistent change key (evidence requests), fresh world
w.close()
w2 = M.World(M.base(("kitchen", "lounge")) + [M.memory_request("mreq"), M.memory_request("mb", home="home-b", spaces=("lounge",))], care=True, hypothesis=True, in_memory=True)
ga = w2.caregiver(M.A)
fk = [c["logical_id"] for c in w2.env.store.select(w2.read, "ChangeRecord", [("scope_id", "=", M.B)], scope_ids=[M.B])][0]
def call(key, scope):
    try: return ("ok", len(w2.hyp.evidence_requests(ga, key, scope)))
    except Exception as x: return (type(x).__name__, getattr(x, "code", str(x))[:50])
R["E1 foreign key, own scope"] = call(fk, M.A); R["E1 nonexistent key, own scope"] = call(M.ID + "mem_change:nope", M.A); R["E1 foreign scope"] = call(fk, M.B)
w2.close()
# G3-09 own pre-fix reproduction: retract a product-constraint boundary, then ask for boundaries
from test_science_engine import registry, REL
from unspoken.science import governance as G, registry as RG
reg = registry()
b = next(x for x in reg.nodes("InferenceBoundary") if x.get("boundary_kind") == "product_constraint")
G.grant_authority(reg, release=REL, actor_id="editor-1", operations=["record_correction"], effective_from="2026-01-01")
before = [x["id"] for x in RG.get_boundaries(reg, modality=b.get("modality"), scenario=b["scenario_key"]) if x["logical_id"] == b["logical_id"]] if "logical_id" in b else None
out = G.record_correction(reg, subject_id=b["id"], actor_id="editor-1", reason="probe retraction", at="2026-06-03", release=REL, retract=True)
after = [(x["id"], x.get("review_status")) for x in RG.get_boundaries(reg, modality=b.get("modality"), scenario=b["scenario_key"]) if x.get("logical_id", x["id"].split("@")[0]) == b.get("logical_id", b["id"].split("@")[0])]
R["G3-09 retracted boundary still returned"] = {"boundary": b["id"], "after_retraction": after}
reg.close()
for k, v in R.items(): print(k, "=>", json.dumps(v, default=str))
