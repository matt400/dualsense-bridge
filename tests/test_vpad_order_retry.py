"""Receiver: the player order after the slots failed together - both pads connected while HIDMaestro could not load (the first
start, its download still running); when it finishes, retry_failed() lets them try again and slot 0 must still plug in first,
even when its PnP is the slower one. A slot that failed and waits for a change is skipped as before.
    python3 tests/test_vpad_order_retry.py receiver"""
import os, sys, threading, time
from dataclasses import replace
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa
import rx_vpad, rx_settings
import rx_state as S
from chk import check, fails, wait_for                        # noqa: E402


class Slow(FakePad):
    def __init__(self, *a):
        super().__init__(*a)
        time.sleep(0.3 if self.slot == 0 else 0.02)    # slot 0's device takes longer this time (PnP: 0.1 s .. several s)


rx_vpad.init()
rx_settings.apply(replace(rx_settings.cur, vpad=replace(rx_settings.VpadConfig(), slot_grace_ms=300)))
for i in range(2):
    threading.Thread(target=rx_vpad.slot_thread, args=(i,), daemon=True).start()

no_hm("HIDMaestro.Core.dll not found")
for i in (0, 1):
    S.connected_at[i] = 1.0 + i
    S.want[i].set(); S.wake[i].set()
check(wait_for(lambda: rx_vpad.failing[0] and rx_vpad.failing[1]), "no HIDMaestro: both slots failed")
check(rx_vpad._gave_up(0), "a failed slot that waits for a change is skipped by the higher slots")

order: list[int] = []
def watch() -> None:
    while len(order) < 2 and not S.stop.is_set():
        order.extend(i for i in (0, 1) if S.plugged[i] and i not in order)
        time.sleep(0.002)
w = threading.Thread(target=watch, daemon=True)
w.start()
fake_hm(Slow)
rx_vpad.retry_failed()                                 # the download finished
check(not rx_vpad._gave_up(0), "after retry_failed the slot is waited for again")
w.join(5)
check(order == [0, 1], f"after retry_failed slot 0 plugs in first although its device is slower: {order}")

S.want[0].clear(); S.want[1].clear(); S.wake[0].set(); S.wake[1].set()
check(wait_for(lambda: not S.plugged[0] and not S.plugged[1]), "cleanup")
S.stop.set()
sys.exit(1 if fails else 0)
