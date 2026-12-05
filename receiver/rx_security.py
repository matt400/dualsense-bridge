"""Receiver: security settings check - warnings in the log at startup and the Settings -> Security card.

  code_exposed() an elevated receiver whose code (or .git) a regular user can change - the updater refuses git then
  issues()       list of problems (Issue): no HMAC key, DSU server reachable from the network, receiver or Python folder
                 or an own HIDMaestro.Core.dll (Settings -> Pads) writable without administrator rights (the receiver runs
                 as administrator - an ordinary program could replace code that the autostart task launches with the
                 highest privileges)
  log_issues()   warnings in the event log (receiver startup)
  harden()       make the receiver folder - and, in a git checkout, the whole repository with its .git - writable by
                 administrators only (rx_winapi.harden_dir). The updater runs git as administrator in the repository root:
                 a user-writable .git (hooks, config) would be code that runs as administrator at the next fetch.

Details and recommendations: docs/SECURITY.md.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from types import ModuleType
from typing import Final

from rx_config import HERE, C
from rx_i18n import _

LOCAL_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})


@dataclass(frozen=True, slots=True)
class Issue:
    """One security problem: a stable code for tests and the log, and the text shown in the window."""

    code: str        # key / dsu / folder / python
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
                                  "wyłączone, a nadajnik odrzuca z sieci aktualizację i wyłączanie padów. Sparuj nadajnik poniżej "
                                  "albo ustaw ten sam klucz (key) w receiverze i w nadajniku.")))
    if C.DSU_BIND not in LOCAL_HOSTS:
        out.append(Issue("dsu", _("Serwer DSU jest dostępny z sieci (dsu_bind): każdy w sieci lokalnej widzi ruchy "
                                  "i przyciski padów. Ustaw dsu_bind = \"127.0.0.1\", jeśli emulator działa na tym "
                                  "komputerze.")))
    w = _winapi()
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
        return True, _("Folder zabezpieczony - zapis tylko dla administratorów")
    print(f"Security: hardening {target} failed: {err}")
    return False, _("Nie udało się zabezpieczyć folderu: {err}").format(err=err)
