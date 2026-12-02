"""Receiver: regressions from the nineteenth review.
  - feedback thread: a pad without a signal (alive = False, virtual DS4 still attached) with non-zero game rumble
    computed the wait time from a negative value -> a loop without sleep (100 % CPU, the network thread loses the GIL) until detach
  - the same spin while F.hold() (the pad self-test) keeps the feedback thread off a pad whose confirmation pulse ends meanwhile:
    the ended pulse was only cleared after the hold check, so the wait stayed 0 for the whole hold
    python3 tests/test_feedback_idle_loop.py receiver"""
import os, sys, threading, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa

from chk import check, fails                                  # noqa: E402  (shared helper, tests/chk.py)

S.alive[0] = False
F.fb[0].large = 100; F.fb[0].small = 0; F.fb[0].seen = True; F.fb[0].t = time.monotonic() - 5.0     # the game holds the rumble, the last report long ago
waits = []
real_wait = F.fb_event.wait
def counting_wait(timeout=None):
    waits.append(timeout)
    return real_wait(timeout)
F.fb_event.wait = counting_wait
S.stop.clear()
th = threading.Thread(target=F.feedback_thread, args=(lambda i, v: None,), daemon=True)
th.start()
time.sleep(0.4)
S.stop.set(); F.fb_event.set(); th.join(2)
check(len(waits) < 20, f"a pad without a signal does not spin the feedback loop ({len(waits)} turns in 0.4 s)")

F.fb[0].large = 0; F.fb[0].small = 0
S.alive[0] = True
F.hold(0, 1.0)                                                       # the self-test sends its own packets to pad 0
F.pulses[0] = (time.monotonic() + 0.05, 0, 150, (0, 90, 255))       # a confirmation that ends during the hold
waits.clear()
S.stop.clear()
th = threading.Thread(target=F.feedback_thread, args=(lambda i, v: None,), daemon=True)
th.start()
time.sleep(0.4)
S.stop.set(); F.fb_event.set(); th.join(2)
F.release(0)
check(len(waits) < 20 and F.pulses[0] is None, f"a pulse ending during a hold does not spin the loop ({len(waits)} turns in 0.4 s)")
sys.exit(1 if fails else 0)
