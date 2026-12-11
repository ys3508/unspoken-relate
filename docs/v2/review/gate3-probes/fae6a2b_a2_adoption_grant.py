import sys, os
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
root = os.environ["ROOT"]; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
import _hyp as H
from test_science_engine import registry, adoption, ADOPTER
for label, extra in (("no adopt grant", ()), ("granted adopter (control)", (ADOPTER,))):
    reg = registry(); h = reg.content_hash()
    w = H.world(extra, in_memory=True); w.hyp.science = {h: reg}
    out = w.offer(adoption(h))[0]; w.run()
    sc = {x["family"]: x for x in H.view(w)["hypotheses"]}["H5"].get("science_context") or {}
    print(f"[A2 {label}] ingest={out.outcome}/{out.reason} | science_context status={sc.get('status')} | release cited={bool(sc.get('release') or sc.get('registry_hash'))}")
    w.close(); reg.close()
