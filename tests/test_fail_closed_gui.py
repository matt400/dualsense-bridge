"""Window in TV mode without an HMAC key: the pad reaches only the pairing controls (the bar's "Pair now", the pairing block
in Settings); the rest of the window ignores it. With a key the navigation is as before."""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from rxenv import *
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from chk import check, fails, settle_drawers
from rx_buttons import BIT, BUTTON_CODES

C.cfg["tray"] = False
import rx_pairing, rx_qt
pump = lambda ms=40: QTest.qWait(ms)


def activate(w):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(w)
    pump()


press_t = [time.monotonic()]
def press(name):
    """Press and release a button of pad 0 through PadNav, as the window does every 33 ms."""
    t = press_t[0] = press_t[0] + 1.0
    if name.startswith("dpad_"):
        state(0, hat={"dpad_up": (0, -1), "dpad_down": (0, 1), "dpad_left": (-1, 0), "dpad_right": (1, 0)}[name])
    else:
        state(0, mask=BIT[BUTTON_CODES[name]])
    win.nav.tick(t); state(0); win.nav.tick(t + 0.05); pump(10)


C.KEY = b""
S.peer, S.last_pkt = ("127.0.0.1", 5005), time.monotonic()      # the sender online: "Pair now" is enabled
pairing_sent = []
N.send_peer = pairing_sent.append
win = rx_qt.create_window(os.path.join(TMP, "ui.ini")); win.resize(1180, 820); win.show()
win.set_fullscreen(True); pump(150); activate(win)
state(0); win.slow_tick(); pump()
check(win.pair_bar.isVisible() and win.pair_now.isEnabled(), "no key: the pairing bar with an enabled 'Pair now'")

win.bt_btn.setFocus(Qt.FocusReason.TabFocusReason)
press("cross"); settle_drawers(win)
check(not any(d.is_open() for d in win.drawers), "no key: cross on the Bluetooth icon does nothing (focus outside the pairing bar)")
check(QApplication.focusWidget() is win.pair_now, f"no key: that cross only moves the focus to 'Pair now' ({QApplication.focusWidget()})")
slot = win.ed.slot
for name in ("dpad_down", "dpad_up", "dpad_right", "r1", "l1"):
    press(name)
    fw = QApplication.focusWidget()
    check(fw is not None and win.pair_bar.isAncestorOf(fw), f"no key: {name} keeps the focus in the pairing bar ({fw})")
check(win.ed.slot == slot, "no key: L1 / R1 do not switch the pad")
press("circle")
check(win.fullscreen(), "no key: circle does not leave full screen")

press("cross"); pump(100)
dlg = win.settings_dlg
check(dlg is not None and dlg.isVisible() and rx_pairing.active() and pairing_sent,
      "no key: cross on 'Pair now' opens Security and starts pairing")
rx_pairing.cancel(); pump(50); activate(dlg); dlg._pair_state(); pump()
dlg.tabs.setFocus(Qt.FocusReason.TabFocusReason)
for name in ("dpad_down", "dpad_down", "dpad_up"):
    press(name)
    fw = QApplication.focusWidget()
    check(fw is not None and dlg.pair_group.isAncestorOf(fw), f"no key, Settings: {name} stays in the pairing block ({fw})")
press("circle"); pump(50)
check(not dlg.isVisible(), "no key, Settings: circle closes it")

C.KEY = TEST_KEY
activate(win); win.bt_btn.setFocus(Qt.FocusReason.TabFocusReason)
press("cross"); settle_drawers(win)
check(any(d.is_open() for d in win.drawers), "with a key: cross on the Bluetooth icon opens the drawer as before")
sys.exit(1 if fails else 0)
