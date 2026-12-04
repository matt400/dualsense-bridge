"""Reproductions of sender critical-path bugs (review 2026-10-16) - every test passes AFTER the fixes."""
import asyncio, sys
sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
from evdev import ecodes as ec
import sender_config; sender_config.init(["127.0.0.1"])
import sender_net as net, sender_streams as st, sender_ctrl, sender_wol as wol
from sender_ctrl import Ctrl
from proto import KEY_BIT, PAD_KEYS, T_MOUSE, T_TOUCH
out = []
def emit(t, i, *v): out.append((t, v))
net.emit = sender_ctrl.net.emit = emit
from chk import check, fails
from fakedev import DROP, SYN, Ev
from fakedev import AbsInfo as AI
from fakedev import Dev as TouchDev
from fakedev import frame as abs_

# ---- a new finger at the same x or y as the previous one: the kernel does not send that axis (slot value unchanged) ----
# like hid-playstation + the input core: a second touch at the edge (y = 0) has only ABS_MT_POSITION_X
evs = (abs_(0, (ec.ABS_MT_SLOT, 0), (ec.ABS_MT_TRACKING_ID, 1), (ec.ABS_MT_POSITION_X, 900), (ec.ABS_MT_POSITION_Y, 0))
       + abs_(0.05, (ec.ABS_MT_TRACKING_ID, -1))
       + abs_(0.05, (ec.ABS_MT_TRACKING_ID, 2), (ec.ABS_MT_POSITION_X, 300))       # y = 0 as before - skipped
       + abs_(0.05, (ec.ABS_MT_TRACKING_ID, -1)))
async def touch_run():
    c = Ctrl(0, "aa", None, None, TouchDev(evs))
    await st.stream_touch(c)
    await asyncio.sleep(0.03)
asyncio.run(touch_run())
taps = {v[2] >> 4 for t, v in out if t == T_MOUSE and v[2] & 1}
check(len(taps) == 2, f"a tap with a second finger at the same y as the first (edge) is not lost: tap numbers {sorted(taps)}")
touch_on = [v for t, v in out if t == T_TOUCH and v[0] == 1]
check(any(v[2] == 300 and v[3] == 0 for v in touch_on), f"the DS4 touch of the second finger (300, 0) arrives: {touch_on}")

# ---- SYN_DROPPED during the Wake-on-LAN combo: the release is lost, state from the kernel -> countdown cancelled ----
PS, OPT = KEY_BIT[316], KEY_BIT[315]
wol.cfg = wol.WolCfg(enabled=True, button=PAD_KEYS.index(315), hold_ms=300)
fired = []
wol.fire = lambda c, now=None: fired.append(c.idx)
class PadDev:
    keys: tuple[int, ...] | list[int] = ()
    def __init__(s, evs): s.evs = evs
    def absinfo(s, c):
        a = AI(); a.value = 128 if c in (0, 1, 3, 4) else 0
        return a
    def active_keys(s): return list(s.keys)
    async def async_read_loop(s):
        for dt, e in s.evs:
            if dt: await asyncio.sleep(dt)
            if e is None:
                s.keys = []                  # buttons released in the lost events (the kernel already knows)
                continue
            yield e
pad_evs = [(0, Ev(ec.EV_KEY, 316, 1)), (0, Ev(ec.EV_KEY, 315, 1)), (0, SYN),
           (0.05, DROP), (0, None), (0, Ev(ec.EV_KEY, 316, 0)), (0, SYN)]
async def pad_run():
    c = Ctrl(0, "aa:bb:cc:dd:ee:ff", PadDev(pad_evs), None, None)
    c.pad_dev.keys = [316, 315]
    await st.stream_pad(c)
    await asyncio.sleep(0.4)                 # longer than hold_ms
    return c
c = asyncio.run(pad_run())
check(not fired and c.wol_timer is None, f"a combo released during SYN_DROPPED does not send Wake-on-LAN: {fired}")
check(c.mask == 0, "button state restored from the kernel after SYN_DROPPED")

print("ALL OK" if not fails else f"FAIL: {fails}")
sys.exit(1 if fails else 0)
