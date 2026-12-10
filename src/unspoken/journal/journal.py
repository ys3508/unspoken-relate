"""Append-only, hash-chained journal of ingest decisions.

Every record offered for ingest gets one line: its outcome, a reason code, and (when kept) its
body. The journal is the input log from which a store is built or rebuilt; it holds no derived
fact. A store records the last sequence number it has applied, so a crash between the journal
append and the store commit is repaired by replaying the tail.

Design choices that matter later:
- `recorded_at` comes from an injected clock and is stored, so a replay reproduces it exactly.
- The chain hash covers the header and the payload hash, not the body. A body can therefore be
  removed for erasure without breaking verification. (Whether a plain payload hash is itself
  acceptable after erasure is an open governance question; see the foundation report.)
- A rejected record's body is not kept. A quarantined record's body is kept for review.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

from ..contracts import enums as E
from ..contracts.errors import ContractError
from ..contracts.jsonio import canon_value, canonical, content_hash, loads, sha256_hex

GENESIS = "0" * 64
# `erased` is the stub left where an entry was removed; `erasure` is the marker of the operation.
# `erasure_intent` is written before an erasure touches anything and names the subject, so an
# interrupted erasure can be finished from the journal alone; it is itself erased at the end.
# `withdrawal` records Withdraw Consent, so that a store rebuilt from the journal keeps it.
OUTCOMES = E.INGEST_OUTCOMES + ("erased", "erasure", "erasure_intent", "withdrawal")
REGISTRY_TYPES = ("release", "platform", "household", "participant", "channel")


class JournalError(RuntimeError):
    pass


@dataclass(frozen=True)
class Entry:
    seq: int
    prev: str
    hash: str
    recorded_at: dt.datetime
    outcome: str
    reason: str
    logical_id: str | None
    version: int | None
    payload_hash: str | None
    notes: dict[str, Any]
    body: dict[str, Any] | None

    def header(self) -> dict[str, Any]:
        return {"seq": self.seq, "prev": self.prev, "recorded_at": canon_value(self.recorded_at),
                "outcome": self.outcome, "reason": self.reason, "logical_id": self.logical_id,
                "version": self.version, "payload_hash": self.payload_hash, "notes": self.notes}

    @property
    def applies(self) -> bool:
        return self.outcome in ("accepted", "corrected")


class Journal:
    def __init__(self, path: str | Path, *, clock: Callable[[], dt.datetime]) -> None:
        self.path = Path(path)
        self._clock = clock
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = open(self.path.with_name(self.path.name + ".lock"), "a+b")
        try:
            fcntl.flock(self._lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self._lock.close()
            raise JournalError(f"journal is held by another process: {self.path.name}") from None
        created = not self.path.exists()
        self._fh = open(self.path, "a+b")
        if created:
            _fsync_dir(self.path.parent)                    # the new file's name is durable too
        self.torn_tail: str | None = None
        self._entries: list[Entry] = []
        self._latest: dict[str, tuple[int, str]] = {}       # logical_id -> (version, payload_hash)
        self._registry: dict[str, dict[str, Any]] = {}      # logical_id -> body, registry types only
        self._versions: dict[str, dict[str, int]] = {}      # logical_id -> {payload_hash: version}
        try:
            self._load()
        except BaseException:
            self.close()
            raise

    # ---------------------------------------------------------------- reading
    def _load(self) -> None:
        self._fh.seek(0)
        raw = self._fh.read()
        keep, torn = len(raw), None
        if raw and not raw.endswith(b"\n"):                 # a crash cut the last line
            keep = raw.rfind(b"\n") + 1
            torn = self.torn_tail = raw[keep:].decode("utf-8", "replace")
        prev = GENESIS
        for n, line in enumerate(raw[:keep].decode("utf-8").splitlines(), 1):
            e = self._parse(line, n)
            if e.seq != n or e.prev != prev or e.hash != content_hash(e.header()):
                raise JournalError(f"journal chain broken at line {n}")
            if e.body is not None and content_hash(e.body) != e.payload_hash:
                raise JournalError(f"journal body does not match its hash at line {n}")
            self._index(e)
            prev = e.hash
        if torn is not None:                                # this load's tail only, not an earlier one
            side = self.path.with_name(self.path.name + f".torn-{len(self._entries) + 1}")
            side.write_text(self.torn_tail, encoding="utf-8")
            self._fh.truncate(keep)
            self._fh.flush()
            os.fsync(self._fh.fileno())

    @staticmethod
    def _parse(line: str, n: int) -> Entry:
        try:
            d = loads(line)
            return Entry(seq=d["seq"], prev=d["prev"], hash=d["hash"],
                         recorded_at=dt.datetime.fromisoformat(d["recorded_at"]).astimezone(dt.timezone.utc),
                         outcome=d["outcome"], reason=d["reason"], logical_id=d["logical_id"],
                         version=d["version"], payload_hash=d["payload_hash"], notes=d["notes"], body=d["body"])
        except (ContractError, KeyError, TypeError, ValueError) as e:
            raise JournalError(f"journal line {n} is unreadable: {e}") from None

    def _index(self, e: Entry) -> None:
        self._entries.append(e)
        if e.applies and e.logical_id:
            self._latest[e.logical_id] = (e.version or 1, e.payload_hash or "")
            self._versions.setdefault(e.logical_id, {})[e.payload_hash or ""] = e.version or 1
            if e.body and e.body.get("entity_type") in REGISTRY_TYPES:
                self._registry[e.logical_id] = e.body

    def __len__(self) -> int:
        return len(self._entries)

    def entries(self, after_seq: int = 0) -> Iterator[Entry]:
        return iter(self._entries[after_seq:])

    def entry(self, seq: int) -> Entry:
        return self._entries[seq - 1]

    def latest(self, logical_id: str) -> tuple[int, str] | None:
        return self._latest.get(logical_id)

    def versions(self, logical_id: str) -> dict[str, int]:
        return self._versions.get(logical_id, {})

    def now(self) -> dt.datetime:
        """The time for a new entry: strictly after every entry already written, whatever the
        clock says. Readers bound what they read by `recorded_at <= known_by` and cite the
        journal position (`knowledge_seq`); the two agree only if recorded times never repeat or
        go backwards (a clock stepped back, or two entries in one clock tick)."""
        now = self._clock()
        if now.tzinfo is None:
            raise ContractError("ambiguous_time:recorded_at", "the journal clock must be zone-aware")
        now = now.astimezone(dt.timezone.utc)
        last = max((e.recorded_at for e in self._entries[-1:]), default=None)
        return now if last is None or now > last else last + dt.timedelta(microseconds=1)

    def registered(self, logical_id: str) -> dict[str, Any] | None:
        return self._registry.get(logical_id)

    def pending_erasure(self) -> Entry | None:
        """The intent of an erasure that has not finished on the journal side, if any."""
        return next((e for e in reversed(self._entries) if e.outcome == "erasure_intent"), None)

    def erasure_marker(self, intent_seq: int) -> Entry | None:
        return next((e for e in self._entries if e.outcome == "erasure" and e.notes.get("intent_seq") == intent_seq), None)

    def torn_files(self) -> list[Path]:
        """Torn tails set aside by earlier opens. They are outside the chain and hold raw bytes."""
        return sorted(self.path.parent.glob(self.path.name + ".torn-*"))

    @property
    def head(self) -> str:
        return self._entries[-1].hash if self._entries else GENESIS

    # ---------------------------------------------------------------- writing
    def append(self, *, outcome: str, reason: str = "", logical_id: str | None = None, version: int | None = None,
               payload_hash: str | None = None, body: dict[str, Any] | None = None,
               notes: dict[str, Any] | None = None, recorded_at: dt.datetime | None = None) -> Entry:
        if outcome not in OUTCOMES:
            raise ContractError("bad_enum:outcome", repr(outcome))
        now = (recorded_at or self.now()).astimezone(dt.timezone.utc)
        last = self._entries[-1].recorded_at if self._entries else None
        if last is not None and now <= last:
            # Gate 1 (G1-R05 closure): the invariant is kept where entries are written, not only
            # in `now()`. A caller-supplied time (the erasure marker reuses its intent's time) is
            # moved just after the last entry, so `recorded_at <= T` always selects a prefix.
            now = last + dt.timedelta(microseconds=1)
        e = Entry(seq=len(self._entries) + 1, prev=self.head, hash="", recorded_at=now.astimezone(dt.timezone.utc),
                  outcome=outcome, reason=reason, logical_id=logical_id, version=version,
                  payload_hash=payload_hash, notes=notes or {}, body=body)
        e = Entry(**{**e.__dict__, "hash": content_hash(e.header())})
        line = canonical({**e.header(), "hash": e.hash, "body": e.body}) + "\n"
        self._fh.seek(0, os.SEEK_END)
        self._fh.write(line.encode("utf-8"))
        self._fh.flush()
        os.fsync(self._fh.fileno())                         # durable before anything acts on it
        self._index(e)
        return e

    def verify(self) -> str:
        """Re-read the file from disk and check the whole chain. Returns the head hash."""
        prev = GENESIS
        with open(self.path, "rb") as f:
            for n, line in enumerate(f.read().decode("utf-8").splitlines(), 1):
                e = self._parse(line, n)
                if e.seq != n or e.prev != prev or e.hash != content_hash(e.header()):
                    raise JournalError(f"journal chain broken at line {n}")
                if e.body is not None and content_hash(e.body) != e.payload_hash:
                    raise JournalError(f"journal body does not match its hash at line {n}")
                prev = e.hash
        return prev

    def redact(self, seqs: set[int]) -> int:
        """Erasure: replace the named entries by stubs that keep only their position and time.

        The entries after the first stub get new chain hashes, so the journal's head changes.
        That is intended: a removal request outranks an unchanged history. The caller appends
        an `erasure` marker that records the head before and after. Returns the number of
        entries newly stubbed; calling it again with the same set does nothing.
        """
        todo = {e.seq for e in self._entries if e.seq in seqs and e.outcome != "erased"}
        if not todo:
            return 0
        out, prev = [], GENESIS
        for e in self._entries:
            if e.seq in todo:
                e = Entry(e.seq, prev, "", e.recorded_at, "erased", "", None, None, None, {}, None)
            else:
                e = Entry(**{**e.__dict__, "prev": prev, "hash": ""})
            e = Entry(**{**e.__dict__, "hash": content_hash(e.header())})
            out.append(canonical({**e.header(), "hash": e.hash, "body": e.body}) + "\n")
            prev = e.hash
        tmp = self.path.with_name(self.path.name + ".rewrite")
        with open(tmp, "wb") as f:
            f.write("".join(out).encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        self._fh.close()
        os.replace(tmp, self.path)                          # atomic: old journal or new, never half
        _fsync_dir(self.path.parent)
        self._fh = open(self.path, "a+b")
        self._entries, self._latest, self._registry, self._versions = [], {}, {}, {}
        self._load()
        return len(todo)

    def close(self) -> None:
        if not self._fh.closed:
            self._fh.close()
        if not self._lock.closed:
            fcntl.flock(self._lock.fileno(), fcntl.LOCK_UN)
            self._lock.close()


def _fsync_dir(path: Path) -> None:
    dir_fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def file_sha256(path: str | Path) -> str:
    return sha256_hex(Path(path).read_text(encoding="utf-8"))
