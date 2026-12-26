# Floppa Browser for Arch Linux and CachyOS

No compiling: the package takes [ungoogled-chromium's Linux build](https://github.com/ungoogled-software/ungoogled-chromium-portablelinux)
(159.0.8154.112-1, checked against its SHA-256) and adds the Floppa layer. A build takes minutes.

| Same as Windows | How it is done on Linux |
|---|---|
| Name, icon, new tab page, About page | `linux/build.py`, shared code with `installer/repack.py` |
| uBlock Origin Lite, Chromium Web Store | unpacked in `/opt/floppa-browser/extensions`, loaded by the launcher |
| First-start settings | `installer/initial_preferences` |
| Own profile, Memory Saver on, extension installs ask first | launcher `linux/floppa-browser` (`~/.config/floppa-browser`) |
| Import from Chrome | `linux/import/` in Rust (also reads Chromium) |

Different from Windows: no tray icon, and no automatic updates, so nothing asks about them: FloppaOS brings new versions with
Update FloppaOS, elsewhere install the newer package by hand.
The bundled adblocker updates with the package.

`Floppa-Browser.AppImage` is the same files as one download (`linux/appimage.sh`); `linux/AppRun` adds it to the app menu on start.

Build: `cd linux && makepkg -si`. Cloud build and test: Actions > **Build and test Floppa Browser (Linux)**.
