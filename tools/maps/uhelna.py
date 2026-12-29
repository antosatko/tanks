"""Uhelná: an opencast mine. One team starts at the bottom of it, the other in the town above.

West is the hole: its team has walls of coal on three sides, benches to climb and machines
to hide behind, and comes over the rim out of nowhere. East is the miners' colony: level
streets, brick rows, long views to the rim and none beyond it. The rim between them is the
front, and each of the four ways over it is another kind of place: a haul road, the coal
face, the excavator's bench, the spoil heaps.
"""

import numpy as np

from land import Land, curve, rect, smooth
from themed import banks, cover, ramp, set_, street, strew, way

W, E = (-318, 26), (326, -30)
HAUL = [W, (-286, -70), (-214, -132), (-128, -190), (-30, -216), (70, -238), (176, -214), (262, -160), (318, -96), E]
FACE = [W, (-236, 6), (-168, -46), (-92, -30), (-26, -66), (40, -52), (110, -84), (186, -50), (256, -58), E]
BENCH = [W, (-262, 92), (-186, 118), (-112, 84), (-36, 112), (34, 78), (110, 66), (190, 40), (262, 26), E]
HEAPS = [W, (-332, 120), (-296, 210), (-206, 274), (-92, 262), (10, 300), (120, 262), (226, 226), (306, 130), (336, 40), E]
RIM = [(-392, -60), (-330, -150), (-220, -192), (-110, -130), (-44, -110), (2, -40), (-12, 30), (28, 104), (-20, 172), (-130, 176), (-230, 206), (-340, 190), (-394, 90)]
FLOOR = [(-376, -40), (-300, -104), (-226, -100), (-170, -78), (-116, -64), (-88, 0), (-120, 40), (-108, 104), (-170, 144), (-250, 140), (-330, 118), (-378, 70)]
KEYS = [
    ("Haul road at the rim", (-3, -222), (-3, -222)),
    ("Top of the coal face", (5, -59), (5, -59)),
    ("Excavator bench", (14, 88), (14, 88)),
    ("Pass between the heaps", (26, 293), (26, 293)),
]
# Hidden firing spots, in pairs: name, whose side, where one stands, what one hits.
ANGLES = [
    ("Lip of the bench", 0, (-13, 0), (-45, 106)),
    ("Bunker yard", 1, (58, -172), (49, -58)),
    ("Behind the south heap", 0, (-39, 366), (-152, 268)),
    ("Heap above the pass", 1, (141, 383), (99, 269)),
    ("Under the seam", 0, (-144, -20), (-133, 94)),
    ("Last terrace", 1, (219, 123), (263, 181)),
]


def build():
    m = Land("uhelna", "Uhelná", "One team starts at the bottom of an opencast mine and climbs out by ramps and benches; the other holds the miners' streets above it.", 1.75, water=-24.0, sun=(-40, 38), look="mine", seed=67)
    X, Z = m.X, m.Z
    m.h += 5 * smooth((-290 - Z) / 80) + 6 * smooth((np.abs(X) - 400) / 40)
    # Spoil heaps in the south, tipped from the hole's edge.
    for x, z, r, high in ((-250, 318, 44, 12), (-150, 224, 34, 8), (-140, 322, 40, 11), (-40, 214, 36, 9), (-30, 350, 44, 12), (70, 238, 32, 8), (72, 330, 42, 11), (160, 306, 40, 10), (180, 196, 30, 7), (262, 276, 36, 9), (-350, 268, 40, 10)):
        m.hill(x, z, r * 1.25, r, high, yaw=x % 50, flat=0.06)
    # Banks that hide the colony's end, and low ones over the fields before the rim.
    m.ridge([(262, -140), (250, -96)], 26, 6, flat=0.12)
    m.ridge([(246, -34), (252, 4)], 26, 6.5, flat=0.12)
    m.ridge([(276, 60), (262, 120)], 28, 6.5, flat=0.12)
    banks(m, rect(30, -190, 130, 190), spacing=60, yaw=90, spread=30)
    banks(m, rect(-90, -300, 180, -180), spacing=56, yaw=90)
    m.roughen(0.3)
    m.level(RIM, -6.0, 13)
    m.level(FLOOR, -12.0, 14)
    d_up, d_low = m.inside(RIM), m.inside(FLOOR)
    m.paint("field", (d_up < 10) | ((Z > 186) & (np.hypot((X + 20) / 330, (Z - 270) / 100) < 1)))
    m.paint("dirt", d_up < -4)
    m.paint("rock", d_low < 5)
    # On the floor: seams left standing, heaps of coal; on the bench: slipped clay.
    m.ridge([(-262, -46), (-244, 36), (-258, 66)], 22, 7, flat=0.15)
    for x, z, rx, rz, high, yaw in ((-196, 44, 34, 15, 6, 20), (-150, 8, 22, 13, 4, 70), (-210, -62, 24, 13, 4, 10), (-222, 132, 22, 12, 4, 0), (-146, 116, 20, 12, 4, 60), (-300, 84, 20, 12, 4, 40)):
        m.hill(x, z, rx, rz, high, yaw=yaw, flat=0.15)
    banks(m, [(-96, -100), (-52, -96), (-14, -30), (-26, 30), (6, 104), (-30, 150), (-92, 150), (-96, 60), (-70, 0)], spacing=46, long=20, height=2.5, yaw=90)

    way(m, HAUL[3:], 10, "dirt", ease=36)
    way(m, FACE[5:], 10, "dirt", ease=36)
    way(m, BENCH[5:], 10, "dirt", ease=36)
    way(m, HEAPS[3:], 9, "dirt", ease=36, blend=10)
    ramp(m, HAUL[:5], [(0, -12), (0.3, -12), (0.86, 0.3), (1, 0.5)], 12, "road", 9)
    ramp(m, FACE[:7], [(0, -12), (0.34, -12), (0.52, -6), (0.62, -6), (0.8, 0), (1, 0)], 12, "road", 9)
    ramp(m, BENCH[:7], [(0, -12), (0.36, -12), (0.53, -6), (0.66, -6), (0.84, 0), (1, 0)], 12, "road", 9)
    ramp(m, HEAPS[:5], [(0, -12), (0.2, -12), (0.78, 1), (1, 2)], 11, "road", 9)
    ramp(m, [(-92, -30), (-62, 30), (-36, 112)], [(0, -6), (1, -6)], 10, "road")
    ramp(m, [(-206, 274), (-150, 172), (-112, 84)], [(0, 1), (0.25, 1), (0.8, -8), (1, -6)], 10, "road")
    ramp(m, [(-214, -132), (-130, -96), (-92, -30)], [(0, -9), (0.5, -6), (1, -6)], 10, "road")
    # The colony is a grid that has slipped; three lanes run on to the rim.
    LANES = [[(110, -84), (96, -160), (70, -238)], [(186, -50), (196, -130), (176, -214)], [(110, 66), (124, -10), (110, -84)], [(190, 40), (186, -50)], [(110, 66), (104, 160), (120, 262)], [(190, 40), (214, 130), (226, 226)], [(96, -160), (196, -130), (262, -160)]]
    for line in LANES:
        way(m, line, 9, "dirt", ease=40)

    m.team(W, 38, (-352, 20), (1, -0.05), gap=(12.0, 11.5))
    m.team(E, 38, (366, -34), (-1, 0.05))
    m.route("Haul road", HAUL)
    m.route("Coal face", FACE)
    m.route("Excavator bench", BENCH)
    m.route("Spoil heaps", HEAPS)

    set_(m, "excavator", -70, 62, 100, pad=5, steep=9)
    set_(m, "headframe", 56, 10, 160, pad=5)
    set_(m, "coal-bunker", 60, -110, 90)
    set_(m, "saw-hall", -20, -262, 10)
    set_(m, "works-hall-1", 20, -170, 80)
    set_(m, "brick-chimney", 48, -20, pad=3)
    set_(m, "town-hall", 150, -4, 90)
    set_(m, "church", 158, -100, 10)
    rows = ["terrace-1", "terrace-2", "terrace-1", "town-4", "terrace-2", "town-1"]
    for line in [FACE[5:], BENCH[5:]] + LANES[:4] + LANES[6:]:
        street(m, line, rows, every=32, off=14, skip=16)
    for line in LANES[4:6]:
        street(m, line, ["cottage-1", "terrace-1", "barn-1"], every=44, off=16, skip=20)
    street(m, HAUL[4:9], ["works-hall-2", "drying-shed", "terrace-2"], every=56, off=17, skip=20)
    strew(m, FLOOR, [("granite-block", 1.4), ("rock", 1.8), ("rock", 1.6)], 30)
    strew(m, [(-96, -110), (0, -40), (-20, 30), (20, 104), (-20, 166), (-96, 160), (-90, 40)], [("rock", 1.7), ("granite-block", 1.3)], 34)
    strew(m, rect(10, -200, 100, 200), [("brick-stack", 1.2), ("cargo", 1.0), ("rock", 1.7)], 38)
    strew(m, rect(100, -190, 250, 190), [("brick-stack", 1.1), ("cargo", 0.9)], 32)
    cover(m, HEAPS, [("rock", 1.8), ("rock", 1.6)], every=34, off=11, sink=0.2, skip=80)
    cover(m, HAUL, [("rock", 1.7), ("brick-stack", 1.2)], every=34, off=12, skip=80)
    m.settle()

    birches = ["tree-9", "tree-5", "tree-3"]
    m.plant(birches, m.wood(rect(-440, -440, 440, -262), 19))
    m.plant(birches, m.wood(rect(-440, 330, 440, 440), 18))
    m.plant(birches, m.wood(rect(-440, -260, -340, -170), 17))
    m.plant(birches, m.wood(rect(-300, 190, 300, 330), 27))
    m.plant(["bush-light", "bush-medium", "bush-dense"], m.wood(rect(-300, -300, 300, -180), 34) + m.wood(rect(-300, 190, 300, 330), 34) + m.wood(rect(20, -180, 260, 190), 44))
    m.ambushes(24)
    return m
