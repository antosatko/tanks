"""The bushes and hedges that hide tanks, and the other plants made of leaf cards. The three
kinds of bushes differ at a glance: light ones are pale and in blossom, medium ones plain
green, dense ones dark, larger and with red berries.

A bush is a heap of round lobes. Leaves stand on the lobes, a dark core fills them, and the
boxes that hide tanks are fitted to them: what looks covered is covered, and no more."""

import math

import numpy as np

import rocks
from shapes import Model, linear

SUNK = 0.4
ROOT = 1.3  # how deep a bush goes below its middle, so that no air shows on slopes
# Which leaves; tints of them; colour of the core and how much of the bush it fills; how many
# sprigs, how long; dots of blossom or berries: colour, how many, size; and the lobes: centre
# (x, y, z) and half sizes.
BUSHES = {
    "bush-light": ("light", "leaves-ash", [(1.0, 1.0, 0.52), (1.0, 0.96, 0.6), (0.86, 0.95, 0.5)], (0.86, 0.9, 0.5), 0.76, 270, 0.95, ((0.98, 0.97, 0.9), 230, 0.06), [
        ((-1.2, 0.75, 0.05), (1.1, 1.15, 0.95)), ((0.05, 1.1, -0.1), (1.2, 1.25, 1.05)), ((1.2, 0.8, 0.1), (1.1, 1.25, 0.98)), ((0.4, 0.6, 0.4), (1.3, 0.95, 0.85))]),
    "bush-medium": ("medium", "leaves-ash", [(0.55, 0.72, 0.42), (0.66, 0.8, 0.45), (0.48, 0.66, 0.4)], (0.5, 0.66, 0.4), 0.82, 330, 1.0, None, [
        ((-1.25, 0.95, 0.1), (1.15, 1.3, 1.12)), ((0.2, 1.3, -0.1), (1.35, 1.5, 1.22)), ((1.35, 0.85, 0.05), (1.1, 1.35, 1.1)), ((-0.4, 0.7, 0.45), (1.4, 1.05, 0.9))]),
    "bush-dense": ("dense", "leaves-oak", [(0.36, 0.52, 0.34), (0.42, 0.58, 0.36), (0.3, 0.45, 0.32)], (0.3, 0.43, 0.3), 0.85, 400, 1.05, ((0.85, 0.07, 0.05), 170, 0.075), [
        ((-1.35, 1.1, 0.0), (1.2, 1.5, 1.3)), ((0.0, 1.5, -0.1), (1.45, 1.75, 1.45)), ((1.4, 1.15, 0.1), (1.18, 1.55, 1.3)), ((0.3, 0.75, 0.55), (1.6, 1.15, 1.0)), ((-0.5, 0.75, -0.5), (1.5, 1.15, 1.0))]),
}
# What houses.py and mrow bring hides as well.
HIDES = {"hop-row": "dense", "vine-row": "medium", "hedge": "medium", **{prefix + name: kind[0] for name, kind in BUSHES.items() for prefix in ("", "snow-")}}


def card(m, surface, foot, up, across, colour, normal, shade=(0.75, 1.0)):
    """A sprig of leaves on a square of that surface, seen from both sides. `up` and `across`
    are its full length and width; light falls on it as on the plant it belongs to."""
    foot, up, across = np.array(foot, float), np.array(up, float), np.array(across, float) / 2
    p = np.array([foot - across, foot + across, foot + up + across, foot + up - across])
    uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
    n = np.broadcast_to(np.asarray(normal, float), (4, 3)) if np.ndim(normal) == 1 else normal
    c = np.asarray(colour)[None] * np.array([shade[0], shade[0], shade[1], shade[1]])[:, None]
    for tris in ([[0, 1, 2], [0, 2, 3]], [[0, 2, 1], [0, 3, 2]]):
        m.add(surface, p, n, uv, c, tris)


def dot(m, at, out, size, colour):
    """A blossom or a berry: a small disc that looks outwards."""
    u = np.cross(out, (0.3, 1, 0.2))
    u /= np.linalg.norm(u)
    v = np.cross(out, u)
    ring = [at + (u * math.cos(a) + v * math.sin(a)) * size for a in np.arange(6) * math.pi / 3]
    p = np.vstack([ring, [at + out * size * 0.7]])
    m.add("paint", p, np.tile(out, (7, 1)), p[:, :2], linear(colour), [[i, (i + 1) % 6, 6] for i in range(6)])


class Bush:
    def __init__(self, name):
        self.name = name
        self.lobes = [(np.array(c), np.array(h)) for c, h in BUSHES[name][8]]
        rng = np.random.default_rng(sum(map(ord, name)))
        self.waves = [(rng.normal(size=3) * f, rng.uniform(0, 6.28), 0.05) for f in (2, 3, 5) for _ in range(2)]

    def radius(self, d):
        return 1 + sum(k * np.sin(d @ w + a) for w, a, k in self.waves)

    def holds(self, p, size=1.0):
        hit = np.zeros(p.shape[:-1], bool)
        for c, h in self.lobes:
            q = (p - c) / h
            # Straight down from the middle to the root.
            q[..., 1] = np.where(p[..., 1] > -ROOT, np.maximum(q[..., 1], 0), 9)
            far = np.linalg.norm(q, axis=-1)
            hit |= far < self.radius(q / np.maximum(far, 1e-6)[..., None]) * size
        return hit

    def boxes(self):
        top = max(c[1] + h[1] for c, h in self.lobes)
        return rocks.fit(self.holds, (0, 0), top, foot=-ROOT, layers=4, grid=0.08, wide=2.9)


def bush(kit, name, seed, snow=False):
    _, leaves, tints, core, filled, count, long, dots, lobes = BUSHES[name]
    m, rng, shape = Model(kit), np.random.default_rng(seed), Bush(name)
    high = max(c[1] + h[1] for c, h in lobes)
    # Deep shade below, light on top.
    light = lambda y: 0.5 + 0.5 * np.clip(y / high, 0, 1)
    d, tris = rocks.sphere(2)
    for c, h in shape.lobes:
        flat = d * (1, 0, 1) / np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-6)[:, None]
        steep = np.arcsin(np.clip(-d[:, 1], 0, 1))[:, None] / (np.pi / 2)
        low = flat * shape.radius(flat)[:, None] * np.clip((1 - steep) / 0.3, 0, 1) * h * filled
        low[:, 1:2] = -np.clip(steep / 0.7, 0, 1) * (c[1] + ROOT)
        p = np.where(d[:, 1:2] < 0, low, d * shape.radius(d)[:, None] * h * filled) + c
        n = d / h
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        # Leaves behind the leaves, laid on from the side a face looks to.
        q, k = p[tris], n[tris]
        side = np.abs(k.sum(1)).argmax(1)[:, None, None]
        uv = np.where(side == 0, q[..., [2, 1]], np.where(side == 1, q[..., [0, 2]], q[..., [0, 1]])) / 1.5
        shade = np.asarray(linear(core)) * light(q[..., 1])[..., None] ** 1.5
        m.add("thicket", q.reshape(-1, 3), k.reshape(-1, 3), uv.reshape(-1, 2), shade.reshape(-1, 3), np.arange(len(tris) * 3).reshape(-1, 3))

    area = np.array([h[0] * h[1] + h[1] * h[2] + h[2] * h[0] for _, h in shape.lobes])

    def surface(depth):
        """A spot on the outside of the bush, and the way out of it."""
        while True:
            c, h = shape.lobes[rng.choice(len(area), p=area / area.sum())]
            d = rng.normal(size=3)
            d /= np.linalg.norm(d)
            at = d * shape.radius(d) * h * depth + c
            if at[1] < -0.1 or shape.holds(at[None], depth * 0.93)[0]:
                continue
            out = d / h
            return at, out / np.linalg.norm(out)

    for _ in range(count):
        at, out = surface(0.9)
        size = long * rng.uniform(0.75, 1.2)
        # Sprigs grow upwards and out, and lie along the outside of the bush.
        up = np.array([0, 0.75, 0]) + rng.normal(size=3) * 0.55 + out * 0.35
        up -= out * (up @ out) * 0.62
        up /= np.linalg.norm(up)
        across = np.cross(up, out + rng.normal(size=3) * 0.35)
        across /= np.linalg.norm(across)
        normal = out + (0, 0.35, 0) + rng.normal(size=3) * 0.18
        normal /= np.linalg.norm(normal)
        tint = linear(tints[rng.integers(len(tints))]) * light(at[1]) * rng.uniform(0.85, 1.1)
        white = snow and out[1] + rng.normal() * 0.25 > 0.35
        look, tint = (leaves + "-snow", np.array([0.92, 0.95, 1.0])) if white else (leaves, tint)
        card(m, look, at - up * size * 0.5, up * size, across * size, tint, normal)
    # Below the middle, where only slopes show it, leaves hang down the sides of the root.
    more = np.random.default_rng(seed + 50)
    for c, h in shape.lobes:
        for a in np.arange(0, 2 * math.pi, 0.42):
            for y in (-0.15, -0.75):
                out = np.array([math.cos(a + y), 0.0, math.sin(a + y)])
                at = out * shape.radius(out) * h * 0.92 + (c[0], 0, c[2])
                at[1] = y
                if shape.holds(at[None], 0.86)[0]:
                    continue
                size = long * more.uniform(0.8, 1.1)
                across = np.array([-out[2], more.normal() * 0.25, out[0]])
                up = np.array([more.normal() * 0.2, 1.0, more.normal() * 0.2])
                tint = linear(tints[more.integers(len(tints))]) * light(0) * more.uniform(0.85, 1.05)
                card(m, leaves, at - up * size * 0.5, up * size, across * size, tint, (out + (0, 0.3, 0)) / math.hypot(1, 0.3))
    if dots:
        colour, many, size = dots
        for _ in range(many // 2 if snow else many):
            at, out = surface(1.0)
            dot(m, at, out, size * rng.uniform(0.7, 1.2), np.array(colour) * (0.75 + 0.25 * light(at[1])))
    return m


def hedge(kit, seed=9):
    """2.6 m of a clipped hedge."""
    m, rng = Model(kit), np.random.default_rng(seed)
    half, high = np.array([1.3, 0, 0.5]), 2.35
    m.block(("paint", (0.1, 0.17, 0.07)), (0, (high - 0.15 - SUNK) / 2, 0), (1.3, (high - 0.15 + SUNK) / 2, 0.4), 0.96)
    for _ in range(170):
        side = rng.choice([-1, 1, 0], p=[0.4, 0.4, 0.2])
        x = rng.uniform(-1.25, 1.25)
        out = np.array([0, 1.0, 0]) if side == 0 else np.array([0, 0.15, side])
        at = np.array([x, high - 0.08, rng.uniform(-0.4, 0.4)]) if side == 0 else np.array([x, rng.uniform(0.0, high - 0.1), side * half[2] * 0.88])
        up = np.array([rng.normal() * 0.6, 0.8, 0]) if side else rng.normal(size=3) * (1, 0.2, 1)
        up /= np.linalg.norm(up)
        across = np.cross(up, out + rng.normal(size=3) * 0.25)
        across /= np.linalg.norm(across)
        size = rng.uniform(0.6, 0.85)
        normal = (out + (0, 0.3, 0)) / np.linalg.norm(out + (0, 0.3, 0))
        tint = linear((0.5, 0.68, 0.4)) * rng.uniform(0.8, 1.1) * (0.55 + 0.45 * at[1] / high)
        card(m, "leaves-ash", at - up * size / 2, up * size, across * size, tint, normal)
    m.box((0, 1.05, 0), (1.3, 1.45, 0.55))
    return m


def spruce(kit, height, seed, snow=True):
    """A spruce: whorls of drooping boughs, shorter towards the top."""
    m, rng = Model(kit), np.random.default_rng(seed)
    m.tube(("paint", (0.3, 0.22, 0.16)), (0, 0), 0.2, 0.03, -0.4, height * 0.97, 7)
    whorls = int(height * 2.1)
    for i in range(whorls):
        t = i / (whorls - 1)
        y = height * (0.09 + 0.84 * t)
        reach = height * 0.235 * (1 - t) ** 0.85 + 0.35
        boughs = max(int(9 - 4 * t), 5)
        for k in range(boughs):
            a = 2 * math.pi * (k + rng.uniform(-0.25, 0.25)) / boughs + i * 1.1
            long = reach * rng.uniform(0.85, 1.12)
            droop = -0.38 + 0.75 * t + rng.normal() * 0.07
            out = np.array([math.cos(a), droop, math.sin(a)])
            out /= np.linalg.norm(out)
            side = np.array([-math.sin(a), 0, math.cos(a)])
            up = np.cross(side, out)
            up *= math.copysign(1, up[1])
            foot = np.array([0, y, 0]) - out * 0.12
            wide = max(long * 1.15, 0.7)
            normal = up * 0.6 + np.array([math.cos(a), 0.25, math.sin(a)]) * 0.6
            normal /= np.linalg.norm(normal)
            tint = linear((0.5, 0.62, 0.5)) * rng.uniform(0.75, 1.05) * (0.6 + 0.4 * t)
            for tilt in (0.45, -0.45):
                across = side * math.cos(tilt) + up * math.sin(tilt)
                card(m, "leaves-pine", foot, out * long * 1.12, across * wide, tint, normal, (0.45, 1.05))
            if snow and rng.random() < 0.85:
                card(m, "leaves-pine-snow", foot + up * 0.09, out * long * 1.04, side * wide * 0.85, np.array([0.93, 0.96, 1.0]), (0.0, 1.0, 0.0), (0.85, 1.0))
    for a in (0, math.pi / 2):
        card(m, "leaves-pine", (0, height * 0.88, 0), (0, height * 0.13, 0), (math.cos(a) * 0.8, 0, math.sin(a) * 0.8), linear((0.5, 0.62, 0.5)), (0, 1, 0))
    return m


def make(kit):
    models = {"hedge": hedge(kit)}
    for i, name in enumerate(BUSHES):
        boxes = Bush(name).boxes()
        for prefix in ("", "snow-"):
            m = models[prefix + name] = bush(kit, name, i + 3, prefix == "snow-")
            for box in boxes:
                m.box(*box)
    return models

