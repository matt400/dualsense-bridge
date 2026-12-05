"""Receiver: pairing with the sender - the window's half of common/pairing.py (no Qt).

  start()          a new session: our Diffie-Hellman half, a hello carrying only the commitment to it (repeated by tick()
                   until the reply), the pads' game output blocked (the sequence is pressed on a pad and must not reach a
                   game or the TV-mode navigation)
  on_packet()      a pairing packet from the sender (rx_net hands it over before the codec): the reply gives the sequence to
                   show and sends the reveal (our nonce + public value, only now); a status moves the progress (any status
                   acknowledges the reveal); PAIR_DONE with a valid confirmation HMAC -> the key is saved to pair_file and
                   the codec switches to it
  tick()           the network thread's 0.1 s check: hello / reveal repeats, giving up without an answer, the session timeout
  cancel()         the window cancels (also when the settings window closes)
  status()         a snapshot for the window
  refusal()        why pairing cannot start now (a key from the configuration, pairing off, the sender offline), or None
  notice()         what the main window's pairing bar says: pairing needed (no key), keys differ, or nothing
  pad_layouts()    the kinds of the connected pads, for the labels next to the sequence: the sender translates every pad to
                   the DualSense layout by position (bottom = cross, right = circle, top = triangle, left = square), so an
                   Xbox pad's cross is A and a Switch Pro's is B (hid-nintendo maps by position too: A right, B bottom)

Nothing is trusted before the confirmation: a reply or status from someone else at most shows a sequence the sender does
not expect (the first press fails) or a wrong count; only the sender that holds the new key can produce PAIR_DONE's HMAC.
The reveal goes out only after the first reply, never before: that order is what keeps whoever answered from choosing his
values to match ours (common/pairing.py).
"""
from __future__ import annotations

import itertools
import threading
import time
from dataclasses import dataclass, field
from typing import Final

import pairing
import rx_keyfile
import rx_state as S
from pairing import (OP_CANCEL, OP_HELLO, OP_REPLY, OP_REVEAL, OP_STATUS, PAIR_ARMED, PAIR_DONE, PAIR_FINAL, PAIR_TIMEOUT_S,
                     PAIR_WAITING, SAS_BITS)
from proto import PK_DS4, PK_OTHER, PK_XBOX
from rx_config import C

HELLO_EVERY_S: Final = 0.5          # hello repeats until the reply, the reveal until the first status
HELLO_GIVE_UP_S: Final = 6.0        # no reply (or no status after the reveal) this long: the sender is gone or too old
SLACK_S: Final = 5.0                # the window waits this much past the sender's own session timeout

# phases of a session (status().phase)
IDLE, HELLO, WAITING, ARMED, DONE, FAILED = "idle", "hello", "waiting", "armed", "done", "failed"
NO_REPLY: Final = -1                # status().code when the sender never answered


@dataclass(frozen=True, slots=True)
class Status:
    """What the window shows.

    Attributes:
        phase: IDLE / HELLO / WAITING / ARMED / DONE / FAILED.
        sequence: The buttons to press (bits of SAS_BITS) once known, else empty.
        presses: How many of them the sender has counted.
        code: The PAIR_* status of a failure (NO_REPLY when the sender never answered), PAIR_DONE when done.
        fingerprint: A short label of the new key (done).
        error: A failure to save the key here (done on the sender, not here).
    """

    phase: str = IDLE
    sequence: tuple[int, ...] = ()
    presses: int = 0
    code: int = 0
    fingerprint: str = ""
    error: str = ""


@dataclass(slots=True)
class _Session:
    """One pairing attempt of the window."""

    session: bytes
    nonce: bytes
    party: pairing.Party
    started: float
    next_hello: float                                       # the next hello, or after the reply the next reveal
    derived: pairing.Derived | None = None
    replied: float = 0.0                                    # when the reply came (0 = not yet)
    state: Status = field(default_factory=Status)
    blocked: list[int] = field(default_factory=list)       # the slots this session blocked (and must unblock)


_lock = threading.Lock()
_cur: _Session | None = None
_last = Status()
_seq = itertools.count()


def _send(packet: bytes) -> None:
    """Send a pairing packet to the sender (imported lazily: rx_net imports this module)."""
    import rx_net
    rx_net.send_peer(packet)


def refusal() -> str | None:
    """Why pairing cannot start now: "fixed" (a key from the configuration), "disabled" (pair_file = ""), "offline", or None."""
    if C.KEY_FIXED:
        return "fixed"
    if not C.PAIR_FILE:
        return "disabled"
    if S.peer is None or not S.sender_online(time.monotonic()):
        return "offline"
    return None


# pad layouts (pad_layouts): which labels the window shows; the tables are in common/pairing.py (the sender's tests check them
# against its translation plans)
DUALSENSE, DS4, XBOX, NINTENDO, GENERIC = pairing.DUALSENSE, pairing.DS4, pairing.XBOX, pairing.NINTENDO, pairing.GENERIC
LAYOUT_ORDER: Final = (DUALSENSE, DS4, XBOX, NINTENDO, GENERIC)
NINTENDO_VENDOR: Final = 0x057E
ARM_LABELS: Final = pairing.ARM_LABELS


def _layout(i: int) -> str:
    """The layout of the pad in slot i (from its padkind packet; none yet = a DualSense)."""
    kind = S.pad_kind[i] if i < len(S.pad_kind) else None
    family = kind[0] if kind else None
    if family == PK_DS4:
        return DS4
    if family == PK_XBOX:
        return XBOX
    if family == PK_OTHER:
        vendor = S.pad_vendor[i] if i < len(S.pad_vendor) else 0
        return NINTENDO if vendor == NINTENDO_VENDOR else GENERIC
    return DUALSENSE


def pad_layouts() -> tuple[str, ...]:
    """The layouts of the connected pads in LAYOUT_ORDER (a DualSense when none is connected)."""
    found = {_layout(i) for i in range(len(S.alive)) if S.alive[i]}
    return tuple(k for k in LAYOUT_ORDER if k in found) or (DUALSENSE,)


def seq_label(layout: str, bit: int) -> str:
    """The label of a sequence button on a pad of this layout ("" for a PlayStation pad: its icon says it)."""
    labels = pairing.SEQ_LABELS.get(layout)
    return labels[SAS_BITS.index(bit)] if labels else ""


MISMATCH_RECENT_S: Final = 5.0      # the codec rejected a packet for a different key this recently -> "pair again"
NEEDED, MISMATCH = "needed", "mismatch"


def notice(now: float | None = None) -> str | None:
    """What the main window's pairing bar should say, or None to hide it.

    NEEDED: no key at all - the receiver runs fail-closed, pairing fixes it. MISMATCH: the sender signs with another key
    (or has none while we do) - the pads do nothing until the two sides pair again. Shown only while no valid packet
    arrives (the sender looks offline): a rejected packet costs nothing to spoof, and a lone forged one must not make the
    window ask for pairing while the real sender works. Nothing while a pairing runs (the settings window shows it), nor
    when the key comes from the configuration (pairing cannot change it; the event log already reports a mismatch) or
    pairing is switched off.
    """
    if C.KEY_FIXED or not C.PAIR_FILE or active():
        return None
    if not C.KEY:
        return NEEDED
    import rx_net
    now = time.monotonic() if now is None else now
    if S.sender_online(now):
        return None
    return MISMATCH if now - rx_net.codec.mismatch_t < MISMATCH_RECENT_S else None


def active() -> bool:
    """True while a session waits for the sender or the pad (the pads' output is blocked)."""
    s = _cur
    return s is not None and s.state.phase in (HELLO, WAITING, ARMED)


def status() -> Status:
    """The current session's state, or the outcome of the last one."""
    s = _cur
    return s.state if s is not None else _last


def _block(s: _Session) -> None:
    """Make every live slot's game output neutral (S.set_blocked), remembering which ones this session blocked."""
    for i in range(len(S.states)):
        if S.set_blocked(i, True):
            s.blocked.append(i)


def _unblock(s: _Session) -> None:
    """Give the slots this session blocked back to the game."""
    for i in s.blocked:
        S.set_blocked(i, False)
    s.blocked.clear()


def start(now: float | None = None) -> bool:
    """Start a new session (a running one is cancelled first); False when refusal() says no."""
    global _cur
    if refusal() is not None:
        return False
    cancel()
    now = time.monotonic() if now is None else now
    s = _Session(pairing.new_session(), pairing.new_nonce(), pairing.Party(), now, now, state=Status(HELLO))
    with _lock:
        _cur = s
    _block(s)
    _hello(s, now)
    print("Pairing: hello sent to the sender")
    return True


def _hello(s: _Session, now: float) -> None:
    """Send (or repeat) the hello: only the commitment to our nonce and public value."""
    s.next_hello = now + HELLO_EVERY_S
    _send(pairing.pack(OP_HELLO, next(_seq), s.session, pairing.commitment(s.session, s.nonce, s.party.public)))


def _reveal(s: _Session, now: float) -> None:
    """Send (or repeat) the reveal: our nonce and public value, after the reply fixed the sender's."""
    s.next_hello = now + HELLO_EVERY_S
    _send(pairing.pack(OP_REVEAL, next(_seq), s.session, s.nonce, s.party.public))


def _finish(s: _Session, state: Status) -> None:
    """End a session (caller holds the lock): store the outcome, unblock the pads."""
    global _cur, _last
    s.state = _last = state
    _unblock(s)
    if _cur is s:
        _cur = None


def cancel() -> None:
    """Cancel the running session, if any, and tell the sender."""
    with _lock:
        s = _cur
        if s is None or s.state.phase not in (HELLO, WAITING, ARMED):
            return
        _finish(s, Status(IDLE))
    _send(pairing.pack(OP_CANCEL, next(_seq), s.session))
    print("Pairing cancelled in the window")


def tick(now: float) -> None:
    """The network thread's periodic check: repeat the hello, give up without a reply, end an expired session."""
    with _lock:
        s = _cur
        if s is None:
            return
        phase = s.state.phase
        revealing = s.derived is not None                   # HELLO after the reply: the reveal waits for its status
        since = s.replied if revealing else s.started
        if phase == HELLO and now - since > HELLO_GIVE_UP_S:
            _finish(s, Status(FAILED, code=NO_REPLY))
            return
        if phase in (WAITING, ARMED) and now - s.started > PAIR_TIMEOUT_S + SLACK_S:
            _finish(s, Status(FAILED, s.state.sequence, s.state.presses, pairing.PAIR_TIMEOUT))
            return
        repeat = phase == HELLO and now >= s.next_hello
    if repeat:
        (_reveal if revealing else _hello)(s, now)


def _on_reply(s: _Session, code: int, tx_nonce: bytes, tx_public: bytes) -> None:
    """The sender's reply (caller holds the lock): a refusal ends the session, an acceptance gives the sequence.

    The first acceptance wins: from then on our values are revealed, and a later reply (from anyone) changes nothing. The
    sequence is shown only when the sender acknowledges the reveal (_on_status): before that it could not arm yet.
    """
    if s.state.phase != HELLO or s.derived is not None:
        return                                   # a repeated reply (our hello was repeated), or anyone's after the first
    if code != PAIR_WAITING:
        _finish(s, Status(FAILED, code=code))
        return
    secret = s.party.shared(tx_public)
    if secret is None:
        return                                   # not a usable public value: not our sender
    s.derived = pairing.derive(secret, s.session, s.nonce, s.party.public, tx_nonce, tx_public)
    s.replied = time.monotonic()
    _reveal(s, s.replied)


def _on_status(s: _Session, code: int, presses: int, confirm: bytes) -> None:
    """A status from the sender (caller holds the lock): progress, a failure, or the confirmed key."""
    d = s.derived
    if d is None:
        return                                       # a status before our reveal cannot be from a sender that has it
    if code == PAIR_DONE:
        if pairing.confirmation_ok(d.key, s.session, confirm):
            _adopt(s, d.key)
        return                                   # without a valid HMAC it is not from the sender that has the key
    if code in PAIR_FINAL:
        _finish(s, Status(FAILED, d.sequence, presses, code))
    elif code == PAIR_ARMED:
        s.state = Status(ARMED, d.sequence, min(presses, len(d.sequence)))
    elif code == PAIR_WAITING and s.state.phase == HELLO:
        s.state = Status(WAITING, d.sequence)    # the sender has our reveal: now the sequence can be pressed


def _adopt(s: _Session, key: str) -> None:
    """The sender confirmed the key (caller holds the lock): save it, switch the codec, end the session."""
    import rx_net
    error = ""
    try:
        rx_keyfile.save(C.PAIR_FILE, key)
    except OSError as e:
        error = str(e)
        print(f"Pairing: cannot save the key to {C.PAIR_FILE}: {e} - it works until the receiver restarts")
    was_keyless = not C.KEY
    C.KEY = key.encode()
    rx_net.codec.key = C.KEY
    fp = pairing.fingerprint(key)
    print(f"Pairing done: new HMAC key {fp}" + (f" saved to {C.PAIR_FILE}" if not error else ""))
    if was_keyless:
        import rx_master
        rx_master.mouse_follows_master(force=True)     # the touchpad mouse was off without a key: mouse_pads / the master get it now
    _finish(s, Status(DONE, s.state.sequence, len(s.state.sequence), PAIR_DONE, fp, error))


def on_packet(data: bytes) -> None:
    """Handle a pairing packet from the sender (reply or status of the running session; anything else is dropped)."""
    p = pairing.parse(data)
    if p is None:
        return
    op, vals = p
    with _lock:
        s = _cur
        if s is None or vals[0] != s.session:
            return
        if op == OP_REPLY:
            _on_reply(s, vals[1], vals[2], vals[3])
        elif op == OP_STATUS:
            _on_status(s, vals[1], vals[2], vals[3])


def reset() -> None:
    """Forget everything (tests)."""
    global _cur, _last
    with _lock:
        if _cur is not None:
            _unblock(_cur)
        _cur, _last = None, Status()
