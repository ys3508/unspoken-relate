"""Independent check of the Phase 7 judge archive (stdlib + relate-db 1.6.0).

    python -I verify_judge_archive.py <archive.tar.gz> <SHA256SUMS> <empty-extract-dir>

1. archive SHA-256 equals its line in SHA256SUMS;
2. every tar entry has neutral ownership (uid 0, gid 0, root/root) and a relative path;
3. extracts, then every extracted file matches its line in SHA256SUMS;
4. reopens both Relate stores read-only and re-executes the 9 queries in queries.json,
   comparing rows with the recorded rows.
"""
import hashlib, json, pathlib, sys, tarfile

arc, sums, out = map(pathlib.Path, sys.argv[1:4])
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
want = {}
for line in sums.read_text().splitlines():
    h, name = line.split(None, 1)
    want[name.strip().lstrip("./") if name.strip() != arc.name else arc.name] = h
ok = sha(arc) == want[arc.name]
print("1 archive sha256", "MATCH" if ok else "MISMATCH", sha(arc))
with tarfile.open(arc) as t:
    members = t.getmembers()
    bad = [m.name for m in members if (m.uid, m.gid, m.uname, m.gname) != (0, 0, "root", "root")
           or m.name.startswith("/") or ".." in pathlib.PurePosixPath(m.name).parts]
    print("2 entries", len(members), "non-neutral or unsafe:", bad or "none")
    if any(out.iterdir()):
        sys.exit("extract dir must be empty")
    t.extractall(out, filter="data")
files = {p.relative_to(out).as_posix(): sha(p) for p in out.rglob("*") if p.is_file()}
diff = sorted(n for n in set(files) | {k for k in want if k != arc.name} if files.get(n) != want.get(n))
print("3 extracted files", len(files), "checksum differences:", diff or "none")
import relate
q = json.loads((out / "queries.json").read_text())["queries"]
dbs = {"household": out / "stores/household.rl", "registry": out / "stores/registry.rl"}
same = 0
for e in q:
    c = relate.connect(database=str(dbs[e["store"]]), read_only=True)
    try:
        rows = [dict(r) if not isinstance(r, dict) else r for r in c.execute(e["query"], e["params"]).fetchall()]
    finally:
        c.close()
    eq = json.dumps(rows, sort_keys=True, default=str) == json.dumps(e["rows"], sort_keys=True, default=str)
    same += eq
    print("4", e["store"], e["key"], len(rows), "rows", "IDENTICAL" if eq else "DIFFERENT")
print(f"queries identical: {same}/{len(q)}")
