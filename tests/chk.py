"""Shared assertion helper for the plain-script tests: ``check(cond, msg)`` prints OK / FAIL and collects failures;
``raises(exc, fn, msg)`` checks that a call fails with that exception; ``wait_for(pred)`` polls a condition another thread
makes true; ``await_for(pred)`` does the same inside an asyncio test without blocking its loop; ``qwait_for(pred)`` inside a
Qt test, with the event loop running; ``settle_drawers(win)`` waits until the window's side panels stop sliding.

A test ends with ``sys.exit(1 if fails else 0)``; ``fails`` is the one list this module owns, so import it instead of redefining it.
"""
import asyncio
import time
from collections.abc import Callable

fails: list[str] = []


def check(cond: object, msg: str) -> None:
    """Print one result line (``run_tests.sh`` treats a line starting with FAIL as a failure) and remember the failure."""
    print(("OK  " if cond else "FAIL"), msg)
    if not cond:
        fails.append(msg)


def raises(exc: type[BaseException] | tuple[type[BaseException], ...], fn: Callable[[], object], msg: str) -> BaseException | None:
    """Check that ``fn()`` raises ``exc``; return the exception (for further checks) or None when it did not raise it."""
    try:
        fn()
    except exc as e:
        check(True, msg)
        return e
    check(False, msg)
    return None


def wait_for(pred: Callable[[], object], timeout: float = 2.5) -> bool:
    """Poll ``pred`` every 10 ms until it is true or ``timeout`` seconds pass; return its last value as a bool."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.01)
    return bool(pred())


async def await_for(pred: Callable[[], object], timeout: float = 2.5) -> bool:
    """``wait_for`` for a coroutine: poll every 10 ms with ``asyncio.sleep``, so the loop keeps running the code under test.

    Use it instead of a fixed sleep before a check: a loaded CI runner can need much longer than a quick machine.
    """
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        await asyncio.sleep(0.01)
    return bool(pred())


def qwait_for(pred: Callable[[], object], timeout: float = 2.5) -> bool:
    """``wait_for`` for a Qt test: the event loop runs between the polls (timers, animations), so a slow runner just takes longer."""
    from PySide6.QtTest import QTest
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        QTest.qWait(10)
    return bool(pred())


def settle_drawers(win: object) -> bool:
    """Let the side panels (rx_qt_drawer.SideDrawer) of `win` finish their slide; use it instead of a fixed wait after open / close."""
    from PySide6.QtCore import QAbstractAnimation
    from PySide6.QtTest import QTest
    from rx_qt_drawer import SideDrawer
    QTest.qWait(20)                          # queued events first (a click / key may start the slide on the next pass)
    drawers = win.findChildren(SideDrawer)  # type: ignore[attr-defined]
    return qwait_for(lambda: all(d.anim.state() != QAbstractAnimation.State.Running for d in drawers))


def ok(msg: str) -> None:
    """Print an OK line after a group of plain ``assert`` statements (a failed assert ends the script before it)."""
    print("OK  ", msg)
