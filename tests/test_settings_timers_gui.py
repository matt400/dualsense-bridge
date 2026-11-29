"""Settings window: the Sender tab keeps refreshing while the window is open (also after edits in the Pads tab) and stops
when the window is hidden; opening it again starts the refresh again.
    python3 tests/test_settings_timers_gui.py receiver"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from rxenv import *                                              # noqa
from PySide6.QtTest import QTest

C.cfg["tray"] = False
C.CONSOLE_PATH = os.path.join(TMP, "console.json")
import rx_audio, rx_console, rx_qt
from rx_console import Console, ConsoleConfig
from chk import check, fails                                  # noqa: E402

rx_audio.list_outputs = lambda: [("1", "Speakers")]
rx_console.ctl = Console(ConsoleConfig())
win = rx_qt.create_window(os.path.join(TMP, "ui.ini")); win.show(); QTest.qWait(100)
win.open_settings(); QTest.qWait(100)
dlg = win.settings_dlg
timer = dlg.sender_cfg.timer
check(timer.isActive(), "settings open: the Sender tab refreshes")
dlg.vpad_fixed.toggle(); QTest.qWait(30)
dlg.vpad_auto.toggle(); QTest.qWait(30)
dlg._vpad_state()                                  # what the 500 ms HIDMaestro status timer runs
check(timer.isActive(), "edits in the Pads tab and its status refresh leave the Sender tab refreshing")
dlg.hide(); QTest.qWait(30)
check(not timer.isActive(), "settings hidden: the Sender tab refresh stops")
win.open_settings(); QTest.qWait(50)
check(timer.isActive(), "opened again: the refresh runs again")
dlg.hide()

sys.exit(1 if fails else 0)
