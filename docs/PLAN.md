# Plan

Decided 2026-12-12: Floppa Chrome first (done, floppachrome.pages.dev), then Floppa Browser.
Floppa Browser lives next to Google Chrome: Claude in Chrome is only supported in Google Chrome, Google blocked
Chrome Sync for all third-party Chromium browsers in March 2021, and Widevine (Netflix) needs a license from Google.

## Phase 1: test build (now)
- Stock ungoogled-chromium-windows, newest release tag (159.0.8154.58 on 2026-12-12)
- Upstream flags already include `is_official_build=true` (ThinLTO + optimizations) and `chrome_pgo_phase=2`
  (profile-guided optimization) and `enable_rust=true`
- Goal: it builds and runs, and we know how long a build takes on a Ryzen 5 7500F with 32 GB RAM

## Phase 2: Floppa
- Branding: name, icon, colors (Floppa green), own New Tab page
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
- Decide: build on the owner's PC, or a split multi-stage GitHub Actions build like ungoogled-chromium-windows
- Every Chromium release (about every 4 weeks) and every urgent security fix needs a new build
- Download site like floppachrome.pages.dev
