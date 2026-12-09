"""Mutation check: break one rule at a time and confirm the development tests notice.

    python tests/v2/mutation_check.py <repo-root>

Not a test module (unittest discovery skips it). It edits source files in place and restores
them; run it on a clean working tree."""
import subprocess, sys, pathlib
ROOT = pathlib.Path(sys.argv[1]); PY = sys.executable
M = [
 ("as-of filters on event time instead of known-at time", "src/unspoken/store/view.py",
  'where = where + [("available_at" + sfx, "<=",', 'where = where + [("event_start" + sfx, "<=",'),
 ("withdrawn consent ignored by the gateway", "src/unspoken/governance/gateway.py",
  "            if gone:\n                return False, \"consent_withdrawn\"", "            if False:\n                return False, \"consent_withdrawn\""),
 ("grant seal not checked", "src/unspoken/governance/gateway.py",
  "if not isinstance(grant, Grant) or grant._seal is not self._seal:", "if not isinstance(grant, Grant):"),
 ("label partition open to the engine", "src/unspoken/governance/gateway.py",
  'ok = actor.role == "offline_scorer" and r.purpose == "offline_scoring"', "ok = True"),
 ("cycle check removed", "src/unspoken/store/writer.py",
  "if _reaches(dst, src, types, fresh, out_edges):", "if False:"),
 ("stale marking on supersede removed", "src/unspoken/store/base.py",
  'if e.type == "SUPERSEDES":\n                stale +=', 'if False:\n                stale +='),
 ("duplicate detection removed", "src/unspoken/store/ingest.py",
  "if rec.payload_hash in known:", "if False:"),
 ("holdout guard allows when no list", "src/unspoken/governance/holdout.py",
  "    if allowlist is None:\n        raise HoldoutGuardError(\"no_allowlist\"", "    if allowlist is None:\n        return\n        raise HoldoutGuardError(\"no_allowlist\""),
 ("journal bodies not removed on erasure", "src/unspoken/journal/journal.py",
  'e = Entry(e.seq, prev, "", e.recorded_at, "erased", "", None, None, None, {}, None)', 'e = Entry(**{**e.__dict__, "prev": prev, "hash": ""})'),
 ("offset not normalised to UTC", "src/unspoken/contracts/timebase.py",
  "        return parsed.astimezone(UTC)\n    if basis == \"local_wall_clock\":", "        return parsed\n    if basis == \"local_wall_clock\":"),
 ("in-flight changes not requeued on open", "src/unspoken/store/base.py",
  "store.recovered_changes = backend.requeue_in_flight()", "store.recovered_changes = 0"),
 ("replay availability basis not enforced", "src/unspoken/store/ingest.py",
  'if "availability_basis" in p and p["availability_basis"] != BASIS_FOR_MODE[mode]:', "if False:"),
]
caught = 0
for name, rel, old, new in M:
    f = ROOT/rel; src = f.read_text()
    assert src.count(old) == 1, (name, src.count(old))
    f.write_text(src.replace(old, new))
    try:
        r = subprocess.run([PY, "-m", "unittest", "discover", "-s", "tests/v2"], cwd=ROOT, capture_output=True, text=True)
    finally:
        f.write_text(src)
    tail = r.stderr.strip().splitlines()[-1]
    caught += r.returncode != 0
    print(("CAUGHT " if r.returncode else "MISSED ") + name + "  ->  " + tail)
print(f"{caught}/{len(M)} mutations caught")
