#!/usr/bin/env bash
# Render an SVG plan to PNG with headless Chrome (falls back to ImageMagick).
# Usage: render_svg.sh <in.svg> <out.png> [width_px=1600]
set -euo pipefail
py="${PYTHON:-$(command -v python3 >/dev/null 2>&1 && echo python3 || echo python)}"
in="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"; out="$2"; width="${3:-1600}"

# Height from the viewBox aspect ratio.
read -r vw vh < <("$py" - "$in" <<'EOF'
import re, sys
s = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', s)
print(*(m.groups() if m else ("1", "1")))
EOF
)
height=$("$py" -c "print(round($width * $vh / $vw))")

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
mkdir -p "$(dirname "$out")"

if [ -n "$chrome" ]; then
  tmp="$(mktemp -d)"
  cat > "$tmp/p.html" <<EOF
<html><body style="margin:0;background:#fff"><img src="$(file_url "$in")" style="display:block;width:${width}px;height:${height}px"></body></html>
EOF
  "$chrome" --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files \
    --window-size="$width,$height" --screenshot="$(native "$out")" "$(file_url "$tmp/p.html")" >/dev/null 2>&1
  rm -rf "$tmp"
else
  magick -density 300 -background white "$in" -resize "${width}x" "$out"
fi
echo "$out ${width}x${height}"
