"""What carries the wheels: bogies, springs, arms, girders and brackets, fixed to the
hull. Each maker takes the side `g` (see `regear.Side`) and the wheels it holds, from
the front, as (z, y, radius), and adds its parts in the frame of `gearparts.py`.

`g.mid`, `g.inn` and `g.out` are the belt's middle and edges, `g.face` and `g.back` the
outer and inner faces of the road wheels, `g.wall(z, y)` is where the hull's side is,
`g.top(z)` and `g.low(z)` the belt's inner line above and below.
"""

import numpy as np

from gearparts import CAMO, DARK, HOLE, PAINT, RUBBER, RUST, STEEL, WOOD, boss, coil, head, hull, leaves, link, quarter, ribbon, ring, slab, split, studs, volute
from shapes import box, join, rod


def _mean(a, b, t=0.5):
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _axle(g, z, y, to, r=0.03):
    """An axle from an arm's plane into the wheel."""
    g.add(boss(z, y, r, to[0], to[1], 7), PAINT, 0.7)


def _foot(g, z, y, half, high, to, tip=0.7, bolts=4):
    """A bracket that stands out from the hull, its foot bolted on."""
    x = g.wall(z, y)
    g.add(slab([(z - half * 1.25, y - high), (z + half * 1.25, y - high), (z + half * 1.25, y + high), (z - half * 1.25, y + high)], x - 0.02, x + 0.018), PAINT, 0.9)
    g.add(slab([(z - half * tip, y - high * 0.8), (z + half * tip, y - high * 0.8), (z + half * tip, y + high * 0.8), (z - half * tip, y + high * 0.8)], x, to), PAINT, 1.0)
    if bolts and g.q > 0.6:
        g.add(join(*[head(z + a * half * 1.05, y + b * high * 0.75, x + 0.016) for a in (-1, 1) for b in np.linspace(-1, 1, max(2, bolts // 2))]), PAINT, 0.8)


# --- bogies with leaf springs -------------------------------------------------

def skoda(g, w, rise=2.6, count=9, arch=False, tube=0.20, bar=None, cast=True, armour=False):
    """Škoda's bogie of LT vz. 35: four small wheels in two pairs. A cast bracket on the
    hull holds two arms, each with a pair of wheels on a beam, and two packs of leaf
    springs that slope from the bracket's head down to the pairs. With `arch` the packs
    are one long bow, as on the Turán."""
    (a, b), (c, d) = (w[0], w[1]), (w[-2], w[-1])
    r, h = w[0][2], w[0][1]
    pa, pb = ((a[0] + b[0]) / 2, h), ((c[0] + d[0]) / 2, h)
    zc, wide = (pa[0] + pb[0]) / 2, abs(pa[0] - pb[0]) / 2
    top = min(h + r * rise, g.top(zc) - 0.07)
    s = 1 if pa[0] > pb[0] else -1
    x0, x1 = g.mid - 0.02, g.face + 0.012
    # Beams that join the wheels of a pair, outside of them.
    for p, (u, v) in ((pa, (a, b)), (pb, (c, d))):
        g.add(link((u[0], h), (v[0], h), r * tube, r * tube, x1, x1 + 0.032, 8), PAINT, 1.0)
        g.add(boss(p[0], h, r * 0.34, g.mid - 0.05, x1 + 0.05, 9, r * 0.28), PAINT, 0.9)
        for z in (u[0], v[0]):
            g.add(boss(z, h, r * 0.27, x1 + 0.03, x1 + 0.052, 8, r * 0.2), PAINT, 0.9)
    foot = h + r * 1.25
    wall = g.wall(zc, top - 0.03)
    # The bracket: a broad head at the hull, narrower where the arms hang.
    head_ = [(zc - wide * 0.42, top - 0.02), (zc + wide * 0.42, top - 0.02), (zc + wide * 0.34, top - (top - foot) * 0.45), (zc + wide * 0.26, foot), (zc - wide * 0.26, foot), (zc - wide * 0.34, top - (top - foot) * 0.45)]
    g.add(slab(hull(head_), wall - 0.02, g.mid + 0.02), PAINT, 0.9)
    if cast:
        g.add(slab([(zc - wide * 0.14, foot), (zc + wide * 0.14, foot), (zc + wide * 0.20, top), (zc - wide * 0.20, top)], g.mid, x1 - 0.005), PAINT, 1.0)
        g.add(slab([(zc - wide * 0.44, top - 0.035), (zc + wide * 0.44, top - 0.035), (zc + wide * 0.44, top + 0.008), (zc - wide * 0.44, top + 0.008)], wall, x1 + 0.008), PAINT, 1.0)
    if g.q > 0.55:
        g.add(join(*[head(zc + k * wide * 0.09, foot + (top - foot) * t, x1 - 0.006, 0.010) for k in (-1, 1) for t in (0.3, 0.7)]), PAINT, 0.8)
    for p, k in ((pa, s), (pb, -s)):
        root = (zc + k * wide * 0.17, foot + 0.01)
        g.add(link(root, (p[0], h + r * 0.1), r * 0.30, r * 0.22, g.mid - 0.03, g.mid + 0.03, 8), PAINT, 0.85)
        g.add(boss(*root, r * 0.24, g.mid, x1 + 0.016, 8), PAINT, 0.9)
        tip = (p[0] - k * r * 0.05, h + r * 1.12)
        if not arch:
            start = (zc + k * wide * 0.16, top - 0.055 - 0.011 * count * 0.4)
            for part in quarter(start, tip, 0.035, count if g.q > 0.6 else max(5, count * 2 // 3), 0.011, x0 + 0.01, x1 - 0.006, g.q):
                g.add(*part)
            g.add(slab([(start[0] - 0.02, start[1] - 0.016), (start[0] + 0.02, start[1] - 0.016), (start[0] + 0.02, top - 0.03), (start[0] - 0.02, top - 0.03)], x0, x1 + 0.008), PAINT, 0.8)
        # A shackle from the spring's eye to the pair.
        g.add(link(tip, (p[0], h + r * 0.18), r * 0.15, r * 0.19, x1 - 0.004, x1 + 0.02, 7), PAINT, 0.95)
        g.add(boss(*tip, r * 0.13, x0, x1 + 0.03, 7), STEEL, 0.9)
    if arch:
        for part in leaves((pa[0], h + r * 1.12), (pb[0], h + r * 1.12), top - h - r * 1.12 - 0.011 * count - 0.02, count if g.q > 0.6 else 7, 0.011, x0 + 0.01, x1 - 0.004, g.q):
            g.add(*part)
        for k in (-1, 1):
            g.add(box((x0, top - 0.011 * count - 0.05, zc + k * 0.045 - 0.011), (x1 + 0.01, top + 0.006, zc + k * 0.045 + 0.011)), STEEL, 0.8)
    if armour:
        g.add(slab([(pa[0], h + r * 0.9), (pb[0], h + r * 0.9), (zc - s * wide * 0.5, top), (zc + s * wide * 0.5, top)], x1 + 0.02, x1 + 0.028, True), PAINT, 1.0)


def joined(g, groups, rise=2.6, thick=0.022):
    """The bar that ties the heads of a side's bogies, as on LT vz. 35 and the Turán."""
    ends = [sum(p[0] for p in w) / len(w) for w in groups]
    y = min(min(g.top(z) for z in ends) - 0.07, groups[0][0][1] + groups[0][0][2] * rise)
    x = g.face - 0.01
    g.add(slab([(min(ends) - 0.04, y - thick), (max(ends) + 0.04, y - thick), (max(ends) + 0.04, y + thick), (min(ends) - 0.04, y + thick)], x, x + 0.022), PAINT, 1.0)


def vickers(g, w, count=8, rise=2.9, plate=True, curved=True, inside=False):
    """The bogie of the Vickers six-ton tank, as Ansaldo built it too: a three-bolt
    bracket, a bow of leaf springs clamped over it, two curved arms and a triangular
    rocker with two wheels at the end of each."""
    (a, b), (c, d) = (w[0], w[1]), (w[-2], w[-1])
    r, h = w[0][2], w[0][1]
    ma, mb = (a[0] + b[0]) / 2, (c[0] + d[0]) / 2
    zc, wide = (ma + mb) / 2, (ma - mb) / 2
    top = min(h + r * rise, g.top(zc) - 0.05)
    eye = h + r * 1.45
    eye = min(eye, top - 0.011 * count - 0.05)
    x0, x1 = g.mid + 0.005, g.face + 0.01
    if inside:
        x0, x1 = g.back - 0.05, g.back - 0.006
    wall = g.wall(zc, eye)
    core = (zc, eye - r * 0.10)
    g.add(boss(*core, r * 0.72, wall - 0.02, x0 + 0.01, 12, r * 0.60), PAINT, 0.8)
    g.add(slab(hull(np.concatenate([ring(zc - wide * 0.24, core[1], r * 0.33, 8), ring(zc + wide * 0.24, core[1], r * 0.33, 8)])), x0, x1 - 0.008), PAINT, 1.0)
    for z in (-0.24, 0, 0.24):
        g.add(boss(zc + wide * z, core[1], r * 0.21, x1 - 0.01, x1 + 0.012, 8), PAINT, 0.9)
        g.add(boss(zc + wide * z, core[1], r * 0.09, x1 + 0.012, x1 + 0.028, 6), STEEL, 1.0)
    n = count if g.q > 0.6 else max(5, count * 2 // 3)
    for part in leaves((ma + 0.02, eye + r * 0.1), (mb - 0.02, eye + r * 0.1), top - eye - r * 0.1 - 0.011 * n, n, 0.011, x0, x1 - 0.004, g.q):
        g.add(*part)
    for k in (-1, 1):  # Clamps, with their nuts on top.
        g.add(box((x0 - 0.01, core[1] + r * 0.2, zc + k * 0.05 - 0.010), (x1 + 0.006, top + 0.012, zc + k * 0.05 + 0.010)), PAINT, 0.75)
    for m, k, (u, v) in ((ma, 1, (a, b)), (mb, -1, (c, d))):
        apex = (m, h + r * 0.72)
        knee = (zc + k * wide * 0.62, core[1] - r * 0.02)
        if curved:
            g.add(link((zc + k * wide * 0.26, core[1]), knee, r * 0.28, r * 0.25, x0 + 0.004, x1 - 0.014, 7), PAINT, 0.9)
            g.add(link(knee, apex, r * 0.25, r * 0.20, x0 + 0.004, x1 - 0.014, 7), PAINT, 0.9)
        else:
            g.add(link((zc + k * wide * 0.26, core[1]), apex, r * 0.30, r * 0.20, x0 + 0.004, x1 - 0.014, 8), PAINT, 0.9)
        # The rocker.
        px = x1 - 0.002 if plate else g.mid - 0.02
        g.add(slab(hull(np.concatenate([ring(u[0], h, r * 0.24, 8), ring(v[0], h, r * 0.24, 8), ring(*apex, r * 0.24, 8)])), px, px + 0.018), PAINT, 1.0)
        for z in (u[0], v[0]):
            g.add(boss(z, h, r * 0.20, px + 0.016, px + 0.034, 8, r * 0.15), PAINT, 0.9)
        # The link between the spring's eye and the rocker.
        g.add(link((m + k * 0.02, eye + r * 0.1), apex, r * 0.17, r * 0.15, x1 + 0.004, x1 + 0.02, 7), PAINT, 0.95)
        g.add(boss(m + k * 0.02, eye + r * 0.1, r * 0.11, x0 - 0.005, x1 + 0.032, 6), STEEL, 1.0)
        g.add(boss(*apex, r * 0.11, x0, x1 + 0.034, 6), STEEL, 1.0)


def ckd(g, w, count=10, rise=0.52, deep=0.05, big=1.0, damper=False, armour=False, wrap=3):
    """The pair of large wheels of ČKD's tanks: cranked arms and a flat bow of leaf
    springs between them, held in the middle by a round bracket."""
    a, b = w[0], w[-1]
    r, h = a[2], (a[1] + b[1]) / 2
    zc, wide = (a[0] + b[0]) / 2, abs(a[0] - b[0]) / 2
    x1 = g.back - 0.012
    wall = g.wall(zc, h + r * 0.35)
    x0 = max(wall, x1 - 0.085)
    if x1 - x0 < 0.03:  # The wheels stand close to the hull: the spring shows between them.
        x1 = min(g.mid, x0 + 0.07)
    y = h + r * rise
    n = count if g.q > 0.6 else max(6, count * 2 // 3)
    ends = wide - r * 0.18
    lift = r * 0.12
    for part in leaves((zc + ends, y - lift), (zc - ends, y - lift), lift, n, 0.0105, x0 + 0.012, x1, g.q, 0.22):
        g.add(*part)
    mid = y + n * 0.005
    g.add(slab(hull(np.concatenate([ring(zc, mid - r * 0.34, r * 0.17 * big, 9), [(zc - r * 0.17 * big, mid + 0.06), (zc + r * 0.17 * big, mid + 0.06)]])), wall - 0.02, x1 + 0.018), PAINT, 1.0)
    g.add(boss(zc, mid - r * 0.34, r * 0.15 * big, x1 + 0.016, x1 + 0.04, 10, r * 0.12 * big), PAINT, 0.9)
    g.add(studs(zc, mid - r * 0.34, r * 0.10 * big, x1 + 0.038, 6, 0.009), PAINT, 0.75)
    for k in (-1, 1):
        for t in range(wrap - 1):
            at = zc + k * (r * 0.17 * big + 0.03 + t * wide * 0.42)
            tall = n * 0.0105 * (1 if t == 0 else 0.55)
            g.add(box((x0 + 0.006, y - lift * (t * 0.42) ** 2 - 0.014, at - 0.010), (x1 + 0.008, y - lift * (t * 0.42) ** 2 + tall + 0.008, at + 0.010)), STEEL, 0.8)
    for p, k in ((a, 1 if a[0] > b[0] else -1), (b, 1 if b[0] > a[0] else -1)):
        root = (zc + k * r * 0.30, h - r * 0.06)
        g.add(link(root, (p[0], p[1]), r * 0.15, r * 0.17, max(wall, x1 - 0.05), x1 - 0.004, 9), PAINT, 0.9)
        g.add(boss(*root, r * 0.20, wall - 0.02, x1 + 0.006, 10), PAINT, 0.9)
        pad = (p[0] - k * r * 0.20, y - lift - 0.006)
        g.add(link((p[0] - k * r * 0.1, p[1] + r * 0.05), pad, r * 0.13, r * 0.08, max(wall, x1 - 0.05), x1 - 0.002, 7), PAINT, 0.85)
        _axle(g, p[0], p[1], (x1 - 0.02, g.face - 0.02), r * 0.12)
        if damper:
            g.damper((p[0] - k * r * 0.12, p[1] + r * 0.22), (p[0] - k * r * 0.45, h + r * 1.28), x1)


def pair(g, w, count=7, low=0.30, peak=1.9, tri=True, double=False, strut=False):
    """Two wheels joined by a leaf spring that lies between their hubs, under a pointed
    bracket: Škoda's light bogie."""
    a, b = w[0], w[-1]
    r, h = a[2], a[1]
    zc, wide = (a[0] + b[0]) / 2, abs(a[0] - b[0]) / 2
    top = min(h + r * peak, g.top(zc) - 0.05)
    x0, x1 = g.mid - 0.005, g.face + 0.01
    wall = g.wall(zc, top - 0.04)
    n = count if g.q > 0.6 else max(4, count * 2 // 3)
    for d in (0, 1) if double else (0,):
        y = h + r * (low + 0.55 * d)
        for part in leaves((zc + wide, y - r * 0.28), (zc - wide, y - r * 0.28), r * 0.30, n, 0.0105, x0, x1 - 0.004, g.q, 0.25):
            g.add(*part)
    for p in (a, b):
        g.add(link((p[0], h), (p[0], h + r * (low - 0.2 + 0.5 * double)), r * 0.26, r * 0.20, x1 - 0.006, x1 + 0.018, 7), PAINT, 0.95)
        g.add(boss(p[0], h, r * 0.20, x1 + 0.016, x1 + 0.034, 8, r * 0.15), PAINT, 0.9)
    base = h + r * low + n * 0.0105
    line = [(zc - r * 0.52, base - r * 0.10), (zc + r * 0.52, base - r * 0.10), (zc + r * 0.16, top), (zc - r * 0.16, top)] if tri else [(zc - r * 0.34, base - r * 0.1), (zc + r * 0.34, base - r * 0.1), (zc + r * 0.34, top), (zc - r * 0.34, top)]
    g.add(slab(line, x0 - 0.01, x1 + 0.004), PAINT, 1.0)
    g.add(slab([(zc - r * 0.5, top - r * 0.34), (zc + r * 0.5, top - r * 0.34), (zc + r * 0.5, top), (zc - r * 0.5, top)], wall - 0.02, x0), PAINT, 0.85)
    g.add(boss(zc, top - r * 0.12, r * 0.16, x1, x1 + 0.022, 8), PAINT, 0.9)
    for k in (-1, 1):
        g.add(box((x0 - 0.004, h + r * low - 0.02, zc + k * r * 0.56 - 0.009), (x1 + 0.006, base + 0.006, zc + k * r * 0.56 + 0.009)), STEEL, 0.8)
        if strut:
            g.add(rod((g.mid, top - 0.03, zc + k * 0.02), (g.mid, h + r * 0.35, zc + k * wide * 0.92), r * 0.10, 6), PAINT, 0.9)


def panzer4(g, w, count=8):
    """The bogie of the Panzer IV: two arms on one bracket with a cap of seven bolts, and
    a quarter of an ellipse of leaf springs under them."""
    a, b = w[0], w[-1]
    r, h = a[2], a[1]
    zc, wide = (a[0] + b[0]) / 2, abs(a[0] - b[0]) / 2
    x1 = g.back + 0.02 if g.twin else g.back - 0.01
    wall = g.wall(zc, h + r * 0.55)
    x0 = max(wall - 0.01, x1 - 0.10)
    y = h + r * 0.34
    g.add(slab([(zc - r * 0.75, y - r * 0.15), (zc + r * 0.75, y - r * 0.15), (zc + r * 0.6, y + r * 0.95), (zc - r * 0.6, y + r * 0.95)], wall - 0.02, wall + 0.03), PAINT, 0.9)
    g.add(boss(zc, y, r * 0.42, wall, x1 + 0.03, 12, r * 0.40), PAINT, 1.0)
    g.add(boss(zc, y, r * 0.22, x1 + 0.03, x1 + 0.05, 10, r * 0.18), PAINT, 0.9)
    g.add(studs(zc, y, r * 0.31, x1 + 0.028, 7, 0.011), PAINT, 0.7)
    for p in (a, b):
        g.add(link((zc + (p[0] - zc) * 0.2, y), (p[0], h), r * 0.30, r * 0.22, x1 - 0.045, x1 + 0.014, 9), PAINT, 0.9)
        _axle(g, p[0], h, (x1, g.face - 0.01), r * 0.16)
        k = np.sign(p[0] - zc)
        # A rubber stop over each arm.
        g.add(boss(zc + k * wide * 0.82, y + r * 0.72, r * 0.16, wall - 0.01, x1 - 0.01, 8), PAINT, 0.85)
        g.add(boss(zc + k * wide * 0.82, y + r * 0.72, r * 0.11, x1 - 0.012, x1 + 0.012, 8), RUBBER, 1.0)
    n = count if g.q > 0.6 else 6
    line = [(zc + wide * 0.86, h - r * 0.20), (zc - wide * 0.80, h - r * 0.34)]
    for part in quarter(line[0], line[1], -0.02, n, 0.010, x0 + 0.02, x1 + 0.004, g.q):
        g.add(*part)
    g.add(box((x0 + 0.015, h - r * 0.26, zc + wide * 0.62 - 0.013), (x1 + 0.012, h + r * 0.28, zc + wide * 0.62 + 0.013)), PAINT, 0.8)
    g.add(boss(zc - wide * 0.78, h - r * 0.28, r * 0.11, x0, x1 + 0.016, 7), STEEL, 1.0)


# --- bogies with coil and volute springs --------------------------------------

def volutes(g, w, peak=2.55, skid=True, late=True, wide_=0.62):
    """The American bogie: a cast bracket with two volute springs upright in it, and a
    pair of arms that press on them through a lever."""
    a, b = w[0], w[-1]
    r, h = a[2], a[1]
    zc, wide = (a[0] + b[0]) / 2, abs(a[0] - b[0]) / 2
    top = min(h + r * peak, g.top(zc) - (0.05 if skid else 0.03))
    low = h + r * 0.62
    x0, x1 = g.mid - 0.055, g.mid + 0.055
    wall = g.wall(zc, (low + top) / 2)
    half = wide * wide_
    g.add(slab([(zc - half, low + 0.02), (zc + half, low + 0.02), (zc + half * 0.92, top - 0.03), (zc - half * 0.92, top - 0.03)], wall - 0.02, x0), PAINT, 0.8)
    g.add(slab([(zc - half * 1.02, top - r * 0.42), (zc + half * 1.02, top - r * 0.42), (zc + half * 0.72, top), (zc - half * 0.72, top)], x0, x1 + 0.03), PAINT, 1.0)
    for k in (-1, 0, 1):  # Posts beside the springs.
        t = half * (0.13 if k else 0.10)
        g.add(slab([(zc + k * half * 0.90 - t, low - 0.01), (zc + k * half * 0.90 + t, low - 0.01), (zc + k * half * 0.90 + t, top - r * 0.38), (zc + k * half * 0.90 - t, top - r * 0.38)], x0, x1 + (0.03 if k == 0 else 0.02)), PAINT, 0.95)
    for k in (-1, 1):
        g.add(volute(zc + k * half * 0.46, low + r * 0.14, top - r * 0.36, g.mid + 0.006, half * 0.34, 10 if g.q > 0.7 else 8), PAINT, 0.6)
        g.add(boss(zc + k * half * 0.9, top - r * 0.22, 0.014, x1 + 0.03, x1 + 0.046, 6), PAINT, 0.8)
        # The lever under the spring and the arm down to the wheel.
        g.add(link((zc + k * half * 0.12, low + 0.01), (zc + k * half * 0.80, low + r * 0.10), r * 0.13, r * 0.10, x0 + 0.01, x1 + 0.012, 7), PAINT, 0.9)
        p = a if k * (a[0] - b[0]) > 0 else b
        for x in ((g.face + 0.006, g.face + 0.028),):
            g.add(link((p[0], h), (zc + k * half * 0.22, low - r * 0.05), r * 0.25, r * 0.17, *x, 9), PAINT, 1.0)
            g.add(boss(p[0], h, r * 0.17, x[1] - 0.002, x[1] + 0.018, 8, r * 0.13), PAINT, 0.9)
        g.add(link((p[0], h), (zc + k * half * 0.22, low - r * 0.05), r * 0.22, r * 0.16, g.mid - 0.02, g.mid + 0.02, 7), PAINT, 0.8)
    g.add(boss(zc, low - r * 0.05, r * 0.16, x0, g.face + 0.036, 9), PAINT, 0.9)
    if skid:
        g.add(slab([(zc - half * 0.5, top), (zc + half * 0.5, top), (zc + half * 0.36, top + 0.03), (zc - half * 0.36, top + 0.03)], g.mid - 0.05, g.mid + 0.05), STEEL, 0.9)
    if late:
        g.add(slab([(zc - half * 0.55, top - r * 0.32), (zc + half * 0.55, top - r * 0.32), (zc + half * 0.45, top - r * 0.12), (zc - half * 0.45, top - r * 0.12)], x1 + 0.028, x1 + 0.036), PAINT, 1.05)


def horstmann(g, w, coils=1, peak=1.15, turns=6, size=0.20, outside=True, tie=True, plate=False, high=0.0):
    """Two wheels on bell cranks that squeeze a coil spring lying between them, as on the
    British carriers and, larger, the Centurion."""
    a, b = w[0], w[-1]
    r, h = a[2], a[1]
    zc, wide = (a[0] + b[0]) / 2, abs(a[0] - b[0]) / 2
    top = min(h + r * peak, g.top(zc) - r * size - 0.05)
    x = g.face + 0.02 if outside else max(g.back - 0.05, g.wall(zc, h) + 0.05)
    s = 1 if a[0] > b[0] else -1
    wall = g.wall(zc, h + r * 0.5)
    root = h + r * (0.30 + high)
    g.add(boss(zc, root, r * 0.30, wall - 0.02, x + 0.01, 10, r * 0.26), PAINT, 0.9)
    g.add(boss(zc, root, r * 0.16, x + 0.03, x + 0.055, 8), PAINT, 0.8)
    for p, k in ((a, s), (b, -s)):
        hub, eye = (p[0], h), (zc + k * wide * 0.62, top)
        pin = (zc + k * r * 0.12, root)
        g.add(link(pin, hub, r * 0.20, r * 0.18, x - 0.014, x + 0.018, 8), PAINT, 1.0)
        g.add(link(_mean(pin, hub, 0.55), eye, r * 0.15, r * 0.14, x - 0.012, x + 0.016, 7), PAINT, 0.95)
        g.add(boss(*hub, r * 0.15, x + 0.016, x + 0.034, 8, r * 0.1), PAINT, 0.85)
        _axle(g, *hub, (g.mid, x), r * 0.10)
    ends = wide * 0.62
    for i in range(coils):
        y = top - i * r * size * 2.3
        g.add(coil((x + 0.002, y, zc - ends * 0.92), (x + 0.002, y, zc + ends * 0.92), r * size, turns if g.q > 0.55 else 4, 8 if g.q > 0.7 else 6), STEEL, 1.0)
        for k in (-1, 1):
            g.add(rod((x, y, zc + k * ends * 0.86), (x, y, zc + k * ends * 1.12), r * size * 1.12, 8), PAINT, 0.9)
    if tie:
        g.add(slab([(zc - r * 0.16, root), (zc + r * 0.16, root), (zc + r * 0.10, top - r * size), (zc - r * 0.10, top - r * size)], wall, x - 0.01), PAINT, 0.85)
    if plate:
        g.add(slab([(zc - wide * 0.5, root + r * 0.1), (zc + wide * 0.5, root + r * 0.1), (zc + wide * 0.66, top + r * size * 1.5), (zc - wide * 0.66, top + r * size * 1.5)], wall - 0.01, x - 0.05), PAINT, 0.8)


def candles(g, w, peak=3.4, size=0.50, bare=False, rocker=True, turns=6, cap=True):
    """A pair of wheels on a rocker under an upright coil spring, in a tube as on the
    Soviet T-24 or bare."""
    a, b = w[0], w[-1]
    r, h = a[2], a[1]
    zc = (a[0] + b[0]) / 2
    top = min(h + r * peak, g.top(zc) - 0.06)
    low = h + r * 0.55
    wall = g.wall(zc, top - 0.05)
    x1 = g.face + 0.008
    if rocker and len(w) > 1:
        for x in (x1,):
            g.add(slab(hull(np.concatenate([ring(a[0], h, r * 0.24, 8), ring(b[0], h, r * 0.24, 8), ring(zc, low + r * 0.12, r * 0.28, 8)])), x, x + 0.022), PAINT, 1.0)
        for p in (a, b):
            g.add(boss(p[0], h, r * 0.18, x1 + 0.02, x1 + 0.038, 8, r * 0.14), PAINT, 0.85)
    else:
        g.add(link((zc, h), (zc, low + r * 0.3), r * 0.26, r * 0.24, x1, x1 + 0.022, 8), PAINT, 1.0)
        g.add(boss(zc, h, r * 0.18, x1 + 0.02, x1 + 0.038, 8, r * 0.14), PAINT, 0.85)
    g.add(boss(zc, low + r * 0.12, r * 0.15, g.mid - 0.02, x1 + 0.04, 8), PAINT, 0.9)
    size = r * size
    x = g.mid + 0.01
    if bare:
        g.add(coil((x, low + r * 0.35, zc), (x, top - 0.05, zc), size, turns if g.q > 0.55 else 4, 9 if g.q > 0.7 else 7), STEEL, 1.05)
        g.add(rod((x, low, zc), (x, low + r * 0.4, zc), size * 1.15, 9), PAINT, 0.9)
    else:
        g.add(rod((x, low + r * 0.1, zc), (x, low + r * 0.75, zc), size * 0.72, 8), STEEL, 1.0)
        g.add(rod((x, low + r * 0.55, zc), (x, top - 0.03, zc), size, 10), PAINT, 1.0)
        for y in (low + r * 0.55, (low + top) / 2 + 0.03):
            g.add(rod((x, y, zc), (x, y + 0.022, zc), size * 1.18, 10), PAINT, 0.85)
    if cap:
        g.add(rod((x, top - 0.05, zc), (x, top, zc), size * 1.22, 10, end=size * 0.8), PAINT, 0.95)
    for y in (top - 0.07, low + r * 0.8) if top - low > 0.25 else (top - 0.07,):
        g.add(slab([(zc - size * 1.3, y - 0.022), (zc + size * 1.3, y - 0.022), (zc + size * 1.3, y + 0.022), (zc - size * 1.3, y + 0.022)], wall - 0.02, x), PAINT, 0.9)
        g.add(join(*[head(zc + k * size * 1.55, y, wall + 0.012) for k in (-1, 1)], slab([(zc - size * 2, y - 0.035), (zc + size * 2, y - 0.035), (zc + size * 2, y + 0.035), (zc - size * 2, y + 0.035)], wall - 0.02, wall + 0.014)), PAINT, 0.9)


# --- wheels on arms of their own ----------------------------------------------

def torsion(g, w, lead=1.0, size=0.15, drop=0.28, dampers=(0, -1), stops=True, flange=6, style="bar", turned=(), lever=False):
    """Arms on torsion bars: each trails from a flanged boss on the hull to its wheel.
    `lead` is how long they are, in radii, and below 0 they point ahead; `turned` lists
    wheels whose arm points the other way. `style` is `bar`, `hydro` for units with the
    spring in the arm, or `disc` for stacks of disc springs in a drum."""
    dampers = {k % len(w) for k in dampers}
    for i, (z, h, r) in enumerate(w):
        way = -lead if i in {k % len(w) for k in turned} else lead
        root = (z + way * r, h + r * drop)
        wall = g.wall(*root)
        x1 = max(g.back - 0.008, wall + 0.03)
        x0 = max(wall, x1 - 0.06)
        g.add(link(root, (z, h), r * size * 1.35, r * size, x0, x1, 9), PAINT, 0.9)
        big = {"bar": 1.6, "hydro": 2.3, "disc": 2.9}[style]
        g.add(boss(*root, r * size * big, wall - 0.02, x0 + (0.012 if style == "bar" else 0.03), 12), PAINT, 0.95)
        if flange:
            g.add(studs(*root, r * size * big * 0.80, x0 + (0.010 if style == "bar" else 0.028), flange, 0.010), PAINT, 0.7)
        _axle(g, z, h, (x1 - 0.01, g.mid), r * 0.14)
        if style == "hydro":  # The gas and oil stand in a cylinder along the arm.
            p, q = _mean(root, (z, h), 0.02), _mean(root, (z, h), 0.72)
            g.add(rod((x1 - 0.01, p[1] + r * 0.05, p[0]), (x1 - 0.01, q[1] + r * 0.05, q[0]), r * size * 1.05, 8), PAINT, 1.0)
            g.add(rod((x1 - 0.01, p[1] + r * 0.05, p[0]), (x1 - 0.01, p[1] + r * 0.05, p[0] + np.sign(way) * r * 0.18), r * size * 0.7, 8), STEEL, 0.9)
        if stops:
            at = (z + way * r * 0.42, h + r * 0.78)
            x = g.wall(*at)
            g.add(boss(*at, r * 0.13, x - 0.02, x + 0.03, 8), PAINT, 0.85)
            g.add(rod((x + 0.035, at[1] + 0.01, at[0]), (x + 0.035, at[1] - r * 0.16, at[0]), r * 0.10, 7, end=r * 0.06), RUBBER, 1.0)
        if i in dampers:
            foot = _mean(root, (z, h), 0.62)
            if lever:  # A lever damper: a drum on the hull and a short link.
                at = (z - way * r * 0.1, h + r * 1.05)
                x = g.wall(*at)
                g.add(boss(*at, r * 0.24, x - 0.02, x + 0.07, 10), PAINT, 0.9)
                g.add(link(at, (at[0] + way * r * 0.42, at[1] - r * 0.05), r * 0.10, r * 0.07, x + 0.05, x + 0.07, 7), PAINT, 0.9)
                g.add(link((at[0] + way * r * 0.42, at[1] - r * 0.05), foot, r * 0.05, r * 0.05, x + 0.07, x + 0.085, 6), STEEL, 0.9)
            else:
                g.damper(foot, (foot[0] + way * r * 0.30, h + r * 1.45), x1)


def christie(g, w, lead=0.9, slot=True, spring=False, size=0.17):
    """Christie's suspension: a crank for each wheel, its spring inside the hull. What
    shows is the crank and the slot it moves in, or with `spring` the coil too."""
    for i, (z, h, r) in enumerate(w):
        root = (z + lead * r * (-1 if i == 0 else 1), h + r * 0.30)
        wall = g.wall(*root)
        x1 = max(g.back - 0.006, wall + 0.03)
        g.add(link(root, (z, h), r * size, r * size * 0.9, max(wall, x1 - 0.05), x1, 9), PAINT, 0.9)
        g.add(boss(*root, r * size * 1.5, wall - 0.02, x1 + 0.004, 10), PAINT, 0.9)
        g.add(studs(*root, r * size, x1 + 0.002, 5, 0.010), PAINT, 0.7)
        _axle(g, z, h, (x1 - 0.01, g.mid), r * 0.15)
        if slot:  # An upright slot where the axle comes through the plate.
            x = g.wall(z, h + r * 0.55)
            line = hull(np.concatenate([ring(z, h + r * 0.15, 0.045, 8), ring(z, h + r * 0.90, 0.045, 8)]))
            g.add(slab(line, x - 0.02, x + 0.004), HOLE, 1.0)
            frame = hull(np.concatenate([ring(z, h + r * 0.15, 0.065, 8), ring(z, h + r * 0.90, 0.065, 8)]))
            g.add(slab(frame, x - 0.02, x + 0.0025), PAINT, 0.8)
        if spring:
            a = (x1 - 0.03, h + r * 0.15, z + lead * r * 0.1 * (-1 if i == 0 else 1))
            b = (x1 - 0.03, min(h + r * 1.55, g.top(z) - 0.06), root[0] - (root[0] - z) * 0.3)
            g.add(coil(a, b, r * 0.15, 6 if g.q > 0.55 else 4, 8), STEEL, 1.0)
            g.add(boss(b[2], b[1], r * 0.17, wall - 0.02, x1, 8), PAINT, 0.9)


# --- frames and plates --------------------------------------------------------

def girder(g, z0, z1, y0, y1, x=None, thick=0.03, holes=0, rivets=True, ends=0.10, stays=3, lip=True, tint=1.0):
    """A long side beam outside or behind the wheels, on stays from the hull."""
    z0, z1 = min(z0, z1), max(z0, z1)
    x = g.face + 0.02 if x is None else x
    cut = min(ends, (y1 - y0) * 0.9)
    g.add(slab([(z0 + cut, y0), (z1 - cut, y0), (z1, y0 + cut), (z1, y1), (z0, y1), (z0, y0 + cut)], x, x + thick, True), PAINT, tint)
    if lip:
        for y in (y0 + 0.008, y1 - 0.008):
            g.add(box((x + thick * 0.5, y - 0.010, z0 + cut), (x + thick + 0.014, y + 0.010, z1 - cut)), PAINT, tint * 0.95)
    if holes:
        for z in np.linspace(z0 + cut * 2, z1 - cut * 2, holes):
            g.add(slab(ring(z, (y0 + y1) / 2, (y1 - y0) * 0.24, 8), x + thick - 0.002, x + thick + 0.002), HOLE, 1.0)
    if rivets and g.q > 0.55:
        zs = np.arange(z0 + cut, z1 - cut, 0.13 if g.q > 0.8 else 0.2)
        g.add(join(*[head(z, y, x + thick + (0.012 if lip else -0.001), 0.009, 0.008) for z in zs for y in (y0 + 0.008, y1 - 0.008)]), PAINT, tint * 0.8)
    for z in np.linspace(z0 + 0.15, z1 - 0.15, stays) if stays else ():
        y = y1 - 0.03
        g.add(box((g.wall(z, y) - 0.02, y - 0.022, z - 0.022), (x + 0.005, y + 0.022, z + 0.022)), PAINT, 0.8)


def skirt(g, z0, z1, y0, y1, x=None, posts=4, ports=0, chutes=0, panels=5, rise=None, nose=0.25, tail=0.25, bolts=True, plate=True):
    """Armour over the suspension, with seams, bolts, ports and posts up to the mudguard."""
    z0, z1 = min(z0, z1), max(z0, z1)
    x = g.out + 0.012 if x is None else x
    line = [(z0 + tail * 0.4, y0), (z1 - nose, y0), (z1, y0 + (y1 - y0) * 0.55), (z1, y1), (z0, y1), (z0, y0 + (y1 - y0) * 0.45)]
    if plate:  # Else the tank was shaped with one.
        g.add(split(slab(line, x, x + 0.014, True), 0.35), CAMO, 1.0)
    g.add(box((x + 0.008, y0 - 0.006, z0 + tail * 0.4), (x + 0.026, y0 + 0.016, z1 - nose)), PAINT, 0.95)
    for z in np.linspace(z0, z1, panels + 1)[1:-1]:
        g.add(box((x + 0.010, y0 + 0.01, z - 0.022), (x + 0.020, y1, z + 0.022)), PAINT, 0.95)
        if bolts and g.q > 0.5:
            g.add(join(*[head(z + k * 0.013, y, x + 0.019, 0.009, 0.008) for k in (-1, 1) for y in np.linspace(y0 + 0.05, y1 - 0.04, 4)]), PAINT, 0.8)
    for z in np.linspace(z0 + 0.06, z1 - 0.06, posts) if posts else ():
        t = (rise(z) if rise else g.top(z) + 0.10)
        g.add(box((x - 0.004, y1 - 0.03, z - 0.017), (x + 0.010, t, z + 0.017)), PAINT, 0.9)
        y = y1 - 0.04
        g.add(box((g.wall(z, y) - 0.02, y - 0.02, z - 0.02), (x + 0.004, y + 0.02, z + 0.02)), PAINT, 0.7)
    for z in np.linspace(z0, z1, 2 * ports + 1)[1::2] if ports else ():
        g.add(slab(ring(z, (y0 + y1) / 2, (y1 - y0) * 0.26, 10), x + 0.012, x + 0.022), PAINT, 1.05)
        g.add(join(*[head(*p, x + 0.021, 0.008, 0.007) for p in ring(z, (y0 + y1) / 2, (y1 - y0) * 0.20, 6)]), PAINT, 0.8)
    for z in np.linspace(z0, z1, chutes + 2)[1:-1] if chutes else ():  # Where mud from the upper run slides out.
        g.add(slab([(z - 0.12, y1 - 0.16), (z + 0.12, y1 - 0.16), (z + 0.15, y1 - 0.01), (z - 0.15, y1 - 0.01)], x + 0.012, x + 0.018), HOLE, 1.0)
        g.add(slab([(z - 0.15, y1 - 0.19), (z + 0.15, y1 - 0.19), (z + 0.14, y1 - 0.155), (z - 0.14, y1 - 0.155)], x + 0.01, x + 0.05), PAINT, 1.0)


def carden(g, w, rail=True, count=6, beam=True, wood=True, bow=True):
    """The Carden-Loyd tankette's gear: two pairs of wheels on leaf springs under a long
    steel beam, and a wooden rail on which the belt slides back."""
    r, h = w[0][2], w[0][1]
    z0, z1 = w[-1][0], w[0][0]
    y = h + r * 1.18
    x1 = g.face + 0.008
    if beam:
        g.add(slab([(z0 - r * 0.5, y - 0.030), (z1 + r * 0.5, y - 0.030), (z1 + r * 0.5, y + 0.030), (z0 - r * 0.5, y + 0.030)], x1 - 0.005, x1 + 0.020, True), PAINT, 1.0)
        g.add(box((x1 - 0.03, y + 0.022, z0 - r * 0.5), (x1 + 0.026, y + 0.034, z1 + r * 0.5)), PAINT, 0.95)
        for z in (z0 + 0.05, (z0 + z1) / 2, z1 - 0.05):
            g.add(box((g.wall(z, y) - 0.02, y - 0.02, z - 0.025), (x1, y + 0.02, z + 0.025)), PAINT, 0.8)
            g.add(join(*[head(z + k * 0.02, y, x1 + 0.019, 0.009) for k in (-1, 1)]), PAINT, 0.75)
    for a, b in zip(w[::2], w[1::2]):
        zc, wide = (a[0] + b[0]) / 2, abs(a[0] - b[0]) / 2
        for part in leaves((zc + wide, h + r * 0.24), (zc - wide, h + r * 0.24), r * 0.42, count, 0.008, g.mid, x1 - 0.002, g.q, 0.3):
            g.add(*part)
        g.add(box((g.mid - 0.01, h + r * 0.58, zc - 0.03), (x1 + 0.006, y, zc + 0.03)), PAINT, 0.9)
        for p in (a, b):
            g.add(link((p[0], h), (p[0], h + r * 0.24), r * 0.24, r * 0.17, x1, x1 + 0.018, 8), PAINT, 1.0)
            g.add(boss(p[0], h, r * 0.15, x1 + 0.016, x1 + 0.03, 7), PAINT, 0.85)
    if bow:  # A flat spring from one pair to the other.
        zs = np.linspace(z0 + r, z1 - r, 7)
        g.add(ribbon([(z, y + 0.034 + 0.05 * (1 - ((z - zs[0]) / (zs[-1] - zs[0]) * 2 - 1) ** 2)) for z in zs], g.mid, x1 - 0.004, 0.010), STEEL, 1.0)
    if rail:
        zs = np.linspace(z0 - r * 0.2, z1 + r * 0.9, 7)
        line = [(z, g.top(z) - 0.004) for z in zs]
        g.add(ribbon(line, g.mid - 0.035, g.mid + 0.035, 0.008), STEEL, 1.2)
        g.add(ribbon([(z, v - 0.008) for z, v in line], g.mid - 0.03, g.mid + 0.03, 0.045), WOOD if wood else PAINT, 1.0)
        for z in zs[1::2]:
            v = g.top(z) - 0.06
            g.add(slab([(z - 0.03, v - 0.07), (z + 0.03, v - 0.07), (z + 0.02, v + 0.01), (z - 0.02, v + 0.01)], g.wall(z, v) - 0.02, g.mid + 0.03), PAINT, 0.85)


def renault(g, w, z0=None, z1=None):
    """The Renault FT's: a riveted side beam over three bogies of cast arms, a strip that
    carries the return rollers, and the upright coil spring at its front."""
    r, h = w[0][2], w[0][1]
    za, zb = w[-1][0] - 0.20, w[0][0] + 0.18
    y0, y1 = h + r * 0.95, h + r * 0.95 + 0.20
    x = g.face + 0.004
    g.add(slab([(za, y0), (zb, y0), (zb, y1 - 0.05), (zb - 0.14, y1), (za + 0.25, y1), (za, y1 - 0.09)], g.mid - 0.07, x + 0.02, True), PAINT, 1.0)
    for y in (y0 + 0.012, y1 - 0.012):
        g.add(box((x + 0.01, y - 0.012, za + 0.02), (x + 0.034, y + 0.012, zb - 0.1)), PAINT, 0.95)
    if g.q > 0.5:
        g.add(join(*[head(z, y, x + 0.032, 0.009, 0.008) for z in np.arange(za + 0.06, zb - 0.1, 0.12) for y in (y0 + 0.012, y1 - 0.012)]), PAINT, 0.8)
    for z in (za + 0.25, (za + zb) / 2, zb - 0.25):
        g.add(box((g.wall(z, y1 - 0.06) - 0.02, y1 - 0.09, z - 0.05), (g.mid - 0.05, y1 - 0.02, z + 0.05)), PAINT, 0.8)
    for a, b in zip(w[::2], [*w[1::2], w[-1]] if len(w) % 2 else w[1::2]):  # A lone wheel has a bracket too.
        zc = (a[0] + b[0]) / 2
        g.add(slab([(b[0] - r * 0.15, h - r * 0.16), (a[0] + r * 0.15, h - r * 0.16), (a[0] + r * 0.2, h + r * 0.25), (zc + 0.05, y0 + 0.02), (zc - 0.05, y0 + 0.02), (b[0] - r * 0.2, h + r * 0.25)], x, x + 0.022), PAINT, 0.95)
        for p in (a, b):
            g.add(boss(p[0], h, r * 0.30, x + 0.02, x + 0.036, 8, r * 0.22), PAINT, 0.85)
        # Flat leaves between the beam and the bogie.
        for part in leaves((a[0] + 0.02 + 0.1 * (a == b), h + r * 0.62), (b[0] - 0.02 - 0.1 * (a == b), h + r * 0.62), r * 0.28, 4, 0.010, g.mid - 0.03, x - 0.002, g.q):
            g.add(*part)
    return y1


def renault_rail(g, rollers, y1):
    """The strip with the FT's return rollers, hinged behind and pressed up by the coil."""
    line = sorted((z, y) for z, y, _ in rollers)
    zs = [(line[0][0] - 0.10, line[0][1] - 0.03), *[(z, y - 0.02) for z, y in line], (line[-1][0] + 0.12, line[-1][1] - 0.02)]
    for x in (g.mid - 0.062, g.mid + 0.045):
        g.add(ribbon([(z, y + 0.028) for z, y in zs], x, x + 0.014, 0.05), PAINT, 1.0)
    for z, y, r in rollers:
        g.add(boss(z, y, r * 0.35, g.mid + 0.055, g.mid + 0.075, 7), PAINT, 0.85)
    z, top = zs[-1][0] - 0.06, zs[-1][1] - 0.02
    g.add(coil((g.mid + 0.01, y1 - 0.02, z), (g.mid + 0.01, top, z), 0.055, 6, 9), STEEL, 1.1)
    for y in (y1 - 0.03, top - 0.012):
        g.add(rod((g.mid + 0.01, y, z), (g.mid + 0.01, y + 0.02, z), 0.066, 9), PAINT, 0.9)
    z, y = zs[0]
    g.add(link((z, y), (z - 0.05, y1 - 0.06), 0.035, 0.05, g.mid - 0.05, g.mid + 0.06, 8), PAINT, 0.9)


# --- what stands at the ends and above ----------------------------------------

def perches(g, rollers, style="arm", half=None):
    """The brackets of return rollers. `arm` is a cast elbow with a bolted foot, `stub` a
    flanged axle, `post` stands up from a beam, `fork` holds the roller from both sides."""
    for z, y, r in rollers:
        wall = g.wall(z, y)
        to = g.mid
        if style == "none":
            continue
        g.add(boss(z, y, r * 0.30, wall - 0.02, to, 7), PAINT, 0.7)
        if style == "stub":
            g.add(boss(z, y, r * 0.75, wall - 0.02, wall + 0.022, 9), PAINT, 0.9)
            g.add(studs(z, y, r * 0.55, wall + 0.020, 5, 0.009), PAINT, 0.75)
        elif style == "arm":
            foot = (z, y - r * 1.25)
            x = g.wall(*foot)
            reach = max(x + 0.05, g.back + 0.01 if g.back < g.mid - 0.05 else g.mid - 0.06)
            g.add(slab([(z - r * 0.65, foot[1] - 0.045), (z + r * 0.65, foot[1] - 0.045), (z + r * 0.38, y + r * 0.3), (z - r * 0.38, y + r * 0.3)], min(x, wall) - 0.02, min(x, wall) + 0.024), PAINT, 0.9)
            g.add(slab([(z - 0.014, foot[1] - 0.03), (z + 0.014, foot[1] - 0.03), (z + r * 0.3, y), (z - r * 0.3, y)], wall, reach), PAINT, 1.0)
            if g.q > 0.55:
                g.add(join(*[head(z + k * r * 0.45, foot[1] - 0.02, min(x, wall) + 0.022, 0.010) for k in (-1, 1)]), PAINT, 0.75)
        elif style == "post":
            low = half if half is not None else y - 0.18
            g.add(slab([(z - r * 0.55, low), (z + r * 0.55, low), (z + r * 0.22, y + r * 0.2), (z - r * 0.22, y + r * 0.2)], to + 0.045, to + 0.06), PAINT, 1.0)
        elif style == "fork":
            g.add(slab([(z - r * 0.5, y - r * 1.5), (z + r * 0.5, y - r * 1.5), (z + r * 0.3, y + r * 0.3), (z - r * 0.3, y + r * 0.3)], wall - 0.02, to - 0.055), PAINT, 0.9)
            g.add(link((z, y), (z, y - r * 1.3), r * 0.3, r * 0.35, to + 0.055, to + 0.07, 7), PAINT, 1.0)
            g.add(box((to - 0.06, y - r * 1.55, z - r * 0.35), (to + 0.07, y - r * 1.25, z + r * 0.35)), PAINT, 0.85)


def casing(g, end, style="drum", size=0.66, bolts=10, toward=-1):
    """What drives the sprocket: the gear case between it and the hull. `toward` is where
    the rest of the tank lies, +1 ahead."""
    z, y, r = end
    wall = g.wall(z + toward * 0.05, y)
    x1 = max(g.mid - g.sprock - 0.02, wall + 0.03)
    if style == "drum":
        g.add(boss(z, y, r * size, wall - 0.05, x1 - 0.012, 14, r * size * 0.88), PAINT, 0.9)
        g.add(boss(z, y, r * size * 0.55, x1 - 0.013, x1 + 0.01, 10), PAINT, 0.8)
        g.add(studs(z, y, r * size * 0.76, x1 - 0.02, bolts, 0.011, 0.016), PAINT, 0.7)
    else:  # A long case: the pinion sits further in, as with most later tanks.
        other = (z + toward * r * 0.75, y + r * 0.12)
        g.add(link((z, y), other, r * size, r * size * 0.72, wall - 0.05, x1 - 0.014, 13), PAINT, 0.9)
        g.add(boss(z, y, r * size * 0.5, x1 - 0.015, x1 + 0.01, 10), PAINT, 0.8)
        g.add(studs(z, y, r * size * 0.82, x1 - 0.016, bolts, 0.011), PAINT, 0.7)
        g.add(studs(*other, r * size * 0.5, x1 - 0.016, 5, 0.010), PAINT, 0.7)


def tensioner(g, end, style="crank", toward=-1, size=1.0):
    """What stretches the belt at the idler: a crank, a fork with a screw as on early
    tanks, a toothed disc, a ram from the first wheel, or a spring."""
    z, y, r = end
    wall = g.wall(z + toward * 0.08, y)
    inside = g.mid - g.idle - 0.012
    x1 = max(inside, wall + 0.03)
    R = r * size
    # Where the idler stands clear of the hull, a beam reaches out to it.
    hold = next((t for t in np.arange(0.0, 1.2, 0.04) if g.solid(z + toward * (R * 0.5 + t), y)), 0.0)
    if hold > 0.08:
        far = z + toward * (R * 0.5 + hold + 0.10)
        x = g.wall(far, y)
        for h in (-0.055, 0.045):
            g.add(box((min(x, x1) - 0.05, y + h, min(z, far)), (x1 - 0.045, y + h + 0.03, max(z, far))), PAINT, 0.85)
        g.add(box((x - 0.03, y - 0.09, far - 0.02), (x1 - 0.04, y + 0.10, far + 0.02)), PAINT, 0.9)
    g.add(boss(z, y, R * 0.17, min(wall, x1) - 0.04, g.mid, 8), PAINT, 0.7)
    if style == "crank":
        root = (z + toward * R * 0.55, y + R * 0.10)
        g.add(link(root, (z, y), R * 0.24, R * 0.19, max(wall, x1 - 0.06), x1, 9), PAINT, 0.95)
        g.add(boss(*root, R * 0.34, wall - 0.04, x1 + 0.008, 11), PAINT, 0.9)
        g.add(studs(*root, R * 0.24, x1 + 0.006, 6, 0.011), PAINT, 0.7)
    elif style == "fork":
        root = (z + toward * (R + 0.16), y + 0.02)
        x0, x2 = max(wall, x1 - 0.05), x1
        g.add(slab([(z - toward * 0.05, y - 0.04), (root[0], root[1] - 0.05), (root[0], root[1] + 0.05), (z - toward * 0.05, y + 0.04)], x0, x2), PAINT, 1.0)
        g.add(slab([(z - 0.05, y - 0.013), (root[0] - toward * 0.1, y - 0.010), (root[0] - toward * 0.1, y + 0.022), (z - 0.05, y + 0.013)][::1], x2 - 0.001, x2 + 0.002), HOLE, 1.0)
        mid = (x0 + x2) / 2 + 0.03
        g.add(rod((mid, root[1], root[0]), (mid, y, z + toward * 0.02), 0.014, 6), STEEL, 1.0)
        g.add(rod((mid, root[1], root[0] - toward * 0.05), (mid, root[1], root[0] - toward * 0.02), 0.030, 6), STEEL, 0.9)
        g.add(box((wall - 0.03, root[1] - 0.06, root[0] - 0.03), (x2 + 0.03, root[1] + 0.06, root[0] + 0.03)), PAINT, 0.9)
    elif style == "disc":
        root = (z + toward * R * 0.35, y + R * 0.06)
        g.add(boss(*root, R * 0.52, wall - 0.04, x1 - 0.01, 16), PAINT, 0.9)
        g.add(studs(*root, R * 0.43, x1 - 0.012, 12, 0.012, 0.01), PAINT, 0.65)
        g.add(link(root, (z, y), R * 0.24, R * 0.17, x1 - 0.012, x1 + 0.02, 8), PAINT, 1.0)
    elif style == "ram":  # From the nearest road wheel's arm, as on American tanks.
        other = (z + toward * (R * 1.9), y - R * 0.25)
        root = (z + toward * R * 0.45, y - R * 0.12)
        g.add(link(root, (z, y), R * 0.22, R * 0.18, max(wall, x1 - 0.06), x1, 9), PAINT, 0.95)
        g.add(boss(*root, R * 0.30, wall - 0.04, x1 + 0.004, 10), PAINT, 0.9)
        g.add(rod((x1 - 0.03, root[1] - R * 0.05, root[0]), (x1 - 0.03, other[1], other[0]), R * 0.07, 7), STEEL, 1.0)
        p = _mean(root, other, 0.45)
        g.add(rod((x1 - 0.03, p[1] - R * 0.03, p[0]), (x1 - 0.03, other[1], other[0]), R * 0.125, 9), PAINT, 1.0)
    elif style == "spring":  # A sprung bracket: a coil on a rod behind the axle.
        root = (z + toward * (R + 0.24), y + 0.03)
        x = (max(wall, x1 - 0.06) + x1) / 2
        g.add(rod((x, root[1], root[0]), (x, y, z), 0.018, 6), STEEL, 1.0)
        g.add(coil((x, root[1], root[0]), (x, y + 0.012, z + toward * R * 0.62), 0.042, 6 if g.q > 0.55 else 4, 8), STEEL, 1.1)
        g.add(box((wall - 0.03, root[1] - 0.05, root[0] - 0.02), (x + 0.05, root[1] + 0.05, root[0] + 0.02)), PAINT, 0.9)
        g.add(link((z + toward * R * 0.6, y + 0.01), (z, y), 0.05, 0.05, x - 0.02, x + 0.03, 7), PAINT, 0.95)
    elif style == "trail":  # An idler that rests on the ground at the end of a long arm.
        root = (z - toward * -1 * R * 1.15, y + R * 0.42)
        g.add(link(root, (z, y), R * 0.24, R * 0.18, max(wall, x1 - 0.06), x1, 9), PAINT, 0.95)
        g.add(boss(*root, R * 0.34, wall - 0.04, x1 + 0.01, 11), PAINT, 0.9)
        up = (root[0] - toward * -1 * R * 0.1, root[1] + R * 0.5)
        g.add(link(root, up, R * 0.18, R * 0.12, x1 - 0.03, x1 + 0.005, 7), PAINT, 0.9)


def jockey(g, place, size=1.0, lean=0.6):
    """The bracket of an unsprung wheel that helps over obstacles: a cast arm down from
    the hull, outside of the wheel."""
    z, y, r = place
    root = (z + lean * r, y + r * 2.0)
    wall = g.wall(root[0], root[1])
    x1 = g.face + 0.004
    g.add(slab([(root[0] - r * 0.6, root[1] - r * 0.5), (root[0] + r * 0.6, root[1] - r * 0.5), (root[0] + r * 0.6, root[1] + r * 0.45), (root[0] - r * 0.6, root[1] + r * 0.45)], wall - 0.02, x1 + 0.01), PAINT, 0.95)
    g.add(link(root, (z, y), r * 0.44, r * 0.30, x1, x1 + 0.028, 9), PAINT, 1.0)
    g.add(boss(z, y, r * 0.22, x1 + 0.026, x1 + 0.044, 8), PAINT, 0.85)
    g.add(join(*[head(root[0] + a * r * 0.4, root[1] + b * r * 0.3, x1 + 0.027, 0.010) for a in (-1, 1) for b in (-1, 1)]), PAINT, 0.75)


def scraper(g, end, toward=1):
    """A blade that keeps mud off the sprocket."""
    z, y, r = end
    at = z + toward * (r + 0.07)
    g.add(box((g.wall(at, y) - 0.02, y - 0.05, at - 0.012), (g.mid + g.sprock + 0.03, y + 0.05, at + 0.012)), PAINT, 0.9)
    g.add(slab([(at, y - 0.05), (at, y + 0.05), (at - toward * 0.06, y + 0.02), (at - toward * 0.06, y - 0.02)], g.mid - 0.03, g.mid + 0.03), STEEL, 1.0)


def halfaxles(g, w):
    """A lorry's swinging half axles with their leaf springs and dampers."""
    for a, b in zip(w[::2], w[1::2]):
        zc = (a[0] + b[0]) / 2
        for z, y, r in (a, b):
            g.add(rod((g.wall(z, y + 0.1) - 0.05, y + 0.08, z), (g.back + 0.02, y, z), 0.085, 9), PAINT, 0.9)
            g.add(boss(z, y, r * 0.44, g.back - 0.05, g.back + 0.02, 12), PAINT, 0.8)
            g.damper((z + 0.14, y + 0.02), (z + 0.20, y + 0.55), g.back - 0.10)
        x = g.back - 0.16
        for part in leaves((a[0], a[1] + 0.13), (b[0], b[1] + 0.13), 0.09, 9, 0.014, x, x + 0.08, g.q):
            g.add(*part)
        g.add(box((x - 0.02, a[1] + 0.12, zc - 0.09), (x + 0.10, a[1] + 0.42, zc + 0.09)), PAINT, 0.9)
