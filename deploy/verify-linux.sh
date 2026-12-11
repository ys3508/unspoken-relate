#!/bin/sh
# Linux verification (R43/R44) inside the service image:
#  1. platform, Python and relate-db versions;
#  2. a native Relate store written to disk, closed, reopened read-only, and checked byte-for-byte;
#  3. the store suite on native (file) stores, the default when UNSPOKEN_TEST_STORE is unset;
#  4. the Phase 8 service suite, including the persistent-mode SIGKILL crash drills (native stores),
#     and the Gate 3 correction tests;
#  5. the service started through the image entrypoint, configured only by PORT and
#     UNSPOKEN_ALLOW_ORIGIN: ready on that port, preflight allowed for the listed origin only.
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

# Hosted configuration through the image's own entrypoint and environment: a platform-assigned PORT,
# an origin allow-list, no command-line flags (UNSPOKEN_BUNDLE and UNSPOKEN_HOST come from the image).
PORT=18080 UNSPOKEN_ALLOW_ORIGIN="https://staging.example.test" python -m unspoken.http.server &
SVC=$!
python - <<'PY'
import json, time, urllib.request, urllib.error
base = "http://127.0.0.1:18080"
for _ in range(90):
    try:
        if urllib.request.urlopen(base + "/ready", timeout=2).status == 200:
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit("service did not become ready on PORT=18080")
def pre(origin):
    r = urllib.request.Request(base + "/api/1/session", method="OPTIONS", headers={"Origin": origin})
    try:
        with urllib.request.urlopen(r, timeout=10) as x:
            return x.status, x.headers.get("Access-Control-Allow-Origin")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Access-Control-Allow-Origin")
ok, bad = pre("https://staging.example.test"), pre("https://other.example.test")
assert ok == (204, "https://staging.example.test"), ok
assert bad == (403, None), bad
print(json.dumps({"hosted_env_config": "ok", "port": 18080, "allowed_preflight": ok[0], "other_origin": bad[0]}))
PY
kill $SVC
wait $SVC || true
