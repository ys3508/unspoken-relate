"""Gate 4 checkpoint 1 corrections (F4-01 to F4-05), synthetic data only, in-memory native Relate.

F4-01  session admission: per-visitor and per-network quotas, slot reservation (no overshoot under
       concurrent creation), release with a reload grace, idle expiry that closes the store, no
       eviction of another visitor's session, a useful refusal with a retry time.
F4-02  a refused evidence request reports `result: refused` at the top of the command response.
F4-03  authorised and unauthorised science adoption report different results; no state change.
F4-04  readiness separates operational readiness from admission of a new session.
F4-05  the G3-05 `as_of` clarification is in the integrated code."""
from __future__ import annotations

import inspect
import json
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import _hyp as H
import _mem as M
from make_phase8_bundle import build
from test_science_engine import adoption
from test_phase8_service import change_key
from unspoken.http import server as HTTP
from unspoken.service import app as APP
from unspoken.trace import api as TRACE_API

A = M.A
TMP: Path | None = None
BUNDLE: Path | None = None


def setUpModule():
    global TMP, BUNDLE
    TMP = Path(tempfile.mkdtemp(prefix="unspoken-g4-"))
    BUNDLE = TMP / "bundle"
    build(BUNDLE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)




# ============================================================================ F4-01 / F4-04
class Admission(unittest.TestCase):
    def svc(self, **kw):
        clock = kw.pop("clock", None)
        s = APP.Service(BUNDLE, ttl_seconds=kw.pop("ttl", 900), now=(lambda: clock[0]) if clock else time.time, **kw)
        self.addCleanup(s.close)
        return s

    def test_one_browser_cannot_take_every_slot_and_may_replace_only_its_own(self):
        s = self.svc(max_sessions=6, per_visitor=2)
        other = s.create_session(visitor="visitor-bbbbbbbb", network="net-2")["data"]["token"]
        a1 = s.create_session(visitor="visitor-aaaaaaaa", network="net-1")["data"]["token"]
        a2 = s.create_session(visitor="visitor-aaaaaaaa", network="net-1")["data"]["token"]
        with self.assertRaises(APP.TooMany) as cm:
            s.create_session(visitor="visitor-aaaaaaaa", network="net-1")
        self.assertEqual((cm.exception.code, cm.exception.status), ("visitor_session_limit", 429))
        self.assertEqual(cm.exception.extra["limit"], 2)
        s.session(a2)                                   # a1 is now the least recently used
        h1 = s.sessions[a1].host
        a3 = s.create_session(visitor="visitor-aaaaaaaa", network="net-1", replace_own=True)["data"]["token"]
        self.assertNotIn(a1, s.sessions)                # its own oldest session ended, explicitly
        self.assertFalse(h1.dir.exists())               # and its store directory is gone
        self.assertEqual({a2, a3, other} - set(s.sessions), set())
        s.session(other)                                # another visitor's session is untouched

    def test_one_network_holds_at_most_half_and_others_are_still_admitted(self):
        s = self.svc(max_sessions=4, per_visitor=2)      # per_network = 2
        self.assertEqual(s.per_network, 2)
        s.create_session(visitor="visitor-cccccccc", network="net-shared")
        s.create_session(visitor="visitor-dddddddd", network="net-shared")
        with self.assertRaises(APP.TooMany) as cm:
            s.create_session(visitor="visitor-eeeeeeee", network="net-shared")
        self.assertEqual(cm.exception.code, "network_session_limit")
        self.assertGreaterEqual(cm.exception.extra["retry_after_seconds"], 15)
        s.create_session(visitor="visitor-ffffffff", network="net-other")

    def test_full_service_refuses_with_a_retry_time_and_evicts_no_one(self):
        clock = [1000.0]
        s = self.svc(max_sessions=2, clock=clock, ttl=600)
        t1 = s.create_session()["data"]["token"]
        clock[0] += 100
        t2 = s.create_session()["data"]["token"]
        with self.assertRaises(APP.Unavailable) as cm:
            s.create_session(replace_own=True)
        self.assertEqual(cm.exception.code, "session_capacity")
        self.assertEqual(cm.exception.extra["retry_after_seconds"], 501)   # t1 is idle-expired in 500 s
        self.assertEqual(set(s.sessions), {t1, t2})
        r = s.ready()
        self.assertTrue(r["ready"])                     # F4-04: operational ...
        self.assertTrue(r["serving_existing_sessions"])
        self.assertFalse(r["admission"]["accepting_new_sessions"])   # ... but not admitting
        self.assertEqual(r["admission"]["reason"], "session_capacity")
        s.end(t1)
        self.assertTrue(s.ready()["admission"]["accepting_new_sessions"])

    def test_concurrent_creation_reserves_slots_and_never_overshoots(self):
        s = self.svc(max_sessions=2, per_visitor=4)
        real = s._new_host

        def slow(scenario=None):
            time.sleep(0.3)
            return real(scenario)
        s._new_host = slow
        got, refused = [], []

        def go(i):
            try:
                got.append(s.create_session(visitor=f"visitor-{i:08d}", network=f"net-{i}")["data"]["token"])
            except APP.Unavailable as e:
                refused.append(e.code)
        th = [threading.Thread(target=go, args=(i,)) for i in range(5)]
        [t.start() for t in th]
        [t.join() for t in th]
        self.assertEqual((len(got), refused), (2, ["session_capacity"] * 3))
        self.assertEqual(len(s.sessions), 2)
        self.assertEqual(s._building, [])

    def test_a_failed_build_returns_its_slot(self):
        s = self.svc(max_sessions=1)

        def broken(scenario=None):
            raise RuntimeError("build failed")
        real, s._new_host = s._new_host, broken
        with self.assertRaises(RuntimeError):
            s.create_session()
        s._new_host = real
        s.create_session()                              # the slot was not leaked

    def test_release_keeps_a_reload_and_frees_an_abandoned_page(self):
        clock = [1000.0]
        s = self.svc(max_sessions=2, clock=clock, release_grace_seconds=45)
        reload_, gone = (s.create_session()["data"]["token"] for _ in range(2))
        h = s.sessions[gone].host
        s.release(reload_)
        s.release(gone)
        clock[0] += 10
        s.session(reload_)                              # the same tab reloaded: continues, full idle TTL again
        clock[0] += 40
        s._sweep()                                      # what the sweeper thread does on its timer
        self.assertIn(reload_, s.sessions)
        self.assertNotIn(gone, s.sessions)
        self.assertFalse(h.dir.exists())                # native Relate store closed, directory removed
        self.assertEqual(s.metrics["sessions_expired"], 1)

    def test_the_sweeper_frees_idle_sessions_without_traffic(self):
        clock = [1000.0]
        s = self.svc(max_sessions=2, clock=clock, ttl=60)
        t = s.create_session()["data"]["token"]
        s.start_sweeper(interval=0.05)
        clock[0] += 61
        for _ in range(100):
            if t not in s.sessions:
                break
            time.sleep(0.05)
        self.assertNotIn(t, s.sessions)


class HttpAdmission(unittest.TestCase):
    """The gateway's visitor and network keys are read only by a service started to trust them;
    a refusal carries `Retry-After`; readiness separates admission from liveness."""

    def serve(self, trust):
        s = APP.Service(BUNDLE, max_sessions=3, per_visitor=1)
        httpd = HTTP.serve(s, "127.0.0.1", 0, trust_gateway=trust)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close(), s.close()))
        return f"http://127.0.0.1:{httpd.server_address[1]}"

    def post(self, base, visitor):
        req = urllib.request.Request(base + "/api/1/session", data=b"{}", method="POST", headers={
            "Content-Type": "application/json", "X-Unspoken-Visitor": visitor, "X-Unspoken-Network": "net-aaaaaaaa"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.status, json.loads(r.read()), r.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read()), e.headers

    def test_trusted_keys_enforce_the_quota_with_retry_after(self):
        base = self.serve(True)
        self.assertEqual(self.post(base, "visitor-11111111")[0], 200)
        code, body, hdr = self.post(base, "visitor-11111111")
        self.assertEqual((code, body["error"]["code"]), (429, "visitor_session_limit"))
        self.assertEqual(hdr["Retry-After"], str(body["error"]["retry_after_seconds"]))
        with urllib.request.urlopen(base + "/ready", timeout=10) as r:
            ready = json.loads(r.read())
        self.assertEqual((r.status, ready["ready"], ready["admission"]["accepting_new_sessions"]), (200, True, True))

    def test_untrusted_service_ignores_the_headers(self):
        base = self.serve(False)
        self.assertEqual(self.post(base, "visitor-22222222")[0], 200)
        self.assertEqual(self.post(base, "visitor-22222222")[0], 200)


# ============================================================================ F4-02 / F4-03
class CommandResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)
        cls.tok = cls.svc.create_session()["data"]["token"]
        cls.h = cls.svc.sessions[cls.tok].host
        cls.ck = change_key(cls.h)
        cls.svc.select_actor(cls.tok, "clin-1")
        cls.rec = cls.svc.read(cls.tok, "hypotheses", {"scope": A, "change_key": cls.ck})["data"]["recommendation"]

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def cmd(self, actor, cid, kind, record):
        self.svc.select_actor(self.tok, actor)
        return self.svc.command(self.tok, {"command_id": cid, "kind": kind, "record": record}, wait_ms=60_000)["data"]

    def evreq(self, cid, kind, rec_id=None):
        return self.cmd("carer-3", cid, "evidence_request_command", H.evreq(
            cid, "rq-" + cid, "request", "carer-3", recommendation_id=[rec_id or self.rec["id"]], candidate_kind=kind,
            change_key=self.ck, family="H5"))

    def test_f402_refused_evidence_request_is_refused_at_the_top_level(self):
        r = self.evreq("cmd-g4-refused", "no_such_candidate")
        self.assertEqual((r["received"], r["outcome"], r["revision"]), (True, "accepted", "completed"))
        self.assertEqual(r["result"], "refused")
        self.assertEqual(r["effect"]["reason"], "candidate_not_executable_in_recommendation")
        self.assertEqual(r["effect"]["source"], "revision_log_this_process")
        again = self.evreq("cmd-g4-refused", "no_such_candidate")       # idempotent retry: same answer
        self.assertTrue(again["repeated_request"])
        self.assertEqual((again["result"], again["effect"]), (r["result"], r["effect"]))
        saved = list(self.h.rt.reviser.log)
        self.h.rt.reviser.log.clear()                   # as after a restart: the code is not guessed
        try:
            later = self.svc.command_status(self.tok, "cmd-g4-refused")["data"]
        finally:
            self.h.rt.reviser.log.extend(saved)
        self.assertEqual((later["result"], later["effect"]["source"]), ("unknown", "not_recorded"))

    def test_f402_the_reviewers_case_unknown_recommendation(self):
        r = self.evreq("cmd-g4-norec", "verify_device_coverage", rec_id="rec:does-not-exist@1")
        self.assertEqual(r["result"], "refused")
        self.assertEqual(r["effect"]["reason"], "recommendation_not_found_in_scope")

    def test_f402_an_opened_request_is_applied(self):
        r = self.evreq("cmd-g4-opened", "verify_device_coverage")
        self.assertEqual(r["result"], "applied")
        self.assertTrue(r["effect"]["request_version"].endswith("@1"))

    def test_f403_unauthorised_and_authorised_adoption_differ_and_refusal_changes_nothing(self):
        reg = self.svc.bundle.science_release()["registry_hash"]
        self.svc.select_actor(self.tok, "clin-1")
        before = self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})["data"]
        no = self.cmd("carer-1", "cmd-g4-adopt-no", "science_adoption", adoption(reg, by="carer-1"))
        self.assertEqual(no["outcome"], "accepted")     # journalled ...
        self.assertEqual(no["result"], "refused")       # ... but not in effect
        self.assertTrue(no["effect"]["reason"].startswith("adoption_not_authorised:"), no["effect"])
        self.assertEqual(no["effect"]["source"], "engine_rule")
        self.svc.select_actor(self.tok, "clin-1")
        mid = self.svc.read(self.tok, "hypotheses", {"scope": A, "change_key": self.ck})["data"]
        # The refused adoption is journalled, so the engine re-evaluates (a new version at a later
        # cutoff); what must not happen is the science release taking effect.
        ctx = [x.get("science_context") for x in mid["hypotheses"] if x.get("science_context")]
        self.assertTrue(ctx)
        self.assertTrue(all(c["status"].startswith("adoption_not_authorised:") for c in ctx), ctx[:1])
        self.assertFalse(any(x.get("science_context") for x in before["hypotheses"]))
        yes = self.cmd("sci-1", "cmd-g4-adopt-yes", "science_adoption", {**adoption(reg, by="sci-1", at="20:00"), "source_key": "sci-adopt-authorised"})
        self.assertEqual((yes["outcome"], yes["result"]), ("accepted", "applied"))
        retry = self.cmd("sci-1", "cmd-g4-adopt-yes", "science_adoption", {**adoption(reg, by="sci-1", at="20:00"), "source_key": "sci-adopt-authorised"})
        self.assertEqual((retry["repeated_request"], retry["result"]), (True, "applied"))

    def test_an_ordinary_report_is_applied_and_a_rejected_record_says_rejected(self):
        ok = self.cmd("carer-1", "cmd-g4-fact", "context_report", H.fact("g4-f1", "routine_change", by="carer-1"))
        self.assertEqual(ok["result"], "applied")
        bad = H.fact("g4-f2", "routine_change", by="carer-1")
        bad.pop("predicate")
        with self.assertRaises(APP.Invalid) as cm:
            self.cmd("carer-1", "cmd-g4-bad", "context_report", bad)
        self.assertEqual(cm.exception.extra["command"]["result"], "rejected")


# ============================================================================ F4-11 / F4-09 (checkpoint 2)
class GraphAndTimeouts(unittest.TestCase):
    """F4-11: POST /api/1/graph/hypothetical_diff over real HTTP (its body's `operation` reaches the
    What-if), authorised and isolated. F4-09: a call over its limit is a typed 503 with a retry time;
    a queued call is cancelled and never runs; the household is untouched."""

    @classmethod
    def setUpClass(cls):
        cls.svc = APP.Service(BUNDLE)
        cls.httpd = HTTP.serve(cls.svc, "127.0.0.1", 0)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.tok = cls.req("POST", "/api/1/session", {})[1]["data"]["token"]
        cls.req("POST", "/api/1/session/actor", {"actor_id": "analyst-1"})

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close(); cls.svc.close()

    @classmethod
    def req(cls, method, path, body=None):
        h = {"Content-Type": "application/json", **({"Authorization": "Bearer " + cls.tok} if getattr(cls, "tok", None) else {})}
        r = urllib.request.Request(cls.base + path, data=None if body is None else json.dumps(body).encode(), method=method, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=300) as resp:
                return resp.status, json.loads(resp.read()), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read()), e.headers

    def journal_len(self):
        h = self.svc.sessions[self.tok].host
        return h.call(lambda: len(h.journal))

    def test_f411_hypothetical_diff_over_http(self):
        n0 = self.journal_len()
        code, body, _ = self.req("POST", "/api/1/graph/hypothetical_diff",
                                 {"scope": A, "operation": {"kind": "baseline", "params": {}}})
        self.assertEqual(code, 200, body)
        d = body["data"]
        self.assertEqual((d["operation"], d["statement"]), ("hypothetical_diff", "a hypothetical branch, never actual history"))
        self.assertTrue(d["comparison"]["identical"], d.get("status"))      # baseline parity: the branch equals the record
        self.assertTrue(d["isolation"] and all(d["isolation"].values()), d["isolation"])
        self.assertEqual(self.journal_len(), n0)                            # the household record is untouched
        code, body, _ = self.req("POST", "/api/1/graph/hypothetical_diff",
                                 {"scope": M.B, "operation": {"kind": "baseline", "params": {}}})
        self.assertEqual((code, body["error"]["code"]), (403, "scope_not_granted"))   # authorisation preserved
        code, body, _ = self.req("POST", "/api/1/graph/hypothetical_diff", {"scope": A})
        self.assertEqual(code, 400)                                         # the What-if operation is still required

    def test_f409_a_queued_call_over_its_limit_is_cancelled_and_typed(self):
        h = self.svc.sessions[self.tok].host
        gate = threading.Event()
        h.submit(lambda: gate.wait(30))                 # the household's worker is busy
        ran = []
        real = h.product.what_if
        h.product.what_if = lambda *a, **k: (ran.append(1), real(*a, **k))[1]
        self.svc.call_timeout = 0.3
        try:
            code, body, hdr = self.req("POST", "/api/1/what_if", {"scope": A, "operation": {"kind": "baseline", "params": {}}})
        finally:
            self.svc.call_timeout = 120.0
            gate.set()
        self.assertEqual((code, body["error"]["code"]), (503, "operation_timeout"))
        self.assertFalse(body["error"]["still_running"])
        self.assertEqual(hdr["Retry-After"], "30")
        h.call(lambda: None, timeout=60)                # the worker drained
        h.product.what_if = real
        self.assertEqual(ran, [])                       # the timed-out call never ran

    def test_f409_a_running_call_over_its_limit_finishes_in_isolation(self):
        n0 = self.journal_len()
        self.svc.call_timeout = 0.3                     # a real What-if takes seconds
        try:
            code, body, _ = self.req("POST", "/api/1/what_if", {"scope": A, "operation": {"kind": "baseline", "params": {}}})
        finally:
            self.svc.call_timeout = 120.0
        self.assertEqual((code, body["error"]["code"], body["error"]["still_running"]), (503, "operation_timeout", True))
        h = self.svc.sessions[self.tok].host
        h.call(lambda: None, timeout=300)               # it finished on the worker; its branch cleaned itself up
        self.assertEqual(self.journal_len(), n0)
        code, _, _ = self.req("GET", "/api/1/session")  # the session still serves
        self.assertEqual(code, 200)


# ============================================================================ F4-05
class Documentation(unittest.TestCase):
    def test_g305_as_of_clarification_is_restored(self):
        doc = inspect.getdoc(TRACE_API.ReadAPI.investigation_findings)
        self.assertIn("`as_of` refers to when\nthe execute-derived finding became available", doc)


if __name__ == "__main__":
    unittest.main()
