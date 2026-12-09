"""Write operations. A Batch is what one journal entry becomes; it is applied in one transaction."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class NodeOp:
    label: str
    id: str
    props: dict[str, Any]


@dataclass(frozen=True)
class EdgeOp:
    type: str
    src: str
    dst: str


@dataclass(frozen=True)
class ChangeSpec:
    kind: str
    subject_id: str


@dataclass(frozen=True)
class Batch:
    seq: int
    nodes: tuple[NodeOp, ...] = ()
    edges: tuple[EdgeOp, ...] = ()
    changes: tuple[ChangeSpec, ...] = field(default=())
