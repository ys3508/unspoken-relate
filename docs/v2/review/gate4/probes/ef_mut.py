import shutil, subprocess, pathlib, sys
SRC = pathlib.Path("/tmp/unsp-audit/g4"); W = pathlib.Path("/tmp/unsp-audit/g4p/efmut"); PY = "/tmp/unsp-audit/py3.14/bin/python"
F = "src/unspoken/trace/lineage.py"
MUT = {
 "EFM1 evidence channel shared treated as context-only": ('        shared_src = bool(pair.get("shared_direct_channels") or pair.get("shared_direct_devices")\n                          or pair.get("shared_evidence_channels") or pair.get("shared_evidence_devices"))',
                                                           '        shared_src = bool(pair.get("shared_direct_channels") or pair.get("shared_direct_devices"))'),
 "EFM2 coverage counted as evidence-bearing": ('chan([i for r, v in by_role.items() if r != "coverage" for i in v])', 'chan([i for r, v in by_role.items() for i in v])'),
 "EFM3 coverage-basis pair reported as no_known_overlap": ('        return "shared_coverage_basis"        # the shared channel/device enters only through coverage', '        return "no_known_overlap"'),
}
for name, (old, new) in MUT.items():
    t = W / name.split()[0]
    if t.exists(): shutil.rmtree(t)
    shutil.copytree(SRC, t, ignore=shutil.ignore_patterns(".git", "*.rl", "__pycache__", "node_modules"))
    f = t / F; s = f.read_text(); assert s.count(old) == 1, name; f.write_text(s.replace(old, new))
    env = {"PYTHONPATH": str(t / "src"), "UNSPOKEN_TEST_STORE": "memory", "PATH": "/usr/bin:/bin", "ROOT": str(t)}
    chk = subprocess.run([PY, "-c", "import unspoken.trace.lineage as m; print(m.__file__)"], cwd=t / "tests/v2", env=env, capture_output=True, text=True).stdout.strip()
    assert chk.startswith(str(t)), (name, chk)
    r = subprocess.run([PY, "-m", "unittest", "test_ef001_source_overlap"], cwd=t / "tests/v2", env=env, capture_output=True, text=True, timeout=900)
    dev = [l for l in r.stderr.splitlines() if l.startswith(("Ran", "OK", "FAILED"))]
    p = subprocess.run([PY, "/tmp/unsp-audit/g4p/ef001.py"], cwd=t / "tests/v2", env=env, capture_output=True, text=True, timeout=900).stdout
    mine = [l.split(" => ")[1][:60] for l in p.splitlines() if l.startswith(("C2 ", "C3 ", "C7 verification over a"))]
    print(f"{name}: developer tests {' '.join(dev)} | my C2/C3/C7: {mine}", flush=True)
    shutil.rmtree(t)
