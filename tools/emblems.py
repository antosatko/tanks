"""Draws the emblems for tanks: python tools/emblems.py

Writes assets/emblems/<id>.png and index.json. All shapes are made here.
"""

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 256
BIG = SIZE * 4  # drawn larger, then shrunk, for smooth edges
OUT = Path(__file__).parent.parent / "assets" / "emblems"
WHITE, BLACK = (232, 230, 220), (30, 31, 30)
RED, YELLOW, BLUE, GREEN = (168, 44, 36), (222, 172, 52), (44, 76, 122), (62, 104, 58)


def at(x, y):
    """From -1..1 with y up to pixels."""
    return ((x * 0.94 + 1) * BIG / 2, (1 - y * 0.94) * BIG / 2)


def poly(d, points, color):
    d.polygon([at(*p) for p in points], fill=color)


def disc(d, x, y, r, color):
    (x0, y0), (x1, y1) = at(x - r, y + r), at(x + r, y - r)
    d.ellipse([x0, y0, x1, y1], fill=color)


def round_about(n, r, start=90.0):
    return [
        (r * math.cos(math.radians(start + i * 360 / n)), r * math.sin(math.radians(start + i * 360 / n)))
        for i in range(n)
    ]


def turned(points, degrees, by=(0, 0)):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [(x * c - y * s + by[0], x * s + y * c + by[1]) for x, y in points]


def shield(scale):
    low = [(0.8 * math.cos(math.radians(a)) , -0.1 + 0.9 * math.sin(math.radians(a))) for a in range(0, -181, -6)]
    return [(x * scale, y * scale) for x, y in [(-0.8, 0.9), (0.8, 0.9)] + low]


def lightning(d):
    disc(d, 0, 0, 1, BLACK)
    poly(d, [(0.2, 0.85), (-0.45, -0.1), (-0.05, -0.1), (-0.2, -0.85), (0.45, 0.15), (0.05, 0.15)], YELLOW)


def chevrons(d):
    poly(d, shield(1.08), WHITE)
    poly(d, shield(0.96), RED)
    for y in (0.4, -0.05, -0.5):
        w = 0.62 if y > -0.4 else 0.45
        poly(d, [(-w, y - 0.12), (0, y + 0.22), (w, y - 0.12), (w, y - 0.32), (0, y + 0.02), (-w, y - 0.32)], WHITE)


def paw(d):
    disc(d, 0, 0, 1, GREEN)
    for x, y, r in [(-0.52, 0.12, 0.17), (-0.2, 0.46, 0.19), (0.2, 0.46, 0.19), (0.52, 0.12, 0.17)]:
        disc(d, x, y, r, WHITE)
    for x, y, r in [(0, -0.18, 0.3), (-0.24, -0.38, 0.22), (0.24, -0.38, 0.22)]:
        disc(d, x, y, r, WHITE)


def clover(d):
    disc(d, 0, 0, 1, WHITE)
    poly(d, [(-0.05, 0), (0.05, 0), (0.3, -0.95), (0.16, -0.98)], GREEN)
    for x, y in round_about(4, 0.44, 45):
        disc(d, x, y, 0.4, GREEN)
    for x, y in round_about(4, 0.3, 45):
        poly(d, turned([(-0.03, 0), (0.03, 0), (0.01, 0.55), (-0.01, 0.55)], math.degrees(math.atan2(y, x)) - 90), WHITE)


def sun(d):
    for i in range(12):
        poly(d, turned([(-0.13, 0.55), (0.13, 0.55), (0, 1)], i * 30), YELLOW)
    disc(d, 0, 0, 0.56, YELLOW)
    disc(d, 0, 0, 0.44, RED)


def hedgehog(d):
    """The steel obstacle of the Czechoslovak border."""
    disc(d, 0, 0, 1, WHITE)
    disc(d, 0, 0, 0.88, BLUE)
    for a in (28, -28, 90):
        poly(d, turned([(-0.09, -0.74), (0.09, -0.74), (0.09, 0.74), (-0.09, 0.74)], a), WHITE)


def cogwheel(d):
    for i in range(8):
        poly(d, turned([(-0.2, 0.6), (0.2, 0.6), (0.14, 1), (-0.14, 1)], i * 45), YELLOW)
    disc(d, 0, 0, 0.74, YELLOW)
    disc(d, 0, 0, 0.46, BLACK)
    poly(d, round_about(6, 0.3), WHITE)


def arrow(d):
    poly(d, [(0, 1), (0.75, 0.15), (0.3, 0.15), (0.3, -0.35), (-0.3, -0.35), (-0.3, 0.15), (-0.75, 0.15)], WHITE)
    poly(d, [(-0.3, -0.5), (0.3, -0.5), (0.3, -0.66), (-0.3, -0.66)], WHITE)
    poly(d, [(-0.3, -0.81), (0.3, -0.81), (0.3, -0.97), (-0.3, -0.97)], WHITE)


def anchor(d):
    disc(d, 0, 0, 1, BLUE)
    disc(d, 0, 0.56, 0.2, WHITE)
    disc(d, 0, 0.56, 0.09, BLUE)
    poly(d, [(-0.07, 0.4), (0.07, 0.4), (0.07, -0.7), (-0.07, -0.7)], WHITE)
    poly(d, [(-0.35, 0.26), (0.35, 0.26), (0.35, 0.13), (-0.35, 0.13)], WHITE)
    outer = [(0.62 * math.cos(math.radians(a)), -0.1 + 0.62 * math.sin(math.radians(a))) for a in range(200, 341, 5)]
    inner = [(0.47 * math.cos(math.radians(a)), -0.06 + 0.5 * math.sin(math.radians(a))) for a in range(340, 199, -5)]
    poly(d, outer + inner, WHITE)
    for s in (-1, 1):
        poly(d, [(s * 0.7, -0.05), (s * 0.68, -0.42), (s * 0.36, -0.3)], WHITE)


def cat(d):
    disc(d, 0, 0, 1, YELLOW)
    for s in (-1, 1):
        poly(d, [(s * 0.6, 0.72), (s * 0.12, 0.36), (s * 0.58, 0.0)], BLACK)
    disc(d, 0, -0.08, 0.58, BLACK)
    for s in (-1, 1):
        poly(d, [(s * 0.1, -0.02), (s * 0.28, 0.14), (s * 0.44, 0.04), (s * 0.26, -0.06)], YELLOW)
        for y in (-0.24, -0.36):
            poly(d, [(s * 0.14, -0.3), (s * 0.8, y), (s * 0.8, y - 0.035), (s * 0.14, -0.33)], WHITE)
    poly(d, [(-0.09, -0.2), (0.09, -0.2), (0, -0.31)], RED)


def diamond(d):
    poly(d, [(0, 1), (0.72, 0), (0, -1), (-0.72, 0)], WHITE)
    poly(d, [(0, 0.8), (0.576, 0), (0, -0.8), (-0.576, 0)], RED)
    poly(d, [(0, 0.8), (0.576, 0), (-0.576, 0)], BLUE)


ALL = [
    ("lightning", "Lightning", lightning),
    ("chevrons", "Chevrons", chevrons),
    ("paw", "Bear's paw", paw),
    ("clover", "Clover", clover),
    ("sun", "Sun", sun),
    ("hedgehog", "Steel hedgehog", hedgehog),
    ("cogwheel", "Cogwheel", cogwheel),
    ("arrow", "Arrow", arrow),
    ("anchor", "Anchor", anchor),
    ("cat", "Black cat", cat),
    ("diamond", "Diamond", diamond),
]

OUT.mkdir(parents=True, exist_ok=True)
for name, _, draw in ALL:
    # Colour and shape apart, so that no dark edge comes in from outside.
    picture = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    draw(ImageDraw.Draw(picture))
    picture.convert("RGBa").resize((SIZE, SIZE), Image.LANCZOS).convert("RGBA").save(OUT / f"{name}.png", optimize=True)
index = [{"id": i, "name": n} for i, n, _ in ALL]
(OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
