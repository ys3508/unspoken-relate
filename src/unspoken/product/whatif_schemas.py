"""Input schemas of the eleven What-if operations (Phase 8, R42), `unspoken.whatif-input/0.1-provisional`.

One JSON Schema per operation kind in `whatif.branch.KINDS`, written from the parameters that
`whatif.branch.apply` and `whatif.engine.what_if` actually read. Validation happens on the server
(`validate`) before the engine is called; the engine then applies its own rules (allowed record
types, identity fields, the branch ingestor's validation of every record). A browser may use the
schemas to build forms, but its validation is only a convenience.

`x-unspoken-role` (proposed by the frontend owner) is presentation metadata only: it names the
kind of control a field suits. It is never read by the server, grants nothing and validates
nothing. Every schema says so in `x-unspoken-role-semantics`.
"""
from __future__ import annotations

from ..whatif.branch import KINDS

ROLES = ("evidence", "selection", "scope", "source", "modality", "position", "window", "capability", "context",
         "request", "outcome", "sensor", "time", "space")
INGEST_REF = "urn:unspoken:ingest:1"          # the ingest contract unspoken.ingest/1, as an absolute URI


def _record(types: tuple[str, ...] | None, role: str) -> dict:
    item: dict = {"$ref": INGEST_REF} if types is None else \
        {"allOf": [{"$ref": INGEST_REF}, {"properties": {"entity_type": {"enum": list(types)}}}]}
    return {"type": "array", "minItems": 1, "maxItems": 200, "items": item, "x-unspoken-role": role}


KEY = {"type": "array", "prefixItems": [{"type": "string", "minLength": 1}, {"type": "string", "minLength": 1}],
       "minItems": 2, "maxItems": 2, "description": "[entity_type, source_key] of one actual record"}
AFTER = {"type": "integer", "minimum": 1, "x-unspoken-role": "position",
         "description": "journal position after which the hypothetical records are placed; default: the end"}
IDENTITY = ["entity_type", "source_key", "dataset_id", "release", "contract", "origin"]


def _obj(props: dict, required: list[str], **extra) -> dict:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False, **extra}


PARAMS: dict[str, dict] = {
    "baseline": _obj({}, [], description="parity control: the branch with no change must equal the actual store"),
    "additive": _obj({"records": _record(None, "evidence"), "after_seq": AFTER}, ["records"]),
    "scoped_removal": _obj({"keys": {"type": "array", "minItems": 1, "maxItems": 200, "items": KEY,
                                     "x-unspoken-role": "selection"}}, ["keys"]),
    "substitution": _obj({"key": {**KEY, "x-unspoken-role": "selection"},
                          "fields": {"type": "object", "minProperties": 1,
                                     "not": {"anyOf": [{"required": [k]} for k in IDENTITY]},
                                     "x-unspoken-role": "evidence",
                                     "description": "fields replaced on that record; identity fields are refused"}},
                         ["key", "fields"]),
    "source_ablation": _obj({"reporter": {"type": "string", "minLength": 1, "x-unspoken-role": "source"},
                             "channel_key": {"type": "string", "minLength": 1, "x-unspoken-role": "source"}},
                            [], minProperties=1),
    "modality_ablation": _obj({"modality": {"type": "string", "minLength": 1, "x-unspoken-role": "modality"}},
                              ["modality"]),
    "horizon_replay": _obj({"seq": {"type": "integer", "minimum": 1, "x-unspoken-role": "position",
                                    "description": "journal position; the result is a reconstructed replay"}},
                           ["seq"]),
    "coverage_variation": _obj({"records": _record(("coverage_verification", "coverage", "device_status",
                                                    "placement_verification"), "window"), "after_seq": AFTER},
                               ["records"]),
    "context_variation": _obj({"records": _record(("context_fact",), "context"),
                               "remove": {"type": "array", "minItems": 1, "items": {
                                   **KEY, "prefixItems": [{"const": "context_fact"}, {"type": "string", "minLength": 1}]},
                                   "x-unspoken-role": "selection"},
                               "after_seq": AFTER}, [], minProperties=1),
    "request_outcome": _obj({"records": _record(("evidence_request", "coverage_verification",
                                                 "placement_verification", "context_fact", "care_event"), "outcome"),
                             "after_seq": AFTER}, ["records"]),
    "capability": _obj({"records": _record(("platform", "channel", "placement", "coverage", "placement_verification",
                                            "coverage_verification"), "sensor"), "after_seq": AFTER}, ["records"]),
}

PURPOSE = {
    "baseline": "parity control (supports all families)", "additive": "add evidence",
    "scoped_removal": "remove evidence", "substitution": "replace evidence", "source_ablation": "source ablation",
    "modality_ablation": "modality toggle", "horizon_replay": "historical replay (reconstructed, never actual history)",
    "coverage_variation": "coverage change", "context_variation": "context change",
    "request_outcome": "evidence-request (NBE) outcome", "capability": "sensor capability planning",
}

assert set(PARAMS) == set(KINDS), "every What-if kind needs exactly one input schema"


def schema(kind: str) -> dict:
    """The full input schema of one operation: `{kind, params}`."""
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": f"urn:unspoken:whatif-input:0.1-provisional:{kind}", "title": f"What-if operation: {kind}",
            "description": PURPOSE[kind], "type": "object",
            "properties": {"kind": {"const": kind}, "params": PARAMS[kind]}, "required": ["kind", "params"],
            "additionalProperties": False, "x-unspoken-role-semantics": "presentation_only"}


def all_schemas() -> dict[str, dict]:
    return {k: schema(k) for k in KINDS}


class InvalidOperation(ValueError):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail


def validate(op: dict) -> tuple[str, dict]:
    """Server-side validation of one operation body. Raises InvalidOperation; returns (kind, params).
    Records are validated against the ingest contract here and again by the branch's ingestor."""
    import jsonschema
    from referencing import Registry, Resource

    from ..contracts.export_schema import build as ingest_schema
    if not isinstance(op, dict) or op.get("kind") not in KINDS:
        raise InvalidOperation("unknown_operation", str(op.get("kind") if isinstance(op, dict) else None))
    reg = Registry().with_resource(INGEST_REF, Resource.from_contents({**ingest_schema(), "$id": INGEST_REF}))
    v = jsonschema.Draft202012Validator(schema(op["kind"]), registry=reg)
    errs = sorted(v.iter_errors(op), key=lambda e: list(e.absolute_path))
    if errs:
        e = errs[0]
        raise InvalidOperation("operation_schema_violation",
                               "/".join(map(str, e.absolute_path)) + ": " + e.validator)
    return op["kind"], op["params"]
