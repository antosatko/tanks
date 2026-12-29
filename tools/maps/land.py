"""The canvas the maps are laid out on: heights, ground, roads, buildings, planting and the
files the game reads (docs/design/formats.md)."""

import json
import math
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates

import vision
from glb import foot

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "maps"
BOXES = json.loads(Path(__file__).with_name("boxes.json").read_text(encoding="utf-8"))
# "rock" stands for any of the boulders, which all fit in one frame; `put` chooses.
ROCKS = [name for name in BOXES if name.startswith("rock-")]
BOXES["rock"] = {
    "kind": "solid", "boxes": BOXES[ROCKS[0]]["boxes"],
    "low": [min(BOXES[r]["low"][i] for r in ROCKS) for i in range(3)], "high": [max(BOXES[r]["high"][i] for r in ROCKS) for i in range(3)],
}
STONE = {"winter": "snow-", "desert": "red-", "mine": "coal-"}  # by a map's look
KINDS = ["grass", "dirt", "road", "cobble", "field", "rock"]


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def curve(points, rounds=2):
    """Rounds the corners of a line; its ends stay."""
    p = np.array(points, float)
    for _ in range(rounds):
        if len(p) < 3:
            break
        a, b = p[:-1], p[1:]
        # Corners are cut at most 14 m from the point, so that long legs stay straight.
        cut = np.minimum(0.25, 14 / np.maximum(np.hypot(*(b - a).T), 1e-9))[:, None]
        p = np.vstack([p[:1], np.stack([a + (b - a) * cut, b - (b - a) * cut], 1).reshape(-1, 2)[1:-1], p[-1:]])
    return [tuple(q) for q in p]


def facing(dx, dz):
    """The yaw that turns a model's front (+Z) towards (dx, dz)."""
    return math.degrees(math.atan2(dx, dz))


def heading(dx, dz):
    """The yaw of a tank (which looks along -Z) driving towards (dx, dz)."""
    return math.degrees(math.atan2(-dx, -dz))


class Land:
    def __init__(self, id, name, about, cell, size=513, water=None, sun=(40, 45), look="summer", seed=1):
        self.id, self.name, self.about = id, name, about
        self.cell, self.size, self.water, self.sun, self.look = cell, size, water, sun, look
        self.half = (size - 1) * cell / 2
        axis = np.arange(size) * cell - self.half
        self.X, self.Z = np.meshgrid(axis, axis)
        self.h = np.zeros((size, size))
        self.kind = np.zeros((size, size), np.uint8)
        self.paved = np.zeros((size, size))  # 1 where roads and pads keep the ground smooth
        self.rng = np.random.default_rng(seed)
        self.objects, self.routes, self.teams, self.solids, self.loose = [], [], [], [], []
        self.places = []  # for playing around vision, planted by `hides`

    # Measuring

    def height(self, x, z):
        v, u = (min(max((q + self.half) / self.cell, 0), self.size - 1.001) for q in (z, x))
        i, j = int(v), int(u)
        v, u = v - i, u - j
        h = self.h
        # Two triangles a cell, as the game draws it.
        if u + v <= 1:
            return float(h[i, j] + (h[i, j + 1] - h[i, j]) * u + (h[i + 1, j] - h[i, j]) * v)
        return float(h[i + 1, j + 1] + (h[i + 1, j] - h[i + 1, j + 1]) * (1 - u) + (h[i, j + 1] - h[i + 1, j + 1]) * (1 - v))

    def air(self, o):
        """How far a thing must sink for all its foot to be in the ground. A tree has a thin stem."""
        c, s = math.cos(math.radians(o["yaw"])), math.sin(math.radians(o["yaw"]))
        if o["model"].startswith(("tree", "spruce", "palm", "pole", "street-lamp")):
            rim = np.array([(0.3 * math.cos(a), 0, 0.3 * math.sin(a)) for a in range(6)])
        else:
            rim = foot(ROOT / "assets/props" / f"{o['model']}.glb") * o["scale"]
        gaps = [y - self.height(o["x"] + x * c + z * s, o["z"] - x * s + z * c) for x, y, z in rim]
        return max(0.0, self.height(o["x"], o["z"]) + max(gaps) + 0.02)

    def ground(self, x, z):
        i, j = (int(np.clip(round((v + self.half) / self.cell), 0, self.size - 1)) for v in (z, x))
        return KINDS[self.kind[i, j]]

    def along(self, points, reach=None):
        """For every grid point: its distance to a polyline, and how far along it that is.
        Points further away than `reach` are only told to be far."""
        far, where, run = np.full(self.h.shape, 1e18), np.zeros(self.h.shape), 0.0
        for (ax, az), (bx, bz) in zip(points, points[1:]):
            dx, dz = bx - ax, bz - az
            length = math.hypot(dx, dz)
            here = self.window((ax + bx) / 2, (az + bz) / 2, reach + length / 2) if reach else (slice(None), slice(None))
            x, z = self.X[here] - ax, self.Z[here] - az
            t = np.clip((x * dx + z * dz) / length**2, 0, 1)
            d = (x - t * dx) ** 2 + (z - t * dz) ** 2
            near = d < far[here]
            far[here] = np.where(near, d, far[here])
            where[here] = np.where(near, run + t * length, where[here])
            run += length
        return np.sqrt(far), where, run

    def inside(self, points):
        """Signed distance to a polygon, negative inside."""
        d, _, _ = self.along(list(points) + [points[0]])
        odd = np.zeros(self.h.shape, bool)
        for (ax, az), (bx, bz) in zip(points, list(points[1:]) + [points[0]]):
            if az != bz:
                odd ^= ((az > self.Z) != (bz > self.Z)) & (self.X < (bx - ax) * (self.Z - az) / (bz - az) + ax)
        return np.where(odd, -d, d)

    # Shaping

    def hill(self, x, z, rx, rz, height, yaw=0, flat=0.0):
        """A round hill (or hollow); `flat` is the share of its radius that is level top."""
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        a, b = (self.X - x) * c - (self.Z - z) * s, (self.X - x) * s + (self.Z - z) * c
        r = np.hypot(a / rx, b / rz)
        self.h += height * (1 - smooth((r - flat) / (1 - flat)))

    def ridge(self, points, width, height, flat=0.0):
        """A bank along a line, `width` from its crest to its foot."""
        d, _, _ = self.along(curve(points), width)
        self.h += height * (1 - smooth((d / width - flat) / (1 - flat)))

    def balk(self, *points, height=2.4, width=8.5):
        """The bank between two fields: low, but high enough to hide a hull and most of a
        view. Roads laid later cut through it."""
        self.ridge(points, width, height, flat=0.12)

    def level(self, points, height, blend):
        """Levels a polygon to `height`, its edges sloping over `blend` metres outside it."""
        w = 1 - smooth(self.inside(points) / blend)
        self.h = self.h * (1 - w) + height * w

    def roughen(self, amount, scale=14):
        noise = gaussian_filter(self.rng.standard_normal(self.h.shape), scale / self.cell, mode="wrap")
        self.h += noise / noise.std() * amount * (1 - self.paved)

    def paint(self, kind, mask):
        self.kind[mask] = KINDS.index(kind)

    def road(self, points, width, kind="dirt", ease=40, blend=8, cut=0.0, join=0):
        """Lays a road that follows the land, smoothed over `ease` metres; `cut` sinks it.
        With `join` its ends meet the ground as it lies there, over so many metres."""
        points = curve(points)
        d, s, run = self.along(points, width / 2 + blend + 2)
        n = max(int(run / 2), 2)
        steps = np.linspace(0, run, n)
        px, pz = self.trace(points, steps)
        at = [(pz + self.half) / self.cell, (px + self.half) / self.cell]
        profile = map_coordinates(self.h, at, order=1, mode="nearest")
        ends = profile[0], profile[-1]
        profile = gaussian_filter1d(profile, ease / 2 / 2, mode="nearest") - cut
        if join:
            profile += (ends[0] - profile[0]) * (1 - smooth(steps / join)) + (ends[1] - profile[-1]) * (1 - smooth((run - steps) / join))
        w = 1 - smooth((d - width / 2) / blend)
        self.h = self.h * (1 - w) + np.interp(s, steps, profile) * w
        self.paved = np.maximum(self.paved, w)
        self.paint(kind, d < width / 2)

    @staticmethod
    def trace(points, steps):
        p = np.array(points, float)
        run = np.concatenate([[0], np.hypot(*np.diff(p, axis=0).T).cumsum()])
        return np.interp(steps, run, p[:, 0]), np.interp(steps, run, p[:, 1])

    # Things

    def put(self, model, x, z, yaw=0.0, scale=1.0, kind=None, pad=None, sink=0.0):
        """Places a model. Its height is read when the map is written. Buildings get a level
        pad, `pad` metres wider than they are."""
        if model == "rock":
            model = STONE.get(self.look, "") + ROCKS[int(abs(x) * 7.3 + abs(z) * 3.1) % len(ROCKS)]
        entry = BOXES[model]
        self.objects.append({"model": model, "x": x, "z": z, "yaw": yaw, "scale": scale, "kind": kind or entry["kind"], "sink": sink})
        if (kind or entry["kind"]) == "solid":
            for b in entry["boxes"]:
                self.solids.append(self._corners(x, z, yaw, scale, b))
        if pad is not None:
            low, high = np.array(entry["low"]) * scale, np.array(entry["high"]) * scale
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            reach = np.abs(np.stack([low, high])[:, [0, 2]]).max(0)
            here = self.window(x, z, math.hypot(*reach) + pad + 1)
            h, paved = self.h[here], self.paved[here]
            a = (self.X[here] - x) * c - (self.Z[here] - z) * s
            b = (self.X[here] - x) * s + (self.Z[here] - z) * c
            out = np.maximum(np.maximum(low[0] - a, a - high[0]), np.maximum(low[2] - b, b - high[2]))
            mask = out <= 0
            level = h[mask].mean() if mask.any() else self.height(x, z)
            w = (1 - smooth((out - 0.5) / pad)) * (1 - 0.7 * paved * (out > 0.5))
            self.h[here] = h * (1 - w) + level * w
            self.paved[here] = np.maximum(paved, w)

    def window(self, x, z, reach):
        """The part of the grid within `reach` metres of a point."""
        cut = lambda v: slice(max(int((v - reach + self.half) / self.cell), 0), int((v + reach + self.half) / self.cell) + 2)
        return cut(z), cut(x)

    @staticmethod
    def _corners(x, z, yaw, scale, box):
        """Centre, half sizes and turn of a box on the ground."""
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        bx, _, bz = np.array(box["center"]) * scale
        hx, _, hz = np.array(box["half"]) * scale
        return x + bx * c + bz * s, z - bx * s + bz * c, hx, hz, yaw + box["yaw"]

    def gap(self, x, z):
        """The distance from a point to the nearest solid thing."""
        cx, cz, hx, hz, yaw = np.array(self.solids).T
        c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
        a, b = np.abs((x - cx) * c - (z - cz) * s) - hx, np.abs((x - cx) * s + (z - cz) * c) - hz
        return float((np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0)).min())

    def run(self, model, *points, length=None, gates=()):
        """A wall, fence or hedge along a line, stretched to fit whole pieces. `gates` are
        (metres along the line, width) left open."""
        low, high = BOXES[model]["low"], BOXES[model]["high"]
        piece = length or high[0] - low[0]
        for (ax, az), (bx, bz) in zip(points, points[1:]):
            whole = math.hypot(bx - ax, bz - az)
            ux, uz = (bx - ax) / whole, (bz - az) / whole
            spans, at = [], 0.0
            for mid, wide in sorted(gates):
                spans.append((at, mid - wide / 2))
                at = mid + wide / 2
            spans.append((at, whole))
            for s0, s1 in spans:
                n = round((s1 - s0) / piece)
                if n < 1:
                    continue
                for i in range(n):
                    s = s0 + (i + 0.5) * (s1 - s0) / n
                    self.put(model, ax + ux * s, az + uz * s, math.degrees(math.atan2(-uz, ux)), round((s1 - s0) / n / piece, 3))

    def scatter(self, model, x, z, yaw=0.0, scale=1.0, sink=0.0):
        """A boulder or stack whose exact spot does not matter; `settle` finds it one."""
        self.loose.append((model, x, z, yaw, scale, sink))

    def settle(self):
        """Puts the loose things as near as may be to where they were wanted, but clear of
        the routes and with room for a big tank between them and everything else."""
        lines = []
        for route in self.routes:
            p = np.array(route["points"])
            run = np.concatenate([[0], np.hypot(*np.diff(p, axis=0).T).cumsum()])
            lines.append(np.stack(self.trace(p, np.arange(0, run[-1], 1.5)), 1))
        lines = np.vstack(lines)
        rings = [(0, 0)] + [(r * math.cos(a), r * math.sin(a)) for r in np.arange(1.5, 16, 1.5) for a in np.arange(0, 6.2, 0.45)]
        lost = 0
        for model, x, z, yaw, scale, sink in self.loose:
            reach = max(math.hypot(b["half"][0], b["half"][2]) for b in BOXES[model]["boxes"]) * scale
            for dx, dz in rings:
                px, pz = x + dx, z + dz
                if np.hypot(lines[:, 0] - px, lines[:, 1] - pz).min() > reach + 3 and (not self.solids or self.gap(px, pz) > reach + 4.6):
                    self.put(model, px, pz, yaw, scale, sink=sink, pad=None if model == "rock" else 2.5)
                    break
            else:
                lost += 1
        if lost:
            print(f"{self.id}: no room for {lost} loose things")

    def clear(self, x, z, room=2.5):
        """Whether something may be planted here: off the roads, away from houses and spawns."""
        if max(abs(x), abs(z)) > self.half - 4 or self.ground(x, z) in ("road", "cobble", "dirt"):
            return False
        if self.water is not None and self.height(x, z) < self.water + 0.3:
            return False
        for team in self.teams:
            if any(math.hypot(x - s["pos"][0], z - s["pos"][1]) < 9 for s in team["spawns"]):
                return False
        return self.gap(x, z) > room

    def plant(self, models, spots, scale=(0.85, 1.2), room=2.5):
        for x, z in spots:
            if self.clear(x, z, room):
                self.put(models[self.rng.integers(len(models))], x, z, float(self.rng.uniform(0, 360)), round(float(self.rng.uniform(*scale)), 2))

    def wood(self, points, spacing):
        """Spots spread over a polygon, no two much nearer than `spacing`."""
        p = np.array(points, float)
        low, high = p.min(0), p.max(0)
        spots = []
        area = np.prod(high - low)
        for _ in range(int(area / spacing**2 * 6)):
            x, z = self.rng.uniform(low, high)
            if within(points, x, z) and all((x - a) ** 2 + (z - b) ** 2 > spacing**2 for a, b in spots):
                spots.append((x, z))
        return spots

    def hides(self):
        """Plants the bushes of this map's places for playing around vision (vision.py), and
        thins the scattered ones. Comes after everything else that is planted."""
        places = vision.PLACES.exists() and json.loads(vision.PLACES.read_text(encoding="utf-8")).get(self.id) or []
        self.places = places
        self.thin(places)
        for place in places:
            # Medium ones: behind a row of dense ones a gun could fire unseen until one stands beside it.
            spots, way = vision.ahead(place)
            for x, z in spots:
                self.put("bush-medium", x, z, facing(*way), place.get("scale", vision.SCALE))

    def thin(self, places, room=18):
        """Takes away scattered bushes that serve nothing: on slopes, on the lanes, before doors,
        in the view of the places, in clumps, or where one sees no lane from behind them."""
        top = self.h.copy()
        for x, z, hx, hz, yaw in self.solids:
            here = self.window(x, z, math.hypot(hx, hz) + 1)
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            dx, dz = self.X[here] - x, self.Z[here] - z
            top[here] += 5.0 * ((np.abs(dx * c - dz * s) < hx) & (np.abs(dx * s + dz * c) < hz))
        at = lambda grid, p: map_coordinates(grid, [(p[..., 1] + self.half) / self.cell, (p[..., 0] + self.half) / self.cell], order=0, mode="nearest")
        lanes = []
        for route in self.routes:
            p = np.array(route["points"])
            lanes.append(np.stack(self.trace(p, np.arange(0, np.hypot(*np.diff(p, axis=0).T).sum(), 10)), 1))
        lanes = np.vstack(lanes)
        t = np.linspace(0.04, 0.97, 50)[:, None]

        def views(x, z):
            """How many points of the lanes one sees past a bush from right behind it, at most."""
            most = 0
            for a in np.arange(0, math.tau, math.pi / 4):
                way = np.array([math.cos(a), math.sin(a)])
                spot = np.array([x, z]) - way * 7
                to = lanes - spot
                far = np.hypot(*to.T)
                seen = lanes[(far > 70) & (far < 280) & (to @ way > far * 0.94)]
                if len(seen) <= most:
                    continue
                eye, foot = self.height(*spot) + 2.2, at(self.h, seen) + 1.6
                line = spot + (seen - spot)[None] * t[:, :, None]
                most = max(most, int((at(top, line) < eye + (foot - eye) * t).all(0).sum()))
            return most

        def bars(x, z, tree=False):
            """Whether a bush there spoils a place: stands about it or in its view. Trees may stand
            about it, but not in all of its view nor between it and its answer."""
            for q in places:
                (sx, sz), (tx, tz) = q["spot"], q["target"]
                far = math.dist(q["spot"], q["target"])
                along = ((x - sx) * (tx - sx) + (z - sz) * (tz - sz)) / far
                across = abs((x - sx) * (tz - sz) - (z - sz) * (tx - sx)) / far
                # From its answer one must see it.
                ax, az = q["answer"]
                t = min(max(((x - sx) * (ax - sx) + (z - sz) * (az - sz)) / math.dist(q["spot"], q["answer"]) ** 2, 0), 1)
                aside = math.dist((x, z), (sx + (ax - sx) * t, sz + (az - sz) * t))
                if tree:
                    if aside < 5.5 or 0 < along < far and across < 5 + along * 0.16:
                        return True
                    continue
                if math.dist((x, z), q["spot"]) < 30 or aside < 9 or 0 < along < min(far, 75) and across < 6 + along * 0.23:
                    return True
            return False

        loose = [o for o in self.objects if o["model"].startswith("bush-")]
        kept = []
        for o in loose:
            x, z = o["x"], o["z"]
            if self.air(o) > 0.5 or np.hypot(*(lanes - (x, z)).T).min() < 11 or self.gap(x, z) < 5 or bars(x, z):
                continue
            if any(math.dist((x, z), (q["x"], q["z"])) < room for q in kept) or views(x, z) < 4:
                continue
            kept.append(o)
        gone = {id(o) for o in loose} - {id(o) for o in kept}
        self.objects = [o for o in self.objects if id(o) not in gone]
        # Cuttings through the woods, where crowns reach down to a tank.
        low = [o for o in self.objects if min((b["center"][1] - b["half"][1] for b in BOXES[o["model"]].get("crown", [])), default=9) < 2]
        felled = {id(o) for o in low if bars(o["x"], o["z"], tree=True)}
        self.objects = [o for o in self.objects if id(o) not in felled]
        print(f"{self.id}: {len(kept)} of {len(loose)} scattered bushes stay, {len(felled)} of {len(low)} trees cut, {len(places)} places")

    # Teams

    def team(self, base, radius, spot, look, columns=5, gap=(13.0, 12.0)):
        """A base, and 15 spawns in three ranks round `spot`, all looking along `look`."""
        l = math.hypot(*look)
        fx, fz = look[0] / l, look[1] / l
        spawns = []
        for i in range(15):
            side = (i % columns - (columns - 1) / 2) * gap[0]
            back = (i // columns - 1) * gap[1]
            x, z = spot[0] - fz * side - fx * back, spot[1] + fx * side - fz * back
            spawns.append({"pos": [round(x, 1), round(z, 1)], "yaw": round(heading(fx, fz), 1)})
        self.teams.append({"base": {"pos": list(base), "radius": radius}, "spawns": spawns})

    def route(self, name, points, draw=0.0):
        """A way for bots. `draw`: how much they like (or, below 0, avoid) it, about -1 to 1."""
        self.routes.append({"name": name, **({"draw": draw} if draw else {}), "points": [[round(float(x), 1), round(float(z), 1)] for x, z in curve(points)]})

    def write(self):
        OUT.mkdir(parents=True, exist_ok=True)
        objects = []
        for o in self.objects:
            entry = BOXES[o["model"]]
            boxes = entry["boxes"] if o["kind"] != "decor" or "hide" in entry else []
            # Rocks and bushes have roots, houses a pad; what still shows air sinks.
            deep = self.air(o)
            if o["kind"] == "crush":  # but no fence or vine may vanish
                deep = min(deep, 1.2, 0.35 * entry["high"][1] * o["scale"])
            y = self.height(o["x"], o["z"]) - max(o["sink"], deep)
            objects.append({"model": f"props/{o['model']}.glb", "pos": [round(float(o["x"]), 2), round(y, 2), round(float(o["z"]), 2)], "yaw": round(o["yaw"], 1), "scale": o["scale"], "kind": o["kind"], **{key: entry[key] for key in ("hide", "crown") if key in entry}, "boxes": boxes})
        head = {
            "id": self.id, "name": self.name, "about": self.about, "size": self.size, "cell": self.cell, "water": self.water,
            "sun": {"yaw": self.sun[0], "pitch": self.sun[1]}, "look": self.look,
            "ground": {"file": f"{self.id}.ground", "kinds": KINDS}, "teams": self.teams, "routes": self.routes,
            "hides": [{key: place[key] for key in ("kind", "team", "spot", "target")} for place in self.places],
        }
        text = json.dumps(head, ensure_ascii=False, indent=1)[:-2]
        text += ',\n "objects": [\n' + ",\n".join("  " + json.dumps(o) for o in objects) + "\n ]\n}\n"
        (OUT / f"{self.id}.json").write_text(text, encoding="utf-8", newline="\n")
        self.h.astype("<f4").tofile(OUT / f"{self.id}.height")
        self.kind.tofile(OUT / f"{self.id}.ground")
        print(f"{self.id}: {len(objects)} objects, heights {self.h.min():.1f} to {self.h.max():.1f} m")


def within(points, x, z):
    odd = False
    for (ax, az), (bx, bz) in zip(points, list(points[1:]) + [points[0]]):
        if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
            odd = not odd
    return odd


def rect(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
