#!/usr/bin/env bash
# Render an SVG plan to PNG with headless Chrome (falls back to ImageMagick).
# Usage: render_svg.sh <in.svg> <out.png> [width_px=1600]
set -euo pipefail
in="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"; out="$2"; width="${3:-1600}"

# Height from the viewBox aspect ratio.
read -r vw vh < <(python3 - "$in" <<'EOF'
import re, sys
s = open(sys.argv[1]).read()
m = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', s)
print(*(m.groups() if m else ("1", "1")))
EOF
)
height=$(python3 -c "print(round($width * $vh / $vw))")

chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
command -v google-chrome >/dev/null 2>&1 && chrome="$(command -v google-chrome)"
mkdir -p "$(dirname "$out")"

if [ -x "$chrome" ]; then
  tmp="$(mktemp -d)"
  cat > "$tmp/p.html" <<EOF
<html><body style="margin:0;background:#fff"><img src="file://$in" style="display:block;width:${width}px;height:${height}px"></body></html>
EOF
  "$chrome" --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files \
    --window-size="$width,$height" --screenshot="$out" "file://$tmp/p.html" >/dev/null 2>&1
  rm -rf "$tmp"
else
  magick -density 300 -background white "$in" -resize "${width}x" "$out"
fi
echo "$out ${width}x${height}"
