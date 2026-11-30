"""Receiver: feedback intensity - the main settings (Settings -> Haptics and speaker) and the profile overrides over them
(pad profile, then game profile), the motor power byte in trig3, "off" levels, game rumble on the triggers inherited.
    python3 tests/test_fbcfg.py receiver"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *                                              # noqa  (Windows stubs, TMP, store, sent)
from dataclasses import replace
import proto
import rx_fbcfg as FB
import rx_settings
from proto import RFX_ON, TFX_OFF, TFX_RES, TRIG2_OFF
from rx_buttons import normalize_profile, profile_size
from rx_editor import Editor, describe_feedback, level_text
from rx_settings import HapticsConfig, PadHaptics, PadSpeaker, SpeakerConfig

from chk import ok

A = "aa:aa:aa:aa:aa:09"
Z = bytes(11)
S.pad_id[0] = A
S.alive[0] = True
S.sender_info[0] = (proto.SENDER_VERSION, 7, 0)


def main(**kw):
    rx_settings.apply(replace(rx_settings.cur, haptics=HapticsConfig(pads={"*": PadHaptics(**kw)})))


# ---------- the power byte ----------
assert FB.power_byte(8, 8) == 0 and FB.power_byte(1, 1) == 0x77 and FB.power_byte(0, 0) == 0x77
assert FB.power_byte(4, 8) == 0x40 and FB.power_byte(8, 6) == 0x02, "rumble in the high nibble, triggers in the low one"
assert level_text(8) == "100 %" and level_text(1) == "12,5 %" and level_text(0) == "wył."
ok("intensity levels -> the pad's reduce-motor-power byte; level texts")

# ---------- main settings only ----------
store.save(A, normalize_profile({"triggers": {"r2": {"mode": "res", "start": 2, "force": 5}}}))
S.reload_profile(0)
main()
assert FB.vib(0) == FB.trig(0) == 8 and FB.power(0) == 0 and FB.rumble(0)["on"] is False
assert F.trigger_target(0) == (TFX_OFF, 0, 0, 0, TFX_RES, 2, 5, 0, 0, 0, 0, 0, Z, Z, 0), "defaults: full power, no game rumble"
main(vib=5, trig=3, rv_on=True, rv_gain=70, rv_freq=60, gain=40)
v = F.trigger_target(0)
assert v[8:12] == (RFX_ON, 70, 60, 0x35), ("main game rumble on the triggers and the power byte", v)
assert FB.haptics_gain(0) == 40
ok("main settings: intensity -> power byte, game rumble on the triggers from Settings when the profile has none")

# ---------- the pad profile overrides, the game profile overrides that ----------
store.save(A, normalize_profile({"triggers": {"r2": {"mode": "res", "start": 2, "force": 5},
                                              "rumble": {"on": False, "gain": 100, "freq": 40}},
                                 "feedback": {"vib": 7, "haptics": 90}}))
S.reload_profile(0)
assert FB.vib(0) == 7 and FB.trig(0) == 3 and FB.haptics_gain(0) == 90 and FB.rumble(0)["on"] is False
assert F.trigger_target(0)[8:12] == (0, 0, 0, 0x15), "explicit off in the pad profile wins over the main 'on'"
store.save(f"{A}@forza.exe", normalize_profile({"feedback": {"trig": 8, "speaker": 30}}))
S.game = "forza.exe"
S.reload_profile(0)
assert S.active[0] == f"{A}@forza.exe"
assert FB.vib(0) == 7 and FB.trig(0) == 8 and FB.haptics_gain(0) == 90 and FB.speaker_gain(0, 100) == 30
assert FB.power(0) == 0x10 and F.trigger_target(0)[4:8] == (TFX_RES, 2, 5, 0), "the game inherits the pad profile's effects"
assert FB.inherited(0, "vib", game=True) == 7 and FB.inherited(0, "vib", game=False) == 5 and FB.inherited(0, "speaker", True) == 100
S.game = "explorer.exe"
S.reload_profile(0)
assert FB.trig(0) == 3 and FB.speaker_gain(0, 100) == 100, "leaving the game: the pad profile / main settings again"
ok("overrides: main -> pad profile -> game profile, per value; leaving the game restores the main values")

# ---------- "off" levels ----------
main(trig=0, rv_on=True)
store.save(A, normalize_profile({"triggers": {"r2": {"mode": "res", "start": 2, "force": 5}}}))
S.reload_profile(0)
F.fb[0]["trig"] = (bytes([0x21, 0xFF, 0x03] + [0] * 8), None)
v = F.trigger_target(0)
assert v == (*TRIG2_OFF[:11], 0x07, Z, Z, 0), ("trigger intensity off: no profile / game effects, lowest power", v)
F.reset(0)
main(vib=0)
F.game(0, large=200, small=100)
val, ours, _blink = F._target(0, 1.0)
assert ours and val[:2] == (0, 0), "vibration intensity off: the game's motors are not passed on"
F.pulse_for(0, 50, 60, 5.0)
val, _o, _b = F._target(0, 1.0)
assert val[:2] == (50, 60), "our own pulses still play"
F.pulses[0] = None
main()
val, _o, _b = F._target(0, 1.0)
assert val[:2] == (100, 200)
ok("off: trigger intensity 0 = no effects at all, vibration intensity 0 = no game motors (own pulses stay)")

# ---------- settings file and profile normalisation ----------
bad = rx_settings._haptic_pads({"*": {"enabled": True, "gain": 50, "vib": 9, "trig": 2, "rv_on": "yes", "rv_freq": 80}})
assert bad["*"] == PadHaptics(enabled=True, gain=50, trig=2, rv_freq=80), bad
assert rx_settings._haptic_pads({"*": {"gain": 70}})["*"] == PadHaptics(gain=70), "an old entry gets the defaults"
p = normalize_profile({"feedback": {"vib": 12, "trig": -1, "haptics": 150, "speaker": True, "x": 3}})
assert p["feedback"] == {"vib": 8, "trig": 0, "haptics": 150} and profile_size(p) == 3
assert normalize_profile({})["feedback"] == {}
ok("settings: a bad extra field falls back alone; profile feedback clamped, unknown / bool dropped, counted as changes")

# ---------- the editor ----------
store.save(A, normalize_profile({}))
ed = Editor(0)
ed.select(A)
assert ed.feedback("vib") is None and ed.rumble_fx()["on"] is None, "pad profile: inherited from Settings"
ed.set_feedback("vib", 3)
ed.set_feedback("speaker", 500)
assert ed.prof["feedback"] == {"vib": 3, "speaker": 200}
assert describe_feedback("vib", 3) in [t for t, _u in ed.changes()]
undo = dict(ed.changes())[describe_feedback("speaker", 200)]
undo()
assert ed.prof["feedback"] == {"vib": 3} and normalize_profile(ed.prof) == ed.prof
ed.set_feedback("vib", None)
assert ed.prof["feedback"] == {}
ok("editor: own values clamped, in the change list with undo, None = inherited")

rx_settings.apply(replace(rx_settings.cur, speaker=SpeakerConfig(pads={"*": PadSpeaker(gain=40)})))
assert FB.main_value(0, "speaker") == 40 and FB.main_value(0, "haptics") == 100
print("FBCFG OK")
