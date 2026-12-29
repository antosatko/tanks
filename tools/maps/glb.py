"""Reads and writes the little of binary glTF that the map tools need."""

import json
import math
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np

COMPONENTS = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load(path):
    """The JSON part and the binary part of a glb."""
    data = Path(path).read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20 : 20 + length]), data[28 + length :]


def accessor(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    kind, width = np.dtype(COMPONENTS[acc["componentType"]]), WIDTH[acc["type"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride", kind.itemsize * width)
    rows = np.ndarray((acc["count"], width), kind, blob, start, (stride, kind.itemsize))
    return np.array(rows)


def _matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    turn = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    out = np.eye(4)
    out[:3, :3] = turn * np.array(node.get("scale", [1, 1, 1]))
    out[:3, 3] = node.get("translation", [0, 0, 0])
    return out


def meshes(path):
    """(node name, material name, points in the model's frame, triangles) per primitive."""
    doc, blob = load(path)
    found = []

    def visit(index, above):
        node = doc["nodes"][index]
        here = above @ _matrix(node)
        if "mesh" in node:
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                pts = accessor(doc, blob, prim["attributes"]["POSITION"]).astype(float)
                pts = pts @ here[:3, :3].T + here[:3, 3]
                tris = accessor(doc, blob, prim["indices"]).reshape(-1, 3)
                name = doc["materials"][prim["material"]].get("name", "") if "material" in prim else ""
                found.append((node.get("name", ""), name, pts, tris))
        for child in node.get("children", []):
            visit(child, here)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(root, np.eye(4))
    return found


def bounds(path):
    pts = np.vstack([m[2] for m in meshes(path)])
    return pts.min(0), pts.max(0)


@lru_cache(None)
def foot(path):
    """The rim of what a model stands on: its lowest points in 24 directions, in its own frame."""
    p = np.vstack([m[2] for m in meshes(path)])
    p = p[p[:, 1] < min(0.6, p[:, 1].min() + 2.2)]
    r, k = np.hypot(p[:, 0], p[:, 2]), np.floor(np.arctan2(p[:, 2], p[:, 0]) / math.tau * 24).astype(int)
    rim = []
    for way in np.unique(k):
        mine = k == way
        q = p[mine & (r > r[mine].max() * 0.9)]
        rim.append(q[q[:, 1].argmin()])
    return np.array(rim)


def write(path, prims, images):
    """Writes one mesh. `prims`: material name -> dict of pos, normal, uv, colour (linear
    rgb), tris. `images`: material name -> (colour, normal, surface) paths beside the glb, the
    last of which may be missing, or None."""
    doc = {
        "asset": {"version": "2.0", "generator": "tools/maps/glb.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": Path(path).stem}],
        "meshes": [{"primitives": []}], "materials": [], "accessors": [], "bufferViews": [],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "images": [], "textures": [],
    }
    blob = bytearray()

    def store(rows, kind, component, target, **more):
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": rows.nbytes, "target": target})
        doc["accessors"].append({"bufferView": len(doc["bufferViews"]) - 1, "componentType": component, "count": len(rows) if rows.ndim > 1 else rows.size, "type": kind, **more})
        blob.extend(rows.tobytes())
        blob.extend(b"\0" * (-len(blob) % 4))
        return len(doc["accessors"]) - 1

    def texture(uri):
        doc["images"].append({"uri": uri})
        doc["textures"].append({"sampler": 0, "source": len(doc["images"]) - 1})
        return {"index": len(doc["textures"]) - 1}

    for name, prim in prims.items():
        pos = np.asarray(prim["pos"], np.float32)
        colour = np.ones((len(pos), 4))
        colour[:, :3] = prim["colour"]
        attributes = {
            "POSITION": store(pos, "VEC3", 5126, 34962, min=pos.min(0).tolist(), max=pos.max(0).tolist()),
            "NORMAL": store(np.asarray(prim["normal"], np.float32), "VEC3", 5126, 34962),
            "TEXCOORD_0": store(np.asarray(prim["uv"], np.float32), "VEC2", 5126, 34962),
            "COLOR_0": store((colour.clip(0, 1) * 65535).astype(np.uint16), "VEC4", 5123, 34962, normalized=True),
        }
        tris = np.asarray(prim["tris"], np.uint32).reshape(-1)
        # Leaves bring both their sides; boulders have no inside.
        look = {"name": name, "doubleSided": name not in ("rock", "snow", "thicket") and not name.startswith("leaves")}
        if name.startswith("leaves"):
            look |= {"alphaMode": "MASK", "alphaCutoff": 0.5}
        if name.startswith("leaves") or name == "thicket":
            look["pbrMetallicRoughness"] = {"baseColorTexture": texture(images[name][0]), "metallicFactor": 0, "roughnessFactor": 0.9}
        elif images.get(name):
            colour_file, normal_file, *surface = images[name]
            look["pbrMetallicRoughness"] = {"baseColorTexture": texture(colour_file), "metallicFactor": 0}
            if surface:
                look["pbrMetallicRoughness"]["metallicRoughnessTexture"] = texture(surface[0])
            look["normalTexture"] = texture(normal_file)
        else:
            look["pbrMetallicRoughness"] = {"metallicFactor": 0, "roughnessFactor": 0.25}
        doc["materials"].append(look)
        doc["meshes"][0]["primitives"].append({"attributes": attributes, "indices": store(tris, "SCALAR", 5125, 34963), "material": len(doc["materials"]) - 1})
    for key in ("images", "textures"):
        if not doc[key]:
            del doc[key]
    doc["buffers"] = [{"byteLength": len(blob)}]
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    total = 12 + 8 + len(head) + 8 + len(blob)
    Path(path).write_bytes(
        struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob)
    )
