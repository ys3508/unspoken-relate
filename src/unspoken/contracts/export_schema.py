"""Write the JSON Schema of the ingest contract from the code, so the two cannot drift.

    python -m unspoken.contracts.export_schema schemas/ingest-1.schema.json

The schema describes structure and vocabularies. Time values depend on the release's time
basis, which a JSON Schema cannot know; `records.validate` is the authority.
"""
from __future__ import annotations

import json
import sys

from . import enums as E
from . import records as R

_PART = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]*$", "maxLength": 96}
_INT64 = {"minimum": R.INT64[0], "maximum": R.INT64[1]}
_KINDS = {
    "text": {"type": "string", "minLength": 1, "maxLength": 200,
             "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u2028\\u2029]+$"},
    "part": _PART,
    "partlist": {"type": "array", "items": _PART, "minItems": 1, "maxItems": 32, "uniqueItems": True},
    "idlist": {"type": "array", "items": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9._:-]*@[1-9][0-9]*$",
                                          "maxLength": 200}, "minItems": 1, "maxItems": 32, "uniqueItems": True},
    "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    "num": {"type": "number"},
    "int": {"type": "integer", **_INT64},
    "bool": {"type": "boolean"},
    "time": {"description": "ISO 8601 string or number, in the time basis of the release", "type": ["string", "number"]},
    "scope": {"type": "object", "additionalProperties": False, "required": ["kind", "key"],
              "properties": {"kind": {"enum": list(E.SCOPE_KINDS)}, "key": _PART}},
    "pointer": {"oneOf": [
        {"type": "object", "additionalProperties": False, "required": ["kind"], "properties": {"kind": {"const": "fixture"}}},
        {"type": "object", "additionalProperties": False, "required": ["kind", "file_sha256", "row_start", "row_end"],
         "properties": {"kind": {"const": "file"}, "file_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        "row_start": {"type": "integer", "minimum": 1, "maximum": R.INT64[1]},
                        "row_end": {"type": "integer", "minimum": 1, "maximum": R.INT64[1]},
                        "session_key": _PART}}]},
}


def _prop(kind):
    return {"enum": list(kind)} if isinstance(kind, tuple) else _KINDS[kind]


def _conditional(et: str) -> list[dict]:
    """Field rules that depend on a value (request kind, care event): the same tables the Python
    contract checks, so the two cannot drift apart."""
    def rule(key, value, need, allowed_pool, may=()):
        forbid = sorted(set(allowed_pool) - set(need) - set(may))
        then = {"required": list(need)} if need else {}
        if forbid:
            then["properties"] = {k: False for k in forbid}
        return {"if": {"properties": {key: {"const": value}}, "required": [key]}, "then": then}
    if et == "request":
        pool = set(R.OPTIONAL["request"]) - {"reason"}
        return [rule("request_kind", k, R.REQUEST_FIELDS[k], pool) for k in E.REQUEST_KINDS]
    if et == "care_event":
        return [rule("event", ev, R.care_event_needs(ev), R.CARE_EVENT_FIELDS, R.CARE_EVENT_MAY.get(ev, ()))
                for ev in E.CARE_EVENTS]
    if et == "evidence_request":
        return [rule("event", ev, R.EVIDENCE_REQUEST_NEEDS.get(ev, ()), R.EVIDENCE_REQUEST_FIELDS,
                     R.EVIDENCE_REQUEST_MAY.get(ev, ())) for ev in E.EVIDENCE_REQUEST_EVENTS]
    return []


def build() -> dict:
    common = {"contract": {"const": R.CONTRACT}, "origin": {"enum": list(E.MODES)},
              "dataset_id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]*$"}, "release": _PART,
              "source_key": _PART}
    variants = []
    for et in E.ENTITY_TYPES:
        props = {**common, "entity_type": {"const": et}}
        props.update({k: _prop(v) for k, v in {**R.REQUIRED[et], **R.OPTIONAL[et]}.items()})
        if et in R.VERSIONED:
            props["supersedes_version"] = {"type": "integer", "minimum": 1, "maximum": R.INT64[1]}
        v = {"title": et, "type": "object", "additionalProperties": False,
             "required": list(R.COMMON_REQUIRED) + list(R.REQUIRED[et]), "properties": props}
        rules = _conditional(et)
        if rules:
            v["allOf"] = rules
        if et == "authority_grant":
            props["operations"] = {**props["operations"], "items": {"enum": list(E.OPERATIONS)}}
        variants.append(v)
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "unspoken.ingest/1",
            "title": "Unspoken ingest record", "oneOf": variants}


if __name__ == "__main__":
    text = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
