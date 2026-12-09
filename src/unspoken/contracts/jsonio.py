"""Strict JSON reading and canonical JSON writing."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
from typing import Any

from .errors import ContractError


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ContractError("duplicate_key", k)
        out[k] = v
    return out


def _no_constant(name: str) -> Any:
    raise ContractError("non_finite_number", name)


def loads(raw: str) -> Any:
    """Parse JSON, rejecting duplicate keys and NaN/Infinity."""
    try:
        return json.loads(raw, object_pairs_hook=_no_duplicates, parse_constant=_no_constant)
    except json.JSONDecodeError as e:
        raise ContractError("not_json", str(e)) from None


def canon_value(v: Any) -> Any:
    """One canonical JSON-able form per value, the same for every store."""
    if isinstance(v, bool) or v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, float):
        if not math.isfinite(v):
            raise ContractError("non_finite_number")
        return v
    if isinstance(v, dt.datetime):
        if v.tzinfo is None:
            return v.isoformat(timespec="microseconds")
        return v.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, (list, tuple)):
        return [canon_value(x) for x in v]
    if isinstance(v, dict):
        return {str(k): canon_value(x) for k, x in v.items()}
    raise ContractError("unsupported_value_type", type(v).__name__)


def canonical(obj: Any) -> str:
    return json.dumps(canon_value(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def content_hash(obj: Any) -> str:
    return sha256_hex(canonical(obj))
