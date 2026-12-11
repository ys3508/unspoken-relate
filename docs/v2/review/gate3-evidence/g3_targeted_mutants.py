"""Targeted mutants of the G3-08/G3-09 fixes. Each runs on a full tree copy; the loaded module is checked."""
import pathlib, shutil, subprocess, sys
SRC = pathlib.Path("<correction-tree>")
WORK = pathlib.Path(sys.argv[1])
PY = "python"
SCI = ["test_science_engine.RetractionSemantics"]
PRIV = ["test_gate3_privacy"]
MUTANTS = [
 ("G3M01", "src/unspoken/science/registry.py", 'appl in ("applicable", "partially_applicable") and not retracted',
  'appl in ("applicable", "partially_applicable")', SCI, "retracted boundary enforced again"),
 ("G3M02", "src/unspoken/science/reasoning.py",
  '                retracted.append({"ref": b["id"], "scenario": s, "review_status": b["review_status"]})\n                continue',
  '                retracted.append({"ref": b["id"], "scenario": s, "review_status": b["review_status"]})', SCI,
  "retracted boundary still cited as a current basis"),
 ("G3M03", "src/unspoken/science/registry.py", 'retracted = b.get("review_status") == RETRACTED',
  'retracted = b.get("review_status") in (RETRACTED, "NEEDS_RECONCILIATION")', SCI,
  "reconciliation-pending (unreviewed) constraint dropped"),
 ("G3M04", "src/unspoken/store/base.py", "        own = [r for r in found if owner[r[\"id\"]] == scope_id\n               or",
  "        own = [r for r in found if True\n               or", PRIV, "foreign record read by id"),
 ("G3M05", "src/unspoken/store/base.py", "            if a and b and a != b:", "            if False:", PRIV,
  "cross-household edge admitted"),
 ("G3M06", "src/unspoken/trace/receipt.py", 'if not (lin["inputs_not_available_to_caller"] or erased)',
  'if not erased', PRIV, "receipt claims complete lineage"),
 ("G3M07", "src/unspoken/trace/lineage.py", 'complete = all(not lins[s]["inputs_not_available_to_caller"]',
  'complete = all(True', PRIV, "shared ancestry claims completeness"),
 ("G3M08", "src/unspoken/trace/lineage.py", "    return found, {i for i in ids if i not in found}",
  "    return found, {i for i in ids if i not in found and store._b.get_nodes([i])}", PRIV,
  "nonexistent input classified apart from foreign"),
]
only = sys.argv[2:]
for mid, rel, old, new, tests, what in MUTANTS:
    if only and mid not in only: continue
    t = WORK / mid
    if t.exists(): shutil.rmtree(t)
    shutil.copytree(SRC, t, ignore=shutil.ignore_patterns(".git", "*.rl", "*.db", "*.journal", "__pycache__"))
    f = t / rel; s = f.read_text()
    assert s.count(old) == 1, (mid, "anchor"); f.write_text(s.replace(old, new))
    mod = rel[len("src/"):-3].replace("/", ".")
    chk = subprocess.run([PY, "-c", f"import {mod} as m; print(m.__file__)"], cwd=t / "tests/v2",
                         env={"PYTHONPATH": str(t / "src"), "UNSPOKEN_TEST_STORE": "memory", "PATH": "/usr/bin:/bin"},
                         capture_output=True, text=True).stdout.strip()
    assert chk.startswith(str(t)), (mid, "loaded", chk)
    r = subprocess.run([PY, "-W", "ignore", "-m", "unittest", *tests], cwd=t / "tests/v2",
                       env={"PYTHONPATH": str(t / "src"), "UNSPOKEN_TEST_STORE": "memory", "PATH": "/usr/bin:/bin"},
                       capture_output=True, text=True, timeout=1800)
    tail = [l for l in r.stderr.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))]
    failing = sorted({l.split("(")[0].split(": ")[1].strip() for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))})
    print(f"{mid} {'CAUGHT' if r.returncode else 'SURVIVED'} | {what} | {rel} | {' '.join(tail)} | by: {', '.join(failing)}", flush=True)
    shutil.rmtree(t)
