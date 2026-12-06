#!/usr/bin/env bash
# Screenshot deck slides with headless Chrome for the delivery check.
# Usage: snapshot.sh <rNN>/deck.html [slide ...]
# Slides are 1-indexed. Default: the intro (1), the first option (2) and the scored grid (options + 2).
# Writes <rNN>/snap/slide-NN.png and prints each path.
set -euo pipefail
py="${PYTHON:-$(command -v python3 >/dev/null 2>&1 && echo python3 || echo python)}"
deck="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"; shift
dir="$(dirname "$deck")"
if [ $# -eq 0 ]; then
  n=$("$py" -c "import json,sys; print(len(json.load(open(sys.argv[1], encoding='utf-8'))['options']))" "$dir/round.json")
  set -- 1 2 $((n + 2))
fi
# Chrome: $CHROME, else on PATH, else the default install on macOS / Windows (Git Bash).
chrome="${CHROME:-}"
for c in google-chrome google-chrome-stable chromium chromium-browser chrome; do
  [ -n "$chrome" ] || chrome="$(command -v "$c" 2>/dev/null || true)"
done
win_local=""; command -v cygpath >/dev/null 2>&1 && [ -n "${LOCALAPPDATA:-}" ] && win_local="$(cygpath -u "$LOCALAPPDATA")"
for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
         "/c/Program Files/Google/Chrome/Application/chrome.exe" \
         "/c/Program Files (x86)/Google/Chrome/Application/chrome.exe" \
         "$win_local/Google/Chrome/Application/chrome.exe"; do
  if [ -z "$chrome" ] && [ -x "$c" ]; then chrome="$c"; fi
done
# Windows Chrome needs native paths (C:/...); cygpath exists only in Git Bash.
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
file_url() { local p; p="$(native "$1")"; case "$p" in /*) ;; *) p="/$p" ;; esac; printf 'file://%s' "${p// /%20}"; }
[ -n "$chrome" ] || { echo "Chrome not found; set CHROME to its executable" >&2; exit 1; }
mkdir -p "$dir/snap"
url="$(file_url "$deck")"
for s in "$@"; do
  out="$dir/snap/slide-$(printf %02d "$s").png"
  "$chrome" --headless=new --disable-gpu --hide-scrollbars --window-size=1920,1080 \
    --virtual-time-budget=10000 --allow-file-access-from-files \
    --screenshot="$(native "$out")" "$url#$s" >/dev/null 2>&1
  echo "$out"
done
