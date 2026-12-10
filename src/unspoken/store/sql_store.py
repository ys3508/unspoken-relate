"""SQLite backend: the engineering control.

It holds the same information as the Relate store in two tables, so that every query result
and content hash can be compared across two unrelated engines. It is never the product store:
the Store facade gives it the role `engineering_control`, and ingest refuses that role.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from ..contracts import timebase
from ..contracts.jsonio import canon_value, canonical
from . import schema as S

_DDL = """
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE nodes(id TEXT PRIMARY KEY, label TEXT NOT NULL, logical_id TEXT, version INTEGER,
                   props TEXT NOT NULL, stale INTEGER NOT NULL DEFAULT 0, stale_reason TEXT,
                   UNIQUE(logical_id, version));
CREATE TABLE edges(type TEXT NOT NULL, src TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
                   dst TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE, PRIMARY KEY(type, src, dst));
CREATE INDEX edges_dst ON edges(dst, type);
CREATE TABLE changes(id TEXT PRIMARY KEY, kind TEXT NOT NULL, subject_id TEXT NOT NULL, status TEXT NOT NULL,
                     attempts INTEGER NOT NULL, worker TEXT, last_error TEXT, requeue_log TEXT);
CREATE TABLE privacy(scope_id TEXT PRIMARY KEY, action TEXT NOT NULL, at_utc TEXT NOT NULL);
"""
_CHANGE_COLS = ("id", "kind", "subject_id", "status", "attempts", "worker", "last_error", "requeue_log")


def _decode(label: str, props: dict) -> dict:
    kinds = S.LABELS[label].properties()
    out = {}
    for k, v in props.items():
        kind = kinds[k][0]
        if kind == "utc":
            v = timebase.from_canonical("_utc", v)
        elif kind.startswith("time_"):
            v = timebase.from_canonical(kind[4:], v)
        out[k] = v
    return out


class SqliteBackend:
    kind = "sqlite"

    def __init__(self, path: str | Path | None) -> None:
        self._c = sqlite3.connect(":memory:" if path is None else str(path), isolation_level=None)
        self._c.execute("PRAGMA foreign_keys = ON")
        self._c.execute("PRAGMA secure_delete = ON")
        if path is not None:
            self._c.execute("PRAGMA journal_mode = WAL")
            self._c.execute("PRAGMA synchronous = FULL")

    def setup(self, want: dict) -> dict:
        if not self._c.execute("SELECT 1 FROM sqlite_master WHERE name = 'meta'").fetchone():
            self._c.executescript(_DDL)
            for label, spec in S.LABELS.items():
                for name in spec.indexed:
                    props = [name + s for s in timebase.SUFFIX.values()] if name in spec.times else [name]
                    for p in props:
                        self._c.execute(f"CREATE INDEX ix_{label}_{p} ON nodes(json_extract(props, '$.{p}')) "
                                        f"WHERE label = '{label}'")
            self._c.executemany("INSERT INTO meta VALUES (?, ?)",
                                [(k, json.dumps(v)) for k, v in {"applied_seq": 0, **want}.items()])
        return self.meta()

    def meta(self) -> dict:
        return {k: json.loads(v) for k, v in self._c.execute("SELECT key, value FROM meta")}

    # ------------------------------------------------------------------ reads
    @staticmethod
    def _node(row) -> dict:
        node = {"label": row[0], "labels": list(S.labels_of(row[0])), **_decode(row[0], json.loads(row[1]))}
        if row[2]:
            node["stale"], node["stale_reason"] = True, row[3]
        return node

    def get_nodes(self, ids) -> dict[str, dict]:
        ids = list(ids)
        if not ids:
            return {}
        q = f"SELECT label, props, stale, stale_reason FROM nodes WHERE id IN ({','.join('?' * len(ids))})"
        return {n["id"]: n for n in map(self._node, self._c.execute(q, ids))}

    def _edges(self, ids, types, col: str) -> list[tuple[str, str]]:
        ids, types = list(ids), list(types)
        if not ids:
            return []
        q = (f"SELECT src, dst FROM edges WHERE {col} IN ({','.join('?' * len(ids))}) "
             f"AND type IN ({','.join('?' * len(types))}) ORDER BY src, dst")
        return [tuple(r) for r in self._c.execute(q, ids + types)]

    def out_edges(self, ids, types):
        return self._edges(ids, types, "src")

    def in_edges(self, ids, types):
        return self._edges(ids, types, "dst")

    def select(self, label: str, where: list[tuple[str, str, Any]]) -> list[dict]:
        cond, params = ["label = ?"], [label]
        for prop, op, value in where:
            if op == "in":
                value = [canon_value(v) for v in value]
                cond.append(f"json_extract(props, '$.{prop}') IN ({','.join('?' * len(value))})")
                params += value
            else:
                cond.append(f"json_extract(props, '$.{prop}') {op} ?")
                params.append(canon_value(value))
        q = f"SELECT label, props, stale, stale_reason FROM nodes WHERE {' AND '.join(cond)} ORDER BY id"
        return [self._node(r) for r in self._c.execute(q, params)]

    def all_nodes(self) -> list[dict]:
        return [self._node(r) for r in self._c.execute("SELECT label, props, stale, stale_reason FROM nodes ORDER BY id")]

    def all_edges(self) -> list[tuple[str, str, str]]:
        return [tuple(r) for r in self._c.execute("SELECT type, src, dst FROM edges ORDER BY type, src, dst")]

    def is_read_only(self, text: str, params: dict) -> bool:
        return False

    def raw(self, text: str, params: dict):
        raise NotImplementedError("the engineering control has no raw query interface")

    # ------------------------------------------------------------------ writes
    def write(self, *, nodes=(), edges=(), changes=(), stale=(), done_change=None, applied_seq=None,
              delete_ids=(), marks=(), unmark=(), meta_set=None, drop_changes_for=()) -> None:
        c = self._c
        c.execute("BEGIN IMMEDIATE")
        try:
            for node_id in delete_ids:
                c.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
            for node_id in drop_changes_for:
                c.execute("DELETE FROM changes WHERE subject_id = ?", (node_id,))
            for labels, props in nodes:
                props = {k: v for k, v in props.items() if v is not None}
                c.execute("INSERT INTO nodes(id, label, logical_id, version, props) VALUES (?, ?, ?, ?, ?)",
                          (props["id"], S.primary_label(labels), props.get("logical_id"), props.get("version"),
                           canonical(props)))
            for t, s, d in edges:
                c.execute("INSERT INTO edges VALUES (?, ?, ?)", (t, s, d))
            for ch in changes:
                c.execute("INSERT INTO changes VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                          (ch["id"], ch["kind"], ch["subject_id"], ch["status"], ch["attempts"], ch.get("worker"),
                           ch.get("last_error"), ch.get("requeue_log")))
            for node_id, reason in stale:
                c.execute("UPDATE nodes SET stale = 1, stale_reason = ? WHERE id = ?", (reason, node_id))
            if done_change is not None:
                n = c.execute("UPDATE changes SET status = 'done' WHERE id = ? AND status = 'in_flight'",
                              (done_change,)).rowcount
                if n != 1:
                    raise RuntimeError(f"{done_change} is not in flight")
            for m in marks:
                c.execute("INSERT OR IGNORE INTO privacy VALUES (?, ?, ?)", (m["scope_id"], m["action"],
                                                                           canon_value(m["at_utc"])))
            for scope_id in unmark:
                c.execute("DELETE FROM privacy WHERE scope_id = ?", (scope_id,))
            if applied_seq is not None:
                c.execute("UPDATE meta SET value = ? WHERE key = 'applied_seq'", (json.dumps(applied_seq),))
            for k, v in (meta_set or {}).items():
                c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, json.dumps(v)))
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise

    def set_meta(self, key: str, value) -> None:
        if value is None:
            self._c.execute("DELETE FROM meta WHERE key = ?", (key,))
        else:
            self._c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, json.dumps(value)))

    # ------------------------------------------------------------------ queue and privacy marks
    def changes(self, status=None) -> list[dict]:
        q = f"SELECT {', '.join(_CHANGE_COLS)} FROM changes" + (" WHERE status = ?" if status else "") + " ORDER BY id"
        rows = self._c.execute(q, (status,) if status else ())
        return [{k: v for k, v in zip(_CHANGE_COLS, r) if v is not None} for r in rows]

    def claim(self, worker: str, limit: int) -> list[dict]:
        self._c.execute("BEGIN IMMEDIATE")
        ids = [r[0] for r in self._c.execute("SELECT id FROM changes WHERE status = 'pending' ORDER BY id LIMIT ?",
                                             (limit,))]
        for i in ids:
            self._c.execute("UPDATE changes SET status = 'in_flight', attempts = attempts + 1, worker = ? "
                            "WHERE id = ?", (worker, i))
        self._c.execute("COMMIT")
        return [c for c in self.changes("in_flight") if c["id"] in ids]

    def update_change(self, change_id: str, **fields) -> None:
        for k, v in fields.items():
            if k not in _CHANGE_COLS:
                raise ValueError(k)
            self._c.execute(f"UPDATE changes SET {k} = ? WHERE id = ?", (v, change_id))

    def requeue_in_flight(self) -> int:
        return self._c.execute("UPDATE changes SET status = 'pending' WHERE status = 'in_flight'").rowcount

    def privacy_marks(self) -> list[dict]:
        return [{"scope_id": s, "action": a, "at_utc": timebase.from_canonical("_utc", t)}
                for s, a, t in self._c.execute("SELECT scope_id, action, at_utc FROM privacy ORDER BY scope_id")]

    def checkpoint(self) -> None:
        self._c.execute("PRAGMA wal_checkpoint(FULL)")

    def close(self) -> None:
        self._c.close()
