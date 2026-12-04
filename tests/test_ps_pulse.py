"""Receiver: the PS button as a shortcut modifier (rx_hotkeys) - what the game gets from PS around the hold timer and the pulse.
  - ps_hold_action = none: a long PS is a plain PS for the game on release (it used to give nothing)
  - two quick PS presses: the first pulse's end timer must not cut the second pulse short
  - releasing PS and pressing X in the same packet: no report with "PS without X"
The timers run on a manual clock (rxenv.manual_timers), so the checks don't depend on how fast the test thread wakes up.
    python3 tests/test_ps_pulse.py receiver"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                              # noqa
import rxenv
from chk import check, fails

PS, CROSS = BIT[316], BIT[304]

with rxenv.manual_timers() as clock:
    C.PS_HOLD_ACTION = "none"
    state(0)                     # the pad is already connected (PS in the first state after connecting is the power-on, not a shortcut)
    state(0, mask=PS); clock.advance(C.PS_HOLD_S + 0.1); state(0)
    check(S.states[0].mask & PS, "a long PS with ps_hold_action=none reaches the game (a pulse on release)")
    clock.advance(H.TAP_S)
    check(not S.states[0].mask & PS, "the pulse ends after TAP_S")
    C.PS_HOLD_ACTION = "gamebar"

    state(0, mask=PS); state(0); clock.advance(H.TAP_S * 0.6)
    state(0, mask=PS); state(0); clock.advance(H.TAP_S * 0.6)   # the first pulse's timer is due here, the second's not yet
    check(S.states[0].mask & PS, "the second quick PS pulse lasts its full TAP_S")
    clock.advance(H.TAP_S)
    check(not S.states[0].mask & PS, "... and then ends")

    seen = []
    orig = S.notify
    S.notify = lambda i: (seen.append(S.states[i].mask), orig(i))
    state(0, mask=PS); seen.clear(); state(0, mask=CROSS)
    S.notify = orig
    check(all(m & CROSS for m in seen if m & PS), "PS released + X pressed in one packet: no report with the old state")
    clock.advance(H.TAP_S); state(0)

print("FAILURES:" if fails else "ALL OK", *fails, sep="\n" if fails else " ")
sys.exit(1 if fails else 0)
