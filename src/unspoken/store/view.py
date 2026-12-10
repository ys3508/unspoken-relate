"""The read view: as-of queries, and a log of exactly what each query returned.

Reasoning code reads through a View and nothing else. Each call is authorised for the subject
it names, answers "what was known at time T" using known-at time only, and appends one row to
the read log with the identifiers it returned. That row is what an evidence receipt will be
built from, so a claim can cite only what was actually read.

`as_of` is given in the contract form of the release's time basis and parsed here, so it can
never be compared with a stored value of another time family.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..contracts import ids, timebase
from ..contracts.errors import ContractError
from ..contracts.jsonio import canon_value, content_hash
from ..governance.gateway import Grant
from .base import Store


def _overlaps(start, end, lo) -> bool:
    """Windows are half-open, [from, to). An interval overlaps when it ends after `from`; an
    instant (start == end) belongs to the window when it is at or after `from`. Without the
    second case an instant exactly at the start of a window would be lost."""
    return end > lo or (start == end and start >= lo)


class View:
    def __init__(self, store: Store, grant: Grant, *, log_path: str | Path | None = None,
                 known_by: Any = None) -> None:
        """`known_by` (UTC) bounds what the system itself had recorded: only facts whose
        `recorded_at` is at or before it are visible. It is the second knowledge axis, next to
        `as_of` (a fact's `available_at`): a revision worker that runs late must still see only
        what had been journalled when the change it is processing arrived."""
        self._s, self._g = store, grant
        self.known_by = known_by
        self._log_path = Path(log_path) if log_path else None
        self.read_log: list[dict] = []

    # ------------------------------------------------------------------ helpers
    def _basis(self, node_id: str) -> str:
        ns, rel = ids.release_of(node_id)
        rid = ids.make(ns, rel, "release", rel)
        release = self._s._b.get_nodes([rid]).get(rid)       # release metadata is not personal data
        if release is None:
            raise ContractError("unregistered_release", f"{ns}:{rel}")
        return release["time_basis"]

    def _as_of(self, label: str, where: list, *, scope_id: str, as_of: Any, start: str, end: str,
               event_from: Any = None, event_to: Any = None) -> list[dict]:
        basis = self._basis(scope_id)
        sfx = timebase.suffix(basis)
        where = where + [("available_at" + sfx, "<=", timebase.parse(basis, as_of, "as_of"))]
        lo = timebase.parse(basis, event_from, "event_from") if event_from is not None else None
        hi = timebase.parse(basis, event_to, "event_to") if event_to is not None else None
        if lo is not None:
            where.append((end + sfx, ">=", lo))          # narrowed below: see `_overlaps`
        if hi is not None:
            where.append((start + sfx, "<", hi))
        rows = self._sel(label, where, [scope_id])
        if lo is not None or hi is not None:
            # The window filter picks candidates only. The answer is the newest version of each
            # candidate known by `as_of` (and recorded by `known_by`), wherever that version lies:
            # a correction that moved an event out of the window must take the old version with
            # it (OBS-R06). Both queries go through `_sel`, so `known_by` bounds each of them.
            known = [w for w in where if w[0] != end + sfx and w[0] != start + sfx]
            lids = sorted({r["logical_id"] for r in rows})
            rows = self._sel(label, known + [("logical_id", "in", lids)], [scope_id]) if lids else []
        latest: dict[str, dict] = {}
        for r in rows:                                       # the newest version known by then
            if r["logical_id"] not in latest or r["version"] > latest[r["logical_id"]]["version"]:
                latest[r["logical_id"]] = r
        rows = list(latest.values())
        if lo is not None:
            rows = [r for r in rows if _overlaps(r[start + sfx], r[end + sfx], lo)]
        if hi is not None:
            rows = [r for r in rows if r[start + sfx] < hi]
        return sorted(rows, key=lambda r: (canon_value(r[start + sfx]), r["id"]))

    def _sel(self, label: str, where: list, scope_ids: list[str]) -> list[dict]:
        if self.known_by is not None:
            where = where + [("recorded_at_utc", "<=", self.known_by)]
        return self._s.select(self._g, label, where, scope_ids=scope_ids)

    def _log(self, query: str, params: dict, rows: list[dict]) -> list[dict]:
        row = {"read": len(self.read_log) + 1, "store_id": self._s.store_id, "actor_id": self._g.actor.actor_id,
               "role": self._g.actor.role, "purpose": self._g.resource.purpose, "query": query,
               "params": canon_value(params), "returned": [r["id"] for r in rows]}
        self.read_log.append(row)
        if self._log_path:
            with self._log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, sort_keys=True) + "\n")
        return rows

    # ------------------------------------------------------------------ queries
    def observations(self, scope_id: str, *, as_of: Any, event_from: Any = None, event_to: Any = None,
                     channel_id: str | None = None) -> list[dict]:
        where = [("scope_id", "=", scope_id)] + ([("channel_id", "=", channel_id)] if channel_id else [])
        rows = self._as_of("Observation", where, scope_id=scope_id, as_of=as_of, start="event_start",
                           end="event_end", event_from=event_from, event_to=event_to)
        return self._log("observations", {"scope_id": scope_id, "as_of": as_of, "event_from": event_from,
                                          "event_to": event_to, "channel_id": channel_id}, rows)

    def coverage(self, channel_id: str, *, as_of: Any, event_from: Any = None, event_to: Any = None) -> list[dict]:
        channel = self._s._b.get_nodes([channel_id]).get(channel_id)
        if channel is None or channel["label"] != "Channel":
            raise ContractError("unknown_reference:channel", channel_id)
        rows = self._as_of("CoverageWindow", [("channel_id", "=", channel_id)], scope_id=channel["scope_id"],
                           as_of=as_of, start="event_start", end="event_end", event_from=event_from,
                           event_to=event_to)
        return self._log("coverage", {"channel_id": channel_id, "as_of": as_of, "event_from": event_from,
                                      "event_to": event_to}, rows)

    def device_status(self, channel_id: str, *, as_of: Any, event_from: Any = None,
                      event_to: Any = None) -> list[dict]:
        channel = self._channel(channel_id)
        rows = self._as_of("DeviceStatus", [("channel_id", "=", channel_id)], scope_id=channel["scope_id"],
                           as_of=as_of, start="event_start", end="event_end", event_from=event_from,
                           event_to=event_to)
        return self._log("device_status", {"channel_id": channel_id, "as_of": as_of, "event_from": event_from,
                                           "event_to": event_to}, rows)

    def placements(self, channel_id: str, *, as_of: Any, event_from: Any = None, event_to: Any = None) -> list[dict]:
        """Placements known by `as_of` whose validity overlaps the window; an open end runs on."""
        channel = self._channel(channel_id)
        basis = self._basis(channel["scope_id"])
        sfx = timebase.suffix(basis)
        where = [("channel_id", "=", channel_id),
                 ("available_at" + sfx, "<=", timebase.parse(basis, as_of, "as_of"))]
        rows = self._sel("Placement", where, [channel["scope_id"]])
        latest: dict[str, dict] = {}
        for r in rows:                     # newest version first, then the window: see `_as_of`
            if r["logical_id"] not in latest or r["version"] > latest[r["logical_id"]]["version"]:
                latest[r["logical_id"]] = r
        rows = list(latest.values())
        if event_to is not None:
            hi = timebase.parse(basis, event_to, "event_to")
            rows = [r for r in rows if r["valid_from" + sfx] < hi]
        if event_from is not None:
            lo = timebase.parse(basis, event_from, "event_from")
            rows = [r for r in rows if r.get("valid_to" + sfx) is None or r["valid_to" + sfx] > lo]
        rows = sorted(rows, key=lambda r: (canon_value(r["valid_from" + sfx]), r["id"]))
        return self._log("placements", {"channel_id": channel_id, "as_of": as_of, "event_from": event_from,
                                        "event_to": event_to}, rows)

    def _channel(self, channel_id: str) -> dict:
        channel = self._s._b.get_nodes([channel_id]).get(channel_id)
        if channel is None or channel["label"] != "Channel":
            raise ContractError("unknown_reference:channel", channel_id)
        return channel

    def context(self, scope_id: str, *, as_of: Any) -> list[dict]:
        rows = self._as_of("ContextFact", [("scope_id", "=", scope_id)], scope_id=scope_id, as_of=as_of,
                           start="valid_from", end="valid_from")
        return self._log("context", {"scope_id": scope_id, "as_of": as_of}, rows)

    def channels(self, scope_id: str, *, as_of: Any = None) -> list[dict]:
        """Channels of the household. With `as_of`, only those known by then in the release's
        basis (OBS-R09): a channel that declares `available_at` later is not part of an earlier
        answer. A channel without it belongs to the release's initial registry. `known_by`
        (through `_sel`) bounds the system-time axis separately."""
        rows = self._sel("Channel", [("scope_id", "=", scope_id)], [scope_id])
        if as_of is not None:
            basis = self._basis(scope_id)
            sfx = timebase.suffix(basis)
            t = timebase.parse(basis, as_of, "as_of")
            rows = [r for r in rows if r.get("available_at" + sfx) is None or r["available_at" + sfx] <= t]
        return self._log("channels", {"scope_id": scope_id, "as_of": as_of}, rows)

    def labels(self, scope_id: str) -> list[dict]:
        """Reference labels. Only an offline scorer's grant gets past the store."""
        rows = self._s.select(self._g, "LabelRecord", [("scope_id", "=", scope_id)], scope_ids=[scope_id])
        return self._log("labels", {"scope_id": scope_id}, rows)

    def receipt_basis(self) -> str:
        """One hash over every query made and every identifier returned, in order."""
        return content_hash([{k: r[k] for k in ("query", "params", "returned")} for r in self.read_log])
