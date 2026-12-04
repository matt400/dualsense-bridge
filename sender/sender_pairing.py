"""Sender: pairing with the receiver - the key agreed over the network, confirmed with the button sequence on a pad.

The protocol and the crypto are in common/pairing.py; this module is the sender's half of it:

  on_packet(data)   a pairing packet from the PC (Net.on_readable hands it over before the codec): hello starts or repeats a
                    session (the reply is resent for a repeated hello, so a lost reply costs nothing), cancel ends it
  on_mask(c)        a button change of pad c (from the pad stream, next to Wake-on-LAN): Create + Options held for
                    ARM_HOLD_S arms the session on that pad, then every new press of a sequence button is checked at once -
                    the first wrong one ends the attempt (one guess per session)

Only the PC address the socket is connected to can reach this, and nothing is changed until the right sequence is pressed
on a pad here: a hello from someone else is at most a session the user never completes. The pad's presses are observed,
never swallowed (the receiver blocks the game output while its window pairs). A key from the configuration (sender.toml,
--key, PADKEY) is never replaced: the reply says PAIR_FIXED_KEY. On success the key goes to pair_file (0600) and the codec
switches to it at once; the PAIR_DONE status (with the confirmation HMAC) is repeated for a few seconds.
"""
from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

import pairing
import sender_net as net
import sender_state as state
from pairing import (ARM_BITS, ARM_HOLD_S, OP_CANCEL, OP_HELLO, OP_REPLY, OP_STATUS, PAIR_ARMED, PAIR_CANCELLED, PAIR_DISABLED,
                     PAIR_DONE, PAIR_FINAL, PAIR_FIXED_KEY, PAIR_SAVE_FAILED, PAIR_TIMEOUT, PAIR_TIMEOUT_S, PAIR_WAITING,
                     PAIR_WRONG, SAS_BITS_ALL, SAS_LEN)
from sender_config import C

if TYPE_CHECKING:
    import asyncio

    from sender_ctrl import Ctrl

NEW_SESSION_GAP_S: Final = 2.0      # at most one new session this often: each costs ~0.1 s of modular exponentiation on a phone,
                                    # and a flood of spoofed hellos must not keep the loop (SCHED_FIFO) busy
DONE_REPEATS: Final = (0.05, 0.15, 0.3, 0.6, 1.0, 1.5, 2.0, 3.0)   # PAIR_DONE copies [s]: the receiver must not miss the switch
NO_KEY: Final = bytes(pairing.CONFIRM_LEN)
NO_PUBLIC: Final = bytes(pairing.PUB_LEN)
NO_NONCE: Final = bytes(pairing.NONCE_LEN)

_seq = itertools.count()


@dataclass(slots=True)
class _Session:
    """One pairing attempt started by a hello."""

    session: bytes
    derived: pairing.Derived
    reply: bytes                                    # the packed reply, resent for a repeated hello
    status: int = PAIR_WAITING
    presses: int = 0
    pad: Ctrl | None = None                         # the pad that armed the session; only its presses count
    prev_mask: int = 0
    arm_timer: asyncio.TimerHandle | None = None
    timeout: asyncio.TimerHandle | None = None
    timers: list[asyncio.TimerHandle] = field(default_factory=list)


current: _Session | None = None
_last_new = float("-inf")           # monotonic time of the last new session


def _send(op: int, *vals: bytes | int) -> None:
    """Send one pairing packet to the receiver."""
    net.send_raw(pairing.pack(op, next(_seq), *vals))


def _send_status(s: _Session, confirm: bytes = NO_KEY) -> None:
    """Report the session's status and the presses so far."""
    _send(OP_STATUS, s.session, s.status, s.presses, confirm)


def _cancel_timers(s: _Session) -> None:
    """Stop every timer of a session."""
    for t in (s.arm_timer, s.timeout, *s.timers):
        if t is not None:
            t.cancel()
    s.arm_timer = s.timeout = None
    s.timers.clear()


def _end(s: _Session, status: int) -> None:
    """End a session with a final status, tell the receiver, and flash the pad red unless it succeeded."""
    global current
    _cancel_timers(s)
    s.status = status
    _send_status(s)
    if s.pad is not None and status not in (PAIR_DONE, PAIR_CANCELLED):
        s.pad.local_pulse("fail")
    if current is s:
        current = None
    print(f"Pairing ended: status {status}, {s.presses} of {SAS_LEN} presses")


def _refusal() -> int | None:
    """The status that refuses any pairing, or None when pairing is possible."""
    if not C.PAIR_FILE:
        return PAIR_DISABLED
    if C.KEY_FIXED:
        return PAIR_FIXED_KEY
    return None


def _on_hello(session: bytes, pc_nonce: bytes, pc_public: bytes) -> None:
    """Start a session for a new hello, or resend the reply for a repeated one (the PC repeats it until the reply arrives).

    New sessions are rate-limited (NEW_SESSION_GAP_S); a repeated hello of the current session only resends the stored reply.
    """
    global current, _last_new
    if current is not None and current.session == session:
        net.send_raw(current.reply)
        return
    refused = _refusal()
    if refused is not None:
        _send(OP_REPLY, session, refused, NO_NONCE, NO_PUBLIC)
        return
    now = time.monotonic()
    if now - _last_new < NEW_SESSION_GAP_S:
        return                                       # the window repeats its hello every 0.5 s: a later copy gets through
    _last_new = now
    party = pairing.Party()
    secret = party.shared(pc_public)
    if secret is None:
        return                                       # not a usable public value: not from our receiver
    if current is not None:                          # a newer hello wins (a retry from the window, or a stray one)
        _end(current, PAIR_CANCELLED)
    nonce = pairing.new_nonce()
    derived = pairing.derive(secret, session, pc_nonce, pc_public, nonce, party.public)
    reply = pairing.pack(OP_REPLY, next(_seq), session, PAIR_WAITING, nonce, party.public)
    s = current = _Session(session, derived, reply)
    s.timeout = state.call_later_if_running(PAIR_TIMEOUT_S, _expire, s)
    net.send_raw(reply)
    print("Pairing: waiting for Create + Options held on a pad, then the sequence shown in the receiver window")


def _expire(s: _Session) -> None:
    """Session timer: nothing finished in time."""
    s.timeout = None
    if current is s:
        _end(s, PAIR_TIMEOUT)


def on_packet(data: bytes) -> None:
    """Handle a pairing packet from the receiver (hello or cancel; anything else is ignored)."""
    p = pairing.parse(data)
    if p is None:
        return
    op, vals = p
    if op == OP_HELLO:
        session, pc_nonce, pc_public = vals
        _on_hello(session, pc_nonce, pc_public)
    elif op == OP_CANCEL and current is not None and vals[0] == current.session:
        _end(current, PAIR_CANCELLED)


def _arm(s: _Session, c: Ctrl) -> None:
    """Create + Options were held long enough on pad c: the sequence starts, counted from the buttons held now."""
    s.arm_timer = None
    if current is not s or s.status != PAIR_WAITING:
        return
    s.status, s.pad, s.prev_mask, s.presses = PAIR_ARMED, c, c.mask, 0
    c.local_pulse("pair_armed")
    _send_status(s)


def _finish(s: _Session) -> None:
    """The whole sequence matched: save the key, switch the codec to it, confirm to the receiver (repeated)."""
    global current
    key = s.derived.key
    try:
        pairing.save_key(C.PAIR_FILE, key)
    except OSError as e:
        print(f"Pairing: cannot save the key to {C.PAIR_FILE}: {e}")
        _end(s, PAIR_SAVE_FAILED)
        return
    _cancel_timers(s)
    s.status = PAIR_DONE
    C.KEY = key.encode()
    net.link.codec.key = C.KEY
    confirm = pairing.confirmation(key, s.session)
    _send_status(s, confirm)
    for delay in DONE_REPEATS:
        if (t := state.call_later_if_running(delay, _send_status, s, confirm)) is not None:
            s.timers.append(t)
    if s.pad is not None:
        s.pad.local_pulse("pair_ok")
    current = None
    print(f"Pairing done: new HMAC key {pairing.fingerprint(key)} saved to {C.PAIR_FILE}")


def _waiting(s: _Session, c: Ctrl) -> None:
    """Before arming: start the hold timer when Create + Options are both down, cancel it when either is released."""
    held = c.mask & ARM_BITS == ARM_BITS
    if held and s.arm_timer is None:
        s.arm_timer = state.call_later_if_running(ARM_HOLD_S, _arm, s, c)
    elif not held and s.arm_timer is not None:
        s.arm_timer.cancel()
        s.arm_timer = None


def _armed(s: _Session, c: Ctrl) -> None:
    """After arming: check each newly pressed sequence button of the arming pad against the next expected one."""
    if c is not s.pad:
        return
    rising = c.mask & ~s.prev_mask & SAS_BITS_ALL
    s.prev_mask = c.mask
    if not rising:
        return
    if rising != s.derived.sequence[s.presses]:     # a wrong button, or two at once: the attempt is over
        _end(s, PAIR_WRONG)
        return
    s.presses += 1
    if s.presses == SAS_LEN:
        _finish(s)
    else:
        _send_status(s)


def on_mask(c: Ctrl) -> None:
    """A button change of pad c (called after every button change; returns at once when nothing is pairing)."""
    s = current
    if s is None or s.status in PAIR_FINAL:
        return
    if s.status == PAIR_WAITING:
        _waiting(s, c)
    else:
        _armed(s, c)


def reset() -> None:
    """Forget any session and the rate limit (tests, shutdown)."""
    global current, _last_new
    if current is not None:
        _cancel_timers(current)
    current, _last_new = None, float("-inf")
