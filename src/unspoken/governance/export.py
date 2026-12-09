"""The export gate: the only way content leaves a store as a file.

It needs an `export` grant, which the gateway gives for synthetic stores only. It never writes
the label partition, never overwrites, and refuses output that contains anything that looks
like a filesystem path or an e-mail address.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..contracts.jsonio import canonical, sha256_hex
from ..store.base import Store
from .gateway import AccessDenied, Grant, POLICY_VERSION

_SUSPECT = re.compile(r"(/Users/|/home/|[A-Za-z]:\\\\|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")


def export_snapshot(store: Store, grant: Grant, dest_dir: str | Path) -> dict:
    store._auth(grant, "export")
    dest = Path(dest_dir)
    if dest.exists():
        raise AccessDenied("export_would_overwrite", dest.name)
    body = store.dump_for_export(grant)
    text = canonical(body)
    hit = _SUSPECT.search(text)
    if hit:
        raise AccessDenied("export_screen_failed", "output contains a path or an address")
    manifest = {"store_id": store.store_id, "mode": store.mode, "schema": body["schema"],
                "n_nodes": len(body["nodes"]), "n_edges": len(body["edges"]), "includes_labels": False,
                "snapshot_sha256": sha256_hex(text), "exported_by_role": grant.actor.role,
                "policy_version": POLICY_VERSION}
    dest.mkdir(parents=True)
    (dest / "snapshot.json").write_text(text, encoding="utf-8")
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
