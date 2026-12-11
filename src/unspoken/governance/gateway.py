"""The Authorization Gateway.

Relate has no users, roles or privileges, so authorisation is enforced here, in the one
process that owns a store. Every read, write, export, language-model query, share, raw query,
branch and backup needs a Grant issued by this gateway, and every store method checks the
grant it is given. The same rules apply to a store's journal, access log, backups and what-if
branches, because a Resource carries the mode of the store it belongs to.

The rule table below is policy version `gateway-policy/0`: a research parameter, not a
reviewed access policy.
"""
from __future__ import annotations

import datetime as dt
import json
import weakref
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ..contracts import enums as E

POLICY_VERSION = "gateway-policy/0"
ROLES = ("resident", "caregiver", "researcher", "device_admin", "system_ingest", "system_engine", "offline_scorer")
ACTIONS = ("read", "write", "export", "llm_query", "share", "raw_query", "branch", "backup", "admin")
RESOURCE_KINDS = ("store", "journal", "access_log", "backup", "branch")
RECORD_KINDS = ("registry", "observation", "coverage", "context_fact", "label", "derived", "queue")
RESEARCH_PURPOSES = ("research_replay", "engineering_test")


class AccessDenied(PermissionError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


@dataclass(frozen=True)
class Actor:
    actor_id: str
    role: str


@dataclass(frozen=True)
class Resource:
    store_id: str
    mode: str
    store_role: str = "authoritative"
    kind: str = "store"
    record_kinds: frozenset[str] = frozenset()
    scope_ids: frozenset[str] | None = None      # None means "not limited to named subjects"
    purpose: str = ""


@dataclass(frozen=True)
class ConsentGrant:
    """Permission from a data subject for one actor or role, one purpose and named scopes."""
    scope_id: str
    purpose: str
    record_kinds: frozenset[str]
    effective_from: dt.datetime
    effective_to: dt.datetime | None = None
    actor_id: str | None = None
    actor_role: str | None = None
    revoked_at: dt.datetime | None = None        # Revoke Access: this actor loses access


@dataclass(frozen=True)
class Grant:
    """Issued only by `Gateway.authorise`. The seal is unique to one issue: a copy of a grant
    with any field changed (for example by `dataclasses.replace`) no longer verifies."""
    actor: Actor
    action: str
    resource: Resource
    policy_version: str
    issued_at: dt.datetime
    _seal: object = field(repr=False, compare=False, default=None)


class _Seal:
    __slots__ = ("__weakref__",)


class Gateway:
    def __init__(self, *, clock: Callable[[], dt.datetime], consents: list[ConsentGrant] | None = None,
                 withdrawn: dict[str, dt.datetime] | None = None, log_path: str | Path | None = None) -> None:
        self._clock = clock
        self._consents = list(consents or [])
        self._withdrawn = dict(withdrawn or {})   # scope_id -> time of Withdraw Consent
        self._log_path = Path(log_path) if log_path else None
        # seal -> exactly what was authorised. Weak keys: a grant nobody holds any more is forgotten.
        self._issued: weakref.WeakKeyDictionary[_Seal, tuple] = weakref.WeakKeyDictionary()
        self.decisions: list[dict] = []

    # -- state changes that are themselves privacy operations -------------------------------
    def add_consent(self, grant: ConsentGrant) -> None:
        self._consents.append(grant)

    def revoke_access(self, scope_id: str, *, actor_id: str | None = None, actor_role: str | None = None) -> int:
        """Revoke Access: end one actor's or role's permission. Processing for the subject continues."""
        now, n = self._clock(), 0
        for i, c in enumerate(self._consents):
            if c.scope_id == scope_id and c.revoked_at is None and (c.actor_id, c.actor_role) == (actor_id, actor_role):
                self._consents[i] = ConsentGrant(**{**c.__dict__, "revoked_at": now})
                n += 1
        return n

    def withdraw_consent(self, scope_id: str) -> None:
        """Withdraw Consent: stop all further processing and reading for this subject. What is
        already stored stays until an Erasure, which is a separate operation."""
        self._withdrawn.setdefault(scope_id, self._clock())

    def load_withdrawn(self, scope_id: str, at: dt.datetime) -> None:
        """A store tells its gateway about withdrawals it has on record, when it is opened."""
        self._withdrawn.setdefault(scope_id, at)

    def is_withdrawn(self, scope_id: str) -> bool:
        # A withdrawal on record is in force whatever this gateway's clock says: the time is
        # kept for the record only, so a slow or replayed clock cannot reopen access.
        return scope_id in self._withdrawn

    # -- decisions -------------------------------------------------------------------------
    def authorise(self, actor: Actor, action: str, resource: Resource) -> Grant:
        now = self._clock()
        allow, code = self._decide(actor, action, resource, now)
        self._log(now, actor, action, resource, allow, code)
        if not allow:
            raise AccessDenied(code, f"{actor.role} may not {action} {resource.kind} of a {resource.mode} store")
        seal = _Seal()
        self._issued[seal] = (actor, action, resource, POLICY_VERSION, now)
        return Grant(actor, action, resource, POLICY_VERSION, now, seal)

    def verify(self, grant: Grant, action: str, *, store_id: str, mode: str,
               record_kinds: frozenset[str] = frozenset(), scope_ids: frozenset[str] | None = None) -> None:
        """Called by a store on every operation. Re-evaluates the policy, so a revocation or
        withdrawal takes effect on the next call, not when the grant expires."""
        if not isinstance(grant, Grant) or not self._sealed(grant):
            raise AccessDenied("no_valid_grant", "grant was not issued by this store's gateway")
        r = grant.resource
        if grant.action != action or r.store_id != store_id or r.mode != mode:
            raise AccessDenied("grant_mismatch", f"grant is for {grant.action} on {r.store_id}")
        if not record_kinds <= r.record_kinds:
            raise AccessDenied("record_kind_not_granted", str(sorted(record_kinds - r.record_kinds)))
        if r.scope_ids is not None and (scope_ids is None or not scope_ids <= r.scope_ids):
            raise AccessDenied("scope_not_granted", "request names a subject outside the grant")
        probe = Resource(r.store_id, r.mode, r.store_role, r.kind, record_kinds or r.record_kinds,
                         scope_ids if scope_ids is not None else r.scope_ids, r.purpose)
        allow, code = self._decide(grant.actor, action, probe, self._clock())
        if not allow:
            self._log(self._clock(), grant.actor, action, probe, False, code)
            raise AccessDenied(code, "policy no longer permits this operation")

    def _sealed(self, grant: Grant) -> bool:
        issued = self._issued.get(grant._seal) if isinstance(grant._seal, _Seal) else None
        return issued == (grant.actor, grant.action, grant.resource, grant.policy_version, grant.issued_at)

    def _decide(self, actor: Actor, action: str, r: Resource, now: dt.datetime) -> tuple[bool, str]:
        if actor.role not in ROLES or action not in ACTIONS or r.kind not in RESOURCE_KINDS:
            return False, "unknown_role_action_or_resource"
        if not r.record_kinds <= frozenset(RECORD_KINDS):
            return False, "unknown_record_kind"
        if r.mode not in E.ENABLED_MODES:
            return False, "mode_blocked"
        synthetic = r.mode in E.SYNTHETIC_MODES
        if action in ("export", "llm_query", "share"):
            if not synthetic:
                return False, "non_synthetic_export_blocked"
            ok = actor.role in (("researcher",) if action == "share" else ("researcher", "system_engine"))
            return ok, "ok" if ok else "role_cannot_" + action
        if action == "raw_query":
            ok = synthetic and actor.role == "researcher"
            return ok, "ok" if ok else "raw_query_blocked"
        if action in ("branch", "backup"):
            if not synthetic:
                return False, "pending_governance_review"
            ok = actor.role in ("researcher", "system_engine")
            return ok, "ok" if ok else "role_cannot_" + action
        if action == "admin":
            ok = actor.role == "system_engine"
            return ok, "ok" if ok else "role_cannot_admin"
        if r.scope_ids:
            gone = sorted(s for s in r.scope_ids if s in self._withdrawn)
            if gone:
                return False, "consent_withdrawn"
        if action == "write":
            ok = actor.role in ("system_ingest", "system_engine")
            return ok, "ok" if ok else "role_cannot_write"
        # read
        if "label" in r.record_kinds:
            ok = actor.role == "offline_scorer" and r.purpose == "offline_scoring"
            return ok, "ok" if ok else "label_partition"
        if actor.role in ("system_ingest", "system_engine"):
            return True, "ok"
        if actor.role == "researcher":
            ok = r.purpose in RESEARCH_PURPOSES
            return ok, "ok" if ok else "purpose_not_permitted"
        if actor.role == "device_admin":
            ok = bool(r.record_kinds) and r.record_kinds <= frozenset({"coverage", "registry"})
            return ok, "ok" if ok else "device_admin_scope"
        if actor.role in ("resident", "caregiver"):
            if not r.scope_ids:
                return False, "subject_scope_required"
            for s in r.scope_ids:
                if not any(self._covers(c, actor, r, s, now) for c in self._consents):
                    return False, "no_consent"
            return True, "ok"
        return False, "role_cannot_read"

    @staticmethod
    def _covers(c: ConsentGrant, actor: Actor, r: Resource, scope_id: str, now: dt.datetime) -> bool:
        return (c.scope_id == scope_id and c.purpose == r.purpose and r.record_kinds <= c.record_kinds
                and (c.actor_id == actor.actor_id or (c.actor_id is None and c.actor_role == actor.role))
                and c.effective_from <= now and (c.effective_to is None or now < c.effective_to)
                and (c.revoked_at is None or now < c.revoked_at))

    def _log(self, now: dt.datetime, actor: Actor, action: str, r: Resource, allow: bool, code: str) -> None:
        row = {"at": now.isoformat(), "actor_id": actor.actor_id, "role": actor.role, "action": action,
               "store_id": r.store_id, "mode": r.mode, "kind": r.kind, "record_kinds": sorted(r.record_kinds),
               "n_scopes": None if r.scope_ids is None else len(r.scope_ids), "purpose": r.purpose,
               "allow": allow, "code": code, "policy_version": POLICY_VERSION}
        self.decisions.append(row)
        if self._log_path:
            with self._log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, sort_keys=True) + "\n")
