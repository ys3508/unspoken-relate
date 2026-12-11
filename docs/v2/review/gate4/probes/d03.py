import json, uuid, sys
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
t = sess(); call("POST", "/session/actor", t, {"actor_id": "carer-3"})
def rec(key, event, actor, **kw):
    return {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "mem1",
            "entity_type": "evidence_request", "source_key": key, "subject_scope": {"kind": "household", "key": "home-a"},
            "request_key": "rq-probe", "event": event, "actor_id": actor, "occurred_at": "2026-03-17T18:00:00Z",
            "available_at": "2026-03-17T18:00:00Z", "availability_basis": "fixture", **kw}
body = {"command_id": "d03-" + uuid.uuid4().hex[:10], "kind": "evidence_request_command",
        "record": rec("pr1", "request", "carer-3", recommendation_id=["synthetic:mem1:recommendation:does-not-exist@1"],
                      candidate_kind="verify_device_coverage", change_key="synthetic:mem1:mem_change:nope", family="H5")}
st, d = call("POST", "/command", t, body, q="?wait_ms=8000")
print("[D-03 bogus recommendation] HTTP", st, json.dumps(d.get("data", d.get("error")), default=str)[:700])
call("POST", "/session/actor", t, {"actor_id": "carer-1"})
body2 = {**body, "command_id": "d03-" + uuid.uuid4().hex[:10], "record": rec("pr2", "request", "carer-1", recommendation_id=["x"], candidate_kind="verify_device_coverage", change_key="x", family="H5")}
st2, d2 = call("POST", "/command", t, body2, q="?wait_ms=8000")
print("[D-03 actor without request_evidence grant] HTTP", st2, json.dumps(d2.get("data", d2.get("error")), default=str)[:700])
call("DELETE", "/session", t)
