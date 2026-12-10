"""Child process for the crash and ownership tests. Not a test module.

    _child.py kill <dir> <k>      ingest k fixture records, then die without closing anything
    _child.py gap <dir> <k>       die after record k is in the journal and before it is in the store
    _child.py open <dir> <kind>   try to open a store that another process holds
    _child.py erase <dir> <point> load the fixture plus a canary, erase home-a, die at <point>
    _child.py withdraw <dir> -    load the fixture, withdraw home-a, die after the journal entry
"""
import os
import sys
from pathlib import Path

import _support as S
from unspoken.store.base import Store, StoreError

what, tmp, arg = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
if what == "open":
    try:
        S.Env(arg, tmp=tmp)
    except StoreError:
        os._exit(3)
    os._exit(0)

if what in ("erase", "withdraw"):
    from unspoken.governance import privacy
    from unspoken.journal.journal import Journal
    env = S.Env(tmp=tmp)
    env.load(S.fixture_records() + [S.CANARY_RECORD])
    die = lambda *a, **kw: os._exit(9)
    admin = env.grant("system_engine", "admin", kinds=())
    if what == "withdraw":
        privacy.apply_withdrawal = die
        privacy.withdraw_consent(env.store, env.journal, env.gw, admin, S.HOME_A)
        os._exit(0)
    if arg == "intent":                      # journal has the intent; the store has not been touched
        privacy.forget_in_store = die
    elif arg == "store":                     # the store forgot; the journal is untouched
        privacy.resume_erasure = die
    elif arg == "marker":                    # the marker is written; nothing is redacted yet
        Journal.redact = die
    elif arg == "redacted":                  # the journal is done; the store file still holds the bytes
        Store.compact = die
    elif arg == "compacted":                 # the file is rewritten; the pending flag is still set
        real_compact = Store.compact

        def compact_then_die(self):
            real_compact(self)
            os._exit(9)
        Store.compact = compact_then_die
    privacy.erase_scope(env.store, env.journal, env.gw, admin, S.HOME_A)
    os._exit(0)

k = int(arg)
env = S.Env(tmp=tmp)
if what == "gap":
    real_apply = Store.apply

    def dying_apply(self, grant, batch, **kw):
        if batch.seq == k:
            os._exit(9)                      # the journal has entry k; the store never sees it
        return real_apply(self, grant, batch, **kw)

    Store.apply = dying_apply
    env.load(S.fixture_records())
else:
    env.load(S.fixture_records()[:k])
os._exit(9)
