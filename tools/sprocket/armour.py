"""The armour the simulation shoots at, and which of it is the tank's own body."""

import numpy as np

from parts import CUPOLAS, MODELS, SPACED
from rays import around, cast
from shapes import move

# Smaller plates than this, in metres across, are bolts and brackets.
SMALLEST = 0.35
LID = 1  # The thickness in mm of what closes an open top. It stops nothing.


def fan(points, face):
    """The triangles of a face; a square is cut along its better diagonal."""
    if len(face) == 3:
        return [(0, 1, 2)]
    if len(face) == 4:
        p = points[list(face)]

        def worst(cut):
            n = [np.cross(p[b] - p[a], p[c] - p[a]) for a, b, c in cut]
            size = [np.linalg.norm(m) for m in n]
            return (n[0] @ n[1]) / max(size[0] * size[1], 1e-15) if min(size) > 1e-10 else -1.0

        one, two = ((0, 1, 2), (0, 2, 3)), ((1, 2, 3), (1, 3, 0))
        return one if worst(one) >= worst(two) - 1e-6 else two
    return [(0, i, i + 1) for i in range(1, len(face) - 1)]


def triangles(plates):
    """Corners and thickness of every triangle that has an area."""
    tris, thick = [], []
    for face, t in zip(plates.faces, plates.thick):
        for cut in fan(plates.points, face):
            tris.append(plates.points[[face[i] for i in cut]])
            thick.append(sum(t[i] for i in cut) / 3)
    tris, thick = np.array(tris).reshape(-1, 3, 3), np.array(thick)
    real = np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1) > 1e-8
    return tris[real], thick[real]


def rims(tris):
    """The closed lines round the openings of a mesh, as arrays of points."""
    keys, index = np.unique(np.round(tris.reshape(-1, 3), 3), axis=0, return_inverse=True)
    index = index.reshape(-1, 3)
    edges = {}
    for t in index:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            if a == b:
                continue
            if (b, a) in edges:
                edges[b, a] -= 1
                if not edges[b, a]:
                    del edges[b, a]
            else:
                edges[a, b] = edges.get((a, b), 0) + 1
    after = {}
    for a, b in edges:
        after.setdefault(b, []).append(a)  # Backwards, so that a lid faces out.
    loops = []
    while after:
        start = here = next(iter(after))
        loop = []
        while here in after:
            loop.append(here)
            to = after[here].pop()
            if not after[here]:
                del after[here]
            here = to
            if here in loop:  # A figure of eight: keep the closed part.
                loops.append(keys[loop[loop.index(here):]])
                loop = loop[: loop.index(here)]
        del start
    return [r for r in loops if len(r) > 2]


def cover(loop):
    middle = loop.mean(axis=0)
    return np.stack([np.repeat(middle[None], len(loop), axis=0), loop, np.roll(loop, -1, axis=0)], axis=1)


class Sheet:
    """Some plates that share a node and a layer."""

    def __init__(self, node, layer, tris, thick, base=False):
        self.node, self.layer, self.tris, self.thick, self.base = node, layer, tris, thick, base

    def fills(self):
        """Whether it is a plate rather than a frame of tubes."""
        area = np.linalg.norm(np.cross(self.tris[:, 1] - self.tris[:, 0], self.tris[:, 2] - self.tris[:, 0]), axis=1).sum() / 2
        size = np.sort(np.ptp(self.tris.reshape(-1, 3), axis=0))
        return area > 0.7 * size[1] * size[2]


class Armour:
    def __init__(self, tank):
        self.sheets = []
        for plates in tank.plates:
            if plates.size < SMALLEST or self._brake(tank, plates):
                continue
            tris, thick = triangles(plates)
            body = plates.base and not plates.trick and not plates.node.startswith("gun")
            self.sheets.append(Sheet(plates.node, "main" if body else "spaced", tris, thick, body))
        roof = {}
        for sheet in self.sheets:
            if sheet.layer == "main":
                roof[sheet.node] = max(roof.get(sheet.node, 0), float(np.median(sheet.thick)))
        for part in tank.parts.values():
            if part.guid in SPACED or part.guid in CUPOLAS:
                shapes = [move(s, part.at, part.scale) for s, _, material in MODELS[part.guid]() if material == "paint"]
                node, main = tank.node(part), part.guid in CUPOLAS
                tris = shapes[0][0]
                thick = np.full(len(tris), roof.get(node, 20) if main else SPACED[part.guid])
                self.sheets.append(Sheet(node, "main" if main else "spaced", tris, thick))
        self.lids = 0
        self.targets = self._targets(tank)
        self._close()

    def _brake(self, tank, plates):
        """Whether these plates dress the barrel far ahead of its mount."""
        if not plates.node.startswith("gun"):
            return False
        gun = tank.guns[int(plates.node[4:])]
        length = sum(p["l"] for s in gun.blueprint["segments"] for p in s["segments"]) / 1000
        return ((plates.points - gun.part.pos) @ gun.part.at[:3, 2]).min() > length * 0.6

    def of(self, layer):
        found = [s.tris for s in self.sheets if s.layer == layer]
        return np.concatenate(found) if found else np.zeros((0, 3, 3))

    def _targets(self, tank):
        """Points inside the hull and each turret that no ray may reach freely."""
        out = []
        for sheet in self.sheets:
            if sheet.base and (sheet.node != "hull" or sheet is self.sheets[0]):
                low, high = sheet.tris.min(axis=(0, 1)), sheet.tris.max(axis=(0, 1))
                if max(high - low) < 0.7 and out:
                    continue
                for share in (0.3, 0.5, 0.7) if sheet.node == "hull" else (0.5,):
                    out.append([(low[0] + high[0]) / 2, low[1] + (high[1] - low[1]) * 0.4, low[2] + (high[2] - low[2]) * share])
        return np.array(out)

    def _holes(self, count=1500):
        """Rays from all around that reach a target without crossing the body."""
        way = around(count)
        main = self.of("main")
        out = np.cross(main[:, 1] - main[:, 0], main[:, 2] - main[:, 0])
        starts, ways = [], []
        for target in self.targets:
            start = target - way * 12
            far, which = cast(start, way, main, 12)
            # The inside of a far wall does not count: the shell is in already.
            open_ = (which < 0) | (np.einsum("ij,ij->i", out[which], way) > 0)
            starts.append(start[open_])
            ways.append(way[open_])
        return np.concatenate(starts), np.concatenate(ways), count * len(self.targets)

    def _close(self):
        """Counts as body what fills its openings, such as a mantlet before the
        hole for the gun, and lays a lid on what stays open."""
        for _ in range(12):
            start, way, _ = self._holes()
            if len(start) < 6:
                break
            best, most = None, max(6, len(start) * 0.08)
            for sheet in self.sheets:
                if sheet.layer == "spaced" and sheet.fills():
                    hits = np.isfinite(cast(start, way, sheet.tris, 12)[0]).sum()
                    if hits > most:
                        best, most = sheet, hits
            if not best:
                break
            best.layer = "main"
        start, way, count = self._holes()
        for sheet in [s for s in self.sheets if s.layer == "main" and s.base]:
            for loop in rims(sheet.tris) if len(start) else ():
                lid = cover(loop)
                lid = lid[np.linalg.norm(np.cross(lid[:, 1] - lid[:, 0], lid[:, 2] - lid[:, 0]), axis=1) > 1e-8]
                which = cast(start, way, lid, 12)[1]
                if (which >= 0).sum() >= 4:
                    out = np.cross(lid[:, 1] - lid[:, 0], lid[:, 2] - lid[:, 0])
                    # Each of its triangles faces the rays it stops; the rest are not needed.
                    against = np.zeros(len(lid))
                    np.add.at(against, which[which >= 0], np.sign(np.einsum("ij,ij->i", out[which], way))[which >= 0])
                    lid[against > 0] = lid[against > 0][:, ::-1]
                    lid = lid[np.isin(np.arange(len(lid)), which)]
                    self.sheets.append(Sheet(sheet.node, "main", lid, np.full(len(lid), LID)))
                    self.lids += 1
                    start, way, count = self._holes()
        self.open = len(start) / count
