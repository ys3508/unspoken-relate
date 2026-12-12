import json, sys, uuid, datetime as dt
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
END = dt.datetime(2026, 3, 17, tzinfo=dt.timezone.utc)
iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
st, d = call("POST", "/session", body={"scenario": "investigations"}); t = d["data"]["token"]
def as_(a): call("POST", "/session/actor", t, {"actor_id": a})
def ev(key, rk, event, actor, at, **kw):
    as_(actor)
    rec = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "mem1", "entity_type": "evidence_request",
           "source_key": key, "subject_scope": {"kind": "household", "key": "home-a"}, "request_key": rk, "event": event, "actor_id": actor,
           "occurred_at": iso(at), "available_at": iso(at), "availability_basis": "fixture", **kw}
    s, r = call("POST", "/command", t, {"command_id": "d04-" + uuid.uuid4().hex[:10], "kind": "evidence_request_command", "record": rec}, q="?wait_ms=10000")
    x = r.get("data") or r.get("error") or {}; eff = (x.get("revision_detail") or {}).get("request_effect") or {}
    return (s, x.get("outcome") or x.get("code"), eff.get("applied"), eff.get("state"), eff.get("refusal"))
as_("analyst-1")
st, m = call("GET", "/read/memory_objects", t, q=f"?scope={A}&request_id=synthetic:mem1:request:kc")
o = m["data"]; o = o.get("objects", o) if isinstance(o, dict) else o
ck = sorted({x.get("logical_id") or x["id"].split("@")[0] for x in (o.values() if isinstance(o, dict) else o) if x.get("label") == "ChangeRecord"})[0]
rec = call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck}")[1]["data"]["recommendation"]
at = END + dt.timedelta(hours=18)
for i, kind in enumerate(("multi_week_trend_review", "seasonal_baseline_comparison", "sensor_health_log_review", "cross_sensor_consistency_check")):
    rk = f"inv{i}"; base = at + dt.timedelta(hours=i)
    r1 = ev(f"{rk}-1", rk, "request", "carer-3", base, recommendation_id=[rec["id"]], candidate_kind=kind, change_key=ck, candidate_actor="analyst-1")
    r2 = ev(f"{rk}-2", rk, "accept", "inst-2", base + dt.timedelta(minutes=10))
    r3 = ev(f"{rk}-3", rk, "execute", "analyst-1", base + dt.timedelta(minutes=20))
    print(f"[D-04 {kind}] request={r1} accept={r2} execute={r3}", flush=True)
# negative: execute by an actor without run_investigation; and fulfilment by supplied evidence
rk = "neg"; base = at + dt.timedelta(hours=6)
ev("neg-1", rk, "request", "carer-3", base, recommendation_id=[rec["id"]], candidate_kind="multi_week_trend_review", change_key=ck, candidate_actor="analyst-1")
ev("neg-2", rk, "accept", "inst-2", base + dt.timedelta(minutes=10))
print("[D-04 NEG execute by carer-1]", ev("neg-3", rk, "execute", "carer-1", base + dt.timedelta(minutes=20)))
print("[D-04 NEG fulfil investigation with supplied evidence]", ev("neg-4", rk, "fulfil", "inst-2", base + dt.timedelta(minutes=30), evidence_ids=[rec["id"]]))
as_("analyst-1")
s, f = call("GET", "/read/investigation_findings", t, q=f"?scope={A}&change_key={ck}")
fs = f.get("data", {}); fs = fs.get("findings", fs) if isinstance(fs, dict) else fs
print("[D-04 findings]", s, len(fs), [(x.get("investigation_kind") or x.get("kind"), x.get("freshness"), x.get("is_new_evidence"), x.get("fit_for_current_use")) for x in fs][:6])
s, er = call("GET", "/read/evidence_requests", t, q=f"?scope={A}&change_key={ck}")
rs = er.get("data", {}); rs = rs.get("requests", rs) if isinstance(rs, dict) else rs
print("[D-04 requests]", [(x.get("request_key"), x.get("state"), x.get("is_evidence")) for x in rs])
call("DELETE", "/session", t)
