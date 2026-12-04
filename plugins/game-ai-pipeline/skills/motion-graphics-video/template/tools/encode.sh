#!/usr/bin/env bash
# Encode a frame folder to the delivery spec. fps comes from comp/config.js (override: FPS=25 tools/encode.sh ...).
#   tools/encode.sh <framesdir> <out.mp4> [audio.wav]
# Frames: frame_%05d.png, contiguous; the first number is auto-detected (-start_number).
# Video: H.264 High, yuv420p (BT.709, limited range), CRF 18, preset slow, constant $FPS fps, +faststart.
# Audio (optional): AAC 192k 48 kHz stereo, padded with silence / trimmed to exactly the video length.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
FPS="${FPS:-$(node -e 'const vm=require("vm"),fs=require("fs"),b={window:{}};try{vm.runInNewContext(fs.readFileSync(process.argv[1],"utf8"),b)}catch(e){};console.log((b.window.COMP_CONFIG||{}).fps||30)' "$HERE/../comp/config.js")}"
frames="${1:?framesdir}"; out="${2:?out.mp4}"; audio="${3:-}"
list=$(ls "$frames" | grep -E '^frame_[0-9]{5}\.png$' | sort)
[ -n "$list" ] || { echo "no frame_%05d.png in $frames" >&2; exit 1; }
first=$((10#$(echo "$list" | sed -n 1p | sed -E 's/frame_([0-9]{5})\.png/\1/')))
last=$((10#$(echo "$list" | sed -n '$p' | sed -E 's/frame_([0-9]{5})\.png/\1/')))
count=$(echo "$list" | wc -l | tr -d ' ')
[ "$count" -eq $((last - first + 1)) ] || { echo "frames not contiguous: $count files for $first..$last" >&2; exit 1; }
dur=$(awk -v n="$count" -v f="$FPS" 'BEGIN{printf "%.6f", n/f}')
mkdir -p "$(dirname "$out")"
vargs=(-c:v libx264 -profile:v high -pix_fmt yuv420p -crf 18 -preset slow -r "$FPS" -frames:v "$count"
       -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
       -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -movflags +faststart)
if [ -n "$audio" ]; then
  ffmpeg -y -hide_banner -loglevel error -framerate "$FPS" -start_number "$first" -i "$frames/frame_%05d.png" -i "$audio" \
    -map 0:v -map 1:a "${vargs[@]}" -af "apad,atrim=0:$dur,aresample=48000" -c:a aac -b:a 192k -ar 48000 -ac 2 "$out"
else
  ffmpeg -y -hide_banner -loglevel error -framerate "$FPS" -start_number "$first" -i "$frames/frame_%05d.png" "${vargs[@]}" "$out"
fi
echo "encoded $count frames ($first..$last, ${dur}s) → $out"
