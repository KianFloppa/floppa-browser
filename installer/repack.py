#!/usr/bin/env python3
"""Points a finished build at Floppa Browser's own registry key for bundled extensions (Windows only, cloud).

Chromium on Windows reads bundled extensions from Software\\Google\\Chrome\\Extensions, which is Google Chrome's key.
Builds from 159.0.8154.112 on have this changed in the source (floppa/apply.py). The first build (.58) was made
before that, so the text is changed in its chrome.dll here; both paths have the same length. A build that already
has the new path is passed through unchanged.

repack.py <mini_installer.exe in> <mini_installer.exe out> <work folder>
"""
import ctypes
import shutil
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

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


def replace_resource(exe, t, n, lang, data):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.BeginUpdateResourceW.restype = wintypes.HANDLE
    k.UpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.WORD, ctypes.c_char_p, wintypes.DWORD]
    k.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]
    h = k.BeginUpdateResourceW(str(exe), False)
    if not h or not k.UpdateResourceW(h, t, n, lang, data, len(data)) or not k.EndUpdateResourceW(h, False):
        raise ctypes.WinError(ctypes.get_last_error())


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
    data = dll.read_bytes()
    n_old, n_new = data.count(OLD), data.count(NEW)
    print(f"{dll.relative_to(work)}: old path {n_old}x, new path {n_new}x")
    shutil.copyfile(src, dst)
    if n_old == 0 and n_new == 1:
        print("already built in, nothing to change")
        return
    if n_old != 1 or n_new:
        raise SystemExit("unexpected chrome.dll, not touching it")
    data = bytearray(data.replace(OLD, NEW))
    if data[ACK_OFFSET:ACK_OFFSET + len(ACK_OLD)] != ACK_OLD:
        raise SystemExit("not the chrome.dll of the 159.0.8154.58 build")
    data[ACK_OFFSET:ACK_OFFSET + len(ACK_NEW)] = ACK_NEW
    dll.write_bytes(data)
    top = next((work / "tree").iterdir())
    run(SEVEN, "a", "-t7z", work / "chrome.7z", top.name, "-mx0", cwd=work / "tree")
    # the options Chromium's create_installer_archive.py uses
    run(SEVEN, "a", "-t7z", work / name, work / "chrome.7z", "-mx9", "-m0=BCJ2", "-m1=LZMA:d27:fb128", "-m2=LZMA:d22:fb128:mf=bt2",
        "-m3=LZMA:d22:fb128:mf=bt2", "-mb0:1", "-mb0s1:2", "-mb0s2:3")
    replace_resource(dst, t, name, lang, (work / name).read_bytes())
    print(f"repacked: {src.stat().st_size} -> {dst.stat().st_size} bytes")


main()
