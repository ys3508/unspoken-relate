"""Independent contract versions (Phase 8, R34 / ADR-01).

Each contract evolves on its own. The HTTP API version (`unspoken.api/N`) is independent of the
engine contracts. Every envelope served by the product layer carries a `provenance` block with
these versions. Compatibility rule (R34): additive fields within a minor version; a removal or a
renaming bumps the major version. A graph-schema change means stores are rebuilt from the journal.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .. import SCHEMA_VERSION
from ..contracts.records import CONTRACT as INGEST
from ..trace.api import CONTRACT as READ
from ..trace.receipt import RECEIPT_CONTRACT as RECEIPT

API = "unspoken.api/1"
PRODUCT = "unspoken.product/0.1-provisional"
PHASE7 = "unspoken.phase7/0.1-provisional"
GRAPH_SCHEMA = f"unspoken-graph/{SCHEMA_VERSION}"
WHATIF_SCHEMAS = "unspoken.whatif-input/0.1-provisional"
GATEWAY_POLICY = "gateway-policy/0"

# The payload contracts a client may name in `Accept-Contract`, by family.
SERVED = {"unspoken.read": READ, "unspoken.product": PRODUCT, "unspoken.api": API}


def family(contract: str) -> str:
    return str(contract).split("/")[0]


def major(contract: str) -> str:
    return str(contract).split("/")[1].split(".")[0] if "/" in str(contract) else ""


def accepts(header: str | None) -> tuple[bool, list[str]]:
    """Negotiation (R34). An `Accept-Contract` header lists contracts. Each named family that the
    service serves must be accepted at the served major version; a minor difference is served
    (additive). A header naming none of the served families is not a refusal: it is treated as no
    preference. Returns (ok, supported)."""
    supported = sorted(SERVED.values())
    if not header:
        return True, supported
    named = [c.strip() for c in header.split(",") if c.strip()]
    for c in named:
        served = SERVED.get(family(c))
        if served is not None and major(c) != major(served):
            return False, supported
    return True, supported


def engine_commit(root: Path | None = None) -> str:
    """The code commit: `UNSPOKEN_ENGINE_COMMIT` (set by the container build), else git, else
    `unknown`. Never guessed."""
    env = os.environ.get("UNSPOKEN_ENGINE_COMMIT")
    if env:
        return env
    root = root or Path(__file__).resolve().parents[3]
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=5)
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "src"], cwd=root, capture_output=True,
                               text=True, timeout=5).stdout.strip()
        head = out.stdout.strip()
        return (head + ("+uncommitted" if dirty else "")) if out.returncode == 0 and head else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def provenance(*, engine: str, science_release: dict | None, fixture: dict | None,
               care_policy: list[str] | None = None) -> dict:
    """The R34 version block of every product envelope."""
    return {"api": API, "read": READ, "product": PRODUCT, "ingest": INGEST, "phase7": PHASE7, "receipt": RECEIPT,
            "graph_schema": GRAPH_SCHEMA, "whatif_input": WHATIF_SCHEMAS, "gateway_policy": GATEWAY_POLICY,
            "science_release": science_release, "care_policy": care_policy or [], "engine": engine,
            "fixture": fixture}
