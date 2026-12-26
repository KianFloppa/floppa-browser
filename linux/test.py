#!/usr/bin/env python3
"""Starts the installed Floppa Browser (under xvfb), checks it and takes screenshots. test.py <out folder>"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
browser = subprocess.Popen([*os.environ.get("BROWSER_CMD", "floppa-browser").split(), "--no-sandbox", "--remote-debugging-port=9333", "--window-size=1400,900"])
for _ in range(60):
    time.sleep(1)
    try:
        tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9333/json"))
        break
    except OSError:
        pass
else:
    raise SystemExit("the browser did not start")
time.sleep(8)
tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9333/json"))
ws = websocket.create_connection([t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"], suppress_origin=True, timeout=60)
number = 0


def cmd(method, **params):
    global number
    number += 1
    ws.send(json.dumps({"id": number, "method": method, "params": params}))
    while True:
        r = json.loads(ws.recv())
        if r.get("id") == number:
            return r.get("result")


def js(code):
    return cmd("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)["result"].get("value")


def show(name, url):
    cmd("Page.navigate", url=url)
    time.sleep(5)
    (out / f"{name}.png").write_bytes(base64.b64decode(cmd("Page.captureScreenshot")["data"]))


failed = []


def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failed.append(what)


kinds = [t["url"] for t in tabs]
check(f"the first start opens only our new tab page: {[u for u in kinds if u.startswith('chrome://')]}", not any("first-run" in u or "omnibox-popup" in u for u in kinds))
show("newtab", "chrome://newtab/")
check("new tab page is ours", js("!!document.querySelector('#import') && !!document.querySelector('#engine')"))
show("version", "chrome://version/")
check("version 159.0.8154.112", js("document.body.innerText.includes('159.0.8154.112')"))
check("own profile folder", js("document.body.innerText.includes('/floppa-browser/Default')"))
show("extensions", "chrome://extensions/")
names = js("new Promise(r => chrome.developerPrivate.getExtensionsInfo({}, l => r(l.filter(e => e.state === 'ENABLED').map(e => e.name))))")
check(f"both extensions on: {names}", bool(names) and any("uBlock" in n for n in names) and any("Web Store" in n for n in names))
show("internals", "chrome://extensions-internals/")
built_in = [e["name"] for e in json.loads(js("document.body.innerText")) if e["location"] == "COMPONENT"]
check(f"built-in extensions, only the PDF viewer: {built_in}", len(built_in) == 1 and "PDF" in built_in[0])
show("about", "chrome://settings/help")
show("memory", "chrome://settings/performance")
show("website", "https://duckduckgo.com/?q=floppa")
check("a website loads", js("document.body.innerText.length > 100"))
browser.terminate()
browser.wait(20)
if failed:
    raise SystemExit(f"{len(failed)} checks failed")
