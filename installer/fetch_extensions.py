#!/usr/bin/env python3
"""Downloads the two bundled extensions unmodified from their official places and checks their ids.
The id of a .crx3 is part of its signed header, so a wrong file is noticed. fetch_extensions.py <stage folder>"""
import io
import json
import struct
import sys
import urllib.request
import zipfile
from pathlib import Path

UBOL = "ddkjiahejlhfcafbddmgiahcphecmpfh"
CWS = "ocaahdebbfolfmndjeplogmgcagdmblk"
SOURCES = {
    "ubol": (UBOL, "ublock-origin-lite.crx", "https://clients2.google.com/service/update2/crx?response=redirect&prodversion=159.0.0.0&acceptformat=crx3&x=id%3D" + UBOL + "%26uc"),
    "cws": (CWS, "chromium-web-store.crx", "https://raw.githubusercontent.com/NeverDecaf/chromium-web-store/master/Chromium%20Web%20Store.crx"),
}


def read(b):
    """(extension id, version) of a crx3 file"""
    if b[:4] != b"Cr24" or struct.unpack("<I", b[4:8])[0] != 3:
        raise SystemExit("not a crx3 file")
    size = struct.unpack("<I", b[8:12])[0]
    head, i, cid = b[12:12 + size], 0, None

    def varint(i):
        r = s = 0
        while True:
            c = head[i]
            i += 1
            r |= (c & 127) << s
            s += 7
            if c < 128:
                return r, i
    while i < len(head):
        tag, i = varint(i)
        n, i = varint(i)
        if tag >> 3 == 10000:
            cid = head[i + 2:i + 18]
        i += n
    m = json.loads(zipfile.ZipFile(io.BytesIO(b[12 + size:])).read("manifest.json"))
    return "".join(chr(97 + int(c, 16)) for c in cid.hex()), m["version"]


stage, versions = Path(sys.argv[1]), {}
for key, (want, name, url) in SOURCES.items():
    data = urllib.request.urlopen(url, timeout=120).read()
    got, version = read(data)
    if got != want:
        raise SystemExit(f"{name}: id {got}, expected {want}")
    (stage / name).write_bytes(data)
    versions[key] = version
    print(name, version, len(data))
(stage / "extensions.json").write_text(json.dumps(versions))
