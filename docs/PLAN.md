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
- CPU tuning: compile for `x86-64-v3` (AVX2, FMA) for C++ and Rust code, like Thorium. Runs on every CPU from
  about 2015 on (Intel Haswell, AMD Zen). Measured against the stock build before it is kept
- Built-in adblock with Brave's open-source `adblock-rust` engine (MPL-2.0), as a Rust component
- Floppa Chrome's privacy and gaming settings as built-in defaults (no "managed by your organization")
- Chrome Web Store installs (ungoogled-chromium blocks them by default; a setting or helper brings them back)

## Phase 3: releases
- Decide: build on the owner's PC, or a split multi-stage GitHub Actions build like ungoogled-chromium-windows
- Every Chromium release (about every 4 weeks) and every urgent security fix needs a new build
- Download site like floppachrome.pages.dev
