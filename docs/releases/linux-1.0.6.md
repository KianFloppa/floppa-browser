Memory limits.

- "Memory limits" on the new tab page: how much all tabs together and each tab may take. Over the limit, tabs you have not used for the longest time go to sleep and load again when you click them. Never the one you look at, pinned ones, or ones that play sound
- Sleeping tabs really give their memory back. Chromium kept all of it: with two of four test tabs asleep it still used 955 MB, now 604 MB. This also helps Chromium's own Memory Saver
- Sleeping tabs show a moon
- The limits sit in the place of Google's hidden "Gemini in Chrome" extension, so nothing was added to the download
- On FloppaOS it is the same setting as in System Settings, App limits, so the two never work against each other

```
curl -LO https://github.com/KianFloppa/floppa-browser/releases/download/linux-v1.0.6/floppa-browser-1.0.6-1-x86_64.pkg.tar.zst
sudo pacman -U floppa-browser-1.0.6-1-x86_64.pkg.tar.zst
```
