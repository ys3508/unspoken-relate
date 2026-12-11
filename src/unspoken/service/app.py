"""The application service (Phase 8B/8C): sessions, actors, grants, command dispatch.

It wires the engine to a transport and adds no business rule:
- Sessions (R36 / ADR-04) hold a lease on a store host. `ephemeral`: each session gets its own
  in-memory household built from the release bundle, discarded on expiry, reset or end.
  `persistent`: one file-backed household outlives sessions; reset is not offered.
- Authorisation (R37): a session holds the bundle's synthetic actor set and selects one actor.
  The service asks the gateway for each read grant; the client never supplies one. The service
  may refuse earlier than the engine (an actor outside its own households, a record naming a
  different actor), never later and never more permissively. Identity is
  `synthetic_unauthenticated` in every response.
- Commands (R35 / R38 / ADR-03 / ADR-08) are journalled ingest records (or the existing privacy
  and requeue operations). Each carries a client `command_id`; the same id with the same body
  returns the stored outcome without a new journal entry, a different body is a conflict. After a
  command the host drains the durable queue; a request may wait for it, bounded.
- Logs (R45) carry ids, kinds, outcomes and timings only: no evidence values, no subject keys.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..contracts import ids
from ..governance.gateway import AccessDenied
from ..product import versions as V
from ..product.api import InvalidRequest
from ..product.manifest import manifest
from .bundle import Actor, Bundle
from .host import StoreHost

log = logging.getLogger("unspoken.service")

WAIT_DEFAULT_MS, WAIT_CAP_MS = 2000, 10_000
IDENTITY = "synthetic_unauthenticated"
# command kind -> (entity types, request kind or None, the record field naming the acting actor)
COMMANDS: dict[str, tuple[tuple[str, ...], str | None, dict[str, str]]] = {
    "evidence_request_command": (("evidence_request",), None, {"evidence_request": "actor_id"}),
    "care_event_command": (("care_event",), None, {"care_event": "actor_id"}),
    "baseline_approval": (("request",), "baseline_approval", {"request": "approver_id"}),
    "science_adoption": (("request",), "science_adoption", {"request": "adopted_by"}),
    "context_report": (("context_fact",), None, {"context_fact": "reported_by"}),
    "verification_command": (("coverage_verification", "placement_verification", "independence_verification"), None,
                             {"coverage_verification": "verifier_id", "placement_verification": "verifier_id",
                              "independence_verification": "verifier_id"}),
}
PRIVACY_COMMANDS = ("withdraw_consent", "erasure")
OPERATOR_COMMANDS = ("requeue_change",)
ALL_COMMANDS = tuple(COMMANDS) + PRIVACY_COMMANDS + OPERATOR_COMMANDS


class ServiceError(Exception):
    status = 500
    code = "internal_error"

    def __init__(self, code: str | None = None, message: str = "", **extra) -> None:
        super().__init__(message or code or self.code)
        self.code = code or self.code
        self.message = message
        self.extra = extra


class SessionInvalid(ServiceError):
    status, code = 401, "session_invalid"


class Refused(ServiceError):
    status, code = 403, "refused"


class NotFound(ServiceError):
    status, code = 404, "not_found"


NOT_FOUND_IN_SCOPE = "not_found_in_scope"   # the engine's own code (hypothesis/requests.py)


class Conflict(ServiceError):
    status, code = 409, "command_conflict"


class Invalid(ServiceError):
    status, code = 422, "invalid"


class BadRequest(ServiceError):
    status, code = 400, "bad_request"


class Unavailable(ServiceError):
    status, code = 503, "unavailable"


@dataclass
class Session:
    token: str
    created: float
    expires: float
    host: StoreHost
    actor: Actor | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


def body_hash(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def parse_time(v) -> dt.datetime | None:
    if v in (None, ""):
        return None
    try:
        t = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError as e:
        raise BadRequest("invalid_time", str(v)) from e
    if t.tzinfo is None:
        raise BadRequest("time_without_zone", str(v))
    return t.astimezone(dt.timezone.utc)


class CommandLog:
    """command_id -> stored outcome, per store (R38). Persistent hosts append it to a file next to
    the journal, so an interrupted request is resolved by re-sending the same id after a restart."""

    def __init__(self, path: Path | None) -> None:
        self.path = path
        self.rows: dict[str, dict] = {}
        self.lock = threading.Lock()
        if path is not None and path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.rows[r["command_id"]] = r

    def get(self, cid: str) -> dict | None:
        return self.rows.get(cid)

    def put(self, row: dict) -> None:
        self.rows[row["command_id"]] = row
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, sort_keys=True) + "\n")
                f.flush()
                import os
                os.fsync(f.fileno())


class Service:
    def __init__(self, bundle_dir: str | Path, *, mode: str = "ephemeral", data_dir: str | Path | None = None,
                 ttl_seconds: int = 1800, max_sessions: int = 8, wait_default_ms: int = WAIT_DEFAULT_MS,
                 wait_cap_ms: int = WAIT_CAP_MS, now=time.time) -> None:
        if mode not in ("ephemeral", "persistent"):
            raise ValueError("mode must be ephemeral or persistent")
        if mode == "persistent" and data_dir is None:
            raise ValueError("persistent mode needs a data directory")
        self.bundle = Bundle(bundle_dir)
        self.mode, self.ttl, self.max_sessions = mode, ttl_seconds, max_sessions
        self.wait_default, self.wait_cap = wait_default_ms, wait_cap_ms
        self.now = now
        self.engine = V.engine_commit()
        self.sessions: dict[str, Session] = {}
        self._lock = threading.Lock()
        self._logs: dict[int, CommandLog] = {}
        self.started = self.now()
        self.metrics = {"commands": 0, "command_seconds": 0.0, "reads": 0, "refusals": 0, "sessions_created": 0,
                        "sessions_expired": 0}
        self.shared: StoreHost | None = None
        if mode == "persistent":
            d = Path(data_dir)
            d.mkdir(parents=True, exist_ok=True)
            self.shared = StoreHost(self.bundle, name="household", directory=d, provenance=self.provenance)
            self._logs[id(self.shared)] = CommandLog(d / "commands.jsonl")

    # ---------------------------------------------------------------- provenance and discovery
    def provenance(self) -> dict:
        return V.provenance(engine=self.engine, science_release=self.bundle.science_release(),
                            fixture=self.bundle.fixture())

    def envelope(self, kind: str, data: Any, *, contract: str = V.API) -> dict:
        return {"contract": contract, "kind": kind, "synthetic": True, "identity": IDENTITY, "data": data,
                "provenance": self.provenance()}

    def version(self) -> dict:
        return self.envelope("version", {**self.provenance(), "mode": self.mode, "bundle": self.bundle.describe()})

    def capabilities(self) -> dict:
        return self.envelope("capabilities", manifest(has_registry=self.bundle.has_registry,
                                                      commands=list(ALL_COMMANDS), mode=self.mode))

    def health(self) -> dict:
        return {"status": "ok", "uptime_seconds": round(self.now() - self.started, 1)}

    def ready(self) -> dict:
        """Ready when the persistent store (if any) answers and its queue holds no parked work
        older than nothing: parked changes are reported, not hidden."""
        out = {"mode": self.mode, "sessions": len(self.sessions), "max_sessions": self.max_sessions}
        if self.shared is not None:
            try:
                q = self.shared.call(self.shared.queue_metrics, timeout=10)
            except Exception as e:                 # not ready: report the class only
                return {**out, "ready": False, "reason": type(e).__name__}
            out.update(ready=True, queue=q)
        else:
            out["ready"] = True
        return out

    def metrics_view(self) -> dict:
        hosts = [s.host for s in self.sessions.values()] + ([self.shared] if self.shared else [])
        return {**self.metrics, "sessions": len(self.sessions), "host_queue_lengths": [h.queue_length() for h in hosts],
                "last_drains": [h.last_drain for h in hosts if h.last_drain]}

    # ---------------------------------------------------------------- sessions
    def _sweep(self) -> None:
        t = self.now()
        with self._lock:
            dead = [k for k, s in self.sessions.items() if s.expires <= t]
            gone = [self.sessions.pop(k) for k in dead]
        for s in gone:
            self.metrics["sessions_expired"] += 1
            if s.host is not self.shared:
                self._logs.pop(id(s.host), None)
                s.host.close()

    def _new_host(self) -> StoreHost:
        h = StoreHost(self.bundle, name="household", provenance=self.provenance)
        self._logs[id(h)] = CommandLog(None)
        return h

    def create_session(self) -> dict:
        self._sweep()
        with self._lock:
            if len(self.sessions) >= self.max_sessions:
                raise Unavailable("session_capacity", "too many sessions; retry later")
        host = self.shared or self._new_host()
        t = self.now()
        s = Session(secrets.token_urlsafe(32), t, t + self.ttl, host)
        with self._lock:
            self.sessions[s.token] = s
        self.metrics["sessions_created"] += 1
        log.info(json.dumps({"event": "session_created", "mode": self.mode, "build_seconds": host.build_seconds}))
        return self.envelope("session", self._session_view(s) | {"token": s.token})

    def _session_view(self, s: Session) -> dict:
        return {"expires_at": dt.datetime.fromtimestamp(s.expires, dt.timezone.utc).isoformat(),
                "actors": [a.public() for a in sorted(self.bundle.actors.values(), key=lambda a: a.actor_id)],
                "actor": s.actor.public() if s.actor else None, "fixture": self.bundle.fixture(), "mode": self.mode,
                "identity": IDENTITY, "store_build_seconds": s.host.build_seconds}

    def session(self, token: str | None) -> Session:
        self._sweep()
        s = self.sessions.get(token or "")
        if s is None:
            raise SessionInvalid("session_invalid", "no such session or it has expired")
        return s

    def select_actor(self, token: str, actor_id: str) -> dict:
        s = self.session(token)
        a = self.bundle.actors.get(actor_id)
        if a is None:
            raise NotFound("unknown_actor")
        s.actor = a
        return self.envelope("session", self._session_view(s))

    def reset(self, token: str) -> dict:
        s = self.session(token)
        if self.mode == "persistent":
            raise Refused("reset_not_available_in_persistent_mode")
        old = s.host
        s.host = self._new_host()
        s.actor = None
        self._logs.pop(id(old), None)
        old.close()
        return self.envelope("session", self._session_view(s))

    def end(self, token: str) -> dict:
        s = self.session(token)
        with self._lock:
            self.sessions.pop(token, None)
        if s.host is not self.shared:
            self._logs.pop(id(s.host), None)
            s.host.close()
        return self.envelope("session_ended", {"ended": True})

    def close(self) -> None:
        for k in list(self.sessions):
            try:
                self.end(k)
            except ServiceError:
                pass
        if self.shared is not None:
            self.shared.close()

    # ---------------------------------------------------------------- reads
    def _actor(self, s: Session) -> Actor:
        if s.actor is None:
            raise Refused("no_actor_selected")
        return s.actor

    @staticmethod
    def _scope(a: Actor, scope_id: str | None) -> str:
        if not scope_id:
            raise BadRequest("missing_parameter:scope")
        if scope_id not in a.scopes:
            # the engine's own code: it does not say whether the household exists
            raise Refused("scope_not_granted")
        return scope_id

    def read(self, token: str, kind: str, params: dict) -> dict:
        """One read for the session's selected actor. Runs on the store's owner thread."""
        s = self.session(token)
        a = self._actor(s)
        p = dict(params)
        if kind == "care_policy":
            return self._call(s, lambda: s.host.product.care_policy(_need(p, "policy_id"), _need(p, "version")))
        if kind == "whatif_schemas":
            return self.envelope("whatif_schemas", s.host.product.whatif_schemas(), contract=V.PRODUCT)
        scope = self._scope(a, p.pop("scope", None))
        as_of = parse_time(p.pop("as_of", None))
        labels = kind == "label_audit"
        h = s.host

        def run():
            g = h.read_grant(a, scope, labels=labels)
            pr = h.product
            if kind in ("observation_assessment", "assessment_history", "coverage"):
                args = (scope, _need(p, "property"), _need(p, "space"), parse_time(_need(p, "start")),
                        parse_time(_need(p, "end")), parse_time(_need(p, "cutoff")))
                kw = {"as_of": as_of} if kind == "observation_assessment" and as_of else {}
                return pr.read(kind, g, *args, **kw)
            if kind == "monitoring_summary":
                return pr.read(kind, g, scope, parse_time(_need(p, "start")), parse_time(_need(p, "end")),
                               parse_time(_need(p, "cutoff")))
            if kind == "explain":
                return pr.read(kind, g, _need(p, "version_id"), scope)
            if kind in ("memory_objects", "care"):
                return pr.read(kind, g, _need(p, "request_id"), scope, as_of=as_of)
            if kind in ("hypotheses", "investigation_findings"):
                return pr.read(kind, g, _need(p, "change_key"), scope, as_of=as_of)
            if kind == "evidence_requests":
                return pr.read(kind, g, _need(p, "change_key"), scope)
            if kind == "hypothesis_history":
                return pr.read(kind, g, _need(p, "logical_id"), scope)
            if kind == "care_case_history":
                return pr.read(kind, g, _need(p, "case_key"), scope)
            if kind in ("lineage", "receipt"):
                return pr.read(kind, g, _need(p, "version_id"), scope)
            if kind == "shared_ancestry":
                return pr.read(kind, g, _list(_need(p, "version_ids")), scope)
            if kind == "science_registry":
                q = _need(p, "query")
                return pr.science_registry(g, scope, q, **{k: v for k, v in p.items() if k != "query"})
            if kind == "science_applicability":
                return pr.science_applicability(g, scope, _need(p, "scenario"), prop=p.get("property"))
            if kind == "inference_check":
                return pr.inference_check(g, scope, prop=p.get("property"), promotion=_need(p, "promotion"))
            if kind == "self_audit":
                return pr.self_audit(g, scope, cutoff=parse_time(_need(p, "cutoff")))
            if kind == "comparable_episodes":
                return pr.comparable_episodes(g, scope, _need(p, "change_id"))
            if kind == "label_audit":
                return pr.label_audit(g, scope)
            raise NotFound("unknown_read")
        return self._call(s, run)

    def post(self, token: str, kind: str, body: dict) -> dict:
        """POST reads: What-if, capability planning and typed graph queries (bodies, not queries)."""
        s = self.session(token)
        a = self._actor(s)
        if not isinstance(body, dict):
            raise BadRequest("body_must_be_an_object")
        b = dict(body)
        scope = self._scope(a, b.pop("scope", None))
        h = s.host

        def run():
            g = h.read_grant(a, scope)
            pr = h.product
            if kind == "what_if":
                return pr.what_if(g, scope, _need(b, "operation"))
            if kind == "capability_plan":
                return pr.capability_plan(g, scope, _need(b, "candidates"), cutoff=parse_time(_need(b, "cutoff")),
                                          evidence_quality=b.get("evidence_quality"))
            if kind.startswith("graph:"):
                op = kind.split(":", 1)[1]
                for k in ("as_of_a", "as_of_b"):
                    if k in b:
                        b[k] = parse_time(b[k])
                return pr.graph(g, scope, op, **b)
            raise NotFound("unknown_operation")
        return self._call(s, run)

    def _call(self, s: Session, fn) -> dict:
        t0 = time.perf_counter()
        try:
            out = s.host.call(fn)
            self.metrics["reads"] += 1
            return out
        except AccessDenied as e:
            if e.code == "scope_not_granted":
                # The household itself was checked before the call (`_scope`) and the grant names only
                # it, so this refusal means a requested id belongs to another household. It gets the
                # same answer as an id that does not exist: neither its existence nor any count leaks.
                raise NotFound(NOT_FOUND_IN_SCOPE) from None
            self.metrics["refusals"] += 1
            raise Refused(e.code) from None
        except LookupError:
            raise NotFound(NOT_FOUND_IN_SCOPE) from None
        except InvalidRequest as e:
            raise BadRequest(e.code) from None
        except ValueError as e:
            code = getattr(e, "code", "invalid_parameter")
            if str(code).startswith("unknown_reference"):
                raise NotFound(NOT_FOUND_IN_SCOPE) from None     # a missing id: answered like a foreign one
            raise BadRequest(code) from None
        finally:
            log.info(json.dumps({"event": "read", "seconds": round(time.perf_counter() - t0, 4)}))

    # ---------------------------------------------------------------- commands
    def command(self, token: str, body: dict, *, wait_ms: int | None = None) -> dict:
        s = self.session(token)
        a = self._actor(s)
        if not isinstance(body, dict):
            raise BadRequest("body_must_be_an_object")
        cid, kind = body.get("command_id"), body.get("kind")
        if not isinstance(cid, str) or not 8 <= len(cid) <= 128:
            raise BadRequest("command_id_required")
        if kind not in ALL_COMMANDS:
            raise BadRequest("unknown_command_kind")
        wait = self.wait_default if wait_ms is None else max(0, min(int(wait_ms), self.wait_cap))
        clog = self._logs[id(s.host)]
        digest = body_hash(body)
        t0 = time.perf_counter()
        with clog.lock:
            prior = clog.get(cid)
            if prior is not None:
                if prior["body_sha256"] != digest:
                    raise Conflict("command_conflict", "this command_id was used with a different body")
                return self._command_view(s, prior, wait, duplicate_request=True)
            if kind in COMMANDS:
                row = self._ingest_command(s, a, cid, kind, body)
            elif kind in PRIVACY_COMMANDS:
                row = self._privacy_command(s, a, cid, kind, body)
            else:
                row = self._requeue_command(s, a, cid, body)
            row |= {"command_id": cid, "kind": kind, "actor_id": a.actor_id, "body_sha256": digest,
                    "at": dt.datetime.now(dt.timezone.utc).isoformat()}
            clog.put(row)
        self.metrics["commands"] += 1
        self.metrics["command_seconds"] += time.perf_counter() - t0
        log.info(json.dumps({"event": "command", "kind": kind, "outcome": row.get("outcome"),
                             "seconds": round(time.perf_counter() - t0, 4)}))
        return self._command_view(s, row, wait, duplicate_request=False)

    def _ingest_command(self, s: Session, a: Actor, cid: str, kind: str, body: dict) -> dict:
        types, req_kind, actor_field = COMMANDS[kind]
        rec = body.get("record")
        if not isinstance(rec, dict):
            raise BadRequest("record_required")
        et = rec.get("entity_type")
        if et not in types or (req_kind is not None and rec.get("request_kind") != req_kind):
            raise Invalid("record_not_of_command_kind")
        named = rec.get(actor_field[et])
        if named != a.actor_id:
            raise Refused("record_actor_is_not_the_session_actor")
        ss = rec.get("subject_scope") or {}
        try:
            scope = ids.make(rec.get("dataset_id", ""), rec.get("release", ""), ss.get("kind", ""), ss.get("key", ""))
        except Exception:
            raise Invalid("invalid_subject_scope") from None
        if scope not in a.scopes:
            raise Refused("scope_not_granted")
        h = s.host
        out = h.call(lambda: h.rt.offer(rec)[0])
        row = {"outcome": out.outcome, "reason": out.reason or None, "journal_seq": out.seq or None,
               "node_id": out.node_id}
        if out.outcome in ("accepted", "corrected"):
            row["drain"] = True
            h.submit(h.drain)                       # the existing worker, on the owner thread
        return row

    def _privacy_command(self, s: Session, a: Actor, cid: str, kind: str, body: dict) -> dict:
        """Withdraw Consent and Erasure act on the session's store through the existing privacy
        operations. Only the household's own synthetic resident may ask for them here."""
        from ..governance import privacy as PV
        scope = body.get("scope")
        if a.role != "resident" or scope not in a.scopes:
            raise Refused("privacy_command_needs_the_households_resident")
        h = s.host

        def run():
            g = h.engine_grant("admin", kinds=frozenset())
            if kind == "withdraw_consent":
                PV.withdraw_consent(h.store, h.journal, h.gw, g, scope)
                return {"outcome": "applied", "reason": "withdraw_consent", "journal_seq": len(h.journal)}
            res = PV.erase_scope(h.store, h.journal, h.gw, g, scope)
            return {"outcome": "applied", "reason": "erasure", "journal_seq": len(h.journal),
                    "tombstone_counts": {k: v for k, v in res.items() if isinstance(v, int)}}
        return h.call(run)

    def _requeue_command(self, s: Session, a: Actor, cid: str, body: dict) -> dict:
        """Explicit, scoped requeue authorisation (Gate 2 C15b): one parked change, a reason, and the
        operator's journalled `requeue_change` grant, all checked by `observability.recovery`."""
        from ..observability import recovery as RC
        change_id, reason = body.get("change_id"), body.get("reason")
        if not isinstance(change_id, str) or not change_id:
            raise BadRequest("change_id_required")
        h = s.host

        def run():
            r = RC.requeue(h.store, h.engine_grant(), h.engine_grant("write"), change_id, operator_id=a.actor_id,
                           reason=reason or "", now=h.bundle.gateway_time)
            if r["requeued"]:
                h.submit(h.drain)
            return {"outcome": "requeued" if r["requeued"] else "refused", "reason": r["reason"], "drain": r["requeued"]}
        return h.call(run)

    def _command_view(self, s: Session, row: dict, wait_ms: int, *, duplicate_request: bool) -> dict:
        h = s.host
        waited = 0.0
        revision = None
        if row.get("journal_seq") and row.get("outcome") in ("accepted", "corrected"):
            t0 = time.perf_counter()
            deadline = t0 + wait_ms / 1000.0
            while True:
                revision = h.call(lambda: h.revision_of(row["journal_seq"]))
                if revision["state"] not in ("pending",) or time.perf_counter() >= deadline:
                    break
                time.sleep(min(0.05, max(0.0, deadline - time.perf_counter())))
            waited = time.perf_counter() - t0
        elif row.get("kind") == "requeue_change" and row.get("outcome") == "requeued":
            revision = {"state": "pending", "note": "requeued change drains on the store's worker"}
        view = {k: row.get(k) for k in ("command_id", "kind", "outcome", "reason", "journal_seq", "node_id",
                                        "actor_id", "tombstone_counts") if row.get(k) is not None}
        view.update(revision=None if revision is None else revision["state"], revision_detail=revision,
                    repeated_request=duplicate_request, waited_ms=round(waited * 1000),
                    wait_cap_ms=self.wait_cap)
        if row.get("outcome") == "rejected":
            raise Invalid("record_rejected", "the ingestor refused the record", refusal=row.get("reason"),
                          command=view)
        return self.envelope("command", view)

    def command_status(self, token: str, command_id: str) -> dict:
        s = self.session(token)
        row = self._logs[id(s.host)].get(command_id or "")
        if row is None:
            raise NotFound("unknown_command")
        try:
            return self._command_view(s, row, 0, duplicate_request=True)
        except Invalid as e:
            return self.envelope("command", e.extra.get("command"))


def _need(p: dict, k: str):
    v = p.get(k)
    if v in (None, "", []):
        raise BadRequest(f"missing_parameter:{k}")
    return v


def _list(v) -> list[str]:
    if isinstance(v, list):
        return v
    return [x for x in str(v).split(",") if x]
