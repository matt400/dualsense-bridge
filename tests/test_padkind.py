"""Receiver: the virtual pad follows the physical one - the padkind packet, the Xbox 360 report, the choice of the virtual pad,
re-plugging when another kind of pad arrives in a slot, the mirror setting.
    python3 tests/test_padkind.py receiver"""
import os, sys, threading, time
from dataclasses import replace
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa
import proto
import rx_vpad, rx_settings, rx_xbox
import rx_state as S
from proto import PF_MOTION, PF_RUMBLE, PK_DS4, PK_DUALSENSE, PK_OTHER, PK_XBOX, T_PADKIND

from chk import check, fails                                  # noqa: E402


def vpad(**kw):
    rx_settings.apply(replace(rx_settings.cur, vpad=replace(rx_settings.VpadConfig(), **kw)))


def wait(cond, t=3.0):
    end = time.monotonic() + t
    while not cond() and time.monotonic() < end:
        time.sleep(0.01)
    return cond()


# ---------- the Xbox 360 state (HIDMaestro's SubmitState block) ----------
def xstate(**kw):
    from rx_padstate import PadState
    return rx_xbox.STATE.unpack_from(rx_xbox.build_state(PadState(**kw), 0, False))

v = xstate()
check(v[:6] == (0.5, 0.5, 0.5, 0.5, 0.0, 0.0) and v[6:] == (0, 0), "a centred pad = a neutral state (sticks 0.5, triggers 0)")
v = xstate(lx=0, ly=0, rx=255, ry=255, lt=200, rt=7)
check(v[:4] == (0.0, 0.0, 1.0, 1.0), "sticks: the full range, Y grows downward as HMGamepadState wants (HIDMaestro flips it for XInput)")
check(round(v[4] * 255) == 200 and round(v[5] * 255) == 7, "triggers pass through")
v = xstate(mask=BIT[304] | BIT[307] | BIT[310] | BIT[316], hx=1, hy=-1)
check(v[6] == rx_xbox.HM_A | rx_xbox.HM_Y | rx_xbox.HM_LB | rx_xbox.HM_GUIDE and v[7] == 2,
      f"buttons by position: cross = A, triangle = Y, L1 = LB, PS = Guide, hat up-right ({v[6]:#x}, {v[7]})")
v = xstate(mask=BIT[308] | BIT[305] | BIT[314] | BIT[315] | BIT[317] | BIT[318] | BIT[311])
check(v[6] == rx_xbox.HM_X | rx_xbox.HM_B | rx_xbox.HM_BACK | rx_xbox.HM_START | rx_xbox.HM_LS | rx_xbox.HM_RS | rx_xbox.HM_RB,
      "square = X, circle = B, create = Back, options = Start, L3 / R3, R1 = RB")


# ---------- a fake HIDMaestro ----------
log = []                                      # (kind, id, event)


class LogPad(FakePad):
    n = 0

    def __init__(self, *a):
        super().__init__(*a)
        LogPad.n += 1
        self.id = LogPad.n
        log.append((self.kind, self.id, "plug"))

    def close(self):
        super().close()
        log.append((self.kind, self.id, "unplug"))


hm = fake_hm(LogPad)
rx_vpad.init()
vpad()


# ---------- the packet ----------
check(S.pad_kind[0] is None, "no padkind packet yet = unknown (a DualSense)")
feed(T_PADKIND, 0, PK_XBOX, PF_RUMBLE, 0x045E, 0x0B13)
check(S.pad_kind[0] == (PK_XBOX, PF_RUMBLE), f"the packet is stored ({S.pad_kind[0]})")
check(rx_vpad.physical_family(0) == PK_XBOX and rx_vpad.physical_family(1) == PK_DUALSENSE, "the slot's family; an empty slot = a DualSense")
check(rx_vpad.virtual_family(0) == PK_XBOX, "mirror on (the default): the virtual pad is an Xbox pad")
vpad(mirror=False)
check(rx_vpad.virtual_family(0) == PK_DUALSENSE, "mirror off: always a DualSense")
vpad()

# ---------- which virtual pad ----------
def kind_for(kind):
    S.pad_kind[0] = kind
    pad, label = rx_vpad.create_pad(0)
    rx_vpad.close_pad(pad)
    return label

check(kind_for((PK_XBOX, PF_RUMBLE)) == "x360", "Xbox pad -> an Xbox 360 pad")
check(kind_for((PK_OTHER, PF_RUMBLE)) == "x360", "another pad (Switch Pro) -> an Xbox 360 pad")
check(kind_for((PK_DS4, PF_MOTION)) == "ds4", "DualShock 4 -> a DS4")
check(kind_for((PK_DUALSENSE, 0)) == "ds5", "DualSense -> a DualSense")
rx_vpad.last_family[0] = PK_DUALSENSE
check(kind_for(None) == "ds5", "an older sender (no packet) -> a DualSense")
vpad(mirror=False)
check(kind_for((PK_XBOX, PF_RUMBLE)) == "ds5", "mirror off: an Xbox pad gets a DualSense")
vpad()
# the slot thread chose the family before the padkind packet arrived: the pad it creates matches that choice (the one _pump
# compares with), not the newer packet - otherwise the pad would be unplugged and created again right after being plugged
S.pad_kind[0] = (PK_XBOX, PF_RUMBLE)
pad, label = rx_vpad.create_pad(0, PK_DUALSENSE)
rx_vpad.close_pad(pad)
check(label == "ds5", f"create_pad(family) builds the chosen family, not the one read again ({label})")
no_hm("administrator rights required")
try:
    rx_vpad.create_pad(0)
    check(False, "without HIDMaestro no pad gets a virtual pad")
except rx_vpad.HMUnavailableError as e:
    check("administrator" in str(e), f"without HIDMaestro there is no virtual pad - an error with the reason ({e})")
fake_hm(LogPad)
g = rx_vpad.gen
vpad(mirror=False)
vpad()
check(rx_vpad.gen == g, "the mirror switch does not re-plug every pad (gen unchanged)")

# ---------- a pad's virtual pad: plugged, driven, replaced when another kind arrives ----------
S.pad_kind[0] = None
rx_vpad.last_family[0] = PK_DUALSENSE                            # a fresh slot (the checks above left an Xbox pad as its last kind)
S.sender_info[0] = (proto.SENDER_VERSION, 0, 0)                 # the padkind packet got lost: the pad waits KIND_WAIT_S at most
log.clear()
t = threading.Thread(target=rx_vpad.slot_thread, args=(0,), daemon=True)
t.start()
S.want[0].set()
check(wait(lambda: rx_vpad.kinds[0] == "ds5"), "a pad without a padkind packet gets a DualSense")
feed(T_PADKIND, 0, PK_XBOX, PF_RUMBLE, 0x045E, 0x0B13)
check(wait(lambda: rx_vpad.kinds[0] == "x360"), f"the padkind packet re-plugs the slot as an Xbox 360 pad ({rx_vpad.kinds[0]})")
check(any(e[0] == "ds5" and e[2] == "unplug" for e in log), "the DualSense was unplugged first")
x = rx_vpad.outs[0].pad if rx_vpad.outs[0] is not None else None
S.states[0].lx, S.states[0].rt = 255, 99
S.notify(0)


def sent_state():
    return rx_xbox.STATE.unpack_from(x.reports[-1]) if x is not None and x.reports else None


check(wait(lambda: (v := sent_state()) is not None and v[0] == 1.0 and round(v[5] * 255) == 99),
      "state changes reach the Xbox 360 state block (the pad's own buffer)")
vpad(mirror=False)
check(wait(lambda: rx_vpad.kinds[0] == "ds5"), "turning the mirror off re-plugs a DualSense")
vpad()
check(wait(lambda: rx_vpad.kinds[0] == "x360"), "turning it on again returns the Xbox 360 pad")
S.want[0].clear()
S.wake[0].set()
check(wait(lambda: rx_vpad.kinds[0] is None), "the pad leaves: the virtual pad is unplugged")
S.stop.set()
S.wake[0].set()

sys.exit(1 if fails else 0)
