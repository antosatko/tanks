"""Writes a glb: nodes with meshes of vertex-coloured triangles."""

import json
import struct

import numpy as np
from scipy.spatial.transform import Rotation

# Paint shows from behind too: many of the plates are open sheets. Its textures and
# those of the tracks say how rough and how much of a metal they are.
def _look(rough, metal, first=None):
    look = {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": metal, "roughnessFactor": rough}
    if first is None:
        return {"pbrMetallicRoughness": look}
    look |= {"baseColorTexture": {"index": first}, "metallicRoughnessTexture": {"index": first + 2}}
    return {"pbrMetallicRoughness": look, "normalTexture": {"index": first + 1}, "occlusionTexture": {"index": first + 3}}


MATERIALS = {"paint": _look(1, 1, 4), "metal": _look(1, 1, 0), "glass": _look(0.08, 0.0)}
IMAGES = ("colour", "normal", "material", "masks")


class File:
    def __init__(self, track, skin):
        """The images of the tracks and those of all else, JPEGs in the order of `IMAGES`."""
        self.blob, self.views, self.accessors = bytearray(), [], []
        self.meshes, self.nodes, self.names = [], [], {}
        self.images = [self._view(i) for i in (*track, *skin)]

    def _view(self, data, target=None):
        self.blob += bytes(-len(self.blob) % 4)
        self.views.append({"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(data)} | ({"target": target} if target else {}))
        self.blob += data
        return len(self.views) - 1

    def _accessor(self, array, kind, code, target, **more):
        self.accessors.append({"bufferView": self._view(array.tobytes(), target), "componentType": code, "count": len(array), "type": kind} | more)
        return len(self.accessors) - 1

    def mesh(self, name, surfaces):
        """`surfaces` maps a material to (points, normals, linear colours with alpha, uvs), each
        by triangle and corner. Returns the mesh's index and its triangles."""
        primitives, count = [], 0
        for material, (points, normals, colours, uvs) in surfaces.items():
            if not len(points):
                continue
            count += len(points)
            shade = (np.clip(colours, 0, 1) * 255).round().astype(np.uint8)
            columns = [np.array(c, "<f4", order="C").reshape(-1, n) for c, n in ((points.round(5), 3), (normals.round(3), 3), (uvs, 2))]
            raw = np.concatenate([c.view(np.uint8).reshape(len(c), -1) for c in columns] + [shade.reshape(-1, 4)], axis=1)
            _, first, index = np.unique(np.ascontiguousarray(raw).view(f"V{raw.shape[1]}").ravel(), return_index=True, return_inverse=True)
            order = np.argsort(first)  # Keep the corners in the order they were made.
            place = np.empty_like(order)
            place[order] = np.arange(len(order))
            index, first = place[index.ravel()], first[order]
            points, normals, uvs, shade = columns[0][first], columns[1][first], columns[2][first], shade.reshape(-1, 4)[first]
            size = np.linalg.norm(normals, axis=1, keepdims=True)
            normals = np.where(size > 1e-6, normals / np.maximum(size, 1e-6), [0, 1, 0]).astype("<f4")
            small = len(points) < 65536
            attributes = {
                "POSITION": self._accessor(points, "VEC3", 5126, 34962, min=points.min(axis=0).tolist(), max=points.max(axis=0).tolist()),
                "NORMAL": self._accessor(normals, "VEC3", 5126, 34962),
                "TEXCOORD_0": self._accessor(uvs, "VEC2", 5126, 34962),
                "COLOR_0": self._accessor(shade, "VEC4", 5121, 34962, normalized=True),
            }
            indices = self._accessor(index.astype("<u2" if small else "<u4"), "SCALAR", 5123 if small else 5125, 34963)
            primitives.append({"attributes": attributes, "indices": indices, "material": list(MATERIALS).index(material)})
        self.meshes.append({"name": name, "primitives": primitives})
        return len(self.meshes) - 1, count

    def node(self, name, parent=None, at=(0, 0, 0), mesh=None, turn=0.0):
        """`turn` is about +Y in degrees."""
        node = {"name": name}
        if any(at):
            node["translation"] = [round(float(v), 5) for v in at]
        if turn:
            node["rotation"] = [0, float(np.sin(np.radians(turn) / 2)), 0, round(float(np.cos(np.radians(turn) / 2)), 9)]
        if mesh is not None:
            node["mesh"] = mesh
        self.names[name] = len(self.nodes)
        self.nodes.append(node)
        if parent:
            self.nodes[self.names[parent]].setdefault("children", []).append(self.names[name])

    def mark(self, name, parent, at, axes, size):
        """An empty node: a place for a mark, its X to the right as one reads it and its
        Z out of the armour."""
        turn = Rotation.from_matrix(np.array(axes).T).as_quat().round(6).tolist()
        self.node(name, parent, at)
        self.nodes[-1] |= {"rotation": turn, "scale": [round(float(v), 3) for v in size]}

    def write(self, path):
        used = [{"name": name, "doubleSided": name == "paint"} | look for name, look in MATERIALS.items()]
        document = {
            "asset": {"version": "2.0", "generator": "tools/sprocket"},
            "scene": 0, "scenes": [{"nodes": [0]}], "nodes": self.nodes, "meshes": self.meshes, "materials": used,
            "textures": [{"source": i, "sampler": i // 4} for i in range(8)],
            "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": wrap, "wrapT": 33071} for wrap in (10497, 33071)],
            "images": [{"bufferView": view, "mimeType": "image/jpeg", "name": f"{('track', 'skin')[i // 4]}-{IMAGES[i % 4]}"} for i, view in enumerate(self.images)],
            "accessors": self.accessors, "bufferViews": self.views, "buffers": [{"byteLength": len(self.blob)}],
        }
        text = json.dumps(document, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        blob = bytes(self.blob) + bytes(-len(self.blob) % 4)
        total = 28 + len(text) + len(blob)
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
