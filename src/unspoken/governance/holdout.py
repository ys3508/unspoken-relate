"""Guard for the scripted CASAS data, whose person-level holdout is closed.

Rule (owner decision, 2026-12-09): with no explicit list of development sessions, every raw
scripted-CASAS file is refused. The check happens before the file is opened. The list is not
part of this repository; publishing it would reveal the holdout as its complement.

An adapter must open scripted-CASAS files only through `guarded_open`. A path is treated as
scripted CASAS when the caller says so or when the path looks like it; the path check exists
so that a mislabelled call does not get through, and it is known to be incomplete.

What this is and is not. It is a voluntary check in this process: code that calls `open()`
directly is not stopped, and nothing here is an operating-system boundary. The path check looks
at the path as given and at the path with symbolic links resolved. It cannot see a hard link or
a copy under an unrelated name, and it does not look inside files, so an archive is refused
unless the caller declares which dataset it holds.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import IO

ENV_ALLOWLIST = "UNSPOKEN_CASAS_DEV_ALLOWLIST"
HEADER = "# unspoken-casas-dev-allowlist/1"
DATASET_PREFIX = "casas-scripted"
PATH_MARKERS = ("cognitive_errors", "cognitive_assessment", "zenodo_15716889", "casas_zenodo", "casas-scripted")
_SESSION_STEM = re.compile(r"[A-Za-z]{1,2}\d{3}")
ARCHIVE_SUFFIXES = (".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".7z", ".rar", ".zst")


class HoldoutGuardError(PermissionError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


class Allowlist:
    """Session keys (file stems) of development persons."""

    def __init__(self, keys: frozenset[str], sha256: str) -> None:
        self.keys, self.sha256 = keys, sha256

    @classmethod
    def load(cls, path: str | os.PathLike | None = None) -> "Allowlist | None":
        path = path or os.environ.get(ENV_ALLOWLIST)
        if not path:
            return None
        p = Path(path)
        if not p.is_file():
            raise HoldoutGuardError("allowlist_missing", "the configured allowlist file does not exist")
        raw = p.read_bytes()
        lines = raw.decode("utf-8").splitlines()
        if not lines or lines[0].strip() != HEADER:
            raise HoldoutGuardError("allowlist_format", f"first line must be {HEADER!r}")
        keys = frozenset(s.strip() for s in lines[1:] if s.strip() and not s.startswith("#"))
        return cls(keys, hashlib.sha256(raw).hexdigest())

    def permits(self, session_key: str) -> bool:
        return session_key in self.keys


def session_key(path: str | os.PathLike) -> str:
    """The session a file belongs to: its name up to the first dot (`ZZ901.txt.gz` -> `ZZ901`)."""
    return Path(path).name.split(".")[0]


def _views(path: str | os.PathLike) -> list[Path]:
    """The path as given and, if different, with every symbolic link resolved."""
    p = Path(path)
    real = Path(os.path.realpath(p))
    return [p] if real == p else [p, real]


def _looks_scripted(p: Path) -> bool:
    parts = [s.lower() for s in p.parts]
    if any(m in part for part in parts for m in PATH_MARKERS):
        return True
    return "rawdata" in parts and bool(_SESSION_STEM.fullmatch(session_key(p)))


def is_scripted_casas(path: str | os.PathLike, dataset_id: str | None = None) -> bool:
    if dataset_id and dataset_id.lower().startswith(DATASET_PREFIX):
        return True
    return any(_looks_scripted(v) for v in _views(path))


def check(path: str | os.PathLike, *, dataset_id: str | None = None, allowlist: Allowlist | None = None) -> None:
    """Raise unless this path may be opened. Never reads the file (it may resolve symbolic links)."""
    if not is_scripted_casas(path, dataset_id):
        if dataset_id is None and any(v.name.lower().endswith(ARCHIVE_SUFFIXES) for v in _views(path)):
            raise HoldoutGuardError("archive_needs_dataset_id", "say which dataset an archive holds before opening it")
        return
    allowlist = allowlist or Allowlist.load()
    if allowlist is None:
        raise HoldoutGuardError("no_allowlist", "scripted CASAS files are refused without a development-session list")
    if not all(allowlist.permits(session_key(v)) for v in _views(path)):
        raise HoldoutGuardError("not_on_allowlist", "this session is not a listed development session")


def guarded_open(path: str | os.PathLike, mode: str = "r", *, dataset_id: str | None = None,
                 allowlist: Allowlist | None = None, **kwargs) -> IO:
    if any(c in mode for c in "wax+"):
        raise HoldoutGuardError("read_only", "source files are opened for reading only")
    check(path, dataset_id=dataset_id, allowlist=allowlist)
    return open(path, mode, **kwargs)
