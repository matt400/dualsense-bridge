"""Receiver: the live state of one pad (PadState), one object per slot in rx_state.states.

A slotted dataclass instead of a dict: every field has a type that mypy checks, a misspelt field is an AttributeError at
once (a dict would grow a new key silently), and the hot path (rx_padin._on_state at up to ~1 kHz per pad, the report
builders) reads attributes instead of hashing string keys. No imports from other receiver modules, so rx_gstick, the
report builders and rx_state can all use it without an import cycle.

Mutated only under rx_state.lock; the report builders read it under the same lock.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Final

Touch = tuple[tuple[int, int, int, int], tuple[int, int, int, int]]   # two fingers: (active, id, x, y)
Latency = tuple[int, int, int, int]       # (arrival ns, phone us, bt us, net us) of a state2 packet, see rx_padin._latency
Tilt = tuple[str, float, float, int]      # the tilt-to-stick output: (target, x, y, button mask), see rx_gstick.drive_state

CENTER: Final = 128


@dataclass(slots=True, eq=False)
class PadState:
    """The live state of one pad: the raw inputs from the sender and the output for the game after the profile.

    Attributes:
        lx: Left stick X for the game (after the remap, shaping, gyro and tilt); ly, rx, ry the same.
        lt: L2 for the game (after the remap and the trigger curve); rt the same for R2.
        hx: D-pad X for the game (-1 / 0 / 1); hy the same for Y.
        mask: Buttons for the game (after the remap).
        mute: The mute button (MUTE_BIT of the mask): not remappable, only in a DualSense report.
        raw: (mask, hat x, hat y, l2, r2) as the pad sent them.
        fwd: (mask, hat x, hat y) passed to the remap - without the inputs consumed by shortcuts (rx_hotkeys.forward).
        rawst: (lx, ly, rx, ry) as the pad sent them.
        ast: The raw sticks after the accessibility mode (rx_access): its damping needs the previous value.
        acc: Accelerometer (x, y, z), raw units.
        gyro: Gyroscope (x, y, z), raw units.
        touch: The two touchpad fingers.
        tp: The touchpad click for the game (not in the mouse mode).
        rtp: The live touchpad click (0 / 1 / 2), also in the mouse mode - the Test view.
        blocked: Test view: the game gets a neutral state, the mouse and shortcuts do not work.
        batt_dsu: The battery code of the DSU protocol; batt_ds4 / batt_ds5 the battery byte of the DS4 / DualSense report.
        ver: Grows with every change: the DSU thread and the slot thread send when it moved.
        ts: When (us, monotonic) the last state change arrived.
        gyro_on: The gyro is active (stick or mouse mode and its "hold" condition is met).
        gyro_vel: The cursor velocity from the gyro [px/s] in the mouse mode, None = off.
        gs: The stick driven by pad tilt (rx_gstick_io), None = off.
        lat: The latency measurement of the oldest change waiting for a report (rx_net -> rx_vpad -> rx_latency).
        blat: The same, only for a button / D-pad / trigger change (button -> game).
    """

    lx: int = CENTER
    ly: int = CENTER
    rx: int = CENTER
    ry: int = CENTER
    lt: int = 0
    rt: int = 0
    hx: int = 0
    hy: int = 0
    mask: int = 0
    mute: bool = False
    raw: tuple[int, int, int, int, int] = (0, 0, 0, 0, 0)
    fwd: tuple[int, int, int] = (0, 0, 0)
    rawst: tuple[int, int, int, int] = (CENTER, CENTER, CENTER, CENTER)
    ast: tuple[int, int, int, int] = (CENTER, CENTER, CENTER, CENTER)
    acc: tuple[int, int, int] = (0, 0, 0)
    gyro: tuple[int, int, int] = (0, 0, 0)
    touch: Touch = ((0, 0, 0, 0), (0, 0, 0, 0))
    tp: bool = False
    rtp: int = 0
    blocked: bool = False
    batt_dsu: int = 5
    batt_ds4: int = 0x1B
    batt_ds5: int = 0x2A
    ver: int = 0
    ts: int = 0
    gyro_on: bool = False
    gyro_vel: tuple[float, float] | None = None
    gs: Tilt | None = None
    lat: Latency | None = None
    blat: Latency | None = None

    def reset(self) -> None:
        """Make the state neutral again in place (every field back to its default)."""
        for f, v in _DEFAULTS:
            setattr(self, f, v)

    def neutral_of(self, out: PadState) -> PadState:
        """Write into `out` the neutral state the game gets from this pad while it is blocked, and return it.

        Released buttons, centred sticks, no motion and touch; the battery, the sample time and the version as they really
        are. `out` is a per-slot object that is reused, so a blocked pad builds no new object per report.
        """
        out.batt_dsu, out.batt_ds4, out.batt_ds5 = self.batt_dsu, self.batt_ds4, self.batt_ds5
        out.ts, out.ver = self.ts, self.ver
        return out


_DEFAULTS: Final = tuple((f.name, getattr(PadState(), f.name)) for f in fields(PadState))
