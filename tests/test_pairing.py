"""Receiver: pairing (common/pairing.py + rx_pairing) - the exchange, the sequence, a man in the middle, refusals, a forged
confirmation, the key file, the pads blocked while pairing.
    python3 tests/test_pairing.py receiver"""
import os, stat, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import pairing as P
import rx_pairing as RP
from pairing import OP_HELLO, OP_REPLY, OP_REVEAL, OP_STATUS, PAIR_ARMED, PAIR_DONE, PAIR_FIXED_KEY, PAIR_WAITING, PAIR_WRONG

from chk import check, fails

# ---------- the crypto ----------
check(P.Q * 2 + 1 == P.P and P.P.bit_length() == 2048, "group 14: p = 2q + 1, 2048 bits")
a, b = P.Party(), P.Party()
check(a.shared(b.public) == b.shared(a.public) and len(a.public) == P.PUB_LEN, "both sides get the same secret")
for bad in (0, 1, P.P - 1, P.P, (1 << 2048) - 1):
    check(a.shared(bad.to_bytes(P.PUB_LEN, "big")) is None, f"an unusable public value is refused: {hex(bad)[:12]}...")
small_order = P.P - 1                                           # order 2: would force the secret to +-1
check(P.valid_public(small_order.to_bytes(P.PUB_LEN, "big")) is None, "an element outside the prime-order subgroup is refused")
sess, n1, n2 = P.new_session(), P.new_nonce(), P.new_nonce()
d1 = P.derive(a.shared(b.public), sess, n1, a.public, n2, b.public)
d2 = P.derive(b.shared(a.public), sess, n1, a.public, n2, b.public)
check(d1 == d2 and len(d1.key) == 43 and len(d1.sequence) == P.SAS_LEN and set(d1.sequence) <= set(P.SAS_BITS),
      f"the same key and sequence on both sides: {d1.sequence}")
# a man in the middle: PC <-> M1 and M2 <-> sender, two exchanges -> the PC shows one sequence, the sender expects another
pc, m1, m2, tx = P.Party(), P.Party(), P.Party(), P.Party()
seq_pc = P.derive(pc.shared(m1.public), sess, n1, pc.public, n2, m1.public).sequence
seq_tx = P.derive(tx.shared(m2.public), sess, n1, m2.public, n2, tx.public).sequence
check(seq_pc != seq_tx, "a man in the middle: the two sides derive different sequences")
spread = {P.derive(P.Party().shared(b.public), P.new_session(), n1, a.public, n2, b.public).sequence for _ in range(40)}
check(len(spread) > 35, f"sequences differ between sessions: {len(spread)} of 40")
check(P.confirmation_ok(d1.key, sess, P.confirmation(d1.key, sess)) and not P.confirmation_ok(d1.key, sess, bytes(16)),
      "confirmation HMAC: right accepted, forged refused")
commit = P.commitment(sess, n1, a.public)
check(P.commitment_ok(commit, sess, n1, a.public) and not P.commitment_ok(commit, sess, n2, a.public)
      and not P.commitment_ok(commit, sess, n1, b.public) and not P.commitment_ok(commit, P.new_session(), n1, a.public),
      "commitment: the revealed nonce + public value match, any other value does not")
pkt = P.pack(OP_HELLO, 7, sess, commit)
check(P.parse(pkt) == (OP_HELLO, (sess, commit)) and P.parse(pkt[:-1]) is None and P.parse(b"\x24" + pkt[1:]) is None,
      "pack / parse; a wrong length or version is not a pairing packet")
check(P.parse(P.pack(OP_REVEAL, 8, sess, n1, a.public)) == (OP_REVEAL, (sess, n1, a.public)), "pack / parse of the reveal")
from proto import T_PING
check(P.is_pairing(pkt) and not P.is_pairing(Codec().pack(T_PING, 255, 1)),
      "a protocol packet is not taken for a pairing one")

# ---------- the key file ----------
path = os.path.join(TMP, "k.json")
P.save_key(path, d1.key)
check(P.load_key(path) == d1.key and stat.S_IMODE(os.stat(path).st_mode) == 0o600, "saved 0600, loaded back")
with open(path, "w") as f:
    f.write('{"key": "short"}')
check(P.load_key(path) == "" and P.load_key("") == "" and P.load_key(os.path.join(TMP, "none.json")) == "",
      "a broken, missing or switched-off key file gives no key")

# ---------- rx_pairing: the window's half, with a sender simulated here ----------
sent = []
N.send_peer = lambda pkt: sent.append(pkt)
S.peer, S.last_pkt = ("127.0.0.1", 5005), time.monotonic()
C.KEY, C.KEY_FIXED = b"", False
N.codec = Codec()


def last(op):
    ops = [P.parse(p) for p in sent]
    found = [v for o, v in ops if o == op]
    return found[-1] if found else None


def answer(code=PAIR_WAITING, party=None):
    """Answer the window's hello as a sender would; return the session and what the sender derives from the reveal."""
    session, commit = last(OP_HELLO)
    check(last(OP_REVEAL) is None, "nothing of the PC's values goes out before the reply")
    party = party or P.Party()
    nonce = P.new_nonce()
    RP.on_packet(P.pack(OP_REPLY, 1, session, code, nonce, party.public))
    if code != PAIR_WAITING:
        return session, None
    _, pc_nonce, pc_public = last(OP_REVEAL)
    check(P.commitment_ok(commit, session, pc_nonce, pc_public), "the reveal (sent after the reply) opens the hello's commitment")
    return session, P.derive(party.shared(pc_public), session, pc_nonce, pc_public, nonce, party.public)


C.KEY_FIXED = True
check(RP.refusal() == "fixed" and not RP.start(), "a key from the configuration: pairing does not start")
C.KEY_FIXED, S.last_pkt = False, 0.0
check(RP.refusal() == "offline", "the sender offline: refused")
S.last_pkt = time.monotonic()

check(RP.start() and RP.status().phase == RP.HELLO and all(S.states[i].blocked for i in range(C.NUM_PADS)),
      "start: hello sent, every pad's game output blocked")
t0 = time.monotonic()
RP.tick(t0 + 0.6)
check(sum(P.parse(p)[0] == OP_HELLO for p in sent) == 2, "the hello is repeated until the reply")
session, d = answer()
check(RP.status().phase == RP.HELLO and not RP.status().sequence, "the reply alone: no sequence yet (the sender has no reveal)")
n_reveals = sum(P.parse(p)[0] == OP_REVEAL for p in sent)
RP.tick(time.monotonic() + 0.6)
check(sum(P.parse(p)[0] == OP_REVEAL for p in sent) == n_reveals + 1, "the reveal is repeated until a status arrives")
RP.on_packet(P.pack(OP_REPLY, 9, session, PAIR_WAITING, P.new_nonce(), P.Party().public))
RP.on_packet(P.pack(OP_STATUS, 2, session, PAIR_WAITING, 0, bytes(16)))
check(RP.status().phase == RP.WAITING and RP.status().sequence == d.sequence,
      "the sender acknowledges the reveal: the window shows the sequence (a second reply changed nothing)")
n_reveals = sum(P.parse(p)[0] == OP_REVEAL for p in sent)
RP.tick(time.monotonic() + 1.2)
check(sum(P.parse(p)[0] == OP_REVEAL for p in sent) == n_reveals, "no more reveal repeats after the acknowledgement")
RP.on_packet(P.pack(OP_STATUS, 2, session, PAIR_ARMED, 2, bytes(16)))
check(RP.status().phase == RP.ARMED and RP.status().presses == 2, "progress from the sender")
RP.on_packet(P.pack(OP_STATUS, 3, session, PAIR_DONE, 6, bytes(16)))
check(RP.active() and C.KEY == b"", "PAIR_DONE without the right HMAC is ignored (a forgery)")
RP.on_packet(P.pack(OP_STATUS, 4, P.new_session(), PAIR_DONE, 6, P.confirmation(d.key, session)))
check(RP.active(), "a status of another session is ignored")
RP.on_packet(P.pack(OP_STATUS, 5, session, PAIR_DONE, 6, P.confirmation(d.key, session)))
st = RP.status()
check(st.phase == RP.DONE and d.key.encode() == C.KEY and N.codec.key == C.KEY and P.load_key(C.PAIR_FILE) == d.key,
      "confirmed: the key saved and the codec switched")
check(not any(S.states[i].blocked for i in range(C.NUM_PADS)), "the pads go back to the game")

# a wrong press on the sender, a refusal, a cancel, no reply
sent.clear()
before = C.KEY
RP.start(); session, d = answer()
RP.on_packet(P.pack(OP_STATUS, 2, session, PAIR_WAITING, 0, bytes(16)))
RP.on_packet(P.pack(OP_STATUS, 2, session, PAIR_WRONG, 1, bytes(16)))
check(RP.status().phase == RP.FAILED and RP.status().code == PAIR_WRONG and before == C.KEY and N.codec.key == before,
      "a wrong press: failed, the key unchanged")
sent.clear(); RP.start(); answer(PAIR_FIXED_KEY)
check(RP.status().code == PAIR_FIXED_KEY and not RP.active(), "the sender has a configured key: refused")
sent.clear(); RP.start(); RP.cancel()
check(P.parse(sent[-1])[0] == P.OP_CANCEL and RP.status().phase == RP.IDLE and not S.states[0].blocked,
      "cancel: the sender is told, the pads unblocked")
sent.clear(); RP.start(); RP.tick(time.monotonic() + RP.HELLO_GIVE_UP_S + 1)
check(RP.status().code == RP.NO_REPLY and not S.states[0].blocked, "no reply: an old sender, given up")
sent.clear(); RP.start(); answer(); RP.tick(time.monotonic() + RP.HELLO_GIVE_UP_S + 1)
check(RP.status().code == RP.NO_REPLY and not S.states[0].blocked, "a reply but no answer to the reveal: given up")
# the Test view's own block survives a pairing
S.set_blocked(1, True)
RP.start(); RP.cancel()
check(S.states[1].blocked and not S.states[0].blocked, "pairing unblocks only the slots it blocked")
S.set_blocked(1, False)
RP.reset()

# ---------- labels for the connected pads ----------
from proto import PK_DS4, PK_OTHER, PK_XBOX
alive0 = list(S.alive)
S.alive[:] = [False] * len(S.alive)
check(RP.pad_layouts() == (RP.DUALSENSE,), "no pad connected: DualSense labels")
S.alive[0], S.alive[1] = True, True
S.pad_kind[0], S.pad_kind[1] = (PK_XBOX, 0), (PK_OTHER, 0)
S.pad_vendor[1] = RP.NINTENDO_VENDOR
check(RP.pad_layouts() == (RP.XBOX, RP.NINTENDO), f"an Xbox and a Switch Pro: {RP.pad_layouts()}")
cross, triangle = P.SAS_BITS[0], P.SAS_BITS[2]
check(RP.seq_label(RP.XBOX, cross) == "A" and RP.seq_label(RP.NINTENDO, cross) == "B" and RP.seq_label(RP.XBOX, triangle) == "Y",
      "cross = A on Xbox, B on Switch; triangle = Y on Xbox")
S.pad_vendor[1] = 0
check(RP.pad_layouts() == (RP.XBOX, RP.GENERIC) and RP.seq_label(RP.GENERIC, cross) == "↓", "an unknown pad: directions")
S.pad_kind[0], S.pad_kind[1] = (PK_DS4, 0), None
check(RP.pad_layouts() == (RP.DUALSENSE, RP.DS4) and RP.seq_label(RP.DS4, cross) == "", "PlayStation pads: icons, no labels")
S.alive[:], S.pad_kind[:], S.pad_vendor[:] = alive0, [None] * len(S.pad_kind), [0] * len(S.pad_vendor)

# ---------- the main window's pairing bar ----------
C.KEY, C.KEY_FIXED, N.codec = b"", False, Codec()
check(RP.notice() == RP.NEEDED, "no key: the bar says pairing is needed")
C.KEY = b"k"
N.codec = Codec(b"k")
check(RP.notice() is None, "paired, keys agree: no bar")
N.codec.mismatch_t = S.last_pkt = time.monotonic()
check(RP.notice() is None, "a rejected packet while valid ones still arrive: no bar (a forged one costs nothing)")
S.last_pkt = 0.0
check(RP.notice() == RP.MISMATCH, "rejected packets and no valid one: the bar says pair again")
check(RP.notice(time.monotonic() + RP.MISMATCH_RECENT_S + 1) is None, "an old mismatch is forgotten")
C.KEY_FIXED = True
check(RP.notice() is None, "a key from the configuration: no bar (pairing cannot change it)")
C.KEY, C.KEY_FIXED, N.codec, S.last_pkt = b"", False, Codec(), time.monotonic()
RP.start()
check(RP.notice() is None, "while pairing runs: no bar")
RP.reset()

if fails:
    sys.exit(1)
print("PAIRING OK")
