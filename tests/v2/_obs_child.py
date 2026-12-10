"""Child process for the observability kill test. Not a test module.

    _obs_child.py revise <dir>   assess a window, add a late detection, then die inside the
                                 revision transaction (in `Store.apply`, before the write)
"""
import os
import sys
from pathlib import Path

import _obs as O
import _support as S
from unspoken.store.base import Store

what, tmp = sys.argv[1], Path(sys.argv[2])
w = O.World(extra=[O.cov("k-v", "kitchen-pir", "verified_available", "08:00", "09:00"),
                   O.status("k-c", "kitchen-pir", "completeness", "ok", "08:00", "09:00")], tmp=tmp)
w.reviser.run()
w.engine.assess(O.req("08:00", "09:00", "09:30"), w.read)
w.offer(O.ob("k-0840", "kitchen-pir", "home-a", "08:40", avail="10:00"))
real = Store.apply


def dying_apply(self, grant, batch, **kw):
    if kw.get("done_change"):
        os._exit(9)                     # the change is claimed; its revision never commits
    return real(self, grant, batch, **kw)


Store.apply = dying_apply
w.reviser.run()
os._exit(0)
