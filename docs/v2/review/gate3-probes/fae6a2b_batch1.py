import sys, os, traceback
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
root = os.environ["ROOT"]; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
R = {}
def probe(name):
    def d(fn):
        try: R[name] = fn()
        except Exception as x: R[name] = f"ERROR {type(x).__name__}: {str(x)[:110]}"
    return d
from test_science_engine import registry, REL
from unspoken.science import governance as G, registry as RG
@probe("A1 synthetic-fixture review seeking policy approval")
def _():
    reg = registry(); G.grant_authority(reg, release=REL, actor_id="rv", operations=["review_scientific_claim", "approve_policy_scope"], effective_from="2026-01-01")
    c = sorted(reg.nodes("ScientificClaim"), key=lambda n: n["id"])[0]
    try:
        out = G.review(reg, subject_id=c["id"], reviewer_id="rv", conclusion="approved_for_scope", eligible_uses=["operational_policy"], sections=["s"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-02", release=REL)
        return f"accepted: {str(out)[:120]}"
    except Exception as x: return f"refused {type(x).__name__}: {getattr(x, 'code', str(x))[:80]}"
@probe("A2 correction without authority")
def _():
    reg = registry(); b = reg.nodes("InferenceBoundary")[0]
    try: G.record_correction(reg, subject_id=b["id"], actor_id="nobody", reason="x", at="2026-06-03", release=REL, retract=True); return "ACCEPTED (defect)"
    except Exception as x: return f"refused {type(x).__name__}: {getattr(x, 'code', str(x))[:80]}"
@probe("A4 unresolved conflicts visible")
def _():
    reg = registry(); cs = reg.nodes("ScientificConflict"); return f"{len(cs)} ScientificConflict nodes; statuses={sorted({c.get('status') or c.get('resolution') for c in cs})}"
@probe("G3-09 unreviewed protective constraint enforced")
def _():
    reg = registry(); pcs = [b for b in reg.nodes("InferenceBoundary") if b.get("boundary_kind") == "product_constraint"]
    st = sorted({(b.get("review_status") or "none") for b in pcs})
    enf = [b for b in RG.get_boundaries(reg, modality="motion") if b.get("boundary_kind") == "product_constraint" and not b.get("retracted")]
    return f"review_status of product constraints={st}; enforced (non-retracted) motion constraints={len(enf)}"
import _mem as M
from unspoken.store.ops import EdgeOp
from unspoken.store.base import Batch
w = M.World(M.base(("kitchen", "lounge")) + [M.memory_request("mreq")], in_memory=True)
st = w.env.store
fa = [n for n in st.select(w.read, "Feature", [("scope_id", "=", M.A)], scope_ids=[M.A])][0]
oa = [n for n in st.select(w.read, "Observation", [("scope_id", "=", M.A)], scope_ids=[M.A])][0]
ob = [n for n in st.select(w.read, "Observation", [("scope_id", "=", M.B)], scope_ids=[M.B])][0]
def write(e):
    try: st.apply(w.write, Batch(seq=0, nodes=(), edges=(e,))); return "accepted"
    except Exception as x: return f"refused {type(x).__name__}: {getattr(x, 'code', str(x))[:70]}"
R["G3-08 inv: A derived -> B observation"] = write(EdgeOp("DEPENDS_ON", fa["id"], ob["id"]))
R["G3-08 inv: A derived -> A observation"] = write(EdgeOp("DEPENDS_ON", fa["id"], oa["id"]))
R["G3-08 inv: A derived -> own household (MEMORY_OF)"] = write(EdgeOp("MEMORY_OF", fa["id"], M.A))
@probe("G1 comparable episodes never cross households")
def _():
    from unspoken.memory.episodes import comparable_episodes
    ch = [n for n in st.select(w.read, "ChangeRecord", [("scope_id", "=", M.A)], scope_ids=[M.A])]
    if not ch: return "NOT RUN: no change record in world"
    r = comparable_episodes(st, w.caregiver(M.A), M.A, ch[0]["id"])
    eps = r.get("episodes", r) if isinstance(r, dict) else r
    return f"episodes={len(eps)}; foreign scopes={[e for e in eps if isinstance(e, dict) and e.get('scope_id') not in (None, M.A)]}"
@probe("F1 self-audit leaves authoritative state unchanged")
def _():
    from unspoken.audit.selfaudit import self_audit
    from unspoken.whatif.engine import fingerprint
    b = fingerprint(st, w.env.journal, w.env.gw); a = self_audit(st, w.read, M.A, cutoff=M.ts(17))
    return f"keys={sorted(a)[:6]}; unchanged={fingerprint(st, w.env.journal, w.env.gw) == b}"
w.close()
for k, v in R.items(): print(k, "=>", v)
