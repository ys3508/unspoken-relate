"""Phase 8 demonstration evidence: real, supported comparisons on the synthetic bundle household.

    python tests/v2/make_phase8_demos.py <out-dir>

Every demonstration runs through the service API (the same calls the browser makes over HTTP)
against a fresh synthetic session, and records the exact requests and the engine's own answers.
Nothing here computes or invents a result.

State labels used in the output:
- `authoritative`: the session's store, journalled. Synthetic, ephemeral: it exists only for that
  session and is never real household data.
- `hypothetical`: a What-if branch. The engine reports `isolation` (store, journal, queue and
  notifications untouched), and the journal length is checked before and after.
- `historical`: a reconstructed replay at an earlier journal position (`horizon_replay`), never the
  actual history.

Comparisons the engine does not support are not simulated: see `not_supported` in the manifest.
No claim is made that the graph store causes better reasoning: these show what changes when a
connection is present or absent, nothing more.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import _hyp as H  # noqa: E402
from make_phase8_bundle import build  # noqa: E402
from unspoken.service import app as APP  # noqa: E402

A = "synthetic:mem1:household:home-a"
KEEP = ("presence_status", "relationship_status", "status", "rank", "eligibility", "priority_class", "values",
        "capability", "fitness")


def _changed(rep: dict) -> dict:
    """{label|logical id: {field: {actual, hypothetical}}}, limited to fields a person can read."""
    out = {}
    for k, fs in rep.get("comparison", {}).get("changed", {}).items():
        kept = {f: v for f, v in fs.items() if f in KEEP}
        if kept:
            out[k] = kept
    return out


class Session:
    def __init__(self, svc):
        self.svc = svc
        self.tok = svc.create_session()["data"]["token"]
        self.host = svc.sessions[self.tok].host
        self.log: list[dict] = []

    def journal_len(self) -> int:
        return self.host.call(lambda: len(self.host.journal))

    def as_(self, actor: str) -> None:
        self.svc.select_actor(self.tok, actor)
        self.log.append({"request": "POST /api/1/session/actor", "body": {"actor_id": actor}})

    def read(self, kind: str, **p) -> dict:
        self.log.append({"request": f"GET /api/1/read/{kind}", "query": {"scope": A, **p}})
        return self.svc.read(self.tok, kind, {"scope": A, **p})["data"]

    def post(self, op: str, body: dict) -> dict:
        path = {"what_if": "/api/1/what_if"}.get(op, f"/api/1/graph/{op.split(':', 1)[-1]}")
        self.log.append({"request": f"POST {path}", "body": {"scope": A, **body}})
        return self.svc.post(self.tok, op, {"scope": A, **body})["data"]

    def command(self, kind: str, record: dict, cid: str) -> dict:
        body = {"command_id": cid, "kind": kind, "record": record}
        self.log.append({"request": "POST /api/1/command?wait_ms=60000", "body": body})
        return self.svc.command(self.tok, body, wait_ms=60_000)["data"]

    def what_if(self, kind: str, **params) -> dict:
        before = self.journal_len()
        d = self.post("what_if", {"operation": {"kind": kind, "params": params}})
        d["_journal_unchanged"] = self.journal_len() == before
        return d


def _change_key(s: Session) -> str:
    h = s.host
    keys = h.call(lambda: sorted({n["change_key"] for n in h.store.select(h.engine_grant(), "Hypothesis", [],
                                                                         scope_ids=[A])}))
    return keys[0]


def whatif_demo(s: Session, name: str, question: str, kind: str, *, state: str = "hypothetical", **params) -> dict:
    s.log = []
    s.as_("clin-1")
    rep = s.what_if(kind, **params)
    return {"demo": name, "question": question, "state": state, "operation": kind,
            "status": rep.get("status"), "reason": rep.get("reason"),
            "isolation": rep.get("isolation"), "journal_unchanged": rep["_journal_unchanged"],
            "changed": _changed(rep),
            "only_actual": rep.get("comparison", {}).get("only_actual", []),
            "only_hypothetical": rep.get("comparison", {}).get("only_hypothetical", []),
            "requests": s.log}


def ancestry_demo(s: Session, ck: str) -> dict:
    s.log = []
    s.as_("clin-1")
    hyps = s.read("hypotheses", change_key=ck)["hypotheses"]
    ids = [h["id"] for h in hyps]
    pairs = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            d = s.post("graph:shared_ancestry", {"version_ids": [ids[i], ids[j]]})
            p = d["pairs"][0]
            pairs.append({"a": hyps[i]["family"], "b": hyps[j]["family"], "overlap_status": p["overlap_status"],
                          "lineage_complete": p["lineage_complete"],
                          "independent_direct_sources": p.get("independent_direct_sources")})
    statuses = sorted({p["overlap_status"] for p in pairs})
    return {"demo": "shared_ancestry_vs_independent_evidence", "state": "authoritative",
            "question": "Do two competing explanations rest on the same evidence, or on independent sources?",
            "pairs": pairs, "statuses": statuses,
            # stated, not hidden: in this household every pair shares raw evidence (one sensor stream),
            # so the engine's answer is never "independent" here
            "independent_pair_present": any(p["overlap_status"] == "no_known_overlap" for p in pairs),
            "requests": s.log}


def acquisition_demo(s: Session, ck: str) -> dict:
    """Evidence acquisition through the real investigation lifecycle, then selective revision."""
    s.log = []
    s.as_("clin-1")
    before = s.read("hypotheses", change_key=ck)
    rec = before["recommendation"]
    cands = [c for c in rec["candidates"] if c["kind"] == "verify_device_coverage"]
    if not cands:
        return {"demo": "evidence_acquisition_then_selective_revision", "status": "not_executable",
                "reason": "no_verify_device_coverage_candidate", "requests": s.log}
    fam = cands[0].get("distinguishes", ["H5"])[0] if cands[0].get("distinguishes") else "H5"
    steps = []
    s.as_("carer-3")
    steps.append(s.command("evidence_request_command", H.evreq(
        "demo-e1", "demo-rq", "request", "carer-3", recommendation_id=[rec["id"]],
        candidate_kind="verify_device_coverage", change_key=ck, family=fam), "demo-cmd-1"))
    s.as_("inst-2")
    steps.append(s.command("evidence_request_command", H.evreq("demo-e2", "demo-rq", "accept", "inst-2", at="18:10"),
                           "demo-cmd-2"))
    steps.append(s.command("verification_command", H.coverage_ver(
        "demo-cv", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="18:20"), "demo-cmd-3"))
    steps.append(s.command("evidence_request_command", H.evreq(
        "demo-e3", "demo-rq", "fulfil", "inst-2", at="18:30",
        evidence_ids=[H.ID + "coverage_verification:demo-cv@1"]), "demo-cmd-4"))
    s.as_("clin-1")
    after = s.read("hypotheses", change_key=ck)
    reqs = s.read("evidence_requests", change_key=ck)
    by = {h["family"]: h for h in before["hypotheses"]}
    revised = []
    for h in after["hypotheses"]:
        b = by.get(h["family"])
        if b and b["id"] != h["id"]:
            cmp = s.post("graph:revision_compare", {"version_a": b["id"], "version_b": h["id"]})
            revised.append({"family": h["family"], "from": b["id"], "to": h["id"],
                            "presence_status": [b.get("presence_status"), h.get("presence_status")],
                            "revision_compare": {k: cmp.get(k) for k in ("logical_id", "versions", "supersedes", "trigger",
                                                                         "lineage_only_in_newer", "authority")}})
    unchanged = sorted(h["family"] for h in after["hypotheses"] if by.get(h["family"], {}).get("id") == h["id"])
    return {"demo": "evidence_acquisition_then_selective_revision", "state": "authoritative",
            "question": "Which conclusions change when a requested coverage check is actually done, and which do not?",
            "commands": [{"outcome": x.get("outcome"), "journal_seq": x.get("journal_seq")} for x in steps],
            "request_states": [r.get("state") for r in reqs] if isinstance(reqs, list) else reqs,
            "revised": revised, "unchanged_families": unchanged, "requests": s.log}


def science_demo(s: Session, ck: str) -> dict:
    s.log = []
    s.as_("researcher-1")
    chk = s.read("inference_check", property="activity", promotion="diagnosis")
    bounds = s.read("science_registry", query="boundaries", scenario="S9", modality="motion_pir")
    s.as_("clin-1")
    hv = s.read("hypotheses", change_key=ck)
    sc = hv["recommendation"].get("science_context") or {}
    narrowed = [c for c in hv["recommendation"]["candidates"] if "scientific_narrowing" in c]
    return {"demo": "scientific_measurement_boundaries", "state": "authoritative",
            "question": "What can this household's sensing support, and what may it never be promoted to?",
            "inference_check": chk["result"],
            "product_constraints": [{k: b.get(k) for k in ("id", "modality", "applicability", "enforced", "retracted",
                                                           "review_status", "prohibited_promotions")}
                                    for b in bounds["result"] if b.get("boundary_kind") == "product_constraint"],
            "recommendation_science_context": {k: sc.get(k) for k in ("boundary_details", "retracted_boundaries",
                                                                      "contributes") if k in sc},
            "narrowed_candidates": [{"kind": c["kind"], "scientific_narrowing": c["scientific_narrowing"]}
                                    for c in narrowed], "requests": s.log}


NOT_SUPPORTED = [
    {"comparison": "removing a single graph edge (relationship ablation) while keeping both records",
     "why": "no engine operation removes a relationship alone; ablations remove or replace records "
            "(scoped_removal, source_ablation, modality_ablation), and the engine re-derives the relationships"},
    {"comparison": "the same reasoning without the graph store (Relate) at all",
     "why": "not an engine operation, and no causal claim about the store is made without an experiment"},
]


def main(out_dir: str) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bundle = Path(tempfile.mkdtemp(prefix="unspoken-demos-")) / "bundle"
    build(bundle)
    svc = APP.Service(bundle)
    try:
        prov = svc.provenance()
        demos = []
        s = Session(svc)
        ck = _change_key(s)
        demos.append(whatif_demo(
            s, "coverage_context", "The same observations, with and without a verified coverage impairment: "
            "what changes in the explanations?", "coverage_variation",
            records=[H.coverage_ver("demo-imp", "coverage_impaired", frm=12, to=17)]))
        demos.append(whatif_demo(
            s, "household_context_present_vs_absent", "The same sensing, with and without a caregiver's report of a "
            "routine change: what changes?", "context_variation",
            records=[H.fact("demo-r1", "routine_change", by="carer-1")]))
        demos.append(whatif_demo(
            s, "historical_memory_present_vs_absent", "What did the engine know before the household's history "
            "accumulated (journal position 60), compared with now?", "horizon_replay", state="historical", seq=60))
        demos.append(whatif_demo(
            s, "evidence_ancestry_source_removed", "If one sensor's evidence were removed, which derived "
            "conclusions depend on it?", "source_ablation", channel_key="kitchen-pir"))
        demos.append(ancestry_demo(s, ck))
        demos.append(science_demo(s, ck))
        demos.append(acquisition_demo(Session(svc), ck))      # its own session: it changes the store
        for d in demos:
            (out / f"{d['demo']}.json").write_text(json.dumps(d, indent=1, sort_keys=True, default=str) + "\n")
        manifest = {"contract": "unspoken.demos/1", "synthetic": True, "provenance": prov,
                    "demos": [{"demo": d["demo"], "state": d["state"], "question": d["question"],
                               "file": f"{d['demo']}.json",
                               "sha256": hashlib.sha256((out / f"{d['demo']}.json").read_bytes()).hexdigest()}
                              for d in demos],
                    "not_supported": NOT_SUPPORTED}
        (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True, default=str) + "\n")
        return {"manifest": manifest, "demos": demos}
    finally:
        svc.close()


if __name__ == "__main__":
    r = main(sys.argv[1])
    for d in r["demos"]:
        print(d["demo"], d.get("status", ""), "changed:", len(d.get("changed", {})) if "changed" in d else "-",
              "revised:", len(d.get("revised", [])) if "revised" in d else "-")
