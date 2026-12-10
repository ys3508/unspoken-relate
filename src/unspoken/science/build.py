"""Build a scientific registry release from source files (Phase 7A).

    python -m unspoken.science.build --biomni <dir> --spec <file> --out <dir> --release <id>

Writes `<out>/registry.rl`, `<out>/manifest.json` (release id, content hash, counts) and
`<out>/import-report.json`. The output directory must be new: a release is never rebuilt in place.
The owner's sources are read only. The built release carries their cell text, so it stays wherever
the owner keeps it: it is not committed to the public repository unless the owner decides so.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import importer as I
from .store import RegistryStore


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--biomni", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--release", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists: a release is never rebuilt in place")
    out.mkdir(parents=True)
    src, mats = I.biomni_sources(Path(a.biomni), Path(a.spec))
    st = RegistryStore(out / "registry.rl")
    rep = I.import_registry(st, release=a.release, sources=src, matrices=mats, spec_key="specification")
    man = st.release(a.release, out / "manifest.json")
    st.close()
    (out / "import-report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"release": a.release, "registry_hash": man["registry_hash"], "cells": rep["cells"],
                      "accounted_cells": rep["accounted_cells"], "claims": rep["claims"],
                      "reconciliation_unresolved": rep["reconciliation_unresolved"],
                      "policy_proposals_disabled": rep["policy_proposals_disabled"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
