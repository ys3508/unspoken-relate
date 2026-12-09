"""Errors raised by contract validation. Every error carries a stable reason code."""
from __future__ import annotations


class ContractError(ValueError):
    """A record or value does not meet its contract."""

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)
