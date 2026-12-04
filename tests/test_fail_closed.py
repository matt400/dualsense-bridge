"""Receiver, fail-closed without an HMAC key: the mouse, system shortcuts and master actions, the console mode and the pad
audio (speaker, HD haptics) are off; game input, PS in the game and trigger effects stay. Pairing (a key) lifts it at once."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
from chk import check, fails
import rx_master, rx_profiles, rx_settings
from proto import T_CLICK, T_MOUSE

C.KEY = b""                       # a receiver that starts without a key (rxenv set everything up "paired")
S.init(store); M.init(C.NUM_PADS)
check(rx_config.keyless(), "keyless() follows C.KEY")
check(C.MOUSE_PADS and not any(S.mouse_mode), f"no key: mouse_pads {C.MOUSE_PADS} do not start in mouse mode")
for f in rx_settings.MASTER_FEATURES:
    expect = f in ("ps_game", "triggers", "profile")
    check(rx_master.allowed(0, f) is expect, f"no key: {f} {'allowed' if expect else 'refused'}")
check({"mouse", "console", "minimize", "actions", "speaker", "haptics"} <= rx_master.KEY_FEATURES, "the key-only set")

# the mouse: PS + touchpad click does not switch it on, set_mode refuses, no cursor movement reaches Windows
state(0, mask=BIT[316]); feed(T_CLICK, 0, 1); feed(T_CLICK, 0, 0); state(0)
check(not S.mouse_mode[0], "no key: PS + touchpad click does not turn on the mouse")
check(not M.set_mode(0, True) and not S.mouse_mode[0], "no key: set_mode(on) is refused")
calls.clear(); feed(T_MOUSE, 0, 40, 10, 0)
check(not [c for c in calls if c[0] in ("m", "c")], f"no key: touchpad movement moves no cursor ({calls})")

# a game still gets the pad
state(0, mask=BIT[304], sticks=(255, 128, 128, 128))
check(S.states[0].lx == 255, "no key: the game input still reaches the virtual pad")

# power-off is not even sent (the sender would refuse it)
S.alive[0] = True; sent.clear()
check(rx_profiles.power_off(0) is False and not sent, "no key: power-off from the window is not sent")

# pairing gives a key: the same calls work again at once
C.KEY = TEST_KEY
check(not rx_config.keyless() and rx_master.allowed(0, "mouse"), "a key lifts the restriction without a restart")
check(M.set_mode(0, True) and S.mouse_mode[0], "with a key the mouse can be switched on")
M.set_mode(0, False)
sys.exit(1 if fails else 0)
