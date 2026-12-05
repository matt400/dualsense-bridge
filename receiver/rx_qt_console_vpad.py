"""Receiver window: the Pads tab of the settings window: HIDMaestro (download, DLL, state), the kind of pad, fixed player order."""
from __future__ import annotations

import importlib
import threading

from rx_i18n import _
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QCheckBox, QLayout, QLineEdit,
                               QWidget)

import rx_vpad
import rx_hm
import rx_hm_update
import rx_update
import rx_winapi
from rx_config import C
from rx_qt_icons import icon
from rx_qt_style import set_prop
from rx_qt_widgets import (Combo, button, field, group, label, spinbox)
from rx_settings import (PADS_COUNT, SLOT_GRACE_MS, SLOT_MODES, UiConfig, VpadConfig)
from rx_qt_console_util import row_of, TabBase


class VpadTab(TabBase):
    """The Pads tab of the settings window: HIDMaestro, the kind of pad, fixed player order."""

    def _vpad_tab(self) -> list[QWidget | QLayout]:
        """The Pads tab: HIDMaestro download / path, the current state, the kind of pad and the fixed player order."""
        self.vpad_dll = QLineEdit()
        self.vpad_dll.setPlaceholderText(_("automatycznie"))
        self.vpad_now = label("", "dim", wrap=True)
        self.vpad_limits = label("", "dim", wrap=True)
        self.vpad_admin = button(_("Uruchom ponownie jako administrator"), small=True)
        self.vpad_admin.setIcon(icon("shield"))
        self.vpad_admin.clicked.connect(self.elevate.emit)
        self.vpad_restart = button("", small=True)
        self.vpad_restart.setIcon(icon("update"))
        self.vpad_restart.setToolTip(_("Pierwszy start z nową wersją HIDMaestro instaluje jej sterownik - trwa to chwilę."))
        self.vpad_restart.clicked.connect(self.restart.emit)
        self.vpad_fixed = QCheckBox(_("Stała kolejność graczy"))
        self.vpad_mode = Combo([(k, _(v)) for k, v in SLOT_MODES.items()])
        self.vpad_grace = spinbox(*SLOT_GRACE_MS, 100, " ms")
        self.vpad_mode.changed.connect(lambda _v: self._vpad_state())
        self.vpad_fixed.toggled.connect(lambda _on: self._vpad_state())
        self.vpad_mirror = QCheckBox(_("Wirtualny pad taki jak fizyczny (DualShock 4 → DS4, Xbox → Xbox 360)"))
        self.vpad_auto = QCheckBox(_("Pobieraj HIDMaestro automatycznie (GitHub, przypięta wersja)"))
        self.vpad_auto.toggled.connect(lambda _on: self._vpad_state())
        self.vpad_check = button(_("Sprawdź teraz"), small=True)
        self.vpad_check.setIcon(icon("update"))
        self.vpad_check.clicked.connect(lambda: self._hm_check())
        self.vpad_net = button(_("Kopiuj polecenie instalacji .NET 10"), small=True)
        self.vpad_net.setIcon(icon("update"))
        self.vpad_net.clicked.connect(self._net_copy)
        self._net_msg = ""
        self.vpad_deps = button(_("Zainstaluj zależności"), small=True)
        self.vpad_deps.setIcon(icon("update"))
        self.vpad_deps.setToolTip(_("Instaluje biblioteki receivera z receiver\\requirements.txt (sprawdzone wersje i SHA-256) "
                                    "tam, gdzie widzi je receiver działający jako administrator."))
        self.vpad_deps.clicked.connect(self._deps_install)
        self._deps_msg = ""
        self._deps_busy = False
        self._audio_gen = 0         # the newest audio listing; an older one that finishes late is dropped
        self.outputs_listed.connect(self._outputs_ready)
        self._hm_timer = QTimer(self, interval=500)
        self._hm_timer.timeout.connect(self._vpad_state)
        hidmaestro = group(_("WIRTUALNE PADY"),
                        label(_("HIDMaestro tworzy natywne pady (DualSense, DualShock 4, Xbox 360) sterownikiem w trybie "
                                "użytkownika. Wymaga uprawnień administratora i .NET 10: receiver pobiera przypiętą wersję sam "
                                "i uruchamia się jako administrator. Bez HIDMaestro nie powstaje żaden wirtualny pad."),
                              "dim", wrap=True),
                        self.vpad_auto,
                        field(_("Własna HIDMaestro.Core.dll (plik albo folder; puste = pobrana automatycznie)"), self.vpad_dll),
                        self.vpad_limits, self.vpad_now,
                        row_of(self.vpad_check, self.vpad_deps, self.vpad_net, self.vpad_admin, self.vpad_restart))
        self.pads_mode = Combo([("dynamic", _("Dynamiczna: tylko podłączone pady")), ("fixed", _("Stała: zawsze te same sloty"))])
        self.pads_mode.changed.connect(lambda _v: self._pads_view_state())
        self.pads_count = spinbox(PADS_COUNT[0], min(PADS_COUNT[1], C.NUM_PADS))
        self.pads_count_row = field(_("Liczba padów, które są zawsze widoczne"), self.pads_count)
        shown = group(_("PADY W OKNIE"),
                      label(_("Dynamiczna: kolumna po lewej pokazuje tylko podłączone pady. Stała: zawsze widać pierwsze pady "
                              "z listy (także rozłączone); podłączony pad spoza tej liczby też się pojawia. Działa od razu po "
                              "zapisaniu."), "dim", wrap=True),
                      field(_("Liczba padów"), self.pads_mode),
                      self.pads_count_row)
        if PADS_COUNT[1] > C.NUM_PADS:
            shown.layout().addWidget(label(_("Liczba slotów w receiverze: {n} (opcja pads w receiver.toml albo --pads) - "
                                             "więcej wymaga zmiany tej wartości i restartu.").format(n=C.NUM_PADS), "dim", wrap=True))
        kind = group(_("RODZAJ PADA W GRZE"),
                     self.vpad_mirror,
                     label(_("Włączone: pad DualSense widać w grze jako DualSense, DualShock 4 jako DS4, a pady Xbox (i inne, np. "
                             "Switch Pro) jako Xbox 360 - gra pokazuje właściwe ikony przycisków. Wyłączone: zawsze DualSense."),
                           "dim", wrap=True))
        order = group(_("KOLEJNOŚĆ GRACZY"),
                      self.vpad_fixed,
                      field(_("Sposób"), self.vpad_mode),
                      field(_("Czekanie na pad 1 przed padem zastępczym"), self.vpad_grace),
                      label(_("Gry i Steam numerują pady wg kolejności podłączenia. Gdy pad 2 włączy się pierwszy, "
                              "czeka ~1 s na pad 1: pady włączone razem powstają po kolei bez żadnego dodatkowego urządzenia "
                              "(Steam Input nic nie widzi). Dopiero gdy pad 1 jest spóźniony, slot 1 dostaje pad zastępczy, "
                              "który pad 1 potem przejmuje. Tryb „czekaj” nie tworzy zastępczego, ale pad 2 może wtedy "
                              "zostać graczem 1. Który fizyczny pad to pad 1 / 2, pamięta nadajnik (slots.json, wg MAC)."),
                            "dim", wrap=True))
        return [shown, hidmaestro, kind, order]

    def _load_vpad(self, v: VpadConfig) -> None:
        """Fill the Pads tab from a VpadConfig."""
        self.vpad_dll.setText(v.hm_dll)
        self.vpad_fixed.setChecked(v.fixed_slots)
        self.vpad_mode.set_data(v.slot_mode)
        self.vpad_grace.setValue(v.slot_grace_ms)
        self.vpad_mirror.setChecked(v.mirror)
        self.vpad_auto.setChecked(v.hm_auto)
        self._vpad_state()

    def _load_pads_view(self, ui: UiConfig) -> None:
        """Fill the "pads in the window" group from the UI settings (the count field only matters for the fixed mode)."""
        self.pads_mode.set_data(ui.pads_mode)
        self.pads_count.setValue(ui.pads_count)
        self._pads_view_state()

    def _pads_view_state(self) -> None:
        """The number of pads is asked for only in the fixed mode."""
        self.pads_count_row.setVisible(self.pads_mode.currentData() == "fixed")

    def _hm_check(self) -> None:
        """Download the pinned HIDMaestro in the background if it is not on disk (minutes); the state is refreshed every 0.5 s.

        Looks for .NET 10 again too (installed by the user meanwhile): when it is there, the pads without a virtual pad retry.
        """
        def run() -> None:
            if rx_hm.need_dotnet() and rx_hm.recheck_dotnet():
                self._net_msg = _("✓ .NET 10 zainstalowany - wirtualne pady powstają teraz")
                rx_vpad.retry_failed()
            rx_hm_update.refresh()
        threading.Thread(target=run, name="hidmaestro check", daemon=True).start()
        self._hm_timer.start()
        self._vpad_state(busy=True)

    def _deps_install(self) -> None:
        """Install the locked dependencies (pythonnet is missing for this Python) in the background, then let the pads retry.

        The same hash-checked pip run as after an update (rx_update.pip_install_cmd), into the site-packages this receiver sees
        (-s: not the user's). Success is judged by pythonnet importing afterwards, not by pip's exit code alone.
        """
        def run() -> None:
            msg = rx_update.install_requirements()
            importlib.invalidate_caches()           # the new package folder must be found by the next import
            if rx_hm.pythonnet_missing():
                self._deps_msg = msg
            else:
                self._deps_msg = _("✓ Zależności zainstalowane - wirtualne pady powstają teraz")
                rx_vpad.retry_failed()
            self._deps_busy = False
        self._deps_busy = True
        self._deps_msg = _("Instalowanie zależności (pip)…")
        threading.Thread(target=run, name="pip install", daemon=True).start()
        self._hm_timer.start()
        self._vpad_state()

    def _net_copy(self) -> None:
        """Put the .NET 10 install command on the clipboard: the user runs it in an ordinary terminal (see rx_hm.DOTNET_CMD).

        The receiver does not run it: it is an administrator process, and winget sits in a folder any program of the user
        can change. "Check now" looks for .NET again once it is installed.
        """
        QApplication.clipboard().setText(rx_hm.DOTNET_CMD)
        self._net_msg = _("Skopiowano: {cmd} - wklej w zwykłym terminalu (bez administratora), potem „Sprawdź teraz”.").format(
            cmd=rx_hm.DOTNET_CMD)
        self._vpad_state()

    def _vpad_limits(self) -> None:
        """Say what HIDMaestro not working means: no virtual pad at all, and when the pads try again."""
        text = _("Dopóki HIDMaestro nie działa, gry nie widzą żadnego pada. Pad spróbuje ponownie przy następnym połączeniu "
                 "(albo od razu po pobraniu HIDMaestro / instalacji .NET 10).") if rx_vpad.no_hm_reason() else ""
        self.vpad_limits.setText(text)
        self.vpad_limits.setVisible(bool(text))

    def _vpad_state(self, busy: bool = False) -> None:
        """What works now: the kind of plugged pads.

        The HIDMaestro version (downloaded / newest / downloading / error), the reason for working without HIDMaestro, the
        restart-as-administrator button.
        """
        fixed = self.vpad_fixed.isChecked()
        self.vpad_mode.setEnabled(fixed)
        self.vpad_grace.setEnabled(fixed and self.vpad_mode.currentData() == "placeholder")
        used = sorted({rx_vpad.LABELS[k] for k in rx_vpad.kinds if k})
        lines = [_("Teraz: {kinds}").format(kinds=", ".join(used)) if used else _("Teraz: żaden wirtualny pad nie jest podłączony")]
        st = rx_hm_update.refresh_status() if not rx_hm_update.status.busy else rx_hm_update.status
        busy = busy or st.busy
        lines += self._hm_download_lines(st, busy)
        if bad := rx_hm_update.bad_versions():
            lines.append(_("Wersje HIDMaestro, które nie zadziałały: {v}").format(v=", ".join(sorted(bad))))
        need_net = rx_hm.need_dotnet()
        lines += self._net_lines(need_net)
        self.vpad_net.setVisible(need_net)
        need_deps = rx_hm.pythonnet_missing()
        if self._deps_msg and (need_deps or self._deps_busy or self._deps_msg.startswith("✓")):
            lines.append(self._deps_msg)
        self.vpad_deps.setVisible(need_deps)
        self.vpad_deps.setEnabled(not self._deps_busy)
        busy = busy or self._deps_busy
        if not busy:
            self._hm_timer.stop()
        self.vpad_check.setEnabled(not busy)
        self._vpad_limits()
        self._haptics_hm_state()
        self._touchpad_state()
        if why := rx_vpad.no_hm_reason():
            lines.append(why)
        need_admin = not rx_winapi.is_admin()
        if need_admin:
            lines.append(_("Receiver działa bez uprawnień administratora - HIDMaestro nie utworzy padów."))
        self.vpad_now.setText("\n".join(lines))
        set_prop(self.vpad_now, "level", "warn" if need_admin or why else "")
        self.vpad_admin.setVisible(need_admin)
        again = rx_hm_update.restart_tag()
        self.vpad_restart.setVisible(bool(again))
        self.vpad_restart.setText(_("Uruchom ponownie, by użyć HIDMaestro {v}").format(v=again))

    @staticmethod
    def _hm_download_lines(st: rx_hm_update.Status, busy: bool) -> list[str]:
        """The HIDMaestro download state as status lines: checking / downloading, the downloaded version, the last error."""
        lines = []
        if busy:
            lines.append(_("HIDMaestro: sprawdzanie / pobieranie…"))
        elif st.version:
            newer = st.latest and rx_hm_update.version_tuple(st.latest) > rx_hm_update.version_tuple(st.version)
            lines.append(_("HIDMaestro {v} pobrany").format(v=st.version)
                         + (_(" (przypięta wersja: {v})").format(v=st.latest) if newer else ""))
        if st.error and not busy:
            lines.append(_("Pobieranie HIDMaestro: {err}").format(err=st.error))
        return lines

    def _net_lines(self, need_net: bool) -> list[str]:
        """The .NET 10 line: the last message (copied command, found after a check), or that it is missing and how to get it."""
        if self._net_msg and (need_net or self._net_msg.startswith("✓")):
            return [self._net_msg]
        return [_("Brakuje .NET 10 - HIDMaestro go wymaga. Zainstaluj go poleceniem (przycisk niżej) albo ze strony {url}.").format(
            url=rx_hm.DOTNET_URL)] if need_net else []

    def _collect_vpad(self) -> VpadConfig:
        """-> the VpadConfig described by the Pads tab."""
        return VpadConfig(fixed_slots=self.vpad_fixed.isChecked(),
                          slot_mode=self.vpad_mode.currentData(), slot_grace_ms=self.vpad_grace.value(),
                          hm_dll=self.vpad_dll.text().strip(), hm_auto=self.vpad_auto.isChecked(), mirror=self.vpad_mirror.isChecked())
