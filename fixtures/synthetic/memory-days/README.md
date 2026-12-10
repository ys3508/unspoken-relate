# memory-days: synthetic multi-day routine (temporal memory demo)

Hand-authored, invented data under release `synthetic:mem1` (UTC time basis), generated with `tests/v2/_mem.py`. No person, home or device is real.

- `days.jsonl` (238 records) covers 16 days, D01–D16 (2026-03-01..16).
  - **home-a** (single occupant):
    - Kitchen motion: about 7 detections a day. From D13 there are 2 a day.
    - Kitchen coverage gap: an outage 10:00–14:00 on D12.
    - Front door: verified all of D14 with no opening.
  - **home-b** (multiple occupants): lounge motion.
  - Four memory requests, all registered at the end of D16:
    - kitchen counts;
    - door counts;
    - lounge counts (home-b);
    - a resident-level kitchen request, which must abstain.
- `late.jsonl` (1 record): a kitchen detection on D05 that became known on D17.

Every parameter used on this data is part of rule set `mem/0.1-unvalidated`, and none is validated. See `docs/v2/temporal-memory-scenarios.md`.
