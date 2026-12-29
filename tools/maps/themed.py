"""What the themed maps share: cover strewn along lanes, folds of the ground across them,
and houses set beside them."""

import math

import numpy as np

from land import BOXES, curve, facing, smooth


def spots(m, line, every, skip):
    """Points along a lane, `skip` metres from its ends: x, z and the way to its right."""
    p = curve(line)
    run = float(np.hypot(*np.diff(np.array(p), axis=0).T).sum())
    for s in np.arange(skip, run - skip, every):
        yield beside(m, line, s, 1, 0)[:2] + aside(m, p, s)


def aside(m, p, s):
    (ax, bx), (az, bz) = m.trace(p, np.array([s - 3, s + 3]))
    n = math.hypot(bx - ax, bz - az)
    return -(bz - az) / n, (bx - ax) / n


def beside(m, line, s, side, off):
    """A spot `off` metres from a lane, `s` metres along it; `side` 1 is right of one driving
    to team 1. Returns it and the yaw that looks at the lane."""
    p = curve(line)
    (x,), (z,) = m.trace(p, np.array([s]))
    nx, nz = aside(m, p, s)
    return float(x + nx * side * off), float(z + nz * side * off), facing(-nx * side, -nz * side)


def cover(m, line, models, every=34, off=11, skip=75, sink=0.0):
    """Loose things on either side of a lane by turns, to hide a hull behind."""
    for i, (x, z, nx, nz) in enumerate(spots(m, line, every, skip)):
        side = 1 if i % 2 else -1
        model, scale = models[i % len(models)]
        out = off + 3 * (i * 5 % 3)
        m.scatter(model, x + nx * side * out, z + nz * side * out, math.degrees(math.atan2(nx, nz)) + 25 * (i % 3 - 1) + 90 * (i % 5 == 0), scale, sink)


def folds(m, line, every=80, near=9, far=42, height=2.8, skip=95, width=8.5):
    """Banks across a lane, first on one side, then on the other. To be laid before roads."""
    for i, (x, z, nx, nz) in enumerate(spots(m, line, every, skip)):
        for side, reach in ((1 if i % 2 else -1, far), (-1 if i % 2 else 1, far * 0.55)):
            m.balk((x + nx * side * near, z + nz * side * near), (x + nx * side * reach + nz * 8, z + nz * side * reach - nx * 8), height=height * (0.85 + 0.15 * (i % 3)), width=width)


def row(m, line, houses, pad=5):
    """Houses along a lane: (metres along it, side, model, metres from its middle)."""
    for s, side, model, off in houses:
        x, z, yaw = beside(m, line, s, side, off)
        m.put(model, x, z, yaw, pad=pad)


def dressed(m, prefix):
    """Swaps the bushes for those of another season."""
    for o in m.objects:
        if o["model"].startswith("bush-"):
            o["model"] = prefix + o["model"]


# Building freely: things are only put where they leave every way open.

def ramp(m, points, heights, width=11, kind="dirt", blend=9):
    """A road whose height is given: (metres from its start as a share of its length, height)."""
    p = curve(points)
    d, s, run = m.along(p, width / 2 + blend + 2)
    w = 1 - smooth((d - width / 2) / blend)
    share, high = zip(*heights)
    fine = np.linspace(0, 1, 200)
    profile = np.interp(fine, share, high)
    soft = np.convolve(np.pad(profile, 8, mode="edge"), np.ones(17) / 17, "valid")
    m.h = m.h * (1 - w) + np.interp(s / run, fine, soft) * w
    m.paved = np.maximum(m.paved, w)
    m.paint(kind, d < width / 2)
    keep(m, points)


def keep(m, points):
    """Marks a line that must stay open."""
    p = curve(points)
    run = float(np.hypot(*np.diff(np.array(p), axis=0).T).sum())
    if not hasattr(m, "open"):
        m.open = []
    m.open.append(np.stack(m.trace(p, np.arange(0, run + 1, 2.0)), 1))


def way(m, points, width=9, kind="dirt", ease=40, blend=9, **more):
    m.road(points, width, kind, ease=ease, blend=blend, **more)
    keep(m, points)


def fits(m, model, x, z, yaw, scale=1.0, room=4.7, lane=6.0, steep=4.0):
    """Whether a model leaves the ways open and no gap that a big tank jams in."""
    e = BOXES[model]
    (x0, _, z0), (x1, _, z1) = (np.array(e[k]) * scale for k in ("low", "high"))
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    lines = np.vstack(m.open)
    a, b = (lines[:, 0] - x) * c - (lines[:, 1] - z) * s, (lines[:, 0] - x) * s + (lines[:, 1] - z) * c
    if np.hypot(np.maximum(np.maximum(x0 - a, a - x1), 0), np.maximum(np.maximum(z0 - b, b - z1), 0)).min() < lane:
        return False
    rim = [(u, v) for u in np.linspace(x0, x1, 7) for v in (z0, z1)] + [(u, v) for v in np.linspace(z0, z1, 5) for u in (x0, x1)] + [(0, 0)]
    spots = [(x + u * c + v * s, z - u * s + v * c) for u, v in rim]
    high = [m.height(*p) for p in spots]
    if max(high) - min(high) > steep or (m.water is not None and min(high) < m.water + 1.2):
        return False
    if any(math.hypot(p[0] - s["pos"][0], p[1] - s["pos"][1]) < 9 for t in m.teams for s in t["spawns"] for p in spots):
        return False
    if any(math.dist(p, t["base"]["pos"]) < 16 for t in m.teams for p in spots):
        return False
    return not m.solids or min(m.gap(*p) for p in spots) > room


def set_(m, model, x, z, yaw=0.0, scale=1.0, pad=4, **more):
    """Puts a model if it fits, there or a few metres off; says where it went."""
    for r in (0, 2, 4, 6, 8):
        for a in (range(0, 360, 60) if r else (0,)):
            px, pz = x + r * math.cos(math.radians(a)), z + r * math.sin(math.radians(a))
            if fits(m, model, px, pz, yaw, scale, **more):
                m.put(model, px, pz, yaw, scale, pad=pad)
                return px, pz
    return None


def street(m, line, models, every=24, off=15, skip=40, sides=(1, -1), end=None):
    """Houses along both sides of a street wherever they fit."""
    p = curve(line)
    run = float(np.hypot(*np.diff(np.array(p), axis=0).T).sum())
    k = 0
    for i, s in enumerate(np.arange(skip, run - (skip if end is None else end), every / 2)):
        side = sides[i % len(sides)]
        model = models[k % len(models)]
        deep = (BOXES[model]["high"][2] - BOXES[model]["low"][2]) / 2
        x, z, yaw = beside(m, line, s, side, off - 5 + deep)
        if fits(m, model, x, z, yaw):
            m.put(model, x, z, yaw, pad=4)
            k += 1


def strew(m, area, models, spacing=30, scale=None, room=4.7, lane=6.0):
    """Things spread over a polygon, turned anyhow."""
    for i, (x, z) in enumerate(m.wood(area, spacing)):
        model, size = models[i % len(models)]
        set_(m, model, x, z, float(m.rng.uniform(0, 180)), size, pad=None if model == "rock" else 2.5, room=room, lane=lane)


def banks(m, area, spacing=52, long=26, height=2.6, width=9, yaw=0.0, spread=50):
    """Low banks spread over open ground, lying more or less along `yaw`."""
    for x, z in m.wood(area, spacing):
        a = math.radians(yaw + float(m.rng.uniform(-spread, spread)))
        u, v = math.cos(a) * long / 2, -math.sin(a) * long / 2
        m.balk((x - u, z - v), (x + u, z + v), height=height, width=width)
