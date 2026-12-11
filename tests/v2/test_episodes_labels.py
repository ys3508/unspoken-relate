"""C03 same-subject comparable episodes, and the synthetic label-provenance audit (Phase 7E)."""
import unittest

import _mem as M
import _support as S
from unspoken.audit.labels import label_audit, label_findings
from unspoken.governance.gateway import AccessDenied
from unspoken.memory.episodes import comparable_episodes

APR1 = "2026-04-01T00:00:00Z"


def later_month(drop: bool = True) -> list[dict]:
    """D17-D31 for the kitchen: normal on D17-D26, and on D27-D31 either a drop or normal."""
    end = APR1
    out = [M.r("coverage", "kitchen-pir-cov-17-31", channel_key="kitchen-pir", status="verified_available",
               basis="fixture_declared", event_start=M.ts(17), event_end=end, available_at=end,
               availability_basis="fixture"),
           M.r("device_status", "kitchen-pir-completeness-17-31", channel_key="kitchen-pir", dimension="completeness",
               state="ok", basis="device_report", event_start=M.ts(17), event_end=end, available_at=end,
               availability_basis="fixture")]
    for n in range(17, 32):
        k = M.REF_KITCHEN[(n - 17) % 10] if n <= 26 else (2 if drop else M.NORMAL_KITCHEN)
        out += [M.det("kitchen-pir", "home-a", n, i, t, avail=APR1) for i, t in enumerate(M.times(k))]
    return out


def late_request(key="late", home="home-a"):
    return M.r("request", key, subject_scope={"kind": "household", "key": home}, request_kind="memory",
               state="active", rule_version="mem/0.1-unvalidated", property="presence", spaces=["kitchen"],
               construct="detection_count", attribution="household", window_start=M.ts(17), window_end=M.ts(27),
               monitor_start=M.ts(27), monitor_end=APR1, first_cutoff=APR1, available_at=APR1,
               availability_basis="fixture")


def world(*, early_drop=True, late_drop=True, extra=()):
    kitchen = {n: 2 for n in range(12, 17)} if early_drop else {}
    return M.World(M.base(kitchen=kitchen) + later_month(late_drop) +
                   [M.memory_request("early"), late_request(), *extra])


def change(w, key):
    recs = [n for n in w.nodes("ChangeRecord") if n["request_key"].endswith(":" + key)]
    return max(recs, key=lambda n: n["version"])


class ComparableEpisodes(unittest.TestCase):
    def test_same_household_earlier_drop_is_the_same_pattern(self):
        w = world()
        try:
            late, early = change(w, "late"), change(w, "early")
            self.assertEqual((late["status"], early["status"]), ("observed_pattern_change",) * 2)
            r = comparable_episodes(w.env.store, w.caregiver(), M.A, late["id"])
            self.assertEqual(r["status"], "comparable_episodes_found")
            self.assertEqual([(e["id"], e["match"]) for e in r["comparable_episodes"]], [(early["id"], "same_pattern")])
            self.assertEqual(r["comparable_episodes"][0]["shared"], r["current_pattern"])
            self.assertIn("not a prediction", r["statement"])
            # the earlier change looks only backwards: the later one is not "earlier"
            back = comparable_episodes(w.env.store, w.caregiver(), M.A, early["id"])
            self.assertEqual((back["comparable_episodes"], back["status"]),
                             ([], "no_comparable_episode_in_recorded_history"))
        finally:
            w.close()

    def test_an_earlier_period_without_change_is_reported_not_matched(self):
        w = world(early_drop=False)
        try:
            r = comparable_episodes(w.env.store, w.caregiver(), M.A, change(w, "late")["id"])
            self.assertEqual(r["status"], "no_comparable_episode_in_recorded_history")
            self.assertEqual([x["status"] for x in r["earlier_without_pattern_change"]], ["no_sustained_change"])
        finally:
            w.close()

    def test_another_household_is_never_joined_or_read(self):
        other = M.r("request", "late-b", subject_scope={"kind": "household", "key": "home-b"},
                    request_kind="memory", state="active", rule_version="mem/0.1-unvalidated", property="presence",
                    spaces=["kitchen"], construct="detection_count", attribution="household",
                    window_start=M.ts(1), window_end=M.ts(11), monitor_start=M.ts(11), monitor_end=M.ts(17),
                    first_cutoff=M.ts(17), available_at=M.ts(17), availability_basis="fixture")
        w = world(extra=[other])
        try:
            late = change(w, "late")
            self.assertTrue([n for n in w.nodes("ChangeRecord") if n["scope_id"] == M.B], "home-b has records")
            try:
                r = comparable_episodes(w.env.store, w.caregiver(), M.A, late["id"])
            except Exception as ex:                       # noqa: BLE001 - a failure here is the finding
                self.fail(f"a carer of home-a must be able to retrieve home-a's own history: {ex!r}")
            self.assertTrue(all(e["id"].startswith(M.ID) and "home-b" not in e["id"]
                                for e in r["comparable_episodes"] + r["earlier_without_pattern_change"]))
            ids = {e["id"] for e in r["comparable_episodes"] + r["earlier_without_pattern_change"]}
            self.assertTrue(ids <= {n["id"] for n in w.nodes("ChangeRecord") if n["scope_id"] == M.A})
            # With a grant that could read both households, the retrieval still reads only this one.
            try:
                wide = comparable_episodes(w.env.store, w.read, M.A, late["id"])
            except Exception as ex:                       # noqa: BLE001 - a failure here is the finding
                self.fail(f"same-subject retrieval must not depend on a cross-household read: {ex!r}")
            got = {e["id"] for e in wide["comparable_episodes"] + wide["earlier_without_pattern_change"]}
            self.assertTrue(got, "home-a has an earlier change record")
            self.assertFalse({n["id"] for n in w.nodes("ChangeRecord") if n["scope_id"] == M.B} & got)
            # a carer of home-b cannot retrieve home-a's history, nor ask about home-a's change as theirs
            with self.assertRaises(AccessDenied):
                comparable_episodes(w.env.store, w.caregiver(M.B, actor="carer-b"), M.A, late["id"])
            with self.assertRaises((LookupError, AccessDenied)):
                comparable_episodes(w.env.store, w.caregiver(M.B, actor="carer-b"), M.B, late["id"])
        finally:
            w.close()

    def test_a_record_not_known_by_the_horizon_is_not_used(self):
        w = world()
        try:
            late, early = change(w, "late"), change(w, "early")
            # Re-read the late change with a horizon before the early record existed.
            orig = w.env.store.get

            def get(grant, ids, *, scope_ids):
                out = orig(grant, ids, scope_ids=scope_ids)
                if late["id"] in out:
                    out[late["id"]] = {**out[late["id"]], "knowledge_seq": early["knowledge_seq"] - 1}
                return out
            w.env.store.get = get
            r = comparable_episodes(w.env.store, w.caregiver(), M.A, late["id"])
            self.assertEqual((r["comparable_episodes"], r["earlier_without_pattern_change"]), ([], []))
        finally:
            w.close()

    def test_a_later_period_is_never_an_earlier_episode_even_when_known(self):
        """The horizon admits the later change (its journal position is earlier than this view's),
        but its monitoring period is not earlier: it must not be offered as a past episode."""
        w = world()
        try:
            late, early = change(w, "late"), change(w, "early")
            orig = w.env.store.get

            def get(grant, ids, *, scope_ids):
                out = orig(grant, ids, scope_ids=scope_ids)
                if early["id"] in out:
                    out[early["id"]] = {**out[early["id"]], "knowledge_seq": late["knowledge_seq"] + 1}
                return out
            w.env.store.get = get
            r = comparable_episodes(w.env.store, w.caregiver(), M.A, early["id"])
            self.assertNotIn(late["id"], [e["id"] for e in r["comparable_episodes"] + r["earlier_without_pattern_change"]])
            self.assertEqual(r["status"], "no_comparable_episode_in_recorded_history")
        finally:
            w.close()


def label(key, independence="independent", time_semantic="event_onset", eligible=True, process=True):
    return S.rec("label", key, subject_scope={"kind": "household", "key": "home-a"}, original_type="synthetic outcome",
                 time_semantic=time_semantic, selection_mechanism="synthetic", independence=independence,
                 outcome_eligible=eligible, event_start=S.DAY + "09:00:00Z",
                 **({"process_key": "fixture-author"} if process else {}))


class LabelAudit(unittest.TestCase):
    def test_findings_rules(self):
        base = {"independence": "independent", "time_semantic": "event_onset", "outcome_eligible": True}
        self.assertEqual(label_findings(base, True), [])
        self.assertEqual(label_findings({**base, "independence": "same_channel_threshold"}, True),
                         ["circular_with_sensing", "outcome_eligible_but_not_independent"])
        self.assertEqual(label_findings({**base, "independence": "model_selected", "outcome_eligible": False}, True),
                         ["model_selected"])
        self.assertEqual(label_findings({**base, "time_semantic": "review_time"}, False),
                         ["onset_not_established", "process_unknown"])
        self.assertEqual(label_findings({**base, "independence": "unknown", "time_semantic": "unknown"}, True),
                         ["independence_unknown", "outcome_eligible_but_not_independent", "time_semantic_unknown"])

    def test_audit_over_the_label_partition(self):
        env = S.Env("relate")
        try:
            out = env.load(S.registry_first(S.fixture_records() + [
                label("lab-circ", independence="same_channel_threshold", eligible=False),
                label("lab-review", time_semantic="assessment_date", process=False),
                label("lab-bad", independence="same_channel_threshold")]))
            # ingest already refuses an outcome-eligible label that is not independent
            self.assertEqual([(o.outcome, o.reason) for o in out][-1], ("rejected", "label_not_independent"))
            scorer = env.grant("offline_scorer", kinds={"label", "registry"}, purpose="offline_scoring",
                               scopes=[S.HOME_A])
            r = label_audit(env.store, scorer, S.HOME_A)
            by = {x["id"].split(":")[-1].split("@")[0]: x for x in r["labels"]}
            self.assertEqual(by["ref-001"]["findings"], [])
            self.assertTrue(by["ref-001"]["process"])
            self.assertEqual(by["lab-circ"]["findings"], ["circular_with_sensing"])
            self.assertNotIn("lab-bad", by)
            self.assertEqual(by["lab-review"]["findings"], ["onset_not_established", "process_unknown"])
            self.assertEqual(r["usable_as_independent_outcome"], [by["ref-001"]["id"]])
            self.assertTrue(r["label_partition_respected"])
            self.assertTrue(r["real_data"].startswith("governance_blocked"))
            # engines and researchers never get the partition
            with self.assertRaises(AccessDenied):
                label_audit(env.store, env.engine(), S.HOME_A)
        finally:
            env.close()

    def test_a_derived_version_resting_on_a_label_is_reported(self):
        env = S.Env("relate")
        try:
            env.load(S.registry_first(S.fixture_records()))
            scorer = env.grant("offline_scorer", kinds={"label", "registry"}, purpose="offline_scoring",
                               scopes=[S.HOME_A])
            lab = label_audit(env.store, scorer, S.HOME_A)["labels"][0]["id"]
            env.store.dependents = lambda ids, _o=env.store.dependents: ["synthetic:v1:derived:x@1"] if lab in ids else _o(ids)
            r = label_audit(env.store, scorer, S.HOME_A)
            self.assertEqual((r["label_partition_respected"], r["engine_versions_depending_on_labels"]),
                             (False, ["synthetic:v1:derived:x@1"]))
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
