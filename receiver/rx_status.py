"""Receiver: texts and quality levels for the window (link, battery) - pure functions, no Qt, easy to test."""
from __future__ import annotations

from typing import Final, TypeAlias

import rx_latency
import rx_state as S
from proto import (CAP_TRIGGERS, RUMBLE_EVDEV, SENDER_VERSION, RUMBLE_HIDRAW, STATE_CHARGING, WHY_ACCESS, WHY_NO_HIDRAW, WHY_NOT_FOUND,
                   WHY_OFF)
from rx_i18n import _

Info: TypeAlias = tuple[float | None, int, int, float]       # (rtt ms, pad Hz, motion Hz, receive time)

INFO_MAX_AGE: Final = 3.0   # an "info" packet older than this = no ping / Hz data
LAT_WARN_MS: Final = 6.0             # pad -> game latency (mean): above = yellow / red
LAT_BAD_MS: Final = 15.0
LINK_WARN_RTT_MS: Final = 5.0           # ping above this / loss above LINK_WARN_LOSS = a noticeable link problem
LINK_BAD_RTT_MS: Final = 20.0
LINK_WARN_LOSS_PCT: Final = 1.0
LINK_BAD_LOSS_PCT: Final = 5.0
BATT_WARN_PCT: Final = 30
PCT_MAX: Final = 100                    # a battery level above this means "unknown"


def fresh_info(i: int, now: float) -> Info | None:
    """Return the latest "info" packet of the sender (rtt, pad Hz, motion Hz, receive time), or None when it is too old."""
    inf = S.info[i]
    return inf if inf and now - inf[3] < INFO_MAX_AGE else None


def link_parts(i: int, now: float) -> list[tuple[str, str]]:
    """Return [(kind, text)] for a connected pad: ping and Hz come from the sender, loss and packets/s are computed here."""
    if not S.alive[i]:
        return []
    parts: list[tuple[str, str]] = []
    inf = fresh_info(i, now)
    if inf:
        rtt, pad_hz, _motion_hz, _t = inf
        parts.append(("ping", _("ping {ms} ms").format(ms=f"{rtt:.1f}") if rtt is not None else "ping —"))
        parts.append(("hz", _("pad {hz} Hz").format(hz=pad_hz)))
    if S.link_loss is not None:
        parts.append(("loss", _("strata {pct}%").format(pct=f"{S.link_loss:.1f}")))
    parts.append(("pps", _("{n} pkt/s").format(n=f"{S.pps[i]:.0f}")))
    return parts


def link_text(i: int, now: float) -> str:
    """Join the link parts into one line."""
    return "  ·  ".join(t for _, t in link_parts(i, now))


def ping_text(i: int, now: float) -> str:
    """Return "ping 1.2 ms" (pad card, while there is no pad -> game latency measurement yet) or "—"."""
    inf = fresh_info(i, now)
    return _("ping {ms} ms").format(ms=f"{inf[0]:.1f}") if inf and inf[0] is not None else "—"


def link_level(i: int, now: float) -> str:
    """Rate the link: "ok" = good, "warn" = noticeable (ping > 5 ms / loss > 1 %), "bad" = poor (ping > 20 ms / loss > 5 %)."""
    inf = fresh_info(i, now)
    rtt = (inf[0] if inf else None) or 0
    loss = S.link_loss or 0.0
    if rtt > LINK_BAD_RTT_MS or loss > LINK_BAD_LOSS_PCT:
        return "bad"
    if rtt > LINK_WARN_RTT_MS or loss > LINK_WARN_LOSS_PCT:
        return "warn"
    return "ok"


def latency(i: int) -> rx_latency.Summary | None:
    """Return the pad -> game latency over the last seconds (rx_latency.Summary) or None (no samples / pad disconnected)."""
    return rx_latency.summary(i) if S.alive[i] else None


def button_latency(i: int) -> rx_latency.Summary | None:
    """Return the button -> game latency over the last presses, or None (pad disconnected / no presses).

    It survives a short silence of the pad - it restarts only when the pad in the slot changes or on a reset from the
    window.
    """
    return rx_latency.buttons(i) if S.alive[i] else None


def lat_level(summary: rx_latency.Summary | None) -> str:
    """Rate the latency alone (mean): "ok" | "warn" | "bad" | "" (no measurement)."""
    if summary is None:
        return ""
    return "bad" if summary.avg > LAT_BAD_MS else "warn" if summary.avg > LAT_WARN_MS else "ok"


def latency_level(summary: rx_latency.Summary | None, i: int, now: float) -> str:
    """Rate the latency (mean) together with the link: "ok" | "warn" | "bad"."""
    order = ("ok", "warn", "bad")
    return max((x for x in (link_level(i, now), lat_level(summary)) if x), key=order.index, default="ok")


def stats_text(summary: rx_latency.Summary) -> str:
    """Format "usually <= 3.1 · max 4.0" - the second, small part of the latency label on the pad card.

    "usually" = the 95th percentile (95 of 100 measurements no slower) - "p95" meant nothing to the user; the
    explanation is in the tooltip.
    """
    return _("zwykle ≤ {p95} · max {max}").format(p95=f"{summary.p95:.1f}", max=f"{summary.max:.1f}")


def latency_parts(summary: rx_latency.Summary) -> list[tuple[str, str, float]]:
    """Return [(segment key, description, ms)] in the order of the signal path; Bluetooth only when the sender measures it."""
    rows: list[tuple[str, str, float | None]] = [
        ("bt", _("Bluetooth (ponad minimum)"), summary.bt), ("phone", _("Nadajnik (jądro → wysłanie)"), summary.phone),
        ("net", _("Sieć"), summary.net), ("pc", _("PC (odbiór → wirtualny pad)"), summary.pc)]
    return [(k, text, ms) for k, text, ms in rows if ms is not None]


def low_pct() -> int:
    """Return the low-battery threshold [%] - shared by the card warning and the lightbar blinking (Settings -> Lightbar)."""
    import rx_settings
    return rx_settings.cur.lightbar.low_pct


def battery_level(pct: float, charging: bool, low_batt: float) -> str:
    """Rate the battery: "charge" | "bad" (below the threshold) | "warn" (up to 30 %) | "ok"."""
    return "charge" if charging else "bad" if pct <= low_batt else "warn" if pct <= BATT_WARN_PCT else "ok"


def is_low(i: int, low_batt: float) -> bool:
    """Tell whether the pad is connected, the battery is known, it is not charging and it is below the threshold."""
    pct, flags = S.batt_info[i]
    return bool(S.alive[i]) and pct <= PCT_MAX and not flags & STATE_CHARGING and pct <= low_batt


def sender_mismatch(i: int) -> bool:
    """Tell whether the sender of pad i runs another version than this receiver (its version packet; unknown = no)."""
    info = S.sender_info[i]
    return info is not None and info[0] != SENDER_VERSION


def version_text() -> str:
    """The hint for a sender in another version (both sides are updated together)."""
    return _("Nadajnik jest w innej wersji niż odbiornik - kliknij Aktualizuj.")


def rumble_status(i: int) -> tuple[str, str, str]:
    """Describe the pad rumble according to the sender: (text, level, tooltip) for the card in the window."""
    info = S.sender_info[i]
    if info is None:
        return _("wibracja: brak danych"), "warn", _("Nadajnik nie przysłał jeszcze opisu tego pada.")
    if sender_mismatch(i):
        return _("wibracja: inna wersja nadajnika"), "warn", version_text()
    bits, why = info[1] & (RUMBLE_EVDEV | RUMBLE_HIDRAW), info[2]     # the remaining bits are other capabilities of the sender
    if not bits:
        text, tip = {
            WHY_OFF: (_("wibracja: wyłączona"), _("W sender.toml ustaw rumble = \"auto\".")),
            WHY_ACCESS: (_("wibracja: brak uprawnień"),
                         _("Nadajnik nie może otworzyć /dev/hidraw - uruchom go przez doas albo zainstaluj usługę: "
                           "doas ./install-service.sh")),
            WHY_NO_HIDRAW: (_("wibracja: brak w jądrze"),
                            _("Jądro nadajnika nie ma CONFIG_PLAYSTATION_FF ani CONFIG_HIDRAW - bez jednej z nich pad nie wibruje.")),
            WHY_NOT_FOUND: (_("wibracja: nie znaleziono pada"),
                            _("Nadajnik nie znalazł /dev/hidraw tego pada - na nadajniku: doas python3 sender_rumble.py --test")),
        }.get(why, (_("wibracja: niedostępna"), _("Na nadajniku: doas python3 sender_rumble.py --test")))
        return text, "bad", tip
    ways = [w for b, w in ((RUMBLE_EVDEV, _("sterownik")), (RUMBLE_HIDRAW, "HID")) if bits & b]
    return _("wibracja: {ways}").format(ways=" + ".join(ways)), "", ""


def triggers_status(i: int) -> tuple[str, str]:
    """Tell whether the sender will set trigger effects for this pad: (text, level).

    ("", "") = works, the pad is disconnected or the sender has not described the pad yet.
    """
    info = S.sender_info[i]
    if not S.alive[i] or info is None:
        return "", ""
    if sender_mismatch(i):
        return version_text(), "warn"
    if not info[1] & CAP_TRIGGERS:
        return _("Opór wymaga raportu HID w nadajniku (jak wibracja przez HID) - nadajnik go nie ma."), "warn"
    import rx_master        # lazily: rx_master pulls in threads and WinAPI, and the status is also read without them
    if not rx_master.allowed(i, "triggers"):
        return _("Efekty spustów są tylko dla pada master (Ustawienia -> Master)."), "warn"
    import rx_fbcfg
    if rx_fbcfg.trig(i) == 0:
        return _("Efekty spustów są wyłączone (intensywność efektów spustów: wył.)."), "warn"
    return "", ""


def battery_tip(i: int, pct: int, flags: int) -> str:
    """Return the pad's line of the tray tooltip: its number, the level and a note while charging ("n/a" for an unknown level)."""
    if pct > PCT_MAX:
        level = _("b/d")
    else:
        level = f"{pct}%" + (_(" (ładuje się)") if flags & STATE_CHARGING else "")
    return _("Pad {n}").format(n=i + 1) + ": " + level


class BatteryWatch:
    """The low-battery state of every pad: one warning per discharge (no Qt, so the rule can be tested without a window)."""

    HYSTERESIS_PCT: Final = 5       # the level must climb this far above the threshold (or the pad must charge) to warn again

    def __init__(self, n: int) -> None:
        """Start with no pad warned."""
        self.warned = [False] * n

    def check(self, i: int, pct: int, flags: int) -> bool:
        """Update pad i with its battery reading; return True when the low-battery warning must be raised now."""
        low = low_pct()
        if is_low(i, low) and not self.warned[i]:
            self.warned[i] = True
            return True
        if self.warned[i] and (flags & STATE_CHARGING or (pct <= PCT_MAX and pct > low + self.HYSTERESIS_PCT)):
            self.warned[i] = False
        return False
