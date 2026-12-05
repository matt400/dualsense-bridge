"""Receiver: the haptics audio ring takes a window of any size without changing its own size.

A bytearray slice assigned more bytes than it spans grows the array: a window larger than the ring (or an n larger than the
view) would have resized it and broken every index. It only held because HIDMaestro's copy buffer (64 KB) is smaller.
    python3 tests/test_haptics_ring_window.py receiver"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_haptics as H

from chk import check, fails

FRAME = 8                                           # 4 channels x 16 bit


def pattern(n: int, start: int = 0) -> bytes:
    return bytes((start + k) & 0xFF for k in range(n))


lk = H.Link(0, send=lambda *a: None)

# a window larger than the ring: the newest RING_BYTES stay, the position moves by all of it
big = pattern(H.RING_BYTES * 5 // 2 + 3 * FRAME)
lk.write(memoryview(big), len(big))
check(len(lk._ring) == H.RING_BYTES, f"the ring keeps its size ({len(lk._ring)})")
check(lk.written == len(big), "the write position moved by the whole window")
data, r = lk.read_from(0)                           # a reader that was lapped skips to the newest half, on a frame boundary
check(data is not None and r == len(big) and data == big[len(big) - len(data):], "the reader gets the newest audio, in order")
check((len(big) - len(data)) % FRAME == 0, "skipped on a frame boundary")

# n larger than the view: only what the view holds is taken
w0 = lk.written
short = pattern(64, 7)
lk.write(memoryview(short), 1000)
check(len(lk._ring) == H.RING_BYTES and lk.written == w0 + 64, "n is cut to the view (64 bytes, not 1000)")
data, _r = lk.read_from(w0)
check(data == short, "and those bytes are the ones written")

# an ordinary wrap still works
w0 = lk.written
k = H.RING_BYTES - (w0 & H.RING_MASK) + 16          # crosses the end of the ring
win = pattern(k, 3)
lk.write(memoryview(win), k)
data, _r = lk.read_from(w0)
check(len(lk._ring) == H.RING_BYTES and data == win[:len(data)] and len(data) == k // FRAME * FRAME, "a window across the ring end")

print("HAPTICS RING WINDOW", "OK" if not fails else f"FAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
