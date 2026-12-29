"""Bakes light detail into one texture a tank: the paint with its camouflage,
ambient occlusion, worn edges, dust and rain streaks.

    python tools/sprocket/bake.py FROM TO [part of an id ...]

reads `<id>.glb` from one folder and writes it to another. Shapes, nodes and
triangles stay. Large faces of `paint` get a place in the texture; small parts,
such as rivets, wheels and faces nobody sees keep their colour in the vertices
and only take the occlusion.
A model that already has its texture is copied as it is.
"""

import io
import shutil
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter

import gltf
from glb import Model

SIZE, PAD, QUALITY = 1536, 4, 85
SMALL = 0.012  # Square metres: less than this gets no place in the texture.
REACH, RAYS = 0.9, 48  # How far away things still shade, in metres.
DUST = np.array([0.20, 0.155, 0.10])  # Linear, as all colours here.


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


@njit(cache=True)
def noise(points, seed):
    """Smooth noise in space, 0 to 1."""
    out = np.empty(len(points))
    for p in range(len(points)):
        base = np.floor(points[p]).astype(np.int64)
        f = points[p] - base
        f = f * f * (3 - 2 * f)
        total = 0.0
        for c in range(8):
            x, y, z = c & 1, c >> 1 & 1, c >> 2 & 1
            h = ((base[0] + x) * 73856093 ^ (base[1] + y) * 19349663 ^ (base[2] + z) * 83492791 ^ seed * 2654435) & 0x7FFFFFFF
            h = (h ^ h >> 13) * 1274126177 & 0x7FFFFFFF
            h = (h ^ h >> 16) & 0xFFFF
            total += h / 65535 * (f[0] if x else 1 - f[0]) * (f[1] if y else 1 - f[1]) * (f[2] if z else 1 - f[2])
        out[p] = total
    return out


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


def pack(sizes):
    """Shelves, the tallest first. The top left corner stays free for plain white."""
    scale = np.sqrt(SIZE * SIZE * 0.95 / (sizes[:, 0] * sizes[:, 1]).sum())
    order = np.argsort(-sizes[:, 1], kind="stable")
    while True:
        boxes, at = np.ceil(sizes * scale).astype(int) + 2 * PAD, np.zeros((len(sizes), 2), int)
        x, y, tall = 16, 0, 16
        for i in order:
            if x + boxes[i, 0] > SIZE:
                x, y, tall = 0, y + tall, 0
            if x + boxes[i, 0] > SIZE or y + boxes[i, 1] > SIZE:
                break
            at[i], x, tall = (x, y), x + boxes[i, 0], max(tall, boxes[i, 1])
        else:
            return at + PAD, scale
        scale *= 0.98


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


# --- one tank -----------------------------------------------------------------

def paint(colour, points, normals, dark, worn, crease, seed):
    """The baked colour of points of the tank at rest."""
    fine, rough, broad = (noise(points * k, seed + i) for i, k in enumerate((45.0, 11.0, 2.2)))
    colour = colour * (0.94 + 0.12 * broad)[:, None]
    # Rain leaves streaks on steep faces: noise that hardly changes with height.
    streak = np.clip(noise(points * [24, 1.3, 24], seed + 3) * 1.7 - 0.95, 0, 1) * np.clip(1.2 - 1.5 * np.abs(normals[:, 1]), 0, 1)
    colour = colour * (1 - 0.28 * streak)[:, None]
    # Dust lies low, in corners and a little on top.
    dust = np.clip(1.05 - points[:, 1], 0, 1) * (0.15 + 0.5 * rough) + crease * (0.12 + 0.3 * rough) + np.clip(normals[:, 1], 0, 1) * 0.1 * rough
    colour += (DUST - colour) * np.clip(dust, 0, 0.5)[:, None]
    # Edges lose their paint: lighter first, bare steel in a few places.
    light = worn * np.clip(rough * 1.5 + fine * 0.7 - 0.55, 0, 1)
    colour += (colour * 1.5 + 0.035 - colour) * (light * 0.75)[:, None]
    bare = np.clip((worn * (0.55 * fine + 0.45 * rough) - 0.5) * 6, 0, 1)
    colour += (np.array([0.20, 0.20, 0.205]) - colour) * (bare * 0.7)[:, None]
    return colour * (1 - 0.8 * dark)[:, None]


def bake(source, target):
    model = Model(source)
    if len(model.data["images"]) > 1:
        shutil.copyfile(source, target)
        return f"{source.stem:30} has its texture already"
    seed = zlib.crc32(source.stem.encode()) % 100000
    chance = np.random.default_rng(seed)
    world = {id(s): tuple(a[s.index].astype(float) for a in model.world(s)) for s in model.surfaces}
    moving = lambda node: node if node.startswith(("turret", "gun")) else "hull"  # noqa: E731
    # Only what moves along casts a shade: a turned turret must not leave its own behind.
    solid = {n: tree(np.concatenate([world[id(s)][0] for s in model.surfaces if moving(s.node) == n])) for n in {moving(s.node) for s in model.surfaces}}
    ways = dome(RAYS)

    def dark(node, points, normals):
        size = np.linalg.norm(normals, axis=1, keepdims=True)
        normals = np.where(size > 1e-6, normals / np.maximum(size, 1e-6), [0, 1.0, 0])
        return shade(points, normals, *solid[node], ways, chance.random(len(points)) * 6.2832, REACH)

    # Lay out the large faces of all painted nodes.
    painted = [s for s in model.surfaces if s.material == "paint" and moving(s.node) == s.node]
    laid, share_of, edges, placed, start = [], [], [], {}, 0
    for s in painted:
        tris, normals = world[id(s)]
        flat = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-12)
        own, sharp, area = charts(tris, flat)
        total = np.bincount(own, area)
        order = np.argsort(own, kind="stable")
        ends = np.searchsorted(own[order], np.arange(len(total) + 1))
        hidden = np.bincount(own, area * dark(s.node, tris.mean(1), flat)) / np.maximum(total, 1e-12)
        for c in np.flatnonzero((total > SMALL) & (hidden < 0.75)):
            pick = order[ends[c] : ends[c + 1]]
            facing = (flat[pick] * area[pick, None]).sum(0)
            facing /= np.linalg.norm(facing)
            # What is seldom seen gets fewer pixels.
            share_of.append(0.35 if facing[1] < -0.7 else 0.6 if hidden[c] > 0.5 else 1.0)
            laid.append((start + pick, lay_flat(tris[pick], facing) * share_of[-1]))
        edges += [(start + t, k, out) for t, k, out in sharp]
        placed[id(s)] = slice(start, start + len(tris))
        start += len(tris)
    at, scale = pack(np.array([f.max(axis=(0, 1)) for _, f in laid]))
    uv, dense = np.full((start, 3, 2), np.nan), np.full(start, scale)
    for (pick, flat), corner, part in zip(laid, at, share_of):
        uv[pick] = flat * scale + corner
        dense[pick] *= part
    big = ~np.isnan(uv[:, 0, 0])
    points, normals = (np.concatenate([world[id(s)][i] for s in painted]) for i in range(2))
    colours = np.concatenate([s.colours[s.index] for s in painted])
    node = np.concatenate([np.full(len(s.index), i) for i, s in enumerate(painted)])

    which, share = fill(np.where(big[:, None, None], uv, -9.0), SIZE)
    y, x = np.nonzero(which >= 0)
    tri, part = which[y, x], share[y, x][:, :, None]
    mix = lambda a: (a[tri] * part).sum(1)  # noqa: E731
    here, up = mix(points), mix(normals)

    # Occlusion at every fifth pixel, then smoothed over the rest.
    few = (x % 5 == 0) & (y % 5 == 0)
    seen, weight = np.zeros((SIZE, SIZE)), np.zeros((SIZE, SIZE))
    for i, s in enumerate(painted):
        pick = few & (node[tri] == i)
        seen[y[pick], x[pick]] = dark(moving(s.node), here[pick], up[pick])
    weight[y[few], x[few]] = 1
    near, wide = [gaussian_filter(seen, k) / np.maximum(gaussian_filter(weight, k), 1e-9) for k in (2.6, 7)]
    shaded = np.where(gaussian_filter(weight, 2.6) > 1e-3, near, wide)[y, x]

    lines = [Image.new("L", (SIZE, SIZE), 255) for _ in range(2)]
    pens = [ImageDraw.Draw(i) for i in lines]
    for t, k, out in edges:
        if big[t]:
            pens[0 if out else 1].line([tuple(uv[t, k] - 0.5), tuple(uv[t, (k + 1) % 3] - 0.5)], fill=0)
    off = [distance_transform_edt(np.array(i))[y, x] / dense[tri] for i in lines]
    worn, crease = np.clip(1.4 - off[0] / 0.014, 0, 1), np.clip(1 - off[1] / 0.05, 0, 1)

    # The colours are taken at nine places a pixel, for smooth borders.
    fine, part_of = fill(np.where(big[:, None, None], uv * 3, -9.0), SIZE * 3)
    b, a = np.nonzero(fine >= 0)
    spot, tone = b // 3 * SIZE + a // 3, (colours[fine[b, a]] * part_of[b, a][:, :, None]).sum(1)
    many = np.bincount(spot, minlength=SIZE * SIZE)
    smooth = np.stack([np.bincount(spot, tone[:, i], SIZE * SIZE) for i in range(3)], axis=1) / np.maximum(many, 1)[:, None]
    base = np.where(many[y * SIZE + x, None] > 0, smooth[y * SIZE + x], mix(colours))

    image = np.ones((SIZE, SIZE, 3))
    image[y, x] = paint(base, here, up / np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-6), np.clip(shaded, 0, 1), worn, crease, seed)
    # Colour runs on past the edges, so that neighbours do not show at the seams.
    row, column = distance_transform_edt(which < 0, return_distances=False, return_indices=True)
    image = image[row, column]
    image[:16, :16] = 1
    image = np.clip(image, 0, 1)
    image = np.where(image <= 0.0031308, image * 12.92, 1.055 * image ** (1 / 2.4) - 0.055)
    raw = io.BytesIO()
    Image.fromarray((image * 255).round().astype(np.uint8)).save(raw, "JPEG", quality=QUALITY, subsampling=0, optimize=True)

    view = model.data["bufferViews"][model.data["images"][0]["bufferView"]]
    file = gltf.File(model.blob[view["byteOffset"] : view["byteOffset"] + view["byteLength"]], raw.getvalue())
    count = 0
    for name, about in model.nodes.items():
        surfaces = {}
        for s in (s for s in model.surfaces if s.node == name):
            colour, uvs = s.colours[s.index].copy(), s.uvs[s.index]
            tris, up = world[id(s)]
            if id(s) in placed:
                mine = placed[id(s)]
                keep = big[mine]
                uvs = np.where(keep[:, None, None], uv[mine] / SIZE, 8 / SIZE)
                colour[keep] = 1
                rest = ~keep
            else:
                rest = np.full(len(tris), s.material != "glass" and not name.startswith("track"))
                if s.material == "paint":
                    uvs = np.full_like(uvs, 8 / SIZE)
            if rest.any():
                spots, back = np.unique(np.concatenate([tris[rest], up[rest]], axis=2).reshape(-1, 6).round(4), axis=0, return_inverse=True)
                colour[rest] *= 1 - 0.8 * dark(moving(name), spots[:, :3], spots[:, 3:])[back.ravel()].reshape(-1, 3, 1)
                # Near black, whole steps of red alone would show.
                black = colour.max(axis=2) < 6 / 255
                colour[black] = colour[black].mean(axis=1, keepdims=True)
            surfaces[s.material] = s.points[s.index], s.normals[s.index], colour, uvs
        mesh = None
        if surfaces:
            mesh, triangles = file.mesh(name, surfaces)
            count += triangles
        file.node(name, model.parents[name], mesh=mesh)
        file.nodes[-1].update({k: about[k] for k in ("translation", "rotation") if k in about})
    file.write(target)
    same = count == sum(len(s.index) for s in model.surfaces)
    return f"{source.stem:30} {len(laid):4} faces, {scale:3.0f} pixels a metre, {big.mean():.0%} of triangles, {source.stat().st_size >> 10} to {target.stat().st_size >> 10} KB{'' if same else ', LOST TRIANGLES'}"


def timed(source, target):
    start = time.time()
    return f"{bake(source, target)}, {time.time() - start:.1f} s"


def main():
    source, target = map(Path, sys.argv[1:3])
    files = [p for p in sorted(source.glob("*.glb")) if not sys.argv[3:] or any(a in p.stem for a in sys.argv[3:])]
    target.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(min(5, len(files))) as pool:
        for line in pool.map(timed, files, [target / p.name for p in files]):
            print(line, flush=True)


if __name__ == "__main__":
    main()
