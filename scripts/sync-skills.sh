#!/usr/bin/env bash
# Copy the course skills from a local skills folder into the plugin, then check nothing private came along.
# Usage: scripts/sync-skills.sh [source_dir]   (default: ~/.claude/skills)
set -euo pipefail
SRC="${1:-$HOME/.claude/skills}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/plugins/game-ai-pipeline/skills"
SKILLS=(
  graphic-design-prompt character-from-photo design-exploration
  codex-image-gen
  image-to-3d-model long-horizon-task landscape-architect-team alive-pass
  browser-audio-production asset-preproduction motion-graphics-video
  core-polygon-game-producer
  long-horizon-task-clean-up simulate-playthrough trashcan explain-simply research-first-workflow
)
for s in "${SKILLS[@]}"; do
  [ -f "$SRC/$s/SKILL.md" ] || { echo "missing $SRC/$s/SKILL.md" >&2; exit 1; }
  extra=()
  # A local trashcan/ skill folder can double as a snapshot store: ship only the skill itself.
  [ "$s" = trashcan ] && extra=(--exclude '/20*/' --exclude '/README.md')
  rsync -a --delete --exclude '__pycache__' --exclude '.DS_Store' --exclude '*.pyc' ${extra[@]+"${extra[@]}"} "$SRC/$s/" "$DEST/$s/"
done
if grep -rnIE '/Users/[a-z]+/|[A-Z]:\\Users\\|/home/[a-z]+/|~/\.claude/skills|claude-room|Desktop/projects' "$DEST"; then
  echo "private or machine-specific paths found above; fix them in $SRC and sync again" >&2; exit 1
fi
echo "synced ${#SKILLS[@]} skills into $DEST"
