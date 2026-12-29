"""Pictures of the tanks for the garage: `assets/tanks/thumbs/<id>.webp`, with
nothing behind the tank.

Usage:
  python tools/sprocket/thumbs.py            every tank in index.json
  python tools/sprocket/thumbs.py missing    only those without a picture, or with one older than the model
  python tools/sprocket/thumbs.py <id> ...   these

Needs what render.py needs: numpy, Pillow and moderngl.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

import render

FOLDER = render.TANKS / "thumbs"
SIZE = 384, 240
WORKERS = 4
SKY = np.array([0.70, 0.75, 0.80]) * 255  # What the studio clears to, with no alpha.


def _nothing(points):
    """Stands in for the studio's floor: one triangle without a surface."""
    middle = points.mean(axis=0)
    return np.tile(middle, (1, 3, 1)), np.tile([0, 1.0, 0], (3, 1)), np.zeros((3, 3)), np.zeros((3, 2)), 0.0, None


def picture(studio, id_):
    studio.shoot(render.drawn(id_), 38, 16)
    raw = np.frombuffer(studio.plain.read(components=4), "u1").reshape(studio.size[1], studio.size[0], 4)[::-1].astype(float)
    cover = raw[..., 3:] / 255
    # At the edges the tank is mixed with the sky: takes that out again.
    colour = np.where(cover > 0, (raw[..., :3] - (1 - cover) * SKY) / np.maximum(cover, 1 / 255), 0)
    # Shrunk with its colours weighted by alpha, so that no edge turns dark.
    small = [Image.fromarray(c.astype("f4")).resize(SIZE, Image.LANCZOS) for c in np.moveaxis(np.concatenate([colour.clip(0, 255) * cover, raw[..., 3:]], axis=2), 2, 0)]
    out = np.stack([np.asarray(c) for c in small], axis=2).clip(0, 255)
    out[..., :3] = out[..., :3] / np.maximum(out[..., 3:] / 255, 1 / 255)
    return Image.fromarray(out.clip(0, 255).astype("u1"), "RGBA")


def some(ids):
    """The pictures of these tanks, in a process with a studio of its own."""
    render._floor = _nothing
    studio = render.Studio(SIZE[0] * 2, SIZE[1] * 2)
    for id_ in ids:
        picture(studio, id_).save(FOLDER / f"{id_}.webp", quality=86, method=6)


def main():
    names = sys.argv[1:]
    every = json.loads((render.TANKS / "index.json").read_text(encoding="utf-8"))
    old = lambda i: not (FOLDER / f"{i}.webp").exists() or (FOLDER / f"{i}.webp").stat().st_mtime < (render.TANKS / f"{i}.glb").stat().st_mtime
    ids = [i for i in every if old(i)] if names == ["missing"] else names or every
    FOLDER.mkdir(exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        list(pool.map(some, [ids[k::WORKERS] for k in range(WORKERS) if ids[k::WORKERS]]))
    print(f"{len(ids)} pictures in {FOLDER}")


if __name__ == "__main__":
    main()
