"""Sender: configuration (DEFAULTS + CLI arguments) and device constants.

Modules read values from the C object at run time (C.PORT, ...), so init() must be called once at startup,
before anything else starts.
"""
import argparse
import ipaddress
import os
import socket
from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any, Final

from evdev import ecodes as ec

import cfgspec
import pairing
import sender_migrate
import proto
from proto import clamp
from fileio import PERMISSION_BITS, load_config, read_json_object
from sender_opus import DEFAULT_MODE as DEFAULT_OPUS_MODE
from sender_opus import MODES as OPUS_MODES
from sender_opus import COMPLEXITY_AUTO as OPUS_COMPLEXITY_AUTO
from sender_opus import COMPLEXITY_MAX as OPUS_COMPLEXITY_MAX
from sender_opus import OPUS_BYTES_MAX, OPUS_BYTES_MIN

GROUP_OTHER_BITS: Final = 0o077         # chmod bits of "group" and "other"

DEFAULTS: dict[str, Any] = {
    "host": "",                    # the receiver (the PC): an IP or a name; there is no default, so a missing host is an error
    "port": 5005,
    "max_pads": 2,
    "slots_file": "slots.json",    # pad (MAC) -> fixed slot, also across restarts (player 1 / 2 in a game); "" = no memory
    "wol_file": "wol.json",        # Wake-on-LAN and log events - settings from the receiver window; "" = do not save
    "gyro_cal_file": "gyro_cal.json",  # gyro calibration from the receiver window, per pad (MAC); "" = do not save
    "bt_adapter": "auto",          # Bluetooth controller: auto (USB dongle before the built-in one) | builtin | manual (leave as is)
    "bt_file": "bt.json",          # controller chosen in the receiver window (takes precedence over bt_adapter); "" = do not save
    "remote_cfg_file": "remote_cfg.json",   # settings changed in the receiver window (Sender tab, needs the key); "" = no remote changes
    "pair_file": "paired.json",    # the key agreed by pairing with the pad (receiver window); used only without key; "" = no pairing
    "grab_pad": True,
    "grab_touch": True,
    "tap_click": True,
    "tap_max_s": 0.2,
    "tap_max_move": 40,
    "heartbeat_s": 0.05,
    "pad_min_dt": 0.001,           # min gap between state packets (1 ms = 1000 Hz; 4 ms would add up to 3 ms of stick delay); the first one
                                   # after silence goes out at once, changes inside the window merge into one packet at its end; 0 = no
                                   # limit
    "motion_min_dt": 0.001,        # same for motion; gyro/acc samples inside the window are averaged
    "motion_deadband_gyro": 128,
    "motion_deadband_acc": 16,
    "rescan_s": 2.0,               # fallback pad scan; a new pad is detected at once by inotify on /dev/input
    "stick_deadzone": 3,
    "calibrate_s": 1.0,
    "calibrate_max_range": 4096,
    "autobias": True,
    "autobias_s": 1.0,
    "autobias_range": 1024,
    "battery_poll_s": 5.0,
    "touch_coalesce_ms": 2,        # DS4/DSU touch: at most 1 packet per this many ms (0 = every change)
    "touch_deadzone": 2,           # ignore finger changes smaller than this many units (sensor noise)
    "touch_start_move": 5,         # mouse: the cursor only starts moving after this much travel (no jitter on a tap)
    "gestures": True,              # 2 fingers = scroll, a 2-finger tap = right mouse button
    "rumble": "auto",              # rumble: auto (evdev driver and HID report over hidraw together) | evdev | hidraw | off
    "haptics_buffer_ms": 20,       # HD haptics from the game (Bluetooth pad): jitter buffer before the pad [ms]; more = fewer dropouts
    "speaker_buffer_ms": 30,       # the pad's speaker (Bluetooth pad, needs libopus): jitter buffer [ms]; more = fewer dropouts
    "speaker_volume": 100,         # the pad's speaker volume, 0-255
    "speaker_opus_bytes": 80,      # Opus bytes per 10 ms frame (80 = 64 kbit/s); more = better sound, more Bluetooth traffic
    "speaker_opus_mode": "hybrid", # hybrid (clean on the pad) | celt (the old mode: a level dip at every frame edge, a robotic voice)
    "speaker_opus_complexity": -1, # Opus encoder effort 0-10, lower = less CPU on the phone; -1 = automatic (1 for hybrid, 5 for celt)
    "haptics_motors": "haptics",   # a game's motor rumble while haptics play: haptics (haptics win, the motors wait) | rumble (rumble wins)
    "idle_off_min": 15,            # switch the pad off (Bluetooth disconnect) after this many minutes of no use; 0 = never
    "rt_priority": 10,             # SCHED_FIFO with this priority (1-99); 0 = normal scheduler; needs doas
    "low_latency": True,           # CPU without deep sleep + the fastest cores (sender_rt); needs doas
    "cpu_latency_us": 50,          # low_latency: max CPU wake-up time [µs] (deep states sleep up to ~6.5 ms)
    "key": "",
    "stats": False,
}

# constants independent of the configuration
AUTOBIAS_MAX_STEP: Final = 2048
BURST_DELAYS: Final = (0.003, 0.009)    # repeats of a button change (resilience to a lost packet)
MIN_PERIOD_S: Final = 0.01              # the shortest period of a polling loop (heartbeat, pad scan, battery): never a busy loop
SETTLE_S: Final = 0.5                   # how long we wait for the complete set of pad devices (pad+motion+touch)
# evdev axes of the DualSense: left stick x y, L2, right stick x y, R2 - their order is the order of the state packet's axis fields
PAD_ABS: Final = (ec.ABS_X, ec.ABS_Y, ec.ABS_Z, ec.ABS_RX, ec.ABS_RY, ec.ABS_RZ)
STICK_AXES: Final = (ec.ABS_X, ec.ABS_Y, ec.ABS_RX, ec.ABS_RY)
L2_AXIS, R2_AXIS = ec.ABS_Z, ec.ABS_RZ
HAT_AXES: Final = (ec.ABS_HAT0X, ec.ABS_HAT0Y)     # the D-pad: -1, 0, 1
AXIS_MAX: Final = 255                   # the pad reports its axes as 0..255
STICK_CENTER: Final = 128
TOUCH_W, TOUCH_H = proto.TOUCH_MAX_X, proto.TOUCH_MAX_Y   # the touch packet's scale (the DualSense touchpad)
IDLE_TP: Final = ((0, 0, 0, 0), (0, 0, 0, 0))     # the touch packet with no finger down
NEUTRAL_PAD: Final = (STICK_CENTER, STICK_CENTER, 0, STICK_CENTER, STICK_CENTER, 0)
# Everything a failing or fake evdev device can raise when asked for an axis: the device is going away (OSError), is not an
# evdev device at all (tests, another platform) or lacks the axis (AttributeError / KeyError).
DEVICE_READ_ERRORS: Final = (OSError, AttributeError, TypeError, ValueError, KeyError)

US_PER_S: Final = 1_000_000             # evdev event times are seconds + microseconds
RUMBLE_MODES: Final = ("auto", "evdev", "hidraw", "off")
HAPTICS_MOTORS_MODES: Final = ("haptics", "rumble")
BYTE_MAX: Final = 255
SPEAKER_BUFFER_MIN_MS, SPEAKER_BUFFER_MAX_MS = 20, 200    # at least two 10 ms frames; more than 200 ms is a noticeable lip-sync delay
HAPTICS_BUFFER_MIN_MS, HAPTICS_BUFFER_MAX_MS = 10, 200     # one chunk is 10.7 ms; a longer buffer than 200 ms is no longer "feel"
RT_PRIORITY_MAX: Final = 99             # the highest SCHED_FIFO priority
PORT_MAX: Final = 65535                 # the highest UDP port
SECONDS_PER_MINUTE: Final = 60
MS_PER_S: Final = 1000.0

C = SimpleNamespace()
BASE: dict[str, Any] = {}       # the settings as DEFAULTS, the --config file and the CLI flags give them (what "reset" goes back to)
CHANGES: dict[str, Any] = {}    # what the receiver window changed (remote_cfg_file); wins over BASE, only keys of cfgspec.SPECS


def _beside(name: object) -> str:
    """Resolve a file name relative to the sender's folder (the service starts from another directory); "" = disabled.

    Absolute paths and empty names are returned unchanged, so a user can point a file anywhere or switch it off.
    """
    name = str(name or "")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name) if name and not os.path.isabs(name) else name


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the command line (None = sys.argv)."""
    ap = argparse.ArgumentParser(description="DualSense UDP sender")
    # default=None: otherwise the default host would override the host from --config
    ap.add_argument("host", nargs="?", default=None, help="receiver address (the Windows PC): an IP or a host name")
    ap.add_argument("--config", help="configuration file (.toml / .json)")
    ap.add_argument("--key", help="shared HMAC key (packet authentication)")
    ap.add_argument("--stats", action="store_true", default=None, help="print the RTT and report rates every 5 s")
    return ap.parse_args(argv)


def _warn_if_key_exposed(path: str) -> None:
    """Warn when the config file holds the HMAC key but its group / other permission bits are set.

    install-service.sh makes the file 0600. A copy, an editor that recreates the file, or a config migration of an older
    version (it rewrote the file as 0644) can undo that; the key lets anyone on the network send commands to the sender.
    """
    try:
        mode = os.stat(path).st_mode & PERMISSION_BITS
    except OSError:
        return
    if mode & GROUP_OTHER_BITS:
        print(f"WARNING: {path} holds the HMAC key but is readable by other users (mode {mode:o}) - chmod 600 {path}")


def _merge_settings(args: argparse.Namespace) -> dict[str, Any]:
    """Merge the settings, lowest priority first: DEFAULTS, the --config file, the CLI flags (host, --key, --stats).

    The PADKEY environment variable is only a fallback when no key was given. Exits with a message if there is no host.
    """
    if args.config:                    # old default values in the file -> new ones (the user's own settings stay)
        sender_migrate.migrate(args.config)
    cfg = dict(DEFAULTS)
    from_file = load_config(args.config, DEFAULTS)
    cfg.update(from_file)
    if from_file.get("key"):
        _warn_if_key_exposed(args.config)
    for name in ("host", "key", "stats"):
        value = getattr(args, name)
        if value is not None:
            cfg[name] = value
    if not cfg.get("host"):
        raise SystemExit("No receiver host. Pass it as an argument (python sender_controller.py 192.168.1.100) "
                         "or set host in the --config file.")
    if not cfg.get("key"):
        cfg["key"] = os.environ.get("PADKEY", "")
    return cfg


def is_ip(host: str) -> bool:
    """Whether ``host`` is a literal IP address (nothing to re-resolve later when the PC's address changes)."""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def resolve(host: str) -> str:
    """Resolve ``host`` to an IPv4 address (blocking: call from a worker thread inside the event loop).

    Raises:
        OSError: The name cannot be resolved.
    """
    return socket.gethostbyname(host)


def _in_range(name: str, value: object, low: int, high: int | None = None) -> int:
    """Return ``value`` as an int within ``low``..``high``.

    Raises:
        SystemExit: The value is not a whole number or is out of range - said at startup, with the setting's name, instead of
            a bind / slot error somewhere later.
    """
    try:
        number = int(str(value).strip())
    except ValueError:
        raise SystemExit(f"Invalid {name} = {value!r}: a whole number is expected") from None
    if number < low or (high is not None and number > high):
        allowed = f"{low}-{high}" if high is not None else f"at least {low}"
        raise SystemExit(f"Invalid {name} = {number}: it must be {allowed}")
    return number


def _apply_network(cfg: dict[str, Any]) -> None:
    """Receiver address, port, pad limit and the HMAC key; exits with a message for an unresolvable host or a bad port / max_pads."""
    C.HOST = str(cfg["host"]).strip()
    try:
        C.PC_ADDR = resolve(C.HOST)
    except OSError as e:
        raise SystemExit(f"Cannot resolve host {C.HOST!r}: {e}") from None
    C.PORT = _in_range("port", cfg["port"], 1, PORT_MAX)
    C.MAX_PADS = _in_range("max_pads", cfg["max_pads"], 1)
    C.KEY = str(cfg["key"]).encode() if cfg["key"] else b""
    C.KEY_FIXED = bool(C.KEY)           # a key from the configuration / --key / PADKEY: pairing does not replace it


def _apply_files(cfg: dict[str, Any]) -> None:
    """The state files, resolved next to the sender ("" = not saved)."""
    C.SLOTS_FILE = _beside(cfg["slots_file"])
    C.WOL_FILE = _beside(cfg["wol_file"])
    C.GYRO_CAL_FILE = _beside(cfg["gyro_cal_file"])
    C.BT_ADAPTER, C.BT_FILE = str(cfg["bt_adapter"]), _beside(cfg["bt_file"])
    C.REMOTE_CFG_FILE = _beside(cfg["remote_cfg_file"])
    C.PAIR_FILE = _beside(cfg["pair_file"])
    if not C.KEY_FIXED and (paired := pairing.load_key(C.PAIR_FILE)):
        C.KEY = paired.encode()
        print(f"HMAC key from pairing ({C.PAIR_FILE}, {pairing.fingerprint(paired)})")


def _apply_pad_tuning(cfg: dict[str, Any]) -> None:
    """Pad and motion reading: send rate limits, deadbands, calibration, autobias, polling."""
    C.GRAB_PAD = bool(cfg["grab_pad"])
    C.PAD_MIN_DT = max(0.0, float(cfg["pad_min_dt"]))
    # a period of 0 (or less) would turn these loops into a busy loop - and the sender runs under SCHED_FIFO
    C.HEARTBEAT_S = max(MIN_PERIOD_S, float(cfg["heartbeat_s"]))
    C.MOTION_MIN_DT, C.RESCAN_S = float(cfg["motion_min_dt"]), max(MIN_PERIOD_S, float(cfg["rescan_s"]))
    C.DB_GYRO, C.DB_ACC = int(cfg["motion_deadband_gyro"]), int(cfg["motion_deadband_acc"])
    C.STICK_DZ = int(cfg["stick_deadzone"])
    C.CAL_S, C.CAL_MAX_RANGE = float(cfg["calibrate_s"]), int(cfg["calibrate_max_range"])
    C.AUTOBIAS, C.AUTOBIAS_S, C.AUTOBIAS_RANGE = bool(cfg["autobias"]), float(cfg["autobias_s"]), int(cfg["autobias_range"])
    C.BATT_POLL_S = max(MIN_PERIOD_S, float(cfg["battery_poll_s"]))


def _apply_touch(cfg: dict[str, Any]) -> None:
    """Touchpad: grabbing, taps, gestures, coalescing and deadzones."""
    C.GRAB_TOUCH, C.TAP_CLICK = bool(cfg["grab_touch"]), bool(cfg["tap_click"])
    C.TAP_MAX_S, C.TAP_MAX_MOVE = float(cfg["tap_max_s"]), int(cfg["tap_max_move"])
    C.TOUCH_COALESCE_S = max(0.0, float(cfg["touch_coalesce_ms"])) / MS_PER_S
    C.TOUCH_DEADZONE = int(cfg["touch_deadzone"])
    C.TOUCH_START_MOVE = max(0, int(cfg["touch_start_move"]))
    C.GESTURES = bool(cfg["gestures"])


def _apply_runtime(cfg: dict[str, Any]) -> None:
    """Rumble mode, haptics, idle power-off, real-time scheduling and statistics."""
    mode = str(cfg["rumble"]).strip().lower()           # "Auto" in the file is the same as "auto"
    C.RUMBLE = mode if mode in RUMBLE_MODES else "auto"
    motors = str(cfg["haptics_motors"]).strip().lower()
    C.HAPTICS_MOTORS = motors if motors in HAPTICS_MOTORS_MODES else "haptics"
    C.HAPTICS_BUFFER_MS = float(clamp(float(cfg["haptics_buffer_ms"]), HAPTICS_BUFFER_MIN_MS, HAPTICS_BUFFER_MAX_MS))
    C.SPEAKER_BUFFER_MS = float(clamp(float(cfg["speaker_buffer_ms"]), SPEAKER_BUFFER_MIN_MS, SPEAKER_BUFFER_MAX_MS))
    C.SPEAKER_VOLUME = max(0, min(BYTE_MAX, int(cfg["speaker_volume"])))
    C.SPEAKER_OPUS_BYTES = max(OPUS_BYTES_MIN, min(OPUS_BYTES_MAX, int(cfg["speaker_opus_bytes"])))
    opus_mode = str(cfg["speaker_opus_mode"]).strip().lower()
    C.SPEAKER_OPUS_MODE = opus_mode if opus_mode in OPUS_MODES else DEFAULT_OPUS_MODE
    complexity = int(cfg["speaker_opus_complexity"])
    C.SPEAKER_OPUS_COMPLEXITY = complexity if 0 <= complexity <= OPUS_COMPLEXITY_MAX else OPUS_COMPLEXITY_AUTO
    C.IDLE_OFF_S = max(0.0, float(cfg["idle_off_min"])) * SECONDS_PER_MINUTE
    C.RT_PRIORITY = max(0, min(RT_PRIORITY_MAX, int(cfg["rt_priority"])))
    C.LOW_LATENCY, C.CPU_LATENCY_US = bool(cfg["low_latency"]), max(0, int(cfg["cpu_latency_us"]))
    C.STATS = bool(cfg["stats"])


def load_changes(path: str) -> dict[str, Any]:
    """Read the settings changed from the receiver window (remote_cfg_file) and keep the ones that are still allowed.

    The file is {"version": 1, "values": {"haptics_buffer_ms": 40, ...}}. A missing file is nothing changed; a damaged file, an
    unknown key or a value outside the limits of cfgspec is skipped with a message, so a hand-edited file can never stop the
    sender from starting.

    Args:
        path: The file ("" = remote changes are off).

    Returns:
        The checked values by setting name.
    """
    if not path:
        return {}
    try:
        raw = read_json_object(path)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        print(f"Remote config: {path} ignored ({e!r})")
        return {}
    values = raw.get("values")
    if not isinstance(values, dict):
        print(f"Remote config: {path} ignored (expected {{\"values\": {{...}}}})")
        return {}
    out: dict[str, Any] = {}
    for key, value in values.items():
        index = cfgspec.BY_KEY.get(key)
        if index is None:
            print(f"Remote config: {key!r} is not a setting that can be changed from the receiver - skipped")
            continue
        try:
            out[key] = cfgspec.check(cfgspec.SPECS[index], value)
        except ValueError as e:
            print(f"Remote config: {key} = {value!r} skipped ({e})")
    if out:
        print(f"Remote config: {len(out)} setting(s) from {os.path.basename(path)} replace the config file's: {', '.join(sorted(out))}")
    return out


def refresh() -> None:
    """Recompute the run-time values (C.*) from BASE + CHANGES after a change from the receiver window.

    The same functions as at startup do it, so a value is coerced and clamped in one place only. The modules read C.* when they
    need a value; the ones that copy it at the start of a pad or an audio stream take the new value the next time (cfgspec.WHEN_*).
    The network settings (host, port, key) are not touched: they are not on the list of settings that can be changed.
    """
    cfg = {**BASE, **CHANGES}
    _apply_pad_tuning(cfg)
    _apply_touch(cfg)
    _apply_runtime(cfg)
    C.MAX_PADS = max(1, int(cfg["max_pads"]))


def init(argv: Sequence[str] | None = None) -> SimpleNamespace:
    """Build the global configuration object C from DEFAULTS, the config file and the CLI flags (later wins).

    Every value is coerced to its expected type and clamped to a sane range here, once, so the rest of the sender can read
    C.* without any further validation.

    Args:
        argv: The command line without the program name; None = sys.argv[1:].

    Returns:
        The configuration object (the same C every module imports).

    Raises:
        SystemExit: The host is missing or cannot be resolved.
    """
    cfg = _merge_settings(_parse_args(argv))
    BASE.clear()
    BASE.update(cfg)
    CHANGES.clear()
    CHANGES.update(load_changes(_beside(cfg["remote_cfg_file"])))
    cfg = {**cfg, **CHANGES}
    _apply_network(cfg)
    _apply_files(cfg)
    _apply_pad_tuning(cfg)
    _apply_touch(cfg)
    _apply_runtime(cfg)
    return C
