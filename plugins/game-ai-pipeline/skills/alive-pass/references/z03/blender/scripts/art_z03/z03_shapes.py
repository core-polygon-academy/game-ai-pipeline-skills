"""ART-Z03 moulded-shape helpers for the prop polish pass (z03_model3.py, z03_model.py props).

All builders write into an MB (z03_model.MB) in the frame M given (local X right, Y depth, Z up).
Face frames F (face_frame) put local X along the face to the viewer's right, Y up the face and Z out
of it, so panel details are laid out as (u, v) on the face and stand proud along +Z.
"""
import math

from mathutils import Matrix, Vector


def rounded_rect(hx, hy, r, segs=3):
    """CCW outline of a rectangle (half sizes hx, hy) with corner radius r; always 4 * (segs + 1) points"""
    r = max(min(r, hx - 1e-4, hy - 1e-4), 1e-4)
    out = []
    for cx, cy, a0 in ((hx - r, -hy + r, -90), (hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180)):
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def at(M, x=0.0, y=0.0, z=0.0):
    m = M.copy()
    m.translation = M @ Vector((x, y, z))
    return m


def loft(mb, M, rings, key, top=None, bottom=None):
    """rings: [(z, outline)] bottom to top, outlines with equal point counts; side quads face outward"""
    pts = [[M @ Vector((x, y, z)) for x, y in ol] for z, ol in rings]
    n = len(rings[0][1])
    for (za, _), (zb, _), A, Bv in zip(rings[:-1], rings[1:], pts[:-1], pts[1:]):
        if abs(zb - za) < 1e-7 and all((a - b).length < 1e-7 for a, b in zip(A, Bv)):
            continue
        axis = M @ Vector((0, 0, (za + zb) / 2))
        for i in range(n):
            j = (i + 1) % n
            mb.face([A[i], A[j], Bv[j], Bv[i]], key, inside=axis)
    if top:
        z = rings[-1][0]
        mb.face(pts[-1], top, inside=M @ Vector((0, 0, z - 1.0)))
    if bottom:
        z = rings[0][0]
        mb.face(list(reversed(pts[0])), bottom, inside=M @ Vector((0, 0, z + 1.0)))


def soft_box(mb, M, hx, hy, z0, z1, r, key, rt=0.0, rb=0.0, top="same", bottom=None, segs=3, tsegs=3):
    """moulded shell: plan corners rounded by r, top edge rounded by rt, bottom edge by rb (quarter circles)"""
    top = key if top == "same" else top
    rings = []
    if rb > 1e-4:
        for i in range(tsegs + 1):
            a = math.radians(90 * i / tsegs)
            inset = rb * (1 - math.sin(a))
            rings.append((z0 + rb * (1 - math.cos(a)), inset))
    else:
        rings.append((z0, 0.0))
    if rt > 1e-4:
        for i in range(tsegs + 1):
            a = math.radians(90 * i / tsegs)
            rings.append((z1 - rt + rt * math.sin(a), rt * (1 - math.cos(a))))
    else:
        rings.append((z1, 0.0))
    outl = [(z, rounded_rect(hx - d, hy - d, max(r - d, 0.004), segs)) for z, d in rings]
    loft(mb, M, outl, key, top=top, bottom=bottom)


def face_frame(M, origin, right, up):
    """world frame on a face of M: origin / right / up in M-local coordinates; Z = right x up (out of the face)"""
    R = M.to_3x3()
    x = (R @ Vector(right)).normalized()
    y = (R @ Vector(up)).normalized()
    z = x.cross(y).normalized()
    F = Matrix((x, y, z)).transposed().to_4x4()
    F.translation = M @ Vector(origin)
    return F


def plate(mb, F, u, v, w, h, d0, d1, key, r=0.0, side=None, segs=2):
    """rounded-rect slab on a face: centre (u, v), size w x h, from depth d0 to d1 out of the face"""
    ol = rounded_rect(w / 2, h / 2, r, segs) if r > 1e-4 else [(w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2)]
    loft(mb, at(F, u, v, 0), [(d0, ol), (d1, ol)], side or key, top=key)


def frame_ring(mb, F, u, v, w, h, lip, d, key, r=0.0, inner_d=0.0, segs=2):
    """bezel: rounded frame `lip` wide around a w x h opening, standing d proud; the opening's floor at inner_d"""
    M = at(F, u, v, 0)
    outer = rounded_rect(w / 2 + lip, h / 2 + lip, r + lip * 0.6, segs)
    inner = rounded_rect(w / 2, h / 2, max(r, 0.004), segs)
    po = [[M @ Vector((x, y, z)) for x, y in outer] for z in (0.0, d)]
    pi = [[M @ Vector((x, y, z)) for x, y in inner] for z in (inner_d, d)]
    c = M @ Vector((0, 0, d / 2))
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        mb.face([po[0][i], po[0][j], po[1][j], po[1][i]], key, inside=c)                 # outer wall
        mb.face([pi[0][i], pi[0][j], pi[1][j], pi[1][i]], key, toward=c)                 # inner wall
        mb.face([po[1][i], po[1][j], pi[1][j], pi[1][i]], key, toward=M @ Vector((0, 0, d + 1)))


def vent(mb, F, u, v, w, h, n, back="composite_black", slat="composite_black", d=0.012):
    """vent grille: dark backing plate with n slanted slats"""
    plate(mb, F, u, v, w, h, 0.0, 0.003, back, r=0.01)
    step = h / n
    for k in range(n):
        vv = v - h / 2 + step * (k + 0.5)
        m = at(F, u, vv, 0.003 + d / 2) @ Matrix.Rotation(math.radians(-35), 4, "X")
        mb.box(m, (w * 0.92, step * 0.55, d), slat)


def stripes(mb, F, u, v, w, h, n, key, slant=0.6, d=0.0015):
    """n diagonal bands across a w x h field (painted, 1.5 mm proud); slant = horizontal shift per unit height;
    key may be a list (one per band, back to back) or one key (bands with gaps)"""
    keys = key if isinstance(key, list) else [key] * n
    run = w - slant * h                        # bottom-edge span; the slant carries the bands across the rest
    pitch = run / n
    bw = pitch if isinstance(key, list) else pitch * 0.45
    x_start = u - w / 2
    out = F @ Vector((u, v, d + 1))
    for k, kk in enumerate(keys):
        x0 = x_start + k * pitch
        a = F @ Vector((x0, v - h / 2, d))
        b = F @ Vector((x0 + bw, v - h / 2, d))
        c = F @ Vector((x0 + bw + slant * h, v + h / 2, d))
        e = F @ Vector((x0 + slant * h, v + h / 2, d))
        mb.face([a, b, c, e], kk, toward=out)


def arrow(mb, F, u, v, s, key, d, up=True):
    """LED arrow (stem + head) s tall, pointing up the face (or down)"""
    sg = 1 if up else -1
    n = F @ Vector((0, 0, d + 1))
    q = lambda x, y: F @ Vector((u + x, v + sg * y, d))
    mb.face([q(-0.12 * s, -0.5 * s), q(0.12 * s, -0.5 * s), q(0.12 * s, 0.05 * s), q(-0.12 * s, 0.05 * s)], key, toward=n)
    mb.face([q(-0.38 * s, 0.05 * s), q(0.38 * s, 0.05 * s), q(0.0, 0.5 * s)], key, toward=n)


def cross(mb, F, u, v, s, key, d):
    n = F @ Vector((0, 0, d + 1))
    for ang in (45, -45):
        R = Matrix.Rotation(math.radians(ang), 3, "Z")
        pts = [R @ Vector((x, y, 0)) for x, y in ((-0.5 * s, -0.09 * s), (0.5 * s, -0.09 * s), (0.5 * s, 0.09 * s), (-0.5 * s, 0.09 * s))]
        mb.face([F @ Vector((u + p.x, v + p.y, d + (0.0005 if ang < 0 else 0))) for p in pts], key, toward=n)


def seam(mb, F, u0, v0, u1, v1, key="composite_black", width=0.006, d=0.0015):
    """panel joint line from (u0, v0) to (u1, v1), drawn as a thin strip just proud of the face"""
    a, b = Vector((u0, v0)), Vector((u1, v1))
    t = (b - a)
    if t.length < 1e-6:
        return
    t.normalize()
    nn = Vector((-t.y, t.x)) * width / 2
    pts = [a - nn, b - nn, b + nn, a + nn]
    mb.face([F @ Vector((p.x, p.y, d)) for p in pts], key, toward=F @ Vector((0, 0, d + 1)))


def panel_outline(mb, F, u, v, w, h, key="composite_black", width=0.006, d=0.0015):
    """rectangular panel joint (service door outline)"""
    x0, x1, y0, y1 = u - w / 2, u + w / 2, v - h / 2, v + h / 2
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        seam(mb, F, *a, *b, key=key, width=width, d=d)


def button_grid(mb, F, u, v, cols, rows, pitch, size, key, d0, d1, accent=None):
    """keypad: cols x rows rounded buttons centred on (u, v); accent = (index, key) for one coloured key"""
    for i in range(rows):
        for j in range(cols):
            k = i * cols + j
            kk = accent[1] if accent and k == accent[0] else key
            plate(mb, F, u + (j - (cols - 1) / 2) * pitch, v + ((rows - 1) / 2 - i) * pitch, size, size, d0, d1, kk,
                  r=size * 0.25, segs=1)


# screens atlas cells (u0, v0, u1, v1): blender/art/z03/tex/screens_col.png, built by tex_ai.py from ai_src/screen_*.png
SCREEN_CELLS = {"tvm": (0.0, 0.0, 0.375, 1.0), "map": (0.375, 0.0, 0.75, 1.0),
                "gate": (0.75, 0.5, 1.0, 1.0), "vend": (0.75, 0.375, 1.0, 0.5)}


def screen(mb, F, u, v, w, h, cell, d, key="screens"):
    """lit screen quad on a face, mapped to one cell of the screens atlas"""
    u0, v0, u1, v1 = SCREEN_CELLS[cell]
    pts = [F @ Vector((u - w / 2, v - h / 2, d)), F @ Vector((u + w / 2, v - h / 2, d)),
           F @ Vector((u + w / 2, v + h / 2, d)), F @ Vector((u - w / 2, v + h / 2, d))]
    mb.face(pts, key, toward=F @ Vector((u, v, d + 1)), uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
