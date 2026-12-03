"""Receiver: the packets of one pad - state (the hot path), touch, click, mouse, ident, pad kind, version, info, gyro calibration.

rx_net receives and authenticates the datagrams, then hands every per-pad packet to handle() here:

  handle(t, i, data, arr, now)   dispatch by type; any packet marks the pad alive (_mark_alive), bye unplugs it (_on_bye)
  _on_state                      sticks, triggers, buttons, battery and motion -> S.states[i] (recompute) -> the virtual pad
  _on_buttons                    on a button change only: the Test view exit, PS shortcuts, master, console mode, minimise
  clear_slot(i, forget_id)       forget everything about a slot (silence, bye, shutdown)
  batt_bytes(pct, flags)         the DSU / DS4 / DualSense battery codes of one reading (memoised)

The state packet arrives at up to ~1 kHz per pad: repeats are dropped first, shortcuts only run on a button change, and the
latency measurement only when a state2 packet carries one.
"""
from __future__ import annotations

import functools
import time
from collections.abc import Callable, Sequence
from typing import Final

import rx_console
import rx_diag
import rx_events as ev
import rx_feedback as F
import rx_hotkeys as hotkeys
import rx_latency
import rx_master as master
import rx_minimize
import rx_mouse as mouse
import rx_ptp
import rx_state as S
import rx_swap
import rx_testmode as testmode
from proto import (BATT_UNKNOWN, BODY, CAL_MOVED, CAL_OK, CLICK_PRESSED, CLICK_TWO_FINGERS, LAT_NONE, MUTE_BIT,
                   PK_DS4, PK_OTHER, PK_XBOX, RTT_NONE, STATE_CHARGING, STATE_FIELDS,
                   SENDER_VERSION, UINT32_MASK, T_BYE, T_CALRES, T_CLICK,
                   T_IDENT, T_INFO, T_MOUSE, T_PADKIND, T_STATE, T_STATE2, T_TOUCH, TOUCH_MAX_X, TOUCH_MAX_Y,
                   T_VERSION, clamp)
from rx_buttons import MASK_ALL, PS_BIT, TRIG_ON
from rx_config import MAX_PADS
from rx_i18n import _

STATES: Final = (T_STATE, T_STATE2)
ST_TOUCH: Final = BODY[T_TOUCH]
ST_MOUSE: Final = BODY[T_MOUSE]
ST_INFO: Final = BODY[T_INFO]
BATT_CACHE: Final = 1024              # battery readings memoised by batt_bytes (pct 0..255 x the flag bits that occur)
MAX_PROBE: Final = 20_000              # drift measurement: a safeguard on the length of the sample list
MAX_NET_US: Final = 1_000_000          # a network time over 1 s = a bad clock (e.g. right after a restart), not a measurement
# state fields before the motion block: sticks + triggers (6), hat (2), buttons, battery, flags
STATE_HEAD: Final = 11
STATE_ACC: Final = slice(11, 14)        # accelerometer and gyroscope inside a state packet
STATE_GYRO: Final = slice(14, 17)

# the last button state (mask, d-pad, triggers pressed) per slot - a change = shortcut handling
_digital: list[tuple[int, ...] | None] = [None] * MAX_PADS
# (mask, d-pad, L2 >= TRIG_ON, R2 >= TRIG_ON) per slot - a change = a "button -> game" sample
_pressed: list[tuple[int, ...] | None] = [None] * MAX_PADS


U32_HALF: Final = 0x80000000
U32_WRAP: Final = 1 << 32
PCT_MAX: Final = 100                   # a battery level above this means "unknown"
DSU_BATT_UNKNOWN: Final = 5
DS4_BATT_UNKNOWN: Final = 0x1B
DSU_BATT_CHARGING: Final = 0xEE
DSU_BATT_FULL: Final = 0xEF
DS4_CABLE_BIT: Final = 0x10            # the DS4 battery byte: a cable is plugged in
DS4_CABLE_FULL_LEVEL: Final = 11       # ... and the level scale is 0..10, 11 = full
DS4_CABLE_MAX_LEVEL: Final = 10
DS4_BATT_MAX: Final = 8                # without a cable the level is 0..8
DS5_BATT_FULL_LEVEL: Final = 10        # the DualSense battery byte: level 0..10 in the low nibble ...
DS5_BATT_CHARGING: Final = 0x10        # ... state in the high nibble: discharging 0x00 / charging / full
DS5_BATT_FULL: Final = 0x20
DSU_BATT_STEPS: Final = ((90, 5), (60, 4), (30, 3), (10, 2))     # (battery % from, DSU level); below the last: 1


def batt_codes(pct: int, flags: int) -> tuple[int, int]:
    """Return (the DSU battery code, the DS4 battery status byte)."""
    if pct > PCT_MAX:
        return DSU_BATT_UNKNOWN, DS4_BATT_UNKNOWN
    if flags & STATE_CHARGING:
        full = pct >= PCT_MAX
        level = DS4_CABLE_FULL_LEVEL if full else min(DS4_CABLE_MAX_LEVEL, pct // 10)
        return (DSU_BATT_FULL if full else DSU_BATT_CHARGING), DS4_CABLE_BIT | level
    dsu = next((level for threshold, level in DSU_BATT_STEPS if pct >= threshold), 1)
    return dsu, min(DS4_BATT_MAX, pct * DS4_BATT_MAX // PCT_MAX)


def ds5_batt_byte(pct: int, flags: int) -> int:
    """Return the DualSense battery byte (level 0..10 + state) straight from the pad's percentage.

    The pad itself reports a 0..10 level and the sender's value is level * 10 + 5 (hid-playstation), so pct // 10 gives
    the level back exactly; the DS4 0..8 scale (batt_codes) cannot (35 % would come out as 25 %, 75 % as 85 %).
    An unknown level (a USB pad) looks like a full pad on a cable.
    """
    if pct > PCT_MAX:
        return DS5_BATT_FULL_LEVEL | DS5_BATT_FULL
    level = min(DS5_BATT_FULL_LEVEL, pct // 10)
    if not flags & STATE_CHARGING:
        return level
    return level | (DS5_BATT_FULL if pct >= PCT_MAX else DS5_BATT_CHARGING)


@functools.lru_cache(maxsize=BATT_CACHE)
def batt_bytes(pct: int, flags: int) -> tuple[int, int, int]:
    """Return (the DSU battery code, the DS4 battery byte, the DualSense battery byte) of one battery reading.

    Memoised: every state packet (up to ~1 kHz per pad) carries the battery, and it changes a few times an hour, so the hot path
    gets the three codes from one cache hit instead of recomputing them.
    """
    return (*batt_codes(pct, flags), ds5_batt_byte(pct, flags))


def clear_slot(i: int, forget_id: bool = False) -> None:
    """Reset everything known about the pad in slot i (state, profile effects, shortcuts, latency, mouse).

    Forget_id also forgets the pad identity - for a pad that really left.
    """
    S.alive[i] = False
    S.tp_down[i] = 0
    S.swallow[i] = False
    S.last_v[i] = None
    S.last_touch[i] = None
    S.batt_info[i] = (BATT_UNKNOWN, 0)
    S.info[i] = None
    S.seen.forget(lambda k: k[1] == i)
    _digital[i] = _pressed[i] = None
    hotkeys.reset(i)
    master.reset(i)
    rx_latency.clear(i)                # the previous pad's latency measurements do not mix with the next one's
    with S.lock:
        S.states[i].lat = S.states[i].blat = None
    if forget_id:                      # the pad physically left - the next one in this slot will send its own ident
        rx_latency.reset_buttons(i)    # the last presses (no time limit) belonged to that pad
        S.sender_info[i] = None
        rx_minimize.reset(i)
        S.pad_kind[i] = None           # the next pad in this slot may be another kind: its padkind packet comes with its ident
        S.gyro_cal[i] = None           # the gyro calibration belonged to that pad
        with S.profile_lock:
            S.pad_id[i] = None
            S.override[i] = None
            S.active[i] = S.active_key(i)
            S.remap_maps[i] = S.effective_profile(i, S.active[i])
    S.reset_state(i)
    mouse.reset(i)
    if forget_id:
        master.mouse_follows_master()  # the master left -> the mouse follows mouse_pads


def _latency(lat: Sequence[int], arr: int) -> tuple[int, int, int, int] | None:
    """Combine the measurement fields of a state2 packet with the arrival time [ns] into (arrival, phone, bt, net), or None."""
    pc_us, phone, bt = lat
    if not arr or not pc_us or phone == LAT_NONE:
        return None
    net = ((arr + S.clock.base) // 1000 - pc_us) & UINT32_MASK      # pc_us in the pong2 clock (with the offset)
    if net >= U32_HALF:          # received "before" it was sent: a clock offset error (up to half the RTT) - this is ~0
        net -= U32_WRAP
    if not -MAX_NET_US < net < MAX_NET_US:
        return None
    return arr, phone, bt, max(0, net)


def _on_bye(i: int) -> None:
    """The sender reports that the pad disconnected: unplug the virtual pad and ignore late packets for a moment."""
    was = S.want[i].is_set() or S.alive[i]
    rx_swap.end(_("pad się rozłączył"))      # before the virtual pad goes away: the routing and the game feedback return first
    clear_slot(i, forget_id=True)
    S.want[i].clear()
    S.connected_at[i] = None
    S.wake[i].set()
    S.ignore_until[i] = time.monotonic() + 1.0   # late packets must not recreate it
    if was:
        print(f"Controller {i}: disconnected by sender")
        ev.info(_("{pad} rozłączony").format(pad=ev.pad_name(i)))


def _mark_alive(i: int, now: float) -> None:
    """Any packet from a pad proves it is there: refresh the silence timer and ask the slot thread for a virtual pad.

    now = time.monotonic() of the packet.
    """
    S.last_seen[i] = now
    if not S.alive[i]:
        S.alive[i] = True
        print(f"Controller {i}: data stream started")
    if not S.want[i].is_set():
        S.connected_at[i] = now                  # the pad card shows how long ago
        rx_diag.pad_connected(i)
        ev.info(_("{pad} połączony").format(pad=ev.pad_name(i)))   # after a short silence the virtual pad stays: not a new connection
        rx_swap.end(_("połączył się pad"))    # the swap was made for the pair that was connected then
        S.want[i].set()   # the slot thread will create the virtual pad
        rx_console.pad_connected(i)       # the master pad with an already known id -> auto-ON of the console mode


def _on_state(t: int, i: int, data: bytes, arr: int, now: float) -> None:
    """A state / state2 packet (the hot path, up to ~1 kHz per pad): sticks, triggers, buttons, battery and motion.

    now = time.monotonic() at the packet's arrival; the sample time (us, s.ts) is derived from it.

    Shortcuts run only on a button change, the latency measurement only when state2 carries one.
    """
    full = BODY[t].unpack_from(data, 4)
    v = full[:STATE_FIELDS]
    if v == S.last_v[i]:
        return      # a repeat (heartbeat) - nothing changed
    S.last_v[i] = v
    lat = _latency(full[STATE_FIELDS:], arr) if t == T_STATE2 else None
    now_us = int(now * 1_000_000)
    lx, ly, lt, rx, ry, rt, hat_x, hat_y, buttons, batt_pct, batt_flags = v[:STATE_HEAD]
    mask = buttons & MASK_ALL
    mute = bool(buttons & MUTE_BIT)         # not a remappable button: straight to the virtual DualSense's report
    batt_dsu, batt_ds4, batt_ds5 = batt_bytes(batt_pct, batt_flags)
    S.batt_info[i] = (batt_pct, batt_flags)
    hx, hy = clamp(hat_x, -1, 1), clamp(hat_y, -1, 1)
    dig = (mask, hx, hy, lt >> 5, rt >> 5)   # triggers to 1/8 precision (the trigger hysteresis in the console mode)
    btn = (mask, hx, hy, lt >= TRIG_ON, rt >= TRIG_ON)
    blocked = S.states[i].blocked    # the Test view: the game gets a neutral state, shortcuts and the master do not work
    measured = not blocked or testmode.latency_probe    # the self-test measures the path with the output still blocked
    pressed = (lat is not None and measured and _pressed[i] is not None   # the first state after connecting
               and btn != _pressed[i])                                       # is not a press
    _pressed[i] = btn
    if dig != _digital[i]:              # shortcuts / master / console mode only on a button change,
        _digital[i] = dig               # not on every gyro and stick sample (250 Hz)
        if _on_buttons(i, mask, hx, hy, lt, rt, blocked):
            blocked = False
    with S.lock:
        s = S.states[i]
        s.raw = (mask, hx, hy, lt, rt)
        s.mute = mute
        s.fwd = hotkeys.forward(i, mask, hx, hy)
        s.rawst = (lx, ly, rx, ry)
        if (p := S.probe[i]) is not None and len(p) < MAX_PROBE:   # drift measurement (rx_drift)
            p.append(s.rawst)
        s.acc, s.gyro = v[STATE_ACC], v[STATE_GYRO]      # before recompute - the gyro affects the right stick / the mouse
        S.recompute(s, S.remap_maps[i])
        s.batt_dsu, s.batt_ds4, s.batt_ds5 = batt_dsu, batt_ds4, batt_ds5
        s.ts = now_us         # the arrival time of the sample - better for DSU than the packet build time (jitter)
        if s.lat is None and measured:   # measuring the oldest change waiting for a report (rx_vpad - HIDMaestro)
            s.lat = lat
        if pressed and s.blat is None:   # separately: the oldest waiting button / trigger change
            s.blat = lat
        s.ver += 1
    S.notify(i)
    if s.gyro_vel:
        S.gyro_wake.set()


def _on_buttons(i: int, mask: int, hx: int, hy: int, lt: int, rt: int, blocked: bool) -> bool:
    """A button / D-pad / trigger change: the Test view exit, then the shortcuts, the master, console mode and minimise.

    Returns:
        True when the change ended the Test view (the master's Options + Create, also from the pad under test): the inputs
        have already been swallowed and the slot is no longer blocked.
    """
    testmode.sync(i)                    # the Test view opened / closed - the slot's shortcuts start from a clean state
    if testmode.on_state(i, (mask, hx, hy, lt, rt)):
        return True
    if not blocked and testmode.shortcuts_on():        # the Test view: no pad's shortcuts work
        hotkeys.on_state(i, mask, hx, hy)          # PS shortcuts first (a new PS press), then the master,
        master.on_state(i, mask, hx, hy, lt, rt)   # which may mark that PS as used in a combination
        rx_console.on_state(i, mask, hx, hy, lt, rt)
        rx_minimize.on_state(i, mask, hx, hy, lt, rt)
    return False


def _on_touch(i: int, data: bytes) -> None:
    """Touchpad finger positions (two fingers); in the mouse mode they are only remembered, the pointer comes from T_MOUSE."""
    v = ST_TOUCH.unpack_from(data, 4)
    if v == S.last_touch[i]:
        return
    S.last_touch[i] = v
    testmode.touched(i)                 # a touchpad capture of the Test view ends after a while without a touch
    touch = ((v[0] & 1, v[1], min(v[2], TOUCH_MAX_X), min(v[3], TOUCH_MAX_Y)),
             (v[4] & 1, v[5], min(v[6], TOUCH_MAX_X), min(v[7], TOUCH_MAX_Y)))
    with S.lock:
        s = S.states[i]
        s.touch = touch
        if not S.mouse_mode[i]:   # in the mouse mode the touch is only remembered
            s.ver += 1
    if not S.mouse_mode[i]:
        S.notify(i)
    elif testmode.capturing(i):
        rx_ptp.release(i)               # the capture freezes the cursor: the driver's touchpad sees no finger
    else:
        rx_ptp.touch(i, touch)


def _on_click(i: int, data: bytes) -> None:
    """The touchpad click: PS + click toggles the mouse mode, otherwise it is a mouse button or the DS4 touchpad press."""
    down = data[4] if data[4] <= CLICK_TWO_FINGERS else CLICK_PRESSED     # 0 = released, 1 = click, 2 = a two-finger click (right button)
    if down == S.tp_down[i]:
        return
    S.tp_down[i] = down
    S.states[i].rtp = down          # the Test view: the click is visible in the mouse mode and under the lock too
    testmode.touched(i)
    if S.states[i].blocked:
        _click_blocked(i, down)
        return
    shortcuts = testmode.shortcuts_on()           # the Test view: a click stays a click, no shortcuts
    if down and shortcuts:
        rx_console.on_touch_click(i)
        rx_minimize.on_touch_click(i)   # a double click with the console mode on = minimise / restore the game
        if S.states[i].raw[0] & PS_BIT:     # PS + touchpad click = a mode change (raw PS)
            _toggle_mouse_mode(i)
            return
    if not down and S.swallow[i]:
        S.swallow[i] = False
        return
    if S.mouse_mode[i]:
        if not testmode.capturing(i):          # the Test view (lock off): a captured touchpad does not click
            mouse.mouse_button(i, down)
    else:
        with S.lock:
            S.states[i].tp = bool(down)
            S.states[i].ver += 1
        S.notify(i)


def _click_blocked(i: int, down: int) -> None:
    """A touchpad click while the slot is blocked (Test view): only the mouse works, the game state is kept up to date."""
    S.swallow[i] = False
    if S.mouse_mode[i]:
        if not testmode.capturing(i):      # the Test view: the touchpad mouse still operates the window,
            mouse.mouse_button(i, down)    # only the "Test touchpad" capture freezes it
        return
    # the live state also under the lock (the game gets a neutral report anyway): a click held before the test
    # and released during it stayed "pressed" in the state - after the test the game saw a pressed touchpad
    # until it was clicked once more (the sender's repeats are rejected by the comparison with tp_down)
    with S.lock:
        S.states[i].tp = bool(down)


def _toggle_mouse_mode(i: int) -> None:
    """PS + touchpad click: switch the touchpad between the mouse and the game's touchpad (the release is swallowed)."""
    S.swallow[i] = True
    hotkeys.mark_used(i)
    if not master.check(i, "mouse"):
        return
    mouse.set_mode(i, not S.mouse_mode[i])
    F.pulse(i, "mouse" if S.mouse_mode[i] else "ds4")
    print(f"Controller {i}: touchpad -> {'MOUSE' if S.mouse_mode[i] else 'DS4 touch'} mode")


def _on_mouse(i: int, data: bytes) -> None:
    """Relative pointer movement from the touchpad (only meaningful in the mouse mode).

    It works in the Test view too, so the window can be operated with the master's touchpad; only the Test panel's
    "Test touchpad" capture freezes the cursor (the activity still keeps that capture alive).
    """
    if S.mouse_mode[i]:
        if testmode.capturing(i):
            testmode.touched(i)
            return
        dx, dy, fl = ST_MOUSE.unpack_from(data, 4)
        mouse.mouse_rel(i, dx, dy, fl)


def _on_ident(i: int, data: bytes) -> None:
    """The pad's identity (its id): a new pad in the slot switches the per-pad profile and may enable the console mode."""
    pid = BODY[T_IDENT].unpack_from(data, 4)[0].rstrip(b"\0").decode("ascii", "replace").lower()
    if pid and pid != S.pad_id[i]:
        with S.profile_lock:              # the game thread (set_game) must not recompute the profile halfway through a pad change
            S.pad_id[i] = pid
            S.override[i] = None
            S.reload_profile(i)
        rx_console.pad_connected(i, ident=True)   # a new pad in the slot - if it is the master, auto-ON of the console mode
        master.mouse_follows_master()  # touchpad as a mouse: the master pad (it may have just arrived or changed slot)
        n = S.profile_changes(i)
        print(f"Controller {i}: id {pid}, profile {S.profile_label(S.active[i])}"
              + (f" ({n} changes)" if n else ""))
        ev.info(_("{pad}: pad {id}").format(pad=ev.pad_name(i), id=pid))


def _on_padkind(i: int, data: bytes) -> None:
    """What kind of pad is in the slot (DualSense / DualShock 4 / Xbox / other): the virtual pad is chosen to match (rx_vpad)."""
    family, features, vendor, product = BODY[T_PADKIND].unpack_from(data, 4)
    kind = (family, features)
    if kind != S.pad_kind[i]:
        S.pad_kind[i] = kind
        print(f"Controller {i}: pad kind {family}, features {features:#x}, usb {vendor:04x}:{product:04x}")
        ev.info(_("{pad}: rodzaj pada: {kind}").format(pad=ev.pad_name(i), kind=pad_kind_name(family)))
        S.wake[i].set()               # the slot thread re-checks which virtual pad this pad needs


def pad_kind_name(family: int) -> str:
    """The name of a pad family for the log and the window."""
    return {PK_DS4: "DualShock 4", PK_XBOX: "Xbox", PK_OTHER: _("inny pad")}.get(family, "DualSense")


def _on_version(i: int, data: bytes) -> None:
    """The sender's version, the rumble methods it found and the reason for the choice - logged once per change."""
    v = BODY[T_VERSION].unpack_from(data, 4)
    if v != S.sender_info[i]:
        old = S.sender_info[i]
        S.sender_info[i] = v
        print(f"Controller {i}: sender v{v[0]}, rumble methods {v[1]}, reason {v[2]}")
        if v[0] != SENDER_VERSION and (old is None or old[0] != v[0]):
            print(f"Controller {i}: the sender speaks protocol v{v[0]}, this receiver v{SENDER_VERSION} - update both sides")
            ev.warn(_("{pad}: nadajnik w innej wersji (v{tx}, odbiornik v{rx}) - kliknij Aktualizuj").format(
                pad=ev.pad_name(i), tx=v[0], rx=SENDER_VERSION))


def _on_info(i: int, data: bytes) -> None:
    """The sender's periodic health report: round trip [0.1 ms], pad and motion rates."""
    rtt, pad_hz, motion_hz = ST_INFO.unpack_from(data, 4)
    S.info[i] = (None if rtt == RTT_NONE else rtt / 10, pad_hz, motion_hz, time.monotonic())


# Per-pad packet types other than the state packets, which have their own fast path in handle().
_HANDLERS: Final[dict[int, Callable[[int, bytes], None]]] = {
    T_TOUCH: _on_touch, T_CLICK: _on_click, T_MOUSE: _on_mouse, T_IDENT: _on_ident, T_PADKIND: _on_padkind, T_VERSION: _on_version,
    T_INFO: _on_info}


def handle(t: int, i: int, data: bytes, arr: int = 0, now: float | None = None) -> None:
    """A packet from the sender for slot i; arr = the arrival time (perf_counter_ns) - for latency measurement.

    now = time.monotonic() taken by the receive loop for this packet (None = read it here, for callers outside the loop):
    one clock read serves the silence timer and the state's sample time.
    """
    if t == T_BYE:   # the sender: the pad disconnected -> unplug the virtual pad
        _on_bye(i)
        return
    if now is None:
        now = time.monotonic()
    _mark_alive(i, now)
    if t in STATES:
        _on_state(t, i, data, arr, now)
    elif t == T_CALRES:
        on_calres(i, data)
    elif (handler := _HANDLERS.get(t)) is not None:
        handler(i, data)


def on_calres(i: int, data: bytes) -> None:
    """The sender's answer to a gyro calibration -> S.gyro_cal (the window); the calibration result goes to the log too."""
    v = BODY[T_CALRES].unpack_from(data, 4)
    prev = S.gyro_cal[i]
    cur = (v[0], v[1], v[2:5], v[5:8], v[8], time.monotonic())
    S.gyro_cal[i] = cur
    if prev is not None and prev[:5] == cur[:5]:
        return                          # a repeat (the command goes 3x - so does the answer)
    if v[0] == CAL_OK:
        print(f"Controller {i}: gyro calibrated, bias {list(v[2:5])}")
        ev.info(_("{pad}: żyroskop skalibrowany").format(pad=ev.pad_name(i)))
    elif v[0] == CAL_MOVED:
        print(f"Controller {i}: gyro calibration rejected - pad was moving")
        ev.warn(_("{pad}: kalibracja żyroskopu przerwana - pad się ruszał").format(pad=ev.pad_name(i)))


