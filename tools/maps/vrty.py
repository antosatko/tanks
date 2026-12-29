"""Vrty: an oil field in open desert. Its two ways through the middle cross.

A dry river bed leaves one base on its left hand and reaches the other on its left hand
too, and so does the oil road: they meet at a ford among the storage tanks. Whoever takes
the bed is hidden but blind, whoever takes the road sees and is seen, and at the ford each
stands on the other's flank. To one side lies an adobe town with palms, to the other a
field of dunes with no way marked in it.
"""

import math

import numpy as np

from land import Land, rect, smooth
from themed import banks, cover, keep, ramp, set_, street, strew, way

C, S = 0.809, -0.588


def at(u, v):
    """Metres from the middle: along the line between the bases, and to the town's side."""
    return u * C - v * S, u * S + v * C


def line(*points):
    return [at(*p) for p in points]


W, E = at(-385, 0), at(385, 0)
BED = line((-385, 0), (-330, -84), (-240, -128), (-150, -86), (-80, -104), (-34, -34), (14, 10), (52, 78), (118, 92), (180, 60), (262, 96), (326, 52), (385, 0))
ROAD = line((-385, 0), (-300, 62), (-206, 84), (-120, 58), (-60, 44), (14, 10), (70, -44), (150, -60), (226, -30), (300, -50), (385, 0))
TOWN = line((-385, 0), (-348, 130), (-250, 206), (-150, 192), (-60, 246), (30, 214), (110, 258), (196, 214), (280, 200), (346, 110), (385, 0))
DUNES = line((-385, 0), (-366, -130), (-276, -226), (-160, -204), (-50, -262), (50, -218), (150, -260), (240, -196), (320, -160), (372, -70), (385, 0))
KEYS = [
    ("Dune saddle", (-146, -193), (-146, -193)),
    ("Ford road", (9, 13), (9, 13)),
    ("Ford", (-7, -3), (-7, -3)),
    ("Bazaar", (130, 185), (130, 185)),
]
# Hidden firing spots, in pairs: name, whose side, where one stands, what one hits.
ANGLES = [
    ("Behind the bazaar tanks", 0, (26, 138), (-36, 87)),
    ("Gardens' end", 1, (343, 139), (299, 44)),
    ("West dune hollow", 0, (-262, -221), (-200, -168)),
    ("Alley of the adobes", 1, (212, 214), (173, 153)),
    ("Below the palms", 0, (-68, 181), (-233, 288)),
    ("Dune over the road", 1, (63, -217), (73, -122)),
]


def build():
    m = Land("vrty", "Vrty", "A desert oil field where the two ways through the middle cross: a dry river bed that hides you and an open road. An adobe town lies on one side, a sea of dunes on the other.", 2.0, sun=(25, 56), look="desert", seed=73)
    X, Z = m.X, m.Z
    U, V = X * C + Z * S, -X * S + Z * C
    m.h += 7 * smooth((np.maximum(np.abs(X), np.abs(Z)) - 445) / 50)
    m.h += 4 * smooth((-150 - V) / 90) + 3 * smooth((V - 130) / 60) * smooth((60 - U) / 160)
    # Swells before the bases, not alike.
    m.ridge(line((-318, -40), (-300, 14), (-322, 44)), 30, 6.5, flat=0.12)
    m.ridge(line((-306, 120), (-290, 168)), 28, 6, flat=0.12)
    m.ridge(line((300, 0), (292, 44), (316, 84)), 28, 6.5, flat=0.12)
    m.ridge(line((318, -120), (296, -80)), 28, 6, flat=0.12)
    # The dunes: long backs and short faces, thickest in the middle.
    for x, z in m.wood(line((-300, -330), (300, -330), (300, -135), (110, -110), (0, -140), (-100, -150), (-300, -170)), 66):
        size = float(m.rng.uniform(32, 46))
        m.ridge([(x - size * 0.9, z + size * 0.5), (x - size * 0.35, z - size * 0.15), (x + size * 0.4, z - size * 0.1), (x + size * 0.8, z + size * 0.55)], 25, float(m.rng.uniform(5, 7.5)), flat=0.05)
    banks(m, line((-270, -60), (-60, -60), (-60, 170), (-270, 170)), spacing=54, long=34, height=2.6, yaw=120)
    banks(m, line((60, -130), (280, -130), (280, 60), (60, 40)), spacing=54, long=34, height=2.6, yaw=120)
    m.roughen(0.3)
    m.paint("field", V < -140 + 12 * np.sin(X / 41) + 5 * np.sin(X / 13))
    way(m, DUNES, 9, "field", ease=40, blend=12)
    way(m, ROAD, 11, "road", ease=36)
    way(m, TOWN, 10, "cobble", ease=36)
    for a, b in ((0, 6), (6, 13)):
        m.road(BED[a : b + (b < 12)], 16, "dirt", ease=70, blend=12, cut=5.2, join=70)
    keep(m, BED)
    d, _, _ = m.along(BED[1:-1], 40)
    m.paint("rock", (d > 7.5) & (d < 19) & (np.abs(U) > 45) & (np.abs(U) < 330))
    m.road(ROAD[4:7], 11, "road", ease=70, blend=14)
    for points in (((-150, -86), (-130, -150), (-160, -204)), ((-206, 84), (-190, 140), (-150, 192)), ((-60, 44), (-30, 130), (-60, 246)), ((52, 78), (60, 150), (30, 214)), ((180, 60), (170, 140), (196, 214)), ((70, -44), (40, -130), (50, -218)), ((226, -30), (214, -110), (240, -196)), ((-240, -128), (-260, -20), (-206, 84)), ((180, 60), (190, 0), (150, -60)), ((-80, -104), (-60, -180), (-50, -262))):
        way(m, line(*points), 9, "dirt", ease=80, blend=12)

    m.team(W, 38, at(-420, 0), (C, S))
    m.team(E, 38, at(420, 0), (-C, -S))
    m.route("Dunes", DUNES)
    m.route("Oil road", ROAD, draw=-0.1)
    m.route("Dry river bed", BED)
    m.route("Adobe town", TOWN, draw=0.35)

    # The ford and what stands about it.
    for u, v in ((-18, 52), (22, 48), (-36, 84), (58, 14), (-8, -44), (30, -40), (0, -84), (96, 20)):
        set_(m, "oil-tank", *at(u, v), u * 5 % 90)
    for u, v in ((-150, 10), (-110, 110), (-220, 20), (120, -110), (200, -90), (110, 0), (-70, -30), (250, 20)):
        set_(m, "derrick", *at(u, v), u % 45)
    for i, (u, v) in enumerate(((-190, 40), (-130, -20), (-90, 90), (-160, 130), (150, -20), (90, -90), (180, -120), (240, -80), (210, 20), (-250, 50))):
        set_(m, "pumpjack", *at(u, v), i * 37 % 180, 1.15)
    town = ["mud-house-1", "mud-house-2", "mud-house-2", "mud-house-1"]
    street(m, TOWN[2:9], town, every=20, off=13, skip=10)
    for points in (((-60, 44), (-30, 130), (-60, 246)), ((52, 78), (60, 150), (30, 214)), ((180, 60), (170, 140), (196, 214))):
        street(m, line(*points), town, every=24, off=14, skip=50, end=14)
    for x, z in m.wood(line((-150, 130), (190, 130), (190, 300), (-150, 300)), 24):
        set_(m, town[int(abs(x)) % 4], x, z, float(m.rng.uniform(0, 180)))
    m.paint("field", np.hypot((U + 110) / 46, (V - 262) / 34) < 1)
    strew(m, line((-290, -110), (290, -110), (290, 150), (-290, 150)), [("cargo", 1.0), ("rock", 1.7), ("rock", 1.5), ("cargo", 0.9)], 34)
    strew(m, line((-200, 170), (290, 130), (290, 290), (-200, 290)), [("rock", 1.5), ("cargo", 0.8)], 34)
    cover(m, DUNES, [("rock", 1.9), ("rock", 1.6)], every=36, off=13, sink=0.3)
    cover(m, BED, [("rock", 1.4), ("rock", 1.2)], every=32, off=6.5, sink=0.2)
    m.settle()

    m.plant(["palm"], m.wood(line((-160, 225), (-60, 225), (-60, 300), (-160, 300)), 11))
    m.plant(["palm"], m.wood(line((-300, 130), (300, 110), (300, 300), (-300, 300)), 36))
    m.plant(["bush-light", "bush-light", "bush-medium"], m.wood(line((-340, -300), (340, -300), (340, 300), (-340, 300)), 42))
    m.ambushes(28)
    return m
