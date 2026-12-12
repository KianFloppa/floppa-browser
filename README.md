# Floppa Browser

KianFloppa's own Chromium-based browser: ungoogled-chromium (Google's background calls removed in the source),
tuned and branded as Floppa Browser. It is kept next to Google Chrome, not instead of it, because Claude in Chrome,
Google account sync and Netflix DRM only work in Google's own Chrome.

For the quick win on the normal Chrome, see [Floppa Chrome](https://github.com/KianFloppa/floppa-chrome).

## Status

Phase 1: first test build on the owner's PC, stock ungoogled-chromium, to measure build time and disk space and
to check the toolchain works. Floppa changes come after that build works (see [docs/PLAN.md](docs/PLAN.md)).

## Building

Run [tools/floppa_browser_build.bat](tools/floppa_browser_build.bat) (it asks for admin rights). It keeps a copy of
itself in `Documents\CLAUDE AI CONSOLE` and updates itself from this repo.

1. **Check this PC**: disk space and file system, RAM, Visual Studio 2026 with C++ and MFC/ATL, Windows 11 SDK
   10.0.28000 with Debugging Tools, Python 3.11+ as `python3` with `httplib2` and `clang`, Git, 7-Zip, long paths.
   Changes nothing.
2. **Install what is missing**: asks before each step. Git, 7-Zip, Python and the Python modules come from winget/pip,
   long paths are switched on in the registry. Visual Studio and the SDK are installed by hand (the script says what to tick).
3. **Build**: clones ungoogled-chromium-windows, checks out its newest release tag, optionally adds a Defender
   exclusion for the build folder (much faster build), keeps the PC awake, runs `build.py` and `package.py` in the
   Visual Studio environment and writes a report (time, disk used, output files, last log lines) to `logs\`.
4. **Clean up a failed build**: deletes everything in `build\` except `download_cache`, as the upstream README says,
   and can remove the Defender exclusion.

Requirements (Google, Windows build docs): at least 100 GB free on NTFS, 8 GB RAM (more than 16 GB recommended),
Windows 10 or newer. The script asks for 120 GB to leave room for the packaged output.

## Files

| Path | What |
|---|---|
| `tools/floppa_browser_build.bat` | the build script (green, versioned, self-updating) |
| `docs/PLAN.md` | the plan: what makes it "Floppa", in which order |
| `research/requirements.md` | build requirements with sources and dates |
