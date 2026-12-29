"""Hradby: a siege, at sunset. The two teams have nothing alike.

West are the besiegers: open fields, zigzag trenches, a battery mound with long views, a
wood; much room and little wall. East are the besieged: a castle on its rock above a dense
town with crooked streets, behind a town wall. The wall is where both arrive at the same
time. It opens in three places (a gate, a breach, a fallen corner), and both its ends can
be turned, through the wood in the north and along the mill stream in the south.
"""

import math

import numpy as np

from land import Land, curve, rect, smooth
from themed import banks, cover, keep, ramp, set_, street, strew, way

W, E = (-304, 71), (268, -64)
WOOD = [W, (-290, -60), (-230, -196), (-150, -270), (20, -276), (160, -270), (238, -226), (286, -150), E]
GATE = [W, (-214, 10), (-150, -66), (-62, -96), (6, -128), (66, -150), (128, -122), (176, -92), (226, -84), E]
BREACH = [W, (-226, 74), (-150, 42), (-76, 58), (-4, 22), (56, 38), (98, 2), (150, 8), (196, -30), (236, -56), E]
STREAM = [W, (-262, 166), (-170, 232), (-60, 214), (40, 262), (140, 236), (222, 172), (262, 80), (276, 0), E]
WALL = [(-20, -226), (-36, -128), (-20, -50), (-44, 24), (-26, 96), (-48, 172)]
KEYS = [
    ("Wood's edge", (-100, -272), (-100, -272)),
    ("Before the gate", (-50, -102), (-50, -102)),
    ("The breach", (-22, 32), (-22, 32)),
    ("Mill meadow", (28, 255), (28, 255)),
]
# Hidden firing spots, in pairs: name, whose side, where one stands, what one hits.
ANGLES = [
    ("Trench below the mound", 0, (-88, -17), (-106, 52)),
    ("Castle foot", 1, (20, -71), (70, 26)),
    ("Long trench", 0, (-158, 168), (-194, 61)),
    ("Mill garden", 1, (155, 80), (255, 94)),
    ("Mound's back", 0, (-115, -153), (-198, -226)),
    ("Lane behind the gate", 1, (67, 161), (61, 30)),
]


def build():
    m = Land("hradby", "Hradby", "A siege at sunset: open trenches and a battery mound in the west, a walled town under its castle in the east. The two sides have nothing alike.", 1.5, sun=(-62, 17), look="evening", seed=71)
    X, Z = m.X, m.Z
    # The besieged live higher: the town rises to the castle's rock.
    m.h += 3 * smooth((X - 10) / 60) + 5 * smooth((-305 - Z) / 60) + 7 * smooth((np.abs(X + 10) - 355) / 24) + 6 * smooth((Z - 290) / 60)
    m.level([(212, -140), (330, -146), (344, 12), (250, 22), (208, -20)], 12.0, 30)
    # The besiegers' ground: a battery mound, a bank before the camp, trenches.
    m.hill(-118, 134, 62, 40, 9, yaw=20, flat=0.3)
    m.ridge([(-250, -10), (-236, 40), (-246, 104), (-222, 140)], 28, 6.5, flat=0.12)
    for z0, z1, x in ((-150, -40, -196), (-20, 30, -176), (-120, -70, -104), (-30, 26, -98), (84, 104, -112), (-190, -140, -110), (170, 200, -120)):
        n = 3
        line = [(x + 11 * (-1) ** i, z0 + (z1 - z0) * i / n) for i in range(n + 1)]
        m.ridge(line, 9, 2.8, flat=0.15)
    # What the besieged threw up behind the breach.
    m.balk((-22, 62), (-14, 84), height=2.4, width=8)
    m.balk((-14, -2), (-4, 12), height=2.4, width=8)
    banks(m, rect(-240, 180, -80, 280), spacing=62, yaw=70)
    m.roughen(0.25)
    m.paint("field", (X < -30) & (np.abs(Z - 10 + 12 * np.sin(X / 31)) < 135) & (X > -240))
    # The mill stream: dry in summer, a hollow way under the south wall.
    d, _, _ = m.along(curve(STREAM[2:7]), 40)
    m.h -= 3.2 * (1 - smooth((d - 9) / 18))

    way(m, WOOD, 9, "dirt", ease=44)
    way(m, STREAM[:7], 10, "dirt", ease=40)
    way(m, GATE[:8], 10, "cobble", ease=36)
    way(m, BREACH[:9], 10, "cobble", ease=36)
    m.level([(232, -118), (318, -124), (326, -10), (262, 4), (230, -30)], 12.0, 7)
    ramp(m, GATE[7:], [(0, m.height(*GATE[7])), (0.62, 12), (1, 12)], 11, "cobble")
    ramp(m, BREACH[7:], [(0, m.height(*BREACH[7])), (0.7, 12), (1, 12)], 11, "cobble")
    ramp(m, STREAM[6:], [(0, m.height(*STREAM[6])), (0.75, 12), (1, 12)], 10, "dirt")
    ramp(m, WOOD[6:], [(0, m.height(*WOOD[6])), (0.7, 12), (1, 12)], 10, "dirt")
    # The town's crooked lanes, and the besiegers' saps between their ways.
    for line in ([(66, -150), (84, -80), (98, 2)], [(56, 38), (72, 110), (62, 180), (40, 262)], [(150, 8), (158, 90), (140, 160), (140, 236)], [(72, 110), (158, 90)], [(128, -122), (142, -56), (150, 8)], [(128, -122), (134, -200), (140, -276)], [(18, -190), (66, -150)], [(158, 90), (222, 172)]):
        way(m, line, 9, "cobble", ease=36)
    for line in ([(-150, -66), (-168, -160), (-110, -258)], [(-150, 42), (-140, -10), (-150, -66)], [(-86, 58), (-88, -20), (-82, -86)], [(-86, 58), (-88, 140), (-80, 214)], [(-226, 74), (-214, 10)], [(-226, 74), (-190, 150), (-170, 232)]):
        way(m, line, 9, "dirt", ease=36)
    m.paint("cobble", m.inside([(236, -114), (314, -118), (322, -14), (264, 0), (234, -34)]) < 0)

    m.team(W, 34, (-338, 79), (1, -0.1), columns=5)
    m.team(E, 34, (282, -64), (-1, 0.05), columns=5, gap=(12.0, 11.5))
    m.route("Wood", WOOD, draw=-0.2)
    m.route("Town gate", GATE, draw=0.1)
    m.route("Breach", BREACH, draw=0.1)
    m.route("Mill stream", STREAM)

    # The town wall, its towers, and the holes in it.
    def wall(line, holes, whole=12):
        for (ax, az), (bx, bz) in zip(line, line[1:]):
            run = math.dist((ax, az), (bx, bz))
            ux, uz = (bx - ax) / run, (bz - az) / run
            n = max(round((run - 14) / whole), 1)
            for i in range(n):
                s = 7 + (i + 0.5) * (run - 14) / n
                x, z = ax + ux * s, az + uz * s
                if min(math.dist((x, z), h[:2]) - h[2] for h in holes) > (run - 14) / n / 2:
                    m.put("castle-wall", x, z, math.degrees(math.atan2(-uz, ux)), round((run - 14) / n / 12, 3))
    wall(WALL, [(-38, -107, 9.5), (-44, 42, 10), (-26, -190, 9), (-48, 172, 4), (-32, 122, 8)])
    m.put("castle-gate", -39, -107, -66)
    for x, z, model in ((-20, -230, "castle-tower"), (-20, -50, "castle-tower"), (-26, 96, "castle-stump"), (-48, 176, "castle-tower")):
        m.put(model, x, z)
    # The castle: a wall towards the town, a keep in the middle of it.
    wall([(224, -122), (218, -30), (252, 14)], [(222, -84, 11), (232, -52, 13), (222, -50, 6)])
    set_(m, "castle-tower", 226, -130, 0, pad=None)
    set_(m, "castle-keep", 262, -108, 10, pad=3)
    set_(m, "chapel", 256, -24, 110, pad=3)

    # The town: close, tall and crooked.
    tall = ["town-1", "town-4", "town-3", "town-5", "town-2", "terrace-1"]
    low = ["cottage-1", "farm-1", "cottage-2", "barn-1", "cottage-3"]
    set_(m, "church", 112, -58, 20)
    set_(m, "town-hall", 100, 62, 80)
    street(m, GATE[4:9], tall, every=20, off=13, skip=16)
    street(m, BREACH[4:9], tall[2:] + tall[:2], every=20, off=13, skip=16)
    for line in ([(66, -150), (84, -80), (98, 2)], [(56, 38), (72, 110), (62, 180)], [(150, 8), (158, 90), (140, 160)], [(72, 110), (158, 90)], [(128, -122), (142, -56), (150, 8)]):
        street(m, line, tall, every=20, off=13, skip=14)
    street(m, [(128, -122), (134, -200), (140, -276)], low, every=34, off=16, skip=30)
    street(m, STREAM[4:7], ["barn-1", "ruin", "farm-2"], every=70, off=20, skip=20)
    # The siege: wagons, broken farms, shot-off stones.
    for x, z, yaw, model in ((-196, -30, 30, "ruin"), (-114, 6, 70, "barn-2"), (-20, -60, 10, "ruin"), (-206, 196, 40, "farm-1"), (-120, -170, 20, "ruin"), (-30, 104, 80, "ruin"), (-196, -110, 100, "open-barn"), (-26, -200, 60, "barn-1"), (-10, 236, 15, "barn-2")):
        set_(m, model, x, z, yaw)
    # The last stretch before the wall is bare: who storms it is seen.
    strew(m, rect(-230, -150, -100, 170), [("castle-rubble", 1.0), ("rock", 1.6), ("haystack", 1.1), ("rock", 1.4)], 58)
    # The besieged have thrown up what they had behind the holes.
    strew(m, rect(-26, -200, 50, 190), [("castle-rubble", 1.1), ("cargo", 1.0)], 17)
    strew(m, rect(40, -240, 230, 230), [("castle-rubble", 0.9), ("haystack", 1.0)], 34)
    cover(m, WOOD, [("rock", 1.7), ("rock", 1.5)], every=56, off=14, skip=80)
    cover(m, STREAM, [("rock", 1.6), ("castle-rubble", 1.0)], every=32, off=11, skip=80)
    m.settle()

    leaf = ["tree", "tree-3", "tree-8"]
    m.plant(leaf, m.wood(rect(-376, -376, 376, -300), 17))
    m.plant(leaf, m.wood(rect(-300, -300, 120, -170), 19))
    m.plant(leaf, m.wood(rect(-376, 285, 376, 376), 17))
    m.plant(["tree-9", "tree-5"], m.wood(rect(-280, 170, 250, 290), 24))
    m.plant(["tree"], m.wood(rect(40, -240, 220, 220), 46))
    m.plant(["bush-light", "bush-medium", "bush-dense"], m.wood(rect(-260, -290, 0, 280), 38))
    m.ambushes(24)
    return m
