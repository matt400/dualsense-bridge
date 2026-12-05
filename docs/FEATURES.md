# Features

**English** | [Polski](FUNKCJE.pl.md)

- **Virtual pads through HIDMaestro** - a DualSense, a DualShock 4 or an Xbox 360 pad, with buttons, sticks, triggers,
  touchpad, gyro, game rumble and the lightbar colour, plus everything the DualSense adds: adaptive trigger effects,
  player LEDs and the mute LED set by the game, the mute button as a button, game HD haptics and the pad's speaker
  (opt-in, the composite pad). HIDMaestro is the only backend: it needs administrator rights and .NET 10 (Settings → Pads
  offers to install it). It downloads itself from GitHub - the version pinned in `receiver/hm_pin.json` (a fixed link, the
  SHA-256 of every file checked), so a release the author publishes later is never installed on its own; the pin moves with
  a receiver update (only the DLL and its dependencies from the release zip, via HTTP Range), and the receiver starts as
  administrator (UAC; autostart task with highest privileges). An own `HIDMaestro.Core.dll` (Settings → Pads) takes effect
  immediately (pads are recreated); keep it in a folder only administrators can change (the receiver folder), otherwise
  Settings → Security warns: the DLL is loaded as administrator and has no pinned hash. The pad card (touchpad icon) shows what kind of pad the slot is.

  When HIDMaestro cannot work (still downloading, no .NET 10, no administrator rights, a driver error) or refuses to create a
  pad, there is no virtual pad and no fallback: the pad card shows "No virtual pad" with the reason, Settings → Pads names it,
  and the event log gets an error. The pad tries again on its next connection, or at once after HIDMaestro finishes
  downloading or .NET 10 is installed. Meanwhile the settings window greys out what needs HIDMaestro - game haptics and the
  speaker (their test buttons keep working) and the driver's touchpad - and says why.
- **DualShock 4, Xbox and other pads** next to the DualSense (sender v18+). The sender recognises the pad by its USB id (DualSense, DualShock 4,
  Xbox 360 / One / Series, Switch Pro; an unknown pad that calls itself an "Xbox" pad counts as Xbox) and translates it into the one layout
  the rest of the bridge speaks, so the remap, profiles, shortcuts and the window work for every pad. The right stick and the triggers are
  found from what the kernel driver reports (xpad, xpadneo, hid-microsoft, hid-sony, hid-playstation and hid-nintendo disagree on where they
  live); the Xbox X / Y buttons land on square / triangle by position; a D-pad or triggers that are buttons (Switch Pro) become a hat and
  full triggers. The sender tells the receiver what the pad is (the `padkind` packet), and the virtual pad follows it - **DualSense → DualSense**,
  **DualShock 4 → DS4**, **Xbox / other → Xbox 360** (all three through HIDMaestro), so a game shows the right button icons. The Xbox 360 pad
  reaches XInput through HIDMaestro's XUSB companion, and XInput rumble comes back from it. Settings → Pads → "Pad type in the game" turns it
  off (always a DualSense).
  What a pad does not have simply does not exist: Xbox and other pads have no gyro, touchpad, lightbar, adaptive triggers, haptics or speaker;
  a DualShock 4 has gyro, touchpad and rumble (its lightbar follows only with the hid-playstation driver, which exposes it as an RGB LED). Rumble of these pads goes through the kernel driver (evdev),
  never through the DualSense HID report.
- **DSU server (Cemuhook)** with motion and touch for emulators (Cemu, Yuzu/Ryujinx, Dolphin) on this PC; an emulator
  on another device needs `dsu_bind = "0.0.0.0"`.
- **Who handles the touchpad** (Settings → Mouse): the receiver (default, described below) or the **HIDMaestro driver**,
  which creates a Windows precision touchpad - cursor speed, taps, scrolling and gestures then come from
  Windows Settings → Touchpad, and the sliders of the Mouse tab do not apply. While HIDMaestro does not work the
  receiver handles it and the tab says why. A newer HIDMaestro on GitHub is announced under the header; it
  is installed only once the project's pin moves.
- **Touchpad as mouse:** cursor, tap = left button, two-finger scrolling, two-finger tap = right button.
  Toggle: PS + touchpad click. A physical click doesn't move the cursor: movement from the last ~80 ms before the
  click is undone, the cursor stays still for ~150 ms after pressing and releasing, and dragging with the click held
  starts only after a clear finger movement. Sensitivity and these timings: Settings → Mouse (takes effect immediately).
  The cursor (touchpad and gyro) goes through a virtual HID mouse from HIDMaestro, so it also works on the UAC prompt and
  in windows that ignore simulated input (e.g. the EA app); while HIDMaestro does not work it falls back to SendInput.
- **One window for everything** (PySide6, tray icon):
  - on the left, pad cards: battery, **real pad → game latency** (average, "usually ≤" = 95 out of 100 samples, and
    max over 5 s, with a segment bar: Bluetooth / sender / network / PC), below it **button → game** (the same for
    presses only - last 100, with reset), active profile, rumble test, pad power-off, master crown; ping, packet loss
    and Hz in the tooltip; a disconnected pad shows just its name. Which cards show is a setting (Settings → Pads):
    **dynamic** - only connected pads, or **fixed** - the first N slots always (a connected pad beyond them shows too).
    The arrow in the column header folds it to a narrow strip with the pad numbers (more room for the drawing and the
    editor); the choice is remembered;
  - **event log** at the bottom of the window (list icon in the side menu): pad connections and disconnections, sender
    online / offline, master change, console mode, errors, updates, low battery; level filter (everything / warnings
    and errors / errors only), line limit, copy, clear (two clicks). The sender icon turns on **sender events**
    (off by default): pad connecting to the sender, Wake-on-LAN sent, lost contact with the receiver, errors - the
    sender keeps them while the receiver doesn't answer, so e.g. Wake-on-LAN appears after the PC starts with the real
    time. The log is in memory only (a restart clears it); the panel height can be dragged;
  - the **sender pill** in the header ("● Sender online"): when the sender device has a battery (a phone, a laptop), the
    percentage is shown in brackets and the pill is filled to the charge level (green, amber up to 30 %, red when low);
    a wave runs along its top edge while the device charges. A Raspberry Pi or another device without a battery shows
    no percentage;
  - in the middle, a live pad drawing: click a button, trigger or stick to remap or tune it;
  - on the right, the profile (default / per game), the **Selected**, **Rumble**, **Gyro**, **Accessibility**, **Changes**
    tabs (vertical, on the left edge) and the **Save** button (Ctrl+S);
  - remapping buttons and sticks, gyro aiming (right stick / mouse); deadzones, curves and anti-deadzone in the
    collapsible "Advanced" section (it opens by itself when something in it was changed). While the **Gyro aiming**
    section is expanded, a live preview floats over the top-right corner of the pad drawing (like the tilt one; with
    both open they sit one under the other): the rotation of the pad, the anti-deadzone ring and - in the stick mode -
    the right stick the game gets, in the mouse mode the cursor speed;
  - **Pad tilt as a stick** (the **Gyro** tab: collapsed categories - basics, range and filter, automation, feedback; while one is expanded a live preview floats over the top-right corner of the pad drawing, and the stick in the drawing moves with the tilt): tilting the pad drives an analog stick (or the d-pad), per pad (saved by MAC in `gyrostick.json` next
    to `remap.json`, applied immediately - not part of the profile). Front down = stick up, left / right = stick left /
    right, full 360° range. Settings: deadzone, max outer zone, smoothing (EMA), vertical / horizontal ratio, response
    curve (linear / cubic / aggressive), invert pitch / roll, clutch button (tilt works only while it is held), auto-sleep
    after the pad lies still, a button pressed at full tilt (e.g. L3 to sprint), center calibration and a live 2D
    preview with raw and filtered values. Returning to the deadzone zeroes the stick at once (no filter lag), small
    changes are not sent, and the stick is released when the foreground window changes, the pad drops out, the
    profile changes or the feature is switched off. Optionally the pad signals reaching full tilt (firm rumble tick /
    orange flash) and coming back to the deadzone (light tick / cyan flash) - rumble, lightbar colour or both;
  - **trigger effects** (adaptive triggers) L2 / R2 in the profile: **resistance** (strength 1-8, from which point of
    travel), a **click** like a gun trigger (point at 20-70 % of travel and strength) or **vibration** (from which
    point, strength, frequency). A game going through a virtual DS4 can't send this, so the sender sets it with a HID
    report. A game profile can override them or leave them "As in the pad profile"; in Settings → Master they can be
    reserved for the master only;
  - **game rumble on the triggers** (the **Rumble** tab, a stand-in): L2 vibrates like the large motor, R2 like the small one, with
    adjustable strength and frequency; while rumbling it replaces the trigger effect, after a moment of quiet the effect
    returns. Its main setting is in Settings → Haptics and speaker; a pad or game profile can switch it on / off its own way. The sender computes it from the same rumble packets - no extra network traffic. Click, vibration and game
    rumble require sender v8 (older ones get resistance only);
  - **trigger effects from games**: a game with DualSense support sets them on the virtual DualSense (HIDMaestro), and
    the receiver passes them to the pad unchanged (every mode the game sends). On a trigger with an effect in the
    profile the profile wins; when the game controls the triggers itself, game rumble on the triggers is off. They work
    in every program (Steam too), stay through alt-tab and disappear when the program that set them closes or the pad
    disconnects. The master feature "Trigger effects" covers them too. They require sender v11; the first effect from
    a game goes to the event log;
  - per-game profiles (`game.exe`) that switch on by themselves when the game is the active window;
  - changes apply to the pad immediately, saving to `remap.json` is separate;
  - irreversible actions (pad power-off, profile deletion, reset, receiver restart) require a second click;
  - an **icon-only side menu** next to the pad list, grouped by purpose: Diagnostics, Bluetooth, pad shortcuts, event log |
    full screen, settings | (at the bottom) update, restart, quit - description in the tooltip. Update, restart and quit
    still need a second click (the red button; the question is in the tooltip). The sender pill sits on the right of
    the header;
  - **Diagnostics** (first icon of the side menu): live link monitoring in a separate tab. The top card is the
    network link to the sender: round trip, jitter (RFC 3550, from the sender's pings, no common clock needed), packet
    loss (gaps in the sequence numbers) with lost / late / duplicated totals, state packets per second. Below, a card
    per connected pad: report rate over Bluetooth, signal (RSSI) and link quality read by the sender's Bluetooth
    controller, how long the pad has been connected and how many times it reconnected. Each value has a one-minute
    chart and min / avg / max; green / amber / red marks the value. The same connection time is shown in small text on
    the pad card. The RSSI and link quality come from a new `btlink` packet (the sender asks the controller with HCI Read
    RSSI / Read Link Quality, needs root); an older sender or a controller that does not support the commands shows a
    dash. The RSSI is shown in dBm as the controller reports it (above -65 is green, below -80 red); many controllers do
    not compute the link quality (they answer 0) and then a dash is shown instead of 0 %;
    **Restart** is also in the tray menu;
  - **full screen = TV mode:** a larger interface (readable from the couch) and controlling the window with the pad
    while the window is active: D-pad - navigation, ✕ - select, ○ - back / leave full screen, L1 / R1 - previous / next
    pad, PS held - regular shortcuts;
  - pad buttons shown as icons (with the full name in the tooltip);
  - **Pad shortcuts** (pad icon in the side menu): a panel sliding in from the right with all pad shortcuts, built from
    the current settings (console mode button, master actions, long PS); crown = master pad only. In TV mode:
    D-pad to the icon, ✕ opens, D-pad scrolls, ○ closes;
  - **sender Bluetooth from the window** (a sender behind the TV doesn't need a screen): the Bluetooth icon in the
    side menu with a status dot (green - working, blue - scanning, yellow - off, red - error, grey - no data) opens a
    panel sliding in from the right: **scanning** (with a countdown, stops by itself after 30 s - scanning takes radio
    time from connected pads), a device list (pads on top, signal strength during the scan, state) and the buttons
    **Pair** (pairing, trust and connection), **Connect**, **Disconnect**, **Forget**, and with the adapter off
    **Turn Bluetooth on**. In TV mode: D-pad to the icon, ✕ opens, D-pad moves only within the panel, ✕ clicks,
    ○ closes. DualSense pairing mode: Create + PS until the lightbar blinks fast. Requires sender v10 (systemd:
    `busctl`, BlueZ: `bluetoothctl`);
    **Bluetooth controller**: a list of all of the sender's Bluetooth modules with the device name (e.g.
    "Qualcomm WCN3990", "Realtek TP-Link UB5A Adapter"), type (built-in / USB dongle), hciN number and state; **Use**
    picks a module permanently (remembered by device, not by number). **Auto** - USB dongle before built-in;
    **Manual** - the sender changes nothing. Unselected ones are turned off (rfkill), the selected one runs without
    SNIFF mode (the pad doesn't put the link to sleep); plugging in / removing a dongle without a restart. Default
    mode: `bt_adapter` in `sender.toml`;
  - **accessibility mode** (the **Accessibility** tab, per pad, for a player who cannot push a stick all
    the way, e.g. with a hardware overlay): a switch plus sliders for a chosen stick - **range** (the game gets full deflection at e.g. 70 % of the travel,
    scaled radially), inner deadzone, response curve and **tremor damping** (a movement below the threshold is
    ignored; a threshold rather than a filter, so no added latency). It works on the physical stick before the
    profile, so it follows the stick through swaps and applies in every profile, game profiles too; the values stay
    saved when the switch is off (`receiver/padcal.json`). "Adjust to the hand" is a wizard: drift at rest, then the
    player circles the stick as far as is comfortable (6 s) - the range is the weakest direction, so every direction
    can reach 100 %. The result goes into the sliders (still editable, "Restore recommended"); all controls can be
    driven from another pad through TV mode. The green ring in the Test view's stick scope shows the range. While the
    wizard runs, the game gets a neutral pad;
  - **Test view** (the third switch under the pad: Result / Physical / Test) for the selected pad:
    - on the drawing, live buttons, trigger values (0-255), sticks, fingers and the touchpad click (also in mouse mode);
    - on the right, gyro [°/s] and accelerometer [g] charts (3 axes, last 5 s, auto-scaling) and the position of both
      sticks on a square-root scale (drift around 1-2 % is clearly visible);
    - **stick drift:** "Measure drift" - sticks released for 3 s (the sender disables its deadzone for that time,
      otherwise it would clip deviations to ~2 %), result: the largest deflection at rest and a suggested deadzone
      (×1.25, rounded up to 1 %, min. 3 %); "Apply" saves it immediately as the **pad drift correction**
      (`receiver/padcal.json`, per MAC). It works in all profiles of this pad, game profiles too, as the minimum
      deadzone (a larger one from the profile stays) and follows the physical stick when sticks are swapped;
    - **gyro calibration:** the pad lies still for 3 s, the sender computes the offset and saves it on the sender per
      pad (`sender/gyro_cal.json`); a calibrated pad no longer calibrates when the sender starts (no need to put it
      down then), autobias still fine-tunes the offset in memory. Requires sender v9;
    - during the test the game gets a neutral state of the tested pad (the "Block output to games" switch, on by
      default): buttons, sticks, motion and touch don't reach the game, gyro mouse, PS shortcuts and
      console mode don't react. The block works only while the receiver window is active: it goes away when you
      switch to the game (another window in the foreground), leave the Test view, minimise / hide the window or close
      the receiver;
    - **touchpad as a mouse (the master pad):** it keeps moving the cursor in the Test view, so the window can be
      operated with it. The "Test touchpad" button captures it: the cursor stands, taps and clicks are not executed,
      and the fingers and the click show on the pad drawing. The capture ends with the PS button on the pad, after 8 s
      without a touch, with the same button (mouse), on leaving the Test view, or when the window loses focus;
    - **pad self-test:** one button runs a measuring scenario on the selected pad and leaves a **report** (text: Markdown
      tables plus one JSON block) that you copy ("Copy report") and paste into a chat - it is made for Claude, so a
      problem with vibration, latency or audio can be diagnosed from numbers. The output to the game stays blocked for the
      whole run (even with the lock switch off); leaving the Test view, another pad or the button stop it, and what was
      measured so far still goes to the report. The report is also saved to `receiver/reports/selftest-YYYY-MM-DD-HHMMSS.md`.
      Steps (each with a time limit): metadata (versions, pad, virtual pad kind, rumble ways, pad firmware, Bluetooth
      adapter); ~10 s of network and Bluetooth at rest (round trip, jitter, loss, RSSI, link quality, report rate);
      **latency** over a window you pick (5 / 15 / 30 / 60 s - press buttons and move the sticks): p50 / p95 / p99 / max of
      the total and of the segments Bluetooth / phone / network / PC, with the sample count; **vibration** - pulses on the
      small and the large motor at a few levels, from the PC's send to the end of the write to the pad on the sender
      (clock offset from the `pong2` packets), then the stop after the last command (the sender's 1.5 s watchdog) and the
      case "the game stopped sending" (motors off after about 1 s without rumble reports, or 0.25 s of reports without
      motors); **haptics and speaker** - a test stream (tone, silence, sweep) with the counters of both ends: frames sent
      and received, underruns, overruns, drops, buffer depth, time of a write; the **sender's processor** (governor, clocks,
      load, real-time mode) and the hidraw write numbers. The microphone is not supported and only flagged. The report
      states its own limits: vibration is measured to the end of the write, not to the motor; the sender's times carry up
      to half the round trip of clock error; the audio step measures the path, not the sound. Needs sender v19: with an
      older one the steps that need it are skipped, nothing of the test is sent to it;
    - in TV mode the tested pad doesn't control the window; holding ○ for 1 s leaves the test;
    - with the Test view open **no pad triggers shortcuts** (PS + button, master actions and takeover, console mode,
      PS + touchpad click) - testing buttons won't toggle anything;
    - **emergency exit from the pad: Options + Create** (pressed together) on the master pad (without a master in
      the settings - on any pad) ends the test without a mouse, also with the window hidden and when the master itself
      is being tested: the block goes away immediately, and buttons held at that moment are sent to the game as
      released until you let go of them. Without PS, so a long PS + △ (which turns the pad off) cannot trigger it.
- **PS shortcuts:**

  | Shortcut | Action |
  |---|---|
  | PS + Share | screenshot |
  | PS + d-pad up / down | mouse sensitivity |
  | PS + d-pad left / right | profile change |
  | long PS | Xbox Game Bar or Steam Big Picture |

  PS already held when the pad connects (turning the pad on by holding PS) doesn't open Game Bar and doesn't go to the
  game. The receiver disables opening Game Bar with the pad button (Windows treated PS as the Xbox button), and when
  Game Bar isn't installed, `ms-gamebar` links get a silent handler - no "Select an app" dialog pops up.

- **Console mode:** double-clicking the chosen pad button (**R2** by default) switches picture and sound between the
  monitor and the TV. R2 counts only when pressed deep (with hysteresis - a trembling trigger doesn't produce a double
  click) and only on its own: R2 together with another button (typical in a game) doesn't switch. **When the master
  pad connects, the mode turns on by itself** (`auto_on_master`); a double R2 turns it off and it stays off until the
  master connects again. Restarting the receiver from the window keeps the mode state. An old `console.json` with
  PS / mute changes to R2 by itself.
  **The mode doesn't switch in a game:** double R2 works only when a program from the `allowed_apps` list is in the
  foreground (desktop, Steam / Big Picture, launchers - the list is editable in Settings); in a game double R2 is
  simply ignored (no flash - it's normal gameplay), and turning it on when the master connects waits until the game
  leaves the foreground.

  | | Display (`SetDisplayConfig`, fallback `DisplaySwitch.exe`) | Sound | Notification |
  |---|---|---|---|
  | ON | TV only (`/external`), on the TV 2560×1440 and 200 % scaling (`tv_width`, `tv_height`, `tv_scale`) | `audio_tv` | "Console mode on" |
  | OFF | both screens (`/extend`) | `audio_pc` | "Console mode off" |
  | no packets from the pad for `timeout_s` | as OFF | as OFF | as OFF |
  | PC shutdown / sleep (master action, Start, Big Picture) | as OFF, before shutting down | as OFF | none |
  | receiver start (autostart at logon) | `startup_mode`: `extend` (both screens) or `internal` | `audio_pc` | none |

  At start both screens are active by default, so you're never left without a picture. Closing the receiver normally
  with console mode on returns to extend, as does shutting down Windows (Windows remembers the screen layout - without
  this, after a start the picture, including the login screen, would be on the TV only). A display, sound or
  notification command error goes to the log and doesn't stop anything.
- **Minimise the game from the pad** (console mode only): a double touchpad click (pads without a touchpad - Xbox and
  others: a double Share / View) minimises the game in the foreground and shows the chosen screen instead
  (`minimize_target`: the receiver window by default, the desktop or Steam Big Picture); the same double click again
  brings the game back. It works like Alt+Tab, but to a known window: the target takes the foreground, a game in
  exclusive fullscreen minimises itself on losing focus, any other one is minimised explicitly. In the touchpad mouse
  mode a double click stays a mouse double click. Master only by default (Settings → Master → "Minimise the game");
  if a game crashes when it loses focus, run it borderless.
- **Master pad** (e.g. when kids are playing): selected features work on one pad only - console mode, system
  actions, long PS, PS in a game / Steam, screenshot, profile change, mouse, sensitivity. Another pad gets a red
  lightbar flash. The master is assigned to the pad (MAC), not to the slot. Quick change: the crown on the pad card or
  **PS + R3 held for 3 s** on the pad while the master isn't connected (gold flash; can be turned off; with the master
  connected another pad gets a red flash, so kids can't take it over). **Touchpad as mouse follows the master:**
  the master's touchpad controls the cursor, the other pads have DS4 touch (each pad can still toggle with PS +
  touchpad click); when there is no master or it isn't connected - according to `mouse_pads`. Master system actions:

  | Default | Action |
  |---|---|
  | PS + Options | pause the game (Esc) |
  | PS + △ (hold ~1 s) | close the game (doesn't close the desktop or Steam) |
  | to be set | put the PC to sleep, shut down the PC (10 s for `shutdown /a`) |
  | PS + □ | swap players P1 ↔ P2 while exactly two pads are connected; press again to swap back |

  The button from the combo (and PS itself) doesn't reach the game. PS shortcut buttons (Share, D-pad) and R3 can't
  be used for actions. When the master isn't connected: anyone can (default) or nobody.
  The swap changes only which pad feeds which virtual pad - nothing is re-plugged, so the game keeps its player assignment.
  Rumble, lightbar and trigger effects follow the player. It ends by itself when a pad connects or leaves.
- **Settings** (tray icon → Settings, or the button in the window), tabs in a column on the left:
  - **Console mode:** you pick the pad button by pressing it on the pad, times are number fields, audio devices are
    lists of active Windows outputs, "Test" turns the mode on for 10 s with the values from the window. Changing console
    mode saves `console.json` and restarts the receiver (unsaved remap profile changes are lost);
  - **Mouse:** sensitivity and touchpad click stabilisation;
  - **Master:** the master pad, what only it is allowed, action buttons. Mouse and master take effect immediately,
    without a restart (`settings.json`);
  - **Lightbar:** colour per pad / default, mode, blinking, low battery threshold (immediately). The pad list sits at the top of the tab with a **Default settings** checkbox: on = you edit what pads without their own setting get, off = you edit the chosen pad (its first change makes a copy of the defaults; the reset button next to the list drops the pad's own setting);
  - **Haptics and speaker:** game HD haptics and the pad's speaker per pad (same pad bar at the top) - enable, strength / volume, speaker equalizer, test (strength, volume and equalizer immediately, enable on the pad's reconnect);
  - **Wake-on-LAN:** enable, the button paired with PS, hold time, MAC and broadcast (empty = automatic);
  - **Pads:** which pad cards the window shows - dynamic (only connected) or a fixed number of slots (1-4, takes effect
    immediately; the slots themselves are set by `pads` in `receiver.toml`, 4 by default) - plus HIDMaestro (download,
    own DLL, .NET 10, what works now and why not), the kind of pad in the game and the fixed player order;
  - **Window:** the screen the window appears on (always centred; when the screen is missing - on an available one),
    window filling the screen, window with a chosen resolution, or full screen (also F11 and the side menu button), language: Polski / English (takes effect after a restart).
    After switching screens (console mode, TV resolution / scaling) the window returns to the centre and fits the
    screen (shrunk on the TV, back to its own size on the monitor). A pad connecting brings the window to the front -
    but not during a game (the same program list as in Console mode);
  - **Backups:** backups of `settings.json`, `console.json` and `remap.json` made on update (last 5, in
    `receiver/backups/`) or manually. "Restore" (two clicks) first saves a backup of the current files - so it can be
    undone too - and then restarts the receiver;
  - **Security:** what to fix (no HMAC key, DSU reachable from the network, receiver or Python folder writable
    without administrator rights), **Copy a new key** (random key to the clipboard) and **Secure folder**
    ([SECURITY.md](SECURITY.md)).
- **Lightbar** (Settings → Lightbar), separately for each pad (MAC) or as the default for all:
  - **the game has priority only in a game** - outside a game (desktop, Steam / Big Picture, launchers - the same
    program list as in Console mode) your own colour always shows, even when Steam sets its own; in a game the game's
    colour replaces yours. The **"A game can change the colour"** option off = always the colour from settings. The
    first colour from the PC goes to the event log;
  - **solid colour** mode (colour picker; empty = `idle_lightbar`) or **colour by battery** (red at the threshold →
    yellow → green from 80 %);
  - **red blinking on low battery** - also in a game (over the game's colour), not while charging; with a red base
    colour it blinks red / off;
  - shortcut confirmations (master's gold flash, profile, mouse) are always on top;
  - the **low battery threshold** is shared with the warning on the pad card and the notification (`low_batt` from
    toml is only the initial value).
- **Intensity** (Settings → Haptics and speaker, per pad or as the default): the pad's own motor power, like the PS5 settings -
  **vibration intensity** (rumble and game haptics) and **trigger effect intensity** (profile and game effects), 100 % down to
  12.5 % in 8 steps, or off. These and the haptics strength, the speaker volume and game rumble on the triggers are the main
  values: the **Rumble** tab of a pad or game profile can give any of them its own value ("own value"), which applies while
  that profile is in use (a game profile inherits from the pad profile first). Leaving the game restores the main values.
- **Game haptics (HD haptics)** (Settings → Haptics), opt-in, separately for each pad (MAC) or as the default; needs
  a virtual DualSense and sender v13+:
  - a game that drives the DualSense voice coils renders the waveform as audio on channels 3-4 of a USB audio device. With
    this option the virtual pad is created from HIDMaestro's `dualsense-composite` profile (it has that device); the
    receiver filters the waveform to 3 kHz / 8-bit and sends it to the sender, which plays it on the Bluetooth pad.
    Chunks go out at the audio clock; in silence nothing is sent (the stream ends with an end mark after ~150 ms);
  - **Strength** 0-200 % (applies at once), **Test haptics** sends a short 160 Hz tone to the chosen pad;
  - the first use installs a kernel driver (usbip-win2, bundled with HIDMaestro) and Windows adds a "Wireless Controller"
    sound device. The default audio output is kept: if Windows switches to it, the previous one is restored (console
    mode never lists it). Turning it on or off applies when the pad reconnects; if the composite pad cannot be created
    the pad works as before and the event log says why (no new attempt for 10 minutes or until the setting changes);
  - the sender must announce haptics (v13+, update it from the window); "Haptics" is also a master-only feature.
- **Pad speaker** (Settings → Haptics and speaker), opt-in, separately for each pad (MAC) or as the default; needs
  a virtual DualSense, sender v14+ and libopus on the sender (`libopus0` / `opus`):
  - the game's sound from the "Wireless Controller" output (channels 1-2) is mixed to mono and resampled 48 -> 45 kHz (the pad
    plays each frame over its 10.667 ms report period, so the sound keeps its pitch and tempo); the sender encodes it with Opus
    and plays it on the pad's speaker through Bluetooth, sharing the clock with haptics.
    In silence nothing is sent (the stream ends with an end mark after ~150 ms, then the pad's volume goes to 0);
  - **Volume** 0-200 % (applies at once), **Test speaker** plays a short jingle (a few notes, about 1.3 s) on the chosen pad and says why when it
    cannot (old sender, not the master pad, setting off);
  - **Equalizer** with five bands (100 Hz and 8 kHz shelves, 300 Hz, 1 kHz and 3 kHz peaks), -12 .. +12 dB each, and the presets Flat /
    Voice / Bass (moving a slider switches the list to Custom). It shapes the mono sound before the soft clip, applies at once and is
    saved in `settings.json` like the volume: one default for all pads, or an own setting per pad (MAC). Flat costs nothing; five active
    bands take a few percent of one PC core. **Test speaker** plays the jingle with the equalizer shown in the window;
  - it uses the same composite pad and audio device as haptics, so the notes above apply (driver, default output,
    applies on reconnect). Without libopus the sender does not announce the speaker and haptics work as before;
  - "Speaker" is a master-only feature. Headphone jack and microphone are not supported.
- **Mute button and LEDs** (no setting, always on; sender v15+):
  - the pad's **mute button** reaches the PC as the mute button of the virtual DualSense (a virtual DS4 or Xbox 360 pad has no
    such button). The kernel driver does not report that button as an input event, it only toggles its own "muted" state and shows
    it on the pad's LED (`*:micmute` in sysfs). The sender watches that LED and turns every change into a short press (about
    80 ms). It cannot be remapped and does not take part in shortcuts. Without the kernel LED (an older kernel) the sender logs
    "mute button not available" and nothing else changes;
  - the **mute LED** and the **player LEDs** (the five LEDs under the lightbar) follow what a game or program sets on the virtual
    DualSense (for example a voice chat that lights the mute LED), sent to the pad in the same HID report as the rumble and resent
    every 5 s. Until a program sets one of them the kernel driver keeps it: the mute LED still follows the pad's own toggle, the
    player LEDs show the driver's number. The kernel also toggles its own mute state on every press, so a program that wants the LED
    to show something else sets it after the press has arrived;
  - the pad's **microphone** is not supported (its audio is not sent to the PC).
- **Wake-on-LAN from the pad** (Settings → Wake-on-LAN): when the PC doesn't respond (off / asleep), **PS + Options
  held ~1 s** (button and time configurable) - the sender sends a magic packet. With the PC running the same combo goes
  to the receiver as usual (e.g. master pause), so nothing collides; long PS alone isn't suitable (that's how the pad
  is turned on). The pad confirms with a white flash and rumble, an error (e.g. unknown MAC) - with a red one.
  - The PC's MAC: entered in the window or **automatic** - the sender reads it from its ARP table while the PC is
    running and remembers it; broadcast address: entered, or the network broadcast towards the PC + `255.255.255.255`;
    the packet also goes directly to the PC's IP. The window shows what the sender will use.
  - The settings are sent to the sender (every 5 s and on change) and saved on the sender in `sender/wol.json` - with
    the PC off there's nowhere else to get them from.
  - The PC must have Wake-on-LAN enabled in BIOS / UEFI and in the network card properties (Power Management:
    "Allow this device to wake the computer", "Only allow a magic packet to wake the computer"); preferably over a
    cable - over Wi-Fi it usually doesn't work.
- **Pad power-off** from the PC or automatically after inactivity (15 min by default).
- **Pad → game latency** (average, "usually ≤" = 95th percentile, max; bar = segment averages) measured for every
  change of the pad's state (button, stick, motion), from the moment the sender's kernel received the report from the
  pad until the report is handed to the virtual DS4. The sender knows the PC clock from ping replies (like NTP, the
  sample with the lowest RTT), so the network is measured one-way, not as half the ping. Segments: **Bluetooth** -
  radio latency above the best case over 2 s (pad timestamps; the constant part of ~1-2 ms can't be measured),
  **sender** - kernel → send, **network**, **PC** - receive → virtual pad. Until the sender's clock is synchronised
  the card shows ping only.
  **Button → game** is the same measurement only for button, D-pad and trigger changes (crossing the press
  threshold, no sticks or gyro): the last 100 presses / releases with no time limit (presses are rare - 5 s would give
  only a few samples), cleared when the pad in the slot changes or with the ↻ icon on the card.
- **Rumble:** simultaneously through the driver (evdev FF) and directly with a HID report via `/dev/hidrawN`
  (sender as root), with flags depending on the pad's firmware, the lightbar colour in the same report; the `rumble`
  setting in `sender.toml`. The pad card shows "rumble: driver + HID" or the reason it's missing (no permission /
  missing in kernel / pad not found / old sender). The rumble button on the pad card checks whether rumble reaches
  the pad.
- **Fixed player order:** the sender remembers which pad (MAC) was in which slot (`slots.json`), and the receiver
  plugs in virtual pads in slot order. When pad 2 connects first, it waits for pad 1 (1 s by default, Settings → Pads): pads switched on together are
  created in order with no extra device, so Steam Input sees nothing unusual. Only if pad 1 is late, slot 1 gets a
  **placeholder pad** (a neutral virtual pad) that pad 1 takes over later without replugging; it goes away together with
  the last pad from a higher slot. The alternative "wait" mode (Settings → Pads → Method) waits up to 6 s and never
  creates a placeholder, but pad 2 can then end up as player 1.
  Disabling: Settings → Pads → "Fixed player order". HIDMaestro also creates pads with a fixed slot identity (the same
  device paths after every plug-in).
- **Sender settings from the window:** Settings → Sender changes the settings of `sender.toml` (pad limit, deadzones,
  packet rate, touchpad, rumble, haptics and speaker buffers, Opus, latency tweaks) with a description of each one. The
  sender applies a change at once, without a restart, keeps it in `remote_cfg.json` (`sender.toml` is never written) and
  says whether it counts now, from the next sound stream or after the pad reconnects. The choice is also kept in the
  receiver's `settings.json` (`sender`) and pushed again when the sender comes online. Needs the HMAC key and protocol v3;
  host, port, key, file paths and the Bluetooth adapter are not changeable from here. "Back to the config file" drops a change.
- **Low latency:**
  - buttons sent immediately, with repeats in case a packet is lost,
  - sticks, motion and touch without delay up to 1000 Hz (faster bursts of reports are merged, the latest state
    always arrives),
  - on the PC the virtual pad report goes out immediately from the thread that received the packet (no hand-off to
    another thread),
  - thread and process priorities, 1 ms timer on Windows,
  - sender (as root): CPU without deep sleep (PM QoS), process on the fastest cores and with a real-time scheduler -
    waking the CPU from sleep (on phones with a Snapdragon 845 up to ~6.5 ms) doesn't delay the pad or the ping.

## Screenshots

| | |
|---|---|
| ![Main window](img/main.png) | ![Trigger effect on R2](img/remap_trigger.png) |
| Pad cards (battery, pad → game latency), click a part of the pad to remap it | R2: adaptive trigger effect (click) |
| ![Test view](img/test_view.png) | ![Sender Bluetooth](img/bt_drawer.png) |
| Test view: live inputs, gyro, stick drift with a proposed deadzone | Sender Bluetooth: scan, pair, connect from the PC |
| ![Diagnostics](img/diagnostics.png) | ![Settings: console mode](img/settings_console.png) |
| Diagnostics: network link and Bluetooth link of each pad | Settings → Console mode |
| ![Settings: master pad](img/settings_master.png) | ![Pad self-test](img/selftest.png) |
| Settings → Master | Test view: the pad self-test (one button, a report to copy) |
| ![Settings: pads](img/settings_pads.png) | |
| Settings → Pads: HIDMaestro, the virtual pads plugged now, the pad type in the game | |

The screenshots are generated with mock data: `python3 tools/screenshots.py` (see [DEVELOPMENT.md](DEVELOPMENT.md)).
