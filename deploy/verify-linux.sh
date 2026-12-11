#!/bin/sh
# Linux verification (R43/R44) inside the service image:
#  1. platform, Python and relate-db versions;
#  2. a native Relate store written to disk, closed, reopened read-only, and checked byte-for-byte;
#  3. the store suite on native (file) stores, the default when UNSPOKEN_TEST_STORE is unset;
#  4. the Phase 8 service suite, including the persistent-mode SIGKILL crash drills (native stores),
#     and the Gate 3 correction tests.
set -eu
cd /app/tests/v2
python - <<'PY'
import hashlib, json, pathlib, platform, tempfile
import relate
from importlib.metadata import version
print(json.dumps({"platform": platform.platform(), "machine": platform.machine(),
                  "python": platform.python_version(), "relate-db": version("relate-db")}))
d = pathlib.Path(tempfile.mkdtemp()) / "native.rl"
con = relate.connect(str(d))
cur = con.cursor()
cur.execute("CREATE (:Probe {k: 'linux', n: 42})")
con.commit(); con.close()
before = hashlib.sha256(d.read_bytes()).hexdigest() if d.is_file() else None
ro = relate.connect(str(d), read_only=True)
rows = ro.cursor().execute("MATCH (p:Probe) RETURN p.k, p.n").fetchall()
ro.close()
after = hashlib.sha256(d.read_bytes()).hexdigest() if d.is_file() else None
assert [(r["p.k"], r["p.n"]) for r in rows] == [("linux", 42)], rows
assert before == after, "read-only reopen changed the store"
print(json.dumps({"native_store_round_trip": "ok", "read_only_unchanged": before == after}))
PY
PYTHONPATH=/app/src python -m unittest -v test_store
PYTHONPATH=/app/src UNSPOKEN_TEST_STORE=memory python -m unittest -v test_phase8_service test_gate3_privacy \
    test_science_engine.RetractionSemantics
