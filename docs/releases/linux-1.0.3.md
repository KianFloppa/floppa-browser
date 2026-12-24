Smaller, and the ad blocker loads.

- About 290 MB smaller when installed (debugging data and developer lists left out)
- Fixed: the ad blocker failed to load after installing the package
- The import from Chrome is rewritten in Rust, so the browser no longer needs Python

```
curl -LO https://github.com/KianFloppa/floppa-browser/releases/download/linux-v1.0.3/floppa-browser-1.0.3-1-x86_64.pkg.tar.zst
sudo pacman -U floppa-browser-1.0.3-1-x86_64.pkg.tar.zst
```
