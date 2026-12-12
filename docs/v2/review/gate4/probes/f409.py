import sys; sys.path.insert(0, "/tmp/unsp-audit/g4/src")
from unspoken.service.app import Service
svc = Service("/tmp/unsp-audit/g4bundle3", mode="ephemeral", ttl_seconds=600, max_sessions=2)
tok = svc.create_session()["data"]["token"]; svc.select_actor(tok, "analyst-1")
svc.call_timeout = 0.5
try:
    svc.post(tok, "what_if", {"scope": "synthetic:mem1:household:home-a", "operation": {"kind": "baseline", "params": {}}}); print("[F4-09] no timeout raised")
except Exception as e:
    print("[F4-09] raised", type(e).__name__, getattr(e, "status", None), getattr(e, "code", None))
svc.call_timeout = 600
import time; time.sleep(30)
print("[F4-09] session still usable after timeout:", svc.read(tok, "self_audit", {"scope": "synthetic:mem1:household:home-a", "cutoff": "2026-03-18T00:00:00Z"})["kind"])
svc.close()
