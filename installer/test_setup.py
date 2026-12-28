#!/usr/bin/env python3
"""Cloud test of FloppaBrowserSetup.exe on a GitHub Windows server: install, first start, adblocker, search,
Web Store button, updater, uninstall. Writes screenshots to shots/. Exit code 1 if a required check fails."""
import json
import os
import subprocess
import sys
import time
import urllib.request
import winreg
from pathlib import Path

import websocket
from PIL import ImageGrab

SETUP, VERSION = sys.argv[1], sys.argv[2]
LOCAL = Path(os.environ["LOCALAPPDATA"])
APP = LOCAL / "Floppa Browser" / "Application"
UPD = LOCAL / "FloppaBrowserUpdater"
CHROME = APP / "chrome.exe"
PROFILE = Path(os.environ["RUNNER_TEMP"]) / "profile"
UBOL, CWS = "ddkjiahejlhfcafbddmgiahcphecmpfh", "ocaahdebbfolfmndjeplogmgcagdmblk"
SHOTS = Path("shots")
SHOTS.mkdir(exist_ok=True)
failed = []


def check(name, ok, info="", required=True):
    print(f"{'OK  ' if ok else 'FAIL' if required else 'WARN'} {name}  {info}", flush=True)
    if not ok and required:
        failed.append(name)


def reg(path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def get(path, method="GET"):
    r = urllib.request.Request(f"http://127.0.0.1:9333{path}", method=method)
    return json.load(urllib.request.urlopen(r, timeout=20))


def shot(name):
    ImageGrab.grab().save(SHOTS / f"{name}.png")


class Tab:
    def __init__(self, url):
        t = get("/json/new?" + url, "PUT")
        self.id = t["id"]
        self.ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
        self.n = 0

    def cmd(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                return m.get("result", m)

    def js(self, code):
        r = self.cmd("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value", r)


def start():
    subprocess.Popen([str(CHROME), "--remote-debugging-port=9333", f"--user-data-dir={PROFILE}", "--start-maximized"])
    for _ in range(60):
        try:
            return get("/json/version")
        except OSError:
            time.sleep(1)
    raise SystemExit("browser did not start")


def lighter_profile():
    """the test profile starts with what the setup wrote for a real one (debugging is not possible with the real folder)"""
    real = LOCAL / "Floppa Browser" / "User Data" / "Local State"
    ok = real.exists() and "webui-omnibox-popup@2" in real.read_text(encoding="utf-8")
    check("lighter address bar list is set", ok)
    PROFILE.mkdir(parents=True, exist_ok=True)
    if ok:
        (PROFILE / "Local State").write_text(json.dumps({"browser": {"enabled_labs_experiments": ["webui-omnibox-popup@2"]}}))


def kill():
    subprocess.run(["powershell", "-c", "Get-Process chrome -ea 0 | ? Path -like '*Floppa Browser*' | Stop-Process -Force"])
    time.sleep(3)
    for _ in range(4):
        left = subprocess.run(["powershell", "-c", "Get-CimInstance Win32_Process -Filter \"name='chrome.exe'\" | ? ExecutablePath -like '*Floppa Browser*' | % { \"$($_.ProcessId) parent $($_.ParentProcessId) $($_.CommandLine)\" }"], capture_output=True, text=True).stdout.strip()
        if not left:
            return
        print("still running after closing:", left[:600], flush=True)
        subprocess.run(["powershell", "-c", "Get-Process chrome -ea 0 | ? Path -like '*Floppa Browser*' | Stop-Process -Force"])
        time.sleep(4)


def updater(*args):
    return subprocess.run([str(UPD / "FloppaUpdate.exe"), *args], timeout=600).returncode


# 0. start from the published 1.0.0 with its old icon, pinned to the taskbar folder, to test a real update
old = Path(os.environ["RUNNER_TEMP"]) / "old.exe"
urllib.request.urlretrieve("https://github.com/KianFloppa/floppa-browser/releases/download/v1.0.0/FloppaBrowserSetup.exe", old)
subprocess.run([str(old), "/S"], timeout=600)
desktop = Path(subprocess.run(["powershell", "-c", "[Environment]::GetFolderPath('Desktop')"], capture_output=True, text=True).stdout.strip())
pins = Path(os.environ["APPDATA"]) / "Microsoft/Internet Explorer/Quick Launch/User Pinned/TaskBar"
pins.mkdir(parents=True, exist_ok=True)
import shutil
shutil.copyfile(desktop / "Floppa Browser.lnk", pins / "Floppa Browser.lnk")
subprocess.run(["powershell", "-c", "(New-Object -ComObject Shell.Application).MinimizeAll()"])
time.sleep(4)
shot("0_old_icon")

# 1. install
t = time.time()
rc = subprocess.run([SETUP, "/S"], timeout=600).returncode
check("setup runs silently", rc == 0, f"exit {rc}, {time.time() - t:.0f} s")
check("browser installed", CHROME.exists())
time.sleep(3)
shot("0_new_icon")
subprocess.run(["powershell", "-c", "(New-Object -ComObject Shell.Application).UndoMinimizeAll()"])
for where in (desktop, pins):
    r = subprocess.run(["powershell", "-c", f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{where / 'Floppa Browser.lnk'}'); $s.IconLocation; $s.TargetPath"], capture_output=True, text=True).stdout.split("\n")
    ico = r[0].rsplit(",", 1)[0]
    check(f"new icon in {where.name}", "FloppaBrowserUpdater" in ico and Path(ico).exists() and "chrome.exe" in r[1], str(r))
check("version saved", reg(r"Software\FloppaBrowser", "Version") == VERSION, reg(r"Software\FloppaBrowser", "Version"))
r = subprocess.run(["schtasks", "/Query", "/TN", "Floppa Browser Updates", "/V", "/FO", "LIST"], capture_output=True, text=True)
check("update task exists", r.returncode == 0, r.stderr.strip())
check("not in Google Chrome's key", reg(rf"Software\Google\Chrome\Extensions\{UBOL}", "path") is None)

# 1a. tray icon and its menu
tray_runs = lambda: "--tray" in subprocess.run(["powershell", "-c", "(Get-CimInstance Win32_Process -Filter \"name='FloppaUpdate.exe'\").CommandLine"], capture_output=True, text=True).stdout
check("tray icon runs", tray_runs())
check("tray starts with Windows", "--tray" in (reg(r"Software\Microsoft\Windows\CurrentVersion\Run", "Floppa Browser") or ""))
subprocess.Popen([str(UPD / "FloppaUpdate.exe"), "--tray-menu-test"])
time.sleep(3)
shot("0_tray_menu")
u = subprocess.Popen([str(UPD / "FloppaUpdate.exe")])
time.sleep(5)
shot("0_check_for_updates")
u.kill()

# 1b. import from a made-up Google Chrome profile
G = LOCAL / "Google" / "Chrome" / "User Data"
OURS = LOCAL / "Floppa Browser" / "User Data"
prof = G / "Profile 2"
ext = prof / "Extensions" / ("a" * 32) / "1.0_0"
(ext / "_locales" / "en").mkdir(parents=True)
(G / "Local State").write_text(json.dumps({"profile": {"last_used": "Profile 2"}}))
(G / "Last Version").write_text("159.0.8154.113")
link = {"type": "url", "url": "https://floppamining.com/", "date_added": "0", "id": "7"}
tree = lambda n: {"version": 1, "checksum": "0", "roots": {"bookmark_bar": {"type": "folder", "id": "1", "name": "Bookmarks bar", "date_added": "0", "date_modified": "0", "children": [
    dict(link, name=n), {"type": "folder", "name": n + " folder", "id": "8", "date_added": "0", "date_modified": "0", "children": [dict(link, name=n + " inside")]}]},
    "other": {"type": "folder", "id": "2", "name": "Other", "date_added": "0", "date_modified": "0", "children": []}, "synced": {"type": "folder", "id": "3", "name": "Mobile", "date_added": "0", "date_modified": "0", "children": []}}}
(prof / "Bookmarks").write_text(json.dumps(tree("Mining")))
(prof / "AccountBookmarks").write_text(json.dumps(tree("Account")))
(prof / "Preferences").write_text("{}")
(prof / "Secure Preferences").write_text(json.dumps({"extensions": {"settings": {"a" * 32: {"location": 1, "from_webstore": True, "disable_reasons": [], "path": "a" * 32 + "\\1.0_0"}, UBOL: {"location": 1, "from_webstore": True, "path": "x"}}}}))
(ext / "manifest.json").write_text(json.dumps({"name": "__MSG_n__", "default_locale": "en"}))
(ext / "_locales" / "en" / "messages.json").write_text(json.dumps({"n": {"message": "My extension"}}))
import sqlite3
db = sqlite3.connect(prof / "History"); db.execute("create table t(x)"); db.commit(); db.close()
report = Path(os.environ["RUNNER_TEMP"]) / "import.txt"
os.environ["FLOPPA_IMPORT_TEST"] = str(report)
updater("--first-start")
time.sleep(12)
del os.environ["FLOPPA_IMPORT_TEST"]
text = report.read_text(encoding="utf-8") if report.exists() else ""
check("import report", "4 bookmarks" in text and "History imported" in text and "My extension" in text and UBOL not in text, repr(text))
shot("0_after_import")
kill()
b = json.loads((OURS / "Default" / "Bookmarks").read_text(encoding="utf-8"))["roots"]["bookmark_bar"]["children"]
check("bookmarks arrived in the browser", [x["name"] for x in b] == ["Mining", "Mining folder", "Account", "Account folder"], str([x["name"] for x in b]))
pr = json.loads((OURS / "Default" / "Preferences").read_text(encoding="utf-8"))
check("first-start settings still apply", pr.get("bookmark_bar", {}).get("show_on_all_tabs") is True)
# the dialog itself
d = subprocess.Popen([str(UPD / "FloppaUpdate.exe"), "--import"])
time.sleep(4)
shot("0_import_dialog")
d.kill()
# a 1.0.0 profile loses its green theme
pr["browser"]["theme"] = {"color_scheme2": 2, "user_color2": -16721574, "color_variant2": 1}
pr.setdefault("extensions", {})["theme"] = {"id": "user_color_theme_id"}
(OURS / "Default" / "Preferences").write_text(json.dumps(pr), encoding="utf-8")
updater("--new-look")
pr = json.loads((OURS / "Default" / "Preferences").read_text(encoding="utf-8"))
check("green theme replaced", pr["browser"]["theme"] == {"color_scheme2": 2}, str(pr["browser"]["theme"]))

# 2. first start
lighter_profile()
v = start()
print(v)
time.sleep(25)
shot("1_first_start")
check("is-running sees the browser", updater("--is-running") == 1)
open_now = [(t["type"], t["url"]) for t in get("/json")]
check("no hidden web page for the address bar list", not any("omnibox-popup" in u for _, u in open_now), str(open_now))
check("Gemini in Chrome has no background page", not any("admccjkmockfdflocgggjfgdacdodkdf" in u for _, u in open_now))
LIMITS = "chrome-extension://njbnnmbfeadaaocbkfepnlddknfjiloa/page.html"
page = Tab(LIMITS)
time.sleep(4)
said = page.js("document.getElementById('now').textContent")
check("the limits page measures the browser", isinstance(said, str) and ("MB" in said or "GB" in said), str(said))
page.js("Promise.all([1,2,3].map(n => chrome.tabs.create({url: 'https://example.com/?' + n, active: false}))).then(() => 1)")
time.sleep(6)
page.js("chrome.storage.local.set({all: 1}).then(() => 1)")
time.sleep(6)
slept = page.js("chrome.tabs.query({url: 'https://example.com/*'}).then(t => t.map(x => x.discarded).join())")
check("over the limit, unused tabs go to sleep", slept == "true,true,true", str(slept))
left = page.js("chrome.processes.getProcessInfo([], false).then(async r => { const s = new Set((await chrome.tabs.query({discarded: true})).map(t => t.id)); return Object.values(r).filter(p => p.type === 'renderer' && p.tasks.some(t => s.has(t.tabId))).length })")
check("and their processes are gone", left == 0, str(left))
shot("1_limits")
page.js("chrome.storage.local.set({all: 0}).then(() => chrome.tabs.query({url: 'https://example.com/*'})).then(t => chrome.tabs.remove(t.map(x => x.id))).then(() => 1)")
page.js("chrome.tabs.getCurrent().then(t => setTimeout(() => chrome.tabs.remove(t.id), 200))")
used = subprocess.run(["powershell", "-c", "$p=Get-Process chrome | ? Path -like '*Floppa Browser*'; \"$($p.Count) processes, $([int](($p | Measure-Object PrivateMemorySize64 -Sum).Sum/1MB)) MB private, $([int](($p | Measure-Object WorkingSet64 -Sum).Sum/1MB)) MB in all\""], capture_output=True, text=True).stdout.strip()
print("memory with one new tab:", used, flush=True)
state = {}
for f in ("Preferences", "Secure Preferences"):
    p = PROFILE / "Default" / f
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        for i, e in d.get("extensions", {}).get("settings", {}).items():
            state.setdefault(i, {}).update({k: e.get(k) for k in ("state", "disable_reasons", "location", "path", "ack_external") if k in e})
        print(f, "search:", json.dumps(d.get("default_search_provider_data", {}))[:300])
        print(f, "theme:", d.get("browser", {}).get("theme"), d.get("extensions", {}).get("theme"))
for name, i in (("uBlock Origin Lite", UBOL), ("Web Store helper", CWS)):
    s = state.get(i, {})
    check(f"{name} installed and on", bool(s.get("path")) and not s.get("disable_reasons"), json.dumps(s))

# 3. ads blocked (and normal requests not)
tab = Tab("https://example.com/")
time.sleep(4)
# an image, because uBlock swaps some ad scripts for harmless ones that still "load"
js = "new Promise(r=>{const i=new Image();i.onload=()=>r('loaded');i.onerror=()=>r('blocked');i.src='%s'})"
ad = tab.js(js % "https://www.google-analytics.com/collect?v=1&t=pageview&tid=UA-1-1&cid=1")
ok = tab.js(js % "https://floppabrowser.pages.dev/icon.png")
check("tracker blocked", ad == "blocked", ad)
check("normal image loads", ok == "loaded", ok)

# 4. pages
for name, url in (("2_youtube", "https://www.youtube.com/watch?v=aqz-KE-bpKQ"), ("3_webstore", f"https://chromewebstore.google.com/detail/dark-reader/eimadpbcbfnmbkopoojfekhnkhdbieeh"),
                  ("4_extensions", "chrome://extensions/"), ("5_about", "chrome://settings/help"), ("6_settings_search", "chrome://settings/search")):
    t2 = Tab(url)
    get_ = urllib.request.urlopen(f"http://127.0.0.1:9333/json/activate/{t2.id}", timeout=10).read()
    time.sleep(12)
    shot(name)
    if name == "5_about":
        find = "(()=>{const f=r=>{for(const e of r.querySelectorAll('*')){if(e.id==='ID')return e;if(e.shadowRoot){const x=f(e.shadowRoot);if(x)return x}}};return f(document)})()"
        v = t2.js(find.replace("ID", "floppaVersion") + "?.innerText")
        check("about page shows our version", v == f"Floppa Browser {VERSION}", v)
        t2.js(find.replace("ID", "floppaUpdate") + ".click()")
        time.sleep(6)
        shot("5_about_check")
        titles = subprocess.run(["powershell", "-c", "Get-Process FloppaUpdate | % MainWindowTitle"], capture_output=True, text=True).stdout
        check("about page checks for updates", "Floppa Browser" in titles, repr(titles))
        subprocess.run(["powershell", "-c", "Get-Process FloppaUpdate | ? MainWindowTitle | Stop-Process -Force"])
    if name == "2_youtube":
        t2.js("document.querySelector('video')?.play().catch(()=>0)")
        time.sleep(5)
        v = t2.js("(()=>{const v=document.querySelector('video');return v?v.currentTime+' '+v.readyState+' '+v.videoWidth:null})()")
        check("youtube video plays", bool(v) and not str(v).startswith("0 "), v, required=False)
    if name == "3_webstore":
        pos = t2.js("(()=>{const b=[...document.querySelectorAll('button')].find(b=>/^Add to/.test(b.innerText)&&!b.disabled);if(!b)return null;const r=b.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()")
        check("web store add button is on", isinstance(pos, list), str(pos)[:100])
        if isinstance(pos, list):
            for e in ("mousePressed", "mouseReleased"):
                t2.cmd("Input.dispatchMouseEvent", type=e, x=pos[0], y=pos[1], button="left", clickCount=1)
            time.sleep(10)
            shot("3_webstore_install")
            subprocess.run(["powershell", "-c", "(New-Object -ComObject WScript.Shell).SendKeys('{ESC}')"])

# 5. typing words in the address bar searches
# ("? words" as an argument goes the same way as words in the address bar: to the default search engine)
subprocess.run([str(CHROME), f"--user-data-dir={PROFILE}", "? floppa cat caracal"])
time.sleep(8)
shot("7_search")
urls = [x["url"] for x in get("/json")]
check("address bar searches with DuckDuckGo", any("duckduckgo.com/?q=floppa" in u for u in urls), str(urls)[:400])

# 5b. new tab page
nt = Tab("chrome://newtab/")
urllib.request.urlopen(f"http://127.0.0.1:9333/json/activate/{nt.id}", timeout=10).read()
time.sleep(3)
shot("8_newtab")
info = nt.js("JSON.stringify([getComputedStyle(document.documentElement).backgroundColor, document.querySelector('#q')?.placeholder, document.querySelector('#engine')?.options.length])")
check("new tab page", info == '["rgb(0, 0, 0)","Search DuckDuckGo or type a URL",5]', str(info))
nt.js("document.querySelector('#import').click()")
time.sleep(4)
shot("9_import_link")
subprocess.run(["powershell", "-c", "Get-Process FloppaUpdate | ? MainWindowTitle | Stop-Process -Force"])
nt.js("(()=>{const q=document.querySelector('#q');q.value='floppa test';q.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter'}))})()")
time.sleep(6)
check("new tab search", any("duckduckgo.com/?q=floppa%20test" in x["url"] or "duckduckgo.com/?q=floppa+test" in x["url"] for x in get("/json")))

# 6. updater leaves a running browser alone, then finds nothing to do
fake = Path(os.environ["RUNNER_TEMP"]) / "v.json"
fake.write_text(json.dumps({"version": VERSION, "sha256": "0" * 64, "url": "https://github.com/KianFloppa/floppa-browser/releases/download/x/x.exe"}))
os.environ["FLOPPA_UPDATE_TEST_JSON"] = str(fake)
rc = subprocess.run([SETUP, "/S"], timeout=600).returncode
check("setup refuses while the browser is open", rc == 2, f"exit {rc}")
kill()
check("is-running after closing", updater("--is-running") == 0)
rc = subprocess.run([SETUP, "/S"], timeout=600).returncode
check("setup over an existing install", rc == 0, f"exit {rc}")
updater("--background")
check("updater keeps an installed browser", (UPD / "FloppaUpdate.exe").exists() and reg(r"Software\FloppaBrowser", "Version") == VERSION)

# 6b. manual update with the browser open, for real: "Update now" installs the published version and reopens the browser
del os.environ["FLOPPA_UPDATE_TEST_JSON"]
published = json.load(urllib.request.urlopen(urllib.request.Request(f"https://floppabrowser.pages.dev/version.json?t={time.time()}", headers={"User-Agent": "FloppaBrowserUpdates"}), timeout=30))
live = published["version"]
# With a newer Chromium than the published one, "Update now" would be a downgrade, which the installer refuses.
# No user can get there; the real update to this version is tested after publishing (test-update.yml).
installed = next(APP.glob("*/Installer/setup.exe")).parent.parent.name
older = [int(x) for x in published["chromium"].split(".")] < [int(x) for x in installed.split(".")]
if older:
    print(f"skipped: manual update (published Chromium {published['chromium']} is older than {installed})", flush=True)
    subprocess.Popen([str(CHROME)])
    time.sleep(8)
else:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\FloppaBrowser", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "Version", 0, winreg.REG_SZ, "0.9.0")
    subprocess.Popen([str(CHROME)])
    time.sleep(8)
    u = subprocess.Popen([str(UPD / "FloppaUpdate.exe")])
    time.sleep(5)
    shot("10_update_available")
    import ctypes
    U32 = ctypes.windll.user32
    U32.FindWindowW.restype = ctypes.c_void_p
    box = U32.FindWindowW("#32770", "Floppa Browser")
    check("update window is in front", bool(box) and U32.GetWindowLongW(ctypes.c_void_p(box), -20) & 8 == 8)
    U32.PostMessageW(ctypes.c_void_p(box), 0x400 + 102, ctypes.c_size_t(100), ctypes.c_ssize_t(0))  # click on "Update now"
    time.sleep(1.5)
    shot("11_update_downloading")
    try:
        u.wait(240)
    except subprocess.TimeoutExpired:
        shot("11_update_stuck")
        u.kill()
    time.sleep(6)
    shot("12_after_update")
    check("manual update", reg(r"Software\FloppaBrowser", "Version") == live, f'{reg(r"Software\FloppaBrowser", "Version")}, published {live}')
    check("browser open again after it", updater("--is-running") == 1)
kill()
rc = subprocess.run([SETUP, "/S"], timeout=600).returncode
check("setup over the published version", rc == 0 and reg(r"Software\FloppaBrowser", "Version") == VERSION, f"exit {rc}")
time.sleep(2)
check("tray icon runs after an update", tray_runs())

# 7. uninstall cleans up everything
if "--keep" not in sys.argv:
    s = next(APP.glob("*/Installer/setup.exe"))
    subprocess.run([str(s), "--uninstall", "--force-uninstall"], timeout=300)
    time.sleep(3)
    check("browser removed", not CHROME.exists())
    updater("--background")
    time.sleep(8)
    check("import link removed", reg(r"Software\Classes\floppabrowser-import", "URL Protocol") is None)
    check("tray icon gone", not tray_runs() and reg(r"Software\Microsoft\Windows\CurrentVersion\Run", "Floppa Browser") is None)
    check("updater removed itself", not UPD.exists() and reg(r"Software\FloppaBrowser", "Version") is None)
    check("update task removed", subprocess.run(["schtasks", "/Query", "/TN", "Floppa Browser Updates"], capture_output=True).returncode != 0)

print("FAILED: " + ", ".join(failed) if failed else "ALL REQUIRED CHECKS PASSED")
sys.exit(bool(failed))
