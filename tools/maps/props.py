"""Makes `assets/props/`: writes the houses, copies what the maps borrow from mrow, and
measures collision boxes into `tools/maps/boxes.json`.

Usage: python tools/maps/props.py [mrow folder] [--nature | --themes]

`--nature` writes only the boulders, bushes, hedges and trees anew, with their textures and those of
the ground, `--themes` only the models of themes.py.
"""

import io
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

import foliage
import glb
import houses
import rocks
import themes
from shapes import Kit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "props"
BOXES = Path(__file__).with_name("boxes.json")
SOIL = Path(__file__).with_name("soil")
SURFACES = ["plaster", "brick", "ashlar", "tiles", "slate", "paint", "iron"]
# Sprigs of leaves and bark, from mrow's trees that use them.
LEAVES = {"leaves-ash": "tree-9", "leaves-oak": "tree-5", "leaves-pine": "tree-2", "leaves-birch": "tree-3", "leaves-willow": "tree-10"}
BARK = {"bark-oak": "tree", "bark-birch": "tree-3"}

# Borrowed models and how they collide. `solid` ones are measured into a few boxes.
BORROWED = {
    "reeds": "decor", "reeds-1": "decor",
    "tall-silo": "solid", "haystack": "solid",
    "hay-wagon": "crush", "trailer": "crush", "tractor": "crush", "field-fence": "crush",
    "garden-fence": "crush", "pole": "crush", "street-lamp": "crush", "rowboat": "crush",
}


def measure(path, most=4):
    """Boxes round what stands between a tank's belly and its roof, and above."""
    found = glb.meshes(path)
    pts = np.vstack([p[t].reshape(-1, 9) for _, _, p, t in found])
    # Sample each triangle, so that big flat faces count too.
    rng = np.random.default_rng(1)
    a, b, c = pts[:, :3], pts[:, 3:6], pts[:, 6:]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    pick = rng.choice(len(area), 60000, p=area / area.sum())
    r, s = np.sqrt(rng.random(60000)), rng.random(60000)
    cloud = (1 - r)[:, None] * a[pick] + (r * (1 - s))[:, None] * b[pick] + (r * s)[:, None] * c[pick]
    low, high = cloud.min(0), cloud.max(0)
    step = max((high - low)[[0, 2]].max() / 40, 0.05)
    body = cloud[cloud[:, 1] > 0.25 * min(high[1], 1.2)]
    ij = ((body[:, [0, 2]] - low[[0, 2]]) / step).astype(int)
    shape = tuple(ij.max(0) + 1)
    top = np.full(shape, -1.0)
    np.maximum.at(top, (ij[:, 0], ij[:, 1]), body[:, 1])
    # Fill the inside: cells with something on both sides, along X or Z.
    filled = top > 0
    for axis in (0, 1):
        fwd = np.maximum.accumulate(filled, axis)
        back = np.flip(np.maximum.accumulate(np.flip(filled, axis), axis), axis)
        filled = filled | (fwd & back)
    # Boxes, largest first, each the largest rectangle still mostly full.
    boxes, left = [], filled.copy()
    whole = filled.sum()
    while len(boxes) < most and left.sum() > 0.06 * whole:
        sums = np.pad(left, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        solid = np.pad(filled, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        best = (0, None)
        for i0 in range(shape[0]):
            for i1 in range(i0 + 1, shape[0] + 1):
                line, all_ = sums[i1] - sums[i0], solid[i1] - solid[i0]
                gain = line[None] - line[:, None]
                full = all_[None] - all_[:, None]
                size = (i1 - i0) * (np.arange(shape[1] + 1)[None] - np.arange(shape[1] + 1)[:, None])
                good = np.where((size > 0) & (full >= 0.86 * size), gain - 0.35 * (size - gain), 0)
                k = good.argmax()
                if good.flat[k] > best[0]:
                    best = (good.flat[k], (i0, i1, *np.unravel_index(k, good.shape)))
        if best[1] is None:
            break
        i0, i1, j0, j1 = best[1]
        left[i0:i1, j0:j1] = False
        tops = top[i0:i1, j0:j1]
        y1 = np.percentile(tops[tops > 0], 75)
        y0 = low[1]
        x0, x1 = low[0] + i0 * step, low[0] + i1 * step
        z0, z1 = low[2] + j0 * step, low[2] + j1 * step
        boxes.append({"center": [round(float(v), 2) for v in ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)], "half": [round(float(v), 2) for v in ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2)], "yaw": 0})
    return boxes


def main():
    words = [a for a in sys.argv[1:] if not a.startswith("--")]
    mrow = Path(words[0] if words else ROOT.parent / "mrow")
    kit = Kit(mrow / "assets/props/town-kit.glb")
    files = {name: tuple(f"textures/{name}_{kind}.jpg" for kind in ("color", "normal", "surface")) for name in [*SURFACES, "rock", "snow"]}
    files |= {name + snow: (f"textures/{name}{snow}.png",) for name in LEAVES for snow in ("", "-snow")}
    files |= {name: (f"textures/{name}_color.jpg", f"textures/{name}_normal.jpg") for name in BARK}
    files["thicket"] = ("textures/thicket.jpg",)
    if "--nature" in sys.argv:
        table = json.loads(BOXES.read_text(encoding="utf-8"))
        nature(mrow)
        plants(kit, files, table, mrow)
        return write(table)
    if "--themes" in sys.argv:
        table = json.loads(BOXES.read_text(encoding="utf-8"))
        themed(kit, files, table)
        return write(table)
    (OUT / "textures").mkdir(parents=True, exist_ok=True)
    for name in SURFACES:
        for kind in ("color", "normal", "surface"):
            image = Image.open(mrow / f"assets/textures/towns/{name}_{kind}.webp").convert("RGB")
            image.save(OUT / f"textures/{name}_{kind}.jpg", quality=90, subsampling=0)
    nature(mrow)
    table = {}
    for name, model in houses.make(kit).items():
        model.save(OUT / f"{name}.glb", files)
        kind = "crush" if name in ("hop-row", "vine-row", "field-wall") else "solid"
        table[name] = {"kind": kind, "boxes": model.boxes}
    for name, how in BORROWED.items():
        shutil.copyfile(mrow / f"assets/props/{name}.glb", OUT / f"{name}.glb")
        low, high = glb.bounds(OUT / f"{name}.glb")
        if how == "decor":
            boxes = []
        elif how == "crush":
            c, h = (low + high) / 2, (high - low) / 2
            boxes = [{"center": [round(float(v), 2) for v in c], "half": [round(float(v), 2) for v in h], "yaw": 0}]
        else:
            boxes = measure(OUT / f"{name}.glb")
        table[name] = {"kind": how, "boxes": boxes}
    plants(kit, files, table, mrow)
    themed(kit, files, table)
    write(table)


def nature(mrow):
    """The textures of stone, snow and leaves, and those the ground is drawn with."""
    ground = ROOT / "assets/ground"
    ground.mkdir(exist_ok=True)
    shutil.copyfile(mrow / "assets/textures/clouds.png", ground / "clouds.png")
    # Layers of 1024 x 1024, one below the other: colour and height, slopes and roughness.
    # The soil is our own; mrow has bark there.
    strips = [Image.open(mrow / "assets/textures" / name) for name in ("ground_albedo.webp", "ground_normal.webp")]
    color, height, normal, rough = (Image.open(SOIL / f"{kind}.jpg") for kind in ("color", "height", "normal", "rough"))
    height = ImageOps.autocontrast(height.convert("L"), cutoff=1)
    strips[0].paste(Image.merge("RGBA", (*color.convert("RGB").split(), height)), (0, 1024))
    strips[1].paste(Image.merge("RGB", (*normal.convert("RGB").split()[:2], rough.convert("L"))), (0, 1024))
    strips[0].save(ground / "ground_albedo.webp", quality=92, alpha_quality=90, exact=True)
    strips[1].save(ground / "ground_normal.webp", quality=92)
    colours, normals = (image.convert("RGB") for image in strips)
    for name, layer in (("rock", 2), ("snow", 4)):
        cut = (0, layer * 1024, 1024, (layer + 1) * 1024)
        colour, n = (np.asarray(image.crop(cut)).astype(float) for image in (colours, normals))
        if name == "rock":
            # Pale and nearly grey: each kind of stone gives it its own colour.
            grey = colour.mean(2, keepdims=True)
            colour = (grey + (colour - grey) * 0.6) * 165 / colour.mean()
            colour = 165 + (colour - 165) * 0.62
        x, y = n[..., 0] / 127.5 - 1, n[..., 1] / 127.5 - 1
        up = np.sqrt(np.clip(1 - x * x - y * y, 0, 1)) * 127.5 + 127.5
        surface = np.stack([np.full(x.shape, 255), 190 + n[..., 2] * 0.25, np.zeros(x.shape)], -1)
        for kind, rows in (("color", colour), ("normal", np.stack([n[..., 0], n[..., 1], up], -1)), ("surface", surface)):
            Image.fromarray(rows.clip(0, 255).astype(np.uint8)).save(OUT / f"textures/{name}_{kind}.jpg", quality=90, subsampling=0)
    pictures(mrow)


def images(path):
    """The pictures inside a glb: of a tree its bark, the bark's normals and its leaves."""
    doc, blob = glb.load(path)
    for image in doc["images"]:
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        yield Image.open(io.BytesIO(blob[start : start + view["byteLength"]]))


def pictures(mrow):
    for name, tree in BARK.items():
        for kind, image in zip(("color", "normal"), images(mrow / f"assets/props/{tree}.glb")):
            image.convert("RGB").resize((512, 512), Image.LANCZOS).save(OUT / f"textures/{name}_{kind}.jpg", quality=88, subsampling=0)
    for name, tree in LEAVES.items():
        leaves = np.asarray(list(images(mrow / f"assets/props/{tree}.glb"))[2].convert("RGBA")).copy()
        Image.fromarray(leaves).save(OUT / f"textures/{name}.png")
        leaves[..., :3] = 205 + leaves[..., :3].mean(2, keepdims=True) * 0.2
        Image.fromarray(leaves).save(OUT / f"textures/{name}-snow.png")
    # The inside of a bush: sprigs over sprigs, the deeper the darker. It tiles.
    rng, side = np.random.default_rng(4), 1024
    inside = Image.new("RGB", (side, side), (16, 24, 10))
    sprig = Image.open(OUT / "textures/leaves-ash.png")
    for i in range(420):
        size = int(rng.uniform(260, 420))
        one = sprig.resize((size, size), Image.LANCZOS).rotate(rng.uniform(0, 360), expand=True)
        dark = 0.22 + 0.6 * i / 420
        r, g, b, a = one.split()
        one = Image.merge("RGB", [c.point(lambda v: int(v * dark)) for c in (r, g, b)])
        x, y = rng.integers(0, side, 2)
        for dx in (0, -side):
            for dy in (0, -side):
                inside.paste(one, (int(x) + dx, int(y) + dy), a.point(lambda v: 255 if v > 127 else 0))
    inside.save(OUT / "textures/thicket.jpg", quality=88)


def stem(path):
    """What a tank must run into to fell a tree."""
    high = float(glb.bounds(path)[1][1])
    return [{"center": [0, round(high * 0.3, 2), 0], "half": [0.3, round(high * 0.3, 2), 0.3], "yaw": 0}]


def plants(kit, files, table, mrow):
    for name in ("rock", *[stone + name for name in rocks.SHAPES for stone in rocks.STONES]):
        table.pop(name, None)
    for name, model in rocks.make(kit).items():
        model.save(OUT / f"{name}.glb", files)
        table[name] = {"kind": "solid", "boxes": model.boxes}
    (OUT / "rock.glb").unlink(missing_ok=True)
    for name, model in foliage.make(kit, mrow / "assets/props").items():
        model.save(OUT / f"{name}.glb", files)
        if model.crown:
            table[name] = {"kind": "crush", "boxes": stem(OUT / f"{name}.glb"), "crown": model.crown}
        else:
            table[name] = {"kind": "crush" if name == "hedge" else "decor", "boxes": model.boxes}


def themed(kit, files, table):
    for name, model in themes.make(kit).items():
        model.save(OUT / f"{name}.glb", files)
        kind, boxes = "solid", model.boxes
        if name in themes.DECOR:
            kind = "decor"
        elif name in themes.CRUSH:
            kind, boxes = "crush", stem(OUT / f"{name}.glb")
        table[name] = {"kind": kind, "boxes": boxes, **({"crown": model.crown} if model.crown else {})}


def write(table):
    for name, entry in table.items():
        low, high = glb.bounds(OUT / f"{name}.glb")
        if name in foliage.HIDES:
            entry["hide"] = foliage.HIDES[name]
        entry["low"], entry["high"] = ([round(float(v), 2) for v in end] for end in (low, high))
    lines = [f"  {json.dumps(name)}: {json.dumps(table[name])}" for name in sorted(table)]
    BOXES.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1e6
    print(f"{len(table)} models, {size:.0f} MB")


if __name__ == "__main__":
    main()
