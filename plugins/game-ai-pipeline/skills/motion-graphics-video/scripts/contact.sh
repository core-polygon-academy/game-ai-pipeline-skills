#!/usr/bin/env bash
# Contact sheet of images (alpha shown on a checkerboard), labelled with file name and size.
#   contact.sh out.png img1.png img2.png ... [--cell 600x400] [--cols 4]
set -euo pipefail
out="${1:?out.png}"; shift
cell=600x400; cols=4; files=()
while [ $# -gt 0 ]; do case "$1" in --cell) cell="$2"; shift 2;; --cols) cols="$2"; shift 2;; *) files+=("$1"); shift;; esac; done
T="$(mktemp -d /tmp/contact.XXXX)"; trap 'rm -rf "$T"' EXIT
i=0
for f in "${files[@]}"; do
  i=$((i+1)); o="$T/$(printf %03d $i).png"
  magick "$f" -resize "$cell" "$T/fit.png"
  read -r w h < <(magick identify -format '%w %h\n' "$T/fit.png")
  magick -size "${w}x${h}" pattern:checkerboard -fill '#ffffff80' -colorize 40 "$T/fit.png" -composite \
    -set label "$(basename "$f") $(magick identify -format '%wx%h' "$f")" "$o"
done
magick montage "$T"/[0-9]*.png -tile "${cols}x" -geometry "$cell+12+12" -pointsize 16 -background white "$out"
echo "$out"
