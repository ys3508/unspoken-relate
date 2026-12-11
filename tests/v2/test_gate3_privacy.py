"""Gate 3, G3-08: engine-level privacy of id-addressed reads and of relationships.

1. A version of another household and a version that does not exist get the same answer from the
   engine's own `lineage`, `receipt` and `explain`. Before the fix, the foreign id was refused with
   `scope_not_granted` and a record count, while the missing id was "not found".
2. A caller without access to the household is still refused (AccessDenied).
3. The store admits no relationship between two households' records, so a household's lineage
   can never contain, name or count another household's records.
Synthetic, in memory.
"""
from __future__ import annotations

import unittest

import _hyp as H
import _mem as M
import test_episodes_labels as EP
from unspoken.governance.gateway import AccessDenied
from unspoken.store.ops import Batch, EdgeOp
from unspoken.store.writer import SchemaViolation
from unspoken.trace.api import ReadAPI


def answer(fn):
    try:
        fn()
    except Exception as e:                                   # noqa: BLE001 - the answer is the point
        return type(e).__name__, getattr(e, "code", None), str(e)
    return "answered"


def cross_household_edges(w) -> list[tuple]:
    st = w.env.store
    nodes = st._b.all_nodes()
    owner = st._row_scopes(nodes)
    return [(t, a, b) for t, a, b in st._b.all_edges()            # backends return (type, src, dst)
            if owner.get(a) and owner.get(b) and owner[a] != owner[b]]


class ForeignIdIsAMissingId(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = H.world(H.PHASE6_GRANTS)
        w = cls.w
        cls.api = ReadAPI(w.env.store, w.obs, w.memory, w.env.journal, hypothesis=w.hyp)
        cls.hid = H.view(w)["hypotheses"][0]["id"]
        cls.missing = cls.hid.rsplit(":", 1)[0] + ":ffffffffffffffffffffffffffffffff@1"
        cls.carer_b = w.caregiver(scope=M.B, actor="carer-b")
        cls.carer_a = w.caregiver(scope=M.A, actor="carer-1")

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_lineage_receipt_and_explain_do_not_distinguish(self):
        for name in ("lineage", "receipt", "explain"):
            f = getattr(self.api, name)
            foreign = answer(lambda: f(self.carer_b, self.hid, M.B))
            missing = answer(lambda: f(self.carer_b, self.missing, M.B))
            self.assertEqual(foreign[:2], missing[:2], name)
            # the message names only the id the caller sent, in the same words
            self.assertEqual(foreign[2].replace(self.hid, "<id>"), missing[2].replace(self.missing, "<id>"), name)
            self.assertNotIn("records found", foreign[2])
            self.assertNotEqual(foreign[0], "AccessDenied", name)

    def test_a_caller_without_access_to_the_household_is_still_refused(self):
        with self.assertRaises(AccessDenied):
            self.api.lineage(self.carer_b, self.hid, M.A)
        with self.assertRaises(AccessDenied):
            self.api.lineage(self.carer_b, self.missing, M.A)

    def test_authorised_lineage_and_receipt_are_unchanged(self):
        lin = self.api.lineage(self.carer_a, self.hid, M.A)["data"]
        self.assertEqual(lin["subject"], self.hid)
        self.assertGreater(len(lin["nodes"]), 1)
        self.assertEqual(lin["inputs_not_available_to_caller"], 0)
        for gone in ("withheld_outside_scope", "unavailable"):
            self.assertNotIn(gone, lin)
        rec = self.api.receipt(self.carer_a, self.hid, M.A)["data"]
        self.assertEqual(rec["missing_disputed_unavailable"]["inputs_not_available_to_caller"], 0)
        self.assertEqual(rec["lineage_access"], "complete")


class InjectedInput:
    """A read-only view of a real store that also reports one extra DEPENDS_ON edge from `subject`
    to `target`. The store itself refuses such an edge (`cross_subject_edge`), so this is how a
    test presents a version with a foreign or a nonexistent input to the engine's read paths."""

    def __init__(self, store, subject: str, target: str) -> None:
        self._s, self.subject, self.target = store, subject, target

    def __getattr__(self, name):
        return getattr(self._s, name)

    def edges_from(self, grant, ids, types, *, scope_ids):
        out = list(self._s.edges_from(grant, ids, types, scope_ids=scope_ids))
        if "DEPENDS_ON" in types and self.subject in ids:
            out.append((self.subject, self.target))
        return out


class ForeignAndMissingInputsAreOneCategory(unittest.TestCase):
    """Devin's G3-08 criteria: an input of another household and a nonexistent input give
    byte-identical lineage, receipt and shared ancestry; no foreign id, no split count; the result
    still says it is incomplete, and independence becomes unknown."""

    @classmethod
    def setUpClass(cls):
        import datetime as dt
        from unspoken.trace import lineage as L
        from unspoken.trace import receipt as R
        cls.L, cls.R = L, R
        cls.w = w = H.world(H.PHASE6_GRANTS)
        w.offer(H.fact("fb", "routine_change", home="home-b", by=None, role="operator", hhmm="18:05"))
        w.run()
        cls.foreign = H.ID + "context:fb@1"
        hyps = H.view(w)["hypotheses"]
        cls.hid, cls.other = hyps[0]["id"], hyps[1]["id"]
        cls.missing = H.ID + "context:does-not-exist@1"
        cls.grant = w.caregiver(scope=M.A, actor="carer-1")
        cls.clock = staticmethod(lambda: dt.datetime(2026, 3, 18, 12, 0, tzinfo=dt.timezone.utc))

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def views(self, target):
        import json
        st = InjectedInput(self.w.env.store, self.hid, target) if target else self.w.env.store
        lin = self.L.lineage(st, self.grant, self.hid, M.A)
        rec = self.R.receipt(st, self.grant, self.hid, M.A, obs=self.w.obs, mem=self.w.memory,
                             journal=self.w.env.journal, clock=self.clock, care=getattr(self.w, "care", None))
        anc = self.L.shared_ancestry(st, self.grant, [self.hid, self.other], M.A)
        return {k: json.dumps(v, sort_keys=True, default=str) for k, v in
                (("lineage", lin), ("receipt", rec), ("shared_ancestry", anc))}, lin, rec, anc

    def test_foreign_and_nonexistent_inputs_are_byte_identical(self):
        foreign, lin, rec, anc = self.views(self.foreign)
        missing, *_ = self.views(self.missing)
        for k in foreign:
            self.assertEqual(foreign[k], missing[k], k)
            self.assertNotIn(self.foreign, foreign[k], k)
            self.assertNotIn("home-b", foreign[k], k)
            self.assertNotIn("withheld", foreign[k], k)
        # honest: the caller is told the lineage is incomplete, not why
        self.assertEqual(lin["inputs_not_available_to_caller"], 1)
        self.assertEqual(rec["lineage_access"], "incomplete")
        self.assertEqual(rec["reproducibility"], "not_reproducible:inputs_not_available")
        pair = anc["pairs"][0]
        self.assertFalse(pair["lineage_complete"])
        self.assertEqual(pair["overlap_status"], "independence_unknown")
        self.assertFalse(pair["independent_direct_sources"])

    def test_authorised_positive_control(self):
        base, lin, rec, anc = self.views(None)
        foreign, flin, *_ = self.views(self.foreign)
        self.assertEqual(lin["inputs_not_available_to_caller"], 0)
        self.assertEqual(rec["lineage_access"], "complete")
        self.assertTrue(anc["pairs"][0]["lineage_complete"] in (True, False))
        # the unavailable input changes nothing else: same nodes, edges, depths and breaches
        for k in ("subject", "nodes", "edges", "horizon_breaches"):
            self.assertEqual(lin[k], flin[k], k)


class NoRelationshipAcrossHouseholds(unittest.TestCase):
    def test_engine_paths_create_none_and_the_store_refuses_one(self):
        w = EP.world(extra=[EP.late_request("late-b", home="home-b")])
        try:
            w.run()
            self.assertEqual(cross_household_edges(w), [])
            st = w.env.store
            nodes = {n["id"]: n for n in st._b.all_nodes()}
            owner = st._row_scopes(list(nodes.values()))
            # an edge of home-a, re-pointed at a record of home-b with the same label
            for t, s, d in st._b.all_edges():
                if owner.get(s) == M.A and owner.get(d) == M.A:
                    other = next((i for i, n in nodes.items() if owner.get(i) == M.B
                                  and n["label"] == nodes[d]["label"]), None)
                    if other:
                        break
            else:
                self.fail("no edge with a home-b counterpart in this world")
            grant = w.env.ingestor._grant
            with self.assertRaises(SchemaViolation) as cm:
                st.check(grant, Batch(seq=0, edges=(EdgeOp(t, s, other),)))
            self.assertEqual(cm.exception.code, "cross_subject_edge")
        finally:
            w.close()

    def test_hostile_references_create_none(self):
        w = H.world(H.PHASE6_GRANTS)
        try:
            w.offer(H.fact("fb", "routine_change", home="home-b", by=None, role="operator", hhmm="18:05"))
            w.run()
            key = H.view(w)["change_key"]
            w.offer(H.evreq("x1", "rq-x", "request", "carer-3", candidate_kind="verify_device_coverage",
                            change_key=key, recommendation_id=[H.view(w)["recommendation"]["id"]]))
            w.offer(H.evreq("x2", "rq-x", "fulfil", "inst-2", at="18:20", evidence_ids=[H.ID + "context:fb@1"]))
            w.run()
            self.assertEqual(cross_household_edges(w), [])
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()
