"""Bounded backend comparison (Phase 7H §40). Not a test module.

    python tests/v2/eval_backend_comparison.py <results.json>

This reuses the existing SQLite comparator: a store built only by replaying the authoritative
journal, with the same engines run over it. One synthetic household (the Phase 6/7 world with a
late coverage correction) is built on native Relate. Its journal is then replayed into SQLite.

Reported:
- semantic parity of the hypotheses, the recommendation, the evidence request and the care
  decision;
- revision scope (which hypothesis families each backend revised after the correction);
- wall-clock runtime of the replay plus revision on each backend (one run, on this machine);
- capabilities the SQLite comparator does not offer, each tried and its refusal recorded.

What this does not show: it is not a database benchmark, it does not say which store is better,
and one run on one synthetic household says nothing about scale.
"""
from __future__ import annotations

import json
import pathlib
import platform
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src")]
import _care as C  # noqa: E402
import _hyp as H  # noqa: E402
import _mem as M  # noqa: E402
import _support as S  # noqa: E402
from unspoken.whatif import branch as WB  # noqa: E402
from unspoken.whatif import engine as W  # noqa: E402


def engines(env):
    """The full engine set over `env`, revision worker run to completion (journal replay)."""
    from unspoken.care.engine import CareEngine
    from unspoken.care.revision import CareHandler
    from unspoken.hypothesis.engine import HypothesisEngine
    from unspoken.hypothesis.revision import HypothesisHandler
    from unspoken.memory.engine import MemoryEngine
    from unspoken.memory.revision import MemoryHandler
    from unspoken.observability.engine import Engine
    from unspoken.observability.revision import Reviser
    r, wr = env.engine(), env.engine_write()
    obs = Engine(env.store, r, wr)
    mem = MemoryEngine(env.store, obs, r, wr)
    care = CareEngine(env.store, obs, r, wr, memory=mem)
    hyp = HypothesisEngine(env.store, obs, r, wr, memory=mem)
    Reviser(env.store, obs, r, wr, extensions=[MemoryHandler(env.store, mem, r), CareHandler(env.store, care, r),
                                              HypothesisHandler(env.store, hyp, r)]).run(limit=10_000)
    return hyp, care, r


def semantic(hyp, care, r, change_key):
    v = hyp.read(r, change_key, H.A)
    hs = {h["family"]: {k: h.get(k) for k in ("presence_status", "presence_reason", "relationship_status",
                                              "relationship_reason", "conflict", "requirements", "version")}
          for h in v["hypotheses"]}
    rec = v["recommendation"]
    reqs = hyp.evidence_requests(r, change_key, H.A)
    cv = care.read(r, H.ID + "request:" + C.care_request()["source_key"], H.A)
    return {"hypotheses": hs,
            "recommendation": {k: rec.get(k) for k in ("status", "recommended", "candidates", "selection")},
            "evidence_requests": [{k: q.get(k) for k in ("state", "candidate_kind", "family")} for q in reqs],
            "care": {"action_classes": cv["decision"]["action_classes"], "actions": cv["decision"]["actions"],
                     "abstain_reasons": cv["decision"]["abstain_reasons"]}}


def try_(fn):
    try:
        fn()
        return {"supported": True}
    except Exception as ex:
        return {"supported": False, "refusal": f"{type(ex).__name__}: {getattr(ex, 'code', '') or ex}"}


def main() -> int:
    dest = pathlib.Path(sys.argv[1])
    t0 = time.perf_counter()
    w = H.world(list(H.PHASE6_GRANTS), in_memory=False)
    build_relate = time.perf_counter() - t0
    out: dict = {}
    try:
        ck = H.view(w)["change_key"]
        before = {h["family"]: h["version"] for h in H.view(w)["hypotheses"]}
        t1 = time.perf_counter()
        out_ = w.offer(H.coverage_ver("cv1", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="18:20"))
        assert all(o.outcome == "accepted" for o in out_), [(o.outcome, o.reason) for o in out_]
        w.run()
        revise_relate = time.perf_counter() - t1
        rel_sem = semantic(w.hyp, w.care, w.read, ck)
        rel_rev = sorted(f for f, x in rel_sem["hypotheses"].items() if x["version"] != before[f])

        ctl = S.Env("sqlite", tmp=w.env.tmp, name="ctl", journal=w.env.journal, gateway=w.env.gw)
        try:
            t2 = time.perf_counter()
            ctl.replay()
            hyp, care, r = engines(ctl)
            replay_sqlite = time.perf_counter() - t2
            sql_sem = semantic(hyp, care, r, ck)
            sql_rev = sorted(f for f, x in sql_sem["hypotheses"].items() if x["version"] != before.get(f))
            # a second Relate store built the same way, so the runtimes compare like with like
            twin = S.Env("relate", tmp=w.env.tmp, name="twin", journal=w.env.journal, gateway=w.env.gw)
            try:
                t3 = time.perf_counter()
                twin.replay()
                engines(twin)
                replay_relate = time.perf_counter() - t3
            finally:
                twin.store.close()
            raw = ctl.grant("researcher", "raw_query")
            unsupported = {
                "read_only_cypher_raw_query": try_(lambda: ctl.store.raw_query(raw, "MATCH (n) RETURN count(n) AS n")),
            }
            try:
                w.caregiver(H.A)                          # records the consent on the shared gateway
                cg = ctl.grant("caregiver", kinds=S.ONLINE, scopes=[H.A], purpose="care", actor_id="carer-1")
                rep = W.what_if(ctl.store, ctl.journal, ctl.gw, cg, H.A, WB.Operation("baseline", {}))
                unsupported["whatif_with_sqlite_as_the_actual_store"] = {
                    "supported": rep["status"] == "reported", "status": rep["status"],
                    "reason": rep.get("reason"), "parity_identical": (rep.get("parity") or {}).get("identical"),
                    "note": "branches are always in-memory Relate stores; here the actual store compared "
                            "against is the SQLite comparator"}
            except Exception as ex:                      # noqa: BLE001
                unsupported["whatif_with_sqlite_as_the_actual_store"] = {"supported": False,
                                                                        "refusal": f"{type(ex).__name__}: {ex}"}
            unsupported["scientific_registry"] = {"supported": False, "refusal": "by design: the registry is a "
                                                  "separate Relate store (science/store.py); there is no SQLite registry"}
        finally:
            ctl.store.close()
        diffs = {k: rel_sem[k] == sql_sem[k] for k in rel_sem}
        out = {"what": "bounded backend comparison on one synthetic household (Phase 6/7 world, one late correction)",
               "semantic_parity": {"identical": all(diffs.values()), "by_section": diffs,
                                   **({} if all(diffs.values()) else {"relate": rel_sem, "sqlite": sql_sem})},
               "revision_scope": {"relate": rel_rev, "sqlite_replay": sql_rev,
                                  "note": "SQLite rebuilt from the journal including the correction; versions "
                                          "compared with Relate's before-correction versions"},
               "runtime_seconds": {"relate_build_world": round(build_relate, 3),
                                   "relate_incremental_revision": round(revise_relate, 3),
                                   "relate_full_replay_and_revision": round(replay_relate, 3),
                                   "sqlite_full_replay_and_revision": round(replay_sqlite, 3),
                                   "note": "one run, wall clock, this machine; not a benchmark"},
               "unsupported_on_sqlite_comparator": unsupported,
               "environment": {"python": platform.python_version(), "os": platform.platform(),
                               "code": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                                      text=True).stdout.strip()},
               "not_claimed": ["that Relate is superior to SQLite", "performance at scale", "clinical benefit"]}
    finally:
        w.close()
    dest.write_text(json.dumps(out, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps({k: out[k] for k in ("semantic_parity", "revision_scope", "runtime_seconds")}, indent=1,
                     default=str)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
