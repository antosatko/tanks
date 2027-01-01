"""Tanks of which there are only pictures, no blueprint: `designs/` shapes them by hand,
and this gives each the face of a blueprint, so that `export.py` paints, bakes and
writes it like any other.

Usage: python tools/sprocket/byhand.py [part of an id ...]

Points are in Sprocket's frame: +X right, +Y up, +Z ahead, in metres, with the ground
at y = 0. The right-hand rule on a face points out of the plate.
"""

import importlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.interpolate import PchipInterpolator

import parts
import running
import skin
from armour import Armour
from blueprint import Gun, Launcher, Turret
from export import OUT, Export, regeared
from extras import EXTRAS
from paintwork import Paint
from parts import HOLE, PAINT, STEEL
from rays import cast
from running import SHAPED
from shapes import TAU, box, drum, flat, join, lathe, move

__all__ = ["SHAPED"]
DESIGNS = Path(__file__).with_name("designs")
INSIDE = "5e8ab5c7"  # A part that is never drawn.


def frame(pos, axes=((1, 0, 0), (0, 1, 0), (0, 0, 1))):
    """Where a part stands, and which way its x, y and z lie."""
    out = np.eye(4)
    out[:3, :3], out[:3, 3] = np.array(axes, float).T, pos
    return out


def turn(x=0.0, y=0.0, z=0.0):
    """Axes turned about X, then Y, then Z, in degrees."""
    a, b, c = np.radians([x, y, z])
    rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return (rz @ ry @ rx).T


def on(pos, out, up=(0, 0, 1)):
    """A frame on a plate: its Y leads out of it, its Z as near `up` as can be."""
    y = np.array(out, float) / np.linalg.norm(out)
    z = np.array(up, float) - y * (np.array(up, float) @ y)
    z /= np.linalg.norm(z)
    return frame(pos, (np.cross(y, z), y, z))


def twin(shape):
    """The shape on the other side of the tank."""
    return move(shape, np.eye(4), (-1, 1, 1))


def plates(front, side, rear, top, bottom=None):
    """The thickness in mm of a plate by the way it faces."""
    def of(n):
        if n[1] > 0.88:
            return top
        if n[1] < -0.88:
            return top if bottom is None else bottom
        flat_ = np.hypot(n[0], n[2])
        ahead = n[2] / flat_
        return front if ahead > 0.6 else rear if ahead < -0.75 else side + (front - side) * max(0.0, ahead) / 0.6 * 0.6
    return of


class Body:
    """What `Plates` is of a blueprint: some faces that share a node."""

    def __init__(self, node, points, faces, thick, base, smooth):
        self.points, self.faces = np.array(points, float), [list(f) for f in faces]
        mid = self.points.mean(axis=0)
        volume = sum(np.dot(self.points[f[0]] - mid, np.cross(self.points[a] - mid, self.points[b] - mid)) for f in self.faces for a, b in zip(f[1:], f[2:]))
        if volume < 0:
            self.faces = [f[::-1] for f in self.faces]
        self.node, self.base, self.smooth = node, base, smooth
        self.thick = []
        for f in self.faces:
            n = sum(np.cross(self.points[a] - self.points[f[0]], self.points[b] - self.points[f[0]]) for a, b in zip(f[1:], f[2:]))
            self.thick.append([thick(n / max(np.linalg.norm(n), 1e-12)) if callable(thick) else thick] * len(f))
        self.rivets, self.trick, self.mirrored, self.part = {}, False, False, None
        self.size = float(np.linalg.norm(np.ptp(self.points, axis=0)))


class Piece:
    """What `Part` is of a blueprint."""

    def __init__(self, guid, at, scale=(1, 1, 1), node="hull", **data):
        self.guid, self.at, self.node, self.data = guid, np.array(at, float), node, data
        self.scale = np.ones(3) * scale

    def __contains__(self, key):
        return key in self.data

    @property
    def pos(self):
        return self.at[:3, 3]


class Small(Launcher):
    """A machine gun whose shape stands among the design's own."""

    def __init__(self, pos, turret, reach, pitch, yaw, charge):
        self.part = self.pivot = SimpleNamespace(pos=np.array(pos, float), at=frame(pos))
        self.blueprint = {"caliber": 20, "breechLength": charge, "segments": [{"segments": [{"l": 900}]}]}
        self.turret, self.pitch, self.yaw, self.mouth, self.kind = turret, list(pitch), list(yaw), reach, None


class Track(running.Track):
    """A belt round wheels that are given one by one."""

    def __init__(self, side, hull, inner, wide, thick, pitch, slack):
        self.side, self.sign = side, -1 if side == "l" else 1
        self.hull, self.inner, self.wide, self.thick, self.pitch = hull, inner, wide, thick, pitch
        self.middle = (inner + wide / 2) * self.sign
        self.wheels, self.wheeled, self.slack = [], False, slack

    def close(self):
        self.wheels.sort(key=lambda w: (-w.centre[2], w.centre[1]))
        self.path = self._path()


class Design:
    """A tank as it is being shaped. Its methods add to it; `node` is what a thing moves with."""

    def __init__(self, id_, name, tier, mass, engine, ground=0.0):
        self.id, self.name, self.tier, self.mass, self.ground = id_, name, tier, mass, ground
        self.engine, self.plates, self.turrets, self.guns, self.parts, self.extras, self.tracks, self.runs = engine, [], [], [], {}, [], [], []

    # What `Export` asks of a blueprint

    def node(self, part):
        return part.node

    def having(self, key):
        return [p for p in self.parts.values() if key in p]

    def print_of(self, part, key):
        return part.data.get(key)

    def first(self, kind):
        return getattr(self, kind)

    # Plates, which are armour too

    def solid(self, node, points, faces, thick, base=True, smooth=0):
        self.plates.append(Body(node, points, faces, thick, base, smooth))

    def loft(self, node, rings, thick, base=True, smooth=0):
        """A skin over rings of as many points each, closed at both ends."""
        rings = np.array(rings, float)
        count, n = rings.shape[:2]
        faces = [[i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k] for i in range(count - 1) for k in range(n)]
        self.solid(node, rings.reshape(-1, 3), [*faces, list(range(n))[::-1], [(count - 1) * n + k for k in range(n)]], thick, base, smooth)

    def ribs(self, node, sections, thick, base=True, smooth=0):
        """A skin over sections across the tank: (z, points (x, y) of the right half from below up)."""
        rings = [[(x, y, z) for x, y in half] + [(-x, y, z) for x, y in half[::-1]] for z, half in sections]
        self.loft(node, rings, thick, base, smooth)

    def block(self, node, low, high, thick, base=False, at=None, both=False, taper=None):
        """A box from corner to corner. `taper` moves its upper corners in: (x low, x high, z low, z high)."""
        (x0, y0, z0), (x1, y1, z1) = low, high
        a, b, c, d = taper or (0, 0, 0, 0)
        lower = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], float)
        upper = np.array([(x0 + a, y1, z0 + c), (x1 - b, y1, z0 + c), (x1 - b, y1, z1 - d), (x0 + a, y1, z1 - d)], float)
        rings = [lower, upper] if at is None else [r @ at[:3, :3].T + at[:3, 3] for r in (lower, upper)]
        self.loft(node, rings, thick, base)
        if both:
            self.loft(node, [r * [-1, 1, 1] for r in rings], thick, base)

    def cast(self, node, sections, thick, count=14, base=True, bulge=(0.30, 0.55), fine=4, belly=1.0):
        """A cast shell, smooth between sections (z, y low, y widest, y top, half width low,
        widest, top). `bulge` is how far the curve above the widest line keeps out and up, `belly`
        how full it is below: 1 hangs down like a sack, 0.5 runs straight in to the ring."""
        table = np.array(sorted(sections), float)
        z = np.unique(np.concatenate([table[:, 0], np.linspace(table[0, 0], table[-1, 0], count)]).round(4))
        z = z[np.append(True, np.diff(z) > 0.05) | np.isin(z, table[:, 0].round(4))]
        smooth, t = PchipInterpolator(table[:, 0], table[:, 1:]), np.linspace(0, 1, fine + 1)[:, None]
        out = []
        for at, (y0, y1, y2, b, w, top) in zip(z, smooth(z)):
            bend = lambda p, c, q: (1 - t) ** 2 * p + 2 * t * (1 - t) * c + t * t * q  # noqa: E731
            low = bend(np.array([b, y0]), np.array([b + (w - b) * belly, y0 + 0.25 * (y1 - y0)]), np.array([w, y1]))
            high = bend(np.array([w, y1]), np.array([w - (w - top) * bulge[0], y1 + (y2 - y1) * bulge[1]]), np.array([top, y2]))
            out.append((at, [*low, *high[1:]]))
        self.ribs(node, out, thick, base, 50)

    def hit(self, node, start, way):
        """Where a ray first meets the plates of a node, and how they face there."""
        tris = np.concatenate([skin.surface(p)[0] for p in self.plates if p.node == node])
        way = np.array(way, float) / np.linalg.norm(way)
        far, which = cast(np.array([start], float), way[None], tris, 30)
        a, b, c = tris[which[0]]
        n = np.cross(b - a, c - a)
        return np.array(start, float) + way * far[0], n / np.linalg.norm(n)

    def seat(self, node, start, way, up=(0, 0, 1), sink=0.0):
        """A frame on the plates where a ray meets them, its Y leading out."""
        point, out = self.hit(node, start, way)
        return on(point - out * sink, out, up)

    # What is only to be seen

    def add(self, node, *shapes, colour=PAINT, material="paint", both=False):
        for shape in shapes:
            self.extras.append((node, shape, colour, material))
            if both:
                self.extras.append((node, twin(shape), colour, material))

    def dark(self, node, *shapes, both=False):
        self.add(node, *shapes, colour=HOLE, material="metal", both=both)

    def model(self, node, model, at, scale=1.0, both=False):
        """A model as in `parts.py`, set in a frame."""
        for shape, colour, material in model:
            self.add(node, move(shape, at, np.ones(3) * scale), colour=colour, material=material, both=both)

    def bolts(self, node, *places, size=0.018, high=0.014, out=(0, 1, 0), both=False, colour=PAINT):
        """Heads of bolts at places on a plate that faces `out`."""
        y = np.array(out, float) / np.linalg.norm(out)
        x = np.cross(y, (0, 0, 1) if abs(y[2]) < 0.9 else (1, 0, 0))
        x /= np.linalg.norm(x)
        z, tris = np.cross(x, y), []
        ring = [(x * np.cos(a) + z * np.sin(a)) * size for a in np.arange(6) / 6 * TAU]
        for p in np.array(places, float).reshape(-1, 3):
            tris += [[p + ring[k], p + y * high, p + ring[k - 5]] for k in range(6)]
        shape = flat(tris)
        if shape[1][0, 0] @ y < 0:
            shape = flat(np.array(tris)[:, ::-1])
        self.add(node, shape, colour=colour, both=both, material="paint" if colour is PAINT else "metal")

    def mark(self, node, name, at, size, out):
        """A marking of `skin.MARKINGS`, thrown at the armour against `out`."""
        z = -np.array(out, float) / np.linalg.norm(out)
        x = np.cross((0, 1, 0), z)
        x /= np.linalg.norm(x)
        self.parts[f"mark-{len(self.parts)}"] = Piece("decal", frame(at, (x, np.cross(z, x), z)), (*size, 0.4), node, decalBlueprintVuid={"imageURL": name})

    def paste(self, node, name, at, size, out, up=(0, 1, 0)):
        """A marking laid flat on something that is no plate."""
        z = np.array(out, float) / np.linalg.norm(out)
        y = np.array(up, float) - z * (np.array(up, float) @ z)
        y /= np.linalg.norm(y)
        x = np.cross(z, y)  # To the right as one reads it, in this left-handed frame.
        for layer, (colour, pieces) in enumerate(skin.MARKINGS[name]):
            q = np.array(pieces, float) * np.array(size) / 2
            points = np.array(at, float) + x * q[..., :1] + y * q[..., 1:] + z * (0.003 + 0.0015 * layer)
            tris = np.concatenate([points[:, [0, 2, 1]], points[:, [0, 3, 2]]])
            self.add(node, flat(tris), colour=tuple(colour), material="paint")

    # What turns, shoots and drives

    def turret(self, pos, width, yaw=(-180.0, 180.0), parent=-1):
        ring = SimpleNamespace(pos=np.array(pos, float), at=frame(pos))
        turret = Turret(ring, width, list(yaw))
        turret.parent = parent
        self.turrets.append(turret)

    def gun(self, pivot, turret, calibre, charge, line, pitch, yaw=(0.0, 0.0)):
        """`line` is the outside of the barrel as (metres from the pivot, radius)."""
        root = np.array(pivot, float) + [0, 0, line[0][0]]
        part = SimpleNamespace(pos=root, at=frame(root))
        bore = calibre / 2000
        pieces = [{"l": (b - a) * 1000, "t0": (r - bore) * 1000, "t1": (s - bore) * 1000} for (a, r), (b, s) in zip(line, line[1:])]
        gun = Gun(part, {"caliber": calibre, "breechLength": charge, "segments": [{"segments": pieces}]})
        gun.pivot, gun.pitch, gun.yaw, gun.turret = SimpleNamespace(pos=np.array(pivot, float)), list(pitch), list(yaw), turret
        self.guns.append(gun)

    def small(self, pos, turret, reach, pitch, yaw=(0.0, 0.0), charge=60):
        """A machine gun; its shape is added on the node `gun-<n>`. `reach` leads from its pivot to its muzzle."""
        self.guns.append(Small(pos, turret, reach, pitch, yaw, charge))

    def inside(self, kind, low, high, node="hull", **about):
        """The engine, rounds (`ammo`) or fuel inside, from corner to corner."""
        low, high = np.array(low, float), np.array(high, float)
        at = frame([(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2])
        key = {"ammo": "ammoRackBlueprintVuid", "fuel": "fuelTankBlueprintVuid", "engine": "engineBlueprintVuid"}[kind]
        self.parts[f"{kind}-{len(self.parts)}"] = Piece(INSIDE, at, high - low, node, **{key: about or True})

    def settle(self, node, bend):
        """Moves all that is on a node up or down: `bend` gives the new height of a height."""
        for p in self.plates:
            if p.node == node:
                p.points[:, 1] = bend(p.points[:, 1])
        for i, (n, shape, *rest) in enumerate(self.extras):
            if n == node:
                points = shape[0].copy()
                points[..., 1] = bend(points[..., 1])
                self.extras[i] = (n, (points, *shape[1:]), *rest)
        for p in self.parts.values():
            if p.node == node:
                p.at[1, 3] = bend(p.at[1, 3])

    def stretch(self, node, bend):
        """Moves all that is on a node along the tank, as `settle` does up and down."""
        for p in self.plates:
            if p.node == node:
                p.points[:, 2] = bend(p.points[:, 2])
        for i, (n, shape, *rest) in enumerate(self.extras):
            if n == node:
                points = shape[0].copy()
                points[..., 2] = bend(points[..., 2])
                self.extras[i] = (n, (points, *shape[1:]), *rest)

    def lower(self, gun, by):
        """Lowers a gun with all that is on it."""
        self.settle(f"gun-{gun}", lambda y: y - by)
        for part in {id(p): p for p in (self.guns[gun].part, self.guns[gun].pivot)}.values():
            part.pos = part.pos - [0, by, 0]
            if hasattr(part, "at"):
                part.at = frame(part.pos)

    def grow(self, k):
        """Makes the whole tank `k` times as large, all but the calibre of its guns."""
        for p in self.plates:
            p.points, p.size = p.points * k, p.size * k
        self.extras = [(node, (shape[0] * k, *shape[1:]), *rest) for node, shape, *rest in self.extras]
        for p in self.parts.values():
            p.at[:3, 3] *= k
            p.scale = p.scale * k
        for place in {id(p): p for p in [*(t.ring for t in self.turrets), *(q for g in self.guns for q in (g.part, g.pivot))]}.values():
            place.pos = place.pos * k
            if hasattr(place, "at"):
                place.at = place.at.copy()
                place.at[:3, 3] *= k
        for t in self.turrets:
            t.width *= k
        for g in self.guns:
            if isinstance(g, Small):
                g.mouth = tuple(np.array(g.mouth, float) * k)
                continue
            bore = g.blueprint["caliber"] / 2
            for q in g.blueprint["segments"][0]["segments"]:
                q["l"], q["t0"], q["t1"] = q["l"] * k, (q["t0"] + bore) * k - bore, (q["t1"] + bore) * k - bore
        runs, self.runs, self.tracks = self.runs, [], []
        for *sizes, wheels, slack in runs:
            self.running(*[q * k for q in sizes], [(kind, y * k, z * k, r * k, [(a * k, b * k) for a, b in discs], *roller) for kind, y, z, r, discs, *roller in wheels], slack)

    def optic(self, node, at):
        """A place whose loss blinds the tank."""
        self.parts[f"optic-{len(self.parts)}"] = Piece("f90f373f", at, 1, node)

    def running(self, hull, inner, wide, thick, pitch, wheels, slack=0.1):
        """`wheels`: (kind, y, z, radius, discs, roller), where a disc is (its inner edge from
        the belt's inner edge, its width)."""
        self.runs.append((hull, inner, wide, thick, pitch, wheels, slack))
        for side in "lr":
            track = Track(side, hull, inner, wide, thick, pitch, slack)
            for kind, y, z, radius, discs, *roller in wheels:
                print_ = {"wheelID": kind.ljust(8), "diameter": radius * 2, "width": discs[0][1], "xOffset": 0, "spacingOnAxle": 0, "perAxle": 1}
                wheel = running.Wheel(print_, np.array([track.middle, y, z]), side, inner, bool(roller and roller[0]))
                wheel.kind, wheel.discs = kind, [inner + d[0] for d in discs]
                track.wheels.append(wheel)
            track.close()
            self.tracks.append(track)


# --- wheels -------------------------------------------------------------------

def pierced(low, high, r0, r1, count, hole, at, sides=12, squash=1.0, first=0.0):
    """A disc about X between two radii with round holes that one sees through: `hole` is
    their radius, `at` how far from the hub they are, `squash` how long they are around it."""
    half = TAU / count / 2
    corners = [np.arctan2(r * np.sin(s * half), r * np.cos(s * half) - at) for r in (r0, r1) for s in (-1, 1)]
    angles = np.unique(np.concatenate([np.arange(sides) / sides * TAU, np.mod(corners, TAU)]).round(6))
    inner, outer = [], []
    for a in angles:
        c, s = np.cos(a), np.sin(a)
        inner.append((at + hole * c, hole * squash * s))
        best = 9.0  # How far a ray from the hole's middle runs to the rim of its slice.
        for r, sign in ((r1, 1), (r0, -1)):
            b, k = at * c, at * at - r * r
            root = b * b - k
            if root >= 0:
                for t in (-b + np.sqrt(root), -b - np.sqrt(root)):
                    if t > 1e-6:
                        p = (at + t * c, t * s)
                        if abs(np.arctan2(p[1], p[0])) <= half + 1e-6:
                            best = min(best, t)
        for sign in (-1, 1):
            n = (np.sin(half), -sign * np.cos(half))
            along = n[0] * c + n[1] * s
            if abs(along) > 1e-9 and (t := -(n[0] * at) / along) > 1e-6:
                p = (at + t * c, t * s)
                if r0 - 1e-6 <= np.hypot(*p) <= r1 + 1e-6 and p[0] > 0:
                    best = min(best, t)
        outer.append((at + best * c, best * s))
    tris, n = [], len(angles)
    for k in range(count):
        t = first + k * TAU / count
        c, s = np.cos(t), np.sin(t)
        spin = lambda p, x: (x, p[0] * c - p[1] * s, p[0] * s + p[1] * c)  # noqa: B023, E731
        for i in range(n):
            j = (i + 1) % n
            tris += [[spin(inner[i], high), spin(outer[i], high), spin(outer[j], high)], [spin(inner[i], high), spin(outer[j], high), spin(inner[j], high)]]
            tris += [[spin(inner[i], low), spin(inner[i], high), spin(inner[j], high)], [spin(inner[i], low), spin(inner[j], high), spin(inner[j], low)]]
    return flat(tris)


def holed(count, hole, at, rubber=True, squash=1.0, hub=0.26, bolts=6, first=0.0, flat_hub=False, face_to=0.88):
    """A pressed wheel with holes in its disc; sizes are shares of its radius."""
    def shape(wheel, x, sides, outer):
        r, w = wheel.radius, wheel.width
        rim = r * (face_to if rubber else 0.97)
        if not outer:
            return [(lathe([(x, rim * 0.80), (x, r), (x + w, r), (x + w, rim * 0.80), (x, rim * 0.80)], "x", sides), parts_rubber if rubber else PAINT, "rubber" if rubber else "paint")]
        face = x + w * 0.72
        out = [] if not rubber else [(lathe([(x, rim), (x, r), (x + w * 0.93, r), (x + w, r * 0.98), (x + w, rim)], "x", sides), parts_rubber, "rubber")]
        edge = rim if rubber else r
        band = lathe([*([] if rubber else [(x, edge * 0.90), (x, edge)]), (x + w, edge), (x + w, edge * 0.93), (face, edge * 0.88)], "x", sides)
        disc = pierced(face - 0.02, face, r * hub * 0.9, edge * 0.91, count, r * hole, r * at, 5 if r < 0.2 else 8, squash, first)
        cap = lathe([(face, r * hub), (x + w * 0.98, r * hub * 0.92), (x + w * 1.05, r * hub * 0.55), (x + w * 1.15, 0)], "x", max(8, sides // 2))
        if flat_hub:
            cap = lathe([(face, r * hub), (x + w, r * hub), (x + w, 0)], "x", max(8, sides // 2 + 2))
        back = drum(r * 0.7, x, x + w * 0.2, "x", 8)
        heads = [move(box((x + w * 0.98, -0.010, -0.010), (x + w * 1.06, 0.010, 0.010)), frame((0, r * hub * 0.74 * np.cos(a), r * hub * 0.74 * np.sin(a)))) for a in np.arange(bolts) / max(bolts, 1) * TAU]
        return [*out, (back, HOLE, "metal"), (join(band, disc, cap, *heads), PAINT, "paint")]
    return shape


def dished(rubber=True, bolts=8, hub=0.2, steps=((0.86, 0.95), (0.74, 0.62), (0.40, 0.42)), inner=STEEL):
    """A closed wheel, its face a dish; `steps` are (share of the radius, share of the width)."""
    def shape(wheel, x, sides, outer):
        r, w = wheel.radius, wheel.width
        rim = r * (0.90 if rubber else 1.0)
        if not outer:
            return [(drum(r, x, x + w, "x", sides), parts_rubber if rubber else inner, "rubber" if rubber else "metal" if inner is STEEL else "paint")]
        tyre = [(lathe([(x, rim), (x, r * 0.985), (x + w * 0.12, r), (x + w * 0.88, r), (x + w, r * 0.985), (x + w, rim)], "x", sides), parts_rubber, "rubber")] if rubber else []
        line = [(x, 0), (x, rim), (x + w, rim), *[(x + w * b, r * a) for a, b in steps], (x + w * 0.45, r * hub * 1.1), (x + w * 1.1, r * hub), (x + w * 1.25, r * hub * 0.8), (x + w * 1.25, 0)]
        far, deep = steps[0]
        heads = [move(box((x + w * deep * 0.9, -0.013, -0.013), (x + w * deep + 0.012, 0.013, 0.013)), frame((0, r * far * 0.97 * np.cos(a), r * far * 0.97 * np.sin(a)))) for a in np.arange(bolts) / max(bolts, 1) * TAU]
        nut = drum(r * hub * 0.35, x + w * 1.25, x + w * 1.36, "x", 6)
        return [*tyre, (join(lathe(line, "x", sides), nut, *heads), PAINT, "paint")]
    return shape


def few(shape, most):
    """The same wheel with at most so many sides, for tanks that have a great many wheels."""
    return lambda wheel, x, sides, outer: shape(wheel, x, min(sides, most), outer)


def toothed(count=0, hole=0.0, at=0.0, teeth=None, squash=1.0, colour=PAINT):
    """A sprocket: two toothed rings and a painted face, with holes if there are any."""
    def shape(wheel, x, sides, outer):
        r, w = wheel.radius, wheel.width
        out = running._drive(wheel, x, sides)[:1 if colour is STEEL else 2]
        ring = [(join(*[s for s, _, _ in out]), colour, "metal" if colour is STEEL else "paint")]
        face = x + w * 0.74
        back = drum(r * 0.6, x + w * 0.2, x + w * 0.5, "x", sides)
        if count:
            disc = pierced(face - 0.02, face, r * 0.24, r * 0.80, count, r * hole, r * at, 10, squash)
        else:
            disc = lathe([(face - 0.03, 0), (face - 0.03, r * 0.78), (face, r * 0.78), (face + 0.012, r * 0.62), (face - 0.01, r * 0.44), (face, 0)], "x", sides)
        lip = lathe([(x + w * 0.4, r * 0.8), (x + w * 0.90, r * 0.8), (x + w * 0.90, r * 0.72), (face, r * 0.72)], "x", sides)
        hub = lathe([(face - 0.02, 0), (face - 0.02, r * 0.27), (x + w * 0.95, r * 0.25), (x + w * 1.05, r * 0.15), (x + w * 1.05, 0)], "x", 12)
        heads = [move(box((x + w * 0.86, -0.012, -0.012), (x + w * 0.95, 0.012, 0.012)), frame((0, r * 0.76 * np.cos(a), r * 0.76 * np.sin(a)))) for a in np.arange(12) / 12 * TAU]
        return [*ring, (back, HOLE, "metal"), (join(disc, lip, hub, *heads), PAINT, "paint")]
    return shape


def spoked(count, rubber=False, wide=0.10):
    """An open idler: a rim, spokes and a hub."""
    def shape(wheel, x, sides, outer):
        r, w = wheel.radius, wheel.width
        rim = r * (0.88 if rubber else 1.0)
        out = [(lathe([(x, rim), (x, r), (x + w, r), (x + w, rim)], "x", sides), parts_rubber, "rubber")] if rubber else []
        band = lathe([(x, rim * 0.82), (x, rim), (x + w, rim), (x + w, rim * 0.82), (x, rim * 0.82)], "x", sides)
        bars = running._spokes(r * 0.15, rim * 0.86, x + w * 0.35, x + w * 0.75, r * wide, r * wide * 1.2, count)
        hub = lathe([(x + w * 0.1, 0), (x + w * 0.1, r * 0.22), (x + w * 0.85, r * 0.22), (x + w * 1.05, r * 0.14), (x + w * 1.05, 0)], "x", 12)
        return [*out, (join(band, hub, *bars), PAINT, "paint")]
    return shape


parts_rubber = running.RUBBER


# --- export -------------------------------------------------------------------

def mesh(shape):
    """A shape's corners and faces, as `Design.solid` takes them."""
    points, index = np.unique(shape[0].reshape(-1, 3).round(5), axis=0, return_inverse=True)
    return points, [f for f in index.reshape(-1, 3).tolist() if len(set(f)) == 3]


class HandExport(Export):
    def __init__(self, design):
        self.id, self.tank = design.id, design
        self.paint = Paint(design.id)
        self.tracks = design.tracks
        self.armour = Armour(design)
        hull = design.plates[0].points
        self.zero = np.array([0, design.ground, (hull[:, 2].min() + hull[:, 2].max()) / 2])
        self.left_out, self.coarse = [], {}
        self.shapes = [(p, skin.surface(p)) for p in design.plates]
        self.solid = np.concatenate([s[0] for _, s in self.shapes])
        self.backs = [skin.inside(p, *s, self.solid) for p, s in self.shapes]
        EXTRAS[design.name] = lambda: design.extras


def ids():
    return sorted("-".join(p.stem.split("_")) for p in DESIGNS.glob("t*.py"))


def design(id_):
    if str(DESIGNS) not in sys.path:
        sys.path.append(str(DESIGNS))
    return importlib.import_module(id_.replace("-", "_")).build()


def export(id_):
    start = time.time()
    tank = HandExport(design(id_))
    tank.write_glb()
    tank.write_json()
    regeared(id_)
    left = ", ".join(sorted(set(tank.left_out))) or "-"
    return f"{id_:24} {tank.triangles:6} triangles, step {tank.step}, {tank.said}, {(OUT / f'{id_}.glb').stat().st_size >> 10} KB, {tank.armour.lids} lids, {tank.armour.open:.2%} open, {time.time() - start:.1f} s; left out: {left}"


def main():
    wanted = [i for i in ids() if not sys.argv[1:] or any(a in i for a in sys.argv[1:])]
    if not wanted:
        sys.exit(f"No such tank. There are: {', '.join(ids())}")
    with ProcessPoolExecutor(min(4, len(wanted))) as pool:
        for line in pool.map(export, wanted):
            print(line, flush=True)
    index = OUT / "index.json"  # `export.py` keeps what it finds there of these.
    known = json.loads(index.read_text(encoding="utf-8"))
    index.write_text(json.dumps(sorted({*known, *wanted}), indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
