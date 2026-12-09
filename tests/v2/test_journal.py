"""Development tests for the event journal."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path

import _support as S
from unspoken.contracts.errors import ContractError
from unspoken.journal.journal import GENESIS, Journal, JournalError


class JournalBasics(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="unspoken-journal-"))
        self.path = self.tmp / "j.journal"
        self.j = Journal(self.path, clock=S.JournalClock())

    def tearDown(self):
        self.j.close()

    def _fill(self, n=3):
        for i in range(n):
            body = {"entity_type": "household", "source_key": f"h{i}"}
            from unspoken.contracts.jsonio import content_hash
            self.j.append(outcome="accepted", logical_id=f"synthetic:v1:household:h{i}", version=1,
                          payload_hash=content_hash(body), body=body)

    def test_chain_survives_reopen(self):
        self.assertEqual(self.j.head, GENESIS)
        self._fill()
        head = self.j.head
        self.j.close()
        self.j = Journal(self.path, clock=S.JournalClock(3))
        self.assertEqual((len(self.j), self.j.head, self.j.verify()), (3, head, head))
        self.assertEqual(self.j.latest("synthetic:v1:household:h1")[0], 1)

    def test_a_changed_byte_is_detected(self):
        self._fill()
        self.j.close()
        raw = self.path.read_bytes()
        for old, new in ((b'"h1"', b'"hX"'), (b'"accepted"', b'"rejected"')):
            self.path.write_bytes(raw.replace(old, new, 1))
            with self.assertRaises(JournalError):
                Journal(self.path, clock=S.JournalClock())
        self.path.write_bytes(raw)
        self.j = Journal(self.path, clock=S.JournalClock(3))

    def test_a_removed_line_is_detected(self):
        self._fill()
        self.j.close()
        lines = self.path.read_bytes().splitlines(keepends=True)
        self.path.write_bytes(lines[0] + lines[2])
        with self.assertRaises(JournalError):
            Journal(self.path, clock=S.JournalClock())
        self.path.write_bytes(b"".join(lines))
        self.j = Journal(self.path, clock=S.JournalClock(3))

    def test_a_torn_last_line_is_set_aside_not_trusted(self):
        self._fill()
        head = self.j.head
        self.j.close()
        with open(self.path, "ab") as f:
            f.write(b'{"seq":4,"outcome":"acc')            # the process died mid-write
        self.j = Journal(self.path, clock=S.JournalClock(3))
        self.assertEqual((len(self.j), self.j.head), (3, head))
        self.assertTrue(self.j.torn_tail.startswith('{"seq":4'))
        self.assertTrue((self.tmp / "j.journal.torn-4").exists())
        self._fill(1)
        self.assertEqual(self.j.verify(), self.j.head)

    def test_one_owner(self):
        with self.assertRaises(JournalError):
            Journal(self.path, clock=S.JournalClock())

    def test_clock_must_be_zone_aware_and_outcomes_closed(self):
        naive = Journal(self.tmp / "n.journal", clock=lambda: dt.datetime(2026, 1, 1))
        with self.assertRaises(ContractError):
            naive.append(outcome="rejected", reason="x")
        naive.close()
        with self.assertRaises(ContractError):
            self.j.append(outcome="maybe")

    def test_redaction_keeps_a_valid_chain_and_is_idempotent(self):
        self._fill(4)
        before = self.j.head
        self.assertEqual(self.j.redact({2, 3}), 2)
        self.assertNotEqual(self.j.head, before)
        self.assertEqual(self.j.verify(), self.j.head)
        self.assertEqual([e.outcome for e in self.j.entries()], ["accepted", "erased", "erased", "accepted"])
        self.assertNotIn(b"h1", self.path.read_bytes())
        self.assertIsNone(self.j.latest("synthetic:v1:household:h1"))
        self.assertEqual(self.j.redact({2, 3}), 0)
        self._fill(1)                                       # still appendable after the file was replaced
        self.assertEqual(len(self.j), 5)


class IngestOutcomesInTheJournal(unittest.TestCase):
    def setUp(self):
        self.env = S.Env()
        self.env.load()

    def tearDown(self):
        self.env.close()

    def test_every_offer_leaves_exactly_one_entry(self):
        n = len(self.env.journal)
        offers = [S.fixture_records()[6],                                                  # duplicate
                  S.obs("q1", "12:00:00", "13:00:00Z", "13:00:00Z"),                       # quarantined
                  S.obs("r1", "12:00:00Z", "13:00:00Z", "13:00:00Z", result="perhaps"),    # rejected
                  S.obs("a1", "12:00:00Z", "13:00:00Z", "13:00:00Z")]                      # accepted
        got = [self.env.ingestor.offer(o).outcome for o in offers]
        self.assertEqual(got, ["duplicate", "quarantined", "rejected", "accepted"])
        tail = list(self.env.journal.entries(after_seq=n))
        self.assertEqual([e.outcome for e in tail], got)
        self.assertEqual([e.body is not None for e in tail], [False, True, False, True])
        self.assertEqual(self.env.store.applied_seq, len(self.env.journal))

    def test_quarantine_reasons(self):
        cases = {
            "ambiguous_time:event_end": S.obs("q2", "13:00:00Z", "12:00:00Z", "13:00:00Z"),
            "available_before_event": S.obs("q3", "12:00:00Z", "13:00:00Z", "12:30:00Z"),
            "value_conflict": S.obs("q4", "12:00:00Z", "13:00:00Z", "13:00:00Z", result="no_record", value_text="x"),
            "impossible_unit": S.obs("q5", "12:00:00Z", "13:00:00Z", "13:00:00Z", channel_key="kitchen-temp",
                                     value_num=20.0, unit="degF"),
            "value_out_of_range": S.obs("q6", "12:00:00Z", "13:00:00Z", "13:00:00Z", channel_key="kitchen-temp",
                                        value_num=400.0, unit="degC"),
            "conflicting_duplicate": S.obs("km-0700", "07:00:00Z", "08:00:00Z", "08:00:00Z", result="not_detected"),
            "supersedes_unknown_version": S.obs("q7", "12:00:00Z", "13:00:00Z", "13:00:00Z", supersedes_version=1),
            "registry_conflict": S.rec("household", "home-a", composition_status="multi_occupant"),
        }
        for reason, record in cases.items():
            out = self.env.ingestor.offer(record)
            self.assertEqual((out.outcome, out.reason), ("quarantined", reason))
        rejected = {
            "unknown_reference:channel": S.obs("r2", "12:00:00Z", "13:00:00Z", "13:00:00Z", channel_key="attic"),
            "unknown_reference:subject_scope": S.rec("channel", "c9", modality="motion", detectable_property="presence",
                                                     subject_scope={"kind": "household", "key": "home-q"}),
            "label_not_independent": S.rec("label", "l9", subject_scope={"kind": "household", "key": "home-a"},
                                           original_type="alert", time_semantic="review_time",
                                           selection_mechanism="alert shown to reviewer",
                                           independence="model_selected", outcome_eligible=True),
        }
        for reason, record in rejected.items():
            out = self.env.ingestor.offer(record)
            self.assertEqual((out.outcome, out.reason), ("rejected", reason))


if __name__ == "__main__":
    unittest.main()
