"""Window: the event log panel (header icon, filter, limit, sender events, copying, clearing) and
the Lightbar and Wake-on-LAN tabs in Settings (save without a restart, address validation)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from rxenv import *                                              # noqa
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

C.cfg["tray"] = False
C.CONSOLE_PATH = os.path.join(TMP, "console.json")
import rx_audio, rx_console, rx_events as ev, rx_qt, rx_settings as R
from proto import T_IDENT
from rx_console import Console, ConsoleConfig
from chk import ok
pump = lambda ms=40: QTest.qWait(ms)
A = "aa:aa:aa:aa:aa:01"
SHOTS = os.environ.get("SHOTS") or os.path.dirname(__file__)

rx_audio.list_outputs = lambda: [("1", "Speakers")]
rx_console.ctl = Console(ConsoleConfig())
feed(T_IDENT, 0, A.encode()); state(0)
win = rx_qt.create_window(os.path.join(TMP, "ui.ini")); win.resize(1180, 820); win.show(); pump(150)

# ---------- event log ----------
assert not win.log_panel.isVisible() and not win.log_btn.isChecked(), "hidden by default"
ev.clear()
ev.info("Pad 1 połączony"); ev.warn("Nadajnik offline"); ev.error("błąd HIDMaestro")
ev.add("info", "Wysłano Wake-on-LAN", sender=True)
win.log_btn.click(); pump()
assert win.log_panel.isVisible() and win.log_btn.isChecked()
text = win.log_panel.view.toPlainText()
assert "Pad 1 połączony" in text and "błąd HIDMaestro" in text and "Wake-on-LAN" not in text, "sender events off by default"
win.log_panel.level.set_data("warn"); win.log_panel.level.changed.emit("warn"); pump()
text = win.log_panel.view.toPlainText()
assert "Pad 1" not in text and "Nadajnik offline" in text and R.cur.log.level == "warn"
assert json.load(open(C.SETTINGS_PATH))["log"]["level"] == "warn", "filtr zapisany w settings.json"
win.log_panel.sender_btn.click(); pump()
assert R.cur.log.sender and "Wake-on-LAN" not in win.log_panel.view.toPlainText(), "sender info under the warn filter"
win.log_panel.level.set_data("info"); win.log_panel.level.changed.emit("info"); pump()
assert "📱 Wysłano Wake-on-LAN" in win.log_panel.view.toPlainText()
ev.info("nowy wpis"); win.slow_tick(); pump()
assert win.log_panel.view.toPlainText().splitlines()[-1].endswith("nowy wpis"), "refresh appends new ones"
import time as _t
ev.add("info", "pad połączony z nadajnikiem", sender=True, t=_t.time() - 120); win.slow_tick(); pump()
lines = win.log_panel.view.toPlainText().splitlines()
old_i = next(k for k, l in enumerate(lines) if l.endswith("pad połączony z nadajnikiem"))
assert old_i < next(k for k, l in enumerate(lines) if l.endswith("nowy wpis")) and lines[-1].endswith("nowy wpis"), \
    ("an older sender event inserted by time, not at the end", lines)
win.log_panel.limit.setValue(50); win.log_panel.limit.editingFinished.emit(); pump()
for k in range(80):
    ev.info(f"wpis {k}")
win.slow_tick(); pump()
lines = win.log_panel.view.toPlainText().splitlines()
assert len(lines) == 50 and lines[-1].endswith("wpis 79") and R.cur.log.max_lines == 50, len(lines)
win.log_panel.copy()
assert QApplication.clipboard().text().splitlines()[-1].endswith("wpis 79")
win.log_panel.grab().save(os.path.join(SHOTS, "gui_log.png"))
win.log_panel.clear_btn.click(); assert win.log_panel.view.toPlainText(), "the first click only arms"
win.log_panel.clear_btn.click(); pump()
assert win.log_panel.view.toPlainText() == "" and ev.since(0) == []
win.save_settings()
assert win.settings.value("log_open") in (True, "true")
win.log_btn.click(); pump(); assert not win.log_panel.isVisible()
ok("log: header icon, level, sender events, line limit, copying, clearing (2 clicks), save")

# ---------- Settings: Lightbar ----------
win.open_settings(); pump(100)
dlg = win.settings_dlg
dlg.tabs.setCurrentIndex(3); pump()
assert dlg.tabs.tabText(3) == "Lightbar" and dlg.tabs.tabText(4) == "Haptyka i głośnik" and dlg.tabs.tabText(5) == "Wake-on-LAN" and not dlg.tabs.tabIcon(4).isNull()
sc = dlg.light_scope
assert [sc.pads.itemData(i) for i in range(sc.pads.count())] == [A], "list without a default entry"
assert sc.use_default.isChecked() and not sc.pads.isEnabled() and not sc.drop.isVisible(), "start: you edit the defaults"
dlg.light_mode.set_data("battery"); dlg.light_mode.changed.emit("battery")
assert not dlg.light_color.isEnabled(), "fixed colour disabled in battery mode"
sc.use_default.setChecked(False); pump()
assert sc.pads.isEnabled() and dlg._light_key == A and not sc.drop.isVisible()
assert dlg.light_mode.isEnabled() and dlg.light_mode.currentData() == "battery", "a pad without an entry shows the defaults, fields enabled"
assert A not in dlg._lights, "just picking a pad creates no entry"
dlg.light_mode.set_data("solid"); dlg.light_mode.changed.emit("solid")
assert dlg._lights[A].blink and sc.drop.isVisible(), "the first change copies the defaults"
dlg._set_color("#ff8800")
dlg.light_blink.setChecked(False)
dlg.low_pct.setValue(25)
dlg.grab().save(os.path.join(SHOTS, "gui_lightbar.png"))
dlg.save_btn.click(); pump()
lb = R.cur.lightbar
assert lb.low_pct == 25 and lb.pads == {"*": R.PadLight("battery", "", True), A: R.PadLight("solid", "#ff8800", False)}, lb
assert json.load(open(C.SETTINGS_PATH))["lightbar"]["pads"][A]["color"] == "#ff8800"
assert rx_qt.ST.low_pct() == 25, "the same threshold for the pad card"
dlg.close(); win.open_settings(); pump()
sc = dlg.light_scope
assert sc.key() == A and not sc.use_default.isChecked() and dlg.light_mode.currentData() == "solid", \
    "after the window is opened again the last chosen pad with its own setting stays"
dlg.tabs.setCurrentIndex(3)
sc.use_default.setChecked(True); pump()
assert dlg._light_key == "*" and A in dlg._lights and not sc.pads.isEnabled(), "switching to the defaults does not delete the pad entry"
sc.use_default.setChecked(False); pump()
sc.drop.click(); pump()
assert A not in dlg._lights and dlg.light_mode.currentData() == "battery" and not sc.drop.isVisible(), "button: the pad goes back to the defaults"
dlg.save_btn.click(); pump()
assert A not in R.cur.lightbar.pads, "the pad goes back to the default"
ok("Settings -> Lightbar: default + per pad (MAC), mode, colour, blinking, threshold; save without a restart")

# ---------- Settings: Haptics ----------
import rx_haptics
import proto
from proto import CAP_HAPTICS
dlg.close(); win.open_settings(); pump()
dlg.tabs.setCurrentIndex(4); pump()
hs = dlg.hap_scope
assert [hs.pads.itemData(i) for i in range(hs.pads.count())] == [A], "list without a default entry"
assert not dlg.hap_on.isChecked() and dlg.hap_gain.value() == 100 and hs.use_default.isChecked(), "off by default"
dlg.hap_on.setChecked(True); dlg.hap_gain.setValue(60)
hs.use_default.setChecked(False); pump()
assert dlg._haptics_key == A and A not in dlg._haptics and dlg.hap_on.isEnabled(), "a pad without an entry: fields enabled, no entry"
assert dlg.hap_on.isChecked() and dlg.hap_gain.value() == 60, "a pad without an entry shows the defaults"
dlg.hap_on.setChecked(False); dlg.hap_gain.setValue(120)
S.alive[0], S.pad_id[0], S.sender_info[0] = True, A, (12, 3, 0)
dlg._haptics_enable()
assert dlg.hap_test.isEnabled() and "raport HID" in dlg.hap_note.text(), "no CAP_HAPTICS: a note"
S.sender_info[0] = (proto.SENDER_VERSION, 3 | CAP_HAPTICS, 0)
dlg._haptics_enable()
assert not dlg.hap_note.text() and not dlg.hap_note.isVisibleTo(dlg), "an empty note takes no space"
assert dlg.spk_note.isVisibleTo(dlg) == bool(dlg.spk_note.text()), "the speaker note only with a text"
assert not dlg.rv_gain.isVisibleTo(dlg), "game rumble on the triggers off: its sliders hidden"
dlg.vib_level.slider.setValue(5); dlg.trig_level.slider.setValue(0); dlg.rv_on.setChecked(True); pump()
assert dlg.rv_gain.isVisibleTo(dlg) and dlg.vib_level.val.text() == "62,5 %" and dlg.trig_level.val.text() == "wył."
dlg.grab().save(os.path.join(SHOTS, "gui_haptics.png"))
dlg.save_btn.click(); pump()
h = R.cur.haptics
assert h.get("*") == R.PadHaptics(True, 60) and h.get(A) == R.PadHaptics(False, 120, vib=5, trig=0, rv_on=True), h
dlg._test_haptics(); pump()
assert rx_haptics.link(0)._inject, "the test button queued a tone"
rx_haptics.link(0).detach()
dlg.close(); win.open_settings(); pump()
assert dlg.hap_scope.key() == A and not dlg.hap_scope.use_default.isChecked() and dlg.hap_gain.value() == 120, \
    "after the window is opened again the last chosen pad with its own setting stays"
ok("Settings -> Haptics: default + per pad, strength, note without CAP_HAPTICS, test, save without a restart")

# ---------- Settings: speaker equalizer ----------
import rx_eq
dlg.close(); win.open_settings(); pump()
dlg.tabs.setCurrentIndex(4); pump()
hs = dlg.hap_scope
hs.use_default.setChecked(True); pump()
assert dlg._haptics_key == "*" and dlg.eq_preset.currentData() == "flat" and dlg._eq_values() == rx_eq.FLAT and len(dlg.eq_rows) == 5, \
    "flat by default"
dlg.eq_preset.set_data("voice"); dlg.eq_preset.changed.emit("voice"); pump()
assert dlg._eq_values() == rx_eq.PRESETS["voice"] and dlg.eq_rows[3].val.text() == "+5 dB", "preset ustawia suwaki"
dlg.eq_rows[0].slider.setValue(3 - rx_eq.GAIN_DB[0]); pump()                 # low band at +3 dB: no longer a preset
assert dlg._eq_values() == (3, -2, 3, 5, 1) and dlg.eq_preset.currentData() == "custom", "moving a slider = custom"
dlg.eq_rows[0].slider.setValue(rx_eq.PRESETS["voice"][0] - rx_eq.GAIN_DB[0]); pump()
assert dlg.eq_preset.currentData() == "voice", "values as in a preset = that preset"
dlg.eq_rows[0].slider.setValue(3 - rx_eq.GAIN_DB[0]); pump()
dlg.grab().save(os.path.join(SHOTS, "gui_speaker_eq.png"))
dlg.save_btn.click(); pump()
assert R.cur.speaker.get("*").eq == (3, -2, 3, 5, 1), "saving the default equalizer without a restart"
assert json.load(open(C.SETTINGS_PATH))["speaker"]["pads"]["*"]["eq"] == [3, -2, 3, 5, 1], "korektor w settings.json"
hs.use_default.setChecked(False); pump()
assert dlg._haptics_key == A and A in dlg._speaker and dlg._eq_values() == rx_eq.FLAT, "a pad with its own entry has its own (flat) equalizer"
dlg.eq_preset.set_data("bass"); dlg.eq_preset.changed.emit("bass"); pump()
dlg.save_btn.click(); pump()
assert R.cur.speaker.get(A).eq == rx_eq.PRESETS["bass"] and R.cur.speaker.get("*").eq == (3, -2, 3, 5, 1), \
    "the pad's own equalizer, the default unchanged"
hs.drop.click(); pump()
assert A not in dlg._speaker and dlg._eq_values() == (3, -2, 3, 5, 1), "pad reset: the default equalizer again"
dlg.save_btn.click(); pump()
assert R.cur.speaker.get(A).eq == (3, -2, 3, 5, 1) and A not in R.cur.speaker.pads, "after saving the pad has no entry of its own"
dlg.close()
ok("Settings -> Speaker: 5-band equalizer, presets and Custom, default + per pad, pad reset, save without a restart")

# ---------- Settings: Wake-on-LAN ----------
S.sender_wol = ("11:22:33:44:55:66", "192.168.1.255")
dlg.close(); win.open_settings(); pump()
dlg.tabs.setCurrentIndex(5); pump()
assert "11:22:33:44:55:66" in dlg.wol_mac.placeholderText() and "11:22:33:44:55:66" in dlg.wol_seen.text()
assert dlg.wol_on.isChecked() and dlg.wol_btn.currentData() == "options" and dlg.wol_hold.value() == 1000
dlg.wol_mac.setText("zly-mac"); dlg.tabs.setCurrentIndex(0)
dlg.save_btn.click(); pump()
assert dlg.tabs.currentIndex() == 5 and dlg.status.property("level") == "bad" and R.cur.wol.mac == ""
dlg.wol_mac.setText("AA-BB-CC-DD-EE-FF"); dlg.wol_bcast.setText("192.168.1.255")
dlg.wol_btn.set_data("triangle"); dlg.wol_hold.setValue(1500)
dlg.grab().save(os.path.join(SHOTS, "gui_wol.png"))
sent.clear(); S.peer = ("192.168.1.50", 5005)
dlg.save_btn.click(); pump()
assert R.cur.wol == R.WolConfig(True, "aa:bb:cc:dd:ee:ff", "192.168.1.255", "triangle", 1500), R.cur.wol
from proto import T_SCFG
assert sum(1 for x in sent if x[0] == T_SCFG) == 3, "saving sends the settings to the sender"
S.sender_wol = None
dlg.close(); win.open_settings(); pump()
assert "starsza" in dlg.wol_seen.text() and dlg.wol_mac.text() == "aa:bb:cc:dd:ee:ff"
dlg.close()
ok("Settings -> Wake-on-LAN: detected MAC in the hint, address validation, save and scfg to the sender")
win.grab().save(os.path.join(SHOTS, "gui_main_extras.png"))
print("GUI EXTRAS OK")
