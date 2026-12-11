"""Recovery drill child (not a test module). Runs a persistent service on DATA_DIR, sends one
command, and stops dead at one crash point: it prints CRASH_POINT_REACHED and blocks until the
parent kills it with SIGKILL. Nothing here changes engine behaviour; the hook only blocks.

Usage: p8_crash_child.py BUNDLE_DIR DATA_DIR POINT COMMAND_JSON
POINT:
  after_journal         the record is in the journal; the store write has not happened
  before_command_done   the engine has applied it; the command log's done row is not written
  during_revision       a revision change is claimed (durably in flight) and not completed
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "src")]

from unspoken.service import app as APP  # noqa: E402


def block():
    print("CRASH_POINT_REACHED", flush=True)
    threading.Event().wait()             # until SIGKILL


def main(bundle: str, data: str, point: str, command: str) -> None:
    body = json.loads(command)
    svc = APP.Service(bundle, mode="persistent", data_dir=data)
    tok = svc.create_session()["data"]["token"]
    svc.select_actor(tok, body.pop("_actor"))
    h, clog = svc.shared, svc._logs[id(svc.shared)]
    if point == "after_journal":
        h.store.apply = lambda *a, **k: block()
    elif point == "before_command_done":
        clog.put = lambda row: block()
    elif point == "during_revision":
        claim = h.store.queue_claim               # the real claim runs: the change is durably in flight

        def claimed_then_block(*a, **k):
            out = claim(*a, **k)
            if out:
                block()
            return out
        h.store.queue_claim = claimed_then_block
    else:
        raise SystemExit(f"unknown point {point}")
    print("COMMAND_SENT", flush=True)
    svc.command(tok, body, wait_ms=0)
    time.sleep(600)                      # during_revision: the drain blocks on the owner thread


if __name__ == "__main__":
    main(*sys.argv[1:5])
