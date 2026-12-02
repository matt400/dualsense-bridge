"""Sender: the adaptive-trigger state of one pad - what the PC asked for and what the pad has - without I/O or timers.

The receiver sends trigger settings (trig3 / trig2 packets): per trigger a profile effect, the effect a game set on the virtual
DualSense (raw 11 B) and the "game rumble on the triggers" settings. ``TriggerFx`` turns them into the two 11-byte effects of the
output report. ``sender_rumble.Rumble`` owns it: it builds the reports, arms the timers and decides when to write.

For every trigger, in this order: the profile's effect; with no profile effect - the game's effect; and during game rumble (and
RFX_HOLD_S after it) - vibration following the motor (L2 = large motor, R2 = small). The profile / game effects change only with a
packet from the PC, so they are built once in ``update`` and reused by every rumble report (the hot path builds no effect bytes
unless game rumble on the triggers is on).
"""

from collections.abc import Sequence
from typing import Any, Final, TypeAlias

from sender_report import (EFFECT_FIELDS, L2_EFFECT_AT, POWER_FX_AT, R2_EFFECT_AT, RUMBLE_FX_AT, TRIG_OFF, effect, game_effect,
                           rumble_amp, split_triggers, vibration_effect)
from proto import RFX_HOLD_S, RFX_ON, TFX_OFF

Effects: TypeAlias = tuple[bytes, bytes]               # the 11-byte effects of (L2, R2) as they go into the report
GameFx: TypeAlias = tuple[bytes | None, bytes | None]   # the effects a game set on (L2, R2): raw 11 B, or None = not set

NO_GAME_FX: Final[GameFx] = (None, None)
HOLD_SLACK_S: Final = 0.005                             # timers can fire a little early: do not wait for another whole hold


class TriggerFx:
    """The trigger effects of one pad.

    Attributes:
        fx: The 12 profile values from the PC (trig2 layout), or None before the PC sent any (the triggers are not touched).
        game_fx: The effects a game set on (L2, R2).
        sent: The effects last written to the pad, or None = never touched (the pad has its default triggers).
    """

    __slots__ = ("_base", "_rv", "_rv_off", "fx", "game_fx", "sent")

    def __init__(self) -> None:
        """Start with nothing from the PC: the triggers are left alone."""
        self.fx: tuple[int, ...] | None = None
        self.game_fx: GameFx = NO_GAME_FX
        self.sent: Effects | None = None
        self._base: Effects | None = None                # the profile / game effects of fx and game_fx, built in update()
        self._rv: list[bytes | None] = [None, None]       # game rumble on L2 / R2: the vibration effect, or None
        self._rv_off: list[float | None] = [None, None]   # since when that trigger's motor has been still

    def update(self, vals: Sequence[Any]) -> bool:
        """Take trigger values from the PC: trig3 (profile + game effects) or trig2 (12 profile values).

        Returns:
            True when the profile or the game effects changed.
        """
        profile, game = split_triggers(vals)
        changed = (profile, game) != (self.fx, self.game_fx)
        if changed:
            self.fx, self.game_fx = profile, game
            self._base = (self._own(profile, L2_EFFECT_AT, game[0]), self._own(profile, R2_EFFECT_AT, game[1]))
        if not self.game_rumble:
            self._rv, self._rv_off = [None, None], [None, None]
        return changed

    @staticmethod
    def _own(fx: tuple[int, ...], at: int, game: bytes | None) -> bytes:
        """The effect of one trigger without game rumble: the profile's, or the game's when the profile sets none."""
        return effect(*fx[at:at + EFFECT_FIELDS]) if fx[at] != TFX_OFF else game_effect(game)

    @property
    def active(self) -> bool:
        """Whether some effect is set (the PC must keep refreshing it, see Rumble's trigger watchdog)."""
        return self.fx is not None and (any(self.fx) or self.game_fx != NO_GAME_FX)

    @property
    def game_rumble(self) -> bool:
        """Whether game rumble is mapped onto the triggers."""
        return self.fx is not None and bool(self.fx[RUMBLE_FX_AT] & RFX_ON)

    @property
    def power(self) -> int | None:
        """The pad's "reduce motor power" byte set on the PC, or None before the PC sent trigger settings."""
        return None if self.fx is None else self.fx[POWER_FX_AT]

    @property
    def hard(self) -> bool:
        """Whether the pad was left with an effect on some trigger (it keeps one until told otherwise)."""
        return self.sent is not None and any(e[0] != TRIG_OFF for e in self.sent)

    def want(self, small: int, large: int, now: float) -> tuple[Effects | None, bool]:
        """Work out the effects the pad should have now.

        Args:
            small: The right (weak) motor, 0..255 - drives R2 during game rumble.
            large: The left (strong) motor, 0..255 - drives L2.
            now: The current monotonic time.

        Returns:
            ``(effects, hold)``: the effects of (L2, R2), or None when the PC set nothing (the triggers are not touched); ``hold`` is
            True while a vibration outlives its motor (RFX_HOLD_S), i.e. a timer must bring the trigger back to its own effect.
        """
        base = self._base
        if base is None or self.fx is None or not self.fx[RUMBLE_FX_AT] & RFX_ON:
            return base, False
        _flags, gain, freq = self.fx[RUMBLE_FX_AT:RUMBLE_FX_AT + 3]
        out = [base[0], base[1]]
        hold = self._overlay(out, (large, small), gain, freq, now)
        return (out[0], out[1]), hold

    def _overlay(self, out: list[bytes], motors: tuple[int, int], gain: int, freq: int, now: float) -> bool:
        """Replace trigger effects with vibration that follows the motors (L2 = large, R2 = small).

        A motor above zero starts a vibration whose amplitude follows the motor; when the motor stops, the vibration is kept for
        RFX_HOLD_S (so it does not flicker) and then the trigger returns to its own effect.

        Args:
            out: The effects of (L2, R2); modified in place.
            motors: The strengths ``(large, small)`` that drive ``(L2, R2)``.
            gain: The game-rumble gain in percent.
            freq: The vibration frequency in Hz (0 is sent as 1).
            now: The current monotonic time.

        Returns:
            True while some vibration is being held.
        """
        hold = False
        for k, motor in enumerate(motors):
            amp = rumble_amp(motor, gain)
            if amp:
                self._rv[k], self._rv_off[k] = vibration_effect(0, amp, freq or 1), None
            elif self._rv[k] is not None:
                silent_since = self._rv_off[k]
                if silent_since is None:
                    silent_since = self._rv_off[k] = now
                if now - silent_since >= RFX_HOLD_S - HOLD_SLACK_S:
                    self._rv[k] = self._rv_off[k] = None
                else:
                    hold = True
            if (vib := self._rv[k]) is not None:
                out[k] = vib
        return hold

    @property
    def vibrating(self) -> tuple[bool, bool]:
        """Whether game rumble currently replaces the effect of (L2, R2) (tests, diagnostics)."""
        return self._rv[0] is not None, self._rv[1] is not None

    def changed(self, effects: Effects | None) -> Effects | None:
        """The effects to put into the next report: ``effects`` when the pad does not have them yet, else None (flags stay clear)."""
        return None if effects == self.sent else effects
