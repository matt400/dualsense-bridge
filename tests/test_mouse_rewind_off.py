"""Touchpad mouse: with click_rewind_ms = 0 (the rewind off) a click undoes no movement, even one from the same clock tick."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa
import rxenv
import rx_mouse, rx_settings
from proto import T_CLICK, T_MOUSE
from rx_settings import MasterConfig, MouseConfig, Settings

from chk import check, fails, ok


class Frozen:
    """rx_mouse's clock standing still: the move and the click get the same reading (a coarse Windows tick)."""

    def monotonic(self):
        return 500.0


rx_mouse.time = Frozen()
S.mouse_mode[0] = True
rx_settings.apply(Settings(MouseConfig(sens=1.0, click_freeze_ms=0, click_rewind_ms=0, drag_threshold=0), MasterConfig()))
M.reset(0)
feed(T_MOUSE, 0, 3, 0, 0)
rxenv.calls.clear()
feed(T_CLICK, 0, 1); feed(T_CLICK, 0, 0)
check(rxenv.calls == [("m", M.LDOWN, 0, 0, 0), ("m", M.LUP, 0, 0, 0)], f"rewind off: no undo move before the click: {rxenv.calls}")

rx_settings.apply(Settings(MouseConfig(sens=1.0, click_freeze_ms=0, click_rewind_ms=80, drag_threshold=0), MasterConfig()))
M.reset(0)
feed(T_MOUSE, 0, 3, 0, 0)
rxenv.calls.clear()
feed(T_CLICK, 0, 1)
check(rxenv.calls == [("m", M.MOVE, -3, 0, 0), ("m", M.LDOWN, 0, 0, 0)], f"rewind on: the same-tick move is undone: {rxenv.calls}")
ok("mouse: click_rewind_ms = 0 really turns the rewind off")

print("FAIL" if fails else "PASS", "mouse rewind off:", len(fails), "failures" if fails else "all OK")
sys.exit(1 if fails else 0)
