#!/usr/bin/env python3
"""Build data for landscape-architect-team projects (see references/build.md).

  build_tool.py check <project> [zone-id | spec:<id> ...]   validate build data; exit 1 on any error
        (no ids: master, every spec and every zone; zone ids also check the kit specs those zones place)
  build_tool.py draw  <project> [zone-id ...]   level plans, interior plans and sections from build.json -> zones/<nn>-*/drawings/
  build_tool.py pack  <project>                 greybox OBJ (+ PNG preview), placements and rooms CSV, check.txt -> <project>/build/

Frame: plan metres, x east, y south (SVG frame, origin top-left), z up. OBJ output is right-handed
Y-up: (x, z, y_plan), so X east, Y up, Z south.
"""
import csv, glob, json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
NON_WALKABLE = {"water", "planting", "void", "roof"}
COL = {"floor": "#d9d6cc", "road": "#bdb9ae", "path": "#e6e1d3", "plaza": "#e6e1d3", "bridge": "#c9d3d6",
       "catwalk": "#c9d3d6", "terrain": "#cfd8c4", "water": "#9fc3d6", "planting": "#a9c49a", "void": "#ffffff",
       "roof": "#c4c0b8", "kit": "#2b8fa3", "oneoff": "#d9822b", "prop": "#7a6f9b"}


# ---------- geometry ----------
def spd(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

def pip(p, poly):
    x, y, inside, n = p[0], p[1], False, len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i][:2], poly[(i + 1) % n][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside

def seg_x(a, b, c, d):
    r = (b[0] - a[0], b[1] - a[1]); q = (d[0] - c[0], d[1] - c[1]); den = r[0] * q[1] - r[1] * q[0]
    if abs(den) < 1e-12: return None
    w = (c[0] - a[0], c[1] - a[1])
    t = (w[0] * q[1] - w[1] * q[0]) / den; s = (w[0] * r[1] - w[1] * r[0]) / den
    return (t, s) if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= s <= 1 + 1e-9 else None

def edges(poly):
    return [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]

def dist_to_poly(p, poly):
    return 0.0 if pip(p, poly) else min(spd(p, a, b) for a, b in edges(poly))

def touch_points(P, Q, tol=0.2):
    pts = [p for p in P if dist_to_poly(p, Q) <= tol] + [q for q in Q if dist_to_poly(q, P) <= tol]
    for a, b in edges(P):
        for c, d in edges(Q):
            x = seg_x(a, b, c, d)
            if x: pts.append((a[0] + x[0] * (b[0] - a[0]), a[1] + x[0] * (b[1] - a[1])))
    return pts

def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))

def plen(line):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(line, line[1:]))

def area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in edges(poly))) / 2

def obb(poly):
    """(long, short) side of the smallest box aligned with one of the polygon's edges: a room's w x d."""
    best = None
    for a, b in edges(poly):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-6: continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        us = [p[0] * ux + p[1] * uy for p in poly]; vs = [-p[0] * uy + p[1] * ux for p in poly]
        w, d = max(us) - min(us), max(vs) - min(vs)
        if best is None or w * d < best[0]: best = (w * d, max(w, d), min(w, d))
    return (best[1], best[2]) if best else (0, 0)

def openings_world(w):
    """Each wall opening as (opening, centre, unit along the wall, start point)."""
    out, start, line = [], 0.0, w.get("line", [])
    for a, b in zip(line, line[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1; ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for o in w.get("openings", []):
            s0 = float(o.get("at_m", -1)) - start
            if 0 <= s0 < L:
                c = s0 + float(o.get("width_m", 0)) / 2
                out.append((o, (a[0] + ux * c, a[1] + uy * c), (ux, uy), (a[0] + ux * s0, a[1] + uy * s0)))
        start += L
    return out

def facing(deg):
    t = math.radians(deg or 0)
    f = (round(math.sin(t), 12), round(-math.cos(t), 12))
    return f, (-f[1], f[0])   # front, right

def box(pos, w, d, deg):
    f, r = facing(deg)
    return [(pos[0] + r[0] * sx * w / 2 + f[0] * sy * d / 2, pos[1] + r[1] * sx * w / 2 + f[1] * sy * d / 2)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

def cut_intervals(poly, A, B):
    """Inside intervals [(u0, u1)] in metres along segment A->B."""
    L = math.hypot(B[0] - A[0], B[1] - A[1])
    us = [0.0, L]
    for a, b in edges(poly):
        x = seg_x(A, B, a, b)
        if x: us.append(x[0] * L)
    us = sorted(set(round(u, 6) for u in us)); out = []
    for u0, u1 in zip(us, us[1:]):
        m = (u0 + u1) / 2 / L
        if u1 - u0 > 1e-6 and pip((A[0] + m * (B[0] - A[0]), A[1] + m * (B[1] - A[1])), poly):
            if out and abs(out[-1][1] - u0) < 1e-6: out[-1] = (out[-1][0], u1)
            else: out.append((u0, u1))
    return out


# ---------- project ----------
def load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)

class Proj:
    def __init__(s, root):
        s.root = os.path.abspath(root)
        s.master = load(os.path.join(s.root, "master", "master.json"))
        s.b = s.master.get("build") or {}
        s.zones = {z["id"]: z for z in s.master.get("zones", [])}
        s.zdir = {}
        for zid in s.zones:
            hit = sorted(glob.glob(os.path.join(s.root, "zones", f"{zid}-*")))
            if hit: s.zdir[zid] = hit[0]
        s.specs = {}
        for f in glob.glob(os.path.join(s.root, "specialists", "*", "spec.json")):
            sp = load(f); s.specs[sp.get("id") or os.path.basename(os.path.dirname(f))] = (sp, os.path.dirname(f))
        s._cache = {}

    def zone(s, zid):
        if zid not in s._cache:
            d = s.zdir.get(zid); zj = b = None
            if d and os.path.exists(os.path.join(d, "zone.json")): zj = load(os.path.join(d, "zone.json"))
            if d and os.path.exists(os.path.join(d, "build.json")): b = load(os.path.join(d, "build.json"))
            s._cache[zid] = (zj or {}, b, d)
        return s._cache[zid]

    def levels(s, b):
        lv = {d["id"]: float(d["z"]) for d in s.b.get("datums", [])}
        lv.update({d["id"]: float(d["z"]) for d in (b or {}).get("levels", [])})
        return lv

    def std(s, *path, default=None):
        o = s.b
        for k in path:
            if not isinstance(o, dict) or k not in o: return default
            o = o[k]
        return o


def sz(s, lv):
    """Base z of an element: explicit z, else its level's datum."""
    return float(s["z"]) if "z" in s else lv.get(s.get("level"), 0.0)

def surf_z(s, p, lv):
    pts = s["polygon"]
    if all(len(q) >= 3 for q in pts):
        w = acc = 0.0
        for q in pts:
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d < 1e-6: return float(q[2])
            w += 1 / d ** 2; acc += q[2] / d ** 2
        return acc / w
    return sz(s, lv)

def walkable(s):
    return s.get("walkable", s.get("kind") not in NON_WALKABLE)

def find_variant(sp, name):
    """A spec variant by exact name, by its 'code', or by a code word in its name, e.g. 'G-7W' -> 'Luggage aisle (G-7W)'."""
    if not name: return None
    for test in (lambda v: v.get("name") == name, lambda v: v.get("code") == name,
                 lambda v: f"({name})" in v.get("name", "") or f"({name}," in v.get("name", ""),
                 lambda v: name in re.findall(r"[A-Za-z]+-[A-Za-z0-9]+", v.get("name", ""))):
        hit = [v for v in sp.get("variants", []) if test(v)]
        if hit: return hit[0]
    return None

def psize(P, zj, pl):
    if "size_m" in pl: return pl["size_m"]
    kind, _, rid = pl.get("ref", "").partition(":")
    if kind in ("kit", "oneoff") and rid in P.specs:
        sp = P.specs[rid][0]; v = find_variant(sp, pl.get("variant"))
        return v["size_m"] if v and "size_m" in v else sp.get("size_m")
    if kind == "prop":
        for pr in zj.get("props", []):
            if pr.get("id") == rid: return pr.get("size_m")
    return None

def pcentre(P, pl):
    """Plan centre of a placement's box: pos plus the spec's box_offset_m [x, y] (local frame: x to the right as seen
    looking at the front, y toward the front) when its origin is not the base centre."""
    off = pl.get("box_offset_m")
    kind, _, rid = pl.get("ref", "").partition(":")
    if off is None and kind in ("kit", "oneoff") and rid in P.specs:
        sp = P.specs[rid][0]; v = find_variant(sp, pl.get("variant"))
        if v and "box_offset_m" in v: off = v["box_offset_m"]
        elif v and "size_m" in v: off = None          # a variant with its own box is centred unless it says otherwise
        else: off = sp.get("box_offset_m")
    if not off: return pl["pos"]
    f, r = facing(pl.get("rot_deg", 0))          # r is the element's own right = the viewer's left
    return (pl["pos"][0] - r[0] * off[0] + f[0] * off[1], pl["pos"][1] - r[1] * off[0] + f[1] * off[1])

def wall_pieces(w):
    """Per segment: list of (a, b, s0, s1, z0, z1) solid pieces, s along the segment in metres."""
    base, top = float(w["base_z"]), float(w["top_z"]); out = []; start = 0.0
    line = w["line"]
    for a, b in zip(line, line[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); ops = []
        for o in w.get("openings", []):
            s0 = float(o["at_m"]) - start
            if 0 <= s0 < L: ops.append((s0, s0 + float(o["width_m"]), o))
        ops.sort(key=lambda t: t[0]); cur = 0.0
        for s0, s1, o in ops:
            if s0 > cur: out.append((a, b, cur, s0, base, top))
            sill, head = float(o.get("sill_m", 0)), float(o["head_m"])
            if sill > 0: out.append((a, b, s0, min(s1, L), base, base + sill))
            if base + head < top: out.append((a, b, s0, min(s1, L), base + head, top))
            cur = max(cur, s1)
        if cur < L: out.append((a, b, cur, L, base, top))
        start += L
    return out

def surfaces_at(b, p, z, lv, tol=0.3, ztol=0.1):
    return [s for s in b.get("surfaces", []) if dist_to_poly(p, s["polygon"]) <= tol
            and abs(surf_z(s, p, lv) - z) <= ztol]


# ---------- check ----------
def check(P, zids, sids=None):
    """sids None: every spec. Otherwise only those spec ids."""
    errs, warns = [], []
    m = P.b
    if not m: errs.append("master: no 'build' block in master.json"); return errs, warns
    for k in ("datums", "player", "standards"):
        if k not in m: errs.append(f"master: build.{k} missing")
    for k in ("height_m", "radius_m", "step_max_m", "slope_max_deg"):
        if k not in m.get("player", {}): errs.append(f"master: build.player.{k} missing")
    for sid in sorted(set(sids or []) - set(P.specs)): errs.append(f"spec {sid}: spec.json not found")
    for sid, (sp, d) in sorted(P.specs.items()):
        if sids is not None and sid not in sids: continue
        E = lambda msg: errs.append(f"spec {sid}: {msg}")
        s = sp.get("size_m")
        if not (isinstance(s, list) and len(s) == 3 and all(isinstance(x, (int, float)) for x in s)): E("size_m must be [w, d, h] numbers")
        for k in ("origin", "front"):
            if not sp.get(k): E(f"'{k}' missing")
        for mp in sp.get("moving_parts", []):
            for k in ("part", "motion", "pivot_m", "axis", "range", "duration_s"):
                if k not in mp: E(f"moving part '{mp.get('part', '?')}' lacks '{k}'")
        if not os.path.exists(os.path.join(d, "ortho.svg")): E("ortho.svg missing")
    for zid in zids:
        check_zone(P, zid, errs, warns)
    return errs, warns

def check_zone(P, zid, errs, warns):
    E = lambda msg: errs.append(f"zone {zid}: {msg}")
    W = lambda msg: warns.append(f"zone {zid}: {msg}")
    zj, b, d = P.zone(zid)
    if b is None: E("build.json missing"); return
    lv = P.levels(b)
    step = float(P.std("player", "step_max_m", default=0.3))
    zpoly = P.zones[zid].get("polygon")
    for k in ("surfaces", "walls", "vertical", "placements", "sections", "connections"):
        if k not in b: E(f"'{k}' missing")
    seen = set()
    for k in ("surfaces", "rooms", "walls", "structure", "volumes", "vertical", "placements", "sections", "connections"):
        for el in b.get(k, []):
            i = el.get("id")
            if not i: E(f"{k}: an entry has no id")
            elif i in seen: E(f"duplicate id {i}")
            seen.add(i)
            if "level" in el and el["level"] not in lv: E(f"{i}: unknown level '{el['level']}'")
    # surfaces
    for s in b.get("surfaces", []):
        if len(s.get("polygon", [])) < 3: E(f"{s.get('id')}: polygon needs 3+ points"); continue
        if "level" not in s: E(f"{s['id']}: level missing")
        if zpoly and dist_to_poly(centroid(s["polygon"]), zpoly) > 0.5: W(f"{s['id']}: centre lies outside the zone polygon")
    # walls
    dmin = P.std("standards", "door_min_m", default=[0.9, 2.1])
    for w in b.get("walls", []):
        if len(w.get("line", [])) < 2 or "top_z" not in w or "base_z" not in w or "thickness_m" not in w:
            E(f"{w.get('id')}: needs line, base_z, top_z, thickness_m"); continue
        L = plen(w["line"]); cum = [0.0]
        for a, bb in zip(w["line"], w["line"][1:]): cum.append(cum[-1] + math.hypot(bb[0] - a[0], bb[1] - a[1]))
        for o in w.get("openings", []):
            s0, s1 = float(o.get("at_m", -1)), float(o.get("at_m", -1)) + float(o.get("width_m", 0))
            if s0 < 0 or s1 > L + 1e-6 or "head_m" not in o: E(f"{w['id']}: opening at {o.get('at_m')} off the wall or lacks head_m"); continue
            if any(s0 < c < s1 for c in cum[1:-1]): E(f"{w['id']}: opening at {s0} spans a corner")
            if o.get("kind") == "door" and (o["width_m"] < dmin[0] or o["head_m"] < dmin[1]):
                W(f"{w['id']}: door {o['width_m']}x{o['head_m']} below door_min {dmin}")
    # vertical connectors
    std = P.b.get("standards", {})
    smin = float(std.get("stair_width_min_m", 1.0)); gmin = float(std.get("stair_going_min_m", 0.25))
    rmax = float(std.get("ramp_slope_max", 0.083)); link = {}
    for v in b.get("vertical", []):
        try:
            f, t = v["from"], v["to"]; z0, z1 = float(f["z"]), float(t["z"])
        except (KeyError, TypeError): E(f"{v.get('id')}: needs from/to with pos and z"); continue
        run = math.hypot(t["pos"][0] - f["pos"][0], t["pos"][1] - f["pos"][1]); rise = abs(z1 - z0)
        k = v.get("kind"); wd = float(v.get("width_m", 0))
        if k not in ("stair", "ramp", "escalator", "lift", "ladder"): E(f"{v['id']}: unknown kind '{k}'")
        if k in ("stair", "ramp", "escalator", "lift") and wd <= 0: E(f"{v['id']}: width_m missing")
        if k == "stair":
            n = int(v.get("steps", 0))
            if n <= 0: E(f"{v['id']}: steps missing")
            else:
                if rise / n > step + 1e-6: E(f"{v['id']}: riser {rise / n:.3f} m exceeds step_max {step}")
                if run / n < gmin: W(f"{v['id']}: going {run / n:.3f} m below {gmin}")
            if wd and wd < smin: E(f"{v['id']}: width {wd} below stair_width_min {smin}")
        if k == "ramp" and run and rise / run > rmax + 1e-6: E(f"{v['id']}: slope {rise / run:.3f} exceeds ramp_slope_max {rmax}")
        if k == "escalator" and run and math.degrees(math.atan2(rise, run)) > 35: W(f"{v['id']}: steeper than 35 deg")
        ends = []
        for tag, e in (("from", f), ("to", t)):
            hit = surfaces_at(b, e["pos"], float(e["z"]), lv)
            if not hit and not v.get("ends_outside"): E(f"{v['id']}: '{tag}' end lands on no surface at z {e['z']}")
            ends.append(hit)
        link[v["id"]] = ends
    # placements
    counts = {}
    for pl in b.get("placements", []):
        i = pl.get("id"); kind, _, rid = pl.get("ref", "").partition(":")
        if kind not in ("kit", "oneoff", "prop") or not rid: E(f"{i}: ref must be kit:<id>, oneoff:<id> or prop:<id>"); continue
        counts[(kind, rid)] = counts.get((kind, rid), 0) + 1
        if kind == "kit" and rid not in P.specs: E(f"{i}: kit '{rid}' has no spec")
        if kind == "oneoff" and rid not in P.specs: W(f"{i}: one-off '{rid}' spec not written yet (envelope unchecked)")
        if kind == "prop" and not any(p.get("id") == rid for p in zj.get("props", [])): E(f"{i}: zone.json props has no id '{rid}'")
        size = psize(P, zj, pl)
        if not size: E(f"{i}: no size (size_m on the placement, spec or prop)")
        if pl.get("variant") and kind in ("kit", "oneoff") and rid in P.specs and not find_variant(P.specs[rid][0], pl["variant"]):
            E(f"{i}: variant '{pl['variant']}' not found in spec {rid} (use its name or code)")
        if "pos" not in pl and "line" not in pl: E(f"{i}: needs pos or line"); continue
        if "level" not in pl: E(f"{i}: level missing"); continue
        if kind == "oneoff" and rid in P.specs and size:
            v = find_variant(P.specs[rid][0], pl["variant"]) if pl.get("variant") else None
            env, spec = pl.get("size_m") or size, (v.get("size_m") if v and v.get("size_m") else P.specs[rid][0].get("size_m"))   # the placed variant's box
            if spec and any(a > e * 1.05 for a, e in zip(spec, env)): E(f"{i}: spec size {spec} exceeds envelope {env}")
        p = pl.get("pos") or pl["line"][0]; z = sz(pl, lv)
        if zpoly and dist_to_poly(p, zpoly) > 0.5: W(f"{i}: outside the zone polygon (beyond 0.5 m)")
        if pl.get("mount", "floor") == "floor" and not surfaces_at(b, p, z, lv, tol=0.5, ztol=0.15):
            W(f"{i}: not on a surface at z {z:+.2f} (set mount if wall/ceiling/hung)")
    want = {}
    for k in zj.get("kit_used", []): want[("kit", k.get("kit"))] = want.get(("kit", k.get("kit")), 0) + int(k.get("count", 0))
    for k in ("surfaces", "walls", "structure", "volumes", "vertical"):
        for el in b.get(k, []):
            if el.get("prop"): counts[("prop", el["prop"])] = counts.get(("prop", el["prop"]), 0) + 1
    for p in zj.get("props", []):
        if not p.get("id"): E(f"zone.json prop '{p.get('type')}' has no id"); continue
        if p.get("placed_as"):       # the prop is built from a spec: count that spec's placements instead
            kind, _, rid = p["placed_as"].partition(":")
            want[(kind, rid)] = want.get((kind, rid), 0) + int(p.get("count", 0)) if kind == "kit" else int(p.get("count", 0))
        else: want[("prop", p["id"])] = int(p.get("count", 0))
    for key, n in want.items():
        if counts.get(key, 0) != n: E(f"{key[0]}:{key[1]} placed {counts.get(key, 0)}x, zone.json says {n}")
    # connections
    for c in b.get("connections", []):
        if not {"neighbor", "pos", "z", "width_m"} <= set(c): E(f"{c.get('id')}: needs neighbor, pos, z, width_m"); continue
        if not surfaces_at(b, c["pos"], float(c["z"]), lv, tol=0.5): E(f"{c['id']}: not on a surface at z {c['z']}")
        nb = P.zone(c["neighbor"])[1] if c["neighbor"] in P.zones else None
        if nb is not None:
            m = [o for o in nb.get("connections", []) if o.get("neighbor") == zid and "pos" in o
                 and math.hypot(o["pos"][0] - c["pos"][0], o["pos"][1] - c["pos"][1]) <= 1.0 and abs(float(o["z"]) - float(c["z"])) <= 0.1]
            if not m: E(f"{c['id']}: zone {c['neighbor']} has no matching connection within 1 m / 0.1 m")
            elif abs(float(m[0]["width_m"]) - float(c["width_m"])) > 0.5: W(f"{c['id']}: width differs from zone {c['neighbor']}")
    if not b.get("connections"): E("no connections: the zone cannot be entered")
    # walk graph
    walk = [s for s in b.get("surfaces", []) if walkable(s) and len(s.get("polygon", [])) >= 3]
    adj = {s["id"]: set() for s in walk}
    for i, A in enumerate(walk):
        for B in walk[i + 1:]:
            if any(abs(surf_z(A, p, lv) - surf_z(B, p, lv)) <= step for p in touch_points(A["polygon"], B["polygon"])):
                adj[A["id"]].add(B["id"]); adj[B["id"]].add(A["id"])
    for ends in link.values():
        ids = [s["id"] for e in ends for s in e if s["id"] in adj]
        for x in ids:
            adj[x].update(y for y in ids if y != x)
    seeds = {s["id"] for c in b.get("connections", []) if "pos" in c
             for s in surfaces_at(b, c["pos"], float(c["z"]), lv, tol=0.5) if s["id"] in adj}
    seen, todo = set(seeds), list(seeds)
    while todo:
        for y in adj[todo.pop()] - seen: seen.add(y); todo.append(y)
    for s in walk:
        if s["id"] not in seen and s.get("access") != "closed":
            W(f"{s['id']}: not reachable on foot from any connection (set access 'closed' if intended)")
    # rooms: every floor is divided into named rooms, each with a way in and headroom
    rooms = b.get("rooms", []); rid = {r.get("id"): r for r in rooms}
    head = float(P.std("player", "height_m", default=1.8)); stepm = float(P.std("player", "step_max_m", default=0.3))
    ways = [(c, float(w["base_z"]) + float(o.get("sill_m", 0))) for w in b.get("walls", []) for o, c, _, _ in openings_world(w)
            if o.get("kind") != "window" and float(o.get("sill_m", 0)) <= stepm]
    ways += [(v[e]["pos"], float(v[e]["z"])) for v in b.get("vertical", []) for e in ("from", "to") if "pos" in v.get(e, {})]
    for r in rooms:
        poly = r.get("polygon", [])
        if len(poly) < 3 or not r.get("name") or "level" not in r: E(f"{r.get('id')}: room needs name, level and a polygon"); continue
        z = sz(r, lv); c = centroid(poly)
        if not surfaces_at(b, c, z, lv, tol=0.5, ztol=0.15): E(f"{r['id']}: not on a floor surface at z {z:+.2f}")
        if "ceiling_z" not in r: E(f"{r['id']}: ceiling_z missing")
        elif float(r["ceiling_z"]) - z < head + 0.3 and r.get("access") != "closed":
            E(f"{r['id']}: ceiling {float(r['ceiling_z']) - z:.2f} m above the floor, under player height + 0.3")
        for o in r.get("open_to", []):
            if o not in rid: E(f"{r['id']}: open_to '{o}' is not a room id")
        entered = r.get("open_to") or any(dist_to_poly(p, poly) <= 0.6 and abs(zz - z) <= 0.3 for p, zz in ways)
        if not entered and r.get("access") != "closed": E(f"{r['id']}: no door, open side (open_to) or connector: how is it entered?")
    for i, A in enumerate(rooms):
        for B in rooms[i + 1:]:
            if A.get("level") == B.get("level") and len(A.get("polygon", [])) > 2 and len(B.get("polygon", [])) > 2 and \
               (pip(centroid(A["polygon"]), B["polygon"]) or pip(centroid(B["polygon"]), A["polygon"])):
                W(f"rooms {A['id']} and {B['id']} overlap")
    for s in b.get("surfaces", []):
        if s.get("kind") != "floor" or not walkable(s) or len(s.get("polygon", [])) < 3: continue
        mine = [r for r in rooms if r.get("level") == s.get("level") and len(r.get("polygon", [])) > 2 and pip(centroid(r["polygon"]), s["polygon"])]
        if not mine: E(f"{s['id']}: floor has no rooms (name and bound every space on it)"); continue
        cov = sum(area(r["polygon"]) for r in mine) / (area(s["polygon"]) or 1)
        if cov < 0.8: W(f"{s['id']}: rooms cover {cov:.0%} of the floor")
    for pv in b.get("plan_views", []):
        if pv.get("level") not in lv or not view_rooms(b, pv): E(f"plan view {pv.get('id')}: level or room patterns match no room")
    for lid in {r.get("level") for r in rooms}:
        lr = [r for r in rooms if r.get("level") == lid and len(r.get("polygon", [])) > 2]
        xs = [p[0] for r in lr for p in r["polygon"]]; ys = [p[1] for r in lr for p in r["polygon"]]
        if not lr or max(max(xs) - min(xs), max(ys) - min(ys)) <= 50: continue
        shown = {r["id"] for pv in b.get("plan_views", []) if pv.get("level") == lid for r in view_rooms(b, pv)}
        small = [r["id"] for r in lr if area(r["polygon"]) < 60 and r["id"] not in shown]
        if small: W(f"level {lid}: rooms under 60 m² on a {max(max(xs) - min(xs), max(ys) - min(ys)):.0f} m sheet need a plan_views close-up: {', '.join(small[:8])}{'…' if len(small) > 8 else ''}")
    for pl in b.get("placements", []):
        if pl.get("room"):
            if pl["room"] not in rid: E(f"{pl.get('id')}: room '{pl['room']}' not found")
            elif "pos" in pl and dist_to_poly(pl["pos"], rid[pl["room"]]["polygon"]) > 0.3: E(f"{pl['id']}: outside its room {pl['room']}")
    # sections cover every walkable level and every vertical connector
    secs = b.get("sections", [])
    if len(secs) < 2: E("needs at least 2 sections")
    covered, crossed = set(), set()
    for sc in secs:
        if len(sc.get("cut", [])) != 2 or "look_deg" not in sc: E(f"{sc.get('id')}: needs cut [[x,y],[x,y]] and look_deg"); continue
        A, B = sc["cut"]
        for s in walk:
            if cut_intervals(s["polygon"], A, B): covered.add(s.get("level"))
        L = math.hypot(B[0] - A[0], B[1] - A[1]); t = ((B[0] - A[0]) / L, (B[1] - A[1]) / L)
        n, _ = facing(sc["look_deg"]); depth = float(sc.get("depth_m", 20))
        for v in b.get("vertical", []):
            f, e = v["from"]["pos"], v["to"]["pos"]
            if seg_x(A, B, f, e): crossed.add(v["id"]); continue
            pr = [((p[0] - A[0]) * t[0] + (p[1] - A[1]) * t[1], (p[0] - A[0]) * n[0] + (p[1] - A[1]) * n[1]) for p in (f, e)]
            if all(-0.05 <= u <= L + 0.05 and -0.05 <= dd <= depth for u, dd in pr): crossed.add(v["id"])
    for l in sorted({s.get("level") for s in walk} - covered, key=str): E(f"level {l} appears in no section")
    for v in b.get("vertical", []):
        if v["id"] not in crossed: E(f"{v['id']}: shown in no section (cut through it or within depth_m)")
    if d and not glob.glob(os.path.join(d, "drawings", "*.svg")): W("no drawings yet (run draw)")


# ---------- svg ----------
def svg(view, body, out):
    x, y, w, h = view
    with open(out, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x:.2f} {y:.2f} {w:.2f} {h:.2f}" '
                f'font-family="Helvetica, Arial, sans-serif"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fbfaf7"/>'
                + "".join(body) + "</svg>")

def pts(poly): return " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in poly)

def txt(x, y, s, fs, anchor="middle", fill="#222", weight="normal"):
    s = str(s).replace("&", "&amp;").replace("<", "&lt;")
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{fs:.2f}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}">{s}</text>'

def walk_oneoff(P, pl):
    """A one-off with its own build parts: draw its envelope as a dashed outline so the parts show."""
    k, _, rid = pl.get("ref", "").partition(":")
    return k == "oneoff" and rid in P.specs and bool(P.specs[rid][0].get("build"))

def draw_plan(P, zid, zj, b, lid, z, out):
    lv = P.levels(b); zpoly = P.zones[zid].get("polygon") or [p for s in b["surfaces"] for p in s["polygon"]]
    xs = [p[0] for p in zpoly]; ys = [p[1] for p in zpoly]
    W0, H0 = max(xs) - min(xs), max(ys) - min(ys); mg = 0.1 * max(W0, H0)
    view = (min(xs) - mg, min(ys) - mg * 1.6, W0 + 2 * mg, H0 + 2.6 * mg)
    fs = max(view[2], view[3]) / 80; sw = fs / 10; o = []
    o.append(f'<polygon points="{pts(zpoly)}" fill="none" stroke="#888" stroke-width="{sw * 2}" stroke-dasharray="{fs} {fs / 2}"/>')
    on = lambda el: el.get("level") == lid
    taken, hidden = [], 0          # placement labels already drawn; crowded ones are skipped and counted
    for s in b.get("surfaces", []):
        if on(s):
            o.append(f'<polygon points="{pts(s["polygon"])}" fill="{COL.get(s.get("kind"), "#ddd")}" stroke="#777" stroke-width="{sw}"/>')
            c = centroid(s["polygon"]); o.append(txt(c[0], c[1], s["id"], fs * 0.9, fill="#555"))
    for v in b.get("volumes", []):
        if float(v["base_z"]) <= z + 0.05 < float(v["top_z"]):
            o.append(f'<polygon points="{pts(v["footprint"])}" fill="#8a8578" fill-opacity="0.18" stroke="#555" stroke-width="{sw * 2}"/>')
            c = centroid(v["footprint"]); o.append(txt(c[0], c[1] + fs, v["id"], fs * 0.8, fill="#444"))
    for st in b.get("structure", []):
        if st.get("kind") == "column" and float(st["base_z"]) <= z + 0.05 <= float(st["top_z"]):
            w, dd = st["size_m"][:2]; o.append(f'<polygon points="{pts(box(st["pos"], w, dd, st.get("rot_deg", 0)))}" fill="#333"/>')
    for w in b.get("walls", []):
        if on(w) or float(w["base_z"]) <= z + 0.05 < float(w["top_z"]):
            for a, bb, s0, s1, z0, z1 in wall_pieces(w):
                if z0 > z + 1.0: continue                          # lintel above the cut plane: doors read as gaps
                cutp = z0 <= z + 1.0 < z1                          # plan cut plane 1 m above the floor
                L = math.hypot(bb[0] - a[0], bb[1] - a[1]) or 1; ux, uy = (bb[0] - a[0]) / L, (bb[1] - a[1]) / L
                o.append(f'<line x1="{a[0] + ux * s0:.2f}" y1="{a[1] + uy * s0:.2f}" x2="{a[0] + ux * s1:.2f}" y2="{a[1] + uy * s1:.2f}" '
                         f'stroke="{"#1d1d1d" if cutp else "#6a8fb0"}" stroke-width="{float(w["thickness_m"]) * (1 if cutp else 0.35):.2f}"/>')
            m = w["line"][len(w["line"]) // 2]; o.append(txt(m[0], m[1] - fs * 0.6, w["id"], fs * 0.75, fill="#900"))
    for v in b.get("vertical", []):
        z0, z1 = sorted((float(v["from"]["z"]), float(v["to"]["z"])))
        if not (z0 - 0.05 <= z <= z1 + 0.05): continue
        f, t = v["from"]["pos"], v["to"]["pos"]
        if math.hypot(t[0] - f[0], t[1] - f[1]) < 0.1:          # lift or ladder: a shaft, drawn as a square with a cross
            wv = float(v.get("width_m", 1.0)); q = box(f, wv, wv, v.get("rot_deg", 0))
            o.append(f'<polygon points="{pts(q)}" fill="#fff" stroke="#2b6" stroke-width="{sw * 2}"/>'
                     f'<line x1="{q[0][0]:.2f}" y1="{q[0][1]:.2f}" x2="{q[2][0]:.2f}" y2="{q[2][1]:.2f}" stroke="#2b6" stroke-width="{sw}"/>'
                     f'<line x1="{q[1][0]:.2f}" y1="{q[1][1]:.2f}" x2="{q[3][0]:.2f}" y2="{q[3][1]:.2f}" stroke="#2b6" stroke-width="{sw}"/>')
            o.append(txt(f[0], f[1] - wv / 2 - fs * 0.3, f'{v["id"]} {v["kind"]} {v["from"]["z"]:+g}→{v["to"]["z"]:+g}', fs * 0.75, fill="#174")); continue
        L = math.hypot(t[0] - f[0], t[1] - f[1]) or 1
        nx, ny = -(t[1] - f[1]) / L, (t[0] - f[0]) / L; hw = float(v.get("width_m", 1)) / 2
        o.append(f'<polygon points="{pts([(f[0] + nx * hw, f[1] + ny * hw), (t[0] + nx * hw, t[1] + ny * hw), (t[0] - nx * hw, t[1] - ny * hw), (f[0] - nx * hw, f[1] - ny * hw)])}" '
                 f'fill="#fff" stroke="#2b6" stroke-width="{sw * 2}"/>')
        if v.get("kind") == "stair":
            n = int(v.get("steps", 1))
            for i in range(1, n):
                k = i / n; cx, cy = f[0] + (t[0] - f[0]) * k, f[1] + (t[1] - f[1]) * k
                o.append(f'<line x1="{cx + nx * hw:.2f}" y1="{cy + ny * hw:.2f}" x2="{cx - nx * hw:.2f}" y2="{cy - ny * hw:.2f}" stroke="#2b6" stroke-width="{sw / 2}"/>')
        o.append(f'<line x1="{f[0]:.2f}" y1="{f[1]:.2f}" x2="{t[0]:.2f}" y2="{t[1]:.2f}" stroke="#2b6" stroke-width="{sw * 1.5}" marker-end="url(#ar)"/>')
        o.append(txt((f[0] + t[0]) / 2 + nx * (hw + fs), (f[1] + t[1]) / 2 + ny * (hw + fs), f'{v["id"]} {v["kind"]} {v["from"]["z"]:+g}→{v["to"]["z"]:+g}', fs * 0.75, fill="#174"))
    for pl in b.get("placements", []):
        if not on(pl): continue
        kind = pl["ref"].split(":")[0]; s = psize(P, zj, pl) or [1, 1, 1]; c = COL.get(kind, "#555")
        if "line" in pl:
            o.append(f'<polyline points="{pts(pl["line"])}" fill="none" stroke="{c}" stroke-width="{max(float(s[0]), sw * 3):.2f}"/>')
            p = pl["line"][0]
        else:
            p = pcentre(P, pl)
            if walk_oneoff(P, pl):
                o.append(f'<polygon points="{pts(box(p, s[0], s[1], pl.get("rot_deg", 0)))}" fill="none" stroke="{c}" stroke-width="{sw * 2}" stroke-dasharray="{fs} {fs / 2}"/>')
            else: o.append(f'<polygon points="{pts(box(p, s[0], s[1], pl.get("rot_deg", 0)))}" fill="{c}" fill-opacity="0.75" stroke="#111" stroke-width="{sw / 2}"/>')
            fr, _ = facing(pl.get("rot_deg", 0))
            o.append(f'<line x1="{p[0]:.2f}" y1="{p[1]:.2f}" x2="{p[0] + fr[0] * s[1] / 2:.2f}" y2="{p[1] + fr[1] * s[1] / 2:.2f}" stroke="#fff" stroke-width="{sw}"/>')
        lx, ly = p[0], p[1] - max(s[1], 0.5) / 2 - fs * 0.2
        if all(abs(lx - a) > fs * 0.4 * (len(pl["id"]) + len(t_)) / 2 or abs(ly - b_) > fs * 0.8 for a, b_, t_ in taken):
            taken.append((lx, ly, pl["id"])); o.append(txt(lx, ly, pl["id"], fs * 0.65, fill=c))
        else: hidden += 1
    for c in b.get("connections", []):
        if abs(float(c["z"]) - z) <= 0.5:
            p = c["pos"]; o.append(f'<circle cx="{p[0]}" cy="{p[1]}" r="{fs}" fill="#e33" fill-opacity="0.85"/>')
            o.append(txt(p[0], p[1] + fs * 0.35, c["neighbor"], fs, fill="#fff", weight="bold"))
    for sc in b.get("sections", []):
        (ax, ay), (bx, by) = sc["cut"]; fr, _ = facing(sc["look_deg"])
        o.append(f'<line x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" stroke="#c0f" stroke-width="{sw * 2}" stroke-dasharray="{fs * 1.5} {fs / 2} {fs / 4} {fs / 2}"/>')
        for x, y in ((ax, ay), (bx, by)):
            o.append(f'<line x1="{x}" y1="{y}" x2="{x + fr[0] * fs * 2:.2f}" y2="{y + fr[1] * fs * 2:.2f}" stroke="#c0f" stroke-width="{sw * 2}" marker-end="url(#ar2)"/>')
            o.append(txt(x - fr[0] * fs, y - fr[1] * fs + fs * 0.35, sc["id"], fs * 1.2, fill="#a0c", weight="bold"))
    x0, y0 = view[0] + fs, view[1] + fs * 1.6
    o.append(txt(x0, y0, f"Zone {zid} · level {lid} · z {z:+.2f} m · plan cut at +1.0 m", fs * 1.3, "start", weight="bold"))
    if hidden: o.append(txt(x0, view[1] + view[3] - fs, f"{hidden} crowded placement labels omitted; every id is in build.json and build/placements.csv", fs * 0.7, "start", fill="#666"))
    bar = nice(view[2] / 5)
    o.append(f'<rect x="{x0}" y="{y0 + fs * 0.8}" width="{bar}" height="{fs / 3}" fill="#222"/>' + txt(x0 + bar + fs / 2, y0 + fs * 1.3, f"{bar:g} m", fs * 0.8, "start"))
    nx0 = view[0] + view[2] - fs * 2
    o.append(f'<polygon points="{nx0},{y0 - fs} {nx0 - fs / 2},{y0 + fs} {nx0 + fs / 2},{y0 + fs}" fill="#222"/>' + txt(nx0, y0 + fs * 2.2, "N", fs))
    defs = (f'<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0L10,5L0,10z" fill="#2b6"/></marker>'
            f'<marker id="ar2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0,0L10,5L0,10z" fill="#c0f"/></marker></defs>')
    svg(view, [defs] + o, out)

ROOM_COL = {"public": "#f2ede0", "staff": "#e2ecef", "service": "#ebe3ee", "closed": "#e6e6e6"}

def view_rooms(b, pv):
    import fnmatch
    return [r for r in b.get("rooms", []) if r.get("level") == pv.get("level") and any(fnmatch.fnmatch(r.get("id", ""), pat) for pat in pv.get("rooms", []))]

def draw_interior(P, zid, zj, b, lid, z, out, title=None):
    """Interior floor plan of one level: rooms with name, area, ceiling height and size, walls cut at +1 m,
    door operation symbols, windows, furniture and fixtures."""
    lv = P.levels(b); rooms = [r for r in b.get("rooms", []) if r.get("level") == lid and len(r.get("polygon", [])) > 2]
    if not rooms: return False
    xs = [p[0] for r in rooms for p in r["polygon"]]; ys = [p[1] for r in rooms for p in r["polygon"]]
    mg = 3.0; W0, H0 = max(xs) - min(xs) + 2 * mg, max(ys) - min(ys) + 2 * mg
    fs = max(W0, H0) / 75; sw = fs / 12
    view = (min(xs) - mg, min(ys) - mg - fs * 4, W0, H0 + fs * 7)
    inb = lambda p: view[0] - 1 <= p[0] <= view[0] + view[2] + 1 and view[1] - 1 <= p[1] <= view[1] + view[3] + 1
    o = []
    for s in b.get("surfaces", []):
        if s.get("level") == lid: o.append(f'<polygon points="{pts(s["polygon"])}" fill="#f7f5f0" stroke="#bbb" stroke-width="{sw}"/>')
    for r in rooms:
        o.append(f'<polygon points="{pts(r["polygon"])}" fill="{ROOM_COL.get(r.get("access"), "#efefef")}" stroke="#8a8578" stroke-width="{sw}" stroke-dasharray="{fs / 3} {fs / 5}"/>')
    for st in b.get("structure", []):
        if st.get("kind") == "column" and float(st["base_z"]) <= z + 0.05 <= float(st["top_z"]) and inb(st["pos"]):
            o.append(f'<polygon points="{pts(box(st["pos"], st["size_m"][0], st["size_m"][1], st.get("rot_deg", 0)))}" fill="#333"/>')
    for v in b.get("vertical", []):
        z0, z1 = sorted((float(v["from"]["z"]), float(v["to"]["z"])))
        f, t = v["from"]["pos"], v["to"]["pos"]
        if not (z0 - 0.05 <= z <= z1 + 0.05) or not (inb(f) or inb(t)): continue
        if math.hypot(t[0] - f[0], t[1] - f[1]) < 0.1:          # lift or ladder: a shaft, drawn as a square with a cross
            wv = float(v.get("width_m", 1.0)); q = box(f, wv, wv, v.get("rot_deg", 0))
            o.append(f'<polygon points="{pts(q)}" fill="#fff" stroke="#2b6" stroke-width="{sw * 2}"/>'
                     f'<line x1="{q[0][0]:.2f}" y1="{q[0][1]:.2f}" x2="{q[2][0]:.2f}" y2="{q[2][1]:.2f}" stroke="#2b6" stroke-width="{sw}"/>'
                     f'<line x1="{q[1][0]:.2f}" y1="{q[1][1]:.2f}" x2="{q[3][0]:.2f}" y2="{q[3][1]:.2f}" stroke="#2b6" stroke-width="{sw}"/>')
            o.append(txt(f[0], f[1] - wv / 2 - fs * 0.3, f'{v["id"]} {v["kind"]} {v["from"]["z"]:+g}→{v["to"]["z"]:+g}', fs * 0.6, fill="#174")); continue
        L = math.hypot(t[0] - f[0], t[1] - f[1]) or 1; nx, ny = -(t[1] - f[1]) / L, (t[0] - f[0]) / L; hw = float(v.get("width_m", 1)) / 2
        o.append(f'<polygon points="{pts([(f[0] + nx * hw, f[1] + ny * hw), (t[0] + nx * hw, t[1] + ny * hw), (t[0] - nx * hw, t[1] - ny * hw), (f[0] - nx * hw, f[1] - ny * hw)])}" fill="#fff" stroke="#2b6" stroke-width="{sw * 2}"/>')
        if v.get("kind") == "stair":
            n = int(v.get("steps", 1))
            for i in range(1, n):
                k = i / n; cx, cy = f[0] + (t[0] - f[0]) * k, f[1] + (t[1] - f[1]) * k
                o.append(f'<line x1="{cx + nx * hw:.2f}" y1="{cy + ny * hw:.2f}" x2="{cx - nx * hw:.2f}" y2="{cy - ny * hw:.2f}" stroke="#2b6" stroke-width="{sw / 2}"/>')
        o.append(f'<line x1="{f[0]:.2f}" y1="{f[1]:.2f}" x2="{t[0]:.2f}" y2="{t[1]:.2f}" stroke="#2b6" stroke-width="{sw * 1.5}" marker-end="url(#ar)"/>')
        o.append(txt((f[0] + t[0]) / 2, (f[1] + t[1]) / 2 - fs * 0.3, f'{v["id"]} {v["kind"]} {"up" if float(v["from"]["z"]) <= z + 0.05 and float(v["to"]["z"]) > z else "down"}', fs * 0.55, fill="#174"))
    taken, hidden = [], 0
    for pl in b.get("placements", []):
        if pl.get("level") != lid: continue
        p = pcentre(P, pl) if "pos" in pl else pl["line"][0]
        if not inb(p): continue
        kind = pl["ref"].split(":")[0]; s = psize(P, zj, pl) or [0.5, 0.5, 1]; c = COL.get(kind, "#555")
        if "line" in pl:
            o.append(f'<polyline points="{pts(pl["line"])}" fill="none" stroke="{c}" stroke-width="{max(float(s[0]), sw * 3):.2f}"/>'); continue
        if pl.get("mount") in ("ceiling", "hung") or walk_oneoff(P, pl):
            o.append(f'<polygon points="{pts(box(p, s[0], s[1], pl.get("rot_deg", 0)))}" fill="none" stroke="{c}" stroke-width="{sw}" stroke-dasharray="{fs / 4} {fs / 6}"/>'); continue
        o.append(f'<polygon points="{pts(box(p, s[0], s[1], pl.get("rot_deg", 0)))}" fill="{c}" fill-opacity="0.55" stroke="#222" stroke-width="{sw}"/>')
        fr, _ = facing(pl.get("rot_deg", 0))
        o.append(f'<line x1="{p[0]:.2f}" y1="{p[1]:.2f}" x2="{p[0] + fr[0] * s[1] / 2:.2f}" y2="{p[1] + fr[1] * s[1] / 2:.2f}" stroke="#fff" stroke-width="{sw * 1.5}"/>')
        lab = pl.get("label") or pl["id"]
        if all(abs(p[0] - a) > fs * 0.35 * (len(lab) + len(t_)) / 2 or abs(p[1] - b_) > fs * 0.7 for a, b_, t_ in taken):
            taken.append((p[0], p[1], lab)); o.append(txt(p[0], p[1] + fs * 0.2, lab, fs * 0.5, fill="#222"))
        else: hidden += 1
    for w in b.get("walls", []):
        if not (float(w["base_z"]) <= z + 1.0 < float(w["top_z"])): continue
        if not any(inb(p) for p in w["line"]):          # a long wall may cross the sheet with no vertex on it
            x0, y0, x1, y1 = view[0], view[1], view[0] + view[2], view[1] + view[3]
            edges = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
            if not any(seg_x(a, bb, e0, e1) for a, bb in zip(w["line"], w["line"][1:]) for e0, e1 in edges): continue
        th = float(w["thickness_m"])
        for a, bb, s0, s1, z0, z1 in wall_pieces(w):
            if z0 > z + 1.0: continue
            cutp = z0 <= z + 1.0 < z1
            L = math.hypot(bb[0] - a[0], bb[1] - a[1]) or 1; ux, uy = (bb[0] - a[0]) / L, (bb[1] - a[1]) / L
            col = "#1d1d1d" if cutp else "#6a8fb0"
            o.append(f'<line x1="{a[0] + ux * s0:.2f}" y1="{a[1] + uy * s0:.2f}" x2="{a[0] + ux * s1:.2f}" y2="{a[1] + uy * s1:.2f}" stroke="{col}" stroke-width="{max(th, sw * 3) * (1 if cutp else 0.4):.2f}"/>')
        for op, c, (ux, uy), st in openings_world(w):
            ob = float(w["base_z"]) + float(op.get("sill_m", 0)); oh = float(w["base_z"]) + float(op.get("head_m", 0))
            if not (ob - 0.05 <= z + 1.0 <= oh + 0.05) and not (abs(ob - z) <= 0.35 and oh > z + 1.0):
                continue                                   # the +1 m cut plane does not pass through this opening
            wd = float(op.get("width_m", 1)); nx, ny = -uy, ux
            kind = op.get("kind"); oper = op.get("operation") or ("swing" if kind == "door" else "slide" if kind == "shutter" else "open")
            lab = f'{wd:.2f}' + (f' sill {float(op.get("sill_m", 0)):.2f}' if float(op.get("sill_m", 0)) > 0 else "") + f' h {float(op.get("head_m", 0)):.2f}'
            o.append(txt(c[0] - nx * (th / 2 + fs * 0.55), c[1] - ny * (th / 2 + fs * 0.55), lab, fs * 0.42, fill="#355"))
            if kind == "window" or float(op.get("sill_m", 0)) > 0.3:
                for k in (-th / 4, th / 4):
                    o.append(f'<line x1="{st[0] + nx * k:.2f}" y1="{st[1] + ny * k:.2f}" x2="{st[0] + ux * wd + nx * k:.2f}" y2="{st[1] + uy * wd + ny * k:.2f}" stroke="#4a90c2" stroke-width="{sw * 1.5}"/>')
                continue
            e = (st[0] + ux * wd, st[1] + uy * wd)
            if oper == "swing":
                hx, hy = st; tip = (hx + nx * wd, hy + ny * wd)
                o.append(f'<line x1="{hx:.2f}" y1="{hy:.2f}" x2="{tip[0]:.2f}" y2="{tip[1]:.2f}" stroke="#c44" stroke-width="{sw * 2}"/>'
                         f'<path d="M{e[0]:.2f},{e[1]:.2f} A{wd:.2f},{wd:.2f} 0 0 1 {tip[0]:.2f},{tip[1]:.2f}" fill="none" stroke="#c44" stroke-width="{sw}" stroke-dasharray="{fs / 4} {fs / 6}"/>')
            elif oper in ("slide", "multi-slide", "telescope", "roll", "fold", "zigzag", "lift"):
                off = th / 2 + fs * 0.15
                o.append(f'<line x1="{st[0] + nx * off:.2f}" y1="{st[1] + ny * off:.2f}" x2="{e[0] + nx * off:.2f}" y2="{e[1] + ny * off:.2f}" stroke="#c44" stroke-width="{sw * 2.5}"/>'
                         f'<line x1="{e[0] + nx * off:.2f}" y1="{e[1] + ny * off:.2f}" x2="{e[0] + ux * wd * 0.8 + nx * off:.2f}" y2="{e[1] + uy * wd * 0.8 + ny * off:.2f}" stroke="#c44" stroke-width="{sw}" stroke-dasharray="{fs / 4} {fs / 6}"/>')
                o.append(txt(c[0] + nx * (off + fs * 0.7), c[1] + ny * (off + fs * 0.7), oper, fs * 0.45, fill="#a33"))
            else:
                o.append(f'<line x1="{st[0]:.2f}" y1="{st[1]:.2f}" x2="{e[0]:.2f}" y2="{e[1]:.2f}" stroke="#c44" stroke-width="{sw}" stroke-dasharray="{fs / 5} {fs / 5}"/>')
    for r in rooms:
        c = centroid(r["polygon"]); a_ = area(r["polygon"]); w_, d_ = obb(r["polygon"])
        k = max(0.45, min(1.0, math.sqrt(a_) / (fs * 9)))
        ch = float(r.get("ceiling_z", z)) - z
        hw = len(r["name"]) * fs * 0.85 * k * 0.29                    # keep the name on the sheet
        c = (min(max(c[0], view[0] + hw), view[0] + view[2] - hw), c[1])
        o.append(txt(c[0], c[1] - fs * 0.5 * k, r["name"], fs * 0.85 * k, weight="bold"))
        o.append(txt(c[0], c[1] + fs * 0.45 * k, f'{r["id"]} · {a_:.0f} m² · {w_:.1f} × {d_:.1f} · CH {ch:.1f}', fs * 0.55 * k, fill="#555"))
    x0, y0 = view[0] + fs * 0.5, view[1] + fs * 1.4
    o.append(f'<rect x="{view[0]:.2f}" y="{view[1]:.2f}" width="{view[2]:.2f}" height="{fs * 3.7:.2f}" fill="#fbfaf7" fill-opacity="0.94"/>')   # header band over anything spilling past the rooms
    o.append(txt(x0, y0, f"Zone {zid} · interior plan{' · ' + title if title else ''} · level {lid} · z {z:+.2f} m · cut at +1.0 m", fs * 1.1, "start", weight="bold"))
    bar = nice(view[2] / 5)
    o.append(f'<rect x="{x0}" y="{y0 + fs * 0.7}" width="{bar}" height="{fs / 3}" fill="#222"/>' + txt(x0 + bar + fs / 2, y0 + fs * 1.15, f"{bar:g} m", fs * 0.7, "start"))
    lg = [("#f2ede0", "public"), ("#e2ecef", "staff"), ("#ebe3ee", "service")]
    for i, (col, lab) in enumerate(lg):
        lx = x0 + bar + fs * 5 + i * fs * 6
        o.append(f'<rect x="{lx:.2f}" y="{y0 + fs * 0.45:.2f}" width="{fs:.2f}" height="{fs * 0.8:.2f}" fill="{col}" stroke="#888" stroke-width="{sw}"/>' + txt(lx + fs * 1.3, y0 + fs * 1.15, lab, fs * 0.6, "start"))
    o.append(txt(x0, y0 + fs * 2.1, "red: door leaf + swing / slide, fold, roll panels · blue double line: window · dashed outline: hung or ceiling item · white tick: front", fs * 0.55, "start", fill="#a33"))
    nxx = view[0] + view[2] - fs * 1.5
    o.append(f'<polygon points="{nxx},{y0 - fs * 0.8} {nxx - fs / 2},{y0 + fs * 0.8} {nxx + fs / 2},{y0 + fs * 0.8}" fill="#222"/>' + txt(nxx, y0 + fs * 1.8, "N", fs * 0.8))
    if hidden: o.append(txt(x0, view[1] + view[3] - fs * 0.5, f"{hidden} crowded labels omitted; every id is in build.json", fs * 0.55, "start", fill="#666"))
    defs = '<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0L10,5L0,10z" fill="#2b6"/></marker></defs>'
    svg(view, [defs] + o, out)
    return True

def draw_section(P, zid, zj, b, sc, out):
    lv = P.levels(b); A, B = sc["cut"]; L = math.hypot(B[0] - A[0], B[1] - A[1])
    t = ((B[0] - A[0]) / L, (B[1] - A[1]) / L); n, right = facing(sc["look_deg"]); depth = float(sc.get("depth_m", 20))
    flip = (t[0] * right[0] + t[1] * right[1]) < 0          # draw as the viewer sees it: right is right
    def pr(p):
        v = (p[0] - A[0], p[1] - A[1]); u = v[0] * t[0] + v[1] * t[1]
        return (L - u if flip else u), v[0] * n[0] + v[1] * n[1]
    U = lambda u: L - u if flip else u
    cut, far, labels, zs = [], [], [], []
    def rect(u0, u1, z0, z1, dst, fill, op=1.0, stroke="#111"):
        zs.extend((z0, z1)); dst.append(f'<rect x="{min(u0, u1):.2f}" y="{-max(z0, z1):.2f}" width="{abs(u1 - u0):.2f}" height="{abs(z1 - z0):.2f}" '
                                         f'fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="SW"/>')
    for s in b.get("surfaces", []):
        th = float(s.get("thickness_m", P.std("standards", "slab_m", default=0.3)))
        for u0, u1 in cut_intervals(s["polygon"], A, B):
            p0 = (A[0] + t[0] * u0, A[1] + t[1] * u0); p1 = (A[0] + t[0] * u1, A[1] + t[1] * u1)
            z0, z1 = surf_z(s, p0, lv), surf_z(s, p1, lv); zs.extend((z0, z1, z0 - th))
            fill = "#3a6fa0" if s.get("kind") == "water" else "#222"
            cut.append(f'<polygon points="{U(u0):.2f},{-z0:.2f} {U(u1):.2f},{-z1:.2f} {U(u1):.2f},{-(z1 - th):.2f} {U(u0):.2f},{-(z0 - th):.2f}" fill="{fill}"/>')
            labels.append(((U(u0) + U(u1)) / 2, max(z0, z1) + 0.4, s["id"], "#666"))
    for w in b.get("walls", []):
        th = float(w["thickness_m"])
        for a, bb, s0, s1, z0, z1 in wall_pieces(w):
            Lw = math.hypot(bb[0] - a[0], bb[1] - a[1]) or 1; ux, uy = (bb[0] - a[0]) / Lw, (bb[1] - a[1]) / Lw
            pa, pb = (a[0] + ux * s0, a[1] + uy * s0), (a[0] + ux * s1, a[1] + uy * s1)
            x = seg_x(A, B, pa, pb)
            if x:
                sin = abs(t[0] * uy - t[1] * ux) or 0.2; u = U(x[0] * L); hw = min(th / sin, 3 * th) / 2
                rect(u - hw, u + hw, z0, z1, cut, "#111")
            else:
                (ua, da), (ub, db) = pr(pa), pr(pb)
                if (0 < da <= depth or 0 < db <= depth) and not (max(ua, ub) < 0 or min(ua, ub) > L):
                    rect(max(0, min(ua, ub)), min(L, max(ua, ub)), z0, z1, far, "#d8d4ca", 0.6, "#777")
    for v in b.get("volumes", []):
        z0, z1 = float(v["base_z"]), float(v["top_z"]); iv = cut_intervals(v["footprint"], A, B)
        for u0, u1 in iv: rect(U(u0), U(u1), z0, z1, cut, "#8a8578", 0.35)
        shown = bool(iv)
        if not iv:
            pp = [pr(p) for p in v["footprint"]]
            if any(0 < dd <= depth for _, dd in pp) and not all(u < 0 for u, _ in pp) and not all(u > L for u, _ in pp):
                us = [min(max(u, 0), L) for u, _ in pp]; rect(min(us), max(us), z0, z1, far, "#e6e2d8", 0.7, "#888"); shown = True
        if shown:
            c = pr(centroid(v["footprint"]))[0]; labels.append((min(max(c, 0), L), z1 + 0.5, v["id"], "#444"))
    for st in b.get("structure", []):
        z0, z1 = float(st["base_z"]), float(st["top_z"])
        if st.get("kind") == "column":
            u, dd = pr(st["pos"]); w = float(st["size_m"][0])
            if abs(dd) <= w / 2 and -w <= u <= L + w: rect(u - w / 2, u + w / 2, z0, z1, cut, "#111")
            elif 0 < dd <= depth and 0 <= u <= L: rect(u - w / 2, u + w / 2, z0, z1, far, "#bbb", 0.6, "#777")
        elif "line" in st and all(len(p) == 3 for p in st["line"]):   # raked member: [x, y, z] points
            pp = [(pr(p), p[2]) for p in st["line"]]
            if any(-1 <= dd <= depth for (_, dd), _ in pp):
                zs.extend(z for _, z in pp)
                d = " ".join(f"{'M' if i == 0 else 'L'}{u:.2f},{-z:.2f}" for i, ((u, _), z) in enumerate(pp))
                far.append(f'<path d="{d}" fill="none" stroke="#666" stroke-width="SW2"/>')
        elif "line" in st:
            pp = [pr(p) for p in st["line"]]; h = float(st["size_m"][-1])
            if any(abs(dd) <= depth for _, dd in pp):
                us = [min(max(u, 0), L) for u, _ in pp]; w = float(st["size_m"][0])
                if max(us) - min(us) < w: us = [sum(us) / len(us) - w / 2, sum(us) / len(us) + w / 2]
                rect(min(us), max(us), z1 - h, z1, far, "#999", 0.6, "#555")
        elif "polygon" in st:                                  # roof, canopy, slab-like structure
            iv = cut_intervals(st["polygon"], A, B)
            for u0, u1 in iv: rect(U(u0), U(u1), z0, z1, cut, "#6b6559", 0.35)
            if not iv:
                pp = [pr(p) for p in st["polygon"]]
                if any(0 < dd <= depth for _, dd in pp):
                    us = [min(max(u, 0), L) for u, _ in pp]; rect(min(us), max(us), z0, z1, far, "#cfcabd", 0.6, "#888")
    for v in b.get("vertical", []):
        (uf, df), (ut, dt) = pr(v["from"]["pos"]), pr(v["to"]["pos"]); zf, zt = float(v["from"]["z"]), float(v["to"]["z"])
        hit = seg_x(A, B, v["from"]["pos"], v["to"]["pos"]) or (-0.05 <= df <= depth and -0.05 <= dt <= depth)
        if not hit: continue
        col = "#1a7a3a"; zs.extend((zf, zt))
        if v.get("kind") == "stair":
            k = max(int(v.get("steps", 1)), 1); d = [f"M{uf:.2f},{-zf:.2f}"]
            for i in range(k):
                d.append(f"L{uf + (ut - uf) * i / k:.2f},{-(zf + (zt - zf) * (i + 1) / k):.2f}")
                d.append(f"L{uf + (ut - uf) * (i + 1) / k:.2f},{-(zf + (zt - zf) * (i + 1) / k):.2f}")
            cut.append(f'<path d="{" ".join(d)}" fill="none" stroke="{col}" stroke-width="SW2"/>')
        elif v.get("kind") == "lift":
            rect(uf - 1, uf + 1, min(zf, zt), max(zf, zt) + 3, far, "#cfe8d6", 0.7, col)
        else:
            cut.append(f'<line x1="{uf:.2f}" y1="{-zf:.2f}" x2="{ut:.2f}" y2="{-zt:.2f}" stroke="{col}" stroke-width="SW2"/>')
        labels.append(((uf + ut) / 2, max(zf, zt) + 0.6, v["id"], col))
    for pl in b.get("placements", []):
        s = psize(P, zj, pl)
        if not s: continue
        z = sz(pl, lv); kind = pl["ref"].split(":")[0]; c = COL.get(kind, "#555")
        if "line" in pl:
            pp = [pr(p) for p in pl["line"]]
            if any(-1 <= dd <= depth for _, dd in pp):
                us = [min(max(u, 0), L) for u, _ in pp]; w = max(float(s[0]), 0.1)
                if max(us) - min(us) < w: us = [sum(us) / len(us) - w / 2, sum(us) / len(us) + w / 2]   # runs toward the viewer
                rect(min(us), max(us), z, z + float(s[-1]), far, c, 0.5, c)
            continue
        u, dd = pr(pcentre(P, pl)); f, r = facing(pl.get("rot_deg", 0))
        if kind == "oneoff" and pl["ref"][7:] in P.specs and P.specs[pl["ref"][7:]][0].get("build"):   # walkable one-off: its parts are drawn, the envelope is a dashed outline
            tt = (-t[0], -t[1]) if flip else t
            wu = abs(s[0] * (r[0] * tt[0] + r[1] * tt[1])) + abs(s[1] * (f[0] * tt[0] + f[1] * tt[1]))
            if -max(s[0], s[1]) / 2 <= dd <= depth and -wu <= u <= L + wu:
                zs.extend((z, z + float(s[2])))
                cut.append(f'<rect x="{u - wu / 2:.2f}" y="{-(z + float(s[2])):.2f}" width="{wu:.2f}" height="{float(s[2]):.2f}" fill="none" stroke="{c}" stroke-width="SW" stroke-dasharray="1 0.6"/>')
                labels.append((u, z + float(s[2]) + 0.3, pl["id"] + " envelope", c))
            continue
        tt = (-t[0], -t[1]) if flip else t
        wu = abs(s[0] * (r[0] * tt[0] + r[1] * tt[1])) + abs(s[1] * (f[0] * tt[0] + f[1] * tt[1]))
        if -max(s[0], s[1]) / 2 <= dd <= depth and -wu <= u <= L + wu:
            rect(u - wu / 2, u + wu / 2, z, z + float(s[2]), cut if abs(dd) <= max(s[0], s[1]) / 2 else far, c, 0.8 if abs(dd) < 2 else 0.4, c)
            if dd < depth / 2: labels.append((u, z + float(s[2]) + 0.3, pl["id"], c))
    if not zs: zs = [0, 5]
    zmin, zmax = min(zs) - 1.5, max(zs) + 3
    fs = max(L, zmax - zmin) / 75; sw = fs / 10
    o = [x.replace('"SW"', f'"{sw:.3f}"').replace('"SW2"', f'"{sw * 3:.3f}"') for x in far + cut]
    dat = sorted({(k, z) for k, z in lv.items() if zmin < z < zmax}, key=lambda t: t[1])
    for k, z in dat:
        o.insert(0, f'<line x1="{-fs * 6:.2f}" y1="{-z:.2f}" x2="{L:.2f}" y2="{-z:.2f}" stroke="#4a90c2" stroke-width="{sw}" stroke-dasharray="{fs} {fs / 2}"/>')
        o.append(txt(-fs * 6, -z - fs * 0.3, f"{k} {z:+.2f}", fs * 0.8, "start", fill="#2a6a9a"))
    taken, hidden = [], 0
    for x, y, s, c in labels:
        if all(abs(x - a) > fs * 0.42 * (len(s) + len(t_)) / 2 or abs(y - b_) > fs * 0.9 for a, b_, t_ in taken):
            taken.append((x, y, s)); o.append(txt(x, -y, s, fs * 0.75, fill=c))
        else: hidden += 1
    if hidden: o.append(txt(-fs * 6, -zmin - fs * 0.4, f"{hidden} crowded labels omitted", fs * 0.6, "start", fill="#666"))
    floor = [z for k, z in dat] or [0]; zf = min(floor, key=lambda z: abs(z))
    ph = float(P.std("player", "height_m", default=1.8)); px = fs * 2
    o.append(f'<rect x="{px:.2f}" y="{-(zf + ph * 0.82):.2f}" width="{ph * 0.25:.2f}" height="{ph * 0.82:.2f}" fill="#e33"/>'
             f'<circle cx="{px + ph * 0.125:.2f}" cy="{-(zf + ph * 0.91):.2f}" r="{ph * 0.09:.2f}" fill="#e33"/>' + txt(px + ph * 0.6, -(zf + ph), f"player {ph:g} m", fs * 0.6, "start", fill="#e33"))
    o.append(txt(-fs * 6, -zmax + fs * 1.2, f"{sc.get('kind', 'section').title()} {sc['id']} · zone {zid} · looking {sc['look_deg']}° · depth {depth:g} m · 1 unit = 1 m",
                 fs * 1.1, "start", weight="bold"))
    bar = nice(L / 5)
    o.append(f'<rect x="{L - bar:.2f}" y="{-zmin - fs:.2f}" width="{bar:.2f}" height="{fs / 3:.2f}" fill="#222"/>' + txt(L - bar - fs / 2, -zmin - fs * 0.6, f"{bar:g} m", fs * 0.8, "end"))
    svg((-fs * 7, -zmax, L + fs * 8, zmax - zmin), o, out)

def nice(x):
    return max([v for v in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if v <= max(x, 1)])

def render(svgf):
    try:
        subprocess.run([os.path.join(HERE, "render_svg.sh"), svgf, svgf[:-4] + ".png", "2000"], check=True, capture_output=True)
    except Exception as e:
        print(f"  render failed for {svgf}: {e}")

def draw(P, zids):
    for zid in zids:
        zj, b, d = P.zone(zid)
        if b is None: print(f"zone {zid}: no build.json, skipped"); continue
        out = os.path.join(d, "drawings"); os.makedirs(out, exist_ok=True); lv = P.levels(b)
        used = sorted({el["level"] for k in ("surfaces", "placements", "walls") for el in b.get(k, []) if el.get("level") in lv}, key=lambda k: lv[k])
        files = []
        for lid in used:
            f = os.path.join(out, f"plan-{lid}.svg"); draw_plan(P, zid, zj, b, lid, lv[lid], f); files.append(f)
        for lid in sorted({r["level"] for r in b.get("rooms", []) if r.get("level") in lv}, key=lambda k: lv[k]):
            f = os.path.join(out, f"interior-{lid}.svg")
            if draw_interior(P, zid, zj, b, lid, lv[lid], f): files.append(f)
        for pv in b.get("plan_views", []):                # close-up interior sheets of a few rooms
            if pv.get("level") not in lv: continue
            sub = dict(b, rooms=view_rooms(b, pv))
            f = os.path.join(out, f"interior-{pv['level']}-{pv['id']}.svg")
            if draw_interior(P, zid, zj, sub, pv["level"], lv[pv["level"]], f, pv.get("title")): files.append(f)
        for sc in b.get("sections", []):
            f = os.path.join(out, f"{sc.get('kind', 'section')}-{sc['id']}.svg"); draw_section(P, zid, zj, b, sc, f); files.append(f)
        for f in files: render(f)
        print(f"zone {zid}: {len(files)} drawings -> {os.path.relpath(out, P.root)}")


# ---------- greybox ----------
class Obj:
    def __init__(s): s.v, s.f = [], []
    def face(s, ps, up=None):
        i0 = len(s.v) + 1; s.v.extend(ps); s.f.append(list(range(i0, i0 + len(ps))))
    def g(s, name, mtl): s.f.append(f"g {name}\nusemtl {mtl}")
    def prism(s, poly, z0, z1, ztop=None):
        poly = [p[:2] for p in poly]
        if len(poly) > 2 and poly[0] == poly[-1]: poly = poly[:-1]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in edges(poly))
        idx = list(range(len(poly)))
        if area > 0: idx.reverse()           # y-south plan: area < 0 is CCW seen from above
        ztop = ztop or [z1] * len(poly)
        top = [(poly[i][0], ztop[i], poly[i][1]) for i in idx]; bot = [(poly[i][0], z0, poly[i][1]) for i in idx]
        s.face(top); s.face(bot[::-1])
        n = len(idx)
        for k in range(n):
            a, b = k, (k + 1) % n
            s.face([bot[a], bot[b], top[b], top[a]])
    def write(s, path, mtllib):
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# greybox, metres, right-handed Y-up (X east, Z south)\nmtllib {mtllib}\n")
            for v in s.v: f.write(f"v {v[0]:.3f} {v[1]:.3f} {v[2]:.3f}\n")
            for x in s.f: f.write((x if isinstance(x, str) else "f " + " ".join(map(str, x))) + "\n")

MTL = {"surface": (0.80, 0.79, 0.75), "wall": (0.55, 0.55, 0.55), "structure": (0.35, 0.35, 0.38), "volume": (0.70, 0.68, 0.62),
       "vertical": (0.30, 0.65, 0.40), "kit": (0.17, 0.56, 0.64), "oneoff": (0.85, 0.51, 0.17), "prop": (0.48, 0.44, 0.61), "water": (0.4, 0.6, 0.8),
       "ceiling": (0.90, 0.90, 0.88)}

def greybox_zone(P, zid, o, cutaway=False):
    """cutaway: leave out roof surfaces and roof framing, for the preview render."""
    zj, b, _ = P.zone(zid); lv = P.levels(b); slab = float(P.std("standards", "slab_m", default=0.3))
    for s in b.get("surfaces", []):
        if cutaway and s.get("kind") == "roof": continue
        th = float(s.get("thickness_m", slab)); poly = s["polygon"]
        ztop = [surf_z(s, p, lv) for p in poly] if all(len(p) >= 3 for p in poly) else None
        z = sz(s, lv); o.g(f"z{zid}_surface_{s['id']}", "water" if s.get("kind") == "water" else "surface")
        o.prism(poly, (min(ztop) if ztop else z) - th, z, ztop)
    for r in b.get("rooms", []):
        if cutaway or "ceiling_z" not in r or r.get("ceiling") == "open" or len(r.get("polygon", [])) < 3: continue
        o.g(f"z{zid}_ceiling_{r['id']}", "ceiling"); cz = float(r["ceiling_z"]); o.prism(r["polygon"], cz, cz + 0.05)
    for w in b.get("walls", []):
        o.g(f"z{zid}_wall_{w['id']}", "wall"); th = float(w["thickness_m"])
        for a, bb, s0, s1, z0, z1 in wall_pieces(w):
            L = math.hypot(bb[0] - a[0], bb[1] - a[1]) or 1; ux, uy = (bb[0] - a[0]) / L, (bb[1] - a[1]) / L
            nx, ny = -uy * th / 2, ux * th / 2; p0 = (a[0] + ux * s0, a[1] + uy * s0); p1 = (a[0] + ux * s1, a[1] + uy * s1)
            o.prism([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)], z0, z1)
    for st in b.get("structure", []):
        if cutaway and st.get("kind") in ("roof", "truss", "beam", "canopy"): continue
        o.g(f"z{zid}_structure_{st['id']}", "structure"); z0, z1 = float(st["base_z"]), float(st["top_z"])
        if st.get("kind") == "column": o.prism(box(st["pos"], st["size_m"][0], st["size_m"][1], st.get("rot_deg", 0)), z0, z1)
        elif "line" in st:
            w, h = float(st["size_m"][0]), float(st["size_m"][-1])
            for a, bb in zip(st["line"], st["line"][1:]):
                L = math.hypot(bb[0] - a[0], bb[1] - a[1]) or 1; nx, ny = -(bb[1] - a[1]) / L * w / 2, (bb[0] - a[0]) / L * w / 2
                o.prism([(a[0] + nx, a[1] + ny), (bb[0] + nx, bb[1] + ny), (bb[0] - nx, bb[1] - ny), (a[0] - nx, a[1] - ny)], z1 - h, z1)
        elif "polygon" in st: o.prism(st["polygon"], z0, z1)
    for v in b.get("volumes", []):
        o.g(f"z{zid}_volume_{v['id']}", "volume"); o.prism(v["footprint"], float(v["base_z"]), float(v["top_z"]))
    for v in b.get("vertical", []):
        o.g(f"z{zid}_vertical_{v['id']}", "vertical")
        f, t = v["from"]["pos"], v["to"]["pos"]; zf, zt = float(v["from"]["z"]), float(v["to"]["z"])
        if zf > zt: f, t, zf, zt = t, f, zt, zf
        L = math.hypot(t[0] - f[0], t[1] - f[1]) or 1; ux, uy = (t[0] - f[0]) / L, (t[1] - f[1]) / L
        hw = float(v.get("width_m", 0.6)) / 2; nx, ny = -uy * hw, ux * hw
        quad = lambda a, c: [(a[0] + nx, a[1] + ny), (c[0] + nx, c[1] + ny), (c[0] - nx, c[1] - ny), (a[0] - nx, a[1] - ny)]
        k = v.get("kind")
        if k == "stair":
            n = max(int(v.get("steps", 1)), 1)
            for i in range(n):
                a = (f[0] + ux * L * i / n, f[1] + uy * L * i / n); c = (f[0] + ux * L * (i + 1) / n, f[1] + uy * L * (i + 1) / n)
                o.prism(quad(a, c), zf, zf + (zt - zf) * (i + 1) / n)
        elif k in ("ramp", "escalator"):
            o.prism(quad(f, t), zf - 0.3, None, [zf, zt, zt, zf])
        elif k == "lift":
            o.prism(box(f, hw * 2, hw * 2, 0), zf, zt + 3)
        else:
            o.prism(box(f, hw * 2, 0.1, v.get("rot_deg", 0)), zf, zt)
    zj = P.zone(zid)[0]
    for pl in b.get("placements", []):
        s = psize(P, zj, pl)
        if not s: continue
        kind, _, rid = pl["ref"].partition(":"); z = sz(pl, lv)
        if kind == "oneoff" and rid in P.specs and P.specs[rid][0].get("build"): continue   # walkable one-off: its parts are modelled, not its envelope
        o.g(f"z{zid}_{kind}_{pl['id']}", kind)
        if "line" in pl:
            w, h = float(s[0]), float(s[-1])
            for a, bb in zip(pl["line"], pl["line"][1:]):
                L = math.hypot(bb[0] - a[0], bb[1] - a[1]) or 1; nx, ny = -(bb[1] - a[1]) / L * w / 2, (bb[0] - a[0]) / L * w / 2
                o.prism([(a[0] + nx, a[1] + ny), (bb[0] + nx, bb[1] + ny), (bb[0] - nx, bb[1] - ny), (a[0] - nx, a[1] - ny)], z, z + h)
        else:
            o.prism(box(pcentre(P, pl), float(s[0]), float(s[1]), pl.get("rot_deg", 0)), z, z + float(s[2]))

def preview(o, out, title, size=2000):
    """Axonometric cutaway PNG of a greybox: painter's algorithm with flat shading (needs Pillow)."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("  Pillow not installed: no preview"); return
    el = math.radians(35); F = (math.sqrt(0.5), math.sqrt(0.5))      # camera in the south-west, looking north-east and down
    R = (F[1], -F[0])
    V = (F[0] * math.cos(el), F[1] * math.cos(el), -math.sin(el)); Up = (F[0] * math.sin(el), F[1] * math.sin(el), math.cos(el))
    def proj(v):                                           # v = (x, z_up, y_south) in OBJ space -> (u, v, depth)
        X, Y, Z = v[0], -v[2], v[1]
        return X * R[0] + Y * R[1], X * Up[0] + Y * Up[1] + Z * Up[2], X * V[0] + Y * V[1] + Z * V[2]
    light = (-0.4, 0.8, -0.45); ln = math.sqrt(sum(c * c for c in light)); light = [c / ln for c in light]
    faces, mtl = [], "surface"
    for x in o.f:
        if isinstance(x, str): mtl = x.split("usemtl ")[-1].strip(); continue
        vs = [o.v[i - 1] for i in x]
        n = [0.0, 0.0, 0.0]
        for i, a in enumerate(vs):
            b = vs[(i + 1) % len(vs)]
            n[0] += (a[1] - b[1]) * (a[2] + b[2]); n[1] += (a[2] - b[2]) * (a[0] + b[0]); n[2] += (a[0] - b[0]) * (a[1] + b[1])
        nl = math.sqrt(sum(c * c for c in n)) or 1
        shade = 0.55 + 0.45 * abs(sum(n[k] / nl * light[k] for k in range(3)))
        pr = [proj(v) for v in vs]
        faces.append((sum(p[2] for p in pr) / len(pr), [(p[0], p[1]) for p in pr], tuple(int(255 * min(1, c * shade)) for c in MTL.get(mtl, (0.7, 0.7, 0.7)))))
    if not faces: return
    us = [p[0] for f in faces for p in f[1]]; vs_ = [p[1] for f in faces for p in f[1]]
    W = max(us) - min(us) or 1; H = max(vs_) - min(vs_) or 1; k = (size - 80) / max(W, H)
    img = Image.new("RGB", (int(W * k) + 80, int(H * k) + 120), (251, 250, 247)); d = ImageDraw.Draw(img)
    for _, poly, col in sorted(faces, key=lambda f: -f[0]):
        d.polygon([(40 + (p[0] - min(us)) * k, 80 + (max(vs_) - p[1]) * k) for p in poly], fill=col, outline=(60, 60, 60))
    d.text((40, 30), title, fill=(30, 30, 30))
    img.save(out)

def pack(P):
    out = os.path.join(P.root, "build"); os.makedirs(os.path.join(out, "zones"), exist_ok=True)
    with open(os.path.join(out, "greybox.mtl"), "w", encoding="utf-8") as f:
        for k, c in MTL.items(): f.write(f"newmtl {k}\nKd {c[0]} {c[1]} {c[2]}\n\n")
    allo = Obj(); rows = []; zids = [z for z in P.zones if P.zone(z)[1] is not None]
    for zid in zids:
        o = Obj(); greybox_zone(P, zid, o); greybox_zone(P, zid, allo)
        o.write(os.path.join(out, "zones", f"{zid}.obj"), "../greybox.mtl")
        cut = Obj(); greybox_zone(P, zid, cut, cutaway=True)
        preview(cut, os.path.join(out, "zones", f"{zid}.png"), f"Zone {zid} greybox · cutaway: roof and roof framing hidden")
        zj, b, _ = P.zone(zid); lv = P.levels(b)
        for pl in b.get("placements", []):
            s = psize(P, zj, pl) or ["", "", ""]; p = pl.get("pos") or pl.get("line", [[None, None]])[0]
            rows.append([zid, pl["id"], pl["ref"], pl.get("variant", ""), pl.get("state", ""), pl.get("level", ""), p[0], p[1],
                         sz(pl, lv), pl.get("rot_deg", 0), *s[:3], pl.get("mount", "floor"), json.dumps(pl["line"]) if "line" in pl else ""])
    rrows = []
    for zid in zids:
        zj, b, _ = P.zone(zid); lv = P.levels(b)
        for r in b.get("rooms", []):
            if len(r.get("polygon", [])) < 3: continue
            z = sz(r, lv); w_, d_ = obb(r["polygon"]); n = sum(1 for pl in b.get("placements", []) if pl.get("room") == r["id"])
            rrows.append([zid, r["id"], r["name"], r.get("level", ""), z, r.get("ceiling_z", ""), round(area(r["polygon"]), 1), round(w_, 2), round(d_, 2),
                          r.get("use", ""), r.get("access", ""), r.get("floor", ""), r.get("walls", ""), r.get("ceiling", ""), r.get("light", ""), n, ";".join(r.get("open_to", []))])
    with open(os.path.join(out, "rooms.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["zone", "id", "name", "level", "z", "ceiling_z", "area_m2", "long_m", "short_m", "use", "access", "floor", "walls", "ceiling", "light", "furniture", "open_to"]); w.writerows(rrows)
    allo.write(os.path.join(out, "greybox.obj"), "greybox.mtl")
    with open(os.path.join(out, "placements.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["zone", "id", "ref", "variant", "state", "level", "x", "y", "z", "rot_deg", "w", "d", "h", "mount", "line"]); w.writerows(rows)
    errs, warns = check(P, list(P.zones))
    with open(os.path.join(out, "check.txt"), "w", encoding="utf-8") as f:
        f.write(f"{len(errs)} errors, {len(warns)} warnings\n\n" + "\n".join(["ERROR " + e for e in errs] + ["WARN  " + w for w in warns]) + "\n")
    print(f"build/: greybox.obj ({len(allo.v)} verts), {len(zids)} zone OBJs, placements.csv ({len(rows)} rows), rooms.csv ({len(rrows)} rooms), check.txt ({len(errs)} errors, {len(warns)} warnings)")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("check", "draw", "pack"):
        print(__doc__); sys.exit(2)
    P = Proj(sys.argv[2]); args = sys.argv[3:]
    sids = [a[5:] for a in args if a.startswith("spec:")]; zids = [a for a in args if not a.startswith("spec:")]
    if not args: zids, sids = list(P.zones), None
    elif zids:
        sids = sids + [pl["ref"][4:] for z in zids for pl in (P.zone(z)[1] or {}).get("placements", []) if pl.get("ref", "").startswith("kit:")]
    if sys.argv[1] == "check":
        errs, warns = check(P, zids, sids)
        for e in errs: print("ERROR", e)
        for w in warns: print("WARN ", w)
        print(f"{len(errs)} errors, {len(warns)} warnings"); sys.exit(1 if errs else 0)
    if sys.argv[1] == "draw": draw(P, zids)
    if sys.argv[1] == "pack": pack(P)

if __name__ == "__main__":
    main()
