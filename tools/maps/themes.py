"""The models that give the themed maps their looks: snowed-up houses, a castle, an oil field,
a coal mine, a goods yard. Made like those of houses.py; `props.py --themes` writes only these."""

import math

import numpy as np

import foliage
import houses
import rocks
from houses import BRICK, DARK_BRICK, GREY_WOOD, IRON, OCHRE, STONE, WHITE, WOOD, boards
from shapes import Model, linear

SNOW = (0.95, 0.97, 1.0)
CONCRETE = ("plaster", (0.6, 0.59, 0.56))
STEEL, RUSTY, YELLOW = ("iron", (0.36, 0.38, 0.4)), ("iron", (0.42, 0.24, 0.15)), ("iron", (0.72, 0.52, 0.12))
WALL = ("ashlar", (0.66, 0.6, 0.5))
MUD, MUD_DARK = ("plaster", (0.76, 0.6, 0.42)), ("plaster", (0.66, 0.5, 0.34))
CRUSH = ("palm",)  # felled by a tank
DECOR = ("rails",)


def bar(m, look, a, b, thick, wide=None):
    """A beam between two points."""
    a, b = np.array(a, float), np.array(b, float)
    along = (b - a) / np.linalg.norm(b - a)
    side = np.cross(along, (0, 1, 0) if abs(along[1]) < 0.95 else (1, 0, 0))
    side /= np.linalg.norm(side)
    up = np.cross(side, along)
    side, up = side * (wide or thick) / 2, up * thick / 2
    ring = [side + up, up - side, -side - up, side - up]
    for i in range(4):
        j = (i + 1) % 4
        m.poly(look, a + ring[i], b + ring[i], b + ring[j], a + ring[j])
    m.poly(look, *(a + r for r in ring))
    m.poly(look, *(b + r for r in ring[::-1]))


def pipe(m, look, a, b, radius, end=None, sides=12):
    """A round bar between two points; `end` is its radius at b."""
    a, b = np.array(a, float), np.array(b, float)
    along = (b - a) / np.linalg.norm(b - a)
    u = np.cross(along, (0, 1, 0) if abs(along[1]) < 0.95 else (1, 0, 0))
    u /= np.linalg.norm(u)
    v = np.cross(u, along)
    ring = [u * math.cos(t) + v * math.sin(t) for t in np.arange(sides) * 2 * math.pi / sides]
    end = radius if end is None else end
    for i in range(sides):
        j = (i + 1) % sides
        m.poly(look, a + ring[i] * radius, b + ring[i] * end, b + ring[j] * end, a + ring[j] * radius)
    m.poly(look, *(a + r * radius for r in ring))
    if end > 0.03:
        m.poly(look, *(b + r * end for r in ring[::-1]))


def solid(m, low, high, yaw=0):
    low, high = np.array(low, float), np.array(high, float)
    m.box((low + high) / 2, (high - low) / 2, yaw)


def lattice(m, look, foot, head, height, base=0.0, floors=4, thick=0.16):
    """A tapering tower of four legs, braced crosswise."""
    at = lambda i, t: np.array([(foot + (head - foot) * t) * (-1, 1, 1, -1)[i % 4], base + (height - base) * t, (foot + (head - foot) * t) * (-1, -1, 1, 1)[i % 4]])
    for i in range(4):
        bar(m, look, at(i, 0) - (0, 0.8, 0), at(i, 1), thick * 1.6)
        for f in range(floors):
            t0, t1 = f / floors, (f + 1) / floors
            bar(m, look, at(i, t1), at(i + 1, t1), thick)
            bar(m, look, at(i, t0), at(i + 1, t1), thick * 0.7)
            bar(m, look, at(i + 1, t0), at(i, t1), thick * 0.7)


# Winter


def snowed(m):
    """Lays snow over the roof of a building."""
    for name in ("tiles", "slate"):
        roof = m.prims.pop(name, None)
        if roof is None:
            continue
        for pos, normal, uv, tris, start in zip(roof["pos"], roof["normal"], roof["uv"], roof["tris"], np.cumsum([0] + [len(p) for p in roof["pos"]])):
            m.add("plaster", pos, normal, uv, linear(SNOW), tris - start)
    return m


def ice(kit):
    """Slabs of ice that the lake has pushed up."""
    m, rng = Model(kit), np.random.default_rng(4)
    for x, tall, lean in ((-1.9, 1.5, 0.3), (-0.6, 2.7, -0.2), (0.8, 2.1, 0.35), (2.0, 1.2, -0.3)):
        shade = rng.uniform(0.85, 1)
        look = ("glass", (0.6 * shade, 0.78 * shade, 0.86 * shade))
        foot = [(x - 0.95, -0.6, 0.7), (x + 0.95, -0.6, 0.7), (x + 0.95, -0.6, -0.7), (x - 0.95, -0.6, -0.7)]
        head = [(x - 0.6 + lean, tall * 0.8, 0.45), (x + 0.6 + lean, tall, 0.4), (x + 0.5 + lean, tall * 0.95, -0.4), (x - 0.6 + lean, tall * 0.75, -0.45)]
        for i in range(4):
            j = (i + 1) % 4
            m.poly(look, foot[i], foot[j], head[j], head[i])
        m.poly(("plaster", SNOW), *head)
    solid(m, (-2.6, -0.6, -0.65), (2.6, 1.3, 0.65))
    solid(m, (-1.2, 1.3, -0.45), (1.4, 2.1, 0.45))
    return m


# The castle


def merlons(m, length, y, z, thick=0.5):
    n = int(length / 2.2)
    for i in range(n):
        m.block(WALL, ((i + 0.5) * length / n - length / 2, y + 0.6, z), (0.62, 0.6, thick / 2))


def curtain(kit, length=12.0):
    m = Model(kit)
    m.block(WALL, (0, 3.0, 0), (length / 2, 4.0, 1.3))
    m.block(STONE, (0, 7.05, 0), (length / 2, 0.12, 1.45))
    for z in (-1.15, 1.15):
        merlons(m, length, 7.1, z)
    for x in (-3, 3):
        for s in (-1, 1):
            m.block(("paint", (0.06, 0.05, 0.05)), (x, 4.2, 1.31 * s), (0.12, 0.8, 0.02))
    solid(m, (-length / 2, -1, -1.3), (length / 2, 7.1, 1.3))
    return m


def rubble(kit):
    """What a breach leaves of a wall: low enough to shoot over."""
    m, rng = Model(kit), np.random.default_rng(8)
    m.block(WALL, (0, 0.05, 0), (3.0, 1.05, 1.3), 0.86)
    for _ in range(16):
        x, z = rng.uniform(-2.7, 2.7), rng.uniform(-1.3, 1.3)
        s = rng.uniform(0.25, 0.5)
        m.block(WALL, (x, 1.05 if abs(z) < 0.9 else 0.3, z), (s, s * 0.7, s * 0.8), 0.85)
    solid(m, (-2.9, -1, -1.3), (2.9, 1.25, 1.3))
    return m


def round_tower(kit, roof=True):
    m = Model(kit)
    top = 13 if roof else 9.5
    m.tube(WALL, (0, 0), 5.4, 4.9, -1, top, 16)
    m.tube(STONE, (0, 0), 5.35, 5.35, top, top + 0.4, 16)
    for i in range(12):
        a = i * math.pi / 6
        m.block(WALL, (5.0 * math.cos(a), top + 1.0, 5.0 * math.sin(a)), (0.5, 0.65, 0.5))
    if roof:
        m.tube(("slate", (0.36, 0.3, 0.32)), (0, 0), 5.0, 0.05, top + 1.5, top + 8.5, 16)
    for i in range(6):
        a = i * math.pi / 3
        m.block(("paint", (0.06, 0.05, 0.05)), (5.05 * math.cos(a), 7.4, 5.05 * math.sin(a)), (0.16, 0.8, 0.16))
    for yaw in (0, 30, 60, 90, 120, 150):
        m.box((0, (top - 1) / 2, 0), (5.1, (top + 1) / 2, 1.38), yaw)
    return m


def gatehouse(kit):
    """Two square towers with 7.6 m between them, and a chamber over the way."""
    m = Model(kit, {"roof": ("slate", (0.36, 0.3, 0.32))})
    for s in (-1, 1):
        m.block(WALL, (6.6 * s, 5.0, 0), (2.8, 6.0, 4.2))
        m.block(STONE, (6.6 * s, 11.2, 0), (3.1, 0.2, 4.5))
        m.tube(m.roles["roof"], (6.6 * s, 0), 4.6, 0.05, 11.4, 16.5, 4)
        solid(m, (6.6 * s - 2.8, -1, -4.2), (6.6 * s + 2.8, 11.2, 4.2))
        for q in (-1, 1):
            m.block(("paint", (0.06, 0.05, 0.05)), (6.6 * s, 5.4, 4.21 * q), (0.14, 0.9, 0.02))
    m.block(WALL, (0, 7.9, 0), (3.8, 1.9, 3.2))
    for z in (-3.0, 3.0):
        merlons(m, 7.6, 9.8, z)
    # The portcullis, drawn up.
    for i in range(7):
        m.block(IRON, ((i - 3) * 1.05, 5.75, 0), (0.06, 0.5, 0.06), 0.5)
    solid(m, (-3.8, 5.9, -3.2), (3.8, 9.8, 3.2))
    return m


def keep(kit):
    m = Model(kit, {"wall": WALL, "roof": ("slate", (0.36, 0.3, 0.32))})
    m.block(STONE, (0, 0.6, 0), (9.3, 1.6, 8.3), 0.97)
    m.wing(18, 16, 18, 26, hip=5, plinth=False)
    for yaw, x, z, wide in ((0, 0, 8, 16), (180, 0, -8, 16), (90, 9, 0, 14), (-90, -9, 0, 14)):
        for y in (5.5, 10, 14.2):
            m.row("window-arched", wide, (x, z), yaw, y, 3, (0.7, 0.9, 1))
        m.strip("cornice", wide + 2, (x, z), yaw, 17.6)
    boards(m, 0, 8, 0, 2.6, 0, 3.4)
    for x in (-9, 9):
        for z in (-8, 8):
            m.tube(WALL, (x, z), 1.5, 1.7, 9, 21, 8)
            m.tube(m.roles["roof"], (x, z), 2.2, 0.05, 21, 26, 8)
    return m


# The oil field


def mud_house(kit, length=11.0, depth=9.0, height=4.2, loft=True):
    m = Model(kit, {"accent": (0.2, 0.42, 0.44)})
    m.block(MUD, (0, (height - 1) / 2, 0), (length / 2, (height + 1) / 2, depth / 2), 0.98)
    l, d = length / 2 - 0.2, depth / 2 - 0.2
    for s in (-1, 1):
        m.block(MUD_DARK, (0, height + 0.25, d * s), (l, 0.3, 0.18))
        m.block(MUD_DARK, (l * s, height + 0.25, 0), (0.18, 0.3, d))
    solid(m, (-length / 2, -1, -depth / 2), (length / 2, height + 0.4, depth / 2))
    if loft:
        m.block(MUD, (-length / 4, height + 1.4, 0), (length / 4 - 0.3, 1.5, depth / 2 - 0.5), 0.98)
        solid(m, (-length / 2 + 0.3, height, -depth / 2 + 0.5), (-0.3, height + 2.9, depth / 2 - 0.5))
        m.row("window-plain", length / 2 - 1, (-length / 4, depth / 2 - 0.5), 0, height + 0.8, 2, (0.7, 0.8, 1))
    for i in range(int(length / 1.1)):
        m.block(WOOD, ((i + 0.5) * 1.1 - length / 2, height - 0.45, 0), (0.09, 0.09, depth / 2 + 0.4))
    boards(m, 1.2, depth / 2, 0, 1.4, 0, 2.3, ("paint", (0.2, 0.42, 0.44)))
    for yaw, z in ((0, depth / 2), (180, -depth / 2)):
        for x in (-3.3, 3.9):
            m.part("window-plain", (x, 1.4, z), yaw, (0.75, 0.8, 1))
    return m


def mud_wall(kit):
    m = Model(kit)
    m.block(MUD, (0, 0.85, 0), (3, 1.65, 0.36), 0.985)
    m.block(MUD_DARK, (0, 2.55, 0), (3, 0.07, 0.42))
    solid(m, (-3, -0.8, -0.36), (3, 2.6, 0.36))
    return m


def oil_tank(kit):
    m = Model(kit)
    m.tube(("iron", (0.8, 0.79, 0.74)), (0, 0), 8, 8, -1, 8, 24)
    m.tube(("iron", (0.7, 0.69, 0.65)), (0, 0), 8.1, 0.6, 8, 9.4, 24)
    for y in (2.4, 5.0, 7.7):
        m.tube(RUSTY, (0, 0), 8.06, 8.06, y, y + 0.16, 24)
    for i in range(12):  # the stairs round it
        a, b = i * 0.13, (i + 1) * 0.13
        bar(m, STEEL, (8.5 * math.cos(a), i * 0.66, 8.5 * math.sin(a)), (8.5 * math.cos(b), (i + 1) * 0.66, 8.5 * math.sin(b)), 0.12, 0.9)
    for yaw in range(0, 180, 30):
        m.box((0, 3.6, 0), (7.7, 4.6, 2.05), yaw)
    return m


def pumpjack(kit):
    m = Model(kit)
    m.block(CONCRETE, (0, -0.1, 0), (4.6, 0.7, 1.3))
    for z in (-0.9, 0.9):
        bar(m, YELLOW, (-0.2, 0.5, z), (0.9, 5.4, z * 0.3), 0.28)
        bar(m, YELLOW, (2.2, 0.5, z), (0.9, 5.4, z * 0.3), 0.28)
        bar(m, STEEL, (-3.1, 2.0, z * 0.8), (-2.7, 6.3, z * 0.7), 0.18)
    bar(m, YELLOW, (-3.2, 6.5, 0), (4.2, 5.0, 0), 0.6, 0.4)
    for y0, y1, x0, x1 in ((3.4, 4.3, 4.5, 5.0), (4.3, 5.3, 5.0, 5.1), (5.3, 6.0, 5.1, 4.6)):
        bar(m, YELLOW, (x0, y0, 0), (x1, y1, 0), 0.5, 0.9)
    bar(m, IRON, (5.2, -0.5, 0), (5.2, 3.6, 0), 0.1)
    pipe(m, RUSTY, (5.2, -0.6, 0), (5.2, 1.1, 0), 0.32)
    m.block(IRON, (-3.0, 1.6, 0), (1.3, 1.1, 0.8))
    pipe(m, RUSTY, (-3.1, 2.1, -1.05), (-3.1, 2.1, 1.05), 1.05)
    solid(m, (-4.6, -0.8, -1.3), (4.6, 0.6, 1.3))
    solid(m, (-4.3, 0.6, -0.9), (-1.8, 3.1, 0.9))
    solid(m, (-0.2, 0.6, -0.7), (2.0, 5.4, 0.7))
    return m


def derrick(kit):
    m = Model(kit)
    lattice(m, RUSTY, 3.6, 0.9, 27, 0.8, 7)
    m.block(WOOD, (0, 0.1, 0), (4.0, 0.9, 4.0))
    m.block(RUSTY, (0, 27.3, 0), (1.3, 0.3, 1.3))
    m.block(GREY_WOOD, (-1.4, 2.4, 0), (1.6, 1.5, 2.4))
    pipe(m, IRON, (0.9, 0, 0), (0.9, 22, 0), 0.12)
    solid(m, (-4, -0.8, -4), (4, 1.0, 4))
    solid(m, (-3.0, 1.0, -2.4), (1.2, 3.9, 2.4))
    return m


def pipeline(kit):
    """Two pipes on trestles: cover for a hull."""
    m = Model(kit)
    for z, r, look in ((-0.45, 0.42, RUSTY), (0.5, 0.34, STEEL)):
        pipe(m, look, (-3, 0.95, z), (3, 0.95, z), r)
        pipe(m, look, (-0.15, 0.95, z), (0.15, 0.95, z), r + 0.1)
    for x in (-2, 2):
        m.block(CONCRETE, (x, 0, 0), (0.2, 0.6, 1.0))
    solid(m, (-3, -0.6, -0.87), (3, 1.37, 0.84))
    return m


def palm(kit):
    m, rng = Model(kit), np.random.default_rng(3)
    pipe(m, ("paint", (0.45, 0.33, 0.21)), (0, -0.4, 0), (0.3, 3.6, 0), 0.26, 0.2, 7)
    pipe(m, ("paint", (0.42, 0.31, 0.2)), (0.3, 3.6, 0), (0.9, 7.2, 0), 0.2, 0.16, 7)
    top = np.array([0.9, 7.2, 0])
    d, tris = rocks.sphere(1)
    m.add("paint", d * (1.5, 0.8, 1.5) + top - (0, 0.35, 0), d, d[:, :2], linear((0.16, 0.24, 0.09)), tris)
    m.crown_box(top - (0, 0.4, 0), (2.3, 1.1, 2.3))
    for i in range(34):
        # The oldest hang down the lowest.
        a, rise = i * 2.4, 1.3 - 2.0 * i / 34 + rng.uniform(-0.2, 0.2)
        out, side = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        rib = [top, top + out * 1.3 + (0, rise, 0), top + out * 2.6 + (0, rise * 0.8 - 0.5, 0), top + out * 3.5 + (0, rise * 0.4 - 1.7, 0)]
        shade = rng.uniform(0.85, 1.15)
        for k, (w0, w1) in enumerate(((0.12, 0.55), (0.55, 0.5), (0.5, 0.05))):
            for s in (-1, 1):
                green = ("paint", (0.27 * shade, 0.42 * shade, 0.15 * shade))
                m.poly(green, rib[k], rib[k + 1], rib[k + 1] + side * w1 * s - (0, w1 * 0.5, 0), rib[k] + side * w0 * s - (0, w0 * 0.5, 0))
    return m


# The coal mine


def excavator(kit):
    """A bucket-wheel excavator, 46 m from wheel to counterweight. Its body stands on three
    crawlers; tanks pass under both its booms."""
    m = Model(kit)
    for x, z in ((-4.5, -4.2), (-4.5, 4.2), (5, 0)):
        m.block(IRON, (x, 0.7, z), (4.4, 1.5, 1.5), 0.94)
    solid(m, (-8.9, -0.8, -5.7), (9.4, 2.2, 5.7))
    m.block(YELLOW, (0, 3.6, 0), (6.5, 1.4, 4.6))
    m.block(("iron", (0.62, 0.6, 0.55)), (-2, 7.4, 0), (4.4, 2.5, 3.6))
    solid(m, (-6.5, 2.2, -4.6), (6.5, 9.9, 4.6))
    for z in (-3.6, 3.6):
        m.block(("glass", (0.2, 0.26, 0.3)), (-2, 8.4, z * 1.005), (3.8, 0.6, 0.02))
    mast = (0, 21, 0)
    for z in (-2.6, 2.6):
        bar(m, YELLOW, (3, 5, z), (*mast[:2], z * 0.3), 0.55)
        bar(m, YELLOW, (-4, 9.5, z), (*mast[:2], z * 0.3), 0.45)
        # The booms: two chords each, braced.
        for a, b in (((5, 5, z), (24, 8.4, z * 0.45)), ((5, 7.6, z), (24, 9.6, z * 0.45)), ((-5, 8.4, z), (-21, 10.4, z * 0.7)), ((-5, 10.6, z), (-21, 11.8, z * 0.7))):
            bar(m, YELLOW, a, b, 0.34)
        for i in range(8):
            t = lambda k, lo, hi: np.array(lo) + (np.array(hi) - lo) * k / 8
            low, high = ((5, 5, z), (24, 8.4, z * 0.45)), ((5, 7.6, z), (24, 9.6, z * 0.45))
            bar(m, YELLOW, t(i, *(low if i % 2 else high)), t(i + 1, *(high if i % 2 else low)), 0.18)
        bar(m, IRON, (*mast[:2], z * 0.3), (22, 9.8, z * 0.45), 0.12)
        bar(m, IRON, (*mast[:2], z * 0.3), (-20, 11.9, z * 0.7), 0.12)
    m.block(CONCRETE, (-21.5, 10.6, 0), (2.2, 1.9, 2.8))
    solid(m, (-23.7, 8.7, -2.8), (-5, 12.4, 2.8))
    solid(m, (6.5, 5.6, -1.9), (22, 9.4, 1.9))
    # The wheel hangs clear of the tank below.
    hub = np.array([24.5, 9.2, 0])
    pipe(m, YELLOW, hub - (0, 0, 0.7), hub + (0, 0, 0.7), 3.6, sides=20)
    for i in range(10):
        a = i * math.pi / 5
        spot = hub + np.array([math.cos(a), math.sin(a), 0]) * 4.1
        m.block(IRON, spot, (0.75, 0.75, 0.95), 0.8)
    solid(m, (20.4, 5.2, -0.95), (28.6, 13.2, 0.95))
    return m


def conveyor(kit):
    """12 m of a covered belt, 5 m up on trestles."""
    m = Model(kit)
    m.block(("iron", (0.45, 0.47, 0.46)), (0, 6.1, 0), (6, 1.0, 1.25))
    m.poly(RUSTY, (-6, 7.1, 1.35), (6, 7.1, 1.35), (6, 7.8, 0), (-6, 7.8, 0))
    m.poly(RUSTY, (6, 7.1, -1.35), (-6, 7.1, -1.35), (-6, 7.8, 0), (6, 7.8, 0))
    for z in (-1, 1):
        bar(m, RUSTY, (0, -0.8, z * 1.5), (0, 5.1, z * 0.8), 0.28)
        bar(m, RUSTY, (0, 0.6, z * 1.35), (0, 4.3, -z * 0.9), 0.14)
    solid(m, (-6, 5.1, -1.25), (6, 7.6, 1.25))
    solid(m, (-0.2, -0.8, -1.6), (0.2, 5.1, 1.6))
    return m


def headframe(kit):
    """The winding tower over a shaft, with its wheels."""
    m = Model(kit, {"wall": BRICK, "roof": ("slate", (0.3, 0.3, 0.32))})
    m.block(BRICK, (0, 2.2, 0), (5, 3.2, 5))
    m.block(CONCRETE, (0, 5.5, 0), (5.2, 0.15, 5.2))
    lattice(m, STEEL, 3.4, 1.8, 24, 5.5, 4, 0.24)
    for z in (-1.6, 1.6):
        bar(m, STEEL, (1.5, 23, z), (14, -0.5, z * 2.2), 0.6)
        pipe(m, IRON, (0, 25.4, z - 0.15), (0, 25.4, z + 0.15), 2.3, sides=18)
    m.block(STEEL, (0, 24, 0), (2.4, 0.2, 2.6))
    for yaw, x, z in ((0, 0, 5), (180, 0, -5), (-90, -5, 0)):
        boards(m, x, z, yaw, 3.2, 0, 3.6, ("paint", (0.25, 0.33, 0.32)))
    solid(m, (-5, -1, -5), (5, 5.6, 5))
    solid(m, (-2.6, 5.6, -2.6), (2.6, 24, 2.6))
    solid(m, (13.2, -0.8, -4), (14.3, 1.2, 4))
    return m


def coal_bunker(kit):
    """A loading bunker on legs."""
    m = Model(kit)
    for x in (-6.4, 0, 6.4):
        for z in (-3.6, 3.6):
            m.block(CONCRETE, (x, 1.7, z), (0.6, 2.7, 0.6))
            solid(m, (x - 0.6, -1, z - 0.6), (x + 0.6, 4.4, z + 0.6))
    for x in (-3.2, 3.2):
        m.block(CONCRETE, (x, 5.4, 0), (3.2, 1.0, 4.2))
    m.block(CONCRETE, (0, 9.4, 0), (7.2, 3.2, 4.6))
    m.block(DARK_BRICK, (0, 13.6, 0), (5.0, 1.2, 3.2))
    solid(m, (-7.2, 4.4, -4.6), (7.2, 12.6, 4.6))
    return m


# The goods yard


def chassis(m, length):
    m.block(IRON, (0, 1.05, 0), (length / 2, 0.16, 1.15))
    for x in (-length / 2 + 1.3, -length / 2 + 3.1, length / 2 - 3.1, length / 2 - 1.3):
        for z in (-0.75, 0.75):
            pipe(m, IRON, (x, 0.58, z - 0.07), (x, 0.58, z + 0.07), 0.48, sides=10)
    for x in (-1, 1):
        for z in (-0.8, 0.8):
            pipe(m, IRON, (x * length / 2, 1.1, z), (x * (length / 2 + 0.45), 1.1, z), 0.2, sides=8)


def boxcar(kit, rgb):
    m = Model(kit)
    chassis(m, 11)
    look = ("paint", rgb)
    m.block(look, (0, 2.55, 0), (5.4, 1.35, 1.4))
    for i in range(12):
        for z in (-1.42, 1.42):
            m.block(("paint", tuple(v * 0.75 for v in rgb)), (-4.95 + i * 0.9, 2.55, z), (0.05, 1.35, 0.03))
    for s in (1, -1):
        m.block(("paint", tuple(v * 0.6 for v in rgb)), (0, 2.45, 1.46 * s), (1.1, 1.2, 0.04))
        m.poly(IRON, (-5.6 * s, 3.88, 1.55 * s), (5.6 * s, 3.88, 1.55 * s), (5.6 * s, 4.35, 0), (-5.6 * s, 4.35, 0))
    solid(m, (-5.7, 0.05, -1.4), (5.7, 4.1, 1.4))
    return m


def tank_wagon(kit):
    m = Model(kit)
    chassis(m, 11)
    pipe(m, ("iron", (0.2, 0.21, 0.22)), (-5.1, 2.5, 0), (5.1, 2.5, 0), 1.3, sides=16)
    m.tube(IRON, (0, 0), 0.5, 0.5, 3.7, 4.2, 10)
    solid(m, (-5.6, 0.05, -1.25), (5.6, 3.7, 1.25))
    return m


def flat_wagon(kit):
    """An empty one: cover for a hull."""
    m = Model(kit)
    chassis(m, 11)
    m.block(GREY_WOOD, (0, 1.3, 0), (5.5, 0.1, 1.4))
    for x in (-5.4, 5.4):
        m.block(IRON, (x, 1.55, 0), (0.06, 0.2, 1.4))
    solid(m, (-5.7, 0.05, -1.4), (5.7, 1.4, 1.4))
    return m


def locomotive(kit):
    m = Model(kit)
    black, red = ("iron", (0.1, 0.1, 0.11)), ("iron", (0.55, 0.12, 0.09))
    m.block(black, (0, 1.3, 0), (7.2, 0.25, 1.35))
    pipe(m, black, (-2.4, 2.75, 0), (6.6, 2.75, 0), 1.1, sides=16)
    pipe(m, red, (6.6, 2.75, 0), (6.75, 2.75, 0), 0.9, sides=16)
    m.block(black, (-4.4, 2.9, 0), (2.2, 1.6, 1.45))
    m.block(black, (-4.4, 4.55, 0), (2.5, 0.1, 1.6))
    for z in (-1.46, 1.46):
        m.block(("glass", (0.25, 0.3, 0.32)), (-4.2, 3.6, z), (0.8, 0.45, 0.02))
    m.tube(black, (5.4, 0), 0.42, 0.5, 3.7, 4.9, 10)
    m.tube(black, (2.0, 0), 0.5, 0.4, 3.7, 4.3, 10)
    for x in (-2.6, -0.7, 1.2, 3.1):
        for z in (-0.95, 0.95):
            pipe(m, red, (x, 0.85, z - 0.08), (x, 0.85, z + 0.08), 0.8, sides=14)
    for x in (5.0, 6.3):
        for z in (-0.9, 0.9):
            pipe(m, red, (x, 0.55, z - 0.07), (x, 0.55, z + 0.07), 0.48, sides=10)
    solid(m, (-7.2, 0.05, -1.4), (7.2, 3.85, 1.4))
    return m


def rails(kit):
    m = Model(kit)
    for i in range(18):
        m.block(WOOD, ((i - 8.5) * 0.667, 0.0, 0), (0.13, 0.09, 1.25))
    for z in (-0.75, 0.75):
        m.block(STEEL, (0, 0.16, z), (6, 0.08, 0.05))
    return m


def cargo(kit):
    """Crates under a tarpaulin and beside it."""
    m = Model(kit)
    for x, z, h, w in ((-2.0, 0, 1.45, 1.25), (0.7, 0, 1.6, 1.3)):
        m.block(GREY_WOOD, (x, h - 0.2, z), (w, h, 1.4))
        for q in (-1, 1):
            for t in (-0.92, 0, 0.92):
                m.block(WOOD, (x + t * w, h - 0.2, 1.42 * q), (0.09, h, 0.04))
    m.block(("paint", (0.3, 0.34, 0.24)), (2.7, 1.0, 0), (0.75, 1.3, 1.35), 0.8)
    m.block(GREY_WOOD, (-0.7, 3.4, 0), (1.3, 0.7, 1.1))
    solid(m, (-3.25, -0.4, -1.4), (3.4, 2.7, 1.4))
    solid(m, (-2.0, 2.7, -1.1), (0.6, 4.1, 1.1))
    return m


def portal_crane(kit):
    """A quay crane; tanks drive through between its legs."""
    m = Model(kit)
    green = ("iron", (0.2, 0.36, 0.33))
    for x in (-5, 5):
        for z in (-4.5, 4.5):
            bar(m, green, (x, -0.8, z), (x * 0.7, 9, z * 0.7), 0.8)
            m.block(IRON, (x, 0.3, z), (0.9, 0.7, 0.7))
            solid(m, (x - 0.9, -0.8, z - 0.7), (x + 0.9, 5.0, z + 0.7))
    m.block(green, (0, 9.4, 0), (4.6, 0.6, 4.2))
    m.block(("iron", (0.62, 0.6, 0.55)), (0, 11.8, -1.4), (2.0, 1.8, 3.0))
    m.block(("glass", (0.25, 0.3, 0.32)), (0, 12.2, 1.63), (1.7, 0.8, 0.02))
    solid(m, (-4.6, 8.8, -4.4), (4.6, 13.6, 4.2))
    for x in (-1.1, 1.1):
        bar(m, green, (x, 12, 1), (x * 0.3, 25, 17), 0.35)
        bar(m, green, (x, 13.6, -3), (x * 0.6, 19, -1.5), 0.3)
        bar(m, IRON, (x * 0.6, 19, -1.5), (x * 0.3, 25, 17), 0.1)
    bar(m, IRON, (0, 25, 17), (0, 11, 17), 0.08)
    m.block(IRON, (0, 10.7, 17), (0.35, 0.5, 0.35))
    return m


def barge(kit):
    m = Model(kit)
    hull, deck = ("iron", (0.2, 0.14, 0.12)), ("paint", (0.34, 0.27, 0.2))
    m.block(hull, (0, 0.2, 0), (15, 1.6, 3.6))
    for s in (-1, 1):
        m.poly(hull, (15 * s, -1.4, 3.6 * s), (18.5 * s, -0.6, 0), (18.5 * s, 2.2, 0), (15 * s, 1.8, 3.6 * s))
        m.poly(hull, (18.5 * s, -0.6, 0), (15 * s, -1.4, -3.6 * s), (15 * s, 1.8, -3.6 * s), (18.5 * s, 2.2, 0))
        m.poly(deck, (15 * s, 1.8, 3.6 * s), (18.5 * s, 2.2, 0), (15 * s, 1.8, -3.6 * s))
    for x in (-5, 1.5, 8):
        m.block(deck, (x, 2.2, 0), (2.9, 0.45, 2.7), 0.92)
    m.block(("paint", (0.86, 0.84, 0.78)), (-12, 3.1, 0), (2.0, 1.3, 2.2))
    m.block(("glass", (0.25, 0.3, 0.32)), (-9.98, 3.4, 0), (0.02, 0.5, 1.8))
    m.tube(IRON, (-13, 0), 0.35, 0.35, 4.4, 6.0, 8)
    solid(m, (-17, -1.4, -3.6), (17, 2.4, 3.6))
    solid(m, (-14, 2.4, -2.2), (-10, 4.4, 2.2))
    # Its origin is on the river bed, 3 m under the surface.
    for prim in m.prims.values():
        prim["pos"] = [p + (0, 2.7, 0) for p in prim["pos"]]
    for b in m.boxes:
        b["center"][1] = round(b["center"][1] + 2.7, 2)
    return m


def make(kit):
    green, blue, red = (0.24, 0.35, 0.26), (0.24, 0.33, 0.42), (0.45, 0.2, 0.15)
    tiles = houses.RED
    return {
        "snow-cottage-1": snowed(houses.cottage(kit, WHITE, tiles, green)),
        "snow-cottage-2": snowed(houses.cottage(kit, OCHRE, tiles, red, "window-shutters", 13, -1)),
        "snow-farm": snowed(houses.farm_corner(kit, houses.SKY, tiles, blue)),
        "snow-barn": snowed(houses.barn(kit, ("paint", (0.4, 0.3, 0.22)), tiles)),
        "snow-chapel": snowed(houses.chapel(kit)),
        "snow-hotel": snowed(houses.town_house(kit, houses.CREAM, tiles, green, 3, 22, "window-shutters", shop=False, hip=4)),
        "ice": ice(kit),
        "castle-wall": curtain(kit),
        "castle-rubble": rubble(kit),
        "castle-tower": round_tower(kit),
        "castle-stump": round_tower(kit, roof=False),
        "castle-gate": gatehouse(kit),
        "castle-keep": keep(kit),
        "mud-house-1": mud_house(kit),
        "mud-house-2": mud_house(kit, 14, 8, 3.8, loft=False),
        "mud-wall": mud_wall(kit),
        "oil-tank": oil_tank(kit),
        "pumpjack": pumpjack(kit),
        "derrick": derrick(kit),
        "pipeline": pipeline(kit),
        "palm": palm(kit),
        "excavator": excavator(kit),
        "conveyor": conveyor(kit),
        "headframe": headframe(kit),
        "coal-bunker": coal_bunker(kit),
        "boxcar-1": boxcar(kit, (0.46, 0.22, 0.15)),
        "boxcar-2": boxcar(kit, (0.25, 0.33, 0.27)),
        "tank-wagon": tank_wagon(kit),
        "flat-wagon": flat_wagon(kit),
        "locomotive": locomotive(kit),
        "rails": rails(kit),
        "cargo": cargo(kit),
        "portal-crane": portal_crane(kit),
        "barge": barge(kit),
    }
