"""Uniform tank scaling for the workbench's JSON and GLB assets."""
from __future__ import annotations

import json
import math
import struct
from copy import deepcopy
from typing import Any


def check_factor(factor: Any) -> float:
    if isinstance(factor, bool) or not isinstance(factor, (int, float)) or not math.isfinite(factor):
        raise ValueError("Scale factor must be a finite number")
    factor = float(factor)
    if not 0.05 <= factor <= 20:
        raise ValueError("Scale factor must be between 0.05 and 20")
    return factor


def scaled_vector(values: list[float], factor: float) -> list[float]:
    return [value * factor for value in values]


def scale_tank_shape(shape: dict, factor: float) -> dict:
    """Scale every length in the shape about the model's ground origin.

    Stats are deliberately not touched. Gun calibre, propellant and barrel are
    length-valued shape properties too, so they scale with the visible model;
    the stats JSON is not recalculated and should be reviewed afterwards.
    """
    factor = check_factor(factor)
    out = deepcopy(shape)
    out["bounds"]["min"] = scaled_vector(out["bounds"]["min"], factor)
    out["bounds"]["max"] = scaled_vector(out["bounds"]["max"], factor)
    for key in ("gauge", "width", "length"):
        out["tracks"][key] *= factor
    for turret in out.get("turrets", []):
        turret["pos"] = scaled_vector(turret["pos"], factor)
    for gun in out.get("guns", []):
        gun["pos"] = scaled_vector(gun["pos"], factor)
        gun["muzzle"] = scaled_vector(gun["muzzle"], factor)
        for key in ("caliber", "propellant", "barrel"):
            if key in gun:
                gun[key] *= factor
    for group in out.get("armor", []):
        group["points"] = [scaled_vector(point, factor) for point in group["points"]]
        for tri in group["tris"]:
            tri[3] *= factor
    for module in out.get("modules", []):
        module["min"] = scaled_vector(module["min"], factor)
        module["max"] = scaled_vector(module["max"], factor)
    return out


def scale_glb_bytes(raw: bytes, factor: float) -> bytes:
    """Scale GLB positions and node translations without changing its layout.

    Uniform scaling leaves normals, rotations, UVs, colours and indices alone.
    Accessor min/max values are updated as well. The operation is in-memory;
    the caller decides how to atomically replace the asset and make a backup.
    """
    factor = check_factor(factor)
    if len(raw) < 28:
        raise ValueError("GLB is too short")
    magic, version, total = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2 or total != len(raw):
        raise ValueError("not a whole glTF 2.0 GLB")
    json_length, json_kind = struct.unpack_from("<I4s", raw, 12)
    json_start, json_end = 20, 20 + json_length
    if json_kind != b"JSON" or json_end + 8 > len(raw):
        raise ValueError("GLB has no valid JSON chunk")
    bin_length, bin_kind = struct.unpack_from("<I4s", raw, json_end)
    bin_start = json_end + 8
    if bin_kind != b"BIN\x00" or bin_start + bin_length != len(raw):
        raise ValueError("GLB has no valid BIN chunk")
    document = json.loads(raw[json_start:json_end])
    blob = bytearray(raw[bin_start:bin_start + bin_length])

    for node in document.get("nodes", []):
        if "translation" in node:
            node["translation"] = scaled_vector(node["translation"], factor)
        if "matrix" in node:
            # glTF matrices are column-major; translation is the last column.
            for index in (12, 13, 14):
                node["matrix"][index] *= factor

    scaled_accessors = set()

    def scale_position(accessor_index: int) -> None:
        if accessor_index in scaled_accessors:
            return
        scaled_accessors.add(accessor_index)
        accessor = document["accessors"][accessor_index]
        if accessor.get("componentType") != 5126 or accessor.get("type") != "VEC3":
            raise ValueError("POSITION accessor is not float VEC3")
        view = document["bufferViews"][accessor["bufferView"]]
        if view.get("buffer", 0) != 0:
            raise ValueError("POSITION accessor is outside the GLB BIN chunk")
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        stride = view.get("byteStride", 12)
        if stride < 12:
            raise ValueError("POSITION accessor has an invalid byte stride")
        for index in range(accessor["count"]):
            offset = start + index * stride
            values = struct.unpack_from("<3f", blob, offset)
            struct.pack_into("<3f", blob, offset, *(value * factor for value in values))
        for key in ("min", "max"):
            if key in accessor:
                accessor[key] = scaled_vector(accessor[key], factor)

    for mesh in document.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            scale_position(primitive["attributes"]["POSITION"])
            for target in primitive.get("targets", []):
                if "POSITION" in target:
                    scale_position(target["POSITION"])

    encoded = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    encoded += b" " * (-len(encoded) % 4)
    # The BIN chunk's byte length does not change; preserve its existing padding.
    output = struct.pack("<4sII", b"glTF", 2, 28 + len(encoded) + len(blob))
    output += struct.pack("<I4s", len(encoded), b"JSON") + encoded
    output += struct.pack("<I4s", len(blob), b"BIN\x00") + bytes(blob)
    return output
