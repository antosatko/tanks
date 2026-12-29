"""Reads a finished map back from its files, as the game does, for the checker and the
drawings: where a tank fits, how steep it is, how long a way takes, what can be seen."""

import json
import math
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

ASSETS = Path(__file__).resolve().parents[2] / "assets"
STEEPEST = math.tan(math.radians(30))
GRIP = {"road": 1.0, "cobble": 0.95, "dirt": 0.88, "grass": 0.78, "field": 0.72, "rock": 0.8}


class World:
    def __init__(self, id, step=1.5):
        self.map = json.loads((ASSETS / "maps" / f"{id}.json").read_text(encoding="utf-8"))
        n, self.cell = self.map["size"], self.map["cell"]
        self.half = (n - 1) * self.cell / 2
        self.heights = np.fromfile(ASSETS / "maps" / f"{id}.height", "<f4").reshape(n, n).astype(float)
        self.kinds = np.fromfile(ASSETS / "maps" / self.map["ground"]["file"], np.uint8).reshape(n, n)
        self.step = step
        self.n = int(2 * self.half / step) + 1
        axis = np.arange(self.n) * step - self.half
        self.X, self.Z = np.meshgrid(axis, axis)
        self.h = self.sample(self.heights, self.X, self.Z)
        self.boxes = self._boxes()
        self.room, self.top = self._solids()
        smoothed = gaussian_filter(self.h, 1.6 / step)
        gz, gx = np.gradient(smoothed, step)
        self.slope = np.hypot(gx, gz)
        water = self.map["water"]
        self.deep = self.h < water - 1.1 if water is not None else np.zeros(self.h.shape, bool)
        self.edge = np.maximum(np.abs(self.X), np.abs(self.Z)) > self.half - 5

    def sample(self, grid, x, z, order=1):
        x, z = np.asarray(x, float), np.asarray(z, float)
        return map_coordinates(grid, [(z + self.half) / self.cell, (x + self.half) / self.cell], order=order, mode="nearest")

    def drawn(self, x, z):
        """The height of the ground as the game draws and drives it: two triangles a cell."""
        h, u, v = self.heights, (np.asarray(x, float) + self.half) / self.cell, (np.asarray(z, float) + self.half) / self.cell
        i, j = (np.clip(np.floor(q).astype(int), 0, len(h) - 2) for q in (v, u))
        u, v = u - j, v - i
        a, b, c, d = h[i, j], h[i, j + 1], h[i + 1, j], h[i + 1, j + 1]
        return np.where(u + v <= 1, a + (b - a) * u + (c - a) * v, d + (c - d) * (1 - u) + (b - d) * (1 - v))

    def at(self, grid, x, z):
        """A value of a grid of this class nearest to points."""
        i, j = (np.clip(np.rint((np.asarray(v, float) + self.half) / self.step).astype(int), 0, self.n - 1) for v in (z, x))
        return grid[i, j]

    def _boxes(self):
        """Every solid box in the world: centre, half sizes, yaw, bottom, top, object index."""
        rows = []
        for index, o in enumerate(self.map["objects"]):
            if o["kind"] != "solid":
                continue
            c, s = math.cos(math.radians(o["yaw"])), math.sin(math.radians(o["yaw"]))
            for b in o["boxes"]:
                (x, y, z), (hx, hy, hz) = np.array(b["center"]) * o["scale"], np.array(b["half"]) * o["scale"]
                rows.append((o["pos"][0] + x * c + z * s, o["pos"][2] - x * s + z * c, hx, hz, o["yaw"] + b["yaw"], o["pos"][1] + y - hy, o["pos"][1] + y + hy, index))
        return np.array(rows).reshape(-1, 8)

    def _solids(self):
        """Per cell the distance to the nearest thing that stops a tank, and the height of
        whatever stops a shell."""
        room, top = np.full(self.h.shape, 12.0), self.h.copy()
        for x, z, hx, hz, yaw, low, high, _ in self.boxes:
            reach = math.hypot(hx, hz) + 12
            i0, i1, j0, j1 = (int(np.clip((v + self.half) / self.step, 0, self.n)) for v in (z - reach, z + reach, x - reach, x + reach))
            cut = slice(i0, i1 + 1), slice(j0, j1 + 1)
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            dx, dz = self.X[cut] - x, self.Z[cut] - z
            a, b = np.abs(dx * c - dz * s) - hx, np.abs(dx * s + dz * c) - hz
            d = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0)
            stops = (low < self.h[cut] + 2.4) & (high > self.h[cut] + 0.35)
            room[cut] = np.where(stops, np.minimum(room[cut], d), room[cut])
            # Thin walls must not slip between cells.
            top[cut] = np.where(d < self.step * 0.6, np.maximum(top[cut], high), top[cut])
        return room, top

    def free(self, radius):
        return (self.room > radius) & ~self.deep & ~self.edge

    # Ways

    def graph(self, free, speed=None, climb=0.0, metres=False):
        """Edges between neighbouring free cells. With `speed` (m/s) they weigh seconds,
        with `metres` their length, else 1. A tank rolls down any slope but climbs none over 30 degrees."""
        index = np.arange(self.n**2).reshape(self.n, self.n)
        grip = np.array([GRIP[k] for k in self.map["ground"]["kinds"]])[self.at_kind()]
        rows, cols, data = [], [], []
        steps = [(0, 1), (1, 0), (1, 1), (1, -1)]
        if speed or metres:
            steps += [(1, 2), (2, 1), (1, -2), (2, -1)]  # else slanting ways look longer
        for di, dj in steps:
            a = slice(0, self.n - di), slice(max(0, -dj), self.n - max(0, dj))
            b = slice(di, self.n), slice(max(0, dj), self.n - max(0, -dj))
            open_ = free[a] & free[b]
            run = math.hypot(di, dj) * self.step
            rise = (self.h[b] - self.h[a]) / run
            for start, end, up in ((a, b, rise), (b, a, -rise)):
                good = open_ & (up < STEEPEST)
                if metres:
                    cost = np.full(good.sum(), run)
                elif speed is None:
                    cost = np.ones(good.sum())
                else:
                    pace = speed * (grip[start] + grip[end])[good] / 2 * np.clip(1 - climb * np.maximum(up[good], 0), 0.15, 1)
                    # Keep a little off the walls, as drivers do.
                    cost = run / pace * (1 + 0.4 * (self.room[start][good] < 3))
                rows.append(index[start][good])
                cols.append(index[end][good])
                data.append(cost)
        return coo_matrix((np.concatenate(data), (np.concatenate(rows), np.concatenate(cols))), (self.n**2,) * 2).tocsr()

    def at_kind(self):
        i, j = (np.clip(np.rint((v + self.half) / self.cell).astype(int), 0, self.map["size"] - 1) for v in (self.Z, self.X))
        return self.kinds[i, j]

    def node(self, x, z, free):
        """The free cell nearest to a point."""
        near = np.where(free, (self.X - x) ** 2 + (self.Z - z) ** 2, 1e18)
        return int(near.argmin())

    @staticmethod
    def times(backwards, node):
        """Seconds from every cell to `node`, on a transposed graph."""
        return dijkstra(backwards, indices=node)

    # Sight

    def visible(self, x, z, eye=2.2, target=1.6, rays=48, reach=900, stride=3.0, only=None):
        """Per point and direction, which distances show a target `target` m above ground.
        `only`: a grid of the cells that count as targets. Returns (distances, seen[point, ray, distance])."""
        x, z = np.atleast_1d(x).astype(float), np.atleast_1d(z).astype(float)
        a = np.arange(rays) * 2 * math.pi / rays
        r = np.arange(1, int(reach / stride) + 1) * stride
        px = x[:, None, None] + np.cos(a)[None, :, None] * r
        pz = z[:, None, None] + np.sin(a)[None, :, None] * r
        inside = (np.abs(px) < self.half - 5) & (np.abs(pz) < self.half - 5)
        if only is not None:
            inside &= self.at(only, px, pz)
        ground, top = self.at(self.h, px, pz), self.at(self.top, px, pz)
        level = self.at(self.h, x, z)[:, None, None] + eye
        block = np.maximum.accumulate((top - level) / r, axis=2)
        before = np.concatenate([np.full(block.shape[:2] + (1,), -9.0), block[:, :, :-1]], 2)
        return r, inside & ((ground + target - level) / r >= before) & (top < ground + target)

    def shot(self, a, b, gun=2.1, target=1.5):
        """Whether a shell from a reaches b, both (x, z), past the real boxes: under roofs,
        through doorways and over sills, which `sees` takes for solid."""
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        t = np.linspace(0, 1, int(d / 0.4) + 2)[1:-1]
        x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        ends = self.sample(self.heights, [a[0], b[0]], [a[1], b[1]])
        y = (ends[0] + gun) * (1 - t) + (ends[1] + target) * t
        if (self.sample(self.heights, x, z) > y).any():
            return False
        mid, reach = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), d / 2
        for bx, bz, hx, hz, yaw, low, high, _ in self.boxes:
            if math.hypot(bx - mid[0], bz - mid[1]) > reach + math.hypot(hx, hz):
                continue
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            dx, dz = x - bx, z - bz
            if ((np.abs(dx * c - dz * s) < hx) & (np.abs(dx * s + dz * c) < hz) & (y > low) & (y < high)).any():
                return False
        return True

    def sees(self, a, b, eye=2.6, target=2.6):
        """Whether a sees b, both (x, z)."""
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        t = np.linspace(0, 1, int(d / 1.0) + 2)[1:-1]
        line = (self.at(self.h, *a) + eye) * (1 - t) + (self.at(self.h, *b) + target) * t
        return bool((self.at(self.top, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) < line).all())


def walk(points, step=2.0):
    """Points every `step` metres along a polyline."""
    p = np.array(points, float)
    run = np.concatenate([[0], np.hypot(*np.diff(p, axis=0).T).cumsum()])
    s = np.linspace(0, run[-1], int(run[-1] / step) + 1)
    return np.interp(s, run, p[:, 0]), np.interp(s, run, p[:, 1]), s
