"""Bakes the maps of a tank from its triangles, all from one height map: the colour
with camouflage, shade, wear and dirt; the normals; the material; and the masks from
which the game paints a tank anew. `docs/design/formats.md` describes them.

Points are in Sprocket's frame of the vehicle, in metres; colours in linear light.
"""

import io

import numpy as np
from numba import njit
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

from paintwork import linear, noise, step

SIZE, PAD, QUALITY = 1536, 4, 80
SMALL = 0.010  # Square metres: less than this gets no place in the texture.
LARGE = 0.15  # Square metres from which a plate is looked at in more than its middle.
CORNERS = np.array([[0.8, 0.1, 0.1], [0.1, 0.8, 0.1], [0.1, 0.1, 0.8], [0.45, 0.45, 0.1], [0.1, 0.45, 0.45], [0.45, 0.1, 0.45]])
REACH, RAYS = 0.9, 48  # How far away things still shade, in metres.
BLOCK = 32  # Pixels of the patch each kind of surface has for its small parts.
BAND = 0.06  # Metres from an edge that are looked at.

# What a surface is made of.
KINDS = PAINT, PLAIN, OWN, STEEL, DARK, RUST, WOOD, CANVAS, RUBBER, HOLE = range(10)
# Roughness, metal, whether paint covers it and how far its dirt goes.
ABOUT = np.array([
    (0.74, 0.0, 1, 1.0), (0.74, 0.0, 1, 1.0), (0.72, 0.0, 0, 1.0), (0.50, 0.75, 0, 0.8), (0.42, 0.65, 0, 0.45),
    (0.90, 0.25, 0, 0.8), (0.82, 0.0, 0, 0.8), (0.96, 0.0, 0, 0.9), (0.90, 0.0, 0, 1.0), (1.0, 0.0, 0, 0.6)])
MACHINED, ROLLED, CAST = range(3)  # How it was made.

MUD = {"brown": (0.150, 0.108, 0.066), "grey": (0.175, 0.150, 0.118), "red": (0.185, 0.098, 0.052), "sand": (0.300, 0.225, 0.135), "dark": (0.085, 0.064, 0.044)}


# --- rays ---------------------------------------------------------------------

def tree(tris):
    """A tree of boxes over triangles, for quick rays."""
    low, high, middle = tris.min(1), tris.max(1), tris.mean(1)
    order, boxes, kids = np.arange(len(tris)), [], []

    def grow(a, b):
        me, part = len(boxes), order[a:b]
        boxes.append(np.concatenate([low[part].min(0), high[part].max(0)]))
        kids.append((a, -b))
        if b - a > 6:
            axis = np.ptp(middle[part], axis=0).argmax()
            order[a:b] = part[np.argsort(middle[part, axis], kind="stable")]
            half = (a + b) // 2
            left = grow(a, half)
            kids[me] = left, grow(half, b)
        return me

    grow(0, len(tris))
    return tris[order], np.array(boxes), np.array(kids)


@njit(cache=True, error_model="numpy")
def shade(points, normals, tris, boxes, kids, ways, turns, reach):
    """How much of the open sky each point misses, 0 to 1."""
    out, stack = np.zeros(len(points)), np.empty(64, np.int64)
    e, f = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    for p in range(len(points)):
        n = normals[p]
        k = np.array([1.0, 0, 0]) if abs(n[0]) < 0.7 else np.array([0, 1.0, 0])
        s = np.cross(n, k)
        s /= np.sqrt((s * s).sum())
        t = np.cross(n, s)
        c, z = np.cos(turns[p]), np.sin(turns[p])
        ox, oy, oz = points[p, 0] + n[0] * 0.004, points[p, 1] + n[1] * 0.004, points[p, 2] + n[2] * 0.004
        for w in range(len(ways)):
            x, y, h = ways[w, 0] * c - ways[w, 1] * z, ways[w, 0] * z + ways[w, 1] * c, ways[w, 2]
            dx, dy, dz = s[0] * x + t[0] * y + n[0] * h, s[1] * x + t[1] * y + n[1] * h, s[2] * x + t[2] * y + n[2] * h
            vx, vy, vz = 1 / (dx or 1e-12), 1 / (dy or 1e-12), 1 / (dz or 1e-12)
            near, top = reach, 1
            stack[0] = 0
            while top:
                top -= 1
                i = stack[top]
                a, b = (boxes[i, 0] - ox) * vx, (boxes[i, 3] - ox) * vx
                enter, leave = max(0.0, min(a, b)), min(near, max(a, b))
                a, b = (boxes[i, 1] - oy) * vy, (boxes[i, 4] - oy) * vy
                enter, leave = max(enter, min(a, b)), min(leave, max(a, b))
                a, b = (boxes[i, 2] - oz) * vz, (boxes[i, 5] - oz) * vz
                enter, leave = max(enter, min(a, b)), min(leave, max(a, b))
                if enter > leave:
                    continue
                first, last = kids[i, 0], kids[i, 1]
                if last > 0:
                    stack[top], stack[top + 1] = first, last
                    top += 2
                    continue
                for j in range(first, -last):
                    px, py, pz = dy * f[j, 2] - dz * f[j, 1], dz * f[j, 0] - dx * f[j, 2], dx * f[j, 1] - dy * f[j, 0]
                    det = e[j, 0] * px + e[j, 1] * py + e[j, 2] * pz
                    if abs(det) < 1e-12:
                        continue
                    gx, gy, gz = ox - tris[j, 0, 0], oy - tris[j, 0, 1], oz - tris[j, 0, 2]
                    u = (gx * px + gy * py + gz * pz) / det
                    if u < 0 or u > 1:
                        continue
                    qx, qy, qz = gy * e[j, 2] - gz * e[j, 1], gz * e[j, 0] - gx * e[j, 2], gx * e[j, 1] - gy * e[j, 0]
                    v = (dx * qx + dy * qy + dz * qz) / det
                    if v < 0 or u + v > 1:
                        continue
                    far = (f[j, 0] * qx + f[j, 1] * qy + f[j, 2] * qz) / det
                    if 1e-5 < far < near:
                        near = far
            out[p] += 1 - near / reach
        out[p] /= len(ways)
    return out


def dome(count):
    """Directions about +Z, more of them near the pole."""
    i = np.arange(count) + 0.5
    r, turn = np.sqrt(i / count), i * np.pi * (3 - 5**0.5)
    return np.stack([r * np.cos(turn), r * np.sin(turn), np.sqrt(1 - r * r)], axis=1)


# --- places in the texture ----------------------------------------------------

def charts(tris, flat):
    """Joins neighbours that face about the same way. Returns each triangle's
    chart, and the edges to draw: (triangle, corner, whether it sticks out)."""
    _, ids = np.unique(tris.reshape(-1, 3).round(4), axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    edges = {}
    for t, (a, b, c) in enumerate(ids.tolist()):
        for k, (x, y) in enumerate(((a, b), (b, c), (c, a))):
            edges.setdefault((x, y) if x < y else (y, x), []).append((t, k))
    beside, sharp, middle = [[] for _ in tris], [], tris.mean(1)
    for sides in edges.values():
        if len(sides) == 1:  # The rim of a sheet.
            sharp.append((*sides[0], True))
        for t, k in sides:
            for u, _ in sides:
                if t != u:
                    beside[t].append(u)
                    if flat[t] @ flat[u] < 0.87:
                        sharp.append((t, k, (middle[u] - tris[t, k]) @ flat[t] < 0))
    own, count = np.full(len(tris), -1), 0
    area = np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1)
    for seed in np.argsort(-area, kind="stable"):
        if own[seed] >= 0:
            continue
        own[seed], todo = count, [seed]
        while todo:
            for u in beside[todo.pop()]:
                if own[u] < 0 and flat[u] @ flat[seed] > 0.8:
                    own[u] = count
                    todo.append(u)
        count += 1
    return own, sharp, area / 2


def lay_flat(tris, normal):
    """A chart seen from along its normal, turned to fill its box best."""
    side = np.cross(normal, [0, 1, 0] if abs(normal[1]) < 0.9 else [1, 0, 0])
    side /= np.linalg.norm(side)
    flat = np.stack([tris @ side, tris @ np.cross(side, normal)], axis=-1)
    best = None
    for turn in np.radians(np.arange(0, 90, 7.5)):
        c, s = np.cos(turn), np.sin(turn)
        now = flat @ np.array([[c, s], [-s, c]])
        now = now - now.min(axis=(0, 1))
        wide, tall = now.max(axis=(0, 1))
        if best is None or wide * tall < best[0]:
            best = wide * tall, now if wide >= tall else now[..., ::-1]
    return best[1]


def compact(tris, area, normal):
    """Lays a chart flat, in halves as long as it fills its box badly: a list of
    (which triangles, where they lie)."""
    todo, out = [np.arange(len(tris))], []
    while todo:
        pick = todo.pop()
        flat = lay_flat(tris[pick], normal)
        wide, tall = flat.max(axis=(0, 1))
        if wide * tall > 0.12 and area[pick].sum() < 0.55 * wide * tall and len(pick) > 1:
            middle = flat[..., 0].mean(axis=1)
            left = middle < np.median(middle)
            if left.any():
                todo += [pick[left], pick[~left]]
                continue
        out.append((pick, flat))
    return out


def pack(sizes):
    """Shelves, the tallest first, below a strip for the patches of small parts."""
    scale = np.sqrt(SIZE * SIZE * 0.95 / (sizes[:, 0] * sizes[:, 1]).sum())
    order = np.argsort(-sizes[:, 1], kind="stable")
    while True:
        boxes, at = np.ceil(sizes * scale).astype(int) + 2 * PAD, np.zeros((len(sizes), 2), int)
        x, y, tall = BLOCK * len(KINDS), 0, BLOCK
        for i in order:
            if x + boxes[i, 0] > SIZE:
                x, y, tall = 0, y + tall, 0
            if x + boxes[i, 0] > SIZE or y + boxes[i, 1] > SIZE:
                break
            at[i], x, tall = (x, y), x + boxes[i, 0], max(tall, boxes[i, 1])
        else:
            return at + PAD, scale
        scale *= 0.985


@njit(cache=True)
def fill(uv, size):
    """The triangle at each pixel's middle, and the middle's place in it."""
    which, share = np.full((size, size), -1), np.zeros((size, size, 3))
    for t in range(len(uv)):
        a, b, c = uv[t]
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        for y in range(max(0, int(uv[t, :, 1].min() - 0.5)), min(size, int(uv[t, :, 1].max() + 1.5))):
            for x in range(max(0, int(uv[t, :, 0].min() - 0.5)), min(size, int(uv[t, :, 0].max() + 1.5))):
                px, py = x + 0.5 - a[0], y + 0.5 - a[1]
                v = (px * (c[1] - a[1]) - (c[0] - a[0]) * py) / det
                w = ((b[0] - a[0]) * py - px * (b[1] - a[1])) / det
                if v >= -1e-6 and w >= -1e-6 and v + w <= 1 + 1e-6:
                    which[y, x], share[y, x] = t, (1 - v - w, v, w)
    return which, share


@njit(cache=True)
def fine_colours(uv, colours, size, times):
    """The mean colour of each pixel from `times` squared places in it."""
    total, count = np.zeros((size, size, 3)), np.zeros((size, size))
    for t in range(len(uv)):
        a, b, c = uv[t] * times
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        for y in range(max(0, int(min(a[1], b[1], c[1]))), min(size * times, int(max(a[1], b[1], c[1])) + 1)):
            for x in range(max(0, int(min(a[0], b[0], c[0]))), min(size * times, int(max(a[0], b[0], c[0])) + 1)):
                px, py = x + 0.5 - a[0], y + 0.5 - a[1]
                v = (px * (c[1] - a[1]) - (c[0] - a[0]) * py) / det
                w = ((b[0] - a[0]) * py - px * (b[1] - a[1])) / det
                if v >= 0 and w >= 0 and v + w <= 1:
                    total[y // times, x // times] += colours[t]
                    count[y // times, x // times] += 1
    return total, count


@njit(cache=True)
def near_edges(ends, chart, dense, chart_at, band):
    """How far each pixel is from the nearest edge of its own chart, and how far
    along that edge it lies, both in metres; beyond `band` it is infinite."""
    size = len(chart_at)
    far, along = np.full((size, size), np.inf), np.zeros((size, size))
    for i in range(len(ends)):
        ax, ay, bx, by = ends[i]
        long = np.sqrt((bx - ax) ** 2 + (by - ay) ** 2)
        if long < 1e-6:
            continue
        reach = band * dense[i]
        ux, uy = (bx - ax) / long, (by - ay) / long
        for y in range(max(0, int(min(ay, by) - reach)), min(size, int(max(ay, by) + reach) + 1)):
            for x in range(max(0, int(min(ax, bx) - reach)), min(size, int(max(ax, bx) + reach) + 1)):
                if chart_at[y, x] != chart[i]:
                    continue
                px, py = x + 0.5 - ax, y + 0.5 - ay
                s = px * ux + py * uy
                t = min(max(s, 0.0), long)
                d = np.sqrt((px - t * ux) ** 2 + (py - t * uy) ** 2) / dense[i]
                if d < far[y, x] and d < band:
                    far[y, x], along[y, x] = d, s / dense[i]
    return far, along


# --- one tank -----------------------------------------------------------------

def chips(wear, level):
    """How bare a surface is; as in `paint.wesl`."""
    edge = 1 - 0.62 * level
    return step(edge, edge + 0.10, wear)


def soil(dirt, level):
    """How much dirt covers it; as in `paint.wesl`."""
    return np.clip((dirt - 0.85 + 0.85 * level) / 0.45, 0, 1) * 0.92


def image(array, quality, light=False, subsampling=0):
    if light:
        array = np.clip(array, 0, 1)
        array = np.where(array <= 0.0031308, array * 12.92, 1.055 * np.maximum(array, 0.0031308) ** (1 / 2.4) - 0.055)
    raw = io.BytesIO()
    Image.fromarray((np.clip(array, 0, 1) * 255).round().astype(np.uint8)).save(raw, "JPEG", quality=quality, subsampling=subsampling, optimize=True)
    return raw.getvalue()


def half(array):
    return (array[::2, ::2] + array[1::2, ::2] + array[::2, 1::2] + array[1::2, 1::2]) / 4


def normals_of(high, dense):
    """The normals of a height map in metres, with `dense` pixels a metre."""
    right = (np.roll(high, -1, 1) - np.roll(high, 1, 1)) / 2 * dense
    down = (np.roll(high, -1, 0) - np.roll(high, 1, 0)) / 2 * dense
    n = np.stack([-right, down, np.ones_like(high)], axis=-1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


class Part:
    """The triangles of one node that take their colour from the texture."""

    def __init__(self, node, bits):
        self.node = node
        self.points, self.normals, self.colours, self.kinds, self.made = (np.concatenate([b[i] for b in bits]) for i in range(5))


def bake(soup, paint):
    """Returns the four images of the skin and, by node, the triangles as (points,
    normals, colours, uvs) with an alpha in the colours."""
    seed, look = paint.seed, paint.look
    chance = np.random.default_rng(seed)
    moving = lambda node: node if node.startswith(("turret", "gun")) else "hull"  # noqa: E731
    parts = [Part(node, bits["paint"]) for node, bits in soup.bits.items() if "paint" in bits and node not in soup.same]
    # Only what moves along casts a shade: a turned turret must not leave its own behind.
    groups = {}
    for node, bits in soup.bits.items():
        groups.setdefault(moving(node), []).extend(b[0] for some in bits.values() for b in some)
        if node.startswith("wheel") and node not in soup.same:
            groups[node] = [b[0] for some in bits.values() for b in some]
    solid = {n: tree(np.concatenate(g)) for n, g in groups.items()}
    ways = dome(RAYS)

    def dark(node, points, normals):
        size = np.linalg.norm(normals, axis=1, keepdims=True)
        normals = np.where(size > 1e-6, normals / np.maximum(size, 1e-6), [0, 1.0, 0])
        return shade(points, normals, *solid[node], ways, chance.random(len(points)) * 6.2832, REACH)

    laid, share_of, plate_of, shades, edges, start, placed = [], [], [], [], [], 0, []
    for part in parts:
        tris = part.points
        flat = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-12)
        own, sharp, area = charts(tris, flat)
        total = np.bincount(own, area)
        order = np.argsort(own, kind="stable")
        ends = np.searchsorted(own[order], np.arange(len(total) + 1))
        hidden = np.bincount(own, area * dark(part.node, tris.mean(1), flat)) / np.maximum(total, 1e-12)
        # A box on the middle of a large plate does not hide the plate: look nearer its corners too.
        for c in np.flatnonzero((total > LARGE) & (hidden >= 0.75)):
            pick = order[ends[c] : ends[c + 1]]
            spots = np.concatenate([np.tensordot(tris[pick], w, (1, 0)) for w in CORNERS])
            much = shade(spots, np.tile(flat[pick], (len(CORNERS), 1)), *solid[part.node], ways, np.zeros(len(spots)), REACH)
            hidden[c] = min(hidden[c], np.average(much, weights=np.tile(area[pick], len(CORNERS))))
        wheel = part.node.startswith("wheel")
        for c in np.flatnonzero((total > (SMALL * 0.6 if wheel else SMALL)) & (hidden < 0.75)):
            pick = order[ends[c] : ends[c + 1]]
            facing = (flat[pick] * area[pick, None]).sum(0)
            facing /= np.linalg.norm(facing)
            # What is seldom seen gets fewer pixels.
            much = (0.35 if facing[1] < -0.7 and not wheel else np.clip(1.2 - hidden[c], 0.4, 0.75 if wheel else 1.0))
            shades.append(chance.normal(0, 0.035))
            for some, lies in compact(tris[pick], area[pick], facing):
                share_of.append(much)
                plate_of.append(len(shades) - 1)
                laid.append((start + pick[some], lies * much))
        edges += [(start + t, k, out) for t, k, out in sharp]
        placed.append(slice(start, start + len(tris)))
        start += len(tris)
    at, scale = pack(np.array([f.max(axis=(0, 1)) for _, f in laid]))
    uv, dense, chart = np.full((start, 3, 2), np.nan), np.full(start, float(scale)), np.full(start, -1)
    for c, ((pick, flat), corner, part) in enumerate(zip(laid, at, share_of)):
        uv[pick] = flat * scale + corner
        dense[pick] *= part
        chart[pick] = c
    big = chart >= 0
    points, normals, colours, kinds, made = (np.concatenate([getattr(p, k) for p in parts]) for k in ("points", "normals", "colours", "kinds", "made"))
    colours = linear(colours)
    node = np.concatenate([np.full(len(p.points), i) for i, p in enumerate(parts)])

    which, share = fill(np.where(big[:, None, None], uv, -9.0), SIZE)
    y, x = np.nonzero(which >= 0)
    tri, part = which[y, x], share[y, x][:, :, None]
    mix = lambda a: (a[tri] * part).sum(1)  # noqa: E731
    here, up = mix(points), mix(normals)
    up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-6)
    kind, form, px = kinds[tri], made[tri], dense[tri]
    row, column = distance_transform_edt(which < 0, return_distances=False, return_indices=True)

    def spread(values):
        """The picture of some values, which run on past the edges of the charts."""
        out = np.zeros((SIZE, SIZE, *values.shape[1:]))
        out[y, x] = values
        return out[row, column]

    # Occlusion at every fifth pixel, then smoothed over the rest.
    few = (x % 5 == 0) & (y % 5 == 0)
    seen, weight = np.zeros((SIZE, SIZE)), np.zeros((SIZE, SIZE))
    for i, p in enumerate(parts):
        pick = few & (node[tri] == i)
        seen[y[pick], x[pick]] = dark(p.node, here[pick], up[pick])
    weight[y[few], x[few]] = 1
    near, wide = [gaussian_filter(seen, k) / np.maximum(gaussian_filter(weight, k), 1e-9) for k in (2.6, 7)]
    shaded = np.clip(np.where(gaussian_filter(weight, 2.6) > 1e-3, near, wide)[y, x], 0, 1)

    chart_at = np.where(which >= 0, chart[which], -2)
    off = []
    for out in (True, False):
        some = [(t, k) for t, k, o in edges if o == out and big[t]]
        t, k = np.array(some, int).reshape(-1, 2).T
        ends = np.concatenate([uv[t, k], uv[t, (k + 1) % 3]], axis=1)
        far, along = near_edges(ends, chart[t], dense[t], chart_at, BAND)
        off.append((far[y, x], along[y, x]))
    (rim, _), (seam, along) = off

    # What the surface is like.
    n = lambda k, s: noise(here * k, seed + s) * 0.5 + 0.5  # noqa: E731
    grit, fine, rough, broad = n(95.0, 0), n(45.0, 1), n(11.0, 2), n(2.2, 3)
    steep = np.clip(1.25 - 1.5 * np.abs(up[:, 1]), 0, 1)
    streak = np.clip(n(np.array([26, 1.2, 26]), 4) * 1.8 - 0.95, 0, 1) * steep
    painted, wheel = kind <= OWN, np.array([p.node.startswith("wheel") for p in parts])[node[tri]]
    ground = soup.ground

    # Height, in metres: plates, cast steel, weld seams, edges, dents.
    high = np.zeros(len(tri))
    cast_ = form == CAST
    high += cast_ * ((n(30, 5) - 0.5) * 0.0036 + (fine - 0.5) * 0.0016 + (grit - 0.5) * 0.0009)
    high += (form == ROLLED) * ((n(3.0, 6) - 0.5) * 0.006 + (n(np.array([14, 60, 14]), 7) - 0.5) * 0.0005 + (grit - 0.5) * 0.0004)
    high -= 0.0040 * np.clip(1 - rim / 0.016, 0, 1) ** 2 * (kind != CANVAS)
    welded = painted & (form != MACHINED)
    bead = np.clip(1 - (seam / 0.020) ** 2, 0, 1) * welded
    high += bead**0.7 * (0.0055 + 0.0022 * np.sin(along * 2 * np.pi / 0.030 + 3 * rough))
    high += (kind == CANVAS) * ((n(np.array([9, 5, 9]), 8) - 0.5) * 0.022 + (n(28, 9) - 0.5) * 0.004)
    high += (kind == WOOD) * (n(np.array([60, 60, 5]), 9) - 0.5) * 0.003
    plate = np.flatnonzero((kind == PAINT) & (form != MACHINED))
    scars = np.zeros(len(tri))
    picture = np.full((SIZE, SIZE), -1)
    picture[y, x] = np.arange(len(tri))

    def stamp(i, radius):
        """The pixels of the same chart about pixel `i`, and how far they are, 1 at `radius`."""
        r = int(np.ceil(radius * px[i])) + 1
        near = picture[max(0, y[i] - r) : y[i] + r + 1, max(0, x[i] - r) : x[i] + r + 1].ravel()
        near = near[near >= 0]
        near = near[chart[tri[near]] == chart[tri[i]]]
        away = np.linalg.norm(here[near] - here[i], axis=1) / radius
        return near[away < 1], away[away < 1]

    if len(plate):
        for i in chance.choice(plate, int(look.scars)):
            if here[i][1] - ground < 0.5 or up[i, 1] < -0.3:
                continue
            size = chance.uniform(0.025, 0.055)
            near, away = stamp(i, size * 1.5)
            pit = np.clip(1 - (away * 1.5) ** 2, 0, 1)
            high[near] += -0.09 * size * pit + 0.05 * size * np.exp(-(((away - 0.72) / 0.12) ** 2))
            scars[near] = np.maximum(scars[near], np.clip(1.5 - away * 1.55 + 0.35 * (fine[near] - 0.5), 0, 1))
        # Broad dents in thin plates.
        for i in chance.choice(plate, int(look.scars // 2)):
            near, away = stamp(i, chance.uniform(0.10, 0.22))
            high[near] -= 0.005 * (1 - away**2) ** 2
    if look.bolts:  # Rows of heads along the edges of plates whose blueprint has none.
        heads(high, look.bolts, chance, edges, big, uv, points, picture, kinds, made, stamp, dense)

    # Where the paint goes first, 0 to 1, and where the dirt lies.
    close = np.clip(1 - rim / 0.030, 0, 1)
    patchy = np.clip((rough - 0.5) * 1.7 + 0.5, 0, 1)
    wear = close * (0.56 + 0.56 * patchy + 0.24 * fine)
    spots = np.clip((fine * 0.55 + grit * 0.45 - 0.57) * 4.6, 0, 1) * (0.44 + 0.56 * step(0.45, 0.8, broad * 0.5 + rough * 0.5))
    tread = np.clip(up[:, 1] - 0.75, 0, 0.25) * 4 * 0.10  # Where the crew walks.
    wear = np.clip(np.maximum.reduce([wear, spots + tread, scars]) - 0.5 * np.clip(bead, 0, 1) * (1 - patchy), 0, 1)
    low = here[:, 1] - ground
    crease = np.clip(1 - seam / 0.055, 0, 1)
    lie = np.clip(up[:, 1], 0, 1)
    dirt = 0.80 * np.exp(-np.clip(low - 0.30, 0, None) / 0.80) + 0.26 * lie + 0.30 * crease + 0.16 * shaded
    dirt += (rough - 0.5) * 0.50 + (broad - 0.5) * 0.45 + (fine - 0.5) * 0.20 + 0.12 * streak
    if wheel.any():
        # A wheel's dirt must look the same whichever way it stands: it lies at the hub and the rim.
        hub = np.array([soup.hubs.get(p.node, (0, 0, 0)) for p in parts])[node[tri]]
        r = np.linalg.norm((here - hub)[:, 1:], axis=1)
        dirt = np.where(wheel, 0.50 + 0.22 * crease + 0.25 * shaded + (rough - 0.5) * 0.5 + (fine - 0.5) * 0.2 + 0.12 * np.sin(r * 26), dirt)
    dirt = np.clip(dirt, 0, 1) * ABOUT[kind, 3]

    # The coat: every plate a shade of its own, bleached above and streaked by rain.
    tone = 1 + np.array(shades)[plate_of][chart[tri]] + 0.16 * (broad - 0.5) + 0.08 * (rough - 0.5) + 0.05 * (fine - 0.5)
    tone += 0.07 * lie - 0.36 * streak * (0.4 + look.dirt)
    line = np.clip(1 - np.abs(np.minimum(seam, 0.05) - 0.022) / 0.014, 0, 1)  # Grime beside the seams.
    tone *= (1 - 0.22 * line) * (1 - 0.50 * shaded)
    base = mix(colours)
    total, count = fine_colours(np.where((big & (kinds == PLAIN))[:, None, None], uv, -9.0), colours.mean(axis=1), SIZE, 3)
    many = (count[y, x] > 0) & (kind == PLAIN)
    base[many] = total[y, x][many] / count[y, x][many][:, None]
    coat = kind == PAINT
    base[coat] = linear(paint.at(here[coat]))
    base[kind == RUST] *= (0.55 + 0.9 * rough[kind == RUST])[:, None]
    base[kind == WOOD] *= (0.6 + 0.8 * n(np.array([50, 50, 4]), 9)[kind == WOOD])[:, None]
    base[kind == CANVAS] *= (0.75 + 0.5 * rough[kind == CANVAS])[:, None]
    colour = base * tone[:, None]
    covered = painted & (kind != OWN) | (kind == OWN)
    bare = chips(wear, look.wear) * covered
    faded = step(0.86 - 0.62 * look.wear, 1.0 - 0.62 * look.wear, wear) * covered * (1 - bare)
    colour += (colour * 1.35 + 0.02 - colour) * (faded * 0.6)[:, None]
    rust = np.clip(patchy * 1.3 - 0.25 + 0.4 * (fine - 0.5), 0, 1)
    steel = np.array([0.23, 0.225, 0.215]) + (np.array([0.115, 0.050, 0.024]) - np.array([0.23, 0.225, 0.215])) * rust[:, None]
    colour += (steel * (1 - 0.5 * shaded)[:, None] - colour) * bare[:, None]
    # Rust runs down from where the paint is gone.
    runs = np.clip(streak * 1.4 * step(0.45, 0.8, broad), 0, 1) * covered * look.wear * 0.55
    colour += (np.array([0.10, 0.048, 0.024]) - colour) * runs[:, None]
    mud = soil(dirt, look.dirt)
    earth = np.array(MUD[look.mud]) * (0.72 + 0.5 * rough + 0.25 * (fine - 0.5))[:, None] * (1 - 0.45 * shaded)[:, None]
    colour += (earth - colour) * mud[:, None]
    high -= 0.0010 * bare
    high += step(0.45, 0.95, mud) * (0.0035 * rough + 0.0022 * fine)

    roughness, metal = ABOUT[kind, 0] + 0.10 * (rough - 0.5) + 0.08 * (fine - 0.5), ABOUT[kind, 1].copy()
    roughness = np.where(covered, roughness - 0.42 * look.gloss, roughness)
    roughness += (0.46 + 0.36 * rust - roughness) * bare
    metal += (0.80 - 0.60 * rust - metal) * bare
    roughness += (0.95 - roughness) * mud
    metal *= 1 - mud

    # Pits and gaps of the height map are darker too.
    field = spread(high)
    pits = np.clip((gaussian_filter(field, 4) - field) * 130, -0.25, 0.6)[y, x]
    colour *= (1 - 0.55 * pits)[:, None]
    open_ = np.clip((1 - 0.80 * shaded) * (1 - 0.5 * np.clip(pits, 0, 1)), 0, 1)

    cover = np.where(ABOUT[kind, 2] > 0, 0.30 + 0.70 * np.clip(tone / 1.6, 0, 1), 0.0)
    skin = np.clip(spread(colour), 0, 1)
    bump = normals_of(gaussian_filter(field, 0.55), spread(px))
    about = np.stack([spread(cover), spread(np.clip(roughness, 0.05, 1)), spread(np.clip(metal, 0, 1))], axis=-1)
    masks = np.stack([spread(open_), spread(wear), spread(dirt)], axis=-1)
    for k in KINDS:
        patch = slice(0, BLOCK), slice(k * BLOCK, (k + 1) * BLOCK)
        skin[patch], bump[patch] = 1, (0.5, 0.5, 1)
        mean = 0.45 * soil(0.55, look.dirt)
        about[patch] = 0.30 + 0.70 / 1.6 if ABOUT[k, 2] else 0, ABOUT[k, 0] + (0.95 - ABOUT[k, 0]) * mean, ABOUT[k, 1] * (1 - mean)
        masks[patch] = 1, 0.30, 0.45
    images = image(skin, QUALITY, True, 2), image(bump, 84), image(half(about), 84), image(half(masks), 82)

    out, patch_of = {}, np.array([((k + 0.5) * BLOCK / SIZE, 0.5 * BLOCK / SIZE) for k in KINDS])
    for part, mine in zip(parts, placed):
        keep, kinds_ = big[mine], part.kinds
        uvs = np.where(keep[:, None, None], uv[mine] / SIZE, patch_of[kinds_][:, None])
        colour = np.ones((len(keep), 3, 4))
        rest = ~keep
        if rest.any():
            own = linear(part.colours[rest])
            coat = kinds_[rest] == PAINT
            own[coat] = linear(paint.at(part.points[rest][coat].mean(axis=1)))[:, None]
            both = np.concatenate([part.points[rest], part.normals[rest]], axis=2).reshape(-1, 6).round(4)
            spots_, back = np.unique(both, axis=0, return_inverse=True)
            tone = (1 - 0.62 * dark(part.node, spots_[:, :3], spots_[:, 3:]))[back.ravel()].reshape(-1, 3)
            low = np.exp(-np.clip(part.points[rest][..., 1] - ground - 0.25, 0, None) / 0.62)
            if part.node.startswith("wheel"):
                low = np.full_like(low, 0.6)
            mud = soil(0.72 * low + 0.12, look.dirt)[..., None] * ABOUT[kinds_[rest], 3][:, None, None]
            colour[rest, :, :3] = (own + (np.array(MUD[look.mud]) - own) * mud) * tone[..., None]
            colour[rest, :, 3] = tone
        out[part.node] = part.points, part.normals, colour, uvs
    for node, (source, move) in soup.same.items():
        points, normals, colour, uvs = out[source]
        out[node] = points + move, normals, colour, uvs
    return images, out, f"{len(laid)} faces, {scale:.0f} pixels a metre"


def heads(high, spacing, chance, edges, big, uv, points, picture, kinds, made, stamp, dense):
    """Bolt heads in the height map, in rows along the edges of plates."""
    done = 0
    for t, k, out in edges:
        if not big[t] or kinds[t] != PAINT or made[t] != ROLLED:
            continue
        a, b, c = points[t, k], points[t, (k + 1) % 3], points[t, (k + 2) % 3]
        long = np.linalg.norm(b - a)
        if long < 0.30 or done > 1500:
            continue
        along = (b - a) / long
        inward = (c - a) - along * ((c - a) @ along)
        deep = np.linalg.norm(inward)
        count = int((long - 0.06) // spacing)
        inward = inward / max(deep, 1e-9) * 0.042
        ua, ub, uc = uv[t, k], uv[t, (k + 1) % 3], uv[t, (k + 2) % 3]
        axes = np.stack([b - a, c - a], axis=1)
        for i in range(count):
            spot = along * (0.03 + (i + 0.5) * (long - 0.06) / count) + inward
            u, v = np.linalg.lstsq(axes, spot, rcond=None)[0]
            place = (ua + (ub - ua) * u + (uc - ua) * v).astype(int)
            if (place < 0).any() or (place >= SIZE).any() or (at := picture[place[1], place[0]]) < 0:
                continue
            near, away = stamp(at, 0.017)
            high[near] += 0.0075 * np.clip(1.25 - 1.25 * away**2, 0, 1)
            done += 1
