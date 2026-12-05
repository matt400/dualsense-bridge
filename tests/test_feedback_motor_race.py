"""Receiver: thread races in the game feedback and the audio links.

- A game's motor report and the feedback thread's expiry check: the motors and their time change in one step, so a rumble that
  has just started is never zeroed as "stale" (a game that sends the motors only on a change stayed silent).
- A test tone asked for while the slot thread creates the composite pad starts one link thread, not two.
- A report pushed to a virtual pad that its slot has just released is skipped, not built into the closing pad's buffer.
    python3 tests/test_feedback_motor_race.py receiver"""
import os, sys, threading, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_feedback as F, rx_fbstate, rx_haptics as H, rx_vpad
import rx_state as S

from chk import check, fails

S.alive[0] = True
f = F.fb[0]

# ---- the expiry check runs exactly between the motors and their time: it must wait, and then find a fresh rumble ----
f.t = time.monotonic() - 5.0                 # the game drove rumble long ago, then went quiet
found: list[str | None] = []
racers: list[threading.Thread] = []
orig = rx_fbstate.FeedbackState.note_motors


def note_motors(self, now):
    other = threading.Thread(target=lambda: found.append(self.expire(time.monotonic())))   # the feedback thread
    other.start()
    other.join(0.05)                         # with the lock it cannot get in while the report is half written
    check(other.is_alive(), "the expiry check waits for the motor report to finish")
    orig(self, now)
    racers.append(other)


rx_fbstate.FeedbackState.note_motors = note_motors
try:
    F.game(0, 200, 200)                      # a game that sends rumble only on a change starts a vibration
finally:
    rx_fbstate.FeedbackState.note_motors = orig
racers[0].join(1.0)
check(found == [None], f"the expiry check found a fresh rumble: {found}")
check((f.large, f.small) == (200, 200), f"the new rumble is kept: {(f.large, f.small)}")

# ---- the same under load: a feedback thread expiring as fast as it can, the game restarting rumble after every pause ----
stop = threading.Event()


def expirer():
    while not stop.is_set():
        f.expire(time.monotonic())


old_switch = sys.getswitchinterval()
sys.setswitchinterval(1e-6)
racer = threading.Thread(target=expirer, daemon=True)
racer.start()
lost = 0
try:
    for _ in range(3000):
        f.stop_rumble()
        f.t = time.monotonic() - 5.0         # quiet for a while: the old rumble has expired
        F.game(0, 150, 50)
        if (f.large, f.small) != (150, 50):
            lost += 1
finally:
    stop.set()
    racer.join(1.0)
    sys.setswitchinterval(old_switch)
check(lost == 0, f"no fresh rumble zeroed under load: {lost} lost")

# ---- expire still stops a rumble the game stopped driving ----
f.drive(100, 0, time.monotonic() - 5.0)
check(f.expire(time.monotonic()) is not None and not f.rumbling, "a stale rumble is still stopped")

# ---- one link thread, whoever asks first ----
lk = H.Link(0, send=lambda *a: None)
gate = threading.Barrier(8)


def start():
    gate.wait()
    lk.ensure_thread()


starters = [threading.Thread(target=start) for _ in range(8)]
for t in starters:
    t.start()
for t in starters:
    t.join(2.0)
links = [t for t in threading.enumerate() if t.name == "haptics0"]
check(len(links) == 1, f"one link thread for eight concurrent starts: {len(links)}")

# ---- a released Out sends nothing ----
built: list[int] = []
o = rx_vpad.Out(FakePad(0, lambda *a: None, "ds5", lambda *a: built.append(1) or bytearray(64)))
built.clear()                                # the fake pad builds its first report when it is made
o.pad = None                                 # what _release_slot leaves behind
o.send(0)
check(not built, "a released virtual pad gets no report")

S.stop.set()
print("FEEDBACK MOTOR RACE", "OK" if not fails else f"FAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
