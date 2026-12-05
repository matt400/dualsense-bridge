"""Receiver: fixed player order with more than two slots - a pad alone in slot 2 gets placeholders in slots 0 AND 1, at once.

A placeholder above slot 0 used to give up while waiting for the slots below it (it has no pad of its own), so slot 1 never got
one and the pad in slot 2 waited ORDER_WAIT (10 s) and then came up as player 2.
    python3 tests/test_vpad_placeholder_chain.py receiver"""
import os, sys, threading, time
from dataclasses import replace
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_master, rx_settings, rx_testmode, rx_vpad
import rx_state as S
from rx_config import C

from chk import check, fails

C.NUM_PADS = 3                                     # rxenv sets up two slots; this needs three
S.init(S.store)
rx_master.init(C.NUM_PADS)
rx_testmode.init(C.NUM_PADS)

created = []                                       # slots in creation order
class VPad(FakePad):
    def __init__(self, slot, *a):
        super().__init__(slot, *a)
        time.sleep(0.05)                           # creating a device takes time
        created.append(slot)

fake_hm(VPad)
rx_vpad.init()
rx_settings.apply(replace(rx_settings.cur, vpad=replace(rx_settings.VpadConfig(), slot_grace_ms=200)))
for i in range(C.NUM_PADS):
    threading.Thread(target=rx_vpad.slot_thread, args=(i,), daemon=True).start()


def wait(cond, t=3.0):
    end = time.monotonic() + t
    while not cond() and time.monotonic() < end:
        time.sleep(0.01)
    return cond()


t0 = time.monotonic()
S.want[2].set(); S.wake[2].set()
check(wait(lambda: all(S.plugged)), f"pad alone in slot 2: all three slots plugged {S.plugged}")
took = time.monotonic() - t0
check(took < 2.0, f"no ORDER_WAIT stall: plugged in {took:.2f} s")
check(created == [0, 1, 2], f"placeholders first, in slot order: {created}")

S.want[2].clear(); S.wake[2].set()
check(wait(lambda: not any(S.plugged)), f"the pad leaves: both placeholders go too {S.plugged}")
check(not rx_vpad.holding, f"nothing left in holding: {rx_vpad.holding}")

# hold mode never plugs a placeholder (unchanged): the pad waits for the lower ones, then comes up alone
created.clear()
rx_settings.apply(replace(rx_settings.cur, vpad=replace(rx_settings.VpadConfig(), slot_mode="hold")))
S.want[2].set(); S.wake[2].set()
time.sleep(0.4)
check(not any(S.plugged) and not created, f"hold: no placeholder, the pad waits {S.plugged}")
S.want[2].clear(); S.wake[2].set()
S.stop.set()
print("VPAD PLACEHOLDER CHAIN", "OK" if not fails else f"FAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
