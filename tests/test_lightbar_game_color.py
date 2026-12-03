"""Receiver: regressions from the twelfth review - the lightbar colour from a game / PC program (e.g. Steam) permanently covered
the colour from the settings; the "Gra może zmienić kolor" option per pad, a log entry on the first colour from the PC, saving the option;
game rumble stayed after leaving the game and in menus (e.g. Forza Horizon) - the receiver refreshed it forever.
    python3 tests/test_lightbar_game_color.py receiver"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa
import rx_events as ev
import rx_settings as R
from proto import T_IDENT

from chk import check, fails                                  # noqa: E402  (shared helper, tests/chk.py)


A = "aa:aa:aa:aa:aa:01"
feed(T_IDENT, 0, A.encode()); state(0)
now = time.monotonic

# ---------- game colour: wins by default, "always mine" skips it ----------
R.apply(R.Settings(lightbar=R.LightbarConfig(15, {A: R.PadLight("solid", "#ff00ff", True)})))
check(F._target(0, now())[0][2:] == (255, 0, 255), "no game colour - the colour from the settings")
S.game = "game.exe"
F.game(0, rgb=(0, 0, 255))
check(F._target(0, now())[0][2:] == (0, 0, 255), "the game set a colour - it wins by default")
S.game = "steam.exe"
check(F._target(0, now())[0][2:] == (255, 0, 255), "Steam / desktop (outside a game) - the colour from the settings despite a PC colour")
S.game = "game.exe"
R.apply(R.Settings(lightbar=R.LightbarConfig(15, {A: R.PadLight("solid", "#ff00ff", True, game=False)})))
val, ours, _b = F._target(0, now())
check(val[2:] == (255, 0, 255) and ours, "game = False - always the colour from the settings, despite the game colour")
R.apply(R.Settings(lightbar=R.LightbarConfig(15, {"*": R.PadLight("battery", "", True, game=False)})))
check(F._target(0, now())[0][2:] == (0, 220, 60), "game = False from the default entry (*) - colour by battery")
F.reset(0)

# ---------- the first colour from the PC goes into the log (once per virtual pad) ----------
R.apply(R.Settings(lightbar=R.LightbarConfig(15, {A: R.PadLight("solid", "#ff00ff", True)})))
seq = ev.since(0)[-1].seq if ev.since(0) else 0
F.game(0, rgb=(1, 2, 3)); F.game(0, rgb=(4, 5, 6))
check(F.fb[0].note, "game colour marked for the entry")
F._note_game_color(0)
new = [e.text for e in ev.since(seq)]
check(len(new) == 1 and "#040506" in new[0] and "Gra może zmienić kolor" in new[0], f"log entry: {new}")
S.game = "steam.exe"; F.game(0, rgb=(4, 5, 6)); F.fb[0].note = True; F._note_game_color(0)
new = [e.text for e in ev.since(seq)]
check("poza grą" in new[-1], f"log entry outside a game: {new[-1]}")
S.game = "game.exe"
F.game(0, rgb=(7, 8, 9))
check(not F.fb[0].note, "further game colours without new entries")
F.reset(0)
check(not F.fb[0].note and not F.fb[0].has_rgb, "nowy wirtualny pad - od nowa")
import rx_hm  # noqa: E402
import rx_hm_output  # noqa: E402
_motors, rgb = rx_hm_output.parse_ds4_output(rx_hm_output.DS4_OUT_REPORT, [rx_hm_output.DS4_F_LIGHTBAR, 0, 0, 0, 0, 9, 9, 9])
F.game(0, rgb=rgb)
check(F.fb[0].note and (F.fb[0].r, F.fb[0].g, F.fb[0].b) == (9, 9, 9), "a DS4 output report (HIDMaestro): the game colour is marked too")
F.reset(0)

# ---------- option write / read ----------
path = os.path.join(TMP, "s12.json")
R.save(R.Settings(lightbar=R.LightbarConfig(15, {A: R.PadLight("solid", "#ff00ff", True, game=False)})), path)
check(json.load(open(path))["lightbar"]["pads"][A]["game"] is False, "game zapisane w settings.json")
check(R.load(path).lightbar.pads[A].game is False, "game odczytane")
json.dump({"lightbar": {"pads": {A: {"mode": "solid", "color": "#ff00ff"}}}}, open(path, "w"))
check(R.load(path).lightbar.pads[A].game is True, "old file without game - the game can change the colour (as before)")

# ---------- leaving the game / alt-tab stops game rumble ----------
import rx_games
import rx_fbstate as FS
FG[0] = "forzahorizon5.exe"; rx_games.poll_once()
F.game(0, 200, 100)
check(F._target(0, now())[0][:2] == (100, 200), "the game rumbles")
rx_games.poll_once()
check(F._target(0, now())[0][:2] == (100, 200), "the same program in the foreground - rumble stays")
FG[0] = None; rx_games.poll_once()
check(F._target(0, now())[0][:2] == (100, 200), "no window for a moment - no change")
FG[0] = "explorer.exe"; rx_games.poll_once()
check(F._target(0, now())[0][:2] == (0, 0), "leaving the game (desktop) - game rumble stopped")
FG[0] = "forzahorizon5.exe"; rx_games.poll_once(); F.game(0, 50, 60)
check(F._target(0, now())[0][:2] == (60, 50), "back in the game - new rumble works")
FG[0] = "steamwebhelper.exe"; rx_games.poll_once()
check(F._target(0, now())[0][:2] == (0, 0), "back to Steam - stopped")

# ---------- a game in its menu no longer sends reports - rumble expires after GAME_RUMBLE_STALE_S ----------
sent_fb = []
import threading
F.reset(0); F.game(0, 180, 90)
FS.GAME_RUMBLE_STALE_S = 0.3                 # read by FeedbackState.stale_limit
th = threading.Thread(target=F.feedback_thread, args=(lambda i, v: sent_fb.append((time.monotonic(), v)),), daemon=True); th.start()
t0 = time.monotonic()
time.sleep(0.15); F.game(0, 180, 90)        # the game still sends - no expiry
time.sleep(0.15)                            # half of STALE after the last report: a margin for a slow runner (STALE was the whole wait)
check(F.fb[0].large == 180, "reports flow - rumble continues")
time.sleep(0.75)
check(F.fb[0].large == 0 and sent_fb and sent_fb[-1][1][:2] == (0, 0), f"no reports > STALE - stopped: {sent_fb[-1:]}")
S.stop.set(); F.fb_event.set(); th.join(2); S.stop.clear()
check(sent_fb[-1][0] - t0 < 0.3 + 0.15 + 0.15, f"expiry right after STALE, not after another 0.5 s: {sent_fb[-1][0] - t0:.2f}")

# ---------- a game in its menu sends reports without motors (colour / triggers) - rumble stops at once, no STALE ----------
FS.GAME_RUMBLE_STALE_S = 10.0                 # read by FeedbackState.stale_limit
F.reset(0); F.game(0, 180, 90)
check(F.fb[0].rumble_expired(time.monotonic()) is None, "fresh rumble continues")
F.game(0, rgb=(1, 2, 3))
check(F.fb[0].rumble_expired(time.monotonic()) is None, "a single colour report during rumble - no change")
F.fb[0].t -= 0.3; F.game(0, rgb=(1, 2, 3))
check(F.fb[0].rumble_expired(time.monotonic()) is not None, "reports without motors > GAP - rumble expires")
F.game(0, 50, 60)
check(F.fb[0].rumble_expired(time.monotonic()) is None, "a new motor report - rumble works again")
F.reset(0); F.fb[0].t -= 5; F.game(0, rgb=(1, 2, 3))
check(F.fb[0].rumble_expired(time.monotonic()) is None, "no rumble - nothing to expire")

# ---------- adaptive timeout: a game sending every frame stops in its menu after a few frames, not after STALE ----------
FS.GAME_RUMBLE_STALE_S = 1.0                 # read by FeedbackState.stale_limit
F.reset(0)
check(F.fb[0].stale_limit() == 1.0, "unknown interval - the full STALE")
for _ in range(10):
    F.game(0, 180, 90); time.sleep(0.016)
F.game(0, 180, 90)
lim = F.fb[0].stale_limit()
check(abs(lim - F.GAME_RUMBLE_STALE_MIN_S) < 1e-9, f"every-frame game - the lower bound: {lim:.3f}")
check(F.fb[0].rumble_expired(time.monotonic() + 0.1) is None, "a few missed frames - rumble continues")
check(F.fb[0].rumble_expired(time.monotonic() + 0.2) is not None, "menu without reports - stopped after ~0.15 s, not 1 s")
F.fb[0].t = time.monotonic(); F.fb[0].t_other = F.fb[0].t + 0.2
check(F.fb[0].rumble_expired(time.monotonic()) is not None, "menu with colour reports - GAP shortened too")

# a sender that reports only on a change (long intervals) keeps the full STALE
F.reset(0)
for k in range(3):
    F.fb[0].t = time.monotonic() - 0.5 if k else 0.0
    F.game(0, 180, 90)
check(F.fb[0].stale_limit() == 1.0, f"0.5 s intervals - the upper bound: {F.fb[0].stale_limit():.3f}")

# a long pause (a menu, loading) is not a sample - the learned interval stays
F.reset(0)
for _ in range(6):
    F.game(0, 180, 90); time.sleep(0.016)
dt = F.fb[0].dt
F.fb[0].t -= 5.0; F.game(0, 180, 90)
check(F.fb[0].dt == dt, "a 5 s pause does not change the interval")
F.reset(0)
check(F.fb[0].dt == 0.0 and F.fb[0].stale_limit() == 1.0, "reset forgets the interval")

print("HUNT12", "OK" if not fails else f"FAILURES: {len(fails)}")
if fails:
    sys.exit(1)
