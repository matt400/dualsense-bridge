"""Sender: rumble through the kernel driver's force-feedback API (evdev FF) - one of the two ways ``sender_rumble.Rumble`` drives.

One FF_RUMBLE effect is uploaded once and updated in place (the same effect id) for every new strength, then started; a stop is
"play 0" of that effect. The effect lasts EFFECT_MS - longer than the receiver's refresh period - so the refreshes and Rumble's
watchdog decide when the motors really stop. The motor strengths are scaled from 0..255 to the 16-bit range of the API.
"""
from __future__ import annotations

import contextlib
from typing import Final

from evdev import InputDevice
from evdev import ecodes as ec
from evdev import ff

FF_MAGNITUDE_SCALE: Final = 257             # 0..255 -> 0..65535
EFFECT_MS: Final = 1000                     # an evdev rumble effect lasts this long; refreshes and the watchdog decide the real end


class FFRumble:
    """The force-feedback rumble effect of one pad.

    Attributes:
        dev: The pad's evdev device.
        ff_id: The id of the uploaded effect, or None before the first rumble.
    """

    __slots__ = ("dev", "ff_id")

    def __init__(self, dev: InputDevice[str]) -> None:
        """Nothing is uploaded until the first rumble."""
        self.dev = dev
        self.ff_id: int | None = None

    def write(self, small: int, large: int) -> None:
        """Upload / start the effect with these strengths, or stop it for 0 / 0.

        Raises:
            OSError: The driver refused the upload or the write.
        """
        if small or large:
            eff = ff.Effect(ec.FF_RUMBLE, -1 if self.ff_id is None else self.ff_id, 0, ff.Trigger(0, 0),
                            ff.Replay(EFFECT_MS, 0),
                            ff.EffectType(ff_rumble_effect=ff.Rumble(strong_magnitude=large * FF_MAGNITUDE_SCALE,
                                                                     weak_magnitude=small * FF_MAGNITUDE_SCALE)))
            self.ff_id = self.dev.upload_effect(eff)
            self.dev.write(ec.EV_FF, self.ff_id, 1)
        elif self.ff_id is not None:
            self.dev.write(ec.EV_FF, self.ff_id, 0)

    def erase(self) -> None:
        """Remove the uploaded effect from the driver; the pad may already be gone, then there is nothing left to erase."""
        if self.ff_id is not None:
            with contextlib.suppress(OSError):
                self.dev.erase_effect(self.ff_id)
            self.ff_id = None
