"""Which stored derived answers can a new fact change? One rule, used twice:

- by the revision worker, to choose what to recompute;
- by every read of a stored answer, to refuse serving an answer as current while a change
  that matches it is still waiting in the durable queue (closure A2). This closes the gap
  between "evidence committed" and "revised answer committed" without recomputing anything
  at ingest time.

A fact matches a derived node in two ways:
- dependency: the node rests, through `DEPENDS_ON`/`DERIVED_FROM` edges, on the fact or on the
  version a correction replaces;
- scoped watch: same household; the node's window overlaps the fact's interval; the fact's
  channel measures the node's property; and, when the channel's placement covers the whole
  interval, the node's space is among the channel's spaces. A placement fact matches in every
  space, because it can move a channel. A request fact matches nothing stored: it creates
  answers, it does not change existing ones.
"""
from __future__ import annotations

import datetime as dt
from typing import Callable

from ..governance.gateway import Grant
from ..store.base import Store
from . import logic as L

U = "_utc"
TICK = dt.timedelta(microseconds=1)
FAR = dt.datetime.max.replace(tzinfo=dt.timezone.utc)
INTERVAL = {"Observation": ("event_start", "event_end"), "CoverageWindow": ("event_start", "event_end"),
            "DeviceStatus": ("event_start", "event_end"), "Placement": ("valid_from", "valid_to"),
            "ContextFact": ("valid_from", "valid_from")}


def latest(rows: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for r in rows:
        if r["logical_id"] not in out or r["version"] > out[r["logical_id"]]["version"]:
            out[r["logical_id"]] = r
    return sorted(out.values(), key=lambda r: r["logical_id"])


def _spaces(store: Store, grant: Grant, channel_id: str, scope: str, a0, a1, known_by) -> set[str] | None:
    """Spaces the channel was placed in during [a0, a1), as recorded by `known_by`; None when
    part of the interval has no known placement (then every space must be considered)."""
    where = [("channel_id", "=", channel_id)] + ([("recorded_at_utc", "<=", known_by)] if known_by else [])
    rows = latest(store.select(grant, "Placement", where, scope_ids=[scope]))
    lo, hi = a0, (a1 if a1 is not None and a1 > a0 else a0 + TICK)
    hits = sorted((p for p in rows if L._overlap(p["valid_from" + U], p.get("valid_to" + U), lo, hi)),
                  key=lambda p: p["valid_from" + U])
    reach = lo
    for p in hits:
        if p["valid_from" + U] > reach:
            return None
        reach = max(reach, p.get("valid_to" + U) or FAR)
    if reach < hi:
        return None
    return {p["spatial_scope"] for p in hits}


class Match:
    """The match of one fact. `scope` is None when the fact can affect nothing stored."""

    def __init__(self, store: Store, grant: Grant, subject_id: str) -> None:
        self.scope = None
        self.direct: set[str] = set()
        node = store.get(grant, [subject_id], scope_ids=None).get(subject_id)
        self.node = node or {}
        # What the system had recorded when this change arrived: matching and recomputation
        # read nothing recorded later, so a worker that runs late decides as a prompt one would.
        self.known_by = self.node.get("recorded_at_utc")
        if node is not None and node["label"] == "Channel":
            # OBS-R09: a new channel can change every window of its household for its property,
            # from when it became known (or always, for the initial registry).
            self.channel, self.scope, self.spaces = node, node["scope_id"], None
            self.a0, self.a1 = dt.datetime.min.replace(tzinfo=dt.timezone.utc), None
            self.available_at = node.get("available_at" + U)
            return
        if node is None or node["label"] not in INTERVAL:
            return
        roots = [subject_id]
        if node.get("version", 1) > 1:
            roots.append(f"{node['logical_id']}@{node['version'] - 1}")
        self.direct = set(store.dependents(roots))
        self.channel = None
        if node.get("channel_id"):
            self.channel = store.get(grant, [node["channel_id"]], scope_ids=None)[node["channel_id"]]
        scope = node.get("scope_id") or (self.channel or {}).get("scope_id")
        self.a0, self.a1 = (node.get(b + U) for b in INTERVAL[node["label"]])
        if scope is None or self.a0 is None:
            return
        self.scope = scope
        self.spaces = None
        if self.channel is not None and node["label"] != "Placement":
            self.spaces = _spaces(store, grant, self.channel["id"], scope, self.a0, self.a1, self.known_by)
        self.available_at = node.get("available_at" + U)

    def hits(self, row: dict, *, spaces_of: Callable[[dict], set[str]] = lambda r: {r["spatial_scope"]}) -> bool:
        """Does the fact concern this stored derived row (any version of its logical object)?"""
        if self.scope is None or row.get("scope_id") != self.scope:
            return False
        if row["id"] in self.direct or any(d.startswith(row["logical_id"] + "@") for d in self.direct):
            return True
        if not L._overlap(self.a0, self.a1, row["event_start" + U], row["event_end" + U]):
            return False
        if self.channel is not None and self.channel["detectable_property"] != row["property"]:
            return False
        if self.spaces is not None and not (self.spaces & spaces_of(row)):
            return False
        return True


def change_seq(change_id: str) -> int | None:
    """The journal sequence a durable change came from (`chg:<seq>:<n>`), or None for a change
    that no journal entry produced (derived or ad hoc), which then counts as not yet read."""
    parts = change_id.split(":")
    if len(parts) == 3 and parts[0] == "chg" and parts[1].isdigit() and "/" not in change_id:
        return int(parts[1])
    return None


def open_changes(store: Store, grant: Grant) -> list[dict]:
    """Changes not yet completed: pending, in flight, or parked after failing."""
    return [c for st in ("pending", "in_flight", "failed") for c in store.queue(grant, st)]
