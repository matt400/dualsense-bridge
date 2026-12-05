# Controller UDP bridge

**English** | [Polski](README.pl.md)

> **Work in progress.** This is not a stable program yet: expect bugs and breaking changes.

A UDP bridge that carries game controllers to a Windows PC over the local network: DualSense (PS5), DualShock 4,
Xbox and Switch Pro. On the PC each one shows up as a virtual pad (through HIDMaestro): a DualSense as a
DualSense, a DualShock 4 as a DualShock 4, Xbox and Switch Pro as an Xbox 360 pad. The DualSense gets the most: buttons, sticks,
gyro, touchpad, and in the other direction rumble, the lightbar, adaptive triggers, haptics and the speaker.

A pad connects over Bluetooth to the **sender**, a small Linux device nearby, e.g. a Raspberry Pi or an old phone
running postmarketOS. The sender forwards every change of the pad's state to the PC immediately.

I use it together with an HDMI 2.1 AOC cable: picture and sound go from the PC to the TV over the cable, the pad goes
through this bridge. This way the PC can sit in another room while you play from the couch in front of the TV.

The PC has a window that controls everything, including from the pad itself:
- switching picture and sound to the TV with a single shortcut (console mode),
- remapping buttons, sticks and gyro, with per-pad and per-game profiles,
- touchpad as a mouse,
- pairing pads with the sender without walking over to it,
- a master pad that is allowed more (e.g. when kids are playing).

![Receiver window: pads with battery and latency, the pad drawing for remapping](docs/img/main.png)

More screenshots: [docs/FEATURES.md](docs/FEATURES.md#screenshots).

```
      Pad ──Bluetooth──> sender (sender/) ──network, UDP 5005──> PC (receiver/) ──> virtual DualSense / DS4 / Xbox 360 ──> games
                                                                        └──> DSU server (gyro for emulators)
```

## What you need

| | PC | Sender |
|---|---|---|
| Hardware | a Windows 10 / 11 computer | Raspberry Pi, an old phone with postmarketOS, or another Linux computer with Bluetooth |
| Software | [Python 3.11+](https://www.python.org/downloads/), [Git for Windows](https://git-scm.com/download/win), [.NET 10](https://dotnet.microsoft.com/download/dotnet/10.0) (for HIDMaestro) | Python 3.11+, `git`, BlueZ, systemd, a kernel with the `hid-playstation` driver |
| Network | the same local network as the sender | preferably a cable (Ethernet); Wi-Fi works but causes latency spikes |
| Bluetooth | - | built-in is enough; a USB dongle (e.g. TP-Link UB500) often has noticeably lower latency - the sender picks it automatically |

## Pad support

✅ works · ⚠️ with limits · ❌ not supported yet · — the pad does not have it

| Pad part | DualSense | DualShock 4 | Xbox 360 / One / Series | Switch Pro | Notes |
|---|:---:|:---:|:---:|:---:|---|
| Buttons (face, shoulders, D-pad, menu, PS / Guide) | ✅ | ✅ | ✅ | ✅ | remapping, per-pad and per-game profiles |
| Analog sticks | ✅ | ✅ | ✅ | ✅ | remap, deadzones, curves, drift test |
| Triggers L2/R2 (analog value) | ✅ | ✅ | ✅ | ⚠️ | remapping and threshold tuning; Switch Pro triggers are on/off only |
| Gyro and accelerometer | ✅ | ✅ | — | ❌ | DSU for emulators, aiming, tilt as a stick, calibration |
| Touchpad (click, 2 fingers) | ✅ | ✅ | — | — | touch in games or mouse (cursor, scroll, right button) |
| Battery and charging | ✅ | ✅ | ✅ | ✅ | level and warning, if the Linux driver reports the battery |
| Lightbar | ✅ | ⚠️ | — | — | own colour per pad, the game's colour or by battery; DualShock 4 needs the `hid-playstation` driver |
| Rumble (2 motors) | ✅ | ✅ | ✅ | ✅ | DualSense: through the driver and HID; others: through the Linux driver |
| Adaptive triggers | ✅ | — | — | — | resistance, click, vibration; from the profile or from the game |
| HD haptics | ✅ | — | — | ❌ | opt-in, from the game's audio, per pad |
| Speaker | ✅ | ❌ | — | — | opt-in, game sound over Bluetooth (Opus); needs libopus on the sender, master pad only |
| Microphone | ❌ | — | — | — | |
| Headphone jack | ❌ | ❌ | ❌ | — | |
| Mute button and its LED | ✅ | — | — | — | the LED follows what the game / program sets |
| Player LEDs | ✅ | — | — | ❌ | follow what the game sets |
| DualSense Edge extras (back buttons, Fn) | ❌ | — | — | — | |
| Pairing and switching the pad off | ✅ | ✅ | ✅ | ✅ | from the PC window, no need to walk to the sender |
| Virtual pad in games | DualSense | DualShock 4 | Xbox 360 | Xbox 360 | through HIDMaestro |

## Installation

### 1. PC (Windows)

In PowerShell or Command Prompt (as administrator when Python is installed for all users: the receiver runs as
administrator and does not see packages that pip put in your user profile):

```
git clone https://github.com/matt400/controller-udp-bridge
cd controller-udp-bridge\receiver
python -s -m pip install -r requirements.txt
python receiver_controller.py --autostart on
python receiver_controller.py
```

- **Virtual pads:** the receiver downloads [HIDMaestro](https://github.com/hifihedgehog/HIDMaestro)
  (native DualSense, DualShock 4 and Xbox 360 pads, actively developed) by itself (~56 MB, shortly after the first
  start), in the version pinned in the repo; newer versions arrive with updates. HIDMaestro needs **.NET 10**
  (Settings → Pads offers to install it) and **administrator rights**, so the
  receiver runs as administrator. The UAC prompt appears only on the first start: after that the receiver starts
  through a Task Scheduler task with highest privileges (`DualSenseBridgeAdmin`, same for autostart). `--no-elevate`
  turns off just the elevation (then no virtual pad is created).
- HIDMaestro is the only virtual pad driver. If it cannot work, games see no pad: the window says why (the pad card,
  Settings → Pads, the event log) and the pad tries again on its next connection.
- On the first start Windows Firewall asks for network access. Allow it on **private networks** (UDP 5005).
- `--autostart on` starts the receiver right after you log in to Windows (`--autostart off` turns it off).
- The receiver lives in the system tray. Click its icon to open the window.
- Note the PC's IP address (`ipconfig` → "IPv4 Address", e.g. `192.168.1.10`). The sender will need it.

### 2. Sender (Linux)

Raspberry Pi OS / Debian / Ubuntu:

```
sudo apt install python3 python3-evdev bluez git
git clone https://github.com/matt400/controller-udp-bridge
cd controller-udp-bridge/sender
cp sender.example.toml sender.toml
nano sender.toml                        # uncomment and set: host = "PC's IP"
sudo ./install-service.sh
```

postmarketOS / Alpine: `doas apk add python3 py3-evdev bluez git`, and `doas` instead of `sudo` in the other commands.

The sender runs as a systemd service and starts by itself when the device boots. Log: `journalctl -u dualsense-sender -f`.
Removing the service: `sudo ./install-service.sh --remove`.

### 3. Pad

1. In the window on the PC click the **Bluetooth** icon in the side menu, then **Scan**.
2. On the pad hold **Create + PS** until the lightbar starts blinking fast.
3. Click **Pair** next to the pad in the list.

After that just turn the pad on with the PS button and it connects by itself. It appears in the window and in games.
Player order is fixed: pad 2 won't become player 1, even if you
turn it on first.

## First steps

- **Pad shortcuts:** the pad icon in the side menu shows all shortcuts (e.g. PS + Share = screenshot).
- **Console mode** (picture and sound on the TV): in Settings → Console mode pick the TV and PC audio devices. The mode
  turns on when the master pad connects, and pressing R2 twice switches it (not during a game).
- **Remapping:** click a button or stick on the pad drawing in the window. **Save** stores the profile.
- **Full screen** (F11 or the icon) is TV mode: a larger window you control with the pad.

## Updating

The **Update** button in the window gets the new version on both the PC and the sender (`git pull`) and restarts
both sides. Settings and profiles are kept, and the receiver makes a backup of them (Settings → Backups).

## Problems

Most common:
- **The pad doesn't show up in games:** the pad card and Settings → Pads show what is missing (HIDMaestro still
  downloading, .NET 10 or administrator rights).
- **"Sender offline" in the window:** wrong `host` in `sender.toml`, Windows Firewall (UDP 5005), or the sender is on
  a different network.
- **Latency spikes:** the sender is on Wi-Fi. Connect it with a cable.

Secure the link: Settings → Security → **Pair with the sender**, then press the button sequence shown there on a pad (or set the same `key` on both sides): [docs/SECURITY.md](docs/SECURITY.md).

Full list: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## More

- [docs/FEATURES.md](docs/FEATURES.md) – all features of the window, console mode, master pad, Wake-on-LAN and the Test view
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md) – settings files (`sender.toml`, `receiver.toml`, `console.json`) and updating
- [docs/SECURITY.md](docs/SECURITY.md) – pairing, HMAC key, replay protection, what runs with which rights
- [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) – code structure and tests

## License

[MIT](LICENSE)
