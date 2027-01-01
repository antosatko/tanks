"""Draws the medals: python3 tools/medals.py (needs numpy and Pillow)

Writes assets/medals/<id>.png. Ordinary medals are steel or bronze; those that
bring experimental tokens are gold. All shapes are made here, on a field of 256 x 256
with y down. Each layer is a mask; its edges are lit from the top left as if raised.
"""

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from icons import flat, outlines

SIZE = 256
FINE = 4  # drawn larger, then shrunk, for smooth edges
BIG = SIZE * FINE
OUT = Path(__file__).parent.parent / "assets" / "medals"

# Dark, middle and light of each metal.
GOLD = ((128, 78, 14), (226, 166, 44), (255, 238, 156))
BRONZE = ((82, 44, 24), (176, 108, 62), (240, 190, 142))
STEEL = ((58, 66, 74), (142, 154, 164), (236, 242, 246))
BONE = ((120, 104, 84), (226, 214, 190), (255, 252, 240))
LEAVES = ((28, 70, 34), (70, 142, 66), (176, 226, 140))
RED, BLUE, GREEN, BLACK = (158, 28, 30), (28, 66, 128), (34, 98, 62), (62, 65, 70)
CREAM = (236, 230, 210)


# Masks.


def mask(draw):
    m = Image.new("L", (BIG, BIG), 0)
    draw(ImageDraw.Draw(m))
    return m


def poly(points):
    return mask(lambda d: d.polygon([(x * FINE, y * FINE) for x, y in points], fill=255))


def box(x0, y0, x1, y1):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def disc(x, y, r):
    return mask(lambda d: d.ellipse([(x - r) * FINE, (y - r) * FINE, (x + r) * FINE, (y + r) * FINE], fill=255))


def union(*masks):
    out = masks[0]
    for m in masks[1:]:
        out = ImageChops.lighter(out, m)
    return out


def both(a, b):
    return ImageChops.darker(a, b)


def path(text, x, y, scale, wide=0, turn=0.0):
    """An SVG path whose origin comes to x, y; `wide` makes it a stroke."""
    c, s = math.cos(math.radians(turn)) * scale, math.sin(math.radians(turn)) * scale
    out = Image.new("L", (BIG, BIG), 0)
    lines = flat(text)
    for p in outlines(lines, wide) if wide else [p for p, _ in lines]:
        points = [((x + a * c - b * s) * FINE, (y + a * s + b * c) * FINE) for a, b in p]
        one = mask(lambda d: d.polygon(points, fill=255))
        # Fills cut holes where they overlap, as in the icons.
        out = union(out, one) if wide else ImageChops.difference(out, one)
    return out


def star(n, x, y, far, near, turn=-90.0):
    step = 180 / n
    return [
        (x + r * math.cos(a), y + r * math.sin(a))
        for i in range(2 * n)
        for r, a in [(near if i % 2 else far, math.radians(turn + i * step))]
    ]


def shield(x, y, w, h):
    return path(
        f"M0 {-h * 0.5}C{w * 0.18} {-h * 0.40} {w * 0.36} {-h * 0.37} {w * 0.5} {-h * 0.37}"
        f"V{h * 0.02}C{w * 0.5} {h * 0.28} {w * 0.26} {h * 0.42} 0 {h * 0.5}"
        f"C{-w * 0.26} {h * 0.42} {-w * 0.5} {h * 0.28} {-w * 0.5} {h * 0.02}V{-h * 0.37}"
        f"C{-w * 0.36} {-h * 0.37} {-w * 0.18} {-h * 0.40} 0 {-h * 0.5}z",
        x, y, 1,
    )


class Medal:
    def __init__(self):
        self.image = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))

    def flat(self, m, color):
        layer = Image.new("RGBA", (BIG, BIG), (*color, 0))
        layer.putalpha(m)
        self.image = Image.alpha_composite(self.image, layer)

    def shadow(self, m, far=3.0, strong=0.55):
        """A soft dark edge beneath what comes next, on what is there already."""
        soft = m.filter(ImageFilter.GaussianBlur(far * FINE * 0.7))
        soft = ImageChops.offset(soft, round(far * FINE * 0.4), round(far * FINE * 0.7))
        self.flat(both(soft.point(lambda v: round(v * strong)), self.image.getchannel("A")), (12, 9, 5))

    def raised(self, m, ramp, deep=3.0, sunk=False, drop=True):
        """A part in a metal (three colours) or in enamel (one), lit at its edges."""
        if drop and not sunk:
            self.shadow(m)
        metal = isinstance(ramp[0], tuple)
        high = np.asarray(m.filter(ImageFilter.GaussianBlur(deep * FINE * 0.55)), float) / 255
        down, right = np.gradient(high)
        light = (right * 0.55 + down * 0.83) * deep * FINE * (-1.5 if sunk else 1.5)
        y, x = np.linspace(0, 1, BIG)[:, None], np.linspace(0, 1, BIG)[None, :]
        # A broad sheen across the whole medal.
        sheen = 0.16 * np.sin((x * 0.8 + y * 1.25) * 7.2 + 0.7) + 0.10 * (0.5 - y)
        level = 0.5 + light * (0.62 if metal else 0.3) + sheen * (1 if metal else 0.45)
        if metal:
            dark, middle, pale = (np.array(c, float) for c in ramp)
        else:
            middle = np.array(ramp, float)
            dark, pale = middle * 0.45, middle + (255 - middle) * 0.55
        t = np.clip(level, 0, 1)[..., None]
        rgb = np.where(t < 0.5, dark + (middle - dark) * t * 2, middle + (pale - middle) * (t * 2 - 1))
        layer = Image.fromarray(rgb.clip(0, 255).astype("uint8")).convert("RGBA")
        layer.putalpha(m)
        self.image = Image.alpha_composite(self.image, layer)

    def ribbon(self, colors, metal, wide=82, low=104):
        """Stripes from the edges to the middle, under a clasp."""
        half = wide / 2
        cloth = poly([(128 - half, 12), (128 + half, 12), (128 + half, low - 22), (128, low), (128 - half, low - 22)])
        self.raised(cloth, colors[0], 1.5)
        step = wide / (2 * len(colors) - 1)
        for k, color in enumerate(colors[1:], 1):
            self.flat(both(cloth, box(128 - half + k * step, 0, 128 + half - k * step, 256)), color)
        # Darker towards the body.
        fold = Image.linear_gradient("L").resize((BIG, BIG)).point(lambda v: round(max(0, v - 20) * 0.9))
        self.flat(both(cloth, fold), (0, 0, 0))
        clasp = [(128 - half - 7) * FINE, 5 * FINE, (128 + half + 7) * FINE, 20 * FINE]
        self.raised(mask(lambda d: d.rounded_rectangle(clasp, 4 * FINE, fill=255)), metal, 2.5)

    def body(self, outer, inner, metal, enamel):
        """A raised edge round a sunken field."""
        self.raised(outer, metal, 5)
        self.raised(inner, enamel, 4, sunk=True)

    def save(self, name):
        small = self.image.convert("RGBa").resize((SIZE, SIZE), Image.LANCZOS).convert("RGBA")
        small.save(OUT / f"{name}.png", optimize=True)


# Pictograms, about 100 across, round 0, 0.
SKULL = (
    "M0 -44C-27 -44 -43 -27 -43 -5C-43 9 -36 19 -26 25V44H-13V33H-5V44H5V33H13V44H26V25C36 19 43 9 43 -5C43 -27 27 -44 0 -44z"
    "M-30 -2a12 12 0 1 0 24 0a12 12 0 1 0 -24 0zM6 -2a12 12 0 1 0 24 0a12 12 0 1 0 -24 0zM0 11L6 22H-6z"
)
TANK = "M-22 -26H14L22 -10V-8H26L46 -2L40 8H50L44 24L34 31H-36L-47 22L-50 8H-46L-42 -6H-28z" + "".join(
    f"M{x} 19a5.5 5.5 0 1 0 11 0a5.5 5.5 0 1 0 -11 0z" for x in (-38, -22, -6, 10, 26)
)
BARREL = "M10 -22H58V-25H70V-11H58V-14H10z"
CANNON = "M-9 48C-15 48 -15 40 -11 37L-8 -38H-11V-50H11V-38H8L11 37C15 40 15 48 9 48z"
SWORD = "M0 62L-8 48V-28H-28V-38H-7V-56C-7 -66 7 -66 7 -56V-38H28V-28H8V48z"
SPADE = "M0 -44C10 -24 40 -10 40 12C40 32 16 36 7 20C8 32 12 40 20 44H-20C-12 40 -8 32 -7 20C-16 36 -40 32 -40 12C-40 -10 -10 -24 0 -44z"
ANVIL = "M-54 -22H-26V-30H48V-12C32 -10 20 -2 18 10C18 20 26 24 36 26V40H-32V26C-20 24 -14 18 -14 8C-34 8 -48 -6 -54 -22z"
WING = (
    "M0 -16C26 -44 62 -50 96 -44C92 -34 86 -28 78 -25C84 -24 86 -24 88 -24C84 -14 74 -8 64 -7C68 -5 71 -5 73 -5"
    "C67 5 56 9 46 9C49 11 52 12 54 12C44 22 20 24 0 18z"
)


def tank(x, y, scale):
    return union(path(TANK, x, y, scale), path(BARREL, x, y, scale))


def laurel(x, y, r, size, spread=142, count=8):
    """Two branches from below, open at the top."""
    leaves = []
    for side in (-1, 1):
        for i in range(count):
            a = 90 + side * (12 + i * (spread - 12) / (count - 1))
            at = x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))
            for lean in (-34, 34):
                leaves.append(path("M0 0C6 -7 15 -8 23 0C15 8 6 7 0 0z", *at, size, turn=a + side * 90 + lean))
    return union(*leaves)


def headhunter():
    m = Medal()
    m.ribbon([BLACK, RED, BLACK], GOLD)
    marks = [box(119, 66, 137, 90), box(119, 230, 137, 254), box(34, 151, 58, 169), box(198, 151, 222, 169)]
    m.raised(union(disc(128, 160, 84), *marks), GOLD, 5)
    m.raised(disc(128, 160, 71), (70, 26, 24), 4, sunk=True)
    m.raised(path(SKULL, 128, 160, 1.24), BONE, 4)
    m.save("headhunter")


def steel_wall():
    m = Medal()
    m.ribbon([BLUE, CREAM, BLUE], STEEL)
    m.body(shield(128, 158, 172, 190), shield(128, 158, 146, 162), STEEL, (40, 50, 60))
    bricks = []
    for row, y in enumerate(range(92, 240, 27)):
        for k in range(-3, 4):
            x = 128 + k * 50 + (25 if row % 2 else 0)
            bricks.append(box(x - 22.5, y, x + 22.5, y + 22))
    m.raised(both(union(*bricks), shield(128, 158, 140, 156)), STEEL, 3.5)
    m.save("steel-wall")


def eagle_eye():
    m = Medal()
    wing = path(WING, 158, 122, 1.0)
    m.raised(union(wing, wing.transpose(Image.Transpose.FLIP_LEFT_RIGHT)), BRONZE, 4)
    m.body(disc(128, 128, 76), disc(128, 128, 65), BRONZE, (30, 44, 58))
    m.raised(path("M-62 0C-42 -32 -20 -42 0 -42S42 -32 62 0C42 32 20 42 0 42S-42 32 -62 0z", 128, 128, 0.98), CREAM, 3)
    m.raised(disc(128, 128, 33), (218, 142, 26), 4)
    m.flat(disc(128, 128, 17), (14, 14, 16))
    m.flat(disc(137, 118, 6), (255, 255, 255))
    m.raised(path("M-60 -12C-40 -44 -18 -56 4 -54S46 -40 62 -12C40 -33 20 -39 0 -39S-40 -33 -60 -12z", 128, 126, 1), BRONZE, 3)
    m.save("eagle-eye")


def sharpshooter():
    m = Medal()
    m.ribbon([GREEN, CREAM, GREEN], STEEL)
    m.body(disc(128, 160, 88), disc(128, 160, 77), STEEL, CREAM)
    for r, color in ((58, RED), (41, CREAM), (24, RED)):
        m.raised(disc(128, 160, r), color, 1.5, drop=False)
    arrow = "M0 2L-9 -16H-4V-50L-15 -61V-80L0 -66L15 -80V-61L4 -50V-16H9z"
    m.raised(path(arrow, 128, 160, 1.4, turn=42), STEEL, 2.5)
    m.save("sharpshooter")


def great_gun():
    m = Medal()
    m.ribbon([RED, GOLD[1], RED], GOLD)
    m.raised(poly(star(12, 128, 160, 95, 72)), GOLD, 5)
    m.raised(disc(128, 160, 68), RED, 4, sunk=True)
    for side in (-1, 1):
        m.raised(path(CANNON, 128, 166, 1.22, turn=side * 42), GOLD, 4)
    m.raised(poly(star(9, 128, 124, 30, 13)), (250, 150, 30), 2)
    m.flat(poly(star(9, 128, 124, 15, 7)), (255, 244, 190))
    m.save("great-gun")


def giant_slayer():
    m = Medal()
    m.ribbon([BLACK, GOLD[1], BLACK], GOLD)

    def six(r):
        return poly([(128 + r * math.cos(k * math.pi / 3), 160 + r * math.sin(k * math.pi / 3)) for k in range(6)])

    m.body(six(95), six(80), GOLD, (72, 22, 74))
    m.raised(tank(122, 182, 1.15), GOLD, 3.5)
    m.raised(path(SWORD, 128, 146, 1.16), STEEL, 3.5)
    m.raised(path("M-28 -38H28V-28H-28z", 128, 146, 1.16), GOLD, 2.5)
    m.save("giant-slayer")


def untouched():
    m = Medal()
    m.ribbon([CREAM, BLUE, CREAM], GOLD)
    m.raised(union(poly([(128, 65), (223, 160), (128, 255), (33, 160)]), box(61, 93, 195, 227)), GOLD, 5)
    m.raised(disc(128, 160, 69), BLUE, 4, sunk=True)
    m.raised(tank(121, 184, 0.9), GOLD, 3)
    m.raised(path("M-56 36A57 57 0 1 1 56 36", 128, 168, 1, wide=8), (150, 214, 250), 2.5)
    m.raised(poly(star(4, 128, 134, 21, 6)), (255, 255, 255), 1.5)
    m.save("untouched")


def last_standing():
    m = Medal()
    m.ribbon([GREEN, GOLD[1], GREEN], GOLD)
    m.raised(laurel(128, 160, 78, 1.25), GOLD, 3)
    m.body(disc(128, 160, 74), disc(128, 160, 64), GOLD, GREEN)
    m.raised(box(113, 98, 120, 180), GOLD, 2)
    m.raised(path("M0 0C14 -8 26 8 50 -2L42 16L50 34C28 44 14 28 0 36z", 120, 102, 1.0), (214, 40, 36), 3)
    m.raised(tank(120, 188, 0.86), GOLD, 3)
    m.save("last-standing")


def unbreakable():
    m = Medal()
    m.ribbon([BLUE, GOLD[1], BLUE], GOLD)
    m.body(shield(128, 158, 176, 192), shield(128, 158, 148, 162), GOLD, (24, 40, 74))
    m.raised(path(ANVIL, 130, 168, 1.14), STEEL, 4)
    sparks = [path(f"M10 -5L{far} 0L10 5z", 128, 130, 1, turn=a) for a, far in ((-155, 50), (-122, 40), (-90, 42), (-58, 40), (-25, 50))]
    m.raised(union(*sparks), (255, 190, 50), 2)
    m.save("unbreakable")


def ace():
    m = Medal()
    m.raised(laurel(128, 146, 92, 1.5, spread=146, count=9), LEAVES, 3)
    m.raised(poly(star(10, 128, 142, 98, 66, turn=-72)), STEEL, 4)
    m.raised(poly(star(5, 128, 146, 112, 62)), GOLD, 6)
    m.body(disc(128, 146, 61), disc(128, 146, 52), GOLD, RED)
    m.raised(path(SPADE, 128, 146, 0.98), GOLD, 4)
    crown = path("M-34 16L-40 -16L-20 -2L0 -24L20 -2L40 -16L34 16z", 128, 38, 1)
    m.raised(union(crown, disc(88, 21, 6), disc(168, 21, 6), disc(128, 11, 7)), GOLD, 3)
    for x in (-20, 0, 20):
        m.raised(disc(128 + x, 46, 5), RED, 1.5)
    m.save("ace")


ALL = [headhunter, steel_wall, eagle_eye, sharpshooter, great_gun, giant_slayer, untouched, last_standing, unbreakable, ace]

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for medal in ALL:
        medal()
    print(f"{len(ALL)} medals in {OUT}")
