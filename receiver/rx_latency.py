"""Receiver: real pad -> virtual pad latency, split into segments (window: the pad card).

Every sample is one pad state change, measured from the moment the phone kernel received the report from the pad until
the report was handed to the virtual pad (HIDMaestro):

  bt     Bluetooth delay above the best case of the last 2 s (pad clock vs the kernel receive time) -
         radio queueing and retransmissions; the constant part of the radio delay (~1-2 ms) cannot be measured
         without a clock shared with the pad
  phone  phone kernel -> packet send (sender wake-up, merging of changes within the pad_min_dt window)
  net    network: send -> receive on the PC, in the PC clock (the sender knows the clock offset from the pongs, like NTP)
  pc     packet receive -> report in HIDMaestro (remap, pad_hz limit, driver call)

Two counters per slot:
  all changes (button, stick, motion) from the last WINDOW_S - summary()
  buttons, D-pad and triggers only (crossing the TRIG_ON threshold) - the last BUTTON_KEEP presses / releases with no
  time limit (presses are rare, 5 s would give just a few samples) - buttons(); reset from the window: reset_buttons()
Result: the mean, p95 and max of the total plus the mean of every segment (the segment bar adds up to the mean).

The pad self-test (rx_selftest) reads the same samples over a window of its own (5-60 s): rows_since() returns the rows newer than a
time and window_stats() turns them into p50 / p95 / p99 / max of the total and of every segment, with the number of samples. The
collector adds nothing to the hot path - the self-test polls the lists, which keep a time with every row.
"""
from __future__ import annotations

import collections
import math
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean
from typing import Final, TypeAlias

from proto import LAT_NONE, nearest_rank

Lat: TypeAlias = tuple[int, int, int, int]               # (receive ns, phone µs, bt µs, net µs) from rx_net
Row: TypeAlias = tuple[int | None, int, int, int]       # (bt | None, phone, net, pc) µs

WINDOW_S: Final = 5.0
MIN_SAMPLES: Final = 10
BUTTON_KEEP: Final = 100
SAMPLE_KEEP: Final = 8000
MAX_PC_US: Final = 1_000_000
P95: Final = 0.95
NS_PER_S: Final = 1_000_000_000
_lock = threading.Lock()
_samples: collections.defaultdict[int, collections.deque[tuple[int, *Row]]] = collections.defaultdict(
    lambda: collections.deque(maxlen=SAMPLE_KEEP))        # slot -> (time ns, bt, phone, net, pc)
_buttons: collections.defaultdict[int, collections.deque[tuple[int, *Row]]] = collections.defaultdict(
    lambda: collections.deque(maxlen=BUTTON_KEEP))        # slot -> (time ns, bt, phone, net, pc)


@dataclass(frozen=True, slots=True)
class Summary:
    """Latency of a window of samples: the total (mean, p95, max) and the mean of each segment."""

    avg: float            # mean of the total [ms]
    p95: float            # 95th percentile of the total [ms]
    max: float            # worst sample [ms]
    bt: float | None      # segment means [ms]; bt None = the sender has no pad timestamps
    phone: float
    net: float
    pc: float
    n: int                # number of samples


def _row(lat: Lat, done_ns: int) -> Row | None:
    """Turn lat = (receive ns, phone µs, bt µs, net µs) from rx_net into (bt | None, phone, net, pc), or None.

    The PC segment is the time from the packet receive to `done_ns`. A sample whose PC time is negative or above
    MAX_PC_US is dropped. bt is None when the sender sent no pad timestamp (LAT_NONE).
    """
    arr, phone, bt, net = lat
    pc = (done_ns - arr) // 1000
    if not 0 <= pc < MAX_PC_US:       # the change waited for a virtual pad that did not exist - that is not latency
        return None
    return None if bt == LAT_NONE else bt, phone, net, pc


def add(i: int, lat: Lat, done_ns: int) -> None:
    """Record a sample for slot i: the report with this change reached HIDMaestro at done_ns."""
    if (r := _row(lat, done_ns)) is not None:
        with _lock:
            _samples[i].append((done_ns, *r))


def add_button(i: int, lat: Lat, done_ns: int) -> None:
    """Record a button sample for slot i: the report with a button / D-pad / trigger (threshold) change reached HIDMaestro at done_ns."""
    if (r := _row(lat, done_ns)) is not None:
        with _lock:
            _buttons[i].append((done_ns, *r))


def clear(i: int) -> None:
    """Restart the continuous measurement of a slot (silence, another pad). The button counter stays - see reset_buttons."""
    with _lock:
        _samples.pop(i, None)


def reset_buttons(i: int) -> None:
    """Clear the button samples of slot i (the reset button in the window)."""
    with _lock:
        _buttons.pop(i, None)


def _mean(xs: Sequence[int]) -> float | None:
    """Return the mean of microsecond values in milliseconds, None for an empty list."""
    return fmean(xs) / 1000 if xs else None


def _summarize(rows: Sequence[Row]) -> Summary:
    """Summarise rows of (bt | None, phone, net, pc) µs.

    The total of a row is the sum of its segments (a missing bt counts as 0); p95 uses the nearest-rank method on the
    sorted totals.
    """
    bt, phone, net, pc = zip(*rows, strict=True)
    totals = sorted((b or 0) + p + n + c for b, p, n, c in rows)
    n = len(totals)
    return Summary(avg=fmean(totals) / 1000, p95=totals[max(0, math.ceil(n * P95) - 1)] / 1000, max=totals[-1] / 1000,
                   bt=_mean([b for b in bt if b is not None]), phone=_mean(phone) or 0.0, net=_mean(net) or 0.0, pc=_mean(pc) or 0.0, n=n)


def summary(i: int, now_ns: int | None = None) -> Summary | None:
    """Summarise all changes from the last WINDOW_S; None when there are too few samples.

    That happens when the pad is idle or the sender has no PC clock yet.
    """
    start = (now_ns or time.perf_counter_ns()) - int(WINDOW_S * NS_PER_S)
    with _lock:
        d = _samples.get(i)
        snap = list(d) if d else []       # a plain copy only; filtering outside keeps the network thread's append waiting ~20 us
    rows = [r[1:] for r in snap if r[0] >= start]
    return _summarize(rows) if len(rows) >= MIN_SAMPLES else None


def buttons(i: int) -> Summary | None:
    """Summarise the last BUTTON_KEEP presses / releases; None when there are none yet."""
    with _lock:
        rows = [r[1:] for r in _buttons.get(i, ())]
    return _summarize(rows) if rows else None


@dataclass(frozen=True, slots=True)
class Pct:
    """The distribution of one series of microsecond values, in milliseconds: how many and p50 / p95 / p99 / max."""

    n: int
    p50: float
    p95: float
    p99: float
    max: float


@dataclass(frozen=True, slots=True)
class WindowStats:
    """The latency of a time window: the total and each segment as percentiles. ``bt`` is None when the sender sent no pad timestamps."""

    n: int
    total: Pct
    bt: Pct | None
    phone: Pct
    net: Pct
    pc: Pct


def rows_since(i: int, start_ns: int, buttons_only: bool = False) -> list[tuple[int, *Row]]:
    """Return the samples of slot i that reached the virtual pad after ``start_ns`` (perf_counter_ns), oldest first.

    Each row is ``(time ns, bt | None, phone, net, pc)``; a caller that polls takes the time of the last row as its next start, so no
    sample is counted twice or lost. A plain copy under the lock and the filtering outside it, like summary(): the network thread's
    append must not wait for it. The lists are bounded (SAMPLE_KEEP / BUTTON_KEEP), so a caller that wants a long window polls them
    more often than they fill.

    Args:
        i: The slot.
        start_ns: Only rows newer than this.
        buttons_only: The button / D-pad / trigger changes instead of all changes.
    """
    with _lock:
        d = (_buttons if buttons_only else _samples).get(i)
        snap = list(d) if d else []
    return [r for r in snap if r[0] > start_ns]


def pct_of(values_us: Sequence[int]) -> Pct:
    """Percentiles of microsecond values, in ms (the nearest-rank method, as summary()); at least one value."""
    v = sorted(values_us)
    return Pct(len(v), nearest_rank(v, 50) / 1000, nearest_rank(v, 95) / 1000, nearest_rank(v, 99) / 1000, v[-1] / 1000)


def window_stats(rows: Sequence[Row]) -> WindowStats | None:
    """Percentiles of the total and of every segment of ``rows`` (a missing bt counts as 0 in the total); None for no rows."""
    if not rows:
        return None
    bt, phone, net, pc = zip(*rows, strict=True)
    bts = [b for b in bt if b is not None]
    return WindowStats(n=len(rows), total=pct_of([(b or 0) + p + n + c for b, p, n, c in rows]), bt=pct_of(bts) if bts else None,
                       phone=pct_of(phone), net=pct_of(net), pc=pct_of(pc))
