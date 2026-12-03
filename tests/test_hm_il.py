"""Receiver: the IL helpers from rx_hm on a real CoreCLR.

Always (with pythonnet + .NET): ReadOnlyMemory<byte> -> native buffer with one copy. With HM_DLL=path/to/HIDMaestro.Core.dll also
the real library: the profiles the receiver creates exist, their reports have the sizes our builders write, the SubmitRawReport /
SubmitTouch / SubmitState delegates bind, and the SubmitState fill method reads rx_xbox.build_state's block into the right
HMGamepadState (axis keys from StandardAxes, buttons, hat). No device is created, so it runs on Linux (.NET 10 from apt).
Without pythonnet / .NET the test skips itself (CI does not have it). No Windows stubs for .NET - a real clr is needed.
    python3 tests/test_hm_il.py receiver
    HM_DLL=receiver/hidmaestro/v2.4.1/HIDMaestro.Core.dll python3 tests/test_hm_il.py receiver"""
import ctypes, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "receiver"), os.path.join(HERE, "..", "common")]
if not hasattr(ctypes, "windll"):          # rx_hm imports rx_winapi, which binds Windows DLLs at import; only rx_hm's pure parts run here
    class _AnyDll:
        def __getattr__(self, name):
            return _AnyDll()
        def __call__(self, *a, **k):
            return 0
    ctypes.windll = _AnyDll()                # type: ignore[attr-defined]
    ctypes.WinDLL = lambda *a, **k: _AnyDll()  # type: ignore[attr-defined]
try:
    from pythonnet import load
    load("coreclr")
    import clr
    from System import Action, Array, Byte, IntPtr, Object, ReadOnlyMemory
except Exception as e:  # noqa: BLE001
    print("SKIP  no pythonnet / CoreCLR:", type(e).__name__)
    sys.exit(0)
import rx_hm
import rx_hm_output  # noqa: E402
import rx_hm_il  # noqa: E402

copy = rx_hm_il.memcopy_delegate(clr)
CAP = 64
scratch = bytearray(CAP)
view = (ctypes.c_char * CAP).from_buffer(scratch)
ptr = IntPtr(ctypes.addressof(view))
data = bytes(range(1, 41))
mem = ReadOnlyMemory[Byte](Array[Byte](data), 4, 24)
n = copy(mem, ptr, CAP)
assert n == 24 and bytes(scratch[:24]) == data[4:28] and not any(scratch[24:]), (n, bytes(scratch[:30]))
print("OK  copy of a slice")
scratch[:] = bytes(CAP)
n = copy(ReadOnlyMemory[Byte](Array[Byte](bytes([7]) * 200)), ptr, CAP)
assert n == CAP and bytes(scratch) == bytes([7]) * CAP, n
print("OK  cut to the buffer capacity")
got = []
act = Action[Object, ReadOnlyMemory[Byte]](lambda s, m: got.append(copy(m, ptr, CAP)))
scratch[:] = bytes(CAP)
act.Invoke(None, mem)
assert got == [24] and bytes(scratch[:24]) == data[4:28], got
print("OK  called from .NET as an event delegate")

# an output packet: HMOutputPacket is a struct whose Data field is the ReadOnlyMemory<byte>; RawPad._read copies it in one call
import types  # noqa: E402
from System import ValueTuple  # noqa: E402
out = bytearray(rx_hm.OUT_CAP)
out_view = (ctypes.c_char * rx_hm.OUT_CAP).from_buffer(out)
pad = types.SimpleNamespace(_copy=copy, _out_ptr=IntPtr(ctypes.addressof(out_view)), _out_mv=memoryview(out))
report = bytes([0x03, 0x04, 40, 200]) + bytes(40) + bytes([1, 2, 3])
pkt_t = ValueTuple[ReadOnlyMemory[Byte], Byte]
parsed = []
on_out = Action[Object, pkt_t](lambda _c, pkt: parsed.append(rx_hm_output.parse_output(rx_hm_output.OUT_REPORT, rx_hm.RawPad._read(
    pad, types.SimpleNamespace(Data=pkt.Item1)))))
on_out.Invoke(None, pkt_t(ReadOnlyMemory[Byte](Array[Byte](report)), 2))
assert parsed == [((200, 40), (1, 2, 3), None)], parsed
print("OK  an output packet's Data (a struct field) copied and parsed")

dll = os.environ.get("HM_DLL")
if not dll:
    print("HM IL OK (set HM_DLL to also check a HIDMaestro.Core.dll)")
    sys.exit(0)
dll = os.path.abspath(dll)
sys.path.append(os.path.dirname(dll))
clr.AddReference(dll)
from HIDMaestro import HMAxis, HMButton, HMContext, HMController, HMHat, HMMouseButtons, HMTouchContact  # noqa: E402
from System import Single  # noqa: E402
from System.Collections.Generic import Dictionary  # noqa: E402
import rx_report, rx_state, rx_xbox  # noqa: E402

ctx = HMContext()
ctx.LoadDefaultProfiles()
sizes = {}
for name in (rx_hm.PROFILE, rx_hm.PROFILE_COMPOSITE, rx_hm.PROFILE_DS4, rx_hm.PROFILE_X360):
    p = ctx.GetProfile(name)
    assert p is not None, (name, rx_hm.profile_issues(ctx))
    sizes[name] = int(p.InputReportSize)
print("OK  profiles:", sizes)
# the raw input report without its ID byte is what rx_report builds (63 B)
for name in (rx_hm.PROFILE, rx_hm.PROFILE_DS4):
    assert sizes[name] - 1 == rx_report.REPORT_LEN == rx_hm.REPORT_LEN, (name, sizes[name])
ds4 = ctx.GetProfile(rx_hm.PROFILE_DS4)
assert (int(ds4.VendorId), int(ds4.ProductId)) == (0x054C, 0x09CC), (ds4.VendorId, ds4.ProductId)
x360 = ctx.GetProfile(rx_hm.PROFILE_X360)
assert (int(x360.VendorId), int(x360.ProductId)) == (0x045E, 0x028E), (x360.VendorId, x360.ProductId)
print("OK  report sizes and USB ids")

rx_hm_il.submit_delegate(clr, HMController)
rx_hm_il.touch_delegate(clr, HMController, HMTouchContact, HMMouseButtons)
keys = rx_hm_il.axis_keys(x360)
assert [str(k) for k in keys] == ["X", "Y", "Rx", "Ry", "Vx", "Vy"], [str(k) for k in keys]
fill, submit = rx_hm_il.state_delegates(clr, HMController, keys)
print("OK  SubmitRawReport / SubmitTouch / SubmitState delegates bind; Xbox 360 axis keys", [str(k) for k in keys])

from rx_buttons import BIT  # noqa: E402
from rx_padstate import PadState  # noqa: E402
s = PadState(lx=0, ly=255, rx=128, ry=64, lt=255, rt=0, hx=1, hy=-1, mask=BIT[304] | BIT[307] | BIT[316])   # cross, triangle, PS
block = rx_xbox.build_state(s, 0, False)
bview = (ctypes.c_char * len(block)).from_buffer(block)
axes = Dictionary[HMAxis, Single]()
st = fill(IntPtr(ctypes.addressof(bview)), axes)
vals = [float(st.Axes[k]) for k in keys]
assert vals == [0.0, 1.0, 0.5, 64 / 256, 1.0, 0.0], vals
assert int(st.Buttons) == int(HMButton.A) | int(HMButton.Y) | int(HMButton.Guide), int(st.Buttons)
assert int(st.Hat) == int(HMHat.NorthEast), int(st.Hat)
assert st.Axes is not None and int(axes.Count) == 6
print("OK  SubmitState fill: axes, buttons, hat")

# the constants rx_xbox / rx_hm hardcode (so the hot path needs no .NET lookups) are the DLL's own enum values
from HIDMaestro import HMOutputSource  # noqa: E402
names = {"HM_A": "A", "HM_B": "B", "HM_X": "X", "HM_Y": "Y", "HM_LB": "LeftBumper", "HM_RB": "RightBumper", "HM_BACK": "Back",
         "HM_START": "Start", "HM_LS": "LeftStick", "HM_RS": "RightStick", "HM_GUIDE": "Guide"}
bad = {k: (getattr(rx_xbox, k), int(getattr(HMButton, v))) for k, v in names.items() if getattr(rx_xbox, k) != int(getattr(HMButton, v))}
assert not bad, bad
octants = {(0, 0): "None", (0, -1): "North", (1, -1): "NorthEast", (1, 0): "East", (1, 1): "SouthEast", (0, 1): "South",
           (-1, 1): "SouthWest", (-1, 0): "West", (-1, -1): "NorthWest"}
bad = {d: rx_xbox.HM_HAT[d] for d, v in octants.items() if rx_xbox.HM_HAT[d] != int(getattr(HMHat, v))}
assert not bad, bad
assert (rx_hm.HID_OUTPUT, rx_hm.XINPUT_OUTPUT) == (int(HMOutputSource.HidOutput), int(HMOutputSource.XInput))
print("OK  HMButton / HMHat / HMOutputSource values match rx_xbox and rx_hm")
try:
    submit(None, IntPtr(ctypes.addressof(bview)), axes)
except Exception as e:  # noqa: BLE001 - a null controller: the IL ran up to the SubmitState call
    assert "NullReference" in type(e).__name__ + str(e), repr(e)
else:
    raise AssertionError("SubmitState on a null controller did not throw")
print("OK  SubmitState delegate runs up to the call")

# the HID mouse (rx_hidmouse): its profile builds, its buttons are the DLL's bits, a report fills HMMouseState
import rx_hidmouse  # noqa: E402
from HIDMaestro import HMMouseState  # noqa: E402
mp = rx_hm.mouse_profile(rx_hidmouse.VID, rx_hidmouse.PID)
assert (int(mp.VendorId), int(mp.ProductId)) == (rx_hidmouse.VID, rx_hidmouse.PID), (mp.VendorId, mp.ProductId)
assert (rx_hidmouse.LEFT, rx_hidmouse.RIGHT) == (int(HMMouseButtons.Left), int(HMMouseButtons.Right))
ms = HMMouseState()
ms.X, ms.Y, ms.Wheel, ms.Pan, ms.Buttons = -300, 7, 1, -2, HMMouseButtons(rx_hidmouse.LEFT)
assert (int(ms.X), int(ms.Y), int(ms.Wheel), int(ms.Pan), int(ms.Buttons)) == (-300, 7, 1, -2, 1)
submit_mouse = rx_hm_il.mouse_delegate(clr, HMController, HMMouseState)
try:
    submit_mouse(None, ms)
except Exception as e:  # noqa: BLE001 - a null controller: the IL ran up to the SubmitMouse call
    assert "NullReference" in type(e).__name__ + str(e), repr(e)
else:
    raise AssertionError("SubmitMouse on a null controller did not throw")
print("OK  HID mouse: profile", int(mp.InputReportSize), "B, buttons, HMMouseState")
print("HM IL OK (with", os.path.basename(os.path.dirname(dll)), ")")
