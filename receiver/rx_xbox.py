"""Receiver: the state of a virtual Xbox 360 pad (HIDMaestro's xbox-360-wired profile) for an Xbox / other physical pad.

The state the receiver keeps is in the DualSense layout (after the remap): sticks 0..255 with 0 = up, triggers 0..255, a hat,
and a button mask of ``proto.PAD_KEYS``. The face buttons go by position, as on the real pad: the DualSense cross (bottom) is A,
circle B, square (left) X, triangle (top) Y; create / options / PS are Back / Start / Guide.

``build_state`` writes that state as the native block HIDMaestro's SubmitState delegate reads (rx_hm.X360Pad): six floats in 0..1
(left X, left Y, right X, right Y, left trigger, right trigger; Y grows downward as in the DualSense and in HMGamepadState,
0.5 = centre - HIDMaestro flips Y for XInput itself), the HMButton bits and the HMHat octant. Every value comes from a
precomputed table, so a report allocates nothing.
"""
from __future__ import annotations

import struct
from collections.abc import Mapping
from typing import Any, Final

from rx_buttons import bits_from

CENTER: Final = 128

# HMButton bits (HIDMaestro): the canonical (DualSense) button -> the Xbox button at the same position
HM_A, HM_B, HM_X, HM_Y, HM_LB, HM_RB = 0x0001, 0x0002, 0x0004, 0x0008, 0x0010, 0x0020
HM_BACK, HM_START, HM_LS, HM_RS, HM_GUIDE = 0x0040, 0x0080, 0x0100, 0x0200, 0x0400
HM_BUTTONS: Final = {304: HM_A, 305: HM_B, 308: HM_X, 307: HM_Y, 310: HM_LB, 311: HM_RB, 314: HM_BACK, 315: HM_START,
                     316: HM_GUIDE, 317: HM_LS, 318: HM_RS}
# HMHat: 0 = centred, 1 = north ... 8 = north-west, clockwise
HM_HAT: Final = {(0, 0): 0, (0, -1): 1, (1, -1): 2, (1, 0): 3, (1, 1): 4, (0, 1): 5, (-1, 1): 6, (-1, 0): 7, (-1, -1): 8}
STATE: Final = struct.Struct("<6fIB")      # the native block the IL fill method reads
STATE_BUTTONS, STATE_HAT = 24, 28          # offsets of the HMButton uint32 and the HMHat byte (rx_hm.state_delegates)
STATE_LEN: Final = 32
# 0..255 -> 0..1 with 128 at exactly 0.5 (XInput then reads a centred stick as 0) and both ends reaching 0 / 1
STICK: Final = tuple(v / 256 if v < CENTER else 0.5 + (v - CENTER) / (2 * (255 - CENTER)) for v in range(256))
TRIGGER: Final = tuple(v / 255 for v in range(256))
_hm_cache: dict[int, int] = {}


def hm_buttons_for(mask: int) -> int:
    """The HMButton bits of a button mask (memoised per mask: the hot path reuses the cache)."""
    r = _hm_cache.get(mask)
    if r is None:
        r = _hm_cache[mask] = bits_from(mask, HM_BUTTONS)[0]
    return r


def build_state(s: Mapping[str, Any], counter: int, mmode: bool, b: bytearray | None = None) -> bytearray:
    """Fill (and return) the native state block of rx_hm.X360Pad; a supplied buffer is reused without allocation.

    counter / mouse mode are the Sony builders' arguments and unused: an Xbox pad has no counter and no touchpad.
    """
    if b is None:
        b = bytearray(STATE_LEN)
    STATE.pack_into(b, 0, STICK[s["lx"]], STICK[s["ly"]], STICK[s["rx"]], STICK[s["ry"]], TRIGGER[s["lt"]], TRIGGER[s["rt"]],
                    hm_buttons_for(s["mask"]), HM_HAT[(s["hx"], s["hy"])])
    return b
