"""Mutation check: break one rule at a time and confirm the development tests notice.

    python tests/v2/mutation_check.py <repo-root> [--jobs N] [--only TEXT] [--targeted]

Full mode (default) runs the whole suite per mutant: the gate for phase integration and
release. `--targeted` runs first the tests mapped to the mutant's area (TARGETS); a mutant they
do not catch is re-run against the full suite before it is reported MISSED. A run that did not
execute tests (injection failed, import or syntax error, nothing ran, or the per-run timeout) is
INVALID, never CAUGHT. A run whose only failures are test ERRORS (no failed assertion) is not a
catch either: targeted, it is re-run on the full suite; if that too ends in errors only, the
mutant is ERROR_ONLY and needs review. Each catch names the failing tests and their assertion.
Results and running counts are printed as each mutant finishes.

Not a test module (unittest discovery skips it). Each mutant is applied to a private copy of
the files the tests need (src, tests/v2, fixtures, schemas, the ignore files and .git), never to
the working tree, so an interrupted run cannot leave a mutated source file behind. The
unmutated copy must pass first, otherwise every mutant would count as caught."""
import concurrent.futures as cf
import pathlib
import shutil
import os
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(sys.argv[1]).resolve()
JOBS = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
ONLY = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
TARGETED = "--targeted" in sys.argv
TIMEOUT = int(sys.argv[sys.argv.index("--timeout") + 1]) if "--timeout" in sys.argv else 1800   # seconds per run
# Area of a mutant (first word of its name) -> the test modules that pin that area. Areas
# without an entry always use the full suite.
TARGETS = {"CLOSURE": ["test_closure", "test_observability", "test_observability_review"],
           "OBS": ["test_observability", "test_closure", "test_observability_review"],
           "OBS-R": ["test_observability_review", "test_observability"],
           "MEM": ["test_memory"],
           "G1": ["test_gate1_review", "test_memory"],
           "G2": ["test_gate2_review", "test_gate2_closure"],
           "GAP": ["test_gate2_gaps", "test_contracts"],
           "TRACE": ["test_trace", "test_memory"],
           "CARE": ["test_care"],
           # Phase 6: HYP mutants break a pure rule (seconds); HYPG mutants break graph wiring.
           "HYP": ["test_hypothesis_rules"],
           "HYPG": ["test_hypothesis"],
           # Phase 6 completion: P6C mutants break verification, request or care-0.3 wiring.
           "P6C": ["test_phase6_completion"],
           # Phase 7G: pure rules first (test_phase7_semantics), then the wired cases.
           "P7G": ["test_phase7_semantics", "test_gate2_closure"],
           # Phase 7D-F: What-if, self-audit, capability planning.
           "P7D": ["test_whatif"],
           "P7EF": ["test_selfaudit_capability"],
           "P7B": ["test_science_engine"],
           "P7E": ["test_episodes_labels"],
           "P7DF": ["test_whatif_families"],
           "P7R": ["test_science_registry", "test_science_engine", "test_whatif_families", "test_reopen_time"],
           "P7S": ["test_science_registry", "test_science_engine", "test_whatif_families", "test_reopen_time"],
           "P7I": ["test_investigation_rules", "test_nbe_inventory"],
           "P7J": ["test_investigation_rules", "test_nbe_inventory", "test_investigation_lifecycle"],
           # Every other mutant breaks a Phase 0-1 rule (journal, store, governance, contracts).
           "FOUNDATION": ["test_contracts", "test_governance", "test_journal", "test_store",
                          "test_foundation_review", "test_repository"]}


def _area(name: str) -> str:
    """The mutant's area: its first word, with the audit's numbered ids (OBS-R01 ...) grouped."""
    w = name.split()[0]
    a = "OBS-R" if w.startswith("OBS-R") else "G1" if w.startswith("G1-R") else "G2" if w.startswith("G2-") else w
    return a if a in TARGETS else "FOUNDATION"
PY = sys.executable
COPY = ("src", "tests/v2", "fixtures", "schemas", "docs/v2/trace/examples", ".git", ".gitignore", "var/.gitignore", "pyproject.toml",
        "requirements-v2.txt",
        "longitudinal/analysis.py", "longitudinal/fetch.py", "longitudinal/inventory.py")
# (read-only copies: the V1 interval parity test, V2-12, imports analysis.py and its two siblings)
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
  '        then = [r for r in rows if r["cutoff" + U] <= t]', '        then = rows'),
 ("OBS one device's status applied to every device", "src/unspoken/observability/logic.py",
  'placements.get(c["id"], []), coverages.get(c["id"], []),', 'placements.get(c["id"], []), sum(coverages.values(), []),'),
 ("OBS watch ignores the time window (unrelated assessments revised)", "src/unspoken/observability/watch.py",
  '        if not L._overlap(self.a0, self.a1, row["event_start" + U], row["event_end" + U]):\n            return False',
  '        if False:\n            return False'),
 ("OBS new evidence does not trigger the watch", "src/unspoken/observability/watch.py",
  '            return False\n        return True', '            return False\n        return False'),
 ("OBS dependency edges lose supporting evidence", "src/unspoken/observability/engine.py",
  'deps = sorted(set(a["supporting_ids"] + a["contradicting_ids"] + a["coverage_basis_ids"] + a["context_ids"]))',
  'deps = sorted(set(a["coverage_basis_ids"]))'),
 ("OBS stored assessment loses its supporting ids", "src/unspoken/observability/engine.py",
  '"supporting_ids": list(a["supporting_ids"])', '"supporting_ids": []'),
 ("OBS instant at the window start dropped", "src/unspoken/store/view.py",
  "    return end > lo or (start == end and start >= lo)", "    return end > lo"),
 ("OBS stale assessment served as current", "src/unspoken/observability/engine.py",
  '        if r.get("stale") or pending:', '        if pending:'),
 # Phase 2 closure (A1-A4)
 ("CLOSURE runtime time made part of the content", "src/unspoken/store/base.py",
  'runtime = S.RUNTIME_PROPS if S.has_label(n["label"], "Derived") else ()', 'runtime = ()'),
 ("CLOSURE replay stamped as if computed at its cut-off", "src/unspoken/observability/engine.py",
  '"recorded_at_utc": now, "computed_at_utc": now,', '"recorded_at_utc": cutoff, "computed_at_utc": cutoff,'),
 ("CLOSURE worker reads facts recorded after its change", "src/unspoken/observability/watch.py",
  'self.known_by = self.node.get("recorded_at_utc")', 'self.known_by = None'),
 ("CLOSURE open changes ignored on read", "src/unspoken/observability/engine.py",
  'for c in open_changes(self.store, self._r):', 'for c in []:'),
 ("CLOSURE historical read rewritten by today's freshness", "src/unspoken/observability/engine.py",
  '"historical": True, "as_of": canon_value(t), **values,',
  '"historical": True, "as_of": canon_value(t), **{k: (v if today == "current" else None) for k, v in values.items()},'),
 ("CLOSURE retired request still revised", "src/unspoken/observability/revision.py",
  'and (r.get("request_id") or "").split("@")[0] not in retired\n', 'and True\n'),
 ("CLOSURE request change dropped (rebuild restores nothing)", "src/unspoken/observability/revision.py",
  '            return self._request(change)', '            return self.store.queue_complete(self._w, change["id"])'),
 ("CLOSURE request question may be edited", "src/unspoken/store/ingest.py",
  'rec.payload["state"] != "retired" or not same:', 'rec.payload["state"] != "retired":'),
 # Phase 3 temporal memory
 ("MEM uncovered day counted as zero activity", "src/unspoken/memory/logic.py",
  'completeness, values = "none", None', 'completeness, values = "none", _values(construct, spaces, dets)'),
 ("MEM partially covered day used as a normal day", "src/unspoken/memory/logic.py",
  'eligible = completeness == "complete"', 'eligible = completeness != "none"'),
 ("MEM household activity used as a personal baseline", "src/unspoken/memory/engine.py",
  'if req.attribution != "household":', 'if False:'),
 ("MEM candidate overwrites the reference baseline", "src/unspoken/memory/engine.py",
  'cand = keep("RoutineVersion", req.oid("mem_baseline", "candidate"),', 'cand = keep("RoutineVersion", req.oid("mem_baseline", "reference"),'),
 ("MEM approval accepted for a non-candidate", "src/unspoken/memory/engine.py",
  'if node is None or node.get("stage") != "candidate" or', 'if node is None or'),
 ("MEM one unusual day treated as a sustained change", "src/unspoken/memory/logic.py",
  '"sustained_min_outside": 4,', '"sustained_min_outside": 1,'),
 ("MEM device failure not told apart", "src/unspoken/memory/logic.py",
  'elif why & {"unavailable", "device_failure"}:', 'elif False:'),
 ("MEM historical baseline reads later evidence", "src/unspoken/memory/engine.py",
  'q = WindowRequest(req.scope_id, req.property, space, canon_value(start), canon_value(end),\n                              canon_value(cutoff),',
  'q = WindowRequest(req.scope_id, req.property, space, canon_value(start), canon_value(end),\n                              canon_value(cutoff + 7 * DAY),'),
 ("MEM late evidence does not reach the summary", "src/unspoken/memory/revision.py",
  'if m.hits(r, spaces_of=lambda r: set(r["spaces"])):', 'if False:'),
 ("MEM unchanged memory object gets a new version", "src/unspoken/memory/engine.py",
  'if prev is not None and not prev.get("stale") and all(', 'if False and all('),
 ("MEM change record loses its supporting summaries", "src/unspoken/memory/engine.py",
  'deps=[ref["id"]] + [s["id"] for s in mon_s] + [c["id"] for c in context])', 'deps=[ref["id"]])'),
 ("MEM pending memory served as current", "src/unspoken/memory/engine.py",
  'elif today == "current":', 'elif True:'),
 ("OBS conflicting measurement resolved by order", "src/unspoken/observability/logic.py",
  '    if "unavailable" in states and states & {"verified_available", "partial"}:\n        return "conflict", ids',
  '    if False:\n        return "conflict", ids'),
 # --- gate 1 integration (docs/v2/review/gate1-integration.md) --------------------------------
 ("CLOSURE knowledge horizon ignored by the pending rule", "src/unspoken/observability/engine.py",
  'if seq is not None and r.get("knowledge_seq") is not None and seq <= r["knowledge_seq"] \\',
  'if r.get("knowledge_seq") is not None \\'),
 ("CLOSURE registry read without the cut-off", "src/unspoken/store/view.py",
  'rows = [r for r in rows if r.get("available_at" + sfx) is None or r["available_at" + sfx] <= t]',
  'rows = rows'),
 ("CLOSURE channel registration revises nothing", "src/unspoken/observability/watch.py",
  'self.channel, self.scope, self.spaces = node, node["scope_id"], None',
  'self.channel, self.scope, self.spaces = node, None, None'),
 ("CLOSURE OBS-R06 second query bypasses known_by", "src/unspoken/store/view.py",
  'rows = self._sel(label, known + [("logical_id", "in", lids)], [scope_id]) if lids else []',
  'rows = self._s.select(self._g, label, known + [("logical_id", "in", lids)], scope_ids=[scope_id]) if lids else []'),
 ("CLOSURE registry inputs left out of the lineage", "src/unspoken/observability/engine.py",
  'edges += [EdgeOp("READ_REGISTRY", nid, c) for c in a["registry_ids"]]', 'pass'),
 ("CLOSURE unverified placement places a channel", "src/unspoken/observability/logic.py",
  'out["placed"] = place in ("ok", "partial")\n', 'out["placed"] = place in ("ok", "partial", "unknown")\n'),
 ("MEM revised candidate keeps its approval active", "src/unspoken/memory/engine.py",
  'if appr is not None and appr.get("activation", "active") == "active" and appr["approved_from"] != cand_id:',
  'if False:'),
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
 # --- added by the independent Phase 3 / Gate 1 audit (docs/v2/review/temporal-memory/) -----------
 ("TRACE excluded input traced into", "src/unspoken/trace/lineage.py",
  "    return bool(set(roles) & CONTRIBUTING) or", '    return bool(set(roles) & (CONTRIBUTING | {"excluded"})) or'),
 ("TRACE scope not enforced on lineage reads", "src/unspoken/trace/lineage.py",
  "    top = store.get(grant, [subject_id], scope_ids=[scope_id])", "    top = store.get(grant, [subject_id], scope_ids=None)"),
 ("TRACE horizon breach not reported", "src/unspoken/trace/lineage.py",
  "        if kb is not None and rec is not None and rec > kb:", "        if False:"),
 ("TRACE receipt identity follows today's standing", "src/unspoken/trace/receipt.py",
  'nodes": {i: [n.get("version"), n["roles"]]', 'nodes": {i: [n.get("version"), n["roles"], n["state"]]'),
 ("TRACE pending change ignored by fitness", "src/unspoken/trace/receipt.py",
  "    if pending:\n        return", "    if False:\n        return"),
 ("TRACE stale input ignored", "src/unspoken/trace/receipt.py",
  'if i != version_id and n["state"] == "stale"\n', 'if False\n'),
 ("TRACE one channel counted as independent sources", "src/unspoken/trace/lineage.py",
  # Phase 7G: re-anchored to the device-aware line (same mutation: drop the shared channel).
  '"independent_direct_sources": complete and not (direct_ev or dv or dch or ddev),',
  '"independent_direct_sources": complete and not (direct_ev or dv or ddev),'),
 ("TRACE reproducibility claimed after redaction", "src/unspoken/trace/receipt.py",
  '    return any(e.outcome == "erased" for e in journal.entries() if e.seq <= seq)', "    return False"),
 ("TRACE derived runtime time shown as journal time", "src/unspoken/trace/lineage.py",
  '    times = ("cutoff", "known_by", "computed_at") if n["label"] in DERIVED else',
  '    times = ("cutoff", "known_by", "computed_at", "recorded_at") if n["label"] in DERIVED else'),
 ("TRACE memory role edge EXCLUDED not written", "src/unspoken/memory/engine.py",
  '"EXCLUDED": [x[0] for x in (content.get("excluded") or [])]}', '"EXCLUDED": []}'),
 # --- Phase 5: care decisions, lifecycle, authority, revision ----------------------------------
 ("CARE acknowledgement resolves the case", "src/unspoken/care/lifecycle.py",
  '        return "ACKNOWLEDGED", None', '        return "RESOLVED", None'),
 ("CARE any outcome source resolves urgent verify", "src/unspoken/care/lifecycle.py",
  '        if event["source_kind"] not in policy.resolvable_by.get(action_class, []):', "        if False:"),
 ("CARE partial verification resolves the whole case", "src/unspoken/care/lifecycle.py",
  '        covered = set(event["verification_scope"]) >= set(opened_scope)', "        covered = True"),
 ("CARE urgent verify cancellable by policy", "src/unspoken/care/lifecycle.py",
  '        if action_class == "URGENT_VERIFY":\n            return state, "urgent_verify_cannot',
  '        if False:\n            return state, "urgent_verify_cannot'),
 ("CARE the system authorises itself", "src/unspoken/care/authority.py",
  "    if actor_id in RESERVED_ACTORS:", "    if False:"),
 ("CARE revoked grant still authorises", "src/unspoken/care/authority.py",
  '    live = [g for g in named if g["state"] == "active"]', "    live = named"),
 ("CARE unverified placement counted as verified", "src/unspoken/care/policy.py",
  '                    kinds = {"unverified"}', '                    kinds = {"independently_verified"}'),
 ("CARE unknown policy falls back to a default", "src/unspoken/care/engine.py",
  '            return [], [], {"refused": e.code}          # fail closed',
  '            pol = resolve("synthetic-care", "0.1", self.store.mode)  # fail closed'),
 ("CARE pending input served as a current decision", "src/unspoken/care/engine.py",
  "        if self.obs._pending(latest_oa):", "        if False:"),
 ("CARE new evidence does not revise decisions", "src/unspoken/care/engine.py",
  "            if not keys & touched:", "            if True:"),
 ("CARE closed case never reopens", "src/unspoken/care/engine.py",
  # Phase 7G: re-anchored to the underlying-lineage reopening rule (same mutation: never reopen).
  '                    if rule is not None:', '                    if False:'),
 ("CARE baseline approval ignores authority", "src/unspoken/memory/engine.py",
  '        if grant is None:\n            return [], [], {"refused": "approver_not_authorised:" + why}',
  '        if False:\n            return [], [], {"refused": "approver_not_authorised:" + why}'),
 ("CARE applied care event not traced", "src/unspoken/trace/lineage.py",
  '"APPLIED_EVENT": "reported_event"', '"APPLIED_EVENT": "authority"'),
 ("G1-R11 disputed detection kept as an eligible activity value", "src/unspoken/memory/engine.py",
  "            if disputed:\n                unusable.append((start, end, \"conflicting_evidence\"))",
  "            if False:\n                unusable.append((start, end, \"conflicting_evidence\"))"),
 ("G1-R05 explicit journal time may repeat or go back", "src/unspoken/journal/journal.py",
  "        if last is not None and now <= last:\n", "        if False:\n"),
 ("G1-R01 unusable records left the day eligible", "src/unspoken/memory/logic.py",
  'eligible = completeness == "complete" and not unusable', 'eligible = completeness == "complete"'),
 ("G1-R01 unusable record counts not carried into memory", "src/unspoken/memory/engine.py",
  "                if n.get(kind):", "                if False:"),
 ("G1-R02 baseline with no interval reported established", "src/unspoken/memory/logic.py",
  "    if not intervals:\n        # Nothing to compare against", "    if False:\n        # Nothing to compare against"),
 ("G1-R02 day with every key undefined counted within reference", "src/unspoken/memory/logic.py",
  'if not out and keys and set(keys.values()) == {"undefined"}:', "if False:"),
 ("G1-R03 reported placement taken as verified", "src/unspoken/observability/logic.py",
  'verified = all(h["verification_state"] == "independently_verified" for h in hits)',
  'verified = all(h["verification_state"] != "unverified" for h in hits)'),
 ("G1-R04 runtime channel without known-at accepted", "src/unspoken/store/ingest.py",
  "and self.journal.registered(rec.logical_id) is None and self._has_evidence(ns, rel):", "and False:"),
 ("G1-R05 journal time may repeat or step back", "src/unspoken/journal/journal.py",
  "return now if last is None or now > last else last + dt.timedelta(microseconds=1)", "return now"),
 ("G1-R06 candidate with an open change approved", "src/unspoken/memory/engine.py",
  "if target in self._pending(req.scope_id):", "if False:"),
 ("G1-R07 approval activates another household's baseline", "src/unspoken/memory/revision.py",
  'if any(o["scope_id"] != node["scope_id"] for o in owner):', "if False:"),
 ("G1-R08 system approves its own candidate", "src/unspoken/memory/engine.py",
  'if approval.get("approver_role") == "system":', "if False:"),
 # ---- Phase 6 (provisional): hypotheses, independence, next best evidence -------------------------
 ("HYP conflicting evidence resolved as support", "src/unspoken/hypothesis/rules.py",
  "    if support and against:", "    if False and support and against:"),
 ("HYP no known overlap claimed as verified independence", "src/unspoken/hypothesis/independence.py",
  '        return "verified_independent"\n    return "no_known_overlap"',
  '        return "verified_independent"\n    return "verified_independent"'),
 ("HYP missing reporter treated as a separate source", "src/unspoken/hypothesis/independence.py",
  '                cat = "independence_unknown"', '                cat = "no_known_overlap"'),
 ("HYP unauthorised reporter counted as evidence", "src/unspoken/hypothesis/rules.py",
  "        if not ok:\n", "        if False:\n"),
 ("HYP factor presence taken as explanation of the change", "src/unspoken/hypothesis/rules.py",
  '                (pres_for if f["value_text"] == "present" else pres_against).append(f["id"])',
  '                (pres_for if f["value_text"] == "present" else pres_against).append(f["id"]); rel_for.append(f["id"])'),
 ("HYP unverified functional report supports health", "src/unspoken/hypothesis/rules.py",
  '        if f["predicate"] == "functional_observation" and f["verification_state"] != "independently_verified":',
  '        if False:'),
 ("HYP urgent obligation not put first", "src/unspoken/hypothesis/nbe.py",
  "    if urgent:\n", "    if False:\n"),
 ("HYP unauthorised candidate made executable", "src/unspoken/hypothesis/nbe.py",
  '        actors = _actors(grants, c["operation"], scope_id, now)\n',
  '        actors = _actors(grants, c["operation"], scope_id, now) or ["anyone"]\n'),
 ("HYP same reporter counted as a new source", "src/unspoken/hypothesis/nbe.py",
  # Re-anchored in Phase 7 R28 (the line gained the reanalysis condition); the fault is unchanged:
  # the reporter check is removed.
  '            new = not c.get("reanalysis") and not any(a in reporters.get(f, set()) for f in fams)',
  '            new = not c.get("reanalysis")'),
 ("HYP more ambient data offered as discriminating", "src/unspoken/hypothesis/nbe.py",
  '"tests": [], "operation": None,', '"tests": [("H2", "presence")], "operation": None,'),
 ("HYP high-burden candidate not held back", "src/unspoken/hypothesis/nbe.py",
  "    if light:\n", "    if False:\n"),
 ("HYPG every hypothesis reads every family's context", "src/unspoken/hypothesis/engine.py",
  "if fam in R.families_of(f)) for fam in R.FAMILIES}", "if True) for fam in R.FAMILIES}"),
 ("HYPG pending context served as current", "src/unspoken/hypothesis/engine.py",
  "            if not relevant:\n                continue", "            if True:\n                continue"),
 ("HYPG later version served for an earlier as-of", "src/unspoken/hypothesis/engine.py",
  '                chosen = vs if cut is None else [r for r in vs if r["cutoff" + U] <= cut]',
  "                chosen = vs"),
 ("HYPG unresolved urgent obligation dropped from the recommendation", "src/unspoken/hypothesis/engine.py",
  '                            or "urgent_verification_outstanding" in (c.get("obligations") or []))),',
  '                            or False)),'),
 ("HYPG care case change does not reach the recommendation", "src/unspoken/hypothesis/engine.py",
  '        if any(p["_label"] == "CareCase"', '        if False and any(p["_label"] == "CareCase"'),
 # --- added by the independent Gate 2 review (docs/v2/review/gate2-independent-review.md) ------
 ("G2-C15 required event completed without its handler", "src/unspoken/observability/revision.py",
  "                raise HandlerUnavailable(f\"no handler for {node['label']}\")",
  "                self.store.queue_complete(self._w, cid)\n                return"),
 ("G2-T09 public ReadAPI receipts lose the care engine", "src/unspoken/trace/receipt.py",
  'care = care if care is not None else (getattr(mem, "care", None) if mem is not None else None)',
  'care = getattr(mem, "care", None) if mem is not None else None'),
 # --- Gate 2 closure (owner directions 2026-12-10; docs/v2/review/gate2-closure.md) -------------
 ("G2-D1 any parked failure is requeued", "src/unspoken/observability/recovery.py",
  '    return RETRYABLE.get(code or "", "not_retryable")', '    return RETRYABLE.get(code or "", "temporary_failure")'),
 ("G2-D1 requeue without operator authority", "src/unspoken/observability/recovery.py",
  "    if grant is None:\n        return refuse(\"not_authorised:\" + why)", "    if False:\n        return refuse(\"not_authorised:\" + why)"),
 ("G2-D2 known evidence reopens a closed case", "src/unspoken/care/lifecycle.py",
  # Phase 7G: re-anchored (same mutation: evidence entered before the closure horizon counts).
  "            elif horizon is None or t > horizon:", "            elif True:"),
 ("G2-D3 unsuccessful verification clears the urgent obligation", "src/unspoken/care/engine.py",
  '        return ["urgent_verification_outstanding"] + ([] if pol.escalation.get(cls) else ["escalation_rule_pending"])',
  "        return []"),
 ("G2-D3 inconclusive outcome resolves", "src/unspoken/care/lifecycle.py",
  '        if not covered or event.get("outcome") == "inconclusive":', "        if not covered:"),
 ("G2-D3 escalation without a policy route", "src/unspoken/care/lifecycle.py",
  "            if not policy.escalation.get(action_class):\n                return state, \"no_escalation_rule_in_policy\"",
  "            if False:\n                return state, \"no_escalation_rule_in_policy\""),
 ("G2-D5 administrative cancellation without household evidence", "src/unspoken/care/engine.py",
  '        elif ev["event"] == "administrative_cancel" and not self._in_household(evidence, scope):',
  '        elif False:'),
 ("G2-D5 administrative cancellation for any reason", "src/unspoken/care/lifecycle.py",
  '        if event.get("reason") not in policy.admin_cancel.get(action_class, []):',
  '        if False:'),
 # --- Gate 2 accepted-limitation closure (T05, T06, schema parity) --------------------------------
 ("GAP incomplete lineage read as no known overlap", "src/unspoken/trace/lineage.py",
  '    if not pair.get("lineage_complete"):\n        return "independence_unknown"\n    roles',
  '    if False:\n        return "independence_unknown"\n    roles'),
 ("GAP erased input leaves the lineage complete", "src/unspoken/trace/lineage.py",
  '                           and not any(n["state"] == "erased" for n in lins[s]["nodes"].values()) for s in (a, b))',
  '                           for s in (a, b))'),
 ("GAP coverage-only overlap reported as shared evidence", "src/unspoken/trace/lineage.py",
  '    shared_ev = (any(v for r, v in roles.items() if r != "coverage") if roles is not None',
  '    shared_ev = (any(v for r, v in roles.items()) if roles is not None'),
 ("GAP JSON Schema drops the care-event field rules", "src/unspoken/contracts/export_schema.py",
  '        return [rule("event", ev, R.care_event_needs(ev), R.CARE_EVENT_FIELDS, R.CARE_EVENT_MAY.get(ev, ()))\n                for ev in E.CARE_EVENTS]',
  '        return []'),
 # ---- Phase 6 completion (coverage / independence verification, evidence requests, care 0.3) ----
 ("HYP placement verification alone contradicts the sensing limitation", "src/unspoken/hypothesis/rules.py",
  '            if placed and confirmed:\n', '            if placed:\n'),
 ("HYP authorised impairment finding ignored", "src/unspoken/hypothesis/rules.py",
  '            pres_for += impaired\n', '            pres_for += []\n'),
 ("HYP confirmation outranks an impairment", "src/unspoken/care/authority.py",
  '    if impaired:\n        return "impaired"', '    if impaired and not confirmed:\n        return "impaired"'),
 ("HYP fixture coverage or independence verification counts as verified", "src/unspoken/care/authority.py",
  '        return False, "synthetic_fixture_assumption"', '        return True, None'),
 ("HYP gap between coverage confirmations ignored", "src/unspoken/care/authority.py",
  '        if v["valid_from" + U] > t:\n            break', '        if False:\n            break'),
 ("HYP independence verification overrides a known overlap", "src/unspoken/hypothesis/independence.py",
  '            if cat == "no_known_overlap" and verify is not None:', '            if verify is not None:'),
 ("HYP independence claimed without verifying every cross-group pair", "src/unspoken/hypothesis/independence.py",
  '    claimed = bool(across) and all(c == "verified_independent" for c in across)', '    claimed = bool(across)'),
 ("HYP a hypothesis accepted as acquired evidence for a request", "src/unspoken/hypothesis/requests.py",
  '    if n["label"] in NOT_EVIDENCE:', '    if False:'),
 ("HYP non-executable candidate may be requested", "src/unspoken/hypothesis/requests.py",
  'if c["kind"] == ev["candidate_kind"] and c.get("eligibility") == "executable_now"]',
  'if c["kind"] == ev["candidate_kind"]]'),
 ("P6C care 0.3 ignores a verified coverage impairment", "src/unspoken/care/policy.py",
  '            impaired = policy.coverage_verification and x.get("coverage_impaired_ids")',
  '            impaired = False'),
 ("P6C care reads unverified functional observations", "src/unspoken/care/engine.py",
  '                    if f["value_text"] != "present" or f["verification_state"] != "independently_verified":',
  '                    if f["value_text"] != "present":'),
 ("P6C queued coverage verification leaves 0.3 decisions current", "src/unspoken/care/engine.py",
  '                if pol.coverage_verification and n["label"] == "CoverageVerification":',
  '                if False:'),
 ("P6C request receipt follows the acted-on recommendation", "src/unspoken/trace/lineage.py",
  '"FOR_RECOMMENDATION": "acted_on"', '"FOR_RECOMMENDATION": "derived_input"'),
 # Phase 7G: Phase 6 semantic completion (cancellation, reopening, H5 scope, device sources).
 ("P7G cancellation reason is not checked against its evidence", "src/unspoken/care/engine.py",
  'and (why_not := self._cancel_insufficient(ev, case, evidence, grants)) is not None:',
  'and (why_not := None) is not None:'),
 ("P7G duplicate needs no shared basis", "src/unspoken/care/lifecycle.py",
  '            if set(canon.get("basis_ids") or []) & set(case.get("basis_ids") or []):', '            if True:'),
 ("P7G test provenance need not name this case", "src/unspoken/care/lifecycle.py",
  '\\\n                    and n.get("value_text") == case["case_key"] and n.get("reported_by"):',
  '\\\n                    and n.get("reported_by"):'),
 ("P7G attribution evidence about any channel", "src/unspoken/care/lifecycle.py",
  'if n.get("label") not in ATTRIBUTION_LABELS or n.get("channel_id") not in case_channels:',
  'if n.get("label") not in ATTRIBUTION_LABELS:'),
 ("P7G future cancellation evidence accepted", "src/unspoken/care/lifecycle.py",
  '            return "cancel_evidence_not_known_when_reported"', '            pass'),
 ("P7G recomputed version counted as new evidence", "src/unspoken/care/lifecycle.py",
  '        for u in und - prior_underlying:', '        for u in und:'),
 ("P7G partial H5 impairment called verified", "src/unspoken/hypothesis/rules.py",
  '        whole = not unverified and not confirmed', '        whole = True'),
 ("P7G partly unverified departure days contradict H5", "src/unspoken/hypothesis/rules.py",
  '    if days and not unverified:', '    if days:'),
 ("P7G two channels of one device are separate sources", "src/unspoken/trace/lineage.py",
  '"independent_direct_sources": complete and not (direct_ev or dv or dch or ddev),',
  '"independent_direct_sources": complete and not (direct_ev or dv or dch),'),
 ("P7D isolation assumed, not checked", "src/unspoken/whatif/engine.py",
  'report["isolation"] = {k: before[k] == after[k] for k in before}', 'report["isolation"] = {k: True for k in before}'),
 ("P7D counterfactual reported without baseline parity", "src/unspoken/whatif/engine.py",
  '        if not parity["identical"] or base.rejected():', '        if base.rejected():'),
 ("P7D historical replay ignores its horizon", "src/unspoken/whatif/engine.py",
  'cut = [(s, t, r) for s, t, r in recs if s <= seq]', 'cut = list(recs)'),
 ("P7D added records marked actual", "src/unspoken/whatif/engine.py",
  'basis = {B._key(r): "hypothetical" for r in added}', 'basis = {B._key(r): "actual" for r in added}'),
 ("P7D operation may add any record kind", "src/unspoken/whatif/branch.py",
  '            if allowed is not None and r["entity_type"] not in allowed:', '            if False:'),
 ("P7D fingerprint leaves the journal out", "src/unspoken/whatif/engine.py",
  '"journal": {"entries": len(entries), "head": entries[-1].hash if entries else None},', ''),
 ("P7D a WHAT_IF store may persist", "src/unspoken/store/base.py",
  '        if mode == "WHAT_IF" and (path is not None or kind != "relate"):', '        if False:'),
 ("P7D requester authority not checked", "src/unspoken/whatif/engine.py",
  '        gateway.verify(requester_grant, "read", store_id=store.store_id, mode=store.mode,',
  '        (lambda *a, **k: None)(requester_grant, "read", store_id=store.store_id, mode=store.mode,'),
 ("P7B scientific context counted as contributing", "src/unspoken/hypothesis/engine.py",
  'head = {"role": "scientific_context", "contributes": False,', 'head = {"role": "scientific_context", "contributes": True,'),
 ("P7B adoption authority not checked", "src/unspoken/hypothesis/engine.py",
  '        if g is None:\n            return {**head, "status": f"adoption_not_authorised:{why}"}',
  '        if False:\n            return {**head, "status": f"adoption_not_authorised:{why}"}'),
 ("P7B registry used without its adopted hash", "src/unspoken/hypothesis/engine.py",
  '        if reg is None or reg.content_hash() != ad["registry_hash"]:', '        if reg is None:'),
 ("P7B science replaces the requirement", "src/unspoken/hypothesis/engine.py",
  '        return {**req, "scientific_rationale":', '        return {"scientific_rationale":'),
 ("P7B adoption does not trigger revision", "src/unspoken/hypothesis/engine.py",
  '                targets.setdefault(lid, "science_adoption_changed")', '                pass'),
 ("P7B retired adoption still applied", "src/unspoken/hypothesis/engine.py",
  'active = sorted((r for r in cur.values() if r["state"] == "active"), key=lambda r: r["recorded_at_utc"])',
  'active = sorted(cur.values(), key=lambda r: r["recorded_at_utc"])'),
 ("P7B TRACE science section contributes", "src/unspoken/trace/receipt.py",
  '            "contributes": False, "role": sci.get("role", "scientific_context"),',
  '            "contributes": True, "role": sci.get("role", "scientific_context"),'),
 ("P7B TRACE omits the scientific section", "src/unspoken/trace/receipt.py",
  '    if sci:\n        body["scientific_context"] = {', '    if False:\n        body["scientific_context"] = {'),
 ("P7B template proposition presented as supported", "src/unspoken/science/reasoning.py",
  '                    "status": "unresolved", "personal_evidence_requirements": requirements,',
  '                    "status": "supported", "personal_evidence_requirements": requirements,'),
 ("P7B unreviewed evidence candidates cited", "src/unspoken/hypothesis/engine.py",
  '              for e in RG.get_evidence_candidates(reg, sc["scenario"]) if e["usable"]]',
  '              for e in RG.get_evidence_candidates(reg, sc["scenario"], include_unreviewed=True)]'),
 ("P7E episodes ignore the knowledge horizon", "src/unspoken/memory/episodes.py",
  'r["knowledge_seq"] > horizon', 'False'),
 ("P7E episodes read every household", "src/unspoken/memory/episodes.py",
  'rows = store.select(grant, "ChangeRecord", [("scope_id", "=", scope_id)], scope_ids=[scope_id])',
  'rows = store.select(grant, "ChangeRecord", [], scope_ids=None)'),
 ("P7E episodes treat an unassessed period as a pattern", "src/unspoken/memory/episodes.py",
  '        if r["status"] != "observed_pattern_change":', '        if False:'),
 ("P7E episodes look forwards", "src/unspoken/memory/episodes.py",
  '        if r["event_end" + U] > start:\n            continue', '        if False:\n            continue'),
 ("P7E label circularity not flagged", "src/unspoken/audit/labels.py",
  '        out.append("circular_with_sensing")', '        pass'),
 ("P7E label process presence assumed", "src/unspoken/audit/labels.py",
  'f = label_findings(x, lid in procs)', 'f = label_findings(x, True)'),
 ("P7E label partition always respected", "src/unspoken/audit/labels.py",
  '"label_partition_respected": not engine_dependents', '"label_partition_respected": True'),
 ("P7DF capability simulation may add observations", "src/unspoken/whatif/branch.py",
  '"capability": ("platform", "channel", "placement", "coverage", "placement_verification",',
  '"capability": ("observation", "platform", "channel", "placement", "coverage", "placement_verification",'),
 ("P7DF context removal ignored", "src/unspoken/whatif/branch.py",
  '        if kind == "context_variation" and p.get("remove"):', '        if False:'),
 ("P7EF verified impairment leaves a channel usable", "src/unspoken/audit/selfaudit.py",
  'usable = placement is not None and not device_faults and coverage_finding != "coverage_impaired"',
  'usable = placement is not None and not device_faults'),
 ("P7EF unknown dimension compared", "src/unspoken/capability/planning.py",
  '        if c is None or c < 0:\n            return False, []', '        if c is not None and c < 0:\n            return False, []'),
 ("P7EF gap sets compared by size", "src/unspoken/capability/planning.py",
  '        return 1 if a > b else -1 if a < b else None', '        return (len(a) > len(b)) - (len(a) < len(b))'),
 ("P7EF a gap without a stated need is guessed", "src/unspoken/capability/planning.py",
  '        if need_p is None:\n            return None', '        if need_p is None:\n            continue'),
 # ---- Phase 7 acceptance reconciliation (R28-R33)
 ("P7R a branch that refused a record is still reported", "src/unspoken/whatif/engine.py",
  '            if hyp.rejected():\n', '            if False:\n'),
 ("P7R fixture depth accepted on real-source content", "src/unspoken/science/governance.py",
  '    if review_depth == SYNTHETIC and origin != "synthetic_fixture":', '    if False:'),
 ("P7R fixture content may claim a real review depth", "src/unspoken/science/governance.py",
  '    if origin == "synthetic_fixture" and review_depth != SYNTHETIC:', '    if False:'),
 ("P7R fixture review supports policy-scope approval", "src/unspoken/science/governance.py",
  '    if rv["review_depth"] == SYNTHETIC:', '    if False:'),
 ("P7R importer accepts a mislabelled fixture source", "src/unspoken/science/importer.py",
  '        if s.synthetic_fixture != (s.review_depth == "SYNTHETIC_FIXTURE"):', '        if False:'),
 ("P7R every source looks like a fixture", "src/unspoken/science/governance.py",
  '    flags = {bool(n.get("synthetic_fixture")) for n in nodes}', '    flags = {True}'),
 ("P7R reference hides a fixture review", "src/unspoken/science/registry.py",
  '"synthetic_fixture_review": depth == "SYNTHETIC_FIXTURE"}', '"synthetic_fixture_review": False}'),
 ("P7R fixture review worded as a reading", "src/unspoken/science/reasoning.py",
  '    if ref.get("synthetic_fixture_review"):\n        return', '    if False:\n        return'),
 ("P7R retracted claim still informs the requirement", "src/unspoken/science/registry.py",
  '    rows = _latest_all(store, "ScientificClaim", {"scenario_key": scenario})',
  '    rows = store.nodes("ScientificClaim", {"scenario_key": scenario})'),
 ("P7R journal forgets the last time on reopen", "src/unspoken/journal/journal.py",
  '        if last is not None and now <= last:\n', '        if False:\n'),
 # Phase 7 remaining reconciliation (R28 suitability, R29 adoption/TRACE, R30 fitness, R33 rejection)
 ("P7S suitability never narrows", "src/unspoken/science/reasoning.py",
  '            hit = sorted(b["ref"] for b in bounds if construct in b["prohibited_promotions"])\n',
  '            hit = []\n'),
 ("P7S an unsuitable candidate keeps its priority", "src/unspoken/science/reasoning.py",
  '                        "priority_class": 3})\n', '                        "priority_class": c["priority_class"]})\n'),
 ("P7S selection change never reported", "src/unspoken/hypothesis/engine.py",
  '            changed = [k for k in ("status", "recommended", "deferred", "excluded") if narrowed[k] != sel[k]]\n',
  '            changed = []\n'),
 ("P7S an added kind may replace a built-in one", "src/unspoken/hypothesis/nbe.py",
  '        if kind in DISCRIMINATION or kind == URGENT_KIND:\n', '        if False:\n'),
 ("P7S boundary origin presented as real", "src/unspoken/science/reasoning.py",
  '"source_origin": G.source_origin(reg, b["id"])', '"source_origin": "real_source"'),
 ("P7S fixture release adopted in any mode", "src/unspoken/science/governance.py",
  '    if store_mode not in SYNTHETIC_MODES and origin != "real_source":\n', '    if False:\n'),
 ("P7S receipt drops the review basis", "src/unspoken/trace/receipt.py",
  '            "review_basis": sci.get("review_basis")}', '            "review_basis": None}'),
 ("P7S receipt ignores a superseded input", "src/unspoken/trace/receipt.py",
  '        if newest is not None and newest["version"] > n["version"]:\n', '        if False:\n'),
 ("P7S care read ignores a superseded basis", "src/unspoken/care/engine.py",
  '            if newest is not None and newest["version"] > n["version"]:\n', '            if False:\n'),
 ("P7S a duplicate counts as a rejection", "src/unspoken/whatif/branch.py",
  'not in ("accepted", "corrected", "duplicate")]', 'not in ("accepted", "corrected")]'),
 ("P7S refusal reason loses its scope", "src/unspoken/whatif/engine.py",
  'reason=f"branch_record_not_accepted:{bad[\'whatif_basis\']}:"', 'reason=f"branch_record_not_accepted:"'),
 ("P7S a partly refused hypothetical branch is reported", "src/unspoken/whatif/engine.py",
  '            if hyp.rejected():\n', '            if [o for o in hyp.rejected() if o["whatif_basis"] == "actual"]:\n'),
 # Phase 7 R28 candidate inventory (research-derived household kinds)
 ("P7I prerequisites never evaluated", "src/unspoken/hypothesis/nbe.py",
  '            pre = (prerequisites or {}).get(kind) or {"unmet": ["prerequisites_not_evaluated"]}\n',
  '            pre = {"unmet": []}\n'),
 ("P7I a missing fulfilment contract is ignored", "src/unspoken/hypothesis/nbe.py",
  '            unmet = list(pre.get("unmet") or []) + ([] if c.get("fulfilment") else ["no_fulfilment_contract"])\n',
  '            unmet = list(pre.get("unmet") or [])\n'),
 # Re-anchored after the lifecycle change (the deferral line was rewritten); same fault.
 ("P7I a deferred research kind can be recommended", "src/unspoken/hypothesis/nbe.py",
  '"reason": f"prerequisite:{unmet[0]}", "unmet_prerequisites": unmet, "priority_class": 2})',
  '"reason": f"prerequisite:{unmet[0]}", "unmet_prerequisites": unmet, "priority_class": 1})'),
 ("P7I reanalysis not marked as an existing source", "src/unspoken/hypothesis/nbe.py",
  '"new_source": False if c.get("reanalysis") else None,', '"new_source": None,'),
 # Retired: "P7I assessed telemetry treated as new evidence" targeted the exclusion of existing
 # device-status records, which R28 removed on purpose (analysis of records already held stays
 # available; it is never a new source: see P7J). The next three moved to investigation.py.
 ("P7I an inadequate baseline accepted", "src/unspoken/hypothesis/investigation.py",
  'if n_base < v["min_baseline_days"] else []', 'if False else []'),
 ("P7I one channel counts as cross-sensor", "src/unspoken/hypothesis/investigation.py",
  'if n_ch < v["min_channels"] else []', 'if n_ch < 1 else []'),
 ("P7I same-season history not required", "src/unspoken/hypothesis/investigation.py",
  'if n_season < v["min_season_days"] else []', 'if False else []'),
 # Phase 7 R28 investigation lifecycle (execution, recording, lineage, revision)
 ("P7J execution ignores unmet prerequisites", "src/unspoken/hypothesis/engine.py",
  '        if unmet:\n            return "UNOBTAINABLE"', '        if False:\n            return "UNOBTAINABLE"'),
 ("P7J any actor may execute", "src/unspoken/hypothesis/requests.py",
  'if prev.get("candidate_actor") and ev["actor_id"] != prev["candidate_actor"]:', 'if False:'),
 ("P7J supplied evidence fulfils an investigation", "src/unspoken/hypothesis/requests.py",
  'if ev["event"] == "fulfil" and prev["candidate_kind"] in INV.KINDS:', 'if False:'),
 ("P7J a non-investigation can be executed", "src/unspoken/hypothesis/requests.py",
  'if prev["candidate_kind"] not in INV.KINDS:', 'if False:'),
 ("P7J finding counted as a new source", "src/unspoken/hypothesis/engine.py",
  '"evidence_class": INV.EVIDENCE_CLASS, "new_source": False, "independent_corroboration": False,',
  '"evidence_class": INV.EVIDENCE_CLASS, "new_source": True, "independent_corroboration": True,'),
 ("P7J finding not listed on tested hypotheses", "src/unspoken/hypothesis/engine.py",
  '"analytical_findings": list(findings) or None}', '"analytical_findings": None}'),
 ("P7J a recorded finding revises nothing", "src/unspoken/hypothesis/engine.py",
  'targets.setdefault(p["change_key"], "investigation_finding_recorded")', 'pass'),
 ("P7J an executed investigation is offered again", "src/unspoken/hypothesis/nbe.py",
  '            if pre.get("investigated"):', '            if False:'),
 ("P7J a finding about a revised change presented as fit", "src/unspoken/hypothesis/engine.py",
  '(["change_record_revised"] if f["change_id"] != cr["id"] else [])', '([])'),
 ("P7J lineage omits the inputs", "src/unspoken/hypothesis/engine.py",
  'edges = [EdgeOp("DEPENDS_ON", fid, i) for i in res["input_ids"]] + ', 'edges = [] + '),
 ("P7J opposite departure counted as recurrence", "src/unspoken/hypothesis/investigation.py",
  '            if got == direction:', '            if got != "within":'),
 ("P7J cross-sensor agreement treated as independence", "src/unspoken/hypothesis/investigation.py",
  'if data["channel_independence"] and all(data["channel_independence"].values()):', 'if True:'),
 ("P7J partial telemetry treated as complete", "src/unspoken/hypothesis/investigation.py",
  'fully_ok = fully_ok and not bad and share == 1.0', 'fully_ok = fully_ok and not bad'),
 ("P7J trend coverage gap ignored", "src/unspoken/hypothesis/investigation.py",
  '    if gaps:\n', '    if False:\n'),
 ("P7J configuration not recorded on candidates", "src/unspoken/hypothesis/nbe.py",
  '**({"config": pre["config"]} if pre.get("config") else {}),', ''),
 ("P7J this pass's versions ignored when gathering", "src/unspoken/hypothesis/engine.py",
  '        here = {p["id"]: p for p in (pending or {}).values() if p.get("id") in set(ids_)}', '        here = {}'),
 ("P7J findings read serves values while revision is pending", "src/unspoken/hypothesis/engine.py",
  '            if cut is None and pending:\n', '            if False:\n'),
 ("P7J findings read ignores the historical horizon", "src/unspoken/hypothesis/engine.py",
  'scope_ids=[scope]) if cut is None or r["cutoff" + U] <= cut]', 'scope_ids=[scope])]'),
 ("P7J findings read presents a revised change's finding as fit", "src/unspoken/hypothesis/engine.py",
  '            fit = self._finding_fitness(r, cr, never) if cr is not None else \\',
  '            fit = {"fit_for_current_use": True} if cr is not None else \\'),
 ("P7J derived records compared on the runtime clock", "src/unspoken/hypothesis/engine.py",
  'if known_by is None or (r.get("known_by_utc") or r["recorded_at_utc"]) <= known_by])',
  'if known_by is None or r["recorded_at_utc"] <= known_by])'),
]

M = [m for m in M if any(o in m[0] for o in ONLY.split("|"))]   # --only "A|B" selects either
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


INVALID_MARKS = ("ImportError", "ModuleNotFoundError", "SyntaxError", "IndentationError")


def _catches(err: str) -> tuple[list[str], list[str]]:
    """(failed-assertion entries, error entries): 'test (module.Class.test): last traceback line'."""
    fails, errors, cur, last = [], [], None, ""
    for line in err.splitlines() + ["====="]:
        if line.startswith(("FAIL: ", "ERROR: ", "=====")):
            if cur:
                (fails if cur[0] == "FAIL" else errors).append(f"{cur[1]}: {last[:220]}")
            cur = tuple(line.split(": ", 1)) if line.startswith(("FAIL: ", "ERROR: ")) else None
            last = ""
        elif line.startswith("-----"):
            if cur and last:                   # the separator after a traceback ends its block
                (fails if cur[0] == "FAIL" else errors).append(f"{cur[1]}: {last[:220]}")
                cur, last = None, ""
        elif cur and line.strip() and not line.startswith(("Traceback", "  ")):
            last = line.strip()
    return fails, errors


def _suite(dst, modules) -> tuple[str, str]:
    """('fail' | 'error' | 'pass' | 'invalid', detail). 'fail' needs a failed assertion; a run
    with test errors only is 'error', which is not a catch."""
    cmd = [PY, "-m", "unittest"] + (modules if modules else ["discover", "-s", "tests/v2"])
    try:
        r = subprocess.run(cmd, cwd=dst / "tests/v2" if modules else dst, capture_output=True, text=True,
                           timeout=TIMEOUT, env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin",
                                                 "PYTHONPATH": str(dst / "src") + ":" + str(dst / "tests/v2"),
                                                 # pass the test store mode through (memory by default
                                                 # for new modules; file-pinned classes still use files)
                                                 **({"UNSPOKEN_TEST_STORE": os.environ["UNSPOKEN_TEST_STORE"]}
                                                    if "UNSPOKEN_TEST_STORE" in os.environ else {})})
    except subprocess.TimeoutExpired:
        return "invalid", f"timeout after {TIMEOUT} s"
    out = r.stderr.strip().splitlines() or ["(no output)"]
    ran = [l for l in out if l.startswith("Ran ")]
    if not ran or ran[-1].startswith("Ran 0 ") or any(m in r.stderr for m in INVALID_MARKS):
        return "invalid", out[-1]
    fails, errors = _catches(r.stderr)
    head = ran[-1] + "; " + out[-1]
    if not r.returncode:
        return "pass", head
    if fails:
        return "fail", head + " | caught by: " + " || ".join(fails[:2])
    return "error", head + " | errors only: " + " || ".join(errors[:2])


def run(mutant) -> tuple[str, str]:
    """('caught' | 'missed' | 'invalid' | 'ok' | 'broken', detail)."""
    dst = copy()
    try:
        if mutant:
            name, rel, old, new = mutant
            f = dst / rel
            text = f.read_text()
            if text.count(old) != 1:
                return "invalid", "mutant could not be injected"
            f.write_text(text.replace(old, new))
            targets = TARGETS.get(_area(name)) if TARGETED else None
            if targets:
                verdict, line = _suite(dst, targets)
                if verdict == "fail":
                    return "caught", "targeted " + ",".join(targets) + ": " + line
                if verdict == "invalid":
                    return "invalid", "targeted: " + line
                # 'pass' or 'error': widen to the full suite.
            verdict, line = _suite(dst, None)
            return {"fail": "caught", "pass": "missed", "invalid": "invalid",
                    "error": "error_only"}[verdict], "full suite: " + line
        # The unmutated copy must pass whatever the mutants will be judged by.
        areas = {_area(m[0]) for m in M}
        mods = sorted({t for a in areas for t in TARGETS.get(a, [])}) if TARGETED and areas <= set(TARGETS) else None
        verdict, line = _suite(dst, mods)
        return ("ok" if verdict == "pass" else "broken"), line
    finally:
        shutil.rmtree(dst, ignore_errors=True)


head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "src", "tests/v2", "fixtures", "schemas"],
                       capture_output=True, text=True).stdout.strip()
print(f"code: {head}{' + UNCOMMITTED CHANGES' if dirty else ' (clean)'}; mutants {len(M)}; jobs {JOBS}; "
      f"timeout {TIMEOUT} s per run", flush=True)
if TARGETED:
    unmapped = sorted({_area(m[0]) for m in M} - set(TARGETS))
    print("targeted mode; areas run against the full suite:", unmapped or "none", flush=True)
state, tail_line = run(None)
print(("BASELINE OK  " if state == "ok" else "BASELINE FAILED  ") + tail_line, flush=True)
if state != "ok":
    sys.exit(2)
tally = {"caught": 0, "missed": 0, "invalid": 0, "error_only": 0}
with cf.ThreadPoolExecutor(JOBS) as pool:
    futures = {pool.submit(run, m): m[0] for m in M}
    for fut in cf.as_completed(futures):
        state, detail = fut.result()
        tally[state] += 1
        print(f"{state.upper()} {futures[fut]}  ->  {detail}", flush=True)
        done = sum(tally.values())
        print(f"  [{done}/{len(M)}] caught {tally['caught']} missed {tally['missed']} invalid {tally['invalid']} "
              f"error_only {tally['error_only']} remaining {len(M) - done}", flush=True)
print(f"{tally['caught']}/{len(M)} mutations caught; missed {tally['missed']}; invalid {tally['invalid']}; "
      f"error_only {tally['error_only']}", flush=True)
sys.exit(0 if tally["caught"] == len(M) else 1)
