"""Receiver: DualShock 4 and Xbox 360 pads on HIDMaestro - the Xbox state block, the DS4 / XInput output parsing, the pad classes
over a fake controller, the choice of the virtual pad, the placeholder keeping the slot's last kind.
    python3 tests/test_hm_pads.py receiver"""
import ctypes, os, sys, types
from dataclasses import replace
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa
import rx_vpad, rx_hm, rx_report, rx_settings, rx_xbox
import rx_hm_output  # noqa: E402
import rx_state as S
from proto import PF_MOTION, PF_RUMBLE, PK_DS4, PK_DUALSENSE, PK_OTHER, PK_XBOX

from chk import check, raises                                 # noqa: E402


def vpad(**kw):
    rx_settings.apply(replace(rx_settings.cur, vpad=replace(rx_settings.VpadConfig(), **kw)))


def state(**kw):
    from rx_padstate import PadState
    return PadState(**kw)


# ---------- the Xbox 360 state block (rx_xbox.build_state) ----------
def unpack(b):
    return rx_xbox.STATE.unpack_from(b)


v = unpack(rx_xbox.build_state(state(), 0, False))
check(v[:6] == (0.5, 0.5, 0.5, 0.5, 0.0, 0.0) and v[6:] == (0, 0), f"neutral: sticks at exactly 0.5, triggers 0, no buttons, no hat {v}")
v = unpack(rx_xbox.build_state(state(lx=0, ly=255, rx=255, ry=0, lt=255, rt=128), 0, False))
f32 = __import__("struct").unpack("<f", __import__("struct").pack("<f", 128 / 255))[0]
check(v[:6] == (0.0, 1.0, 1.0, 0.0, 1.0, f32) and round(f32 * 255) == 128, f"full range both ways, Y grows downward as in the DualSense {v[:6]}")
check(rx_xbox.STICK[127] < 0.5 < rx_xbox.STICK[129] and len(set(rx_xbox.STICK)) == 256, "the stick table is strictly increasing around the centre")
v = unpack(rx_xbox.build_state(state(mask=BIT[304] | BIT[307] | BIT[310] | BIT[316], hx=1, hy=-1), 0, False))
check(v[6] == rx_xbox.HM_A | rx_xbox.HM_Y | rx_xbox.HM_LB | rx_xbox.HM_GUIDE and v[7] == 2,
      f"cross = A, triangle = Y, L1 = LB, PS = Guide; hat up-right = NorthEast (2): {v[6]:#x} {v[7]}")
v = unpack(rx_xbox.build_state(state(mask=BIT[308] | BIT[305] | BIT[314] | BIT[315] | BIT[317] | BIT[318] | BIT[311], hx=-1, hy=-1), 0, False))
check(v[6] == rx_xbox.HM_X | rx_xbox.HM_B | rx_xbox.HM_BACK | rx_xbox.HM_START | rx_xbox.HM_LS | rx_xbox.HM_RS | rx_xbox.HM_RB and v[7] == 8,
      "square = X, circle = B, create = Back, options = Start, L3 / R3, R1 = RB; up-left = NorthWest (8)")
check(rx_xbox.STATE.size <= rx_xbox.STATE_LEN and rx_xbox.STATE.unpack_from(bytes(range(32)), 0) and
      (rx_xbox.STATE_BUTTONS, rx_xbox.STATE_HAT) == (24, 28), "the block layout the IL fill method reads")
buf = bytearray(rx_xbox.STATE_LEN)
s_hot = state(lx=3, ly=250, mask=BIT[304], hx=0, hy=1)
for _unused in range(50):
    rx_xbox.build_state(s_hot, 0, False, buf)            # warm the button cache
before = sys.getallocatedblocks()
for _unused in range(2000):
    rx_xbox.build_state(s_hot, 0, False, buf)
check(sys.getallocatedblocks() - before < 20, f"hot path: building the Xbox state allocates nothing ({sys.getallocatedblocks() - before} blocks)")

# ---------- output parsing ----------
out = [0] * 31
out[0], out[3], out[4], out[5:8] = 0x03, 40, 200, [9, 8, 7]
check(rx_hm_output.parse_ds4_output(0x05, out) == ((200, 40), (9, 8, 7)), "DS4 0x05: left (byte 4) = large, right (byte 3) = small, colour 5..7")
out[0] = 0x01
check(rx_hm_output.parse_ds4_output(0x05, out) == ((200, 40), None), "motors only: the colour flag decides")
out[0] = 0x02
check(rx_hm_output.parse_ds4_output(0x05, out) == (None, (9, 8, 7)), "colour only")
check(rx_hm_output.parse_ds4_output(0x11, out) == (None, None) and rx_hm_output.parse_ds4_output(0x05, out[:5]) == (None, None),
      "another report or too short: nothing")
check(rx_hm_output.parse_xinput([0, 0, 255, 30, 2]) == (255, 30), "xinput SET_STATE (flags 2): bytes 2 / 3 = large / small")
check(rx_hm_output.parse_xinput([0, 0, 0, 0, 2]) == (0, 0), "xinput SET_STATE with the motors off: a stop")
check(rx_hm_output.parse_xinput([0, 0x0D, 0, 0, 1]) is None, "WGI's LED probe (flags 1): no motors, the rumble keeps going")
check(rx_hm_output.parse_xinput([0, 6, 0, 0, 1]) is None, "the player LED at connect (flags 1): no motors")
check(rx_hm_output.parse_xinput([0, 6, 90, 40, 3]) == (90, 40), "LED and motors together (flags 3): the motors")
check(rx_hm_output.parse_xinput([0x00, 0x80, 0xFF, 0x10]) == (0x80, 0x10), "bare XINPUT_VIBRATION: the high bytes of the two speeds")
check(rx_hm_output.parse_xinput([0, 8, 0, 200, 50, 0, 0, 0, 0]) == (200, 50), "WGI's 9 bytes: the wired pad's USB rumble packet")
check(rx_hm_output.parse_xinput([0, 8, 0, 200, 50, 0, 0, 0]) == (200, 50), "the wired pad's 8-byte USB rumble packet")
check(rx_hm_output.parse_xinput([1, 2]) is None and rx_hm_output.parse_xinput([]) is None, "too short: None")
check(rx_hm_output.parse_xinput([5, 1, 2, 3, 4, 5, 6, 7, 8]) is None, "another long packet (not 00 08): None")


# ---------- the pad classes over a fake controller ----------
class Event:
    def __init__(self):
        self.handlers = []
    def __iadd__(self, h):
        self.handlers.append(h)
        return self
    def __isub__(self, h):
        self.handlers.remove(h)
        return self


class Ctrl:
    def __init__(self):
        self.OutputReceived = Event()
        self.disposed = False
    def Dispose(self):
        self.disposed = True


class Pkt:
    def __init__(self, source, rid, data):
        self.Source, self.ReportId = source, rid
        self.Data = bytes(data)              # HMOutputPacket.Data: a ReadOnlyMemory<byte>, read by the memcopy delegate


sent = []
copy = mem_copy()
backend = types.SimpleNamespace(IntPtr=int, submit_fn=lambda c, p, n: sent.append(ctypes.string_at(p, n)), mem_copy=lambda: copy)
fb = []
ctrl = Ctrl()
pad = rx_hm.DS4Pad(backend, ctrl, lambda *a: fb.append(a))
check(sent == [bytes(rx_report.build_report(S.NEUTRAL_OUT, 0, False))] and len(sent[0]) == rx_hm.REPORT_LEN,
      "DS4: a neutral 63-byte DS4 report is sent at creation")
rx_report.build_report(state(lx=7), 1, False, pad.buf)
pad.submit()
check(sent[-1][0] == 7, "DS4: built in place, sent from the pad's own buffer")
h = ctrl.OutputReceived.handlers[0]
h(ctrl, Pkt(rx_hm.HID_OUTPUT, 0x05, [0x03, 0, 0, 40, 200, 1, 2, 3] + [0] * 23))
h(ctrl, Pkt(rx_hm.HID_OUTPUT, 0x05, [1, 2]))
h(ctrl, Pkt(rx_hm.XINPUT_OUTPUT, 0, [0, 8, 9, 9, 0]))
check(fb == [((200, 40), (1, 2, 3))], f"DS4: rumble + lightbar from 0x05 only, short / other reports ignored {fb}")
check(copy.calls == 2, f"DS4: one copy call per HID packet, the XInput one is not read ({copy.calls})")
pad.close()
check(ctrl.disposed and not ctrl.OutputReceived.handlers, "DS4: close unsubscribes and disposes")

# the whole way back: a game's DS4 output report -> the slot's feedback -> what goes to the sender
import time  # noqa: E402
import rx_feedback as F  # noqa: E402
ctrl2 = Ctrl()
quiet = types.SimpleNamespace(IntPtr=int, submit_fn=lambda c, p, n: None, mem_copy=mem_copy)
ds4_backend = types.SimpleNamespace(create_ds4=lambda slot, on_fb: rx_hm.DS4Pad(quiet, ctrl2, on_fb))
ds4, kind = rx_vpad._hm_pad(ds4_backend, 0, PK_DS4)
F.init()
F.reset(0)
S.alive[0], S.game = True, "game.exe"                             # the game colour applies only in a game
ctrl2.OutputReceived.handlers[0](ctrl2, Pkt(rx_hm.HID_OUTPUT, 0x05, [0x03, 0, 0, 90, 200, 255, 10, 0] + [0] * 23))
f = F.fb[0]
check(kind == "ds4" and (f.large, f.small, f.r, f.g, f.b, f.has_rgb) == (200, 90, 255, 10, 0, True),
      f"game rumble and colour of the DS4 arrive in the slot's feedback: {f}")
val, ours, _b = F._target(0, time.monotonic())
check(val == (90, 200, 255, 10, 0) and ours, f"to the sender: game rumble and colour {val}")
ds4.close()
F.reset(0)
S.alive[0], S.game = False, None

hm_mod = types.ModuleType("HIDMaestro")
hm_mod.HMAxis = object
fake_sys = types.ModuleType("System")
fake_sys.Single = float
fake_gen = types.ModuleType("System.Collections.Generic")
fake_gen.Dictionary = {(object, float): dict}
saved = {k: sys.modules.get(k) for k in ("HIDMaestro", "System", "System.Collections.Generic")}
sys.modules.update({"HIDMaestro": hm_mod, "System": fake_sys, "System.Collections.Generic": fake_gen})
states, fb = [], []
ctrl = Ctrl()
xpad = rx_hm.X360Pad(backend, ctrl, lambda *a: fb.append(a),
                     lambda c, p, axes: states.append((c, rx_xbox.STATE.unpack(ctypes.string_at(p, rx_xbox.STATE.size)), axes)))
for k, m in saved.items():
    if m is None:
        sys.modules.pop(k, None)
    else:
        sys.modules[k] = m
check(len(states) == 1 and states[0][0] is ctrl and states[0][1][:4] == (0.5,) * 4 and states[0][2] == {},
      f"Xbox: a neutral state through the SubmitState delegate at creation, with the reused axis dictionary {states}")
rx_xbox.build_state(state(lt=255, mask=BIT[304]), 0, False, xpad.buf)
xpad.submit()
check(states[-1][1][4] == 1.0 and states[-1][1][6] == rx_xbox.HM_A and states[-1][2] is states[0][2] and not sent[2:],
      "Xbox: the state block from the pad's buffer, the same dictionary, never SubmitRawReport")
h = ctrl.OutputReceived.handlers[0]
h(ctrl, Pkt(rx_hm.XINPUT_OUTPUT, 0, [0, 0, 255, 30, 2]))
h(ctrl, Pkt(rx_hm.XINPUT_OUTPUT, 0, [0, 0x0D, 0, 0, 1]))      # WGI's LED probe while the game rumbles
h(ctrl, Pkt(rx_hm.HID_OUTPUT, 0, [0, 0, 1, 1, 2]))
check(fb == [((255, 30), None)], f"Xbox: XInput rumble only, an LED packet does not stop it {fb}")
xpad.close()
check(ctrl.disposed, "Xbox: close disposes")


# ---------- which virtual pad a slot gets ----------
class HM:
    def __init__(self, fail=None):
        self.made, self.fail = [], fail
    def _make(self, what, slot, on_fb):
        if what == self.fail:
            raise RuntimeError(f"{what} refused")
        self.made.append((what, slot))
        return types.SimpleNamespace(what=what, on_fb=on_fb, buf=bytearray(63), submit=lambda: None, close=lambda: None)
    def create(self, slot, on_fb, composite=False):
        return self._make("ds5", slot, on_fb)
    def create_ds4(self, slot, on_fb):
        return self._make("ds4", slot, on_fb)
    def create_x360(self, slot, on_fb):
        return self._make("x360", slot, on_fb)


rx_vpad.init()
real_get = rx_hm.get
hm = HM()
rx_hm.get = lambda path="": hm
vpad()
cases = (((PK_DUALSENSE, PF_MOTION), "ds5", "ds5"), ((PK_DS4, PF_MOTION), "ds4", "ds4"), ((PK_XBOX, PF_RUMBLE), "x360", "x360"),
         ((PK_OTHER, PF_RUMBLE), "x360", "x360"))
for kind, label, made in cases:
    S.pad_kind[0] = kind
    pad, got = rx_vpad.create_pad(0)
    check(got == label and pad.what == made, f"family {kind[0]} -> {label} ({got}, {pad.what})")
check(all(lbl in rx_vpad.LABELS for _k, lbl, _m in cases), "every kind has a label for the window")
S.pad_kind[0] = (PK_DS4, PF_MOTION)
pad, _label = rx_vpad.create_pad(0)
import rx_feedback as F                                               # noqa: E402
F.reset(0)
pad.on_fb((180, 20), (5, 6, 7))
check((F.fb[0].large, F.fb[0].small) == (180, 20), "the DS4's rumble reaches the game feedback of its slot")
vpad(mirror=False)
S.pad_kind[0] = (PK_XBOX, PF_RUMBLE)
check(rx_vpad.create_pad(0)[1] == "ds5", "mirror off: an Xbox pad gets a DualSense")
vpad()

# no fallback: a refused device is an error for the slot thread, and so is a HIDMaestro that does not load
hm.fail = "x360"
raises(RuntimeError, lambda: rx_vpad.create_pad(0), "HIDMaestro Xbox refused: the error reaches the slot thread")
hm.fail = None
def no_hm(path=""):
    raise rx_hm.HMError("administrator rights required")
rx_hm.get = no_hm
e = raises(rx_vpad.HMUnavailableError, lambda: rx_vpad.create_pad(0), "HIDMaestro does not load: no pad")
check("administrator" in str(e) and "administrator" in rx_vpad.hm_note and "administrator" in rx_vpad.no_hm_reason(),
      f"the reason goes with the error and to the window ({rx_vpad.hm_note})")
rx_hm.get = lambda path="": hm
check(rx_vpad.create_pad(0)[1] == "x360" and rx_vpad.hm_note is None and rx_vpad.no_hm_reason() == "",
      "HIDMaestro loads again: the reason is gone")

# the placeholder (and a pad before its padkind) keeps the slot's last kind
S.pad_kind[0] = (PK_XBOX, PF_RUMBLE)
check(rx_vpad.physical_family(0) == PK_XBOX, "padkind known: its family")
S.pad_kind[0] = None
check(rx_vpad.physical_family(0) == PK_XBOX and rx_vpad.create_pad(0)[1] == "x360",
      "padkind not known (placeholder / just connected): the slot's last family, no re-plug of an Xbox placeholder")
check(rx_vpad.physical_family(1) == PK_DUALSENSE, "a slot that never had a pad: a DualSense")
rx_vpad.init()
check(rx_vpad.physical_family(0) == PK_DUALSENSE, "init() starts every slot as a DualSense")
rx_hm.get = real_get
print("HM PADS OK")
