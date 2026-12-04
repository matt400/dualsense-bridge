import asyncio, sys
sys.path.insert(0, sys.argv[1])
sys.path.insert(1, sys.argv[1] + "/../common")
from chk import check, fails
import sender_config; sender_config.init(["127.0.0.1"])
import sender_controller as M, sender_streams as st, sender_supervisor as sup, sender_net as net
net.init()
sup.discover = dict
beats = {"n": 0}
orig = st.heartbeat
async def flaky():
    beats["n"] += 1
    if beats["n"] == 1:
        raise KeyError("unexpected error")
    await orig()
M.streams.heartbeat = flaky
async def run():
    task = asyncio.create_task(M.main())
    await asyncio.sleep(1.0)
    alive = not task.done()
    task.cancel()
    try: await task
    except (asyncio.CancelledError, Exception): pass   # noqa: BLE001  (the loop's own error is what the test injects)
    check(alive and beats["n"] >= 2, f"the sender keeps running after an error in the heartbeat loop {beats}")
asyncio.run(run())
sys.exit(1 if fails else 0)
