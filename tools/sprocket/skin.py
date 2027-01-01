"""What is drawn of the plates, guns and markings: triangles with their colours."""

import json
from pathlib import Path

import numpy as np

import parts
from armour import fan
from bake import CANVAS, CAST, DARK as DARK_, HOLE as HOLE_, MACHINED, OWN, PAINT, PLAIN, ROLLED, RUBBER, RUST, STEEL, WOOD
from parts import DARK, HOLE
from rays import around, cast
from shapes import flat, join, lathe

# What the colours of parts.py stand for.
STUFF = {parts.STEEL: STEEL, parts.DARK: DARK_, parts.RUST: RUST, parts.LINK: RUST, parts.WOOD: WOOD, parts.CANVAS: CANVAS, parts.HOLE: HOLE_}


class Soup:
    """Triangles by node and material, in the vehicle's frame. All but tracks and
    glass are of the material `paint`, whose texture knows what they are made of."""

    def __init__(self, paint, ground):
        self.paint, self.ground, self.bits = paint, ground, {}
        self.same = {}  # Nodes that are another's copy: its name and how far away.
        self.hubs = {}  # Where each wheel turns.

    def raw(self, node, material, points, normals, colours, more, made=MACHINED):
        """`more` is what the surface is made of, or its UVs on a track."""
        if len(points):
            colours = np.broadcast_to(colours, points.shape)
            if material == "paint":
                more, made = (np.broadcast_to(v, len(points)) for v in (more, made))
            self.bits.setdefault(node, {}).setdefault(material, []).append((points, normals, colours, more, made))

    def coat(self, node, shape, made=MACHINED):
        """A surface that wears the camouflage."""
        self.raw(node, "paint", *shape, np.ones(3), PAINT, made)

    def model(self, node, model, colour=None):
        """A small part; `colour` is one coat for all that is painted."""
        for (points, normals), own, material in model:
            if material == "glass":
                self.raw(node, "glass", points, normals, np.array(own, float), None)
            elif own is None and colour is None:
                self.coat(node, (points, normals))
            elif own is None:
                self.raw(node, "paint", points, normals, np.array(colour, float), PLAIN)
            else:
                stuff = RUBBER if material == "rubber" else STUFF.get(tuple(own), OWN if material == "paint" else STEEL)
                self.raw(node, "paint", points, normals, np.array(own, float), stuff)

    def count(self):
        return sum(len(b[0]) for node in self.bits.values() for bits in node.values() for b in bits)


def made(plates, tier):
    """Plates smoothed over their edges stand for cast steel, but not on early tanks."""
    return CAST if tier > 4 and not getattr(plates, "polished", False) and plates.smooth >= 20 and len(plates.faces) > 12 and not plates.rivets.get("nodes") else ROLLED


def surface(plates):
    """The outside of some plates, smoothed over edges flatter than their angle."""
    tris, corner, face_of = [], [], []
    for i, face in enumerate(plates.faces):
        for cut in fan(plates.points, face):
            tris.append(plates.points[[face[k] for k in cut]])
            face_of.append(i)
    tris = np.array(tris).reshape(-1, 3, 3)
    area = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(area, axis=1)
    real = size > 1e-9
    tris, area, size, face_of = tris[real], area[real], size[real], np.array(face_of)[real]
    one = area / size[:, None]
    normals = np.repeat(one[:, None], 3, axis=1)
    if plates.smooth > 0:
        keys, index = np.unique(np.round(tris.reshape(-1, 3), 4), axis=0, return_inverse=True)
        index, limit = index.ravel(), np.cos(np.radians(max(plates.smooth, 1)))
        users = [[] for _ in keys]
        for c, k in enumerate(index):
            users[k].append(c // 3)
        for c, k in enumerate(index):
            near = np.array(users[k])
            near = near[one[near] @ one[c // 3] >= limit - 1e-6]
            total = area[near].sum(axis=0)
            normals[c // 3, c % 3] = total / max(np.linalg.norm(total), 1e-12)
    return tris, normals


def openings(tris):
    """Edges that only one triangle has, as (triangle, corner)."""
    _, index = np.unique(np.round(tris.reshape(-1, 3), 4), axis=0, return_inverse=True)
    index = index.reshape(-1, 3)
    seen = {}
    for t, corners in enumerate(index):
        for i in range(3):
            a, b = corners[i], corners[(i + 1) % 3]
            seen.setdefault((min(a, b), max(a, b)), []).append((t, i))
    return [v[0] for v in seen.values() if len(v) == 1]


def inside(plates, tris, normals, solid):
    """The back of plates that can be seen from behind, and the rim between the
    two. `solid` is all that could hide it."""
    rim = openings(tris)
    if not rim:
        return None
    thick = np.clip(np.mean([np.mean(t) for t in plates.thick]) / 1000, 0.004, 0.08)
    flat_ = flat(tris)[1]
    middle = tris.mean(axis=1) - flat_[:, 0] * (thick + 0.004)
    pick = np.linspace(0, len(tris) - 1, min(len(tris), 40)).astype(int)
    way = around(24)
    start, ways = np.repeat(middle[pick], 24, axis=0), np.tile(way, (len(pick), 1))
    away = np.einsum("ij,ij->i", ways, np.repeat(flat_[pick, 0], 24, axis=0)) < -0.1
    if np.isfinite(cast(start[away], ways[away], solid, 12)[0]).mean() > 0.97:
        return None
    # Corners at one place go back together, so the inside has no cracks.
    _, index = np.unique(np.round(tris.reshape(-1, 3), 4), axis=0, return_inverse=True)
    index = index.ravel()
    total = np.zeros((index.max() + 1, 3))
    np.add.at(total, index, np.repeat(flat_[:, 0], 3, axis=0))
    total /= np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-9)
    back = tris - total[index].reshape(-1, 3, 3) * thick
    edge = []
    for t, i in rim:
        a, b, c, d = tris[t, i], tris[t, (i + 1) % 3], back[t, (i + 1) % 3], back[t, i]
        edge += [[a, d, c], [a, c, b]]
    return join(flat(back[:, ::-1]), flat(edge))


def simple(plates, sides=14):
    """A rough hull for a bolt or bracket of too many faces."""
    from scipy.spatial import ConvexHull, QhullError

    points = plates.points[sorted({i for f in plates.faces for i in f})]
    far = np.unique(((points - points.mean(axis=0)) @ around(sides).T).argmax(axis=0))
    try:
        hull = ConvexHull(points[far])
    except (QhullError, ValueError):
        return None
    tris = points[far][hull.simplices]
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    wrong = np.einsum("ij,ij->i", n, tris.mean(axis=1) - points[far].mean(axis=0)) < 0
    tris[wrong] = tris[wrong][:, ::-1]
    return flat(tris)


def merged(tris, cell):
    """Corners and faces, with the corners of one cell of a grid drawn together."""
    corners = tris.reshape(-1, 3)
    _, index = np.unique(np.round(corners / cell).astype(int), axis=0, return_inverse=True)
    index = index.ravel()
    middle = np.stack([np.bincount(index, corners[:, k]) for k in range(3)], axis=1) / np.bincount(index)[:, None]
    three = np.unique(index.reshape(-1, 3), axis=0)
    return middle, three[(three[:, 0] != three[:, 1]) & (three[:, 1] != three[:, 2]) & (three[:, 2] != three[:, 0])]


def coarse(shape, most):
    """The same shape with its least important edges closed until few triangles are left."""
    import heapq

    cell = 1e-4
    points, faces = merged(shape[0], cell)
    while len(faces) > 1600:
        cell = max(cell * 1.3, 0.002)
        points, faces = merged(shape[0], cell)
    points, faces = points.copy(), [tuple(f) for f in faces.tolist()]
    around_ = [set() for _ in points]  # The faces at a corner.
    harm = np.zeros((len(points), 4, 4))
    edges = {}
    for n, f in enumerate(faces):
        a, b, c = points[list(f)]
        plane = np.cross(b - a, c - a)
        size = np.linalg.norm(plane)
        plane = np.append(plane, -plane @ a) / max(size, 1e-12)
        for k in range(3):
            around_[f[k]].add(n)
            harm[f[k]] += np.outer(plane, plane) * size
            edges.setdefault(tuple(sorted((f[k], f[k - 1]))), []).append(plane[:3])
    for (a, b), sides in edges.items():
        if len(sides) == 1:  # An open edge keeps its line.
            wall = np.cross(points[b] - points[a], sides[0])
            size = np.linalg.norm(wall)
            wall = np.append(wall, -wall @ points[a]) / max(size, 1e-12)
            harm[a] += np.outer(wall, wall) * size**2 * 4
            harm[b] += np.outer(wall, wall) * size**2 * 4
    age = [0] * len(points)
    heap = []

    def offer(a, b):
        both = harm[a] + harm[b]
        spots = np.ones((3, 4))
        spots[:, :3] = points[a], points[b], (points[a] + points[b]) / 2
        cost = np.einsum("ij,jk,ik->i", spots, both, spots)
        best = int(cost.argmin())
        near = 1e-7 * float(np.sum((points[a] - points[b]) ** 2))
        heapq.heappush(heap, (float(cost[best]) + near, a, b, age[a], age[b], spots[best, :3].tolist()))

    def turns(corner, other, spot):
        for n in around_[corner]:
            f = faces[n]
            if other in f:
                continue
            old = points[list(f)]
            new = np.array([spot if v == corner else points[v] for v in f])
            before, after = (np.cross(x[1] - x[0], x[2] - x[0]) for x in (old, new))
            if before @ after < 0.2 * np.linalg.norm(before) * np.linalg.norm(after):
                return True
        return False

    for a, b in edges:
        offer(a, b)
    left = len(faces)
    while left > most and heap:
        _, a, b, age_a, age_b, spot = heapq.heappop(heap)
        if age[a] != age_a or age[b] != age_b or turns(a, b, spot) or turns(b, a, spot):
            continue
        for n in list(around_[b]):
            f = faces[n]
            if a in f:
                for v in f:
                    around_[v].discard(n)
                left -= 1
            else:
                faces[n] = tuple(a if v == b else v for v in f)
                around_[a].add(n)
        around_[b] = set()
        points[a], harm[a] = spot, harm[a] + harm[b]
        age[a], age[b] = age[a] + 1, -1
        for v in {v for n in around_[a] for v in faces[n]} - {a}:
            offer(a, v)
    tris = points[[faces[n] for n in sorted(set().union(*around_))]]
    flats = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(flats, axis=1)
    tris, flats = tris[size > 1e-9], flats[size > 1e-9]
    keys, index = np.unique(np.round(tris.reshape(-1, 3), 5), axis=0, return_inverse=True)
    index = index.ravel()
    total = np.stack([np.bincount(index, np.repeat(flats[:, k], 3)) for k in range(3)], axis=1)
    total /= np.maximum(np.linalg.norm(total, axis=1), 1e-12)[:, None]
    one = flats / np.linalg.norm(flats, axis=1)[:, None]
    soft, hard = total[index].reshape(-1, 3, 3), np.repeat(one[:, None], 3, axis=1)
    return tris, np.where((soft * hard).sum(axis=2)[..., None] > 0.75, soft, hard)


# For a square face, the corners that a rivet's place is given by.
CORNERS = {0: (0, 1, 2), 1: (0, 1, 2), -2: (1, 2, 3), 2: (2, 3, 0), -1: (0, 1, 3)}


def rivets(plates):
    """The heads of the rivets, which the blueprint keeps as chains on each face."""
    nodes, points, out, size = plates.rivets.get("nodes", ()), [], [], []
    for node in nodes:
        face = plates.faces[node["face"]][:: -1 if plates.mirrored else 1]
        corners = plates.points[[face[i % len(face)] for i in CORNERS[node["faceOffset"]]]]
        n = np.cross(corners[1] - corners[0], corners[2] - corners[0]) * (-1 if plates.mirrored else 1)
        points.append(np.array([node["u"], node["v"], node["w"]]) @ corners)
        out.append(n / max(np.linalg.norm(n), 1e-12))
    heads = []
    for i, node in enumerate(nodes):
        profile, to = plates.rivets["profiles"][node["profile"]], node["next"]
        joined = 0 <= to < len(nodes) and to != i and nodes[to]["face"] == node["face"]
        count = max(1, round(np.linalg.norm(points[to] - points[i]) / profile["spacing"])) if joined else 1
        half, n = profile["diameter"] * 0.42, out[i]
        x = np.cross(n, (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0))
        x *= half / np.linalg.norm(x)
        y = np.cross(n, x)
        for k in range(count):
            p = points[i] + (points[to] - points[i]) * k / count if k else points[i]
            ring = [p + x, p + y, p - x, p - y]
            heads += [[ring[j], ring[(j + 1) % 4], p + n * profile["height"] * 0.7] for j in range(4)]
    return flat(heads) if heads else None


# Guns

BRAKES = {"5ad7ad81": (0.096, 0.329, 2), "f8c8cca2": (0.088, 0.25, 2), "976837fc": (0.062, 0.26, 3), "2f4e2928": (0.067, 0.259, 4),
          "d42ff655": (0.092, 0.221, 2), "60c8fa7d": (0.098, 0.239, 2)}


def barrel(gun):
    """The barrel as (shape, colour, material) and its length, along +Z from the
    place of the cannon."""
    calibre = gun.blueprint["caliber"] / 1000
    line, far, bore = [], 0.0, calibre / 2
    for section in gun.blueprint["segments"]:
        for piece in section["segments"]:
            line += [(far, bore + piece["t0"] / 1000), (far + piece["l"] / 1000, bore + piece["t1"] / 1000)]
            far += piece["l"] / 1000
    length = far
    brake = BRAKES.get((gun.blueprint.get("muzzle") or "")[:8])
    if brake:
        size = calibre / 0.1
        wide, long, rings = brake[0] * size, brake[1] * size, brake[2]
        far += long
        root = max(line[-1][1], bore * 1.25)
        step = long / rings
        for i in range(rings):
            z = length + i * step
            line += [(z, root), (z + step * 0.35, root), (z + step * 0.45, wide), (z + step * 0.95, wide), (z + step, root)]
    small = gun.blueprint["caliber"] <= 20
    kept = [line[0]]
    for p in line[1:]:
        if np.linalg.norm(np.subtract(p, kept[-1])) > 1e-4:
            kept.append(p)
    tip = kept[-1][1]
    outline = [(0, 0), *kept, (far, bore), (far - min(0.12, calibre), bore), (far - min(0.12, calibre), 0)]
    assert tip >= bore
    tube = lathe(outline[:-2], "z", 8 if small else 16)
    hole = lathe(outline[-3:], "z", 8 if small else 12)
    return [(tube, DARK if small else None, "metal" if small else "paint"), (hole, HOLE, "metal")], far


# Markings

WHITE, RED, BLUE, BLACK, YELLOW, LEAF = (0.80, 0.80, 0.76), (0.58, 0.07, 0.06), (0.05, 0.10, 0.36), (0.04, 0.04, 0.04), (0.80, 0.62, 0.08), (0.05, 0.30, 0.12)


def disc(colour, low, high, first=0.0, last=360.0):
    """A slice of a ring as small four-cornered pieces, radii as a share of half
    the marking's size."""
    pieces = []
    turns = np.radians(np.linspace(first, last, max(2, round((last - first) / 24)) + 1))
    for r0, r1 in zip(np.linspace(low, high, 3), np.linspace(low, high, 3)[1:]):
        for a, b in zip(turns, turns[1:]):
            pieces.append([(r * np.cos(t), r * np.sin(t)) for r, t in ((r0, a), (r1, a), (r1, b), (r0, b))])
    return colour, pieces


def bar(colour, x0, y0, x1, y1):
    return colour, [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]


def cross(colour, arm, half):
    return [bar(colour, -arm, -half, arm, half), bar(colour, -half, half, half, arm), bar(colour, -half, -arm, half, -half)]


def fine(marks, count=4):
    """The same pieces cut smaller, to lie close on a curved plate."""
    colour, pieces = marks
    steps = [i / count for i in range(count + 1)]
    out = []
    for a, b, c, d in np.array(pieces, float):
        spot = lambda u, v: (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v  # noqa: E731, B023
        out += [[spot(u0, v0), spot(u1, v0), spot(u1, v1), spot(u0, v1)] for u0, u1 in zip(steps, steps[1:]) for v0, v1 in zip(steps, steps[1:])]
    return colour, out


def star(colour, size, middle=0.0):
    """Five points: a kite from the middle to each."""
    at = lambda r, a: (middle + r * np.sin(np.radians(a)), r * np.cos(np.radians(a)))  # noqa: E731
    return fine((colour, [[(middle, 0.0), at(size * 0.382, a - 36), at(size, a), at(size * 0.382, a + 36)] for a in range(0, 360, 72)]))


def crescent(colour, x, size):
    turns = np.radians(np.linspace(40, 320, 13))
    outer = [(x + size * np.cos(t), size * np.sin(t)) for t in turns]
    # The inner edge is a smaller circle that meets the horns.
    middle, small = 0.25 * size, 0.0
    small = np.hypot(size * np.cos(turns[0]) - middle, size * np.sin(turns[0]))
    first = np.arctan2(size * np.sin(turns[0]), size * np.cos(turns[0]) - middle)
    inner = [(x + middle + small * np.cos(t), small * np.sin(t)) for t in np.linspace(first, 2 * np.pi - first, 13)]
    return colour, [[a, b, d, c] for a, b, c, d in zip(outer, outer[1:], inner, inner[1:])]


def chequers():
    """The Polish air force's mark: each square with a border of the other colour."""
    out = []
    for x, y, one, two in ((-1, 0, WHITE, RED), (0, 0, RED, WHITE), (-1, -1, RED, WHITE), (0, -1, WHITE, RED)):
        a, b = (x + 0.16 if x else 0.0), (y + 0.16 if y else 0.0)
        out += [fine(bar(two, x, y, x + 1, y + 1), 5), fine(bar(one, a, b, a + 0.84, b + 0.84), 5)]
    return out


def written(name):
    """White letters, brushed on: from `lettering.json`, rows of runs as shares of the width."""
    rows = json.loads(Path(__file__).with_name("lettering.json").read_text(encoding="utf-8"))[name]
    return [(WHITE, [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)] for x0, y0, x1, y1 in rows])]


# Letters for stencils, five squares wide and seven high, each row a number of five bits.
LETTERS = {"0": "EHJLPHE", "1": "4C4444E", "2": "EH1248V", "3": "EH161HE", "4": "26AIV22", "5": "VGU11HE", "6": "68GUHHE", "7": "V124888", "8": "EHHEHHE", "9": "EHHF12C",
           "B": "UHHUHHU", "C": "EHGGGHE", "D": "UHHHHHU", "E": "VGGUGGV", "K": "HIKOKIH", "L": "GGGGGGV", "N": "HHPLJHH", "O": "EHHHHHE", "R": "UHHUKIH", "S": "FGGE11U", "T": "V444444", "V": "HHHHHA4", "W": "HHHLLRH", " ": "0000000"}


def stencil(text, colour=WHITE):
    """A line of block letters over the whole width of the marking."""
    wide, out = len(text) * 6 - 1, []
    for i, letter in enumerate(text):
        for row, bits in enumerate(LETTERS[letter]):
            bits, start = f"{int(bits, 32):05b}0", None
            for x, bit in enumerate(bits):
                if bit == "1" and start is None:
                    start = x
                elif bit == "0" and start is not None:
                    a, b, y = (i * 6 + start) / wide * 2 - 1, (i * 6 + x) / wide * 2 - 1, 1 - row / 3.5
                    out.append([(a, y - 1 / 3.5), (b, y - 1 / 3.5), (b, y), (a, y)])
                    start = None
    return [(colour, out)]


def union():
    """The Union Jack, its red diagonals in the middle of the white ones."""
    def slant(colour, half):
        out = []
        for s in (-1, 1):
            n = half * np.array([1, -s]) / np.sqrt(2)
            out.append([tuple(np.clip(np.array(p) + q, -1, 1)) for p, q in (((-1, -s), n), ((1, s), n), ((1, s), -n), ((-1, -s), -n))])
        return colour, out
    cross_ = lambda colour, a, b: (colour, [*bar(colour, -1, -b, 1, b)[1], *bar(colour, -a, -1, a, 1)[1]])  # noqa: E731
    return [bar(BLUE, -1, -1, 1, 1), slant(WHITE, 0.17), slant(RED, 0.06), cross_(WHITE, 0.20, 0.33), cross_(RED, 0.115, 0.19)]


def crowns():
    """Sweden's three crowns, yellow in a blue disc with a yellow rim."""
    out = []
    for x, y in ((-0.36, 0.22), (0.36, 0.22), (0.0, -0.40)):
        out.append([(x - 0.24, y - 0.16), (x + 0.24, y - 0.16), (x + 0.26, y), (x - 0.26, y)])
        out += [[(x + k - 0.09, y - 0.02), (x + k + 0.09, y - 0.02), (x + k * 1.12 + 0.01, y + 0.22), (x + k * 1.12 - 0.01, y + 0.22)] for k in (-0.18, 0, 0.18)]
    return [disc(YELLOW, 0.0, 1.0), disc(BLUE, 0.0, 0.88), (YELLOW, out)]


MARKINGS = {
    "union": union(), "crowns": crowns(),
    "sweden": [bar(BLUE, -1, -1, 1, 1), bar(YELLOW, -1, -0.2, 1, 0.2), bar(YELLOW, -0.375, -1, -0.125, 1)],
    "france": [bar(BLUE, -1, -1, -0.33, 1), bar(WHITE, -0.33, -1, 0.33, 1), bar(RED, 0.33, -1, 1, 1)],
    "lorraine": [(WHITE, [*bar(WHITE, -0.11, -1, 0.11, 1)[1], *bar(WHITE, -0.42, 0.42, 0.42, 0.62)[1], *bar(WHITE, -0.66, 0.0, 0.66, 0.20)[1]])],
    "spain": [bar(RED, -1, -1, 1, 1), bar(YELLOW, -1, -0.5, 1, 0.5)],
    "belgium": [bar(BLACK, -1, -1, -0.33, 1), bar(YELLOW, -0.33, -1, 0.33, 1), bar(RED, 0.33, -1, 1, 1)],
    "no-59502": stencil("59502"), "no-018": stencil("018"), "no-9601135": stencil("9601135"),
    "yugoslavia": [bar(BLUE, -1, 0.33, 1, 1), bar(WHITE, -1, -0.33, 1, 0.33), bar(RED, -1, -1, 1, -0.33), star(YELLOW, 0.62), star(RED, 0.46)],
    "partisan": [star(YELLOW, 1.0), star(RED, 0.80)],
    "flash": [bar(RED, -1, -1, -0.33, 1), bar(WHITE, -0.33, -1, 0.33, 1), bar(RED, 0.33, -1, 1, 1)],
    "squadron": [disc(YELLOW, 0.72, 1.0)],
    "vercors": stencil("VERCORS"), "cotswold": stencil("COTSWOLD"), "no-1204": stencil("1204"), "no-352": stencil("T352 417"), "no-083": stencil("083", YELLOW), "no-47": stencil("47 209"),
    "szachownica": chequers(),
    "swiss": [fine(bar(RED, -0.9, -0.9, 0.9, 0.9)), *[fine(b) for b in cross(WHITE, 0.6, 0.18)]],
    "regno": [fine(bar(LEAF, -1, -0.7, -0.33, 0.7), 2), fine(bar(WHITE, -0.33, -0.7, 0.33, 0.7), 2), fine(bar(RED, 0.33, -0.7, 1, 0.7), 2), bar(RED, -0.2, -0.32, 0.2, 0.28), *cross(WHITE, 0.17, 0.05), bar(YELLOW, -0.18, 0.32, 0.18, 0.46)],
    "platoon": [bar(RED, -1, -0.8, 1, 0.55), bar(WHITE, -0.13, -0.8, 0.13, 0.55), bar(WHITE, -0.1, 0.68, 0.1, 0.95)],
    "targa": [bar(WHITE, -1, -0.25, 1, 0.25), bar(RED, -0.95, -0.2, -0.45, 0.2), *[bar(BLACK, x, -0.15, x + 0.10, 0.15) for x in (-0.3, -0.1, 0.1, 0.3, 0.5, 0.7)]],
    "usque": written("usque"),
    "wlasnosc": written("wlasnosc"),
    "czech_round": [disc(WHITE, 0, 1, 30, 150), disc(BLUE, 0, 1, 150, 270), disc(RED, 0, 1, 270, 390)],
    "Romania": [disc(BLUE, 0, 0.36), disc(YELLOW, 0.36, 0.70), disc(RED, 0.70, 1.0)],
    "Iran": [disc(RED, 0, 0.36), disc(WHITE, 0.36, 0.70), disc(LEAF, 0.70, 1.0)],
    "Lithuania": [bar(WHITE, -0.12, -0.9, 0.12, 0.9), bar(WHITE, -0.7, 0.25, -0.12, 0.5), bar(WHITE, 0.12, 0.25, 0.7, 0.5), bar(WHITE, -0.7, -0.4, -0.12, -0.15), bar(WHITE, 0.12, -0.4, 0.7, -0.15)],
    "cec1dea9": cross(WHITE, 0.95, 0.30) + cross(BLACK, 0.95, 0.15),
    "8e701e78": [bar(BLUE, -0.9, -0.9, -0.3, 0.9), bar(YELLOW, -0.3, -0.9, 0.3, 0.9), bar(RED, 0.3, -0.9, 0.9, 0.9)],
    "Roundel_of_Turkey": [disc(WHITE, 0, 0.72), disc(RED, 0.72, 1.0), disc(RED, 0, 0.38)],
    "Ottoman_Empire": [bar(RED, -0.95, -0.62, 0.95, 0.62), crescent(WHITE, -0.15, 0.40), star(WHITE, 0.22, 0.42)],
    "cc982c8f": [disc(BLUE, 0, 0.36), disc(WHITE, 0.36, 0.70), disc(RED, 0.70, 1.0)],
    "66f3174c": [star(WHITE, 0.95)],
    "redstar": [star(RED, 0.95)],
    "brazil": [star(LEAF, 0.95), star(YELLOW, 0.66), disc(BLUE, 0, 0.27)],
    "img/black.png": [bar(BLACK, -1, -1, 1, 1)],  # Vision slits.
    "44248c69": [bar(RED, -0.9, -0.9, 0.9, 0.9)] + cross(WHITE, 0.62, 0.2),
}


def marking(soup, tank, part, solid, node):
    """Lays a marking on whatever its projector looks at. Returns its name, or
    None when it is one we leave out."""
    address = tank.print_of(part, "decalBlueprintVuid")["imageURL"]
    name = next((k for k in MARKINGS if k in address), None)
    if not name:
        return None
    half, deep = part.scale[:2] / 2, max(part.scale[2], 0.1)
    # It is thrown along Z; whichever way meets armour from outside is right.
    best = None
    for way in (1, -1):
        z = part.at[:3, 2] * way
        far, which = cast((part.pos - z * (deep + 0.3))[None], z[None], solid, 2 * deep + 0.6)
        if which[0] >= 0:
            n = np.cross(solid[which[0], 1] - solid[which[0], 0], solid[which[0], 2] - solid[which[0], 0])
            if n @ z < 0 and (best is None or far[0] < best[0]):
                best = (far[0], z, n / np.linalg.norm(n))
    if not best:
        return None
    _, z, out = best
    up = np.array([0, 1, 0]) - out * out[1]
    if abs(out[1]) > 0.9:
        up = np.array([0, 0, 1.0]) - out * out[2]
    up /= np.linalg.norm(up)
    right = np.cross(up, out)  # As read from outside, in this left-handed frame.
    right = -right if np.linalg.det([right, up, out]) > 0 else right
    for layer, (colour, pieces) in enumerate(MARKINGS[name]):
        flat_ = np.array(pieces) * half
        points = part.pos + right * flat_[..., :1] + up * flat_[..., 1:] + out * (deep + 0.3)
        far, which = cast(points.reshape(-1, 3), np.tile(-out, (points.size // 3, 1)), solid, 2 * deep + 0.9)
        good = (which >= 0).reshape(points.shape[:2]).all(axis=1)
        lift = 0.004 + 0.0012 * layer
        points = (points - out * np.where(np.isfinite(far), far - lift, 0).reshape(*points.shape[:2], 1))[good]
        if not len(points):
            continue
        tris = np.concatenate([points[:, [0, 1, 2]], points[:, [0, 2, 3]]])
        area = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        wrong = area @ out < 0
        tris[wrong] = tris[wrong][:, ::-1]
        shape = flat(tris)
        soup.raw(node, "paint", *shape, np.array(colour, float), PLAIN)
    return name
