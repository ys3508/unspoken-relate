# Test fixtures (synthetic only)

`trace-display-synthetic.json` is the unmodified output of the frozen TRACE display contract,
`scripts/trace_contract.py` `project()`, run on TRACE's own synthetic fixture `tests/trace_fixtures/medication.json`
(`"origin": "synthetic"`, person `sim-A`) at TRACE commit `03aeb9a` (branch `trace-devin`). No participant record,
no model call, no TRACE code changed. It is used only by `presentation.test.mjs` to check that the site's shared
evidence format keeps TRACE's rendered sentences, citations and mandatory qualifiers together and unchanged.
It is never served and is not a TRACE result.
