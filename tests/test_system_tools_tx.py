"""Sender: system programs are started by a full path from the system folders, never looked up in PATH (the sender is root)."""
import os, stat, sys, tempfile
sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
from chk import ok
import sender_systool as T

tmp = tempfile.mkdtemp()
a, b = os.path.join(tmp, "a"), os.path.join(tmp, "b")
os.makedirs(a); os.makedirs(b)
for folder in (a, b):
    tool = os.path.join(folder, "tool")
    open(tool, "w").close()
os.chmod(os.path.join(b, "tool"), stat.S_IRWXU)
assert T.system_tool("tool", (a, b)) == os.path.join(b, "tool"), "the first folder with an executable file"
os.chmod(os.path.join(a, "tool"), stat.S_IRWXU)
assert T.system_tool("tool", (a, b)) == os.path.join(a, "tool")
assert T.system_tool("missing", (a, b)) == "/usr/bin/missing", "missing: a path that fails like a missing program"
ok("system_tool: the first system folder that has the program, else a path that does not exist")

os.environ["PATH"] = a + os.pathsep + os.environ.get("PATH", "")      # a user folder first in PATH
for name in ("busctl", "bluetoothctl", "hciconfig", "ip"):
    path = T.system_tool(name)
    assert os.path.isabs(path) and os.path.dirname(path) in T.SYSTEM_DIRS, path
import sender_config; sender_config.init(["127.0.0.1"])
import sender_bt
assert os.path.dirname(sender_bt.BUSCTL) in T.SYSTEM_DIRS and os.path.dirname(sender_bt.BLUETOOTHCTL) in T.SYSTEM_DIRS
ok("busctl / bluetoothctl / hciconfig / ip: full paths in the system folders, whatever PATH holds")

src = os.path.join(sys.argv[1])
for name in os.listdir(src):
    if name.endswith(".py"):
        text = open(os.path.join(src, name), encoding="utf-8").read()
        assert "shutil.which(" not in text, f"{name}: shutil.which searches PATH"
        for tool in ('"bluetoothctl"', '"busctl"', '"hciconfig"', '["ip"'):
            assert f"subprocess_exec({tool}" not in text and f"run([{tool[1:] if tool.startswith('[') else tool}" not in text, name
ok("no sender module starts a tool by a bare name")
print("SYSTEM TOOLS OK")
