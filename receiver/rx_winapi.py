"""Receiver: Windows functions (timer, priority, a single instance, SendInput - keys, rx_hidmouse's fallback - UDP sockets)."""
from __future__ import annotations

import contextlib
import ctypes
import ctypes.wintypes as wt
import ntpath
import os
import socket
import struct
import subprocess
import sys
import threading
from collections.abc import Sequence
from typing import Any, Final

k32 = ctypes.windll.kernel32
user32 = ctypes.windll.user32
_mutex: int | None = None

NO_WINDOW: Final = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # creationflags: a console program without a console window
# What a failing WinAPI call through ctypes raises: a missing export (older Windows / the Linux stubs), a failed call, a bad argument.
_WINAPI_ERRORS: Final = (AttributeError, OSError, TypeError, ctypes.ArgumentError)

TIMER_PERIOD_MS: Final = 1
HIGH_PRIORITY_CLASS: Final = 0x80
SW_SHOWNORMAL: Final = 1
SHELLEXECUTE_MIN_OK: Final = 32               # ShellExecute returns a value above 32 on success
DETACHED_PROCESS: Final = 0x00000008
CREATE_NEW_PROCESS_GROUP: Final = 0x00000200
CREATE_BREAKAWAY_FROM_JOB: Final = 0x01000000
PROCESS_QUERY_LIMITED_INFORMATION: Final = 0x1000
WM_CLOSE: Final = 0x0010
SE_FILE_OBJECT: Final = 1
OWNER_SECURITY_INFORMATION: Final = 1
DACL_SECURITY_INFORMATION: Final = 4
TRUSTEE_IS_SID: Final = 0                       # TRUSTEE_FORM: ptstrName is a PSID
TRUSTEE_IS_WELL_KNOWN_GROUP: Final = 5          # TRUSTEE_TYPE
STD_INPUT_HANDLE: Final = -10
ENABLE_QUICK_EDIT_MODE: Final = 0x40            # selecting text in the console freezes the program while this is on
ENABLE_EXTENDED_FLAGS: Final = 0x80             # needed for the QuickEdit bit to take effect
THREAD_PRIORITY_HIGHEST: Final = 2
PROCESS_POWER_THROTTLING: Final = 4             # PROCESS_INFORMATION_CLASS value
POWER_THROTTLING_VERSION: Final = 1
THROTTLING_EXECUTION_SPEED: Final = 0x1
THROTTLING_IGNORE_TIMER_RESOLUTION: Final = 0x4


def init_process() -> None:
    """A 1 ms timer, high priority, QuickEdit switched off (selecting text in the console would freeze the program)."""
    # best effort: every step is an optimisation, none of them may stop the receiver from starting
    with contextlib.suppress(*_WINAPI_ERRORS):
        ctypes.windll.winmm.timeBeginPeriod(TIMER_PERIOD_MS)
        k32.GetCurrentProcess.restype = k32.GetStdHandle.restype = wt.HANDLE
        k32.SetPriorityClass.argtypes = [wt.HANDLE, wt.DWORD]
        k32.GetConsoleMode.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
        k32.SetConsoleMode.argtypes = [wt.HANDLE, wt.DWORD]
        k32.SetPriorityClass(k32.GetCurrentProcess(), HIGH_PRIORITY_CLASS)
        _no_power_throttling()
        h = k32.GetStdHandle(STD_INPUT_HANDLE)
        m = wt.DWORD()
        if k32.GetConsoleMode(h, ctypes.byref(m)):
            k32.SetConsoleMode(h, (m.value & ~ENABLE_QUICK_EDIT_MODE) | ENABLE_EXTENDED_FLAGS)


APP_ID: Final = "DualSenseBridge.Receiver"


def set_app_id() -> None:
    """A dedicated AppUserModelID.

    Windows treats the window as a separate application, so the taskbar shows the window's icon (the pad), not the
    python.exe / pythonw.exe icon. Call before creating the first window.
    """
    with contextlib.suppress(*_WINAPI_ERRORS):      # best effort: without it the taskbar shows the Python icon
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)


def _no_power_throttling() -> None:
    """Switch off power throttling of the process (Windows 10/11).

    A process with a hidden window (the tray) may be moved into the efficiency mode (EcoQoS) and lose timer resolution,
    which gives random latency spikes. Both mechanisms are switched off (errors ignored on older Windows versions).
    """
    class PowerThrottlingState(ctypes.Structure):
        _fields_ = [("Version", wt.DWORD), ("ControlMask", wt.DWORD), ("StateMask", wt.DWORD)]
    # best effort: an older Windows has no process power throttling control
    with contextlib.suppress(*_WINAPI_ERRORS):
        k32.SetProcessInformation.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
        # we control EXECUTION_SPEED and IGNORE_TIMER_RESOLUTION; StateMask 0 = switched off
        st = PowerThrottlingState(POWER_THROTTLING_VERSION, THROTTLING_EXECUTION_SPEED | THROTTLING_IGNORE_TIMER_RESOLUTION, 0)
        k32.SetProcessInformation(k32.GetCurrentProcess(), PROCESS_POWER_THROTTLING, ctypes.byref(st), ctypes.sizeof(st))


def boost_thread() -> None:
    """Raise the priority of the calling thread (network, virtual pad reports, DSU) - less waiting for the processor."""
    with contextlib.suppress(*_WINAPI_ERRORS):      # best effort: the priority is only an optimisation
        k32.GetCurrentThread.restype = wt.HANDLE
        k32.SetThreadPriority.argtypes = [wt.HANDLE, ctypes.c_int]
        k32.SetThreadPriority(k32.GetCurrentThread(), THREAD_PRIORITY_HIGHEST)


def end_timer() -> None:
    """Give back the 1 ms timer resolution requested by init_process."""
    with contextlib.suppress(*_WINAPI_ERRORS):      # best effort: the period ends with the process anyway
        ctypes.windll.winmm.timeEndPeriod(TIMER_PERIOD_MS)


def uptime_s() -> float | None:
    """Return the seconds since Windows started (GetTickCount64), or None."""
    try:
        k32.GetTickCount64.restype = ctypes.c_uint64
        return int(k32.GetTickCount64()) / 1000
    except (AttributeError, OSError, TypeError):
        return None


class _WTSINFOW(ctypes.Structure):
    """WTSINFOW: session information from WTSQuerySessionInformation (WTSSessionInfo)."""

    _fields_ = [("State", ctypes.c_int), ("SessionId", wt.DWORD), *((n, wt.DWORD) for n in (
                    "IncomingBytes", "OutgoingBytes", "IncomingFrames", "OutgoingFrames", "IncomingCompressedBytes",
                    "OutgoingCompressedBytes")),
                ("WinStationName", wt.WCHAR * 32), ("Domain", wt.WCHAR * 17), ("UserName", wt.WCHAR * 21),
                *((n, ctypes.c_int64) for n in ("ConnectTime", "DisconnectTime", "LastInputTime", "LogonTime", "CurrentTime"))]


WTS_CURRENT_SESSION: Final = 0xFFFFFFFF
WTS_SESSION_INFO: Final = 24


def since_logon_s() -> float | None:
    """Return the seconds since logon to the current Windows session, or None.

    The time since Windows started (uptime_s) misleads: with Fast Startup "Shut down" does not restart the kernel, and
    sleep counts too - it gave an hour even though the receiver started right after logon.
    """
    try:
        wts = ctypes.windll.wtsapi32
        buf, size = ctypes.c_void_p(), wt.DWORD()
        if not wts.WTSQuerySessionInformationW(None, WTS_CURRENT_SESSION, WTS_SESSION_INFO, ctypes.byref(buf),
                                               ctypes.byref(size)):
            return None
        try:
            if not buf.value or size.value < ctypes.sizeof(_WTSINFOW):
                return None
            info = _WTSINFOW.from_address(buf.value)
            logon, now = info.LogonTime, info.CurrentTime        # FILETIME, 100 ns units
        finally:
            wts.WTSFreeMemory(buf)
        return (now - logon) / 1e7 if 0 < logon <= now else None
    except (AttributeError, OSError, TypeError, ValueError):
        return None


MUTEX_NAME: Final = "Local\\DualSenseBridgeReceiver"
ERROR_ACCESS_DENIED: Final = 5
ERROR_ALREADY_EXISTS: Final = 183
SYNCHRONIZE: Final = 0x00100000


def ensure_single_instance() -> None:
    """A second receiver copy (e.g. autostart + a manual launch) exits with a readable message.

    ERROR_ACCESS_DENIED also means "already running": the lock is held by a receiver started as administrator, and an
    unprivileged process does not get full access to it (CreateMutex then returns NULL instead of ERROR_ALREADY_EXISTS)
    - without this check the second copy would start and fail only on the busy UDP port with a misleading message.
    """
    global _mutex
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
        k.CreateMutexW.restype = wt.HANDLE
        _mutex = k.CreateMutexW(None, False, MUTEX_NAME)
        err = ctypes.get_last_error()
        if err == ERROR_ALREADY_EXISTS or (not _mutex and err == ERROR_ACCESS_DENIED):
            print("Another receiver instance is already running - exiting.")
            sys.exit(1)
    except (AttributeError, OSError) as e:
        print(f"Single-instance check failed ({e!r}); continuing without lock.")


def instance_running() -> bool:
    """Tell whether a receiver is already running (the single-instance lock exists) without creating it.

    Before elevating: a second copy must not show a UAC prompt just to exit right after.
    """
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenMutexW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
        k.OpenMutexW.restype = wt.HANDLE
        h = k.OpenMutexW(SYNCHRONIZE, False, MUTEX_NAME)
        if h:
            k32.CloseHandle(h)
            return True
        return ctypes.get_last_error() == ERROR_ACCESS_DENIED     # an administrator's lock: it exists, no access
    except (AttributeError, OSError):
        return False


def release_single_instance() -> None:
    """Release the single-instance lock - without this a new process after a restart would see "already running" and exit."""
    global _mutex
    if _mutex:
        with contextlib.suppress(*_WINAPI_ERRORS):      # best effort: the handle is released with the process anyway
            k32.CloseHandle(_mutex)
        _mutex = None


def is_admin() -> bool:
    """Tell whether the process runs as administrator (always True off Windows: there is no UAC to ask)."""
    if os.name != "nt":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except _WINAPI_ERRORS:
        return False


MAX_PATH: Final = 260


def python_cmd(script: str, *args: str) -> list[str]:
    """The command that runs ``script`` (made absolute) with this interpreter and rx_config.PY_FLAGS."""
    from rx_config import PY_FLAGS
    return [sys.executable, *PY_FLAGS, os.path.abspath(script), *args]


def started_safely() -> bool:
    """Tell whether this process ignores PYTHON* variables and the user's site-packages (rx_config.PY_FLAGS or -I)."""
    return bool(sys.flags.ignore_environment and sys.flags.no_user_site)


def system_dir() -> str:
    r"""The Windows System32 folder as Windows reports it (GetSystemDirectoryW).

    Not %SystemRoot%: an elevated process gets the user's environment too, and a user variable could point a tool the
    receiver runs as administrator (icacls, schtasks, shutdown) at a folder of the user's.
    """
    if os.name == "nt":
        buf = ctypes.create_unicode_buffer(MAX_PATH)
        try:
            n = ctypes.windll.kernel32.GetSystemDirectoryW(buf, MAX_PATH)
        except _WINAPI_ERRORS:
            n = 0
        if 0 < n < MAX_PATH:
            return str(buf.value)
    return r"C:\Windows\System32"


def system_exe(name: str) -> str:
    """The full path of a program in System32 (never looked up through PATH or the current folder)."""
    return ntpath.join(system_dir(), name)


def windows_dir() -> str:
    r"""The Windows folder as Windows reports it (GetSystemWindowsDirectoryW), for the same reason as system_dir()."""
    if os.name == "nt":
        buf = ctypes.create_unicode_buffer(MAX_PATH)
        try:
            n = ctypes.windll.kernel32.GetSystemWindowsDirectoryW(buf, MAX_PATH)
        except _WINAPI_ERRORS:
            n = 0
        if 0 < n < MAX_PATH:
            return str(buf.value)
    return r"C:\Windows"


def open_as_user(url: str) -> None:
    r"""Open a URL (``steam://...``) with its handler running as the user, never as administrator.

    The handler of a URL scheme is looked up in the registry merged with HKCU\Software\Classes, which any program of the
    user can write. os.startfile from the elevated receiver would start whatever command was planted there as
    administrator. Explorer started by an elevated process hands its argument to the running (unelevated) shell and
    exits, so the handler starts with the user's rights - like a click on the link. Without elevation os.startfile is
    the same thing and needs no extra process.

    Raises:
        OSError: Explorer (or the URL) could not be started.
    """
    if os.name == "nt" and not is_admin():
        os.startfile(url)
        return
    subprocess.Popen([ntpath.join(windows_dir(), "explorer.exe"), url], close_fds=True)


def relaunch_admin(cmd: Sequence[str]) -> bool:
    """Run cmd as administrator (ShellExecute "runas" = a UAC prompt).

    Returns:
        True when it started; False after a refusal in UAC.

    Environment variables do not pass through UAC (the new process gets the user's environment).
    """
    sh = ctypes.windll.shell32
    sh.ShellExecuteW.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, ctypes.c_int]
    sh.ShellExecuteW.restype = ctypes.c_void_p
    # always SW_SHOWNORMAL: Windows applies this value to the new process's first ShowWindow - with SW_HIDE (pythonw) the
    # receiver window would not appear after clicking the tray icon; pythonw has no console to show anyway
    r = sh.ShellExecuteW(None, "runas", cmd[0], subprocess.list2cmdline(cmd[1:]), os.getcwd(), SW_SHOWNORMAL)
    return (r or 0) > SHELLEXECUTE_MIN_OK


def relaunch(env: dict[str, str] | None = None, admin: bool = False) -> None:
    """Start a new receiver process with the same arguments (as autostart).

    Call after releasing the ports and the instance lock. env: extra environment variables for the new process (e.g. the
    console mode state). admin: through UAC; a refusal = an ordinary restart (the receiver must not vanish).
    """
    cmd = python_cmd(sys.argv[0], *sys.argv[1:])
    if admin:
        if relaunch_admin(cmd):
            print("Restarting as administrator:", subprocess.list2cmdline(cmd))
            return
        print("Administrator restart declined - restarting normally")
    kw: dict[str, Any] = {"cwd": os.getcwd(), "close_fds": True, "env": {**os.environ, **(env or {})}}
    if os.path.basename(sys.executable).lower().startswith("pythonw"):      # autostart: no console, independent of the old one
        kw.update(creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _spawn(cmd, kw)
    print("Restarting:", subprocess.list2cmdline(cmd))


def _spawn(cmd: Sequence[str], kw: dict[str, Any]) -> None:
    """Start the new receiver outside this process's job object, so it survives the exit of the old one.

    A receiver started by Task Scheduler (autostart) runs inside the task's job object. When the old process exits the
    task ends and Windows kills everything left in the job - the freshly started copy included, so after an update the
    receiver just vanished and had to be started by hand. CREATE_BREAKAWAY_FROM_JOB detaches the child from the job. If
    the job does not allow breakaway, CreateProcess fails with "access denied": then start it the old way (inside the
    job) rather than not at all - this is logged, because such a copy may still be killed.
    """
    flags = kw.get("creationflags", 0)
    try:
        subprocess.Popen(cmd, **{**kw, "creationflags": flags | CREATE_BREAKAWAY_FROM_JOB})
    except OSError as e:
        print(f"Restart: breakaway from the job refused ({e!r}) - starting inside it")
        subprocess.Popen(cmd, **kw)


# ---------------- Mouse (SendInput) ----------------
ULONG_PTR = ctypes.c_size_t
INPUT_MOUSE: Final = 0
INPUT_KEYBOARD: Final = 1
DWORD_MASK: Final = 0xFFFFFFFF


class MOUSEINPUT(ctypes.Structure):
    """MOUSEINPUT of SendInput."""

    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    """KEYBDINPUT of SendInput."""

    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class _InputUnion(ctypes.Union):
    """The anonymous union inside INPUT (mouse or keyboard)."""

    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    """INPUT of SendInput."""

    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _InputUnion)]


INPUT_SIZE = ctypes.sizeof(INPUT)


def send_mouse(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> None:
    """Send one mouse event through SendInput: flags (move / button / wheel), a relative move dx, dy and the wheel data."""
    # mouseData is a DWORD: a negative wheel delta must be passed in two's complement
    inp = INPUT(INPUT_MOUSE, _InputUnion(MOUSEINPUT(dx, dy, data & DWORD_MASK, flags, 0, 0)))
    user32.SendInput(1, ctypes.byref(inp), INPUT_SIZE)


VK_LWIN: Final = 0x5B
VK_MENU: Final = 0x12
VK_SNAPSHOT: Final = 0x2C
VK_G: Final = 0x47
VK_ESCAPE: Final = 0x1B
KEYEVENTF_EXTENDEDKEY: Final = 0x1
KEYEVENTF_KEYUP: Final = 0x2
_EXTENDED = {VK_LWIN, VK_SNAPSHOT}


def send_keys(*vks: int) -> None:
    """A key shortcut (e.g. Win+G): pressed in order, released in reverse order, in a single SendInput."""
    def key(vk: int, up: bool) -> INPUT:
        flags = (KEYEVENTF_EXTENDEDKEY if vk in _EXTENDED else 0) | (KEYEVENTF_KEYUP if up else 0)
        inp = INPUT(INPUT_KEYBOARD)
        inp.ki = KEYBDINPUT(vk, 0, flags, 0, 0)
        return inp
    seq = [key(vk, False) for vk in vks] + [key(vk, True) for vk in reversed(vks)]
    user32.SendInput(len(seq), (INPUT * len(seq))(*seq), INPUT_SIZE)


def foreground_window() -> tuple[int, str | None]:
    """Return (handle, lower-case program name) of the active window: (0, None) without a window, (hwnd, None) without access."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return 0, None
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h:
        return hwnd, None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(len(buf))
        if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return hwnd, None
        return hwnd, ntpath.basename(buf.value).lower() or None
    finally:
        k32.CloseHandle(h)


def foreground_exe() -> str | None:
    """Return the program name (e.g. "eldenring.exe", lower case) of the active window, or None."""
    return foreground_window()[1]


class PROCESSENTRY32W(ctypes.Structure):
    """PROCESSENTRY32W of the Toolhelp process snapshot."""

    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                ("szExeFile", wt.WCHAR * 260)]


TH32CS_SNAPPROCESS: Final = 0x2
INVALID_HANDLE: Final = ctypes.c_void_p(-1).value


def running_exes() -> set[str]:
    """Return the program names (lower case, e.g. "forzahorizon5.exe") of all running processes.

    One Toolhelp snapshot (without opening the processes); raises OSError on an error.
    """
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k.CloseHandle.argtypes = [wt.HANDLE]
    snap = k.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        e = PROCESSENTRY32W(dwSize=ctypes.sizeof(PROCESSENTRY32W))
        out: set[str] = set()
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.add(e.szExeFile.lower())
            ok = k.Process32NextW(snap, ctypes.byref(e))
        return out
    finally:
        k.CloseHandle(snap)


def force_foreground(hwnd: int) -> bool:
    """Bring a window to the foreground from a background process; True when it is in the foreground.

    Windows blocks SetForegroundWindow for programs that have no active window (the taskbar button flashes instead), so:
    first attach to the input queue of the active window's thread (AttachThreadInput), and when that is not enough - tap
    Alt (the last keyboard input "belongs" to us).
    """
    fg = user32.GetForegroundWindow()
    if not hwnd or fg == hwnd:
        return bool(hwnd)
    me = k32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = bool(other and other != me and user32.AttachThreadInput(other, me, True))
    try:
        user32.BringWindowToTop(hwnd)
        done = bool(user32.SetForegroundWindow(hwnd))
    finally:
        if attached:
            user32.AttachThreadInput(other, me, False)
    if not done:
        send_keys(VK_MENU)
        done = bool(user32.SetForegroundWindow(hwnd))
    return done


SW_MINIMIZE: Final = 6
SW_RESTORE: Final = 9


def is_window(hwnd: int) -> bool:
    """Tell whether the handle still names a window (a closed game's handle does not)."""
    return bool(hwnd) and bool(user32.IsWindow(hwnd))


def is_minimized(hwnd: int) -> bool:
    """Tell whether the window is minimised (iconic)."""
    return bool(user32.IsIconic(hwnd))


def show_window(hwnd: int, cmd: int) -> bool:
    """ShowWindowAsync: post the show command to the window's own thread, so a busy or hung game cannot block the caller."""
    return bool(user32.ShowWindowAsync(hwnd, cmd))


def shell_window() -> int:
    """Return the desktop's shell window (explorer's Progman), 0 without a shell."""
    return int(user32.GetShellWindow() or 0)


def _declare_foreground_api() -> None:
    """Declare argument and return types of the window APIs used above (without them ctypes truncates handles on x64)."""
    try:
        user32.GetForegroundWindow.restype = wt.HWND
        user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
        k32.OpenProcess.restype = wt.HANDLE
        k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
        k32.CloseHandle.argtypes = [wt.HANDLE]
        user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        user32.PostMessageW.restype = wt.BOOL
        user32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
        user32.AttachThreadInput.restype = wt.BOOL
        user32.SetForegroundWindow.argtypes = [wt.HWND]
        user32.SetForegroundWindow.restype = wt.BOOL
        user32.BringWindowToTop.argtypes = [wt.HWND]
        user32.BringWindowToTop.restype = wt.BOOL
        k32.GetCurrentThreadId.restype = wt.DWORD
        user32.IsWindow.argtypes = user32.IsIconic.argtypes = [wt.HWND]
        user32.IsWindow.restype = user32.IsIconic.restype = wt.BOOL
        user32.ShowWindowAsync.argtypes = [wt.HWND, ctypes.c_int]
        user32.ShowWindowAsync.restype = wt.BOOL
        user32.GetShellWindow.restype = wt.HWND
    except AttributeError:
        pass


_declare_foreground_api()


def close_window(hwnd: int) -> bool:
    """Post WM_CLOSE to the window (the same as the X button / Alt+F4, but without the keyboard); True when sent."""
    return bool(hwnd) and bool(user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def sleep_pc() -> None:
    """Sleep (S3 / modern standby); hibernation only if Windows is set up that way."""
    ctypes.windll.powrprof.SetSuspendState(False, False, False)


def shutdown_pc(delay_s: int = 10) -> None:
    """A delayed shutdown - until then "shutdown /a" in a console aborts it."""
    exe = system_exe("shutdown.exe")
    subprocess.run([exe, "/s", "/t", str(int(delay_s))], timeout=15, check=False,
                   creationflags=NO_WINDOW)


def send_click(down_flag: int, up_flag: int) -> None:
    """Press and release in one SendInput call (atomic: nothing slips in between DOWN and UP)."""
    arr = (INPUT * 2)(INPUT(INPUT_MOUSE, _InputUnion(MOUSEINPUT(0, 0, 0, down_flag, 0, 0))),
                      INPUT(INPUT_MOUSE, _InputUnion(MOUSEINPUT(0, 0, 0, up_flag, 0, 0))))
    user32.SendInput(2, arr, INPUT_SIZE)


# ---------------- UDP sockets ----------------
def no_connreset(sk: socket.socket) -> None:
    """Windows: an ICMP 'port unreachable' must not break recvfrom (WSAECONNRESET)."""
    # best effort: not every Windows / socket type supports it
    with contextlib.suppress(OSError, AttributeError, ValueError):
        sk.ioctl(socket.SIO_UDP_CONNRESET, False)  # type: ignore[attr-defined]  # missing from typeshed


def recv_timeout(sk: socket.socket, seconds: float) -> None:
    """A blocking socket with a receive timeout in the kernel (SO_RCVTIMEO): recvfrom is a single system call.

    Python's settimeout() does an extra select() before every receive (a non-blocking socket + waiting). On timeout:
    TimeoutError (Windows, WSAETIMEDOUT) or BlockingIOError (Linux, EAGAIN).
    """
    try:
        sk.settimeout(None)
        if os.name == "nt":
            val = struct.pack("I", max(1, round(seconds * 1000)))              # DWORD [ms]
        else:
            val = struct.pack("ll", int(seconds), round(seconds % 1 * 1e6))    # struct timeval
        sk.setsockopt(socket.SOL_SOCKET, socket.SO_RCVTIMEO, val)
    except (OSError, AttributeError, struct.error):
        sk.settimeout(seconds)


def bind_udp(port: int, what: str, rcvbuf: int = 0, host: str = "0.0.0.0") -> socket.socket:
    """Bind a UDP socket (optionally with a bigger receive buffer); on failure print which port (`what`) is taken and exit."""
    sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):     # Windows: without it another process (even a non-admin one) can bind the
        sk.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)    # same port with SO_REUSEADDR and steal packets
    if rcvbuf:
        sk.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, rcvbuf)
    try:
        sk.bind((host, port))
    except OSError as e:
        print(f"Cannot bind UDP {port} ({what}): {e}. Is another receiver / DSU server running?")
        sys.exit(1)
    no_connreset(sk)
    return sk


# ---------------- Permissions of the code folder (the receiver runs as administrator) ----------------
ADMINS: Final = "S-1-5-32-544"
SYSTEM: Final = "S-1-5-18"
USERS: Final = "S-1-5-32-545"
TRUSTED_INSTALLER: Final = "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"
ADMIN_OWNERS: Final = frozenset({ADMINS, SYSTEM, TRUSTED_INSTALLER})


def _security_info_argtypes(adv: Any) -> None:
    """Declare GetNamedSecurityInfoW once for every caller (owner and DACL reads): the out pointers are plain void pointers.

    The argtypes live on the shared function object, so two different declarations could race between threads.
    """
    adv.GetNamedSecurityInfoW.argtypes = [wt.LPCWSTR, ctypes.c_int, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    adv.GetNamedSecurityInfoW.restype = wt.DWORD


def owner_sid(path: str) -> str | None:
    """Return the SID of a file / folder owner ("S-1-5-...") or None (an error, not Windows).

    The owner can always change permissions, so an ordinary user's folder = code that this user (and any of their
    programs) can replace.
    """
    try:
        adv = ctypes.windll.advapi32
        _security_info_argtypes(adv)
        adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.LPWSTR)]
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        owner, sd = ctypes.c_void_p(), ctypes.c_void_p()
        if adv.GetNamedSecurityInfoW(path, SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION, ctypes.byref(owner), None, None, None,
                                     ctypes.byref(sd)):
            return None
        try:
            text = wt.LPWSTR()
            if not adv.ConvertSidToStringSidW(owner, ctypes.byref(text)):
                return None
            try:
                return text.value
            finally:
                k32.LocalFree(ctypes.cast(text, ctypes.c_void_p))
        finally:
            k32.LocalFree(sd)
    except _WINAPI_ERRORS:
        return None


def admin_owned(path: str) -> bool | None:
    """Tell who owns the path: True = Administrators / SYSTEM / TrustedInstaller; False = someone else; None = unknown."""
    sid = owner_sid(path)
    return None if sid is None else sid in ADMIN_OWNERS


# Groups every ordinary account belongs to: Everyone, Authenticated Users, INTERACTIVE, Users. A write right for any of them
# = any program of any user can change the folder.
LOW_PRIV_SIDS: Final = ("S-1-1-0", "S-1-5-11", "S-1-5-4", USERS)
# Rights that let a holder replace code in a folder: add a file / subfolder (FILE_WRITE_DATA / FILE_APPEND_DATA on a
# directory), delete children, delete, rewrite the permissions or take ownership, and the generic write / all.
WRITE_RIGHTS: Final = 0x2 | 0x4 | 0x40 | 0x10000 | 0x40000 | 0x80000 | 0x40000000 | 0x10000000


class _Trustee(ctypes.Structure):
    """TRUSTEE_W (aclapi.h) in the TRUSTEE_IS_SID form."""

    _fields_ = (("pMultipleTrustee", ctypes.c_void_p), ("MultipleTrusteeOperation", ctypes.c_int),
                ("TrusteeForm", ctypes.c_int), ("TrusteeType", ctypes.c_int), ("ptstrName", ctypes.c_void_p))


def _low_priv_rights(adv: Any, dacl: ctypes.c_void_p, sid_text: str) -> int | None:
    """Return the effective rights a DACL grants to one well-known group (an access mask), or None on an error."""
    sid = ctypes.c_void_p()
    if not adv.ConvertStringSidToSidW(sid_text, ctypes.byref(sid)):
        return None
    try:
        trustee = _Trustee(None, 0, TRUSTEE_IS_SID, TRUSTEE_IS_WELL_KNOWN_GROUP, sid)
        mask = wt.DWORD()
        if adv.GetEffectiveRightsFromAclW(dacl, ctypes.byref(trustee), ctypes.byref(mask)):
            return None
        return int(mask.value)
    finally:
        k32.LocalFree(sid)


def user_writable(path: str) -> bool | None:
    r"""Tell whether ordinary users may change the path through its permissions (not its owner - see admin_owned).

    An owner check alone misses the common case of a folder an administrator created under C:\: its owner is
    Administrators, but it inherits "Authenticated Users: Modify" from the drive root, so any program can still replace the
    code. The DACL is evaluated for the groups every account is in (LOW_PRIV_SIDS).

    Returns:
        True = one of those groups may write, False = none may, None = unknown (an error, not Windows).
    """
    try:
        adv = ctypes.windll.advapi32
        _security_info_argtypes(adv)
        adv.ConvertStringSidToSidW.argtypes = [wt.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
        adv.GetEffectiveRightsFromAclW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Trustee), ctypes.POINTER(wt.DWORD)]
        adv.GetEffectiveRightsFromAclW.restype = wt.DWORD
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        dacl, sd = ctypes.c_void_p(), ctypes.c_void_p()
        if adv.GetNamedSecurityInfoW(path, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, None, None, ctypes.byref(dacl), None,
                                     ctypes.byref(sd)):
            return None
        try:
            if not dacl.value:
                return True                     # a NULL DACL grants everyone full access
            masks = [_low_priv_rights(adv, dacl, s) for s in LOW_PRIV_SIDS]
        finally:
            k32.LocalFree(sd)
    except _WINAPI_ERRORS:
        return None
    if any(m is not None and m & WRITE_RIGHTS for m in masks):
        return True
    return None if None in masks else False


def code_exposed(path: str) -> bool | None:
    """Tell whether a non-administrator can change the path: owned by someone else, or writable by ordinary users.

    Returns:
        True = exposed, False = only administrators can change it, None = unknown.
    """
    owned, writable = admin_owned(path), user_writable(path)
    if owned is False or writable is True:
        return True
    return None if owned is None or writable is None else False


def harden_dir(path: str) -> tuple[bool, str]:
    """Make a folder writable only by administrators; returns (ok, error description).

    The owner is Administrators, permissions without inheritance from the user profile (Administrators and SYSTEM -
    full, Users - read and execute), files inside inherit from the folder. The receiver (administrator) can still save
    settings and update itself; an ordinary program can no longer replace the code that runs with elevated rights.
    """
    icacls = system_exe("icacls.exe")
    steps = ([path, "/setowner", f"*{ADMINS}", "/T", "/C", "/Q"],
             [path, "/reset", "/T", "/C", "/Q"],
             [path, "/inheritance:r", "/grant:r", f"*{ADMINS}:(OI)(CI)F", f"*{SYSTEM}:(OI)(CI)F",
              f"*{USERS}:(OI)(CI)RX", "/Q"])
    for args in steps:
        try:
            r = subprocess.run([icacls, *args], capture_output=True, text=True, timeout=300,
                               creationflags=NO_WINDOW)
        except (OSError, subprocess.SubprocessError) as e:
            return False, repr(e)
        if r.returncode:
            return False, (r.stderr or r.stdout or f"icacls exit code {r.returncode}").strip().splitlines()[-1]
    return True, ""


# ---------------- The paired key file: DPAPI and a file only administrators can read (rx_keyfile) ----------------
CRYPTPROTECT_UI_FORBIDDEN: Final = 0x1
CRYPTPROTECT_LOCAL_MACHINE: Final = 0x4
SDDL_REVISION_1: Final = 1
GENERIC_WRITE: Final = 0x40000000
CREATE_NEW: Final = 1
FILE_ATTRIBUTE_NORMAL: Final = 0x80
ERROR_FILE_EXISTS: Final = 80
# Owner Administrators, a protected DACL (nothing inherited from the folder): full access for SYSTEM and Administrators only.
# An elevated receiver has Administrators enabled in its token; a program started without elevation has it as deny-only.
PRIVATE_SDDL: Final = "O:BAG:SYD:P(A;;FA;;;SY)(A;;FA;;;BA)"


class _Blob(ctypes.Structure):
    """DATA_BLOB (dpapi.h)."""

    _fields_ = (("cbData", wt.DWORD), ("pbData", ctypes.c_void_p))


class _SecurityAttributes(ctypes.Structure):
    """SECURITY_ATTRIBUTES (minwinbase.h)."""

    _fields_ = (("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL))


def _dpapi(data: bytes, entropy: bytes, protect: bool) -> bytes:
    """CryptProtectData / CryptUnprotectData of ``data`` with ``entropy``; raises OSError when Windows refuses."""
    crypt = ctypes.windll.crypt32
    fn = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p, wt.DWORD,
                   ctypes.POINTER(_Blob)]
    fn.restype = wt.BOOL
    k32.LocalFree.argtypes = [ctypes.c_void_p]
    src_buf, ent_buf = ctypes.create_string_buffer(data, len(data)), ctypes.create_string_buffer(entropy, len(entropy))
    src = _Blob(len(data), ctypes.cast(src_buf, ctypes.c_void_p))
    ent = _Blob(len(entropy), ctypes.cast(ent_buf, ctypes.c_void_p))
    out = _Blob()
    # LOCAL_MACHINE on protect: the blob is tied to this PC, not to one account (the receiver runs as different admins,
    # and the autostart task as the user who set it up); unprotect reads the scope from the blob itself.
    flags = CRYPTPROTECT_UI_FORBIDDEN | (CRYPTPROTECT_LOCAL_MACHINE if protect else 0)
    if not fn(ctypes.byref(src), None, ctypes.byref(ent), None, None, flags, ctypes.byref(out)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        k32.LocalFree(out.pbData)


def dpapi_protect(data: bytes, entropy: bytes) -> bytes:
    """Encrypt ``data`` with DPAPI for this computer (see _dpapi); raises OSError."""
    return _dpapi(data, entropy, True)


def dpapi_unprotect(blob: bytes, entropy: bytes) -> bytes:
    """Decrypt a DPAPI blob made with ``entropy``; raises OSError (another PC, other entropy, a damaged blob)."""
    return _dpapi(blob, entropy, False)


def _create_private(path: str, sa: _SecurityAttributes) -> int:
    """Create ``path`` as a new file with the security descriptor in ``sa``, no sharing; returns the handle.

    CREATE_NEW never opens an existing entry (a planted link included): a stale temporary file is deleted (the entry,
    not its target) and the file created once more. Raises OSError.
    """
    k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
    k32.CreateFileW.restype = wt.HANDLE
    k32.DeleteFileW.argtypes = [wt.LPCWSTR]
    invalid = ctypes.c_void_p(-1).value

    def create() -> int | None:
        h = k32.CreateFileW(path, GENERIC_WRITE, 0, ctypes.byref(sa), CREATE_NEW, FILE_ATTRIBUTE_NORMAL, None)
        return None if h is None or h == invalid else int(h)

    h = create()
    if h is None and k32.GetLastError() == ERROR_FILE_EXISTS and k32.DeleteFileW(path):
        h = create()
    if h is None:
        raise ctypes.WinError()
    return h


def write_private(path: str, data: bytes) -> None:
    """Write ``data`` atomically to a file that only SYSTEM and Administrators can open (PRIVATE_SDDL); needs elevation.

    The temporary file is created with that security descriptor and without sharing, so its content is never readable by
    anyone else, not even for a moment, and nobody can hold a handle opened earlier (as with a file whose permissions are
    changed after it was created). os.replace (MoveFileExW) keeps the descriptor of the moved file. Raises OSError.
    """
    adv = ctypes.windll.advapi32
    conv = adv.ConvertStringSecurityDescriptorToSecurityDescriptorW
    conv.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    conv.restype = wt.BOOL
    k32.WriteFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
    k32.FlushFileBuffers.argtypes = [wt.HANDLE]
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.LocalFree.argtypes = [ctypes.c_void_p]
    sd = ctypes.c_void_p()
    if not conv(PRIVATE_SDDL, SDDL_REVISION_1, ctypes.byref(sd), None):
        raise ctypes.WinError()
    temp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        h = _create_private(temp, _SecurityAttributes(ctypes.sizeof(_SecurityAttributes), sd, False))
        try:
            buf = ctypes.create_string_buffer(data, len(data))
            done = wt.DWORD()
            if not k32.WriteFile(h, buf, len(data), ctypes.byref(done), None) or done.value != len(data):
                raise ctypes.WinError()
            if not k32.FlushFileBuffers(h):       # the data on disk before the replace (as fileio.write_file's fsync)
                raise ctypes.WinError()
        finally:
            k32.CloseHandle(h)
        os.replace(temp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(temp)
        raise
    finally:
        k32.LocalFree(sd)


def file_sddl(path: str) -> str | None:
    """Return the owner and DACL of a file as SDDL text ("O:BAD:P(A;;FA;;;SY)..."), or None (no access, an error, not Windows)."""
    try:
        adv = ctypes.windll.advapi32
        _security_info_argtypes(adv)
        conv = adv.ConvertSecurityDescriptorToStringSecurityDescriptorW
        conv.argtypes = [ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.POINTER(wt.LPWSTR), ctypes.c_void_p]
        conv.restype = wt.BOOL
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        info = OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
        sd = ctypes.c_void_p()
        if adv.GetNamedSecurityInfoW(path, SE_FILE_OBJECT, info, None, None, None, None, ctypes.byref(sd)):
            return None
        try:
            text = wt.LPWSTR()
            if not conv(sd, SDDL_REVISION_1, info, ctypes.byref(text), None):
                return None
            try:
                return text.value
            finally:
                k32.LocalFree(ctypes.cast(text, ctypes.c_void_p))
        finally:
            k32.LocalFree(sd)
    except _WINAPI_ERRORS:
        return None
