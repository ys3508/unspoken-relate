"""Time handling.

Each dataset release declares one time basis. A stored time property belongs to exactly one
family, named by its suffix, and the families are never compared with each other:

    utc               *_utc     aware datetime, always offset zero
    local_wall_clock  *_local   naive datetime (the source gave no zone)
    relative_seconds  *_rel_s   float seconds from a source-defined origin
    day               *_day     calendar date

Why this is strict: in Relate 1.6.0 the same instant written with two offsets compares as
unequal, and a zoned value compared with a local value or a date yields null without an error,
which silently drops the row from an as-of filter (capability spike M03, M03b).
"""
from __future__ import annotations

import datetime as dt
import math
import re
from typing import Any

from .enums import TIME_BASES
from .errors import ContractError

SUFFIX = {"utc": "_utc", "local_wall_clock": "_local", "relative_seconds": "_rel_s", "day": "_day"}
BASIS_OF_SUFFIX = {v: k for k, v in SUFFIX.items()}
UTC = dt.timezone.utc
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def suffix(basis: str) -> str:
    if basis not in TIME_BASES:
        raise ContractError("bad_enum:time_basis", repr(basis))
    return SUFFIX[basis]


def parse(basis: str, value: Any, field: str = "time") -> Any:
    """Turn a contract value into the stored Python value for this basis."""
    if basis == "relative_seconds":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ContractError(f"ambiguous_time:{field}", "relative seconds must be a finite number >= 0")
        return float(value)
    if not isinstance(value, str):
        raise ContractError(f"ambiguous_time:{field}", "expected an ISO 8601 string")
    try:
        if basis == "day":
            if not _DAY.fullmatch(value):                  # not the ISO week or ordinal forms
                raise ValueError("a day is YYYY-MM-DD")
            return dt.date.fromisoformat(value)
        parsed = dt.datetime.fromisoformat(value)
    except ValueError as e:
        raise ContractError(f"ambiguous_time:{field}", str(e)) from None
    if basis == "utc":
        if parsed.tzinfo is None:
            raise ContractError(f"ambiguous_time:{field}", "a zoned time needs an explicit offset")
        return parsed.astimezone(UTC)
    if basis == "local_wall_clock":
        if parsed.tzinfo is not None:
            raise ContractError(f"ambiguous_time:{field}", "this release is local wall clock; an offset is not accepted")
        return parsed
    raise ContractError("bad_enum:time_basis", repr(basis))


def check_stored(sfx: str, value: Any, prop: str = "time") -> None:
    """Refuse a value whose Python type does not match the property's family."""
    ok = False
    if sfx == "_utc":
        ok = isinstance(value, dt.datetime) and value.tzinfo is not None and value.utcoffset() == dt.timedelta(0)
    elif sfx == "_local":
        ok = isinstance(value, dt.datetime) and value.tzinfo is None
    elif sfx == "_rel_s":
        ok = isinstance(value, float) and math.isfinite(value)
    elif sfx == "_day":
        ok = isinstance(value, dt.date) and not isinstance(value, dt.datetime)
    if not ok:
        raise ContractError("time_type_mismatch", f"{prop}: {type(value).__name__} is not valid for family {sfx}")


def original_offset(value: str) -> str | None:
    """The offset text the source used, kept for the record after normalising to UTC."""
    try:
        parsed = dt.datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return None
    return "Z" if value.endswith(("Z", "z")) else parsed.strftime("%z")[:3] + ":" + parsed.strftime("%z")[3:5]


def from_canonical(sfx: str, text: Any) -> Any:
    """Inverse of jsonio.canon_value for a stored time (used by the SQL store)."""
    if text is None:
        return None
    if sfx == "_rel_s":
        return float(text)
    if sfx == "_day":
        return dt.date.fromisoformat(text)
    parsed = dt.datetime.fromisoformat(text)
    return parsed.astimezone(UTC) if sfx == "_utc" else parsed
