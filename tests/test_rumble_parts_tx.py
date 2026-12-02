"""Sender: the parts split out of Rumble - TriggerFx (trigger effect state), FFRumble (evdev FF), OneShot (re-armable timer)."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sender"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))

from chk import check
import sender_report as RP
import sender_trigfx as T
from sender_ffrumble import FF_MAGNITUDE_SCALE, FFRumble
from sender_tick import OneShot
from proto import RFX_HOLD_S, RFX_ON, TFX_CLICK, TFX_OFF, TFX_RES, TRIG2_OFF

# ---------- TriggerFx: profile / game effects built once, not per rumble report ----------
built = []
real_effect = T.effect
T.effect = lambda *a: built.append(a) or real_effect(*a)
fx = T.TriggerFx()
check(fx.want(0, 0, 0.0) == (None, False) and fx.power is None and not fx.active, "nothing from the PC: the triggers are not touched")
profile = (TFX_RES, 2, 5, 0, TFX_CLICK, 5, 7, 0, 0, 0, 0, 0x11)
check(fx.update(profile) and len(built) == 2 and fx.active and fx.power == 0x11, "a new profile: both effects built at once")
first = fx.want(10, 20, 1.0)[0]
same = all(fx.want(k, k, 1.0 + k)[0] is first for k in range(50))
check(same and len(built) == 2, f"rumble reports reuse the built effects ({len(built)} builds)")
check(not fx.update(profile) and len(built) == 2, "a refresh with the same values builds nothing")
check(first == (RP.trigger_effect(2, 5), RP.weapon_effect(5, 7)), "the profile's effects")
T.effect = real_effect

# a game's effect on a trigger the profile leaves off; the profile wins on the other
game = bytes([0x21] + [3] * 10)
vals = (TFX_OFF, 0, 0, 0, TFX_RES, 1, 1, 0, 0, 0, 0, 0)
fx.update((*vals, game, bytes(11), 1))   # trig3: L2 raw set (TRG3_L2 = 1), R2 not
check(fx.want(0, 0, 2.0)[0][0] == game and fx.game_fx == (game, None), "L2 takes the game's effect, R2 stays the profile's")

# game rumble on the triggers: L2 follows the large motor, held RFX_HOLD_S after it stops
fx = T.TriggerFx()
fx.update((TFX_OFF, 0, 0, 0, TFX_OFF, 0, 0, 0, RFX_ON, 100, 40, 0))
(l2, r2), hold = fx.want(0, 200, 10.0)
check(l2[0] != RP.TRIG_OFF and r2 == RP.OFF_EFFECT and not hold and fx.vibrating == (True, False), "large motor -> L2 vibrates")
check(fx.want(0, 0, 10.1)[1] and fx.vibrating == (True, False), "motor stopped: the vibration is held")
check(fx.want(0, 0, 10.1 + RFX_HOLD_S)[0] == (RP.OFF_EFFECT, RP.OFF_EFFECT) and fx.vibrating == (False, False),
      "after RFX_HOLD_S the trigger returns to its own effect")
fx.update(TRIG2_OFF)
check(not fx.game_rumble and not fx.active, "TRIG2_OFF: nothing active")
fx.sent = (game, RP.OFF_EFFECT)
check(fx.hard and fx.changed(fx.sent) is None and fx.changed((RP.OFF_EFFECT,) * 2) == (RP.OFF_EFFECT,) * 2,
      "hard / changed: only effects the pad does not have yet go into a report")


# ---------- FFRumble ----------
class Dev:
    def __init__(self):
        self.calls, self.next = [], 3
    def upload_effect(self, eff):
        self.calls.append(("upload", eff.id, eff.u.ff_rumble_effect.strong_magnitude, eff.u.ff_rumble_effect.weak_magnitude))
        return self.next
    def write(self, *a):
        self.calls.append(("write", *a[1:]))
    def erase_effect(self, i):
        self.calls.append(("erase", i))
        raise OSError(19, "gone")


d = Dev()
ffr = FFRumble(d)
ffr.write(0, 0)
check(d.calls == [], "a stop before any rumble writes nothing")
ffr.write(10, 20)
ffr.write(30, 40)
check(d.calls[0] == ("upload", -1, 20 * FF_MAGNITUDE_SCALE, 10 * FF_MAGNITUDE_SCALE) and d.calls[2][:2] == ("upload", 3),
      f"uploaded once as new, then updated in place: {d.calls}")
ffr.write(0, 0)
check(d.calls[-1] == ("write", 3, 0), "0 / 0 stops the effect")
ffr.erase()
check(ffr.ff_id is None and d.calls[-1] == ("erase", 3), "erase: a pad that is gone is not an error")


# ---------- OneShot ----------
async def timers():
    fired = []
    t = OneShot(lambda: fired.append(t.pending))
    t.arm(0.05)
    t.arm(0.01)                     # replaces the pending one
    check(t.pending, "armed")
    await asyncio.sleep(0.1)
    check(fired == [False] and not t.pending, f"fired once, not pending inside the callback: {fired}")
    t.arm(0.01)
    t.cancel()
    await asyncio.sleep(0.05)
    check(fired == [False], "cancelled: no call")

asyncio.run(timers())
off = OneShot(lambda: None)
off.arm(1.0)
check(not off.pending, "no running loop: nothing scheduled (the --test command)")
