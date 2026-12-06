#!/usr/bin/env python3
"""Render an exploration's lineage map.

Usage: render_index.py <idea-dir>

Scans <idea>/r*/round.json and writes <idea>/index.html. Rounds on the ancestor path of the
latest round or of the locked round are live; every other round is drawn as abandoned.
"""
import json, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent


def main():
    idea_dir = Path(sys.argv[1]).resolve()
    idea = json.loads((idea_dir / "idea.json").read_text(encoding="utf-8"))
    rounds = {}
    for f in sorted(idea_dir.glob("r[0-9]*/round.json")):
        rounds[f.parent.name] = json.loads(f.read_text(encoding="utf-8"))
    if not rounds:
        sys.exit(f"no rounds under {idea_dir}")

    depth = {}

    def d(rid):
        if rid not in depth:
            ps = [p["round"] for p in rounds[rid].get("parents", []) if p["round"] in rounds]
            depth[rid] = 1 + max(map(d, ps)) if ps else 0
        return depth[rid]

    def ancestors(rid, acc):
        if rid in rounds and rid not in acc:
            acc.add(rid)
            for p in rounds[rid].get("parents", []):
                ancestors(p["round"], acc)
        return acc

    latest = max(rounds)
    locked = (idea.get("locked") or {}).get("round") if idea.get("status") == "locked" else None
    live = ancestors(latest, set())
    if locked:
        live |= ancestors(locked, set())

    nodes = []
    for rid, r in rounds.items():
        opts = {o["id"]: o for o in r["options"]}
        up = (r.get("user_pick") or {}).get("options") or []
        cp = (r.get("claude_pick") or {}).get("option")
        show = opts.get(up[0] if up else cp)
        vis = (show or {}).get("visual") or {}
        state = "locked" if rid == locked else ("abandoned" if rid not in live else "")
        if rid == latest and not locked:
            state += " latest"
        nodes.append({
            "id": rid, "depth": d(rid), "title": r.get("title", ""), "parents": r.get("parents", []),
            "count": len(r["options"]), "variance": r.get("variance", ""),
            "pick": " + ".join(up), "claude": cp, "state": state.strip(),
            "thumb": f"{rid}/{vis['src']}" if vis.get("kind") in ("image", "svg") else None,
            "deck": f"{rid}/deck.html",
        })

    data = {"idea": idea, "rounds": nodes}
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    tpl = (SKILL / "assets" / "index-template.html").read_text(encoding="utf-8")
    out = idea_dir / "index.html"
    out.write_text(tpl.replace("/*__INDEX_DATA__*/", js), encoding="utf-8")
    print(f"{out} · {len(nodes)} rounds · live {sorted(live)}")


if __name__ == "__main__":
    main()
