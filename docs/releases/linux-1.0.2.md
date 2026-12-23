First version for **Arch Linux and CachyOS** (64-bit).

**Easiest:** download `Floppa-Browser.AppImage` and open it. If your desktop asks whether it may run, say yes. No terminal or password; it adds itself to the app menu.

Or install it system-wide with the package:

```
curl -LO https://github.com/KianFloppa/floppa-browser/releases/download/linux-v1.0.2/floppa-browser-1.0.2-1-x86_64.pkg.tar.zst
sudo pacman -U floppa-browser-1.0.2-1-x86_64.pkg.tar.zst
```

- Chromium 159.0.8154.112 (ungoogled-chromium), with the security fixes from 15 and 17 December
- uBlock Origin Lite and the Chromium Web Store helper included, import from Chrome
- No automatic updates yet: install the newer package the same way
