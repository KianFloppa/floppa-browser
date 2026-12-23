#!/bin/sh
# Floppa Browser launcher. Own flags can be added, one per line, to ~/.config/floppa-browser-flags.conf
APP="${FLOPPA_APP:-/opt/floppa-browser}"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA="$CONFIG/floppa-browser"

# first start: Memory Saver on, as in the Windows version
if [ ! -e "$DATA/Local State" ]; then
  mkdir -p "$DATA"
  printf '{"performance_tuning":{"high_efficiency_mode":{"state":2}}}' > "$DATA/Local State"
fi

FLAGS=""
if [ -r "$CONFIG/floppa-browser-flags.conf" ]; then
  FLAGS="$(grep -v '^[[:space:]]*#' "$CONFIG/floppa-browser-flags.conf")"
fi

# The ad blocker writes its rule index next to its own files, so it can't be loaded from /opt (only root
# can write there: "Failed to load extension"). Load a copy the user owns, renewed when the package's changes.
EXT="$CONFIG/floppa-browser-extensions"
if ! cmp -s "$APP/extensions/ubol/manifest.json" "$EXT/ubol/manifest.json"; then
  mkdir -p "$EXT" && rm -rf "$EXT/ubol" && cp -r "$APP/extensions/ubol" "$EXT/ubol"
fi

export CHROME_WRAPPER="${FLOPPA_LAUNCH:-/usr/bin/floppa-browser}"
export CHROME_DESKTOP=floppa-browser.desktop
# shellcheck disable=SC2086
exec "$APP/chrome" \
  --user-data-dir="$DATA" \
  --class=floppa-browser \
  --extension-mime-request-handling=always-prompt-for-install \
  --load-extension="$EXT/ubol,$APP/extensions/cws" \
  $FLAGS "$@"
