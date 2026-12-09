"""Child process for the crash and ownership tests. Not a test module.

    _child.py kill <dir> <k>      ingest k fixture records, then die without closing anything
    _child.py gap <dir> <k>       die after record k is in the journal and before it is in the store
    _child.py open <dir> <kind>   try to open a store that another process holds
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
