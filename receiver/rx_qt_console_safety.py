"""Receiver window: the Backups and Security tabs of the settings window (Security also holds pairing with the sender)."""
from __future__ import annotations


from rx_i18n import _
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLayout, QVBoxLayout, QWidget)

import pairing
import rx_backup
import rx_pairing
import rx_security
import rx_update
from rx_backup import Backup
from rx_qt_icons import icon, pixmap
from rx_qt_style import set_prop
from rx_qt_widgets import (ConfirmButton, button, group, label, left)
from rx_qt_console_util import row_of, TabBase


RESTORE_RESTART_MS = 1500     # after restoring a backup: the message is visible this long, then the receiver restarts
PAIR_POLL_MS = 150            # the pairing block follows rx_pairing this often while a session runs
PAIR_ICON_PX = 34
# the sequence buttons (pairing.SAS_BITS, in that order) -> the icons of rx_qt_icons
PAIR_KIND_NAMES = {rx_pairing.XBOX: "Xbox", rx_pairing.NINTENDO: "Switch"}   # an unknown pad's label is a direction: no name
PAIR_ICONS = dict(zip(pairing.SAS_BITS, ("cross", "circle", "triangle", "square", "l1", "r1"), strict=True))


def _arm_names() -> str:
    """The arming buttons of the connected pads: "Create + Options", or for several kinds "... (DualSense) / View + Menu (Xbox)"."""
    layouts = rx_pairing.pad_layouts()
    if len(layouts) == 1:
        return rx_pairing.ARM_LABELS[layouts[0]]
    names = {rx_pairing.DUALSENSE: "DualSense", rx_pairing.DS4: "DS4", rx_pairing.XBOX: "Xbox", rx_pairing.NINTENDO: "Switch",
             rx_pairing.GENERIC: _("inny pad")}
    return " / ".join(f"{rx_pairing.ARM_LABELS[k]} ({names[k]})" for k in layouts)


def _pair_refusal_text(why: str) -> str:
    """Why the Pair button is disabled (rx_pairing.refusal)."""
    return {"fixed": _("Klucz jest ustawiony w konfiguracji receivera (key / --key / PADKEY) - parowanie go nie zastępuje."),
            "disabled": _("Parowanie jest wyłączone (pair_file = \"\" w receiver.toml)."),
            "offline": _("Nadajnik jest offline - parowanie zadziała, gdy się połączy.")}.get(why, "")


def _pair_failure_text(code: int) -> str:
    """The text of a failed pairing (a PAIR_* status from the sender, or rx_pairing.NO_REPLY)."""
    return {rx_pairing.NO_REPLY: _("Nadajnik nie odpowiada na parowanie - zaktualizuj go (przycisk Aktualizuj) i spróbuj ponownie."),
            pairing.PAIR_WRONG: _("Zły przycisk - parowanie przerwane. Spróbuj jeszcze raz."),
            pairing.PAIR_TIMEOUT: _("Czas minął - spróbuj jeszcze raz."),
            pairing.PAIR_FIXED_KEY: _("Nadajnik ma klucz w konfiguracji (sender.toml / --key / PADKEY) - parowanie go nie "
                                      "zastępuje. Usuń go tam albo wpisz ten sam klucz w receiverze."),
            pairing.PAIR_SAVE_FAILED: _("Nadajnik nie mógł zapisać klucza (pair_file) - sprawdź jego log."),
            pairing.PAIR_CANCELLED: _("Parowanie przerwane w nadajniku (zaczęte ponownie albo z innego okna)."),
            pairing.PAIR_DISABLED: _("Parowanie jest wyłączone w nadajniku (pair_file = \"\" w sender.toml)."),
            pairing.PAIR_BUSY: _("Za dużo prób parowania w krótkim czasie - spróbuj ponownie za 2 minuty.")}.get(
        code, _("Parowanie nie powiodło się."))

def _backup_reason(b: Backup) -> str:
    """Where a backup came from: an update (old -> new version), before restoring another, manual."""
    if b.reason == "update":
        ver = f"{b.commit} → {b.new}" if b.commit and b.new else b.commit or b.new
        return _("przed aktualizacją") + (f" ({ver})" if ver else "")
    return _("przed przywróceniem kopii") if b.reason == "restore" else _("zrobiona ręcznie")


class SafetyTabs(TabBase):
    """The Backups and Security tabs of the settings window."""

    def _backup_tab(self) -> list[QWidget | QLayout]:
        """The Backups tab: the list of copies and a make-a-copy-now button."""
        self.backup_rows = QVBoxLayout()
        self.backup_rows.setSpacing(6)
        now = button(_("Zrób kopię teraz"), small=True)
        now.setIcon(icon("backup"))
        now.clicked.connect(self._backup_now)
        box = group(_("KOPIE USTAWIEŃ"),
                    label(_("Przed każdą aktualizacją receiver kopiuje settings.json, console.json, remap.json, padcal.json "
                            "i gyrostick.json (zostaje {n} ostatnich). Przywrócenie najpierw zapisuje kopię bieżących plików - "
                            "też da się je cofnąć - a potem uruchamia receiver od nowa.").format(n=rx_backup.KEEP), "dim", wrap=True),
                    self.backup_rows, left(now))
        return [box]

    def _load_backups(self) -> None:
        """The list of backups from the newest: the date, where it came from, the files; "Restore" needs a second click."""
        while self.backup_rows.count():
            w = self.backup_rows.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        backups = rx_backup.list_backups()
        if not backups:
            self.backup_rows.addWidget(label(_("Nie ma jeszcze żadnej kopii."), "dim"))
        for b in backups:
            self.backup_rows.addWidget(self._backup_row(b))

    def _backup_row(self, b: Backup) -> QWidget:
        """One backup row: its time, origin and files, and a Restore button that needs a confirming click."""
        from PySide6.QtWidgets import QFrame
        row = QFrame()
        row.setObjectName("row")
        hl = QHBoxLayout(row)
        hl.setContentsMargins(12, 8, 8, 8)
        hl.setSpacing(10)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(label(rx_backup.describe_time(b.time), "val"))
        text.addWidget(label(_backup_reason(b) + "  ·  " + ", ".join(b.files), "dim", wrap=True))
        hl.addLayout(text, 1)
        restore = ConfirmButton(_("Przywróć"), _("Przywrócić?"), small=True)
        restore.setToolTip(_("Zastępuje bieżące ustawienia tymi z kopii i uruchamia receiver od nowa"))
        restore.confirmed.connect(lambda name=b.name: self._restore(name))
        hl.addWidget(restore, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _backup_now(self) -> None:
        """Make a manual backup and refresh the list."""
        try:
            b = rx_backup.create("manual", rx_update.version()[0] or "")
        except OSError as e:
            self._status(_("Nie udało się zrobić kopii: {err}").format(err=e), "bad")
            return
        self._load_backups()
        self._status(_("✓ Kopia zapisana.") if b else _("Nie ma jeszcze plików ustawień do skopiowania."),
                     "ok" if b else "warn")

    def _restore(self, name: str) -> None:
        """Restore a backup; on success disable Save and restart the receiver shortly."""
        ok, msg = rx_backup.restore(name, rx_update.version()[0] or "")
        self._status(("✓ " if ok else "") + msg, "ok" if ok else "bad")
        self._load_backups()
        if ok:
            self._stop_capture()
            self.save_btn.setEnabled(False)       # Save before the restart would overwrite the files just restored
            QTimer.singleShot(RESTORE_RESTART_MS, self.saved.emit)   # the settings are read at startup

    def _security_tab(self) -> list[QWidget | QLayout]:
        """The Security tab: the findings of rx_security, the harden-folder button and a new HMAC key to the clipboard."""
        self.sec_now = label("", wrap=True)
        self.sec_harden = button(_("Zabezpiecz folder"), small=True)
        self.sec_harden.setIcon(icon("shield"))
        self.sec_harden.setToolTip(_("Zapis w folderze receivera tylko dla administratorów (receiver dalej zapisuje "
                                     "ustawienia i się aktualizuje)"))
        self.sec_harden.clicked.connect(self._sec_harden)
        key = button(_("Kopiuj nowy klucz"), small=True)
        key.setIcon(icon("copy"))
        key.setToolTip(_("Losowy klucz HMAC do schowka - wpisz go jako key w receiver.toml i w sender.toml"))
        key.clicked.connect(self._sec_key)
        box = group(_("BEZPIECZEŃSTWO"),
                    label(_("Receiver działa jako administrator i przyjmuje polecenia z sieci. Klucz HMAC (key, ten sam po obu "
                            "stronach) podpisuje pakiety i chroni przed powtórzeniem nagranych; bez niego mysz, akcje systemowe "
                            "padów, tryb konsoli i dźwięk do pada są wyłączone (gry działają). Szczegóły: docs/SECURITY.md."),
                          "dim", wrap=True),
                    self.sec_now, row_of(key, self.sec_harden))
        self._sec_state()
        return [box, self._pair_group()]

    def _pair_group(self) -> QWidget:
        """The pairing block: the button, what to do on the pad, the sequence as button icons and the progress."""
        self.pair_btn = button(_("Sparuj z nadajnikiem"), small=True)
        self.pair_btn.setIcon(icon("shield"))
        self.pair_btn.clicked.connect(self._pair_start)
        self.pair_cancel = button(_("Anuluj"), small=True)
        self.pair_cancel.clicked.connect(self._pair_stop)
        self.pair_text = label("", wrap=True)
        self.pair_arm = QWidget()
        arm = QHBoxLayout(self.pair_arm)
        arm.setContentsMargins(0, 0, 0, 0)
        arm.setSpacing(6)
        self.pair_arm_icons = [self._pair_icon(name) for name in ("share", "options")]   # PlayStation pads only
        for w in self.pair_arm_icons:
            arm.addWidget(w)
        arm.addWidget(label(_("przytrzymaj razem, aż pad mrugnie na niebiesko"), "dim"))
        arm.addStretch(1)
        self.pair_seq = QWidget()
        self.pair_seq_row = QHBoxLayout(self.pair_seq)
        self.pair_seq_row.setContentsMargins(0, 0, 0, 0)
        self.pair_seq_row.setSpacing(10)
        self._pair_shown: tuple[tuple[int, ...], int, tuple[str, ...]] | None = None
        self._pair_timer = QTimer(self, interval=PAIR_POLL_MS)
        self._pair_timer.timeout.connect(self._pair_state)
        box = group(_("PAROWANIE Z NADAJNIKIEM"),
                    label(_("Zamiast przepisywać klucz: receiver i nadajnik uzgadniają go przez sieć, a Ty potwierdzasz "
                            "go na padzie sekwencją przycisków, którą widać tylko tutaj. Ktoś w sieci jej nie zna, więc "
                            "nie podszyje się pod żadną stronę. Na czas parowania pady nie sterują grą ani oknem."),
                          "dim", wrap=True),
                    self.pair_text, self.pair_arm, self.pair_seq, row_of(self.pair_btn, self.pair_cancel))
        self.pair_group = box                 # without a key the pad navigates only inside this block (rx_qt_tv.PadNav)
        self._pair_state()
        return box

    @staticmethod
    def _pair_icon(name: str, done: bool = False) -> QLabel:
        """One button icon of the pairing block (a pressed one is dimmed)."""
        lb = QLabel()
        pm = pixmap(name, PAIR_ICON_PX * 2, dim=done)
        pm.setDevicePixelRatio(2)
        lb.setPixmap(pm)
        return lb

    def _pair_sequence(self, sequence: tuple[int, ...], presses: int, layouts: tuple[str, ...]) -> None:
        """Show the sequence, the first `presses` dimmed (rebuilt only when something changes).

        A PlayStation pad among the connected ones -> the button icons; every other kind adds its own label under them
        (Xbox A / B / Y / X, Switch B / A / X / Y, an unknown pad the position). Without a PlayStation pad the labels alone.
        """
        if self._pair_shown == (sequence, presses, layouts):
            return
        self._pair_shown = (sequence, presses, layouts)
        while self.pair_seq_row.count():
            item = self.pair_seq_row.takeAt(0)
            if (w := item.widget()) is not None:
                w.deleteLater()
        for k, bit in enumerate(sequence):
            self.pair_seq_row.addWidget(self._pair_step(bit, k < presses, layouts))
        self.pair_seq_row.addStretch(1)

    def _pair_step(self, bit: int, done: bool, layouts: tuple[str, ...]) -> QWidget:
        """One button of the sequence: the PlayStation icon (if such a pad is connected) and the labels of the other pads."""
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        ps = any(k in (rx_pairing.DUALSENSE, rx_pairing.DS4) for k in layouts)
        others = [k for k in layouts if rx_pairing.seq_label(k, bit)]
        if ps:
            col.addWidget(self._pair_icon(PAIR_ICONS[bit], done=done), 0, Qt.AlignmentFlag.AlignHCenter)
        named = ps or len(others) > 1                    # several kinds: say which label belongs to which pad
        for k in others:
            text = rx_pairing.seq_label(k, bit)
            if named and k in PAIR_KIND_NAMES:
                text = f"{PAIR_KIND_NAMES[k]} {text}"
            col.addWidget(label(text, "dim" if done or named else "big"), 0, Qt.AlignmentFlag.AlignHCenter)
        box.setEnabled(not done)
        return box

    def show_pairing(self) -> None:
        """Open on the Security tab and start pairing (the main window's pairing bar)."""
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == _("Bezpieczeństwo"):
                self.tabs.setCurrentIndex(i)
        if not rx_pairing.active():
            self._pair_start()

    def _pair_start(self) -> None:
        """Start pairing and follow it."""
        if rx_pairing.start():
            self._pair_timer.start()
        self._pair_state()

    def _pair_stop(self) -> None:
        """Cancel the pairing (also when the settings window hides)."""
        rx_pairing.cancel()
        self._pair_timer.stop()
        self._pair_state()

    def _pair_state(self) -> None:
        """Show the pairing state: the instruction, the sequence and progress, or the outcome."""
        st = rx_pairing.status()
        running = st.phase in (rx_pairing.HELLO, rx_pairing.WAITING, rx_pairing.ARMED)
        if not running:
            self._pair_timer.stop()
            if st.phase == rx_pairing.DONE:
                self._sec_state()          # the "no key" finding is gone
        why = rx_pairing.refusal()
        self.pair_btn.setVisible(not running)
        self.pair_btn.setEnabled(why is None)
        self.pair_cancel.setVisible(running)
        self.pair_arm.setVisible(st.phase == rx_pairing.WAITING)
        self.pair_seq.setVisible(st.phase in (rx_pairing.WAITING, rx_pairing.ARMED))
        layouts = rx_pairing.pad_layouts()
        for w in self.pair_arm_icons:
            w.setVisible(any(k in (rx_pairing.DUALSENSE, rx_pairing.DS4) for k in layouts))
        if st.phase in (rx_pairing.WAITING, rx_pairing.ARMED):
            self._pair_sequence(st.sequence, st.presses, layouts)
        text, level = self._pair_message(st, why)
        self.pair_text.setText(text)
        set_prop(self.pair_text, "level", level)
        self.pair_text.setVisible(bool(text))

    @staticmethod
    def _pair_message(st: rx_pairing.Status, why: str | None) -> tuple[str, str]:
        """The pairing block's message and its level for a state."""
        if st.phase == rx_pairing.HELLO:
            return _("Łączenie z nadajnikiem…"), ""
        if st.phase == rx_pairing.WAITING:
            return _("Na dowolnym padzie przytrzymaj {arm}, potem wciśnij po kolei:").format(arm=_arm_names()), ""
        if st.phase == rx_pairing.ARMED:
            return _("Wciśnij po kolei ({n} z {total}):").format(n=st.presses, total=len(st.sequence)), ""
        if st.phase == rx_pairing.DONE:
            if st.error:
                return _("Sparowano, ale receiver nie zapisał klucza ({err}) - po restarcie sparuj ponownie.").format(
                    err=st.error), "warn"
            return _("✓ Sparowano - pakiety są podpisane kluczem {fp}.").format(fp=st.fingerprint), "ok"
        if st.phase == rx_pairing.FAILED:
            return _pair_failure_text(st.code), "bad"
        return (_pair_refusal_text(why), "warn") if why else ("", "")

    def _sec_state(self) -> None:
        """Show the current security findings (or that none were found) and the harden button only when the folder issue exists."""
        found = rx_security.issues()
        self.sec_now.setText("\n".join("• " + i.text for i in found) if found else _("✓ Nie wykryto problemów."))
        set_prop(self.sec_now, "level", "warn" if found else "ok")
        self.sec_harden.setVisible(any(i.code == "folder" for i in found))

    def _sec_key(self) -> None:
        """Copy a freshly generated HMAC key to the clipboard."""
        from proto import generate_key
        QApplication.clipboard().setText(generate_key())
        self._status(_("✓ Nowy klucz w schowku - wpisz go jako key w receiver.toml i w sender.toml, potem uruchom "
                       "oba programy ponownie."), "ok")

    def _sec_harden(self) -> None:
        """Harden the receiver folder and show the result."""
        ok, msg = rx_security.harden()
        self._status(("✓ " if ok else "") + msg, "ok" if ok else "bad")
        self._sec_state()
