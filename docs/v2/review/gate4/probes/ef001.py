import sys, os, json
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
root = os.environ["ROOT"]; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
import _mem as M
from unspoken.trace import lineage as L
from unspoken.hypothesis import independence as I
w = M.World(M.base(("kitchen", "hall"), kitchen={5: 0}) + [M.memory_request("kc"), M.memory_request("hc", spaces=("hall",))], in_memory=True)
st, g = w.env.store, w.read
F = {}
for n in st.select(g, "Feature", [("scope_id", "=", M.A)], scope_ids=[M.A]):
    F[(n["spaces"][0], n["event_start_utc"].day, n["version"])] = n
pick = lambda sp, d: max((v for k, v in F.items() if k[0] == sp and k[1] == d), key=lambda n: n["version"])
A_ = [n for n in st.select(g, "ObservationAssessment", [("scope_id", "=", M.A)], scope_ids=[M.A]) if n.get("spatial_scope") == "kitchen"]
k3 = pick("kitchen", 3); oa3 = next(a for a in A_ if a["event_start_utc"].day == 3 and a["id"] in {d for _, d in st.edges_from(g, [k3["id"]], ("DEPENDS_ON",), scope_ids=[M.A])} ) if hasattr(st, "edges_from") else None
def cat(ids):
    sa = L.shared_ancestry(st, g, ids, M.A); p = sa["pairs"][0]
    return {"overlap_status": L.overlap_status(p), "interpret": I.interpret(p), "interpret_if_verified": I.interpret(p, frozenset({(p["a"], p["b"])})),
            "ev_ch": p.get("shared_evidence_channels"), "any_ch": p.get("shared_channels"), "complete": p.get("lineage_complete")}
R = {}
R["C1 shared original evidence (summary vs its own assessment)"] = cat([k3["id"], oa3["id"]]) if oa3 else "NOT RUN"
R["C2 shared direct channel (kitchen D3 vs D4)"] = cat([pick("kitchen", 3)["id"], pick("kitchen", 4)["id"]])
R["C3 coverage-only overlap (kitchen D5 zero detections vs D4)"] = cat([pick("kitchen", 5)["id"], pick("kitchen", 4)["id"]])
R["C4 distinct direct sources (kitchen D3 vs hall D3)"] = cat([pick("kitchen", 3)["id"], pick("hall", 3)["id"]])
base = {"a": "x", "b": "y", "lineage_complete": True, "shared_by_role": {}, "shared_derived": [], "shared_direct_channels": [], "shared_direct_devices": [],
        "shared_evidence_channels": [], "shared_evidence_devices": [], "shared_channels": [], "shared_devices": []}
R["C5 incomplete lineage"] = L.overlap_status({**base, "lineage_complete": False})
R["C6a two channels, one device (evidence)"] = L.overlap_status({**base, "shared_evidence_devices": ["dev1"], "shared_devices": ["dev1"]})
R["C6b device shared only via coverage"] = L.overlap_status({**base, "shared_devices": ["dev1"]})
R["C6c shared placement/coverage records only"] = L.overlap_status({**base, "shared_by_role": {"coverage": ["placement:p1"]}, "shares_coverage_basis": True})
R["C7 verification over coverage-basis pair"] = I.interpret({**base, "shared_channels": ["ch"]}, frozenset({("x", "y")}))
R["C7 verification over no_known_overlap"] = I.interpret(base, frozenset({("x", "y")}))
gr = I.groups(["x", "y"], [{"a": "x", "b": "y", "category": "shared_coverage_basis"}])
R["C8 corroboration groups with coverage-basis pair"] = {k: gr[k] for k in gr if k in ("known_distinct_groups", "independence_claimed", "groups")}
w.close()
for k, v in R.items(): print(k, "=>", json.dumps(v, default=str))
