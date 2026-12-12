import json, sys, uuid
exec(open("/tmp/unsp-audit/g4p/f4fix.py").read().split("ready = lambda")[0])
H = lambda n: {"X-Unspoken-Visitor": f"visitor-d10r-{n}xx", "X-Unspoken-Network": f"network-d10r-{n}xx"}
st, v = call("GET", "/version")
for i, scen in enumerate(("judge", "retraction")):
    rel = next(s for s in v["data"]["bundle"]["scenarios"] if s["key"] == scen)["science_release"]
    st, d = call("POST", "/session", body={"scenario": scen}, hdr=H(i)); t = d["data"]["token"]
    call("POST", "/session/actor", t, {"actor_id": "sci-1"})
    rec = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "mem1", "entity_type": "request", "source_key": "adopt",
           "subject_scope": {"kind": "household", "key": "home-a"}, "request_kind": "science_adoption", "state": "active", "rule_version": "science-adoption/0.1-synthetic",
           "registry_release": rel["release"], "registry_hash": rel["registry_hash"], "adopted_by": "sci-1", "available_at": "2026-03-17T19:00:00Z", "availability_basis": "fixture"}
    call("POST", "/command", t, {"command_id": "d10r-" + uuid.uuid4().hex[:8], "kind": "science_adoption", "record": rec}, q="?wait_ms=10000")
    call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
    st, m = call("GET", "/read/memory_objects", t, q=f"?scope={A}&request_id=synthetic:mem1:request:kc")
    o = m["data"]; o = o.get("objects", o) if isinstance(o, dict) else o
    ck = sorted({x.get("logical_id") or x["id"].split("@")[0] for x in (o.values() if isinstance(o, dict) else o) if x.get("label") == "ChangeRecord"})[0]
    h = call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck}")[1]["data"]
    h5 = next(x for x in h["hypotheses"] if x.get("family") == "H5")
    s, r = call("GET", "/read/receipt", t, q=f"?scope={A}&version_id={h5['id']}")
    rd = r.get("data") or {}; sc = rd.get("scientific_context") or {}
    print(f"[D-10 {scen}] receipt HTTP {s} release={sc.get('registry_release')} boundaries={[str(b)[-46:] for b in (sc.get('boundaries') or [])]} retracted={sc.get('retracted_boundaries')} contributes={sc.get('contributes')} fitness={(rd.get('current_standing') or {}).get('fitness')}")
    for prom in ("diagnosis", "baseline_replacement"):
        s, ic = call("GET", "/read/inference_check", t, q=f"?scope={A}&modalities=motion&property=presence&promotion={prom}")
        x = ic.get("data") or ic.get("error") or {}
        print(f"   inference_check {prom}: HTTP {s} {json.dumps({k: v for k, v in x.items() if k not in ('release', 'modalities')}, default=str)[:300]}")
    call("DELETE", "/session", t)
