"""G3-08 reachability: do engine paths create relationships between two households' records?
Scans every edge of worlds built from existing synthetic fixtures with two households (memory
store). Prints the number of edges whose two ends belong to different households."""
import json, os, sys
sys.path[:0] = [os.getcwd()]
import _hyp as H, _mem as M
import test_episodes_labels as EP

def scan(name, w):
    st = w.env.store
    nodes = {n["id"]: n for n in st._b.all_nodes()}
    owner = st._row_scopes(list(nodes.values()))
    edges = st._b.all_edges()
    homes = sorted({o for o in owner.values() if o})
    cross = [(t, s, d) for t, s, d in edges if owner.get(s) and owner.get(d) and owner[s] != owner[d]]
    return {"world": name, "households": homes, "edges": len(edges), "cross_household_edges": len(cross),
            "examples": cross[:3]}

out = []
w = EP.world(extra=[EP.late_request("late-b", home="home-b")]); w.run()
out.append(scan("memory episodes, two households", w)); w.close()

w = H.world(H.PHASE6_GRANTS)
w.offer(H.fact("fb", "routine_change", home="home-b", by=None, role="operator", hhmm="18:05")); w.run()
# hostile inputs: a home-a request that names home-b's fact as evidence; a home-a observation on home-b's channel
change_key = H.view(w)["change_key"]
w.offer(H.evreq("x1", "rq-x", "request", "carer-3", candidate_kind="verify_device_coverage", change_key=change_key,
                recommendation_id=[H.view(w)["recommendation"]["id"]]))
w.offer(H.evreq("x2", "rq-x", "fulfil", "inst-2", at="18:20", evidence_ids=[H.ID + "context:fb@1"]))
w.offer(M.det("kitchen-pir", "home-b", 17, 0, "18:40"))
w.run()
out.append(scan("hypothesis world plus home-b fact and hostile references", w)); w.close()
print(json.dumps(out, indent=1))
