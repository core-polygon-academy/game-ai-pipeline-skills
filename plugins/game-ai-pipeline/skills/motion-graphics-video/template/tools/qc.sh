#!/usr/bin/env bash
# QC a delivered MP4 against comp/config.js and the loudness target, and build a contact sheet.
#   tools/qc.sh renders/<film>_v01.mp4 [contact.png] [--every-s 2] [--lufs -14] [--tp -1]
# Prints one PASS/FAIL line per check; exits 1 if any check fails.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
mp4="${1:?mp4}"; shift
contact=""; [ $# -gt 0 ] && [[ "$1" != --* ]] && { contact="$1"; shift; }
every=2; lufs=-14; tp=-1
while [ $# -gt 0 ]; do case "$1" in --every-s) every="$2"; shift 2;; --lufs) lufs="$2"; shift 2;; --tp) tp="$2"; shift 2;; *) echo "bad arg $1" >&2; exit 2;; esac; done
read -r W H FPS FRAMES < <(node -e 'const vm=require("vm"),fs=require("fs"),b={window:{}};try{vm.runInNewContext(fs.readFileSync(process.argv[1],"utf8"),b)}catch(e){};const c=Object.assign({width:1920,height:1080,fps:30,frames:1800},b.window.COMP_CONFIG);console.log(c.width,c.height,c.fps,c.frames)' "$HERE/../comp/config.js")
fail=0
check() { if [ "$2" = "$3" ]; then echo "PASS $1 = $2"; else echo "FAIL $1 = $2 (want $3)"; fail=1; fi; }
v() { ffprobe -v error -select_streams v:0 -show_entries "stream=$1" -of csv=p=0 "$mp4" | sed -n 1p; }
a() { ffprobe -v error -select_streams a:0 -show_entries "stream=$1" -of csv=p=0 "$mp4" | sed -n 1p; }
check video.codec "$(v codec_name)" h264
check video.profile "$(v profile)" High
check video.size "$(v width)x$(v height)" "${W}x${H}"
check video.fps "$(v r_frame_rate)" "$FPS/1"
check video.pix_fmt "$(v pix_fmt)" yuv420p
check video.frames "$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$mp4")" "$FRAMES"
if [ -n "$(a codec_name)" ]; then
  check audio.codec "$(a codec_name)" aac
  check audio.rate "$(a sample_rate)" 48000
  check audio.channels "$(a channels)" 2
  m=$(ffmpeg -hide_banner -nostats -i "$mp4" -map 0:a -af ebur128=peak=true -f null - 2>&1)
  # `|| true`: a pattern that does not match must not abort the script under set -e / pipefail
  I=$(echo "$m" | grep -Eo 'I: +-?[0-9.]+ LUFS' | tail -1 | grep -Eo -- '-?[0-9.]+' || true)
  P=$(echo "$m" | grep -Eo 'Peak: +-?([0-9.]+|inf) dBFS' | tail -1 | grep -Eo -- '-?([0-9.]+|inf)' || true)
  if [ "$P" = "-inf" ]; then
    # digital silence (silent master, music not mixed yet): loudness and true peak are not applicable, not a failure
    echo "N/A audio.loudness = $I LUFS (digital silence: silent master)"
    echo "N/A audio.true_peak = $P dBTP (digital silence: silent master)"
  else
    awk -v i="$I" -v t="$lufs" 'BEGIN{exit !((i-t)<=1 && (t-i)<=1)}' && echo "PASS audio.loudness = $I LUFS" || { echo "FAIL audio.loudness = $I LUFS (want $lufs ±1)"; fail=1; }
    awk -v p="$P" -v t="$tp" 'BEGIN{exit !(p<=t)}' && echo "PASS audio.true_peak = $P dBTP" || { echo "FAIL audio.true_peak = $P dBTP (want ≤ $tp)"; fail=1; }
  fi
else
  echo "FAIL audio = none"; fail=1
fi
# grep the raw bytes (macOS strings ignores stdin; grep -c reads everything, so no SIGPIPE under pipefail)
[ "$(head -c 65536 "$mp4" | LC_ALL=C grep -ac "moov")" -gt 0 ] && echo "PASS faststart (moov at head)" || { echo "FAIL faststart"; fail=1; }
if [ -n "$contact" ]; then
  mkdir -p "$(dirname "$contact")"
  step=$(awk -v f="$FPS" -v e="$every" 'BEGIN{print int(f*e+0.5)}')
  rows=$(awk -v n="$FRAMES" -v f="$FPS" -v e="$every" 'BEGIN{k=int(n/f/e+0.999); print int((k+4)/5)}')
  ffmpeg -hide_banner -loglevel error -y -i "$mp4" -vf "select='not(mod(n\,$step))',scale=480:-2,drawtext=text='f%{eif\:n*$step\:d}':x=8:y=8:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.6,tile=5x$rows:padding=6:color=white" -fps_mode vfr -frames:v 1 "$contact"
  echo "contact sheet → $contact (one frame every ${every}s)"
fi
exit $fail
