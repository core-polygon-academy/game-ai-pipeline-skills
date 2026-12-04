#!/bin/sh
# gen_sheet.sh <sheet-name> [extra --ref paths...]
# Generates src/<sheet>.png from src/<sheet>.prompt.txt with codex-image-gen, retrying on failure (HTTP 429 etc).
# Always attaches the concept-people style crop (src/_style_ref_people.png) as the first reference.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
name="$1"; shift
refs="--ref $HERE/src/_style_ref_people.png"
for r in "$@"; do refs="$refs --ref $r"; done
prompt="$(cat "$HERE/src/$name.prompt.txt")"
echo "$name:$refs" | sed "s#$HERE/##g" >> "$HERE/src/_refs.log"
for try in 1 2 3 4; do
  # shellcheck disable=SC2086
  if "$HOME/.claude/skills/codex-image-gen/generate.sh" "$HERE/src/$name.png" "$prompt" $refs; then
    exit 0
  fi
  echo "[$name] attempt $try failed; retrying in $((try * 45)) s" >&2
  sleep $((try * 45))
done
echo "[$name] FAILED after 4 attempts" >&2
exit 1
