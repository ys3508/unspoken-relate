"""Four-way parity (Phase 8, R44): one fixed scenario set through engine → ProductAPI → service →
HTTP, compared on canonical JSON. The fourth consumer, the browser, replays the recorded HTTP
requests and compares its own hash (frontend side). Not a test module: `test_phase8_service.Parity`
runs it, and `python p8_parity.py <out.json>` records the matrix.

Volatile fields are removed before hashing, and listed: a receipt's `generated_at` (the clock of the
call) and `computed_at` (when a derived version was computed is stored; it is identical in every
layer, so it is kept). Nothing else is normalised.
"""
from __future__ import annotations

import hashlib
import json
import sys
import threading
import urllib.parse
import urllib.request
from pathlib import Path

VOLATILE = ("generated_at",)
A = "synthetic:mem1:household:home-a"


def canon(x) -> str:
    def strip(v):
        if isinstance(v, dict):
            return {k: strip(w) for k, w in v.items() if k not in VOLATILE}
        if isinstance(v, list):
            return [strip(w) for w in v]
        return v
    return json.dumps(strip(x), sort_keys=True, default=str)


def sha(x) -> str:
    return hashlib.sha256(canon(x).encode()).hexdigest()


def _data(env):
    return env["data"] if isinstance(env, dict) and "data" in env and "contract" in env else env


def scenarios(svc, host, ck: str, hid: str, other: str):
    """(name, actor, http (method, path, body|None), engine(grant), product(grant))."""
    from unspoken.product import graph as GQ
    from unspoken.science import registry as RG
    from unspoken.science import reasoning as SR
    from unspoken.trace import lineage as L
    pr, ra, st = host.product, host.product.read_api, host.store
    win = ("2026-03-10T00:00:00+00:00", "2026-03-11T00:00:00+00:00", "2026-03-12T00:00:00+00:00")
    q = lambda kind, **p: ("GET", f"/api/1/read/{kind}?" + urllib.parse.urlencode({"scope": A, **p}), None)
    wq = dict(start=win[0], end=win[1], cutoff=win[2])
    return [
        ("hypotheses", "clin-1", q("hypotheses", change_key=ck),
         lambda g: host.rt.hyp.read(g, ck, A), lambda g: pr.read("hypotheses", g, ck, A)),
        ("evidence_requests", "clin-1", q("evidence_requests", change_key=ck),
         lambda g: ra.evidence_requests(g, ck, A), lambda g: pr.read("evidence_requests", g, ck, A)),
        ("investigation_findings", "clin-1", q("investigation_findings", change_key=ck),
         lambda g: ra.investigation_findings(g, ck, A), lambda g: pr.read("investigation_findings", g, ck, A)),
        ("coverage", "clin-1", q("coverage", property="presence", space="kitchen", **wq),
         lambda g: ra.coverage(g, A, "presence", "kitchen", *win), lambda g: pr.read("coverage", g, A, "presence", "kitchen", *win)),
        ("observation_assessment", "clin-1", q("observation_assessment", property="presence", space="kitchen", **wq),
         lambda g: ra.observation_assessment(g, A, "presence", "kitchen", *win),
         lambda g: pr.read("observation_assessment", g, A, "presence", "kitchen", *win)),
        ("monitoring_summary", "clin-1", q("monitoring_summary", **wq),
         lambda g: ra.monitoring_summary(g, A, *win), lambda g: pr.read("monitoring_summary", g, A, *win)),
        ("lineage", "clin-1", q("lineage", version_id=hid),
         lambda g: L.lineage(st, g, hid, A), lambda g: pr.read("lineage", g, hid, A)),
        ("receipt", "clin-1", q("receipt", version_id=hid),
         lambda g: ra.receipt(g, hid, A), lambda g: pr.read("receipt", g, hid, A)),
        ("shared_ancestry", "clin-1", ("POST", "/api/1/graph/shared_ancestry", {"scope": A, "version_ids": [hid, other]}),
         lambda g: {"operation": "shared_ancestry", "subject": [hid, other], **L.shared_ancestry(st, g, [hid, other], A)},
         lambda g: pr.graph(g, A, "shared_ancestry", version_ids=[hid, other])),
        ("graph_lineage", "clin-1", ("POST", "/api/1/graph/lineage", {"scope": A, "version_id": hid}),
         lambda g: GQ.lineage(st, g, hid, A), lambda g: pr.graph(g, A, "lineage", version_id=hid)),
        ("graph_version_history", "clin-1", ("POST", "/api/1/graph/version_history", {"scope": A, "version_id": hid}),
         lambda g: GQ.version_history(st, g, hid, A), lambda g: pr.graph(g, A, "version_history", version_id=hid)),
        ("science_boundaries", "researcher-1",
         q("science_registry", query="boundaries", scenario="S9", modality="motion_pir"),
         lambda g: RG.get_boundaries(pr.registry, modality="motion_pir", prop=None, scenario="S9"),
         lambda g: pr.science_registry(g, A, "boundaries", scenario="S9", modality="motion_pir")["data"]["result"]),
        ("inference_check", "researcher-1", q("inference_check", property="activity", promotion="diagnosis"),
         lambda g: SR.inference_check(pr.registry, modalities=pr._household_modalities(g, A), prop="activity",
                                      promotion="diagnosis"),
         lambda g: pr.inference_check(g, A, prop="activity", promotion="diagnosis")["data"]["result"]),
    ]


def run(svc, http_call=None) -> list[dict]:
    """One row per scenario: the hash of each layer's data and whether they agree."""
    tok = svc.create_session()["data"]["token"]
    host = svc.sessions[tok].host
    eng = host.engine_grant()
    hyps = host.call(lambda: sorted((n for n in host.store.select(eng, "Hypothesis", [], scope_ids=[A])),
                                    key=lambda n: n["id"]))
    ck = hyps[0]["change_key"]
    svc.select_actor(tok, "clin-1")
    hv = svc.read(tok, "hypotheses", {"scope": A, "change_key": ck})["data"]["hypotheses"]
    hid, other = hv[0]["id"], hv[1]["id"]
    rows = []
    for name, actor, (method, path, body), engine, product in scenarios(svc, host, ck, hid, other):
        svc.select_actor(tok, actor)
        g = host.read_grant(svc.bundle.actors[actor], A)
        e = host.call(lambda: _data(engine(g)))
        p = host.call(lambda: _data(product(g)))
        if method == "GET":
            qs = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(path).query))
            kind = urllib.parse.urlparse(path).path.rsplit("/", 1)[1]
            s = svc.read(tok, kind, qs)["data"]
        else:
            s = svc.post(tok, "graph:" + path.rsplit("/", 1)[1], body)["data"]
        row = {"scenario": name, "actor": actor, "http": {"method": method, "path": path, "body": body},
               "engine": sha(e), "product": sha(p), "service": sha(s)}
        if http_call is not None:                         # the same session, so the same store
            h = http_call(method, path, body, tok)["data"]
            if name in ("science_boundaries", "inference_check"):
                s, h = s["result"], h["result"]
                row["service"] = sha(s)
            row["http_layer"] = sha(h)
        layers = [row["engine"], row["product"], row["service"]] + ([row["http_layer"]] if "http_layer" in row else [])
        row["agree"] = len(set(layers)) == 1
        rows.append(row)
    svc.end(tok)
    return rows


def http_caller(port: int):
    def call(method, path, body, tok):
        r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                   data=None if body is None else json.dumps(body).encode(),
                                   headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok})
        with urllib.request.urlopen(r, timeout=120) as resp:
            return json.loads(resp.read())
    return call


def main(out: str) -> None:
    import tempfile
    sys.path.insert(0, str(Path(__file__).parent))
    from make_phase8_bundle import build
    from unspoken.http.server import serve
    from unspoken.service import app as APP
    bundle = Path(tempfile.mkdtemp(prefix="unspoken-parity-")) / "bundle"
    build(bundle)
    svc = APP.Service(bundle)
    httpd = serve(svc, "127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        rows = run(svc, http_caller(httpd.server_address[1]))
        prov = svc.provenance()
    finally:
        httpd.shutdown(); httpd.server_close(); svc.close()
    doc = {"contract": "unspoken.parity/1", "synthetic": True, "volatile_fields_removed": list(VOLATILE),
           "layers": ["engine", "product", "service", "http_layer", "browser (frontend replays `http`)"],
           "provenance": {k: prov[k] for k in ("engine", "fixture", "science_release", "api", "read")},
           "all_agree": all(r["agree"] for r in rows), "rows": rows}
    Path(out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print("scenarios", len(rows), "all_agree", doc["all_agree"])


if __name__ == "__main__":
    main(sys.argv[1])
