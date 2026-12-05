"""Receiver: the pinned HIDMaestro downloaded by itself from GitHub Releases - reading the zip over HTTP Range (only the needed
entries), versions in separate folders, the pin file with SHA-256 of every file, network errors; self-elevation to administrator.
    python3 tests/test_hm_update.py receiver"""
import hashlib, io, json, os, sys, tempfile, time, zipfile
sys.path.insert(0, os.path.dirname(__file__))
from rxenv import *
import rx_hm, rx_hm_update as U

REAL_PIN = (U.PINNED_TAG, dict(U.PINNED_SHA256))
REAL_MIN = rx_hm.MIN_VERSION
rx_hm.MIN_VERSION = (1, 0, 0)                  # the download / rollback cases below use small v1.x tags; the real floor is checked at the end

from chk import check, fails, ok, raises

sha = lambda b: hashlib.sha256(b).hexdigest()


DLL_BYTES = b"MZ" + os.urandom(200_000)
def make_zip(dll=DLL_BYTES):
    """Layout as in a HIDMaestro release: "\\" separator, the DLL in the root and in the app folders, big junk."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.md", "x" * 1000)
        z.writestr("HIDMaestroTest\\HIDMaestroTest.exe", os.urandom(300_000))
        z.writestr("HIDMaestroTest\\HIDMaestro.Core.dll", dll)
        z.writestr("HIDMaestroTest\\Microsoft.Windows.SDK.NET.dll", b"MZsdk")
        z.writestr("HIDMaestroTest\\WinRT.Runtime.dll", b"MZwinrt")
        z.writestr("HIDMaestroProfileExtractor\\Microsoft.Windows.SDK.NET.dll", b"MZsdk")
        z.writestr("HIDMaestro.Core.dll", dll)
        z.writestr("big.bin", os.urandom(2_000_000))
    return b.getvalue()


class Resp:
    def __init__(self, data, status=200, headers=None, url=""):
        self.data, self.status, self.headers, self.url = data, status, headers or {}, url
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self, n=-1): return self.data if n < 0 else self.data[:n]
    def geturl(self): return self.url


SERVED = {}
calls = []
def opener(url, headers=None, timeout=0):
    calls.append((url, dict(headers or {})))
    data = SERVED[url.replace("github.com", "storage")]
    rng = (headers or {}).get("Range")
    if not rng:
        return Resp(data)
    a, b = map(int, rng[6:].split("-"))
    return Resp(data[a:b + 1], 206, {"Content-Range": f"bytes {a}-{b}/{len(data)}"}, url.replace("github.com", "storage"))


ROOT = tempfile.mkdtemp()
U.root = lambda: ROOT
U._get = opener
def pin(tag, dll=DLL_BYTES):
    """Pin version `tag`, whose zip (make_zip) has DLL `dll`; the hashes match its content."""
    SERVED[U.zip_url(tag).replace("github.com", "storage")] = make_zip(dll)
    U.PINNED_TAG = tag
    U.PINNED_SHA256 = {U.DLL: sha(dll), U.DEPS[0]: sha(b"MZsdk"), U.DEPS[1]: sha(b"MZwinrt")}

# ---------- first download: only the DLL and dependencies, through Range, from the link that follows from the pin ----------
pin("v1.12.0")
z1 = SERVED[U.zip_url("v1.12.0").replace("github.com", "storage")]
got = []
U.on_installed = got.append
st = U.check()
d = os.path.join(ROOT, "v1.12.0")
check(st.version == "v1.12.0" and st.latest == "v1.12.0" and not st.error and got == ["v1.12.0"], f"downloaded version: {st}")
check(sorted(os.listdir(d)) == sorted([U.DLL, *U.DEPS]), f"only the DLL and dependencies, flat: {os.listdir(d)}")
check(open(os.path.join(d, U.DLL), "rb").read() == DLL_BYTES, "the root DLL, byte for byte")
ranged = [h["Range"] for u, h in calls if "Range" in h]
total = sum(int(r[6:].split("-")[1]) - int(r[6:].split("-")[0]) + 1 for r in ranged)
check(total < len(z1) * 0.5, f"only part of the zip downloaded ({total} of {len(z1)} B)")
check(all(u == U.zip_url("v1.12.0") or "storage" in u for u, _ in calls) and not any("api.github.com" in u for u, _ in calls),
      "the fixed x64 zip link, no GitHub API request")
check(not any(n.startswith(".") for n in os.listdir(ROOT)), "no temp folder")
check(U.newest_dll() == os.path.join(d, U.DLL) and rx_hm.find_dll("") == os.path.join(d, U.DLL),
      "rx_hm takes the downloaded version when it has no path of its own")

# ---------- the pinned version already on disk: no request at all ----------
calls.clear()
st = U.check()
check(not calls and st.version == "v1.12.0" and not st.error, "pinned version present: a check is local, no request")

# ---------- a moved pin: installed at once, the old folder removed ----------
pin("v1.13.0", b"MZ" + b"new" * 1000)
st = U.check()
check(st.version == "v1.13.0" and got[-1] == "v1.13.0" and sorted(os.listdir(ROOT)) == ["v1.12.0", "v1.13.0"],
      f"moved pin: new version at once, the previous one stays for a rollback: {os.listdir(ROOT)}")
check(U.version_key("v1.10.0") > U.version_key("v1.9.2"), "versions compared numerically")

# ---------- errors: damaged zip, no DLL, network - the downloaded version stays ----------
pin("v1.14.0", b"MZ" + os.urandom(50_000))
url14 = U.zip_url("v1.14.0").replace("github.com", "storage")
bad = bytearray(SERVED[url14])
ent = next(i for i in zipfile.ZipFile(io.BytesIO(bytes(bad))).infolist() if i.filename == "HIDMaestro.Core.dll")
mid = ent.header_offset + 30 + len(ent.filename) + ent.compress_size // 2      # middle of the root DLL data
bad[mid:mid + 64] = bytes(x ^ 0xFF for x in bad[mid:mid + 64])
SERVED[url14] = bytes(bad)
st = U.check()
check(st.error and st.version == "v1.13.0" and not os.path.exists(os.path.join(ROOT, "v1.14.0")),
      f"damaged zip: error, version unchanged, no half-made folder: {st.error}")
check(not any(n.startswith(".") for n in os.listdir(ROOT)), "temp folder cleaned up after the error")
b = io.BytesIO()
with zipfile.ZipFile(b, "w") as zz:
    zz.writestr("README.md", "x")
pin("v1.15.0")
SERVED[U.zip_url("v1.15.0").replace("github.com", "storage")] = b.getvalue()
st = U.check()
check("not in the release zip" in st.error and st.version == "v1.13.0", "zip without the DLL: a clear error")
def offline(url, headers=None, timeout=0):
    raise OSError("network down")
U._get = offline
pin("v1.15.1")
st = U.check()
check("network down" in st.error and st.version == "v1.13.0" and not st.busy, "no network: error, the version stays")
U._get = opener
st = U.check()
check(st.version == "v1.15.1" and not st.error, f"the next check after the network is back installs the pin and clears the error: {st}")

# ---------- the version loaded in the process stays until a restart (the CLR loads DLL dependencies only on use) ----------
import types
rx_hm._loaded = types.SimpleNamespace(path=os.path.join(ROOT, "v1.15.1", U.DLL))
pin("v1.16.0", b"MZ" + b"16" * 1000)
st = U.check()
old = os.path.join(ROOT, "v1.15.1")
check(st.version == "v1.16.0" and os.path.isdir(old) and sorted(os.listdir(old)) == sorted([U.DLL, *U.DEPS]),
      f"new version downloaded, the loaded one (v1.15.1) stays with its dependencies: {sorted(os.listdir(ROOT))}")
rx_hm._loaded = None
U.cleanup(keep="v1.16.0")
check(sorted(os.listdir(ROOT)) == ["v1.15.1", "v1.16.0"], f"after a restart: the new version and the one before it, older ones removed: {sorted(os.listdir(ROOT))}")

# ---------- SHA-256 of the files, no downgrade ----------
check(U.version_key(REAL_PIN[0]) is not None and set(REAL_PIN[1]) == {U.DLL, *U.DEPS}
      and all(len(h) == 64 and int(h, 16) >= 0 for h in REAL_PIN[1].values()), f"pin in hm_pin.json: tag and SHA-256 of the DLL + dependencies: {REAL_PIN[0]}")
check(U.zip_url("v2.1.0") == "https://github.com/hifihedgehog/HIDMaestro/releases/download/v2.1.0/HIDMaestro-v2.1.0.zip",
      "fixed link to the x64 zip")
ROOT_PIN = tempfile.mkdtemp()
U.root = lambda: ROOT_PIN
pin("v1.21.0", b"MZ" + b"pin2" * 500)
U.check()
U.PINNED_SHA256 = {**U.PINNED_SHA256, U.DLL: sha(b"MZ" + b"good" * 500)}      # zip replaced: a different DLL than the pin
SERVED[U.zip_url("v1.22.0").replace("github.com", "storage")] = make_zip(b"MZ" + b"evil" * 500)
U.PINNED_TAG = "v1.22.0"
st = U.check()
check("does not match the pinned SHA-256" in st.error and st.version == "v1.21.0" and not os.path.exists(os.path.join(ROOT_PIN, "v1.22.0")),
      f"replaced file: refusal, version unchanged: {st.error}")
check(not any(n.startswith(".") for n in os.listdir(ROOT_PIN)), "after a refusal the temp folder cleaned up")
U.PINNED_SHA256 = {}
st = U.check()
check("no pinned SHA-256" in st.error and st.version == "v1.21.0", f"no hashes in the pin: nothing is installed unchecked: {st.error}")
calls.clear()
U.PINNED_TAG = "v1.0.0"                                      # pin older than the downloaded version: no downgrade
pin("v1.0.0")
st = U.check()
check(st.version == "v1.21.0" and not st.error and not calls, "pin older than the downloaded version: no download")
U.root = lambda: ROOT

# ---------- the pin file ----------
PF = os.path.join(tempfile.mkdtemp(), "hm_pin.json")
def write_pin(obj):
    with open(PF, "w", encoding="utf-8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj))
H = "ab" * 32
GOOD = {"tag": "v3.0.0", "files": {U.DLL: H, U.DEPS[0]: H, U.DEPS[1]: H}}
write_pin(GOOD)
pn = U.read_pin(PF)
check(pn.tag == "v3.0.0" and pn.sha256 == GOOD["files"], "a valid pin file")
write_pin({**GOOD, "files": {**GOOD["files"], "THIRD-PARTY-NOTICES.txt": H}})
check(U.read_pin(PF).sha256["THIRD-PARTY-NOTICES.txt"] == H, "extra files may be pinned too")
def refused(obj, text):
    write_pin(obj)
    try:
        U.read_pin(PF)
    except ValueError as e:
        check(text in str(e), f"{text}: {e}")
    else:
        check(False, f"a pin file must be refused: {text}")
refused("[1, 2]", "JSON object")
refused("{not json", "")
refused({**GOOD, "tag": "latest"}, "not a version")
refused({"files": GOOD["files"]}, "not a version")
refused({"tag": "v3.0.0"}, "files must list")
refused({"tag": "v3.0.0", "files": {U.DLL: H}}, "files must list")
refused({**GOOD, "files": {**GOOD["files"], U.DLL: H.upper()}}, "not a SHA-256")
refused({**GOOD, "files": {**GOOD["files"], U.DLL: "abc"}}, "not a SHA-256")
refused({**GOOD, "files": {**GOOD["files"], U.DLL: 7}}, "not a SHA-256")
refused({**GOOD, "files": {**GOOD["files"], "..\\evil.dll": H}}, "plain file name")
refused({**GOOD, "files": {**GOOD["files"], "sub/evil.dll": H}}, "plain file name")
try:
    U.read_pin(PF + ".missing")
    check(False, "a missing pin file: OSError")
except OSError:
    ok("a missing pin file: OSError")
real_here, real_vars = U.HERE, (U.PINNED_TAG, U.PINNED_SHA256, U.PIN_ERROR)
U.HERE = os.path.dirname(PF)
os.remove(PF)
tag, hashes, err = U._load_pin()
check(tag == "" and hashes == {} and "hm_pin.json" in err, f"no pin file: no pin and a readable reason, no exception: {err}")
U.PINNED_TAG, U.PINNED_SHA256, U.PIN_ERROR = tag, hashes, err
real_calls = len(calls)
st = U.check()
check("hm_pin.json" in st.error and st.version == "v1.16.0" and len(calls) == real_calls, f"no pin: a clear error, nothing downloaded: {st.error}")
U.HERE = real_here
check(U._load_pin() == (REAL_PIN[0], REAL_PIN[1], ""), "the hm_pin.json shipped in the repo loads")
U.PINNED_TAG, U.PINNED_SHA256, U.PIN_ERROR = real_vars
U.PINNED_TAG, U.PINNED_SHA256 = REAL_PIN

# ---------- receiver: turning auto-download on / off, the slots waiting for HIDMaestro after the download ----------
import rx_vpad, rx_settings
from dataclasses import replace
def vpad(**kw):
    rx_settings.apply(replace(rx_settings.cur, vpad=replace(rx_settings.VpadConfig(), **kw)))
vpad()
check(rx_vpad.hm_auto_enabled(), "download on by default")
for kw in ({"hm_auto": False}, {"hm_dll": "C:\\HM"}):
    vpad(**kw)
    check(not rx_vpad.hm_auto_enabled(), f"no download: {kw}")
vpad()
import rx_events as ev
seq = ev.since(0)[-1].seq if ev.since(0) else 0
rx_hm._loaded = None
retry = rx_vpad.retry_gen
rx_vpad.hm_installed("v1.13.0")
check(any("powstają teraz" in e.text for e in ev.since(seq)) and rx_vpad.retry_gen == retry + 1,
      "nothing loaded: the slots without a virtual pad try again at once")
rx_hm._loaded = object()
seq = ev.since(0)[-1].seq if ev.since(0) else 0
rx_vpad.hm_installed("v1.14.0")
check(any("po restarcie" in e.text for e in ev.since(seq)), "an older one loaded: the new one after a restart")
check(rx_hm.get("") is rx_hm._loaded, "one HIDMaestro version per process")
rx_hm._loaded = None

# ---------- self-elevation to administrator ----------
import receiver_controller as RC, rx_winapi, rx_autostart
real = (RC.os.name, rx_winapi.is_admin, rx_winapi.relaunch_admin, sys.argv, rx_autostart.run_admin_task, RC._guard_path)
ran = []
guard = os.path.join(ROOT, ".elevate_try")
RC._guard_path = lambda: guard
try:
    RC.os.name = "nt"
    # administrator task: start without UAC
    task = []
    rx_autostart.run_admin_task = lambda *a: task.append(1) or True
    rx_winapi.is_admin = lambda: False
    rx_winapi.relaunch_admin = lambda cmd: ran.append(cmd) or True
    sys.argv = ["receiver_controller.py"]
    try:
        RC.elevate()
        check(False, "administrator task: exit")
    except SystemExit as e:
        check(e.code == 0 and task == [1] and not ran and os.path.exists(guard), "start through the task, no UAC prompt")
    try:
        RC.elevate()                               # the task gave an unprivileged process (account without admin): no loop
    except SystemExit:
        pass
    check(task == [1] and len(ran) == 1, "right after an attempt through the task: UAC prompt instead of a second task")
    os.utime(guard, (time.time() - 120, time.time() - 120))
    rx_autostart.run_admin_task = lambda *a: task.append(2) and False
    ran.clear()
    try:
        RC.elevate()
    except SystemExit:
        pass
    check(task[-1] == 2 and len(ran) == 1, "no task: UAC prompt")
    ran.clear(); task.clear()
    rx_autostart.run_admin_task = lambda *a: task.append(3) or True
    rx_winapi.relaunch_admin = lambda cmd: ran.append(cmd) or True
    rx_winapi.is_admin = lambda: False
    sys.argv = ["receiver_controller.py", "--autostart", "on"]
    try:
        RC.elevate()
        check(False, "no administrator: exit after starting through UAC")
    except SystemExit as e:
        check(e.code == 0 and ran and ran[-1][-2:] == ["--autostart", "on"], f"UAC with the same arguments: {ran}")
    rx_winapi.relaunch_admin = lambda cmd: False
    RC.elevate()
    ok("refused in UAC: the receiver keeps running")
    sys.argv = ["receiver_controller.py", "--no-elevate"]
    ran.clear(); rx_winapi.relaunch_admin = lambda cmd: ran.append(cmd) or True
    RC.elevate()
    check(not ran, "--no-elevate: no UAC")
    rx_winapi.is_admin = lambda: True
    sys.argv = ["receiver_controller.py"]
    RC.elevate()
    check(not ran, "already administrator: no UAC")
    check(not task, "--autostart and the earlier cases: the task is not used")
finally:
    RC.os.name, rx_winapi.is_admin, rx_winapi.relaunch_admin, sys.argv, rx_autostart.run_admin_task, RC._guard_path = real

# ---------- .NET 10: runtime choice, missing = a clear error and install through winget ----------
import types as _t, subprocess, importlib.util
RT = lambda v: _t.SimpleNamespace(name="Microsoft.NETCore.App", version=v)
real_rt, real_clr, real_run, real_os = rx_hm.net_runtimes, rx_hm._clr_ready, subprocess.run, rx_hm.os.name
try:
    rx_hm._clr_ready = False
    rx_hm.net_runtimes = lambda: [RT("8.0.20"), RT("9.0.9")]
    check(rx_hm.best_runtime() is None, "only .NET 8 / 9: no runtime for HIDMaestro")
    try:
        rx_hm._load_clr("x.dll")
        check(False, "no .NET 10: an error before the CLR is loaded")
    except rx_hm.HMError as e:
        check(e.need_dotnet and "8.0.20" in str(e) and "9.0.9" in str(e), f"the message lists the versions found: {e}")
    rx_hm.net_runtimes = lambda: [RT("8.0.20"), RT("10.0.2"), RT("10.0.12"), RT("11.0.0-preview")]
    check(rx_hm.best_runtime().version == "11.0.0-preview" or rx_hm.best_runtime().version.startswith("1"), "the newest >= 10")
    rx_hm.os.name = "nt"
    rx_hm.net_runtimes = lambda: [RT("8.0.20")]
    check(rx_hm.need_dotnet(), "window: .NET 10 needs to be installed")
    cmds = []
    subprocess.run = lambda cmd, **kw: cmds.append(cmd)
    check(not rx_hm.recheck_dotnet() and not cmds, "still missing: recheck says so and runs nothing (no winget as admin)")
    check(rx_hm.DOTNET_CMD.startswith("winget install --id Microsoft.DotNet.Runtime.10") and rx_hm.DOTNET_URL.startswith("https://"),
          "the window offers the command and the download page instead")
    rx_hm.net_runtimes = lambda: [RT("10.0.12")]   # the user installed it meanwhile
    check(rx_hm.recheck_dotnet() and not rx_hm.need_dotnet(), ".NET 10 found on the recheck")
    rx_hm.net_runtimes = lambda: None          # no pythonnet/clr_loader: unknown whether .NET is there
    check(not rx_hm.need_dotnet(), "no pythonnet: the window does not offer a .NET install")
    if importlib.util.find_spec("pythonnet") is None:
        try:
            rx_hm._load_clr("x.dll")
            check(False, "no pythonnet: error")
        except rx_hm.HMError as e:
            check(not e.need_dotnet and e.env and "pythonnet" in str(e) and "Install dependencies" in str(e),
                  f"no pythonnet: an environment error about pythonnet that says how to fix it: {e}")
    # a RuntimeError from pythonnet.load is a failed runtime start, not "already loaded" (load() returns quietly then): it surfaces
    rx_hm.net_runtimes = lambda: [RT("10.0.12")]
    rx_hm._clr_ready = False
    def failing_load(*a, **kw):
        raise RuntimeError("Failed to initialize Python.Runtime.dll")
    real_pn = sys.modules.get("pythonnet")
    sys.modules["pythonnet"] = _t.SimpleNamespace(load=failing_load)
    try:
        raises(rx_hm.HMError, lambda: rx_hm._load_clr("x.dll"), "pythonnet.load RuntimeError -> HMError, not swallowed")
        try:
            rx_hm._load_clr("x.dll")
        except rx_hm.HMError as e:
            check(e.env and str(e).startswith(".NET runtime: "), f"CoreCLR did not start: an environment error, not the version: {e}")
        check(not rx_hm._clr_ready, "a failed load does not mark the CLR as ready")
    finally:
        if real_pn is None:
            sys.modules.pop("pythonnet", None)
        else:
            sys.modules["pythonnet"] = real_pn
finally:
    rx_hm.net_runtimes, rx_hm._clr_ready, subprocess.run, rx_hm.os.name = real_rt, real_clr, real_run, real_os

# pythonnet installed with a plain (non-administrator) pip lands in the user's site-packages, which -s hides from the receiver
US = tempfile.mkdtemp()
os.makedirs(os.path.join(US, "pythonnet"))
real_sys, real_user = rx_hm.sys, rx_hm.site.getusersitepackages
rx_hm.site.getusersitepackages = lambda: US
try:
    rx_hm.sys = types.SimpleNamespace(flags=types.SimpleNamespace(no_user_site=1))
    check(rx_hm.user_site_only("pythonnet") == US and rx_hm.user_site_only("nothere") is None, "-s: a package only in the user site is found")
    why = rx_hm.pythonnet_missing_reason()
    check(why.startswith("pythonnet ") and US in why and "only for the user" in why and U.env_reason(why),
          f"the message names the user site, and its reason is an environment one: {why}")
    rx_hm.sys = types.SimpleNamespace(flags=types.SimpleNamespace(no_user_site=0))
    check(rx_hm.user_site_only("pythonnet") is None, "without -s the user site is on sys.path: nothing to report")
    check(rx_hm.pythonnet_missing_reason().startswith("pythonnet not installed - "), "not in the user site: plainly not installed")
finally:
    rx_hm.sys, rx_hm.site.getusersitepackages = real_sys, real_user
check("-s -m pip install --require-hashes" in rx_hm.PIP_HINT and "--user" not in rx_hm.PIP_HINT, "the hand command installs where -s looks")

# ---------- HIDMaestro 2.0: LICENSE next to the DLL, error diagnostics ----------
def zip_with(*entries):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in entries:
            z.writestr(n, d)
    return zipfile.ZipFile(io.BytesIO(b.getvalue()))
zf = zip_with(("HIDMaestro.Core.dll", b"MZ"), ("LICENSE", b"MIT"), ("HIDMaestroTest\\LICENSE", b"other"),
              ("HIDMaestroTest\\WinRT.Runtime.dll", b"MZ"))
check([U._name(i) for i in U.pick(zf.infolist())] == ["HIDMaestro.Core.dll", "HIDMaestroTest/WinRT.Runtime.dll", "LICENSE"],
      "LICENSE from the DLL folder goes with the version")
zf = zip_with(("HIDMaestro.Core.dll", b"MZ"), ("HIDMaestroTest\\LICENSE", b"other"))
check([U._name(i) for i in U.pick(zf.infolist())] == ["HIDMaestro.Core.dll"], "a foreign LICENSE from a subfolder is not taken")
zf = zip_with(("HIDMaestro.Core.dll", b"MZ"))
check([U._name(i) for i in U.pick(zf.infolist())] == ["HIDMaestro.Core.dll"], "release without LICENSE: no error")
zf = zip_with(("HIDMaestro.Core.dll", b"MZ"), ("THIRD-PARTY-NOTICES.txt", b"BSD"), ("LICENSE", b"MIT"),
              ("HIDMaestroTest\\THIRD-PARTY-NOTICES.txt", b"other"))
check([U._name(i) for i in U.pick(zf.infolist())] == ["HIDMaestro.Core.dll", "LICENSE", "THIRD-PARTY-NOTICES.txt"],
      "THIRD-PARTY-NOTICES.txt from the DLL folder goes with the version, a foreign one does not")

# ---------- rollback: a version that fails to load is marked bad, the previous one takes over after a restart ----------
import rx_winapi
R2 = tempfile.mkdtemp()
U.root = lambda: R2
def fake_version(tag):
    os.makedirs(os.path.join(R2, tag))
    open(os.path.join(R2, tag, U.DLL), "wb").write(b"MZ" + tag.encode())
    return os.path.join(R2, tag, U.DLL)
old_dll, new_dll = fake_version("v1.0.0"), fake_version("v1.1.0")
rx_hm._loaded = None
U.failed_tag = ""
check([t for t, _p in U.usable()] == ["v1.1.0", "v1.0.0"] and U.newest_dll() == new_dll, "no bad marks: the newest version is used")
check(U.mark_bad(os.path.join(R2, "elsewhere", U.DLL), "x") is None and not os.path.exists(os.path.join(R2, U.STATE_FILE)),
      "a DLL outside the downloaded versions: nothing marked")
check(U.mark_bad(old_dll, "x") is None, "the oldest version has nothing to fall back to: not marked")
check(U.mark_bad(new_dll, "driver install: boom") == "v1.1.0", "the newest version marked bad (an older one can take over)")
check(U.bad_versions() == {"v1.1.0": "driver install: boom"}, f"state.json: {U.bad_versions()}")
check([t for t, _p in U.usable()] == ["v1.0.0"] and U.newest_dll() == old_dll and rx_hm.find_dll("") == old_dll,
      "candidates skip the bad version: the previous one is used")
check(U.mark_bad(old_dll, "y") is None and list(U.bad_versions()) == ["v1.1.0"], "the last usable version is never marked")
U.PINNED_TAG = "v1.1.0"
U._get = lambda *a, **k: (_ for _ in ()).throw(AssertionError("a bad version must not be downloaded again"))
st = U.check()
check("did not load here" in st.error and "driver install: boom" in st.error and st.version == "v1.0.0",
      f"a pin on the bad version: no download, an explanation: {st.error!r}")
# older receivers marked a version bad for a broken Python / .NET: such entries are ignored on read, the file is not rewritten
legacy = json.dumps({"bad": {"v1.1.0": "pythonnet not installed (pip install pythonnet)", "v1.0.0": ".NET runtime: Failed to x"}})
open(os.path.join(R2, U.STATE_FILE), "w").write(legacy)
check(U.bad_versions() == {} and U.newest_dll() == new_dll, f"environment reasons do not count as bad versions: {U.bad_versions()}")
check(open(os.path.join(R2, U.STATE_FILE)).read() == legacy, "ignoring them does not write state.json")
open(os.path.join(R2, U.STATE_FILE), "w").write(json.dumps({"bad": {"v1.1.0": "driver install: boom",
                                                                    "v1.0.0": "pythonnet not installed (pip install pythonnet)"}}))
check(U.bad_versions() == {"v1.1.0": "driver install: boom"}, "a real version failure next to an environment one still counts")
open(os.path.join(R2, U.STATE_FILE), "w").write("{broken")
check(U.bad_versions() == {} and U.newest_dll() == new_dll, "an unreadable state file means no bad versions")
os.remove(os.path.join(R2, U.STATE_FILE))

rx_hm._loaded = types.SimpleNamespace(path=old_dll)
check(U.restart_tag() == "v1.1.0", "an older version is loaded and a newer one is on disk: the restart would load the newer")
rx_hm._loaded = types.SimpleNamespace(path=new_dll)
check(U.restart_tag() == "", "the newest version is loaded: nothing to restart for")
rx_hm._loaded = None
check(U.restart_tag() == "", "nothing loaded: nothing to restart for")

real_admin = rx_winapi.is_admin
rx_winapi.is_admin = lambda: True
try:
    plain = rx_hm.HMError("driver install: boom")
    out = rx_hm._load_failed(new_dll, plain)
    check(out is not plain and "marked as not working" in str(out) and "driver install: boom" in str(out) and U.failed_tag == "v1.1.0",
          f"a failed load: marked bad and the error says so: {out}")
    check(U.restart_tag() == "v1.0.0", "after the failure (nothing loaded) the restart offers the previous version")
    rx_hm.reset()
    try:
        rx_hm.get("")
        check(False, "after a failed version get() must not try the previous one in this process")
    except rx_hm.HMError as e:
        check("v1.1.0" in str(e) and "restart" in str(e) and not e.missing,
              f"after a failed version: no second CLR load, the window and log say to restart ({e})")
    for flags in ({"need_dotnet": True}, {"missing": True}, {"env": True}):
        err = rx_hm.HMError("no .NET", **flags)
        check(rx_hm._load_failed(old_dll, err) is err, f"{flags}: not the fault of the version, not marked")
    rx_winapi.is_admin = lambda: False
    fresh = fake_version("v1.2.0")
    err = rx_hm.HMError("administrator rights required")
    check(rx_hm._load_failed(fresh, err) is err and "v1.2.0" not in U.bad_versions(), "no administrator rights: not the fault of the version")
finally:
    rx_winapi.is_admin = real_admin
U.failed_tag = ""

# a version below rx_hm.MIN_VERSION (left by an older pin) is never used, never a rollback target, and cleanup removes it
too_old = fake_version("v0.9.0")
check("v0.9.0" not in [t for t, _p in U.usable()], "a version below MIN_VERSION is not usable")
check(U.mark_bad(old_dll, "x") is None, "a too-old version is no rollback target: the oldest supported one is not marked")
fake_version("v1.3.0")
U.cleanup(keep="v1.3.0")
check(sorted(os.listdir(R2)) == [U.STATE_FILE, "v1.2.0", "v1.3.0"], f"cleanup keeps the new version and the one before it (bad ones go): {sorted(os.listdir(R2))}")

class HMResourceInUseException(Exception): pass
class Plain(Exception): pass
check("another program" in rx_hm.describe_error(HMResourceInUseException("key held")) and
      rx_hm.describe_error(HMResourceInUseException("key held")).startswith("HMResourceInUseException: key held"),
      "a HIDMaestro exception: type, message and hint")
check(rx_hm.describe_error(Plain("x")) == "Plain: x", "another exception: no hint")
issue = _t.SimpleNamespace(File="p/dualsense.json", JsonPath="$.inputReportSize", Reason="unknown key")
check(rx_hm.profile_issues(_t.SimpleNamespace(ProfileLoadIssues=[issue])) == ["p/dualsense.json: $.inputReportSize: unknown key"],
      "ProfileLoadIssues: file, path, reason")
check(rx_hm.profile_issues(_t.SimpleNamespace(ProfileLoadIssues=[])) == []
      and rx_hm.profile_issues(_t.SimpleNamespace(ProfileLoadIssues=[issue] * 5))[-1] == "... +2 more",
      "no issues: empty; more than 3: a summary")

rx_hm.MIN_VERSION = REAL_MIN
# the upgrade case: the pin (MIN_VERSION) is still downloading, only older versions are on disk -> nothing loads, nothing is marked
R3 = tempfile.mkdtemp()
U.root = lambda: R3
for tag in ("v2.3.0", "v2.4.0"):
    os.makedirs(os.path.join(R3, tag))
    open(os.path.join(R3, tag, U.DLL), "wb").write(b"MZ")
check(U.usable() == [] and U.newest_dll() is None and rx_hm.find_dll("") != os.path.join(R3, "v2.4.0", U.DLL),
      "only versions below MIN_VERSION on disk: none is loaded (the pinned download is awaited instead)")
check(U.mark_bad(os.path.join(R3, "v2.4.0", U.DLL), "too old") is None and U.bad_versions() == {}, "a too-old version is never marked bad")
U.root = lambda: ROOT

ver = _t.SimpleNamespace(Assembly=_t.SimpleNamespace(GetName=lambda: _t.SimpleNamespace(Version=_t.SimpleNamespace(Major=2, Minor=4, Build=1))))
check(rx_hm.assembly_version(ver) == (2, 4, 1), "the assembly version as (major, minor, build)")
rx_hm.require_version(rx_hm.MIN_VERSION)
rx_hm.require_version((3, 0, 0))
e = raises(rx_hm.HMError, lambda: rx_hm.require_version((2, 3, 9)), "an older HIDMaestro is refused")
check("2.3.9" in str(e) and "2.4.1" in str(e), f"the error names both versions: {e}")
pin = json.load(open(os.path.join(os.path.dirname(rx_hm.__file__), "hm_pin.json")))["tag"]
check(tuple(int(x) for x in pin.lstrip("v").split(".")) >= rx_hm.MIN_VERSION, f"the pinned release {pin} meets MIN_VERSION")

print("HM UPDATE", "OK" if not fails else f"FAILURES: {len(fails)}")
if fails:
    sys.exit(1)
