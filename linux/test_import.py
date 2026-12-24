#!/usr/bin/env python3
"""Runs the installed Chrome import on a made-up Chrome folder and checks what arrives."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    config = Path(tmp)
    chrome = config / "google-chrome" / "Default"
    chrome.mkdir(parents=True)
    (chrome / "Preferences").write_text("{}")
    url = {"type": "url", "name": "a", "url": "https://example.com/", "id": "5"}
    roots = {r: {"children": [url] if r == "bookmark_bar" else []} for r in ("bookmark_bar", "other", "synced")}
    (chrome / "Bookmarks").write_text(json.dumps({"version": 1, "checksum": "x", "roots": roots}))
    (chrome / "History").write_bytes(b"SQLite format 3\0history")
    env = dict(os.environ, XDG_CONFIG_HOME=tmp, FLOPPA_IMPORT_TEST="1")
    out = subprocess.run(["/opt/floppa-browser/floppa-import"], env=env, capture_output=True, text=True, check=True).stdout
    print(out)
    ours = config / "floppa-browser" / "Default"
    assert "1 bookmarks imported." in out and "History imported." in out
    assert json.loads((ours / "Bookmarks").read_text())["roots"]["bookmark_bar"]["children"][0]["name"] == "a"
    assert (ours / "History").read_bytes().endswith(b"history")
    print("ok   import from Chrome")
