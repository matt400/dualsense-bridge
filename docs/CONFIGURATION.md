# Configuration

**English** | [Polski](KONFIGURACJA.pl.md)

All settings with their defaults and descriptions are in `sender/sender.example.toml` and
`receiver/receiver.example.toml`. Copy the file without `.example` and uncomment the lines you need. The receiver
reads `receiver.toml` next to `receiver_controller.py` by itself; the sender needs `--config sender.toml` (the
service installer adds it). Another file: `--config other.toml`. `*.toml` files are in `.gitignore` because they may contain the key.

When defaults change, the sender fixes lines with **old default values** in `sender.toml` by itself at startup
(e.g. `pad_min_dt = 0.004` -> `0.001`); your own settings, comments and file layout stay, a backup goes to
`sender.toml.bak`. Each key is migrated only once (the list is kept in `sender.toml.migrated`), so a value you set later is never
rewritten. Manually: `python3 sender/sender_migrate.py sender/sender.toml`.

Most often changed:

| Setting | Where | Default | What it does |
|---|---|---|---|
| `host` | sender | 192.168.1.4 (example - set your own) | IP of the PC running the receiver |
| `pad_min_dt` | sender | 0.001 | min. interval between state packets (1 ms = 1000 Hz) |
| `idle_off_min` | sender | 15 | turn the pad off after this many minutes of inactivity, 0 = never |
| `low_latency` | sender | true | sender CPU without deep sleep + fastest cores (requires root) |
| `cpu_latency_us` | sender | 50 | `low_latency`: max. CPU wake-up time in µs |
| `rt_priority` | sender | 10 | SCHED_FIFO with this priority, `0` = normal scheduler (requires root; also works on musl - postmarketOS, Alpine) |
| `rumble` | sender | auto | rumble: `auto` (driver and HID report at once), `evdev`, `hidraw`, `off` |
| `haptics_buffer_ms` | sender | 20 | HD haptics: jitter buffer in ms (10-200); bigger = safer on a bad link, more delay |
| `speaker_buffer_ms` | sender | 30 | the pad's speaker (Bluetooth pad, needs libopus on the sender: `apt install libopus0` / `apk add opus`): jitter buffer in ms (20-200); bigger = fewer dropouts, more delay |
| `speaker_volume` | sender | 100 | the pad's speaker volume (0-255) |
| `speaker_opus_bytes` | sender | 80 | the speaker's Opus bytes per 10 ms frame (30-200; 80 = 64 kbit/s); bigger = better sound, more Bluetooth traffic |
| `speaker_opus_mode` | sender | hybrid | the speaker's Opus mode: `hybrid` (clean on the pad) or `celt` (the old mode: the pad dips the level at every frame edge, which sounds robotic); hybrid costs about 1 ms more CPU per frame |
| `speaker_opus_complexity` | sender | -1 | the Opus encoder's effort, 0-10: lower = less CPU on the sender device, possibly a little less clean sound; `-1` = automatic (1 for hybrid, 5 for celt) |
| `haptics_motors` | sender | haptics | when a game rumbles during haptics: `haptics` (motors ignored, logged once) or `rumble` (motors pause the haptics) |
| `key` | both | "" | shared HMAC key: signed packets and replay protection ([SECURITY.md](SECURITY.md)) |
| `pair_file` | both | `paired.json` | the key from pairing in the window (used only when `key` is empty); "" = no pairing |
| `dsu_bind` | receiver | 127.0.0.1 | DSU server address; `0.0.0.0` = emulator on another device |
| `mouse_sens`, `scroll_sens` | receiver | 0.5, 0.6 | touchpad mouse and scroll sensitivity |
| `ps_modifier` | receiver | true | PS as the shortcut key (PS goes to the game on release) |
| `ps_hold_action` | receiver | gamebar | long PS: `gamebar`, `bigpicture`, `none` |
| `game_profiles` | receiver | true | automatic profile based on the active window |

Remap profiles are saved in `receiver/remap.json`, tied to the pad (MAC), not to the slot.

Console mode has its own file `receiver/console.json` (next to the script). A missing file or an invalid value =
defaults (the file is created and fixed, a corrupted one is kept as `console.json.bad`). Easiest to edit in the window
(Settings), but manual editing works too:

| Key | Default | What it does |
|---|---|---|
| `toggle_button` | `r2` | pad button: `r2`, `l2`, `ps`, `share`, `options`, `cross`, `circle`, `triangle`, `square`, `l1`, `r1`, `l3`, `r3`, `dpad_*` |
| `double_click_ms` | 400 | maximum interval between the two presses (200-2000) |
| `audio_tv` | "" | TV audio device name (as listed in Settings; empty = sound unchanged) |
| `audio_pc` | "" | PC audio device name |
| `timeout_s` | 60 | no packets from the pad for this many seconds = automatic OFF (5-3600) |
| `startup_mode` | `extend` | display at receiver start: `extend` or `internal` |
| `auto_on_master` | true | connecting the master pad turns console mode on |
| `allowed_apps` | desktop, Steam, launchers | mode switching only with these programs in the foreground; empty list = no restriction |
| `minimize` | true | with the mode on, a double touchpad click (no touchpad: Share / View) minimises / restores the game |
| `minimize_target` | `receiver` | what replaces the minimised game: `receiver` (window), `desktop` or `steam` (Big Picture) |
| `tv_width`, `tv_height` | 2560, 1440 | TV resolution after turning the mode on (highest refresh rate for it; 0 = unchanged) |
| `tv_scale` | 200 | TV scaling in %: 100, 125, 150, 175, 200, 225, 250, 300... (0 = unchanged) |

Touchpad mouse, master pad, lightbar, game haptics, Wake-on-LAN, event log settings and virtual pads are in `receiver/settings.json`
(window → Settings, takes effect immediately). Virtual pads (`vpad`, always HIDMaestro; a `backend` key from an older version is ignored),
`fixed_slots` = fixed player order, `slot_mode` = how it is kept: `placeholder` (default; pad 2 waits ~1 s for pad 1, then a neutral pad holds the empty lower slot) | `hold` (waits up to 6 s, never a placeholder), `slot_grace_ms` = the placeholder wait in ms (0-5000, default 1000), `mirror` = the virtual pad follows the physical one (DualShock 4 → DS4, Xbox / other → Xbox 360; `false` = always a DualSense), `hm_auto` = download the
HIDMaestro version pinned in `receiver/hm_pin.json` from GitHub (to `receiver/hidmaestro/vX.Y.Z/`; a new version takes effect after a restart when
an older one is already in use; the previous version stays on disk, and a version that fails to load is written to `receiver/hidmaestro/state.json` as bad - after a restart the previous one loads, delete the file to try again; Settings → Pads has a restart button for it), `hm_dll` = a custom `HIDMaestro.Core.dll` or its folder (then no download). Window preferences (`ui`): `lang` = `pl` | `en`, `pads_mode` = `dynamic` (the left column shows
only connected pads) | `fixed`, `pads_count` = how many pads `fixed` always shows (1-4). The number of slots is `pads` in
`receiver.toml` (4 by default, max 4). The
sender stores the Wake-on-LAN settings from the window in `sender/wol.json`.
The sender stores the fixed pad → slot assignment in `sender/slots.json` (`slots_file = ""` disables it).
Gyro calibration from the window (Test view) is in `sender/gyro_cal.json` (`gyro_cal_file = ""` - not saved),
stick drift correction and the accessibility mode in `receiver/padcal.json`, pad tilt as a stick in `receiver/gyrostick.json`
(both next to `remap.json`, included in settings backups on update).
Pad self-test reports (Test view) go to `receiver/reports/` (next to `settings.json`, not in the backups; delete them freely).

### Sender settings from the receiver window

Settings → Sender changes most `sender.toml` keys without touching the file: the receiver sends a signed `cfgset` packet, the
sender checks the value (type and range, `common/cfgspec.py`), applies it at once and saves it in `remote_cfg_file`
(`remote_cfg.json` by default; `""` switches remote changes off). Where both have a key, `remote_cfg.json` wins over
`sender.toml`; "Back to the config file" (or deleting the entry) restores the value from `sender.toml`. Some values are read when
something starts: haptics and speaker buffers, volume and Opus settings at the next sound stream, `grab_*`, `calibrate_*`, `rumble`
and `haptics_motors` when a pad connects next. `rt_priority`, `low_latency` and `cpu_latency_us` need root on the sender. Not
changeable from the window: `host`, `port`, `key`, the `*_file` paths, `bt_adapter`, `stats`. The receiver stores the choice
in `settings.json` (`sender.values`: only what differs from `sender.toml`) and sends it again when the sender comes online.
Changes need the HMAC key on both sides and protocol v3; without them the sender refuses and the window says why.

## Updating

The **Update** button in the window (or in the tray icon menu) updates **both sides**:
- receiver: `git pull` in the repository folder, plus `pip install` when `requirements.txt` changed;
- sender: gets a command, runs `git pull` on the sender (as the folder owner, also from the root service)
  and restarts itself;
- the window waits for the sender's result (up to 20 s, with a countdown), shows both results and restarts the receiver;
  a sender that is still pulling after that does not hold the restart - its version shows next to "Sender online" when it is done.

While it runs, the button shows a turning ring and the stage as a percent (download, settings backup, libraries, sender).

The version (commit and date) is in the window header next to the name, and the sender's version next to "Sender
online". A bar with a notice appears below the header (the **Update** button is in the side menu) when:
- a newer version is on GitHub - "Update available: 3 changes - title of the latest" (the window checks this in the
  background 20 s after start and every 30 min, without downloading code and without a login prompt; also a one-time
  tray notification);
- the sender has a different version than the receiver - "The sender has a different version (…) than the receiver
  (…)". This requires git clones on both sides (`git clone https://github.com/matt400/controller-udp-bridge`, then on the
  sender `install-service.sh` from that folder) and Git for Windows.
Settings and profiles (`console.json`, `settings.json`, `remap.json`, `sender.toml`, `slots.json`) are left untouched,
and after downloading a new version the receiver still makes a backup of them (Settings → Backups) - in case the new
version changes something in them at startup.

A clone from the public repository's https address updates without logging in. A key is only needed for a private
fork or an SSH clone: the sender service runs as root and doesn't have your SSH key, so `git pull` ends with
`Could not read from remote repository`. In that case, once, on the sender, as a regular user (without `sudo` / `doas`):

```
cd controller-udp-bridge/sender
./setup-update-key.sh      # creates a read-only key in .git/ and prints what to paste on GitHub
./setup-update-key.sh      # after adding the key: checks access (prints "OK - the sender can reach ..." when it has access)
```

The reason a sender update failed is shown in the window on the PC (e.g. `Permission denied (publickey)`).
The sender only updates on the default branch (`main`): on another branch or a detached HEAD the window shows
`on branch feat/x, not main - run: git checkout main` instead of pulling.
Without the window: `update.bat` in the main folder (receiver only).
