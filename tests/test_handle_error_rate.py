"""Receiver: a packet handler that raises on every packet is reported at most every HANDLE_ERR_LOG_S, with a count of the
ones skipped - not up to a thousand lines a second in the console and the event log (security audit 2026-12-04, N6)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_events as ev
from chk import check, fails

logged = []
real_error = ev.error
ev.error = logged.append
t0 = 1000.0
for k in range(500):
    N._handle_error(ValueError("boom"), t0 + k * 0.001)          # 500 errors in half a second
check(len(logged) == 1 and "boom" in logged[0], f"a burst: one report ({len(logged)})")
N._handle_error(ValueError("boom"), t0 + N.HANDLE_ERR_LOG_S + 0.1)
check(len(logged) == 2 and "499" in logged[1], f"the next one after the gap carries the count of the skipped: {logged[-1]!r}")
N._handle_error(ValueError("again"), t0 + 2 * N.HANDLE_ERR_LOG_S + 0.2)
check(len(logged) == 3 and "again" in logged[2] and "kolejnych" not in logged[2] and "more" not in logged[2],
      "nothing skipped in between: no count")
ev.error = real_error
sys.exit(1 if fails else 0)
