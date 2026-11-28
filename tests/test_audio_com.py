"""Receiver: the audio output list releases its COM objects before CoUninitialize (a regression from the eighth review).
    python3 tests/test_audio_com.py receiver"""
import os, sys, types
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa

from chk import check, fails                                  # noqa: E402  (shared helper, tests/chk.py)


# ---------- audio: COM objects released before CoUninitialize ----------
log = []
comtypes = types.ModuleType("comtypes")
comtypes.CoInitialize = lambda: log.append("init")
comtypes.CoUninitialize = lambda: log.append("uninit")


class Dev:
    def __init__(self, i, name):
        self.id, self.FriendlyName = i, name

    def __del__(self):
        log.append("release")


pycaw = types.ModuleType("pycaw")
consts = types.ModuleType("pycaw.constants")
consts.DEVICE_STATE = types.SimpleNamespace(ACTIVE=types.SimpleNamespace(value=1))
consts.EDataFlow = types.SimpleNamespace(eRender=types.SimpleNamespace(value=0))
utils = types.ModuleType("pycaw.utils")
utils.AudioUtilities = types.SimpleNamespace(GetAllDevices=lambda flow, state: [Dev("1", "Głośniki"), Dev("2", "")])
sys.modules.update({"comtypes": comtypes, "pycaw": pycaw, "pycaw.constants": consts, "pycaw.utils": utils})
import rx_audio
out = rx_audio.list_outputs()
check(out == [("1", "Głośniki")], f"output list: {out}")
check(log == ["init", "release", "release", "uninit"], f"Release of COM objects before CoUninitialize: {log}")

print("ALL OK" if not fails else f"FAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
