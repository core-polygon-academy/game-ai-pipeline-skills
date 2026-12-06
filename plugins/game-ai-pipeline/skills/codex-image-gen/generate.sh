#!/usr/bin/env bash
# Generate image(s) with Codex CLI and copy them to an output path, under a watchdog.
# Usage: generate.sh <out.png> "<prompt>" [--ref img.png]... [--count N] [--model M] [--timeout S] [--retries N]
set -uo pipefail

[ $# -ge 2 ] || { echo "usage: generate.sh <out.png> \"<prompt>\" [--ref img]... [--count N] [--model M] [--timeout S] [--retries N]" >&2; exit 2; }
out="$1"; prompt="$2"; shift 2
model="gpt-6-sol"; count=1; refs=()
timeout_s=240   # hard limit per attempt; a normal run takes about 70 s
retries=1       # extra attempts after a stall, timeout or failed run
start_s=60      # Codex must print its session id within this many seconds
settle_s=30     # once the image exists, Codex gets this long to exit on its own
while [ $# -gt 0 ]; do
  case "$1" in
    --ref)     refs+=(-i "$2"); shift 2 ;;
    --count)   count="$2"; shift 2 ;;
    --model)   model="$2"; shift 2 ;;
    --timeout) timeout_s="$2"; shift 2 ;;
    --retries) retries="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

codex_bin="${CODEX_BIN:-codex}"
# A sleeping Mac drops Codex's connection and the run never finishes: hold the machine awake while Codex runs.
awake=(); command -v caffeinate >/dev/null && awake=(caffeinate -is)
gen_dir="$HOME/.codex/generated_images"
mkdir -p "$(dirname "$out")"
say() { printf '[gen %s] %s\n' "$(date +%H:%M:%S)" "$*" >&2; }

# Codex runs as node -> native binary; signal the whole tree so nothing is orphaned.
# Git Bash on Windows has no pgrep: let taskkill end the tree by its Windows pid.
kill_tree() {
  if ! command -v pgrep >/dev/null 2>&1 && [ -r "/proc/$1/winpid" ]; then
    taskkill //T //F //PID "$(cat "/proc/$1/winpid")" >/dev/null 2>&1; return 0
  fi
  local p="$1" sig="$2" c; for c in $(pgrep -P "$p" 2>/dev/null); do kill_tree "$c" "$sig"; done; kill "-$sig" "$p" 2>/dev/null; }
stop_codex() { kill_tree "$1" TERM; sleep 2; kill_tree "$1" KILL; }

pid=""; log=""
trap '[ -n "$pid" ] && stop_codex "$pid"; [ -n "$log" ] && rm -f "$log"' EXIT
trap 'exit 130' INT TERM

pngs() { [ -n "$1" ] && [ -d "$gen_dir/$1" ] && find "$gen_dir/$1" -type f -name '*.png' | sort; }

# One Codex run under the watchdog. Sets sid and why (empty on a clean exit).
attempt() {
  sid=""; why=""; local t0=$SECONDS last=$SECONDS img_at="" n
  log="$(mktemp "${TMPDIR:-/tmp}/codex-image-gen.XXXXXX")"
  # Codex collects its images in $gen_dir/<session id>/, so parallel jobs never swap images.
  # stdin is /dev/null: an open stdin makes `codex exec` wait for more input forever.
  # `--` ends options: codex's -i is variadic and would otherwise swallow the prompt as an image path.
  ${awake[@]+"${awake[@]}"} "$codex_bin" exec -m "$model" --skip-git-repo-check -s read-only ${refs[@]+"${refs[@]}"} -- \
    "Use your image generation tool to generate exactly $count image(s). Do not write code or edit files. Image prompt: $prompt" \
    >"$log" 2>&1 </dev/null &
  pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    sleep 2
    [ $((SECONDS - last)) -gt 20 ] && say "clock jumped $((SECONDS - last))s: the system slept"
    last=$SECONDS
    if [ -z "$sid" ]; then
      sid="$(grep -m1 -oiE 'session id: *[0-9a-f-]+' "$log" | sed -E 's/.*: *//' || true)"
      [ -n "$sid" ] && say "session $sid started"
    fi
    if [ -z "$sid" ] && [ $((SECONDS - t0)) -ge "$start_s" ]; then why="stalled: no session after ${start_s}s"; break; fi
    if [ -z "$img_at" ]; then
      n="$(pngs "$sid" | wc -l | tr -d ' ')"
      [ "${n:-0}" -ge "$count" ] && { img_at=$SECONDS; say "image ready after $((SECONDS - t0))s"; }
    elif [ $((SECONDS - img_at)) -ge "$settle_s" ]; then
      say "image ready but Codex still running after ${settle_s}s; stopping it"; stop_codex "$pid"; pid=""; return
    fi
    if [ $((SECONDS - t0)) -ge "$timeout_s" ]; then why="timeout: $((SECONDS - t0))s, limit ${timeout_s}s"; break; fi
  done
  if [ -n "$why" ]; then stop_codex "$pid"; pid=""; return; fi
  wait "$pid"; local rc=$?; pid=""
  [ "$rc" -eq 0 ] || why="codex exited $rc"
}

tries=$((retries + 1))
for i in $(seq 1 "$tries"); do
  say "attempt $i/$tries"
  attempt
  found=(); while IFS= read -r f; do [ -n "$f" ] && found+=("$f"); done < <(pngs "$sid")
  [ ${#found[@]} -gt 0 ] && break
  [ -z "$why" ] && why="no image produced"
  say "attempt $i failed: $why (session ${sid:-none})"
  if grep -qiE 'not logged in|unauthori[sz]ed|401|invalid api key' "$log"; then
    say "auth error, not retrying"; tail -30 "$log" >&2; exit 1
  fi
  if [ "$i" -lt "$tries" ]; then rm -f "$log"; log=""; sleep 5; else tail -30 "$log" >&2; exit 1; fi
done

base="${out%.*}"; ext="${out##*.}"; i=0
for f in "${found[@]}"; do
  if [ ${#found[@]} -eq 1 ]; then dest="$out"; else i=$((i+1)); dest="${base}_$i.$ext"; fi
  cp "$f" "$dest"
  echo "$dest $(magick identify -format '%wx%h alpha=%A' "$dest" 2>/dev/null || true)"
done
