"""The buildings and built things of the maps, made by code from the parts of mrow's town
kit. `make(kit)` gives every model by name; `props.py` writes them."""

import math

import numpy as np

from shapes import Model

RED, RUST, BROWN = ("tiles", (0.78, 0.4, 0.29)), ("tiles", (0.7, 0.4, 0.33)), ("tiles", (0.55, 0.36, 0.29))
SLATE = ("slate", (0.46, 0.49, 0.55))
CREAM, WHITE, OCHRE, ROSE, SAGE, SKY = (("plaster", c) for c in ((0.9, 0.84, 0.72), (0.93, 0.9, 0.83), (0.88, 0.72, 0.48), (0.84, 0.62, 0.5), (0.7, 0.75, 0.7), (0.66, 0.73, 0.79)))
BRICK, DARK_BRICK = ("brick", (0.76, 0.42, 0.32)), ("brick", (0.6, 0.34, 0.27))
STONE = ("ashlar", (0.68, 0.64, 0.56))
WOOD, GREY_WOOD = ("paint", (0.36, 0.25, 0.16)), ("paint", (0.42, 0.38, 0.33))
IRON = ("iron", (0.2, 0.2, 0.21))


def chimneys(m, *spots):
    for x, y, z in spots:
        m.part("chimney", (x, y, z))


def boards(m, x, z, yaw, width, low, high, look=WOOD):
    """A big plank door on a wall, with battens."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    spot = lambda a, out: (x + a * c + out * s, z - a * s + out * c)
    turned = abs(s) > 0.5
    n = max(int(width / 0.3), 2)
    for i in range(n):
        cx, cz = spot((i + 0.5) * width / n - width / 2, 0.05)
        shade = 0.88 + 0.24 * ((i * 7) % 5) / 4
        half = (width / n / 2 - 0.01, (high - low) / 2, 0.05)
        m.block((look[0], tuple(min(1, v * shade) for v in look[1])), (cx, (low + high) / 2, cz), half[::-1] if turned else half)
    for y in (low + 0.5, high - 0.5):
        cx, cz = spot(0, 0.12)
        half = (width / 2, 0.09, 0.04)
        m.block(look, (cx, y, cz), half[::-1] if turned else half)


def cottage(kit, wall, roof, accent, window="window-framed", length=15.0, side=1):
    """A village farmhouse, its gable to the street."""
    m = Model(kit, {"wall": wall, "roof": roof, "accent": accent})
    m.wing(length, 8.4, 3.5, 8.0, along="z")
    front = length / 2
    m.row(window, 6.6, (0, front), 0, 1.15, 2)
    m.part("window-plain", (0, 4.9, front), 0, (0.85, 0.8, 1))
    m.strip("band", 8.4, (0, front), 0, 3.6)
    m.row(window, length - 1, (4.2 * side, 0), 90 * side, 1.15, 5, skip=(2,))
    m.part("door-porch", (4.2 * side, 0.5, 0), 90 * side)
    m.row("window-plain", length - 2, (-4.2 * side, 0), -90 * side, 1.3, 3)
    m.row("window-plain", 6.0, (0, -front), 180, 1.2, 2)
    chimneys(m, (0.9, 6.6, 1.5), (-0.8, 6.6, -length / 2 + 3))
    return m


def farm_corner(kit, wall, roof, accent):
    """An L: the house to the street, stables behind it along one side of the yard."""
    m = Model(kit, {"wall": wall, "roof": roof, "accent": accent})
    m.wing(14, 8.4, 3.6, 8.1, at=(0, 5.8))
    m.wing(16, 7, 3.2, 6.9, at=(-3.5, -6.4), along="z")
    m.row("window-shutters", 12.5, (0, 10), 0, 1.15, 5, skip=(2,))
    m.part("door", (0, 0.5, 10), 0)
    m.row("window-plain", 8, (3.2, 1.6), 180, 1.2, 3)
    m.row("window-plain", 6, (7, 5.8), 90, 1.2, 2)
    m.row("window-plain", 6, (-7, 5.8), -90, 1.2, 2)
    m.row("garage-door", 13, (0, -7), 90, 0, 3)
    m.row("window-plain", 13, (-7, -6.4), -90, 1.5, 4, (0.9, 0.6, 1))
    chimneys(m, (3, 6.9, 6.8), (-3, 6.9, 5))
    return m


def barn(kit, wall, roof, length=20.0, depth=10.0):
    """A stone and plank barn; its doors stand in the long sides."""
    m = Model(kit, {"wall": wall, "roof": roof})
    m.wing(length, depth, 4.8, 10.4)
    for yaw, z in ((0, depth / 2), (180, -depth / 2)):
        boards(m, 0, z, yaw, 4.2, 0, 4.2)
        for x in (-length * 0.3, length * 0.3):
            boards(m, x, z, yaw, 3.4, 1.0, 4.2, GREY_WOOD)
    for yaw, x in ((90, length / 2), (-90, -length / 2)):
        boards(m, x, 0, yaw, 2.4, 4.6, 7.4, GREY_WOOD)
    return m


def town_house(kit, wall, roof, accent, floors, width, window, shop=True, depth=11.0, hip=0.0, trade="sign-key"):
    m = Model(kit, {"wall": wall, "roof": roof, "accent": accent})
    eave = 3.9 + 3.2 * (floors - 1)
    m.wing(width, depth, eave, eave + 4.6, hip=hip, over=0.35)
    front, n = depth / 2, max(int(width / 2.7), 2)
    m.strip("cornice", width, (0, front), 0, eave)
    m.strip("band", width, (0, front), 0, 3.75)
    if shop:
        bays = max(int((width - 2) / 2.2), 2)
        m.row("shop-bay-0", bays * 2.0, (0, front), 0, 0.15, bays, skip=(bays // 2,))
        off = ((bays // 2 + 0.5) / bays - 0.5) * bays * 2.0
        m.part("shop-door", (off, 0.15, front), 0)
        m.strip("shop-fascia", bays * 2.0 + 0.3, (0, front), 0, 0.15)
        m.part(trade, (width / 2 - 0.5, 3.9, front), 0)
    else:
        m.row(window, width, (0, front), 0, 1.2, n, skip=(n // 2,))
        m.part("door", (((n // 2 + 0.5) / n - 0.5) * width, 0.5, front), 0)
    for f in range(1, floors):
        y = 4.75 + 3.2 * (f - 1)
        if f == 1 and shop:
            m.row(window, width, (0, front), 0, y, n, skip=(n // 2,))
            m.part("window-balcony", (((n // 2 + 0.5) / n - 0.5) * width, y - 0.45, front), 0)
        else:
            m.row(window, width, (0, front), 0, y, n)
    for f in range(floors):
        m.row("window-plain", width, (0, -front), 180, 1.3 + 3.2 * f, n)
        for yaw, x in ((90, width / 2), (-90, -width / 2)):
            m.row("window-plain", depth - 2, (x, 0), yaw, 1.3 + 3.2 * f, 2)
    if not hip:
        slope = 4.6 / (depth / 2)
        for x in (-width / 4, width / 4):
            m.part("dormer", (x, eave + 1.2, front - 1.2 / slope + 0.35), 0)
    chimneys(m, (width / 2 - 1.6 - hip, eave + 3.3, -0.8), (-width / 2 + 1.6 + hip, eave + 3.3, -0.8))
    return m


def terrace(kit, wall, homes=4, roof=RUST):
    """Workers' homes under one roof."""
    m = Model(kit, {"wall": wall, "roof": roof, "accent": (0.24, 0.35, 0.3)})
    width = homes * 6.0
    m.wing(width, 8.6, 6.2, 9.8, over=0.35)
    for i in range(homes):
        x = (i - (homes - 1) / 2) * 6.0
        flip = 1 if i % 2 else -1
        m.part("door", (x + 1.6 * flip, 0.5, 4.3))
        m.part("window-arched", (x - 1.2 * flip, 1.2, 4.3))
        for s in (-1.4, 1.4):
            m.part("window-arched", (x + s, 4.1, 4.3))
            m.part("window-plain", (x + s, 4.1, -4.3), 180)
        m.part("window-plain", (x + 1.4, 1.2, -4.3), 180)
        m.part("door", (x - 1.4, 0.5, -4.3), 180)
        m.part("chimney", (x + 3 if i < homes - 1 else x + 2, 8.6, 0))
    for yaw, x in ((90, width / 2), (-90, -width / 2)):
        m.part("window-arched", (x, 4.1, 0), yaw)
        m.part("window-arched", (x, 1.2, 0), yaw)
    m.strip("band", width, (0, 4.3), 0, 3.5)
    return m


def church(kit):
    """The village church: a nave, a round-ended choir made square, a tower at the front."""
    m = Model(kit, {"wall": WHITE, "roof": RED, "trim": (0.86, 0.78, 0.58)})
    m.wing(20, 10, 8, 14, along="z")
    m.wing(6, 7, 6.6, 10.4, at=(0, -13), along="z")
    for side in (1, -1):
        m.row("church-window", 18, (5 * side, 0), 90 * side, 2.0, 4)
    tower = (0, 12.6)
    m.block(m.roles["wall"], (0, 9.5, tower[1]), (3.2, 10.5, 3.2))
    m.box((0, 9.5, tower[1]), (3.2, 10.5, 3.2))
    for yaw, x, z in ((0, 0, 3.2), (90, 3.2, 0), (-90, -3.2, 0), (180, 0, -3.2)):
        m.part("belfry", (x, 14.4, tower[1] + z), yaw)
        if yaw != 180:
            m.part("clock", (x, 12.4, tower[1] + z), yaw)
        m.strip("cornice", 6.6, (x, tower[1] + z), yaw, 20)
        m.strip("band", 6.4, (x, tower[1] + z), yaw, 10.4)
    m.part("church-door", (0, 0.4, tower[1] + 3.2))
    zinc = ("iron", (0.36, 0.52, 0.45))
    m.tube(zinc, tower, 4.4, 3.3, 20, 21, 8)
    m.tube(zinc, tower, 3.3, 3.5, 21, 22.6, 8)
    m.tube(zinc, tower, 3.5, 1.2, 22.6, 25, 8)
    m.tube(("paint", (0.86, 0.83, 0.75)), tower, 1.0, 1.0, 25, 27, 8)
    m.tube(zinc, tower, 1.5, 0.05, 27, 31, 8)
    m.part("finial", (0, 31, tower[1]))
    m.box((0, 22.5, tower[1]), (2.6, 2.5, 2.6))
    return m


def chapel(kit):
    m = Model(kit, {"wall": WHITE, "roof": RED})
    m.wing(6.5, 5, 3.8, 6.6, along="z")
    m.part("door", (0, 0.4, 3.25), 0, (1.1, 1.1, 1))
    for side in (1, -1):
        m.row("window-arched", 5, (2.5 * side, 0), 90 * side, 1.4, 2)
    m.block(m.roles["wall"], (0, 7.0, 2.2), (0.7, 1.1, 0.7))
    m.tube(("iron", (0.36, 0.52, 0.45)), (0, 2.2), 1.1, 0.05, 8.1, 10.2, 8)
    return m


def town_hall(kit):
    m = Model(kit, {"wall": OCHRE, "roof": RED, "accent": (0.3, 0.2, 0.13)})
    m.wing(24, 13, 10.6, 16.4, hip=5)
    m.strip("cornice", 24, (0, 6.5), 0, 10.6)
    m.strip("band", 24, (0, 6.5), 0, 4.1)
    m.row("window-arched", 23, (0, 6.5), 0, 1.4, 8, skip=(3, 4))
    m.part("church-door", (0, 0.4, 6.5), 0, (0.62, 0.62, 0.8))
    m.row("window-framed", 23, (0, 6.5), 0, 5.2, 8, (1.1, 1.25, 1))
    m.row("window-framed", 23, (0, 6.5), 0, 8.2, 8, (0.9, 0.9, 1))
    for y in (1.3, 5.0, 8.2):
        m.row("window-plain", 23, (0, -6.5), 180, y, 7)
        for side in (1, -1):
            m.row("window-plain", 11, (12 * side, 0), 90 * side, y, 3)
    m.block(m.roles["wall"], (0, 17, 2.6), (2.4, 5, 2.4))
    m.box((0, 17, 2.6), (2.4, 5, 2.4))
    for yaw, x, z in ((0, 0, 2.4), (90, 2.4, 0), (-90, -2.4, 0), (180, 0, -2.4)):
        m.part("clock", (x, 19.6, 2.6 + z), yaw)
        m.strip("cornice", 5, (x, 2.6 + z), yaw, 22)
    zinc = ("iron", (0.36, 0.52, 0.45))
    m.tube(zinc, (0, 2.6), 3.5, 1.4, 22, 24.4, 8)
    m.tube(zinc, (0, 2.6), 1.4, 0.05, 24.4, 28.5, 8)
    chimneys(m, (6, 14, -1.5), (-6, 14, -1.5))
    return m


def hop_kiln(kit):
    """Where hops are dried: a tall brick house with a row of vents along its ridge."""
    m = Model(kit, {"wall": BRICK, "roof": RED})
    m.wing(18, 10, 11, 16.5)
    m.row("window-arched", 16, (0, 5), 0, 1.4, 5, skip=(2,))
    boards(m, 0, 5, 0, 3.4, 0, 3.6)
    boards(m, 0, -5, 180, 3.4, 0, 3.6)
    for y in (5.0, 8.3):
        for yaw, z in ((0, 5), (180, -5)):
            m.row("window-arched", 16, (0, z), yaw, y, 5, (0.9, 0.7, 1))
        for side in (1, -1):
            m.row("window-arched", 8, (9 * side, 0), 90 * side, y, 2, (0.9, 0.7, 1))
    for x in (-5.5, 0, 5.5):
        m.block(GREY_WOOD, (x, 17.0, 0), (1.1, 1.2, 1.1))
        m.tube(SLATE, (x, 0), 1.9, 0.05, 18.2, 20.2, 4)
    m.box((0, 17.2, 0), (6.6, 1.0, 1.1))
    return m


def ring_kiln(kit):
    """A brickworks' ring kiln: a low battered block of firing chambers under a shed roof."""
    m = Model(kit, {"wall": DARK_BRICK, "roof": BROWN})
    m.block(DARK_BRICK, (0, 1.6, 0), (22, 2.6, 7.5), 0.97)
    m.box((0, 1.6, 0), (21.7, 2.6, 7.4))
    m.poly(("ashlar", (0.5, 0.46, 0.4)), (-21, 4.22, 7), (21, 4.22, 7), (21, 4.22, -7), (-21, 4.22, -7))
    for side in (1, -1):
        yaw = 0 if side > 0 else 180
        for i in range(8):
            x = (i - 3.5) * 5.1
            m.block(("paint", (0.07, 0.06, 0.055)), (x, 0.95, 7.5 * side), (1.0, 1.1, 0.06))
            m.tube(("paint", (0.07, 0.06, 0.055)), (x, 7.35 * side), 0.05, 0.05, 0, 0.1, 4)
            m.block(BRICK, (x - 1.2, 1.0, 7.52 * side), (0.22, 1.35, 0.1))
            m.block(BRICK, (x + 1.2, 1.0, 7.52 * side), (0.22, 1.35, 0.1))
            m.block(BRICK, (x, 2.25, 7.52 * side), (1.42, 0.2, 0.1))
        for i in range(9):
            m.block(WOOD, ((i - 4) * 5.1, 5.6, 6.6 * side), (0.14, 1.4, 0.14))
    m.wing(44, 15.5, 7.0, 11.6, over=1.0, wall=GREY_WOOD, plinth=False, solid=False)
    # The wing's walls would hide the open firing floor, so only its roof stays.
    drop = m.prims["paint"]
    keep = [i for i, p in enumerate(drop["pos"]) if not (p[:, 1].min() < -0.9)]
    _keep(drop, keep)
    m.box((0, 7.9, 0), (22, 0.9, 7.6))
    m.box((0, 10.0, 0), (22, 1.2, 3.4))
    return m


def _keep(prim, keep):
    """Drops all but the pieces `keep` of a surface."""
    starts, n = [], 0
    for p in prim["pos"]:
        starts.append(n)
        n += len(p)
    fresh = 0
    tris = []
    for i in keep:
        tris.append(prim["tris"][i] - starts[i] + fresh)
        fresh += len(prim["pos"][i])
    for key in ("pos", "normal", "uv", "colour"):
        prim[key] = [prim[key][i] for i in keep]
    prim["tris"], prim["n"] = tris, fresh


def chimney(kit):
    m = Model(kit)
    m.block(BRICK, (0, 1.6, 0), (2.3, 2.6, 2.3))
    m.block(STONE, (0, 4.35, 0), (2.45, 0.15, 2.45))
    m.tube(BRICK, (0, 0), 1.75, 1.05, 4.5, 32, 12)
    for y in (31, 32):
        m.tube(DARK_BRICK, (0, 0), 1.3, 1.3, y, y + 0.5, 12)
    m.box((0, 1.6, 0), (2.4, 2.7, 2.4))
    m.box((0, 11.5, 0), (1.4, 7.2, 1.4))
    m.box((0, 25.5, 0), (1.0, 6.9, 1.0))
    return m


def works_hall(kit, length=30.0):
    """A brick machine hall with piers and tall windows."""
    m = Model(kit, {"wall": BRICK, "roof": SLATE, "accent": (0.22, 0.3, 0.3)})
    m.wing(length, 14, 7.2, 11, over=0.3)
    n = int(length / 5)
    for yaw, z in ((0, 7), (180, -7)):
        m.row("church-window", length, (0, z), yaw, 1.6, n, (1.1, 0.95, 1), skip=(n // 2,))
        off = ((n // 2 + 0.5) / n - 0.5) * length * (1 if yaw == 0 else -1)
        boards(m, off, z, yaw, 3.6, 0, 4.4, ("paint", (0.25, 0.33, 0.32)))
        for i in range(n + 1):
            m.block(DARK_BRICK, ((i / n - 0.5) * (length - 0.6), 3.0, z), (0.3, 4.0, 0.16))
        m.strip("cornice", length, (0, z), yaw, 7.2, trim=DARK_BRICK[1])
    for side in (1, -1):
        m.row("window-arched", 9, (length / 2 * side, 0), 90 * side, 2, 3, (1.2, 1.6, 1))
    return m


def saw_hall(kit):
    """A weaving-shed roof: four teeth, glazed on their upright faces."""
    m = Model(kit, {"wall": BRICK})
    w, d, eave, teeth = 13.0, 24.0, 5.2, 4
    for s in (1, -1):
        m.poly(BRICK, (-w * s, -1, d / 2 * s), (w * s, -1, d / 2 * s), (w * s, eave, d / 2 * s), (-w * s, eave, d / 2 * s))
        m.poly(BRICK, (w * s, -1, d / 2 * s), (w * s, -1, -d / 2 * s), (w * s, eave, -d / 2 * s), (w * s, eave, d / 2 * s))
        m.row("window-arched", 2 * w, (0, d / 2 * s), 0 if s > 0 else 180, 1.6, 8, (1.2, 1.5, 1), skip=(4,))
        boards(m, w / 8 * s, d / 2 * s, 0 if s > 0 else 180, 3.0, 0, 3.8, ("paint", (0.25, 0.33, 0.32)))
        m.row("window-arched", d, (w * s, 0), 90 * s, 1.6, 6, (1.2, 1.5, 1))
    step = d / teeth
    for i in range(teeth):
        back, front = -d / 2 + i * step, -d / 2 + (i + 1) * step
        m.poly(SLATE, (-w, eave, front), (w, eave, front), (w, eave + 3, back), (-w, eave + 3, back))
        m.poly(("glass", (0.22, 0.27, 0.29)), (w, eave, back), (-w, eave, back), (-w, eave + 3, back), (w, eave + 3, back))
        for s in (1, -1):
            side = [(w * s, eave, front), (w * s, eave, back), (w * s, eave + 3, back)]
            m.poly(BRICK, *(side if s > 0 else side[::-1]))
        m.box((0, eave + 0.75, back + step * 0.375), (w, 0.75, step * 0.375))
        m.box((0, eave + 2.25, back + step * 0.125), (w, 0.75, step * 0.125))
    m.box((0, (eave - 1) / 2, 0), (w, (eave + 1) / 2, d / 2))
    return m


def drying_shed(kit):
    """A long low shed with slatted sides, where raw bricks dry in the wind."""
    m = Model(kit, {"roof": BROWN})
    m.wing(32, 7, 3.0, 5.4, wall=("paint", (0.16, 0.13, 0.1)), over=0.7, plinth=False)
    for s in (1, -1):
        for y in np.arange(0.4, 3.0, 0.42):
            m.block(GREY_WOOD, (0, y, 3.55 * s), (16, 0.13, 0.03))
        for i in range(11):
            m.block(WOOD, ((i - 5) * 3.18, 1.0, 3.62 * s), (0.1, 2.0, 0.08))
    return m


def yard_wall(kit, look, cap, height=2.4, length=6.0):
    m = Model(kit)
    m.block(look, (0, (height - SINK) / 2, 0), (length / 2, (height + SINK) / 2, 0.22))
    if cap[0] == "tiles":
        for s in (1, -1):
            m.poly(cap, (-length / 2 * s, height, 0.42 * s), (length / 2 * s, height, 0.42 * s), (length / 2 * s, height + 0.3, 0), (-length / 2 * s, height + 0.3, 0))
        for s in (1, -1):
            end = [(length / 2 * s, height, 0.42), (length / 2 * s, height, -0.42), (length / 2 * s, height + 0.3, 0)]
            m.poly(look, *(end if s > 0 else end[::-1]))
    else:
        m.block(cap, (0, height + 0.08, 0), (length / 2, 0.08, 0.3))
    m.box((0, (height + 0.15 - SINK) / 2, 0), (length / 2, (height + 0.15 + SINK) / 2, 0.25))
    return m


SINK = 0.8


def gate_pillars(kit):
    """A farm gate without its leaves: 7 m clear between two pillars."""
    m = Model(kit, {"roof": RED})
    for s in (1, -1):
        m.block(WHITE, (3.95 * s, 1.2, 0), (0.45, 2.2, 0.45))
        m.tube(RED, (3.95 * s, 0), 0.8, 0.05, 3.4, 4.1, 4)
        m.box((3.95 * s, 1.2, 0), (0.45, 2.2, 0.45))
    return m


def field_wall(kit):
    """A dry stone wall between fields, which a tank pushes over."""
    m = Model(kit)
    for i in range(6):
        h = 0.95 + 0.12 * ((i * 5) % 3)
        m.block(("ashlar", (0.5 + 0.04 * (i % 3), 0.5, 0.47)), ((i - 2.5) * 1.0, (h - 0.6) / 2, 0), (0.5, (h + 0.6) / 2, 0.32), 0.9)
    m.box((0, 0.25, 0), (3, 0.85, 0.32))
    return m


def brick_stack(kit):
    m = Model(kit)
    for x in (-1.55, 0, 1.55):
        for z in (-0.8, 0.8):
            h = 2.3 if (x, z) != (1.55, 0.8) else 1.7
            m.block(("brick", (0.8, 0.45 + 0.03 * x, 0.33)), (x, h / 2 - 0.1, z), (0.72, h / 2 + 0.1, 0.74))
    m.box((0, 1.0, 0), (2.3, 1.25, 1.55))
    return m


def granite_block(kit):
    m = Model(kit)
    m.block(("ashlar", (0.6, 0.6, 0.61)), (0, 0.8, 0), (1.7, 1.2, 1.15))
    m.block(("ashlar", (0.66, 0.65, 0.65)), (0.35, 2.55, -0.1), (1.2, 0.55, 0.95))
    m.box((0, 0.8, 0), (1.7, 1.2, 1.15))
    m.box((0.35, 2.55, -0.1), (1.2, 0.55, 0.95))
    return m


def hop_row(kit):
    """12 m of a hop garden: two poles, a wire along the top, bines on their strings."""
    m = Model(kit)
    rng = np.random.default_rng(6)
    leaf = [(0.2, 0.33, 0.1), (0.25, 0.4, 0.12), (0.3, 0.45, 0.15), (0.45, 0.55, 0.22)]
    for x in (-3, 3):
        m.tube(GREY_WOOD, (x, 0), 0.11, 0.08, -0.6, 6.3, 6)
    m.block(IRON, (0, 6.1, 0), (6, 0.015, 0.015))
    for i in range(11):
        x = (i - 5) * 1.12
        lean = 0.35 if i % 2 else -0.35
        for k in range(26):
            y = 0.3 + 5.8 * (k + rng.random()) / 26
            wide = 0.18 + 0.3 * min(1, y / 4)
            c = np.array([x + rng.normal(0, 0.12), y, lean * y / 6 + rng.normal(0, 0.12)])
            a, tilt = rng.uniform(0, math.tau), rng.uniform(-0.6, 0.6)
            u = np.array([math.cos(a), 0, math.sin(a)]) * wide
            v = np.array([math.sin(a) * math.sin(tilt), math.cos(tilt), -math.cos(a) * math.sin(tilt)]) * wide * 1.2
            m.poly(("paint", leaf[rng.integers(4)]), c - v, c + u * 0.8, c + v, c - u * 0.8)
    m.box((0, 2.8, 0), (6, 3.4, 0.4))
    return m


def sluice(kit):
    """The little house over the outlet of a fishpond."""
    m = Model(kit, {"roof": SLATE})
    m.wing(3.4, 2.8, 2.6, 4.2, wall=STONE, over=0.3)
    m.part("door-porch", (0, 0.1, 1.4), 0, (0.8, 0.85, 0.3))
    return m


def crane(kit):
    """A quarryman's derrick: a mast, a boom and its stone foot."""
    m = Model(kit)
    m.block(STONE, (0, 0.4, 0), (1.5, 1.2, 1.5))
    m.tube(WOOD, (0, 0), 0.28, 0.2, 1.6, 13, 8)
    n = 12
    for i in range(n):
        a = i / n
        m.block(WOOD, (0.6 + 9 * a, 3 + 8 * a, 0), (0.42, 0.5, 0.14))
    m.block(IRON, (9.4, 6.4, 0), (0.04, 4.2, 0.04))
    m.block(IRON, (9.4, 2.4, 0), (0.25, 0.3, 0.15))
    m.box((0, 0.4, 0), (1.5, 1.2, 1.5))
    m.box((0, 7.3, 0), (0.28, 5.7, 0.28))
    return m


def open_barn(kit):
    """A barn with a way through its middle, 6.4 m wide and 4.6 high: a tank drives, hides
    and shoots through it."""
    m = Model(kit, {"roof": RED})
    look = ("ashlar", (0.6, 0.56, 0.48))
    m.wing(18, 10, 4.8, 10, wall=("paint", (0.4, 0.3, 0.2)), plinth=False, solid=False)
    planks = m.prims["paint"]
    _keep(planks, [i for i, p in enumerate(planks["pos"]) if p[:, 1].min() > -0.9])
    for s in (1, -1):
        m.block(look, (6.1 * s, 1.9, 0), (2.9, 2.9, 5))
        m.box((6.1 * s, 1.9, 0), (2.9, 2.9, 5))
        gable = [(9 * s, 4.8, 5), (9 * s, 4.8, -5), (9 * s, 9.9, 0)]
        m.poly(look, *(gable if s > 0 else gable[::-1]))
        m.block(WOOD, (0, 4.7, 4.9 * s), (3.3, 0.2, 0.15))
        for x in (-6, 6):
            boards(m, x, 5 * s, 0 if s > 0 else 180, 2.6, 0.8, 3.8, GREY_WOOD)
    for i in range(3):
        share = 1 - (i + 0.5) / 3
        m.box((0, 5.7 + 1.7 * i, 0), (9, 0.85, 5 * share))
    return m


def ruin(kit):
    """A roofless house. Its front lies open; its back wall has a hole one shoots through,
    with a sill that hides the hull."""
    m = Model(kit)
    old, plaster = ("ashlar", (0.55, 0.52, 0.46)), ("plaster", (0.72, 0.66, 0.55))

    def wall(x, z, hx, hz, high, look=old):
        m.block(look, (x, (high - 1) / 2, z), (hx, (high + 1) / 2, hz))
        m.box((x, (high - 1) / 2, z), (hx, (high + 1) / 2, hz))

    for s in (1, -1):
        wall(5.2 * s, 5, 1.8, 0.35, 3.4 if s > 0 else 4.4, plaster)  # front, 6.8 m open
        wall(7 * s, 0, 0.35, 5.3, 4.8 if s > 0 else 3.9, plaster)
        wall(4.4 * s, -5, 2.6, 0.35, 4.6 if s > 0 else 5.4)
    wall(0, -5, 1.8, 0.35, 0.9)
    for x, z, r in ((-5.4, 6.6, 0.5), (5.8, 7.0, 0.4), (6.2, -6.4, 0.5)):
        m.block(old, (x, 0.1, z), (r, 0.3, r * 0.8), 0.8)
    return m


def press_house(kit, wall, band):
    """A wine press house, the front of a cellar dug into the bank behind it."""
    m = Model(kit, {"wall": wall, "roof": RED, "accent": band})
    m.wing(7.5, 5.6, 2.9, 5.6, along="z")
    m.block(("plaster", band), (0, 0.1, 0), (2.88, 0.75, 3.83))
    m.part("door", (0, 0.3, 3.82), 0, (1.25, 0.9, 1))
    for s in (1, -1):
        m.part("window-plain", (2.8 * s, 1.5, 0), 90 * s, (0.7, 0.55, 1))
    m.part("window-plain", (0, 3.6, 3.75), 0, (0.6, 0.5, 1))
    return m


def vine_row(kit):
    """12 m of vines on wires, about as high as a tank's hull."""
    m = Model(kit)
    rng = np.random.default_rng(8)
    leaf = [(0.24, 0.36, 0.12), (0.3, 0.42, 0.14), (0.42, 0.46, 0.16), (0.55, 0.44, 0.16)]
    for i in range(5):
        m.block(GREY_WOOD, ((i - 2) * 2.9, 0.6, 0), (0.05, 1.2, 0.05))
    for y in (0.8, 1.6):
        m.block(IRON, (0, y, 0), (6, 0.012, 0.012))
    for _ in range(190):
        c = np.array([rng.uniform(-5.9, 5.9), rng.uniform(0.5, 1.75), rng.normal(0, 0.14)])
        a, wide = rng.uniform(0, math.tau), rng.uniform(0.14, 0.27)
        u, v = np.array([math.cos(a), 0, math.sin(a)]) * wide, np.array([0.05, wide, 0])
        m.poly(("paint", leaf[rng.integers(4)]), c - v, c + u, c + v, c - u)
    m.box((0, 0.8, 0), (6, 1.0, 0.3))
    return m


def plague_column(kit):
    m = Model(kit)
    for half, y in ((2.6, 0.2), (2.0, 0.65), (1.1, 1.8)):
        m.block(STONE, (0, y - 0.3, 0), (half, 0.55 if half > 1.5 else 1.3, half))
    m.tube(STONE, (0, 0), 0.55, 0.42, 2.8, 9, 12)
    m.block(STONE, (0, 9.2, 0), (0.75, 0.25, 0.75))
    m.part("finial", (0, 9.8, 0), 0, (1.4, 1.4, 1.4))
    m.box((0, 0.2, 0), (2.4, 0.9, 2.4))
    m.box((0, 5.2, 0), (0.7, 4.1, 0.7))
    return m


def make(kit):
    c = cottage
    green, blue, red = (0.24, 0.35, 0.26), (0.24, 0.33, 0.42), (0.45, 0.2, 0.15)
    return {
        "cottage-1": c(kit, WHITE, RED, green),
        "cottage-2": c(kit, OCHRE, RUST, (0.36, 0.26, 0.18), side=-1),
        "cottage-3": c(kit, SKY, RED, blue, "window-arched", 17),
        "cottage-4": c(kit, ROSE, BROWN, red, "window-shutters", 13, -1),
        "farm-1": farm_corner(kit, CREAM, RED, green),
        "farm-2": farm_corner(kit, SAGE, BROWN, red),
        "barn-1": barn(kit, ("ashlar", (0.6, 0.56, 0.48)), RED),
        "barn-2": barn(kit, ("brick", (0.72, 0.45, 0.35)), BROWN, 24, 10.5),
        "town-1": town_house(kit, CREAM, RED, green, 2, 12, "window-framed"),
        "town-2": town_house(kit, ROSE, RUST, red, 3, 11, "window-arched", trade="sign-pretzel"),
        "town-3": town_house(kit, SAGE, SLATE, blue, 3, 14, "window-framed", hip=3.5, trade="sign-cup"),
        "town-4": town_house(kit, OCHRE, RED, (0.36, 0.26, 0.18), 2, 14, "window-shutters", shop=False),
        "town-5": town_house(kit, SKY, BROWN, (0.36, 0.26, 0.18), 3, 12, "window-arched", shop=False),
        "terrace-1": terrace(kit, BRICK),
        "terrace-2": terrace(kit, OCHRE, 3, BROWN),
        "church": church(kit),
        "chapel": chapel(kit),
        "town-hall": town_hall(kit),
        "hop-kiln": hop_kiln(kit),
        "ring-kiln": ring_kiln(kit),
        "brick-chimney": chimney(kit),
        "works-hall-1": works_hall(kit),
        "works-hall-2": works_hall(kit, 20),
        "saw-hall": saw_hall(kit),
        "drying-shed": drying_shed(kit),
        "yard-wall": yard_wall(kit, WHITE, RED),
        "brick-wall": yard_wall(kit, BRICK, STONE),
        "gate": gate_pillars(kit),
        "field-wall": field_wall(kit),
        "brick-stack": brick_stack(kit),
        "granite-block": granite_block(kit),
        "hop-row": hop_row(kit),
        "sluice": sluice(kit),
        "crane": crane(kit),
        "plague-column": plague_column(kit),
        "open-barn": open_barn(kit),
        "ruin": ruin(kit),
        "press-house-1": press_house(kit, WHITE, (0.3, 0.42, 0.6)),
        "press-house-2": press_house(kit, CREAM, (0.62, 0.3, 0.2)),
        "vine-row": vine_row(kit),
    }
