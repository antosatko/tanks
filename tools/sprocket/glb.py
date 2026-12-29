"""Reads back a glb that `gltf.py` wrote, for the checker and the renders."""

import io
import json
import struct

import numpy as np
from PIL import Image

KINDS = {5121: np.uint8, 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


class Surface:
    """The triangles of one node in one material, in the node's own frame."""

    def __init__(self, node, material, points, normals, colours, uvs, index):
        self.node, self.material, self.index = node, material, index
        self.points, self.normals, self.colours, self.uvs = points, normals, colours, uvs


class Model:
    def __init__(self, path):
        raw = path.read_bytes()
        magic, version, total, size = struct.unpack("<4sIII", raw[:16])
        if magic != b"glTF" or version != 2 or total != len(raw):
            raise ValueError("not a whole glb file")
        self.data, self.blob = json.loads(raw[20 : 20 + size]), raw[28 + size :]
        self.nodes, self.parents, self.at = {}, {}, {}
        self.surfaces = []
        for root in self.data["scenes"][self.data["scene"]]["nodes"]:
            self._walk(root, None, np.eye(4))

    def _walk(self, index, parent, above):
        node = self.data["nodes"][index]
        name, at = node["name"], np.eye(4)
        x, y, z, w = node.get("rotation", (0, 0, 0, 1))
        at[:3, :3] = [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
        at[:3, 3] = node.get("translation", (0, 0, 0))
        self.nodes[name], self.parents[name], self.at[name] = node, parent, above @ at
        if "mesh" in node:
            for primitive in self.data["meshes"][node["mesh"]]["primitives"]:
                read = [self.array(primitive["attributes"][k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0")]
                read[2] = read[2][:, :3] / 255
                material = self.data["materials"][primitive["material"]]["name"]
                self.surfaces.append(Surface(name, material, *read, self.array(primitive["indices"]).reshape(-1, 3).astype(int)))
        for child in node.get("children", ()):
            self._walk(child, name, self.at[name])

    def array(self, index):
        about = self.data["accessors"][index]
        view = self.data["bufferViews"][about["bufferView"]]
        wide = WIDE[about["type"]]
        out = np.frombuffer(self.blob, KINDS[about["componentType"]], about["count"] * wide, view["byteOffset"])
        return out.reshape(-1, wide) if wide > 1 else out

    def textures(self, material):
        """The colour, normals, material and masks of a material, or None."""
        about = next((m for m in self.data["materials"] if m["name"] == material), {})
        look = about.get("pbrMetallicRoughness", {})
        if "baseColorTexture" not in look:
            return None
        out = []
        for use in (look["baseColorTexture"], about["normalTexture"], look["metallicRoughnessTexture"], about["occlusionTexture"]):
            view = self.data["bufferViews"][self.data["images"][self.data["textures"][use["index"]]["source"]]["bufferView"]]
            out.append(Image.open(io.BytesIO(self.blob[view["byteOffset"] : view["byteOffset"] + view["byteLength"]])).convert("RGB"))
        return out

    def world(self, surface):
        """A surface's points and normals where the tank stands at rest."""
        at = self.at[surface.node]
        return surface.points @ at[:3, :3].T + at[:3, 3], surface.normals @ at[:3, :3].T
