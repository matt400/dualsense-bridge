"""Receiver: the shared state and constants of the feedback to the pad (see rx_feedback).

The per-slot lists (what the game set, what was sent last, active confirmation pulses), the timing constants, the pulse
table and the type aliases. Lists are filled in place by rx_feedback.init(), so every module holding a reference sees the
same objects. ``FeedbackState`` also owns the game-rumble timing (how often the game sends motor reports, when a rumble it
stopped driving expires). No imports from the rest of the receiver: rx_feedback and rx_fbtrig both build on it.

Threads: the virtual pad backend's output thread writes a FeedbackState (rx_feedback.game), the feedback thread reads it.
Every compound value (the colour, trig, leds) is replaced as a whole, never changed in place, so a reader sees a consistent one.
The motors and the trigger effects are the exception: the game sets them (``drive``, ``merge_trig``) while other threads take
them back - the feedback thread stops a rumble the game stopped driving (``expire``), the foreground watcher releases the
effects of a game that closed (``release_trig``). Each of those reads and then writes, so they run under the state's own lock.
"""
from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, TypeAlias

Trig: TypeAlias = tuple[bytes | None, bytes | None]   # the game's trigger effects (L2, R2); None = not set
Pulse: TypeAlias = tuple[float, int, int, tuple[int, int, int] | None]   # (end, small, large, colour | None)
SendFeedback: TypeAlias = Callable[[int, tuple[int, int, int, int, int]], None]
SendTriggers: TypeAlias = Callable[[int, Sequence[Any], int], None]
SendLeds: TypeAlias = Callable[[int, tuple[int, int, int], int], None]
Leds: TypeAlias = tuple[int | None, int | None]       # the game's (mute button LED, player LEDs); None = not set


NO_GAME_TRIG: Final[Trig] = (None, None)    # the game has set no trigger effects (L2, R2)
NO_LEDS: Final[Leds] = (None, None)         # the game has set neither the mute LED nor the player LEDs
TRIG_OFF_MODES: Final = (0x00, 0x05)  # first byte of a trigger effect: none / Off - the game released the trigger

TRIG_REFRESH_S: Final = 2.0   # trigger effects are refreshed this often (a pad after reconnecting / a lost packet)
TRIG_REPEAT: Final = 3        # a change of effects is sent this many times (UDP)
GAME_RUMBLE_STALE_S: Final = 1.0   # the upper bound: game rumble with no new motor report for longer than this -> 0. A game that
                            # ends, hangs or goes quiet in a menu without sending "motors 0" would otherwise vibrate forever (the
                            # feedback thread refreshes the last value). The "motors 0" itself is not lost on the way: HIDMaestro's
                            # output ring holds 64 packets and overwrites the oldest only when the handler stalls > 512 ms. The
                            # driver cannot tell us that the game closed the pad either (it sits below HidClass, which owns the
                            # handles), so a timeout is the only signal. Not longer: with 3 s the Forza Horizon menu kept twitching
GAME_RUMBLE_STALE_MIN_S: Final = 0.15   # the lower bound of the adaptive timeout (a game sending every 16 ms stops after this)
GAME_RUMBLE_STALE_FRAMES: Final = 6     # the adaptive timeout = this many of the game's usual motor report intervals
GAME_RUMBLE_DT_ALPHA: Final = 0.25      # smoothing of the measured interval (one hitch does not shorten / stretch it much)
GAME_RUMBLE_GAP_S: Final = 0.25    # the game still sends reports (colour, triggers) but no motors for longer than this since the last
                            # motor report -> it stopped driving the rumble (a menu) -> 0, without waiting for STALE
RUMBLE_REFRESH_S: Final = 0.5         # while rumbling: refreshes the timeout on the sender
IDLE_REFRESH_S: Final = 5.0           # at rest: a lost packet will not leave a wrong lightbar colour
PCT_MAX: Final = 100                  # a battery level above this means "unknown"

@dataclass(slots=True, eq=False)
class FeedbackState:
    """What the game set on one slot's virtual pad: motors, lightbar colour, trigger effects, LEDs, and the timing of its rumble.

    Attributes:
        small: The right (weak) motor the game set, 0..255.
        large: The left (strong) motor, 0..255.
        r: The lightbar red the game set (valid with ``has_rgb``).
        g: Green.
        b: Blue.
        seen: The game has sent something since the virtual pad was created (before that the pad gets no game motors).
        has_rgb: The game has set a lightbar colour.
        note: The first game colour is still to be logged.
        t: When the last motor report came (monotonic; 0 = none yet).
        dt: The game's usual interval between motor reports (smoothed; 0 = not known yet).
        t_other: When the last game report without motors came (colour / triggers only).
        trig: The game's trigger effects (L2, R2), raw 11 B or None.
        trig_owner: The program that set them (the foreground game at that moment), or None.
        trig_note: The first game trigger effects are still to be logged.
        leds: The game's (mute LED, player LEDs), None = not set.
    """

    small: int = 0
    large: int = 0
    r: int = 0
    g: int = 0
    b: int = 0
    seen: bool = False
    has_rgb: bool = False
    note: bool = False
    t: float = 0.0
    dt: float = 0.0
    t_other: float = 0.0
    trig: Trig = NO_GAME_TRIG
    trig_owner: str | None = None
    trig_note: bool = False
    leds: Leds = NO_LEDS
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    def clear(self) -> None:
        """Forget everything the game set (a new / removed virtual pad in the slot)."""
        with self._lock:
            self.small = self.large = 0
            self.t = self.dt = self.t_other = 0.0
            self.trig, self.trig_owner = NO_GAME_TRIG, None
        self.seen = self.has_rgb = self.note = self.trig_note = False
        self.leds = NO_LEDS

    @property
    def rumbling(self) -> bool:
        """Whether the game's motors are on."""
        return bool(self.large or self.small)

    def drive(self, large: int, small: int, now: float) -> bool:
        """Take a motor report from the game at ``now``; True when the motors differ from the stored ones.

        The motors and their time change together under the lock: a feedback thread that checked the expiry between the two
        would see the new motors with the old time and stop a rumble that has just started (a game that sends the motors only
        on a change would then stay silent).
        """
        with self._lock:
            changed = (self.large, self.small) != (large, small)
            self.note_motors(now)
            self.large, self.small = large, small
        return changed

    def merge_trig(self, trig: Sequence[bytes | None], owner: str | None) -> bool:
        """Take the trigger effects the game set (None = that trigger unchanged) for program ``owner``; True when they changed.

        The first effects after a clear are marked for the log (trig_note). The tuple is replaced as a whole under the lock, so a
        release of the old owner's effects (release_trig) that runs meanwhile cannot undo these.
        """
        l2, r2 = trig
        with self._lock:
            old_l2, old_r2 = self.trig
            new = (old_l2 if l2 is None else bytes(l2), old_r2 if r2 is None else bytes(r2))
            if new == self.trig:
                return False
            self.trig_note = self.trig_note or self.trig == NO_GAME_TRIG
            self.trig, self.trig_owner = new, owner
        return True

    def release_trig(self, owner: str, trig: Trig) -> bool:
        """Release the effects ``owner`` set if they are still exactly ``trig``; True when they were released.

        The caller saw ``trig`` before asking whether the program still runs, which is slow and done without the lock.
        """
        with self._lock:
            if self.trig_owner != owner or self.trig is not trig:
                return False                # the game changed them meanwhile: they belong to whoever set them now
            self.trig, self.trig_owner = NO_GAME_TRIG, None
        return True

    def stop_rumble(self) -> bool:
        """Set the game's motors to 0; True when they were on."""
        with self._lock:
            was = self.rumbling
            self.large = self.small = 0
        return was

    def expire(self, now: float) -> str | None:
        """Stop a game rumble the game stopped driving (rumble_expired); -> the reason for the log, or None when it still runs.

        The check and the stop are one step under the lock, so a motor report that arrives meanwhile is never zeroed.
        """
        with self._lock:
            why = self.rumble_expired(now)
            if why:
                self.large = self.small = 0
        return why

    def note_motors(self, now: float) -> None:
        """Record a motor report from the game at ``now`` and learn how often the game sends them.

        The interval feeds stale_limit. A gap longer than GAME_RUMBLE_STALE_S is not a sample (the game was quiet, a menu, a
        reset) - it would stretch the timeout for the next drive. dt = 0 means not known yet (after reset / start).
        """
        gap = now - self.t
        if self.t > 0.0 and 0.0 < gap < GAME_RUMBLE_STALE_S:
            self.dt = gap if self.dt <= 0.0 else self.dt + GAME_RUMBLE_DT_ALPHA * (gap - self.dt)
        self.t = now

    def stale_limit(self) -> float:
        """Return how long game rumble may go without a motor report before it is stopped.

        A game that sends a report every frame (16 ms) has stopped driving the rumble after a few missed frames, so waiting
        the full GAME_RUMBLE_STALE_S only leaves the pad vibrating in the menu. GAME_RUMBLE_STALE_FRAMES of the game's own
        interval, kept within [GAME_RUMBLE_STALE_MIN_S, GAME_RUMBLE_STALE_S]: a game (or Steam Input) that sends only on a
        change has long intervals and keeps the full timeout, an unknown interval too.
        """
        if self.dt <= 0.0:
            return GAME_RUMBLE_STALE_S
        return min(GAME_RUMBLE_STALE_S, max(GAME_RUMBLE_STALE_MIN_S, GAME_RUMBLE_STALE_FRAMES * self.dt))

    def rumble_deadline(self) -> float:
        """When the current game rumble expires without a new motor report (monotonic)."""
        return self.t + self.stale_limit()

    def rumble_expired(self, now: float) -> str | None:
        """Return the reason (for the log) when game rumble is on but the game stopped driving it, else None.

        The game sends only other reports (colour, triggers) - a menu; or no motor reports for stale_limit (a menu that
        sends nothing, the game ended / hung / minimised without "motors 0"). Both use the adaptive limit, GAP at most.
        """
        if not self.rumbling:
            return None
        limit = self.stale_limit()
        gap = min(GAME_RUMBLE_GAP_S, limit)
        if self.t_other - self.t > gap:
            return f"game reports without motors for {gap:.2f}s"
        if now - self.t > limit:
            return f"no rumble report from the game for {limit:.2f}s"
        return None


# confirmations on the pad: (time s, small rumble, large rumble, lightbar colour | None = colour unchanged)
PULSES: Final[dict[str, Pulse]] = {
    "mouse": (0.18, 0, 150, (0, 90, 255)),        # touchpad -> mouse
    "ds4": (0.18, 0, 150, (255, 255, 255)),       # touchpad -> DS4 touch
    "profile": (0.25, 0, 190, (0, 220, 90)),      # profile change (game / manual)
    "default": (0.25, 0, 190, (255, 170, 0)),     # back to the default profile
    "up": (0.07, 160, 0, None),                   # sensitivity up
    "down": (0.07, 80, 0, None),                  # sensitivity down
    "action": (0.10, 130, 0, None),               # screenshot, Game Bar etc.
    "auto_profile": (0.30, 0, 0, (0, 220, 90)),   # a game profile switched on by itself (alt-tab) - colour only, no rumble
    "auto_default": (0.30, 0, 0, (255, 170, 0)),
    "master": (0.60, 0, 200, (255, 200, 0)),      # this pad became the master - a golden flash
    "hold": (0.06, 90, 0, None),                  # a master action: keep holding
    "denied": (0.25, 0, 0, (255, 0, 0)),          # only the master may - a red blink
    "test": (0.6, 200, 255, (255, 255, 255)),     # the "Test rumble" button in the window
    # tilt-to-stick zone crossings (rx_gstick_io, per-pad "feedback": haptic / led / both)
    "tilt_edge_h": (0.06, 0, 170, None),          # full tilt reached - a firm tick
    "tilt_edge_l": (0.25, 0, 0, (255, 120, 0)),   # ... an orange flash
    "tilt_edge_b": (0.25, 0, 170, (255, 120, 0)),
    "tilt_center_h": (0.04, 90, 0, None),         # back in the deadzone - a light tick
    "tilt_center_l": (0.15, 0, 0, (0, 200, 255)), # ... a cyan flash
    "tilt_center_b": (0.15, 90, 0, (0, 200, 255)),
}
fb: list[FeedbackState] = []
fb_event = threading.Event()
pulses: list[Pulse | None] = []       # the active confirmation per slot: (end, small, large, colour | None) or None
hold_until: list[float] = []           # per slot: nothing goes to the sender before this monotonic time (the pad self-test sends its own)
fb_sent: list[tuple[tuple[int, ...], float] | None] = []      # (value, time) of the feedback sent last; None = send at the next opportunity
# (trigger effects, time) sent last per slot; None = nothing (the pad has default triggers)
trig_sent: list[tuple[Sequence[Any], float] | None] = []
leds_sent: list[tuple[tuple[int, int, int], float] | None] = []   # (leds packet values, time) sent last; None = send at once
