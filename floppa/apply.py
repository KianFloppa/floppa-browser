#!/usr/bin/env python3
"""Floppa layer: turns the ungoogled-chromium source tree into Floppa Browser.

build.py calls apply(source_tree) once, right after the ungoogled-chromium patches and domain substitution.
Every change checks that the text it replaces is really there, so a Chromium update that moves something makes
the build stop with a clear message instead of silently building a half-branded browser.

Changes (checked against Chromium 159.0.8154.58):
  1. chrome/app/theme/chromium/BRANDING: product and company names (exe version info, installer)
  2. chrome/install_static/chromium_install_modes.h: install folder and user data folder "Floppa Browser"
     (so it never shares a folder or profile with another Chromium), app name/id
  3. chrome/app/chromium_strings.grd and settings_chromium_strings.grdp: "Chromium" in user-visible texts
     becomes "Floppa Browser"
     ("Chromium Authors", "Chromium project", "Chromium OS" and URLs stay as they are)
  4. icons from floppa/branding/ over Chromium's
  5. extension installs: ungoogled-chromium's "--extension-mime-request-handling=always-prompt-for-install" becomes
     the default (chrome/browser/extensions/extension_management.cc, code added by ungoogled's
     add-flag-to-configure-extension-downloading.patch). Extensions from the Chrome Web Store or a .crx file then
     install with Chromium's normal install prompt instead of being blocked. chrome://flags can still switch it to
     "Download as regular file".
  6. Memory Saver on by default (components/performance_manager/user_tuning/prefs.cc). Background tab freezing is
     already on by default in Chromium 159 (kTabFreezingEnabled = true), so it needs no change.
  7. bundled extensions: Chromium on Windows reads them from Google Chrome's own registry key. Floppa Browser reads
     Software\\FloppaBrowser\\Extensions instead, so its adblocker never lands in Google Chrome and the other way round.
  8. the two bundled extensions are switched on from the start, by id. Any other extension that a program adds
     through the registry still starts off and asks first.
"""
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "Floppa Browser"
COMPANY = "KianFloppa"


def _replace(path: Path, old: str, new: str, count: int = 1):
    text = path.read_text(encoding="utf-8")
    found = text.count(old)
    if found < count:
        raise SystemExit(f"Floppa layer: expected {count}x {old!r} in {path}, found {found}. Chromium changed: update floppa/apply.py")
    path.write_text(text.replace(old, new), encoding="utf-8")


def branding(src: Path):
    p = src / "chrome/app/theme/chromium/BRANDING"
    values = {
        "COMPANY_FULLNAME": COMPANY,
        "COMPANY_SHORTNAME": COMPANY,
        "PRODUCT_FULLNAME": NAME,
        "PRODUCT_SHORTNAME": NAME,
        "PRODUCT_INSTALLER_FULLNAME": f"{NAME} Installer",
        "PRODUCT_INSTALLER_SHORTNAME": f"{NAME} Installer",
        "COPYRIGHT": "Copyright @LASTCHANGE_YEAR@ The Chromium Authors. Floppa Browser by KianFloppa.",
    }
    lines = p.read_text(encoding="utf-8").splitlines()
    seen = set()
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0]
        if key in values:
            lines[i] = f"{key}={values[key]}"
            seen.add(key)
    missing = set(values) - seen
    if missing:
        raise SystemExit(f"Floppa layer: BRANDING has no {sorted(missing)}")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")


def install_modes(src: Path):
    p = src / "chrome/install_static/chromium_install_modes.h"
    _replace(p, 'kProductPathName[] = L"Chromium";', f'kProductPathName[] = L"{NAME}";')
    _replace(p, '.base_app_name = L"Chromium",', f'.base_app_name = L"{NAME}",')
    _replace(p, '.base_app_id = L"Chromium",', '.base_app_id = L"FloppaBrowser",')


# "Chromium" as a word, but not in names that must stay (authors, project, OS) or inside URLs/ids
_WORD = re.compile(r"(?<![\w./-])Chromium(?![\w-]|\.\w| Authors| authors| project| open source| OS|OS)")


# the product-name strings file and the parts it pulls in (<part file="..."/>)
STRING_FILES = ["chrome/app/chromium_strings.grd", "chrome/app/settings_chromium_strings.grdp"]


def strings(src: Path):
    total = 0
    for rel in STRING_FILES:
        p = src / rel
        if not p.exists():
            raise SystemExit(f"Floppa layer: {rel} not found. Chromium changed: update floppa/apply.py")
        total += _strings_file(p)
    if total < 100:
        raise SystemExit(f"Floppa layer: only {total} product names found, expected hundreds")
    return total


def _strings_file(p: Path):
    text = p.read_text(encoding="utf-8")
    out, n, pos = [], 0, 0
    # only touch the text between <message ...> and </message>, never attributes like desc="..."
    for m in re.finditer(r"(<message\b[^>]*>)(.*?)(</message>)", text, re.S):
        out.append(text[pos:m.start(2)])
        body, k = _WORD.subn(NAME, m.group(2))
        n += k
        out.append(body)
        pos = m.end(2)
    out.append(text[pos:])
    p.write_text("".join(out), encoding="utf-8")
    return n


ICONS = {
    "chromium.ico": ["chrome/app/theme/chromium/win/chromium.ico"],
    "Logo.png": ["chrome/app/theme/chromium/win/tiles/Logo.png"],
    "SmallLogo.png": ["chrome/app/theme/chromium/win/tiles/SmallLogo.png"],
    "product_logo_16.png": ["chrome/app/theme/chromium/product_logo_16.png", "chrome/app/theme/default_100_percent/chromium/product_logo_16.png"],
    "product_logo_24.png": ["chrome/app/theme/chromium/product_logo_24.png"],
    "product_logo_32.png": ["chrome/app/theme/default_100_percent/chromium/product_logo_32.png"],
    "product_logo_48.png": ["chrome/app/theme/chromium/product_logo_48.png"],
    "product_logo_64.png": ["chrome/app/theme/chromium/product_logo_64.png"],
    "product_logo_128.png": ["chrome/app/theme/chromium/product_logo_128.png"],
    "product_logo_256.png": ["chrome/app/theme/chromium/product_logo_256.png"],
    "product_logo_22_mono.png": ["chrome/app/theme/chromium/product_logo_22_mono.png"],
    "product_logo_name_22.png": ["chrome/app/theme/default_100_percent/chromium/product_logo_name_22.png"],
    "product_logo_name_22_white.png": ["chrome/app/theme/default_100_percent/chromium/product_logo_name_22_white.png"],
}


def icons(src: Path):
    n = 0
    for name, targets in ICONS.items():
        for t in targets:
            dst = src / t
            if not dst.exists():
                raise SystemExit(f"Floppa layer: {t} not found. Chromium changed: update floppa/apply.py")
            shutil.copyfile(HERE / "branding" / name, dst)
            n += 1
    return n


OLD_EXT = """  if (command_line.HasSwitch("extension-mime-request-handling") &&
      command_line.GetSwitchValueASCII("extension-mime-request-handling") ==
      "always-prompt-for-install") {
    return true;
  }"""
NEW_EXT = """  // Floppa Browser: prompt for install unless the user picked another option in chrome://flags
  if (!command_line.HasSwitch("extension-mime-request-handling") ||
      command_line.GetSwitchValueASCII("extension-mime-request-handling") ==
      "always-prompt-for-install") {
    return true;
  }"""


def extension_installs(src: Path):
    _replace(src / "chrome/browser/extensions/extension_management.cc", OLD_EXT, NEW_EXT)


OLD_MS = """  registry->RegisterIntegerPref(
      kMemorySaverModeState, static_cast<int>(MemorySaverModeState::kDisabled));"""
NEW_MS = """  // Floppa Browser: Memory Saver on by default (inactive tabs free their memory, good while gaming)
  registry->RegisterIntegerPref(
      kMemorySaverModeState, static_cast<int>(MemorySaverModeState::kEnabled));"""


def memory_saver(src: Path):
    _replace(src / "components/performance_manager/user_tuning/prefs.cc", OLD_MS, NEW_MS)


OLD_REG = 'kRegistryExtensions[] = L"Software\\\\Google\\\\Chrome\\\\Extensions";'
NEW_REG = 'kRegistryExtensions[] = L"Software\\\\FloppaBrowser\\\\Extensions";'


def extension_registry(src: Path):
    _replace(src / "chrome/browser/extensions/external_registry_loader_win.cc", OLD_REG, NEW_REG)


OLD_ACK = "  if (info.mark_acknowledged) {\n    ExternalInstallManager::Get(context_)"
NEW_ACK = """  // Floppa Browser: its own two bundled extensions (uBlock Origin Lite, Chromium Web Store) are on from the start
  if (info.mark_acknowledged ||
      info.extension_id == "ddkjiahejlhfcafbddmgiahcphecmpfh" ||
      info.extension_id == "ocaahdebbfolfmndjeplogmgcagdmblk") {
    ExternalInstallManager::Get(context_)"""


def bundled_extensions_on(src: Path):
    _replace(src / "chrome/browser/extensions/external_provider_manager.cc", OLD_ACK, NEW_ACK)


def apply(src):
    src = Path(src)
    branding(src)
    install_modes(src)
    n_strings = strings(src)
    n_icons = icons(src)
    extension_installs(src)
    memory_saver(src)
    extension_registry(src)
    bundled_extensions_on(src)
    print(f"Floppa layer applied: branding, install folder '{NAME}', {n_strings} names in UI texts, {n_icons} icons, "
          "extension installs prompt by default, Memory Saver on, own extension registry key", flush=True)


if __name__ == "__main__":
    import sys
    apply(sys.argv[1])
