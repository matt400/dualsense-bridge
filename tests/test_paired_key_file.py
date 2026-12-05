"""Receiver: the paired key file on Windows - DPAPI-encrypted, readable by administrators only (rx_keyfile), an older plain
file or one that lost its ACL rewritten when elevated, reported in Settings -> Security otherwise.

The Windows calls are faked: DPAPI as a reversible transform bound to the entropy, the private write as a file plus its SDDL.
    python3 tests/test_paired_key_file.py receiver"""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import pairing
import rx_keyfile as K
import rx_security
import rx_winapi

from chk import check, fails

KEY = "A" * 20 + "b" * 20 + "_-9"               # 43 characters of URL-safe base64, like derive() makes
INHERITED = "O:BAG:SYD:AI(A;ID;FA;;;SY)(A;ID;FA;;;BA)(A;ID;0x1200a9;;;BU)"     # the hardened folder: Users read and execute

# ---------- private_sddl ----------
check(K.private_sddl(rx_winapi.PRIVATE_SDDL), "the descriptor the receiver writes counts as private")
check(K.private_sddl("O:S-1-5-32-544G:SYD:P(A;;FA;;;S-1-5-18)(A;;FA;;;S-1-5-32-544)"), "the same with full SIDs")
check(K.private_sddl("O:BAD:P(A;;FA;;;BA)(D;;FA;;;BU)"), "a deny ACE for Users does not open anything")
check(not K.private_sddl(INHERITED), "inherited 'Users: read' = not private")
check(not K.private_sddl("O:BAD:(A;;FA;;;BA)"), "a DACL that is not protected (the folder could add access later) = not private")
check(not K.private_sddl("O:S-1-5-21-1-2-3-1001D:P(A;;FA;;;BA)"), "owned by a user (who can rewrite the DACL) = not private")
check(not K.private_sddl("O:BAD:NO_ACCESS_CONTROL"), "a NULL DACL (everyone) = not private")
check(not K.private_sddl("O:BAD:P(A;;FR;;;WD)(A;;FA;;;BA)"), "Everyone may read = not private")
check(not K.private_sddl("garbage"), "text that is not SDDL = not private")

# ---------- fake Windows ----------
sddl: dict[str, str] = {}
written: list[str] = []
admin = [True]


def protect(data, entropy):
    return b"DPAPI" + bytes(b ^ entropy[i % len(entropy)] for i, b in enumerate(data))


def unprotect(blob, entropy):
    if not blob.startswith(b"DPAPI"):
        raise OSError("bad blob")
    return bytes(b ^ entropy[i % len(entropy)] for i, b in enumerate(blob[5:]))


def write_private(path, data):
    written.append(path)
    with open(path, "wb") as f:
        f.write(data)
    sddl[path] = rx_winapi.PRIVATE_SDDL


def write_plain(path, data):          # fileio.write_file: a new file inherits the folder's permissions
    sddl[path] = INHERITED
    real_write_file(path, data)


K._windows = lambda: True
rx_winapi.dpapi_protect, rx_winapi.dpapi_unprotect, rx_winapi.write_private = protect, unprotect, write_private
rx_winapi.file_sddl = lambda path: sddl.get(path, INHERITED) if os.path.exists(path) else None
rx_winapi.is_admin = lambda: admin[0]
real_write_file = K.write_file
K.write_file = write_plain
path = os.path.join(TMP, "paired-win.json")


def raw():
    with open(path, encoding="utf-8") as f:
        return f.read()


# ---------- elevated: save, load ----------
K.save(path, KEY)
text = raw()
check(written == [path] and K.FIELD in json.loads(text), "elevated save: the private write with the DPAPI field")
check(KEY not in text and '"key"' not in text, "the key is not in the file in plain text")
check(K.load(path) == KEY and K.exposed(path) is False, "load decrypts it; the file is not exposed")
check(K.secure(path) is False and written == [path], "a protected file is not rewritten at startup")

# ---------- a copy from another PC / damaged ----------
with open(path, "w", encoding="utf-8") as f:
    json.dump({K.FIELD: "ZZZZ"}, f)
check(K.load(path) == "", "a blob DPAPI refuses (another PC) = no key, pair again")

# ---------- an older plain file: rewritten at startup when elevated ----------
pairing.save_key(path, KEY)                 # the format before this change
sddl[path] = INHERITED
check(K.load(path) == KEY, "the older plain format still loads (no pairing again)")
check(K.exposed(path) is True, "plain + Users read = exposed")
admin[0] = False
check(K.secure(path) is False and K.FIELD not in raw(), "not elevated: secure() leaves it (the descriptor needs Administrators)")
admin[0] = True
check(K.secure(path) is True and K.exposed(path) is False and KEY not in raw(), "elevated: rewritten encrypted and private")
check(K.load(path) == KEY, "the same key after the rewrite")

# ---------- the protected DACL with a plain key inside (e.g. copied in by hand) ----------
pairing.save_key(path, KEY)
sddl[path] = rx_winapi.PRIVATE_SDDL
check(K.exposed(path) is True and K.secure(path) is True and K.FIELD in json.loads(raw()), "a plain key in a private file: encrypted too")

# ---------- not elevated: the key still works, Settings -> Security says the file is readable ----------
admin[0] = False
os.remove(path)
K.save(path, KEY)
check(K.FIELD in json.loads(raw()) and K.load(path) == KEY, "not elevated: saved (DPAPI) and usable")
check(K.exposed(path) is True, "...but with the folder's permissions: exposed")
C.PAIR_FILE = path
fake = type("W", (), {"is_admin": staticmethod(lambda: admin[0]), "code_exposed": staticmethod(lambda p: False),
                      "started_safely": staticmethod(lambda: True), "harden_dir": staticmethod(lambda p: (True, ""))})
rx_security._winapi = lambda: fake
found = [i for i in rx_security.issues() if i.code == "keyfile"]
check(len(found) == 1 and path in found[0].text, f"Settings -> Security: the readable key file is reported: {found}")
rx_winapi.file_sddl = lambda p: None                     # protected: a non-elevated receiver cannot even read its ACL
check(not [i for i in rx_security.issues() if i.code == "keyfile"], "unknown (no access) is not reported")
rx_winapi.file_sddl = lambda p: sddl.get(p, INHERITED) if os.path.exists(p) else None

# ---------- "Secure folder" (icacls /reset gives the file the folder's permissions): protected again ----------
admin[0] = True
sddl[path] = INHERITED
ok, _msg = rx_security.harden()
check(ok and K.exposed(path) is False, "after hardening the folder the key file is private again")

# ---------- elsewhere (Linux): pairing.save_key / load_key, as before ----------
K._windows = lambda: False
posix = os.path.join(TMP, "paired-posix.json")
K.save(posix, KEY)
check(json.load(open(posix)).get("key") == KEY and (os.stat(posix).st_mode & 0o777) == 0o600 and K.load(posix) == KEY,
      "outside Windows: the plain 0600 file of pairing.save_key")
check(K.exposed(posix) is False and K.secure(posix) is False, "outside Windows nothing is reported or rewritten")
check(K.load("") == "" and K.exposed("") is False, "pairing off (pair_file = \"\"): no key, nothing to report")

sys.exit(1 if fails else 0)
