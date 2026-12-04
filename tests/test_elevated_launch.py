"""Receiver as administrator: every Python it starts runs with -E -s (no user site-packages / PYTHON* variables), older
autostart tasks get the flags, system tools come from System32 by API, git only from Program Files, .NET is never installed
by the elevated process. Regression of the security audit of 2026-12-04, finding W3."""
import os, stat, sys, tempfile, types
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import gitupdate
import rx_autostart as A
import rx_config
import rx_security
import rx_winapi
from chk import check, fails

# ---------- the command lines ----------
cmd = rx_winapi.python_cmd("receiver_controller.py", "--pads", "2")
check(cmd[:3] == [sys.executable, "-E", "-s"] and cmd[3].endswith("receiver_controller.py") and os.path.isabs(cmd[3])
      and cmd[4:] == ["--pads", "2"], f"restart / elevation: -E -s before the script ({cmd})")
exe, args = rx_config.autostart_command(["--pads", "2", "--autostart", "on"])
check(args.startswith("-E -s ") and args.endswith("--pads 2") and "--autostart" not in args, f"autostart task arguments: {args}")

# ---------- older tasks get the flags ----------
old = r'"C:\r\receiver_controller.py" --pads 2'
check(A.with_py_flags(old) == "-E -s " + old and A.with_py_flags(A.with_py_flags(old)) == "-E -s " + old
      and A.strip_py_flags("-E -s -E " + old) == old, "with_py_flags is idempotent, strip_py_flags drops any number of them")
script = os.path.join(tempfile.mkdtemp(), "receiver_controller.py")
open(script, "w").close()
action = f"<Exec><Command>C:\\Py\\pythonw.exe</Command><Arguments>-E -s &quot;{script}&quot;</Arguments></Exec>"
check(A.task_action(f"<Task>{action}</Task>") == (r"C:\Py\pythonw.exe", f'-E -s "{script}"'),
      "task_action finds the script behind the flags (a hardened task is still recognised)")
written, out = [], {"xml": ""}


def fake_schtasks(*a):
    if a[0] == "/query":
        return types.SimpleNamespace(returncode=0, stdout=out["xml"], stderr="")
    if a[0] == "/create":
        written.append(open(a[a.index("/xml") + 1], encoding="utf-16").read())
    return types.SimpleNamespace(returncode=0, stdout="", stderr="")


A._schtasks = fake_schtasks
out["xml"] = f"<Task>{A.HIGHEST}<Exec><Command>C:\\Py\\pythonw.exe</Command><Arguments>&quot;{script}&quot; --pads 2</Arguments></Exec></Task>"
check(A.harden() and len(written) == 1 and f'-E -s "{script}" --pads 2' in written[0] and A.HIGHEST in written[0],
      "an older elevated task: rewritten with -E -s, the same command and privilege level")
out["xml"] = written[0].replace('<?xml version="1.0" encoding="UTF-16"?>', "")
check(not A.harden() and len(written) == 1, "an already hardened task: not touched")

# ---------- system tools, git ----------
check(rx_winapi.system_exe("schtasks.exe").lower().endswith(r"\system32\schtasks.exe"), "System32 tools by full path")
os.environ["SystemRoot"] = r"C:\Users\x\evil"
check("evil" not in rx_winapi.system_exe("icacls.exe"), "a user's %SystemRoot% does not move System32")
fake_bin = tempfile.mkdtemp()
fake_git = os.path.join(fake_bin, "git")
with open(fake_git, "w") as f:
    f.write("#!/bin/sh\n")
os.chmod(fake_git, os.stat(fake_git).st_mode | stat.S_IEXEC)
os.environ["PATH"] = fake_bin + os.pathsep + os.environ.get("PATH", "")
check(gitupdate.find_git() == fake_git, "a normal process: git from PATH")
check(gitupdate.find_git(trusted_only=True) in (None, *gitupdate.GIT_PATHS), "as administrator: never git from PATH")

# ---------- the security tab, .NET ----------
fake = types.SimpleNamespace(is_admin=lambda: True, started_safely=lambda: False, code_exposed=lambda p: False)
real = rx_security._winapi
rx_security._winapi = lambda: fake
check("flags" in {i.code for i in rx_security.issues()}, "elevated without -E -s: reported in Security")
fake.started_safely = lambda: True
check("flags" not in {i.code for i in rx_security.issues()}, "elevated with -E -s: no problem")
rx_security._winapi = real
import rx_hm
check(not hasattr(rx_hm, "install_dotnet") and "winget" in rx_hm.DOTNET_CMD, ".NET: a command for the user, no install from here")
sys.exit(1 if fails else 0)
