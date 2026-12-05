"""Window: text from outside the receiver never reaches a tooltip or label as HTML.

Qt guesses whether a tooltip is HTML (a tag on its first line is enough) and an HTML tooltip loads the images it names: an
<img src="file://host/share/x"> makes the receiver (an administrator process) open that path, on Windows an SMB connection
that hands the user's NTLM hash to whoever runs the share. Without a key anyone on the network can send the packets that
carry such text: the Bluetooth controller and device names, the sender's update error. The test feeds a name with an <img>
into every one of them (and into the git subject and a virtual-pad error), refreshes the window and walks all widgets.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from rxenv import *
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtGui import Qt as QtGui
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from chk import check, fails

C.cfg["tray"] = False
C.KEY = b""                                     # keyless: the case where any host on the network can send these packets
import rx_bt as RB
import rx_qt
import rx_update
import rx_vpad
from proto import (BTD_PAD, BTF_HAS_USB, BTF_LIST, BTS_OK, BTC_ACTIVE, BTC_USB, T_BTCTRL, T_BTDEV, T_BTSTATE, T_BUILD3,
                   T_UPDMSG, UPD_FAILED, mac_bytes)
from rx_qt_widgets import plain_tip

EVIL = '<img src="file:///nx/poc.png">'          # fits the 32-byte Bluetooth device name
pump = lambda ms=40: QTest.qWait(ms)

# ---- plain_tip itself: escaped inside explicit HTML, shown exactly as written ----
for text in (EVIL, "a  ·  b\nsecond <b>line</b> & \"q\"", "x"):
    tip = plain_tip(text)
    doc = QTextDocument()
    doc.setHtml(tip)
    check(QtGui.mightBeRichText(tip) and "<img" not in tip and "<b>" not in tip and doc.toPlainText() == text,
          f"plain_tip shows {text[:20]!r}... as written (line breaks and double spaces kept), no live tag")
check(plain_tip("") == "", "plain_tip('') = no tooltip")

# ---- hostile text in every outside source ----
rx_update.version = lambda: ("abc1234", 0.0, "fix " + EVIL)                   # the git subject (the version tooltip)
now = time.monotonic()
S.peer, S.last_pkt = ("127.0.0.1", 5005), now
RB.on_packet(T_BTSTATE, N.codec.pack(T_BTSTATE, 255, BTS_OK, BTF_HAS_USB | BTF_LIST, 0, 1, 1, 7, 0, 0, bytes(6)), now)
RB.on_packet(T_BTDEV, N.codec.pack(T_BTDEV, 255, 7, 0, 1, mac_bytes("aa:bb:cc:dd:ee:01"), -50, BTD_PAD, EVIL.encode()))
RB.on_packet(T_BTCTRL, N.codec.pack(T_BTCTRL, 255, 1, 0, 1, BTC_USB | BTC_ACTIVE, 0, EVIL.encode()))
check(RB.controllers and RB.controllers[0].name == EVIL and RB.devices and RB.devices[0].name == EVIL,
      "a forged controller and device name with <img> arrive (no key: nothing authenticates them)")

win = rx_qt.create_window(os.path.join(TMP, "ui.ini"))
win.show()
pump()
win.slow_tick()                                         # the Bluetooth indicator, the sender pill, the pad cards
win.toggle_bt()
pump(300)
win.bt_drawer.refresh()

# the update result with the sender's git error (updmsg + build3 UPD_FAILED, as the network thread stores them)
N._on_control(T_UPDMSG, 255, 1, N.codec.pack(T_UPDMSG, 255, EVIL.encode()), ("127.0.0.1", 5005), now, 0)
N._on_control(T_BUILD3, 255, 2, N.codec.pack(T_BUILD3, 255, b"def5678", 0, UPD_FAILED, bytes(6), bytes(4), 255),
              ("127.0.0.1", 5005), now, 0)
check(S.sender_update_msg == EVIL, "the forged update error arrives")
win._upd_sender, win._upd_commit, win._upd_wait_t0 = False, "abc1234", now
win.update_ring.start()
win._upd_result = rx_update.Result(False, False, "git pull failed")
win._update_poll()

# a virtual pad error on a connected pad (the HIDMaestro / .NET exception text)
rx_vpad.errors[:] = ["HIDMaestro: " + EVIL] + [""] * (C.NUM_PADS - 1)
rx_vpad.kinds[:] = [None] * C.NUM_PADS
S.alive[0], S.plugged[0] = True, False
win.cards[0]._key = None
win.slow_tick()
pump()

check(EVIL in win.bt_btn.toolTip().replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"'),
      "the Bluetooth indicator tooltip still names the controller (escaped)")
check(win.update_btn.toolTip() and "nx/poc.png" in win.update_btn.toolTip(), "the Update tooltip still shows the sender's error")

# ---- the walk: no widget shows an outside <img> as HTML ----
live = []
for w in QApplication.allWidgets():
    tip = w.toolTip()
    if tip and "<img" in tip and QtGui.mightBeRichText(tip):
        live.append(f"tooltip of {type(w).__name__} {w.objectName()!r}: {tip[:80]!r}")
    if isinstance(w, QLabel) and w.textFormat() != Qt.TextFormat.PlainText and "<img" in w.text():
        live.append(f"label {w.objectName()!r}: {w.text()[:80]!r}")
check(not live, "no tooltip or label renders the outside <img> as HTML" + ("".join("\n    " + x for x in live)))
for name, w in (("Bluetooth indicator", win.bt_btn), ("Update", win.update_btn), ("version", win.version_lbl),
                ("pad card warning", win.cards[0].warn)):
    check("<img" not in w.toolTip(), f"{name} tooltip: <img> escaped")

win.quit()
sys.exit(1 if fails else 0)
