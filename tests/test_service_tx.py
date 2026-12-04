"""Sender: installing the systemd service with install-service.sh and blocking a second instance."""
import os, subprocess, sys, tempfile
TX = os.path.abspath(sys.argv[1])
sys.path.insert(0, TX)
sys.path.insert(1, TX + "/../common")
from chk import ok
SCRIPT = os.path.join(TX, "install-service.sh")


def run(root, *args):
    env = dict(os.environ, ROOT=root)
    return subprocess.run(["sh", SCRIPT, *args], env=env, capture_output=True, text=True)


def systemd_argv(unit):
    """ExecStart by systemd rules: words in "..." with \\ and \\", %% -> %, $$ -> $."""
    line = next(l for l in unit.splitlines() if l.startswith("ExecStart="))[len("ExecStart="):]
    words, cur, i, quoted, has = [], "", 0, False, False
    while i < len(line):
        ch = line[i]
        if quoted:
            if ch == "\\":
                i += 1; cur += line[i]
            elif ch == '"':
                quoted = False
            else:
                cur += ch
        elif ch == '"':
            quoted = has = True
        elif ch == " ":
            if cur or has:
                words.append(cur)
            cur, has = "", False
        else:
            cur += ch; has = True
        i += 1
    if cur or has:
        words.append(cur)
    return [w.replace("%%", "%").replace("$$", "$") for w in words]


NASTY = ["192.168.1.4", "--key", "my \"sekret\" $HOME %h 'q' \\x & | ;`id`"]

# ---------- systemd ----------
root = tempfile.mkdtemp()
r = run(root, "192.168.1.4")
assert r.returncode == 0, r.stderr
unit = open(os.path.join(root, "etc/systemd/system/dualsense-sender.service")).read()
assert f'ExecStart=/usr/bin/python3 -u {TX}/sender_controller.py "192.168.1.4"' in unit and f"WorkingDirectory={TX}" in unit
assert "@DIR@" not in unit and "@ARGS@" not in unit and "Restart=always" in unit
assert systemd_argv(unit) == ["/usr/bin/python3", "-u", f"{TX}/sender_controller.py", "192.168.1.4"], systemd_argv(unit)
ok("systemd: unit with the directory and arguments, restart on failure")
REPO = os.path.dirname(TX)
assert "EnvironmentFile=-/etc/dualsense-sender.env" in unit and f"ReadWritePaths={REPO}" in unit and "@REPO@" not in unit
assert "NoNewPrivileges=yes" in unit and "ProtectSystem=strict" in unit and not os.path.exists(os.path.join(root, "etc/dualsense-sender.env"))
ok("systemd: restrictions (NoNewPrivileges, ProtectSystem=strict, writes only in the repository), no key - no file")


def env_value(path):
    """PADKEY="..." by systemd EnvironmentFile rules: \\ and \" inside quotes."""
    line = open(path).read().rstrip("\n")
    assert line.startswith('PADKEY="') and line.endswith('"'), line
    body, out, i = line[len('PADKEY="'):-1], "", 0
    while i < len(body):
        if body[i] == "\\":
            i += 1
        out += body[i]; i += 1
    return out


root = tempfile.mkdtemp()
r = run(root, *NASTY)
assert r.returncode == 0, r.stderr
unit = open(os.path.join(root, "etc/systemd/system/dualsense-sender.service")).read()
envf = os.path.join(root, "etc/dualsense-sender.env")
assert systemd_argv(unit) == ["/usr/bin/python3", "-u", f"{TX}/sender_controller.py", "192.168.1.4"], systemd_argv(unit)
assert NASTY[2] not in unit and "--key" not in systemd_argv(unit), "the key not in ExecStart (ps / /proc/PID/cmdline is visible to everyone)"
assert env_value(envf) == NASTY[2] and oct(os.stat(envf).st_mode & 0o777) == "0o600", "key in an 0600 file"
assert f"WorkingDirectory={TX}" in unit
assert oct(os.stat(os.path.join(root, "etc/systemd/system/dualsense-sender.service")).st_mode & 0o777) == "0o600"
assert "Disable any previous sender autostart" in r.stdout and "journalctl -u dualsense-sender" in r.stdout
r = run(root, "192.168.1.4", "--key=abc", "--stats")
unit = open(os.path.join(root, "etc/systemd/system/dualsense-sender.service")).read()
assert r.returncode == 0 and env_value(envf) == "abc" and systemd_argv(unit)[3:] == ["192.168.1.4", "--stats"], r.stderr
r = run(root, "192.168.1.4")
assert r.returncode == 0 and not os.path.exists(envf), "install without a key removes the old key file"
run(root, "192.168.1.4", "--key", "x")
r = run(root, "--remove")
assert r.returncode == 0 and not os.listdir(os.path.join(root, "etc/systemd/system")) and not os.path.exists(envf), r.stderr
assert run(tempfile.mkdtemp(), "192.168.1.4", "--key").returncode == 1, "--key without a value"
ok("systemd: a key with a space, quote, $, %, ', \\, &, |, ; and ` in an 0600 environment file (not in ExecStart), "
   "--key=X, removal")
r = run(tempfile.mkdtemp(), "192.168.1.4", "--key", "a\nb")
assert r.returncode == 1 and "with a newline" in r.stderr, r.stderr
ok("an argument with a newline: a clear error instead of a broken service file")

# ---------- no sender.toml and no arguments ----------
if not os.path.exists(os.path.join(TX, "sender.toml")):
    r = run(tempfile.mkdtemp())
    assert r.returncode == 1 and "sender.toml" in r.stderr, r.stderr
    ok("no sender.toml and no arguments: a clear error")

# ---------- jedna instancja ----------
import sender_controller as M
name = b"\0dualsense-bridge-test-" + str(os.getpid()).encode()
assert M.single_instance(name) is True
first = M._lock
assert M.single_instance(name) is False, "a second instance does not start"
first.close()
assert M.single_instance(name) is True, "after the first one ends - a start is possible"
ok("blocking a second sender instance (service + old autostart)")
print("SERVICE OK")
