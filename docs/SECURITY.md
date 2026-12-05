# Security

**English** | [Polski](BEZPIECZENSTWO.pl.md)

The receiver runs **as administrator** on the PC, the sender runs **as root**, and they talk over UDP on the local
network. Without a key anyone on that network can send them packets, so both sides run **fail-closed** until they are
paired (or share a `key`).

## What works without a key

Games keep working: pad input reaches the virtual pads, including PS in the game, trigger effects and switching the
remap profile. Everything that reaches beyond the game is off:
- receiver: the touchpad and gyro mouse (also on the UAC prompt), PS shortcuts and master pad actions (sleep, shutdown,
  close the game, swap players), taking the master over with PS + R3, the console mode and minimizing the game, the game's sound and HD haptics sent to the pad;
- receiver window in TV mode: the pad reaches only the pairing bar and the pairing block in Settings → Security;
- sender: update, pad power-off and the Wake-on-LAN / event log settings from the network are refused (Wake-on-LAN
  from the pad keeps its last saved settings); of the Bluetooth operations only list, scan, pair and
  connect run (so a first pad can still be paired to a sender without a screen) - disconnect, forget, power and the
  adapter choice answer "needs pairing".

With the same `key` on both sides every packet is signed (HMAC-SHA256) and sent in **protocol v3**: each packet also
carries a freshness token, so a recorded packet sent again later is rejected (replay protection).

## Pairing (the easy way)

Leave `key` empty on both sides and pair from the window: Settings → Security → **Pair with the sender**. Until then a
bar on the main screen says pairing is required (or that the keys differ); its **Pair now** button starts it.

1. The window shows six buttons (cross, circle, triangle, square, L1, R1 in some order), labelled for the connected
   pads: an Xbox pad's are A / B / Y / X / LB / RB (arming: View + Menu), a Switch Pro's B / A / X / Y / L / R (Minus +
   Plus), an unknown pad's the direction. The buttons count by position, the same way the sender maps them in a game.
2. On any pad hold **Create + Options** until it flashes blue, then press the six buttons in that order. The pad flashes
   green when it is done, red after a wrong button (start again).
3. Both sides now use the same key, stored in `paired.json` next to each program (on the sender with mode 0600, on
   Windows encrypted and readable by administrators only - see [Files and permissions](#files-and-permissions)).
   Nothing to restart.

How it works: the receiver and the sender agree on the key with a Diffie-Hellman exchange (2048-bit group, RFC 3526),
which someone listening on the network cannot turn into the key. Someone who answers in place of either side ends up
with a different key on each side, and then the sender expects a different button sequence from the one the window
shows: the first press fails. The receiver first sends only a hash (commitment) of its values and reveals them after the
sender has answered, so whoever sits in the middle has to fix his own values before he sees ours and cannot pick them to
make the two sequences equal: each exchange gives him a 1 in 46 656 chance. The sender completes at most 3 exchanges in
2 minutes ("too many pairing attempts" in the window after that), which caps his tries against the sequence on your
screen. The sender proves it saved the key (an HMAC with it) before the receiver switches. While pairing, the pads
do not control the game or the window, and the sender only listens for the sequence after Create + Options were held,
so a stray pairing request cannot turn normal play into guesses.

A key set in `receiver.toml` / `sender.toml` / `--key` / `PADKEY` always wins: pairing does not replace it (the window
says which side has one). `pair_file = ""` switches pairing off. Pair again any time to get a new key.

## Setting a key by hand

1. Generate one: Settings → Security → **Copy a new key**, or
   `python -c "import secrets; print(secrets.token_urlsafe(24))"`.
2. Receiver: `key = "..."` in `receiver.toml` (or the `PADKEY` environment variable).
3. Sender: `key = "..."` in `sender.toml`, or `sudo ./install-service.sh <PC IP> --key "..."` - the installer puts the
   key into `/etc/dualsense-sender.env` (mode 0600), not into the service command line, which every user can see in
   `ps`.
4. Restart both. The window warns about a mismatched key in the event log.

Both sides must run the same version (update them together with the Update button). A leftover `auth.json` from an
older version is no longer used and can be deleted.

## Other settings

| Setting | Where | Default | Why |
|---|---|---|---|
| `allow` | receiver | "" | accept packets only from this IP (the sender); a filter, not protection: a UDP source address is easy to fake on the local network, only the key authenticates |
| `dsu_bind` | receiver | `127.0.0.1` | the DSU server (gyro for emulators) only for this PC; `0.0.0.0` = an emulator on another device, but then anyone on the network sees the pads' motion and buttons, and a request with a faked address makes the receiver stream to someone else (capped by `dsu_max_clients`) |
| `dsu_max_clients` | receiver | 4 | at most this many DSU subscribers (each gets a stream of up to `dsu_hz` packets/s) |

## Files and permissions

- **Paired key (`paired.json`).** On Windows the receiver writes it with its own permissions, not the folder's: only
  SYSTEM and Administrators can open it, so a program you start without elevation cannot read the key and pose as the
  sender. The key inside is encrypted with DPAPI for this PC, so a copy of the file (a backup, a synced folder) is useless
  elsewhere. A file saved by an older version, or one that lost these permissions (**Secure folder** resets them), is
  rewritten this way when the receiver starts as administrator - no need to pair again. A receiver running without
  elevation still saves and uses the key, and Settings → Security says the file is readable. A key set by hand in
  `receiver.toml` is not covered: that file keeps the folder's permissions.
- **Receiver folder.** The receiver (and the autostart task with highest privileges) runs code from its folder as
  administrator. If the folder belongs to your regular account, any program you run can change that code. Settings →
  Security → **Secure folder** gives the folder to Administrators (read-only for regular users); the receiver still
  saves settings and updates itself. When the receiver runs from a git checkout this covers the whole repository
  including `.git`: the updater runs git as administrator there, so a `.git` you can write to (hooks, config) would
  run code as administrator at the next update check. The check looks at the owner **and** the permissions: a folder an
  administrator created under `C:\` belongs to Administrators but inherits "Authenticated Users: Modify" from the drive,
  so it counts as exposed too. While the folder is exposed the receiver does not run git at all (no update check, the
  Update button explains why) until you secure it. Python installed "for this user only" has the same problem - install
  it for all users.
- **What runs as administrator.** Every Python the receiver starts (restart, elevation, the autostart and
  DualSenseBridgeAdmin tasks, pip) gets `-E -s`: no `PYTHON*` variables and no packages from your user profile
  (`%APPDATA%\Python`), which any of your programs could change. A task made by an older version gets the flags at the
  next start as administrator; a receiver started by hand as administrator without them is reported in Settings →
  Security. System tools (schtasks, icacls, shutdown, DisplaySwitch) are run from System32 by full path, and the
  updater running as administrator uses only Git installed for all users (Program Files), never one from `PATH` or your
  profile. Steam Big Picture (the long-PS action, minimizing to Steam) is opened through Explorer, so Steam starts with
  your rights, not as administrator: the `steam://` handler is read from a part of the registry your programs can
  write. .NET 10 is not installed by the receiver (winget sits in a folder your programs can write to): Settings →
  Pads copies the install command for an ordinary terminal, then **Check now** finds it.
  An elevated process also inherits your environment variables, which any of your programs can change, so the
  receiver drops at startup those that would make git, pip, .NET or OpenSSL load or run something of yours: `GIT_*`,
  `GCM_*`, `PIP_*`, `DOTNET_*`, `COMPlus_*`, `CORECLR_*`, `PYTHONNET_*`, `OPENSSL_*`, `SSL_CERT_*` and a few more (their
  names, not values, are in the log). git as administrator ignores your `%USERPROFILE%\.gitconfig` (hooks, fsmonitor,
  credential helpers there ran as administrator) and, for an SSH remote, your `.ssh\config`; pip ignores `pip.ini` and
  `PIP_*`. .NET installed only in your profile (`DOTNET_ROOT`) is not used - install it for all users.
- **Sender tools.** The sender (root) starts busctl, bluetoothctl, hciconfig and ip by full path from `/usr/sbin`,
  `/usr/bin`, `/sbin` and `/bin` only, never from `PATH`.
- **Sender folder.** The service runs as root, the code is in your user's folder. `sudo ./install-service.sh --own-root
  ...` gives the repository to root (the Update button keeps working; run `setup-update-key.sh` with `sudo`/`doas`
  afterwards). That only helps when every folder above the repository is root's too: in `/home/USER` your user could
  rename the repository and put their own in its place, so `--own-root` refuses there. Move it first, e.g.
  `sudo mv ~/controller-udp-bridge /opt/`, and run the installer from `/opt/controller-udp-bridge/sender`. The service
  starts Python with `-E -s` (no `PYTHON*` variables, no packages from root's home).
- **systemd.** The service runs with `NoNewPrivileges`, a read-only file system outside the repository
  (`ProtectSystem=strict`), read-only `/home`, private `/tmp`, only the capabilities it needs (raw Bluetooth sockets,
  real-time scheduling, `mknod`, running git as the repository owner, writing in that folder), the network families it uses
  and no namespaces, mounts, kernel modules or debugging calls (`systemd-analyze security dualsense-sender` shows the rest). If something stops working on your system:
  `sudo systemctl edit dualsense-sender` and reset the offending option.

## Sender settings from the window

Changing the sender's settings (Settings → Sender) is accepted only in protocol v3 with a valid HMAC: a sender without a
key, or a packet in v2, answers with a refusal and changes nothing (see also "What works without a key" above). Every
value is range-checked by the sender; host, port, key and file paths cannot be changed this way. `remote_cfg_file = ""`
in `sender.toml` switches the feature off.

## Bluetooth from the window

Pairing from the window works only for game controllers; only pads get the "trusted" flag (a trusted device can
connect by itself). After pairing the adapter is no longer pairable. A device can still pretend to be a pad - pair
only while you are watching the list.

## Text from the network in the window

Names and messages that come from outside the receiver - Bluetooth device and adapter names, the sender's update error,
the commit subject - are shown as plain text, tooltips included. HTML in them appears as written, so a name cannot draw
fake window elements or make the receiver open a file or a network share (on Windows that would send your login hash to
whoever runs the share).

## Reporting a problem

Open an issue on GitHub. For something that shouldn't be public, use GitHub's private vulnerability reporting
(Security tab → Report a vulnerability).
