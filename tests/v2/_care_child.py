"""Child process for the Gate 2 care kill test. Not a test module.

    _care_child.py <dir>   build the care world on a file store, add a late help signal, then die
                           inside the revision transaction (in `Store.apply`, before the write)
"""
import os
import sys
from pathlib import Path

import _care as C
import _mem as M
from unspoken.store.base import Store

tmp = Path(sys.argv[1])
w = C.world(tmp=tmp, in_memory=False)
w.offer(C.help_signal(hhmm="20:00", i=1, avail=M.ts(17, "21:00")))
real = Store.apply


def dying_apply(self, grant, batch, **kw):
    if kw.get("done_change"):
        os._exit(9)                     # the change is claimed; nothing of its pass commits
    return real(self, grant, batch, **kw)


Store.apply = dying_apply
w.run()
os._exit(0)
