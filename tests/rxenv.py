"""Receiver test environment on Linux: Windows stubs (ctypes.windll), a fake HIDMaestro backend (fake_hm) and a call log."""
import ctypes, sys, types, tempfile, os
RX = sys.argv[1]
sys.path.insert(0, RX)
sys.path.insert(1, RX + "/../common")
class _F:
    def __getattr__(s, n): return _F()
    def __call__(s, *a, **k): return 1
ctypes.windll = types.SimpleNamespace(kernel32=_F(), user32=_F(), winmm=_F(), shcore=_F())
TMP = tempfile.mkdtemp()
import rx_config
rx_config.init(["--pads", "2", "--remap-file", os.path.join(TMP, "remap.json")])      # tests run with two slots
from rx_config import C
C.REMAP_PATH = os.path.join(TMP, "remap.json")
import rx_winapi as W
calls = []
W.send_mouse = lambda f, dx=0, dy=0, data=0: calls.append(("m", f, dx, dy, data))
W.send_click = lambda d, u: calls.append(("c", d, u))
W.send_keys = lambda *vks: calls.append(("k",) + vks)
W.foreground_exe = lambda: FG[0]
FG = [None]
import rx_buttons, rx_state as S, rx_mouse as M, rx_net as N, rx_hotkeys as H, rx_feedback as F
store = rx_buttons.RemapStore(C.REMAP_PATH)
S.init(store); M.init(C.NUM_PADS); H.init(C.NUM_PADS); F.init()
import rx_master; rx_master.init(C.NUM_PADS); import rx_testmode; rx_testmode.init(C.NUM_PADS); C.SETTINGS_PATH = os.path.join(TMP, "settings.json")
from proto import Codec, PAD_KEYS
N.codec = Codec()
N.clock.base = 0          # PC clock = perf_counter (tests compute pong2 / state2 times without a random offset)
ORIG_SEND_PEER = N.send_peer
ORIG_SEND_REPEAT = N.send_repeat
N.send_repeat = lambda pkt, n: [N.send_peer(pkt) for _ in range(n)]   # tests: copies right away (spacing: test_receiver_core)
sent = []                                      # packets sent to the sender
N.send_peer = lambda pkt: sent.append(N.codec.parse(pkt) + (pkt,))
BIT = {c: 1 << k for k, c in enumerate(PAD_KEYS)}

def feed(t, i, *v):
    import time
    data = N.codec.pack(t, i, *v); p = N.codec.parse(data); S.last_pkt = time.monotonic(); N.handle(p[0], p[1], data)

def state(i=0, mask=0, hat=(0, 0), lt=0, rt=0, sticks=(128, 128, 128, 128), gyro=(0, 0, 0), batt=80):
    from proto import T_STATE
    lx, ly, rx, ry = sticks
    feed(T_STATE, i, lx, ly, lt, rx, ry, rt, hat[0], hat[1], mask, batt, 0, 0, 0, 8192, *gyro)


class FakePad:
    """A virtual pad the way rx_vpad sees an rx_hm.RawPad: build / buf / submit / close; reports = copies of buf at each submit.

    on_fb is the callback rx_vpad gave the backend: call it like HIDMaestro's output thread would (motors, rgb, trig, leds).
    """
    def __init__(self, slot, on_fb, kind, build):
        from rx_state import NEUTRAL_OUT
        self.slot, self.on_fb, self.kind, self.build = slot, on_fb, kind, build
        self.buf = build(NEUTRAL_OUT, 0, False)
        self.reports, self.closed = [], False

    def submit(self):
        self.reports.append(bytes(self.buf))

    def close(self):
        self.closed = True


class FakeHM:
    """rx_hm.Backend for tests: create / create_ds4 / create_x360 make `pad` objects (FakePad or a subclass), kept in pads."""

    def __init__(self, pad=FakePad):
        self.pad, self.pads = pad, []

    def _make(self, slot, on_fb, kind, build):
        p = self.pad(slot, on_fb, kind, build)
        self.pads.append(p)
        return p

    def create(self, slot, on_fb, composite=False):
        from rx_report import build_ds5_report
        return self._make(slot, on_fb, "ds5", build_ds5_report)

    def create_ds4(self, slot, on_fb):
        from rx_report import build_report
        return self._make(slot, on_fb, "ds4", build_report)

    def create_x360(self, slot, on_fb):
        import rx_xbox
        return self._make(slot, on_fb, "x360", rx_xbox.build_state)


import rx_hm
REAL_HM_GET = rx_hm.get


def fake_hm(pad=FakePad):
    """Make rx_hm.get() return a FakeHM (HIDMaestro "loaded") whose pads are `pad`; -> the FakeHM."""
    hm = FakeHM(pad)
    rx_hm.get = lambda cfg_path="": hm
    return hm


def mem_copy():
    """A stand-in for rx_hm's IL memcopy delegate: (bytes-like "memory", address, capacity) -> bytes copied; counts its calls."""
    def copy(mem, ptr, cap):
        copy.calls += 1
        n = min(len(mem), cap)
        ctypes.memmove(ptr, bytes(mem[:n]), n)
        return n
    copy.calls = 0
    return copy


def no_hm(err="no DLL", **flags):
    """Make rx_hm.get() raise HMError(err) - HIDMaestro cannot load (flags: missing / need_dotnet)."""
    def get(cfg_path=""):
        raise rx_hm.HMError(err, **flags)
    rx_hm.get = get


import contextlib
import rx_timers


class ManualTimers:
    """A fake clock for the hold timers of rx_hotkeys / rx_master: a timer fires only when the test calls advance().

    With real threading.Timer a check like "released before HOLD_S -> nothing happens" depends on the test thread waking
    up in time; on a loaded CI runner the timer could fire first. Here time moves only when the test says so.
    """

    class Timer:
        def __init__(self, at, fn, args):
            self.at, self.fn, self.args, self.cancelled = at, fn, args, False

        def cancel(self):
            self.cancelled = True

    def __init__(self):
        self.now, self.pending = 0.0, []

    def start(self, delay, fn, *args):
        t = self.Timer(self.now + delay, fn, args)
        self.pending.append(t)
        return t

    def advance(self, seconds):
        """Move the clock forward and fire, in time order, every timer that is due and not cancelled."""
        end = self.now + seconds
        while True:
            due = sorted((t for t in self.pending if t.at <= end and not t.cancelled), key=lambda t: t.at)
            if not due:
                break
            t = due[0]
            self.pending.remove(t)
            self.now = t.at
            t.fn(*t.args)
        self.now = end
        self.pending = [t for t in self.pending if not t.cancelled]


@contextlib.contextmanager
def manual_timers():
    """Swap rx_timers.start_timer for a ManualTimers clock inside the block; -> the clock."""
    clock, real = ManualTimers(), rx_timers.start_timer
    rx_timers.start_timer = clock.start
    try:
        yield clock
    finally:
        rx_timers.start_timer = real
