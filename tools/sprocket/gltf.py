"""Writes a glb: nodes with meshes of vertex-coloured triangles."""

import json
import struct

import numpy as np

# Paint shows from behind too: many of the plates are open sheets.
MATERIALS = {
    "paint": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.05, "roughnessFactor": 0.78},
    "metal": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.55, "roughnessFactor": 0.55, "baseColorTexture": {"index": 0}},
    "rubber": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.95},
    "glass": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.1, "roughnessFactor": 0.12},
}


class File:
    def __init__(self, texture, skin=None):
        self.blob, self.views, self.accessors = bytearray(), [], []
        self.meshes, self.nodes, self.names = [], [], {}
        self.texture = self._view(texture)
        self.skin = skin and self._view(skin)  # The baked paint, a JPEG.

    def _view(self, data, target=None):
        self.blob += bytes(-len(self.blob) % 4)
        self.views.append({"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(data)} | ({"target": target} if target else {}))
        self.blob += data
        return len(self.views) - 1

    def _accessor(self, array, kind, code, target, **more):
        self.accessors.append({"bufferView": self._view(array.tobytes(), target), "componentType": code, "count": len(array), "type": kind} | more)
        return len(self.accessors) - 1

    def mesh(self, name, surfaces):
        """`surfaces` maps a material to (points, normals, linear colours, uvs), each
        by triangle and corner. Returns the mesh's index and its triangles."""
        primitives, count = [], 0
        for material, (points, normals, colours, uvs) in surfaces.items():
            if not len(points):
                continue
            count += len(points)
            shade = np.concatenate([np.clip(colours, 0, 1) * 255, np.full((*colours.shape[:2], 1), 255)], axis=2).round().astype(np.uint8)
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

    def write(self, path):
        used = [{"name": name, "pbrMetallicRoughness": look, "doubleSided": name == "paint"} for name, look in MATERIALS.items()]
        document = {
            "asset": {"version": "2.0", "generator": "tools/sprocket"},
            "scene": 0, "scenes": [{"nodes": [0]}], "nodes": self.nodes, "meshes": self.meshes, "materials": used,
            "textures": [{"source": 0, "sampler": 0}], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 33071}],
            "images": [{"bufferView": self.texture, "mimeType": "image/png", "name": "track"}],
            "accessors": self.accessors, "bufferViews": self.views, "buffers": [{"byteLength": len(self.blob)}],
        }
        if self.skin is not None:
            document["textures"].append({"source": 1, "sampler": 1})
            document["samplers"].append({"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071})
            document["images"].append({"bufferView": self.skin, "mimeType": "image/jpeg", "name": "skin"})
            for material in used:
                if material["name"] == "paint":
                    material["pbrMetallicRoughness"] = material["pbrMetallicRoughness"] | {"baseColorTexture": {"index": 1}}
        text = json.dumps(document, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        blob = bytes(self.blob) + bytes(-len(self.blob) % 4)
        total = 28 + len(text) + len(blob)
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
