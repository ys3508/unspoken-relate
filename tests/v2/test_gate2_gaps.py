"""Gate 2 accepted-limitation closure (owner, 2026-12-10): T05 erasure-aware receipts within one
household, T06 incomplete lineage never establishes independence, and full JSON Schema
validation of the read and ingest contracts (jsonschema, requirements-v2-dev.txt).

Native in-memory Relate. Synthetic data only.
"""
import copy
import datetime as dt
import json
import pathlib
import unittest

import _care as C
import _mem as M
from jsonschema import Draft202012Validator
from test_trace import KC, feature, rc
from unspoken.contracts.records import ContractError, validate
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.hypothesis import independence as IND
from unspoken.store import schema as S
from unspoken.store.mapping import tombstone
from unspoken.trace.lineage import lineage, overlap_status, shared_ancestry

ROOT = pathlib.Path(__file__).parents[2]
UTC = dt.timezone.utc


def erase_one_input(w, obs_id):
    """The store state `privacy.forget_in_store` leaves when an input of a surviving object is
    erased: the input deleted, a content-free tombstone, a DEPENDS_ON edge from each surviving
    dependent to it, and the dependents marked stale (`evidence_erased`). Built directly: the
    only erasure operation removes a whole household, which takes its derived objects with it,
    so this state is reached in production only by an object outside the erased scope."""
    st = w.env.store
    deps = [d for d in st.dependents([obs_id]) if d != obs_id]
    notes = {"tombstone_id": M.ID + "tombstone:t05", "n_nodes": 1, "n_edges": 0}
    ts = tombstone(seq=0, notes=notes, origin=st.mode, recorded_at=dt.datetime(2026, 3, 20, tzinfo=UTC)).nodes[0]
    st._b.write(delete_ids=[obs_id], nodes=[(S.labels_of("Tombstone"), ts.props)],
                edges=[("DEPENDS_ON", d, ts.id) for d in deps], stale=[(d, "evidence_erased") for d in deps])
    return deps


class T05ErasureAwareReceipts(unittest.TestCase):
    def test_an_erased_input_is_not_recoverable_and_limits_are_stated(self):
        w = M.World(M.base(("kitchen", "lounge")) + [KC], in_memory=True)
        self.addCleanup(w.close)
        day = feature(w, 3)
        before = rc(w, day["id"])
        self.assertEqual((before["reproducibility"], before["current_standing"]["fitness"]),
                         ("reproducible_from_journal_prefix", "current"))
        obs = next(i for i, n in lineage(w.env.store, w.read, day["id"], M.A)["nodes"].items()
                   if n["label"] == "Observation")
        obs_key = obs.split(":")[-1].split("@")[0]
        deps = erase_one_input(w, obs)
        self.assertIn(day["id"], deps)

        after = rc(w, day["id"])
        text = json.dumps(after)
        self.assertNotIn(obs, text)
        self.assertNotIn(obs_key, text)
        self.assertEqual(after["missing_disputed_unavailable"]["erased_inputs"], 1)
        self.assertEqual(after["reproducibility"], "not_reproducible:evidence_erased")
        self.assertNotEqual(after["current_standing"]["fitness"], "current")
        self.assertNotIn("conclusion", after)                      # history, never the current answer
        self.assertIn("historical_conclusion", after)
        self.assertNotEqual(after["lineage_access"], "complete")
        lin = lineage(w.env.store, w.read, day["id"], M.A)
        erased = [n for n in lin["nodes"].values() if n["state"] == "erased"]
        self.assertEqual([sorted(n) for n in erased], [["depth", "label", "roles", "state"]])   # no content
        # The memory read does not serve it as current either.
        cur = next(o for o in w.memory_of("kc").values() if o["label"] == "Feature" and o["window"] == day["window"])
        self.assertNotEqual(cur.get("freshness"), "current")

    def test_household_erasure_refuses_current_and_historical_reads_without_disclosure(self):
        w = M.World(M.base(("kitchen",)) + [KC], in_memory=True)
        self.addCleanup(w.close)
        day = feature(w, 3)["id"]
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, admin, M.A)
        for call in (lambda: rc(w, day),
                     lambda: w.memory.objects(w.read, M.ID + "request:kc", M.A, as_of="2026-03-17T00:00:00Z"),
                     lambda: lineage(w.env.store, w.read, day, M.A)):
            try:
                out = call()
            except (AccessDenied, LookupError) as e:
                self.assertNotIn("kitchen-pir", str(e) + repr(e.args))
                continue
            self.assertFalse(out, "an erased household's history was served")


class T06IncompleteLineage(unittest.TestCase):
    PAIR = {"a": "x", "b": "y", "shared_evidence": [], "shared_derived": [], "shared_channels": [],
            "shared_direct_channels": [], "shares_coverage_basis": False, "shared_by_role": {}}

    def test_rule_precedence(self):
        p = self.PAIR
        self.assertEqual(overlap_status({**p, "lineage_complete": False}), "independence_unknown")
        self.assertEqual(overlap_status({**p, "lineage_complete": False, "shared_channels": ["c"]}),
                         "independence_unknown")
        self.assertEqual(overlap_status({**p, "lineage_complete": True}), "no_known_overlap")
        self.assertEqual(overlap_status({**p, "lineage_complete": True, "shares_coverage_basis": True,
                                         "shared_evidence": ["cov@1"], "shared_by_role": {"coverage": ["cov@1"]}}),
                         "shared_coverage_basis")
        self.assertEqual(overlap_status({**p, "lineage_complete": True, "shared_evidence": ["o@1"],
                                         "shared_by_role": {"direct_support": ["o@1"]}}), "known_shared_evidence")

    def test_a_verification_cannot_turn_unknown_into_independent(self):
        pair = {**self.PAIR, "lineage_complete": False}
        self.assertEqual(IND.interpret(pair, frozenset({("x", "y")})), "independence_unknown")
        self.assertEqual(IND.interpret({**pair, "lineage_complete": True}, frozenset({("x", "y")})),
                         "verified_independent")

    def test_an_erased_input_makes_the_pair_unknown_and_nothing_is_verified_by_lineage(self):
        w = M.World(M.base(("kitchen", "lounge")) + [KC, M.memory_request("lounge", spaces=("lounge",))], in_memory=True)
        self.addCleanup(w.close)
        a, b = feature(w, 3)["id"], feature(w, 3, key="lounge")["id"]
        pair = shared_ancestry(w.env.store, w.read, [a, b], M.A)["pairs"][0]
        self.assertIs(pair["verified_independence"], False)
        self.assertTrue(pair["lineage_complete"])
        self.assertIn(pair["overlap_status"], ("shared_coverage_basis", "no_known_overlap", "known_shared_source"))
        obs = next(i for i, n in lineage(w.env.store, w.read, a, M.A)["nodes"].items() if n["label"] == "Observation")
        erase_one_input(w, obs)
        pair = shared_ancestry(w.env.store, w.read, [a, b], M.A)["pairs"][0]
        self.assertEqual((pair["lineage_complete"], pair["overlap_status"], pair["independent_direct_sources"],
                          pair["verified_independence"]), (False, "independence_unknown", False, False))


class FullSchemaValidation(unittest.TestCase):
    """Real JSON Schema (draft 2020-12) validation, not hand-written field checks."""

    @classmethod
    def setUpClass(cls):
        cls.read = json.loads((ROOT / "schemas/read-0.3-provisional.schema.json").read_text())
        cls.ingest = json.loads((ROOT / "schemas/ingest-1.schema.json").read_text())
        Draft202012Validator.check_schema(cls.read)
        Draft202012Validator.check_schema(cls.ingest)
        cls.rv, cls.iv = Draft202012Validator(cls.read), Draft202012Validator(cls.ingest)
        cls.examples = {f.name: json.loads(f.read_text()) for f in sorted((ROOT / "docs/v2/trace/examples").glob("*.json"))}

    def errors(self, v, doc):
        return [f"{list(e.absolute_path)}: {e.message[:160]}" for e in v.iter_errors(doc)]

    def test_every_engine_generated_example_validates(self):
        self.assertGreaterEqual(len(self.examples), 38)
        for name, doc in self.examples.items():
            self.assertEqual(self.errors(self.rv, doc), [], name)

    def test_the_schema_rejects_invalid_documents(self):
        """Negative controls: a permissive schema would accept these."""
        care = next(d for n, d in self.examples.items() if d["kind"] == "care")
        rec = next(d for n, d in self.examples.items() if d["kind"] == "receipt")
        anc = next(d for n, d in self.examples.items() if d["kind"] == "shared_ancestry")
        bad = []
        x = copy.deepcopy(care); next(iter(x["data"]["cases"].values()))["state"] = "SAFE"; bad.append(("state", x))
        x = copy.deepcopy(rec); x["data"].pop("reproducibility"); bad.append(("reproducibility", x))
        x = copy.deepcopy(rec); x["data"]["historical_conclusion"] = x["data"].get("conclusion", {}); \
            x["data"]["conclusion"] = {}; bad.append(("both conclusions", x))
        x = copy.deepcopy(anc); x["data"]["pairs"][0]["verified_independence"] = True; bad.append(("verified", x))
        x = copy.deepcopy(anc); x["data"]["pairs"][0]["overlap_status"] = "independent"; bad.append(("status", x))
        for label, doc in bad:
            self.assertTrue(self.errors(self.rv, doc), f"schema accepted an invalid document: {label}")

    def test_synthetic_fixtures_and_helper_records_validate_and_agree_with_the_python_contract(self):
        n = 0
        for f in sorted((ROOT / "fixtures/synthetic").rglob("*.jsonl")):
            for line in f.read_text().splitlines():
                if line.strip():
                    n += 1
                    self.assertEqual(self.errors(self.iv, json.loads(line)), [], f.name)
        self.assertGreater(n, 200)
        good = [C.event("a", C.case_key("URGENT_VERIFY"), "administrative_cancel", "adm-1", reason="test_case",
                        evidence_ids=[M.ID + "observation:x@1"]), M.grant("esc-1", ("escalate",))]
        seen = {}
        lookup = lambda ns, rel: seen.get((ns, rel))
        for r in M.base(("kitchen",)):
            if r["entity_type"] == "release":
                got = validate(r, lookup)
                seen[(got.dataset_id, got.release)] = got.basis
        for r in good:
            validate(r, lookup)
            self.assertEqual(self.errors(self.iv, r), [], r["entity_type"])
        no_ev = C.event("b", C.case_key("URGENT_VERIFY"), "administrative_cancel", "adm-1", reason="test_case")
        with self.assertRaises(ContractError):
            validate(no_ev, lookup)
        self.assertTrue(self.errors(self.iv, no_ev), "JSON Schema accepted a cancellation without evidence")


if __name__ == "__main__":
    unittest.main()
