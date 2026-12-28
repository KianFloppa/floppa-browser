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
import base64
import ctypes
import gzip
import hashlib
import io
import re
import shutil
import struct
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

import pefile
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "floppa/limits"))
import pack  # noqa: E402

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


def square_png(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    return im if im.width == im.height else None


def alike(a, b):
    """same picture, maybe in another size"""
    small = [x.resize((16, 16), Image.LANCZOS).tobytes() for x in (a, b)]
    return sum(abs(p - q) for p, q in zip(*small)) / len(small[0]) < 14


def our_logo(size):
    return ROOT / f"floppa/branding/product_logo_{size}.png"


# the icon a browser build from before 24 December carries (it left a border empty); linux/build.py adds Chromium's own logo,
# which an unchanged upstream build still has
OTHER_LOGOS = [Image.open(ROOT / "floppa/branding/before/product_logo_256.png").convert("RGBA")]


def is_logo(im):
    """the green ring icon of the first builds, or our current one"""
    raw = im.resize((32, 32)).tobytes()
    green = sum(1 for i in range(0, len(raw), 4) if raw[i + 3] > 200 and raw[i + 1] > 180 and raw[i] < 60 and raw[i + 2] < 140)
    return green > 150 or any(alike(im, o) for o in [Image.open(our_logo(256)).convert("RGBA"), *OTHER_LOGOS])


def edit_pak(path, change):
    """change(id, bytes) -> new bytes or None, for every resource of a version 5 .pak file"""
    d = path.read_bytes()
    version, enc, n, aliases = struct.unpack("<IIHH", d[:12])
    if version != 5:
        raise SystemExit(f"{path.name}: unknown version {version}")
    index = [struct.unpack("<HI", d[12 + i * 6:18 + i * 6]) for i in range(n + 1)]
    tail = d[12 + (n + 1) * 6:12 + (n + 1) * 6 + aliases * 4]
    blobs, changed = [], 0
    for i in range(n):
        b = d[index[i][1]:index[i + 1][1]]
        new = change(index[i][0], b)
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


# a planet with its ring as one-color symbol, for the places that show Chromium's
RING = "M1 10a9 3 0 1 0 18 0a9 3 0 1 0-18 0zM2.7 10a7.3 1.5 0 1 1 14.6 0a7.3 1.5 0 1 1-14.6 0z"
SYMBOL = f'<circle cx="10" cy="10" r="5.2"></circle><path fill-rule="evenodd" transform="rotate(-22 10 10)" d="{RING}"></path>'
SYMBOL_SVG = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="#fff">{SYMBOL}</svg>'.encode()
PRODUCT_SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><image width="256" height="256" href="data:image/png;base64,' + base64.b64encode((ROOT / "floppa/branding/product_logo_256.png").read_bytes()) + b'"/></svg>'
ABOUT_OLD = b'<div class="secondary">$i18n{aboutBrowserVersion}</div>'
ABOUT_ROW = re.compile(rb'(<div class="flex cr-padded-text">\s*)' + re.escape(ABOUT_OLD) + rb'(\s*</div>)')


def about(version, button=True):
    """Settings > About: our own version, and a button that starts the update check (updater/)"""
    check = rb"""<cr-button id="floppaUpdate" @click="${()=>{window.location.href='floppabrowser-update:check'}}">Check for updates</cr-button>"""
    return (rb'\1<div id="floppaVersion">Floppa Browser ' + version + rb'</div><div class="secondary">Based on Chromium: $i18n{aboutBrowserVersion}</div>\2'
            + (check if button else b""))


# Settings without the Google leftovers: (text in the settings scripts, what it becomes)
GOOGLE_LEFTOVERS = {
    "translate": (b'<settings-section page-title="$i18n{translatePageTitle}">', b'<settings-section page-title="$i18n{translatePageTitle}" style="display:none">'),
    "wallet": (b'<cr-link-row id="googleWalletButton" ', b'<cr-link-row id="googleWalletButton" style="display:none" '),
    "account": (b'<cr-link-row id="googleAccountButton" ', b'<cr-link-row id="googleAccountButton" style="display:none" '),
    "side panel": (b"this.configurableSidePanels_.map(", b"this.configurableSidePanels_.filter((i=>!/Google/.test(i.label))).map("),
}
# "Gemini in Chrome", an invisible extension built into Chromium (a manifest and one script), goes. In its place: our own
# memory limits (floppa/limits), so they need no download, no question to the user and no build of the browser
def is_gemini(text):
    return b'"name": "Gemini in Chrome"' in text and b'"manifest_version"' in text


# A sleeping tab gives its memory back when its process ends (floppa/limits/core.js). Chromium draws its "crashed" face on
# the tab then, so that picture (found by its pixels) becomes a moon
FACE = "7ac1b04cc21d0aa8c1a9376c8527d234f84238253bd74dcd18b69b46e0d3aaf1"


def is_face(b):
    im = square_png(b)
    return bool(im) and im.width == 16 and hashlib.sha256(im.convert("RGBA").tobytes()).hexdigest() == FACE


def moon(size):
    n = size * 8
    im = Image.new("L", (n, n))
    draw = ImageDraw.Draw(im)
    draw.ellipse((n * .1, n * .1, n * .9, n * .9), 255)
    draw.ellipse((n * .36, -n * .02, n * 1.08, n * .7), 0)
    out = Image.new("RGBA", (size, size), (128, 134, 139, 255))
    out.putalpha(im.resize((size, size), Image.LANCZOS))
    data = io.BytesIO()
    out.save(data, "PNG")
    return data.getvalue()


# names in Settings, per language of the .pak file
RENAMED = {
    "en": {b"You and Google": b"You", b"Google services": b"Search suggestions", b"Related Google services": b"Passwords"},
    "de": {"Ich und Google".encode(): b"Du", "Google-Dienste".encode(): "Suchvorschl\u00e4ge".encode(),
           "Verwandte Google-Dienste".encode(): "Passw\u00f6rter".encode()},
}


def rename_settings(locales):
    for language, names in RENAMED.items():
        found = set()

        def rename(_rid, b):
            if b in names:
                found.add(b)
                return names[b]

        for pak in locales.glob(language + "*.pak"):
            edit_pak(pak, rename)
        print("renamed in Settings,", language, len(found), "of", len(names))
        if language == "en" and b"You and Google" not in found:
            raise SystemExit("the name 'You and Google' was not found")


def look(version_dir, locales="Locales", update_button=True):
    html = (ROOT / "floppa/ntp/new_tab_page_third_party.html").read_bytes()
    script = (ROOT / "floppa/ntp/floppa_ntp.js").read_bytes()
    version = (ROOT / "floppa/VERSION").read_text().strip().encode()
    seen = {"new tab html": 0, "new tab script": 0, "about page": 0, "symbols": 0, "header logo": 0, "product logo": 0, "Gemini": 0, "Limits": 0}
    seen.update(dict.fromkeys(GOOGLE_LEFTOVERS, 0))
    logos, old_blue, faces = set(), [], set()

    def pictures_100(rid, b):
        if is_face(b):
            faces.add(rid)
            return moon(16)
        im = square_png(b)
        if im and is_logo(im):
            logos.add(rid)
            return our_logo(im.width).read_bytes()

    def find_blue(rid, b):
        # for scaled screens ungoogled/Chromium keeps an own set with the blue Chromium logo
        im = square_png(b)
        if im and rid in logos:
            old_blue.append(im)

    def pictures(rid, b):
        im = square_png(b)
        if im and rid in faces:
            return moon(im.width)
        if im and im.width in (16, 24, 32, 48, 64, 128, 256) and (rid in logos or any(alike(im, o) for o in old_blue)):
            return our_logo(im.width).read_bytes()

    def pages(rid, b):
        packed = b[:3] == b"\x1f\x8b\x08"
        text = new = gzip.decompress(b) if packed else b
        if text[:8] == b"\x89PNG\r\n\x1a\n":
            return pictures_100(rid, b)
        if b"<cr-most-visited></cr-most-visited>" in text and b"new_tab_page_third_party.js" in text:
            seen["new tab html"] += 1
            new = html
        elif b'querySelector("cr-most-visited")' in text and b"callbackRouter.setTheme" in text:
            seen["new tab script"] += 1
            new = text + b"\n" + script
        elif is_gemini(text):
            seen["Gemini"] = rid
            new = pack.manifest()
        elif seen["Gemini"] and rid == seen["Gemini"] + 1:
            if b"allowedUrlPatterns" not in text:  # not its address: ungoogled-chromium changes those
                raise SystemExit("the script of Gemini in Chrome was not found")
            seen["Limits"] += 1
            new = pack.script()
        else:
            if ABOUT_OLD in text:
                new, n = ABOUT_ROW.subn(about(version, update_button), new)
                seen["about page"] += n
            for name, (old, ours) in GOOGLE_LEFTOVERS.items():
                if old in new:
                    seen[name] += new.count(old)
                    new = new.replace(old, ours)
            if b'<g id="chrome-product"' in new:
                new, n = re.subn(rb'<g id="chrome-product"[^>]*>.*?</g>', b'<g id="chrome-product">' + SYMBOL.encode() + b"</g>", new, flags=re.S)
                seen["symbols"] += n
            if text[:5] == b"<svg " and b"M5.225 10.265A6.996" in text:  # chrome_logo_dark.svg
                seen["header logo"] += 1
                new = SYMBOL_SVG
            elif text[:5] == b"<svg " and b"M128 191.995c35.346" in text:  # product_logo.svg
                seen["product logo"] += 1
                new = PRODUCT_SVG
        if new == text:
            return None
        return gzip.compress(new, 9, mtime=0) if packed else new

    print("chrome_100_percent.pak:", edit_pak(version_dir / "chrome_100_percent.pak", pictures_100))
    edit_pak(version_dir / "chrome_200_percent.pak", find_blue)
    print("chrome_200_percent.pak:", edit_pak(version_dir / "chrome_200_percent.pak", pictures))
    edit_pak(version_dir / "chrome_100_percent.pak", pictures)
    print("resources.pak:", edit_pak(version_dir / "resources.pak", pages), seen)
    if len(faces) != 1:
        raise SystemExit(f"the picture of a crashed tab was not found: {faces}")
    if not old_blue or not all(seen.values()) or any(seen[k] != 1 for k in ("new tab html", "new tab script", "about page", "Limits")):
        raise SystemExit(f"a place to change was not found: {seen}, logos for scaled screens {len(old_blue)}")
    rename_settings(version_dir / locales)
    names = sum(edit_pak(p, product_name) for p in (version_dir / locales).glob("*.pak"))
    print("messages that said Chromium:", names)
    for logo in version_dir.rglob("*Logo.png"):
        ours = ROOT / "floppa/branding" / logo.name
        if ours.exists():
            shutil.copyfile(ours, logo)
            print("tile:", logo.name)


CHROMIUM = re.compile(rb"(?<![\w./-])Chromium(?![\w-]|\.\w| Authors| OS|OS)")


def product_name(_rid, b):
    """"Chromium didn't shut down correctly" and the like. Texts about the Chromium project keep its name."""
    if b"Chromium" not in b or any(x in b for x in (b">Chromium<", b"Authors", b"project", b"open source", b"developers")):
        return None
    new = CHROMIUM.sub(b"Floppa Browser", b)
    return new if new != b else None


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


if __name__ == "__main__":
    main()
