#!/usr/bin/env python3
"""Floppa Browser for Linux: puts the Floppa layer on ungoogled-chromium's ready-made Linux build (no compiling).

build.py <unpacked ungoogled-chromium folder> <package root> <folder with the two .crx files>

Looks (new tab page, icons, names, About page) are the same code as on Windows (installer/repack.py).
What Windows changes in the source code is done by the launcher (linux/floppa-browser) here.
"""
import base64
import io
import json
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installer"))
import repack  # noqa: E402

APP = "opt/floppa-browser"
# *.pak.info: lists for Chromium's own developers (which source file each text came from), never read by the browser
# (chrome_crashpad_handler has to stay: without it the browser does not start on some systems)
# *_FEMININE and so on: 246 files that only say "nothing here" (18 bytes each)
LEFT_OUT = ("chromedriver", "chrome-wrapper", "*.pak.info", "*_FEMININE.pak", "*_MASCULINE.pak", "*_NEUTER.pak")


def crx_key(b):
    """the public key whose hash is the extension's id, so the unpacked copy keeps the Web Store id"""
    size = struct.unpack("<I", b[8:12])[0]
    head = b[12:12 + size]

    def varint(i):
        r = s = 0
        while True:
            c = head[i]
            i += 1
            r |= (c & 127) << s
            s += 7
            if c < 128:
                return r, i

    def fields(data_start, data_end):
        i = data_start
        while i < data_end:
            tag, i = varint(i)
            n, i = varint(i)
            yield tag >> 3, i, n
            i += n

    import hashlib
    cid = None
    keys = []
    for num, i, n in fields(0, len(head)):
        if num == 10000:
            cid = head[i + 2:i + 18]
        elif num in (2, 3):
            keys += [head[j:j + m] for f, j, m in fields(i, i + n) if f == 1]
    for key in keys:
        if hashlib.sha256(key).digest()[:16] == cid:
            return base64.b64encode(key).decode()
    raise SystemExit("no key that matches the extension id")


def unpack_extension(crx, dest):
    data = crx.read_bytes()
    size = struct.unpack("<I", data[8:12])[0]
    with zipfile.ZipFile(io.BytesIO(data[12 + size:])) as z:
        # Chromium refuses to load a folder that holds the store's _metadata
        z.extractall(dest, [n for n in z.namelist() if not n.startswith("_metadata/")])
    manifest = dest / "manifest.json"
    m = json.loads(manifest.read_text(encoding="utf-8-sig"))
    m["key"] = crx_key(data)
    manifest.write_text(json.dumps(m, indent=1), encoding="utf-8")


def leftover_logos(app, reference):
    """the About page and a few other places use drawings of Chromium's logo that differ a bit more from the 48 px one"""
    Image = repack.Image

    def small(im):
        return im.resize((16, 16), Image.LANCZOS).tobytes()
    ref = small(reference)

    def change(_rid, b):
        im = repack.square_png(b)
        if not im or im.width not in (16, 24, 32, 48, 64, 128, 256):
            return None
        s = small(im)
        if sum(abs(p - q) for p, q in zip(s, ref)) / len(s) >= 36:
            return None
        return repack.our_logo(im.width).read_bytes()
    for name in ("chrome_100_percent.pak", "chrome_200_percent.pak", "resources.pak"):
        print("leftover logos in", name, repack.edit_pak(app / name, change))


def install(src, dest, mode=0o644):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    dest.chmod(mode)


def strip_programs(app):
    """takes the debugging data out of the programs and libraries: names for developers, not needed to run"""
    for file in sorted(app.rglob("*")):
        if file.is_file() and not file.is_symlink():
            with file.open("rb") as handle:
                if handle.read(4) != b"\x7fELF":
                    continue
            before = file.stat().st_size
            subprocess.run(["strip", "--strip-unneeded", str(file)], check=True)
            print(f"stripped {file.name}: {before >> 20} MB -> {file.stat().st_size >> 20} MB")


def main():
    src, root, crx = map(Path, sys.argv[1:4])
    app = root / APP
    shutil.copytree(src, app, ignore=shutil.ignore_patterns(*LEFT_OUT))
    repack.OTHER_LOGOS.append(repack.Image.open(src / "product_logo_48.png").convert("RGBA"))
    repack.look(app, locales="locales", update_button=True)
    leftover_logos(app, repack.OTHER_LOGOS[-1])
    strip_programs(app)

    here = ROOT / "linux"
    install(here / "floppa-browser", root / "usr/bin/floppa-browser", 0o755)
    install(here / "floppa-update", app / "floppa-update", 0o755)
    install(ROOT / "floppa/VERSION", app / "floppa-version")
    install(here / "import/target/release/floppa-import", app / "floppa-import", 0o755)
    for name in ("floppa-browser.desktop", "floppa-browser-import.desktop", "floppa-browser-update.desktop"):
        install(here / name, root / "usr/share/applications" / name)
    install(ROOT / "installer/initial_preferences", app / "initial_preferences")
    brand = ROOT / "floppa/branding"
    for size in (16, 24, 32, 48, 64, 128, 256):
        install(brand / f"product_logo_{size}.png", root / f"usr/share/icons/hicolor/{size}x{size}/apps/floppa-browser.png")
    install(brand / "product_logo_48.png", app / "product_logo_48.png")
    install(ROOT / "LICENSE", root / "usr/share/licenses/floppa-browser/LICENSE")
    install(ROOT / "installer/THIRD_PARTY.txt", root / "usr/share/licenses/floppa-browser/THIRD_PARTY.txt")
    for key, file in (("ubol", "ublock-origin-lite.crx"), ("cws", "chromium-web-store.crx")):
        unpack_extension(crx / file, app / "extensions" / key)


if __name__ == "__main__":
    main()
