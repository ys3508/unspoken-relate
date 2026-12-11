# Four-way parity matrix (R44)

`parity-matrix.json` was recorded with:

```bash
cd tests/v2 && PYTHONPATH=../../src UNSPOKEN_TEST_STORE=memory python p8_parity.py ../../docs/v2/phase8/parity/parity-matrix.json
```

- **Scenarios.** 13 fixed scenarios, on the synthetic Phase 8 bundle household:
  - reads: hypotheses, evidence requests, investigation findings, the three time-window reads,
    lineage, receipt;
  - graph: shared ancestry, lineage, version history;
  - science: registry boundaries, inference check.
- **Layers.** Each scenario runs through the engine call, ProductAPI, the service and HTTP, in one
  session, so on one store. Each row records the SHA-256 of each layer's canonical data and
  `agree`. The service and HTTP science rows compare the engine's `result`, inside the
  `{query, release, result}` envelope.
- **Volatile field.** Only a receipt's `generated_at`, the time of the call, is removed before
  hashing. Nothing else is normalised.
- **Hashes are per recording.** Derived versions carry `computed_at`, the moment that store was
  built. A new run gives new hashes, and `agree` must hold within the run.
- **Browser (the fourth consumer).** The frontend replays each row's `http` request against one live
  session. It compares what it received with the service's answer in the same session, using the
  same canonicalisation: sorted keys, `generated_at` removed.
- **Test.** `test_phase8_service.Parity` runs the same harness. Mutants P8M25 (ProductAPI truncates a
  list) and P8M26 (HTTP drops graph edges) were caught.
