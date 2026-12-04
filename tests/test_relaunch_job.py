"""Receiver: a restarted receiver must leave the Task Scheduler job (otherwise it is killed with the old process)."""
import sys
sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
import rxenv  # noqa: F401 - Windows stubs
import rx_winapi as W

from chk import ok
started: list[int] = []


def popen(cmd, **kw):
    started.append(kw.get("creationflags", 0))
    if refuse and kw.get("creationflags", 0) & W.CREATE_BREAKAWAY_FROM_JOB:
        raise PermissionError(5, "Access is denied")


W.subprocess.Popen = popen
refuse = False
W._spawn(["python", "x.py"], {"creationflags": W.DETACHED_PROCESS | W.CREATE_NEW_PROCESS_GROUP})
assert started == [W.DETACHED_PROCESS | W.CREATE_NEW_PROCESS_GROUP | W.CREATE_BREAKAWAY_FROM_JOB], started
ok("restart: the new process starts with CREATE_BREAKAWAY_FROM_JOB (other flags kept)")

started.clear(); W._spawn(["python", "x.py"], {})
assert started == [W.CREATE_BREAKAWAY_FROM_JOB], started
ok("restart from the console (no flags): with breakaway too")

started.clear(); refuse = True
W._spawn(["python", "x.py"], {"creationflags": W.DETACHED_PROCESS})
assert started == [W.DETACHED_PROCESS | W.CREATE_BREAKAWAY_FROM_JOB, W.DETACHED_PROCESS], started
ok("the job does not allow breakaway: retry without the flag (the receiver does not vanish)")
print("RELAUNCH JOB OK")
