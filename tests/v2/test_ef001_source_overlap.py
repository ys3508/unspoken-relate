"""EF-001 (candidate engineering contract issue, sanitized finding): the public overlap category
must match its documented meaning and the detailed dependency fields.

`known_shared_source` means one physical evidence source (a shared channel, or one device behind
two channels). Before the correction, a channel or device the two conclusions shared only through
coverage records (a contextual dependency) also produced `known_shared_source`, so
`shared_coverage_basis` was unreachable whenever coverage records carry a channel, and two
features whose evidence came from separate devices were labelled one source.

The correction changes the label only. Both categories are overlap: corroboration grouping,
`known_distinct_groups` and `independence_claimed` cannot change, and nothing moves toward
independence. Uses the Phase 7 device worlds (in-memory Relate).
"""
from __future__ import annotations

import unittest

from test_phase7_semantics import DeviceSourceIndependence
from unspoken.hypothesis import independence as IND
from unspoken.trace.lineage import overlap_status


class SourceOverlapCategory(unittest.TestCase):
    def pair(self, shared):
        helper = DeviceSourceIndependence("test_two_channels_of_one_device_are_a_shared_source")
        w = helper.world(shared=shared)
        self.addCleanup(w.close)
        return helper.pair(w)

    def test_separate_devices_sharing_only_coverage_are_a_coverage_basis_not_one_source(self):
        p = self.pair(False)
        self.assertEqual((p["shared_direct_devices"], p["shared_evidence_channels"], p["shared_evidence_devices"]), ([], [], []))
        self.assertTrue(p["shared_channels"])                     # shared, but only through coverage records
        self.assertEqual(set(p["shared_by_role"]), {"coverage"})
        self.assertEqual(p["overlap_status"], "shared_coverage_basis")
        self.assertIs(p["verified_independence"], False)          # still overlap: never independence

    def test_one_device_behind_both_stays_a_shared_source(self):
        p = self.pair(True)
        self.assertEqual(len(p["shared_evidence_devices"]), 1)
        self.assertEqual(p["overlap_status"], "known_shared_source")

    def test_the_category_never_moves_toward_independence(self):
        bare = {"lineage_complete": True, "shared_by_role": {}, "shared_derived": [], "shared_evidence_channels": []}
        context_only = {**bare, "shared_channels": ["c"], "shared_devices": ["d"]}
        self.assertEqual(overlap_status(context_only), "shared_coverage_basis")
        self.assertEqual(overlap_status({**bare, "shared_evidence_devices": ["d"]}), "known_shared_source")
        self.assertEqual(overlap_status(bare), "no_known_overlap")
        # a verification never upgrades a context-only overlap to independence
        self.assertEqual(IND.interpret({**context_only, "a": "x", "b": "y"}, frozenset({("x", "y")})),
                         "shared_coverage_basis")
        g = IND.groups(["x", "y"], [{"a": "x", "b": "y", "category": "shared_coverage_basis"}])
        self.assertEqual((g["known_distinct_groups"], g["independence_claimed"]), (1, False))
        # pairs built without the role split keep the earlier rule
        self.assertEqual(overlap_status({"lineage_complete": True, "shared_by_role": {}, "shared_devices": ["d"]}),
                         "known_shared_source")


if __name__ == "__main__":
    unittest.main()
