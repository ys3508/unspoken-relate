"""R28 investigations, pure rules (investigation.py): prerequisite boundaries, configuration
provenance and sensitivity, and every analysis outcome. Synthetic inputs, no store.

What these show is the declared development rule, not scientific support: the thresholds are
unvalidated (CONFIG status `development_unvalidated`)."""
from __future__ import annotations

import copy
import datetime as dt
import unittest

from unspoken.hypothesis import investigation as INV

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 3, 3, tzinfo=UTC)
DAY = dt.timedelta(days=1)


def data(**kw) -> dict:
    base = {"interval": (T0, T0 + 14 * DAY), "change_id": "cr@1", "baseline_id": "rv@1", "baseline_days": 21,
            "change_days": [{"id": f"d{i}@1", "class": "departure", "day": T0 + i * DAY} for i in range(14)],
            "intervals": {"count": {"low": 5.0, "high": 9.0}},
            "sustained": [{"key": "count", "direction": "lower"}], "reference_days": [T0 - (i + 1) * DAY for i in range(21)],
            "season": [{"id": f"s{i}@1", "values": {"count": 7.0}} for i in range(14)],
            "channels": ["ch-a", "ch-b"], "statuses": [{"id": "st@1", "channel_id": "ch-a", "state": "ok",
                                                        "start": T0, "end": T0 + 14 * DAY}],
            "observations": [], "channel_independence": {"ch-a|ch-b": None}}
    return {**base, **kw}


def cfg(**values) -> dict:
    c = copy.deepcopy(INV.CONFIG)
    c["values"].update(values)
    c["version"] = "test-" + "-".join(f"{k}={v}" for k, v in sorted(values.items())) if values else c["version"]
    return c


def unmet(d, c=None) -> dict[str, list]:
    return {k: v["unmet"] for k, v in INV.prerequisites(d, c or INV.CONFIG).items()}


class Configuration(unittest.TestCase):
    def test_the_default_thresholds_are_declared_versioned_and_unvalidated(self):
        self.assertEqual((INV.CONFIG["id"], INV.CONFIG["version"], INV.CONFIG["status"]),
                         ("nbe-investigation-thresholds", "0.1-development", "development_unvalidated"))
        v = INV.CONFIG["values"]
        self.assertEqual((v["min_baseline_days"], v["min_change_days"], v["min_season_days"], v["min_channels"],
                          v["season_half_window_days"]), (21, 14, 14, 2, 14))

    def test_every_prerequisite_result_names_its_configuration(self):
        self.assertEqual({p["config"] for p in INV.prerequisites(data(), INV.CONFIG).values()},
                         {"nbe-investigation-thresholds@0.1-development"})
        c = cfg(min_baseline_days=28)
        self.assertEqual({p["config"] for p in INV.prerequisites(data(), c).values()},
                         {"nbe-investigation-thresholds@test-min_baseline_days=28"})

    def test_an_incomplete_configuration_is_refused(self):
        bad = copy.deepcopy(INV.CONFIG)
        del bad["values"]["min_channels"]
        with self.assertRaisesRegex(ValueError, "investigation_config_incomplete:min_channels"):
            INV.validate_config(bad)
        with self.assertRaisesRegex(ValueError, "investigation_config_incomplete:status"):
            INV.validate_config({k: v for k, v in INV.CONFIG.items() if k != "status"})


class Boundaries(unittest.TestCase):
    def test_exactly_at_each_threshold_is_met(self):
        self.assertEqual(unmet(data()), {k: [] for k in INV.KINDS})

    def test_one_below_each_threshold_is_unmet_with_its_numbers(self):
        got = unmet(data(baseline_days=20, change_days=data()["change_days"][:13], season=data()["season"][:13],
                         channels=["ch-a"], statuses=[]))
        self.assertEqual(got, {
            "multi_week_trend_review": ["comparable_history:baseline_days=20<21",
                                        "comparable_history:change_days=13<14"],
            "seasonal_baseline_comparison": ["same_season_history:eligible_days=13<14"],
            "sensor_health_log_review": ["device_status_records:none_for_the_channels_behind_the_change"],
            "cross_sensor_consistency_check": ["second_channel:channels_covering_the_spaces=1<2"]})

    def test_each_prerequisite_is_independent_of_the_others(self):
        self.assertEqual(unmet(data(baseline_days=20))["multi_week_trend_review"],
                         ["comparable_history:baseline_days=20<21"])
        self.assertEqual(unmet(data(change_days=data()["change_days"][:13]))["multi_week_trend_review"],
                         ["comparable_history:change_days=13<14"])
        self.assertEqual(unmet(data(baseline_days=20))["seasonal_baseline_comparison"], [])


class Sensitivity(unittest.TestCase):
    """How the outcome depends on the declared values. Shown, not tuned: the default is unchanged."""

    def test_baseline_threshold_sensitivity(self):
        table = {t: unmet(data(baseline_days=21), cfg(min_baseline_days=t))["multi_week_trend_review"] == []
                 for t in (14, 21, 22, 28)}
        self.assertEqual(table, {14: True, 21: True, 22: False, 28: False})

    def test_persistence_fraction_sensitivity(self):
        days = [{"id": f"d{i}@1", "class": "departure" if i % 7 < 4 else "within_reference", "day": T0 + i * DAY}
                for i in range(14)]
        out = {f: INV.analyse("multi_week_trend_review", data(change_days=days), cfg(persist_fraction=f))["outcome"]
               for f in (0.5, 0.6)}
        self.assertEqual(out, {0.5: "support", 0.6: "inconclusive"})        # 4/7 = 0.571

    def test_channel_threshold_sensitivity(self):
        self.assertEqual(unmet(data(), cfg(min_channels=3))["cross_sensor_consistency_check"],
                         ["second_channel:channels_covering_the_spaces=2<3"])


class Trend(unittest.TestCase):
    def outcome(self, classes):
        days = [{"id": f"d{i}@1", "class": c, "day": T0 + i * DAY} for i, c in enumerate(classes)]
        r = INV.analyse("multi_week_trend_review", data(change_days=days), INV.CONFIG)
        return r["outcome"], r["reason"]

    def test_persists_in_every_complete_week(self):
        self.assertEqual(self.outcome(["departure"] * 14), ("support", "departure_persists_in_every_complete_week"))

    def test_returns_within_reference_in_the_last_week(self):
        self.assertEqual(self.outcome(["departure"] * 7 + ["within_reference"] * 7),
                         ("contradict", "within_reference_in_the_last_complete_week"))

    def test_a_week_with_too_few_eligible_days_is_a_coverage_gap(self):
        self.assertEqual(self.outcome(["departure"] * 7 + ["incomplete_sensing"] * 4 + ["departure"] * 3),
                         ("inconclusive", "coverage_gap_in_weeks:[1]"))

    def test_fewer_than_two_complete_weeks(self):
        self.assertEqual(self.outcome(["departure"] * 13), ("inconclusive", "fewer_than_two_complete_weeks"))

    def test_mixed_weeks(self):
        self.assertEqual(self.outcome(["departure"] * 7 + ["departure"] * 2 + ["within_reference"] * 5),
                         ("inconclusive", "departure_varies_between_weeks"))

    def test_lineage_names_the_change_its_baseline_and_every_day(self):
        r = INV.analyse("multi_week_trend_review", data(), INV.CONFIG)
        self.assertEqual(r["input_ids"], sorted({"cr@1", "rv@1", *(f"d{i}@1" for i in range(14))}))


class Season(unittest.TestCase):
    def outcome(self, values, sustained=None):
        season = [{"id": f"s{i}@1", "values": {"count": v}} for i, v in enumerate(values)]
        kw = {} if sustained is None else {"sustained": sustained}
        r = INV.analyse("seasonal_baseline_comparison", data(season=season, **kw), INV.CONFIG)
        return r["outcome"], r["reason"]

    def test_the_same_departure_one_year_earlier_contradicts_novelty(self):
        self.assertEqual(self.outcome([2.0] * 14), ("contradict", "same_direction_departure_in_the_same_season"))

    def test_no_departure_one_year_earlier_supports_novelty(self):
        self.assertEqual(self.outcome([7.0] * 14), ("support", "no_same_direction_departure_in_the_same_season"))

    def test_an_opposite_departure_is_not_a_recurrence(self):
        self.assertEqual(self.outcome([12.0] * 14)[0], "support")

    def test_partial_recurrence_is_inconclusive(self):
        self.assertEqual(self.outcome([2.0] * 5 + [7.0] * 9), ("inconclusive", "partial_recurrence_in_the_same_season"))

    def test_without_a_sustained_direction_nothing_is_compared(self):
        self.assertEqual(self.outcome([2.0] * 14, sustained=[]), ("inconclusive", "no_sustained_direction_to_compare"))


class Health(unittest.TestCase):
    def outcome(self, statuses):
        r = INV.analyse("sensor_health_log_review", data(channels=["ch-a"], statuses=statuses), INV.CONFIG)
        return r["outcome"], r["reason"], r["measures"]["dimension"]

    def test_an_interruption_supports_a_communication_problem(self):
        st = [{"id": "a@1", "channel_id": "ch-a", "state": "ok", "start": T0, "end": T0 + 5 * DAY},
              {"id": "b@1", "channel_id": "ch-a", "state": "failed", "start": T0 + 5 * DAY, "end": T0 + 6 * DAY}]
        self.assertEqual(self.outcome(st), ("support", "communication_interruption_recorded", "communication"))

    def test_uninterrupted_communication_over_the_whole_interval(self):
        st = [{"id": "a@1", "channel_id": "ch-a", "state": "ok", "start": T0, "end": T0 + 14 * DAY}]
        self.assertEqual(self.outcome(st)[:2], ("contradict", "uninterrupted_communication_recorded"))

    def test_records_covering_part_of_the_interval_are_inconclusive(self):
        st = [{"id": "a@1", "channel_id": "ch-a", "state": "ok", "start": T0, "end": T0 + 7 * DAY}]
        self.assertEqual(self.outcome(st)[:2], ("inconclusive", "communication_records_incomplete"))


class CrossSensor(unittest.TestCase):
    REF = [T0 - (i + 1) * DAY for i in range(7)]

    def outcome(self, a_dep, b_dep, independence=None):
        obs = []
        for ch, dep in (("ch-a", a_dep), ("ch-b", b_dep)):
            for d in self.REF:
                obs += [{"id": f"{ch}-{d:%d}-{i}@1", "channel_id": ch, "day": d} for i in range(4)]
            for d in [T0 + i * DAY for i in range(14)]:
                obs += [{"id": f"{ch}-{d:%m%d}-{i}@1", "channel_id": ch, "day": d} for i in range(dep)]
        r = INV.analyse("cross_sensor_consistency_check",
                        data(observations=obs, reference_days=self.REF,
                             channel_independence={"ch-a|ch-b": independence}), INV.CONFIG)
        return r["outcome"], r["reason"]

    def test_a_concurrent_change_contradicts_a_single_channel_artefact_only_with_verified_independence(self):
        self.assertEqual(self.outcome(1, 1, "iv@1"),
                         ("contradict", "concurrent_change_across_verified_independent_channels"))

    def test_agreement_without_verified_independence_establishes_nothing(self):
        self.assertEqual(self.outcome(1, 1), ("inconclusive", "concurrent_change_but_channel_independence_not_verified"))

    def test_a_change_in_one_channel_does_not_distinguish_a_fault_from_behaviour(self):
        self.assertEqual(self.outcome(1, 4), ("inconclusive", "change_confined_to_some_channels"))

    def test_no_channel_level_change(self):
        self.assertEqual(self.outcome(4, 4), ("inconclusive", "no_channel_level_change"))

    def test_support_is_never_produced(self):
        outs = {self.outcome(a, b, i)[0] for a in (0, 1, 4, 9) for b in (0, 1, 4, 9) for i in (None, "iv@1")}
        self.assertNotIn("support", outs)


if __name__ == "__main__":
    unittest.main()
