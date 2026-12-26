#!/bin/sh
# Makes the one-file download from the files of the Arch package. appimage.sh <appimagetool> <package root> <output>
set -eu
tool=$1 root=$2 out=$3
here=$(dirname "$(readlink -f "$0")")
dir=$(mktemp -d)
cp -a "$root/opt" "$root/usr" "$dir/"
install -m755 "$here/AppRun" "$dir/AppRun"
cp "$here/floppa-browser.desktop" "$dir/floppa-browser.desktop"
sed -i '/^Actions=/,$d' "$dir/floppa-browser.desktop"
cp "$dir/usr/share/icons/hicolor/256x256/apps/floppa-browser.png" "$dir/floppa-browser.png"
chmod 755 "$dir"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$tool" --no-appstream --comp zstd --mksquashfs-opt -Xcompression-level --mksquashfs-opt 22 --mksquashfs-opt -b --mksquashfs-opt 512K "$dir" "$out"
rm -rf "$dir"
