#!/usr/bin/env python3
"""Turns a finished Chromium build into the Floppa Browser that ships (Windows only, cloud).

None of this needs the 30-hour source build, so looks can change in minutes:
  - new tab page (floppa/ntp/) in resources.pak
  - icon (floppa/branding/) in chrome.exe and the .pak files
  - ungoogled-chromium's welcome page is not opened on the first start (still at chrome://ungoogled-first-run)
  - bundled extensions: Chromium on Windows reads them from Software\\Google\\Chrome\\Extensions, which is Google
    Chrome's key. Builds from 159.0.8154.112 on have this changed in the source (floppa/apply.py). The first build (.58)
    was made before that, so it is changed in its chrome.dll here.

repack.py <mini_installer.exe in> <mini_installer.exe out> <work folder>
"""
import ctypes
import gzip
import io
import shutil
import struct
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

import pefile
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent

OLD = "Software\\Google\\Chrome\\Extensions\0".encode("utf-16-le")
NEW = "Software\\FloppaBrowser\\Extensions\0".encode("utf-16-le")
assert len(OLD) == len(NEW)
# Chromium switches bundled extensions off until the user allows them. In the source (floppa/apply.py) our own two are
# excepted by id. For the .58 build the same check goes into its "did the user allow this extension" function
# (ExtensionPrefs::IsExternalExtensionAcknowledged): true for ids that start like our two, false for all others.
ACK_OFFSET = 0x8E07BE0
ACK_OLD = bytes.fromhex("564883ec40488b0554aa15094831e04889442438488d742437c60600488d053d2ec5074c8d442420498900")
ACK_NEW = (b"\x48\x8b\x02"                       # mov rax, [rdx]        the id's text
           b"\x48\xb9" b"ddkjiahe"               # mov rcx, "ddkjiahe"   uBlock Origin Lite
           b"\x48\x39\x08" b"\x74\x11"          # cmp [rax], rcx; je yes
           b"\x48\xb9" b"ocaahdeb"               # mov rcx, "ocaahdeb"   Chromium Web Store
           b"\x48\x39\x08" b"\x0f\x94\xc0" b"\xc3"  # cmp [rax], rcx; sete al; ret
           b"\xb0\x01\xc3")                      # yes: mov al, 1; ret
SEVEN = r"C:\Program Files\7-Zip\7z.exe"


def run(*a, **k):
    subprocess.run([str(x) for x in a], check=True, stdout=subprocess.DEVNULL, **k)


def resources(path):
    """[(type, name, language)] of the string-named resources"""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.LoadLibraryExW.restype = wintypes.HMODULE
    k.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
    mod = k.LoadLibraryExW(str(path), None, 0x22)
    if not mod:
        raise ctypes.WinError(ctypes.get_last_error())
    NP = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p)
    LP = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p)
    k.EnumResourceNamesW.argtypes = [wintypes.HMODULE, wintypes.LPCWSTR, NP, ctypes.c_void_p]
    k.EnumResourceLanguagesW.argtypes = [wintypes.HMODULE, wintypes.LPCWSTR, wintypes.LPCWSTR, LP, ctypes.c_void_p]
    out = []
    for t in ("B7", "BL", "BN"):
        names = []

        @NP
        def on_name(_m, _t, n, _p):
            if n and n > 0xFFFF:
                names.append(ctypes.wstring_at(n))
            return True
        k.EnumResourceNamesW(mod, t, on_name, None)
        for n in names:
            @LP
            def on_lang(_m, _t, _n, lang, _p):
                out.append((t, n, lang))
                return True
            k.EnumResourceLanguagesW(mod, t, n, on_lang, None)
    k.FreeLibrary.argtypes = [wintypes.HMODULE]
    k.FreeLibrary(mod)
    return out


def replace_resources(exe, items):
    """items: [(type, name, language, bytes)]; type and name are a string or a number"""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    V = ctypes.c_void_p
    k.BeginUpdateResourceW.restype = wintypes.HANDLE
    k.UpdateResourceW.argtypes = [wintypes.HANDLE, V, V, wintypes.WORD, ctypes.c_char_p, wintypes.DWORD]
    k.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]
    keep = []

    def ref(x):
        if isinstance(x, int):
            return V(x)
        keep.append(ctypes.create_unicode_buffer(x))
        return ctypes.cast(keep[-1], V)
    h = k.BeginUpdateResourceW(str(exe), False)
    ok = bool(h) and all(k.UpdateResourceW(h, ref(t), ref(n), lang, data, len(data)) for t, n, lang, data in items)
    if not ok or not k.EndUpdateResourceW(h, False):
        raise ctypes.WinError(ctypes.get_last_error())


def app_icon(exe, name):
    """the main icon group of chrome.exe or chrome.dll (windows, taskbar) gets the images of floppa/branding/chromium.ico"""
    ico = (ROOT / "floppa/branding/chromium.ico").read_bytes()
    n = struct.unpack("<H", ico[4:6])[0]
    images = []
    for i in range(n):
        head, size, off = ico[6 + i * 16:6 + i * 16 + 8], *struct.unpack("<II", ico[6 + i * 16 + 8:6 + i * 16 + 16])
        images.append((head, ico[off:off + size]))
    pe = pefile.PE(str(exe), fast_load=True)
    pe.parse_data_directories([pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
    groups = next(t for t in pe.DIRECTORY_ENTRY_RESOURCE.entries if t.id == 14).directory.entries
    main_group = next(g for g in groups if name in (g.id, str(g.name))).directory.entries[0]
    lang, d = main_group.id, main_group.data.struct
    old = pe.get_data(d.OffsetToData, d.Size)
    ids = [struct.unpack("<H", old[6 + i * 14 + 12:6 + i * 14 + 14])[0] for i in range(struct.unpack("<H", old[4:6])[0])]
    pe.close()
    if len(ids) != n:
        raise SystemExit(f"{exe.name} has {len(ids)} main icon sizes, ours {n}")
    group = struct.pack("<HHH", 0, 1, n) + b"".join(h + struct.pack("<IH", len(b), i) for (h, b), i in zip(images, ids))
    replace_resources(exe, [(14, name, lang, group)] + [(3, i, lang, b) for (_, b), i in zip(images, ids)])
    print(f"icon: {exe.name}, {n} sizes")


def is_old_logo(data):
    """the green ring icon of the first builds"""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    raw = im.resize((32, 32)).tobytes()
    green = sum(1 for i in range(0, len(raw), 4) if raw[i + 3] > 200 and raw[i + 1] > 180 and raw[i] < 60 and raw[i + 2] < 140)
    return im.width if im.width == im.height and green > 150 else None


def edit_pak(path, change):
    """change(bytes) -> new bytes or None, for every resource of a version 5 .pak file"""
    d = path.read_bytes()
    version, enc, n, aliases = struct.unpack("<IIHH", d[:12])
    if version != 5:
        raise SystemExit(f"{path.name}: unknown version {version}")
    index = [struct.unpack("<HI", d[12 + i * 6:18 + i * 6]) for i in range(n + 1)]
    tail = d[12 + (n + 1) * 6:12 + (n + 1) * 6 + aliases * 4]
    blobs, changed = [], 0
    for i in range(n):
        b = d[index[i][1]:index[i + 1][1]]
        new = change(b)
        changed += new is not None
        blobs.append(b if new is None else new)
    pos = 12 + (n + 1) * 6 + len(tail)
    out = [struct.pack("<IIHH", version, enc, n, aliases)]
    for i, b in enumerate(blobs):
        out.append(struct.pack("<HI", index[i][0], pos))
        pos += len(b)
    out.append(struct.pack("<HI", index[n][0], pos))
    path.write_bytes(b"".join(out) + tail + b"".join(blobs))
    return changed


def look(version_dir):
    html = (ROOT / "floppa/ntp/new_tab_page_third_party.html").read_bytes()
    script = (ROOT / "floppa/ntp/floppa_ntp.js").read_bytes()
    seen = {"html": 0, "js": 0}

    def change(b):
        size = is_old_logo(b)
        if size:
            return (ROOT / f"floppa/branding/product_logo_{size}.png").read_bytes()
        if b[:3] == b"\x1f\x8b\x08" and len(b) < 4000:
            text = gzip.decompress(b)
            if b"<cr-most-visited></cr-most-visited>" in text and b"new_tab_page_third_party.js" in text:
                seen["html"] += 1
                return gzip.compress(html, 9, mtime=0)
            if b'querySelector("cr-most-visited")' in text and b"callbackRouter.setTheme" in text:
                seen["js"] += 1
                return gzip.compress(text + b"\n" + script, 9, mtime=0)
        return None
    for name in ("resources.pak", "chrome_100_percent.pak", "chrome_200_percent.pak"):
        print(f"{name}: {edit_pak(version_dir / name, change)} changed")
    if seen != {"html": 1, "js": 1}:
        raise SystemExit(f"new tab page not found once: {seen}")
    for logo in version_dir.rglob("*Logo.png"):
        ours = ROOT / "floppa/branding" / logo.name
        if ours.exists():
            shutil.copyfile(ours, logo)
            print("tile:", logo.name)


FIRST_RUN = b"\0chrome://ungoogled-first-run\0"
NEW_TAB = b"\0" + b"chrome://newtab/".ljust(len(FIRST_RUN) - 2) + b"\0"  # spaces at the end of an address are ignored


def main():
    src, dst, work = map(Path, sys.argv[1:4])
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    res = resources(src)
    print("resources:", res)
    t, name, lang = next(r for r in res if r[0] == "B7" and r[1].lower().startswith("chrome"))
    run(SEVEN, "x", "-y", f"-o{work / 'res'}", "-tPE", src)
    packed = next(p for p in (work / "res").rglob("*") if p.is_file() and p.name.lower().startswith("chrome"))
    run(SEVEN, "x", "-y", f"-o{work / 'inner'}", packed)
    inner = next((work / "inner").glob("chrome*"))
    run(SEVEN, "x", "-y", f"-o{work / 'tree'}", inner)
    dll = next((work / "tree").rglob("chrome.dll"))
    data = bytearray(dll.read_bytes())
    n_old, n_new, n_first = data.count(OLD), data.count(NEW), data.count(FIRST_RUN)
    print(f"{dll.relative_to(work)}: old extension key {n_old}x, new {n_new}x, welcome page {n_first}x")
    if (n_old, n_new) == (1, 0):
        if data[ACK_OFFSET:ACK_OFFSET + len(ACK_OLD)] != ACK_OLD:
            raise SystemExit("not the chrome.dll of the 159.0.8154.58 build")
        data = data.replace(OLD, NEW)
        data[ACK_OFFSET:ACK_OFFSET + len(ACK_NEW)] = ACK_NEW
    elif (n_old, n_new) != (0, 1):
        raise SystemExit("unexpected chrome.dll, not touching it")
    if n_first != 1:
        raise SystemExit("welcome page address not found once")
    dll.write_bytes(data.replace(FIRST_RUN, NEW_TAB))
    look(dll.parent)
    app_icon(next((work / "tree").rglob("chrome.exe")), "IDR_MAINFRAME")
    app_icon(dll, 101)
    top = next((work / "tree").iterdir())
    run(SEVEN, "a", "-t7z", work / "chrome.7z", top.name, "-mx0", cwd=work / "tree")
    # the options Chromium's create_installer_archive.py uses
    run(SEVEN, "a", "-t7z", work / name, work / "chrome.7z", "-mx9", "-m0=BCJ2", "-m1=LZMA:d27:fb128", "-m2=LZMA:d22:fb128:mf=bt2",
        "-m3=LZMA:d22:fb128:mf=bt2", "-mb0:1", "-mb0s1:2", "-mb0s2:3")
    shutil.copyfile(src, dst)
    replace_resources(dst, [(t, name, lang, (work / name).read_bytes())])
    print(f"repacked: {src.stat().st_size} -> {dst.stat().st_size} bytes")


main()
