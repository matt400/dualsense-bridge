"""Receiver: an elevated receiver drops the user's environment that would run the user's code (git / pip / .NET / OpenSSL).

An elevated process gets the user's environment and profile, which any program of the user can change. A ~/.gitconfig with
core.hooksPath or core.fsmonitor ran that program as administrator at the next update (a real git pull below); after
rx_security.clean_environment the same pull runs nothing from the profile.
    python3 tests/test_elevated_env.py receiver"""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import gitupdate, rx_security, rx_update

from chk import check, fails

# ---- which variables go ----
env = {"GIT_CONFIG_GLOBAL": "C:\\Users\\u\\evil", "Git_Exec_Path": "x", "GCM_TRACE": "1", "PIP_INDEX_URL": "http://x",
       "DOTNET_STARTUP_HOOKS": "hook.dll", "DOTNET_ROOT": "C:\\Users\\u\\dotnet", "CORECLR_PROFILER": "{x}",
       "COMPlus_EnableDiagnostics": "1", "PYTHONNET_PYDLL": "x.dll", "OPENSSL_CONF": "x.cnf", "SSL_CERT_FILE": "ca.pem",
       "SSH_ASKPASS": "x.exe", "REQUESTS_CA_BUNDLE": "ca.pem", "PATH": "C:\\Windows", "PADKEY": "k", "HTTPS_PROXY": "http://p"}
removed = rx_security.clean_environment(env)
check(set(env) == {"PATH", "PADKEY", "HTTPS_PROXY", *rx_security.SAFE_ENV}, f"only unrelated variables stay ({sorted(env)})")
check(len(removed) == 13 and "Git_Exec_Path" in removed, f"names in any case removed ({sorted(removed)})")
check(env["GIT_CONFIG_GLOBAL"] == "/dev/null" and env["GIT_SSH_COMMAND"] == "ssh -F none", "git: no global config, ssh without config")

# ---- protect_elevated: only an elevated receiver on Windows ----
calls = []
real_clean = rx_security.clean_environment
rx_security.clean_environment = lambda env=None: calls.append(1) or []
rx_security._winapi = lambda: None
rx_security.protect_elevated()
check(not calls, "not Windows: the environment is left alone")
rx_security._winapi = lambda: type("W", (), {"is_admin": staticmethod(lambda: False)})
rx_security.protect_elevated()
check(not calls, "not elevated: the environment is left alone")
rx_security._winapi = lambda: type("W", (), {"is_admin": staticmethod(lambda: True)})
rx_security.protect_elevated()
check(calls == [1], "elevated: cleaned")
rx_security.clean_environment = real_clean

# ---- pip ignores PIP_* and pip.ini ----
check("--isolated" in rx_update.pip_install_cmd("r"), "pip runs with --isolated")

# ---- a real git pull with a planted ~/.gitconfig ----
git = shutil.which("git")
if git is None:
    print("SKIP git not installed")
    sys.exit(1 if fails else 0)
tmp = tempfile.mkdtemp(prefix="elevenv")


def run(*args, cwd=tmp):
    subprocess.run([git, "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull})


def planted_home():
    """A profile whose .gitconfig runs a hook and an fsmonitor that leave marker files."""
    home = os.path.join(tmp, "home")
    os.makedirs(os.path.join(home, "hooks"), exist_ok=True)
    for name, marker in (("hooks/post-merge", "hook"), ("fsm.sh", "fsmonitor")):
        path = os.path.join(home, name)
        with open(path, "w") as f:
            f.write(f"#!/bin/sh\ntouch '{os.path.join(tmp, marker)}'\n")
        os.chmod(path, 0o755)
    with open(os.path.join(home, ".gitconfig"), "w") as f:
        f.write(f"[core]\n\thooksPath = {home}/hooks\n\tfsmonitor = {home}/fsm.sh\n")
    return home


def pull_with(home, clean):
    """Push a new commit upstream, then pull it as the updater does, with HOME = the planted profile."""
    for marker in ("hook", "fsmonitor"):
        if os.path.exists(os.path.join(tmp, marker)):
            os.remove(os.path.join(tmp, marker))
    run("commit", "-q", "--allow-empty", "-m", "next", cwd=os.path.join(tmp, "work"))
    run("push", "-q", "origin", "HEAD", cwd=os.path.join(tmp, "work"))
    saved = dict(os.environ)
    os.environ["HOME"] = home
    os.environ.pop("GIT_CONFIG_GLOBAL", None)
    try:
        if clean:
            rx_security.clean_environment()
        state = gitupdate.git_pull(os.path.join(tmp, "rx"), git, timeout=30)[0]
    finally:
        os.environ.clear()
        os.environ.update(saved)
    return state, sorted(m for m in ("hook", "fsmonitor") if os.path.exists(os.path.join(tmp, m)))


try:
    run("init", "-q", "--bare", "up.git")
    run("clone", "-q", "up.git", "work")
    run("commit", "-q", "--allow-empty", "-m", "first", cwd=os.path.join(tmp, "work"))
    run("push", "-q", "origin", "HEAD", cwd=os.path.join(tmp, "work"))
    run("clone", "-q", "up.git", "rx")
    home = planted_home()
    state, ran = pull_with(home, clean=False)
    check(ran == ["fsmonitor", "hook"], f"without cleaning the profile's .gitconfig runs code in git ({ran}) - the attack is real")
    state, ran = pull_with(home, clean=True)
    check(state == gitupdate.UPD_DONE and not ran, f"cleaned: the pull works and runs nothing from the profile ({state}, {ran})")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fails else 0)
