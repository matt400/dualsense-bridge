"""Receiver: the cursor as a virtual HID mouse made by HIDMaestro (HidDescriptorBuilder.Mouse) instead of SendInput.

Why: Windows marks SendInput as injected input. The UAC prompt runs on the secure desktop, which no SendInput reaches, and some
programs (the EA app, anti-cheat launchers) drop injected mouse input, so the touchpad / gyro cursor froze there. A HID
device's reports enter Windows like a real mouse: they move the cursor over every window and on the UAC prompt too.

  send(flags, dx, dy, data) / click(down, up)   the SendInput mouse calls of rx_mouse and rx_gyro (MOUSEEVENTF_* flags):
                    queued for the device when it exists, otherwise passed on to rx_winapi's SendInput (the fallback)
  active()          the device exists and takes the mouse
  thread(stop)      creates the device once a pad is connected (it takes seconds) and submits the queued reports in order

SubmitMouse waits for the driver to acknowledge the previous report (reports at least 1 ms apart, up to 200 ms when Windows
stops reading), so it never runs on the network or gyro thread: they append a report to the queue and return. Reports go out one
by one, so a click rewind's steps keep their sizes (Windows pointer acceleration then undoes them exactly); only a backlog
(a stalled device) merges consecutive moves, which keeps the queue short without losing movement.
"""
from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable
from typing import Any, Final

import rx_events as ev
import rx_hm
import rx_settings
import rx_state as S
import rx_vpad
import rx_winapi as W
from rx_i18n import _

INDEX: Final = 40                      # HIDMaestro controller index: above the gamepad slots and the touchpads (32 + slot)
VID, PID = 0x1209, 0x0002              # pid.codes test ids (the touchpad has 0x0001)
KEY: Final = "dualsense-bridge:mouse"
IDLE_S: Final = 0.25                   # how often the thread looks for a pad / a queued report while nothing happens
MERGE_AT: Final = 16                   # a longer queue (the driver is slow to acknowledge) merges consecutive moves
WHEEL_DELTA: Final = 120               # SendInput wheel units per notch; a HID wheel counts notches

# SendInput MOUSEEVENTF_* flags (the same values as rx_mouse's)
MOVE, LDOWN, LUP, RDOWN, RUP, WHEEL, HWHEEL = 0x0001, 0x0002, 0x0004, 0x0008, 0x0010, 0x0800, 0x1000
LEFT, RIGHT = 1, 2                     # HMMouseButtons bits
PRESS: Final = {LDOWN: LEFT, RDOWN: RIGHT}
RELEASE: Final = {LUP: LEFT, RUP: RIGHT}

Report = tuple[int, int, int, int, int]   # (dx, dy, wheel notches, pan notches, buttons mask)


class Device:
    """The created virtual mouse and the submit bound to it."""

    def __init__(self, ctrl: Any, submit: Callable[[Any, int, int, int, int, int], None]) -> None:
        """Wrap a created controller; `submit(ctrl, dx, dy, wheel, pan, buttons)` sends one report (blocking)."""
        self.ctrl, self._submit = ctrl, submit

    def submit(self, r: Report) -> None:
        """Send one report; a driver error drops this report only."""
        try:
            self._submit(self.ctrl, *r)
        except Exception as e:  # noqa: BLE001 - a .NET error must not stop the thread
            print(f"HID mouse: report failed: {e!r}")

    def close(self) -> None:
        """Release the buttons and remove the device."""
        self.submit((0, 0, 0, 0, 0))
        try:
            self.ctrl.Dispose()
        except Exception as e:  # noqa: BLE001 - the device may already be gone
            print(f"HID mouse: remove failed: {e!r}")


device: Device | None = None           # set and cleared only by the thread
error = ""                             # why the last create failed ("" = none)
_failed_at: tuple[int, int, float | None] | None = None   # rx_vpad.attempt() of that failure: tried again once it changes
queue: deque[Report] = deque()         # reports waiting for the thread (append / popleft are thread-safe)
_lock = threading.Lock()               # buttons and the wheel remainders: the network and gyro threads both send
_buttons = 0                           # the mask the device was last told to hold
_wheel_rem = [0, 0]                    # wheel / pan below one notch, in SendInput units
_wake = threading.Event()


def active() -> bool:
    """Whether the mouse goes through the HID device now."""
    return device is not None


def _notches(axis: int, data: int) -> int:
    """Add `data` (SendInput units) to the remainder of `axis` and take out the whole notches (rounded toward zero)."""
    total = _wheel_rem[axis] + data
    whole = int(total / WHEEL_DELTA)
    _wheel_rem[axis] = total - whole * WHEEL_DELTA
    return whole


def send(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> None:
    """One SendInput mouse event (MOUSEEVENTF_* flags): queued for the HID device, or sent through SendInput without one.

    The held buttons are tracked on both paths, so the takeover can release what SendInput still holds.
    """
    global _buttons
    with _lock:
        b = _buttons
        for flag, bit in PRESS.items():
            if flags & flag:
                b |= bit
        for flag, bit in RELEASE.items():
            if flags & flag:
                b &= ~bit
        if device is None:
            _buttons = b
            W.send_mouse(flags, dx, dy, data)
            return
        wheel = _notches(0, data) if flags & WHEEL else 0
        pan = _notches(1, data) if flags & HWHEEL else 0
        if not (flags & MOVE):
            dx = dy = 0
        if not (dx or dy or wheel or pan) and b == _buttons:
            return                         # a wheel step below one notch: kept in the remainder
        _buttons = b
        queue.append((dx, dy, wheel, pan, b))
    _wake.set()


def click(down: int, up: int) -> None:
    """Press and release in order (a tap): two reports for the device, one SendInput call without it."""
    if device is None:
        W.send_click(down, up)
        return
    send(down)
    send(up)


def _next() -> Report:
    """Take the next queued report; with a backlog, merge the moves that follow it while the buttons stay the same."""
    dx, dy, wheel, pan, b = queue.popleft()
    while len(queue) > MERGE_AT and queue[0][4] == b:
        ndx, ndy, nwheel, npan, _b = queue.popleft()
        dx, dy, wheel, pan = dx + ndx, dy + ndy, wheel + nwheel, pan + npan
    return dx, dy, wheel, pan, b


def drain(d: Device) -> None:
    """Submit every queued report in order."""
    while queue:
        d.submit(_next())


def create(backend: Any) -> Device:
    """Create the virtual mouse with a loaded HIDMaestro backend.

    Raises:
        Exception: HIDMaestro / the driver refused to create the device.
    """
    return Device(*rx_hm.create_mouse(backend, INDEX, VID, PID, KEY))


def _release_sendinput() -> None:
    """Let go of the buttons SendInput holds before the device takes over (its reports start with no button down)."""
    global _buttons
    with _lock:
        held, _buttons = _buttons, 0
    if held & LEFT:
        W.send_mouse(LUP)
    if held & RIGHT:
        W.send_mouse(RUP)


def sync() -> None:
    """Create the device once a pad is connected.

    A failure is tried again like a virtual pad's (rx_vpad.attempt): on a pad's next connection, after retry_failed() or with
    another DLL - not on every round, so the log gets one warning per attempt.
    """
    global device, error, _failed_at
    if device is not None or not any(S.alive) or (error and _failed_at == rx_vpad.attempt()):
        return
    backend = rx_vpad.hm_backend()
    if backend is None:
        return                             # the reason is in rx_vpad.hm_note; tried again on the next round
    try:
        d = create(backend)
    except Exception as e:  # noqa: BLE001 - any HIDMaestro / .NET failure: SendInput stays
        error, _failed_at = rx_hm.describe_error(e), rx_vpad.attempt()
        ev.warn(_("Mysz ze sterownika niedostępna - kursor przez SendInput (nie działa m.in. na oknie UAC): {why}").format(why=error))
        return
    _release_sendinput()
    queue.clear()
    error, _failed_at = "", None
    device = d
    print("Mouse -> HIDMaestro HID mouse")


def close() -> None:
    """Remove the device (the receiver stops); the mouse falls back to SendInput."""
    global device
    d, device = device, None
    if d is not None:
        d.close()


def thread(stop: threading.Event) -> None:
    """Create the device when needed and submit the queued reports.

    The wake-up is cleared before the queue is drained: a report queued while draining sets it again, so the wait returns at once.
    """
    W.boost_thread()
    try:
        while not stop.is_set():
            _wake.clear()
            sync()
            d = device
            if d is not None:
                drain(d)
            _wake.wait(IDLE_S)
    finally:
        close()


def _settings_changed(old: rx_settings.Settings, new: rx_settings.Settings) -> None:
    """Another HIDMaestro DLL: try again after a failure."""
    global error
    if old.vpad != new.vpad:
        error = ""
        _wake.set()


rx_settings.on_change(_settings_changed)
