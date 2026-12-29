"""Fittings of our own for tanks whose blueprint is plain: tools, cables, spare
links, boxes, lamps, hatches. `looks.py` names them for each tank as `thing:zone`;
here each finds a free and even spot in that zone. They are only to be seen: the
armour and the modules come from the blueprint alone.

A fitting lies in its own x-z plane, Z along its longer side, and stands up along Y.
"""

import zlib

import numpy as np

import parts
from parts import CANVAS, DARK, GLASS, HOLE, LAMP, LINK, PAINT, RED, RUST, STEEL, WOOD, at, coloured, glass, metal, paint
from rays import cast
from shapes import box, drum, lathe, move, pipe, rod

STEP = 0.05
EVEN = 0.018  # Metres that a surface may leave the plane of a fitting.


def _turned(model, about="y", scale=1.0):
    """A model turned by a right angle, so that its longer side lies along Z."""
    turn = np.eye(4)
    turn[:3, :3] = {"y": [[0, 0, 1], [0, 1, 0], [-1, 0, 0]], "up": [[0, 1, 0], [0, 0, 1], [1, 0, 0]], "x": [[1, 0, 0], [0, 0, 1], [0, -1, 0]]}[about]
    return [(move(s, turn, (scale,) * 3), c, m) for s, c, m in model]


def links(count, wide=0.36, pitch=0.15):
    out, teeth = [], []
    for i in range(count):
        z = (i - (count - 1) / 2) * pitch
        out += [box((-wide / 2, 0.01, z - pitch * 0.45), (wide / 2, 0.045, z + pitch * 0.45)), box((-wide * 0.47, 0.02, z - 0.02), (wide * 0.47, 0.062, z + 0.02))]
        teeth.append(box((-0.03, 0.04, z - pitch * 0.25), (0.03, 0.115, z + pitch * 0.25), 0.5))
    long = count * pitch / 2
    return [metal(LINK, *out, *teeth), paint(*[box((s * wide * 0.33 - 0.02, 0.0, -long - 0.03), (s * wide * 0.33 + 0.02, 0.070, -long)) for s in (-1, 1)],
                                             *[box((s * wide * 0.33 - 0.02, 0.0, long), (s * wide * 0.33 + 0.02, 0.070, long + 0.03)) for s in (-1, 1)])]


def cable(long):
    """A towing cable: two strands side by side, with eyes at both ends."""
    z = np.linspace(-long / 2 + 0.1, long / 2 - 0.1, 9)
    strand = lambda side: pipe([(side * (0.030 + 0.012 * np.sin(5 * k)), 0.028, k) for k in z], 0.015, 5)  # noqa: E731
    eyes = [pipe([(-0.045, 0.028, s * (long / 2 - 0.1)), (-0.05, 0.028, s * long / 2), (0.05, 0.028, s * long / 2), (0.045, 0.028, s * (long / 2 - 0.1))], 0.016, 5) for s in (-1, 1)]
    clamps = [box((-0.07, 0, k - 0.018), (0.07, 0.052, k + 0.018)) for k in np.linspace(-long * 0.36, long * 0.36, max(2, round(long / 0.8)))]
    return [metal(STEEL, strand(1), strand(-1), *eyes), paint(*clamps)]


def jack():
    body = lathe([(-0.20, 0), (-0.20, 0.075), (0.08, 0.07), (0.10, 0.045), (0.20, 0.045), (0.20, 0)], "z", 10)
    return [metal(DARK, move(body, at(0, 0.085, 0))), paint(box((-0.10, 0, -0.14), (0.10, 0.03, -0.09)), box((-0.10, 0, 0.02), (0.10, 0.03, 0.07)), box((-0.095, 0, -0.13), (-0.075, 0.13, -0.10)), box((0.075, 0, -0.13), (0.095, 0.13, -0.10)))]


def block():
    """The wooden block a jack stands on, strapped down."""
    return [coloured(WOOD, box((-0.13, 0, -0.17), (0.13, 0.10, 0.17))), metal(DARK, box((-0.135, 0, -0.10), (0.135, 0.106, -0.07)), box((-0.135, 0, 0.07), (0.135, 0.106, 0.10)))]


def bin_(x, y, z):
    """A stowage bin with ribs, a lid and clasps."""
    ribs = [box((-x * 1.015, 0.02, k - 0.012), (x * 1.015, y * 0.72, k + 0.012)) for k in (-z * 0.5, 0, z * 0.5)]
    lid = box((-x * 1.04, y - 0.045, -z * 1.03), (x * 1.04, y, z * 1.03), 0.96)
    clasps = [box((x, y * 0.55, k - 0.02), (x + 0.022, y * 0.86, k + 0.02)) for k in (-z * 0.6, z * 0.6)]
    return [paint(box((-x, 0, -z), (x, y - 0.045, z)), *ribs, lid), metal(DARK, *clasps)]


def cans(count):
    """Jerry cans side by side, held by a rail."""
    out = []
    for i in range(count):
        out += [(move(s, at(0, 0, (i - (count - 1) / 2) * 0.19) @ QUARTER), c, m) for s, c, m in parts.jerry_can()]
    long = count * 0.095
    return [*out, paint(pipe([(0.19, 0.0, -long), (0.19, 0.22, -long), (0.19, 0.22, long), (0.19, 0.0, long)], 0.011, 4), pipe([(-0.19, 0.0, -long), (-0.19, 0.22, -long), (-0.19, 0.22, long), (-0.19, 0.0, long)], 0.011, 4))]


QUARTER = np.array([[0, 0, 1, 0], [0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 0, 1.0]])


def tarp(long, radius=0.11):
    straps = [move(drum(radius * 1.05, k - 0.018, k + 0.018, "z", 9), at(0, radius * 0.94, 0)) for k in (-long * 0.28, long * 0.28)]
    ends = [(-long / 2, 0), (-long / 2, radius * 0.8), (-long / 2 + 0.04, radius), (long / 2 - 0.04, radius * 0.96), (long / 2, radius * 0.76), (long / 2, 0)]
    return [coloured(CANVAS, move(lathe(ends, "z", 10), at(0, radius * 0.94, 0))), metal(DARK, *straps)]


def lamp():
    """A head lamp with its guard, looking along Z."""
    return parts.guarded_light()


def tail():
    return [paint(box((-0.05, 0, -0.11), (0.05, 0.035, 0.11))), glass(RED, move(drum(0.032, 0.035, 0.045, "y", 9), at(0, 0, 0.055))), glass(LAMP, move(drum(0.026, 0.035, 0.043, "y", 9), at(0, 0, -0.05)))]


def shackle():
    """A towing eye: a base with a ring hanging from it."""
    return [paint(box((-0.09, 0, -0.10), (0.09, 0.022, 0.10)), box((-0.05, 0.02, -0.03), (-0.025, 0.09, 0.05)), box((0.025, 0.02, -0.03), (0.05, 0.09, 0.05))),
            metal(STEEL, pipe([(-0.065, 0.065, 0.01), (-0.075, 0.08, -0.09), (0, 0.085, -0.15), (0.075, 0.08, -0.09), (0.065, 0.065, 0.01), (-0.065, 0.065, 0.01)], 0.015, 5))]


def rail(long=0.42):
    half = long / 2
    return [paint(pipe([(0, 0, -half), (0, 0.06, -half + 0.02), (0, 0.06, half - 0.02), (0, 0, half)], 0.012, 5))]


def louvres(wide=0.26, long=0.36):
    return parts.slats(wide, long, -long, 0.05, 9)


def hatch():
    """A round lid with its hinge, rim, periscope and grip."""
    rim = lathe([(-0.01, 0), (-0.01, 0.30), (0.03, 0.29), (0.03, 0.265), (-0.005, 0.265)], "y", 20)
    lid = lathe([(0.0, 0), (0.0, 0.255), (0.045, 0.245), (0.062, 0.19), (0.062, 0)], "y", 20)
    hinge = [rod((-0.13, 0.045, -0.29), (0.13, 0.045, -0.29), 0.024, 7), box((-0.07, 0.03, -0.29), (-0.03, 0.07, -0.12)), box((0.03, 0.03, -0.29), (0.07, 0.07, -0.12))]
    bolts = [move(drum(0.010, 0.045, 0.058, "y", 5), at(0.222 * np.cos(a), 0, 0.222 * np.sin(a))) for a in np.arange(10) * np.pi / 5]
    return [paint(rim, lid, *hinge, *bolts, pipe([(-0.07, 0.06, 0.10), (-0.07, 0.10, 0.10), (0.07, 0.10, 0.10), (0.07, 0.06, 0.10)], 0.010, 5))]


def panel():
    """An access cover, bolted down."""
    heads = [move(drum(0.011, 0.014, 0.026, "y", 5), at(x, 0, z)) for x in (-0.15, 0.15) for z in (-0.21, -0.07, 0.07, 0.21)]
    return [paint(box((-0.18, 0, -0.24), (0.18, 0.015, 0.24)), *heads, rod((-0.05, 0.03, 0), (0.05, 0.03, 0), 0.010, 5))]


def scope():
    return parts.viewport(0.09, 0.105, -0.01, 0.07, -0.08)


def fan():
    return [paint(lathe([(-0.02, 0), (-0.02, 0.15), (0.03, 0.15), (0.03, 0.115), (0.055, 0.115), (0.085, 0.075), (0.09, 0)], "y", 16), *[move(drum(0.010, 0.03, 0.042, "y", 5), at(0.133 * np.cos(a), 0, 0.133 * np.sin(a))) for a in np.arange(6) * np.pi / 3])]


def silencer(long=0.85):
    body = lathe([(-long * 0.36, 0), (-long * 0.36, 0.09), (-long * 0.33, 0.105), (long * 0.33, 0.105), (long * 0.36, 0.09), (long * 0.36, 0)], "z", 12)
    straps = [move(drum(0.111, k - 0.016, k + 0.016, "z", 12), at(0, 0.13, 0)) for k in (-long * 0.2, long * 0.2)]
    feet = [box((-0.06, 0, k - 0.016), (0.06, 0.06, k + 0.016)) for k in (-long * 0.2, long * 0.2)]
    return [metal(RUST, move(body, at(0, 0.13, 0)), pipe([(0, 0.13, -long * 0.35), (0, 0.13, -long * 0.46), (0, 0.17, -long * 0.52)], 0.036, 8), pipe([(0, 0.13, long * 0.35), (0, 0.12, long * 0.45), (0, 0.0, long * 0.48)], 0.040, 8)), paint(*straps, *feet)]


def smoke():
    tubes = [move(lathe([(0, 0), (0, 0.045), (0.20, 0.045), (0.20, 0.034), (0.12, 0.034), (0.12, 0)], "y", 9), _lean(0.5) @ at(0, 0, 0), 1) for _ in (0,)]
    out = [(t[0] + [0, 0.03, (i - 1) * 0.105], t[1]) for i in range(3) for t in tubes]
    return [paint(box((-0.05, 0, -0.17), (0.05, 0.03, 0.17)), *out)]


def _lean(angle):
    frame = np.eye(4)
    frame[:3, :3] = [[np.cos(angle), np.sin(angle), 0], [-np.sin(angle), np.cos(angle), 0], [0, 0, 1]]
    return frame


def aerial():
    return parts.antenna()


def bucket():
    can = lathe([(0, 0), (0, 0.075), (0.20, 0.105), (0.20, 0.095), (0.03, 0.068), (0.03, 0)], "y", 12)
    return [metal(DARK, can, pipe([(-0.10, 0.19, 0), (-0.06, 0.27, 0), (0.06, 0.27, 0), (0.10, 0.19, 0)], 0.006, 4))]


def spare(radius=0.30):
    """A spare road wheel, lying flat, with the bolt that holds it."""
    tyre = lathe([(0.02, radius * 0.84), (0.02, radius * 0.98), (0.035, radius), (0.105, radius), (0.12, radius * 0.98), (0.12, radius * 0.84)], "y", 20)
    dish = lathe([(0.02, 0), (0.02, radius * 0.84), (0.115, radius * 0.84), (0.09, radius * 0.7), (0.06, radius * 0.45), (0.10, radius * 0.25), (0.12, radius * 0.2), (0.12, 0)], "y", 20)
    return [(tyre, (0.10, 0.10, 0.10), "rubber"), paint(dish), metal(STEEL, move(drum(0.035, 0.12, 0.15, "y", 6), np.eye(4)))]


def barrels():
    return [(move(s, QUARTER), c, m) for s, c, m in _turned(parts.fuel_drum(), "x")]


def trunk(long=2.2):
    body = lathe([(-long / 2, 0), (-long / 2, 0.115), (long / 2, 0.10), (long / 2, 0)], "z", 9)
    return [coloured((0.33, 0.24, 0.16), move(body, at(0, 0.12, 0))), metal(DARK, *[move(drum(0.122, k - 0.02, k + 0.02, "z", 9), at(0, 0.12, 0)) for k in (-long * 0.3, long * 0.3)])]


def pick():
    """A pickaxe and a sledgehammer in clips."""
    head = pipe([(-0.24, 0.035, 0.30), (0, 0.045, 0.36), (0.24, 0.035, 0.30)], 0.016, 5)
    return [coloured(WOOD, rod((0, 0.035, -0.45), (0, 0.035, 0.38), 0.017, 6), rod((0.14, 0.035, -0.45), (0.14, 0.035, 0.12), 0.016, 6)),
            metal(STEEL, head, box((0.05, 0.005, 0.10), (0.23, 0.065, 0.17))), paint(*[box((x - 0.03, 0, z), (x + 0.03, 0.055, z + 0.03)) for x in (0, 0.14) for z in (-0.3, 0.0)])]


def visor():
    """A driver's slit in a block with its cover."""
    return [paint(box((-0.17, 0, -0.09), (0.17, 0.05, 0.09), 0.9), box((-0.18, 0.04, 0.05), (0.18, 0.075, 0.085))), glass(GLASS, box((-0.11, 0.045, -0.012), (0.11, 0.054, 0.012)))]


def plug():
    return [paint(lathe([(-0.01, 0), (-0.01, 0.075), (0.03, 0.07), (0.045, 0.045), (0.045, 0)], "y", 12)), metal(HOLE, drum(0.018, 0.044, 0.047, "y", 6))]


# By name: the model, its width and length in metres, and whether it stands upright
# (`up`), so that it always looks up or ahead, or lies.
THINGS = {
    "links": (lambda: links(4), 0.40, 0.70), "links5": (lambda: links(6), 0.40, 1.00), "links3": (lambda: links(3), 0.40, 0.54),
    "cable": (lambda: cable(2.3), 0.16, 2.35), "cable15": (lambda: cable(1.5), 0.16, 1.55), "jack": (jack, 0.24, 0.46), "block": (block, 0.30, 0.38),
    "bin": (lambda: bin_(0.17, 0.27, 0.42), 0.42, 0.92), "case": (lambda: bin_(0.13, 0.18, 0.24), 0.32, 0.54), "cans": (lambda: cans(3), 0.42, 0.64), "cans2": (lambda: cans(2), 0.42, 0.44),
    "tarp": (lambda: tarp(1.0), 0.26, 1.06), "tarp6": (lambda: tarp(0.62, 0.09), 0.22, 0.68), "tools": (parts.shovel_and_axe, 0.46, 0.92), "pick": (pick, 0.52, 0.94),
    "lamp": (lamp, 0.28, 0.40), "tail": (tail, 0.12, 0.24), "shackle": (shackle, 0.20, 0.30), "rail": (rail, 0.08, 0.46), "louvres": (louvres, 0.56, 0.76), "vents": (lambda: louvres(0.20, 0.24), 0.44, 0.52),
    "hatch": (hatch, 0.62, 0.66), "panel": (panel, 0.40, 0.52), "scope": (scope, 0.22, 0.20), "fan": (fan, 0.32, 0.32), "silencer": (silencer, 0.26, 0.96),
    "smoke": (smoke, 0.24, 0.38), "aerial": (aerial, 0.14, 0.14), "bucket": (bucket, 0.24, 0.24), "spare": (spare, 0.64, 0.64), "barrel": (barrels, 0.36, 0.68), "log": (trunk, 0.28, 2.25),
    "visor": (visor, 0.40, 0.20), "plug": (plug, 0.18, 0.18),
}
UPRIGHT = {"lamp", "scope", "aerial", "bucket", "cans", "cans2", "barrel", "hatch", "bin", "case"}  # On steep plates these would hang.
# Where things go: the node, the way one looks at it, how upright its plates may
# be, the direction of the long side, and where in the zone is best: across, up and along, 0 to 1.
ZONES = {
    "glacis": ("hull", (0, -0.75, -0.66), "x", (None, 0.5, 1.0)), "front": ("hull", (0, 0, -1), "x", (None, 0.4, 1.0)),
    "side": ("hull", (-1, 0, 0), "z", (1.0, 0.7, None)), "rear": ("hull", (0, 0, 1), "x", (None, 0.6, 0.0)),
    "deck": ("hull", (0, -1, 0), "z", (None, 1.0, 0.15)), "nose": ("hull", (0, -1, 0), "z", (None, 1.0, 0.8)),
    "guard": ("hull", (0, -1, 0), "z", (0.95, 0.3, None)),
    "roof": ("turret", (0, -1, 0), "z", (None, 1.0, 0.45)), "cheek": ("turret", (-1, 0, 0), "z", (1.0, 0.5, 0.35)), "bustle": ("turret", (0, 0, 1), "x", (None, 0.5, 0.0)),
}

# Where to look next if a zone has no room.
ELSE = {"guard": ("side", "deck"), "side": ("guard", "deck"), "glacis": ("nose", "side"), "nose": ("glacis", "deck"), "deck": ("guard", "rear"), "rear": ("side",),
        "front": ("glacis",), "cheek": ("bustle", "roof"), "bustle": ("cheek", "roof"), "roof": ("bustle",)}


class Zone:
    """A grid of rays on one side of a node."""

    def __init__(self, soup, tank, tracks, name, sign):
        kind, way, self.long, self.best = ZONES[name]
        self.name, self.sign = name, sign
        nodes = [f"turret-{i}" for i in sorted(range(len(tank.turrets)), key=lambda i: -tank.turrets[i].width)[:1]] if kind == "turret" else ["hull"]
        self.node = nodes[0] if nodes and nodes[0] in soup.bits else None
        if not self.node:
            return
        way = np.array(way, float) * [sign, 1, 1]
        way /= np.linalg.norm(way)
        solid = np.concatenate([b[0] for bits in soup.bits[self.node].values() for b in bits])
        self.low, self.high = solid.min(axis=(0, 1)), solid.max(axis=(0, 1))
        side = np.array([0, 0, 1.0]) if abs(way[0]) > 0.5 else np.array([1.0, 0, 0])
        over = np.cross(way, side)
        a, b = solid.reshape(-1, 3) @ side, solid.reshape(-1, 3) @ over
        grid = np.stack(np.meshgrid(np.arange(a.min(), a.max(), STEP), np.arange(b.min(), b.max(), STEP), indexing="ij"), axis=-1)
        start = grid[..., :1] * side + grid[..., 1:] * over - way * 12
        far, which = cast(start.reshape(-1, 3), np.tile(way, (start.size // 3, 1)), solid, 30)
        n = np.cross(solid[:, 1] - solid[:, 0], solid[:, 2] - solid[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        hit = which >= 0
        self.spots, self.normals = (start.reshape(-1, 3) + way * np.where(hit, far, 0)[:, None])[hit], n[which[hit]]
        good = self.normals @ -way > 0.72
        if self.node == "hull":
            top = max(t.path[:, 1].max() + t.thick for t in tracks)
            good &= (self.spots[:, 1] > top - 0.05) | (np.abs(self.spots[:, 0]) < min(t.hull for t in tracks) - 0.02)
            for turret in tank.turrets:
                # Nothing stands where the turret turns.
                node = f"turret-{tank.turrets.index(turret)}"
                own = np.concatenate([b[0] for b in soup.bits.get(node, {}).get("paint", [])] or [np.zeros((0, 3, 3))]).reshape(-1, 3) - turret.ring.pos
                reach = np.linalg.norm(own[own[:, 1] < 0.45][:, [0, 2]], axis=1).max(initial=0) if turret.parent < 0 else 0
                if name in ("deck", "nose", "guard", "glacis"):
                    good &= np.linalg.norm((self.spots - turret.ring.pos)[:, [0, 2]], axis=1) > reach + 0.05
        self.free = good

    def fit(self, wide, long, upright, seed, twin=False):
        """The frame of the best free spot, or None."""
        if not self.node or not self.free.any():
            return None
        size, best = np.maximum(self.high - self.low, 0.01), None
        share = (self.spots - self.low) / size
        share[:, 0] = np.abs(self.spots[:, 0]) / max(self.high[0], 0.01)
        want = [0.55 if twin and k == 0 else v for k, v in enumerate(self.best)]
        cost = sum(abs(share[:, k] - v) * w for k, (v, w) in enumerate(zip(want, (1.0, 0.7, 1.0))) if v is not None)
        cost = cost + np.random.default_rng(seed).random(len(cost)) * 0.12
        if twin:
            cost = np.where(self.spots[:, 0] > wide * 0.6, cost, np.inf)
        cost = np.where(self.free, cost, np.inf)
        order = np.argsort(cost)
        for i in order[: 1500]:
            if not np.isfinite(cost[i]):
                break
            out = self.normals[i]
            if upright and out[1] < 0.93:
                continue
            z = np.array([1.0, 0, 0] if self.long == "x" else [0, 0, 1.0])
            z = z - out * (z @ out)
            z /= np.linalg.norm(z)
            x = np.cross(out, z)
            away = self.spots - self.spots[i]
            u, v, h = away @ x, away @ z, away @ out
            inside = (np.abs(u) < wide / 2) & (np.abs(v) < long / 2)
            need = 0.54 * wide * long / STEP**2
            if inside.sum() < need or not self.free[inside].all() or np.abs(h[inside]).max() > EVEN or (self.normals[inside] @ out).min() < 0.97:
                continue
            if any(not (inside & (np.sign(u) == a) & (np.abs(u) > wide * 0.32 - 0.03) & (np.sign(v) == b) & (np.abs(v) > long * 0.38 - 0.03)).any() for a in (-1, 1) for b in (-1, 1)):
                continue
            self.free &= ~((np.abs(u) < wide / 2 + 0.05) & (np.abs(v) < long / 2 + 0.05))
            frame = np.eye(4)
            frame[:3, :3], frame[:3, 3] = np.array([x, out, z]).T, self.spots[i]
            return frame
        return None

    def clear(self, frame, wide, long):
        """Whether a spot is free and even too, and takes it if so."""
        away = (self.spots - frame[:3, 3]) @ frame[:3, :3]
        inside = (np.abs(away[:, 0]) < wide / 2) & (np.abs(away[:, 2]) < long / 2)
        if inside.sum() < 0.5 * wide * long / STEP**2 or not self.free[inside].all() or np.abs(away[inside, 1]).max() > EVEN:
            return False
        self.free &= ~inside
        return True


def fit_out(soup, tank, tracks, kit):
    """Adds the kit to the soup. Returns what found no place."""
    zones, missing = {}, []
    for n, item in enumerate(kit):
        name, zone = item.split(":")
        if not any(_place(soup, tank, tracks, zones, n, len(kit), name, z) for z in (zone, *ELSE[zone])):
            missing.append(item)
    return missing


def _place(soup, tank, tracks, zones, n, count, name, zone):
    twin = name.endswith("*")  # One on either side.
    name = name.rstrip("*")
    model, wide, long = THINGS[name]
    sides = (1, -1) if zone in ("side", "cheek") else (1,)
    if len(sides) == 2 and not twin and zlib.crc32(f"{tank.name}{n}".encode()) % 2 == 0:
        sides = (-1, 1)
    placed = False
    for sign in sides:
        key = zone, sign
        if key not in zones:
            zones[key] = Zone(soup, tank, tracks, zone, sign)
        frame = zones[key].fit(wide, long, name in UPRIGHT, n + 7 * count, twin and len(sides) == 1)
        if frame is None:
            continue
        frames = [frame]
        if twin and len(sides) == 1:
            other = np.diag([-1.0, 1, 1, 1]) @ frame
            other[:3, 0] *= -1
            if zones[key].clear(other, wide, long):
                frames.append(other)
        for f in frames:
            if name == "lamp" and f[2, 2] < 0.5 or name == "scope" and f[2, 2] < 0:
                f = f @ QUARTER if abs(f[2, 0]) > 0.5 else f  # They look ahead.
                f = f @ np.diag([-1.0, 1, -1, 1]) if f[2, 2] < 0 else f
            soup.model(zones[key].node, [(move(s, f), c, m) for s, c, m in model()])
        placed = True
        if not twin:
            break
    return placed
