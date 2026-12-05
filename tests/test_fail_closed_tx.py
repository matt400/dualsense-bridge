"""Sender, fail-closed without an HMAC key: only NO_KEY_CMDS / NO_KEY_BT_OPS from the network run; the rest is refused
(btcmd answered with BTR_NO_KEY, Wake-on-LAN settings ignored). With a key everything runs as before."""
import os, sys
sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
sys.path.insert(0, os.path.dirname(__file__))
from chk import check, fails
import socket
from fakenet import PacketSock
import sender_config; sender_config.init(["127.0.0.1"])
import sender_net as net
from proto import (BT_ADAPTER, BT_CONNECT, BT_DISCONNECT, BT_LIST, BT_PAIR, BT_POWER, BT_REMOVE, BT_SCAN_START, BT_SCAN_STOP,
                   BTR_NO_KEY, CMD_GYRO_CAL, CMD_POWER_OFF, CMD_RAW_STICKS, CMD_UPDATE, NO_KEY_BT_OPS, NO_KEY_CMDS, SCFG_WOL, T_BTCMD,
                   T_CMD, T_SCFG, Codec, SeqFilter)

MAC = b"\xaa\xbb\xcc\xdd\xee\xff"
cmds, bts, refused, scfgs = [], [], [], []
net.handlers.scfg = lambda *values: scfgs.append(values)
net.handlers.command = lambda idx, cmd, arg: cmds.append(cmd)
net.handlers.bt = lambda op, arg, mac: bts.append(op)
net.handlers.bt_refused = lambda op, mac: refused.append((op, mac))


def deliver(pc, sender_codec, packets):
    """Hand the packets to the sender's receive path (a fresh number filter) and return what reached the handlers."""
    net.link.codec, net.link.fb_filter = sender_codec, SeqFilter(1.0)
    for lst in (cmds, bts, refused, scfgs):
        lst.clear()
    net.link.sock = PacketSock([pc.pack(*p) for p in packets])
    net.on_readable()
    return list(cmds), list(bts), list(refused)


ALL_CMDS = (CMD_POWER_OFF, CMD_UPDATE, CMD_GYRO_CAL, CMD_RAW_STICKS)
ALL_BT = (BT_LIST, BT_SCAN_START, BT_SCAN_STOP, BT_PAIR, BT_CONNECT, BT_DISCONNECT, BT_REMOVE, BT_POWER, BT_ADAPTER)
SCFG = (T_SCFG, 255, SCFG_WOL, MAC, socket.inet_aton("10.0.0.9"), 1, 1000)     # WoL to an address of the attacker's choice
packets = [(T_CMD, 0, c, 1) for c in ALL_CMDS] + [(T_BTCMD, 255, op, 0, MAC) for op in ALL_BT] + [SCFG]

plain = Codec()
got_cmds, got_bt, got_ref = deliver(plain, Codec(), packets)
check(got_cmds == [CMD_GYRO_CAL, CMD_RAW_STICKS], f"no key: only the calibration / raw sticks commands run ({got_cmds})")
check(set(got_bt) == NO_KEY_BT_OPS, f"no key: list, scan, pair, connect run ({got_bt})")
check([op for op, _ in got_ref] == [BT_DISCONNECT, BT_REMOVE, BT_POWER, BT_ADAPTER] and all(m == MAC for _, m in got_ref),
      f"no key: disconnect / forget / power / adapter answered as refused ({got_ref})")
check(not scfgs and net.link.scfg_t > 0, "no key: Wake-on-LAN settings (scfg) ignored, but the receiver still counts as running")
check(NO_KEY_CMDS.isdisjoint({CMD_UPDATE, CMD_POWER_OFF}), "update and power-off are never in the keyless set")

KEY = b"fail-closed-test-key"
keyed = Codec(KEY, token=lambda: 0, now_ms=lambda: 0)
got_cmds, got_bt, got_ref = deliver(keyed, Codec(KEY, token=lambda: 0, now_ms=lambda: 0), packets)
check(got_cmds == list(ALL_CMDS) and got_bt == list(ALL_BT) and not got_ref and len(scfgs) == 1,
      f"with a key everything runs ({got_cmds}, {got_bt}, scfg {scfgs})")

# the Bluetooth manager shows the refusal as the last operation's result
import sender_bt
b = sender_bt.Bluetooth(run=None)
b.refuse(BT_REMOVE, MAC)
check(b.last == (BT_REMOVE, BTR_NO_KEY, MAC), f"Bluetooth.refuse -> BTR_NO_KEY in the state ({b.last})")
sys.exit(1 if fails else 0)
