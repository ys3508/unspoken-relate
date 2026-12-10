# Synthetic fixture: observability day

Hand-written, invented records in the `synthetic` namespace, release `obs1`, origin `SYNTHETIC_LAB`. No real person, home, device or dataset is described.

- `day.jsonl` (16 records): two households, three motion channels with placements, verified coverage and complete receipt for the kitchen 07:00–09:00 and the hall 07:00–11:00, one kitchen detection at 07:20, a reported kitchen sensor fault 10:00–11:00, and a kitchen heartbeat 11:00–12:00 with no measurement record.
- `late.jsonl` (1 record): a kitchen detection at 08:40 that becomes known only at 12:30.

Used by `python -m unspoken.observability.demo`. It contains no expected results: every answer the demo prints is computed by the engine.
