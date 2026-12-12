import sys, os, traceback, json, hashlib
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
sys.path.insert(0, "/tmp/unsp-audit/g4/tests/v2"); sys.path.insert(0, "/tmp/unsp-audit/g4/src")
import _mem as M, _hyp as H
from unspoken.capability import planning as P
from unspoken.service.app import Service
A = "synthetic:mem1:household:home-a"
svc = Service("/tmp/unsp-audit/g4bundle", mode="ephemeral", ttl_seconds=3600, max_sessions=3)
tok = svc.create_session()["data"]["token"]; svc.select_actor(tok, "analyst-1")
def snap():
    out = []
    for kind, q in (("memory_objects", {"scope": A, "request_id": "synthetic:mem1:request:kc"}), ("self_audit", {"scope": A, "cutoff": "2026-03-18T00:00:00Z"})):
        d = svc.read(tok, kind, q); out.append(hashlib.sha256(json.dumps(d.get("data"), sort_keys=True, default=str).encode()).hexdigest()[:12])
    return out
b = snap()
def run(kind, params):
    try:
        d = svc.post(tok, "what_if", {"scope": A, "operation": {"kind": kind, "params": params}})["data"]
        return (d.get("status"), d.get("result_kind"), d.get("reason"), snap() == b)
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        return ("EXC", type(e).__name__, str(e)[:120], f"{tb.filename.split('src/')[-1]}:{tb.lineno}")
cand = {"id": "bedroom-pir", "modality": "motion", "property": "presence", "spaces": ["bedroom"], "feasibility": "high", "privacy_intrusion": "medium", "cost_band": "low"}
caprecs = P.capability_records(cand, release=M.REL, home="home-a", valid_from=M.ts(17, "20:00"), cover_from=M.ts(17, "20:00"), cover_to=M.ts(18))
print("request_outcome:", run("request_outcome", {"records": [H.coverage_ver("wi-c", "coverage_confirmed", frm=12, to=17)]}), flush=True)
print("capability:", run("capability", {"records": caprecs}), flush=True)
print("NEG substitution nonexistent:", run("substitution", {"key": ["observation", "nope"], "fields": {"value_text": "x"}}), flush=True)
print("NEG capability adds observation:", run("capability", {"records": caprecs + [M.det("whatif-bedroom-pir", "home-a", 17, 0, "21:00")]}), flush=True)
print("NEG unknown kind:", run("teleport", {}), flush=True)
print("session expires_at fixed?:", svc._session_view(svc.session(tok))["expires_at"])
svc.close()
