"""Runs the real receiver_controller.main() (no GUI) with Windows stubs and sends packets over UDP."""
import ctypes, sys, types, threading, time, socket, tempfile, os
RX = sys.argv[1]; sys.path.insert(0, RX)
sys.path.insert(1, RX + "/../common")
class _F:
    def __getattr__(s, n): return _F()
    def __call__(s, *a, **k): return 1
ctypes.windll = types.SimpleNamespace(kernel32=_F(), user32=_F(), winmm=_F(), shcore=_F())
REPORTS = []
class Pad:                                     # a HIDMaestro DualSense as rx_vpad drives it (rx_hm.RawPad's interface)
    def __init__(self, build):
        from rx_state import NEUTRAL_OUT
        self.build, self.buf = build, build(NEUTRAL_OUT, 0, False)
    def submit(self): REPORTS.append(bytes(self.buf[:12]))
    def close(self): pass
class HM:                                      # rx_hm.Backend: HIDMaestro loaded
    def create(self, slot, on_fb, composite=False):
        from rx_report import build_ds5_report
        return Pad(build_ds5_report)
import rx_hm
rx_hm.get = lambda cfg_path="": HM()
errors = []
threading.excepthook = lambda a: errors.append(f"{a.thread.name}: {a.exc_type.__name__}: {a.exc_value}")
tmp = tempfile.mkdtemp()
sys.argv = ["receiver_controller.py", "--no-gui", "--remap-file", os.path.join(tmp, "r.json")]
import rx_config
_init = rx_config.init
def init(argv=None):
    C = _init(argv); C.IN_PORT = 25005; C.DSU_PORT = 26799; C.GAME_PROFILES = True; C.CONSOLE_PATH = os.path.join(tmp, "console.json")
    return C
rx_config.init = init
import receiver_controller
t = threading.Thread(target=receiver_controller.main, name="main", daemon=True); t.start()
time.sleep(1.0)
import rx_state as S, rx_winapi as W
W.foreground_exe = lambda: "game.exe"
from proto import Codec, T_STATE, T_IDENT, T_PING
c = Codec(); s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.sendto(c.pack(T_IDENT, 0, b"aa:bb:cc:dd:ee:ff"), ("127.0.0.1", 25005))
for k in range(20):
    s.sendto(c.pack(T_STATE, 0, 200 - (k % 2), 128, 0, 128, 128, 0, 0, 0, 1, 77, 0, 0, 0, 8192, 0, 0, 0), ("127.0.0.1", 25005))
    time.sleep(0.02)
time.sleep(0.6)   # the game window: 2 polls every 0.5 s
for k in range(3):
    s.sendto(c.pack(T_STATE, 0, 200 - (k % 2), 128, 0, 128, 128, 0, 0, 0, 1, 77, 0, 0, 0, 8192, 0, 0, 0), ("127.0.0.1", 25005)); time.sleep(0.03)
print("alive:", S.alive[0], "pad_id:", S.pad_id[0], "game:", S.game, "pad reports:", len(REPORTS),
      "lx:", REPORTS[-1][0] if REPORTS else None)
assert S.alive[0] and S.pad_id[0] == "aa:bb:cc:dd:ee:ff" and S.game == "game.exe" and REPORTS and REPORTS[-1][0] == 200
names = {th.name for th in threading.enumerate()}
assert "gyro stick" in names, f"the tilt-to-stick thread is not running: {sorted(names)}"   # regression: it was never started
S.stop.set(); time.sleep(0.5)
assert not errors, errors
print("STARTUP OK - main() starts, all threads run without exceptions")
