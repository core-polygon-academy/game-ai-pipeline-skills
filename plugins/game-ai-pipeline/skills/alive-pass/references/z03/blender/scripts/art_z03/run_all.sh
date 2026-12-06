#!/bin/sh
# ART-Z03 pipeline: textures -> Blender art pass (saves blender/central-city_ART-Z03.blend) -> AO bake -> textured GLB.
# Run from the central-city folder:  sh blender/scripts/art_z03/run_all.sh [--no-tex] [--ao-samples N]
set -e
# Blender 4.5: $BLENDER, else `blender` on PATH, else the macOS app.
B="${BLENDER:-$(command -v blender 2>/dev/null || echo "/Applications/Blender 4.5.app/Contents/MacOS/Blender")}"
TEX=1; AO=256
while [ $# -gt 0 ]; do
  case "$1" in
    --no-tex) TEX=0; shift ;;
    --ao-samples) AO="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
if [ "$TEX" = 1 ]; then
  python3 blender/scripts/art_z03/tex_gen.py
  python3 blender/scripts/art_z03/tex_ai.py      # AI-sourced detail (blender/art/z03/ai_src) over the procedural sets
fi
"$B" -b blender/central-city_T-020.blend --python blender/scripts/art_z03/ART-Z03_build.py -- run 2>&1 | grep -E "^ART-Z03|Traceback|Error:" | grep -v "Not freed" || true
"$B" -b blender/central-city_ART-Z03.blend --python blender/scripts/art_z03/ART-Z03_bake.py -- "$AO" 2>&1 | grep -E "^ART-Z03|Traceback|Error:" | grep -v "Not freed" || true
"$B" -b blender/central-city_ART-Z03.blend --python blender/scripts/art_z03/ART-Z03_export.py 2>&1 | grep -E "^ART-Z03|Traceback|Error:" | grep -v "Not freed" || true
