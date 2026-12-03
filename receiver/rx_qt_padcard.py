"""Receiver window: the pad card in the left column (battery, latency, profile, touchpad mode, warnings) - part of rx_qt.

Split out of rx_qt (the main window) to keep that module readable; rx_qt builds one card per slot and refreshes them on its
slow timer. ``n_changes`` (the Polish plural of "N changes") lives here too and is shared with the main window.
"""
import time
from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QToolButton, QVBoxLayout, QWidget

import rx_vpad
import rx_feedback as F
import rx_latency
import rx_master
import rx_profiles as P
import rx_state as S
import rx_status as ST
from rx_i18n import _
from rx_qt_diag import age_text
from rx_qt_icons import icon, pixmap
from rx_qt_style import DIM, LEVEL, SEGMENT, px, set_prop
from rx_qt_widgets import BatteryBar, ConfirmButton, SegmentBar, icon_button, icon_label, label


def n_changes(n: int) -> str:
    """"1 zmiana", "3 zmiany", "5 zmian", "22 zmiany" (the Polish inflection) / "1 change", "N changes"."""
    if n == 1:
        return _("{n} zmiana").format(n=n)
    few = n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14)
    return (_("{n} zmiany") if few else _("{n} zmian")).format(n=n)


def _profile_label(key: str) -> str:
    """The profile name for display: "default" is translated, a game profile keeps its program name."""
    label = S.profile_label(key)
    return _("domyślny") if label == "default" else label


STATS_HELP = "zwykle = 95 na 100 pomiarów było tak szybkich albo szybszych, max = najwolniejszy pomiar"


class PadCard(QFrame):
    """The pad card on the left - only what matters at first glance.

    The battery, the pad -> game latency (with a bar of segments), the profile and the touchpad mode; details (the
    latency breakdown, ping, loss, Hz) in a tooltip. A problem (no signal, rumble unavailable) shows as one warning
    line. A disconnected pad = the name only. A click = edit this pad; a click on the crown = this pad becomes the
    master (a second click - no master).
    """

    clicked = Signal(int)
    master_changed = Signal()

    def __init__(self, slot: int) -> None:
        """Build the card: the header (state dot, crown, rumble test, power off).

        The status line and the body with the battery, latency, button latency and the profile line.
        """
        super().__init__()
        self.slot, self._since = slot, ("", "")
        self._key: tuple[Any, ...] | None = None          # what the card shows (refresh skips an unchanged state)
        self._lat: tuple[tuple[Any, ...], tuple[Any, ...] | None] | None = None   # the latency labels on screen
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(px(14), px(12), px(10), px(12))
        lay.setSpacing(px(7))
        lay.addLayout(self._build_head())
        self.status = label("", "dim")               # only when the pad does not work: "not connected" / "no signal"
        lay.addWidget(self.status)
        lay.addWidget(self._build_body())
        self.warn = label("", wrap=True)              # one problem line (rumble unavailable)
        lay.addWidget(self.warn)

    def _build_head(self) -> QHBoxLayout:
        """The card header: state dot, pad name, crown, rumble test and power off."""
        head = QHBoxLayout()
        head.setSpacing(px(4))
        self.dot = label("●")
        self.crown = QToolButton()
        self.crown.setObjectName("crown")
        self.crown.setIconSize(QSize(px(18), px(18)))
        self.crown.setCursor(Qt.CursorShape.PointingHandCursor)
        self.crown.clicked.connect(self.toggle_master)
        self.rumble = icon_button("rumble", _("Test wibracji") + " - "
                                  + _("Krótka wibracja i mignięcie lightbara - sprawdza, czy wibracja dochodzi do pada"), 18)
        self.rumble.clicked.connect(lambda: self.test_rumble())
        self.off = ConfirmButton(_("Wyłącz"), _("Wyłączyć?"), iconic="power",
                                 tip=_("Wyłącz") + " - " + _("Rozłącza pada przez Bluetooth - pad się wyłącza"))
        self.off.confirmed.connect(lambda: P.power_off(self.slot))
        head.addWidget(self.dot)
        head.addSpacing(px(2))
        head.addWidget(label(_("Pad {n}").format(n=self.slot + 1), "name"))
        head.addWidget(self.crown)
        self.since = label("", "small")                # how long the pad has been connected - small, between the name and the buttons
        head.addSpacing(px(4))
        head.addWidget(self.since)
        head.addStretch(1)
        head.addWidget(self.rumble)
        head.addWidget(self.off)
        return head

    def _build_body(self) -> QWidget:
        """The part for a connected pad: battery, latency with its bar, button latency and the profile line."""
        self.body = QWidget()                         # everything below - for a connected pad only
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(px(7))
        batt = QHBoxLayout()
        self.bar, self.pct = BatteryBar(px(8)), label("", "val")
        self.pct.setMinimumWidth(px(44))
        self.pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        batt.addWidget(self.bar, 1)
        batt.addWidget(self.pct)
        bl.addLayout(batt)
        lat = QHBoxLayout()
        lat.setSpacing(px(6))
        self.lat_icon = icon_label("stopwatch", px(16))
        self.lat = label("", "big")                  # the average pad -> game latency (or the ping when there is no measurement)
        self.lat_stats = label("", "small")          # usually ≤ p95 · max
        self.mode_icon = label("")
        lat.addWidget(self.lat_icon)
        lat.addWidget(self.lat)
        lat.addWidget(self.lat_stats, 0, Qt.AlignmentFlag.AlignBottom)
        lat.addStretch(1)
        lat.addWidget(self.mode_icon)
        bl.addLayout(lat)
        self.lat_bar = SegmentBar(px(5))
        bl.addWidget(self.lat_bar)
        self.btn_row = QWidget()                      # button -> game: presses only (no sticks and gyro)
        br = QHBoxLayout(self.btn_row)
        br.setContentsMargins(0, 0, 0, 0)
        br.setSpacing(px(6))
        self.btn_icon = icon_label("press", px(16))
        self.btn_lat = label("", "val")
        self.btn_stats = label("", "small")
        self.btn_reset = icon_button("reset", _("Wyzeruj pomiar przycisk → gra"), 14)
        self.btn_reset.setProperty("mini", True)
        self.btn_reset.clicked.connect(self.reset_buttons)
        br.addWidget(self.btn_icon)
        br.addWidget(self.btn_lat)
        br.addWidget(self.btn_stats, 0, Qt.AlignmentFlag.AlignBottom)
        br.addStretch(1)
        br.addWidget(self.btn_reset)
        bl.addWidget(self.btn_row)
        self.profile = label("", "dim")
        bl.addWidget(self.profile)
        return self.body

    def mousePressEvent(self, e: QMouseEvent) -> None:
        """A left click selects this pad for editing."""
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.slot)

    def test_rumble(self) -> None:
        """Send a short rumble and lightbar blink to this pad, even with confirmations off."""
        print(f"Controller {self.slot}: rumble test from the window (feedback -> sender)")
        F.pulse(self.slot, "test", force=True)

    def toggle_master(self) -> None:
        """Make this pad the master, or clear the master when it already is."""
        ok, msg = rx_master.set_master(None if rx_master.is_master(self.slot) else self.slot)
        if not ok:
            print(f"Master: {msg}")
        self._key = None
        self.master_changed.emit()

    def set_selected(self, on: bool) -> None:
        """Mark the card as the selected pad."""
        set_prop(self, "selected", on)

    def reset_buttons(self) -> None:
        """Clear the button -> game latency measurement of this pad."""
        rx_latency.reset_buttons(self.slot)
        self._lat = None
        self._update_latency(time.monotonic())

    def _update_latency(self, now: float) -> None:
        """Latency: changes on every refresh - separately from the rest of the card (only when something changed)."""
        i = self.slot
        summ, press = ST.latency(i), ST.button_latency(i)
        link = ST.link_text(i, now)
        level = ST.latency_level(summ, i, now) if S.alive[i] else ""
        sig: tuple[str, str, tuple[tuple[str, float], ...], str, str]
        if summ is None:
            text = ST.ping_text(i, now)
            sig = (text, "", (), link, level if text != "—" else "")
        else:
            parts = ST.latency_parts(summ)
            sig = (f"{summ.avg:.1f} ms", ST.stats_text(summ), tuple((k, round(v, 1)) for k, _t, v in parts), link, level)
        bsig = None if press is None else (f"{press.avg:.1f} ms", ST.stats_text(press), ST.lat_level(press), press.n)
        if (sig, bsig) == self._lat:
            return
        self._lat = (sig, bsig)
        self.lat.setText(sig[0])
        self.lat_stats.setText(sig[1])
        set_prop(self.lat, "level", sig[4])
        self.lat_bar.set([(v, SEGMENT[k]) for k, v in sig[2]])
        self.lat_bar.setVisible(bool(sig[2]))
        tip = self._latency_tip(summ, link)
        for w in (self.lat, self.lat_icon, self.lat_stats, self.lat_bar):
            w.setToolTip(tip)
        self.btn_row.setVisible(bsig is not None)
        if bsig is not None and press is not None:
            self.btn_lat.setText(bsig[0])
            self.btn_stats.setText(bsig[1])
            set_prop(self.btn_lat, "level", bsig[2])
            btip = self._button_tip(press)
            for w in (self.btn_icon, self.btn_lat, self.btn_stats):
                w.setToolTip(btip)

    @staticmethod
    def _rows(summ: rx_latency.Summary) -> list[str]:
        """HTML rows of the latency breakdown, each with its bar colour."""
        return [f"<span style='color:{SEGMENT[k]}'>■</span>&nbsp; {name}: <b>{v:.2f} ms</b>"
                for k, name, v in ST.latency_parts(summ)]

    @staticmethod
    def _latency_tip(summ: rx_latency.Summary | None, link: str) -> str:
        """A tooltip (HTML): the latency breakdown with the colours of the bar, the link, a note about the measurement."""
        dim = f"<span style='color:{DIM}'>{{}}</span>"
        if summ is None:
            rows = [f"<b>{_('Opóźnienie pad → gra')}</b>",
                    dim.format(_("Brak pomiaru: pad leży albo nadajnik jest w starszej wersji (Aktualizuj)."))]
        else:
            rows = [f"<b>{_('Opóźnienie pad → gra')}: {summ.avg:.1f} ms</b> &nbsp;"
                    + dim.format(_("średnia · {stats} ms · {n} próbek z 5 s").format(stats=ST.stats_text(summ), n=summ.n)),
                    dim.format(_(STATS_HELP)),
                    *PadCard._rows(summ),
                    dim.format(_("Średnie odcinków. Stała część radia Bluetooth (~1–2 ms) jest niemierzalna."))]
        if link:
            rows.append(dim.format(link))
        return "<br>".join(rows)

    @staticmethod
    def _button_tip(summ: rx_latency.Summary) -> str:
        """A tooltip (HTML) for the button -> game latency: the statistics, the breakdown and what is measured."""
        dim = f"<span style='color:{DIM}'>{{}}</span>"
        return "<br>".join([
            f"<b>{_('Przycisk → gra')}: {summ.avg:.1f} ms</b> &nbsp;"
            + dim.format(_("średnia · {stats} ms · {n} z ostatnich {keep} naciśnięć").format(
                stats=ST.stats_text(summ), n=summ.n, keep=rx_latency.BUTTON_KEEP)),
            dim.format(_(STATS_HELP)),
            *PadCard._rows(summ),
            dim.format(_("Tylko przyciski, D-pad i spusty (wciśnięcie / puszczenie) - bez gałek i żyroskopu."))])

    def _show_since(self, now: float) -> None:
        """"1 h 12 min": how long the pad has been connected (the tooltip has the clock time); changes at most once a second."""
        since = S.connected_at[self.slot]
        if since is None or not S.alive[self.slot]:
            sig = ("", "")
        else:
            at = time.strftime("%H:%M:%S", time.localtime(time.time() - (now - since)))
            sig = (age_text(now - since), _("Połączony od {t}").format(t=at))
        if sig != self._since:
            self._since = sig
            self.since.setText(sig[0])
            self.since.setToolTip(sig[1])

    def update_state(self, now: float) -> bool:
        """Refresh the card (only what changed). -> True when the pad's battery is running low."""
        i = self.slot
        alive, want = bool(S.alive[i]), S.want[i].is_set()
        self._show_since(now)
        pct, flags = S.batt_info[i]
        low = ST.is_low(i, ST.low_pct())
        master = rx_master.is_master(i)
        kind = rx_vpad.kinds[i] if i < len(rx_vpad.kinds) else None
        no_vpad = rx_vpad.errors[i] if alive and not S.plugged[i] and i < len(rx_vpad.errors) else ""
        key = (alive, want, pct, flags, S.plugged[i], kind, S.mouse_mode[i], S.profile_changes(i), S.active[i],
               master, S.pad_id[i], S.sender_info[i], ST.low_pct(), no_vpad)
        if key != self._key:                  # something changed - otherwise the widgets are not touched
            self._key = key
            self._lat = None                  # the latency rows are shown again below
            self._show_header(alive, want, master)
            self._show_status(alive, want)
            self._show_battery(pct, bool(flags & 1), low)
            set_prop(self, "low", low)
            self._show_mode(kind)
            self._show_note(alive, no_vpad)
        if alive and self.isVisible():        # the window in the tray: no latency median computing
            self._update_latency(now)
        return low

    def _show_header(self, alive: bool, want: bool, master: bool) -> None:
        """The crown (master), power-off and rumble-test buttons of the card's header."""
        self.crown.setIcon(icon("crown", dim=not master))
        self.crown.setToolTip(_("Pad master - kliknij, aby zdjąć") if master else _("Kliknij: ten pad zostaje masterem"))
        self.crown.setEnabled(master or alive or want)
        for b in (self.off, self.rumble):
            b.setEnabled(alive)
            b.setVisible(alive)

    def _show_status(self, alive: bool, want: bool) -> None:
        """Connected / no signal / not connected: the status line, the dot and the card's dimmed look."""
        set_prop(self, "off", not (alive or want))
        self.body.setVisible(alive)
        self.status.setText(_("●  połączony") if alive else _("●  brak sygnału") if want else _("○  niepodłączony"))
        self.status.setVisible(not alive)
        set_prop(self.status, "level", "warn" if want and not alive else "")
        self.dot.setVisible(alive or want)
        set_prop(self.dot, "level", "ok" if alive else "warn")
        self.dot.setToolTip(self.status.text().strip("●○ "))

    def _show_note(self, alive: bool, no_vpad: str) -> None:
        """The warning line (no virtual pad, rumble problems) and the rumble-test tooltip."""
        text, level, tip = ST.rumble_status(self.slot)
        note, note_level, note_tip = text, level, tip
        if no_vpad:                           # no virtual pad at all outweighs any rumble note: the game sees nothing
            note, note_level = _("Brak wirtualnego pada - gra go nie widzi"), "bad"
            note_tip = _("{why}\nPad spróbuje ponownie przy następnym połączeniu.").format(why=no_vpad)
        problem = alive and note_level in ("bad", "warn")
        self.warn.setText("⚠  " + note if problem else "")
        self.warn.setToolTip(note_tip)
        self.warn.setVisible(problem)
        set_prop(self.warn, "level", note_level)
        self.rumble.setToolTip(_("Test wibracji") + " - " + (text if text else _("Krótka wibracja i mignięcie lightbara - "
                                                                                 "sprawdza, czy wibracja dochodzi do pada")))

    def _show_battery(self, pct: int, charging: bool, low: bool) -> None:
        """The battery bar and percentage ("b/d" when the pad reports no level)."""
        if pct > ST.PCT_MAX:                 # the battery level is unknown
            self.bar.set(None, LEVEL["ok"])
            self.pct.setText(_("b/d"))
        else:
            self.bar.set(pct, LEVEL[ST.battery_level(pct, charging, ST.low_pct())])
            self.pct.setText(f"{pct}%" + (" ⚡" if charging else ""))
        set_prop(self.pct, "level", "bad" if low else "")

    def _show_mode(self, kind: str | None) -> None:
        """The touchpad mode icon with its tooltip and the profile line (name and the number of changes)."""
        i = self.slot
        n = S.profile_changes(i)
        pm = pixmap("mouse" if S.mouse_mode[i] else "touchpad", px(18) * 2)
        pm.setDevicePixelRatio(2)
        self.mode_icon.setPixmap(pm)
        self.mode_icon.setToolTip((_("Touchpad jako mysz") if S.mouse_mode[i] else _("Touchpad jako dotyk DS4")) + "\n"
                                  + _("Wirtualny pad: {pad}  ·  touchpad: {tp}").format(
                                      pad=rx_vpad.LABELS[kind] if S.plugged[i] and kind else _("wył."),
                                      tp=_("mysz") if S.mouse_mode[i] else _("dotyk w grze")))
        self.profile.setText(_("profil: {name}").format(name=_profile_label(S.active[i])) + (f" ({n})" if n else ""))
