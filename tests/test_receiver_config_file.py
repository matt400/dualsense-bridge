"""Receiver: the config file and the log file at startup (rx_config.init).
  - log rotation with the file held by another process (Windows: the old receiver after a restart) keeps file logging on
  - receiver.toml next to the receiver loads without --config; --config "" means no file
    python3 tests/test_receiver_config_file.py receiver"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                              # noqa
import rx_config
from chk import check, fails

log = os.path.join(TMP, "rx.log")
with open(log, "w") as f:
    f.write("x" * 1_100_000)
log_cfg = os.path.join(TMP, "log.json")
with open(log_cfg, "w") as f:
    json.dump({"log_file": log}, f)
def busy(*a):
    raise PermissionError(32, "file in use by another process")
real_replace, real_stdout, real_stderr = os.replace, sys.stdout, sys.stderr
os.replace = busy
try:
    handle = rx_config.init(["--config", log_cfg]).log_handle
finally:
    os.replace = real_replace
    sys.stdout, sys.stderr = real_stdout, real_stderr
check(handle is not None and handle.name == log, "a failed log rotation does not turn file logging off")
if handle is not None:
    handle.close()

cfg_dir = os.path.join(TMP, "rxdir")
os.makedirs(cfg_dir, exist_ok=True)
with open(os.path.join(cfg_dir, "receiver.toml"), "w") as f:
    f.write("pads = 3\n")
real_here = rx_config.HERE
rx_config.HERE = cfg_dir
try:
    check(rx_config.init([]).NUM_PADS == 3, "receiver.toml next to the receiver loaded without --config")
    check(rx_config.init(["--config", ""]).NUM_PADS == 4, '--config "" skips receiver.toml')
    rx_config.HERE = TMP
    check(rx_config.default_config() is None and rx_config.init([]).NUM_PADS == 4, "no receiver.toml - default values")
finally:
    rx_config.HERE = real_here
    rx_config.init(["--pads", "2", "--remap-file", C.REMAP_PATH])     # the test configuration back

print("FAILURES:" if fails else "ALL OK", *fails, sep="\n" if fails else " ")
sys.exit(1 if fails else 0)
