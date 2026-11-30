"""Receiver: minimise the game from the pad and bring it back (console mode only).

A double touchpad click (DualSense, DualShock 4) or a double Share / View / Minus (pads without a touchpad: Xbox and
others) swaps the game in the foreground for the target from console.json (minimize_target): the receiver window, the
desktop or Steam Big Picture. The same double press with no game in the foreground brings the minimised game back.

  when      only with the console mode on (rx_console.is_on), minimize enabled in console.json, and for the pads that
            rx_master allows "minimize" (by default the master only; Settings -> Master opens it to every pad)
  minimise  the target first takes the foreground (rx_winapi.force_foreground - the same thing Alt+Tab does, but the
            target is known instead of "the previous window"): a game in exclusive fullscreen loses focus and minimises
            itself; a game that does not (borderless) gets SW_MINIMIZE after SETTLE_S
  restore   SW_RESTORE + the foreground for the remembered window; a game closed meanwhile is forgotten silently
  a game    the console mode's rule (rx_games.in_game): a program outside the allowed list and outside NOT_GAMES;
            a game in the foreground is always minimised (even when another one is remembered - the new one replaces it)

The pad's input still reaches the game (detection only observes it). A touchpad double click in the mouse mode is two
mouse clicks, not this shortcut. The network thread only compares times; the window commands run on a short-lived
worker thread, one at a time (a press during a running switch is dropped).
"""
from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from typing import Final

import rx_console
import rx_events as ev
import rx_feedback as F
import rx_games
import rx_master as master
import rx_state as S
import rx_winapi as W
from proto import PF_TOUCHPAD
from rx_buttons import PS_BIT, pressed_inputs
from rx_i18n import _

NO_TOUCHPAD_BUTTON: Final = "share"   # pads without a touchpad: Share = Xbox View / Back, Switch Minus (sender_padtype)
SETTLE_S: Final = 0.25                # after the target took the foreground: the game still not minimised -> SW_MINIMIZE
STEAM_BP: Final = "steam://open/bigpicture"

# the window: bring the receiver window to the front (a Qt signal's emit - safe from any thread)
on_show_receiver: Callable[[], None] | None = None

_last: dict[int, float] = {}          # slot -> time of the first press of a series (0 = no series)
_share: dict[int, bool] = {}          # slot -> Share held in the previous state (pads without a touchpad)
_busy = threading.Lock()
_game = 0                             # the minimised game's window handle (0 = none)
_game_exe = ""


def has_touchpad(i: int) -> bool:
    """Tell whether the pad in slot i has a touchpad (an unknown kind = a DualSense, which has one)."""
    kind = S.pad_kind[i] if i < len(S.pad_kind) else None
    return kind is None or bool(kind[1] & PF_TOUCHPAD)


# ---------------- network thread ----------------
def on_touch_click(i: int) -> None:
    """A touchpad click going down - one press of the series.

    Not with PS held (PS + click toggles the mouse mode) and not in the mouse mode (there it is a mouse click).
    """
    if has_touchpad(i) and not S.mouse_mode[i] and not S.states[i]["raw"][0] & PS_BIT:
        _press(i)


def on_state(i: int, mask: int, hx: int, hy: int, lt: int, rt: int) -> None:
    """A change of the raw inputs: for pads without a touchpad Share alone is a press; Share with anything else breaks the series."""
    if has_touchpad(i):
        return
    cur = pressed_inputs(mask, hx, hy, lt, rt)
    down = NO_TOUCHPAD_BUTTON in cur
    rising, _share[i] = down and not _share.get(i, False), down
    if down and cur != {NO_TOUCHPAD_BUTTON}:
        _last[i] = 0.0                # a shortcut such as PS + Share (screenshot) is not a press
    elif rising:
        _press(i)


def reset(i: int) -> None:
    """Forget the slot's press series (a pad leaving, the Test view boundary)."""
    _last.pop(i, None)
    _share.pop(i, None)


def _press(i: int) -> None:
    """Count one press; the second within the console mode's double-click window fires the toggle."""
    ctl = rx_console.ctl
    if ctl is None:
        return
    now = time.monotonic()
    if now - _last.get(i, 0.0) > ctl.cfg.double_click_ms / 1000:
        _last[i] = now
        return
    _last[i] = 0.0                    # a third press starts a new series
    if not ctl.cfg.minimize or not rx_console.is_on():
        return                        # outside the console mode a double click is just play - silently
    if not master.check(i, "minimize"):
        return
    if not _busy.acquire(blocking=False):
        print(f"Minimize: controller {i} - previous switch still running, ignored")
        return
    threading.Thread(target=_run, args=(i, ctl.cfg.minimize_target), name="minimize", daemon=True).start()


# ---------------- worker ----------------
def _run(i: int, target: str) -> None:
    """The worker: toggle, then release the busy lock (an error is logged, never kills the receiver)."""
    try:
        toggle(i, target)
    except Exception as e:  # noqa: BLE001 - WinAPI / shell calls may fail in many ways; the pad must keep working
        print(f"Minimize: error {e!r}")
        ev.error(_("Minimalizacja gry - błąd: {err}").format(err=repr(e)))
    finally:
        _busy.release()


def toggle(i: int, target: str) -> str:
    """Minimise the game in the foreground, or restore the remembered one; returns what happened (minimized / restored / none)."""
    global _game, _game_exe
    hwnd, exe = W.foreground_window()
    if hwnd and exe and rx_games.in_game(exe):
        _game, _game_exe = hwnd, exe
        _minimize(hwnd, target)
        print(f"Minimize: controller {i} - {exe} minimised, {target} in front")
        ev.info(_("{pad}: gra {exe} zminimalizowana").format(pad=ev.pad_name(i), exe=exe))
        F.pulse(i, "action")
        return "minimized"
    if _game and W.is_window(_game):
        game, name = _game, _game_exe
        _game, _game_exe = 0, ""
        if W.is_minimized(game):
            W.show_window(game, W.SW_RESTORE)
        W.force_foreground(game)
        print(f"Minimize: controller {i} - {name} restored")
        ev.info(_("{pad}: powrót do gry {exe}").format(pad=ev.pad_name(i), exe=name))
        F.pulse(i, "action")
        return "restored"
    _game, _game_exe = 0, ""
    print(f"Minimize: controller {i} - no game in front ({exe or 'unknown program'}) and none to restore")
    return "none"


def _minimize(game: int, target: str) -> None:
    """Hand the foreground to the target, then make sure the game window is minimised."""
    if target == "steam":
        try:
            os.startfile(STEAM_BP)                  # Windows only; Steam takes the foreground itself
        except OSError as e:                        # no Steam / no steam:// handler -> the desktop
            print(f"Minimize: cannot open Steam Big Picture ({e!r}) - desktop instead")
            W.force_foreground(W.shell_window())
    elif target == "receiver" and (cb := on_show_receiver) is not None:
        cb()                                        # the window's bring_to_front (force_foreground) on the Qt thread
    else:                                           # desktop, or no window to show
        W.force_foreground(W.shell_window())
    time.sleep(SETTLE_S)                            # an exclusive-fullscreen game minimises itself on losing focus
    if W.is_window(game) and not W.is_minimized(game):
        W.show_window(game, W.SW_MINIMIZE)
