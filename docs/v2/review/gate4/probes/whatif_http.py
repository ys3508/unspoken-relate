import json, sys, hashlib, os
root = "/tmp/unsp-audit/g4"; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
import _mem as M, _hyp as H
from unspoken.capability import planning as P
t = sess(); call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
def snap():
    out = []
    for kind, q in (("memory_objects", f"?scope={A}&request_id=synthetic:mem1:request:kc"), ("self_audit", f"?scope={A}&cutoff=2026-03-18T00:00:00Z")):
        st, d = call("GET", "/read/" + kind, t, q=q)
        out.append((st, hashlib.sha256(json.dumps(d.get("data"), sort_keys=True, default=str).encode()).hexdigest()[:12]))
    return out
cand = {"id": "bedroom-pir", "modality": "motion", "property": "presence", "spaces": ["bedroom"], "feasibility": "high", "privacy_intrusion": "medium", "cost_band": "low"}
OPS = {
 "baseline": {},
 "additive": {"records": [M.det("kitchen-pir", "home-a", 16, 70, "21:40")]},
 "scoped_removal": {"keys": [["observation", "kitchen-pir-16-00"]]},
 "substitution": {"key": ["observation", "kitchen-pir-16-00"], "fields": {"event_start": M.ts(16, "08:30"), "event_end": M.ts(16, "08:30")}},
 "source_ablation": {"channel_key": "kitchen-pir"},
 "modality_ablation": {"modality": "motion"},
 "horizon_replay": {"seq": 40},
 "coverage_variation": {"records": [H.coverage_ver("wi-imp", "coverage_impaired", frm=12, to=17)]},
 "context_variation": {"records": [H.fact("wi-r2", "routine_change", by="carer-1")]},
 "request_outcome": {"records": [H.coverage_ver("wi-c", "coverage_confirmed", frm=12, to=17)]},
 "capability": {"records": P.capability_records(cand, release=M.REL, home="home-a", valid_from=M.ts(17, "20:00"), cover_from=M.ts(17, "20:00"), cover_to=M.ts(18))},
}
before = snap(); print("snapshot before:", before)
for kind, params in OPS.items():
    st, d = call("POST", "/what_if", t, {"scope": A, "operation": {"kind": kind, "params": params}})
    x = d.get("data") or d.get("error") or {}
    import time; print(f"{kind:18} HTTP {st} status={x.get('status')} kind={x.get('result_kind')} reason={x.get('reason') or x.get('code')} isolation={x.get('isolation')} unchanged={snap() == before}", flush=True)
neg = {"substitution(nonexistent)": ("substitution", {"key": ["observation", "nope"], "fields": {"value_text": "x"}}),
       "capability(adds observation)": ("capability", {"records": OPS["capability"]["records"] + [M.det("whatif-bedroom-pir", "home-a", 17, 0, "21:00")]}),
       "unknown kind": ("teleport", {})}
for name, (kind, params) in neg.items():
    st, d = call("POST", "/what_if", t, {"scope": A, "operation": {"kind": kind, "params": params}}); x = d.get("data") or d.get("error") or {}
    print(f"NEG {name:28} HTTP {st} status={x.get('status')} reason={x.get('reason') or x.get('code')}")
call("POST", "/session/actor", t, {"actor_id": "carer-b"})
st, d = call("POST", "/what_if", t, {"scope": A, "operation": {"kind": "baseline", "params": {}}}); x = d.get("data") or d.get("error") or {}
print(f"NEG foreign actor (carer-b) HTTP {st} status={x.get('status')} reason={x.get('reason') or x.get('code')}")
call("DELETE", "/session", t)
