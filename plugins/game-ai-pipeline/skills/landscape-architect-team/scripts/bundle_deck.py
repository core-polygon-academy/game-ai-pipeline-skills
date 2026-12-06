#!/usr/bin/env python3
"""Embed every local image of a deck into one HTML file.

Usage: bundle_deck.py <index.html> [out.html]
Raster images become JPEG (max 1600 px, quality 82) data URIs; SVGs are embedded as-is.
Writes <index>.bundle.html next to the input by default.
"""
import base64, io, re, sys
from pathlib import Path
from PIL import Image

MAX_PX, QUALITY = 1600, 82


def data_uri(path: Path) -> str:
    if path.suffix.lower() == ".svg":
        return "data:image/svg+xml;base64," + base64.b64encode(path.read_bytes()).decode()
    img = Image.open(path).convert("RGB")
    img.thumbnail((MAX_PX, MAX_PX))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=QUALITY, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def main() -> None:
    src = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name(src.stem + ".bundle.html")
    html = src.read_text(encoding="utf-8")
    cache, missing = {}, []

    def swap(m: re.Match) -> str:
        ref = m.group(2)
        if re.match(r"^(data:|https?:|//|#)", ref):
            return m.group(0)
        path = (src.parent / ref.split("?")[0]).resolve()
        if not path.exists() or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".svg"}:
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg"}:
                missing.append(ref)
            return m.group(0)
        if path not in cache:
            cache[path] = data_uri(path)
        return m.group(1) + cache[path] + m.group(3)

    html = re.sub(r'((?:src|href|xlink:href)=["\'])([^"\']+)(["\'])', swap, html)
    html = re.sub(r'(url\(["\']?)([^"\')]+)(["\']?\))', swap, html)
    out.write_text(html, encoding="utf-8")
    print(f"{out} {out.stat().st_size / 1e6:.1f} MB, {len(cache)} images embedded")
    for ref in missing:
        print(f"missing: {ref}", file=sys.stderr)
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
