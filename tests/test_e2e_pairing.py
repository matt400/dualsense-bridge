"""End to end over UDP: pairing from the window, confirmed on a pad - both sides switch to the new key and keep working on
protocol v3; a wrong press and a sender with a configured key change nothing; pairing again replaces the key.
    python3 tests/test_e2e_pairing.py receiver sender"""
import asyncio, os, stat, sys, threading
sys.path.insert(0, os.path.dirname(__file__))
TX = sys.argv[2]
from rxenv import *                              # noqa  (receiver: argv[1])
sys.path.insert(1, TX)
sys.path.insert(1, TX + "/../common")
import pairing as P
import rx_pairing as RP
from proto import CMD_POWER_OFF, VER3

# --- receiver without a key on a random port ---
N.send_peer = ORIG_SEND_PEER
N.send_repeat = ORIG_SEND_REPEAT
C.IN_PORT, C.KEY, C.KEY_FIXED = 0, b"", False
N.init()
port = N.in_sock.getsockname()[1]
threading.Thread(target=N.net_loop, daemon=True).start()
# --- sender without a key ---
import sender_config; sender_config.init(["127.0.0.1"])
from sender_config import C as TC
TC.PORT = port
TC.PAIR_FILE = os.path.join(TMP, "sender_paired.json")
TC.KEY, TC.KEY_FIXED = b"", False
import sender_net as net, sender_pairing as SP, sender_state as state, sender_streams as streams
from sender_ctrl import Ctrl
net.init()
net.handlers.pairing = SP.on_packet
SP.ARM_HOLD_S = 0.05
got = []
net.handlers.command = lambda i, cmd, arg: got.append((i, cmd))
sniffed = []
real_send = net.send_raw


def sniff(data):
    sniffed.append(data)
    real_send(data)


net.link.send_raw = sniff


async def wait(cond, what, timeout=3.0):
    for _ in range(int(timeout / 0.02)):
        if cond():
            return
        await asyncio.sleep(0.02)
    raise AssertionError(what)


async def press(c, bits):
    """Press and release buttons on pad c, as the pad stream reports them."""
    c.mask |= bits; SP.on_mask(c)
    await asyncio.sleep(0.02)
    c.mask &= ~bits; SP.on_mask(c)
    await asyncio.sleep(0.02)


async def arm(c):
    c.mask |= P.ARM_BITS; SP.on_mask(c)
    await wait(lambda: RP.status().phase == RP.ARMED, "armed after holding Create + Options")
    c.mask &= ~P.ARM_BITS; SP.on_mask(c)


async def pair(c):
    """Pair from the window and type the sequence it shows on pad c; return the sequence."""
    assert RP.start(), RP.refusal()
    await wait(lambda: RP.status().phase == RP.WAITING, "the window shows the sequence")
    await arm(c)
    seq = RP.status().sequence
    for bit in seq:
        await press(c, bit)
    return seq


async def main():
    loop = asyncio.get_running_loop()
    assert net.open_sock(loop)
    c = Ctrl(0, "aa:bb:cc:dd:ee:02", None, None, None)
    pulses = []
    c.local_pulse = pulses.append
    state.active[c.key] = c
    pinger = asyncio.create_task(net.pinger())
    hb = asyncio.create_task(streams.heartbeat())
    c.send_ident(); c.send_state(True)
    await wait(lambda: S.alive[0] and S.sender_online(), "unpaired: the pad works on v2")

    # 1. a wrong press: nothing changes
    assert RP.start()
    await wait(lambda: RP.status().phase == RP.WAITING, "sequence shown")
    await arm(c)
    wrong = next(b for b in P.SAS_BITS if b != RP.status().sequence[0])
    await press(c, wrong)
    await wait(lambda: RP.status().phase == RP.FAILED, "the sender ended the attempt")
    assert RP.status().code == P.PAIR_WRONG and TC.KEY == b"" and C.KEY == b"" and "fail" in pulses, (RP.status(), pulses)
    assert not os.path.exists(TC.PAIR_FILE)
    print("OK   a wrong press: the attempt ends on both sides, no key anywhere")

    # 2. the right sequence: both sides switch, the link keeps working on v3
    await pair(c)
    await wait(lambda: RP.status().phase == RP.DONE, "the receiver took the confirmed key")
    key = TC.KEY
    assert key and key == C.KEY and N.codec.key == key and net.link.codec.key == key, (key, C.KEY)
    assert P.load_key(TC.PAIR_FILE).encode() == key and P.load_key(C.PAIR_FILE).encode() == key
    assert stat.S_IMODE(os.stat(TC.PAIR_FILE).st_mode) == 0o600
    assert "pair_armed" in pulses and "pair_ok" in pulses, pulses
    print(f"OK   paired: the same key ({P.fingerprint(key.decode())}) in both files and both codecs, sender file 0600")
    await asyncio.sleep(0.6)                       # pings: the clocks for v3 tokens
    c.pad[0] = 77; c.send_state(True)
    await wait(lambda: S.states[0].lx == 77, "state on v3 after pairing")
    assert sniffed[-1][0] >> 4 == VER3
    N.send_cmd(0, CMD_POWER_OFF)
    await wait(lambda: got == [(0, CMD_POWER_OFF)], f"command on v3: {got}")
    assert not any(S.states[i].blocked for i in range(C.NUM_PADS))
    print("OK   after pairing: pad state and PC commands on protocol v3, the pads unblocked")

    # 3. pairing again (both sides already have a key): a new key replaces the old one
    await pair(c)
    await wait(lambda: RP.status().phase == RP.DONE, "re-paired")
    assert TC.KEY == C.KEY and TC.KEY != key
    c.pad[0] = 99; c.send_state(True)
    await wait(lambda: S.states[0].lx == 99, "state with the new key")
    print("OK   pairing again with keys already set: both switch to the new key")

    # 4. a key from the sender's configuration is never replaced
    TC.KEY_FIXED = True
    before = C.KEY
    assert RP.start()
    await wait(lambda: RP.status().phase == RP.FAILED, "refused")
    assert RP.status().code == P.PAIR_FIXED_KEY and C.KEY == before
    TC.KEY_FIXED = False
    print("OK   a sender with a configured key refuses, nothing changes")
    pinger.cancel(); hb.cancel()

asyncio.run(main())
S.stop.set()
# a flood of hellos with new sessions (spoofed): one exchange per NEW_SESSION_GAP_S, not one per packet
SP.reset()
pc = P.Party()
sessions = []
for _ in range(5):
    SP.on_packet(P.pack(P.OP_HELLO, 0, P.new_session(), P.new_nonce(), pc.public))
    sessions.append(SP.current.session if SP.current else None)
assert len({x for x in sessions if x}) == 1, sessions
SP.reset()
print("OK   a flood of hellos starts one session per NEW_SESSION_GAP_S (no busy loop on modular exponentiation)")
print("E2E PAIRING OK")
