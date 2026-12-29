"""Sklepy: a wine village on a loess slope, different on each side.

Its idea is that the straight way is never the only one. Rain and carts have cut the slope
into sunken lanes and ravines, and the vintners' barns and ruins stand open, so nearly every
strong place can be reached or shot at from somewhere unexpected. Nothing is mirrored: west
has the manor and a chapel hill in the valley, east the village and the higher ground. What
serves both teams alike lies equally far from both spawns; `check.py` measures it.
Lanes from north to south: the vineyards, the cellar lane, the village, the meadows.
"""

import math

import numpy as np

from land import Land, curve, facing, rect, smooth

VINES = [(-345, 40), (-322, -50), (-282, -128), (-205, -178), (-130, -168), (-62, -205), (6, -188), (70, -222), (150, -205), (228, -228), (292, -180), (330, -120), (340, -60)]
CELLARS = [(-345, 40), (-290, 10), (-232, -18), (-160, -52), (-88, -26), (-18, -58), (52, -30), (124, -68), (200, -62), (270, -84), (340, -60)]
VILLAGE = [(-345, 40), (-292, 84), (-236, 118), (-160, 124), (-84, 152), (-10, 148), (62, 170), (122, 156), (178, 116), (236, 84), (290, 20), (340, -60)]
MEADOWS = [(-345, 40), (-338, 130), (-300, 236), (-214, 304), (-110, 296), (-20, 330), (80, 318), (178, 338), (268, 286), (318, 190), (330, 70), (340, -60)]

SQUARE, CROSS, FORD, OAKS = (-11, -54), (-26, -196), (15, 156), (42, 323)
KEYS = [
    ("Vineyard cross", CROSS, CROSS),
    ("Cellar square", SQUARE, SQUARE),
    ("Mill crossing", FORD, FORD),
    ("Meadow oaks", OAKS, OAKS),
    ("Hill over the cellars", (-222, -168), (168, -212)),
    ("Mouth of the cellar lane", (-232, -18), (218, -68)),
    ("Strong yard", (-160, 156), (188, 102)),
]
# Spots for players to find: name, whose side it lies on (None: both), where one stands and
# what one hits. The n-th of one side pairs with the n-th of the other.
ANGLES = [
    ("Gully above the square", 0, (-58, -128), SQUARE),
    ("Ruin above the square", 1, (34, -126), SQUARE),
    ("Barn by the brook", 0, (-88, 214), FORD),
    ("Barn above the village", 1, (81, 92), FORD),
    ("Notch in the chapel hill", 0, (-184, 72), (62, 170)),
    ("Notch beside the church", 1, (194, 36), (-84, 152)),
    ("Gully among the vines", 0, (-150, -232), (-78, -196)),
    ("Gully behind the barn", 1, (84, -250), CROSS),
    ("Under the brook's bank", None, (32, 259), OAKS),
]


def build():
    m = Land("sklepy", "Sklepy", "A wine village on a loess slope cut by sunken cellar lanes and ravines; no two sides are alike.", 1.75, water=-2.4, sun=(150, 40), look="autumn", seed=52)
    X, Z = m.X, m.Z

    # The land: a loess plateau in the north, a slope, a valley that rises to the east.
    edge = np.interp(X, [-448, -300, -180, -40, 60, 200, 330, 448], [-150, -116, -92, -84, -70, -112, -128, -170])
    m.h += 6 * smooth((60 - Z) / 100) + 10 * smooth((edge - Z) / 78)
    m.h += 7 * smooth((X - 130) / 150) * smooth((262 - Z) / 90)
    m.h += 4 * smooth((-345 - Z) / 80) + 7 * smooth((Z - 372) / 70)
    m.hill(-226, 66, 62, 44, 9, yaw=20, flat=0.15)  # the chapel hill
    m.hill(182, 66, 50, 34, 4.5, yaw=-20, flat=0.3)  # the church terrace
    m.hill(-205, -205, 60, 44, 6.5, flat=0.15)
    m.hill(232, -262, 56, 40, 5.5, yaw=15, flat=0.15)
    m.hill(-24, -240, 46, 40, 5, flat=0.2)
    m.hill(92, -262, 40, 30, 4, flat=0.2)
    m.hill(-104, 226, 48, 26, 4.5, yaw=-15, flat=0.2)
    m.hill(70, 246, 40, 24, 4, yaw=10, flat=0.2)
    # What hides each base: a swell in the west, a shoulder of the slope in the east.
    m.ridge([(-296, -78), (-286, -20), (-296, 40), (-284, 120), (-300, 180)], 34, 7.5, flat=0.12)
    m.ridge([(286, -176), (280, -120), (290, -60), (276, 10), (292, 110)], 34, 7, flat=0.12)
    # Terraces of the vineyards, and banks in the valley.
    for line in ([(-170, -262), (-160, -190), (-168, -130)], [(-100, -184), (-98, -160), (-90, -132)], [(28, -204), (30, -180), (36, -158)], [(64, -228), (62, -176)], [(2, -204), (4, -166)], [(-130, -198), (-134, -140)], [(252, -222), (258, -165)], [(118, -250), (112, -200), (124, -150)], [(182, -262), (190, -204), (176, -150)], [(-250, -240), (-246, -160)]):
        m.balk(*line, height=3.2)
    for line in ([(-196, 160), (-190, 230)], [(14, 239), (50, 238)], [(-120, 60), (-108, 112)], [(236, 130), (244, 220)], [(-60, 278), (-66, 346)], [(20, 296), (30, 360)], [(130, 300), (124, 366)], [(-160, 276), (-168, 346)], [(-254, 250), (-262, 330)], [(224, 262), (232, 350)], [(76, 298), (72, 350)], [(150, 312), (156, 366)]):
        m.balk(*line, height=2.6)
    m.balk((-116, 234), (-44, 238), height=4)
    # The stream, fordable all along.
    stream = curve([(-448, 214), (-330, 206), (-230, 252), (-130, 258), (-40, 262), (40, 280), (150, 272), (240, 250), (330, 226), (448, 236)])
    d, _, _ = m.along(stream, 60)
    w = 1 - smooth((d - 5) / 26)
    m.h = m.h * (1 - w) - 3.0 * w
    m.roughen(0.22)
    m.paint("dirt", d < 5)
    m.paint("field", (Z > 176) & (Z < 236) & (X > -200) & (X < -118))
    m.paint("field", (Z > 20) & (Z < 124) & (X > -70) & (X < 60))
    m.paint("field", (Z < -140) & (Z > -262) & (X > -250) & (X < 260))

    # Roads, and the lanes cut into the loess: 5 m deep, their walls too steep to climb.
    m.road(VINES, 8, "dirt", ease=18)
    m.road(VILLAGE, 10, "road", ease=24)
    m.road([(x, z) for x, z in VILLAGE if 20 < x < 200], 12, "cobble", ease=24)
    m.road(MEADOWS, 8, "dirt", ease=18)
    lane = CELLARS[2:9]
    m.road(CELLARS, 11, "dirt", ease=40, blend=9)
    m.road(lane, 12, "dirt", ease=70, blend=8, cut=4.6, join=70)
    spur = lambda points, cut, width=8, ease=46: m.road(points, width, "dirt", ease=ease, blend=7, cut=cut, join=45)
    # Notches: two banks with a tank's width between them, which show one place only.
    spots = {name: (spot, target) for name, _, spot, target in ANGLES}
    for name, back, fore, high in (("Notch in the chapel hill", 8, 31, 6.4), ("Notch beside the church", 4, 34, 3.4), ("Under the brook's bank", 6, 15, 3.4)):
        (x, z), (tx, tz) = spots[name]
        d = math.dist((x, z), (tx, tz))
        ux, uz = (tx - x) / d, (tz - z) / d
        for s in (7.6, -7.6):
            m.balk((x - ux * back - uz * s, z - uz * back + ux * s), (x + ux * fore - uz * s, z + uz * fore + ux * s), height=high)

    # Ravines up to the vineyards, hollow ways down to the village, tracks to the meadows.
    spur([(-88, -26), (-98, -70), (-84, -112), (-92, -184)], 3.2)
    spur([(124, -68), (112, -112), (128, -160), (112, -212)], 3.2)
    spur([(-18, -58), (-32, -10), (-12, 60), (-10, 148)], 1.8)
    spur([(52, -30), (66, 20), (50, 80), (62, 170)], 1.8)
    spur([(-160, -52), (-146, 0), (-164, 60), (-160, 124)], 1.5)
    spur([(200, -62), (212, -10), (206, 60), (196, 106)], 1.5)
    spur([(-10, 148), (8, 214), (-14, 280), (-20, 330)], 0, ease=20)
    spur([(178, 116), (208, 180), (200, 270), (178, 338)], 0, ease=20)
    spur([(-160, 124), (-226, 170), (-230, 240), (-214, 304)], 0, ease=20)

    # The square: the lane widens between the cellars.
    floor = m.height(*SQUARE)
    m.level([(SQUARE[0] + 25 * math.cos(a), SQUARE[1] + 19 * math.sin(a)) for a in np.arange(0, 6.2, 0.5)], floor, 8)
    m.paint("cobble", ((X - SQUARE[0]) / 27) ** 2 + ((Z - SQUARE[1]) / 21) ** 2 < 1)

    # Gullies to shoot from: a straight cut that shows one place and hides the tank.
    def gully(spot, target, back=22, fore=12, cut=2.0):
        d = math.dist(spot, target)
        ux, uz = (target[0] - spot[0]) / d, (target[1] - spot[1]) / d
        m.road([(spot[0] - ux * back, spot[1] - uz * back), (spot[0] + ux * fore, spot[1] + uz * fore)], 6.5, "grass", ease=16, blend=6.5, cut=cut)

    gully(*spots["Gully above the square"])
    gully(*spots["Gully among the vines"], back=14, cut=2.8)
    gully(*spots["Gully behind the barn"], fore=18, cut=3.2)
    gully(*spots["Ruin above the square"], back=8, fore=30, cut=1.6)

    m.team((-345, 40), 38, (-378, 40), (1, 0))
    m.team((340, -60), 38, (373, -60), (-1, 0))
    for name, points in (("Vineyards", VINES), ("Cellar lane", CELLARS), ("Village", VILLAGE), ("Meadows", MEADOWS)):
        m.route(name, points)

    # Buildings one shoots through: they face what their spot aims at.
    for model, name in (("ruin", "Ruin above the square"), ("open-barn", "Barn by the brook"), ("open-barn", "Barn above the village")):
        (x, z), (tx, tz) = spots[name]
        d = math.dist((x, z), (tx, tz))
        if model == "ruin":  # one stands inside
            m.put(model, x, z, facing(x - tx, z - tz), pad=5)
        else:  # one stands behind the barn and shoots through it
            k = 13 / d
            m.put(model, x + (tx - x) * k, z + (tz - z) * k, facing(tx - x, tz - z), pad=6)

    def beside(line, x, side, off):
        """A spot `off` metres from a lane where it passes `x`; `side` 1 is the right of one
        driving east (south). Returns it and the yaw that looks at the lane."""
        px, pz = m.trace(curve(line), np.linspace(0, 1400, 1401))
        i = int(np.abs(px - x).argmin())
        i = min(max(i, 2), len(px) - 3)
        dx, dz = px[i + 2] - px[i - 2], pz[i + 2] - pz[i - 2]
        n = math.hypot(dx, dz)
        nx, nz = -dz / n * side, dx / n * side
        return px[i] + nx * off, pz[i] + nz * off, facing(-nx, -nz)

    # Press houses dug into the walls of the cellar lane.
    for i, (x, side) in enumerate([(-204, 1), (-186, -1), (-136, 1), (-122, -1), (-62, 1), (-56, -1), (26, 1), (34, -1), (78, 1), (92, -1), (150, 1), (164, -1), (176, 1)]):
        px, pz, yaw = beside(CELLARS, x, side, 11.5)
        lx, lz, _ = beside(CELLARS, x, side, 0)
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        spot = lambda a, b: (px + a * c + b * s, pz - a * s + b * c)
        m.level([spot(-4.5, -2), spot(4.5, -2), spot(4.5, 8), spot(-4.5, 8)], m.height(lx, lz), 3.5)
        m.put(f"press-house-{1 + i % 2}", px, pz, yaw)
    for a in (-125, -92, -58, 52, 84):
        x, z = SQUARE[0] + 29 * math.cos(math.radians(a)), SQUARE[1] + 23 * math.sin(math.radians(a))
        m.level([(x + 6 * math.cos(t), z + 6 * math.sin(t)) for t in np.arange(0, 6.2, 0.7)], floor, 4)
        m.put("press-house-1" if a % 4 else "press-house-2", x, z, facing(SQUARE[0] - x, SQUARE[1] - z))

    # The west's strong place: a manor farm, walled, with one gate and one breach.
    m.put("town-4", -162, 192, 180, pad=5)
    m.put("barn-2", -202, 164, 90, pad=5)
    m.put("farm-1", -118, 172, -90, pad=5)
    m.run("yard-wall", (-196, 146), (-136, 146), gates=[(32, 13), (54, 6)])
    m.put("tall-silo", -178, 212, pad=3)
    m.put("chapel", -236, 82, 90, pad=4)
    # The east's: the church on its terrace, its yard open to the slope behind.
    m.put("church", 160, 84, 60, pad=6)
    m.run("yard-wall", (166, 58), (190, 66))
    m.run("yard-wall", (140, 108), (150, 122))
    # The village between them, its street crooked, its yards open to the brook.
    for x, side, model, off in [(76, 1, "farm-2", 19), (106, 1, "cottage-3", 16.5), (134, 1, "town-1", 14), (166, 1, "cottage-2", 15.5), (214, 1, "farm-1", 19), (84, -1, "cottage-2", 15.5), (108, -1, "town-4", 14), (236, -1, "cottage-1", 15.5)]:
        px, pz, yaw = beside(VILLAGE, x, side, off)
        m.put(model, px, pz, yaw, pad=5)
    m.put("barn-1", 134, 214, 6, pad=5)
    m.put("barn-1", 60, 222, 100, pad=5)
    m.put("barn-2", 176, 184, 60, pad=5)
    # The mill at the crossing, and single farms that part the lanes.
    m.put("works-hall-2", 46, 202, 78, 0.9, pad=5)
    m.put("sluice", 60, 264, 180, pad=3)
    m.put("cottage-3", 0, 84, 190, pad=5)
    m.put("hop-kiln", -66, -250, 8, pad=5)  # the press on the plateau
    m.put("barn-1", 8, -248, -20, pad=5)
    m.put("ruin", 206, -174, 215, pad=5)
    m.put("barn-1", -236, -128, 30, pad=5)
    m.put("cottage-2", 296, -216, 230, pad=5)
    m.put("cottage-4", -262, 210, 60, pad=5)
    m.put("barn-1", 262, 176, 80, pad=5)
    m.put("barn-1", -150, 268, 20, pad=5)
    m.put("ruin", 112, 344, 40, pad=5)
    m.put("barn-2", -98, 338, -10, pad=5)
    m.put("barn-1", 236, 38, 80, pad=5)
    m.put("barn-1", -110, 20, 100, pad=5)
    m.put("barn-1", 118, 30, 70, pad=5)
    m.put("farm-2", -262, 150, 110, pad=5)

    for x, z, scale in [(-300, -96, 1.7), (-250, -160, 1.8), (-176, -186, 1.7), (-146, -152, 1.6), (-108, -196, 1.7), (-44, -214, 1.6), (-6, -172, 1.7), (24, -204, 1.6), (56, -194, 1.8), (88, -228, 1.7), (140, -190, 1.7), (160, -224, 1.6), (212, -240, 1.8), (252, -196, 1.7), (300, -152, 1.7), (-318, 84, 1.7), (-262, 88, 1.6), (-120, 128, 1.6), (-60, 136, 1.6), (-34, 162, 1.5), (260, 86, 1.7), (300, 30, 1.7), (-330, 180, 1.8), (-282, 270, 1.8), (-236, 290, 1.7), (-186, 316, 1.8), (-120, 312, 1.7), (-40, 316, 1.7), (6, 338, 1.7), (60, 306, 1.7), (110, 306, 1.7), (156, 346, 1.8), (214, 304, 1.8), (258, 300, 1.7), (300, 240, 1.8), (326, 140, 1.8), (320, 20, 1.7), (-26, 30, 1.6), (64, 48, 1.6), (-172, 24, 1.6), (222, 24, 1.6)]:
        m.scatter("rock", x, z, x * 7 % 180, scale, sink=0.2)
    m.settle()

    # Vines in blocks whose rows turn from one to the next.
    free = lambda x, z, room: m.gap(x, z) > room and all(m.ground(x + a, z + b) not in ("dirt", "road", "cobble") for a in (-6, 0, 6) for b in (-3, 3)) and all(math.dist((x, z), spot) > 13 for _, _, spot, _ in ANGLES)
    for x0, z0, columns, rows, yaw in [(-232, -238, 4, 6, 12), (-146, -240, 3, 6, 80), (-60, -166, 3, 4, -5), (46, -246, 3, 5, 75), (72, -170, 3, 5, 0), (146, -262, 3, 5, 20), (156, -178, 2, 5, 85), (-192, -124, 3, 5, 10), (-46, 58, 4, 6, 85), (6, 34, 3, 5, 5)]:
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for i in range(columns):
            for j in range(rows):
                a, b = i * 12.2, j * 5.5
                x, z = x0 + a * c + b * s, z0 - a * s + b * c
                if free(x, z, 6.5):
                    m.put("vine-row", x, z, yaw)

    m.plant(["tree-10", "tree-11"], [(x + 5, float(np.interp(x, [p[0] for p in stream], [p[1] for p in stream])) + (15 if i % 2 else -15)) for i, x in enumerate(range(-420, 430, 26))])
    m.plant(["tree", "tree-3"], [(x, z) for x, z in ((36, 340), (52, 336), (30, 312), (64, 330), (24, 344), (-20, -78), (2, -30), (-214, 98), (-250, 62), (138, 82), (186, 110))])
    m.plant(["tree", "tree-3", "tree-8"], m.wood(rect(-440, 330, 440, 440), 18))
    m.plant(["tree", "tree-2", "tree-3"], m.wood(rect(-440, -440, 440, -290), 18))
    m.plant(["tree", "tree-3"], m.wood([(-440, -280), (-330, -280), (-320, -90), (-440, -30)], 16))
    m.plant(["tree-8", "tree-3", "tree-2"], m.wood([(440, -280), (320, -290), (330, -150), (440, -130)], 16))
    m.plant(["tree", "tree-8"], m.wood([(440, 20), (350, 30), (350, 320), (440, 320)], 17))
    m.plant(["tree", "tree-8"], m.wood([(-440, 100), (-370, 110), (-350, 320), (-440, 320)], 17))
    m.plant(["tree-9", "tree-5"], [(x, z) for x in range(-104, -20, 14) for z in range(196, 246, 13)] + [(x, z) for x in range(224, 300, 15) for z in range(110, 170, 14)], (0.75, 0.95), 3)
    m.plant(["bush-light", "bush-medium", "bush-dense"], m.wood(rect(-300, -130, 290, 130), 30))
    m.ambushes(32)
    return m
