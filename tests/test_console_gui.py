"""Console mode settings window: fields, audio device list (refresh, unavailable), button choice on the pad, test, save + restart."""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from rxenv import *                                              # noqa
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

C.cfg["tray"] = False
C.CONSOLE_PATH = os.path.join(TMP, "console.json")
import rx_audio, rx_console, rx_qt
from rx_console import Console, ConsoleConfig
from chk import ok
pump = lambda ms=40: QTest.qWait(ms)
BTN = lambda n: BIT[n]

devices = [("1", "Speakers (Realtek)"), ("2", "LG TV (NVIDIA High Definition Audio)")]
rx_audio.list_outputs = lambda: list(devices)
import rx_settings as _R
from dataclasses import replace as _replace
_R.apply(_replace(_R.cur, master=_replace(_R.cur.master, pad="00:00:00:00:00:ff")))   # no auto-ON from the first pad
rx_console.ctl = ctl = Console(ConsoleConfig("share", 300, "LG TV (NVIDIA High Definition Audio)", "Dawne słuchawki", 45, "internal"))
tests = []
ctl.test = lambda cfg: tests.append(cfg)                       # no worker thread and no system commands

win = rx_qt.create_window(os.path.join(TMP, "ui.ini")); win.show(); pump(100)
assert win.settings_dlg is None
win.open_settings(); pump(100)
dlg = win.settings_dlg
assert dlg is not None and dlg.isVisible()

# ---------- values from the running configuration ----------
assert dlg.toggle_button == "share" and "Share" in dlg.pick_name.text()
assert dlg.dbl.value() == 300 and dlg.timeout.value() == 45 and dlg.startup.currentData() == "internal"
tv_items = [dlg.tv.itemData(i) for i in range(dlg.tv.count())]
pc_items = [(dlg.pc.itemData(i), dlg.pc.itemText(i)) for i in range(dlg.pc.count())]
assert tv_items == ["", "Speakers (Realtek)", "LG TV (NVIDIA High Definition Audio)"], tv_items
assert dlg.tv.currentData() == "LG TV (NVIDIA High Definition Audio)"
assert ("Dawne słuchawki", "Dawne słuchawki (niedostępne)") in pc_items and dlg.pc.currentData() == "Dawne słuchawki"
ok("window: values from the configuration, list of active devices, a stored absent device stays as unavailable")

# ---------- refresh: new device, the user's choice kept ----------
dlg.pc.set_data("Speakers (Realtek)")
devices.append(("3", "Headphones (USB)")); dlg.refresh()
assert "Headphones (USB)" in [dlg.tv.itemData(i) for i in range(dlg.tv.count())]
assert dlg.pc.currentData() == "Speakers (Realtek)" and dlg.tv.currentData() == "LG TV (NVIDIA High Definition Audio)"
ok("refresh: new device on the lists, the current choice stays")

# ---------- no pycaw / COM error: a message, not an exception ----------
def broken(): raise ImportError("No module named 'pycaw'")
rx_audio.list_outputs = broken; dlg.refresh()
assert "pycaw" in dlg.status.text() and dlg.status.property("level") == "bad"
assert dlg.tv.currentData() == "LG TV (NVIDIA High Definition Audio)", "chosen devices stay despite the error"
rx_audio.list_outputs = lambda: list(devices); dlg.refresh(); assert dlg.status.text() == ""
ok("device read error: a message in the window, the choice is not lost")

# ---------- choosing a button on the pad ----------
dlg.pick.click(); pump()
assert ctl._capture is not None and "Naciśnij" in dlg.pick.text() and dlg.pick.property("armed") is True
state(0, mask=BTN(316)); pump(80)                           # PS (captured, not counted as a click)
assert dlg.toggle_button == "ps" and "PS" in dlg.pick_name.text() and ctl._capture is None and dlg.pick.property("armed") is False
assert not ctl._jobs.qsize(), "capture does not switch the mode"
state(0, mask=0)
dlg.pick.click(); dlg.pick.click(); pump()                  # a second click cancels
assert ctl._capture is None and dlg.toggle_button == "ps" and dlg.pick.text() == "Wybierz na padzie"
dlg.pick.click(); pump(); dlg.hide(); pump()
assert ctl._capture is None, "closing the window cancels the capture"
ok("pad button: capturing the next one, cancelling with a click and by closing the window")

# ---------- Test: values from the window, not saved yet ----------
dlg.present(); dlg.dbl.setValue(500); dlg.timeout.setValue(120); dlg.startup.set_data("extend")
dlg.test_btn.click(); pump()
assert tests and tests[-1].double_click_ms == 500 and tests[-1].timeout_s == 120 and tests[-1].toggle_button == "share"
assert tests[-1].audio_tv == "LG TV (NVIDIA High Definition Audio)" and not dlg.test_btn.isEnabled()
assert not os.path.exists(C.CONSOLE_PATH), "the test saves nothing"
ok("Test: uses the values from the window, saves nothing")

# ---------- Zapisz: console.json + restart ----------
S.restart = False; closed = []
QApplication.instance().quit = lambda: closed.append(True)  # no event loop in the test
dlg.set_button("cross"); dlg.tv.set_data("Speakers (Realtek)"); dlg.pc.set_data("Headphones (USB)")
assert dlg.tv_res.currentData() == "2560x1440" and dlg.tv_scale.currentData() == 200, "default TV 1440p / 200 %"
dlg.tv_res.set_data("3840x2160"); dlg.tv_scale.set_data(150)
assert dlg.minimize.isChecked() and dlg.min_target.currentData() == "receiver" and dlg.min_target.isEnabled()
dlg.min_target.set_data("desktop"); dlg.minimize.setChecked(False)
assert not dlg.min_target.isEnabled(), "minimise off -> the target choice is disabled"
dlg.save_btn.click(); pump()
saved = json.load(open(C.CONSOLE_PATH))
assert saved == {"toggle_button": "cross", "double_click_ms": 500, "audio_tv": "Speakers (Realtek)",
                 "audio_pc": "Headphones (USB)", "timeout_s": 120, "startup_mode": "extend", "tv_width": 3840,
                 "tv_height": 2160, "tv_scale": 150, "auto_on_master": True,
                 "allowed_apps": list(rx_console.DEFAULT_APPS), "minimize": False, "minimize_target": "desktop",
                 "version": 3}, saved
assert S.restart is True and closed, "saving asks for a restart (window closed, S.restart)"
assert rx_console.load(C.CONSOLE_PATH) == ConsoleConfig("cross", 500, "Speakers (Realtek)", "Headphones (USB)", 120, "extend",
                                                        3840, 2160, 150, True, minimize=False,
                                                        minimize_target="desktop")
S.restart = False
ok("Zapisz: console.json zapisany, restart zlecony")

# ---------- cannot save: a message, no restart ----------
dlg.present(); closed.clear()
orig = rx_console.save
def deny(cfg, path): raise PermissionError("access denied")
rx_console.save = deny
dlg.save_btn.click(); pump()
rx_console.save = orig
assert "Nie udało się zapisać" in dlg.status.text() and S.restart is False and not closed
ok("save error: a message in the window, the receiver does not restart")
print("SETTINGS GUI OK")
