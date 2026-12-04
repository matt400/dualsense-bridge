"""Receiver: the dependency lock - requirements.txt pins every package with hashes, covers requirements.in, and the updater
installs it hash-checked, wheels only (pip runs as administrator).
    python3 tests/test_dependency_lock.py receiver"""
import os
import re
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
import rx_update as U

from chk import check, fails

HERE = os.path.abspath(sys.argv[1])


def names(path):
    """Return {normalised name: the requirement block} of a requirements file (continuation lines joined)."""
    with open(path, encoding="utf-8") as f:
        text = re.sub(r"\\\n", " ", f.read())
    out = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            name = re.split(r"[=<>!~ ;\[]", line, maxsplit=1)[0]
            out[re.sub(r"[-_.]+", "-", name).lower()] = line
    return out


lock = names(os.path.join(HERE, "requirements.txt"))
wanted = names(os.path.join(HERE, "requirements.in"))
check(lock, "requirements.txt is not empty")
for name, line in lock.items():
    check(re.search(r"==\S+", line) is not None, f"{name}: an exact version ({line[:60]})")
    check("--hash=sha256:" in line, f"{name}: at least one SHA-256 hash")
missing = set(wanted) - set(lock)
check(not missing, f"every package from requirements.in is in the lock: missing {sorted(missing)}")

cmd = U.pip_install_cmd("/repo")
check(cmd[1:6] == ["-E", "-s", "-m", "pip", "install"] and "--require-hashes" in cmd and cmd[cmd.index("--only-binary") + 1] == ":all:",
      f"the updater installs hash-checked wheels only, without the user's site-packages / PYTHON* variables: {cmd}")
check(cmd[-1].replace("\\", "/").endswith("receiver/requirements.txt"), "from the lock file")

if fails:
    sys.exit(1)
print("DEPENDENCY LOCK OK")
