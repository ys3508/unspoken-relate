"""The release bundle a service runs from (Phase 8, R36/R43).

A bundle is a directory:

    bundle.json                     id, fixture, science release, actors, synthetic clock, generator
    household.records.jsonl         the fixture journal: ingest records in offer order (synthetic)
    registry/registry.rl            the science release store (opened read-only)
    registry/registry.manifest.json its release id and content hash
    scenarios/<key>.records.jsonl   optional further synthetic households (see below)
    SHA256SUMS                      sha256 of every file above

Scenarios: `household.records.jsonl` is the default scenario (`bundle.json` `default_scenario`,
"judge" when absent). A bundle may declare further scenarios in `bundle.json` `scenarios`
(key, label, description, records, fixture_id). Each is a complete synthetic household journal,
offered through the gateway's ordinary ingest path when a session is built from it (StoreHost),
exactly like the default. A session names its scenario when it is created; the household, its
actors' grants and its science release stay what the scenario's records say. Every scenario file
must be listed in SHA256SUMS.

Every file is checked against SHA256SUMS when the bundle is opened; a mismatch refuses the bundle.
Store files are never committed to git (V2-04): a bundle is built by
`tests/v2/make_phase8_bundle.py` and shipped next to the code (container image or local directory).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

FILES = ("bundle.json", "household.records.jsonl")
REGISTRY = ("registry/registry.rl", "registry/registry.manifest.json")
PRODUCT_ROLES = ("caregiver", "investigator", "researcher", "offline_scorer", "installer", "operator", "resident")
GATEWAY_ROLE = {"caregiver": "caregiver", "investigator": "researcher", "researcher": "researcher",
                "offline_scorer": "offline_scorer", "installer": "device_admin", "operator": "device_admin",
                "resident": "resident"}


class BundleError(RuntimeError):
    pass


@dataclass(frozen=True)
class Actor:
    """A synthetic session actor. `role` is the product role; `gateway_role` and `purpose` are what
    the service asks the gateway for. Operations an actor may perform are journalled authority
    grants in the fixture: the engine checks them, the service never grants them."""
    actor_id: str
    role: str
    scopes: tuple[str, ...]
    purpose: str
    label: str

    @property
    def gateway_role(self) -> str:
        return GATEWAY_ROLE[self.role]

    def public(self) -> dict:
        return {"actor_id": self.actor_id, "role": self.role, "scopes": list(self.scopes), "purpose": self.purpose,
                "label": self.label, "identity": "synthetic_unauthenticated"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Bundle:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        sums = self.root / "SHA256SUMS"
        if not sums.exists():
            raise BundleError("bundle has no SHA256SUMS")
        listed = {}
        for line in sums.read_text(encoding="utf-8").splitlines():
            if line.strip():
                digest, name = line.split(None, 1)
                listed[name.strip().lstrip("./")] = digest
        for name in FILES:
            if name not in listed:
                raise BundleError(f"{name} is not listed in SHA256SUMS")
        for name, digest in listed.items():
            p = self.root / name
            if not p.is_file() or sha256(p) != digest:
                raise BundleError(f"checksum mismatch or missing file: {name}")
        self.sums = listed
        self.meta = json.loads((self.root / "bundle.json").read_text(encoding="utf-8"))
        if not self.meta.get("synthetic", False):
            raise BundleError("only synthetic bundles are served (real households are not authorised)")
        self.has_registry = all(n in listed for n in REGISTRY)
        self.actors = {a["actor_id"]: Actor(a["actor_id"], a["role"], tuple(a["scopes"]), a.get("purpose", ""),
                                            a.get("label", a["actor_id"])) for a in self.meta["actors"]}
        for a in self.actors.values():
            if a.role not in PRODUCT_ROLES:
                raise BundleError(f"unknown product role {a.role}")
        self.default_scenario = self.meta.get("default_scenario", "judge")
        self.scenarios = {self.default_scenario: {
            "key": self.default_scenario, "file": "household.records.jsonl", "fixture_id": self.meta["fixture_id"],
            "label": self.meta.get("default_label", "Judge household"), "description": self.meta.get("default_description", "")}}
        for sc in self.meta.get("scenarios", []):
            key, rel = sc["key"], sc["records"].lstrip("./")
            if key in self.scenarios or not key.replace("-", "").replace("_", "").isalnum():
                raise BundleError(f"bad or duplicate scenario key {key!r}")
            if rel not in listed or not rel.startswith("scenarios/"):
                raise BundleError(f"scenario {key} records file is not a listed scenarios/ file: {rel}")
            self.scenarios[key] = {"key": key, "file": rel, "fixture_id": sc["fixture_id"],
                                   "label": sc.get("label", key), "description": sc.get("description", "")}
        self.clock_start = dt.datetime.fromisoformat(self.meta["clock"]["journal_start"])
        self.gateway_time = dt.datetime.fromisoformat(self.meta["clock"]["gateway_time"])

    @property
    def records_path(self) -> Path:
        return self.root / "household.records.jsonl"

    def scenario(self, key: str | None) -> dict:
        sc = self.scenarios.get(key or self.default_scenario)
        if sc is None:
            raise KeyError(key)
        return sc

    def records(self, scenario: str | None = None) -> list[dict]:
        with (self.root / self.scenario(scenario)["file"]).open(encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def registry_paths(self) -> tuple[Path, Path] | None:
        if not self.has_registry:
            return None
        return self.root / REGISTRY[0], self.root / REGISTRY[1]

    def fixture(self, scenario: str | None = None) -> dict:
        sc = self.scenario(scenario)
        return {"id": sc["fixture_id"], "sha256": self.sums[sc["file"]], "scenario": sc["key"]}

    def scenarios_public(self) -> list[dict]:
        return [{"key": k, "label": v["label"], "description": v["description"], "default": k == self.default_scenario,
                 "fixture": self.fixture(k)} for k, v in self.scenarios.items()]

    def science_release(self) -> dict | None:
        if not self.has_registry:
            return None
        man = json.loads((self.root / REGISTRY[1]).read_text(encoding="utf-8"))
        return {"release": man.get("registry_release"), "registry_hash": man.get("registry_hash"),
                "manifest_sha256": self.sums[REGISTRY[1]]}

    def describe(self) -> dict:
        return {"bundle_id": self.meta["bundle_id"], "fixture": self.fixture(), "science_release": self.science_release(),
                "generator": self.meta.get("generator"), "code_commit": self.meta.get("code_commit"),
                "scenarios": self.scenarios_public(), "synthetic": True}
