"""Running gear in detail: wheels, sprockets, and the springs, arms and brackets that
carry them. `gears.py` says which tank has which.

Everything is made for the right side in Sprocket's frame: +X away from the hull, +Y up,
+Z ahead. A part is a list of (shape, kind, tint): what it is made of, by the names
below, and how light it is against others of its kind.
"""

import numpy as np

from shapes import TAU, box, drum, flat, join, lathe, move, rod

# What a surface is made of; the same numbers as in `bake.py`.
PAINT, STEEL, DARK, RUST, WOOD, RUBBER, HOLE = 1, 3, 4, 5, 6, 8, 9
CAMO = 11  # Paint in the tank's pattern, for plates large enough to show it.

plain = False  # Whether small things are to be made with few triangles; `regear.py` sets it.


# --- solids -------------------------------------------------------------------

def ring(z, y, r, count, first=0.0):
    a = first + np.arange(count) / count * TAU
    return np.stack([z + r * np.cos(a), y + r * np.sin(a)], axis=1)


def hull(points):
    """The convex outline of points (z, y), anticlockwise."""
    points = sorted(map(tuple, np.round(points, 6)))
    def half(line):
        out = []
        for p in line:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 1e-12:
                out.pop()
            out.append(p)
        return out[:-1]
    return np.array(half(points) + half(points[::-1]))


def slab(outline, x0, x1, back=False):
    """A plate with a convex outline (z, y), from x0 near the hull to x1."""
    line, n = np.array(outline, float), len(outline)
    area = np.sum(line[:, 0] * np.roll(line[:, 1], -1) - line[:, 1] * np.roll(line[:, 0], -1))
    if area < 0:
        line = line[::-1]
    a, b = (np.column_stack([np.full(n, x), line[:, 1], line[:, 0]]) for x in (x0, x1))
    tris = [[b[0], b[i + 1], b[i]] for i in range(1, n - 1)]
    if back:
        tris += [[a[0], a[i], a[i + 1]] for i in range(1, n - 1)]
    for i in range(n):
        j = (i + 1) % n
        tris += [[a[i], b[i], b[j]], [a[i], b[j], a[j]]]
    return flat(tris)


def split(shape, most=0.22):
    """Cuts large triangles up, so that colours at their corners can show a pattern."""
    tris, done = shape[0], []
    while len(tris):
        long = np.linalg.norm(tris - np.roll(tris, -1, axis=1), axis=2)
        small = long.max(axis=1) < most
        done.append(tris[small])
        tris, k = tris[~small], long[~small].argmax(axis=1)
        i = np.arange(len(tris))
        a, b, c = tris[i, k], tris[i, (k + 1) % 3], tris[i, (k + 2) % 3]
        tris = np.concatenate([np.stack([a, (a + b) / 2, c], axis=1), np.stack([(a + b) / 2, b, c], axis=1)])
    return flat(np.concatenate(done))


def link(p, q, rp, rq, x0, x1, n=10):
    """An arm with a round end at each of two places (z, y)."""
    return slab(hull(np.concatenate([ring(*p, rp, n), ring(*q, rq, n)])), x0, x1)


def boss(z, y, r, x0, x1, n=10, top=None):
    """A round boss about X, its back open."""
    top = r if top is None else top
    return move(lathe([(x0, r), (x1, top), (x1, 0)], "x", n), _at(0, y, z))


def _at(x, y, z):
    at = np.eye(4)
    at[:3, 3] = x, y, z
    return at


def studs(z, y, r, x, count, size=0.011, high=0.012, first=0.0):
    """Bolt heads in a ring."""
    return join(*[head(a, b, x, size, high) for a, b in ring(z, y, r, count, first)])


def head(z, y, x, size=0.011, high=0.012):
    if plain:
        return stub(ring(z, y, size * 1.15, 4), x, x + high)
    return slab(ring(z, y, size, 5), x, x + high)


def stub(outline, x0, x1):
    """A pointed bolt head: four triangles do where no more can be spent."""
    a = np.column_stack([np.full(len(outline), x0), outline[:, 1], outline[:, 0]])
    top = np.array([x1, *outline.mean(axis=0)[::-1]])
    return flat(np.array([[a[i], top, a[(i + 1) % len(a)]] for i in range(len(a))]))


def ribbon(line, x0, x1, thick, under=True):
    """A strip along (z, y) points, its thickness below the line."""
    line = np.array(line, float)
    step = np.gradient(line, axis=0)
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    out = np.stack([-step[:, 1], step[:, 0]], axis=1)
    out *= np.where(out[:, 1:] < 0, -1, 1)
    low = line - out * thick
    p = lambda a, x: np.array([x, a[1], a[0]])  # noqa: E731
    tris = []
    for i in range(len(line) - 1):
        a, b, c, d = line[i], line[i + 1], low[i + 1], low[i]
        quads = [(p(a, x0), p(b, x0), p(b, x1), p(a, x1)), (p(d, x1), p(a, x1), p(b, x1), p(c, x1))]
        if under:
            quads.append((p(d, x1), p(c, x1), p(c, x0), p(d, x0)))
        for q in quads:
            tris += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    for i, o in ((0, -1), (-1, 1)):
        q = p(line[i], x0), p(line[i], x1), p(low[i], x1), p(low[i], x0)
        tris += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    tris = np.array(tris)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    # Turn each face away from the strip's own middle there.
    mid = (line + low) / 2
    near = np.linalg.norm(tris.mean(1)[:, None, [2, 1]] - mid[None], axis=2).argsort(axis=1)[:, :2]
    inner = np.column_stack([np.full(len(tris), (x0 + x1) / 2), mid[near].mean(1)[:, ::-1]])
    wrong = np.einsum("ij,ij->i", n, tris.mean(1) - inner) < 0
    tris[wrong] = tris[wrong][:, ::-1]
    return flat(tris)


def leaves(p, q, rise, count, thick, x0, x1, q_=1.0, least=0.18):
    """A pack of leaf springs between two ends (z, y); `rise` is how far its middle lies
    above the line between them. The longest leaf is the lowest, or the highest if the
    pack hangs (`rise` below 0)."""
    p, q = np.array(p, float), np.array(q, float)
    out, steps = [], 5 if q_ > 0.75 else 4
    way = 1 if rise >= 0 else -1
    for k in range(count):
        half = 1 - (1 - least) * k / max(count - 1, 1)
        s = np.linspace(-half, half, steps)[:, None]
        line = (p + q) / 2 + (q - p) / 2 * s + [0, 1] * (rise * (1 - s * s)) + [0, way * thick * k]
        out.append((ribbon(line, x0, x1, thick * 0.96, k == (0 if way > 0 else count - 1)), PAINT, 1.0 if k % 2 else 0.55))
    return out


def quarter(root, tip, drop, count, thick, x0, x1, q_=1.0):
    """A quarter of an ellipse: a pack held at one end, longest leaf lowest."""
    root, tip = np.array(root, float), np.array(tip, float)
    out, steps = [], 4 if q_ > 0.75 else 3
    for k in range(count):
        far = 1 - 0.75 * k / max(count - 1, 1)
        s = np.linspace(0, far, steps)[:, None]
        line = root + (tip - root) * s + [0, 1] * (drop * s * (1 - s) * 2) + [0, thick * k]
        out.append((ribbon(line, x0, x1, thick * 0.96, k == 0), PAINT, 1.0 if k % 2 else 0.55))
    return out


def coil(a, b, r, turns, n=8, wire=0.35):
    """A coil spring between two points, as its turns stacked."""
    a, b = np.array(a, float), np.array(b, float)
    long = np.linalg.norm(b - a)
    line = [(0, r * (1 - wire))]
    for k in range(turns):
        line += [((k + 0.45) * long / turns, r), ((k + 1) * long / turns, r * (1 - wire))]
    shape = lathe(line, "y", n, 20)
    y = (b - a) / long
    x = np.cross(y, (0, 0, 1) if abs(y[2]) < 0.9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    at = np.eye(4)
    at[:3, :3] = np.array([x, y, np.cross(x, y)]).T
    at[:3, 3] = a
    return move(shape, at)


def volute(z, y0, y1, x, r, n=8):
    """A volute spring: a strip wound to a cone, in steps."""
    h = y1 - y0
    line = [(y0, r), (y0 + h * 0.34, r * 0.97), (y0 + h * 0.34, r * 0.80), (y0 + h * 0.62, r * 0.77), (y0 + h * 0.62, r * 0.58), (y1, r * 0.55)]
    return move(lathe(line, "y", n, 20), _at(x, 0, z))


# --- wheels -------------------------------------------------------------------
# A wheel turns about X at the origin; its outer face looks to +X. `x0` is where its
# inner face is and `w` how wide it is.

def spots(x, at, r, count, n=7, first=0.0, long=1.0):
    """Dark openings in a face."""
    tris = []
    for a in first + np.arange(count) / count * TAU:
        y, z = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        rim = [y * (at + r * np.cos(t)) + z * r * long * np.sin(t) for t in np.arange(n) / n * TAU]
        rim = [(x, *p) for p in rim]
        tris += [[rim[0], rim[i], rim[i + 1]] for i in range(1, n - 1)]
    tris = np.array(tris)
    wrong = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 0] < 0
    tris[wrong] = tris[wrong][:, ::-1]
    return flat(tris)


def knobs(x, at, count, size, high, first=0.0, n=5):
    """Bolts on a wheel's face, or lumps of its casting."""
    out = []
    for a in first + np.arange(count) / count * TAU:
        spot = at * np.sin(a), at * np.cos(a)
        out.append(stub(ring(*spot, size * 1.15, 4, a), x - 0.002, x + high * 1.2) if plain else slab(ring(*spot, size, n, a), x - 0.002, x + high))
    return join(*out)


def spokes(r0, r1, x0, x1, half0, half1, count, first=0.0, bend=0.0):
    """Tapered bars from the hub to the rim, without the faces nobody sees."""
    out = []
    for a in first + np.arange(count) / count * TAU:
        y, z = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        corner = lambda r, s, x: np.array([x, *(y * r + z * s)])  # noqa: B023, E731
        a0, a1, b0, b1 = corner(r0, -half0, x1 + bend), corner(r0, half0, x1 + bend), corner(r1, -half1, x1), corner(r1, half1, x1)
        c0, c1, d0, d1 = corner(r0, -half0, x0), corner(r0, half0, x0), corner(r1, -half1, x0), corner(r1, half1, x0)
        for q in ((a0, b0, b1, a1), (a0, c0, d0, b0), (a1, b1, d1, c1), (c0, c1, d1, d0)):
            out += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    tris = np.array(out).reshape(count, 8, 3, 3)
    middle = tris.mean(axis=(1, 2), keepdims=True)
    n = np.cross(tris[:, :, 1] - tris[:, :, 0], tris[:, :, 2] - tris[:, :, 0])
    wrong = np.einsum("ijk,ijk->ij", n, tris.mean(2) - middle[:, :, 0]) < 0
    tris[wrong] = tris[wrong][:, ::-1]
    return flat(tris)


def ribs(at0, at1, x0, x1, count, thick=0.012, first=0.0):
    """Stiffening webs that stand on a dish: `x0` at the hub, `x1` at the rim."""
    tris = []
    for a in first + np.arange(count) / count * TAU:
        y, z = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)]) * thick / 2
        p = lambda r, s, x: (x, *(y * r + z * s))  # noqa: B023, E731
        low0, low1 = x0 - 0.03, x1 - 0.03
        tris += [[p(at0, -1, x0), p(at1, -1, x1), p(at1, 1, x1)], [p(at0, -1, x0), p(at1, 1, x1), p(at0, 1, x0)]]
        tris += [[p(at0, 1, x0), p(at1, 1, x1), p(at1, 1, low1)], [p(at0, 1, x0), p(at1, 1, low1), p(at0, 1, low0)]]
        tris += [[p(at0, -1, x0), p(at1, -1, low1), p(at1, -1, x1)], [p(at0, -1, x0), p(at0, -1, low0), p(at1, -1, low1)]]
    return flat(tris)


def road(r, x0, w, n, tyre=0.12, face=((0.84, 0.55), (0.45, 0.35)), hub=0.24, out=1.05, holes=None, bolts=None, nuts=None, webs=None, spoke=None, cap=True, lip=0.05, split=False, steel=False):
    """A wheel. Lengths across are shares of the radius, lengths along X of the width.
    `tyre` is how thick the rubber is, `face` the points of the dish from the rim in,
    `hub` the radius of the hub and `out` how far it stands out. `holes` is (count,
    size, place, length), `bolts` (count, place, size) near the hub, `nuts` the same
    near the rim, `webs` (count,) of ribs, `spoke` (count, half a width) for an open
    wheel. `split` cuts a groove in the tyre, `steel` leaves the rim bare."""
    X = lambda s: x0 + w * s  # noqa: E731
    rim, parts = r * (1 - tyre), []
    if tyre:
        line = [(X(0), rim), (X(0), r * 0.985), (X(0.1), r)]
        if split:
            line += [(X(0.42), r), (X(0.5), r * 0.96), (X(0.58), r)]
        line = [(X(0), rim), (X(0), r), (X(1), r), (X(1), rim)] if plain else [*line, (X(0.9), r), (X(1), r * 0.985), (X(1), rim)]
        parts.append((lathe(line, "x", n), RUBBER, 1.0))
    edge = [] if tyre and not spoke else [(X(0), rim)] if tyre else [(X(0), r * 0.9), (X(0), r)]
    bare = STEEL if steel else PAINT
    if spoke:
        count, half, *more = spoke
        bend = more[0] * w if more else 0.0
        parts.append((lathe([*edge, (X(1), rim), (X(1), rim * (1 - 2 * lip)), (X(0), rim * (1 - 2 * lip)), edge[0]], "x", n), bare, 1.0))
        parts.append((spokes(r * hub * 0.8, rim * (1 - 1.9 * lip), X(0.3), X(0.72), r * half, r * half * 0.8, count, bend=bend), PAINT, 1.0))
        parts.append((lathe([(X(0.1), 0), (X(0.1), r * hub), (X(out - 0.15), r * hub), (X(out), r * hub * 0.75), (X(out), 0)], "x", max(8, n // 2)), PAINT, 1.0))
    else:
        line = [*edge, (X(1), rim), (X(1), rim * (1 - lip)), *[(X(b), r * a) for a, b in face], (X(face[-1][1]), r * hub)]
        line += [(X(out - 0.12), r * hub * 0.94), (X(out), r * hub * 0.7)] if cap and not plain else [(X(out), r * hub * 0.8)] if cap else [(X(out), r * hub * 0.96)]
        line.append((X(out), 0))
        parts.append((lathe(line, "x", n), PAINT, 1.0))
        parts.append((lathe([(X(0.12), 0), (X(0.12), rim)], "x", max(8, n // 2)), PAINT, 0.5))
    depth = lambda at: float(np.interp(at, *np.array(sorted([(a, b) for a, b in face] + [(hub, face[-1][1]), ((1 - tyre) * (1 - lip), 1.0)])).T))  # noqa: E731
    if holes:
        count, size, at, *more = holes
        long = more[0] if more else 1.0
        parts.append((spots(X(depth(at)) + 0.0025, r * at, r * size, count, 7 if n > 14 else 5, long=long, first=more[1] if len(more) > 1 else 0.0), HOLE, 1.0))
    if webs and not spoke:
        count, *more = webs
        parts.append((ribs(r * hub * 0.95, r * face[0][0], X(out - 0.2), X(face[0][1]) + 0.012, count, r * 0.06), PAINT, 1.0))
    if bolts and n > 8:
        count, at, size = bolts
        base = X(out) if at < hub * 0.95 else X(0.72 if spoke else depth(at))
        parts.append((knobs(base, r * at, count, size, 0.012), PAINT, 0.8))
    if nuts and n > 8:
        count, at, size = nuts
        parts.append((knobs(X(1.0 if at > (1 - tyre) * (1 - lip) else depth(at)), r * at, count, size, 0.010, 0.2), PAINT, 0.8))
    return parts


def twin(r, half, w, n, **about):
    """Two wheels on one axle, `half` from the middle of the belt to the middle of each."""
    line = [(-half - w / 2, r * 0.62), (-half - w / 2, r), (-half + w / 2, r), (-half + w / 2, r * 0.62)]
    back = [(lathe(line, "x", max(10, n * 3 // 4)), RUBBER if about.get("tyre", 0.12) else PAINT, 0.8)]
    back.append((lathe([(-half, 0), (-half, r * 0.64)], "x", 8), PAINT, 0.4))
    back.append((lathe([(-half, r * 0.2), (half - w / 2, r * 0.2)], "x", 8), PAINT, 0.5))
    return back + road(r, half - w / 2, w, n, **about)


def teeth(r, x, w, count, high, wide=0.52):
    """The teeth of one ring. `r` is where they stand, `high` how far they reach."""
    out, half = [], TAU / count / 2 * r * wide
    for a in np.arange(count) / count * TAU:
        y, z = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        line = [y * (r - 0.012) - z * half, y * (r + high) - z * half * 0.38, y * (r + high) + z * half * 0.38, y * (r - 0.012) + z * half]
        a_, b_ = ([(k, *p) for p in line] for k in (x, x + w))
        out += [[b_[0], b_[1], b_[2]], [b_[0], b_[2], b_[3]], [a_[0], a_[2], a_[1]], [a_[0], a_[3], a_[2]]]
        for i in range(3):
            out += [[a_[i], b_[i + 1], b_[i]], [a_[i], a_[i + 1], b_[i + 1]]]
    tris = np.array(out).reshape(count, 10, 3, 3)
    n = np.cross(tris[:, :, 1] - tris[:, :, 0], tris[:, :, 2] - tris[:, :, 0])
    wrong = np.einsum("ijk,ijk->ij", n, tris.mean(2) - tris.mean(axis=(1, 2))[:, None]) < 0
    tris[wrong] = tris[wrong][:, ::-1]
    return flat(tris)


def sprocket(r, half, w, n, count=19, high=0.032, style="dish", holes=None, bolts=(12, 0.80, 0.012), hub=0.30, out=0.35, dish=0.45, spoke=None, rims=2, cap=True, ring_=0.80, nuts=8, drumlike=True):
    """A driven wheel: toothed rings `half` from the middle and `w` wide, and a face.
    `style` is a dish, or `open`, where spokes show. Lengths along X are shares of `half`."""
    parts = []
    for side in (-1, 1)[-rims:] if rims == 2 else (0,):
        x = side * half - w / 2
        seen = side >= 0
        line = [(x, r * ring_), (x, r), (x + w, r), (x + w, r * ring_)]
        parts.append((lathe(line if seen else line[1:3], "x", n), STEEL if not seen else PAINT, 0.9))
        parts.append((teeth(r, x, w, count, high), STEEL, 0.9))
    front = (half if rims == 2 else 0) + w / 2
    deep = front - max(half, w) * dish
    if style == "open":
        k, wide = spoke or (6, 0.09)
        parts.append((spokes(r * hub * 0.8, r * ring_ * 1.03, deep - w, front - w * 0.3, r * wide, r * wide * 1.2, k), PAINT, 1.0))
        parts.append((lathe([(front - w, r * ring_), (front, r * ring_)][::-1], "x", n), PAINT, 0.7))
        parts.append((lathe([(-half, r * hub), (front + half * out * 0.4, r * hub), (front + half * out, r * hub * 0.7), (front + half * out, 0)], "x", max(8, n // 2)), PAINT, 1.0))
    else:
        face = [(front, r * ring_), (front - 0.004, r * ring_ * 0.93), (deep, r * ring_ * 0.80), (deep, r * hub * 1.08), (deep + half * out * 0.8, r * hub)]
        face += [(deep + half * out * 1.3, r * hub * 0.72)] if cap else []
        parts.append((lathe([*face, (face[-1][0], 0)], "x", n), PAINT, 1.0))
        if drumlike and rims == 2:
            parts.append((lathe([(-half, r * 0.72), (half, r * 0.72)], "x", max(8, n * 2 // 3)), PAINT, 0.6))
        parts.append((lathe([(-front * 0.9, 0), (-front * 0.9, r * 0.84)], "x", max(8, n // 2)), PAINT, 0.5))
        if holes:
            number, size, at, *more = holes
            parts.append((spots(deep + 0.0025, r * at, r * size, number, 7, long=more[0] if more else 1.0), HOLE, 1.0))
        if nuts and n > 12:
            parts.append((knobs(face[-1][0], r * hub * (0.5 if cap else 0.78), nuts, 0.011, 0.012), PAINT, 0.8))
    if bolts and n > 12:
        number, at, size = bolts
        parts.append((knobs(front if at > ring_ * 0.93 else deep, r * at, number, size, 0.012, 0.1), PAINT, 0.75))
    return parts


def small(r, half, w, n, rubber=True, pair=True, hub=0.45, holes=0):
    """A return roller: one or two narrow wheels with a cap."""
    parts, rim = [], r * (0.74 if rubber else 1)
    for side in (-1, 1) if pair else (1,):
        x = (side * half if pair else 0) - w / 2
        if rubber:
            parts.append((lathe([(x, rim), (x, r), (x + w, r), (x + w, rim)], "x", n), RUBBER, 1.0))
        else:
            parts.append((lathe([(x, r * 0.6), (x, r), (x + w, r), (x + w, r * 0.86)], "x", n), STEEL, 0.8))
        if side > 0:
            top = rim if rubber else r * 0.86
            parts.append((lathe([(x + w, top), (x + w * 0.6, top * 0.84), (x + w * 0.6, r * hub), (x + w * 1.25, r * hub * 0.9), (x + w * 1.25, 0)], "x", n), PAINT, 1.0))
            if holes:
                parts.append((spots(x + w * 0.6 + 0.002, r * 0.56, r * 0.09, holes, 5), HOLE, 1.0))
    if pair:
        parts.append((lathe([(-half, r * 0.5), (half, r * 0.5)], "x", 7), PAINT, 0.6))
    return parts
