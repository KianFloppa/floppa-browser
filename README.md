# Floppa Browser

KianFloppa's own Chromium-based browser: ungoogled-chromium (Google's background calls removed in the source),
tuned and branded as Floppa Browser. It is kept next to Google Chrome, not instead of it, because Claude in Chrome,
Google account sync and Netflix DRM only work in Google's own Chrome.

For the quick win on the normal Chrome, see [Floppa Chrome](https://github.com/KianFloppa/floppa-chrome).

## Status

1.0.0 (Chromium 159.0.8154.58) and 1.0.1 are public since 2026-12-22. 1.0.1 (same Chromium, new look, icon and import from Chrome) is made from the same build. 1.0.2 (Chromium 159.0.8154.112,
December 15/17 security fixes) follows. Looks (new tab page `floppa/ntp/`, icon, first-start settings) are put in by
`installer/repack.py`, so they need no new 30-hour build.

## Linux

Arch Linux and CachyOS: see [linux/README.md](linux/README.md). Release: Actions > **Build and test Floppa Browser (Linux)** with publish on.

## Releasing

1. Actions > **Build Floppa Browser**: about 30 hours, gives the `chromium` artifact (kept 4 days)
2. Set `floppa/VERSION`, write `docs/releases/<version>.md`
3. Actions > **Make and test the Floppa Browser setup** with that run id, publish on: makes `FloppaBrowserSetup.exe`
   (`installer/`: browser, uBlock Origin Lite, Web Store helper, first-start settings, updater), tests install, first
   start, adblocker, search, updater and uninstall, then publishes the release
4. Put version, SHA-256 and link in `site/version.json`: from then on every installed copy updates itself
   (`updater/`, a scheduled task every 30 minutes that installs only while the browser is closed)
5. Actions > **Test the automatic update** checks step 4 for real

## Building (in the cloud, not on the owner's PC)

Builds run on GitHub's free Windows servers with **Actions > Build Floppa Browser (Windows x64) > Run workflow**.
GitHub stops a job after 6 hours, so the build is split into up to 16 chained stages: each one downloads the
previous stage's build folder, continues, and uploads it again. The last stage uploads the finished installer and
zip as an artifact of the run. This is the same setup ungoogled-chromium-windows uses for its own releases
(`.github/workflows/reusable-build.yml`, `.github/actions/stage`), taken over unchanged.

Upstream build notes: [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md).

## Files

| Path | What |
|---|---|
| `.github/workflows/build-x64.yml` | the cloud build (manual start) |
| `.github/workflows/test-build.yml` | tests a finished build on a Windows server: starts it, screenshots pages, keeps it 30 days |
| `floppa/apply.py` | the Floppa layer applied to the Chromium source during the build |
| `floppa/make_icons.py`, `floppa/branding/` | the Floppa Browser icons |
| `.github/workflows/reusable-build.yml`, `.github/actions/` | the chained stages, from ungoogled-chromium-windows |
| `build.py`, `package.py`, `flags.windows.gn`, `patches/`, `ungoogled-chromium/` | ungoogled-chromium-windows at 159.0.8154.58-1.1 |
| `docs/PLAN.md` | the plan: what makes it "Floppa", in which order |
| `research/requirements.md` | build requirements with sources and dates |

## License

Built on ungoogled-chromium and ungoogled-chromium-windows (BSD-3-Clause, see LICENSE) and Chromium (BSD-3-Clause).
