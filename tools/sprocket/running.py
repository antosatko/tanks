"""The running gear: where each wheel stands, the belt round them, and models of both.

A blueprint keeps the roadwheels and rollers as rows: a start, a count and the
gaps. Checked against the game's own drawings, a row's place is the rear edge of
its last wheel, and the wheels on torsion bars stand a bar's width further ahead
on the left. The belts run 10 cm outside the place of their track.
"""

import numpy as np
from scipy.spatial import ConvexHull

from parts import HOLE, PAINT, STEEL, fender, fender_line
from shapes import TAU, box, drum, flat, join, lathe, move, rod, turned

RUBBER = (0.10, 0.10, 0.10)
TORSION, STAGGER, OUTBOARD, GAP = "6b0a1425", 0.07, 0.1, 0.02
# A bogie of two wheels, at a scale of 1: its length and how far its middle is from its
# rear end, both without the wheels; half the way between its wheels and how far they
# hang below its mount. Measured on the pictures the game keeps of seven tanks.
BOGIES = {"c9314baa": (0.987, 0.405, 0.453, 0.220), "b84298aa": (1.312, 0.553, 0.658, 0.127)}
# A bogie of four small wheels in two pairs, by the room between the ends of the
# ShPTK vz. 34 and its height above the ground: the same, with half the way
# between the pairs and half the way within one.
FOURS = {"a5d242f0": (0.66, 0.171, 0.0855, 0.0516)}
DRIVE = {"d3ba78e2": 0.875, "8b31d0e4": 0.875, "e856f182": 0.875, "470581da": 1.0, "0bc468a8": 0.875}  # Belt's share of the radius.
SPOKED = {"ed05e419": 10, "2567dca8": 6, "24b12a20": 5, "ebbca166": 5}
SHAPED = {}  # Wheels that a design by hand shapes itself: by kind, a function like `_disc`.


class Wheel:
    def __init__(self, print_, centre, side, inner, roller=False, arm=None):
        self.kind, self.radius, self.width = print_["wheelID"][:8], print_["diameter"] / 2, print_["width"]
        self.centre, self.side, self.inner, self.roller, self.arm = centre, side, inner, roller, arm
        self.row = None
        start = inner + print_["xOffset"]
        step = print_["width"] + print_["spacingOnAxle"]
        self.discs = [start + i * step for i in range(print_["perAxle"])]

    @property
    def round(self):
        """The radius the belt runs at."""
        return self.radius * DRIVE.get(self.kind, 1.0)

    def look(self):
        return self.kind, round(self.radius, 3), round(self.width, 3), tuple(round(d - self.inner, 3) for d in self.discs), self.side


class Track:
    def __init__(self, tank, part):
        blueprint, belt = tank.print_of(part, "trackBlueprintVuid"), tank.print_of(part, "beltBlueprintVuid")
        self.side = "l" if part.pos[0] < 0 else "r"
        self.sign = -1 if self.side == "l" else 1
        self.hull = blueprint["separation"] / 2000
        self.inner = self.hull + OUTBOARD
        self.wide, self.thick, self.pitch = belt["x"] / 1000, belt["y"] / 1000, belt["pitch"] / 1000
        self.middle = (self.inner + self.wide / 2) * self.sign
        self.wheels, hidden = [], None if blueprint["rollersEnabled"] else self._roller(part)
        for thing in part.under:
            if thing.id == hidden:
                continue  # The game keeps the rollers that a tank has done without.
            if "wheelBlueprintVuid" in thing:
                self._add(tank.print_of(thing, "wheelBlueprintVuid"), thing.pos)
            elif "sharedWheelBlueprintVuid" in thing:
                old = len(self.wheels)
                self._row(tank, thing, thing.id == self._roller(part) or None)
                for w in self.wheels[old:]:
                    w.row = thing.data.get("wheelMountArray")
        # A belt of no width is a car's: what counts are its road wheels, on tyres.
        self.wheeled = self.wide < 0.05
        if self.wheeled:
            self._tyres(part)
        self.wheels.sort(key=lambda w: (-w.centre[2], w.centre[1]))
        # How much a free upper run is bent, by the pictures the game keeps of its tanks.
        self.slack = 0.1 if any(w.roller for w in self.wheels) else 0.25 + 300 / belt["tension"]
        self.path = self._path()

    def _tyres(self, part):
        """Leaves only the road wheels, each pair on an axle as one broad tyre."""
        row = part.data["trackInstanceInfo"]["roadwheelArrayVuid"]
        self.wheels = [w for w in self.wheels if w.row == row]
        first = self.wheels[0]
        out = first.discs[-1] + first.width
        self.wide = min(0.5, out - first.discs[0])
        self.inner = out - self.wide
        self.middle = (self.inner + self.wide / 2) * self.sign
        for w in self.wheels:
            w.centre = np.array([self.middle, w.centre[1], w.centre[2]])
            # The axles lie straight across, whatever staggers the mounts.
            w.centre[2] -= STAGGER if self.side == "l" else 0
            w.inner, w.kind, w.arm = self.inner, "tyre", None

    def _roller(self, part):
        mount = part.data["trackInstanceInfo"]["rollerArrayVuid"]
        return next(p.id for p in part.under if p.data.get("wheelMountArray") == mount)

    def _add(self, print_, place, roller=False, arm=None):
        self.wheels.append(Wheel(print_, np.array([self.middle, place[1], place[2]]), self.side, self.inner, roller, arm))

    def _row(self, tank, thing, roller):
        row, wheel = tank.print_of(thing, "wheelMountArrayBlueprintVuid"), tank.print_of(thing, "sharedWheelBlueprintVuid")
        mount = tank.print_of(thing, "sharedWheelMountBlueprintVuid")
        torsion = mount["mountID"].startswith(TORSION)
        along = thing.at[:3, 2]
        size, bogie, four = wheel["diameter"], BOGIES.get(mount["mountID"][:8]), FOURS.get(mount["mountID"][:8])
        far = size / 2 + (STAGGER if torsion and self.side == "l" else 0)
        if bogie:
            long, middle, half, drop = [v * mount["scale"] for v in bogie]
            size, far = size + long, far + middle
        elif four:
            size, pair, half, drop = [v * mount["scale"] / 0.6 for v in four]
            far = size / 2
        arm = None
        if not roller:
            hang = next((p for i, p in tank.prints.items() if tank.types[i] == "suspension"), {"armLength": 300})
            arm = hang["armLength"] / 1000 * (1 if mount["rearFacing"] else -1)
        woven = row["spacingMode"] == 1  # Every other wheel stands further out, between its neighbours.
        outer = {**wheel, "xOffset": wheel["xOffset"] + (wheel["width"] + wheel["spacingOnAxle"]) * wheel["perAxle"]}
        for i in range(row["count"]):
            if i:
                far += size * (1 - row["interleaveOverlapFraction"] / 2) if woven else size + row["spacing"] / 1000
                if row["spacingMode"] == 2 and (i + row["groupingOffset"]) % row["perGroup"] == 0:
                    far += row["groupSpacing"] / 1000
            place = thing.pos + along * far
            if four:
                for one in (-pair, pair):
                    for way in (-1, 1):
                        self._add(wheel, place + [0, -drop, one + way * half], False, -way * half * 0.8)
            elif bogie:
                for way in (-1, 1):
                    self._add(wheel, place + [0, -drop, way * half], False, -way * half * 0.8)
            else:
                self._add(outer if woven and i % 2 else wheel, place, bool(roller), arm)

    def _path(self):
        """The belt's inner line as points (z, y), going ahead along the ground.

        Below it is pulled straight round the wheels. Above it lies on the rollers, or
        the road wheels where there are none, and hangs in parabolas between them, all
        bent alike: less that bend, it is a string pulled tight, so a hull too."""
        turn = np.arange(40) / 40 * TAU
        ring = np.stack([np.cos(turn), np.sin(turn)], axis=1)
        points = np.concatenate([w.centre[[2, 1]] + ring * w.round for w in self.wheels])
        rear, front = points[:, 0].argmin(), points[:, 0].argmax()

        def run(start, end, slack):
            """The points from one end to the other, anticlockwise."""
            bend = np.stack([0 * points[:, 0], slack / 2 * points[:, 0] ** 2], axis=1)
            around = ConvexHull(points - bend).vertices.tolist()
            around = around[around.index(start):] + around[:around.index(start)]
            line = points[around[: around.index(end) + 1]]
            for a, b in zip(line, line[1:]):
                count = max(1, round(np.linalg.norm(b - a) / 0.15)) if slack else 1
                for t in np.arange(count) / count:
                    yield a + (b - a) * t - [0, slack / 2 * (b[0] - a[0]) ** 2 * t * (1 - t)]

        return np.array([*run(rear, front, 0.0), *run(front, rear, self.slack)])

    @property
    def ground(self):
        """Rear and front end of the belt's flat on the ground."""
        low = self.path[:, 1].min()
        flat_ = self.path[self.path[:, 1] < low + 0.01, 0]
        return flat_.min(), flat_.max()

    def links(self):
        """Whole links in a metre of the texture, which every tank has of its own."""
        return 8 if self.wheeled else max(3, round(1 / self.pitch))

    def outside(self):
        """The belt's outer line, the way out of it at each point, and the length of
        each step."""
        ahead = np.roll(self.path, -1, axis=0) - self.path
        length = np.linalg.norm(ahead, axis=1)
        out = np.stack([ahead[:, 1], -ahead[:, 0]], axis=1) / length[:, None]
        out = out + np.roll(out, 1, axis=0)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        return self.path + out * self.thick, out, length

    def mudguard(self, part, front, back, drop, rise=0.0):
        """A mudguard that keeps clear of the belt, which runs close under it."""
        line = np.array(fender_line(front, back, drop, rise))
        scale = part.scale * [self.sign, 1, 1]
        world = lambda p, x: (np.array([x, p[1], p[0]]) * scale) @ part.at[:3, :3].T + part.at[:3, 3]  # noqa: E731
        outer, out, _ = self.outside()
        steps = np.arange(8)[:, None, None] / 8
        near = (outer + (np.roll(outer, -1, axis=0) - outer) * steps).reshape(-1, 2)
        ways = (out + (np.roll(out, -1, axis=0) - out) * steps).reshape(-1, 2)

        def away(p):
            """How far from the belt, less than 0 inside, and the nearest place clear of it."""
            place = world(p, 0.25)[[2, 1]]
            i = np.linalg.norm(near - place, axis=1).argmin()
            return (place - near[i]) @ ways[i], near[i] + ways[i] * GAP

        if rise:
            fine = np.concatenate([a + (b - a) * np.arange(3)[:, None] / 3 for a, b in zip(line, line[1:])] + [line[-1:]])
            if any(-0.15 < away(p)[0] < GAP for p in fine):
                line = fine
        for i, p in enumerate(line):
            far, clear = away(p)
            if -0.15 < far < GAP:
                line[i] = ((np.array([world(p, 0.25)[0], clear[1], clear[0]]) - part.at[:3, 3]) @ part.at[:3, :3] / scale)[[2, 1]]
        edge = (abs(world(line[0], 0.5)[0]) - self.inner - self.wide) / part.scale[0]
        return fender(line, drop, 0.5 + (0.02 / part.scale[0] - edge if -0.08 < edge * part.scale[0] < 0.02 else 0))

    def belt(self):
        """The belt as one closed strip: points, normals and UVs per triangle. U is
        in metres along it; V picks the strip of the texture."""
        path, (outer, out, length) = self.path, self.outside()
        # A whole number of links goes round, so that the seam does not show.
        links = self.links()
        far = np.append(0, np.cumsum(length))
        far *= max(1, round(far[-1] * links)) / links / far[-1]
        points, normals, uvs = [], [], []
        x0, x1 = self.inner * self.sign, (self.inner + self.wide) * self.sign
        x0, x1 = min(x0, x1), max(x0, x1)

        def quad(corners, ns, uv):
            for pick in ((0, 1, 2), (0, 2, 3)):
                points.append([corners[i] for i in pick])
                normals.append([ns[i] for i in pick])
                uvs.append([uv[i] for i in pick])

        at = lambda p, x: np.array([x, p[1], p[0]])  # noqa: E731
        for i in range(len(path)):
            j = (i + 1) % len(path)
            u0, u1, n0, n1 = far[i], far[i + 1], at(out[i], 0), at(out[j], 0)
            quad([at(outer[i], x0), at(outer[j], x0), at(outer[j], x1), at(outer[i], x1)], [n0, n1, n1, n0], [(u0, 0.01), (u1, 0.01), (u1, 0.43), (u0, 0.43)])
            quad([at(path[i], x1), at(path[j], x1), at(path[j], x0), at(path[i], x0)], [-n0, -n1, -n1, -n0], [(u0, 0.87), (u1, 0.87), (u1, 0.45), (u0, 0.45)])
            for x, s in ((x0, -1), (x1, 1)):
                side = [at(path[i], x), at(path[j], x), at(outer[j], x), at(outer[i], x)]
                uv = [(u0, 0.895), (u1, 0.895), (u1, 0.935), (u0, 0.935)]
                order = slice(None) if s < 0 else slice(None, None, -1)
                quad(side[order], [np.array([s, 0, 0.0])] * 4, uv[order])
        points, normals, uvs = np.array(points), np.array(normals, float), np.array(uvs)
        face = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
        wrong = np.einsum("ij,ij->i", face, normals.sum(axis=1)) < 0
        for a in (points, normals, uvs):
            a[wrong] = a[wrong][:, ::-1]
        return points, normals, uvs


# Models. A wheel's origin is its hub in the middle of the belt.


def model(wheel, wide, sides):
    """The wheel as a list of (shape, colour, material)."""
    if wheel.kind == "tyre":
        return _tyre(wheel, wide)
    out = []
    for i, x in enumerate(wheel.discs):
        outer = i == len(wheel.discs) - 1
        x -= wheel.inner + wide / 2
        if wheel.kind in SHAPED:
            out += SHAPED[wheel.kind](wheel, x, sides, outer)
        elif wheel.kind in DRIVE:
            out += _drive(wheel, x, sides)
        elif wheel.kind in SPOKED:
            out += _spoked(wheel, x, sides, SPOKED[wheel.kind], outer)
        else:
            out += _disc(wheel, x, sides, outer)
    if len(wheel.discs) > 1:
        low, high = wheel.discs[0] - wheel.inner - wide / 2, wheel.discs[-1] - wheel.inner - wide / 2
        out.append((drum(wheel.radius * 0.2, low, high, "x", 8), PAINT, "paint"))
    if wheel.side == "l":
        out = [(move(s, np.eye(4), (-1, 1, 1)), c, m) for s, c, m in out]
    return out


def _tyre(wheel, wide, sides=22):
    """A lorry's wheel: a broad tyre with cleats, a deep rim and a hub."""
    r, h = wheel.radius, wide / 2
    rim, deep = r * 0.56, r - 0.028
    tyre = lathe([(-h * 0.8, rim), (-h * 0.98, r * 0.72), (-h * 0.96, r * 0.88), (-h * 0.8, deep), (h * 0.8, deep), (h * 0.96, r * 0.88), (h * 0.98, r * 0.72), (h * 0.8, rim)], "x", sides, 50)
    cleats = []
    for k in range(sides):
        a = (k + 0.5) / sides * TAU
        turn = np.eye(4)
        turn[:3, :3] = [[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]
        low, high = ((-h * 0.93, -h * 0.02), (h * 0.02, h * 0.93))[k % 2]
        cleats.append(move(box((low, deep - 0.03, -0.036), (high, r, 0.036)), turn))
    dish = [(h * 0.8, rim), (h * 0.84, rim * 0.96), (h * 0.7, rim * 0.88), (h * 0.35, rim * 0.72), (h * 0.35, rim * 0.5), (h * 0.62, rim * 0.42), (h * 0.8, rim * 0.34), (h * 0.84, 0)]
    turns = np.arange(10) / 10 * TAU
    bolts = [box((h * 0.34, rim * 0.61 * np.cos(a) - 0.014, rim * 0.61 * np.sin(a) - 0.014), (h * 0.42, rim * 0.61 * np.cos(a) + 0.014, rim * 0.61 * np.sin(a) + 0.014)) for a in turns]
    back = lathe([(-h * 0.7, 0), (-h * 0.7, rim * 1.0), (-h * 0.8, rim)], "x", sides)
    out = [(join(tyre, *cleats), RUBBER, "rubber"), (join(lathe(dish, "x", sides), *bolts, back), PAINT, "paint")]
    return [(move(s, np.eye(4), (-1, 1, 1)), c, m) for s, c, m in out] if wheel.side == "l" else out


def _disc(wheel, x, sides, outer):
    r, w = wheel.radius, wheel.width
    rim = r * 0.86
    tyre = lathe([(x, rim), (x, r * 0.985), (x + w * 0.12, r), (x + w * 0.88, r), (x + w, r * 0.985), (x + w, rim)] if outer else [(x, rim), (x, r), (x + w, r), (x + w, rim)], "x", sides)
    if not outer:
        return [(drum(r, x, x + w, "x", sides), RUBBER, "rubber")]  # Hidden but for its edge.
    dish = [(x, 0), (x, rim), (x + w, rim), (x + w * 0.8, rim * 0.86), (x + w * 0.55, rim * 0.5), (x + w * 0.7, rim * 0.34), (x + w * 1.0, rim * 0.26), (x + w * 1.05, 0)]
    turn = np.arange(6) / 6 * TAU
    bolts = [move(box((x + w * 0.62, -0.012, -0.012), (x + w * 0.72, 0.012, 0.012)), _spot(0, rim * 0.42 * np.cos(a), rim * 0.42 * np.sin(a))) for a in turn] if r > 0.2 else []
    return [(tyre, RUBBER, "rubber"), (join(lathe(dish, "x", sides), *bolts), PAINT, "paint")]


def _spot(x, y, z):
    at = np.eye(4)
    at[:3, 3] = x, y, z
    return at


def _spokes(r0, r1, x0, x1, half0, half1, count):
    """Flat bars from the hub to the rim."""
    out = []
    for a in np.arange(count) / count * TAU:
        y, z = np.array([0, np.cos(a), np.sin(a)]), np.array([0, -np.sin(a), np.cos(a)])
        bar = box((x0, r0, -half0), (x1, r1, half0))
        points = bar[0].copy()
        points[..., 2] *= np.where(points[..., 1] > (r0 + r1) / 2, half1 / half0, 1)
        out.append(turned(flat(points), [(1, 0, 0), y, z]))
    return out


def _spoked(wheel, x, sides, count, outer):
    r, w = wheel.radius, wheel.width
    rubber = count < 10
    rim = r * (0.86 if rubber else 0.90)
    out = []
    if rubber:
        out.append((lathe([(x, rim), (x, r), (x + w, r), (x + w, rim)], "x", sides), RUBBER, "rubber"))
        band = [(x, rim * 0.80), (x, rim), (x + w, rim), (x + w, rim * 0.80), (x, rim * 0.80)]
    else:
        band = [(x, rim), (x, r), (x + w, r), (x + w, rim), (x, rim)]
    if not outer:
        return out + [(lathe(band, "x", sides), PAINT, "paint"), *[(s, PAINT, "paint") for s in _spokes(r * 0.15, rim * 0.85, x + w * 0.4, x + w * 0.6, r * 0.05, r * 0.05, 3)]]
    thick = r * (0.11 if rubber else 0.035)
    spokes = _spokes(r * 0.16, rim * (0.83 if rubber else 1.0), x + w * 0.35, x + w * 0.7, thick, thick * (1.5 if rubber else 1), count)
    hub = lathe([(x + w * 0.1, 0), (x + w * 0.1, r * 0.22), (x + w * 0.8, r * 0.22), (x + w * 1.0, r * 0.13), (x + w * 1.0, 0)], "x", max(8, sides // 2))
    return out + [(join(lathe(band, "x", sides), hub, *spokes), PAINT, "paint")]


def _drive(wheel, x, sides):
    """A sprocket: a toothed ring on either side of a drum."""
    r, w = wheel.radius, wheel.width
    root, teeth, out = r * 0.86, max(11, round(TAU * r / 0.17)), []
    for a in (x + w * 0.12, x + w * 0.80):
        ring = [(a, r * 0.60), (a, root), (a + w * 0.08, root), (a + w * 0.08, r * 0.60), (a, r * 0.60)]
        cogs = []
        for t in np.arange(teeth) / teeth * TAU:
            y, z, half = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)]), root * 0.13
            at = lambda x_, p: (x_, *p)  # noqa: E731
            b0, b1, tip = y * root * 0.98 - z * half, y * root * 0.98 + z * half, y * r * 1.02
            a1 = a + w * 0.08
            cogs += [[at(a, b0), at(a, tip), at(a, b1)], [at(a1, b0), at(a1, b1), at(a1, tip)], [at(a, b0), at(a1, b0), at(a1, tip)], [at(a, b0), at(a1, tip), at(a, tip)], [at(a, b1), at(a, tip), at(a1, tip)], [at(a, b1), at(a1, tip), at(a1, b1)]]
        cogs = flat(cogs)
        middle = cogs[0].mean(axis=1) - [a + w * 0.04, 0, 0]
        if np.einsum("ij,ij->", middle, cogs[1][:, 0]) < 0:
            cogs = flat(cogs[0][:, ::-1])
        out.append((join(lathe(ring, "x", sides), cogs), STEEL, "metal"))
    face = [(x + w * 0.2, 0), (x + w * 0.2, r * 0.62), (x + w * 0.78, r * 0.62), (x + w * 0.70, r * 0.42), (x + w * 0.88, r * 0.26), (x + w * 1.0, r * 0.2), (x + w * 1.0, 0)]
    out.append((lathe(face, "x", sides), PAINT, "paint"))
    holes = [move(drum(r * 0.075, x + w * 0.70, x + w * 0.76, "x", 6), _spot(0, r * 0.51 * np.cos(t), r * 0.51 * np.sin(t))) for t in np.arange(8) / 8 * TAU]
    out.append((join(*holes), HOLE, "metal"))
    return out


def mounts(track):
    """What holds the wheels, fixed to the hull: axles, and arms where they swing."""
    out = []
    for wheel in track.wheels:
        x, y, z = wheel.centre
        disc = (wheel.discs[0] + wheel.width * 0.4) * track.sign
        inner = track.hull * 0.96 * track.sign
        size = min(0.05, wheel.radius * 0.3)
        if wheel.arm:
            pivot = np.array([inner, y + abs(wheel.arm) * 0.12, z + wheel.arm])
            knee = (track.hull + 0.05) * track.sign
            out.append(rod((knee, *pivot[1:]), (knee, y, z), size * 1.1, 6))
            out.append(rod(pivot, (knee + 0.03 * track.sign, *pivot[1:]), size * 1.6, 8))
            out.append(rod((knee, y, z), (disc, y, z), size, 6))
        else:
            out.append(rod((inner, y, z), (disc, y, z), size * (1.0 if wheel.roller else 1.4), 7))
    return [(join(*out), PAINT, "paint")]


def spare_links(tank, part):
    """A row of links hung on the armour, lying in the part's x-z plane."""
    count = tank.prints[part.data["blueprintID"]]["count"]
    belt = tank.prints[part.data["beltBlueprintID"]]
    wide, thick, pitch = belt["x"] / 2000, max(belt["y"] / 1000, 0.03), belt["pitch"] / 1000
    out = []
    for i in range(count):
        z = (i - (count - 1) / 2) * pitch
        out += [box((-wide, 0, z - pitch * 0.44), (wide, thick * 0.55, z + pitch * 0.44)), box((-wide * 0.96, 0.0, z - pitch * 0.12), (wide * 0.96, thick * 0.95, z + pitch * 0.12))]
        out.append(box((-wide * 0.12, thick * 0.5, z - pitch * 0.32), (wide * 0.12, thick + 0.045, z + pitch * 0.32), 0.55))
    return [(join(*out), (0.27, 0.23, 0.20), "metal")]


def spare_wheel(tank, part):
    """A wheel carried on the armour, its hub away from it."""
    print_ = tank.prints[part.data["blueprintID"]]
    wheel = Wheel(print_, np.zeros(3), "r", 0.0)
    wheel.discs = [0.0]
    upright = [(0, 0, 1), (0, 1, 0), (-1, 0, 0)]  # Its axle, X, along the part's Z.
    return [(turned(s, upright), c, m) for s, c, m in model(wheel, 0.0, 14)]
