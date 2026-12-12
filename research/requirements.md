# Build requirements (researched 2026-12-12)

## Google's Windows build docs
Source: https://chromium.googlesource.com/chromium/src/+/refs/heads/main/docs/windows_build_instructions.md

- RAM: at least 8 GB, more than 16 GB highly recommended
- Disk: at least 100 GB free on an NTFS drive (FAT32 won't work, some Git packfiles are over 4 GB)
- Windows 10 or newer, x86-64
- Visual Studio 2026 (18.0 or newer), Community is fine. Needs "Desktop development with C++" and "MFC/ATL support":
  `--add Microsoft.VisualStudio.Workload.NativeDesktop --add Microsoft.VisualStudio.Component.VC.ATLMFC --includeRecommended`
- Windows 11 SDK 10.0.28000.2270, SDK Debugging Tools 10.0.26100.3323 or newer
- No total build time is given; 20+ cores, 64 GB RAM, an SSD and antivirus exclusions make builds faster

## ungoogled-chromium-windows
Source: https://github.com/ungoogled-software/ungoogled-chromium-windows (README, newest commit 2026-12-09 "Update to 159.0.8154.58")

- Do NOT set up depot_tools: it has its own build process that avoids Google's prebuilt binaries
- 7-Zip, Python 3.11+ reachable as `python3` (turn off the App execution aliases), `httplib2==0.22.0`, `clang==21.1.7`, Git
- MAX_PATH limit must be lifted (LongPathsEnabled)
- Build in "Developer Command Prompt for VS" as administrator: `git checkout --recurse-submodules TAG`, `python3 build.py`, `python3 package.py`
- Output: a zip and an installer under `build\`
- After a failed build: delete `build\download_cache` if the source download failed, otherwise everything in
  `build\` except `download_cache`
- `flags.windows.gn` at that release: `is_official_build=true`, `chrome_pgo_phase=2`, `is_clang=true`, `clang_version="23"`,
  `enable_rust=true`, `proprietary_codecs=true`, `ffmpeg_branding="Chrome"`, `target_cpu="x64"`, no symbols

## Cloud build (GitHub Actions)
ungoogled-chromium-windows builds on `windows-2022` runners in up to 16 chained jobs (`build-1` ... `build-16`), each
resuming from the previous job's uploaded build folder (artifact `build-artifact`), then a `complete` job checks it
finished. The prepare step installs Windows SDK 10.0.28000.0 on the runner if it is missing.
