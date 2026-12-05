"""Receiver: security settings check - warnings in the log at startup and the Settings -> Security card.

  code_exposed() an elevated receiver whose code (or .git) a regular user can change - the updater refuses git then
  issues()       list of problems (Issue): no HMAC key, the paired key file readable without elevation (rx_keyfile), DSU
                 server reachable from the network, receiver or Python folder or an own HIDMaestro.Core.dll (Settings ->
                 Pads) writable without administrator rights (the receiver runs as administrator - an ordinary program
                 could replace code that the autostart task launches with the highest privileges)
  log_issues()   warnings in the event log (receiver startup)
  clean_environment()  drop the variables of the user's environment that make an administrator process load or run code
                 chosen by the user (git / pip / .NET / OpenSSL settings) - called once at startup when elevated
  harden()       make the receiver folder - and, in a git checkout, the whole repository with its .git - writable by
                 administrators only (rx_winapi.harden_dir), then protect the paired key file again (the reset gave it
                 the folder's permissions). The updater runs git as administrator in the repository root: a
                 user-writable .git (hooks, config) would be code that runs as administrator at the next fetch.

Details and recommendations: docs/SECURITY.md.
"""
from __future__ import annotations

import os
import sys
from collections.abc import MutableMapping
from dataclasses import dataclass
from types import ModuleType
from typing import Final

import rx_keyfile
from rx_config import HERE, C
from rx_i18n import _

LOCAL_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})
# An elevated process gets the user's environment, and any program of the user can change it (HKCU\Environment). Variables
# with these prefixes make a program this process starts or loads run code of the user's: git (GIT_CONFIG_*, GIT_EXEC_PATH,
# GIT_ASKPASS), Git Credential Manager, pip (PIP_*), .NET / pythonnet (DOTNET_STARTUP_HOOKS, DOTNET_ROOT, CORECLR_PROFILER,
# COMPlus_*, PYTHONNET_*), OpenSSL (OPENSSL_CONF loads modules; SSL_CERT_* trust another CA). Upper case: the names in
# os.environ on Windows are.
UNSAFE_ENV_PREFIXES: Final = ("GIT_", "GCM_", "PIP_", "DOTNET_", "COMPLUS_", "CORECLR_", "COR_", "PYTHONNET_", "OPENSSL_",
                              "SSL_CERT_")
UNSAFE_ENV_NAMES: Final = frozenset({"SSH_ASKPASS", "CURL_CA_BUNDLE", "REQUESTS_CA_BUNDLE"})
# git reads ~/.gitconfig (and ~/.config/git/config) from the user's profile: core.hooksPath, core.fsmonitor, core.sshCommand,
# credential helpers there would run as administrator. GIT_CONFIG_GLOBAL replaces both files ("/dev/null": Git for Windows
# maps it to NUL, and a path it cannot find is skipped as well); the system file (Program Files)
# stays. ssh (a git remote over SSH) would read ~/.ssh/config (ProxyCommand) - "-F none" reads no config file.
SAFE_ENV: Final = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_SSH_COMMAND": "ssh -F none"}


@dataclass(frozen=True, slots=True)
class Issue:
    """One security problem: a stable code for tests and the log, and the text shown in the window."""

    code: str        # key / keyfile / dsu / folder / python / dll / flags
    text: str        # user-facing description (translated)


def code_dir() -> str:
    """Folder holding the receiver's source files."""
    return HERE


def repo_root() -> str | None:
    """Return the git repository root (the parent of the code folder), or None when the receiver is not in a checkout.

    The update runs git as administrator in this folder (gitupdate.git, cwd=root), so the root and its .git belong to the
    code that has to be protected - not only receiver/. A copy without .git (a zip) has no such parent to protect: its
    parent folder is just some folder (e.g. Downloads) and must not be touched.
    """
    root = os.path.dirname(code_dir())
    return root if os.path.exists(os.path.join(root, ".git")) else None


def protected_paths() -> list[str]:
    """Return the paths that must not be writable by a regular user: the repository root and its .git, else the code folder."""
    root = repo_root()
    return [root, os.path.join(root, ".git")] if root else [code_dir()]


def python_dir() -> str:
    """Folder of the running Python interpreter."""
    return os.path.dirname(os.path.abspath(sys.executable))


def _winapi() -> ModuleType | None:
    """Return rx_winapi on Windows, None elsewhere (the ownership checks only make sense on Windows)."""
    if os.name != "nt":
        return None
    import rx_winapi
    return rx_winapi


def own_dll_paths() -> list[str]:
    """Return the own HIDMaestro DLL chosen in Settings -> Pads and its folder ([] = the downloaded one is used).

    The DLL is loaded into the elevated receiver and installs a driver; its folder also holds the dependencies loaded next to
    it, so a folder a regular user can write to is as bad as the file itself.
    """
    import rx_hm
    import rx_settings
    if not (cfg := rx_settings.cur.vpad.hm_dll):
        return []
    dll = rx_hm.candidates(cfg)[0]
    return [dll, os.path.dirname(os.path.abspath(dll))]


def code_exposed() -> bool:
    """Tell whether an elevated receiver runs code that a regular user can change (owner or write permission).

    True only when it is known: an elevated receiver on Windows and a protected path that is owned by someone else or
    writable by ordinary users (rx_winapi.code_exposed). Not elevated, not Windows or unknown -> False (nothing to protect
    from: the receiver itself has no more rights than the user).
    """
    w = _winapi()
    if w is None or not w.is_admin():
        return False
    return any(w.code_exposed(path) is True for path in protected_paths())


def issues() -> list[Issue]:
    """Collect the current security problems.

    Key and DSU checks work everywhere; the folder and Python checks (owner and write permissions) run only on Windows when
    the receiver is elevated (an unknown answer is not reported).
    """
    out: list[Issue] = []
    if not C.KEY:
        out.append(Issue("key", _("Brak klucza HMAC: mysz z touchpada, akcje systemowe padów, tryb konsoli i dźwięk do pada są "
                                  "wyłączone, a nadajnik odrzuca z sieci aktualizację, wyłączanie padów i ustawienia "
                                  "Wake-on-LAN. Sparuj nadajnik poniżej albo ustaw ten sam klucz (key) w receiverze i w nadajniku.")))
    if C.DSU_BIND not in LOCAL_HOSTS:
        out.append(Issue("dsu", _("Serwer DSU jest dostępny z sieci (dsu_bind): każdy w sieci lokalnej widzi ruchy "
                                  "i przyciski padów. Ustaw dsu_bind = \"127.0.0.1\", jeśli emulator działa na tym "
                                  "komputerze.")))
    w = _winapi()
    if w is not None and rx_keyfile.exposed(C.PAIR_FILE) is True:     # not elevated too: that is when it stays readable
        out.append(Issue("keyfile", _("Plik klucza parowania ({file}) mogą odczytać programy uruchomione bez uprawnień "
                                      "administratora: każdy z nich mógłby podszyć się pod nadajnik. Uruchom receiver jako "
                                      "administrator - zabezpieczy plik przy starcie.").format(file=C.PAIR_FILE)))
    if w is not None and w.is_admin():
        if code_exposed():
            out.append(Issue("folder", _("Folder receivera może zmienić zwykły użytkownik (jest jego właścicielem albo ma "
                                         "prawo zapisu): dowolny program uruchomiony bez uprawnień może podmienić kod, "
                                         "który receiver wykonuje jako administrator. Aktualizacja jest wstrzymana. "
                                         "Użyj „Zabezpiecz folder”.")))
        if w.code_exposed(python_dir()) is True:
            out.append(Issue("python", _("Python jest zainstalowany tylko dla tego użytkownika ({dir}) - jego pliki "
                                         "też można podmienić bez uprawnień. Zainstaluj Pythona dla wszystkich "
                                         "użytkowników (Program Files).").format(dir=python_dir())))
        if any(w.code_exposed(p) is True for p in own_dll_paths()):
            out.append(Issue("dll", _("Własny HIDMaestro.Core.dll (Ustawienia → Pady) leży w folderze, który może zmienić zwykły "
                                      "użytkownik: dowolny program może go podmienić, a receiver wczytuje go jako "
                                      "administrator. Przenieś go do folderu receivera albo wyczyść ścieżkę (wersja "
                                      "pobierana automatycznie jest sprawdzana sumą SHA-256).")))
        if not w.started_safely():
            out.append(Issue("flags", _("Receiver działa jako administrator, ale bez -E -s: Python wczytał pakiety z profilu "
                                        "użytkownika i zmienne PYTHON*, które może zmienić każdy program. Uruchom go "
                                        "ponownie przyciskiem w oknie albo z autostartu (te dodają -E -s same).")))
    return out


def clean_environment(env: MutableMapping[str, str] | None = None) -> list[str]:
    """Remove the user's variables that would run the user's code inside this elevated process or the programs it starts.

    Call it as early as possible (before pythonnet, ssl or git are used): CoreCLR and OpenSSL read the variables when they
    load. Changes to os.environ reach the process environment (putenv), so the loaded libraries and every child see them.

    Args:
        env: The environment to clean (tests); default os.environ.

    Returns:
        The names that were removed (the values are not logged).
    """
    env = os.environ if env is None else env
    removed = [name for name in list(env)
               if name.upper().startswith(UNSAFE_ENV_PREFIXES) or name.upper() in UNSAFE_ENV_NAMES]
    for name in removed:
        del env[name]
    env.update(SAFE_ENV)
    return removed


def protect_elevated() -> None:
    """Clean the environment when the receiver runs as administrator on Windows (see clean_environment); else do nothing."""
    w = _winapi()
    if w is None or not w.is_admin():
        return
    if removed := clean_environment():
        print(f"Security: ignoring user environment variables as administrator: {', '.join(sorted(removed))}")


def log_issues() -> None:
    """Print every current issue and add it to the event log as a warning (called once at receiver startup)."""
    import rx_events as ev
    for i in issues():
        print(f"Security: {i.code}")
        ev.warn(i.text)


def harden() -> tuple[bool, str]:
    """Restrict write access to the receiver folder (in a git checkout: the whole repository) to administrators.

    Returns (ok, message). Works on Windows with an elevated receiver only.
    """
    w = _winapi()
    if w is None or not w.is_admin():
        return False, _("Potrzebne uprawnienia administratora")
    target = repo_root() or code_dir()           # the root's /T pass covers receiver/ and .git too
    ok, err = w.harden_dir(target)
    if ok:
        print(f"Security: {target} is now writable only by administrators")
        rx_keyfile.secure(C.PAIR_FILE)          # icacls /reset gave the key file the folder's permissions (Users: read)
        return True, _("Folder zabezpieczony - zapis tylko dla administratorów")
    print(f"Security: hardening {target} failed: {err}")
    return False, _("Nie udało się zabezpieczyć folderu: {err}").format(err=err)
