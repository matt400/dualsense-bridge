"""Sender: the pad battery poll (sender_streams.stream_battery) - DualSense sysfs entry by MAC, other pads by lookup, errors.
    python3 tests/test_pad_battery_poll_tx.py sender"""
import asyncio, os, sys, tempfile
sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
import sender_config; sender_config.init(["127.0.0.1"])
import sender_streams as ST
from proto import BATT_UNKNOWN, STATE_CHARGING
from sender_config import C

from chk import check, fails

C.BATT_POLL_S = 0.01
root = tempfile.mkdtemp()


class Ctrl:
    """The fields stream_battery reads and writes."""

    def __init__(self, key: str | None, plan: object = None) -> None:
        self.key, self.plan, self.pad_dev = key, plan, object()
        self.batt, self.flags = -1, -1


def entry(path: str, capacity: object, status: str) -> None:
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, "capacity"), "w") as f:
        f.write(f"{capacity}\n")
    with open(os.path.join(path, "status"), "w") as f:
        f.write(f"{status}\n")


async def poll(c: Ctrl, rounds: int = 3) -> None:
    """Run the poll for a few rounds, then stop it."""
    task = asyncio.create_task(ST.stream_battery(c))
    await asyncio.sleep(C.BATT_POLL_S * rounds)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


# ---------- a DualSense: the entry is named after its MAC (lower case) ----------
ST.BATTERY_PATH = os.path.join(root, "ps-controller-battery-")
entry(ST.BATTERY_PATH + "aa:bb:cc:dd:ee:ff", 64, "Discharging")
c = Ctrl("AA:BB:CC:DD:EE:FF")
asyncio.run(poll(c))
check((c.batt, c.flags) == (64, 0), f"DualSense: percent from the MAC entry, not charging: {(c.batt, c.flags)}")

entry(ST.BATTERY_PATH + "aa:bb:cc:dd:ee:ff", 140, "Full")
asyncio.run(poll(c))
check((c.batt, c.flags) == (100, STATE_CHARGING), f"full counts as charging, a bad percent is clamped: {(c.batt, c.flags)}")

entry(ST.BATTERY_PATH + "aa:bb:cc:dd:ee:ff", "n/a", "Charging")
asyncio.run(poll(c))
check((c.batt, c.flags) == (BATT_UNKNOWN, 0), "an unreadable value: unknown, not charging")

c = Ctrl(None)
asyncio.run(poll(c))
check((c.batt, c.flags) == (BATT_UNKNOWN, 0), "no MAC yet (USB pad): no entry - unknown")

# ---------- another pad: the entry is looked up until it appears, then kept ----------
lookups: list[int] = []
found: list[str | None] = [None]


def battery_dir(_dev: object) -> str | None:
    lookups.append(1)
    return found[0]


ST.padtype.battery_dir = battery_dir
c = Ctrl("11:22:33:44:55:66", plan=object())
asyncio.run(poll(c))
check(len(lookups) >= 2 and c.batt == BATT_UNKNOWN, "no entry yet: unknown, looked up again on every round")

xbox = os.path.join(root, "xbox-battery")
entry(xbox, 30, "Charging")
found[0] = xbox
lookups.clear()
asyncio.run(poll(c, rounds=5))
check((c.batt, c.flags) == (30, STATE_CHARGING) and len(lookups) == 1, f"found once, then read without more lookups: {len(lookups)}")

# ---------- the files are read in a worker thread, never on the event loop ----------
import threading
readers: list[str] = []
real_read = ST.read_battery


def spy(path: str | None) -> tuple[int, int]:
    readers.append(threading.current_thread().name)
    return real_read(path)


ST.read_battery = spy
asyncio.run(poll(c))
ST.read_battery = real_read
check(readers and threading.main_thread().name not in readers, f"sysfs read off the loop thread: {set(readers)}")
sys.exit(1 if fails else 0)
