"""Phase 7G: Phase 6 semantic completion. Pure-rule tests first (no store), then the few
behaviours that need the engine on in-memory Relate.

Synthetic development only. Every rule tested here is a synthetic development rule.
"""
from __future__ import annotations

import datetime as dt
import unittest

from unspoken.care import lifecycle as LC

H = "household:synthetic:home-a"
D0 = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)


def day(n: float) -> dt.datetime:
    return D0 + dt.timedelta(days=n)


def grant(actor, ops, *, scope=H):
    return {"id": f"grant:{actor}@1", "logical_id": f"grant:{actor}", "version": 1, "actor_id": actor,
            "scope_id": scope, "operations": list(ops), "state": "active", "effective_from_utc": day(0),
            "effective_to_utc": None, "available_at_utc": day(0)}


GRANTS = [grant("adm-1", ["cancel_administratively"]), grant("inst-1", ["verify_placement", "verify_coverage"]),
          grant("carer-1", ["acknowledge"])]
CASE = {"logical_id": "case:urg", "case_key": "urg-key", "scope_id": H, "action_class": "URGENT_VERIFY",
        "state": "OPEN", "basis_ids": ["obs_assessment:a@1", "obs:help@1"], "opened_at_utc": day(16)}


class CancellationEvidence(unittest.TestCase):
    """Administrative cancellation needs evidence that establishes the stated reason."""

    def check(self, reason, evidence, *, others=(), channels=frozenset({"ch:help"}), known_at=day(17)):
        return LC.cancellation_evidence(reason, CASE, list(evidence), case_channels=set(channels),
                                        other_cases=list(others), grants=GRANTS, at=known_at, known_at=known_at)

    MOTION = {"id": "obs:kitchen@1", "label": "Observation", "scope_id": H, "channel_id": "ch:kitchen",
              "available_at_utc": day(16.5), "recorded_at_utc": day(16.5)}

    def test_unrelated_same_household_motion_establishes_no_reason(self):
        for reason in ("confirmed_duplicate", "test_case", "incorrectly_attributed"):
            self.assertIsNotNone(self.check(reason, [self.MOTION]), reason)

    def test_duplicate_needs_a_canonical_case_sharing_basis(self):
        canon = {"id": "case:other@2", "logical_id": "case:other", "label": "CareCase", "scope_id": H,
                 "action_class": "URGENT_VERIFY", "state": "OPEN", "basis_ids": ["obs:help@1"],
                 "opened_at_utc": day(15.9), "known_by_utc": day(16), "recorded_at_utc": day(16)}
        self.assertIsNone(self.check("confirmed_duplicate", [canon], others=[canon]))
        unrelated = {**canon, "basis_ids": ["obs:other@1"]}
        self.assertEqual(self.check("confirmed_duplicate", [unrelated], others=[unrelated]),
                         "duplicate_requires_canonical_case_sharing_basis")
        later = {**canon, "opened_at_utc": day(16.5)}
        self.assertEqual(self.check("confirmed_duplicate", [later], others=[later]),
                         "duplicate_requires_canonical_case_sharing_basis")
        cancelled = {**canon, "state": "CANCELLED_ADMINISTRATIVELY"}
        self.assertEqual(self.check("confirmed_duplicate", [cancelled], others=[cancelled]),
                         "duplicate_requires_canonical_case_sharing_basis")
        itself = {**canon, "logical_id": CASE["logical_id"]}
        self.assertEqual(self.check("confirmed_duplicate", [itself], others=[]),
                         "duplicate_requires_canonical_case_sharing_basis")

    def test_test_case_needs_authorised_provenance_naming_this_case(self):
        mark = {"id": "ctx:t@1", "label": "ContextFact", "scope_id": H, "predicate": LC.TEST_CASE_PREDICATE,
                "value_text": "urg-key", "reported_by": "adm-1", "state": "active", "valid_from_utc": day(16),
                "available_at_utc": day(16.9), "recorded_at_utc": day(16.9)}
        self.assertIsNone(self.check("test_case", [mark]))
        self.assertIsNotNone(self.check("test_case", [{**mark, "value_text": "another-case"}]))
        self.assertIsNotNone(self.check("test_case", [{**mark, "reported_by": "carer-1"}]))   # no authority
        self.assertEqual(self.check("test_case", [{**mark, "available_at_utc": day(18)}]),
                         "cancel_evidence_not_known_when_reported")                           # future evidence
        self.assertEqual(self.check("test_case", [{**mark, "state": "revoked"}]), "cancel_evidence_revoked")

    def test_attribution_error_needs_device_evidence_for_the_case_channels(self):
        moved = {"id": "pl:help@2", "label": "Placement", "scope_id": H, "channel_id": "ch:help", "version": 2,
                 "state": "active", "available_at_utc": day(16.8), "recorded_at_utc": day(16.8)}
        self.assertIsNone(self.check("incorrectly_attributed", [moved]))
        self.assertIsNotNone(self.check("incorrectly_attributed", [{**moved, "version": 1}]))   # not a correction
        self.assertIsNotNone(self.check("incorrectly_attributed", [{**moved, "channel_id": "ch:kitchen"}]))
        cv = {"id": "cv:1@1", "label": "CoverageVerification", "scope_id": H, "channel_id": "ch:help",
              "finding": "coverage_impaired", "method": "on_site_walk_test", "verifier_id": "inst-1",
              "state": "active", "available_at_utc": day(16.8), "recorded_at_utc": day(16.8)}
        self.assertIsNone(self.check("incorrectly_attributed", [cv]))
        self.assertIsNotNone(self.check("incorrectly_attributed", [{**cv, "finding": "coverage_confirmed"}]))
        self.assertIsNotNone(self.check("incorrectly_attributed", [{**cv, "verifier_id": "carer-1"}]))
        self.assertIsNotNone(self.check("incorrectly_attributed", [{**cv, "method": "synthetic_fixture_assumption"}]))


class H5MeasurementImpact(unittest.TestCase):
    """The H5 relationship is a scoped measurement-impact proposition over the departure days."""

    from unspoken.hypothesis import rules as R
    PRES = {"status": "independently_verified", "reason": None, "conflict": False,
            "supporting": ["cv:1@1"], "contradicting": []}
    REL = {"status": "unresolved", "reason": "no_evidence_links_factor_to_change", "conflict": False,
           "supporting": [], "contradicting": []}
    CHANGE = {"departure_days": ["d12", "d13", "d14"]}

    def impact(self, cov, presence=None):
        return self.R._h5_impact(self.CHANGE, presence or self.PRES, dict(self.REL), cov)

    def test_impairment_on_every_departure_day_verifies_impact_but_never_behaviour(self):
        r = self.impact({d: {"status": "impaired", "ids": ["cv:1@1"]} for d in self.CHANGE["departure_days"]})
        self.assertEqual((r["status"], r["reason"]), ("independently_verified", "verified_impairment_on_all_departure_days"))
        self.assertEqual(r["scope"]["resident_behaviour"], "unknown")

    def test_partial_impairment_supports_only_the_named_days(self):
        r = self.impact({"d13": {"status": "impaired", "ids": ["cv:1@1"]}, "d12": {"status": "confirmed", "ids": ["cv:2@1"]}})
        self.assertEqual((r["status"], r["reason"]), ("supported", "verified_impairment_on_some_departure_days"))
        self.assertEqual((r["scope"]["impaired_days"], r["scope"]["confirmed_days"], r["scope"]["unverified_days"]),
                         (["d13"], ["d12"], ["d14"]))

    def test_confirmed_coverage_on_every_departure_day_contradicts_impact(self):
        r = self.impact({d: {"status": "confirmed", "ids": ["cv:2@1"]} for d in self.CHANGE["departure_days"]})
        self.assertEqual((r["status"], r["contradicting"]), ("contradicted", ["cv:2@1"]))

    def test_unverified_days_leave_it_unresolved_and_absent_factor_stays_absent(self):
        r = self.impact({"d12": {"status": "confirmed", "ids": ["cv:2@1"]}})
        self.assertEqual(r["status"], "unresolved")
        absent = {**self.PRES, "status": "contradicted"}
        r = self.R._h5_impact(self.CHANGE, absent, {**self.REL, "status": "contradicted", "reason": "factor_absent"},
                              {d: {"status": "impaired", "ids": ["x"]} for d in self.CHANGE["departure_days"]})
        self.assertEqual(r["status"], "contradicted")


class DeviceSourceIndependence(unittest.TestCase):
    """Two channels of one physical platform are one source, not two (in-memory Relate)."""

    def world(self, *, shared: bool):
        import _mem as M
        recs = M.base(("kitchen", "hall")) + [M.memory_request("kc"), M.memory_request("hall", spaces=("hall",))]
        plats = [M.r("platform", "multi-sensor-1", description="synthetic two-channel unit"),
                 M.r("platform", "multi-sensor-2", description="synthetic second unit")]
        out = []
        for r in recs:
            if r["entity_type"] == "channel" and plats:
                out += plats                                   # after the release, before any channel
                plats = []
            if r["entity_type"] == "channel" and r["source_key"] in ("kitchen-pir", "hall-pir"):
                plat = "multi-sensor-1" if shared or r["source_key"] == "kitchen-pir" else "multi-sensor-2"
                r = {**r, "platform_key": plat}
            out.append(r)
        w = M.World(out)
        self.addCleanup(w.close)
        return w

    def pair(self, w):
        import _mem as M
        from unspoken.trace.lineage import shared_ancestry
        from test_trace import feature
        k3, h3 = feature(w, 3)["id"], feature(w, 3, key="hall")["id"]
        return shared_ancestry(w.env.store, w.read, [k3, h3], M.A)["pairs"][0]

    def test_two_channels_of_one_device_are_a_shared_source(self):
        p = self.pair(self.world(shared=True))
        self.assertEqual(p["shared_direct_channels"], [])                 # different channels...
        self.assertEqual(len(p["shared_direct_devices"]), 1)              # ...one device
        self.assertEqual(p["overlap_status"], "known_shared_source")
        self.assertFalse(p["independent_direct_sources"])
        self.assertFalse(p["device_relation_unknown"])

    def test_two_devices_show_no_known_overlap_and_unknown_devices_are_flagged(self):
        # Positive control: separate devices leave the direct sources separate. (Each feature also
        # cites the other channel as context, so the pair's overall overlap is a shared source in
        # both worlds; the direct fields are what device sharing changes.)
        p = self.pair(self.world(shared=False))
        self.assertEqual((p["shared_direct_devices"], p["independent_direct_sources"], p["device_relation_unknown"]),
                         ([], True, False))
        from unspoken.trace.lineage import overlap_status
        bare = {"lineage_complete": True, "shared_by_role": {}, "shared_derived": [], "shared_channels": []}
        self.assertEqual(overlap_status(bare), "no_known_overlap")
        self.assertEqual(overlap_status({**bare, "shared_devices": ["plat"]}), "known_shared_source")


if __name__ == "__main__":
    unittest.main()
