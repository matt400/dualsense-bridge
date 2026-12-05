"""Receiver: receiving packets from the sender, handling events, detecting silence."""
from __future__ import annotations

import contextlib
import functools
import heapq
import itertools
import socket
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final

import rx_bt
import rx_console
import rx_diag
import rx_events as ev
import rx_feedback as F
import rx_hotkeys as hotkeys
import rx_latency
import rx_master as master
import rx_minimize
import rx_mouse as mouse
import rx_pairing
import rx_selftest
import rx_sender_cfg
import rx_ptp
import rx_settings
import rx_state as S
import rx_swap
import rx_testmode as testmode
from proto import (BATT_CHARGING, BATT_UNKNOWN, BODY, CAL_MOVED, CAL_OK, CLICK_PRESSED, CLICK_TWO_FINGERS, HEADER_LEN, LAT_NONE, MUTE_BIT,
                   NO_PAD, PAD_KEYS, PK_DS4, PK_OTHER, PK_XBOX, RTT_NONE, SCFG_EVENTS, SCFG_WOL, STATE_CHARGING, STATE_FIELDS,
                   SENDER_VERSION, UINT32_MASK, WIRE, Codec,
                   EpochClock, T_BTCTRL, T_BTDEV, T_BTLINK, T_BTSTATE, T_BUILD3, T_BYE, T_CALRES, T_CFGVAL, T_CLICK,
                   T_CMD, T_EVENT, T_FB, T_HAPT, T_IDENT, T_INFO, T_LEDS, NS_PER_MS, SEQ_MASK,
                   T_MOUSE, T_PADKIND, T_PING, T_PONG2, T_SCFG, T_SPK, T_STATE, T_STATE2, T_STCMD, T_STRES, T_TOUCH, T_TRIG3,
                   T_UPDMSG, TOUCH_MAX_X, TOUCH_MAX_Y,
                   T_VERSION, clamp, cstr, mac_bytes, mac_text)
from pairing import PAIR_VER
from proto import VER_SHIFT
from rx_buttons import BUTTON_CODES, MASK_ALL, PS_BIT, TRIG_ON
from rx_config import MAX_PADS, C
from rx_i18n import _
from rx_winapi import bind_udp, boost_thread, recv_timeout

RX_TYPES: Final = {T_STATE, T_STATE2, T_TOUCH, T_CLICK, T_MOUSE, T_PING, T_BYE, T_IDENT, T_INFO, T_VERSION,   # the packet types the
            T_CALRES, T_PADKIND}                                                                       # receiver accepts
ST_TOUCH: Final = BODY[T_TOUCH]
ST_MOUSE: Final = BODY[T_MOUSE]
ST_INFO: Final = BODY[T_INFO]
STATES: Final = (T_STATE, T_STATE2)
BATT_CACHE: Final = 1024              # battery readings memoised by batt_bytes (pct 0..255 x the flag bits that occur)
MAX_PROBE: Final = 20_000              # drift measurement: a safeguard on the length of the sample list
MAX_NET_US: Final = 1_000_000          # a network time over 1 s = a bad clock (e.g. right after a restart), not a measurement
SCFG_S: Final = 5.0                    # Wake-on-LAN / event settings go to the sender this often (it has them after its own restart too)
WSAETIMEDOUT: Final = 10060
WSAEMSGSIZE: Final = 10040             # a foreign, too large datagram
WSAECONNRESET: Final = 10054           # ICMP port unreachable
RECV_SIZE: Final = 2048
CHECK_EVERY_S: Final = 0.1             # the periodic checks run this often
SEQ_HALF: Final = 0x8000
# state fields before the motion block: sticks + triggers (6), hat (2), buttons, battery, flags
STATE_HEAD: Final = 11
STATE_ACC: Final = slice(11, 14)        # accelerometer and gyroscope inside a state packet
STATE_GYRO: Final = slice(14, 17)
KEY_WARN_S: Final = 60.0               # a warning about a different HMAC key in the sender at most this often
HANDLE_ERR_LOG_S: Final = 5.0          # a handler error is reported at most this often (a bug hit by every packet = up to 1 kHz)


class LinkStats:
    """Packet loss (from gaps in the sequence numbers.

    The sender numbers all packets with one counter) and state packets per second per slot. Results go every second to
    S.link_loss / S.pps (the GUI window).

    A jump in the number is a loss when it fits the silence: at most as many packets as the sender would send in that time (the measured
    rate with a margin). A bigger jump = a sender restart (a new random number). A fixed threshold would not do: at
    250-1000 packets/s a gap of a few seconds would count as a restart, and the indicator would show 0 % loss exactly
    during the biggest dropouts.
    """

    WINDOW: Final = 1.0
    MIN_JUMP: Final = 1000           # a smaller jump is always a loss (as before)
    RATE_MARGIN: Final = 1.5
    RATE_MIN: Final = 50.0
    MIN_EXPECTED: Final = 10         # fewer packets in a window say nothing about the loss

    def __init__(self, n: int) -> None:
        """Start empty counters for `n` pad slots."""
        self.last: int | None = None
        self.t_last = 0.0
        self.rate = 0.0              # packets/s from the last window (all types)
        self.expected = self.got = 0
        self.late = self.dup = 0     # late and duplicated packets in this window (the Diagnostics tab)
        self.states = [0] * n
        self.t0 = time.monotonic()

    def packet(self, sq: int, now: float | None = None) -> None:
        """Account for one packet by its sequence number.

        A gap within the plausible limit counts as lost packets, a duplicate or late one is ignored, a bigger jump is taken
        as a sender restart.
        """
        now = time.monotonic() if now is None else now
        if self.last is not None:
            d = (sq - self.last) & SEQ_MASK
            if d == 0 or d >= SEQ_HALF:
                if d == 0:                   # a duplicate or a late one - does not move the counter
                    self.dup += 1
                else:
                    self.late += 1
                return
            limit = max(self.MIN_JUMP, (now - self.t_last) * max(self.rate, self.RATE_MIN) * self.RATE_MARGIN)
            if d <= limit:
                self.expected += d
                self.got += 1
        self.last, self.t_last = sq, now

    def tick(self, now: float) -> None:
        """Once per WINDOW: publish the loss and state packets/s, update the measured rate and reset the counters."""
        dt = now - self.t0
        if dt < self.WINDOW:
            return
        S.link_loss = max(0.0, 100.0 * (1 - self.got / self.expected)) if self.expected >= self.MIN_EXPECTED else None
        if self.got:
            self.rate = self.got / dt
        S.pps[:] = [n / dt for n in self.states]
        rx_diag.net.window(S.link_loss, max(0, self.expected - self.got), self.late, self.dup, sum(S.pps))
        self.expected = self.got = self.late = self.dup = 0
        self.states = [0] * len(self.states)
        self.t0 = now


codec = Codec()          # keyless until init() builds the real one (make_codec); tests assign their own
clock = EpochClock()     # the PC clock in pong2 and in v3 tokens (a random offset per process)
in_sock: socket.socket | None = None   # bound by init()
# (the sender's time from the last ping [ns], perf_counter_ns of its arrival) - the v3 token for the sender
_sender_clock: tuple[int, int] | None = None
_warned_idx: set[int] = set()
# the last button state (mask, d-pad, triggers pressed) per slot - a change = shortcut handling
_digital: list[tuple[int, ...] | None] = [None] * MAX_PADS
# (mask, d-pad, L2 >= TRIG_ON, R2 >= TRIG_ON) per slot - a change = a "button -> game" sample
_pressed: list[tuple[int, ...] | None] = [None] * MAX_PADS


@dataclass(slots=True)
class _LinkTimes:
    """Monotonic times the receive loop keeps between packets (one instance: `_times`)."""

    key_warned: float = float("-inf")       # the last "different HMAC key" warning
    legacy_warned: float = float("-inf")    # the last "signed v2 packets" warning
    stale_warned: float = float("-inf")     # the last "stale packets (a replayed recording)" warning
    first_ping: float | None = None         # the sender's first ping seen by this process
    peer: float = float("-inf")             # the last fresh, non-ping packet from S.peer (_adopt_peer)
    handle_err: float = float("-inf")       # the last reported handler error (_handle_error)
    handle_err_skipped: int = 0             # handler errors not reported since then


_times = _LinkTimes()
CLOCK_SYNC_S: Final = 1.0       # for this long after the first ping the sender may still stamp packets with the previous process's clock


def sender_token() -> int | None:
    """Return the v3 token for the sender: its clock now [ms, 32 bits] (the last ping + the time since its arrival), or None."""
    sc = _sender_clock
    if sc is None:
        return None
    return ((sc[0] + time.perf_counter_ns() - sc[1]) // NS_PER_MS) & UINT32_MASK


def note_ping(t0: int, arr: int) -> None:
    """Remember the sender's clock from a ping.

    A v3 ping is not checked for freshness, so a replayed old recording must not turn the clock back: only a newer time
    is accepted, unless the sender was silent for > 1 s (a restart = a new clock).
    """
    global _sender_clock
    if _times.first_ping is None:
        _times.first_ping = time.monotonic()
    sc = _sender_clock
    if sc is None or arr - sc[1] > NS_PER_S or t0 >= sc[0] + (arr - sc[1]) - 500_000_000:
        _sender_clock = (t0, arr)


def make_codec() -> Codec:
    """Build a Codec with the key from the configuration (with a key: protocol v3, see proto)."""
    return Codec(C.KEY, token=sender_token, now_ms=clock.ms32)


def init() -> None:
    """Create the codec and bind the UDP receiving socket (with a read timeout so that silence can be detected).

    Warns when no HMAC key is set.
    """
    global codec, in_sock
    codec = make_codec()
    if not C.KEY:
        print("WARNING: no HMAC key - the mouse, system shortcuts, master actions, console mode and pad audio are off until "
              "the sender is paired from the window (docs/SECURITY.md)")
    in_sock = bind_udp(C.IN_PORT, "pad events", 1 << 20)
    recv_timeout(in_sock, 0.1)   # lets us detect silence from the sender (the timeout is in the kernel - no select() per packet)


def close() -> None:
    """Close the receiving socket (after the network loop has stopped) - the port is free for a new process after a restart."""
    flush_repeats()
    if in_sock is not None:
        in_sock.close()


def _adopt_peer(addr: tuple[str, int], now: float, from_ping: bool = False) -> None:
    """Remember `addr` as the sender's address (feedback, pongs and commands go there).

    A ping is not checked for freshness (FRESH_EXEMPT), so with an HMAC key an old captured ping replayed from another IP
    must not take the address over while the real sender is alive. A ping may therefore only set the address when there is
    none, it is the same one, or no fresh packet came from the current one for SENDER_TIMEOUT (a restarted sender with a new
    source port - its first packets are pings until it learns our clock). Every other accepted packet is fresh and
    sets the address as before. Without a key anyone can spoof the sender anyway, so the old behaviour stays.
    """
    cur = S.peer
    if from_ping:
        if C.KEY and cur is not None and cur != addr and now - _times.peer <= S.SENDER_TIMEOUT:
            return
    else:
        _times.peer = now
    S.peer = addr


def send_peer(pkt: bytes | None) -> None:
    """Send a packet to the sender (ignored while it is unknown or the packet is None); send errors are dropped."""
    p, sock = S.peer, in_sock
    if p is not None and pkt is not None and sock is not None:     # pkt None: v3 without the sender's clock (before the first ping)
        with contextlib.suppress(OSError):      # a send error is dropped: UDP, the peer may be gone
            sock.sendto(pkt, p)


REPEAT_DELAYS: Final = (0.01, 0.03, 0.06)   # repeats of packets that must not get lost (commands, triggers, scfg) [s]
# Pending repeats: a heap of (due time, sequence number, packet) served by ONE thread. A threading.Timer per copy started an
# OS thread each (~0.2 ms of CPU and a GIL fight with the network thread), and a game that changes trigger effects every frame
# queued hundreds of them per second. The sequence number only keeps the tuples comparable (packets are never compared).
_repeat_heap: list[tuple[float, int, bytes]] = []
_repeat_cv = threading.Condition()
_repeat_seq = itertools.count()
_repeat_thread: threading.Thread | None = None
REPEAT_IDLE_S: Final = 0.5                  # the idle scheduler wakes this often only to notice S.stop


def _repeat_loop() -> None:
    """The scheduler thread: send every queued repeat when it is due; ends when the receiver stops."""
    while not S.stop.is_set():
        with _repeat_cv:
            wait = REPEAT_IDLE_S
            if _repeat_heap:
                wait = min(wait, _repeat_heap[0][0] - time.monotonic())
            if wait > 0:
                _repeat_cv.wait(wait)     # woken early by a new repeat or by flush_repeats
                continue
            pkt = heapq.heappop(_repeat_heap)[2]
        send_peer(pkt)                    # outside the lock: a slow send does not block send_repeat


def _ensure_repeat_thread() -> None:
    """Start the scheduler thread on first use (and again if it ended, e.g. after a stop in tests)."""
    global _repeat_thread
    t = _repeat_thread
    if t is None or not t.is_alive():
        with _repeat_cv:
            t = _repeat_thread
            if t is None or not t.is_alive():
                _repeat_thread = S.start_thread("repeats", _repeat_loop)


def send_repeat(pkt: bytes | None, n: int) -> None:
    """The same packet (the same number - the sender handles it once) now and n-1 times later, after REPEAT_DELAYS.

    Copies sent at once get lost together in one burst of losses, and with a number each the sender would run the
    command several times.
    """
    if pkt is None:
        return
    send_peer(pkt)
    if n <= 1:
        return
    now = time.monotonic()
    with _repeat_cv:
        for d in REPEAT_DELAYS[:n - 1]:
            heapq.heappush(_repeat_heap, (now + d, next(_repeat_seq), pkt))
        _repeat_cv.notify()
    _ensure_repeat_thread()


def flush_repeats() -> None:
    """Scheduled repeats at once, in due order (receiver shutdown - the socket is about to vanish; tests)."""
    with _repeat_cv:
        pending = [pkt for _due, _n, pkt in sorted(_repeat_heap)]
        _repeat_heap.clear()
        _repeat_cv.notify_all()
    for pkt in pending:
        send_peer(pkt)


fb_tap: Callable[[int, Sequence[int], bytes, int], None] | None = None   # the pad self-test: (slot, values, packet, send ns) per feedback


def send_feedback(i: int, vals: Sequence[int]) -> None:
    """Send the rumble / lightbar values of slot i."""
    pkt = codec.pack(T_FB, i, *vals)
    send_peer(pkt)
    if (tap := fb_tap) is not None and pkt is not None:      # only while the self-test runs; the packet carries the sequence number
        tap(i, vals, pkt, time.perf_counter_ns())


def send_selftest(i: int, op: int, arg: int = 0, ref: int = 0) -> None:
    """A request of the pad self-test to the sender (3x like a command; only to a sender that knows it, see rx_selftest)."""
    send_repeat(codec.pack(T_STCMD, i, op, arg, ref & 0xFFFF, 0, 0), 3)


def send_cmd(i: int, cmd: int, arg: int = 0) -> None:
    """A command to the sender (3x - UDP may drop a packet; the sender ignores repeats)."""
    send_repeat(codec.pack(T_CMD, i, cmd, arg), 3)


def send_triggers(i: int, vals: Sequence[Any], repeat: int = 1) -> None:
    """Send trigger effects to the sender: the 15 trig3 values (rx_fbtrig.trigger_target); a change goes several times."""
    send_repeat(codec.pack(T_TRIG3, i, *vals), repeat)


def send_leds(i: int, vals: Sequence[int], repeat: int = 1) -> None:
    """Send the mute button LED / player LEDs the game set to the sender.

    Args:
        i: The pad's slot.
        vals: ``(LEDS_* flags, mute LED MUTE_*, player LEDs)``.
        repeat: How many times to send it (a change goes several times, a refresh once: UDP may drop a packet).
    """
    send_repeat(codec.pack(T_LEDS, i, *vals), repeat)


def send_haptics(i: int, first_frame: int, flags: int, chunk: bytes) -> None:
    """Send one chunk of game HD haptics to the sender (not repeated: audio tolerates a loss, a repeat only adds latency).

    Args:
        i: The pad's slot.
        first_frame: Number of the chunk's first 3 kHz frame (u32, counted by the caller, wraps).
        flags: HAPT_START / HAPT_END bits.
        chunk: HAPT_FRAMES stereo frames of signed 8-bit samples, the left grip first.
    """
    send_peer(codec.pack(T_HAPT, i, first_frame & UINT32_MASK, flags, chunk))


def send_speaker(i: int, frame: int, flags: int, pcm: bytes) -> None:
    """Send 10 ms of the game's sound for the pad's speaker to the sender (not repeated, like haptics).

    Args:
        i: The pad's slot.
        frame: Number of the 10 ms frame (u32, counted by the caller, wraps).
        flags: SPK_START / SPK_END bits.
        pcm: SPK_BYTES = 480 mono samples, 48 kHz, signed 16-bit little endian.
    """
    send_peer(codec.pack(T_SPK, i, frame & UINT32_MASK, flags, pcm))


def scfg_values(s: rx_settings.Settings | None = None) -> tuple[Any, ...]:
    """Return the settings for the sender (the scfg packet): Wake-on-LAN and events for the log."""
    s = s or rx_settings.cur
    w = s.wol
    flags = (SCFG_WOL if w.enabled else 0) | (SCFG_EVENTS if s.log.sender else 0)
    return (flags, mac_bytes(w.mac) or bytes(6), socket.inet_aton(w.bcast) if w.bcast else bytes(4),
            PAD_KEYS.index(BUTTON_CODES[w.button]), w.hold_ms)


def send_scfg(repeat: int = 1) -> None:
    """Send the settings packet (Wake-on-LAN, events) to the sender, `repeat` times."""
    if S.peer is None:                       # startup (settings loaded before the socket) / the sender not known yet
        return
    send_repeat(codec.pack(T_SCFG, NO_PAD, *scfg_values()), repeat)


def _settings_changed(old: rx_settings.Settings, new: rx_settings.Settings) -> None:
    """A settings listener: when the Wake-on-LAN or sender-event settings change, push them to the sender."""
    if (old.wol, old.log.sender) != (new.wol, new.log.sender):
        send_scfg(3)
    if old.sender != new.sender:
        rx_sender_cfg.sync(old.sender, new.sender)


rx_settings.on_change(_settings_changed)


U32_HALF: Final = 0x80000000
U32_WRAP: Final = 1 << 32
NS_PER_S: Final = 1_000_000_000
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
        S.pad_vendor[i] = 0
        S.gyro_cal[i] = None           # the gyro calibration belonged to that pad
        with S.profile_lock:
            S.pad_id[i] = None
            S.override[i] = None
            S.active[i] = S.active_key(i)
            S.remap_maps[i] = S.effective_profile(i, S.active[i])
    S.reset_state(i)
    mouse.reset(i)
    S.slots_touched()                  # alive / identity changed: rx_vpad and rx_haptics waits look again
    if forget_id:
        master.mouse_follows_master()  # the master left -> the mouse follows mouse_pads


def _latency(lat: Sequence[int], arr: int) -> tuple[int, int, int, int] | None:
    """Combine the measurement fields of a state2 packet with the arrival time [ns] into (arrival, phone, bt, net), or None."""
    pc_us, phone, bt = lat
    if not arr or not pc_us or phone == LAT_NONE:
        return None
    net = ((arr + clock.base) // 1000 - pc_us) & UINT32_MASK      # pc_us in the pong2 clock (with the offset)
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
    S.slots_touched()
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
        S.slots_touched()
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
    v = BODY[t].unpack_from(data, HEADER_LEN)
    lat = _latency(v[STATE_FIELDS:], arr) if t == T_STATE2 else None
    v = v[:STATE_FIELDS]
    if v == S.last_v[i]:
        return      # a repeat (heartbeat) - nothing changed
    S.last_v[i] = v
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
        testmode.sync(i)                # the Test view opened / closed - the slot's shortcuts start from a clean state
        # the master's Options + Create: leaving the test (also from the pad under test) -
        if testmode.on_state(i, (mask, hx, hy, lt, rt)):
            blocked = False                                 # the inputs have already been swallowed
        elif not blocked and testmode.shortcuts_on():      # the Test view: no pad's shortcuts work
            hotkeys.on_state(i, mask, hx, hy)          # PS shortcuts first (a new PS press), then the master,
            master.on_state(i, mask, hx, hy, lt, rt)   # which may mark that PS as used in a combination
            rx_console.on_state(i, mask, hx, hy, lt, rt)
            rx_minimize.on_state(i, mask, hx, hy, lt, rt)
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
        gyro = s.gyro_vel                 # read with this state (a reference, nothing allocated): see S.set_remap
    S.notify(i)
    if gyro:
        S.gyro_wake.set()


def _on_touch(i: int, data: bytes) -> None:
    """Touchpad finger positions (two fingers); in the mouse mode they are only remembered, the pointer comes from T_MOUSE."""
    v = ST_TOUCH.unpack_from(data, HEADER_LEN)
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
    raw = data[HEADER_LEN]                       # 0 = released, 1 = click, 2 = a two-finger click (right button)
    down = raw if raw <= CLICK_TWO_FINGERS else CLICK_PRESSED
    if down == S.tp_down[i]:
        return
    S.tp_down[i] = down
    S.states[i].rtp = down          # the Test view: the click is visible in the mouse mode and under the lock too
    testmode.touched(i)
    if S.states[i].blocked:
        S.swallow[i] = False
        if S.mouse_mode[i]:
            if not testmode.capturing(i):      # the Test view: the touchpad mouse still operates the window,
                mouse.mouse_button(i, down)    # only the "Test touchpad" capture freezes it
        else:
            # the live state also under the lock (the game gets a neutral report anyway): a click held before the test
            # and released during it stayed "pressed" in the state - after the test the game saw a pressed touchpad
            # until it was clicked once more (the sender's repeats are rejected by the comparison with tp_down)
            with S.lock:
                S.states[i].tp = bool(down)
        return
    shortcuts = testmode.shortcuts_on()           # the Test view: a click stays a click, no shortcuts
    if down and shortcuts:
        rx_console.on_touch_click(i)
        rx_minimize.on_touch_click(i)   # a double click with the console mode on = minimise / restore the game
    if down and shortcuts and S.states[i].raw[0] & PS_BIT:   # PS + touchpad click = a mode change (raw PS)
        S.swallow[i] = True
        hotkeys.mark_used(i)
        if not master.check(i, "mouse"):
            return
        mouse.set_mode(i, not S.mouse_mode[i])
        F.pulse(i, "mouse" if S.mouse_mode[i] else "ds4")
        print(f"Controller {i}: touchpad -> {'MOUSE' if S.mouse_mode[i] else 'DS4 touch'} mode")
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


def _on_mouse(i: int, data: bytes) -> None:
    """Relative pointer movement from the touchpad (only meaningful in the mouse mode).

    It works in the Test view too, so the window can be operated with the master's touchpad; only the Test panel's
    "Test touchpad" capture freezes the cursor (the activity still keeps that capture alive).
    """
    if S.mouse_mode[i]:
        if testmode.capturing(i):
            testmode.touched(i)
            return
        dx, dy, fl = ST_MOUSE.unpack_from(data, HEADER_LEN)
        mouse.mouse_rel(i, dx, dy, fl)


def _on_ident(i: int, data: bytes) -> None:
    """The pad's identity (its id): a new pad in the slot switches the per-pad profile and may enable the console mode."""
    pid = BODY[T_IDENT].unpack_from(data, HEADER_LEN)[0].rstrip(b"\0").decode("ascii", "replace").lower()
    if pid and pid != S.pad_id[i]:
        with S.profile_lock:              # the game thread (set_game) must not recompute the profile halfway through a pad change
            S.pad_id[i] = pid
            S.override[i] = None
            S.reload_profile(i)
        S.slots_touched()                 # rx_haptics waits for the identity of a pad that just connected
        rx_console.pad_connected(i, ident=True)   # a new pad in the slot - if it is the master, auto-ON of the console mode
        master.mouse_follows_master()  # touchpad as a mouse: the master pad (it may have just arrived or changed slot)
        n = S.profile_changes(i)
        print(f"Controller {i}: id {pid}, profile {S.profile_label(S.active[i])}"
              + (f" ({n} changes)" if n else ""))
        ev.info(_("{pad}: pad {id}").format(pad=ev.pad_name(i), id=pid))


def _on_padkind(i: int, data: bytes) -> None:
    """What kind of pad is in the slot (DualSense / DualShock 4 / Xbox / other): the virtual pad is chosen to match (rx_vpad)."""
    family, features, vendor, product = BODY[T_PADKIND].unpack_from(data, HEADER_LEN)
    kind = (family, features)
    S.pad_vendor[i] = vendor          # a Nintendo pad is "other" by family: the vendor tells its labels (the pairing sequence)
    if kind != S.pad_kind[i]:
        S.pad_kind[i] = kind
        S.slots_touched()             # rx_vpad.wait_kind
        print(f"Controller {i}: pad kind {family}, features {features:#x}, usb {vendor:04x}:{product:04x}")
        ev.info(_("{pad}: rodzaj pada: {kind}").format(pad=ev.pad_name(i), kind=pad_kind_name(family)))
        S.wake[i].set()               # the slot thread re-checks which virtual pad this pad needs


def pad_kind_name(family: int) -> str:
    """The name of a pad family for the log and the window."""
    return {PK_DS4: "DualShock 4", PK_XBOX: "Xbox", PK_OTHER: _("inny pad")}.get(family, "DualSense")


def _on_version(i: int, data: bytes) -> None:
    """The sender's version, the rumble methods it found and the reason for the choice - logged once per change."""
    v = BODY[T_VERSION].unpack_from(data, HEADER_LEN)
    if v != S.sender_info[i]:
        old = S.sender_info[i]
        S.sender_info[i] = v
        S.slots_touched()                 # rx_haptics waits for the version (the pad's capabilities)
        print(f"Controller {i}: sender v{v[0]}, rumble methods {v[1]}, reason {v[2]}")
        if v[0] != SENDER_VERSION and (old is None or old[0] != v[0]):
            print(f"Controller {i}: the sender speaks protocol v{v[0]}, this receiver v{SENDER_VERSION} - update both sides")
            ev.warn(_("{pad}: nadajnik w innej wersji (v{tx}, odbiornik v{rx}) - kliknij Aktualizuj").format(
                pad=ev.pad_name(i), tx=v[0], rx=SENDER_VERSION))


def _on_info(i: int, data: bytes) -> None:
    """The sender's periodic health report: round trip [0.1 ms], pad and motion rates."""
    rtt, pad_hz, motion_hz = ST_INFO.unpack_from(data, HEADER_LEN)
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
    v = BODY[T_CALRES].unpack_from(data, HEADER_LEN)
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


def on_build(data: bytes, now: float) -> None:
    """Handle a build3 packet.

    The sender's commit, the commit time and the update state UPD_* go to S.sender_build, the addresses the sender's
    Wake-on-LAN will use to S.sender_wol, the battery of the sender's own device to S.sender_batt (None: it has none).
    """
    v = BODY[T_BUILD3].unpack_from(data, HEADER_LEN)
    b = (cstr(v[0]), v[1], v[2])
    if S.sender_build is None or S.sender_build[:3] != b:
        print(f"Sender build {b[0] or '?'} (update state {v[2]})")
    S.sender_build = (*b, now)
    S.sender_wol = (mac_text(v[3]), socket.inet_ntoa(v[4]) if any(v[4]) else "")
    S.sender_batt = None if v[5] == BATT_UNKNOWN else (min(v[5] & ~BATT_CHARGING, 100), bool(v[5] & BATT_CHARGING))


def on_event(i: int, data: bytes) -> ev.Event | None:
    """Log an event packet when sender events are on in the panel (repeats are rejected by the event number)."""
    if rx_settings.cur.log.sender:
        return ev.on_sender_event(i, data)
    return None


def check_stale(now: float) -> None:
    """Silence from the sender: first a state reset (stale_s), then unplugging the virtual pad (unplug_s)."""
    for i in range(C.NUM_PADS):
        silent = now - S.last_seen[i]
        if S.alive[i] and silent > C.STALE_S:
            print(f"Controller {i}: no data for {C.STALE_S}s - state reset")
            ev.warn(_("{pad}: przerwa w sygnale ponad {s} s").format(pad=ev.pad_name(i), s=f"{C.STALE_S:g}"))
            clear_slot(i)
        if S.want[i].is_set() and silent > C.UNPLUG_S:
            print(f"Controller {i}: no data for {C.UNPLUG_S}s - unplugging the virtual pad")
            ev.warn(_("{pad}: brak sygnału przez {s} s - odłączony").format(pad=ev.pad_name(i), s=f"{C.UNPLUG_S:g}"))
            rx_swap.end(_("pad się rozłączył"))
            S.want[i].clear()
            S.connected_at[i] = None
            S.slots_touched()
            S.wake[i].set()
            # like after a bye packet: the next pad in this slot (maybe another) must send its identifier - otherwise it
            # would get the previous one's profile, and if that was the master, it would switch on the console mode and the master's rights
            clear_slot(i, forget_id=True)


def check_key(now: float) -> None:
    """Sender packets rejected because of a different HMAC key setting (proto.Codec.mismatch_t).

    A warning in the log, at most every KEY_WARN_S: with a key mismatch the pads do nothing, and otherwise the only hint
    would be in the sender's log. The key warning only while no valid packet arrives (as rx_pairing.notice): a forged
    packet with a bad HMAC is free to send and must not tell the user to change a key that works.
    """
    if now - codec.mismatch_t < 1.0 and now - _times.key_warned >= KEY_WARN_S and not S.sender_online(now):
        _times.key_warned = now
        print("Rejecting sender packets: HMAC key differs between sender and receiver (--key / key in config)")
        ev.warn(_("Odrzucono pakiety nadajnika: inny klucz HMAC (key) w nadajniku i w receiverze - ustaw ten sam "
                  "albo usuń go z obu"))
    if now - codec.legacy_t < 1.0 and now - _times.legacy_warned >= KEY_WARN_S:
        _times.legacy_warned = now
        print("Rejecting signed v2 packets: a sender version from before protocol v3, or a replayed recording")
        ev.warn(_("Odrzucono podpisane pakiety starego formatu (v2): nadajnik w starej wersji albo powtórzone nagranie "
                  "- zaktualizuj nadajnik"))
    if (now - codec.stale_t < 1.0 and now - _times.stale_warned >= KEY_WARN_S
            and _times.first_ping is not None and codec.stale_t - _times.first_ping > CLOCK_SYNC_S):
        # without the ping condition: a quick receiver restart (< 3 s) gave a false alarm - until the first pong2 from the
        # new process the sender stamps v3 packets with the old one's clock (another random offset), and that is not a recording
        _times.stale_warned = now
        print(f"Rejected sender packets with an expired freshness token ({codec.stale} total): replay or clock problem")
        ev.warn(_("Odrzucono przeterminowane pakiety nadajnika (powtórzone nagranie albo problem z zegarem)"))


class SenderWatch:
    """The sender online / offline -> the log; the first contact and every SCFG_S -> the settings for the sender (scfg)."""

    def __init__(self) -> None:
        """Start as offline with no settings sent yet."""
        self.online, self.t_scfg = False, 0.0
        self.cfg = rx_sender_cfg.Watch()

    def tick(self, now: float) -> None:
        """Log a change of the sender's online state and, while online, send the settings every SCFG_S."""
        online = S.sender_online(now)
        if online != self.online:
            self.online = online
            if online:
                ev.info(_("Nadajnik online ({ip})").format(ip=S.peer[0] if S.peer else "?"))
                self.cfg.online()
            else:
                self.cfg.offline()
                ev.warn(_("Nadajnik offline - brak pakietów od {s} s").format(s=f"{S.SENDER_TIMEOUT:g}"))
                S.sender_wol = None
                S.sender_batt = None
        if online and now - self.t_scfg >= SCFG_S:
            self.t_scfg = now
            send_scfg()
        self.cfg.tick(now)


def _recv_failed(e: OSError) -> bool:
    """Handle a recvfrom error; True = it was the receive timeout (carry on), False = skip this iteration."""
    winerror = getattr(e, "winerror", None)
    if winerror == WSAETIMEDOUT:
        return True                         # the receive timeout (if it did not arrive as a TimeoutError)
    # a foreign, too large datagram (WSAEMSGSIZE) or ICMP must not stall reception for 10 ms
    if winerror not in (WSAEMSGSIZE, WSAECONNRESET):
        time.sleep(0.01)
    return False


class _DebugStats:
    """The packet counters printed once a second with debug on (packets per (type, controller, length))."""

    def __init__(self) -> None:
        """Start with empty counters."""
        self.counts: dict[tuple[int, int, int], int] = {}
        self.rejected = 0
        self.t_print = time.monotonic()

    def count(self, key: tuple[int, int, int], now: float) -> None:
        """Count one packet and print the totals once a second."""
        self.counts[key] = self.counts.get(key, 0) + 1
        if now - self.t_print >= 1.0:
            print("packets/s (type, ctrl, len):", self.counts, f"| rejected total: {self.rejected}")
            self.counts.clear()
            self.t_print = now


def _receive() -> tuple[bytes | None, tuple[str, int], int] | None:
    """Receive one datagram: (data, address, arrival ns); data None = the receive timeout; None = skip the iteration."""
    sock = in_sock
    if sock is None:
        raise RuntimeError("rx_net.init() binds the socket before the network thread starts")
    try:
        data, addr = sock.recvfrom(RECV_SIZE)
        return data, addr, time.perf_counter_ns()     # the arrival time (the PC clock as in pong2) - the start of the "pc" segment
    except (TimeoutError, BlockingIOError):   # the receive timeout (SO_RCVTIMEO): Windows / Linux
        return None, ("", 0), 0
    except OSError as e:
        return (None, ("", 0), 0) if _recv_failed(e) else None


def _on_selftest_record(i: int, sq: int, data: bytes, addr: tuple[str, int], now: float) -> None:
    """A stres packet: hand the record to the running self-test (a repeated one is dropped by the freshness check)."""
    _adopt_peer(addr, now)
    if S.seen.fresh((WIRE[T_STRES], i, data[HEADER_LEN], data[HEADER_LEN + 1]), sq, now):
        rx_selftest.on_stres(i, data)


def _on_control(t: int, i: int, sq: int, data: bytes, addr: tuple[str, int], now: float, arr: int) -> bool:
    """Handle the packets about the sender itself (update, build, Bluetooth, events, ping); False = a per-pad packet."""
    if t == T_UPDMSG:  # the reason for a sender update failure (arrives before the build packet with the result)
        _adopt_peer(addr, now)
        S.sender_update_msg = cstr(BODY[T_UPDMSG].unpack_from(data, HEADER_LEN)[0])
    elif t == T_BUILD3:  # the sender's code version and its update state (the whole sender, idx 255)
        _adopt_peer(addr, now)
        on_build(data, now)
    elif t in (T_BTSTATE, T_BTDEV, T_BTCTRL):  # the sender's Bluetooth (idx 255): state, devices, controllers
        _adopt_peer(addr, now)
        if S.seen.fresh((WIRE[t], NO_PAD), sq, now):
            rx_bt.on_packet(t, data, now)
    elif t == T_BTLINK:  # the radio link of a connected pad (RSSI, link quality) for the Diagnostics tab
        _adopt_peer(addr, now)
        if S.seen.fresh((WIRE[t], NO_PAD), sq, now):
            rx_diag.on_btlink(data, now)
    elif t == T_CFGVAL:  # a sender setting (idx 255): the value in use, the one from sender.toml, the result of a change
        _adopt_peer(addr, now)
        if S.seen.fresh((WIRE[t], NO_PAD, data[HEADER_LEN]), sq, now):
            rx_sender_cfg.on_packet(data, now)
    elif t == T_EVENT:  # a sender event for the log (idx = the pad's slot or 255)
        on_event(i, data)
    elif t == T_STRES:  # a record of the pad self-test (only an answer to our request, see rx_selftest)
        _on_selftest_record(i, sq, data, addr, now)
    elif t == T_PING:   # ping -> pong2: the echo (the sender's round trip) and the PC clock (latency measurement)
        _adopt_peer(addr, now, from_ping=True)
        t0 = BODY[T_PING].unpack_from(data, HEADER_LEN)[0]
        note_ping(t0, arr)
        rx_diag.on_ping(t0, arr)
        send_peer(codec.pack(T_PONG2, i, t0, clock.ns() // 1000))
    else:
        return False
    return True


def _accepted(t: int, i: int, sq: int, now: float) -> bool:
    """Whether a per-pad packet should be handled: a known type, a valid slot, not just unplugged, not a replay."""
    if t not in RX_TYPES:
        return False
    if i >= C.NUM_PADS:
        if i not in _warned_idx:
            _warned_idx.add(i)
            print(f"Ignoring controller index {i}: receiver has only {C.NUM_PADS} slot(s) (--pads)")
        return False
    if now < S.ignore_until[i] and t != T_BYE:
        return False
    return bool(S.seen.fresh((WIRE.get(t, t), i), sq, now))      # state and state2: one counter


def _handle_error(e: Exception, now: float) -> None:
    """Report a packet handler's exception: the first at once, then at most every HANDLE_ERR_LOG_S with a count.

    A bug that every state packet hits would otherwise put up to a thousand lines a second into the console and the
    window's event log (whose model and widget are not built for that).
    """
    if now - _times.handle_err < HANDLE_ERR_LOG_S:
        _times.handle_err_skipped += 1
        return
    more = _times.handle_err_skipped
    _times.handle_err, _times.handle_err_skipped = now, 0
    suffix = f" (+{more} more since the last report)" if more else ""
    print(f"handle error: {e!r}{suffix}")
    ev.error(_("Błąd obsługi pakietu: {err}").format(err=repr(e))
             + (_(" (i {n} kolejnych od ostatniego zgłoszenia)").format(n=more) if more else ""))


def net_loop() -> None:
    """The network thread.

    Receive a datagram (a timeout is the idle tick), run the periodic checks every 0.1 s, then authenticate / parse the
    packet and dispatch it by type; per-pad packets go to handle() after the freshness and slot checks.
    """
    boost_thread()
    link = LinkStats(C.NUM_PADS)
    watch = SenderWatch()
    debug = _DebugStats()
    t_check = time.monotonic()
    while not S.stop.is_set():
        received = _receive()
        now = time.monotonic()
        # before the skip below: junk datagrams (WSAEMSGSIZE) must not starve the silence checks - with the sender gone and
        # junk still arriving, check_stale would never run and the last pad state (held buttons) would stay
        if now - t_check >= CHECK_EVERY_S:
            t_check = now
            check_stale(now)
            link.tick(now)
            watch.tick(now)
            check_key(now)
            rx_pairing.tick(now)
        if received is None:
            continue
        data, addr, arr = received
        if not data or (C.ALLOWED_IP and addr[0] != C.ALLOWED_IP):
            continue
        if data[0] >> VER_SHIFT == PAIR_VER:        # pairing works with or without a key: never through the codec
            rx_pairing.on_packet(data)
            continue

        p = codec.parse(data)
        if p is None:
            debug.rejected += 1
            continue
        t, i, sq = p
        S.last_pkt = now
        link.packet(sq, now)
        if t in STATES and i < C.NUM_PADS:
            link.states[i] += 1
        if C.DEBUG:
            debug.count((t, i, len(data)), now)

        if t not in STATES and _on_control(t, i, sq, data, addr, now, arr):
            continue
        if not _accepted(t, i, sq, now):
            continue
        _adopt_peer(addr, now)
        try:
            handle(t, i, data, arr, now)
        except Exception as e:  # noqa: BLE001 - a bug in one handler must not stop packet reception
            _handle_error(e, now)
