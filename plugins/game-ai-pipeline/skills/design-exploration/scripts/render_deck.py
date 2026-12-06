#!/usr/bin/env python3
"""Render a round's deck from its round.json.

Usage: render_deck.py <idea>/<rNN> [--bundle]

Reads <idea>/idea.json and <idea>/<rNN>/round.json, validates them, computes weighted totals,
and writes <rNN>/deck.html (images by relative path). --bundle also writes deck.bundle.html
with every image embedded (JPEG, max 1600 px). Uses <idea>/deck-template.html when present,
else the skill's assets/deck-template.html.
Exit 1 on errors (printed as ERROR lines); WARN lines flag content over the length limits.
"""
import base64, io, json, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
LIMITS = {"idea": 70, "oneliner": 18, "delta": 30, "open_question": 25}  # words
LIST_LIMITS = {"traits": 5, "pros": 3, "cons": 3}


def words(s):
    return len(str(s or "").split())


def weighted(opt, criteria):
    total = sum(c["weight"] for c in criteria)
    return sum(opt["scores"][c["key"]] * c["weight"] for c in criteria) / total


def load_round(idea_dir, rid):
    return json.loads((idea_dir / rid / "round.json").read_text(encoding="utf-8"))


def data_uri(path):
    if path.suffix.lower() == ".svg":
        return "data:image/svg+xml;base64," + base64.b64encode(path.read_bytes()).decode()
    from PIL import Image
    img = Image.open(path).convert("RGB")
    img.thumbnail((1600, 1600))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    bundle = "--bundle" in sys.argv
    rdir = Path(args[0]).resolve()
    idea_dir = rdir.parent
    idea = json.loads((idea_dir / "idea.json").read_text(encoding="utf-8"))
    rnd = json.loads((rdir / "round.json").read_text(encoding="utf-8"))
    crit = idea["criteria"]
    errors, warns = [], []

    ids = [o["id"] for o in rnd["options"]]
    if len(set(ids)) != len(ids):
        errors.append("duplicate option ids")
    for o in rnd["options"]:
        for c in crit:
            v = o.get("scores", {}).get(c["key"])
            if not isinstance(v, int) or not 1 <= v <= 5:
                errors.append(f"{o['id']}: score '{c['key']}' must be an integer 1-5 (got {v!r})")
        vis = o.get("visual") or {"kind": "none"}
        if vis["kind"] in ("image", "svg") and not (rdir / vis["src"]).is_file():
            errors.append(f"{o['id']}: visual file missing: {vis['src']}")
        if vis["kind"] == "mermaid" and not vis.get("code"):
            errors.append(f"{o['id']}: mermaid visual has no code")
        for k, n in LIMITS.items():
            if words(o.get(k)) > n:
                warns.append(f"{o['id']}: {k} is {words(o.get(k))} words (limit {n})")
        for k, n in LIST_LIMITS.items():
            if len(o.get(k) or []) > n:
                warns.append(f"{o['id']}: {k} has {len(o[k])} items (limit {n})")
    if errors:
        sys.exit("\n".join("ERROR " + e for e in errors))

    totals = {o["id"]: round(weighted(o, crit), 2) for o in rnd["options"]}
    top = max(ids, key=lambda i: totals[i])
    cp = rnd.get("claude_pick") or {}
    if cp.get("option") not in ids:
        errors.append(f"claude_pick.option {cp.get('option')!r} is not an option id")
    elif totals[cp["option"]] < totals[top] and not cp.get("overrule"):
        errors.append(f"claude_pick {cp['option']} ({totals[cp['option']]}) is below top scorer {top} ({totals[top]}): write claude_pick.overrule")
    if totals.get(cp.get("option")) == totals[top]:
        top = cp["option"]  # a tie with the pick is not an overrule
    for ref in [cp.get("runner_up")] + list((rnd.get("head_to_head") or {}).get("options", [])):
        if ref and ref not in ids:
            errors.append(f"unknown option id {ref!r} in claude_pick/head_to_head")
    for ref in (rnd.get("user_pick") or {}).get("options", []):
        if ref not in ids:
            errors.append(f"user_pick option {ref!r} is not an option id")

    parents = []
    for p in rnd.get("parents", []):
        try:
            prnd = load_round(idea_dir, p["round"])
            po = next(o for o in prnd["options"] if o["id"] == p["option"])
        except (FileNotFoundError, StopIteration):
            errors.append(f"parent {p['round']}/{p['option']} not found")
            continue
        vis = po.get("visual") or {}
        img = f"../{p['round']}/{vis['src']}" if vis.get("kind") in ("image", "svg") else None
        parents.append({**p, "title": po["title"], "image": img})
    if errors:
        sys.exit("\n".join("ERROR " + e for e in errors))

    data = {"idea": idea, "round": rnd, "parents": parents, "totals": totals, "top": top}
    tpl_path = idea_dir / "deck-template.html"
    tpl = (tpl_path if tpl_path.exists() else SKILL / "assets" / "deck-template.html").read_text(encoding="utf-8")

    def write(name, payload):
        js = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
        (rdir / name).write_text(tpl.replace("/*__DECK_DATA__*/", js), encoding="utf-8")
        print(rdir / name)

    write("deck.html", data)
    if bundle:
        cache = {}

        def embed(rel):
            path = (rdir / rel).resolve()
            if path not in cache:
                cache[path] = data_uri(path)
            return cache[path]

        b = json.loads(json.dumps(data))
        for o in b["round"]["options"]:
            if (o.get("visual") or {}).get("kind") in ("image", "svg"):
                o["visual"]["src"] = embed(o["visual"]["src"])
        for p in b["parents"]:
            if p["image"]:
                p["image"] = embed(p["image"])
        write("deck.bundle.html", b)
    for w in warns:
        print("WARN " + w)
    print(f"top {top} {totals[top]} · claude {cp['option']} {totals[cp['option']]}")


if __name__ == "__main__":
    main()
