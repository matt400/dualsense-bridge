"""Receiver: a failed pad creation waits for the pad's next connection; reports are pushed from the network thread without loss or
duplicates.
    python3 tests/test_ds4_push.py receiver"""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa
import rx_console, rx_settings
from proto import T_BYE

from chk import check, fails, wait_for                                  # noqa: E402  (shared helper, tests/chk.py)


connected = []
real_pc = rx_console.pad_connected

# ---------- a creation error is no pad reconnect, and the next connection tries again ----------
import threading, rx_vpad
attempts = []
class BrokenPad(FakePad):
    def __init__(self, *a):
        attempts.append(1)
        raise OSError("the driver refused the device")
fake_hm(BrokenPad)
connected.clear()
rx_console.pad_connected = lambda i, ident=False: connected.append(i)
S.ignore_until[1] = 0.0
S.want[0].clear()                                   # slot 0 does not wait in the queue (wait_turn)
from dataclasses import replace as _replace
rx_settings.apply(_replace(rx_settings.cur, vpad=rx_settings.VpadConfig(fixed_slots=False)))   # without the placeholder slot 0
t = threading.Thread(target=rx_vpad.slot_thread, args=(1,), daemon=True)
t.start()
end = time.monotonic() + 2.4
while time.monotonic() < end:
    state(1); time.sleep(0.05)
check(len(attempts) == 1, f"one attempt per connection, no retry loop while the pad stays ({len(attempts)})")
check(connected.count(1) == 1, f"a creation error is not a new pad connection (pad_connected {connected.count(1)}x)")
check(rx_vpad.failing[1] and "refused" in rx_vpad.errors[1], f"the reason is kept for the pad card: {rx_vpad.errors[1]!r}")
S.ignore_until[1] = 0.0
feed(T_BYE, 1); S.ignore_until[1] = 0.0            # the pad leaves and comes back: its next connection tries again
check(wait_for(lambda: not S.want[1].is_set()), "bye: the slot is released")
state(1)
check(wait_for(lambda: len(attempts) == 2, 3), f"the next connection tries again ({len(attempts)})")
rx_console.pad_connected = real_pc
S.want[1].clear(); S.stop.set(); S.wake[1].set(); t.join(3); S.stop.clear()

# ---------- the report right on the network thread (no switch to the slot thread), a burst merged without loss ----------
import threading, rx_vpad
rx_settings.apply(_replace(rx_settings.cur, vpad=rx_settings.VpadConfig(fixed_slots=False)))   # the mechanics of one slot
reports = []
class FastPad(FakePad):
    def submit(self):
        reports.append((threading.get_ident(), time.perf_counter(), self.buf[0]))
fake_hm(FastPad)
rx_vpad.init()
S.ignore_until[0] = 0.0
feed(T_BYE, 0); S.ignore_until[0] = 0.0
state(0)
S.want[0].set()
t = threading.Thread(target=rx_vpad.slot_thread, args=(0,), daemon=True); t.start()
end = time.monotonic() + 2
while rx_vpad.outs[0] is None and time.monotonic() < end:
    time.sleep(0.01)
time.sleep(0.05); reports.clear()
me = threading.get_ident()
t0 = time.perf_counter()
state(0, sticks=(10, 128, 128, 128))
check(reports and reports[0][0] == me and reports[0][2] == 10,
      f"report from the network thread before packet handling returned: {[(r[0] == me, r[2]) for r in reports]}")
for x in (20, 30, 40):                                    # a burst faster than pad_hz (1 ms)
    state(0, sticks=(x, 128, 128, 128))
time.sleep(0.05)
check(reports[-1][2] == 40, f"a burst faster than pad_hz: the last state sent later by the slot thread: {[r[2] for r in reports]}")
check(len(reports) <= 4, "burst merged (no more reports than changes)")
import random as _r
rng = _r.Random(5); reports.clear(); seq = []
for k in range(300):                                      # changes at irregular intervals around the pad_hz limit
    v = 1 + k % 250
    state(0, sticks=(v, 128, 128, 128)); seq.append(v)
    time.sleep(rng.choice((0, 0, 0.0004, 0.0009, 0.0011, 0.002)))
time.sleep(0.05)
vals = [r[2] for r in reports]
dups = sum(1 for a, b in zip(vals, vals[1:]) if a == b)
check(dups == 0, f"no duplicate reports (push + slot thread): {dups} duplicates out of {len(vals)}")
check(vals[-1] == seq[-1], "the last state always gets through")
S.want[0].clear(); S.wake[0].set(); t.join(2)
check(rx_vpad.outs[0] is None and not S.plugged[0], "detach: push no longer uses the detached pad")
state(0, sticks=(50, 128, 128, 128))                      # after detach it only wakes the slot thread, no exception
S.push = None

sys.exit(1 if fails else 0)
