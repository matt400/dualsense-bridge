"""Receiver: one-shot timers and detached actions for the pad shortcut modules (rx_hotkeys, rx_master).

Both modules react to button changes on the network thread, which must never block: a hold is measured with a
``threading.Timer`` and an action (SendInput, launching a program, closing a window) runs in its own thread. Keeping both here
gives the two modules one way of doing it, and the tests one place to swap in a fake clock instead of sleeping.
"""
from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any


def start_timer(delay: float, fn: Callable[..., None], *args: Any) -> threading.Timer:
    """Start a daemon timer that calls ``fn(*args)`` after ``delay`` seconds and return it (the caller may cancel it).

    A daemon thread: a pending hold timer never keeps the receiver alive at exit. The callback runs on the timer's own thread,
    so it checks its own staleness (a press number, the slot object) before acting.
    """
    t = threading.Timer(delay, fn, args)
    t.daemon = True
    t.start()
    return t


def run_detached(fn: Callable[..., None], *args: Any) -> None:
    """Run ``fn(*args)`` in a new daemon thread: the network thread hands the action off and goes back to packets at once."""
    threading.Thread(target=fn, args=args, daemon=True).start()
