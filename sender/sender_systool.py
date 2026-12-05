"""Sender: the full path of a system program, looked up only in the system's own folders, never in PATH.

The sender runs as root. A program started by its bare name is looked up in PATH, and a PATH that holds a folder a user can
write to (a manual ``doas python3 sender_controller.py`` that kept the user's environment, a distribution that puts
/usr/local/bin first and lets a group write there) would run that user's file as root. The tools (busctl, bluetoothctl,
hciconfig, ip) therefore come from the fixed folders below, which only root can change.
"""
from __future__ import annotations

import os
from typing import Final

SYSTEM_DIRS: Final = ("/usr/sbin", "/usr/bin", "/sbin", "/bin")


def system_tool(name: str, dirs: tuple[str, ...] = SYSTEM_DIRS) -> str:
    """Return the full path of the program ``name`` from the first of ``dirs`` that has it.

    A program that is in none of them gets the path in /usr/bin anyway: starting it fails with FileNotFoundError, which
    the callers already handle as "the tool is not installed".
    """
    for folder in dirs:
        path = os.path.join(folder, name)
        if os.access(path, os.X_OK):
            return path
    return os.path.join("/usr/bin", name)
