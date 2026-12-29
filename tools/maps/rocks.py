"""The boulders, and the boxes that stop shells and tanks at them. Four shapes, each in the
colours of four kinds of country. A boulder is a lump cut by many planes, as jointed stone
breaks; its boxes are fitted to it layer by layer, so that a shell that seems to pass a rock
does pass it.

Usage: python tools/maps/rocks.py    measures how well the boxes fit the shapes"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.optimize import minimize

from shapes import Model, linear

FOOT = -0.55  # the bottom of the lumps they are cut from
ROOT = -2.2  # how far they go straight down below their widest, so that no air shows on slopes
TILE = 3.2
# The lumps of each shape: centre, half sizes, turn, height of the middle.
SHAPES = {
    "rock-1": [((-0.55, 0.05), (1.85, 1.75, 1.15), 6), ((1.65, -0.1), (0.85, 1.05, 0.95), -28)],
    "rock-2": [((0.75, 0.0), (1.65, 1.65, 1.15), -14), ((-1.4, 0.1), (1.1, 1.2, 1.0), 24)],
    "rock-3": [((0.0, 0.0), (1.45, 1.8, 1.12), 32), ((-1.65, 0.2), (0.85, 0.95, 0.85), -10), ((1.65, 0.1), (0.85, 1.25, 0.9), 12)],
    "rock-4": [((-0.95, 0.0), (1.55, 1.45, 1.12), -8), ((1.05, 0.0), (1.4, 1.75, 1.05), 20)],
}
# Prefix of the model: stone, its paler parts, and what lies on top of it.
STONES = {
    "": ((0.80, 0.78, 0.73), (0.97, 0.95, 0.88), (0.52, 0.58, 0.34)),
    "snow-": ((0.62, 0.65, 0.70), (0.80, 0.83, 0.88), "snow"),
    "red-": ((0.86, 0.55, 0.38), (1.0, 0.76, 0.55), (0.98, 0.80, 0.58)),
    "coal-": ((0.42, 0.41, 0.42), (0.60, 0.57, 0.54), (0.50, 0.43, 0.34)),
}


def sphere(rounds):
    """An icosahedron, its faces split in four `rounds` times."""
    g = (1 + 5**0.5) / 2
    p = [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]
    t = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    p = np.array(p, float) / np.linalg.norm(p[0])
    for _ in range(rounds):
        edges = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
        pairs, where = np.unique(edges, axis=0, return_inverse=True)
        mid = p[pairs].sum(1)
        mid /= np.linalg.norm(mid, axis=1, keepdims=True)
        a, b, c = (where.reshape(3, -1) + len(p))
        p = np.vstack([p, mid])
        t = np.vstack([np.stack(q, 1) for q in ((t[:, 0], a, c), (t[:, 1], b, a), (t[:, 2], c, b), (a, b, c))])
    return p, t


class Lump:
    """One boulder: how far it reaches from its centre in each direction."""

    def __init__(self, spot, half, yaw, rng):
        self.half = np.array(half)
        # The middle lies low, so that most of the lower half is in the ground.
        self.half[1] = (half[1] - FOOT) / 2
        self.centre = np.array([spot[0], FOOT + self.half[1], spot[1]])
        a = np.radians(yaw)
        self.turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        n = rng.normal(size=(15, 3))
        n[:, 1] *= 0.8
        # Steep sides, a sloping top, a flat foot.
        n = np.vstack([n, [(1, 0.1, 0.1), (-1, 0.15, -0.1), (0.1, 0.12, 1), (-0.1, 0.1, -1), (0.2, 1, 0.12), (-0.25, 1, -0.2), (0, -1, 0)]])
        self.normals = n / np.linalg.norm(n, axis=1, keepdims=True)
        self.reach = np.concatenate([rng.uniform(0.74, 0.98, 15), rng.uniform(0.84, 0.95, 6), [1]])
        self.waves = [(rng.normal(size=3) * f, rng.uniform(0, 6.28), 0.036 / f**0.7) for f in (2.5, 4, 6, 9, 13, 18) for _ in range(3)]
        # Cut or not, it is as large as was asked for.
        self.stretch = np.ones(3)
        d = sphere(3)[0]
        self.stretch = 1 / np.abs(d * self.radius(d)[:, None]).max(0)

    def radius(self, d):
        """In the frame where the lump is a unit ball."""
        toward = np.maximum(d @ self.normals.T, 1e-3)
        r = (self.reach / toward).min(-1)
        r = np.minimum(r, 1.12)
        return r + sum(k * np.sin(d @ w + a) for w, a, k in self.waves)

    def points(self, d):
        # From the middle down it keeps its width to the root, then closes.
        flat = d * (1, 0, 1)
        wide = np.linalg.norm(flat, axis=1, keepdims=True)
        flat = np.where(wide > 1e-6, flat / np.maximum(wide, 1e-6), (1.0, 0, 0))
        steep = np.arctan2(-d[:, 1:2], wide) / (np.pi / 2)
        low = flat * self.radius(flat)[:, None] * np.clip((1 - steep) / 0.3, 0, 1) * self.half * self.stretch
        low[:, 1:2] = np.clip(steep / 0.7, 0, 1) * (ROOT - self.centre[1])
        q = np.where(d[:, 1:2] < 0, low, d * self.radius(d)[:, None] * self.half * self.stretch)
        return q @ self.turn.T + self.centre

    def holds(self, p):
        q = (p - self.centre) @ self.turn / (self.half * self.stretch)
        q[..., 1] = np.maximum(q[..., 1], 0)
        far = np.linalg.norm(q, axis=-1)
        return (p[..., 1] > ROOT) & (far < self.radius(q / np.maximum(far, 1e-6)[..., None]))


def lumps(name):
    rng = np.random.default_rng(sum(map(ord, name)) * 7)
    return [Lump(*s, rng) for s in SHAPES[name]]


def fit(holds, middle, top, foot=ROOT, layers=5, grid=0.06, wide=2.4):
    """Boxes that cover a shape: two crossed ones in each of its layers. `holds` tells which
    points are in it, `middle` is where it stands on the ground."""
    heights = np.linspace(0, top, layers + 1)
    boxes = []
    axis = np.arange(-wide, wide, grid)
    x, z = np.meshgrid(axis, axis)
    for i, (low, high) in enumerate(zip(heights, heights[1:])):
        levels = np.linspace(low, high, 7)[1::2]
        inside = np.mean([holds(np.stack([x + middle[0], np.full(x.shape, y), z + middle[1]], -1)) for y in levels], 0)
        if inside.sum() * grid**2 < 0.08:
            continue
        # Half in, half out counts for either; the rest should be told apart.
        gain = 2 * inside - 1

        def cover(v):
            out = np.full(x.shape, -9.0)
            for cx, cz, hx, hz, a in v.reshape(-1, 5):
                u, w = (x - cx) * np.cos(a) - (z - cz) * np.sin(a), (x - cx) * np.sin(a) + (z - cz) * np.cos(a)
                out = np.maximum(out, np.minimum(abs(hx) - np.abs(u), abs(hz) - np.abs(w)))
            return np.clip(out / grid + 0.5, 0, 1)

        w = inside / inside.sum()
        mx, mz = (w * x).sum(), (w * z).sum()
        spread = np.linalg.eigh(np.cov(np.stack([x.ravel(), z.ravel()]), aweights=w.ravel()))
        long, short = np.sqrt(spread[0][::-1]) * 1.6
        along = np.arctan2(-spread[1][1, 1], spread[1][0, 1])
        best = None
        for turn in (0.35, 0.8):
            start = np.array([mx, mz, long, short, along + turn / 2, mx, mz, long * 0.95, short, along - turn / 2])
            simplex = np.vstack([start, start + np.diag([0.15, 0.15, 0.2, 0.2, 0.2] * 2)])
            found = minimize(lambda v: -(cover(v) * gain).sum(), start, method="Nelder-Mead", options={"maxiter": 800, "initial_simplex": simplex, "xatol": 0.01, "fatol": 0.2})
            if best is None or found.fun < best.fun:
                best = found
        for cx, cz, hx, hz, a in best.x.reshape(-1, 5):
            y0 = foot if i == 0 else low
            boxes.append(((middle[0] + cx, (y0 + high) / 2, middle[1] + cz), (abs(hx), (high - y0) / 2, abs(hz)), round(float(np.degrees(a)) % 180, 1)))
    return boxes


def fitted(job):
    """The boxes of one boulder of a shape."""
    name, k = job
    lump = lumps(name)[k]
    top = lump.points(sphere(3)[0])[:, 1].max()
    return fit(lump.holds, (lump.centre[0], lump.centre[2]), top)


def creased(p, tris, sharp=0.9):
    """A normal for each corner of each face: neighbours that lie nearly level are smoothed."""
    n = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
    unit = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    order = np.argsort(tris.ravel(), kind="stable")
    face = order // 3
    starts = np.searchsorted(tris.ravel()[order], np.arange(len(p) + 1))
    out = np.zeros((len(tris), 3, 3))
    for v in range(len(p)):
        around = face[starts[v] : starts[v + 1]]
        near = unit[around] @ unit[around].T > sharp
        out[around, order[starts[v] : starts[v + 1]] % 3] = near @ n[around]
    return out / np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-12), unit


def rock(kit, name, stone):
    m = Model(kit)
    dark, pale, cover = STONES[stone]
    dark, pale = linear(dark), linear(pale)
    rng = np.random.default_rng(5)
    waves = [(rng.normal(size=3) * f, rng.uniform(0, 6.28)) for f in (0.8, 1.5, 2.6, 4) for _ in range(2)]
    parts = lumps(name)
    for k, lump in enumerate(parts):
        d, tris = sphere(4 if lump.half[0] > 1.2 else 3)
        p = lump.points(d)
        # Nobody sees what is deep in the ground or inside the next boulder.
        hidden = p[:, 1] < ROOT + 0.1
        for other in parts[:k] + parts[k + 1 :]:
            hidden |= other.holds(p + (other.centre - p) * -0.06)
        tris = tris[~hidden[tris].all(1)]
        normals, flat = creased(p, tris)
        q, n = p[tris], normals
        shade = sum(np.sin(q @ w + a) for w, a in waves) / len(waves)
        colour = dark + (pale - dark) * np.clip(0.5 + 0.9 * shade, 0, 1)[..., None]
        # Damp and dark at the foot.
        colour = colour * (0.62 + 0.38 * np.clip((q[..., 1] + 0.1) / 0.6, 0, 1))[..., None]
        if cover == "snow":
            # By the smoothed slope, or single steep faces would stay white.
            smooth = creased(p, tris, 0.35)[0]
            white = (smooth[..., 1] + 0.12 * shade).mean(1) > 0.7
        else:
            white = np.zeros(len(tris), bool)
            moss = np.clip((n[..., 1] + 0.35 * shade - 0.62) * 3, 0, 0.8)[..., None]
            colour = colour * (1 - moss) + linear(cover) * moss
        # The texture lies on from whichever side a face looks to.
        side = np.abs(flat).argmax(1)
        uv = np.where(side[:, None, None] == 0, q[..., [2, 1]], np.where(side[:, None, None] == 1, q[..., [0, 2]], q[..., [0, 1]])) * (1, -1) / TILE
        for surface, chosen in (("rock", ~white), ("snow", white)):
            if chosen.any():
                c = colour if surface == "rock" else np.ones_like(colour) * (0.93, 0.96, 1.0)
                m.add(surface, q[chosen].reshape(-1, 3), n[chosen].reshape(-1, 3), uv[chosen].reshape(-1, 2), c[chosen].reshape(-1, 3), np.arange(chosen.sum() * 3).reshape(-1, 3))
    return m


def make(kit):
    models = {}
    jobs = [(name, k) for name in SHAPES for k in range(len(SHAPES[name]))]
    with ProcessPoolExecutor(4) as pool:
        found = dict(zip(jobs, pool.map(fitted, jobs)))
    for name in SHAPES:
        boxes = [b for job in jobs if job[0] == name for b in found[job]]
        for stone in STONES:
            m = models[stone + name] = rock(kit, name, stone)
            for box in boxes:
                m.box(*box)
    return models


def measure(holds, boxes, count=6000):
    """Shells fired at a shape from all around: how many the boxes judge as the shape does,
    and how far off the point is where they strike (median and 95th percentile)."""
    rng = np.random.default_rng(2)
    a = rng.uniform(0, 2 * np.pi, count)
    way = np.stack([np.cos(a), rng.uniform(-0.15, 0.02, count), np.sin(a)], 1)
    aim = np.stack([rng.uniform(-2.7, 2.7, count), rng.uniform(0.05, 2.0, count), rng.uniform(-1.4, 1.4, count)], 1)
    t = np.arange(-5, 5, 0.02)
    shape, box = np.full(count, np.inf), np.full(count, np.inf)
    for s in t[::-1]:
        p = aim + way * s
        hit = holds(p)
        shape[hit] = s
        hit = np.zeros(count, bool)
        for b in boxes:
            q = p - b["center"]
            y = np.radians(b["yaw"])
            u, w = q[:, 0] * np.cos(y) - q[:, 2] * np.sin(y), q[:, 0] * np.sin(y) + q[:, 2] * np.cos(y)
            hit |= (np.abs(u) < b["half"][0]) & (np.abs(q[:, 1]) < b["half"][1]) & (np.abs(w) < b["half"][2])
        box[hit] = s
    near = np.isfinite(shape) | np.isfinite(box)
    both = np.isfinite(shape) & np.isfinite(box)
    off = np.abs(shape[both] - box[both])
    return both.sum() / near.sum(), np.median(off), np.percentile(off, 95)


if __name__ == "__main__":
    import json
    from pathlib import Path

    import foliage

    table = json.loads(Path(__file__).with_name("boxes.json").read_text(encoding="utf-8"))
    shapes = {name: lambda p, parts=lumps(name): np.any([l.holds(p) for l in parts], 0) for name in SHAPES}
    shapes |= {name: foliage.Bush(name).holds for name in foliage.BUSHES}
    for name, holds in shapes.items():
        same, middle, most = measure(holds, table[name]["boxes"])
        print(f"{name}: {len(table[name]['boxes'])} boxes, {same:.0%} of the hits agree, off by {middle:.2f} m, 95% within {most:.2f} m")
