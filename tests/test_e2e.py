import asyncio, os, sys, threading
sys.path.insert(0, os.path.dirname(__file__))
TX = sys.argv[2]
from rxenv import *
sys.path.insert(1, TX)
sys.path.insert(1, TX + "/../common")
from proto import CMD_GYRO_CAL, CMD_POWER_OFF, Codec
# --- receiver na losowym porcie ---
N.send_peer = ORIG_SEND_PEER
N.send_repeat = ORIG_SEND_REPEAT
C.IN_PORT = 0
N.init()
N.codec = Codec()       # both sides without a key (rxenv's C.KEY is only the receiver's policy): v2 packets, fail-closed sender
port = N.in_sock.getsockname()[1]
threading.Thread(target=N.net_loop, daemon=True).start()
threading.Thread(target=F.feedback_thread, args=(N.send_feedback,), daemon=True).start()
# --- sender ---
import sender_config; sender_config.init(["127.0.0.1"])
from sender_config import C as TC
TC.PORT = port
import sender_net as net, sender_control as ctl, sender_state as state, sender_streams as streams
from sender_ctrl import Ctrl
net.init()
got = {"cmd": [], "fb": []}
net.handlers.command = lambda i, cmd, arg: got["cmd"].append((i, cmd))
net.handlers.feedback = lambda i, v: got["fb"].append((i, v))
# Wake-on-LAN and events: settings from the receiver window go to the sender (scfg; ignored without a key), events come back to the log
import rx_events as ev, rx_settings as R, sender_events, sender_wol
from proto import E_WOL
TC.WOL_FILE = os.path.join(TMP, "wol_e2e.json")
net.handlers.scfg = sender_wol.apply_scfg
R.apply(R.Settings(log=R.LogConfig(sender=True), wol=R.WolConfig(mac="aa:bb:cc:dd:ee:ff", button="triangle")))
ev.clear()

async def main():
    loop = asyncio.get_running_loop()
    assert net.open_sock(loop)
    c = Ctrl(0, "aa:bb:cc:dd:ee:ff", None, None, None)
    state.active[c.key] = c
    c.send_ident(); c.pad[0] = 255; c.send_state(True)
    pinger = asyncio.create_task(net.pinger())
    info = asyncio.create_task(ctl.info_loop())
    hb = asyncio.create_task(streams.heartbeat())       # as in the real sender: without it the receiver resets the slot after 0.5 s
    await asyncio.sleep(1.3)
    print("   state:", S.alive[0], S.pad_id[0], S.states[0].lx)
    assert S.alive[0] and S.pad_id[0] == "aa:bb:cc:dd:ee:ff" and S.states[0].lx == 255
    assert S.info[0] is not None and S.info[0][0] is not None and S.info[0][0] < 50, S.info[0]
    # keyless (fail-closed): the WoL settings from the window are ignored, nothing is stored; events switched on here
    assert sender_wol.cfg == sender_wol.WolCfg() and not os.path.exists(TC.WOL_FILE), sender_wol.cfg
    sender_events.set_enabled(True)
    sender_events.info(E_WOL, 0, "aa:bb:cc:dd:ee:ff")
    await asyncio.sleep(0.6)
    sev = [e for e in ev.since(0) if e.sender]
    assert len(sev) == 1 and "aa:bb:cc:dd:ee:ff" in sev[0].text, [e.text for e in ev.since(0)]
    assert any(not e.sender and "online" in e.text.lower() for e in ev.since(0)), "sender online in the log"
    N.send_cmd(0, CMD_POWER_OFF)
    N.send_cmd(0, CMD_GYRO_CAL, 0)
    F.pulse(0, "profile")
    await asyncio.sleep(0.5)
    # 3 copies of each packet - the sender acts once; without a key power-off is refused (proto.NO_KEY_CMDS, fail-closed)
    assert got["cmd"] == [(0, CMD_GYRO_CAL)], got["cmd"]
    fbv = [v for _, v in got["fb"]]
    assert any(v[1] == 190 for v in fbv) and fbv[-1][:2] == (0, 0), fbv   # before the pulse: the default lightbar colour
    hb.cancel()
    for _ in range(3):
        net.emit(8, 0)                                                # bye
    await asyncio.sleep(0.2)
    assert not S.alive[0] and not S.want[0].is_set()
    pinger.cancel(); info.cancel()
    print(f"OK   end-to-end UDP: state, ident -> profile, ping {S.info[0] and S.info[0][0]} ms, info, keyless scfg ignored, "
          f"sender event in the log, keyless: power-off refused, calibration (3 copies) done once, confirmation {fbv[0]} -> {fbv[-1]}, bye")
asyncio.run(main())
print("E2E OK")
