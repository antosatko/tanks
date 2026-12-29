"""Draws the maps from above into docs/maps/<id>.png.

Usage: python tools/maps/draw.py [map id ...]
"""

import importlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates

import vision
from world import ASSETS, World

OUT = Path(__file__).resolve().parents[2] / "docs" / "maps"
SIDE = 1500
GROUND = {"grass": (122, 146, 84), "dirt": (164, 136, 98), "road": (120, 118, 116), "cobble": (160, 152, 142), "field": (172, 160, 92), "rock": (150, 146, 140)}
TEAMS = [(40, 90, 220), (210, 50, 40)]
ROUTES = [(255, 214, 0), (255, 120, 0), (190, 60, 220), (0, 190, 200), (255, 90, 150), (240, 240, 240)]


def draw(id):
    w = World(id)
    n = w.map["size"]
    at = np.mgrid[0:SIDE, 0:SIDE] * (n - 1) / (SIDE - 1)
    h = map_coordinates(w.heights, at, order=1)
    kinds = w.kinds[np.rint(at[0]).astype(int), np.rint(at[1]).astype(int)]
    rgb = np.array([GROUND[k] for k in w.map["ground"]["kinds"]], float)[kinds]
    m = 2 * w.half / SIDE
    gz, gx = np.gradient(h, m)
    light = (1 + 2.2 * (gx * 0.6 + gz * 0.6)) / np.sqrt(1 + (2 * gx) ** 2 + (2 * gz) ** 2)
    rgb *= np.clip(light, 0.35, 1.4)[..., None]
    rgb += ((h - h.mean()) * 1.6)[..., None]
    steep = np.hypot(gx, gz) > math.tan(math.radians(30))
    rgb[steep] = rgb[steep] * 0.5 + np.array([120, 40, 20]) * 0.5
    lines = np.floor(h / 2.5)
    edge = (lines != np.roll(lines, 1, 0)) | (lines != np.roll(lines, 1, 1))
    rgb[edge] *= 0.82
    if w.map["water"] is not None:
        wet, deep = h < w.map["water"], h < w.map["water"] - 1.2
        rgb[wet] = rgb[wet] * 0.3 + np.array([70, 130, 170]) * 0.7
        rgb[deep] = (40, 80, 130)
    img = Image.fromarray(rgb.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img, "RGBA")
    spot = lambda x, z: ((x + w.half) / m, (z + w.half) / m)

    def shape(o, b):
        c, s = math.cos(math.radians(o["yaw"])), math.sin(math.radians(o["yaw"]))
        t = math.radians(b["yaw"])
        out = []
        for a, e in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x, z = a * b["half"][0], e * b["half"][2]
            x, z = x * math.cos(t) + z * math.sin(t) + b["center"][0], -x * math.sin(t) + z * math.cos(t) + b["center"][2]
            x, z = x * o["scale"], z * o["scale"]
            out.append(spot(o["pos"][0] + x * c + z * s, o["pos"][2] - x * s + z * c))
        return out

    for o in w.map["objects"]:
        name = o["model"][6:-4]
        if o["kind"] != "solid":
            if "tree" in name:
                x, y = spot(o["pos"][0], o["pos"][2])
                r = 2.4 * o["scale"] / m
                d.ellipse((x - r, y - r, x + r, y + r), fill=(44, 84, 40, 190))
            elif o["kind"] == "crush":
                d.polygon(shape(o, o["boxes"][0]), fill=(70, 120, 40, 255) if "hop" in name or "hedge" in name else (110, 80, 50, 255))
    for o in w.map["objects"]:
        if o["kind"] == "solid":
            for b in sorted(o["boxes"], key=lambda b: b["center"][1]):
                tall = (b["center"][1] + b["half"][1]) * o["scale"]
                shade = int(min(60 + tall * 9, 235))
                d.polygon(shape(o, b), fill=(shade, int(shade * 0.5), int(shade * 0.4), 255) if "rock" not in o["model"] and "granite" not in o["model"] else (95, 95, 100, 255), outline=(30, 20, 20, 255))
    for i, route in enumerate(w.map["routes"]):
        d.line([spot(*p) for p in route["points"]], fill=ROUTES[i % len(ROUTES)] + (170,), width=4)
    # Hidden firing spots, in the colour of the team whose side they lie on.
    for _, side, a, b in getattr(importlib.import_module(id), "ANGLES", []):
        colour = (240, 240, 240) if side is None else TEAMS[side]
        x, y = spot(*a)
        d.line((x, y, *spot(*b)), fill=colour + (200,), width=2)
        d.rectangle((x - 6, y - 6, x + 6, y + 6), fill=colour + (255,), outline=(0, 0, 0, 255))
    places = json.loads(vision.PLACES.read_text(encoding="utf-8")).get(id, []) if vision.PLACES.exists() else []
    for q in places:
        colour = TEAMS[q["team"]]
        x, y = spot(*q["spot"])
        d.line((x, y, *spot(*q["target"])), fill=(255, 255, 255, 150), width=2)
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=colour + (255,), outline=(255, 255, 255, 255), width=3)
        for b in vision.ahead(q)[0]:
            bx, by = spot(*b)
            d.ellipse((bx - 5, by - 5, bx + 5, by + 5), fill=(20, 70, 20, 255))
    for colour, team in zip(TEAMS, w.map["teams"]):
        x, y = spot(*team["base"]["pos"])
        r = team["base"]["radius"] / m
        d.ellipse((x - r, y - r, x + r, y + r), outline=colour + (255,), width=4)
        for s in team["spawns"]:
            x, y = spot(*s["pos"])
            a = math.radians(s["yaw"])
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=colour + (255,))
            d.line((x, y, x - math.sin(a) * 14, y - math.cos(a) * 14), fill=colour + (255,), width=3)
    try:
        font = ImageFont.truetype("arial.ttf", 20)
    except OSError:
        font = ImageFont.load_default(20)
    d.rectangle((10, 10, 330, 46 + 26 * len(w.map["routes"])), fill=(255, 255, 255, 210))
    d.text((20, 14), f"{w.map['name']}, {2 * w.half:.0f} m", fill=(0, 0, 0), font=font)
    for i, route in enumerate(w.map["routes"]):
        d.line((20, 52 + 26 * i, 50, 52 + 26 * i), fill=ROUTES[i % len(ROUTES)], width=6)
        d.text((60, 40 + 26 * i), route["name"], fill=(0, 0, 0), font=font)
    d.line((SIDE - 30 - 100 / m, SIDE - 30, SIDE - 30, SIDE - 30), fill=(0, 0, 0), width=5)
    d.text((SIDE - 30 - 100 / m, SIDE - 58), "100 m", fill=(0, 0, 0), font=font)
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / f"{id}.png")


if __name__ == "__main__":
    wanted = sys.argv[1:] or json.loads((ASSETS / "maps" / "index.json").read_text())
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(draw, wanted))
