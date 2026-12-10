"""Namespaced identifiers.

logical_id = <namespace>:<release>:<type>:<source-key>. A versioned fact is stored as
<logical_id>@<version>. Identifiers from different namespaces never denote the same subject,
and nothing in this package offers a way to say that they do.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .errors import ContractError

# fullmatch, not match: `$` would also accept a trailing newline, a second spelling of one id.
_PART = r"[A-Za-z0-9][A-Za-z0-9._-]*"
_LOGICAL = re.compile(rf"^([a-z0-9][a-z0-9-]*):({_PART}):([a-z_]+):({_PART})$")
_NODE = re.compile(r"^(.+?)(?:@([1-9][0-9]*))?$")


@dataclass(frozen=True)
class LogicalId:
    namespace: str
    release: str
    type: str
    key: str

    def __str__(self) -> str:
        return f"{self.namespace}:{self.release}:{self.type}:{self.key}"


def make(namespace: str, release: str, type_: str, key: str) -> str:
    return str(parse(f"{namespace}:{release}:{type_}:{key}"))


def parse(logical_id: str) -> LogicalId:
    m = _LOGICAL.fullmatch(logical_id) if isinstance(logical_id, str) else None
    if not m:
        raise ContractError("bad_id", repr(logical_id))
    return LogicalId(*m.groups())


def node_id(logical_id: str, version: int | None = None) -> str:
    parse(logical_id)
    if version is None:
        return logical_id
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ContractError("bad_version", repr(version))
    return f"{logical_id}@{version}"


def split_node_id(nid: str) -> tuple[str, int | None]:
    m = _NODE.fullmatch(nid) if isinstance(nid, str) else None
    if not m:
        raise ContractError("bad_id", repr(nid))
    parse(m.group(1))
    return m.group(1), int(m.group(2)) if m.group(2) else None


def namespace_of(nid: str) -> str:
    return parse(split_node_id(nid)[0]).namespace


def release_of(nid: str) -> tuple[str, str]:
    p = parse(split_node_id(nid)[0])
    return p.namespace, p.release
