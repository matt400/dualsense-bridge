"""Receiver, fail-closed without an HMAC key: the mouse, system shortcuts and master actions, the console mode and the pad
audio (speaker, HD haptics) are off; game input, PS in the game and trigger effects stay. Pairing (a key) lifts it at once."""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
from chk import check, fails, wait_for
import rx_master, rx_profiles, rx_settings
from proto import T_CLICK, T_IDENT, T_MOUSE
from rx_settings import MasterConfig, MouseConfig, Settings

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

# the gyro mouse: a profile with gyro -> mouse moves no cursor either (a spoofed gyro would reach the UAC prompt)
store.save(S.profile_key(0), {"gyro": {"mode": "mouse", "sens": 1.0}}); S.reload_profile(0)
state(0, gyro=(0, 8000, 0))
check(S.states[0].gyro_on and not S.states[0].gyro_vel, f"no key: gyro mouse gives no cursor velocity ({S.states[0].gyro_vel})")
store.save(S.profile_key(0), {"gyro": {"mode": "stick", "sens": 1.0}}); S.reload_profile(0)
state(0, gyro=(0, 8000, 0))
check(S.states[0].rx != 128, "no key: gyro -> stick still works (game input)")
store.save(S.profile_key(0), {}); S.reload_profile(0); state(0)

# taking the master over: a made-up pad id + PS + R3 must not land in settings.json (it would outlast the pairing)
rx_master.init(C.NUM_PADS); rx_master.CLAIM_S = 0.1
F.pulse = lambda i, kind: pulses.append((i, kind))
pulses = []
rx_settings.apply(Settings(MouseConfig(), MasterConfig(pad="aa:aa:aa:aa:aa:01", claim_hold=True)))
feed(T_IDENT, 1, b"de:ad:be:ef:00:01")
state(1); state(1, mask=BIT[316]); state(1, mask=BIT[316] | BIT[318]); time.sleep(0.3)
check(rx_settings.cur.master.pad == "aa:aa:aa:aa:aa:01", f"no key: PS + R3 does not take the master ({rx_settings.cur.master.pad})")
check((1, "denied") in pulses and not S.states[1].mask & BIT[318], "no key: the claim blinks red, R3 stays out of the game")
state(1)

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
store.save(S.profile_key(0), {"gyro": {"mode": "mouse", "sens": 1.0}}); S.reload_profile(0)
state(0, gyro=(0, 8000, 0))
check(S.states[0].gyro_vel, "with a key the gyro mouse moves the cursor")
# held until the claim timer fires: releasing first (a fixed sleep on a slow CI runner) cancels the claim
state(1); state(1, mask=BIT[316]); state(1, mask=BIT[316] | BIT[318])
check(wait_for(lambda: rx_settings.cur.master.pad == "de:ad:be:ef:00:01"), "with a key PS + R3 takes the master (claim_hold, master offline)")
state(1)
sys.exit(1 if fails else 0)
