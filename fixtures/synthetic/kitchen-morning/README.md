# kitchen-morning (development fixture)

Seventeen hand-authored synthetic records in the `unspoken.ingest/1` contract: one release,
two households, three channels, seven observations, two coverage windows, one context fact
and one reference label. No record is derived from any participant's data.

It exists to exercise the storage foundation: late arrival (one observation is known four
hours after it happened), a stretch with no records and unknown coverage, a second household
that must stay separate, and a label that must stay out of ordinary reads.

This is a development fixture. It is not an acceptance fixture and it has no answer key; the
benchmark and its answer keys are designed independently of this code.
