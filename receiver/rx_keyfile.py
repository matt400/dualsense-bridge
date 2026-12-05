"""Receiver: the paired key file (paired.json) on Windows - encrypted with DPAPI and readable by administrators only.

pairing.save_key makes the file 0600, which Windows ignores: the file inherits the receiver folder's permissions ("Users:
read" after rx_winapi.harden_dir), so any program started without elevation could read the HMAC key and then send
packets as the sender. On Windows the receiver stores the key here instead:

  - the file gets its own protected DACL (nothing inherited): SYSTEM and Administrators only, owner Administrators
    (rx_winapi.write_private creates it with that descriptor, so it is never readable by others, not even for a moment);
  - the key in it is encrypted with DPAPI for this computer, with fixed entropy: a copy of the file (a backup, a synced
    folder, another disk) is useless on another PC. On this PC DPAPI is not the barrier (any account could decrypt the
    blob) - the ACL is.

A file written before (the plain "key" field) or one that lost its ACL ("Secure folder" resets the permissions of the
whole repository) is rewritten the protected way by secure(): at startup and after hardening. Not elevated, the receiver
still saves the key (DPAPI, the folder's permissions) and Settings -> Security reports it (rx_security, "keyfile").

  load()          the key from the file: the DPAPI field or the plain one (older files, other systems)
  save()          store the key; outside Windows pairing.save_key
  secure()        rewrite a plain or readable file the protected way (elevated only)
  exposed()       whether the file is plain or readable without elevation
  private_sddl()  whether an owner + DACL in SDDL lets only SYSTEM / Administrators in
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import re
import time
from typing import Final

import pairing
from fileio import read_json_object, write_file

FIELD: Final = "key_dpapi"                        # base64 of the DPAPI blob
ENTROPY: Final = b"controller-udp-bridge paired key"
# Trustees that may hold access: SYSTEM and Administrators (SDDL aliases and the SIDs they stand for).
ADMIN_TRUSTEES: Final = frozenset({"SY", "BA", "S-1-5-18", "S-1-5-32-544"})
DENY_ACES: Final = frozenset({"D", "OD", "XD"})   # ACE types that only take access away
ACE_TRUSTEE: Final = 5                            # "type;flags;rights;object guid;inherit guid;trustee"
_OWNER_RE: Final = re.compile(r"O:([^:()]+?)(?=[GDS]:|$)")
_DACL_RE: Final = re.compile(r"D:([A-Z_]*)((?:\([^)]*\))*)")
_ACE_RE: Final = re.compile(r"\(([^)]*)\)")


def _windows() -> bool:
    """True on Windows (a function, so the Linux tests can take the Windows path with fake WinAPI calls)."""
    return os.name == "nt"


def _decrypt(value: object) -> str | None:
    """Return the key from the DPAPI field, or None (not base64, cannot be decrypted here, not text)."""
    import rx_winapi
    if not isinstance(value, str):
        return None
    try:
        return rx_winapi.dpapi_unprotect(base64.b64decode(value, validate=True), ENTROPY).decode("ascii")
    except (binascii.Error, OSError, UnicodeDecodeError):
        return None


def load(path: str) -> str:
    """Return the paired key from ``path``, or "" when there is no file, pairing is off (path "") or the file is unusable."""
    if not path:
        return ""
    if not _windows():
        return pairing.load_key(path)
    try:
        obj = read_json_object(path)
    except FileNotFoundError:
        return ""
    except (OSError, ValueError, RecursionError) as e:
        print(f"Paired key {path} unreadable ({e}) - running without it; pair again from the receiver window")
        return ""
    key = _decrypt(obj[FIELD]) if FIELD in obj else obj.get("key")
    if not pairing.valid_key(key):
        print(f"Paired key {path} has no valid key (or it was encrypted on another PC) - running without it; "
              "pair again from the receiver window")
        return ""
    return key


def save(path: str, key: str) -> None:
    """Store the key in ``path`` (Windows: DPAPI, and a file only administrators can read when elevated).

    Raises:
        OSError: The key could not be encrypted or written.
    """
    if not _windows():
        pairing.save_key(path, key)
        return
    import rx_winapi
    blob = base64.b64encode(rx_winapi.dpapi_protect(key.encode("ascii"), ENTROPY)).decode("ascii")
    data = json.dumps({FIELD: blob, "paired": int(time.time())}, indent=2) + "\n"
    if rx_winapi.is_admin():
        rx_winapi.write_private(path, data.encode("utf-8"))
    else:       # the descriptor in PRIVATE_SDDL needs Administrators in the token: the folder's permissions, reported
        write_file(path, data)
        print(f"Security: not elevated - {path} keeps the folder's permissions (programs without elevation can read it)")


def private_sddl(sddl: str) -> bool:
    """Tell whether an SDDL owner + DACL lets only SYSTEM and Administrators in.

    The owner must be one of them (an owner can always rewrite the DACL), the DACL must be protected (P: nothing inherited
    later from the folder) and every ACE that grants something must name one of them. Anything not understood is "no".
    """
    owner, dacl = _OWNER_RE.search(sddl), _DACL_RE.search(sddl)
    if owner is None or owner[1] not in ADMIN_TRUSTEES or dacl is None or "P" not in dacl[1]:
        return False
    for ace in _ACE_RE.findall(dacl[2]):
        fields = ace.split(";")
        if len(fields) <= ACE_TRUSTEE:
            return False
        if fields[0] not in DENY_ACES and fields[ACE_TRUSTEE] not in ADMIN_TRUSTEES:
            return False
    return True


def exposed(path: str) -> bool | None:
    """Tell whether the key file can be read without elevation, or holds the key in plain text.

    Returns:
        True = plain or readable by others, False = protected or no file (or not Windows), None = unknown (the receiver
        cannot read the file or its permissions: not elevated and the file is protected - nothing to report).
    """
    if not path or not _windows() or not os.path.exists(path):
        return False
    import rx_winapi
    if (sddl := rx_winapi.file_sddl(path)) is None:
        return None
    if not private_sddl(sddl):
        return True
    try:
        return FIELD not in read_json_object(path)
    except (OSError, ValueError, RecursionError):
        return None


def secure(path: str) -> bool:
    """Rewrite a plain or readable key file the protected way; returns True when it was rewritten.

    Elevated Windows only (the descriptor needs Administrators). The key is read and stored again: a file whose key is
    not valid is left alone (load() already said why).
    """
    if not _windows():
        return False
    import rx_winapi
    if not rx_winapi.is_admin() or exposed(path) is not True or not (key := load(path)):
        return False
    try:
        save(path, key)
    except OSError as e:
        print(f"Security: cannot protect the paired key {path}: {e}")
        return False
    print(f"Security: the paired key {path} is now encrypted (DPAPI) and readable by administrators only")
    return True
