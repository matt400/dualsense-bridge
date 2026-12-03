"""A fake clock for timing tests: time moves only when the test calls advance(), and timers fire inside advance().

Patch it into the modules under test instead of sleeping:

    clock = FakeClock()
    clock.install(rx_master, rx_hotkeys)      # module.time -> clock, module.threading -> Timer / Thread on this clock
    ...
    clock.advance(0.2)                        # fires every timer due within the next 0.2 s, in order

The module's `time` reads (monotonic, perf_counter, ...) see the fake time; `threading.Timer` becomes a timer on this clock and
`threading.Thread` runs its target at once on start() (the "run an action off the network thread" helpers), so a test is
deterministic and takes no real time. Everything else of `time` / `threading` (Lock, Event, ...) is the real thing. Only
install the threading part into modules whose threads are short one-off actions - a module with a long-running worker thread
(rx_console) gets the clock only: install(module, threads=False).
"""
from __future__ import annotations

import heapq
import itertools
import threading
import time
import types
from collections.abc import Callable
from typing import Any


class FakeClock:
    """A monotonic clock that only moves in advance(); its timers fire in due order there."""

    def __init__(self, start: float = 1000.0) -> None:
        self.t = start
        self._heap: list[tuple[float, int, FakeTimer]] = []
        self._seq = itertools.count()
        self.threading = types.SimpleNamespace(Timer=self.timer, Thread=_InlineThread)

    # ---- the time module seen by the code under test ----
    def monotonic(self) -> float:
        return self.t

    perf_counter = time_ = monotonic

    def monotonic_ns(self) -> int:
        return int(self.t * 1e9)

    perf_counter_ns = monotonic_ns

    def sleep(self, s: float) -> None:
        self.advance(s)

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)

    # ---- moving the time ----
    def advance(self, s: float) -> None:
        """Move the time by s seconds, firing every timer that falls due on the way (also ones those timers start)."""
        end = self.t + s
        while self._heap and self._heap[0][0] <= end:
            due, _, timer = heapq.heappop(self._heap)
            self.t = max(self.t, due)
            if not timer.cancelled:
                timer.fire()
        self.t = end

    def pending(self) -> int:
        """How many timers are still waiting."""
        return sum(not t.cancelled for _, _, t in self._heap)

    # ---- threading.Timer on this clock ----
    def timer(self, interval: float, function: Callable[..., Any], args: Any = None, kwargs: Any = None) -> FakeTimer:
        return FakeTimer(self, interval, function, args, kwargs)

    def _schedule(self, timer: FakeTimer) -> None:
        heapq.heappush(self._heap, (self.t + timer.interval, next(self._seq), timer))

    def install(self, *modules: types.ModuleType, threads: bool = True) -> None:
        """Make the modules read this clock (module.time) and, with threads, use its Timer / inline Thread (module.threading)."""
        for m in modules:
            m.time = self                                 # type: ignore[attr-defined]
            if threads and hasattr(m, "threading"):
                m.threading = _Threading(self)            # type: ignore[attr-defined]


class FakeTimer:
    """threading.Timer on a FakeClock: start() schedules it, cancel() drops it."""

    def __init__(self, clock: FakeClock, interval: float, function: Callable[..., Any], args: Any = None, kwargs: Any = None) -> None:
        self.clock, self.interval, self.function = clock, interval, function
        self.args, self.kwargs = tuple(args or ()), dict(kwargs or {})
        self.cancelled = self.finished = False
        self.daemon = True
        self.name = "FakeTimer"

    def start(self) -> None:
        self.clock._schedule(self)

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        self.finished = True
        self.function(*self.args, **self.kwargs)

    def is_alive(self) -> bool:
        return not (self.cancelled or self.finished)

    def join(self, timeout: float | None = None) -> None:
        pass


class _InlineThread:
    """threading.Thread whose target runs at once, in the caller, on start()."""

    def __init__(self, group: Any = None, target: Callable[..., Any] | None = None, name: str | None = None,
                 args: Any = (), kwargs: Any = None, *, daemon: bool | None = None) -> None:
        self.target, self.args, self.kwargs = target, tuple(args), dict(kwargs or {})
        self.daemon, self.name = daemon, name or "InlineThread"

    def start(self) -> None:
        if self.target is not None:
            self.target(*self.args, **self.kwargs)

    def is_alive(self) -> bool:
        return False

    def join(self, timeout: float | None = None) -> None:
        pass


class _Threading:
    """The threading module seen by the code under test: Timer and Thread on the fake clock, the rest real."""

    def __init__(self, clock: FakeClock) -> None:
        self.Timer = clock.timer
        self.Thread = _InlineThread

    def __getattr__(self, name: str) -> Any:
        return getattr(threading, name)
