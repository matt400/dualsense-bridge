"""Receiver: a game's trigger effects and their release when the game closes never overwrite each other.

forget_ended_games (the foreground watcher's thread) asks Windows whether the owner still runs - slow - and used to write
"no effects" afterwards without looking again: effects a game set in the meantime were wiped.
    python3 tests/test_feedback_trig_lock.py receiver"""
import os, sys, threading
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_feedback as F
import rx_state as S

from chk import check, fails

EFFECT_A = bytes([0x21]) + bytes(10)
EFFECT_B = bytes([0x26]) + bytes(10)
f = F.fb[0]

# the old game's effects; it closed, a new game takes the foreground
S.game = "old.exe"
F.game(0, trig=(EFFECT_A, None))
check(f.trig_owner == "old.exe" and f.trig[0] == EFFECT_A, "the old game's effect is stored")
S.game = "new.exe"


def slow_running(exe):
    """While Windows is being asked, the new game sets its own effect (the backend thread)."""
    F.game(0, trig=(EFFECT_B, None))
    return False


released = F.forget_ended_games(slow_running)
check(released == [], f"nothing released: the effects changed meanwhile ({released})")
check(f.trig[0] == EFFECT_B and f.trig_owner == "new.exe", f"the new game's effect stays: {f.trig!r} {f.trig_owner}")

# a plain release still works
S.game = "other.exe"
check(F.forget_ended_games(lambda exe: False) == [0] and f.trig == F.NO_GAME_TRIG and f.trig_owner is None,
      "a closed game's effects are released")
check(F.forget_ended_games(lambda exe: True) == [], "nothing left to release")

# release_trig refuses a stale snapshot
S.game = "a.exe"
F.game(0, trig=(EFFECT_A, None))
seen = f.trig
F.game(0, trig=(EFFECT_B, None))
check(not f.release_trig("a.exe", seen) and f.trig[0] == EFFECT_B, "a stale snapshot does not release newer effects")
check(f.release_trig("a.exe", f.trig) and f.trig == F.NO_GAME_TRIG, "the current snapshot does")

# stress: the game toggles effects while the watcher releases them; a release only ever removes what it saw
stop = threading.Event()
S.game = "game.exe"


def watcher():
    while not stop.is_set():
        owner, trig = f.trig_owner, f.trig
        if owner and trig != F.NO_GAME_TRIG:
            f.release_trig(owner, trig)


old_switch = sys.getswitchinterval()
sys.setswitchinterval(1e-6)
w = threading.Thread(target=watcher, daemon=True)
w.start()
try:
    for k in range(3000):
        F.game(0, trig=(EFFECT_A if k % 2 else EFFECT_B, None))
finally:
    stop.set()
    w.join(1.0)
    sys.setswitchinterval(old_switch)
check(isinstance(f.trig, tuple) and len(f.trig) == 2, "the effects stay a consistent (L2, R2) pair")

S.stop.set()
print("FEEDBACK TRIG LOCK", "OK" if not fails else f"FAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
