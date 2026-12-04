"""Receiver: switching the remap profile when the foreground game changes, from the window, and from several threads at once.
  - an automatic profile change (alt-tab) flashes the colour only, no rumble
  - a game change prints nothing for disconnected pads
  - a game profile chosen in the window stays active while the game window is not in front; a window change clears the choice
  - parallel switching (games thread, window) ends in the state active_key() describes
    python3 tests/test_profile_switching.py receiver"""
import contextlib, io, os, sys, threading
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                              # noqa
import rx_games, rx_profiles as P
from chk import check, fails


def foreground(exe):
    W.foreground_exe = lambda: exe
    rx_games.poll_once()


base = S.profile_key(0)
store.save(base + "@g.exe", {}); S.alive[0] = True
foreground("g.exe")
p = F.pulses[0]
check(p is not None and p[1] == 0 and p[2] == 0, "automatic profile change: colour only, no rumble")
foreground("msedge.exe")

S.alive[1] = False; store.save(S.profile_key(1) + "@g.exe", {})
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    foreground("g.exe")
check("Controller 1" not in buf.getvalue(), "no profile messages for a disconnected pad")
foreground("msedge.exe")

check(P.use(0, base + "@g.exe") and S.active[0] == base + "@g.exe", "choosing a game profile in the window makes it active")
check(not P.use(0, base + "@nope.exe"), "a non-existent profile is rejected")
foreground("g.exe"); foreground("explorer.exe")
check(S.active[0] == base, "back to the game / a window change clears the choice from the window")

store.save(base + "@h.exe", {"buttons": {"cross": "square"}})
def flip():
    for k in range(300):
        S.set_game("h.exe" if k % 2 else "x.exe")
def reload():
    for _ in range(300):
        S.reload_profile(0)
ts = [threading.Thread(target=flip), threading.Thread(target=reload), threading.Thread(target=reload)]
for t in ts:
    t.start()
for t in ts:
    t.join()
check(S.active[0] == S.active_key(0) and S.remap_maps[0] == store.get(S.active[0]), "a consistent profile after parallel changes")
S.set_game(None)

print("FAILURES:" if fails else "ALL OK", *fails, sep="\n" if fails else " ")
sys.exit(1 if fails else 0)
