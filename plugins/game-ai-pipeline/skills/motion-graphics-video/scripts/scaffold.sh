#!/usr/bin/env bash
# Scaffold a video project: copies the composition template, installs gsap + playwright, smoke-renders the example.
#   scaffold.sh <project-dir> [--no-install]
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
dst="${1:?project dir}"; install=1; [ "${2:-}" = "--no-install" ] && install=0
[ -e "$dst/comp/lib/engine.js" ] && { echo "$dst already has a composition; not overwriting" >&2; exit 1; }
mkdir -p "$dst"
cp -R "$SKILL/template/comp" "$SKILL/template/tools" "$dst/"
[ -e "$dst/.gitignore" ] || cp "$SKILL/template/gitignore" "$dst/.gitignore"
mkdir -p "$dst"/{design/refs,design/styleframes,bibles,plates,cutouts/characters,cutouts/props,cutouts/fx,capture,audio/bgm,audio/sfx,audio/vo,scripts,frames,renders,tmp}
cp "$SKILL/scripts/key.py" "$SKILL/scripts/beats.py" "$SKILL/scripts/contact.sh" "$dst/scripts/"
chmod +x "$dst"/tools/*.sh "$dst"/tools/*.py "$dst"/scripts/*.sh "$dst"/scripts/*.py
if [ $install = 1 ]; then
  (cd "$dst/tools" && npm install --silent && npx playwright install chromium >/dev/null)
  (cd "$dst" && node tools/render.mjs --from 0 --to 30 --out frames/smoke --workers 2 && tools/encode.sh frames/smoke renders/test/smoke.mp4 && rm -rf frames/smoke)
fi
echo "scaffolded $dst"
