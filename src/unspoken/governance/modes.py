"""Operating modes. Two are implemented; two are defined and refused."""
from __future__ import annotations

from ..contracts import enums as E
from ..contracts.errors import ContractError


def require_enabled(mode: str) -> str:
    if mode not in E.MODES:
        raise ContractError("bad_enum:mode", repr(mode))
    if mode not in E.ENABLED_MODES:
        raise ContractError("mode_blocked", f"{mode} is not available: it needs consent, safety and governance review")
    return mode


def check_namespace(mode: str, namespace: str) -> None:
    """Synthetic identifiers live only in synthetic stores, and nothing else lives there."""
    synthetic = namespace == E.SYNTHETIC_NAMESPACE
    if synthetic != (mode in E.SYNTHETIC_MODES):
        raise ContractError("mode_mismatch", f"namespace {namespace!r} cannot be written to a {mode} store")
