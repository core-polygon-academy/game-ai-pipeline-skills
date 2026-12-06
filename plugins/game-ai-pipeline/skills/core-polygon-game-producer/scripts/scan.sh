#!/usr/bin/env bash
# Print the stage evidence found in a game project folder, one line per hit, grouped by stage.
# Usage: scan.sh [project_dir]   (default: current directory)
set -uo pipefail
ROOT="${1:-.}"
cd "$ROOT" || exit 1

# find under the project, skipping dependency, engine-cache and VCS folders
sfind() { find . -maxdepth 5 \( -name node_modules -o -name .git -o -name Library -o -name Temp -o -name .next -o -name trashcan -o -name PackageCache \) -prune -o "$@" 2>/dev/null; }

hits() { # hits <label> <find -iname patterns...>
  local label="$1"; shift
  local expr=() first=1
  for p in "$@"; do
    [ $first -eq 1 ] && first=0 || expr+=(-o)
    expr+=(-ipath "*/$p")
  done
  local found
  found=$(sfind \( "${expr[@]}" \) -print -prune | head -8)
  [ -n "$found" ] && printf '  %-14s %s\n' "$label" "$(echo "$found" | tr '\n' ' ')"
}

echo "== project: $(pwd)"
echo "== files (excluding deps): $(find . \( -name node_modules -o -name .git -o -name Library \) -prune -o -type f -print 2>/dev/null | wc -l | tr -d ' ')"

echo "== engine"
sfind -path '*/ProjectSettings/ProjectVersion.txt' -print | head -3 | while read -r f; do echo "  unity          $(dirname "$(dirname "$f")") $(head -1 "$f")"; done
hits godot 'project.godot'
hits unreal '*.uproject'
sfind -name package.json -print0 | xargs -0 grep -lsE '"three"' | head -3 | sed 's/^/  threejs        /'
sfind -name '*.html' -print0 | xargs -0 grep -lsiE 'three(\.module)?(\.min)?\.js|from .three.|unpkg.com/three|cdn.jsdelivr.net/npm/three' | head -3 | sed 's/^/  threejs-html   /'
hits engine-doc 'TECH-STACK.md' 'docs/standard/TECH-STACK.md' '*gdd*/06-tech.md'

echo "== 1 idea"
hits idea 'idea.md' 'decisions.md' 'GRILL.md' 'brainstorm.md' 'funneled.md' '*concept*.md'
hits references 'references' 'Analysis' '*moodboard*'

echo "== 2 design doc"
hits gdd '*gdd*' '*game*design*' 'docs/design/gdd.md'
hits exploration 'preproduction/exploration'

echo "== 3 pre-production"
hits preprod 'preproduction' 'bible' 'characters'
hits asset-docs 'docs/assets/ASSET-MANIFEST.md' 'docs/assets/PREPRODUCTION-REPORT.md' 'docs/assets/board'
hits assets 'assets' 'Assets/Art' 'Assets/Audio'

echo "== 4 production"
hits standards 'TECH-STACK.md' 'PROJECT-STRUCTURE.md' 'docs/standard' 'CLAUDE.md' 'AGENTS.md' 'CONTEXT.md'
hits spec 'spec.md' 'docs/design/spec.md' 'HORIZON_PLAN.md'
hits tickets 'tickets' 'docs/design/tickets' '.scratch' '.long-horizon'
hits code 'src' 'Assets/Scripts' 'index.html' 'package.json'

echo "== 5 playtest"
hits playtest 'docs/playtest' '*bug*' '*playtest*' 'NEXT_SESSION.md'

echo "== 6 deploy"
hits build 'dist' 'Builds' 'build' 'vercel.json' 'netlify.toml' '.github/workflows'

echo "== 7 launch"
hits marketing 'marketing' '*trailer*' '*store*page*' '*key*art*'

echo "== git"
find . -maxdepth 4 -name node_modules -prune -o -name .git -print -prune 2>/dev/null | head -5 | sed 's/^/  repo           /'
git log --oneline -3 2>/dev/null | sed 's/^/  root-log       /' 
