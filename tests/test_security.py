"""Receiver: security review - protocol v3 with a key (tokens, recordings, the ping as the source of the sender clock,
warnings), DSU local only with a client limit, only the pinned HIDMaestro installs, the problem list in Settings,
plain text in window labels.
    python3 tests/test_security.py receiver"""
import hmac
import os, socket, struct, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import proto
import rx_dsu
import rx_events as ev
import rx_hm_update as U
import rx_net
import rx_security
from proto import FRESH_PAST_MS, T_PING, T_STATE, Codec, EpochClock

from chk import check, fails


ST = (128, 128, 0, 128, 128, 0, 0, 0, 0, 80, 0, 0, 0, 8192, 0, 0, 0)

# ---------- protocol v3 on the receiver side ----------
C.KEY = b"sekret"
rx_net._sender_clock = None
codec = rx_net.make_codec()
tx_clock = EpochClock()                                         # the sender clock
tx = Codec(b"sekret", token=lambda: rx_net.clock.ms32(), now_ms=tx_clock.ms32)


def signed_v2(ptype, idx, *vals):
    """A packet in the old signed v2 format (a sender from before protocol v3, or a recording of one)."""
    msg = proto.FRAMED[ptype].pack(proto.HDR0 | proto.WIRE.get(ptype, ptype), idx, 1, *vals)
    return msg + hmac.digest(b"sekret", msg, "sha256")[:proto.MAC_LEN]


t0 = tx_clock.ns()
check(codec.parse(tx.pack(T_PING, 255, t0))[0] == T_PING, "the sender's v3 ping is accepted (pings carry the token 0)")
arr = time.perf_counter_ns()
rx_net.note_ping(t0, arr)
check(rx_net.sender_token() is not None and proto.token_fresh(rx_net.sender_token(), tx_clock.ms32()),
      "token for the sender = its clock (from the ping) - fresh on its side")
rx_net.note_ping(t0 - 10_000_000_000, arr + 1000)           # a replayed old ping (pings are not checked)
check(rx_net._sender_clock == (t0, arr), "a replayed old ping does not set the sender clock back (commands do not stop working)")

pkt = tx.pack(T_STATE, 0, *ST)
check(codec.parse(pkt)[0] == T_STATE and codec.parse(pkt) is None, "v3 state accepted once, an exact repeat rejected")
check(codec.parse(signed_v2(T_STATE, 0, *ST)) is None and codec.legacy_t > 0,
      "a signed v2 rejected and noted (an old sender version or a recording of one)")
rx_net._times.first_ping -= 5        # the recording arrives after the clock sync (right after start - no entry, test_loss_indicator_restart)
stale = Codec(b"sekret", token=lambda: (rx_net.clock.ms32() - FRESH_PAST_MS - 1000) & 0xFFFFFFFF)
check(codec.parse(stale.pack(T_STATE, 0, *ST)) is None and codec.stale == 1, "an expired stamp is rejected")
rx_net.codec = codec
seq = max((e.seq for e in ev.since(0)), default=0)
rx_net.check_key(time.monotonic())
texts = [e.text for e in ev.since(seq)]
check(any("v2" in t for t in texts) and any("przeterminowane" in t for t in texts),
      f"log: warnings about signed v2 packets and expired ones: {texts}")

# pong2: PC clock with a random offset, the network measurement computed on the same clock
base = rx_net.clock.base
rx_net.clock.base = 123_456_789_000
arr = time.perf_counter_ns()
pc_us = (arr + rx_net.clock.base) // 1000 - 700
check(rx_net._latency((pc_us & 0xFFFFFFFF, 1500, 300), arr) == (arr, 1500, 300, 700),
      "network measurement (state2) on the offset clock - the same as in pong2")
rx_net.clock.base = base

rx_net.codec = Codec(); C.KEY = b""

# ---------- DSU: this computer only, client limit ----------
probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); probe.bind(("127.0.0.1", 0))
C.DSU_PORT = probe.getsockname()[1]; probe.close()
check(C.DSU_BIND == "127.0.0.1" and C.DSU_MAX_CLIENTS == 4, "DSU on 127.0.0.1 by default, at most 4 clients")
rx_dsu.start()
check(rx_dsu.dsu.getsockname()[0] == "127.0.0.1", "the DSU socket is not reachable from the network")
clients = []
for _ in range(6):
    cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); cli.bind(("127.0.0.1", 0))
    body = struct.pack("<I", 0x100002) + bytes(8)
    cli.sendto(struct.pack("<4sHHII", b"DSUC", 1001, len(body), 0, 1) + body, ("127.0.0.1", C.DSU_PORT))
    clients.append(cli)
time.sleep(0.5)
check(len(rx_dsu.dsu_clients) == 4, f"DSU client limit (spoofed addresses): {len(rx_dsu.dsu_clients)}")
S.stop.set(); time.sleep(0.3); S.stop.clear()

# ---------- HIDMaestro: only the pinned version is installed ----------
U.root = lambda: TMP
installs = []
U.install = lambda tag, url, opener=None: installs.append((tag, url))
U.cleanup = lambda keep: None
U.refresh_status = lambda: U.status
real_pin = (U.PINNED_TAG, U.PIN_ERROR)
U.PINNED_TAG, U.PIN_ERROR = "v1.1.0", ""
U.status = U.Status(version="v1.0.0")
U.check()
check(installs == [("v1.1.0", U.zip_url("v1.1.0"))], f"the pinned release installs from its fixed link: {installs}")
installs.clear(); U.status = U.Status(version="v1.1.0")
U.check()
check(not installs, "the pinned version is already there: nothing to install")
U.status = U.Status(version="v1.2.0")
U.check()
check(not installs, "a downloaded version newer than the pin is no reason to downgrade")
U.PINNED_TAG, U.PIN_ERROR = "", "hm_pin.json: missing"
U.status = U.Status(version="v1.0.0")
st = U.check()
check(not installs and "hm_pin.json" in st.error, f"no usable pin: nothing is installed, the reason is shown: {st.error!r}")
U.PINNED_TAG, U.PIN_ERROR = real_pin

# ---------- problem list (Settings -> Security, log at start) ----------
codes = {i.code for i in rx_security.issues()}
check("key" in codes and "dsu" not in codes, f"no key: problem 'key'; DSU local - no problem: {codes}")
C.KEY, C.DSU_BIND = b"x", "0.0.0.0"
codes = {i.code for i in rx_security.issues()}
check(codes == {"dsu"}, f"DSU on the network: problem 'dsu': {codes}")
C.KEY, C.DSU_BIND = b"", "127.0.0.1"
check(rx_security.harden()[0] is False, "folder hardening outside Windows / without administrator: refusal, no exception")

# ---------- an elevated receiver in a folder a regular user can change: git is refused ----------
import types
import rx_update
import rx_winapi

# rx_winapi.code_exposed: owner OR write permission (an admin-owned folder under C:\ inherits "Authenticated Users: Modify")
real_w = (rx_winapi.admin_owned, rx_winapi.user_writable)
for owned, writable, want in ((True, False, False), (True, True, True), (False, False, True), (False, None, True),
                              (True, None, None), (None, False, None), (None, True, True)):
    rx_winapi.admin_owned, rx_winapi.user_writable = (lambda p, o=owned: o), (lambda p, w=writable: w)
    check(rx_winapi.code_exposed("x") is want, f"code_exposed(owner admin={owned}, user-writable={writable}) = {want}")
rx_winapi.admin_owned, rx_winapi.user_writable = real_w
check(rx_winapi.user_writable(TMP) is None, "user_writable outside Windows: unknown, no exception")

exposed = {"value": True}
fake_w = types.SimpleNamespace(is_admin=lambda: True, started_safely=lambda: True, code_exposed=lambda p: exposed["value"], admin_owned=lambda p: True)
real_winapi = rx_security._winapi
rx_security._winapi = lambda: fake_w
check(rx_security.code_exposed() and "folder" in {i.code for i in rx_security.issues()},
      "admin-owned but user-writable folder: reported as the 'folder' problem")
repo = os.path.join(TMP, "repo"); os.makedirs(os.path.join(repo, ".git"), exist_ok=True)
calls = []
real_git = rx_update.gitupdate.git
rx_update.gitupdate.git = lambda *a, **k: calls.append(a) or real_git(*a, **k)
r = rx_update.update(root=repo, git="git", pip=False)
check(not r.ok and not r.changed and "Zabezpiecz folder" in r.text and not calls,
      f"exposed folder: the update is refused before any git command: {r.text!r} {calls}")
check(rx_update.check_available(root=repo, git="git") is None and not calls, "exposed folder: no background git fetch")
# an own HIDMaestro DLL (Settings -> Pads) in a folder a regular user can change: reported, the downloaded one is never checked
import rx_settings
dll_dir = os.path.join(TMP, "mydll"); os.makedirs(dll_dir, exist_ok=True)
seen = []
fake_w.code_exposed = lambda p: seen.append(p) or (exposed["value"] if p in (rx_security.repo_root(), rx_security.code_dir())
                                                   or p.endswith(".git") else p.startswith(dll_dir))
check("dll" not in {i.code for i in rx_security.issues()} and not any(p.startswith(dll_dir) for p in seen),
      "no own DLL path: nothing to check")
rx_settings.cur = rx_settings.replace(rx_settings.cur, vpad=rx_settings.replace(rx_settings.cur.vpad, hm_dll=dll_dir))
check("dll" in {i.code for i in rx_security.issues()} and os.path.join(dll_dir, "HIDMaestro.Core.dll") in seen,
      f"own DLL folder writable by users: problem 'dll', the DLL path is checked ({seen[-2:]})")
fake_w.code_exposed = lambda p: exposed["value"] if not p.startswith(dll_dir) else False
check("dll" not in {i.code for i in rx_security.issues()}, "own DLL in a folder only administrators can change: no problem")
rx_settings.cur = rx_settings.Settings()
fake_w.code_exposed = lambda p: exposed["value"]
exposed["value"] = False
check(not rx_security.code_exposed() and "folder" not in {i.code for i in rx_security.issues()},
      "folder writable by administrators only: no problem")
rx_update.gitupdate.git = real_git
rx_security._winapi = real_winapi
check(not rx_security.code_exposed(), "outside Windows: never exposed (the receiver has no more rights than the user)")

# ---------- window: text from the network as plain text ----------
try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from rx_qt_bt import ElidedLabel
    from rx_qt_widgets import label
    check(label("<b>x</b>").textFormat() == Qt.TextFormat.PlainText, "window labels: plain text (no HTML)")
    el = ElidedLabel("name"); el.set_full("<img src=x>Pad")
    check(el.textFormat() == Qt.TextFormat.PlainText and el.toolTip() == "<qt style='white-space:pre-wrap'>&lt;img src=x&gt;Pad</qt>",
          "Bluetooth name with tags: plain text and a tooltip with HTML escaped")
except ImportError:
    print("SKIP window (no PySide6)")

if fails:
    sys.exit(1)
print("SECURITY OK")
