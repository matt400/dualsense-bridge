"""Settings window: while HIDMaestro does not work the game haptics / speaker settings and the driver's touchpad are greyed out
with the reason; the HIDMaestro fields stay usable (they are how it gets fixed).
    python3 tests/test_hm_options_gui.py receiver"""
import io, os, sys
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from rxenv import *
from PySide6.QtWidgets import QApplication

import rx_vpad, rx_hm, rx_hm_update, rx_ptp, rx_qt_console
from chk import check, fails, ok
app = QApplication.instance() or QApplication([])
d = rx_qt_console.ConsoleSettings(None)
d.reload()


def game_widgets() -> list:
    return [d.hap_on, d.hap_gain, d.spk_on, d.spk_gain, d.eq_preset, *d.eq_rows]


def state(note: str | None = None) -> None:
    rx_vpad.hm_note = note
    d._vpad_state()


state()
check(all(w.isEnabled() for w in game_widgets()), "HIDMaestro works: settings usable")
check(d.vpad_auto.isEnabled() and d.vpad_dll.isEnabled() and d.vpad_check.isEnabled(), "the HIDMaestro fields are usable")
check(d.hap_hm_note.isHidden() and d.vpad_limits.isHidden(), "HIDMaestro works: no notes")
check(not hasattr(d, "vpad_backend"), "no backend choice any more")

state("no DLL")
check(not any(w.isEnabled() for w in game_widgets()), "HIDMaestro does not work: haptics / speaker settings are grey")
check("no DLL" in d.hap_hm_note.text() and not d.hap_hm_note.isHidden(), "the Haptics tab says why")
check(not d.vpad_limits.isHidden() and "żadnego pada" in d.vpad_limits.text(), "the Pads tab says games see no pad")
check("no DLL" in d.vpad_now.text() and d.vpad_now.property("level") == "warn", f"the Pads tab names the reason: {d.vpad_now.text()!r}")
check(d.vpad_auto.isEnabled() and d.vpad_dll.isEnabled(), "the HIDMaestro fields stay usable (they can fix it)")

# ---------- who handles the touchpad ----------
rx_hm.find_dll = lambda _p="": "HIDMaestro.Core.dll"
state("no DLL")
check(not d.tp_engine.isEnabled() and not d.tp_note.isHidden() and d.sens.isEnabled(),
      "HIDMaestro does not work: the driver cannot be picked, a warning, the receiver's sliders work")
d.tp_engine.set_data("driver")
d._touchpad_state()
check(d.tp_engine.isEnabled() and d.sens.isEnabled(), "a stored driver choice stays changeable, the receiver still handles it")
state()
check(d.tp_note.isHidden() and not d.tp_info.isHidden() and not d.sens.isEnabled(), "driver available: Windows handles it, sliders grey")
check(d.collect_settings().mouse.engine == "driver", "the choice is saved")
rx_ptp.error = "boom"
d._touchpad_state()
check("boom" in d.tp_note.text() and d.sens.isEnabled(), "a failed create: the reason, the receiver's sliders work")
rx_ptp.error = ""

rx_hm_update.PINNED_TAG, rx_hm_update.upstream = "v2.4.0", "v2.5.0"
check(rx_hm_update.newer_release() == "v2.5.0", "a newer release is reported")
rx_hm_update.upstream = "v2.4.0"
check(rx_hm_update.newer_release() == "", "the pinned release is not news")

rx_hm_update.upstream = ""
rx_hm_update.check_newer(lambda _url: io.BytesIO(b'{"tag_name": "v3.0.0"}'))
check(rx_hm_update.upstream == "v3.0.0", "the tag is read from GitHub's answer")
rx_hm_update.check_newer(lambda _url: io.BytesIO(b"<html>"))
check(rx_hm_update.upstream == "v3.0.0", "a bad answer keeps what was known")

# pythonnet missing for this Python: "Install dependencies" runs the locked pip install, then the pads retry
import time, rx_update
real = (rx_hm.pythonnet_missing, rx_update.install_requirements, rx_vpad.retry_failed)
missing, calls, retried = [True], [], []
rx_hm.pythonnet_missing = lambda: missing[0]
try:
    state()
    check(not d.vpad_deps.isHidden() and d.vpad_deps.isEnabled(), "pythonnet missing: the install button is offered")
    def fake_pip(root=rx_update.ROOT):
        calls.append(root)
        missing[0] = False
        return "nowe biblioteki zainstalowane"
    rx_update.install_requirements, rx_vpad.retry_failed = fake_pip, lambda: retried.append(1)
    d.vpad_deps.click()
    for _i in range(200):
        if not d._deps_busy:
            break
        time.sleep(0.01)
    state()
    check(calls == [rx_update.ROOT] and retried == [1], "one pip run with the repository root, then the pads retry")
    check(d.vpad_deps.isHidden() and "✓" in d.vpad_now.text(), f"installed: the button goes, a confirmation: {d.vpad_now.text()!r}")
    missing[0], d._deps_msg = True, ""
    rx_update.install_requirements = lambda root=rx_update.ROOT: "pip: ERROR: boom"
    d.vpad_deps.click()
    for _i in range(200):
        if not d._deps_busy:
            break
        time.sleep(0.01)
    state()
    check("pip: ERROR: boom" in d.vpad_now.text() and not d.vpad_deps.isHidden(), "pip failed: its message, the button stays")
finally:
    rx_hm.pythonnet_missing, rx_update.install_requirements, rx_vpad.retry_failed = real
    d._deps_msg = ""

rx_vpad.hm_note = None
ok("settings greyed while HIDMaestro does not work")
d.close()
sys.exit(1 if fails else 0)
