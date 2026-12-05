"""Receiver: the default audio output guard after a composite pad appears looks when Windows says the default changed.

It used to look every 0.25 s for 8 s. Now it registers for default device changes (rx_audio.watch_default_output) and looks
once at the start and once per notification; without notifications it still polls.
    python3 tests/test_haptics_default_guard.py receiver"""
import contextlib, os, sys, threading, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_audio, rx_haptics as H

from chk import check, fails, wait_for

state = {"eConsole": "spk", "eMultimedia": "spk", "eCommunications": "spk"}
names = [("spk", "Speakers (Realtek)"), ("ctl", "Speakers (Wireless Controller)")]
looks = [0]


def default_output_ids():
    looks[0] += 1
    return dict(state)


rx_audio.default_output_ids = default_output_ids
rx_audio.list_outputs = lambda controllers=False: [x for x in names if controllers or not rx_audio.is_controller_endpoint(x[1])]
rx_audio.set_default_id = lambda dev, roles=rx_audio.ROLES: [state.__setitem__(r, dev) for r in roles]
before = dict(state)
notify: list = []


@contextlib.contextmanager
def watching(on_change):
    notify.append(on_change)
    yield True
    notify.clear()


H.GUARD_S = 1.0
rx_audio.watch_default_output = watching
guard = threading.Thread(target=H._guard_defaults, args=(0, before), daemon=True)
guard.start()
check(wait_for(lambda: notify and looks[0] >= 1, 1.0), "registered, and one look at once")
time.sleep(0.5)
check(looks[0] == 1, f"no polling while nothing changes ({looks[0]} looks in 0.5 s)")
state["eConsole"] = state["eMultimedia"] = "ctl"         # Windows moves the default to the pad's endpoint ...
notify[0]()                                               # ... and says so
check(wait_for(lambda: state["eConsole"] == "spk" and state["eMultimedia"] == "spk", 0.5), "restored right after the notification")
guard.join(2.0)
check(not guard.is_alive() and not notify, "the guard ends after GUARD_S and unregisters")

# no notifications (no pycaw callbacks, COM refused): it still looks, by polling
@contextlib.contextmanager
def not_watching(on_change):
    yield False


rx_audio.watch_default_output = not_watching
looks[0] = 0
state["eConsole"] = "ctl"
guard = threading.Thread(target=H._guard_defaults, args=(0, before), daemon=True)
guard.start()
check(wait_for(lambda: state["eConsole"] == "spk", 0.5), "fallback: restored")
state["eMultimedia"] = "ctl"
check(wait_for(lambda: state["eMultimedia"] == "spk", 0.6), "fallback: a later switch is restored by the next look")
guard.join(2.0)
check(looks[0] >= 3, f"fallback: it polls ({looks[0]} looks)")

# without pycaw at all (Linux) the real watcher says it cannot watch (a fresh copy of the module: the fakes above stay)
import importlib
real = importlib.reload(rx_audio)
with real.watch_default_output(lambda: None) as ok:
    check(ok is False, "no pycaw: watch_default_output yields False")

print("HAPTICS DEFAULT GUARD", "OK" if not fails else f"FAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
