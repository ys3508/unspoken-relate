"""Gate 2 independent review: regressions for fixed defects and adversarial counterexamples.

Finding ids G2-* refer to docs/v2/review/gate2-independent-review.md. Native in-memory Relate
(`in_memory=True`) unless a property needs files. Synthetic data only. Tests marked "pins" passed
on the reviewed commit 7c6bbd3 and fix a guarantee the review established; the others failed there.
"""
import datetime as dt
import unittest

import _care as C
import _mem as M
from unspoken.care import authority as A
from unspoken.care.engine import CareEngine
from unspoken.care.revision import CareHandler
from unspoken.memory.engine import MemoryEngine
from unspoken.memory.revision import MemoryHandler
from unspoken.observability.revision import Reviser
from unspoken.trace.api import ReadAPI

UTC = dt.timezone.utc
URGENT = C.case_key("URGENT_VERIFY")


def care_records(extra=()):
    recs = M.base(kitchen={n: 2 for n in range(12, 17)}) + C.help_channel() + [C.help_signal()]
    recs += [C.obs_request("help-bath", "synthetic_help_signal", "bathroom"), M.memory_request("kc")]
    return recs + C.ACTORS + [C.care_request()] + list(extra)


class RequiredEventsAreNeverLost(unittest.TestCase):
    """G2-C15 (P0). Without the care handler, the worker completed care requests and events as
    `no_handler`; a worker restored with the handler then had nothing left to process."""

    def test_a_care_request_without_its_handler_stays_open_and_is_processed_later(self):
        w = M.World(care_records(), care=False, in_memory=True)
        self.addCleanup(w.close)
        open_ = [c for c in w.env.store.queue(w.read, "failed") if "care-a" in c["subject_id"]]
        self.assertEqual(len(open_), 1, "the care request must stay open, not be completed")
        self.assertFalse(any(l.get("request") == "no_handler" for l in w.reviser.log))
        # Grants derive nothing by themselves and may still complete.
        self.assertTrue(any(l.get("request") == "grant_recorded" for l in w.reviser.log))
        # Restore the handler and give the parked change back (what an operator requeue does).
        w.env.store._b.update_change(open_[0]["id"], status="pending", attempts=0)
        care = CareEngine(w.env.store, w.obs, w.read, w.write, memory=w.memory)
        Reviser(w.env.store, w.obs, w.read, w.write,
                extensions=[MemoryHandler(w.env.store, w.memory, w.read), CareHandler(w.env.store, care, w.read)]
                ).run(limit=10_000)
        self.assertTrue(w.env.store.select(w.read, "DecisionVersion", [], scope_ids=None))


class CareReceiptsThroughThePublicReadAPI(unittest.TestCase):
    """G2-T09 (P2). The public ReadAPI never gave receipts the care engine (only the test world
    set `mem.care`), so every care receipt read `unknown`."""

    def test_a_care_receipt_has_the_same_standing_as_the_care_read(self):
        w = C.world(in_memory=True)
        self.addCleanup(w.close)
        api = ReadAPI(w.env.store, w.obs, MemoryEngine(w.env.store, w.obs, w.read, w.write), w.env.journal,
                      care=w.care)                             # the product path: no `mem.care`
        dec = max(w.env.store.select(w.read, "DecisionVersion", [], scope_ids=None), key=lambda n: n["version"])
        standing = api.receipt(w.read, dec["id"], C.A)["data"]["current_standing"]
        self.assertEqual(standing["fitness"], C.view(w)["decision"]["freshness"])
        self.assertEqual(standing["fitness"], "current")


class UrgentCaseSafety(unittest.TestCase):
    """G2-C03 (pins). The scenario Claude Code reported untested: withdrawing the triggering
    signal, then ordinary motion, must not close the urgent case."""

    def test_withdrawn_signal_and_ordinary_motion_leave_the_urgent_case_open(self):
        w = C.world(in_memory=True)
        self.addCleanup(w.close)
        self.assertEqual(C.view(w)["cases"][URGENT]["state"], "OPEN")
        sig = {**C.help_signal(), "result": "not_detected", "available_at": M.ts(17, "18:00"), "supersedes_version": 1}
        self.assertEqual(w.env.ingestor.correct(sig).outcome, "corrected")
        w.run()
        v = C.view(w)
        self.assertNotIn("URGENT_VERIFY", v["decision"]["action_classes"])        # the decision changed
        self.assertEqual(v["cases"][URGENT]["state"], "OPEN")                      # the obligation did not
        w.offer(M.det("kitchen-pir", "home-a", 16, 70, "22:00", avail=M.ts(17, "19:00")))
        w.run()
        self.assertEqual(C.view(w)["cases"][URGENT]["state"], "OPEN")

    def test_a_room_verification_does_not_resolve_a_household_scope_and_the_reverse(self):
        """G2-C16 (pins, pure lifecycle rule)."""
        from unspoken.care.lifecycle import apply_care_event
        pol = type("P", (), {"resolvable_by": {"URGENT_VERIFY": ["direct_observation"]}})()
        ev = lambda scope: {"event": "verified_outcome", "source_kind": "direct_observation", "verification_scope": scope}
        self.assertEqual(apply_care_event("VERIFYING", "URGENT_VERIFY", ev(["bathroom"]), pol,
                                          opened_scope=["household"])[0], "UNRESOLVED")
        self.assertEqual(apply_care_event("VERIFYING", "URGENT_VERIFY", ev(["household"]), pol,
                                          opened_scope=["bathroom"])[0], "UNRESOLVED")
        self.assertEqual(apply_care_event("VERIFYING", "URGENT_VERIFY", ev(["bathroom"]), pol,
                                          opened_scope=["bathroom"])[0], "RESOLVED")


class HistoricalBoundaries(unittest.TestCase):
    """G2-C08 (pins). A placement verification recorded after a decision does not change it."""

    def test_a_late_placement_verification_leaves_the_historical_decision(self):
        w = C.world(in_memory=True)
        self.addCleanup(w.close)
        then = C.view(w, as_of=M.ts(17, "19:30"))["decision"]["id"]
        w.offer(C.verification("pv-late", "help-btn-p", "help-btn", "bathroom", at=18))
        w.run()
        self.assertEqual(C.view(w, as_of=M.ts(17, "19:30"))["decision"]["id"], then)


class AtomicCrossLayerRevision(unittest.TestCase):
    """G2-C11 (pins). A failure in the last handler publishes nothing of the pass, and the
    decision is withheld while the change is parked."""

    def test_a_failed_pass_publishes_no_partial_chain(self):
        w = C.world(in_memory=True)
        self.addCleanup(w.close)
        labels = ("ObservationAssessment", "Feature", "RoutineVersion", "ChangeRecord", "DecisionVersion", "CareCase")
        count = lambda: {l: len(w.env.store.select(w.read, l, [], scope_ids=None)) for l in labels}
        before = count()
        care_h = w.reviser.extensions[-1]
        care_h.after = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
        w.offer(M.det("kitchen-pir", "home-a", 14, 61, "21:30", avail=M.ts(17, "20:00")))
        for _ in range(4):
            w.run()
        self.assertEqual(count(), before)
        self.assertEqual(C.view(w)["decision"]["freshness"], "pending_revision")


class SyntheticAuthority(unittest.TestCase):
    """G2-C06 / C17 (pins, pure rule)."""

    def grant(self, **kw):
        t = lambda d: dt.datetime(2026, 3, d, tzinfo=UTC)
        g = {"id": "g@1", "logical_id": "g", "version": 1, "actor_id": "carer-1", "scope_id": "H1",
             "state": "active", "operations": ["verify"], "effective_from_utc": t(1), "available_at_utc": t(1)}
        return {**g, **kw}

    def test_counterexamples(self):
        t = lambda d: dt.datetime(2026, 3, d, tzinfo=UTC)
        ok = dict(actor_id="carer-1", operation="verify", scope_id="H1", at=t(5), known_at=t(5))
        self.assertIsNone(A.authorise([self.grant()], **ok)[1])
        cases = {"system_cannot_authorise_itself": ([self.grant(actor_id="system")], {**ok, "actor_id": "system"}),
                 "no_grant_for_actor": ([self.grant()], {**ok, "actor_id": "carer-2"}),
                 "grant_scope_mismatch": ([self.grant(scope_id="H2")], ok),
                 "operation_not_granted": ([self.grant()], {**ok, "operation": "approve_baseline"}),
                 "grant_not_effective": ([self.grant(effective_from_utc=t(9))], ok),
                 "grant_revoked": ([self.grant(), self.grant(id="g@2", version=2, state="revoked",
                                                             available_at_utc=t(4))], ok)}
        for want, (grants, kw) in cases.items():
            self.assertEqual(A.authorise(grants, **kw)[1], want, want)
        # A grant known only after the act was reported does not authorise it (no backdating).
        self.assertEqual(A.authorise([self.grant(available_at_utc=t(6))], **ok)[1], "no_grant_for_actor")
        # A revocation known after the report leaves the earlier report authorised, as known then.
        late = [self.grant(), self.grant(id="g@2", version=2, state="revoked", available_at_utc=t(7))]
        self.assertIsNone(A.authorise(late, **ok)[1])


if __name__ == "__main__":
    unittest.main()
