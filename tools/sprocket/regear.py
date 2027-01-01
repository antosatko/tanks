"""Gives finished tanks running gear of their own: takes the plain wheels and axles out of
a glb and puts in what `gears.py` says, leaving the rest of the file as it is.

Usage: python tools/sprocket/regear.py [--out folder] [part of an id ...]
It may be run again on its own results: what it adds to the hull is counted in the mesh's
`extras`. `export.py` and `byhand.py` run it on every tank they write.

Belts keep their shape, and wheels their places, for the simulation knows them. Links are
in the belt's texture, since the game moves that and not the belt.
"""

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

import gearparts as gp
import gltf
import hangs
from bake import ABOUT, BLOCK, KINDS, MUD, REACH, RAYS, SIZE, dome, image, normals_of, shade, soil, tree
from glb import Model
from looks import LOOKS
from paintwork import Paint, linear, noise
from rays import cast
from shapes import rod

TANKS = Path(__file__).resolve().parents[2] / "assets/tanks"
BUDGET = 29600
STEPS = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2)
COLOURS = {gp.STEEL: (0.20, 0.195, 0.19), gp.DARK: (0.10, 0.10, 0.10), gp.RUST: (0.22, 0.15, 0.10), gp.WOOD: (0.36, 0.25, 0.15), gp.RUBBER: (0.085, 0.083, 0.08), gp.HOLE: (0.02, 0.02, 0.02)}
FLIP = np.array([1, 1, -1.0])


# --- what there is ------------------------------------------------------------

class Old:
    """A finished tank, its parts as loose triangles in the game's frame."""

    def __init__(self, path):
        self.model = model = Model(path)
        self.nodes = model.data["nodes"]
        self.drawn = {}
        for i, node in enumerate(self.nodes):
            if "mesh" not in node:
                continue
            mesh = model.data["meshes"][node["mesh"]]
            self.drawn[node["name"]] = {}
            for p in mesh["primitives"]:
                at, n, c, uv = (model.array(p["attributes"][k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
                index = model.array(p["indices"]).reshape(-1, 3).astype(int)
                name = model.data["materials"][p["material"]]["name"]
                self.drawn[node["name"]][name] = [at[index].astype(float), n[index].astype(float), c[index] / 255, uv[index].astype(float)]
        root = next(n for n in self.nodes if n["name"] == "hull")
        added = model.data["meshes"][root["mesh"]].get("extras", {}).get("gear", 0)
        if added:  # It was here before.
            self.drawn["hull"]["paint"] = [v[:-added] for v in self.drawn["hull"]["paint"]]
        self.images = []
        for image_ in model.data["images"]:
            view = model.data["bufferViews"][image_["bufferView"]]
            self.images.append(model.blob[view["byteOffset"] : view["byteOffset"] + view["byteLength"]])

    def path(self, side):
        """The belt's inner line as (z ahead, y), and its middle and width."""
        points, _, _, uv = self.drawn[f"track-{side}"]["metal"]
        points, uv = points.reshape(-1, 3), uv.reshape(-1, 2)
        mine = (uv[:, 1] > 0.445) & (uv[:, 1] < 0.875)
        line = np.unique(np.column_stack([uv[mine, 0], -points[mine, 2], points[mine, 1]]).round(4), axis=0)
        line = line[np.append(True, np.diff(line[:, 0]) > 1e-4), 1:]
        if np.linalg.norm(line[0] - line[-1]) < 1e-3:
            line = line[:-1]
        x = np.abs(points[:, 0])
        return line, x.min(), x.max()


def nearest(path, place):
    """How far a place is from a closed line."""
    a, b = path, np.roll(path, -1, axis=0)
    t = np.clip(np.einsum("ij,ij->i", place - a, b - a) / np.maximum(np.einsum("ij,ij->i", b - a, b - a), 1e-12), 0, 1)
    return np.linalg.norm(a + (b - a) * t[:, None] - place, axis=1).min()


def within(path, places):
    a, b = path, np.roll(path, -1, axis=0)
    z, y = places[:, None, 0], places[:, None, 1]
    over = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        at = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return (over & (z < at)).sum(axis=1) % 2 == 1


def loose(tris):
    """Which separate piece each triangle belongs to."""
    _, index = np.unique(tris.reshape(-1, 3).round(4), axis=0, return_inverse=True)
    index = index.reshape(-1, 3)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    n = index.max() + 1
    rows, cols = np.concatenate([index[:, 0], index[:, 1]]), np.concatenate([index[:, 1], index[:, 2]])
    return connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), (n, n)), directed=False)[1][index[:, 0]]


def strip(old, paths, inner, outer):
    """Takes the old axles, arms and brackets off the hull: the separate small pieces that
    lie inside a belt's loop and reach out towards it. What hangs outside the belt is
    stowage or armour and stays."""
    points = old.drawn["hull"]["paint"][0]
    piece = loose(points)
    count = piece.max() + 1
    low, high = np.full((count, 3), np.inf), np.full((count, 3), -np.inf)
    for k in range(3):
        np.minimum.at(low[:, k], piece, points[..., k].min(axis=1))
        np.maximum.at(high[:, k], piece, points[..., k].max(axis=1))
    gone = np.zeros(count, bool)
    for side, sign in (("l", -1), ("r", 1)):
        path = paths[side]
        near, far = (low[:, 0], high[:, 0]) if sign > 0 else (-high[:, 0], -low[:, 0])
        middle = np.column_stack([-(low[:, 2] + high[:, 2]) / 2, (low[:, 1] + high[:, 1]) / 2])
        corners = [np.column_stack([-z, y]) for z in (low[:, 2], high[:, 2]) for y in (low[:, 1], high[:, 1])]
        inside = within(path, middle) & (np.sum([within(path, c) for c in corners], axis=0) >= 3)
        small = (high[:, 2] - low[:, 2] < 1.0) | (near > inner - 0.03)
        gone |= inside & small & (near > 0.2) & (far > inner - 0.16) & ((far - near > 0.045) | (near > inner - 0.03)) & (near < outer - 0.03)
    keep = ~gone[piece]
    old.drawn["hull"]["paint"] = [v[keep] for v in old.drawn["hull"]["paint"]]
    return int((~keep).sum())


# --- one side -----------------------------------------------------------------

class Side:
    """What the makers in `hangs.py` build on: one side of a tank, as if the right one."""

    def __init__(self, path, inner, outer, body, q):
        self.path, self.inn, self.out, self.mid, self.q = path, inner, outer, (inner + outer) / 2, q
        self.body, self.bits, self.walls = body, [], {}
        self.face = self.back = self.mid
        self.twin, self.sprock, self.idle = False, 0.05, 0.05

    def add(self, shape, kind=gp.PAINT, tint=1.0):
        if len(shape[0]):
            self.bits.append((shape, kind, tint))

    def wall(self, z, y):
        """How far out the hull's side is, at a place or just above it."""
        key = round(z, 3), round(y, 3)
        if key not in self.walls:
            ys = y + np.arange(0, 0.5, 0.02)
            start = np.column_stack([np.full(len(ys), self.inn + 0.01), ys, np.full(len(ys), z)])
            far, which = cast(start, np.tile([-1.0, 0, 0], (len(ys), 1)), self.body, 0.9)
            hit = np.flatnonzero(which >= 0)
            self.walls[key] = self.inn + 0.01 - far[hit[0]] if len(hit) else self.inn - 0.08
        return self.walls[key]

    def solid(self, z, y):
        """Whether the hull's side is there at all."""
        return cast(np.array([[self.inn + 0.01, y, z]]), np.array([[-1.0, 0, 0]]), self.body, 0.6)[1][0] >= 0

    def _cross(self, z, pick):
        a, b = self.path, np.roll(self.path, -1, axis=0)
        over = (a[:, 0] > z) != (b[:, 0] > z)
        if not over.any():
            return float(pick(self.path[:, 1]))
        t = (z - a[over, 0]) / (b[over, 0] - a[over, 0])
        return float(pick(a[over, 1] + (b[over, 1] - a[over, 1]) * t))

    def top(self, z):
        return self._cross(z, np.max)

    def low(self, z):
        return self._cross(z, np.min)

    def damper(self, foot, head, x, r=0.028):
        """A telescopic damper from an arm up to the hull."""
        y = min(head[1], self.top(head[0]) - 0.05)
        head = head[0], y
        x = x - 0.02
        mid = foot[0] + (head[0] - foot[0]) * 0.45, foot[1] + (head[1] - foot[1]) * 0.45
        self.add(rod((x, foot[1], foot[0]), (x, mid[1], mid[0]), r * 0.55, 6), gp.STEEL, 1.1)
        self.add(rod((x, mid[1], mid[0]), (x, head[1], head[0]), r, 8), gp.PAINT, 0.95)
        self.add(gp.boss(*foot, r * 1.1, x - 0.02, x + 0.03, 7), gp.PAINT, 0.9)
        self.add(gp.boss(*head, r * 1.2, self.wall(*head) - 0.02, x + 0.035, 7), gp.PAINT, 0.9)


def sides(q, most, least=12):
    """Round things stay round for as long as they can: the small things go first."""
    q = min(1, q + 0.1)
    return max(least, int(round(most * q / 2)) * 2)


class Build:
    """A tank's new gear at one level of detail."""

    def __init__(self, id_, old, gear, paths, body, q):
        self.gear, self.q = gear, q
        gp.plain = q < 0.95
        self.wheels, self.hull, self.places = {}, {}, {}
        self.extra = []
        for side in "lr":
            self.side(old, side, *paths[side], body[side], q)

    def count(self):
        return sum(len(s[0]) for bits in (*self.wheels.values(), *self.hull.values()) for s, _, _ in bits)

    def side(self, old, side, path, inner, outer, body, q):
        gear, g = self.gear, Side(path, inner, outer, body, q)
        sign = 1 if side == "r" else -1
        found = []
        for node in old.nodes:
            if node["name"].startswith(f"wheel-{side}") and not node.get("extras", {}).get("added"):
                x, y, z = node["translation"]
                found.append([-z, y, nearest(path, np.array([-z, y])), node["name"]])
        found.sort(key=lambda w: -w[0])
        ends = {found[0][3], found[-1][3]}
        if gear.ends:  # Where a roller stands further out than the sprocket.
            big = sorted(found, key=lambda w: -w[2])
            half = (found[0][0] + found[-1][0]) / 2
            front = next(w for w in big if w[0] > half and w[0] > found[0][0] - 0.4 and w[2] > 0.2)
            rear = next(w for w in big if w[0] < half and w[0] < found[-1][0] + 0.4 and w[2] > 0.2)
            ends = {front[3], rear[3]}
        ground = path[:, 1].min()
        rest = [w for w in found if w[3] not in ends]
        ground_wheels = [w for w in rest if w[1] - w[2] < ground + 0.10]
        rollers = [w for w in rest if w not in ground_wheels]
        for w in ground_wheels:  # A wheel in a dip of the belt must not shrink for it.
            w[2] = min(max(w[2], w[1] - ground), w[2] + 0.02)
        front, rear = (next(w for w in found if w[3] in ends and (w[0] > 0) == ahead) for ahead in (True, False))
        drive, idler = (front, rear) if gear.drive == "front" else (rear, front)
        width = outer - inner

        # The wheels. Widths are shares of the belt's.
        rd = gear.road
        w, half = rd.wide * width, rd.half * width
        g.twin = bool(half)
        g.face, g.back = half + w / 2 + g.mid + rd.shift * width, g.mid - half - w / 2 + rd.shift * width
        g.sprock, g.idle = gear.sprocket.half * width + 0.02, (gear.idler.half + gear.idler.wide / 2) * width
        made = {}
        near = min(a[0] - b[0] - 2 * a[2] for a, b in zip(ground_wheels, ground_wheels[1:]))
        for i, (z, y, r, name) in enumerate(ground_wheels):
            apart = 0.24 * (-1) ** i * width if near < -0.05 else 0.0  # Interleaved wheels stand in two rows.
            spec = gear.odd.get(i, gear.odd.get(i - len(ground_wheels), rd))
            key = round(r, 2), id(spec), apart
            if key not in made:
                made[key] = self._shift(self.wheel(spec, r, width, sides(q, spec.sides, 16 if r > 0.27 else 14)), rd.shift * width + apart)
            self.wheels[name] = made[key]
        for z, y, r, name in rollers:
            key = round(r, 2), "roller"
            if key not in made:
                k = gear.roller
                made[key] = gp.small(0.022, 0, 0.16 * width, 7, False, False) if k is None else gp.small(r, k.half * width, k.wide * width, sides(q, k.sides, 7), k.rubber, k.half > 0, k.hub, k.holes)
            self.wheels[name] = made[key]
        k = gear.sprocket
        self.wheels[drive[3]] = gp.sprocket(drive[2], k.half * width, k.wide * width, sides(q, k.sides, 16), **k.about)
        k = gear.idler
        if k.teeth:
            self.wheels[idler[3]] = gp.sprocket(idler[2], k.half * width, k.wide * width, sides(q, k.sides, 16), count=k.teeth, **k.about)
        else:
            self.wheels[idler[3]] = self.wheel(k, idler[2], width, sides(q, k.sides, 16))

        # What carries them.
        ground_wheels = [(z, y, r) for z, y, r, _ in ground_wheels]
        roll = [(z, y, r) for z, y, r, _ in rollers]
        g.rollers, g.ends, g.drive, g.idler = roll, (front[:3], rear[:3]), drive[:3], idler[:3]
        groups, at = [], 0
        for size in gear.groups or [1] * len(ground_wheels):
            groups.append(ground_wheels[at : at + size])
            at += size
        assert at == len(ground_wheels), f"{len(ground_wheels)} road wheels, not {at}"
        g.groups = groups
        if gear.keep:  # The tank was shaped with gear of its own; only what is missing is added.
            gear = replace(gear, perch="", casing={}, tension={}, scraper=False)
        for maker, about in gear.hang:
            about = dict(about)
            pick = about.pop("only", None)
            if maker in ("torsion", "christie", "carden", "renault", "halfaxles"):
                mine = ground_wheels if pick is None else [ground_wheels[i] for i in pick]
                out = getattr(hangs, maker)(g, mine, **about)
                if maker == "renault":
                    hangs.renault_rail(g, roll, out)
            elif maker == "joined":
                hangs.joined(g, groups if pick is None else [groups[i] for i in pick], **about)
            elif maker in ("girder", "skirt"):
                first, last = ground_wheels[0], ground_wheels[-1]
                r, h = first[2], first[1]
                about = {**about}
                z1, z0 = first[0] + about.pop("front", 0.5) * r, last[0] - about.pop("rear", 0.5) * r
                y0, y1 = h + about.pop("low", 0.6) * r, h + about.pop("high", 2.0) * r
                side_ = about.pop("at", None)
                x = {None: None, "belt": g.out + 0.012, "back": g.back - 0.045, "mid": g.mid}[side_]
                getattr(hangs, maker)(g, z0, z1, y0, y1, x, **about)
            elif maker == "jockey":
                ahead = about.pop("ahead", True)
                share, r = about.pop("at", 0.45), about.pop("r", 0.14)
                near, end = (ground_wheels[0], front) if ahead else (ground_wheels[-1], rear)
                z = near[0] + (end[0] - near[0]) * share
                y = g.low(z)
                while nearest(path, np.array([z, y])) < r and y < 1:
                    y += 0.004
                node = f"wheel-{side}-{len(found) + sum(1 for n in self.extra if n[0].startswith(f'wheel-{side}'))}"
                self.extra.append((node, (sign * g.mid, y, -z)))
                spec = about.pop("spec", None) or rd
                self.wheels[node] = self.wheel(spec, r, width, sides(q, 16))
                hangs.jockey(g, (z, y, r), **about)
            else:
                for i in range(len(groups)) if pick is None else pick:
                    getattr(hangs, maker)(g, groups[i], **about)
        if roll and gear.perch:
            hangs.perches(g, roll, gear.perch)
        ahead = lambda end: -1 if end[0] > 0 else 1  # noqa: E731
        if gear.casing:
            hangs.casing(g, g.drive, toward=ahead(drive), **gear.casing)
        if gear.tension:
            about = dict(gear.tension)
            hangs.tensioner(g, g.idler, toward=ahead(idler), **about)
        if gear.scraper:
            hangs.scraper(g, g.drive, toward=ahead(drive))
        self.hull[side] = g.bits

    @staticmethod
    def _shift(parts, x):
        return [((p + [x, 0, 0], n), k, t) for (p, n), k, t in parts] if x else parts

    @staticmethod
    def wheel(spec, r, width, n):
        w, half = spec.wide * width, spec.half * width
        if half:
            return gp.twin(r, half, w, n, **spec.about)
        return gp.road(r, -w / 2, w, n, **spec.about)


# --- colours ------------------------------------------------------------------

def coloured(parts, sign, base, look, solid, chance, coat=None):
    """Parts of one node as (points, normals, colours, uvs) in the game's frame."""
    points = np.concatenate([s[0] for s, _, _ in parts]) * [sign, 1, 1]
    normals = np.concatenate([s[1] for s, _, _ in parts]) * [sign, 1, 1]
    kinds = np.concatenate([np.full(len(s[0]), k) for s, k, _ in parts])
    tint = np.concatenate([np.full(len(s[0]), t) for s, _, t in parts])
    both = np.concatenate([points, normals], axis=2).reshape(-1, 6).round(4)
    spots, back = np.unique(both, axis=0, return_inverse=True)
    size = np.linalg.norm(spots[:, 3:], axis=1, keepdims=True)
    ways = np.where(size > 1e-6, spots[:, 3:] / np.maximum(size, 1e-6), [0, 1.0, 0])
    dark = shade(np.ascontiguousarray(spots[:, :3]), np.ascontiguousarray(ways), *(solid or tree(points)), dome(RAYS), chance.random(len(spots)) * 6.2832, REACH if solid else 0.5)
    # Less than on the hull, or nothing would be seen of what hangs under the mudguards.
    tone = (1 - (0.42 if solid else 0.55) * dark)[back.ravel()].reshape(-1, 3)
    own = np.empty((len(points), 3))
    for k in np.unique(kinds):
        own[kinds == k] = (base if coat is None else linear(coat.at(points[kinds == k].mean(axis=1)))) if k == gp.CAMO else base if k == gp.PAINT else linear(COLOURS[k])
    if solid:  # A little lighter than the hull behind it, as worn edges and dust make it.
        tint = tint * np.where(kinds == gp.PAINT, 1.25, 1.0)
    own = np.clip(own * tint[:, None], 0, 1)[:, None]
    low = np.full(tone.shape, 0.6) if solid is None else np.exp(-np.clip(points[..., 1] - 0.25, 0, None) / 0.62)
    mud = soil(0.72 * low + 0.12, look.dirt)[..., None] * ABOUT[np.where(kinds == gp.CAMO, gp.PAINT, kinds), 3][:, None, None]
    colour = np.ones((len(points), 3, 4))
    colour[..., :3] = (own + (np.array(MUD[look.mud]) - own) * mud) * tone[..., None]
    # The repainting game lays its colour by the tone, so the tint must be in it.
    colour[..., 3] = np.clip(tone * np.where(kinds == gp.PAINT, tint, 1.0)[:, None], 0, 1)
    patch = np.array([((k + 0.5) * BLOCK / SIZE, 0.5 * BLOCK / SIZE) for k in KINDS])
    uvs = np.repeat(patch[np.where(kinds == gp.CAMO, gp.PAINT, kinds)][:, None], 3, axis=1)
    if sign < 0:
        points, normals, colour = points[:, ::-1], normals[:, ::-1], colour[:, ::-1]
    return (points * FLIP)[:, ::-1], (normals * FLIP)[:, ::-1], colour[:, ::-1], uvs


# --- belts --------------------------------------------------------------------

def belt_maps(k, seed, mud):
    """A metre of belt, as `paintwork.track_maps` makes it, with links of a tank's own.

    `k` is a `gears.Links`. Places along a link are shares of its pitch from -0.5 to 0.5,
    places across it shares of the belt's width from -0.5 to 0.5; heights are in metres."""
    n = 512
    links = k.count
    u = (np.arange(n) + 0.5) / n * links
    v = (np.arange(n) + 0.5) / n
    U, V = np.meshgrid(u, v)
    which = np.floor(U).astype(int)
    U = U % 1 - 0.5
    turn = np.meshgrid((np.arange(n) + 0.5) / n * 2 * np.pi, v)[0]
    ring = np.stack([np.cos(turn) / 2 / np.pi, np.sin(turn) / 2 / np.pi, V], axis=-1)
    rough, fine = noise(ring * 24, seed), noise(ring * 90, seed + 1)
    outer, inner = V < 0.44, (V >= 0.44) & (V < 0.885)
    edge = V >= 0.885
    A = np.where(outer, V / 0.44, (V - 0.44) / 0.445) - 0.5
    soft = lambda d, slope: np.clip(d / slope, 0, 1)  # noqa: E731
    bar = lambda u0, a0, hu, ha, su=0.05, sa=0.02: soft(hu - np.abs(U - u0), su) * soft(ha - np.abs(A - a0), sa)  # noqa: E731
    high = np.full((n, n), 0.006)
    rubber = np.zeros((n, n))
    deep = np.zeros((n, n))
    steel_ = np.zeros((n, n))
    odd = which % 2 == 1
    for face, mask in ((k.out, outer), (k.inn, inner)):
        for what, *a in face:
            only = mask
            if what.startswith("odd-"):
                what, only = what[4:], mask & odd
            elif what.startswith("even-"):
                what, only = what[5:], mask & ~odd
            if what == "bar":  # Place along, half its length, half its width, height, [place across]
                u0, hu, ha, h, *at = a
                high += only * h * bar(u0, at[0] if at else 0.0, hu, ha)
            elif what == "pad":  # The same, of rubber.
                u0, hu, ha, h, *at = a
                lift = only * bar(u0, at[0] if at else 0.0, hu, ha)
                high += h * lift
                rubber = np.maximum(rubber, lift)
            elif what == "hole":  # Place along and across, half of each
                for s in (-1, 1) if a[1] else (1,):
                    deep = np.maximum(deep, only * bar(a[0], s * a[1], a[2], a[3], 0.03, 0.012))
            elif what == "chevron":  # Half a bar's thickness, how far it is swept, height, half width
                hu, sweep, h, ha = a
                high += only * h * soft(hu - np.abs(U - (np.abs(A) - ha / 2) * sweep), 0.05) * soft(ha - np.abs(A), 0.02)
            elif what == "slant":
                hu, sweep, h, ha = a
                high += only * h * soft(hu - np.abs(U - A * sweep), 0.05) * soft(ha - np.abs(A), 0.02)
            elif what == "rim":  # Connectors or raised ends at both edges: half length, width, height
                hu, wide, h, *at = a
                high += only * h * soft(hu - np.abs(U - (at[0] if at else 0.0)), 0.05) * soft(np.abs(A) - 0.5 + wide, 0.015)
            elif what == "horn":  # A guide tooth: place across, half length, half width, height
                for s in (-1, 1) if a[0] else (1,):
                    high += only * a[3] * soft(a[1] - np.abs(U), a[1] * 0.6) * soft(a[2] - np.abs(A - s * a[0]), a[2] * 0.5)
            elif what == "path":  # Where the wheels run: place across, half width
                for s in (-1, 1) if a[0] else (1,):
                    lift = only * soft(a[1] - np.abs(A - s * a[0]), 0.02)
                    high += 0.004 * lift
                    steel_ = np.maximum(steel_, lift)
    gap = soft(k.gap - (0.5 - np.abs(U)), 0.03) * ~edge
    # Knuckles of the two links that a pin joins, by turns.
    knuckle = gap * (((A + 0.5) * k.knuckles) % 1 < 0.78) * (k.knuckles > 0)
    high = high * (1 - gap) + gap * (0.0005 + 0.0065 * knuckle)
    high = high * (1 - deep) - 0.006 * deep
    # From the side: each link a block with its pin, and nothing between them.
    long = np.abs(U)
    # The gap is narrow at the pin and opens towards both faces of the belt.
    block = soft(0.5 - k.gap * (0.3 + 1.1 * np.clip(np.abs(V - 0.915) / 0.02, 0, 1)) - long, 0.03) * edge
    pin = edge * soft(0.085 - np.hypot((0.5 - long) * 0.9, (V - 0.915) * 11), 0.03)
    high += edge * (0.006 * block + 0.010 * pin)
    high += 0.0009 * rough + 0.00035 * fine
    top = np.clip((high - np.percentile(high[outer], 78)) / 0.006, 0, 1) * outer
    worn = np.clip(np.maximum(np.maximum(top, 0.9 * steel_), 0.5 * pin) * (0.75 + 0.6 * rough) * (1 - rubber) * (1 - deep), 0, 1)
    bright, rust, black = np.array([0.27, 0.265, 0.26]), np.array([0.085, 0.052, 0.034]), np.array([0.020, 0.020, 0.021])
    base = np.array(k.colour)
    colour = base + (rust - base) * np.clip(k.rust + 0.8 * rough, 0, 1)[..., None]
    colour += (bright - colour) * (worn * 0.8)[..., None]
    colour += (black - colour) * (rubber * 0.94)[..., None]
    wide = gaussian_filter(high, 8, mode="wrap") - high
    dirt = np.clip(0.40 + wide * 45 + 0.35 * rough + 0.2 * fine - 0.55 * worn - 0.25 * rubber, 0, 1) * (1 - 0.8 * deep)
    cover = np.clip((dirt - 0.85 + 0.85 * mud) / 0.45, 0, 1) * 0.8
    colour += (np.array([0.135, 0.100, 0.066]) - colour) * cover[..., None]
    open_ = np.clip(1 - np.clip(wide * 60, 0, 0.75), 0.25, 1)
    hollow = np.maximum(deep, edge * (1 - np.clip(block + pin, 0, 1)))
    colour *= (1 - 0.93 * hollow)[..., None]
    open_ *= 1 - 0.8 * hollow
    roughness = 0.80 - 0.42 * worn + (0.95 - 0.80 + 0.42 * worn) * cover
    roughness = np.maximum(roughness, 0.86 * rubber)
    metal = (0.35 + 0.55 * worn) * (1 - cover) * (1 - rubber) * (1 - hollow)
    return colour * (0.55 + 0.45 * open_)[..., None], high, roughness, metal, open_, worn, dirt


# --- a whole tank -------------------------------------------------------------

def regear(id_, source=None, target=None):
    from gears import GEARS

    source = Path(source or TANKS / f"{id_}.glb")
    gear, look = GEARS[id_], LOOKS[id_]
    old = Old(source)
    model = old.model
    wheeled = "track-r" not in old.drawn
    if wheeled:
        return lorry(id_, old, gear, look, Path(target or source))
    paths, clear = {}, {}
    for side in "lr":
        paths[side] = old.path(side)
        clear[side] = paths[side][0]
    removed = 0 if gear.keep else strip(old, clear, paths["r"][1], paths["r"][2] + (0.2 if gear.outside else 0))
    hull = np.concatenate([v[0] for v in old.drawn["hull"].values()])
    body = {s: (hull * FLIP * [1 if s == "r" else -1, 1, 1]) for s in "lr"}
    fixed = sum(len(v[0]) for name, some in old.drawn.items() if not name.startswith("wheel") for v in some.values())
    for q in STEPS:
        made = Build(id_, old, gear, paths, body, q)
        if fixed + made.count() <= BUDGET:
            break
    write(id_, old, made, gear, look, hull, Path(target or source))
    return f"{id_:30} {fixed + made.count():6} triangles, detail {q:.2f}, {removed} old ones out, {made.count() - sum(len(s[0]) for b in made.wheels.values() for s, _, _ in b)} of suspension"


def lorry(id_, old, gear, look, target):
    """A gun on wheels keeps its tyres and gets its axles and springs."""
    wheels = [n for n in old.nodes if n["name"].startswith("wheel-r")]
    hull = np.concatenate([v[0] for v in old.drawn["hull"].values()])
    made = type("Made", (), {"wheels": {}, "hull": {}, "extra": []})()
    for side, sign in (("l", -1), ("r", 1)):
        x = abs(wheels[0]["translation"][0])
        path = np.array([[-9, 0], [9, 0], [9, 3], [-9, 3.0]])
        g = Side(path, x - 0.27, x + 0.25, hull * FLIP * [sign, 1, 1], 1.0)
        g.face, g.back = x + 0.25, x - 0.25
        mine = sorted(((-n["translation"][2], n["translation"][1], n["translation"][1]) for n in old.nodes if n["name"].startswith(f"wheel-{side}")), reverse=True)
        hangs.halfaxles(g, mine)
        made.hull[side] = g.bits
    made.count = lambda: sum(len(s[0]) for b in made.hull.values() for s, _, _ in b)
    write(id_, old, made, gear, look, hull, target)
    return f"{id_:30} axles only, {made.count()} triangles"


def write(id_, old, made, gear, look, hull, target):
    seed = zlib.crc32(id_.encode()) % 100000
    chance = np.random.default_rng(seed)
    colours = np.array(look.colours, float)
    wheel_coat, hull_coat = linear(colours[look.wheels]), linear(colours[0])
    images = list(old.images)
    drawn = {k: dict(v) for k, v in old.drawn.items()}
    if gear.links:
        for name in ("track-l", "track-r"):
            points, normals, shade_, uvs = drawn[name]["metal"]
            uvs, total = uvs.copy(), uvs[..., 0].max()
            line = old.path(name[-1])[0]
            real = np.linalg.norm(line - np.roll(line, 1, axis=0), axis=1).sum()
            uvs[..., 0] *= max(1, round(real * gear.links.count)) / gear.links.count / total
            drawn[name]["metal"] = [points, normals, shade_, uvs]
        colour, high, rough, metal, open_, wear, dirt = belt_maps(gear.links, seed, look.dirt)
        images[:4] = image(colour, 88, True), image(normals_of(high, len(high)), 88), image(np.stack([0 * rough, rough, metal], axis=-1), 88), image(np.stack([open_, wear, dirt], axis=-1), 88)
    # Shade falls on the suspension from the hull, the belts and the wheels.
    around = [hull * FLIP]
    for side, sign in (("l", -1), ("r", 1)):
        around += [s[0] * [sign, 1, 1] for s, _, _ in made.hull[side]]
        if f"track-{side}" in old.drawn:
            around.append(old.drawn[f"track-{side}"]["metal"][0] * FLIP)
    places = {n["name"]: np.array(n.get("translation", (0, 0, 0)), float) for n in old.nodes} | {n: np.array(at, float) for n, at in made.extra}
    for name, parts in made.wheels.items():
        sign = 1 if "-r-" in name else -1
        around += [s[0] * [sign, 1, 1] + places[name] * FLIP for s, _, _ in parts[:3]]
    solid = tree(np.concatenate(around))
    new = [coloured(made.hull[s], sign, hull_coat, look, solid, chance, Paint(id_)) for s, sign in (("l", -1), ("r", 1)) if made.hull[s]]
    gear_count = sum(len(v[0]) for v in new)
    drawn["hull"]["paint"] = [np.concatenate([a, *(v[i] for v in new)]) for i, a in enumerate(drawn["hull"]["paint"])]
    done = {}
    for name, parts in made.wheels.items():
        sign = 1 if "-r-" in name else -1
        key = id(parts), sign
        if key not in done:
            done[key] = coloured(parts, sign, wheel_coat, look, None, chance)
        drawn[name] = {"paint": done[key]}

    file = gltf.File(images[:4], images[4:])
    places_ = {}
    for i, node in enumerate(old.nodes):
        if node.get("extras", {}).get("added"):
            continue
        fresh = {k: v for k, v in node.items() if k not in ("mesh", "children")}
        if node["name"] in drawn and drawn[node["name"]]:
            mesh, _ = file.mesh(node["name"], drawn[node["name"]])
            fresh["mesh"] = mesh
            if node["name"] == "hull":
                file.meshes[mesh]["extras"] = {"gear": gear_count}
        places_[i] = len(file.nodes)
        file.nodes.append(fresh)
    for i, node in enumerate(old.nodes):
        kids = [places_[c] for c in node.get("children", ()) if c in places_]
        if i in places_ and kids:
            file.nodes[places_[i]]["children"] = kids
    root = next(n for n in file.nodes if n["name"] == "hull")
    for name, at in made.extra:
        mesh, _ = file.mesh(name, drawn[name])
        root.setdefault("children", []).append(len(file.nodes))
        file.nodes.append({"name": name, "translation": [round(float(v), 5) for v in at], "mesh": mesh, "extras": {"added": True}})
    first = old.model.data["scenes"][0]["nodes"][0]
    assert places_[first] == 0, "the hull must come first"
    file.write(target)


def one(job):
    id_, out = job
    try:
        return regear(id_, target=out and Path(out) / f"{id_}.glb")
    except Exception as fault:
        import traceback

        return f"{id_:30} FAULT {fault!r}\n{traceback.format_exc(limit=-4)}"


def main():
    words = sys.argv[1:]
    out = None
    if "--out" in words:
        i = words.index("--out")
        out = words[i + 1]
        del words[i : i + 2]
    ids = json.loads((TANKS / "index.json").read_text(encoding="utf-8"))
    wanted = [i for i in ids if not words or i in words or any(w in i for w in words if w not in ids)]
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(one, [(i, out) for i in wanted]):
            print(line, flush=True)


if __name__ == "__main__":
    main()
