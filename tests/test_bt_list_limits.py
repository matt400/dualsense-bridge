"""Sender Bluetooth lists in the receiver: a round bigger than the sender ever sends is not collected.

The sender sends at most BT_DEV_MAX devices and a handful of controllers; without a key anyone on the network can send
these packets, and every entry becomes a row of widgets in the Bluetooth panel (refreshed every 250 ms). A forged round of
255 devices or controllers must leave the current list as it was.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
from chk import check, fails
import rx_bt as RB
from proto import BT_DEV_MAX, BTC_USB, BTF_HAS_USB, BTF_LIST, BTS_OK, T_BTCTRL, T_BTDEV, T_BTSTATE, mac_bytes

now = time.monotonic()


def devices_round(gen, n, sent=None):
    RB.on_packet(T_BTSTATE, N.codec.pack(T_BTSTATE, 255, BTS_OK, BTF_HAS_USB | BTF_LIST, 0, 0, n, gen, 0, 0, bytes(6)), now)
    for k in range(n if sent is None else sent):
        RB.on_packet(T_BTDEV, N.codec.pack(T_BTDEV, 255, gen, k, n, mac_bytes(f"aa:bb:cc:dd:{k // 256:02x}:{k % 256:02x}"),
                                           -60, 0, f"dev{k}".encode()))


def controllers_round(gen, n):
    RB.on_packet(T_BTSTATE, N.codec.pack(T_BTSTATE, 255, BTS_OK, BTF_HAS_USB, 0, 0, 0, 1, 0, 0, bytes(6)), now)
    for k in range(n):
        RB.on_packet(T_BTCTRL, N.codec.pack(T_BTCTRL, 255, gen, k, n, BTC_USB, k % 256, f"hci{k}".encode()))


devices_round(1, 3)
check(len(RB.devices) == 3, "a normal round of 3 devices is shown")
devices_round(2, BT_DEV_MAX)
check(len(RB.devices) == BT_DEV_MAX, f"a full round of BT_DEV_MAX ({BT_DEV_MAX}) devices is shown")
devices_round(3, 255)
check(len(RB.devices) == BT_DEV_MAX and RB._round is None, "a forged round of 255 devices is not collected: the list stays")

controllers_round(1, 2)
check(len(RB.controllers) == 2, "two controllers are shown")
controllers_round(2, 255)
check(len(RB.controllers) == 2 and RB._cround is None, "a forged round of 255 controllers is not collected: the list stays")
controllers_round(3, RB.CTRL_MAX)
check(len(RB.controllers) == RB.CTRL_MAX, f"CTRL_MAX ({RB.CTRL_MAX}) controllers are still shown")

sys.exit(1 if fails else 0)
