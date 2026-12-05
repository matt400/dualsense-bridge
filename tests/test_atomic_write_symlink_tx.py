"""Sender (root) and receiver (admin) both use fileio.write_file: the temporary file is never reached through a symbolic link.

    python3 tests/test_atomic_write_symlink_tx.py sender"""
import os, sys, tempfile, threading
sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
from chk import ok
import fileio

tmp = tempfile.mkdtemp()
victim = os.path.join(tmp, "victim")              # stands for /etc/shadow, a block device, /proc/sys/...
with open(victim, "w") as f:
    f.write("precious")
dest = os.path.join(tmp, "slots.json")
temp = f"{dest}.{os.getpid()}.{threading.get_ident()}.tmp"   # the name is predictable (pid + thread id)
os.symlink(victim, temp)
fileio.write_json(dest, {"aa:bb:cc:dd:ee:ff": 0})
assert open(victim).read() == "precious", "the write went through the planted link"
assert not os.path.islink(dest) and fileio.read_json_object(dest) == {"aa:bb:cc:dd:ee:ff": 0}
assert not os.path.lexists(temp)
ok("a symbolic link planted at the temporary name: the target is untouched, the file is written")

with open(temp, "w") as f:                        # a temporary file left by a crash
    f.write("half")
fileio.write_file(dest, "new")
assert open(dest).read() == "new" and not os.path.lexists(temp)
ok("a stale temporary file is replaced, not appended to")

os.chmod(dest, 0o600)
fileio.write_file(dest, "kept mode")
assert os.stat(dest).st_mode & 0o777 == 0o600
fileio.write_file(os.path.join(tmp, "key"), "k", new_mode=0o600)
assert os.stat(os.path.join(tmp, "key")).st_mode & 0o777 == 0o600
ok("permissions as before: an existing file keeps its mode, new_mode for a new one")
print("ATOMIC WRITE SYMLINK OK")
