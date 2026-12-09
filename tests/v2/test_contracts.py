"""Development tests for the data contracts: V2-01, V2-02, V2-03."""
import datetime as dt
import json
import unittest

import _support as S
from unspoken.contracts import ids, jsonio, records, timebase
from unspoken.contracts.errors import ContractError
from unspoken.contracts.export_schema import build as build_schema
from unspoken.store.ops import Batch, EdgeOp, NodeOp
from unspoken.store.writer import SchemaViolation


def code(fn, *a, **kw) -> str:
    try:
        fn(*a, **kw)
    except (ContractError, SchemaViolation) as e:
        return e.code
    return "accepted"


class Identifiers(unittest.TestCase):
    def test_round_trip_and_versions(self):
        lid = ids.make("synthetic", "v1", "observation", "km-0700")
        self.assertEqual(ids.split_node_id(ids.node_id(lid, 3)), (lid, 3))
        self.assertEqual(ids.namespace_of(lid + "@2"), "synthetic")

    def test_malformed_identifiers_are_refused(self):
        for bad in ("home-a", "Synthetic:v1:household:a", "synthetic:v1:household:", "a:b:c:d:e", 7, None):
            self.assertEqual(code(ids.parse, bad), "bad_id", bad)
        self.assertEqual(code(ids.node_id, "synthetic:v1:household:a", 0), "bad_version")


class StrictJson(unittest.TestCase):
    def test_duplicate_keys_and_non_finite_numbers(self):
        self.assertEqual(code(jsonio.loads, '{"a": 1, "a": 2}'), "duplicate_key")
        self.assertEqual(code(jsonio.loads, '{"a": NaN}'), "non_finite_number")
        self.assertEqual(code(jsonio.canonical, {"a": float("inf")}), "non_finite_number")

    def test_canonical_form_ignores_key_order_and_offset(self):
        a = dt.datetime(2026, 1, 5, 9, tzinfo=dt.timezone.utc)
        b = a.astimezone(dt.timezone(dt.timedelta(hours=8)))
        self.assertEqual(jsonio.canonical({"x": 1, "t": a}), jsonio.canonical({"t": b, "x": 1}))


class TimeNormalisation(unittest.TestCase):
    """V2-01. Relate compares 09:00Z and 17:00+08:00 as different; we store one form."""

    def setUp(self):
        self.env = S.Env()
        self.env.load()

    def tearDown(self):
        self.env.close()

    def test_same_instant_two_offsets_is_one_fact(self):
        east = S.obs("km-0700", "15:00:00+08:00", "16:00:00+08:00", "16:00:00+08:00")
        self.assertEqual(self.env.ingestor.offer(east).outcome, "duplicate")

    def test_offset_is_normalised_and_the_original_kept(self):
        out = self.env.ingestor.offer(S.obs("km-1200", "20:00:00+08:00", "21:00:00+08:00", "21:00:00+08:00"))
        self.assertEqual(out.outcome, "accepted")
        node = self.env.store.get(self.env.engine(), [out.node_id], scope_ids=None)[out.node_id]
        self.assertEqual(node["event_start_utc"], dt.datetime(2026, 1, 5, 12, tzinfo=dt.timezone.utc))
        self.assertEqual(node["event_start_utc"].utcoffset(), dt.timedelta(0))
        self.assertEqual(node["tz_original"], "+08:00")

    def test_time_without_zone_in_a_utc_release_is_quarantined(self):
        out = self.env.ingestor.offer(S.obs("km-1300", "13:00:00", "14:00:00Z", "14:00:00Z"))
        self.assertEqual((out.outcome, out.reason), ("quarantined", "ambiguous_time:event_start"))

    def test_each_basis_accepts_only_its_own_form(self):
        self.assertEqual(code(timebase.parse, "local_wall_clock", "2026-01-05T09:00:00Z"), "ambiguous_time:time")
        self.assertEqual(code(timebase.parse, "day", "2026-01-05T09:00:00"), "ambiguous_time:time")
        self.assertEqual(code(timebase.parse, "relative_seconds", "12"), "ambiguous_time:time")
        self.assertEqual(code(timebase.parse, "relative_seconds", -1), "ambiguous_time:time")
        self.assertEqual(timebase.parse("relative_seconds", 12), 12.0)
        self.assertEqual(timebase.parse("day", "2026-01-05"), dt.date(2026, 1, 5))


class MixedTimeTypes(unittest.TestCase):
    """V2-02. A zoned value compared with a local one yields null in Relate and the row vanishes."""

    def setUp(self):
        self.env = S.Env()
        self.env.load()

    def tearDown(self):
        self.env.close()

    def _node(self, **override):
        nid = "synthetic:v1:observation:mixed@1"
        props = {"id": nid, "logical_id": nid[:-2], "version": 1, "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic",
                 "release": "v1", "recorded_at_utc": S.T0, "channel_id": "synthetic:v1:channel:kitchen-motion",
                 "scope_id": S.HOME_A, "scope_kind": "household", "precision": "hour_window", "result": "detected",
                 "quality": "ok", "source_id": "synthetic:v1:source:fixture", "availability_basis": "fixture",
                 "event_start_utc": S.T0, "event_end_utc": S.T0, "available_at_utc": S.T0}
        props.update(override)
        return Batch(seq=0, nodes=(NodeOp("Observation", nid, {k: v for k, v in props.items() if v is not None}),))

    def _write(self, batch):
        return code(self.env.store._validate, batch)

    def test_local_value_in_a_utc_property_is_refused(self):
        self.assertEqual(self._write(self._node(event_start_utc=dt.datetime(2026, 1, 5, 9))), "time_type_mismatch")

    def test_non_utc_offset_in_a_utc_property_is_refused(self):
        east = dt.datetime(2026, 1, 5, 17, tzinfo=dt.timezone(dt.timedelta(hours=8)))
        self.assertEqual(self._write(self._node(event_start_utc=east)), "time_type_mismatch")

    def test_property_of_another_family_is_refused(self):
        batch = self._node(event_start_utc=None, event_start_local=dt.datetime(2026, 1, 5, 9))
        self.assertEqual(self._write(batch), "time_type_mismatch")

    def test_as_of_must_be_in_the_release_basis(self):
        from unspoken.store.view import View
        view = View(self.env.store, self.env.engine())
        self.assertEqual(code(view.observations, S.HOME_A, as_of="2026-01-05T12:00:00"), "ambiguous_time:as_of")
        self.assertEqual(code(view.observations, S.HOME_A, as_of="2026-01-05"), "ambiguous_time:as_of")
        self.assertEqual(len(view.read_log), 0)


class ClosedVocabulary(unittest.TestCase):
    """V2-03. Relate accepts unknown labels, types, properties and values; the write layer does not."""

    def setUp(self):
        self.env = S.Env()
        self.env.load()

    def tearDown(self):
        self.env.close()

    def test_record_contract_is_closed(self):
        offer = lambda r: (lambda o: (o.outcome, o.reason))(self.env.ingestor.offer(r))
        self.assertEqual(offer({**S.obs("x1", "12:00:00Z", "13:00:00Z", "13:00:00Z"), "note": "free text"}),
                         ("rejected", "unknown_key"))
        self.assertEqual(offer(S.obs("x2", "12:00:00Z", "13:00:00Z", "13:00:00Z", result="probably")),
                         ("rejected", "bad_enum:result"))
        self.assertEqual(offer({**S.obs("x3", "12:00:00Z", "13:00:00Z", "13:00:00Z"), "contract": "unspoken.ingest/9"}),
                         ("rejected", "bad_contract"))
        self.assertEqual(offer(S.rec("resident", "r1")), ("rejected", "bad_enum:entity_type"))
        self.assertEqual(offer("not an object"), ("rejected", "bad_type:record"))

    def test_weak_basis_cannot_claim_verified_coverage(self):
        bad = S.rec("coverage", "c9", channel_key="kitchen-motion", event_start=S.DAY + "12:00:00Z",
                    event_end=S.DAY + "13:00:00Z", available_at=S.DAY + "13:00:00Z", availability_basis="fixture",
                    status="verified_available", basis="inferred_from_gap")
        out = self.env.ingestor.offer(bad)
        self.assertEqual((out.outcome, out.reason), ("rejected", "coverage_basis_too_weak"))

    def test_write_layer_refuses_what_is_not_registered(self):
        v, core = self.env.store._validate, {"origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "v1",
                                             "recorded_at_utc": S.T0}
        hid = "synthetic:v1:household:home-z"
        self.assertEqual(code(v, Batch(0, (NodeOp("Diagnosis", hid, {"id": hid, **core}),))), "unknown_label")
        self.assertEqual(code(v, Batch(0, (NodeOp("Household", hid, {"id": hid, **core, "risk": "high"}),))),
                         "unknown_property")
        self.assertEqual(code(v, Batch(0, (NodeOp("Household", hid, {"id": hid, **core,
                                                                     "composition_status": "crowded"}),))), "enum_value")
        self.assertEqual(code(v, Batch(0, (NodeOp("Household", hid, {"id": hid, **core, "origin": "LIVE_CARE"}),))),
                         "mode_mismatch")
        self.assertEqual(code(v, Batch(0, (), (EdgeOp("CAUSED", S.HOME_A, S.HOME_B),))), "unknown_relationship")
        self.assertEqual(code(v, Batch(0, (), (EdgeOp("SERVES", S.HOME_A, "synthetic:v1:channel:kitchen-motion"),))),
                         "relationship_direction")
        self.assertEqual(code(v, Batch(0, (), (EdgeOp("SERVES", "synthetic:v1:channel:kitchen-motion",
                                                      "synthetic:v1:household:nowhere"),))), "dangling_edge")
        self.assertEqual(code(v, Batch(0, (NodeOp("Household", S.HOME_A, {"id": S.HOME_A, **core}),))), "node_exists")

    def test_relate_alone_would_accept_an_unknown_value(self):
        """Pins the reason the write layer exists. If Relate starts refusing this, revisit S02c."""
        conn = self.env.store._b._c
        conn.execute("CREATE (:Node:Household:Scope {id: 'synthetic:v1:household:raw', origin: 'ANYTHING', "
                     "dataset_id: 'synthetic', release: 'v1', recorded_at_utc: datetime('2026-01-01T00:00:00Z'), "
                     "composition_status: 'crowded'})").consume()
        n = conn.execute("MATCH (n:Node {id: 'synthetic:v1:household:raw'}) RETURN count(n) AS n").single()["n"]
        self.assertEqual(n, 1)

    def test_relate_itself_refuses_what_it_can(self):
        conn = self.env.store._b._c
        bad = {"duplicate id": "CREATE (:Node:Household:Scope {id: '%s', origin: 'SYNTHETIC_LAB', dataset_id: "
                               "'synthetic', release: 'v1', recorded_at_utc: datetime('2026-01-01T00:00:00Z')})" % S.HOME_A,
               "missing required": "CREATE (:Node {id: 'synthetic:v1:household:q'})",
               "local time in utc property": "MATCH (n:Node {id: '%skm-0700@1'}) SET n.event_start_utc = "
                                             "localdatetime('2026-01-05T07:00:00')" % S.OBS,
               "wrong direction": "MATCH (a:Node {id: '%s'}), (b:Node {id: 'synthetic:v1:channel:kitchen-motion'}) "
                                  "CREATE (a)-[:SERVES]->(b)" % S.HOME_A}
        for name, statement in bad.items():
            with self.assertRaises(Exception, msg=name) as ctx:
                conn.execute(statement).consume()
            self.assertEqual(getattr(ctx.exception, "kind", None), "ConstraintVerificationFailed", name)


class SchemaFile(unittest.TestCase):
    def test_committed_json_schema_matches_the_code(self):
        committed = json.loads((S.ROOT / "schemas" / "ingest-1.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(committed, build_schema())

    def test_every_fixture_record_validates(self):
        seen = {}
        lookup = lambda ns, rel: seen.get((ns, rel))
        for r in S.fixture_records():
            got = records.validate(r, lookup)
            if got.entity_type == "release":
                seen[(got.dataset_id, got.release)] = got.basis


if __name__ == "__main__":
    unittest.main()
