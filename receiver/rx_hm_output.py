"""Receiver: reading what a game sends back to a virtual pad (rumble, lightbar, trigger effects, LEDs) - no .NET, no state.

rx_hm's pads copy each output packet into a fixed buffer and hand it to these parsers:
  parse_output      DualSense output report 0x02 -> motors, lightbar colour, raw trigger effects
  parse_leds        the same report -> the mute button LED and the player LEDs
  parse_ds4_output  DualShock 4 output report 0x05 -> motors, lightbar colour
  parse_xinput      an XInput vibration packet of the Xbox 360 profile -> motors
"""
from collections.abc import Sequence
from typing import Final, TypeAlias

from proto import TRIG_RAW_LEN

OUT_REPORT: Final = 0x02                      # the DualSense output report: motors, trigger effects, lightbar
OUT_LEN = 47                                  # the part of the DualSense output report we read
OUT_CAP: Final = 64                           # the copy buffer of one output packet (DualSense 0x02: 47 B, DS4 0x05: 31 B, XInput <= 9 B)
R2_AT, L2_AT = 10, 21                         # trigger effects (TRIG_RAW_LEN B each) - only with flag 0 bit 2 / bit 3
MUTE_LED_AT, PLAYER_LEDS_AT = 8, 43           # mute_button_led (only with flag 1 bit 0), player_leds (only with flag 1 bit 4)
FLAG1_MUTE_LED, FLAG1_PLAYER_LEDS = 0x01, 0x10


ParsedOutput: TypeAlias = tuple[
    tuple[int, int] | None,                      # (large, small) motors
    tuple[int, int, int] | None,                 # lightbar colour
    tuple[bytes | None, bytes | None] | None,    # raw trigger effects (L2, R2)
]


def parse_output(report_id: int, data: Sequence[int]) -> ParsedOutput:
    """A DualSense output report (without the ID byte) -> ((large, small) | None, (r, g, b) | None, (L2, R2) | None).

    The validity flags decide which parts the game sets: bit 0/1 of flag 0 = motors, bit 2 / 3 of flag 0 = the right /
    left trigger effect (raw 11 B; a trigger without its flag = None), bit 2 of flag 1 = the lightbar colour.
    """
    if report_id != OUT_REPORT or len(data) < OUT_LEN:
        return None, None, None
    f0 = data[0]
    motors = (data[3], data[2]) if f0 & 0x03 else None           # left = large (low), right = small (high)
    rgb = (data[44], data[45], data[46]) if data[1] & 0x04 else None
    trig = ((bytes(data[L2_AT:L2_AT + TRIG_RAW_LEN]) if f0 & 0x08 else None,
             bytes(data[R2_AT:R2_AT + TRIG_RAW_LEN]) if f0 & 0x04 else None) if f0 & 0x0C else None)
    return motors, rgb, trig


def parse_leds(report_id: int, data: Sequence[int]) -> tuple[int | None, int | None] | None:
    """A DualSense output report (without the ID byte) -> ``(mute LED, player LEDs)`` the game set, or None when it sets neither.

    Bit 0 of flag 1 = the mute button LED (byte 8: 0 off, 1 on, 2 pulsing), bit 4 of flag 1 = the player LEDs (byte 43, 5 bits);
    a value without its flag is None (unchanged).
    """
    if report_id != OUT_REPORT or len(data) < OUT_LEN:
        return None
    f1 = data[1]
    mute = data[MUTE_LED_AT] if f1 & FLAG1_MUTE_LED else None
    player = data[PLAYER_LEDS_AT] if f1 & FLAG1_PLAYER_LEDS else None
    return (mute, player) if mute is not None or player is not None else None


DS4_OUT_REPORT: Final = 0x05                  # the DS4 USB output report: flags, motors, lightbar, flash
DS4_OUT_LEN: Final = 8                        # the bytes read (without the ID): flags 0 ... blue
DS4_F_MOTORS, DS4_F_LIGHTBAR = 0x01, 0x02     # validity flag 0: the motors (bytes 3 / 4), the lightbar colour (5..7)
XINPUT_LEN: Final = 5                         # xinput's IOCTL_XUSB_SET_STATE buffer: pad, LED, left (large) motor, right (small), flags
XINPUT_F_MOTORS: Final = 0x02                 # its flags: 0x01 = the LED byte is set, 0x02 = the two motor bytes are
XINPUT_RAW_LEN: Final = 4                     # a bare XINPUT_VIBRATION: two little-endian 16-bit motor speeds
XUSB_WIRE_LEN: Final = 8                      # the wired pad's USB rumble packet 00 08 00 large small 00 00 00 (WGI sends it + 1 byte)


def parse_ds4_output(report_id: int, data: Sequence[int]) -> tuple[tuple[int, int] | None, tuple[int, int, int] | None]:
    """A DS4 output report (without the ID byte) -> ((large, small) | None, (r, g, b) | None).

    Byte 0 = the validity flags (bit 0 motors, bit 1 lightbar), byte 3 = the right (small, high-frequency) motor, byte 4 = the
    left (large) one, bytes 5..7 = the colour.
    """
    if report_id != DS4_OUT_REPORT or len(data) < DS4_OUT_LEN:
        return None, None
    f = data[0]
    motors = (data[4], data[3]) if f & DS4_F_MOTORS else None
    rgb = (data[5], data[6], data[7]) if f & DS4_F_LIGHTBAR else None
    return motors, rgb


def parse_xinput(data: Sequence[int]) -> tuple[int, int] | None:
    """An XInput output packet of the Xbox 360 profile -> (large, small), or None when it carries no motor speeds.

    HIDMaestro hands over the IOCTL_XUSB_SET_STATE buffer as the caller sent it (UMDF2) or rebuilt in xinput's form (USB/IP):
    - 5 bytes from xinput (XInputSetState): pad, LED, left (large) motor, right (small) motor, flags. Flags 0x02 = the motors are
      set; a packet with only 0x01 sets the ring LED (the player number at connect, WGI's ``00 0D 00 00 01`` probe) and its
      zero motor bytes must not stop the game's rumble.
    - 4 bytes: a bare XINPUT_VIBRATION (two little-endian 16-bit speeds), their high bytes at 1 / 3.
    - 8+ bytes (WGI: 9): the wired pad's own USB rumble packet ``00 08 00 large small 00 00 00`` (as Linux xpad builds it).
    """
    n = len(data)
    if n == XINPUT_LEN:
        return (data[2], data[3]) if data[4] & XINPUT_F_MOTORS else None
    if n == XINPUT_RAW_LEN:
        return data[1], data[3]
    if n >= XUSB_WIRE_LEN and data[0] == 0 and data[1] == XUSB_WIRE_LEN:
        return data[3], data[4]
    return None
