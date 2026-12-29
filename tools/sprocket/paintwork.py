"""Colours: the tank's paint with its camouflage, dust and wear, all kept in the
vertices, and the one small texture, for the tracks."""

import io
import zlib

import numpy as np
from numba import njit
from PIL import Image

SAND, GREEN, BROWN = (0.66, 0.53, 0.37), (0.31, 0.32, 0.19), (0.31, 0.215, 0.15)
COARSE = 1.6  # The longest edge in metres of a plate in one colour.
DUST = np.array((0.42, 0.35, 0.26))
# By the end of the address of the paint's colour map: the colours, how wide the
# patches are in metres, and how far they are pulled out along a slant, or None
# for bands across the tank.
# The patterns are our own, in the colours the tanks have in the game.
CAMOUFLAGE = {
    "czech_interwar_3_color.png": ((SAND, GREEN, BROWN), 1.15, 1.0),
    "12d10d36-6160-4a40-a117-1822762ae1db": ((SAND, GREEN, BROWN), 0.62, 1.6),
    "12d10d36-6160-4a40-a117-1822762ae5db": ((SAND, BROWN, GREEN), 1.4, None),
    "german.jpg": (((0.55, 0.48, 0.32), (0.32, 0.34, 0.22), (0.36, 0.25, 0.17)), 0.60, 2.2),
    "412fecf9-0c82-48b0-aa03-5d2dd983e0df": (((0.68, 0.68, 0.63), (0.30, 0.34, 0.26), (0.36, 0.30, 0.24)), 0.65, 1.6),
    "mlok2.jpg": (((0.25, 0.27, 0.17), (0.50, 0.48, 0.33), (0.14, 0.14, 0.10)), 0.70, 2.0),
    "a5fd8413-00e1-4c74-bbed-3db3ff9802ad": (((0.29, 0.29, 0.19), (0.11, 0.11, 0.09), (0.55, 0.50, 0.34)), 0.60, 2.2),
    "e6fdb71f-ba79-4e1b-89d0-96a7ed3a0bd0": (((0.36, 0.38, 0.27), (0.18, 0.19, 0.14), (0.48, 0.49, 0.37)), 0.75, 2.0),
    "e82bb927-26a8-4ee5-88bf-8124c44e43ed": (((0.32, 0.34, 0.24), (0.16, 0.17, 0.12), (0.44, 0.42, 0.31)), 0.65, 2.0),
    "5c3f3725-ac59-4d0c-8836-6552e227a5ed": (((0.60, 0.50, 0.35), (0.25, 0.19, 0.13), (0.42, 0.33, 0.22)), 0.95, 2.4),
    "22330b9b-5dce-4a29-9064-f6fd3179836d": (((0.20, 0.23, 0.19), (0.12, 0.14, 0.12), (0.30, 0.32, 0.27)), 0.55, 1.4),
    "01354676-5b79-4964-bb37-61bc479487ca": (((0.42, 0.33, 0.20), (0.17, 0.15, 0.10), (0.29, 0.25, 0.15)), 0.60, 1.6),
    "24a90130-a786-4f06-af68-a06aead47263": (((0.36, 0.27, 0.20), (0.18, 0.26, 0.25), (0.62, 0.47, 0.32)), 0.90, 1.6),
}
# Patterns that take on the tint a tank is given.
TINTED = {"412fecf9-0c82-48b0-aa03-5d2dd983e0df"}
# Tanks the game shows in bare metal wear this.
UNPAINTED = (0.25, 0.28, 0.17)


@njit(cache=True)
def _noise(points, seed):
    out = np.empty(len(points))
    for i in range(len(points)):
        cell, part, total = np.empty(3, np.int64), np.empty(3), 0.0
        for k in range(3):
            value = points[i, k] + 1000.0
            cell[k] = int(np.floor(value))
            share = value - cell[k]
            part[k] = share * share * (3 - 2 * share)
        for corner in range(8):
            h, weight = seed * 2654435761, 1.0
            for k, prime in enumerate((73856093, 19349663, 83492791)):
                step = corner >> k & 1
                h ^= (cell[k] + step) * prime
                weight *= part[k] if step else 1 - part[k]
            h = (h ^ (h >> 13)) * 1274126177 & 0x7FFFFFFF
            total += weight * ((h ^ (h >> 16)) % 65536 / 32767.5 - 1)
        out[i] = total
    return out


def noise(points, seed):
    """Smooth noise about 0, within 1, with features about 1 unit wide."""
    points = np.ascontiguousarray(points, float)
    return _noise(points.reshape(-1, 3), seed).reshape(points.shape[:-1])


class Paint:
    def __init__(self, blueprint, name):
        self.seed = zlib.crc32(name.encode()) % 100000
        self.grime = max(0.0, blueprint["grime"])
        self.wear = 1 - np.clip(blueprint["condition"], 0, 1)
        key = blueprint["colourMapUrl"].replace("\\", "/").split("/")[-1]
        self.camouflage = CAMOUFLAGE.get(key)
        rgb = np.array([blueprint[c] for c in "rgb"]) ** 0.6
        grey = rgb @ (0.3, 0.6, 0.1)
        self.colours = (grey + (rgb - grey) * blueprint["saturation"])[None] if key else np.array([UNPAINTED])
        if key and not self.camouflage and grey > 0.5:
            self.colours *= 0.5 / grey  # Light paints would glare in the sun.
        if self.camouflage:
            self.colours = np.array(self.camouflage[0])
            if key in TINTED:
                self.colours = self.colours * rgb
        self.wheels = self.colours[1 if self.camouflage else 0]

    def fields(self, points):
        """Two values per point: above 0 the first is the second colour, and failing
        that the second is the third."""
        _, wide, pull = self.camouflage
        if pull is None:
            bend = 0.12 * noise(points * 1.5, self.seed)
            along = (points[..., 2] + 0.5 * points[..., 1]) / wide + bend
            return np.stack([np.sin(along * 2 * np.pi) + 0.15, np.full(along.shape, -1.0)], axis=-1)
        slant = np.array([[1, 0, 0], [0, np.cos(0.9), -np.sin(0.9)], [0, np.sin(0.9), np.cos(0.9)]])
        p = points @ slant.T / wide * [1, 1 / pull, 1]
        one = noise(p, self.seed) + 0.35 * noise(p * 2.3, self.seed + 1)
        two = noise(p, self.seed + 2) + 0.35 * noise(p * 2.3, self.seed + 3)
        return np.stack([one - 0.13, two - 0.03], axis=-1)

    def mixed(self, tris):
        """Which triangles the edge of a patch runs through, by a grid of samples."""
        if not self.camouflage:
            return np.zeros(len(tris), bool)
        grid = np.array([(i, j, 6 - i - j) for i in range(7) for j in range(7 - i)]) / 6
        value = self.fields(np.einsum("gc,tck->tgk", grid, tris))
        kind = np.where(value[..., 0] > 0, 1, np.where(value[..., 1] > 0, 2, 0))
        return (kind != kind[:, :1]).any(axis=1)

    def coat(self, tris):
        """The colour of each triangle, which `split` has cut along the patches."""
        if not self.camouflage:
            return np.repeat(self.colours, len(tris), axis=0)
        value = self.fields(tris).mean(axis=1)
        return self.colours[np.where(value[:, 0] > 0, 1, np.where(value[:, 1] > 0, 2, 0))]

    def weather(self, points, normals, colours, ground):
        """Dust from the ground up, darker undersides and a little unevenness."""
        high = points[..., 1] - ground
        patch = noise(points * 2.5, self.seed + 7)
        dust = np.clip(1.15 - high * 0.85 + patch * 0.35, 0, 1) * (0.25 + 0.45 * self.grime)
        dust += np.clip(normals[..., 1], 0, 1) * np.clip(patch, 0, 1) * 0.22 * (0.4 + self.grime)
        colours = colours + (DUST - colours) * np.clip(dust, 0, 0.7)[..., None]
        shade = 1 + 0.05 * patch - 0.22 * np.clip(-normals[..., 1], 0, 1)
        return np.clip(colours * shade[..., None], 0, 1)


def refine(tris, normals, longest, paint):
    """Halves edges longer than `longest` where the camouflage changes, and all that
    are too long for dust to show on."""
    done = []
    for _ in range(8):
        length = np.linalg.norm(tris - np.roll(tris, -1, axis=1), axis=2)  # Edge i goes to corner i + 1.
        cut = length > np.where(paint.mixed(tris), longest, max(longest, COARSE))[:, None]
        some = cut.any(axis=1)
        done.append((tris[~some], normals[~some]))
        tris, normals, cut = tris[some], normals[some], cut[some]
        if not len(tris):
            break
        count, parts = cut.sum(axis=1), []
        # Turn each triangle so that its cut edges come first.
        start = np.where(count == 1, cut.argmax(axis=1), np.where(count == 2, ((~cut).argmax(axis=1) + 1) % 3, 0))
        order = (start[:, None] + np.arange(3)) % 3
        row = np.arange(len(tris))[:, None]
        both = np.concatenate([tris, normals], axis=2)[row, order]
        a, b, c = both[:, 0], both[:, 1], both[:, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        for want, pieces in ((1, ((a, ab, c), (ab, b, c))), (2, ((a, ab, c), (ab, b, bc), (ab, bc, c))), (3, ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)))):
            pick = count == want
            parts += [np.stack([q[pick] for q in piece], axis=1) for piece in pieces]
        both = np.concatenate(parts)
        tris, normals = both[..., :3], both[..., 3:]
    done.append((tris, normals))
    return np.concatenate([d[0] for d in done]), np.concatenate([d[1] for d in done])


def _crossing(paint, field, a, b, over):
    """Where on each line from `a` to `b` a patch ends, by halving."""
    low, high = np.zeros((len(a), 1)), np.ones((len(a), 1))
    for _ in range(7):
        middle = (low + high) / 2
        same = ((paint.fields((a + (b - a) * middle)[:, :3])[..., field] > 0) == over)[:, None]
        low, high = np.where(same, middle, low), np.where(same, high, middle)
    return a + (b - a) * np.clip((low + high) / 2, 0.02, 0.98)


def split(tris, normals, paint):
    """Cuts the triangles along the edges of the camouflage's patches."""
    if not paint.camouflage:
        return tris, normals
    for field in range(2):
        value = paint.fields(tris)
        value = np.where(np.abs(value) < 0.02, 0.02, value)
        over = value[..., field] > 0
        # The second field matters only where the first leaves the paint bare.
        mixed = over.any(axis=1) & ~over.all(axis=1) & ((field == 0) | (value[..., 0].mean(axis=1) < 0))
        both, v = np.concatenate([tris, normals], axis=2)[mixed], value[mixed][..., field]
        lone = np.where((over[mixed].sum(axis=1) == 1)[:, None], over[mixed], ~over[mixed]).argmax(axis=1)
        order = (lone[:, None] + np.arange(3)) % 3
        row = np.arange(len(both))[:, None]
        both, v = both[row, order], v[row, order]
        a, b, c = both[:, 0], both[:, 1], both[:, 2]
        ab, ac = (_crossing(paint, field, a, to, v[:, 0] > 0) for to in (b, c))
        new = np.concatenate([np.stack(t, axis=1) for t in ((a, ab, ac), (ab, b, c), (ab, c, ac))])
        area = np.linalg.norm(np.cross(new[:, 1, :3] - new[:, 0, :3], new[:, 2, :3] - new[:, 0, :3]), axis=1)
        new = new[area > 1e-7]
        tris, normals = np.concatenate([tris[~mixed], new[..., :3]]), np.concatenate([normals[~mixed], new[..., 3:]])
    size = np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1e-9)
    return tris, normals / size


def track_texture(links):
    """One metre of track by 1 in V: the outer face of the links, the inner face
    with its guide teeth, their edge, and a plain strip for all other metal."""
    wide, high = 256, 256
    u = (np.arange(wide) + 0.5) / wide * links % 1
    v = (np.arange(high) + 0.5) / high
    U, V = np.meshgrid(u, v)
    rough = np.random.default_rng(5).normal(0, 0.03, (high, wide))
    grey = np.full((high, wide), 0.62)
    outer, inner, edge = V < 0.44, (V >= 0.44) & (V < 0.885), (V >= 0.885) & (V < 0.945)
    gap = (U < 0.07) | (U > 0.93)
    across = np.where(outer, V / 0.44, (V - 0.44) / 0.445)
    grey[outer & (np.abs(U - 0.5) < 0.13)] = 0.95  # The grouser, worn bright.
    grey[outer & (np.abs(U - 0.5) >= 0.13) & (np.abs(U - 0.5) < 0.19)] = 0.38
    grey[outer & (np.abs(U - 0.5) > 0.27) & (np.abs(np.abs(across - 0.5) - 0.22) < 0.07)] = 0.33
    path = inner & (np.abs(np.abs(across - 0.5) - 0.27) < 0.14)
    grey[path] = 0.85  # Where the wheels run.
    grey[inner & (np.abs(across - 0.5) < 0.06) & (np.abs(U - 0.5) < 0.28)] = 1.0
    grey[inner & (np.abs(across - 0.5) >= 0.06) & (np.abs(across - 0.5) < 0.09)] = 0.35
    grey[gap & (outer | inner)] = 0.12
    grey[edge & gap] = 0.2
    plain = V >= 0.945
    grey = np.where(plain, 1.0, np.clip(grey + rough, 0, 1))
    rgb = grey[..., None] * np.where(plain[..., None], 1.0, np.array([1.0, 0.90, 0.80]))
    file = io.BytesIO()
    Image.fromarray((rgb * 255).round().astype(np.uint8)).save(file, "PNG", optimize=True)
    return file.getvalue()
