"""Relate backend (relate-db 1.6.0): the authoritative product store.

DDL is generated from the schema registry. Order matters: `ALTER CURRENT GRAPH TYPE SET`
replaces the whole graph type and silently drops constraints created before it, so the
relationship contracts are set first, the property constraints after, and `setup` then checks
that every expected constraint is really there. The same check runs on every open.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import relate

from . import schema as S

OP_LABELS = ("StoreMeta", "ChangeEvent", "PrivacyMark")
_CYPHER_OP = {"=": "=", "<=": "<=", "<": "<", ">=": ">=", ">": ">", "in": "IN"}


def expected_constraints() -> dict[str, str]:
    """name -> DDL for every property constraint the registry implies."""
    out = {"node_id": "CREATE CONSTRAINT node_id FOR (n:Node) REQUIRE n.id IS UNIQUE",
           "op_id": "CREATE CONSTRAINT op_id FOR (n:Op) REQUIRE n.id IS UNIQUE",
           "version_key": "CREATE CONSTRAINT version_key FOR (n:Versioned) REQUIRE (n.logical_id, n.version) IS NODE KEY"}
    def add(label: str, props: dict) -> None:
        for prop, (kind, required, _) in props.items():
            if required:
                out[f"ex_{label}_{prop}"] = (f"CREATE CONSTRAINT ex_{label}_{prop} FOR (n:{label}) "
                                             f"REQUIRE n.{prop} IS NOT NULL")
            if kind in S.RELATE_TYPE:
                out[f"ty_{label}_{prop}"] = (f"CREATE CONSTRAINT ty_{label}_{prop} FOR (n:{label}) "
                                             f"REQUIRE n.{prop} IS :: {S.RELATE_TYPE[kind]}")

    add("Node", S.CORE)                 # every fact node carries :Node
    add("Versioned", S.VERSIONED)
    for label, spec in S.LABELS.items():
        add(label, {k: v for k, v in spec.properties().items() if k not in S.CORE and k not in S.VERSIONED})
    return out


def expected_indexes() -> dict[str, str]:
    out = {}
    for label, spec in S.LABELS.items():
        for name in spec.indexed:
            props = [name + sfx for sfx in ("_utc", "_local", "_rel_s", "_day")] if name in spec.times else [name]
            for prop in props:
                out[f"ix_{label}_{prop}"] = f"CREATE INDEX ix_{label}_{prop} FOR (n:{label}) ON (n.{prop})"
    return out


def graph_type_ddl() -> str:
    return "ALTER CURRENT GRAPH TYPE SET { " + ", ".join(
        f"(:{r.source})-[:{r.name}]->(:{r.target})" for r in S.RELS.values()) + " }"


class RelateBackend:
    kind = "relate"

    def __init__(self, path: str | Path | None) -> None:
        self._c = relate.connect(database=":memory:" if path is None else str(path))

    # ------------------------------------------------------------------ schema
    def setup(self, want: dict) -> dict:
        have = self.meta()
        if not have:
            if self._c.execute("MATCH (n) RETURN count(n) AS n").single()["n"]:
                raise RuntimeError("store has content but no meta record; refusing to initialise it")
            self._c.execute(graph_type_ddl())
            for ddl in list(expected_constraints().values()) + list(expected_indexes().values()):
                self._c.execute(ddl)
            self._c.execute("CREATE (m:Op:StoreMeta) SET m = $p", {"p": {"id": "meta", "applied_seq": 0, **want}})
            self._c.flush()
            have = self.meta()
        if any(have.get(k) != want.get(k) for k in ("schema", "schema_version") if k in want):
            return have                  # the caller reports the version mismatch, not its symptoms
        missing = self.missing_constraints()
        if missing:
            raise RuntimeError(f"store schema is incomplete: {len(missing)} constraints missing, e.g. {missing[:3]}")
        return have

    def missing_constraints(self) -> list[str]:
        rows = self._c.execute("SHOW CONSTRAINTS YIELD name, type RETURN name, type").fetchall()
        names = {r["name"] for r in rows}
        missing = sorted(set(expected_constraints()) - names)
        ends = sum(1 for r in rows if r["type"] in ("RELATIONSHIP_SOURCE_LABEL", "RELATIONSHIP_TARGET_LABEL"))
        if ends != 2 * len(S.RELS):
            missing.append(f"relationship endpoint contracts: {ends} of {2 * len(S.RELS)}")
        return missing

    def meta(self) -> dict:
        rows = self._c.execute("MATCH (m:Op:StoreMeta {id: 'meta'}) RETURN properties(m) AS p").fetchall()
        return dict(rows[0]["p"]) if rows else {}

    # ------------------------------------------------------------------ reads
    @staticmethod
    def _node(labels: list[str], props: dict) -> dict:
        return {"label": S.primary_label(labels), "labels": list(labels), **props}

    def get_nodes(self, ids) -> dict[str, dict]:
        ids = list(ids)
        if not ids:
            return {}
        rows = self._c.execute("MATCH (n:Node) WHERE n.id IN $ids RETURN labels(n) AS l, properties(n) AS p",
                               {"ids": ids}).fetchall()
        return {r["p"]["id"]: self._node(r["l"], r["p"]) for r in rows}

    def _edges(self, ids, types, forward: bool) -> list[tuple[str, str]]:
        if not ids:
            return []
        end = "a" if forward else "b"
        rows = self._c.execute(f"MATCH (a:Node)-[r]->(b:Node) WHERE {end}.id IN $ids AND type(r) IN $types "
                               "RETURN a.id AS s, b.id AS d ORDER BY s, d", {"ids": list(ids), "types": list(types)})
        return [(r["s"], r["d"]) for r in rows.fetchall()]

    def out_edges(self, ids, types):
        return self._edges(ids, types, True)

    def in_edges(self, ids, types):
        return self._edges(ids, types, False)

    def select(self, label: str, where: list[tuple[str, str, Any]]) -> list[dict]:
        params = {f"p{i}": v for i, (_, _, v) in enumerate(where)}
        cond = " AND ".join(f"n.{prop} {_CYPHER_OP[op]} $p{i}" for i, (prop, op, _) in enumerate(where))
        q = f"MATCH (n:Node:{label})" + (f" WHERE {cond}" if cond else "") + \
            " RETURN labels(n) AS l, properties(n) AS p ORDER BY n.id"
        return [self._node(r["l"], r["p"]) for r in self._c.execute(q, params).fetchall()]

    def all_nodes(self) -> list[dict]:
        rows = self._c.execute("MATCH (n:Node) RETURN labels(n) AS l, properties(n) AS p ORDER BY n.id").fetchall()
        return [self._node(r["l"], r["p"]) for r in rows]

    def all_edges(self) -> list[tuple[str, str, str]]:
        rows = self._c.execute("MATCH (a:Node)-[r]->(b:Node) RETURN type(r) AS t, a.id AS s, b.id AS d "
                               "ORDER BY t, s, d").fetchall()
        return [(r["t"], r["s"], r["d"]) for r in rows]

    def is_read_only(self, text: str, params: dict) -> bool:
        """Relate's own plan-time classification (r, w, rw or s for schema); nothing executes."""
        return self._c.classify(text, params).query_type == "r"

    def raw(self, text: str, params: dict) -> list[dict]:
        """Run in a transaction that is always rolled back: a read that writes leaves nothing."""
        c = self._c
        c.autocommit = False
        try:
            return c.execute(text, params).fetchall()
        finally:
            c.rollback()
            c.autocommit = True

    # ------------------------------------------------------------------ writes
    def write(self, *, nodes=(), edges=(), changes=(), stale=(), done_change=None, applied_seq=None,
              delete_ids=(), marks=(), unmark=(), meta_set=None, drop_changes_for=()) -> None:
        """Everything given is written in one transaction, or nothing is."""
        c = self._c
        c.autocommit = False
        try:
            if delete_ids:
                c.execute("MATCH (n:Node) WHERE n.id IN $ids DETACH DELETE n", {"ids": list(delete_ids)}).consume()
            if drop_changes_for:
                c.execute("MATCH (n:Op:ChangeEvent) WHERE n.subject_id IN $ids DELETE n",
                          {"ids": list(drop_changes_for)}).consume()
            by_labels: dict[tuple, list] = {}
            for labels, props in nodes:
                by_labels.setdefault(tuple(labels), []).append({k: v for k, v in props.items() if v is not None})
            for labels, rows in by_labels.items():
                c.execute(f"UNWIND $rows AS r CREATE (n:{':'.join(labels)}) SET n = r", {"rows": rows}).consume()
            by_type: dict[str, list] = {}
            for t, s, d in edges:
                by_type.setdefault(t, []).append({"s": s, "d": d})
            for t, rows in by_type.items():
                if t not in S.RELS:
                    raise ValueError(t)
                n = c.execute("UNWIND $rows AS r MATCH (a:Node {id: r.s}), (b:Node {id: r.d}) "
                              f"CREATE (a)-[:{t}]->(b) RETURN count(*) AS n", {"rows": rows}).single()["n"]
                if n != len(rows):
                    raise RuntimeError(f"{t}: {len(rows) - n} edges had a missing endpoint")
            if changes:
                c.execute("UNWIND $rows AS r CREATE (n:Op:ChangeEvent) SET n = r", {"rows": list(changes)}).consume()
            for node_id, reason in stale:
                c.execute("MATCH (n:Node {id: $id}) SET n.stale = true, n.stale_reason = $r",
                          {"id": node_id, "r": reason}).consume()
            if done_change is not None:
                n = c.execute("MATCH (n:Op:ChangeEvent {id: $id}) WHERE n.status = 'in_flight' "
                              "SET n.status = 'done' RETURN count(*) AS n", {"id": done_change}).single()["n"]
                if n != 1:
                    raise RuntimeError(f"{done_change} is not in flight")
            for m in marks:
                c.execute("MERGE (n:Op:PrivacyMark {id: $id}) ON CREATE SET n += $p",
                          {"id": "privacy:" + m["scope_id"], "p": {k: v for k, v in m.items() if k != "id"}}).consume()
            for scope_id in unmark:
                c.execute("MATCH (n:Op:PrivacyMark {id: $id}) DELETE n", {"id": "privacy:" + scope_id}).consume()
            if applied_seq is not None:
                c.execute("MATCH (m:Op:StoreMeta {id: 'meta'}) SET m.applied_seq = $s", {"s": applied_seq}).consume()
            if meta_set:
                c.execute("MATCH (m:Op:StoreMeta {id: 'meta'}) SET m += $p", {"p": meta_set}).consume()
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.autocommit = True

    def set_meta(self, key: str, value) -> None:
        if value is None:
            self._c.execute(f"MATCH (m:Op:StoreMeta {{id: 'meta'}}) REMOVE m.{key}").consume()
        else:
            self._c.execute(f"MATCH (m:Op:StoreMeta {{id: 'meta'}}) SET m.{key} = $v", {"v": value}).consume()

    # ------------------------------------------------------------------ queue and privacy marks
    def changes(self, status=None) -> list[dict]:
        q = "MATCH (n:Op:ChangeEvent)" + (" WHERE n.status = $s" if status else "") + \
            " RETURN properties(n) AS p ORDER BY n.id"
        return [dict(r["p"]) for r in self._c.execute(q, {"s": status} if status else {}).fetchall()]

    def claim(self, worker: str, limit: int) -> list[dict]:
        rows = self._c.execute("MATCH (n:Op:ChangeEvent) WHERE n.status = 'pending' WITH n ORDER BY n.id LIMIT $k "
                               "SET n.status = 'in_flight', n.attempts = n.attempts + 1, n.worker = $w "
                               "RETURN properties(n) AS p ORDER BY n.id", {"k": limit, "w": worker}).fetchall()
        return [dict(r["p"]) for r in rows]

    def update_change(self, change_id: str, **fields) -> None:
        self._c.execute("MATCH (n:Op:ChangeEvent {id: $id}) SET n += $f", {"id": change_id, "f": fields}).consume()

    def requeue_in_flight(self) -> int:
        return self._c.execute("MATCH (n:Op:ChangeEvent) WHERE n.status = 'in_flight' SET n.status = 'pending' "
                               "RETURN count(*) AS n").single()["n"]

    def privacy_marks(self) -> list[dict]:
        rows = self._c.execute("MATCH (n:Op:PrivacyMark) RETURN properties(n) AS p ORDER BY n.id").fetchall()
        return [dict(r["p"]) for r in rows]

    def checkpoint(self) -> None:
        self._c.flush()

    def close(self) -> None:
        self._c.close()
