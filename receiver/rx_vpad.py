"""Receiver: virtual pads on demand.

A DualSense, a DS4 or an Xbox 360 pad through HIDMaestro (rx_hm); feedback from the game goes to rx_feedback.

Which virtual pad a slot gets follows the physical pad (the sender's padkind packet, settings vpad.mirror): a DualSense -> a
DualSense, a DualShock 4 -> a DS4, an Xbox or any other pad (Switch Pro too) -> an Xbox 360 pad. Mirror off: always a DualSense.

HIDMaestro is the only backend: it needs administrator rights and .NET 10, and the receiver downloads the pinned version itself
(rx_hm_update) unless the settings name an own DLL. When it cannot load (no DLL yet, no .NET, no admin, a driver error) or a pad
cannot be created, the slot has no virtual pad: the reason goes to the log, the pad card and the Pads tab (errors, hm_note), and
the slot tries again on the pad's next connection, after a change of the DLL path or right after a download / .NET install
(retry_failed). Changing the DLL path in the window unplugs and recreates the pads (no restart).

Fixed player order (fixed_slots): games, Steam and Windows number pads by the order in which devices appear.
When the pad of slot 2 connects while slot 1 is empty, slot_mode decides how pad 2 stays player 2:
- placeholder (default): pad 2 first waits the grace time (vpad.slot_grace_ms, 1 s) for pad 1 (two pads switched on together never need a
  placeholder, so Steam Input sees no extra device). Only if pad 1 is still missing, slot 1 gets a neutral virtual pad
  that pad 1 later takes over. It disappears together with the last pad of a higher slot. The placeholder is the kind of pad the
  slot last had (last_family), so an Xbox pad coming back takes over an Xbox placeholder instead of re-plugging behind pad 2.
- hold: pad 2's virtual pad waits longer (HOLD_WAIT) for pad 1 and never uses a placeholder; if pad 1 does not come,
  pad 2 is plugged in alone (and may then be player 1).
"""
import threading
import time
from collections.abc import Sequence
from typing import Any, Final

import rx_events as ev
import rx_feedback as F
import rx_swap
import rx_haptics
import rx_hm
import rx_latency
import rx_settings
import rx_state as S
from rx_config import C
from rx_i18n import _
from proto import PK_DS4, PK_DUALSENSE, PK_OTHER, PK_XBOX
from rx_winapi import boost_thread

HOLD_WAIT = 6.0         # hold mode: how long a higher slot waits for the lower pads to connect before plugging in alone


class Out:
    """A slot's plugged virtual pad and the buffer of its report.

    The report is sent by the thread that changed the state (push - without waking the slot thread), or by the slot
    thread (a top-up after the pad_hz limit); lock: one report at a time. The pad (rx_hm.RawPad) owns a buffer at a fixed
    address and its report format (build): the report is built in place and submit() hands that address to HIDMaestro, so a
    report is neither allocated nor copied on the Python side.
    """
    __slots__ = ("pad", "build", "ba", "counter", "last", "lock")

    def __init__(self, pad: Any) -> None:
        """Wrap a created pad: its builder and its buffer."""
        self.pad = pad
        self.build = pad.build
        self.ba = pad.buf
        self.counter, self.last = 0, 0.0
        self.lock = threading.Lock()

    def send(self, idx: int) -> None:
        """Send the freshest state to the virtual pad of slot idx (call under self.lock); ends the change latency measurement.

        The state is the one of the physical pad that feeds this virtual pad: its own, or the partner's while the players
        are swapped (rx_swap). Nothing is sent once the slot released this Out (_release_slot): a push() that took it just
        before would otherwise build a report into the buffer of a pad that is being closed.
        """
        pad = self.pad
        if pad is None:
            return
        src = rx_swap.route(idx)
        with S.lock:
            s = S.states[src]
            self.build(S.output(src), self.counter, S.mouse_mode[src], self.ba)     # Test view: neutral
            lat, s.lat = s.lat, None
            blat, s.blat = s.blat, None
        self.counter += 1
        pad.submit()
        self.last = time.perf_counter()
        if lat is not None or blat is not None:
            done = time.perf_counter_ns()
            if lat is not None:
                rx_latency.add(src, lat, done)
            if blat is not None:
                rx_latency.add_button(src, blat, done)


outs: list[Out | None] = []   # Out per slot or None (the virtual pad is not plugged)
kinds: list[str | None] = []   # the virtual pad of a slot (rx_hm pad kind): "ds5" / "ds4" / "x360", None (window)
last_family: list[int] = []   # the family (PK_*) of the physical pad a slot last had: placeholders and a pad before its padkind
holding: set[int] = set()   # placeholder mode: slots that stopped waiting for lower pads - the lower slots now hold the place
failing: list[bool] = []   # the slot could not create a pad - higher slots do not wait for it; it tries again on the next connection
_failed_at: list[tuple[float | None, int, int] | None] = []   # (connection, gen, retry_gen) of that failed attempt (_gave_up)
errors: list[str] = []    # per slot: why its pad has no virtual pad ("" = none), for the pad card
interval = 0.0            # 1 / pad_hz
gen = 0                   # another DLL in the settings: plugged pads unplug and are created again with it
retry_gen = 0             # retry_failed(): failed slots try again now instead of on the pad's next connection
hm_note: str | None = None   # the last reason HIDMaestro could not load (window: the Pads tab, the pad cards)
_hm_warned: str | None = None   # this reason has already reached the console (no repeats on every connection)

LABELS: Final = {"ds5": "DualSense", "ds4": "DualShock 4", "x360": "Xbox 360"}   # the kinds by name (console, self-test report)
KIND_WAIT_S = 0.1      # how long a connecting pad's slot waits for the padkind packet (it follows the ident packet within milliseconds)


def init() -> None:
    """Prepare the per-slot lists, the minimum report interval (1 / pad_hz) and hook push into S.notify."""
    global interval
    F.init()
    n = C.NUM_PADS
    outs[:] = [None] * n
    kinds[:] = [None] * n
    last_family[:] = [PK_DUALSENSE] * n
    failing[:] = [False] * n
    _failed_at[:] = [None] * n
    errors[:] = [""] * n
    interval = 1.0 / C.PAD_HZ if C.PAD_HZ else 0.0
    S.push = push


def push(idx: int) -> None:
    """A slot state change (S.notify).

    The report to HIDMaestro at once in the thread that brought it (usually the network thread) - without switching to the
    slot thread. Too early per pad_hz, the virtual pad not plugged or busy with another report -> the slot thread sends the
    freshest state (changes within the pad_hz window merge into one report, nothing is lost).
    """
    v = rx_swap.route(idx)                   # the virtual pad fed by this physical pad (the partner's while the players are swapped)
    o = outs[v] if v < len(outs) else None
    if o is None or not o.lock.acquire(blocking=False):
        S.wake[v].set()
        return
    try:
        if time.perf_counter() - o.last < interval:
            S.wake[v].set()
            return
        S.wake[v].clear()                    # the report below already contains this change
        o.send(v)
    except Exception:  # noqa: BLE001 - any report error goes to the slot thread, which logs it
        S.wake[v].set()                      # a HIDMaestro error will be handled (and logged) by the slot thread
    finally:
        o.lock.release()


def fixed_slots() -> bool:
    """Whether the fixed player order (placeholder pads) is enabled."""
    return rx_settings.cur.vpad.fixed_slots


def placeholders() -> bool:
    """Whether empty lower slots are held by a placeholder pad (fixed order in placeholder mode)."""
    cfg = rx_settings.cur.vpad
    return cfg.fixed_slots and cfg.slot_mode == "placeholder"


def _wait_lower(idx: int, timeout: float) -> bool | None:
    """Wait until every lower slot has its physical pad; -> True = they do, False = timeout, None = not needed any more / stop.

    The slot may be a placeholder itself (no pad of its own, a higher slot waits for it): it waits like a real pad does, and
    only a slot that is no longer needed() gives up. Checking for its own pad here made every placeholder above slot 0 give
    up at once: with three slots and a pad in slot 2 alone, slot 1 never got its placeholder, and slot 2 waited ORDER_WAIT
    (10 s) before plugging in as player 2.
    """
    def state() -> str | None:
        if S.stop.is_set() or not needed(idx):
            return "gone"
        return "ready" if all(S.want[j].is_set() or S.plugged[j] for j in range(idx)) else None

    r = S.wait_slots(state, timeout)        # woken by every slot change (S.slots_touched), no polling
    return None if r == "gone" else r == "ready"


def hold_for_lower(idx: int, timeout: float | None = None) -> bool:
    """Before plugging slot idx in: give the lower pads a moment to connect, so the pads come up in slot order.

    hold: waits HOLD_WAIT and then plugs in alone (no placeholder device, but the order may then be wrong).
    placeholder: waits only the grace time (slot_grace_ms); if a lower pad is still missing, the slot goes to `holding`, which makes
    the lower slots plug a placeholder first (see needed()). Pads switched on together therefore need no placeholder at all.
    -> False when the pad left while waiting or the receiver stops (nothing to plug in).
    """
    cfg = rx_settings.cur.vpad
    if not cfg.fixed_slots:
        return True
    hold = cfg.slot_mode == "hold"
    r = _wait_lower(idx, timeout if timeout is not None else (HOLD_WAIT if hold else cfg.slot_grace_ms / 1000))
    if r is False:
        if hold:
            print(f"Controller {idx}: lower pads did not connect in time - plugging in alone")
        else:
            holding.add(idx)
            S.slots_touched()               # the lower slots are needed now (placeholders)
    return r is not None


def needed(idx: int) -> bool:
    """The slot should have a virtual pad.

    Its pad is connected or (placeholder mode) a higher slot is waiting for it / already plugged - then this slot holds the
    place with a placeholder pad, so that the player numbering in the game matches the slot number.
    """
    if S.want[idx].is_set():
        return True
    return placeholders() and any(j in holding or S.plugged[j] for j in range(idx + 1, len(S.want)))


def _gave_up(j: int) -> bool:
    """Slot j failed to create its pad and waits for a change: the same connection, DLL and retry_failed() as at that attempt.

    Only then may higher slots skip it in wait_turn. A slot that is about to try again (the pad reconnected, the download finished:
    retry_failed) is waited for as usual - otherwise the slots that all failed together would race each other and the player
    order would follow whose PnP happened to be faster.
    """
    return failing[j] and j < len(_failed_at) and _failed_at[j] == (_connection(j), gen, retry_gen)


def wait_turn(idx: int, timeout: float = rx_hm.ORDER_WAIT) -> bool:
    """Virtual pads are plugged in slot order.

    Windows / Steam / XInput number players by the order in which devices appear, so slot 0 (the same pad thanks to the
    sender's slots.json) stays player 1 even when the packets of slot 1 arrived a fraction of a second earlier. It waits
    only for slots that also need a pad (and have no backend error), at most timeout.
    """
    def ready() -> bool:
        return not any(needed(j) and not S.plugged[j] and not _gave_up(j) for j in range(idx))

    return bool(S.wait_slots(lambda: S.stop.is_set() or ready(), timeout)) and not S.stop.is_set()


def vpad_changed(old: rx_settings.Settings, new: rx_settings.Settings) -> None:
    """Settings: another DLL -> pads are created again; another order / mirror -> the slot threads check it at once.

    The mirror switch does not bump ``gen``: _pump re-plugs only the slots whose virtual pad really changes (an Xbox / DS4 pad);
    a DualSense keeps its virtual pad.
    """
    global gen, _hm_warned
    if old.vpad.hm_dll != new.vpad.hm_dll:
        rx_hm.reset()
        _hm_warned = None
        gen += 1
    if old.vpad != new.vpad:
        S.slots_touched()                   # the order / mode decides needed(): the slot threads look again (S.wake too)


rx_settings.on_change(vpad_changed)


def retry_failed() -> None:
    """HIDMaestro may work now (a download or a .NET install finished): slots without a virtual pad try again at once.

    Plugged pads are not touched (no re-plug during a game); only the slots that are waiting for their pad's next connection.
    """
    global retry_gen, _hm_warned
    rx_hm.reset()
    _hm_warned = None
    retry_gen += 1
    S.slots_touched()


def _note_hm(text: str) -> None:
    """Why HIDMaestro cannot load: kept for the window (hm_note) and printed to the console once per reason.

    The event log gets it from the slot that needed a pad (_slot_error), so a reason nobody hit (no pad connected) stays quiet.
    """
    global hm_note, _hm_warned
    hm_note = text
    if text != _hm_warned:
        _hm_warned = text
        print(f"HIDMaestro unavailable: {text}")


def attempt() -> tuple[int, int, float | None]:
    """What a HIDMaestro device attempt depends on: (gen, retry_gen, the newest pad connection).

    The receiver's own devices (rx_hidmouse, rx_ptp) keep this with a failed create and try again once it changes - the same
    rule as the virtual pads: another DLL, retry_failed() (a download or a .NET install finished) or a pad that connects.
    """
    return gen, retry_gen, max((t for t in S.connected_at if t is not None), default=None)


def hm_auto_enabled() -> bool:
    """Downloading HIDMaestro from GitHub: the automatic mode is on and there is no own DLL path."""
    cfg = rx_settings.cur.vpad
    return cfg.hm_auto and not cfg.hm_dll


def hm_installed(tag: str) -> None:
    """rx_hm_update downloaded a new version.

    Nothing was loaded -> the slots waiting for HIDMaestro create their pads now; an older one is loaded -> the new one after a
    restart (the CLR keeps one version per process).
    """
    if rx_hm.loaded() is None:
        ev.info(_("HIDMaestro {v} pobrany - wirtualne pady powstają teraz").format(v=tag))
        retry_failed()
    else:
        ev.info(_("HIDMaestro {v} pobrany - zadziała po restarcie receivera").format(v=tag))


def hm_backend() -> rx_hm.Backend | None:
    """-> the HIDMaestro backend, or None when it cannot load (the reason in hm_note)."""
    global hm_note
    try:
        b = rx_hm.get(rx_settings.cur.vpad.hm_dll)
    except rx_hm.HMError as e:
        _note_hm(_("HIDMaestro jest jeszcze pobierany") if e.missing and hm_auto_enabled() else str(e))
        return None
    hm_note = None
    return b


def no_hm_reason() -> str:
    """Why HIDMaestro does not work right now ("" when it does or nothing has tried it yet): for the window's notes."""
    return _("HIDMaestro nie działa: {why}").format(why=hm_note) if hm_note else ""


class HMUnavailableError(RuntimeError):
    """HIDMaestro cannot load, so no virtual pad can be created; the message is the reason (hm_note)."""


def physical_family(idx: int) -> int:
    """The family (PK_*) of the physical pad in a slot.

    When the sender has not said (a placeholder, a pad before its padkind packet, a lost packet) it is the family the slot last had
    (a DualSense at first): the sender keeps a pad in its slot (slots.json), so the pad that comes back is usually the same one,
    and its virtual pad - often a placeholder already plugged - does not have to be re-plugged.
    """
    k = S.pad_kind[idx] if idx < len(S.pad_kind) else None
    if k is None:
        return last_family[idx] if idx < len(last_family) else PK_DUALSENSE
    if idx < len(last_family):
        last_family[idx] = k[0]
    return k[0]


def virtual_family(idx: int) -> int:
    """The family of the virtual pad a slot should have: the physical pad's (mirror on) or always a DualSense (mirror off)."""
    return physical_family(idx) if rx_settings.cur.vpad.mirror else PK_DUALSENSE


def wait_kind(idx: int, timeout: float = KIND_WAIT_S) -> None:
    """Give a connecting pad's padkind packet a moment to arrive, so its virtual pad is plugged right the first time.

    Only a pad that is connected (not a placeholder) waits; a lost padkind costs at most ``timeout`` once per connection.
    """
    if not S.want[idx].is_set() or S.pad_kind[idx] is not None:
        return
    S.wait_slots(lambda: S.stop.is_set() or S.pad_kind[idx] is not None, timeout)   # rx_net touches the slots on padkind


def _hm_pad(hm: rx_hm.Backend, idx: int, family: int) -> tuple[Any, str]:
    """The HIDMaestro pad of a family: a DS4, an Xbox 360 pad (Xbox and other pads) or a DualSense (composite when wanted)."""
    def on_fb(motors: tuple[int, int] | None, rgb: Sequence[int] | None, trig: Any = None,
              leds: tuple[int | None, int | None] | None = None) -> None:
        large, small = motors or (None, None)
        F.game(idx, large, small, rgb=rgb, trig=trig, leds=leds)
    if family == PK_DS4:
        return hm.create_ds4(idx, on_fb), "ds4"
    if family in (PK_XBOX, PK_OTHER):
        return hm.create_x360(idx, on_fb), "x360"
    pad = rx_haptics.create_composite(hm, idx, on_fb) if rx_haptics.composite_wanted(idx) else None
    return (pad if pad is not None else hm.create(idx, on_fb)), "ds5"


def create_pad(idx: int, family: int | None = None) -> tuple[Any, str]:
    """-> (pad, kind): the virtual pad follows the physical one (virtual_family): a DualSense, a DS4 or an Xbox 360 pad.

    family: the family the caller already chose (None = virtual_family(idx) now). The slot thread passes the one it keeps for
    _pump: reading it a second time here could see a padkind that arrived in between, and a pad of one kind watched as another
    would be unplugged and created again at once.

    Raises:
        HMUnavailableError: HIDMaestro cannot load (the reason is the message).
        Exception: HIDMaestro / .NET refused to create the device (rx_hm.describe_error makes it readable).
    """
    if family is None:
        family = virtual_family(idx)
    hm = hm_backend()
    if hm is None:
        raise HMUnavailableError(hm_note or _("HIDMaestro nie działa"))
    return _hm_pad(hm, idx, family)


def close_pad(pad: Any) -> None:
    """Remove the virtual device: HIDMaestro's Dispose takes it out of the system at once."""
    pad.close()


def _pump(idx: int, o: Out, my_gen: int, family: int) -> None:
    """Send the freshest state of a slot while its pad is needed (at most pad_hz; changes inside the window merge).

    Ends (the slot thread then plugs another pad) when the slot needs a different kind of virtual pad: another physical pad
    arrived in it, or the mirror setting changed. It sleeps on S.wake only: a state change sets it, and so does every slot
    change (S.slots_touched: a pad left, a setting, S.stop), which is when the conditions above can change.
    """
    while needed(idx) and not S.stop.is_set() and gen == my_gen and virtual_family(idx) == family:
        S.wake[idx].wait()
        d = o.last + interval - time.perf_counter()
        if d > 0:
            time.sleep(d)          # further changes in this window merge into one report
        if not needed(idx) or S.stop.is_set() or gen != my_gen or virtual_family(idx) != family:
            break
        with o.lock:
            if not S.wake[idx].is_set():
                continue           # in the meantime push (the network thread) has sent it - no second identical one
            S.wake[idx].clear()
            o.send(idx)


def _publish(idx: int, pad: Any, kind: str) -> Out:
    """Wrap a freshly created pad and make it visible to push() and the window; -> its Out.

    The caller keeps `pad`, so it can unplug it even when a step here fails.
    """
    o = Out(pad)
    with S.lock:       # a change from before plugging waited for the pad creation (wait_turn, PnP: up to several s) - that is not
        S.states[idx].lat = S.states[idx].blat = None     # latency, just a spike of the max and mean after connecting
    kinds[idx] = kind
    outs[idx] = o          # before the flag: whoever sees S.plugged (the window, tests) also finds the pad
    S.plugged[idx] = True
    failing[idx] = False
    errors[idx] = ""
    S.slots_touched()     # higher slots waiting for their turn (wait_turn) go on; also sets S.wake[idx]: the current state goes out
    role = "" if S.want[idx].is_set() else " (placeholder - keeps player order)"
    print(f"Controller {idx}: virtual {LABELS[kind]} plugged in{role}")
    S.wake[idx].set()   # send the current state at once
    return o


def _create_failed(idx: int, e: Exception) -> None:
    """A pad could not be created: say why in the console, the event log and the pad card (errors), once per attempt.

    Attempts happen only on a connection, a DLL change or retry_failed(), so the log gets one line per try, not one per second.
    """
    why = str(e) if isinstance(e, HMUnavailableError) else rx_hm.describe_error(e)
    errors[idx] = why
    failing[idx] = True
    S.slots_touched()                       # higher slots stop waiting for this one (_gave_up)
    print(f"Controller {idx}: no virtual pad - {why}; the next connection of the pad tries again")
    ev.error(_("{pad}: brak wirtualnego pada - {err}. Następne połączenie pada spróbuje ponownie.").format(
        pad=ev.pad_name(idx), err=why))


def _pad_failed(idx: int, e: Exception, last_err: str | None) -> str:
    """A plugged pad stopped working (a submit raised): report it once per distinct message; -> the message to remember."""
    err_str = rx_hm.describe_error(e)
    if err_str != last_err:
        print(f"Controller {idx}: virtual pad error: {err_str}")
        ev.error(_("{pad}: błąd wirtualnego pada: {err}").format(pad=ev.pad_name(idx), err=err_str))
    return err_str


def _connection(idx: int) -> float | None:
    """The time the slot's pad connected (S.connected_at): a new value = a new connection, None = no pad (or a placeholder)."""
    return S.connected_at[idx] if idx < len(S.connected_at) else None


def _wait_next_connection(idx: int, my_gen: int, my_retry: int, conn: float | None) -> None:
    """After a failed creation: wait for the pad's next connection, a DLL change or retry_failed().

    A connection is seen by its time (``conn``), so a pad that leaves and comes back between two checks still counts. A
    placeholder slot waits until no higher slot needs it any more.
    """
    S.wait_slots(lambda: S.stop.is_set() or not needed(idx) or gen != my_gen or retry_gen != my_retry or _connection(idx) != conn)


def _release_slot(idx: int) -> None:
    """Mark the slot unplugged and stop push() from using its Out; a report in progress finishes first."""
    S.plugged[idx] = False
    kinds[idx] = None
    S.slots_touched()                       # a placeholder below may not be needed any more
    o, outs[idx] = outs[idx], None       # push from other threads will no longer use it ...
    if o is not None:
        with o.lock:                     # ... and a report in progress finishes before the unplug
            o.pad = None


def _close_quietly(idx: int, pad: Any) -> None:
    """close_pad with the error only logged (the slot is being torn down anyway)."""
    try:
        close_pad(pad)
    except Exception as e:  # noqa: BLE001 - an unplug error must not stop the slot thread
        print(f"Controller {idx}: unplug error: {e!r}")


def _try_create(idx: int, attempt: tuple[float | None, int, int]) -> tuple[Any, str, int] | None:
    """Create the slot's virtual pad: -> (pad, kind, family), or None after a failure (already reported by _create_failed).

    attempt = (connection, gen, retry_gen) this try belongs to: kept with a failure for _gave_up.
    """
    if rx_hm.loaded() is None:
        rx_hm.reset()                        # a new connection: a reason remembered from the last try is tried again
    errors[idx] = ""
    try:
        F.reset(rx_swap.route(idx))          # the game feedback of this virtual pad lives with the physical pad it is fed by
        wait_kind(idx)
        family = virtual_family(idx)
        pad, kind = create_pad(idx, family)
    except Exception as e:  # noqa: BLE001 - any HIDMaestro / .NET / driver error: report, wait for the next connection
        holding.discard(idx)                 # lower slots need no placeholder for a pad that is not there
        rx_haptics.detach(idx)
        _failed_at[idx] = attempt
        _create_failed(idx, e)
        return None
    return pad, kind, family


def slot_thread(idx: int) -> None:
    """The virtual pad exists while needed(idx) (the physical pad is connected or a placeholder for the fixed order).

    Event-driven: sleeps until data arrives, sends the freshest state, at most pad_hz. A pad that cannot be created (HIDMaestro
    does not load, the driver refuses the device) waits for the pad's next connection; a plugged pad that fails is unplugged and
    created again after a second. The pad is always unplugged and the game feedback reset in the end.
    """
    last_err: str | None = None
    while len(outs) <= idx:                   # without init() (tests) - the slot thread must not fail on an empty list
        outs.append(None)
        kinds.append(None)
        last_family.append(PK_DUALSENSE)
        failing.append(False)
        _failed_at.append(None)
        errors.append("")
    boost_thread()
    while not S.stop.is_set():
        S.wait_slots(lambda: S.stop.is_set() or needed(idx))     # a pad connects or a higher slot needs a placeholder
        if S.stop.is_set():
            break
        pad = o = None
        my_gen, my_retry, conn = gen, retry_gen, _connection(idx)
        if idx and not hold_for_lower(idx):
            continue
        if idx and not wait_turn(idx, rx_hm.ORDER_WAIT):
            print(f"Controller {idx}: earlier slot not ready - plugging in anyway (player order may differ)")
        made = _try_create(idx, (conn, my_gen, my_retry))
        if made is None:
            _wait_next_connection(idx, my_gen, my_retry, conn)
            continue
        pad, kind, family = made
        try:
            o = _publish(idx, pad, kind)
            last_err = None
            _pump(idx, o, my_gen, family)
        except Exception as e:  # noqa: BLE001 - the plugged pad failed: unplug, create it again in a second, never kill the thread
            last_err = _pad_failed(idx, e, last_err)
            # want stays: another attempt in a moment in the same loop. Clearing it pretended the pad disconnected -
            # the next packet "connected" it again (rx_console.pad_connected: console mode auto-ON every second)
            S.stop.wait(1.0)
        finally:
            holding.discard(idx)
            _release_slot(idx)
            o = None
            _close_quietly(idx, pad)
            pad = None
            print(f"Controller {idx}: virtual pad unplugged")
            rx_haptics.detach(idx)
            # rumble and colour from the game belong to the unplugged pad: the next pad in this slot must not get the game's old
            # rumble (refreshed every 0.5 s) before its own virtual pad exists - or forever, if creating it fails
            F.reset(rx_swap.route(idx))
