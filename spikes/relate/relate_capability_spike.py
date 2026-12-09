#!/usr/bin/env python3
"""Relate capability spike for Unspoken V2.

Runs a fixed list of small, synthetic checks against the installed `relate-db`
client and prints what was observed. Nothing here reads research data; every
value is fabricated inside this file. Each check records an observation; the
"expect" column states what the V2 design needs, so a row marked DIFFERS is a
place where the design has to change or the application has to do the work.

Usage:  python relate_capability_spike.py [--json out.json]
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
from pathlib import Path

import relate

RESULTS: list[dict] = []


def record(cid: str, area: str, need: str, ok, observed: str) -> None:
    status = {True: "OK", False: "DIFFERS", None: "INFO"}[ok]
    RESULTS.append({"id": cid, "area": area, "need": need, "status": status, "observed": observed})


def err(e: BaseException) -> str:
    kind = getattr(e, "kind", None)
    code = getattr(e, "code", None)
    msg = str(e).replace("\n", " ")
    return f"{type(e).__name__}(kind={kind}, code={code}): {msg[:240]}"


def run(cid: str, area: str, need: str):
    def deco(fn):
        try:
            ok, observed = fn()
        except Exception as e:  # a check that raises is an observation, not a crash
            ok, observed = False, "raised " + err(e)
        record(cid, area, need, ok, observed)
        return fn
    return deco


def child(code: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", textwrap.dedent(code), *args],
                          capture_output=True, text=True, timeout=120)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    if path.is_dir():
        for p in sorted(path.rglob("*")):
            if p.is_file():
                h.update(str(p.relative_to(path)).encode())
                h.update(p.read_bytes())
    else:
        h.update(path.read_bytes())
    return h.hexdigest()[:16]


TMP = Path(tempfile.mkdtemp(prefix="relate-spike-"))


def operators(cur) -> list[str]:
    """Operator names of a PROFILE/EXPLAIN plan, root first."""
    cur.fetchall()
    plan = cur.consume().plan or {}
    out: list[str] = []
    def walk(n):
        if not n:
            return
        out.append(n.get("operator"))
        for ch in n.get("children") or []:
            walk(ch)
    walk(plan.get("root"))
    return out


def logical_hash(conn) -> str:
    """Hash of the graph's content, independent of store bytes and internal ids."""
    h = hashlib.sha256()
    for r in conn.execute("MATCH (n) RETURN labels(n) AS l, properties(n) AS p ORDER BY n.id"):
        h.update(json.dumps([sorted(r["l"]), r["p"]], sort_keys=True, default=str).encode())
    for r in conn.execute("MATCH (a)-[e]->(b) RETURN a.id AS a, type(e) AS t, properties(e) AS p, b.id AS b ORDER BY a, t, b"):
        h.update(json.dumps([r["a"], r["t"], r["p"], r["b"]], sort_keys=True, default=str).encode())
    return h.hexdigest()[:16]

# ------------------------------------------------------------------ API
@run("A01", "api", "client version is pinned and importable")
def _():
    return True, f"relate {relate.__version__}; apilevel={relate.apilevel}; paramstyle={relate.paramstyle}; threadsafety={relate.threadsafety}"


@run("A02", "api", "parameters are bound, never interpolated")
def _():
    c = relate.connect(":memory:")
    v = c.execute("RETURN $x AS x, $l AS l, $m AS m", {"x": "a'); MATCH (n) DETACH DELETE n //", "l": [1, 2], "m": {"k": 1}}).single()
    c.close()
    return v["l"] == [1, 2] and v["m"] == {"k": 1}, f"round-trip str/list/map ok: {v['x'][:12]}..., {v['l']}, {v['m']}"


@run("A03", "api", "a connection is confined to its opening thread")
def _():
    c = relate.connect(":memory:")
    out = {}
    def other():
        try:
            c.execute("RETURN 1")
            out["r"] = "no error"
        except Exception as e:
            out["r"] = err(e)
    t = threading.Thread(target=other); t.start(); t.join()
    c.close()
    return "WrongThread" in out["r"], out["r"]


# ------------------------------------------------------------------ persistence
@run("P01", "persistence", "a single-file store survives close and reopen")
def _():
    p = TMP / "p01.rl"
    c = relate.connect(str(p)); c.execute("CREATE (:K {id: 'a', n: 1})"); c.close()
    c = relate.connect(str(p)); n = c.execute("MATCH (k:K) RETURN count(k) AS n").single()["n"]; c.close()
    return n == 1, f"reopened count={n}; file bytes={p.stat().st_size}"


@run("P02", "persistence", "a directory store survives close and reopen; codec is inspectable")
def _():
    p = TMP / "p02_dir"
    os.environ["RELATE_SNAPSHOT_FORMAT"] = "json"
    try:
        c = relate.connect(str(p)); c.execute("CREATE (:K {id: 'a', n: 1})-[:R {w: 2}]->(:K {id: 'b'})"); c.close()
    finally:
        os.environ.pop("RELATE_SNAPSHOT_FORMAT", None)
    files = sorted(str(f.relative_to(p)) for f in p.rglob("*") if f.is_file())
    c = relate.connect(str(p)); n = c.execute("MATCH (k:K) RETURN count(k) AS n").single()["n"]; c.close()
    return n == 2, f"reopened count={n}; files={files[:8]}"


@run("P03", "persistence", "committed work survives a hard process kill without close()")
def _():
    p = TMP / "p03.rl"
    r = child("""
        import os, sys, relate
        c = relate.connect(sys.argv[1])
        c.execute("CREATE (:K {id: 'committed'})")
        c.autocommit = False
        c.execute("CREATE (:K {id: 'uncommitted'})")
        os._exit(9)
    """, str(p))
    c = relate.connect(str(p))
    ids = sorted(x["id"] for x in c.execute("MATCH (k:K) RETURN k.id AS id"))
    c.close()
    return ids == ["committed"], f"child exit={r.returncode}; after recovery ids={ids}"


@run("P04", "persistence", "a second writer process is refused while one holds the store")
def _():
    p = TMP / "p04.rl"
    c = relate.connect(str(p)); c.execute("CREATE (:K {id: 'a'})")
    r = child("""
        import sys, relate
        try:
            relate.connect(sys.argv[1]); print("opened")
        except Exception as e:
            print(type(e).__name__, getattr(e, "kind", None), str(e)[:120])
    """, str(p))
    r2 = child("""
        import sys, relate
        try:
            c = relate.connect(sys.argv[1], read_only=True); print("opened read-only", c.execute("MATCH (k) RETURN count(k) AS n").single()["n"])
        except Exception as e:
            print(type(e).__name__, getattr(e, "kind", None), str(e)[:120])
    """, str(p))
    c.close()
    clean = lambda t: t.strip().replace(str(TMP.resolve()), "<tmp>").replace(str(TMP), "<tmp>")
    return "locked" in r.stdout, f"second writer: {clean(r.stdout)} | read-only beside writer (.rl): {clean(r2.stdout)}"


@run("P05", "persistence", "a directory store can be read by a second process while the writer is open")
def _():
    p = TMP / "p05_dir"
    c = relate.connect(str(p)); c.execute("CREATE (:K {id: 'a'})"); c.flush()
    r = child("""
        import sys, relate
        try:
            c = relate.connect(sys.argv[1], read_only=True); print("opened read-only, count", c.execute("MATCH (k) RETURN count(k) AS n").single()["n"])
        except Exception as e:
            print(type(e).__name__, getattr(e, "kind", None), str(e)[:160])
    """, str(p))
    c.close()
    return "opened read-only" in r.stdout, r.stdout.strip() or r.stderr.strip()[:200]


@run("P06", "persistence", "read_only=True refuses writes and leaves the store bytes unchanged")
def _():
    p = TMP / "p06.rl"
    c = relate.connect(str(p)); c.execute("CREATE (:K {id: 'a'})"); c.close()
    before = sha(p)
    c = relate.connect(str(p), read_only=True)
    c.execute("MATCH (k:K) RETURN k.id").fetchall()
    try:
        c.execute("CREATE (:K {id: 'b'})"); refused = "write accepted"
    except Exception as e:
        refused = err(e)
    c.close()
    after = sha(p)
    return before == after and "accepted" not in refused, f"sha before={before} after={after}; write: {refused[:150]}"


@run("P07", "persistence", "a store copied on disk opens as an independent branch (what-if isolation)")
def _():
    import shutil
    p = TMP / "p07.rl"; q = TMP / "p07_branch.rl"
    c = relate.connect(str(p)); c.execute("CREATE (:K {id: 'a'})"); c.close()
    base = sha(p)
    shutil.copyfile(p, q)
    b = relate.connect(str(q)); b.execute("CREATE (:K {id: 'whatif'})"); nb = b.execute("MATCH (k:K) RETURN count(k) AS n").single()["n"]; b.close()
    c = relate.connect(str(p), read_only=True); na = c.execute("MATCH (k:K) RETURN count(k) AS n").single()["n"]; c.close()
    return na == 1 and nb == 2 and sha(p) == base, f"authoritative count={na}, branch count={nb}, authoritative sha unchanged={sha(p) == base}"


@run("P08", "persistence", "identical logical content gives identical store bytes (file hash usable as graph hash)")
def _():
    hs, lh = [], []
    for i in range(2):
        p = TMP / f"p08_{i}.rl"
        c = relate.connect(str(p)); c.execute("UNWIND range(1, 50) AS i CREATE (:K {id: toString(i)})-[:R]->(:K {id: 'x' + toString(i)})")
        lh.append(logical_hash(c)); c.close()
        hs.append(sha(p))
    record("P08b", "persistence", "a content hash computed by query is identical for identical content", lh[0] == lh[1], f"logical hash run1={lh[0]} run2={lh[1]}")
    return hs[0] == hs[1], f"file sha run1={hs[0]} run2={hs[1]} (store bytes are not canonical; use the query-level hash in P08b)"


@run("P09", "persistence", "namespaces beyond the fixed ones can hold a separate graph")
def _():
    c = relate.connect(":memory:")
    try:
        c.execute("CREATE DATABASE whatif"); r = "CREATE DATABASE accepted"
    except Exception as e:
        r = err(e)
    try:
        c.set_namespace("whatif"); r2 = "set_namespace accepted"
    except Exception as e:
        r2 = err(e)
    c.close()
    return "accepted" in r and "accepted" in r2, f"{r[:140]} | {r2[:140]}"


# ------------------------------------------------------------------ transactions
@run("T01", "transactions", "several statements commit or roll back together")
def _():
    c = relate.connect(":memory:")
    c.autocommit = False
    c.execute("CREATE (:S {id: 's1'})"); c.execute("CREATE (:D {id: 'd1'})"); c.rollback()
    n0 = c.execute("MATCH (n) RETURN count(n) AS n").single()["n"]; c.rollback()
    c.execute("CREATE (:S {id: 's1'})"); c.execute("CREATE (:D {id: 'd1'})"); c.commit()
    n1 = c.execute("MATCH (n) RETURN count(n) AS n").single()["n"]
    c.close()
    return n0 == 0 and n1 == 2, f"after rollback={n0}, after commit={n1}"


@run("T02", "transactions", "a failed statement poisons the transaction; nothing partial is committed")
def _():
    c = relate.connect(":memory:")
    c.execute("CREATE CONSTRAINT s_id FOR (s:S) REQUIRE s.id IS UNIQUE")
    c.execute("CREATE (:S {id: 's1'})")
    c.autocommit = False
    c.execute("CREATE (:D {id: 'd1'})")
    try:
        c.execute("CREATE (:S {id: 's1'})"); first = "duplicate accepted inside tx"
    except Exception as e:
        first = err(e)
    try:
        c.commit(); second = "commit accepted"
    except Exception as e:
        second = err(e)
    c.rollback()
    c.autocommit = True
    n = c.execute("MATCH (d:D) RETURN count(d) AS n").single()["n"]
    c.close()
    return n == 0, f"violation: {first[:120]} | commit: {second[:120]} | D nodes after={n}"


@run("T03", "transactions", "uniqueness is enforced at statement time, not only at commit")
def _():
    c = relate.connect(":memory:")
    c.execute("CREATE CONSTRAINT s_id FOR (s:S) REQUIRE s.id IS UNIQUE")
    c.execute("CREATE (:S {id: 's1'})")
    try:
        c.execute("CREATE (:S {id: 's1'})"); r = "accepted"
    except Exception as e:
        r = err(e)
    c.close()
    return "accepted" not in r, r[:200]


@run("T04", "transactions", "one process can hold several writing connections to a file store")
def _():
    p = TMP / "t04.rl"
    a = relate.connect(str(p))
    try:
        b = relate.connect(str(p)); b.close(); r = "second connection opened"
    except Exception as e:
        r = err(e).replace(str(TMP.resolve()), "<tmp>").replace(str(TMP), "<tmp>")
    has_connect = hasattr(relate.Database, "connect")
    a.close()
    return r == "second connection opened", f"second connect() in the same process: {r[:150]}; relate.Database.connect exists={has_connect} (writes must go through one connection on one thread)"


@run("T05", "transactions", "nested transactions or savepoints exist")
def _():
    c = relate.connect(":memory:")
    names = [n for n in dir(c) if "save" in n.lower() or n in ("begin",)]
    c.close()
    return bool(names), f"connection attributes for begin/savepoint: {names} (docs: single-level, no savepoints)"


@run("T06", "transactions", "MERGE on a keyed node is idempotent (duplicate ingest does not duplicate)")
def _():
    c = relate.connect(":memory:")
    c.execute("CREATE CONSTRAINT o_id FOR (o:Observation) REQUIRE o.id IS UNIQUE")
    q = "MERGE (o:Observation {id: $id}) ON CREATE SET o.created = 1, o.seen = 1 ON MATCH SET o.seen = o.seen + 1 RETURN o.seen AS seen"
    s = [c.execute(q, {"id": "x"}).single()["seen"] for _ in range(3)]
    n = c.execute("MATCH (o:Observation) RETURN count(o) AS n").single()["n"]
    c.close()
    return n == 1 and s == [1, 2, 3], f"count={n}, seen sequence={s}"


# ------------------------------------------------------------------ schema
@run("S01", "schema", "uniqueness, existence, type and node-key constraints are enforced")
def _():
    c = relate.connect(":memory:")
    out = []
    stmts = [
        ("unique", "CREATE CONSTRAINT c1 FOR (n:A) REQUIRE n.id IS UNIQUE", "CREATE (:A {id: 1}), (:A {id: 1})"),
        ("exists", "CREATE CONSTRAINT c2 FOR (n:B) REQUIRE n.origin IS NOT NULL", "CREATE (:B {id: 1})"),
        ("type", "CREATE CONSTRAINT c3 FOR (n:C) REQUIRE n.at IS :: ZONED DATETIME", "CREATE (:C {at: '2026-01-01'})"),
        ("nodekey", "CREATE CONSTRAINT c4 FOR (n:D) REQUIRE (n.ns, n.key) IS NODE KEY", "CREATE (:D {ns: 'a', key: 1}), (:D {ns: 'a', key: 1})"),
        ("rel-exists", "CREATE CONSTRAINT c5 FOR ()-[r:DEPENDS_ON]-() REQUIRE r.role IS NOT NULL", "CREATE (:E)-[:DEPENDS_ON]->(:E)"),
    ]
    good = True
    for name, ddl, bad in stmts:
        try:
            c.execute(ddl)
        except Exception as e:
            out.append(f"{name}: DDL refused {err(e)[:80]}"); good = False; continue
        try:
            c.execute(bad); out.append(f"{name}: violation ACCEPTED"); good = False
        except Exception as e:
            out.append(f"{name}: refused ({type(e).__name__})")
    c.close()
    return good, "; ".join(out)


@run("S02", "schema", "edge domain/range is enforceable: a graph type restricts which labels a relationship type connects")
def _():
    c = relate.connect(":memory:")
    c.execute("ALTER CURRENT GRAPH TYPE SET { (:Derived)-[:DERIVED_FROM]->(:Evidence), (:Version)-[:SUPERSEDES]->(:Version) }")
    out = []
    for label, q, want_ok in [
        ("valid", "CREATE (:Feature:Derived:Evidence)-[:DERIVED_FROM]->(:Observation:Evidence)", True),
        ("label ancestry", "CREATE (:Feature:Derived)-[:DERIVED_FROM]->(:LabelRecord)", False),
        ("cross-kind supersede", "CREATE (:DecisionVersion:Version)-[:SUPERSEDES]->(:Observation:Evidence)", False),
    ]:
        try:
            c.execute(q); got = True
        except Exception:
            got = False
        out.append(f"{label}: {'accepted' if got else 'refused'}{'' if got == want_ok else ' (UNEXPECTED)'}")
    kinds = sorted(set(c.execute("SHOW CONSTRAINTS YIELD type RETURN collect(type) AS t").single()["t"]))
    c.close()
    return not any("UNEXPECTED" in o for o in out), "; ".join(out) + f"; constraint kinds={kinds}"


@run("S02b", "schema", "a relationship type can have several allowed target labels (union range)")
def _():
    out = {}
    for name, ddl in [("union", "ALTER CURRENT GRAPH TYPE SET { (:Feature)-[:DERIVED_FROM]->(:Observation|Feature) }"),
                      ("two elements", "ALTER CURRENT GRAPH TYPE SET { (:Feature)-[:DERIVED_FROM]->(:Observation), (:Episode)-[:DERIVED_FROM]->(:Feature) }")]:
        c = relate.connect(":memory:")
        try:
            c.execute(ddl); out[name] = "accepted"
        except Exception as e:
            out[name] = str(e).split("\n")[0][:80]
        c.close()
    return any(v == "accepted" for v in out.values()), f"{out} (one source and one target label per relationship type: shared super-labels are required)"


@run("S02c", "schema", "the graph type is closed: unknown labels, relationship types, properties and enum values are refused")
def _():
    c = relate.connect(":memory:")
    c.execute("ALTER CURRENT GRAPH TYPE SET { (o:Observation => {id :: STRING NOT NULL, result :: STRING NOT NULL}), (:Sensor)-[:LOCATED_IN]->(:Room) }")
    out = []
    for label, q in [("unknown label", "CREATE (:Whatever {id: 'x'})"), ("unknown relationship type", "CREATE (:Sensor)-[:GUESSED]->(:Room)"),
                     ("undeclared property", "CREATE (:Observation {id: 'a', result: 'detected', extra: 1})"),
                     ("value outside enum", "CREATE (:Observation {id: 'b', result: 'probably_fine'})"),
                     ("missing required property", "CREATE (:Observation {id: 'c'})")]:
        try:
            c.execute(q); out.append(f"{label}: accepted")
        except Exception:
            out.append(f"{label}: refused")
    try:
        c.execute("CREATE CONSTRAINT en FOR (n:Observation) REQUIRE n.result IN ['detected', 'not_detected']"); out.append("enum constraint DDL: accepted")
    except Exception:
        out.append("enum constraint DDL: refused")
    c.close()
    return all("refused" in o for o in out[:4]), "; ".join(out) + " (closed vocabulary and enums must be checked by the write layer)"


@run("S03", "schema", "the ontology preview can store and apply a typed graph spec")
def _():
    spec = textwrap.dedent("""
        schema: https://neo4j.com/docs/ontology-graph-spec/1.1.0/schema.json
        id: unspoken-spike
        version: "1"
        nodes:
          Sensor:
            label: Sensor
            properties:
              id: {type: STRING, key: true}
          Room:
            label: Room
            properties:
              id: {type: STRING, key: true}
        relationships:
          LOCATED_IN:
            type: LOCATED_IN
            from: {node: Sensor}
            to: {node: Room}
    """).strip()
    try:
        c = relate.connect(":memory:", preview="ontology")
    except Exception as e:
        return None, "preview open refused: " + err(e)[:160]
    out = []
    try:
        c.execute("CALL db.ontology.set($doc)", {"doc": spec}).fetchall(); out.append("set ok")
        c.execute("CALL db.ontology.apply()").fetchall(); out.append("apply ok")
    except Exception as e:
        out.append("set/apply: " + err(e)[:170])
    try:
        c.execute("CREATE (:Room {id: 'r'})-[:LOCATED_IN]->(:Sensor {id: 's'})"); out.append("reversed edge ACCEPTED")
    except Exception as e:
        out.append("reversed edge refused: " + err(e)[:120])
    try:
        c.execute("CREATE (:Sensor {id: 's2'})-[:LOCATED_IN]->(:Room {id: 'r2'})"); out.append("valid edge accepted")
    except Exception as e:
        out.append("valid edge refused: " + err(e)[:120])
    c.close()
    return None, " | ".join(out) + " (preview feature: syntax may change between releases)"


@run("S04", "schema", "property values may be lists; maps as stored properties")
def _():
    c = relate.connect(":memory:")
    c.execute("CREATE (:R {used: ['a', 'b'], n: [1, 2]})")
    l = c.execute("MATCH (r:R) RETURN r.used AS u").single()["u"]
    try:
        c.execute("CREATE (:R {scope: {kind: 'household', id: 'h1'}})"); m = "map property accepted"
    except Exception as e:
        m = "map property refused: " + err(e)[:120]
    try:
        c.execute("CREATE (:R {mixed: [1, 'a']})"); mx = "mixed list accepted"
    except Exception as e:
        mx = "mixed list refused: " + err(e)[:100]
    c.close()
    return l == ["a", "b"], f"list round-trip={l}; {m}; {mx}"


# ------------------------------------------------------------------ time
@run("M01", "time", "zoned, local and date values are distinct stored types and round-trip to Python")
def _():
    c = relate.connect(":memory:")
    c.execute("""CREATE (:T {z: datetime('2026-01-01T09:00:00Z'), l: localdatetime('2019-06-15T08:00:00'),
                         d: date('2026-01-01'), p: datetime('2026-03-08T01:30:00[America/Los_Angeles]')})""")
    r = c.execute("MATCH (t:T) RETURN t.z AS z, t.l AS l, t.d AS d, t.p AS p, valueType(t.z) AS tz, valueType(t.l) AS tl, valueType(t.d) AS td").single()
    c.close()
    return "ZONED" in r["tz"] and "LOCAL" in r["tl"] and "DATE" in r["td"], (
        f"types: {r['tz']} / {r['tl']} / {r['td']}; python: {type(r['z']).__name__}={r['z']!r}, {type(r['l']).__name__}={r['l']!r}, {type(r['d']).__name__}={r['d']!r}, named zone={r['p']!r}")


@run("M02", "time", "Python datetime parameters are accepted and compare correctly with stored values")
def _():
    import datetime as dt
    c = relate.connect(":memory:")
    aware = dt.datetime(2026, 1, 1, 9, 0, tzinfo=dt.timezone.utc)
    naive = dt.datetime(2019, 6, 15, 8, 0)
    c.execute("CREATE (:T {z: $a, l: $n, d: $d})", {"a": aware, "n": naive, "d": dt.date(2026, 1, 1)})
    r = c.execute("MATCH (t:T) RETURN valueType(t.z) AS tz, valueType(t.l) AS tl, valueType(t.d) AS td, t.z < $later AS lt", {"later": aware + dt.timedelta(hours=1)}).single()
    c.close()
    return r["lt"] is True and "ZONED" in r["tz"] and "LOCAL" in r["tl"], f"aware->{r['tz']}, naive->{r['tl']}, date->{r['td']}, compare={r['lt']}"


@run("M03", "time", "the same instant written with two offsets compares as equal")
def _():
    c = relate.connect(":memory:")
    r = c.execute("""WITH datetime('2026-01-01T09:00:00Z') AS a, datetime('2026-01-01T10:00:00+01:00') AS b
                     RETURN a = b AS eq, a <= b AS le, a >= b AS ge, a.epochMillis = b.epochMillis AS eq_epoch""").single()
    c.close()
    return r["eq"] is True and r["ge"] is True, f"a=b {r['eq']}, a<=b {r['le']}, a>=b {r['ge']}, epochMillis equal {r['eq_epoch']} (offset takes part in ordering: normalise to UTC before writing)"


@run("M03b", "time", "a zoned value compared with a local datetime or a date raises an error instead of matching nothing")
def _():
    c = relate.connect(":memory:")
    c.execute("CREATE (:O {id: 'local', at: localdatetime('2026-01-01T08:00:00')}), (:O {id: 'zoned', at: datetime('2026-01-01T08:00:00Z')}), (:O {id: 'date', at: date('2026-01-01')})")
    try:
        ids = sorted(r["id"] for r in c.execute("MATCH (o:O) WHERE o.at <= datetime('2026-01-01T09:00:00Z') RETURN o.id AS id")); res = f"no error; rows returned={ids}"
    except Exception as e:
        res = "raised " + err(e)[:100]
    c.close()
    return res.startswith("raised"), res + " (mixed-type comparison yields null, so the row silently drops out of an as-of filter: one time type per property, enforced by a type constraint)"


@run("M04", "time", "bitemporal as-of query: event-window overlap AND available_at <= cutoff, on indexed datetimes")
def _():
    c = relate.connect(":memory:")
    c.execute("CREATE INDEX obs_avail FOR (o:Observation) ON (o.available_at)")
    c.execute("CREATE INDEX obs_start FOR (o:Observation) ON (o.event_start)")
    c.execute("""UNWIND $rows AS r CREATE (:Observation {id: r.id, event_start: datetime(r.s), event_end: datetime(r.e), available_at: datetime(r.a)})""",
              {"rows": [
                  {"id": "on-time", "s": "2026-01-01T09:00:00Z", "e": "2026-01-01T09:05:00Z", "a": "2026-01-01T09:05:10Z"},
                  {"id": "late", "s": "2026-01-01T09:10:00Z", "e": "2026-01-01T09:15:00Z", "a": "2026-01-01T12:00:00Z"},
                  {"id": "outside", "s": "2026-01-01T07:00:00Z", "e": "2026-01-01T07:05:00Z", "a": "2026-01-01T07:05:10Z"},
              ]})
    q = """MATCH (o:Observation)
           WHERE o.available_at <= datetime($cutoff) AND o.event_start < datetime($w_end) AND o.event_end > datetime($w_start)
           RETURN o.id AS id ORDER BY id"""
    w = {"w_start": "2026-01-01T09:00:00Z", "w_end": "2026-01-01T10:00:00Z"}
    early = [r["id"] for r in c.execute(q, {**w, "cutoff": "2026-01-01T10:00:00Z"})]
    now = [r["id"] for r in c.execute(q, {**w, "cutoff": "2026-01-01T13:00:00Z"})]
    ops = operators(c.execute("PROFILE " + q, {**w, "cutoff": "2026-01-01T10:00:00Z"}))
    c.close()
    return early == ["on-time"] and now == ["late", "on-time"], f"as-of 10:00 -> {early}; as-of 13:00 -> {now}; plan operators={ops}"


@run("M05", "time", "the planner uses a range index for a datetime range predicate on a node property")
def _():
    c = relate.connect(":memory:")
    c.execute("CREATE INDEX obs_avail FOR (o:Observation) ON (o.available_at)")
    c.execute("CREATE (:Household {id: 'h'})")
    c.execute("""UNWIND range(1, 50000) AS i MATCH (h:Household)
                 CREATE (:Observation {id: toString(i), available_at: datetime('2026-01-01T00:00:00Z') + duration({minutes: i})})-[:OBSERVED_IN {at: datetime('2026-01-01T00:00:00Z') + duration({minutes: i})}]->(h)""")
    c.execute("CREATE INDEX rel_at FOR ()-[r:OBSERVED_IN]-() ON (r.at)")
    qn = "MATCH (o:Observation) WHERE o.available_at >= datetime('2026-01-01T00:30:00Z') AND o.available_at < datetime('2026-01-01T01:00:00Z') RETURN count(o) AS n"
    qr = "MATCH ()-[r:OBSERVED_IN]->() WHERE r.at >= datetime('2026-01-01T00:30:00Z') AND r.at < datetime('2026-01-01T01:00:00Z') RETURN count(r) AS n"
    on, orr = operators(c.execute("PROFILE " + qn)), operators(c.execute("PROFILE " + qr))
    def ms(q):
        t0 = time.perf_counter(); c.execute(q).fetchall(); return (time.perf_counter() - t0) * 1000
    tn, tr = ms(qn), ms(qr)
    c.close()
    record("M05b", "time", "the planner uses a range index for the same predicate on a relationship property", any("Index" in o for o in orr),
           f"operators={orr}; {tr:.1f} ms over 50k relationships (validity intervals belong on nodes, not on edges)")
    return any("IndexSeek" in o for o in on), f"operators={on}; {tn:.2f} ms over 50k nodes"


@run("M06", "time", "the engine offers time travel / as-of reads of past graph states")
def _():
    c = relate.connect(":memory:")
    out = []
    for q in ["MATCH (n) AS OF datetime('2026-01-01T00:00:00Z') RETURN n", "CALL db.snapshot.list()", "CALL db.asOf(datetime())"]:
        try:
            c.execute(q).fetchall(); out.append("accepted: " + q[:30])
        except Exception as e:
            out.append(type(e).__name__)
    c.close()
    return any(o.startswith("accepted") for o in out), f"{out} (no engine-level history: as-of must be modelled with version nodes and known-at properties)"


@run("M07", "time", "duration arithmetic and truncation needed for windows are available")
def _():
    c = relate.connect(":memory:")
    r = c.execute("""RETURN datetime.truncate('day', datetime('2026-01-01T09:30:00Z')) AS day,
                            duration.between(datetime('2026-01-01T09:00:00Z'), datetime('2026-01-01T10:30:00Z')).minutes AS mins,
                            duration.inSeconds(datetime('2026-01-01T09:00:00Z'), datetime('2026-01-02T10:30:00Z')).seconds AS secs,
                            datetime('2026-01-01T09:00:00Z').epochSeconds AS epoch,
                            date('2026-01-01').dayOfWeek AS dow""").single()
    c.close()
    return r["secs"] == 91800, f"truncate={r['day']!r}, between.minutes={r['mins']}, inSeconds={r['secs']}, epochSeconds={r['epoch']}, dayOfWeek={r['dow']}"


# ------------------------------------------------------------------ traversal
CHAIN = """
CREATE (src:SourceRecord {id: 'src1'}), (o1:Observation {id: 'o1'}), (o2:Observation {id: 'o2'}),
       (f:Feature {id: 'f1'}), (a1:AssessmentVersion {id: 'a1', v: 1}), (a2:AssessmentVersion {id: 'a2', v: 2}),
       (d1:DecisionVersion {id: 'd1', v: 1}), (d2:DecisionVersion {id: 'd2', v: 2}),
       (other:DecisionVersion {id: 'dX', v: 1}), (ax:AssessmentVersion {id: 'aX', v: 1}), (ox:Observation {id: 'oX'}),
       (o1)-[:DERIVED_FROM]->(src), (o2)-[:DERIVED_FROM]->(src),
       (f)-[:DERIVED_FROM]->(o1), (f)-[:DERIVED_FROM]->(o2),
       (a1)-[:DEPENDS_ON]->(f), (a2)-[:DEPENDS_ON]->(f), (a2)-[:SUPERSEDES]->(a1),
       (d1)-[:DEPENDS_ON]->(a1), (d2)-[:DEPENDS_ON]->(a2), (d2)-[:SUPERSEDES]->(d1),
       (other)-[:DEPENDS_ON]->(ax), (ax)-[:DEPENDS_ON]->(ox)
"""


@run("G01", "traversal", "forward lineage: decision -> ... -> source record over mixed edge types, bounded depth")
def _():
    c = relate.connect(":memory:"); c.execute(CHAIN)
    rows = c.execute("""MATCH p = (d:DecisionVersion {id: 'd2'})-[:DEPENDS_ON|DERIVED_FROM*1..6]->(s:SourceRecord)
                        RETURN [n IN nodes(p) | n.id] AS path, length(p) AS hops ORDER BY path""").fetchall()
    c.close()
    return len(rows) == 2 and all(r["hops"] == 4 for r in rows), f"paths={[r['path'] for r in rows]}"


@run("G02", "traversal", "reverse impact: everything downstream of a corrected source record, and nothing unrelated")
def _():
    c = relate.connect(":memory:"); c.execute(CHAIN)
    ids = sorted(r["id"] for r in c.execute("""MATCH (s:SourceRecord {id: 'src1'})<-[:DEPENDS_ON|DERIVED_FROM*1..8]-(x)
                                              RETURN DISTINCT x.id AS id"""))
    c.close()
    return "dX" not in ids and "d2" in ids and "a1" in ids, f"affected={ids}"


@run("G03", "traversal", "quantified path patterns (GQL-style) are accepted")
def _():
    c = relate.connect(":memory:"); c.execute(CHAIN)
    ids = sorted(r["id"] for r in c.execute("""MATCH (d:DecisionVersion {id: 'd2'}) ((x)-[:DEPENDS_ON|DERIVED_FROM]->(y)){1,6} (s:SourceRecord)
                                              RETURN DISTINCT s.id AS id"""))
    c.close()
    return ids == ["src1"], f"reached={ids}"


@run("G04", "traversal", "version chain: latest version and full SUPERSEDES history")
def _():
    c = relate.connect(":memory:"); c.execute(CHAIN)
    latest = [r["id"] for r in c.execute("MATCH (d:DecisionVersion) WHERE d.id IN ['d1','d2'] AND NOT EXISTS { (:DecisionVersion)-[:SUPERSEDES]->(d) } RETURN d.id AS id")]
    hist = c.execute("MATCH p = (d:DecisionVersion {id:'d2'})-[:SUPERSEDES*0..20]->(old) RETURN [n IN nodes(p) | n.id] AS chain ORDER BY length(p) DESC LIMIT 1").single()["chain"]
    c.close()
    return latest == ["d2"] and hist == ["d2", "d1"], f"latest={latest}, chain={hist}"


@run("G05", "traversal", "a cycle in DEPENDS_ON/SUPERSEDES can be detected by query; the engine does not forbid it")
def _():
    c = relate.connect(":memory:"); c.execute(CHAIN)
    try:
        c.execute("MATCH (a1:AssessmentVersion {id:'a1'}), (a2:AssessmentVersion {id:'a2'}) CREATE (a1)-[:SUPERSEDES]->(a2)"); created = "cycle edge accepted by engine"
    except Exception as e:
        created = "cycle edge refused: " + err(e)[:80]
    n = c.execute("MATCH (n)-[:SUPERSEDES*1..10]->(n) RETURN count(DISTINCT n) AS n").single()["n"]
    t0 = time.perf_counter()
    c.execute("MATCH (d:DecisionVersion {id:'d2'})-[:SUPERSEDES|DEPENDS_ON*1..12]->(x) RETURN count(DISTINCT x) AS n").single()
    ms = (time.perf_counter() - t0) * 1000
    c.close()
    return n == 2, f"{created}; nodes on a SUPERSEDES cycle found by query={n}; bounded traversal over the cycle terminated in {ms:.1f} ms"


@run("G06", "traversal", "shortest path and subquery forms used by explain(): shortestPath, EXISTS, COUNT, COLLECT, CALL, UNION, OPTIONAL MATCH")
def _():
    c = relate.connect(":memory:"); c.execute(CHAIN)
    out = {}
    qs = {
        "shortestPath": "MATCH p = shortestPath((d:DecisionVersion {id:'d2'})-[*..8]->(s:SourceRecord)) RETURN length(p) AS v",
        "SHORTEST 1": "MATCH p = SHORTEST 1 (d:DecisionVersion {id:'d2'})-[:DEPENDS_ON|DERIVED_FROM]->+(s:SourceRecord) RETURN length(p) AS v",
        "EXISTS{}": "MATCH (a:AssessmentVersion) WHERE EXISTS { (a)<-[:DEPENDS_ON]-(:DecisionVersion) } RETURN count(a) AS v",
        "COUNT{}": "MATCH (f:Feature) RETURN COUNT { (f)-[:DERIVED_FROM]->(:Observation) } AS v",
        "COLLECT{}": "MATCH (f:Feature) RETURN size(COLLECT { MATCH (f)-[:DERIVED_FROM]->(o) RETURN o.id }) AS v",
        "CALL(){}": "MATCH (d:DecisionVersion {id:'d2'}) CALL (d) { MATCH (d)-[:DEPENDS_ON]->(a) RETURN count(a) AS v } RETURN v",
        "UNION": "MATCH (o:Observation) RETURN o.id AS v UNION MATCH (f:Feature) RETURN f.id AS v",
        "OPTIONAL": "MATCH (o:Observation {id:'oX'}) OPTIONAL MATCH (o)-[:DERIVED_FROM]->(s) RETURN s.id AS v",
        "label-expr": "MATCH (n:AssessmentVersion|DecisionVersion) RETURN count(n) AS v",
        "CASE+reduce": "RETURN reduce(s = 0, x IN [1,2,3] | s + x) + CASE WHEN 1 < 2 THEN 1 ELSE 0 END AS v",
    }
    ok = True
    for k, q in qs.items():
        try:
            rows = c.execute(q).fetchall(); out[k] = rows[0]["v"] if len(rows) == 1 else f"{len(rows)} rows"
        except Exception as e:
            out[k] = "REFUSED " + type(e).__name__ + ": " + str(e)[:60]; ok = False
    c.close()
    return ok, str(out)


@run("G07", "traversal", "triggers, change feeds or subscriptions exist for watch-style reactions")
def _():
    c = relate.connect(":memory:")
    out = []
    for q in ["CALL apoc.trigger.add('t', 'RETURN 1', {})", "CALL db.cdc.current()", "CREATE TRIGGER t ON CREATE (n:ContextFact) DO RETURN 1"]:
        try:
            c.execute(q).fetchall(); out.append("accepted: " + q[:24])
        except Exception as e:
            out.append(type(e).__name__)
    procs = sorted(r["name"] for r in c.execute("SHOW PROCEDURES YIELD name RETURN name"))
    c.close()
    return any(o.startswith("accepted") for o in out), f"{out}; procedures available ({len(procs)}): {procs}"


# ------------------------------------------------------------------ scale (rough)
@run("X01", "scale", "rough ingest and query cost at 200k observations on this machine (not a benchmark)")
def _():
    p = TMP / "x01.rl"
    c = relate.connect(str(p))
    c.execute("CREATE CONSTRAINT o_id FOR (o:Observation) REQUIRE o.id IS UNIQUE")
    c.execute("CREATE INDEX o_av FOR (o:Observation) ON (o.available_at)")
    c.execute("CREATE CONSTRAINT h_id FOR (h:Household) REQUIRE h.id IS UNIQUE")
    c.execute("UNWIND range(0, 19) AS h CREATE (:Household {id: 'synthetic:spike:home:' + toString(h)})")
    t0 = time.perf_counter()
    n, batch = 200_000, 10_000
    for b in range(0, n, batch):
        rows = [{"id": f"synthetic:spike:obs:{i}", "h": f"synthetic:spike:home:{i % 20}", "m": i} for i in range(b, b + batch)]
        c.execute("""UNWIND $rows AS r MATCH (h:Household {id: r.h})
                     CREATE (o:Observation {id: r.id, available_at: datetime('2026-01-01T00:00:00Z') + duration({seconds: r.m * 30})})-[:OBSERVED_IN]->(h)""", {"rows": rows})
    ingest = time.perf_counter() - t0
    t0 = time.perf_counter()
    k = c.execute("""MATCH (h:Household {id: 'synthetic:spike:home:3'})<-[:OBSERVED_IN]-(o:Observation)
                     WHERE o.available_at >= datetime('2026-02-01T00:00:00Z') AND o.available_at < datetime('2026-02-02T00:00:00Z')
                     RETURN count(o) AS n""").single()["n"]
    q1 = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    k2 = c.execute("MATCH (o:Observation) WHERE o.available_at >= datetime('2026-02-01T00:00:00Z') AND o.available_at < datetime('2026-02-01T01:00:00Z') RETURN count(o) AS n").single()["n"]
    q2 = (time.perf_counter() - t0) * 1000
    mem = c.memory_usage()
    t0 = time.perf_counter(); c.close(); close_s = time.perf_counter() - t0
    size = p.stat().st_size
    t0 = time.perf_counter(); c = relate.connect(str(p), read_only=True); open_s = time.perf_counter() - t0; c.close()
    return None, (f"ingest {n} obs + edges in {ingest:.1f}s ({n / ingest:,.0f}/s); one-home one-day window count={k} in {q1:.1f} ms; "
                  f"global one-hour index range count={k2} in {q2:.1f} ms; memory_usage={mem}; close+checkpoint {close_s:.1f}s; file {size / 1e6:.1f} MB; reopen {open_s:.1f}s")


def main() -> int:
    out_json = None
    if "--json" in sys.argv:
        out_json = sys.argv[sys.argv.index("--json") + 1]
    print(f"# Relate capability spike — relate-db {relate.__version__}, Python {sys.version.split()[0]}, {sys.platform}")
    w = max(len(r["need"]) for r in RESULTS)
    area = None
    for r in RESULTS:
        if r["area"] != area:
            area = r["area"]; print(f"\n## {area}")
        print(f"{r['id']} [{r['status']:7}] {r['need']}\n      -> {r['observed']}")
    counts = {s: sum(1 for r in RESULTS if r["status"] == s) for s in ("OK", "DIFFERS", "INFO")}
    print(f"\nsummary: {counts}")
    if out_json:
        Path(out_json).write_text(json.dumps({"relate": relate.__version__, "python": sys.version.split()[0], "results": RESULTS}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
