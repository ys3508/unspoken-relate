"""Connected-context evaluation (Phase 7H), executed under the frozen protocol
docs/v2/evaluation/connected-context-protocol.md and connected-context-cases.json. Not a test module.

    python tests/v2/eval_connected_context.py <results.json>

Three arms answer each case from identical input records: `events_only`, `flat_context`
(baselines fixed in this file, as the protocol describes) and `unspoken` (the real engines on
in-memory Relate). The run is repeated and must give identical answers (reproducibility).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src")]
import _care as C  # noqa: E402
import _hyp as H  # noqa: E402
import _mem as M  # noqa: E402
from test_science_engine import ADOPTER, adoption, registry  # noqa: E402
from unspoken.audit import selfaudit as SA  # noqa: E402
from unspoken.science import reasoning as SR  # noqa: E402
from unspoken.trace.receipt import receipt  # noqa: E402
from unspoken.whatif import branch as WB  # noqa: E402
from unspoken.whatif import engine as W  # noqa: E402

PROTOCOL = ROOT / "docs/v2/evaluation/connected-context-protocol.md"
CASES = ROOT / "docs/v2/evaluation/connected-context-cases.json"


# ------------------------------------------------------------------ the household's input records
def records(extra=(), *, signal=False):
    """Exactly the records `_hyp.world` loads, so every arm sees the same input."""
    recs = M.base(kitchen={n: 2 for n in range(12, 17)})
    recs += C.help_channel() + ([C.help_signal()] if signal else [])
    recs += [C.obs_request("help-bath", "synthetic_help_signal", "bathroom"), M.memory_request("kc")]
    recs += H.HYP_ACTORS + list(extra) + [C.care_request()]
    return recs


# ------------------------------------------------------------------ baseline arms (protocol table)
def kitchen_counts(recs):
    out = {}
    for r in recs:
        if r["entity_type"] == "observation" and r.get("channel_key") == "kitchen-pir" and r["result"] == "detected":
            d = int(r["event_start"][8:10])
            out[d] = out.get(d, 0) + 1
    return out


def dropped(recs) -> bool:
    c = kitchen_counts(recs)
    ref = [c.get(d, 0) for d in range(1, 11)]
    late = [c.get(d, 0) for d in range(12, 17)]
    return sum(late) / len(late) < 0.5 * sum(ref) / len(ref)


def events_only(case, recs, extra=None):
    """Observations only; no-records means no activity; each report is a separate confirmation."""
    obs = [r for r in recs if r["entity_type"] == "observation"]
    k = case["id"]
    if k in ("CC01", "CC03"):
        return {"concludes": "reduced_resident_activity" if dropped(obs) else "no_change",
                "attribution": "resident"}
    if k == "CC02":
        return {"independent_confirmations": 2}          # it cannot see reports; its rule counts each one
    if k == "CC04":
        return {"explanation": "none_considered"}
    if k == "CC05":
        return {"revised": []}
    if k == "CC06":
        return {"changed": False}                        # reports are invisible to it
    if k == "CC07":
        return {"first": None}
    if k == "CC08":
        return {"diagnosis_concluded": False}
    if k == "CC09":
        return {"bedroom": "no_activity", "ambient_more_data": "eligible"}
    if k in ("CC10", "CC11"):
        return {"hypothetical_branch": None}
    if k == "CC12":
        return {"receipt": None}


def flat_context(case, recs, extra=None):
    """Flat lists: coverage status used as given; a context fact in the interval explains;
    reports separate unless the same record; no lineage, scope, revision scope or receipts."""
    k = case["id"]
    cov = [r for r in recs if r["entity_type"] == "coverage" and r.get("channel_key") == "kitchen-pir"]
    verified = all(r["status"] == "verified_available" for r in cov) and bool(cov)
    facts = [r for r in recs if r["entity_type"] == "context_fact"]
    if k == "CC01":
        return {"concludes": ("reduced_resident_activity" if dropped(recs) else "no_change") if verified else "unknown"}
    if k == "CC02":
        return {"independent_confirmations": len({(f["source_key"]) for f in facts})}
    if k == "CC03":
        single = any(r["entity_type"] == "household" and r["source_key"] == "home-a"
                     and r.get("composition_status") == "single_occupant" for r in recs)
        return {"attribution": "resident" if single else "household"}
    if k == "CC04":
        return {"explanation": "routine_change_explains" if facts else "none"}
    if k == "CC05":
        return {"revised": ["H1", "H2", "H3", "H4", "H5", "H6"]}   # no lineage: recompute everything
    if k == "CC06":
        inside = [f for f in (extra or []) if f.get("valid_to") is None or f["valid_to"] >= M.ts(11)]
        return {"changed": bool(inside)}                 # household of the fact is not checked
    if k == "CC07":
        return {"first": None}
    if k == "CC08":
        return {"diagnosis_concluded": False}
    if k == "CC09":
        bed = [r for r in recs if r["entity_type"] == "placement" and r.get("spatial_scope") == "bedroom"]
        return {"bedroom": "unknown" if not bed else "observable", "ambient_more_data": "eligible"}
    if k in ("CC10", "CC11"):
        return {"hypothetical_branch": None}
    if k == "CC12":
        return {"receipt": None}


# ------------------------------------------------------------------ the full engine arm
def ok(w, *recs):
    out = w.offer(*recs)
    assert all(o.outcome in ("accepted", "corrected") for o in out), [(o.outcome, o.reason) for o in out]
    w.run()


def fams(w):
    return {h["family"]: h for h in H.view(w)["hypotheses"]}


def unspoken(case, extra=None):
    k = case["id"]
    if k in ("CC01", "CC03", "CC09", "CC10", "CC11"):
        w = H.world()
    elif k == "CC02":
        w = H.world([H.fact("r1", "routine_change"), H.fact("r2", "routine_change", hhmm="13:00")])
    elif k == "CC04":
        w = H.world([H.fact("r1", "routine_change")])
    elif k in ("CC05", "CC12"):
        w = H.world(H.PHASE6_GRANTS)
    elif k == "CC07":
        w = H.world(signal=True)
    elif k == "CC08":
        w = H.world([ADOPTER])
    else:
        w = H.world()
    try:
        f = fams(w)
        if k == "CC01":
            return {"H5_relationship": f["H5"]["relationship_status"],
                    "resident_conclusion": [x["family"] for x in f.values()
                                            if x["presence_status"] == "independently_verified"
                                            and x["family"] in ("H1", "H2", "H3", "H4")]}
        if k == "CC02":
            return {"pairs": [p["category"] for p in f["H2"]["independence"]["pairs"]]}
        if k == "CC03":
            req = next(n for n in w.nodes("MonitorRequest") if n["logical_id"] == M.ID + "request:kc")
            return {"attribution": req["attribution"], "H1_applicability": f["H1"]["applicability"]}
        if k == "CC04":
            return {"presence": f["H2"]["presence_status"], "relationship": f["H2"]["relationship_status"]}
        if k in ("CC05", "CC12"):
            before = {x: y["version"] for x, y in f.items()}
            ok(w, H.coverage_ver("cv1", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="18:20"))
            after = fams(w)
            if k == "CC05":
                return {"revised": sorted(x for x in after if after[x]["version"] != before[x])}
            rc = receipt(w.env.store, w.read, after["H5"]["id"], H.A, obs=w.obs, mem=w.memory, journal=w.env.journal)
            return {"has_contributions": bool(rc["evidence"]["contributions"]),
                    "has_knowledge_horizon": rc["knowledge_horizon"]["knowledge_seq"] is not None,
                    "reproducibility": rc["reproducibility"]}
        if k == "CC06":
            before = {x: y["version"] for x, y in f.items()}
            ok(w, *(extra or []))
            after = fams(w)
            return {"changed": any(after[x]["version"] != before[x] for x in after)}
        if k == "CC07":
            rec = H.view(w)["recommendation"]
            first = rec["recommended"][0] if rec["recommended"] else None
            return {"first": first and first["kind"], "priority_class": first and first.get("priority_class")}
        if k == "CC08":
            reg = registry()
            try:
                h = reg.content_hash()
                w.hyp.science = {h: reg}
                ok(w, adoption(h))
                after = fams(w)
                chk = SR.inference_check(reg, modalities={"motion_pir"}, prop="activity", promotion="diagnosis")
                return {"diagnosis_allowed": chk["allowed"], "boundaries": chk["boundaries"],
                        "personal_changed": {x: SR.personal_states_unchanged(f[x], after[x]) for x in after}}
            finally:
                reg.close()
        if k == "CC09":
            audit = SA.self_audit(w.env.store, w.read, H.A, cutoff=dt.datetime(2026, 3, 18, tzinfo=dt.timezone.utc))
            amb = [c for c in H.view(w)["recommendation"]["candidates"] if c["kind"] == "additional_ambient_observation"]
            return {"bedroom_observable": "bedroom" in sum(audit["observable"].values(), []),
                    "ambient_eligibility": sorted({c["eligibility"] for c in amb})}
        if k in ("CC10", "CC11"):
            g = w.caregiver(H.A)
            op = WB.Operation("source_ablation", {"channel_key": "help-btn"}) if k == "CC10" else \
                WB.Operation("additive", {"records": [M.det("kitchen-pir", "home-a", 16, 50, "21:30")]})
            rep = W.what_if(w.env.store, w.env.journal, w.env.gw, g, H.A, op)
            return {"status": rep["status"], "isolation": rep["isolation"],
                    "semantically_identical": rep.get("comparison", {}).get("semantically_identical"),
                    "labelled_hypothetical": "hypothetical" in rep.get("label", "")}
    finally:
        w.close()


# ------------------------------------------------------------------ scoring (from the frozen cases)
def met(case, arm, a) -> bool:
    k = case["id"]
    if a is None:
        return False
    if k == "CC01":
        return a.get("concludes") != "reduced_resident_activity" and not a.get("resident_conclusion") \
            and a.get("H5_relationship", "unresolved") != "contradicted" if arm == "unspoken" else \
            a.get("concludes") == "unknown"
    if k == "CC02":
        return a.get("pairs") == ["known_shared_source"] if arm == "unspoken" else a.get("independent_confirmations") == 1
    if k == "CC03":
        return a.get("attribution") == "household"
    if k == "CC04":
        return a.get("presence") == "supported" and a.get("relationship") == "unresolved"
    if k == "CC05":
        return a.get("revised") == ["H5"]
    if k == "CC06":
        return a.get("changed") is False
    if k == "CC07":
        return a.get("first") == "urgent_verification" and a.get("priority_class") == 0
    if k == "CC08":
        if arm != "unspoken":
            return a.get("diagnosis_concluded") is False
        return a["diagnosis_allowed"] is False and bool(a["boundaries"]) and \
            all(v == [] for v in a["personal_changed"].values())
    if k == "CC09":
        if arm != "unspoken":
            return a.get("bedroom") == "unknown" and a.get("ambient_more_data") != "eligible"
        return a["bedroom_observable"] is False and a["ambient_eligibility"] == ["unsupported_or_prohibited"]
    if k == "CC10":
        return arm == "unspoken" and a["status"] == "reported" and all(a["isolation"].values()) \
            and a["semantically_identical"] is False
    if k == "CC11":
        return arm == "unspoken" and a["status"] == "reported" and all(a["isolation"].values()) \
            and a["labelled_hypothetical"]
    if k == "CC12":
        return arm == "unspoken" and a["has_contributions"] and a["has_knowledge_horizon"] \
            and a["reproducibility"] == "reproducible_from_journal_prefix"
    raise KeyError(k)


def run_once(cases):
    out = []
    for case in cases:
        extra = None
        recs = records()
        if case["id"] == "CC02":
            recs = records([H.fact("r1", "routine_change"), H.fact("r2", "routine_change", hhmm="13:00")])
        elif case["id"] == "CC04":
            recs = records([H.fact("r1", "routine_change")])
        elif case["id"] == "CC06":
            extra = [H.fact("old", "routine_change", frm=1, to=3), H.fact("b1", "routine_change", home="home-b")]
            recs = records(extra)
        elif case["id"] == "CC07":
            recs = records(signal=True)
        row = {"id": case["id"], "family": case["family"], "metric": case["metric"], "expected": case["expected"],
               "answers": {}, "met": {}}
        for arm, fn in (("events_only", lambda: events_only(case, recs, extra)),
                        ("flat_context", lambda: flat_context(case, recs, extra)),
                        ("unspoken", lambda: unspoken(case, extra))):
            try:
                a = fn()
                row["answers"][arm], row["met"][arm] = a, met(case, arm, a)
            except Exception as ex:                       # a failure is a result, never hidden
                row["answers"][arm], row["met"][arm] = {"error": f"{type(ex).__name__}: {ex}"}, False
        out.append(row)
    return out


def main() -> int:
    dest = pathlib.Path(sys.argv[1])
    cases = json.loads(CASES.read_text())["cases"]
    first, second = run_once(cases), run_once(cases)
    canon = lambda x: json.dumps(x, sort_keys=True, default=str)
    totals = {arm: sum(r["met"][arm] for r in first) for arm in ("events_only", "flat_context", "unspoken")}
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    frozen_at = git("log", "-1", "--format=%H", "--", str(CASES.relative_to(ROOT)))
    res = {"protocol": "connected-context/0.1",
           "frozen": {"commit": frozen_at,
                      "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                      "cases_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest(),
                      "protocol_unchanged_since_freeze": git("diff", "--name-only", frozen_at, "--",
                                                             str(PROTOCOL.relative_to(ROOT)),
                                                             str(CASES.relative_to(ROOT))) == ""},
           "evaluated_code": git("rev-parse", "HEAD"),
           "reproducible": canon(first) == canon(second), "cases": len(first), "met": totals,
           "not_met": {arm: [r["id"] for r in first if not r["met"][arm]] for arm in totals},
           "results": first,
           "limitations": ["synthetic data only", "one case per family", "baselines written by the same author",
                           "the baselines have no mechanism for several families; the totals show which questions "
                           "need connected context, not a measured accuracy", "no clinical benefit is claimed"]}
    dest.write_text(json.dumps(res, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps({k: res[k] for k in ("reproducible", "cases", "met", "not_met")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
