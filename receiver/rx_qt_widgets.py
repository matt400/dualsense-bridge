"""Receiver: small window widgets.

A slider with a value, a button with confirmation, an animated progress ring, a battery bar, a switch, a collapsible
"Advanced" section, tabs in a column on the left, a frame floating over the pad drawing (the live previews), a latency
segment bar, the sender pill that shows the sender device's battery.
"""
import html
import math
import time
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPainterPath, QPaintEvent, QPen, QPixmap, QWheelEvent
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QSlider, QSpinBox,
                               QStackedWidget, QToolTip, QVBoxLayout, QWidget)

from rx_qt_style import ACCENT_HI, CHARGE, LINE, OK, TRACK, px, set_prop


def label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    """A label with plain text.

    Part of the content comes from the network (the sender, Bluetooth names, the pad id) - the default AutoText would
    render HTML tags in it.
    """
    lb = QLabel(text)
    lb.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        lb.setProperty("role", role)
    lb.setWordWrap(wrap)
    return lb


def plain_tip(text: str) -> str:
    """`text` as a tooltip that Qt shows exactly as written (line breaks and spaces kept).

    Qt guesses a tooltip's format (Qt::mightBeRichText): a tag anywhere on the first line makes it HTML, and an HTML
    tooltip loads the images it names - an <img src="file://host/share/x"> opens that path, which on Windows is an SMB
    connection that hands the user's NTLM hash to whoever runs the share. Every tooltip that can hold text from outside
    the receiver (the sender, Bluetooth names, git, error messages) goes through this: the text is escaped inside an
    explicit HTML wrapper, so the guess no longer matters.
    """
    return f"<qt style='white-space:pre-wrap'>{html.escape(text, quote=False)}</qt>" if text else ""


def button(text: str, primary: bool = False, small: bool = False) -> QPushButton:
    """A push button with the `primary` / `small` style properties and a pointing-hand cursor."""
    b = QPushButton(text)
    b.setProperty("primary", primary)
    b.setProperty("small", small)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.TabFocus)    # keyboard / pad focus (TV mode); a mouse click does not leave it behind
    return b


def icon_button(name: str, tip_text: str, size: int = 20) -> QPushButton:
    """A button with only an icon (rx_qt_icons) and a tooltip - the window header, the pad card."""
    from rx_qt_icons import icon
    b = button("")
    b.setProperty("iconic", True)
    b.setIcon(icon(name))
    b.setIconSize(QSize(px(size), px(size)))
    b.setToolTip(tip_text)
    return b


if TYPE_CHECKING:
    _WheelBase = QWidget        # see _FocusWheel
else:
    _WheelBase = object


class _FocusWheel(_WheelBase):
    """A mixin for value widgets (first base): the wheel changes the value only when focused, otherwise it scrolls the panel.

    A plain object at run time: two QWidget bases in one class crash PySide6. The type checker sees the widget it is mixed into.
    """

    def wheelEvent(self, e: QWheelEvent) -> None:
        """Pass the wheel on only to a focused widget; otherwise let it scroll the panel."""
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class _SpinBox(_FocusWheel, QSpinBox):
    """A number field that reacts to the wheel only when focused, so scrolling a panel does not change values."""


def spinbox(lo: int, hi: int, step: int = 1, suffix: str = "") -> QSpinBox:
    """A number field (the wheel changes it only after a click into it).

    The style sheet's padding does not move the QSpinBox text field (the text sticks to the left edge, unlike QLineEdit
    / QComboBox) - the left gap is made through the inner field's text margins.
    """
    box = _SpinBox()
    box.setFocusPolicy(Qt.FocusPolicy.StrongFocus)     # a wheel over the field must not take focus and change the value
    box.setRange(lo, hi)
    box.setSingleStep(step)
    box.setSuffix(suffix)
    box.lineEdit().setTextMargins(px(10), 0, 0, 0)
    return box


def icon_label(name: str, size: int = 22) -> QLabel:
    """A pad button icon as a QLabel (the full name in the tooltip)."""
    from rx_qt_icons import pixmap, tip
    lb = QLabel()
    pm = pixmap(name, size * 2)
    pm.setDevicePixelRatio(2)          # sharp also with 150-200 % screen scaling
    lb.setPixmap(pm)
    lb.setFixedSize(size, size)
    lb.setToolTip(tip(name))
    return lb


def group(title: str, *items: QWidget | QLayout) -> QFrame:
    """A settings window section: a frame with a title and its content (widgets or layouts) one under another."""
    box = QFrame()
    box.setObjectName("group")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(14, 12, 14, 14)
    lay.setSpacing(10)
    if title:
        lay.addWidget(label(title, "h2"))
    for it in items:
        if isinstance(it, QWidget):
            lay.addWidget(it)
        else:
            lay.addLayout(it)
    return box


def section(icon_name: str, title: str, frame: QFrame | None = None) -> tuple[QFrame, QVBoxLayout]:
    """A card of a narrow side panel: an icon + heading row, then the content added to the returned layout.

    `frame` lets the caller keep its own widget as the card (e.g. a block that is shown or hidden as a whole). The margins are
    small so a section still fits the right panel without a horizontal scroll.
    """
    box = frame if frame is not None else QFrame()
    box.setObjectName("group")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(12, 10, 12, 12)
    lay.setSpacing(8)
    head = QHBoxLayout()
    head.setSpacing(6)
    head.addWidget(icon_label(icon_name, px(16)))
    head.addWidget(label(title, "h2"), 1)
    lay.addLayout(head)
    return box, lay


def pair(a: QWidget, b: QWidget) -> QHBoxLayout:
    """Two fields side by side, equal width."""
    row = QHBoxLayout()
    row.setSpacing(12)
    row.addWidget(a, 1)
    row.addWidget(b, 1)
    return row


def left(widget: QWidget) -> QHBoxLayout:
    """A widget (e.g. a small button) at its natural width, at the left edge - not stretched over the whole row."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(widget)
    row.addStretch(1)
    return row


def field(caption: str, widget: QWidget) -> QWidget:
    """A small caption above a widget (as in the browser editor)."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(4)
    lay.addWidget(label(caption, "dim", wrap=True))
    lay.addWidget(widget)
    return w


def input_items(names: Iterable[str], text: bool = False) -> list[tuple[str, str, str]]:
    """Pad inputs as list items: the button icon (the full name in the tooltip); text=True adds the name next to it."""
    from rx_qt_icons import tip
    return [(n, tip(n) if text else "", n) for n in names]


class Combo(QComboBox):
    """A list with values (userData) - selecting by value, not by index; set_data emits no signals.

    An item: (value, text) or (value, text, icon) - the icon is a name from rx_qt_icons (a pad button etc.).
    """

    changed = Signal(object)     # the new value (userData)

    def __init__(self, items: Iterable[tuple[Any, ...]] = ()) -> None:
        """Build the list from `items`; `changed` fires only on user selection (activated), the tooltip follows the current item."""
        super().__init__()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(22, 22))
        # a long item does not stretch the window - the list takes the width from the layout, the text is elided
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(6)
        self.set_items(items)
        self.activated.connect(lambda i: self.changed.emit(self.itemData(i)))
        self.currentIndexChanged.connect(lambda i: self.setToolTip(self.itemData(i, Qt.ItemDataRole.ToolTipRole) or ""))

    def set_items(self, items: Iterable[tuple[Any, ...]]) -> None:
        """Replace all items without emitting signals; an item with an icon also gets that icon's tooltip."""
        from rx_qt_icons import icon, tip
        self.blockSignals(True)
        self.clear()
        for value, text, *ic in items:
            if ic and ic[0]:
                self.addItem(icon(ic[0]), text, value)
                self.setItemData(self.count() - 1, tip(ic[0]), Qt.ItemDataRole.ToolTipRole)
            else:
                self.addItem(text, value)
        self.blockSignals(False)
        self.setToolTip(self.itemData(self.currentIndex(), Qt.ItemDataRole.ToolTipRole) or "")

    def set_data(self, value: Any) -> None:
        """Select the item with this value (the first one if absent) without emitting signals."""
        i = self.findData(value)
        self.blockSignals(True)
        self.setCurrentIndex(i if i >= 0 else 0)
        self.blockSignals(False)
        self.setToolTip(self.itemData(self.currentIndex(), Qt.ItemDataRole.ToolTipRole) or "")

    def wheelEvent(self, e: QWheelEvent) -> None:
        """Ignore the wheel: it should scroll the panel, not change the list under the cursor."""
        e.ignore()


class _Slider(_FocusWheel, QSlider):
    """A slider that reacts to the wheel only when focused, so scrolling a panel does not change values."""


class SliderRow(QWidget):
    """A caption + value above a slider. Values are in display units; unit: "%", "x" (e.g. 1.25×) or ""."""

    changed = Signal(float)      # only after a user move, not after set()

    def __init__(self, caption: str, lo: float, hi: float, step: float, unit: str = "", fmt: Callable[[float], str] | None = None) -> None:
        """A slider over lo..hi (display units) in steps of `step`; `fmt` replaces the unit in the value text."""
        super().__init__()
        self.lo, self.step, self.unit, self.fmt = lo, step, unit, fmt   # fmt(v) -> the value text (instead of unit)
        self.title, self.val = label(caption, "dim", wrap=True), label("", "val")
        self.slider = _Slider(Qt.Orientation.Horizontal)
        self.slider.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.slider.setRange(0, round((hi - lo) / step))
        self.slider.valueChanged.connect(self._moved)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(self.val)
        lay.addLayout(top)
        lay.addWidget(self.slider)

    def _text(self, v: float) -> str:
        """The displayed value text: from fmt, or by unit."""
        if self.fmt is not None:
            return self.fmt(v)
        return f"{round(v)}%" if self.unit == "%" else f"{v:.2f}×" if self.unit == "x" else str(round(v))

    def value(self) -> float:
        """The current value in display units (lo + position * step)."""
        v: float = self.lo + self.slider.value() * self.step
        return v

    def set(self, v: float) -> None:
        """Set the value without emitting `changed` and refresh the label."""
        self.slider.blockSignals(True)
        self.slider.setValue(round((v - self.lo) / self.step))
        self.slider.blockSignals(False)
        self.val.setText(self._text(self.value()))

    def _moved(self, _pos: int) -> None:
        """User moved the slider: refresh the label and emit `changed`."""
        v = self.value()
        self.val.setText(self._text(v))
        self.changed.emit(v)


class ConfirmButton(QPushButton):
    """A button that needs a second click within a few seconds (instead of a dialog).

    The first click changes the label and turns it red, the second emits `confirmed`. iconic: icon only, the label
    appears once armed.
    """

    confirmed = Signal()

    def __init__(self, text: str, armed: str = "Sure?", timeout_ms: int = 3000, small: bool = False,
                 iconic: str | None = None, tip: str = "", compact: bool = False) -> None:
        """`iconic` = an icon name: an icon-only button whose text becomes the tooltip (`tip` overrides it).

        `compact` is for a narrow strip (the side menu): the button never grows a label. Armed, it turns red and the question
        shows as a tooltip next to it; set_label() puts a status text in the tooltip instead of on the button.
        """
        super().__init__("" if iconic else text)
        self._text, self._armed = ("" if iconic else text), armed
        self.compact = compact
        self.label_text = ""
        if compact:
            self.setProperty("compact", True)
        self.setProperty("small", small)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if iconic:
            from rx_qt_icons import icon
            self.setProperty("iconic", True)
            self.setIcon(icon(iconic))
            self.setIconSize(QSize(px(20), px(20)))
            self.setToolTip(tip or text)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(timeout_ms)
        self._timer.timeout.connect(self.disarm)
        self.clicked.connect(self._click)

    def _click(self) -> None:
        """First click arms the button and starts the timer; a click while armed confirms."""
        if self._timer.isActive():
            self.disarm()
            self.confirmed.emit()
        else:
            if self.compact:
                QToolTip.showText(self.mapToGlobal(QPoint(self.width(), 0)), self._armed, self, QRect(), self._timer.interval())
            else:
                self.setText(self._armed)
            set_prop(self, "armed", True)
            self._timer.start()

    def set_label(self, text: str) -> None:
        """A status text for the button (e.g. "Updating... 40%"): on the button, or in its tooltip when compact."""
        self.label_text = text
        if self.compact:
            self.setToolTip(text)
        else:
            self.setText(text)

    def disarm(self) -> None:
        """Back to the normal label and style (also called by the timeout)."""
        self._timer.stop()
        if self.compact:
            QToolTip.hideText()
        else:
            self.setText(self._text)
        self.label_text = ""
        set_prop(self, "armed", False)


class ProgressRing(QObject):
    """An animated ring as a button's icon: a track, an arc for the percent and a bright head that keeps turning.

    The percent only moves at fixed stages (the update), so the turning head is what shows that the work has not hung.
    The icon is redrawn by a timer (a pixmap per frame, cheap at this size); stop() puts the original icon back.
    """

    FRAME_MS = 33
    STEP_DEG = 10          # the head's turn per frame
    HEAD_DEG = 50          # the head's length

    def __init__(self, btn: QPushButton) -> None:
        """Attach to `btn` (the ring is drawn at its icon size); nothing changes until start()."""
        super().__init__(btn)
        self.btn, self._saved, self._pct, self._angle = btn, QIcon(), 0, 0
        self._timer = QTimer(self)
        self._timer.setInterval(self.FRAME_MS)
        self._timer.timeout.connect(self._tick)

    def running(self) -> bool:
        """Whether the ring is shown (between start() and stop())."""
        return self._timer.isActive()

    def start(self) -> None:
        """Replace the button's icon with the ring; a second call only restarts the percent (the original icon is kept)."""
        if not self.running():
            self._saved = self.btn.icon()
            self._timer.start()
        self._pct = 0
        self._tick()

    def stop(self) -> None:
        """Back to the button's own icon."""
        if self.running():
            self._timer.stop()
            self.btn.setIcon(self._saved)

    def set_value(self, pct: int) -> None:
        """The percent (0-100) the arc covers."""
        self._pct = max(0, min(100, pct))

    def _tick(self) -> None:
        """Turn the head one step and draw the next frame."""
        self._angle = (self._angle + self.STEP_DEG) % 360
        self.btn.setIcon(QIcon(self._frame(self.btn.iconSize().width())))

    def _frame(self, size: int) -> QPixmap:
        """Draw one frame at 2x so it stays sharp on scaled screens: the track, the percent arc, the turning head."""
        pm = QPixmap(size * 2, size * 2)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = max(2.0, size / 7)
        rect = QRectF(w / 2, w / 2, size - w, size - w)
        pen = QPen(QColor(TRACK), w)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(rect)
        pen.setColor(QColor(ACCENT_HI))
        p.setPen(pen)
        if self._pct:                                        # Qt angles: 1/16 degree, 0 = 3 o'clock, positive = counter-clockwise
            p.drawArc(rect, 90 * 16, -round(self._pct * 3.6 * 16))
        pen.setColor(QColor(OK))
        p.setPen(pen)
        p.drawArc(rect, (90 - self._angle) * 16, -self.HEAD_DEG * 16)
        p.end()
        return pm


class Collapsible(QWidget):
    """A collapsible section ("▸ ADVANCED"): rarely changed settings tucked away so the panel does not overwhelm.

    set_open(True) from code when something inside has been changed (so it is visible that the setting is in effect).
    """

    toggled = Signal(bool)

    def __init__(self, title: str, *items: QWidget | QLayout, opened: bool = False) -> None:
        """Wrap `items` (widgets or layouts) under a clickable header; `opened` = initially expanded."""
        super().__init__()
        self._title = title
        self.head = QPushButton()
        self.head.setObjectName("fold")
        self.head.setCursor(Qt.CursorShape.PointingHandCursor)
        self.head.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.body = QWidget()
        self.head.clicked.connect(lambda: self.set_open(not self.body.isVisibleTo(self)))
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(0, 2, 0, 0)
        bl.setSpacing(10)
        for it in items:
            if isinstance(it, QWidget):
                bl.addWidget(it)
            else:
                bl.addLayout(it)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.head)
        lay.addWidget(self.body)
        self.set_open(opened)

    def is_open(self) -> bool:
        """Whether the body is shown."""
        return self.body.isVisibleTo(self)

    def set_open(self, on: bool) -> None:
        """Show / hide the body, update the arrow in the header and emit `toggled`."""
        on = bool(on)
        self.body.setVisible(on)
        self.head.setText(("▾  " if on else "▸  ") + self._title)
        self.toggled.emit(on)


class SideTabs(QWidget):
    """Tabs in a column on the left (horizontal text, one under another) with the pages stacked on the right.

    A QTabWidget on the West side turns the text sideways; this has the few QTabWidget methods the settings window uses
    (addTab, count, currentIndex, setCurrentIndex, indexOf, tabText, tabIcon, currentChanged), so it is a drop-in.
    The tabs are buttons, so a keyboard / pad (TV mode) moves between them like between any buttons.
    """

    currentChanged = Signal(int)      # noqa: N815 - the QTabWidget signal name, so the settings window code stays as it was
    NAV_W = 196

    def __init__(self) -> None:
        """An empty column of tabs next to an empty stack of pages."""
        super().__init__()
        self._buttons: list[QPushButton] = []
        self._group = QButtonGroup(self)
        self._stack = QStackedWidget()
        self._nav = QVBoxLayout()
        self._nav.setContentsMargins(0, 0, 0, 0)
        self._nav.setSpacing(4)
        self._nav.addStretch(1)
        nav = QWidget()
        nav.setFixedWidth(px(self.NAV_W))
        nav.setLayout(self._nav)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(px(14))
        lay.addWidget(nav)
        lay.addWidget(self._stack, 1)

    def addTab(self, page: QWidget, icon: QIcon, text: str) -> int:
        """Append a tab (the first one becomes the current one) -> its index."""
        b = QPushButton(text)
        b.setIcon(icon)
        b.setIconSize(QSize(px(20), px(20)))
        b.setCheckable(True)
        b.setProperty("nav", "true")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        index = len(self._buttons)
        b.clicked.connect(lambda _c=False, i=index: self.setCurrentIndex(i))
        self._group.addButton(b)
        self._buttons.append(b)
        self._nav.insertWidget(index, b)           # above the stretch that keeps the tabs at the top
        self._stack.addWidget(page)
        if index == 0:
            b.setChecked(True)
        return index

    def count(self) -> int:
        """The number of tabs."""
        return len(self._buttons)

    def currentIndex(self) -> int:
        """The index of the shown page."""
        return self._stack.currentIndex()

    def setCurrentIndex(self, i: int) -> None:
        """Show page `i`, check its tab and emit `currentChanged` when it differs from the shown one."""
        if not 0 <= i < len(self._buttons):
            return
        self._buttons[i].setChecked(True)
        if i != self._stack.currentIndex():
            self._stack.setCurrentIndex(i)
            self.currentChanged.emit(i)

    def indexOf(self, page: QWidget) -> int:
        """The index of the tab holding `page`, -1 when there is none."""
        return self._stack.indexOf(page)

    def tabText(self, i: int) -> str:
        """The caption of tab `i`."""
        text: str = self._buttons[i].text()
        return text

    def tabIcon(self, i: int) -> QIcon:
        """The icon of tab `i`."""
        icon: QIcon = self._buttons[i].icon()
        return icon


class CornerFrame(QFrame):
    """A frame floating over the top-right corner of `pad` (the pad drawing); it follows the drawing's resizes.

    The live previews of the Gyro tab (tilt, gyro aim) are built on it. `y_offset` moves the frame down, so that a second
    preview can sit under the first one instead of covering it.
    """

    def __init__(self, pad: QWidget, gap: int = 12) -> None:
        """Create the (not yet placed) frame as a child of `pad`; `gap` = the distance to the corner [px]."""
        super().__init__(pad)
        self.pad, self.gap, self.y_offset = pad, gap, 0
        pad.installEventFilter(self)       # keep the corner when the drawing is resized

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """Keep the frame in the corner when the pad drawing is resized."""
        if obj is self.pad and event.type() == QEvent.Type.Resize:
            self.place()
        return False

    def place(self) -> None:
        """Fit to its content and move to the top-right corner of the pad drawing (below `y_offset`)."""
        self.adjustSize()
        self.move(self.pad.width() - self.width() - self.gap, self.gap + self.y_offset)

    def set_offset(self, y: int) -> None:
        """Move the frame `y` px down from the corner (no-op when it is there already)."""
        if y != self.y_offset:
            self.y_offset = y
            self.place()


PREVIEW_W, PREVIEW_GAP, PREVIEW_VIEW_PX = 360, 12, 110     # the floating previews: width, gap to the pad drawing's corner, view size [px]
PREVIEW_IDLE = "#8e96ab"                                    # the output marker while the feature does not steer


class PreviewFrame(CornerFrame):
    """A live preview over the pad drawing (tilt, gyro aim): the view on the left, a title, numbers and a status line on the right."""

    def __init__(self, pad: QWidget, view: QWidget, title: str) -> None:
        """Create the (hidden) preview of `view` floating over the pad drawing `pad`."""
        super().__init__(pad, PREVIEW_GAP)
        self.setObjectName("group")
        self._texts: tuple[str, str] | None = None     # the texts last laid out (the size is recomputed only when they change)
        lay = QHBoxLayout(self)             # compact: the view on the left, the texts on the right - fits above the pad drawing
        lay.setContentsMargins(10, 8, 12, 8)
        lay.setSpacing(10)
        self.view = view
        self.numbers = label("", "dim", wrap=True)
        self.status = label("", "dim", wrap=True)
        texts = QVBoxLayout()
        texts.setSpacing(4)
        texts.addWidget(label(title, "h2"))
        texts.addWidget(self.numbers)
        texts.addWidget(self.status)
        texts.addStretch(1)
        lay.addWidget(view)
        lay.addLayout(texts, 1)
        self.setFixedWidth(PREVIEW_W)
        self.hide()

    def reveal(self) -> bool:
        """Show the preview on top; True when it was hidden until now (it needs a re-layout)."""
        if self.isVisible():
            return False
        self.show()
        self.raise_()
        return True

    def set_texts(self, numbers: str, status: str, fresh: bool) -> None:
        """Show the texts; re-layout only for new texts or a fresh show (a pad resize is handled by the event filter)."""
        if (numbers, status) != self._texts:
            self._texts = (numbers, status)
            self.numbers.setText(numbers)
            self.status.setText(status)
            fresh = True
        if fresh:
            self.place()


def draw_output_marker(p: QPainter, at: QPointF, driving: bool) -> None:
    """The stick output of a preview: a ring with a cross, green while the feature steers."""
    p.setPen(QPen(QColor(OK if driving else PREVIEW_IDLE), 2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(at, 7, 7)
    p.drawLine(QPointF(at.x() - 11, at.y()), QPointF(at.x() + 11, at.y()))
    p.drawLine(QPointF(at.x(), at.y() - 11), QPointF(at.x(), at.y() + 11))

class SegmentBar(QWidget):
    """A thin bar of coloured segments (latency components): a segment's width = its share of the total."""

    def __init__(self, height: int = 6) -> None:
        """An empty bar `height` px high."""
        super().__init__()
        self.setFixedHeight(height)
        self.parts: tuple[tuple[float, str], ...] = ()

    def sizeHint(self) -> QSize:
        """A wide, flat default size."""
        return QSize(120, self.height())

    def set(self, parts: Iterable[tuple[float, str]]) -> None:
        """Parts = [(value, colour)]; an empty list = the track only."""
        parts = tuple((max(0.0, v), c) for v, c in parts)
        if parts != self.parts:
            self.parts = parts
            self.update()

    def paintEvent(self, _e: QPaintEvent) -> None:
        """Clip to a rounded track, then paint each segment proportionally (a 1.5 px gap between segments)."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        track = QPainterPath()
        track.addRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        p.setClipPath(track)
        p.fillRect(QRectF(0, 0, w, h), QColor(LINE))
        total = sum(v for v, _ in self.parts)
        x = 0.0
        for k, (v, color) in enumerate(self.parts):
            seg = w * v / total if total > 0 else 0
            last = k == len(self.parts) - 1
            p.fillRect(QRectF(x, 0, seg if last else max(0.0, seg - 1.5), h), QColor(color))
            x += seg


class BatteryBar(QWidget):
    """A rounded battery bar; pct = None -> an empty track (unknown state)."""

    def __init__(self, height: int = 10) -> None:
        """A bar `height` px high showing an unknown level."""
        super().__init__()
        self.setFixedHeight(height)
        self.pct: float | None = None
        self.color = QColor(OK)

    def sizeHint(self) -> QSize:
        """A wide, flat default size."""
        return QSize(120, self.height())

    def set(self, pct: float | None, color: Any) -> None:
        """Update the percentage and colour; repaint only when something changed."""
        color = QColor(color)
        if (pct, color) != (self.pct, self.color):
            self.pct, self.color = pct, color
            self.update()

    def paintEvent(self, _e: QPaintEvent) -> None:
        """Paint the track, then the filled part (never narrower than its height)."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(TRACK))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        if self.pct:
            p.setBrush(self.color)
            p.drawRoundedRect(QRectF(0, 0, max(w * self.pct / 100, h), h), h / 2, h / 2)   # min. width = a dot


class BatteryPill(QLabel):
    """The sender pill ("● Sender online (87%)"); with a battery its charge is the background, filled from the left.

    The fill colour follows the level (the caller picks it). While the device charges, a wave runs along the top edge of
    the pill (inside the top padding, over the filled part only) - the background itself stays still. Without a battery
    (pct = None) it is a plain QSS pill. The wave is a repaint timer that runs only while charging, only for a visible
    window, and not while `animate()` says no (a game in the foreground: the window is not worth any CPU then).
    """

    FILL_ALPHA = 90            # the text on top must stay readable
    WAVE_MS = 50               # 20 frames a second is smooth enough for a slow wave
    WAVE_PERIOD_S = 1.6        # the wave moves one wavelength in this time

    def __init__(self, animate: Callable[[], bool] = lambda: True) -> None:
        """A pill without a battery; `animate` is asked before every wave frame."""
        super().__init__("")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName("pill")
        self._animate = animate
        self._pct: int | None = None
        self._color = QColor(OK)
        self._charging = False
        self._timer = QTimer(self)
        self._timer.setInterval(self.WAVE_MS)
        self._timer.timeout.connect(self._tick)

    def set_battery(self, pct: int | None, color: Any = OK, charging: bool = False) -> None:
        """Show the charge level (None = no battery: a plain pill); repaints only when something changed."""
        color = QColor(color)
        if (pct, color, charging) == (self._pct, self._color, self._charging):
            return
        self._pct, self._color, self._charging = pct, color, charging
        set_prop(self, "battery", pct is not None)      # the QSS drops the opaque background, so the fill can be painted
        if charging and pct and not self._timer.isActive():
            self._timer.start()
        elif not (charging and pct):
            self._timer.stop()
        self.update()

    def _tick(self) -> None:
        """One wave frame - skipped while the window is hidden / minimised or a game is in the foreground."""
        if self.isVisible() and not self.window().isMinimized() and self._animate():
            self.update()

    def _wave(self, width: float) -> QPainterPath:
        """The band along the top edge, `width` px wide, with a wavy lower edge that moves to the right."""
        wavelength, amp, base = px(26), px(1.5), px(3)
        phase = 2 * math.pi * ((time.monotonic() % self.WAVE_PERIOD_S) / self.WAVE_PERIOD_S)
        path = QPainterPath()
        path.moveTo(0, 0)
        step = max(px(3), 2)
        x = 0.0
        while x < width:
            path.lineTo(x, base + amp * (1 + math.sin(2 * math.pi * x / wavelength - phase)))
            x += step
        path.lineTo(width, base + amp * (1 + math.sin(2 * math.pi * width / wavelength - phase)))
        path.lineTo(width, 0)
        path.closeSubpath()
        return path

    def paintEvent(self, e: QPaintEvent) -> None:
        """Paint the track, the charge fill and (charging) the wave; then the QLabel draws the border and the text."""
        if self._pct is not None:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()
            shape = QPainterPath()
            shape.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), px(11), px(11))     # the radius of QLabel#pill in the QSS
            p.setClipPath(shape)
            p.fillPath(shape, QColor(TRACK))
            fill_w = w * self._pct / 100
            fill = QColor(self._color)
            fill.setAlpha(self.FILL_ALPHA)
            p.fillRect(QRectF(0, 0, fill_w, h), fill)
            if self._charging and fill_w > 0:
                wave = QColor(CHARGE)
                wave.setAlpha(210)
                p.fillPath(self._wave(fill_w), wave)
            p.end()                       # the QLabel paints on the same device right after this
        super().paintEvent(e)


class Segmented(QFrame):
    """An option switch in one "rail" ([ Result ][ Physical ]).

    The selected option is a raised pill, the options have equal width and spacing, so they do not merge into one
    button.
    """

    changed = Signal(str)
    GAP = 4

    def __init__(self, options: Iterable[tuple[str, str]]) -> None:
        """`options` = [(key, text)], laid out in one rail."""
        super().__init__()
        self.setObjectName("segment")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(self.GAP)
        self.group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("seg", "true")
            self.group.addButton(b)
            self.buttons[key] = b
            lay.addWidget(b)
            b.clicked.connect(lambda _c=False, k=key: self.changed.emit(k))
        self._equalize()

    def _equalize(self) -> None:
        """Equal option width (the width of the longest text, measured for the bold - selected - version)."""
        widths = []
        for b in self.buttons.values():
            f = b.font()
            f.setBold(True)
            widths.append(QFontMetrics(f).horizontalAdvance(b.text()))
        w = max(widths, default=0) + 36
        for b in self.buttons.values():
            b.setMinimumWidth(w)

    def set(self, key: str) -> None:
        """Check the option with this key."""
        self.buttons[key].setChecked(True)

    def value(self) -> str:
        """The key of the checked option; the first one when nothing is checked yet (never raises)."""
        return next((k for k, b in self.buttons.items() if b.isChecked()), next(iter(self.buttons), ""))
