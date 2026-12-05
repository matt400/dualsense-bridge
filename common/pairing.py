"""Pairing the sender with the receiver: a shared HMAC key agreed over the network and confirmed with the pad.

Neither side has to type a key. The window starts pairing; both sides run a Diffie-Hellman exchange (RFC 3526 group 14,
2048-bit MODP: plain ``pow``, no extra package) and derive from it, with HKDF-SHA256 over the whole transcript, the key and a
short button sequence (SAS, "short authentication string"). The window shows the sequence; the user holds Create + Options
on a pad (the arming gesture: rare in a game, so a stray HELLO cannot turn normal play into guesses), then presses the
sequence. The sender compares the presses with the sequence it derived itself and saves the key only when they match.

Why it is safe without a key: someone on the network who answers in place of one side (a man in the middle) runs two
exchanges, one with each side, and the sequence the window shows comes from one of them, the sequence the sender expects
from the other. He wins only if the two happen to be equal. The order of the messages makes sure he cannot steer that: the
PC first sends only a hash (commitment) of its nonce and public value, and reveals them after the sender has answered.
Without it the man in the middle, answering the PC last, could try nonces offline until the window showed the very
sequence the real sender expects (~46 656 cheap hashes: well under a second). With it, each of his values is fixed before he
learns what the other side contributes, so each exchange gives an independent random sequence: one chance in 46 656 (6
presses of 6 buttons) per exchange. The sender completes at most MAX_REVEALS exchanges per REVEAL_WINDOW_S, which caps
how many he can try against one sequence on the screen, and the first wrong press ends the attempt. A passive listener sees
only the public values. The sender confirms with an HMAC made with the new key, which nobody without the key can forge, so
a receiver never switches to a key the sender does not have.

Pairing packets are not protocol v2 / v3 packets: version PAIR_VER in the header, no HMAC, parsed here and never by
``proto.Codec`` (a side with a key must still be able to pair again). The header is ``proto.HDR`` (version << 4 | op,
idx = NO_PAD, sequence number); the bodies:

  hello  (op 1) "8s32s"        PC -> sender: session id, commitment(session, PC nonce, PC public value). Sent until the reply.
  reply  (op 2) "8sB16s256s"   sender -> PC: session id, PAIR_* status (PAIR_WAITING = accepted), sender nonce, public value.
  reveal (op 5) "8s16s256s"    PC -> sender, only after the reply: the PC nonce and public value the hello committed to.
                               Sent until a status arrives; the sender checks them against the commitment, then derives.
  status (op 3) "8sBB16s"      sender -> PC: session id, PAIR_* status, presses so far, confirmation (PAIR_DONE: the HMAC of
                               b"pair-done" + session with the new key; zeros otherwise). Sent for an accepted reveal
                               (PAIR_WAITING) and on every change; PAIR_DONE is repeated for a few seconds, the receiver
                               switches when it arrives.
  cancel (op 4) "8s"           PC -> sender: the window closed the pairing.

  load_key() / save_key()   the paired key file (paired.json, 0600) - used only when no key is configured; on Windows the
                  receiver stores it through rx_keyfile (DPAPI + a file only administrators can read)
  commitment()    the hash the hello carries (checked by the sender when the reveal arrives)
  derive()        the key text and the button sequence from the DH secret and the transcript
  Party           one side of the exchange: private exponent, public value, shared secret
  pack_* / parse  the packets above
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import struct
import time
from dataclasses import dataclass
from typing import Any, Final, TypeGuard

from fileio import read_json_object, write_json
from proto import HDR, HEADER_LEN, NO_PAD, SEQ_MASK, VER_SHIFT, WIRE_TYPE_MASK

PAIR_VER: Final = 4                                     # header version of pairing packets (protocol packets are 2 / 3)
OP_HELLO, OP_REPLY, OP_STATUS, OP_CANCEL, OP_REVEAL = 1, 2, 3, 4, 5

# PAIR_* status (reply / status packets)
PAIR_WAITING: Final = 0        # accepted: waiting for Create + Options held on a pad
PAIR_ARMED: Final = 1          # armed: waiting for the sequence (the count of presses so far travels along)
PAIR_DONE: Final = 2           # the sequence matched, the key is saved and in use (the confirmation HMAC travels along)
PAIR_WRONG: Final = 3          # a wrong press: the attempt is over
PAIR_TIMEOUT: Final = 4        # nothing finished within PAIR_TIMEOUT_S
PAIR_FIXED_KEY: Final = 5      # the sender has a key from its configuration (sender.toml / --key / PADKEY): it is not replaced
PAIR_SAVE_FAILED: Final = 6    # the key could not be written to the sender's file
PAIR_CANCELLED: Final = 7      # the window cancelled
PAIR_DISABLED: Final = 8       # pairing is switched off on the sender (pair_file = "")
PAIR_BUSY: Final = 9           # MAX_REVEALS exchanges within REVEAL_WINDOW_S already: try again in a moment
PAIR_FINAL: Final = frozenset({PAIR_DONE, PAIR_WRONG, PAIR_TIMEOUT, PAIR_FIXED_KEY, PAIR_SAVE_FAILED, PAIR_CANCELLED,
                               PAIR_DISABLED, PAIR_BUSY})

PAIR_TIMEOUT_S: Final = 120.0  # a session lasts this long after the hello
# The sender completes at most MAX_REVEALS exchanges (each one a fresh random sequence) per REVEAL_WINDOW_S. A man in the
# middle fixes the sequence on the screen with one exchange and then needs the sender's to match it: with this cap he gets
# at most MAX_REVEALS chances in 46 656 for each pairing on the screen, while the user can still retry a failed attempt.
MAX_REVEALS: Final = 3
REVEAL_WINDOW_S: Final = PAIR_TIMEOUT_S
ARM_HOLD_S: Final = 1.5        # Create + Options held this long arms the sequence
SAS_LEN: Final = 6
# the sequence's buttons: bits of the state packet's button mask (proto.PAD_KEYS) - cross, circle, triangle, square, L1, R1
SAS_BITS: Final = (1 << 0, 1 << 1, 1 << 2, 1 << 3, 1 << 4, 1 << 5)
SAS_BITS_ALL: Final = sum(SAS_BITS)
ARM_BITS: Final = (1 << 6) | (1 << 7)                   # Create + Options

# What the sequence buttons and the arming pair are called on each kind of pad. The sender translates every pad to the
# DualSense layout by position (bottom = cross, right = circle, top = triangle, left = square; sender_padtype), so on an Xbox
# pad cross is A, and on a Switch Pro (hid-nintendo maps by position too: A right, B bottom) it is B. An unknown pad gets
# the direction. Labels in SAS_BITS order; PlayStation pads need none (the window shows their icons).
DUALSENSE, DS4, XBOX, NINTENDO, GENERIC = "dualsense", "ds4", "xbox", "nintendo", "generic"
SEQ_LABELS: Final[dict[str, tuple[str, ...]]] = {
    XBOX: ("A", "B", "Y", "X", "LB", "RB"),
    NINTENDO: ("B", "A", "X", "Y", "L", "R"),
    GENERIC: ("↓", "→", "↑", "←", "L1", "R1"),
}
ARM_LABELS: Final[dict[str, str]] = {DUALSENSE: "Create + Options", DS4: "Share + Options", XBOX: "View + Menu",
                                     NINTENDO: "Minus + Plus", GENERIC: "Select + Start"}

SESSION_LEN, NONCE_LEN, CONFIRM_LEN, COMMIT_LEN = 8, 16, 16, 32
# RFC 3526 group 14: a 2048-bit safe prime p (q = (p - 1) / 2 is prime as well), generator 2
P: Final = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497CEA956AE515D2261898FA0510"
    "15728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)
Q: Final = (P - 1) // 2
G: Final = 2
PUB_LEN: Final = 256
EXP_BITS: Final = 256          # private exponent: 256 bits give the group's ~112-bit strength and keep pow() fast on a phone

BODY: Final[dict[int, struct.Struct]] = {
    OP_HELLO: struct.Struct(f"!{SESSION_LEN}s{COMMIT_LEN}s"),
    OP_REPLY: struct.Struct(f"!{SESSION_LEN}sB{NONCE_LEN}s{PUB_LEN}s"),
    OP_STATUS: struct.Struct(f"!{SESSION_LEN}sBB{CONFIRM_LEN}s"),
    OP_CANCEL: struct.Struct(f"!{SESSION_LEN}s"),
    OP_REVEAL: struct.Struct(f"!{SESSION_LEN}s{NONCE_LEN}s{PUB_LEN}s"),
}


def is_pairing(packet: bytes) -> bool:
    """Tell whether a datagram is a pairing packet (one byte check: safe on the receive hot path)."""
    return len(packet) >= HEADER_LEN and packet[0] >> VER_SHIFT == PAIR_VER


def pack(op: int, seq: int, *vals: bytes | int) -> bytes:
    """Build a pairing packet: the protocol header with version PAIR_VER and the op's body."""
    return HDR.pack(PAIR_VER << VER_SHIFT | op, NO_PAD, seq & SEQ_MASK) + BODY[op].pack(*vals)


def parse(packet: bytes) -> tuple[int, tuple[Any, ...]] | None:
    """Return ``(op, body fields)`` of a pairing packet, or None for anything else (wrong version, op or length)."""
    if not is_pairing(packet):
        return None
    op = packet[0] & WIRE_TYPE_MASK
    body = BODY.get(op)
    if body is None or len(packet) != HEADER_LEN + body.size:
        return None
    return op, body.unpack_from(packet, HEADER_LEN)


def new_session() -> bytes:
    """Return a random session id."""
    return secrets.token_bytes(SESSION_LEN)


def new_nonce() -> bytes:
    """Return a random nonce for the transcript."""
    return secrets.token_bytes(NONCE_LEN)


def valid_public(raw: bytes) -> int | None:
    """Return the other side's public value as an int, or None when it is unusable.

    It must lie in 2 .. p - 2 and in the prime-order subgroup (y^q = 1): 0, 1, p - 1 or an element of the order-2 subgroup
    would force a known shared secret.
    """
    y = int.from_bytes(raw, "big")
    if not G <= y <= P - G or pow(y, Q, P) != 1:      # 2 .. p - 2 (G is 2)
        return None
    return y


class Party:
    """One side of the Diffie-Hellman exchange.

    Attributes:
        public: Our public value g^x mod p, PUB_LEN bytes big-endian.
    """

    def __init__(self) -> None:
        """Pick a random private exponent and compute the public value."""
        self._x = secrets.randbits(EXP_BITS) | (1 << (EXP_BITS - 1))
        self.public = pow(G, self._x, P).to_bytes(PUB_LEN, "big")

    def shared(self, other_public: bytes) -> bytes | None:
        """Return the shared secret (PUB_LEN bytes) with the other side's public value, or None when that value is invalid."""
        y = valid_public(other_public)
        if y is None:
            return None
        return pow(y, self._x, P).to_bytes(PUB_LEN, "big")


def commitment(session: bytes, nonce: bytes, public: bytes) -> bytes:
    """Return the PC's commitment to its nonce and public value (SHA-256 with a domain label; sent in the hello).

    The PC's whole contribution is under the hash, so whoever answers the hello cannot see it, and the PC cannot change it
    after seeing the answer.
    """
    return hashlib.sha256(b"controller-udp-bridge pairing commit v2" + session + nonce + public).digest()


def commitment_ok(commit: bytes, session: bytes, nonce: bytes, public: bytes) -> bool:
    """Check a reveal against the hello's commitment in constant time."""
    return hmac.compare_digest(commitment(session, nonce, public), commit)


def _hkdf(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    """HKDF-SHA256 (RFC 5869): extract with ``salt``, expand with ``info`` to ``length`` bytes."""
    prk = hmac.digest(salt, ikm, "sha256")
    out, block, counter = b"", b"", 1
    while len(out) < length:
        block = hmac.digest(prk, block + info + bytes([counter]), "sha256")
        out += block
        counter += 1
    return out[:length]


@dataclass(frozen=True, slots=True)
class Derived:
    """What both sides derive from one exchange.

    Attributes:
        key: The new HMAC key as text (the same form as ``key = ...`` in the configuration).
        sequence: The button sequence: SAS_LEN bits of SAS_BITS, in the order to press them.
    """

    key: str
    sequence: tuple[int, ...]


def derive(secret: bytes, session: bytes, pc_nonce: bytes, pc_public: bytes, tx_nonce: bytes, tx_public: bytes) -> Derived:
    """Derive the key and the button sequence from the shared secret and the whole transcript.

    Both public values are in ``info``, so a man in the middle (two different exchanges) gives the two sides different
    sequences even if he could somehow make the secrets collide.
    """
    info = b"controller-udp-bridge pairing v2" + session + pc_public + tx_public
    out = _hkdf(secret, pc_nonce + tx_nonce, info, 32 + 8)
    key = base64.urlsafe_b64encode(out[:32]).rstrip(b"=").decode("ascii")
    n = int.from_bytes(out[32:], "big")
    sequence = []
    for _ in range(SAS_LEN):
        n, digit = divmod(n, len(SAS_BITS))
        sequence.append(SAS_BITS[digit])
    return Derived(key, tuple(sequence))


def confirmation(key: str, session: bytes) -> bytes:
    """Return the sender's proof that it saved ``key``: HMAC-SHA256 of b"pair-done" + session, truncated to CONFIRM_LEN."""
    return hmac.digest(key.encode(), b"pair-done" + session, "sha256")[:CONFIRM_LEN]


def confirmation_ok(key: str, session: bytes, mac: bytes) -> bool:
    """Check the sender's confirmation in constant time."""
    return hmac.compare_digest(confirmation(key, session), mac)


def fingerprint(key: str) -> str:
    """Return a short, non-secret label of a key (shown in the window and the log to tell keys apart)."""
    return hashlib.sha256(b"fingerprint" + key.encode()).hexdigest()[:8]


_KEY_RE: Final = re.compile(r"[A-Za-z0-9_-]{43}")      # 32 bytes in URL-safe base64 without padding (derive)
KEY_FILE_MODE: Final = 0o600


def valid_key(key: object) -> TypeGuard[str]:
    """Tell whether a value read from a key file is a key that derive() could have made."""
    return isinstance(key, str) and _KEY_RE.fullmatch(key) is not None


def load_key(path: str) -> str:
    """Return the paired key from ``path``, or "" when there is no file, pairing is off (path "") or the file is unusable."""
    if not path:
        return ""
    try:
        key = read_json_object(path).get("key")
    except FileNotFoundError:
        return ""
    except (OSError, ValueError) as e:
        print(f"Paired key {path} unreadable ({e}) - running without it; pair again from the receiver window")
        return ""
    if not valid_key(key):
        print(f"Paired key {path} has no valid key - running without it; pair again from the receiver window")
        return ""
    return key


def save_key(path: str, key: str) -> None:
    """Store the paired key in ``path`` atomically; a new file is readable by its owner only (POSIX 0600).

    Raises:
        OSError: The file could not be written.
    """
    write_json(path, {"key": key, "paired": int(time.time())}, indent=2, new_mode=KEY_FILE_MODE)
