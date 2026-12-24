# Plan

Decided 2026-12-12: Floppa Chrome first (done, floppachrome.pages.dev), then Floppa Browser.
Floppa Browser lives next to Google Chrome: Claude in Chrome is only supported in Google Chrome, Google blocked
Chrome Sync for all third-party Chromium browsers in March 2021, and Widevine (Netflix) needs a license from Google.

## Phase 1: test build (now)
- Built in the cloud with GitHub Actions, never on the owner's PC (owner's decision, 2026-12-12)
- Stock ungoogled-chromium-windows, newest release tag (159.0.8154.58 on 2026-12-12)
- Upstream flags already include `is_official_build=true` (ThinLTO + optimizations) and `chrome_pgo_phase=2`
  (profile-guided optimization) and `enable_rust=true`
- Goal: it builds and runs, and we know how many stages and hours a cloud build needs

## Phase 2: Floppa
- Branding (done in code 2026-12-13, `floppa/apply.py`, runs in `build.py` right after the ungoogled patches):
  name "Floppa Browser" and company "KianFloppa" in BRANDING, own install and profile folder
  (`%LOCALAPPDATA%\Floppa Browser`), 775 product names in the UI texts, 14 icons (`floppa/make_icons.py`).
  Tested against the real Chromium 159.0.8154.58 files; every replacement checks the old text is there,
  so a Chromium update that moves something stops the build with a clear message
- Extension installs (done in code 2026-12-13): ungoogled's "always prompt for install" is the default, so .crx files
  from the Web Store or GitHub install with the normal prompt instead of being blocked
- Web Store button: ungoogled's domain substitution rewrites Google domains in the source, which very likely breaks the
  Web Store's own "Add to Chrome" button. Plan: ship the open-source chromium-web-store helper extension
  (github.com/NeverDecaf/chromium-web-store), which brings back an install button and update checks. Verify in the cloud test
- Default settings: ungoogled already turns off background apps, preloading, search suggestions, third-party cookies,
  payment checks and Google's error pages (ungoogled-chromium/docs/default_settings.md). Memory Saver on by
  default (done in code 2026-12-13). Background tab freezing is already on by default in Chromium 159.
  Maybe later: a RAM limit like Floppa Chrome's
- Still to do: own New Tab page, Floppa green theme colors
- CPU tuning, the way Thorium does it (BSD-3 licensed, compatible): Thorium adds a GN argument
  `thorium_x86_profile` through `other/thorium-build-config-and-simd.patch` (637 lines, touches
  `build/config/BUILDCONFIG.gn`, `build/config/compiler/BUILD.gn`, `compiler_cpu_abi.gn`, `compiler_opt.gni`,
  `build/config/win/BUILD.gn`). Its `avx2_fma` profile needs SSE3, AVX, AVX2, FMA, F16C (Skylake / Zen and newer)
  and feeds C/C++, Rust and V8. Floppa takes the same profile idea, rebased onto ungoogled-chromium's tree, and
  keeps it only if a benchmark against the stock phase 1 build shows a gain. Thorium also sets
  `disable_fieldtrial_testing_config`, `enable_reporting=false`, `v8_enable_wasm_simd256_revec`, `rtc_enable_avx2`
- Built-in adblock with Brave's open-source `adblock-rust` engine (MPL-2.0), as a Rust component
- Floppa Chrome's privacy and gaming settings as built-in defaults (no "managed by your organization")
- Chrome Web Store installs (ungoogled-chromium blocks them by default; a setting or helper brings them back)

## Phase 3: releases
- Every Chromium release (about every 4 weeks) and every urgent security fix needs a new build
- Download site like floppachrome.pages.dev

## Lighter (measured 2026-12-22 on a GitHub Windows server, version 1.0.2 test build)
- Download 144 MB, on disk 469 MB (chrome.dll alone 298 MB), about 131 MB of memory with one new tab after 85 s,
  about 87 MB without the two bundled extensions, tray icon 1.2 MB
- elevation_service.exe and elevated_tracing_service.exe are only in the portable zip, not in the installer, so there
  is nothing to leave out
- NOT removed, owner's decision 2026-12-22: background renderer processes next to the new tab page. First find out
  what they are and what they are for

## Claude in Chrome and background tabs (checked 2026-12-24)
- Floppa Browser ships Memory Saver on (floppa/apply.py) and keeps Chromium's tab freezing.
- Chromium (main, discard_eligibility_policy.cc) does not discard a tab with DevTools open (kDevToolsOpen), a pinned tab,
  the active tab of a window, or a tab an extension marked as not discardable.
- Not verified: whether the Claude extension's debugger attachment counts as kDevToolsOpen.
- No stall seen while Claude controlled the browser, so no patch for now. If a Claude tab ever reloads or stops responding:
  add the site under Settings > Performance > "Always keep these sites active", then consider a patch.
