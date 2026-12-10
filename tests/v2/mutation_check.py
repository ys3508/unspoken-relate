"""Mutation check: break one rule at a time and confirm the development tests notice.

    python tests/v2/mutation_check.py <repo-root> [--jobs N] [--only TEXT]

Not a test module (unittest discovery skips it). Each mutant is applied to a private copy of
the files the tests need (src, tests/v2, fixtures, schemas, the ignore files and .git), never to
the working tree, so an interrupted run cannot leave a mutated source file behind. The
unmutated copy must pass first, otherwise every mutant would count as caught."""
import concurrent.futures as cf
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(sys.argv[1]).resolve()
JOBS = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
ONLY = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
PY = sys.executable
COPY = ("src", "tests/v2", "fixtures", "schemas", ".git", ".gitignore", "var/.gitignore", "pyproject.toml",
        "requirements-v2.txt")
M = [
 ("as-of filters on event time instead of known-at time", "src/unspoken/store/view.py",
  'where = where + [("available_at" + sfx, "<=",', 'where = where + [("event_start" + sfx, "<=",'),
 ("withdrawn consent ignored by the gateway", "src/unspoken/governance/gateway.py",
  "            if gone:\n                return False, \"consent_withdrawn\"", "            if False:\n                return False, \"consent_withdrawn\""),
 ("grant seal not checked", "src/unspoken/governance/gateway.py",
  "if not isinstance(grant, Grant) or not self._sealed(grant):", "if not isinstance(grant, Grant):"),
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
 # --- added by the independent audit (docs/v2/review/), one per finding they guard -------------
 ("AUD-01 rows outside the named subjects released", "src/unspoken/store/base.py",
  "            if outside:\n                raise AccessDenied(\"scope_not_granted\"", "            if False:\n                raise AccessDenied(\"scope_not_granted\""),
 ("AUD-02 withdrawn subjects visible to unscoped reads", "src/unspoken/store/base.py",
  'return [r for r in rows if owner[r["id"]] is None or not self._gw.is_withdrawn(owner[r["id"]])]', "return rows"),
 ("AUD-02 withdrawn subjects left in dumps and exports", "src/unspoken/store/base.py",
  "            if owner.get(n[\"id\"]) is not None and self._gw.is_withdrawn(owner[n[\"id\"]]):\n                continue",
  "            if False:\n                continue"),
 # (Replaying with an empty skip set instead is an equivalent mutant: the replayed records are
 # deleted and the file compacted in the same recovery. Recorded in foundation-test-results.md.)
 ("AUD-03 interrupted erasure not finished on restart", "src/unspoken/store/ingest.py",
  '    elif intent is not None or store._b.meta().get("erasure_pending"):', "    elif False:"),
 ("AUD-04 quarantined registry bodies not matched for erasure", "src/unspoken/governance/privacy.py",
  ' or (kind == scope.type and key == scope.key) or (kind == "channel" and key in channel_keys))', ")"),
 ("AUD-04 torn tails not scrubbed on erasure", "src/unspoken/governance/privacy.py",
  "        _scrub_torn(journal, n)\n", "        pass\n"),
 ("AUD-05 rewritten journal not detected", "src/unspoken/store/ingest.py",
  'if seen and (seen > len(journal) or journal.entry(seen).hash != meta.get("journal_head")):', "if False:"),
 ("AUD-06 withdrawal not journalled", "src/unspoken/governance/privacy.py",
  'apply_withdrawal(store, journal.append(outcome="withdrawal", reason="withdraw_consent", logical_id=scope_id))',
  'store._b.write(marks=[{"scope_id": scope_id, "action": "withdraw_consent", "at_utc": journal.now()}]); store._gw.withdraw_consent(scope_id)'),
 ("AUD-07 withdrawal effective only after its clock time", "src/unspoken/governance/gateway.py",
  "gone = sorted(s for s in r.scope_ids if s in self._withdrawn)", "gone = sorted(s for s in r.scope_ids if s in self._withdrawn and self._withdrawn[s] <= now)"),
 ("AUD-08 grant fields not compared with what was issued", "src/unspoken/governance/gateway.py",
  "return issued == (grant.actor, grant.action, grant.resource, grant.policy_version, grant.issued_at)", "return issued is not None"),
 ("AUD-09 store ahead of its journal accepted", "src/unspoken/store/ingest.py",
  "    if store.applied_seq > len(journal):\n        raise", "    if False:\n        raise"),
 ("AUD-10 privacy operation on a lagging store", "src/unspoken/governance/privacy.py",
  "    if store.applied_seq != len(journal):\n        raise", "    if False:\n        raise"),
 ("AUD-11 64-bit bound on contract integers removed", "src/unspoken/contracts/records.py",
  "if isinstance(v, bool) or not isinstance(v, int) or not INT64[0] <= v <= INT64[1]:", "if isinstance(v, bool) or not isinstance(v, int):"),
 ("AUD-12 correction may be known before the original", "src/unspoken/store/ingest.py",
  'if known is not None and rec.times["available_at"] < known:', "if False:"),
 ("AUD-13 select filter values not type-checked", "src/unspoken/store/base.py",
  '                check_value(allowed[prop][0], f"{label}.{prop}", v)', "                pass"),
 ("AUD-14 raw query not limited to reads", "src/unspoken/store/base.py",
  "if not self._b.is_read_only(text, params or {}):", "if False:"),
 ("AUD-15 observed coverage known in advance", "src/unspoken/store/ingest.py",
  'and t["available_at"] < t["event_end"]:\n            raise _Refuse("available_before_event")      # observed',
  'and False:\n            raise _Refuse("available_before_event")      # observed'),
 ("AUD-16 derived node without a cut-off accepted", "src/unspoken/store/writer.py",
  "        if sfx not in cutoff:\n            raise", "        if False:\n            raise"),
 ("AUD-17 identifier accepts a trailing newline", "src/unspoken/contracts/ids.py",
  "m = _LOGICAL.fullmatch(logical_id)", "m = _LOGICAL.match(logical_id)"),
 ("AUD-18 holdout guard does not resolve links", "src/unspoken/governance/holdout.py",
  "    return [p] if real == p else [p, real]", "    return [p]"),
 ("AUD-21 control characters accepted in text", "src/unspoken/contracts/records.py",
  "or not _clean_text(v):", 'or "\\n" in v:'),
 ("AUD-24 directory-store erasure not refused", "src/unspoken/governance/privacy.py",
  "    if store._path is not None and store._path.is_dir():", "    if False:"),
 ("AUD-23 redaction writes an old torn tail again", "src/unspoken/journal/journal.py",
  "        if torn is not None:", "        if self.torn_tail is not None:"),
 # --- Phase 2 observability (docs/v2/observability-implementation-report.md) ---------------
 ("OBS no_record reported as not_detected", "src/unspoken/observability/logic.py",
  '    elif classes["invalid"]:\n        result = "invalid"\n    else:\n        result = "no_record"',
  '    elif classes["invalid"]:\n        result = "invalid"\n    else:\n        result = "not_detected"'),
 ("OBS heartbeat taken as verified coverage", "src/unspoken/observability/logic.py",
  '    out["basis_ids"] += comm_ids\n    if channel["detectable_property"] != prop:',
  '    out["basis_ids"] += comm_ids\n    if comm == "ok":\n        return {**out, "capability": "verified_available", "completeness": "complete"}\n    if channel["detectable_property"] != prop:'),
 ("OBS household activity attributed to a resident", "src/unspoken/observability/logic.py",
  '        out.update(status="unresolved", uncertainty_reasons=sorted(reasons),',
  '        out.update(status="supported" if ids["detected"] else "unresolved", uncertainty_reasons=sorted(reasons),'),
 ("OBS outage window filled as zero activity", "src/unspoken/observability/logic.py",
  '    elif coverage["capability"] == "verified_available" and clean:\n        result = "not_detected"',
  '    elif coverage["capability"] in ("verified_available", "unavailable") and clean:\n        result = "not_detected"'),
 ("OBS historical read uses later versions", "src/unspoken/observability/engine.py",
  '            rows = [r for r in rows if r["cutoff" + U] <= t]', '            rows = rows'),
 ("OBS one device's status applied to every device", "src/unspoken/observability/logic.py",
  'placements.get(c["id"], []), coverages.get(c["id"], []),', 'placements.get(c["id"], []), sum(coverages.values(), []),'),
 ("OBS watch ignores the time window (unrelated assessments revised)", "src/unspoken/observability/revision.py",
  '            if not L._overlap(a0, a1, r["event_start" + U], r["event_end" + U]):\n                continue',
  '            if False:\n                continue'),
 ("OBS new evidence does not trigger the watch", "src/unspoken/observability/revision.py",
  '            if spaces is not None and r["spatial_scope"] not in spaces:\n                continue\n            hit.append(r)',
  '            if spaces is not None and r["spatial_scope"] not in spaces:\n                continue'),
 ("OBS dependency edges lose supporting evidence", "src/unspoken/observability/engine.py",
  'deps = sorted(set(a["supporting_ids"] + a["contradicting_ids"] + a["coverage_basis_ids"] + a["context_ids"]))',
  'deps = sorted(set(a["coverage_basis_ids"]))'),
 ("OBS stored assessment loses its supporting ids", "src/unspoken/observability/engine.py",
  '"supporting_ids": list(a["supporting_ids"])', '"supporting_ids": []'),
 ("OBS instant at the window start dropped", "src/unspoken/store/view.py",
  "    return end > lo or (start == end and start >= lo)", "    return end > lo"),
 ("OBS stale assessment served as current", "src/unspoken/observability/engine.py",
  '        if r.get("stale"):\n            return {**out, "freshness": "stale"',
  '        if False:\n            return {**out, "freshness": "stale"'),
 ("OBS derived nodes stamped with wall time (rebuild not reproducible)", "src/unspoken/observability/engine.py",
  '"recorded_at_utc": cutoff, "scope_id"', '"recorded_at_utc": dt.datetime.now(dt.timezone.utc), "scope_id"'),
 ("OBS conflicting measurement resolved by order", "src/unspoken/observability/logic.py",
  '    if "unavailable" in states and states & {"verified_available", "partial"}:\n        return "conflict", ids',
  '    if False:\n        return "conflict", ids'),
 # --- added by the independent Phase 2 audit (docs/v2/review/observability/) -------------------
 ("OBS-R01 unplaced channel's records speak for any space", "src/unspoken/observability/logic.py",
  'if seg is None or o["channel_id"] not in seg["placed_channels"]:', 'if seg is None or o["channel_id"] not in seg["applicable_channels"]:'),
 ("OBS-R02 negative asserted despite invalid or missing records", "src/unspoken/observability/logic.py",
  'elif coverage["capability"] == "verified_available" and clean:', 'elif coverage["capability"] == "verified_available":'),
 ("OBS-R03 counted observations left out of the lineage", "src/unspoken/observability/logic.py",
  '            out["uncertainty_reasons"] = ["insufficient_evidence"]\n    return _cite_all(out, ids)',
  '            out["uncertainty_reasons"] = ["insufficient_evidence"]\n    return out'),
 ("OBS-R04 explain shows a stale version's status", "src/unspoken/observability/engine.py",
  'status = {"freshness": "stale", "stale_reason": node.get("stale_reason"), "status": None,',
  'status = {"freshness": "stale", "stale_reason": node.get("stale_reason"), "status": node["status"],'),
 ("OBS-R05 any source role may verify independently", "src/unspoken/observability/logic.py",
  ' and c.get("source_role") in INDEPENDENT_ROLES', ""),
 ("OBS-R06 superseded version kept in its old window", "src/unspoken/store/view.py",
  "        if lo is not None or hi is not None:\n            # The window filter picks candidates only.",
  "        if False:\n            # The window filter picks candidates only."),
 ("OBS-R07 schema version mismatch reported as missing constraints", "src/unspoken/store/relate_store.py",
  'if any(have.get(k) != want.get(k) for k in ("schema", "schema_version") if k in want):', "if False:"),
 ("OBS-R08 erasure limited to a fixed list of labels", "src/unspoken/governance/privacy.py",
  'if spec.status != "active" or label == "Channel":',
  'if spec.status != "active" or label not in ("Observation", "ContextFact", "LabelRecord", "Room", "ObservationAssessment", "CoverageWindow", "Placement", "DeviceStatus"):'),
]

M = [m for m in M if ONLY in m[0]]
for name, rel, old, new in M:
    count = (ROOT / rel).read_text().count(old)
    assert count == 1, (name, count)


def copy() -> pathlib.Path:
    dst = pathlib.Path(tempfile.mkdtemp(prefix="unspoken-mutant-"))
    for rel in COPY:
        src = ROOT / rel
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst / rel, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(src, dst / rel)
    return dst


def run(mutant) -> tuple[int, str]:
    dst = copy()
    try:
        if mutant:
            _, rel, old, new = mutant
            f = dst / rel
            f.write_text(f.read_text().replace(old, new))
        r = subprocess.run([PY, "-m", "unittest", "discover", "-s", "tests/v2"], cwd=dst, capture_output=True,
                           text=True, env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
        return r.returncode, r.stderr.strip().splitlines()[-1]
    finally:
        shutil.rmtree(dst, ignore_errors=True)


code, tail_line = run(None)
print(("BASELINE OK  " if code == 0 else "BASELINE FAILED  ") + tail_line)
if code:
    sys.exit(2)
caught = 0
with cf.ThreadPoolExecutor(JOBS) as pool:
    for (name, *_), (code, last) in zip(M, pool.map(run, M)):
        caught += code != 0
        print(("CAUGHT " if code else "MISSED ") + name + "  ->  " + last)
print(f"{caught}/{len(M)} mutations caught")
sys.exit(0 if caught == len(M) else 1)
