"""The scientific registry's own Relate store (Phase 7A).

Never a household store: it holds no resident identifiers and has its own schema. Measured on
relate 1.6.0 (preflight §4): a read-write open is not locked out by readers, so a registry
release is pinned by a content hash. `RegistryStore.open_release` opens read-only, recomputes the
hash and refuses a mismatch. Writes go through `write`, which runs the application-layer checks
(`model.check`), keeps every version immutable (a node id is never rewritten) and commits all or
nothing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import relate

from . import model as M

SCHEMA = "unspoken-science/1"
_TYPE = {"str": "STRING", "int": "INTEGER", "bool": "BOOLEAN"}


class RegistryError(RuntimeError):
    pass


def _ddl() -> list[str]:
    out = ["ALTER CURRENT GRAPH TYPE SET { " + ", ".join(f"(:{s})-[:{t}]->(:{d})" for t, s, d in M.RELS) + " }",
           "CREATE CONSTRAINT sci_id FOR (n:SciObject) REQUIRE n.id IS UNIQUE",
           "CREATE CONSTRAINT sci_version FOR (n:SciObject) REQUIRE (n.logical_id, n.version) IS NODE KEY"]
    for label, props in M.LABELS.items():
        for k, (kind, req) in {**M.COMMON, **props}.items():
            if req:
                out.append(f"CREATE CONSTRAINT ex_{label}_{k} FOR (n:{label}) REQUIRE n.{k} IS NOT NULL")
            if kind in _TYPE:
                out.append(f"CREATE CONSTRAINT ty_{label}_{k} FOR (n:{label}) REQUIRE n.{k} IS :: {_TYPE[kind]}")
    return out


class RegistryStore:
    """One registry store. `path=None` is an in-memory store (tests, What-if)."""

    def __init__(self, path: str | Path | None, *, read_only: bool = False) -> None:
        self.path = None if path is None else Path(path)
        self.read_only = read_only
        db = ":memory:" if path is None else str(path)
        self._c = relate.connect(database=db, read_only=True) if read_only else relate.connect(database=db)
        if not read_only:
            self._setup()

    # ------------------------------------------------------------------ schema
    def _setup(self) -> None:
        if self.meta():
            return
        if self._c.execute("MATCH (n) RETURN count(n) AS n").single()["n"]:
            raise RegistryError("store has content but no registry meta; refusing to initialise it")
        for ddl in _ddl():
            self._c.execute(ddl)
        self._c.execute("CREATE (m:RegistryMeta) SET m = $p", {"p": {"id": "meta", "schema": SCHEMA, "seq": 0}})
        self._c.flush()

    def meta(self) -> dict:
        rows = self._c.execute("MATCH (m:RegistryMeta {id: 'meta'}) RETURN properties(m) AS p").fetchall()
        return dict(rows[0]["p"]) if rows else {}

    # ------------------------------------------------------------------ reads
    def nodes(self, label: str | None = None, where: dict | None = None) -> list[dict]:
        lab = f":{label}" if label else ""
        cond = " AND ".join(f"n.{k} = $p{i}" for i, k in enumerate(where or {}))
        params = {f"p{i}": v for i, v in enumerate((where or {}).values())}
        q = f"MATCH (n:SciObject{lab})" + (f" WHERE {cond}" if cond else "") + \
            " RETURN labels(n) AS l, properties(n) AS p ORDER BY n.id"
        return [self._row(r) for r in self._c.execute(q, params).fetchall()]

    def query(self, text: str, params: dict | None = None) -> list[dict]:
        """A read-only Cypher query over the registry (Relate classifies it before it runs);
        for inspection and the judge artifact's executable queries, never for writes."""
        if self._c.classify(text, params or {}).query_type != "r":
            raise RegistryError("only read queries are accepted")
        return [dict(r) for r in self._c.execute(text, params or {}).fetchall()]

    def get(self, ids) -> dict[str, dict]:
        ids = list(ids)
        if not ids:
            return {}
        rows = self._c.execute("MATCH (n:SciObject) WHERE n.id IN $ids RETURN labels(n) AS l, properties(n) AS p",
                               {"ids": ids}).fetchall()
        return {r["p"]["id"]: self._row(r) for r in rows}

    def latest(self, logical_id: str) -> dict | None:
        rows = self.nodes(where={"logical_id": logical_id})
        return max(rows, key=lambda r: r["version"]) if rows else None

    def edges(self, ids=None, types=None, *, forward: bool = True) -> list[tuple[str, str, str]]:
        end = "a" if forward else "b"
        cond = []
        params = {}
        if ids is not None:
            cond.append(f"{end}.id IN $ids")
            params["ids"] = list(ids)
        if types is not None:
            cond.append("type(r) IN $types")
            params["types"] = list(types)
        q = "MATCH (a:SciObject)-[r]->(b:SciObject)" + (f" WHERE {' AND '.join(cond)}" if cond else "") + \
            " RETURN type(r) AS t, a.id AS s, b.id AS d ORDER BY t, s, d"
        return [(r["t"], r["s"], r["d"]) for r in self._c.execute(q, params).fetchall()]

    @staticmethod
    def _row(r) -> dict:
        labels = [x for x in r["l"] if x != "SciObject"]
        return {"label": labels[0] if labels else "SciObject", **dict(r["p"])}

    # ------------------------------------------------------------------ writes
    def write(self, nodes: list[tuple[str, dict]], edges: list[tuple[str, str, str]] = ()) -> int:
        """Create new immutable versions and edges in one transaction. Returns the new release seq."""
        if self.read_only:
            raise RegistryError("registry opened read-only")
        seq = int(self.meta()["seq"]) + 1
        problems = []
        rows = []
        for label, props in nodes:
            if label not in M.LABELS:
                problems.append(f"{label}:unknown_label")
                continue
            p = {**props, "release_seq": seq}
            problems += [f"{p.get('id')}:{x}" for x in M.check(label, p)]
            rows.append((label, {k: v for k, v in p.items() if v is not None}))
        for t, _, _ in edges:
            if t not in M.REL_TYPES:
                problems.append(f"{t}:unknown_edge")
        # SCI-A05: policy eligibility exists only with an approval naming that exact version in
        # the same write. An importer, a review or a correction can never set it.
        approvals = {p["id"] for lab, p in rows if lab == "PolicyScopeApproval" and p.get("activates_policy") is False}
        approved = {d for t, s, d in edges if t == "APPROVES_SCOPE_OF" and s in approvals}
        for lab, p in rows:
            if p.get("policy_eligible") is True and p["id"] not in approved:
                problems.append(f"{p['id']}:policy_eligible_without_scope_approval")
        if problems:
            raise RegistryError("; ".join(problems[:10]))
        existing = self.get([p["id"] for _, p in rows])
        if existing:
            raise RegistryError(f"versions are immutable; already present: {sorted(existing)[:3]}")
        c = self._c
        c.autocommit = False
        try:
            by: dict[str, list] = {}
            for label, p in rows:
                by.setdefault(label, []).append(p)
            for label, ps in by.items():
                c.execute(f"UNWIND $rows AS r CREATE (n:SciObject:{label}) SET n = r", {"rows": ps}).consume()
            et: dict[str, list] = {}
            for t, s, d in edges:
                et.setdefault(t, []).append({"s": s, "d": d})
            for t, es in et.items():
                n = c.execute("UNWIND $rows AS r MATCH (a:SciObject {id: r.s}), (b:SciObject {id: r.d}) "
                              f"CREATE (a)-[:{t}]->(b) RETURN count(*) AS n", {"rows": es}).single()["n"]
                if n != len(es):
                    raise RegistryError(f"{t}: {len(es) - n} edges had a missing endpoint")
            c.execute("MATCH (m:RegistryMeta {id: 'meta'}) SET m.seq = $s", {"s": seq}).consume()
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.autocommit = True
        return seq

    # ------------------------------------------------------------------ release pinning
    def content_hash(self) -> str:
        """SHA-256 over every node and edge, canonically ordered: the release identity."""
        h = hashlib.sha256()
        for n in sorted(self.nodes(), key=lambda x: x["id"]):
            h.update(json.dumps(n, sort_keys=True, default=str).encode())
        for e in self.edges():
            h.update(json.dumps(e).encode())
        return h.hexdigest()

    def release(self, release_id: str, manifest_path: str | Path) -> dict:
        """Pin the current content as a release and write its manifest."""
        man = {"schema": SCHEMA, "registry_release": release_id, "seq": int(self.meta()["seq"]),
               "registry_hash": self.content_hash(),
               "counts": {lab: len(self.nodes(lab)) for lab in M.LABELS}}
        Path(manifest_path).write_text(json.dumps(man, indent=2, sort_keys=True) + "\n")
        return man

    @classmethod
    def open_release(cls, path: str | Path, manifest_path: str | Path) -> "RegistryStore":
        """Read-only, and only if the content still matches the pinned hash."""
        man = json.loads(Path(manifest_path).read_text())
        st = cls(path, read_only=True)
        if st.meta().get("schema") != SCHEMA:
            st.close()
            raise RegistryError("not a scientific registry store")
        got = st.content_hash()
        if got != man["registry_hash"] or int(st.meta()["seq"]) != man["seq"]:
            st.close()
            raise RegistryError("registry content does not match its release manifest")
        st.manifest = man
        return st

    def close(self) -> None:
        self._c.close()
