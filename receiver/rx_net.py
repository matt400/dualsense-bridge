"""Receiver: the UDP link to the sender - receive loop, authentication, control packets, sending, detecting silence.

Per-pad packets (state, touch, click, ident, ...) are handed to rx_padin.handle after the freshness and slot checks.
"""
from __future__ import annotations

import contextlib
import heapq
import itertools
import socket
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any, Final

import rx_bt
import rx_diag
import rx_events as ev
import rx_padin as P
import rx_selftest
import rx_sender_cfg
import rx_settings
import rx_state as S
import rx_swap
from proto import (BATT_CHARGING, BATT_UNKNOWN, BODY, HEADER_LEN, NO_PAD, PAD_KEYS, SCFG_EVENTS, SCFG_WOL, UINT32_MASK, WIRE, Codec,
                   T_BTCTRL, T_BTDEV, T_BTLINK, T_BTSTATE, T_BUILD3, T_BYE, T_CALRES, T_CFGVAL, T_CLICK,
                   T_CMD, T_EVENT, T_FB, T_HAPT, T_IDENT, T_INFO, T_LEDS, NS_PER_MS, SEQ_MASK,
                   T_MOUSE, T_PADKIND, T_PING, T_PONG2, T_SCFG, T_SPK, T_STATE, T_STATE2, T_STCMD, T_STRES, T_TOUCH, T_TRIG3,
                   T_UPDMSG, T_VERSION, cstr, mac_bytes, mac_text)
from rx_buttons import BUTTON_CODES
from rx_config import C
from rx_i18n import _
from rx_winapi import bind_udp, boost_thread, recv_timeout

RX_TYPES: Final = {T_STATE, T_STATE2, T_TOUCH, T_CLICK, T_MOUSE, T_PING, T_BYE, T_IDENT, T_INFO, T_VERSION,   # the packet types the
            T_CALRES, T_PADKIND}                                                                       # receiver accepts
SCFG_S: Final = 5.0                    # Wake-on-LAN / event settings go to the sender this often (it has them after its own restart too)
WSAETIMEDOUT: Final = 10060
WSAEMSGSIZE: Final = 10040             # a foreign, too large datagram
WSAECONNRESET: Final = 10054           # ICMP port unreachable
RECV_SIZE: Final = 2048
CHECK_EVERY_S: Final = 0.1             # the periodic checks run this often
SEQ_HALF: Final = 0x8000
KEY_WARN_S: Final = 60.0               # a warning about a different HMAC key in the sender at most this often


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
in_sock: socket.socket | None = None   # bound by init()
# (the sender's time from the last ping [ns], perf_counter_ns of its arrival) - the v3 token for the sender
_sender_clock: tuple[int, int] | None = None
_warned_idx: set[int] = set()
_key_warned: list[float] = [float("-inf")]   # when we last warned about a different HMAC key
_auth_warned: dict[str, float] = {"legacy": float("-inf"), "stale": float("-inf")}
_first_ping: list[float | None] = [None]     # when (monotonic) this process got the sender's first ping
NS_PER_S: Final = 1_000_000_000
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
    if _first_ping[0] is None:
        _first_ping[0] = time.monotonic()
    sc = _sender_clock
    if sc is None or arr - sc[1] > NS_PER_S or t0 >= sc[0] + (arr - sc[1]) - 500_000_000:
        _sender_clock = (t0, arr)


def make_codec() -> Codec:
    """Build a Codec with the key from the configuration (with a key: protocol v3, see proto)."""
    return Codec(C.KEY, token=sender_token, now_ms=S.clock.ms32)


def init() -> None:
    """Create the codec and bind the UDP receiving socket (with a read timeout so that silence can be detected).

    Warns when no HMAC key is set.
    """
    global codec, in_sock
    codec = make_codec()
    if not C.KEY:
        print("WARNING: no HMAC key - anyone on the local network can drive this PC through the receiver "
              "(mouse, master actions). Set the same key on both sides (docs/SECURITY.md)")
    in_sock = bind_udp(C.IN_PORT, "pad events", 1 << 20)
    recv_timeout(in_sock, 0.1)   # lets us detect silence from the sender (the timeout is in the kernel - no select() per packet)


def close() -> None:
    """Close the receiving socket (after the network loop has stopped) - the port is free for a new process after a restart."""
    flush_repeats()
    if in_sock is not None:
        in_sock.close()


_peer_t: list[float] = [float("-inf")]   # when (monotonic) a fresh, non-ping packet last came from S.peer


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
        if C.KEY and cur is not None and cur != addr and now - _peer_t[0] <= S.SENDER_TIMEOUT:
            return
    else:
        _peer_t[0] = now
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


def on_build(data: bytes, now: float) -> None:
    """Handle a build3 packet.

    The sender's commit, the commit time and the update state UPD_* go to S.sender_build, the addresses the sender's
    Wake-on-LAN will use to S.sender_wol, the battery of the sender's own device to S.sender_batt (None: it has none).
    """
    v = BODY[T_BUILD3].unpack_from(data, 4)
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
            P.clear_slot(i)
        if S.want[i].is_set() and silent > C.UNPLUG_S:
            print(f"Controller {i}: no data for {C.UNPLUG_S}s - unplugging the virtual pad")
            ev.warn(_("{pad}: brak sygnału przez {s} s - odłączony").format(pad=ev.pad_name(i), s=f"{C.UNPLUG_S:g}"))
            rx_swap.end(_("pad się rozłączył"))
            S.want[i].clear()
            S.connected_at[i] = None
            S.wake[i].set()
            # like after a bye packet: the next pad in this slot (maybe another) must send its identifier - otherwise it
            # would get the previous one's profile, and if that was the master, it would switch on the console mode and the master's rights
            P.clear_slot(i, forget_id=True)


def check_key(now: float) -> None:
    """Sender packets rejected because of a different HMAC key setting (proto.Codec.mismatch_t).

    A warning in the log, at most every KEY_WARN_S: with a key mismatch the pads do nothing, and otherwise the only hint
    would be in the sender's log.
    """
    if now - codec.mismatch_t < 1.0 and now - _key_warned[0] >= KEY_WARN_S:
        _key_warned[0] = now
        print("Rejecting sender packets: HMAC key differs between sender and receiver (--key / key in config)")
        ev.warn(_("Odrzucono pakiety nadajnika: inny klucz HMAC (key) w nadajniku i w receiverze - ustaw ten sam "
                  "albo usuń go z obu"))
    if now - codec.legacy_t < 1.0 and now - _auth_warned["legacy"] >= KEY_WARN_S:
        _auth_warned["legacy"] = now
        print("Rejecting signed v2 packets: a sender version from before protocol v3, or a replayed recording")
        ev.warn(_("Odrzucono podpisane pakiety starego formatu (v2): nadajnik w starej wersji albo powtórzone nagranie "
                  "- zaktualizuj nadajnik"))
    if (now - codec.stale_t < 1.0 and now - _auth_warned["stale"] >= KEY_WARN_S
            and _first_ping[0] is not None and codec.stale_t - _first_ping[0] > CLOCK_SYNC_S):
        # without the ping condition: a quick receiver restart (< 3 s) gave a false alarm - until the first pong2 from the
        # new process the sender stamps v3 packets with the old one's clock (another random offset), and that is not a recording
        _auth_warned["stale"] = now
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
        S.sender_update_msg = cstr(BODY[T_UPDMSG].unpack_from(data, 4)[0])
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
        t0 = BODY[T_PING].unpack_from(data, 4)[0]
        note_ping(t0, arr)
        rx_diag.on_ping(t0, arr)
        send_peer(codec.pack(T_PONG2, i, t0, S.clock.ns() // 1000))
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
        if received is None:
            continue
        data, addr, arr = received
        if not data or (C.ALLOWED_IP and addr[0] != C.ALLOWED_IP):
            continue

        p = codec.parse(data)
        if p is None:
            debug.rejected += 1
            continue
        t, i, sq = p
        S.last_pkt = now
        link.packet(sq, now)
        if t in P.STATES and i < C.NUM_PADS:
            link.states[i] += 1
        if C.DEBUG:
            debug.count((t, i, len(data)), now)

        if t not in P.STATES and _on_control(t, i, sq, data, addr, now, arr):
            continue
        if not _accepted(t, i, sq, now):
            continue
        _adopt_peer(addr, now)
        try:
            P.handle(t, i, data, arr, now)
        except Exception as e:  # noqa: BLE001 - a bug in one handler must not stop packet reception
            print("handle error:", repr(e))
            ev.error(_("Błąd obsługi pakietu: {err}").format(err=repr(e)))
