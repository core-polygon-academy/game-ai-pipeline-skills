#!/usr/bin/env bash
# Screenshot deck slides with headless Chrome for the delivery check.
# Usage: snapshot.sh <rNN>/deck.html [slide ...]
# Slides are 1-indexed. Default: the intro (1), the first option (2) and the scored grid (options + 2).
# Writes <rNN>/snap/slide-NN.png and prints each path.
set -euo pipefail
deck="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"; shift
dir="$(dirname "$deck")"
if [ $# -eq 0 ]; then
  n=$(python3 -c "import json,sys; print(len(json.load(open(sys.argv[1]))['options']))" "$dir/round.json")
  set -- 1 2 $((n + 2))
fi
chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
command -v google-chrome >/dev/null 2>&1 && chrome="$(command -v google-chrome)"
mkdir -p "$dir/snap"
url="file://${deck// /%20}"
for s in "$@"; do
  out="$dir/snap/slide-$(printf %02d "$s").png"
  "$chrome" --headless=new --disable-gpu --hide-scrollbars --window-size=1920,1080 \
    --virtual-time-budget=10000 --allow-file-access-from-files \
    --screenshot="$out" "$url#$s" >/dev/null 2>&1
  echo "$out"
done
