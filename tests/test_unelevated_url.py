"""Receiver: steam:// is never opened by the elevated receiver itself.

The handler of a URL scheme comes from the registry merged with HKCU\\Software\\Classes, which any program of the user can
write, so os.startfile from the receiver running as administrator would start a planted command as administrator. The
receiver goes through rx_winapi.open_as_user: explorer.exe from the Windows folder when elevated (it hands the URL to the
unelevated shell), os.startfile only without elevation.
    python3 tests/test_unelevated_url.py receiver"""
import os, re, sys, time, types
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_hotkeys, rx_minimize

from chk import check, fails

URL = "steam://open/bigpicture"
popen, started = [], []
W.subprocess.Popen = lambda cmd, **kw: popen.append(cmd)
W.windows_dir = lambda: "C:\\Windows"

# elevated on Windows: explorer from the Windows folder, never os.startfile
real_os = W.os
W.os = types.SimpleNamespace(name="nt", startfile=lambda url: started.append(url))
W.is_admin = lambda: True
W.open_as_user(URL)
check(popen == [["C:\\Windows\\explorer.exe", URL]] and not started, f"elevated: explorer by full path ({popen}, {started})")

# not elevated: os.startfile, no extra process
popen.clear(); W.is_admin = lambda: False
W.open_as_user(URL)
check(started == [URL] and not popen, f"not elevated: os.startfile ({started}, {popen})")
W.os = real_os

# no other way out: os.startfile appears only inside rx_winapi.open_as_user
here = os.path.join(os.path.dirname(__file__), "..", "receiver")
bad = [n for n in sorted(os.listdir(here)) if n.endswith(".py") and n != "rx_winapi.py"
       and re.search(r"\bstartfile\(", open(os.path.join(here, n), encoding="utf-8").read())]
check(not bad, f"no os.startfile outside rx_winapi.open_as_user: {bad}")

# the PS hold action goes through it (with a key: the shortcut is allowed)
opened = []
W.open_as_user = lambda url: opened.append(url)
C.PS_HOLD_ACTION = "bigpicture"
PS = BIT[316]
rx_hotkeys.reset(0)
state(0); state(0, mask=PS); time.sleep(C.PS_HOLD_S + 0.15); state(0)
check(opened == [URL], f"PS hold -> Big Picture through open_as_user ({opened})")
check(rx_minimize.STEAM_BP == rx_hotkeys.STEAM_BP == URL, "one Steam Big Picture URL")
sys.exit(1 if fails else 0)
