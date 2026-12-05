"""Receiver: a state change that turns the gyro mouse on wakes its thread, even when a newer state replaces it right away.

set_remap / set_blocked read gyro_vel after releasing S.lock; the network thread could recompute the state in between, so the
wake-up followed that newer state instead of the change that was just made.
    python3 tests/test_gyro_wake_race.py receiver"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_state as S

from chk import check, fails

real_recompute, real_notify = S.recompute, S.notify


def recompute_mouse(s, prof):
    """The profile in use drives the mouse with the gyro: this change produces a velocity."""
    s.gyro_vel = (100.0, 0.0)


def newer_state(i):
    """The network thread recomputes the pad between the lock and the read: in its state the gyro is still."""
    S.states[i].gyro_vel = None
    real_notify(i)


S.recompute, S.notify = recompute_mouse, newer_state
try:
    S.gyro_wake.clear()
    S.set_remap(0, S.remap_maps[0])
    check(S.gyro_wake.is_set(), "set_remap: the gyro thread wakes for the change it made")
    S.gyro_wake.clear()
    S.set_blocked(0, True)
    check(S.gyro_wake.is_set(), "set_blocked: the same")
    S.gyro_wake.clear()

    def recompute_still(s, prof):
        s.gyro_vel = None

    S.recompute = recompute_still
    S.set_blocked(0, False)
    check(not S.gyro_wake.is_set(), "no gyro velocity: no wake-up")
finally:
    S.recompute, S.notify = real_recompute, real_notify

print("GYRO WAKE RACE", "OK" if not fails else f"FAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
