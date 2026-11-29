"""Window: the "Skróty pada" panel - a list from the current settings (console mode button, master actions, long PS, a crown
next to master features), opening from the header, one panel at a time (Bluetooth / shortcuts) and pad control in TV mode
(D-pad scrolls, ○ closes, focus goes back to the icon). Screenshot: tests/keys_drawer.png."""
import sys, os, time
from dataclasses import replace
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from rxenv import *                                              # noqa
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

C.cfg["tray"] = False
import rx_console
import rx_qt
import rx_settings
import rx_shortcuts as SC
from rx_buttons import BIT, BUTTON_CODES
from chk import ok, settle_drawers
pump = lambda ms=40: QTest.qWait(ms)
SHOTS = os.environ.get("SHOTS") or os.path.dirname(__file__)


def activate(w):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(w)
    pump()


def flat():
    return {(g.title, sc.keys): sc for g in SC.groups() for sc in g.items}


# ---------- data: from the current settings ----------
rx_console.ctl = rx_console.Console(rx_console.ConsoleConfig(toggle_button="options", double_click_ms=500))
cur = rx_settings.cur
rx_settings.cur = replace(cur, master=replace(cur.master, pad="aa:bb:cc:dd:ee:01", claim_hold=False,
                                              actions={"pause": "options", "close_game": "", "sleep": "square",
                                                       "shutdown": ""}))
C.PS_HOLD_ACTION, C.PS_SHARE_ACTION = "bigpicture", "none"
f = flat()
keys = {k for _t, k in f}
assert ("options", "×2") in keys and "500 ms" in f["Tryb konsoli", ("options", "×2")].text, "console mode button from the settings"
assert ("ps", "+", "options") in keys and ("ps", "+", "square", "1,2 s") in keys, "master actions (dangerous ones with a hold time)"
assert not any("r3" in k for k in keys), "master takeover off - not shown"
assert ("ps", "+", "share") not in keys, "PS + Share = none - not shown"
assert ("options", "+", "share") in keys, "leaving the Test view: Options + Create"
assert any(sc.text == "Steam Big Picture" for sc in f.values()), "long PS action"
assert SC.master_only("console") and SC.master_only("actions") and not SC.master_only("profile")
C.PS_MODIFIER = False
assert [sc.keys for sc in SC.groups()[0].items] == [("ps",)] and SC.groups()[0].note, "PS shortcuts off"
C.PS_MODIFIER = True
ok("list from the settings: console mode button, master actions, long PS; disabled shortcuts skipped")

# ---------- window ----------
S.peer = ("127.0.0.1", 5005)
win = rx_qt.create_window(os.path.join(TMP, "ui.ini")); win.resize(1180, 820); win.show(); activate(win)
d = win.keys_drawer
assert not d.is_open() and not d.isVisible()
win.keys_btn.click(); settle_drawers(win)
assert d.is_open() and d.isVisible() and d.rows
crowned = {r.shortcut.feature for r in d.rows if r.crown is not None}
assert crowned == {"console", "actions", "ps_hold"}, crowned
assert "Korona" in d.legend.text()
d.grab().save(os.path.join(SHOTS, "keys_drawer.png"))
win.bt_btn.click(); settle_drawers(win)
assert win.bt_drawer.is_open() and not d.is_open(), "naraz jeden panel"
win.bt_drawer.close_drawer(); settle_drawers(win)
rx_console.ctl = rx_console.Console(rx_console.ConsoleConfig(toggle_button="r2"))
win.keys_btn.click(); settle_drawers(win)
assert any(r.shortcut.keys == ("r2", "×2") for r in d.rows), "the list built again on opening"
QTest.keyClick(d.scroll, Qt.Key.Key_Escape); settle_drawers(win)
assert not d.is_open()
ok("panel: the icon opens, a crown next to master features, one panel at a time, content refreshed, Esc closes")

# ---------- TV mode ----------
win.set_fullscreen(True); pump(150); activate(win)
state(0)
press_t = [time.monotonic()]
def press(name):
    t = press_t[0] = press_t[0] + 1.0
    if name.startswith("dpad_"):
        state(0, hat={"dpad_up": (0, -1), "dpad_down": (0, 1)}[name])
    else:
        state(0, mask=BIT[BUTTON_CODES[name]])
    win.nav.tick(t); state(0); win.nav.tick(t + 0.05); pump(10)

win.keys_btn.setFocus(Qt.FocusReason.TabFocusReason)
press("cross"); settle_drawers(win)
assert d.is_open() and QApplication.focusWidget() is d.scroll, "✕ opens, focus on the list"
bar = d.scroll.verticalScrollBar()
assert bar.maximum() > 0, "the list is longer than the screen (otherwise there is nothing to scroll)"
for _k in range(200):
    press("dpad_down")
    if bar.value() == bar.maximum():
        break
assert bar.value() == bar.maximum() and QApplication.focusWidget() is d.scroll, "D-pad ↓ scrolls to the end"
while bar.value() > bar.minimum():
    press("dpad_up")
press("dpad_up")
assert QApplication.focusWidget() is d.close_btn, "at the top of the list ↑ moves to Close"
press("circle"); settle_drawers(win)
assert not d.is_open() and win.fullscreen() and QApplication.focusWidget() is win.keys_btn, "○ zamyka, fokus na ikonie"
ok("TV mode: ✕ opens, D-pad scrolls the list, at the top to Close, ○ closes, focus goes back to the icon")
rx_settings.cur = cur
print("KEYS GUI OK")
