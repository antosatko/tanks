"""Finds where a tank has room for a number and an emblem of the player's: on both
sides of its largest turret, or else of the hull."""

import numpy as np

from rays import cast

# Width and height in metres, largest first.
SIZES = {"number": [(w, w / 3) for w in (1.15, 0.95, 0.78, 0.6, 0.45)], "emblem": [(w, w) for w in (0.48, 0.40, 0.32, 0.26)]}
STEP = 0.06
ROUGH = 0.055  # Metres that a surface may leave the plane of a mark.


def places(soup, node, sign):
    """Marks on one side, as {kind: (middle, right, up, out, size)} in Sprocket's frame."""
    solid = np.concatenate([b[0] for bits in soup.bits[node].values() for b in bits])
    low, high = solid.min(axis=(0, 1)), solid.max(axis=(0, 1))
    z, y = np.arange(low[2], high[2], STEP), np.arange(low[1], high[1], STEP)
    grid = np.stack(np.meshgrid(z, y, indexing="ij"), axis=-1)
    start = np.zeros((*grid.shape[:2], 3))
    start[..., 0], start[..., 1], start[..., 2] = sign * (max(abs(low[0]), abs(high[0])) + 1), grid[..., 1], grid[..., 0]
    way = np.tile([-float(sign), 0, 0], (start.size // 3, 1))
    far, which = cast(start.reshape(-1, 3), way, solid, 9)
    n = np.cross(solid[:, 1] - solid[:, 0], solid[:, 2] - solid[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    shape = grid.shape[:2]
    met = (which >= 0).reshape(shape)
    spot = (start.reshape(-1, 3) + way * np.where(np.isfinite(far), far, 0)[:, None]).reshape(*shape, 3)
    normal = n[which].reshape(*shape, 3)
    good = met & (normal[..., 0] * sign > 0.45)
    out, taken = {}, np.zeros(shape, bool)
    middle = (low + high) / 2
    for kind, sizes in SIZES.items():
        best = None
        for wide, tall in sizes:
            a, b = max(1, round(wide / STEP / 2)), max(1, round(tall / STEP / 2))
            for i in range(a, shape[0] - a):
                for j in range(b, shape[1] - b):
                    part = slice(i - a, i + a + 1), slice(j - b, j + b + 1)
                    if not good[part].all() or taken[part].any():
                        continue
                    points, lean = spot[part].reshape(-1, 3), normal[part].reshape(-1, 3).mean(axis=0)
                    lean /= np.linalg.norm(lean)
                    off = np.abs((points - points.mean(axis=0)) @ lean).max()
                    if off > ROUGH:
                        continue
                    cost = off * 8 + abs(spot[i, j, 2] - middle[2]) * 0.5 + abs(spot[i, j, 1] - middle[1]) * 0.4
                    if best is None or cost < best[0]:
                        best = cost, points.mean(axis=0), lean, (wide, tall), part
            if best:
                break
        if best:
            _, at, lean, size, part = best
            taken[part] = True
            up = np.array([0, 1.0, 0]) - lean * lean[1]
            out[kind] = at, up / np.linalg.norm(up), lean, size
    return out


def find(soup, tank):
    """The marks as (name, node, middle, up, out, size)."""
    order = sorted(range(len(tank.turrets)), key=lambda i: -tank.turrets[i].width)
    for node in [f"turret-{i}" for i in order[:1]] + ["hull"]:
        if node not in soup.bits:
            continue
        sides = [places(soup, node, sign) for sign in (-1, 1)]
        if any("number" in side for side in sides) or node == "hull":
            return [(f"mark-{kind}-{n}", node, *about) for n, side in enumerate(sides) for kind, about in side.items()]
    return []
