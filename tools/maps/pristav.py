"""Přístav: a river port at night, cut into islands by its canals.

Nobody drives along a lane here: one goes from island to island, and only over the bridges,
none of which lies opposite another. Water stops tanks but no shells, so every bridge is
watched from some quay. The islands are different places: tenements, a goods yard, cranes,
a timber yard, a market. The north-west has the high town, the south-east the wide basin.
"""

import math

import numpy as np

from land import Land, curve, rect, smooth
from themed import cover, ramp, set_, spots, street, strew

W, E = (-286, -246), (284, 250)
STREET = [W, (-206, -270), (-130, -252), (-66, -206), (10, -240), (62, -268), (128, -262), (206, -226), (262, -150), (242, -92), (284, -20), (262, 60), (298, 110), (292, 180), E]
YARD = [W, (-236, -190), (-196, -130), (-206, -66), (-140, -20), (-92, 24), (-30, 40), (30, -6), (86, -30), (150, -16), (196, 40), (190, 96), (216, 150), (250, 196), E]
CUSTOMS = [W, (-206, -270), (-130, -252), (-66, -206), (-20, -170), (-34, -112), (-10, -56), (30, -6), (44, 52), (60, 108), (30, 170), (84, 234), (140, 226), (216, 240), E]
QUAY = [W, (-292, -170), (-286, -90), (-280, -30), (-284, 40), (-280, 100), (-274, 170), (-206, 232), (-130, 230), (-76, 242), (-10, 240), (84, 234), (140, 226), (216, 240), E]
# Canals: the line of each, and half its width.
CANALS = [
    ([(-120, -400), (-98, -300), (-104, -200), (-116, -96), (-98, -92)], 14),
    ([(-400, -104), (-300, -110), (-200, -96), (-110, -100), (0, -90), (90, -112), (180, -120), (300, -112), (400, -122)], 14),
    ([(110, -112), (100, -200), (92, -300), (98, -400)], 13),
    ([(-172, -100), (-176, 0), (-168, 80), (-180, 130)], 13),
    ([(-400, 130), (-290, 134), (-180, 124), (-90, 112), (0, 92), (60, 82), (120, 78)], 14),
    ([(112, -110), (122, -40), (118, 40), (120, 90)], 13),
    ([(120, 80), (190, 70), (290, 84), (400, 78)], 13),
    ([(-168, 128), (-160, 220), (-172, 300), (-168, 400)], 14),
    ([(110, 84), (126, 150), (118, 230), (112, 300)], 22),
]
KEYS = [
    ("High town corner", (192, -232), (192, -232)),
    ("Middle of the goods yard", (15, 6), (15, 6)),
    ("Customs crossing", (17, -22), (17, -22)),
    ("South-west quay", (-202, 228), (-202, 228)),
]
# Hidden firing spots, in pairs: name, whose side, where one stands, what one hits.
ANGLES = [
    ("Water stairs", 0, (-61, -278), (-131, -249)),
    ("Merchants' back yard", 1, (92, 175), (125, 229)),
    ("Across the north canal", 0, (-249, -43), (-202, -85)),
    ("Saw hall corner", 1, (153, 91), (104, -25)),
    ("Garden shore", 0, (-339, 148), (-279, 106)),
    ("Works' back gate", 1, (340, -136), (249, -85)),
]


def build():
    m = Land("pristav", "Přístav", "A river port by moonlight, cut into islands by its canals. The only ways between them are the bridges, and every bridge is watched from some quay.", 1.5, water=-2.6, sun=(35, 40), look="night", seed=79)
    X, Z = m.X, m.Z
    m.h += 5 * smooth((-60 - X) / 90) * smooth((-120 - Z) / 50) + 6 * smooth((np.maximum(np.abs(X), np.abs(Z)) - 345) / 30)
    m.ridge([(-236, -286), (-222, -250), (-232, -226)], 20, 4.5, flat=0.12)
    m.ridge([(232, 200), (226, 262), (244, 292)], 22, 5.5, flat=0.12)
    m.roughen(0.1)
    m.paint("cobble", np.maximum(np.abs(X), np.abs(Z)) < 322)
    m.paint("dirt", (np.abs(X + 26) < 118) & (np.abs(Z + 2) < 74))
    m.paint("dirt", (X > 142) & (X < 322) & (Z > -92) & (Z < 60))
    m.paint("grass", (X < -178) & (Z > -80) & (Z < 112))
    level = m.h.copy()
    wet = np.zeros(m.h.shape, bool)
    for line, half in CANALS:
        d, _, _ = m.along(curve(line), 60)
        w = 1 - smooth((d - half) / 2.2)
        wet |= d < half + 5
        m.h = np.minimum(m.h, level * (1 - w) - 6.0 * w)
    # The basin in the south, where the river comes in.
    d = m.inside([(40, 286), (-60, 296), (-110, 330), (-120, 400), (420, 400), (420, 330), (200, 318), (130, 300)])
    w = 1 - smooth(d / 2.2)
    m.h = m.h * (1 - w) - 6.0 * w
    m.paint("rock", m.h < -1.0)
    # The bridges, and a tide-worn wharf or two: banks of stone over the water.
    def bridge(line, width):
        held, m.h = m.h, level
        p = curve(line)
        run = sum(math.dist(a, b) for a, b in zip(p, p[1:]))
        share = np.linspace(0, 1, 40)
        high = [m.height(x, z) for x, z in zip(*m.trace(p, share * run))]
        m.h = held
        ramp(m, line, list(zip(share, high)), width, "cobble", blend=5)

    for line in (STREET, YARD, CUSTOMS, QUAY):
        bridge(line, 13)
    for line in ([(-206, -66), (-280, -30)], [(-280, 100), (-206, 60), (-140, -20)], [(-130, 230), (-60, 160), (-30, 40)], [(150, -16), (190, -60), (242, -92)], [(196, 40), (262, 60)], [(62, -268), (40, -150), (-34, -112)], [(-10, 240), (30, 170)], [(216, 150), (292, 180)]):
        bridge(line, 11)

    # Quay walls: straight down into deep water, with no shelf to be caught on.
    quay = lambda: np.where((m.h < -0.45) | (wet & (level - m.h > 0.4)), -6.0, m.h)
    m.h = quay()
    m.team(W, 34, (-318, -262), (1, 0.45), gap=(12.0, 11.5))
    m.team(E, 34, (314, 268), (-1, -0.35), gap=(12.0, 11.5))
    m.route("High town", STREET)
    m.route("Goods yard", YARD)
    m.route("Customs house", CUSTOMS)
    m.route("West quays", QUAY)

    # The goods yard: rows of wagons on the middle island, gaps never in line.
    wagons = ["boxcar-1", "boxcar-2", "tank-wagon", "boxcar-1", "flat-wagon", "boxcar-2"]
    for i, z in enumerate((-66, -48, -30, 2, 20, 58)):
        for x in range(-136, 92, 12):
            if m.height(x, z) > -0.5:
                m.put("rails", x, z)
        x, k = -134 + i * 17 % 34, i
        while x < 88:
            for j in range(2 + (k * 7 + i) % 2):
                if fits_(m, wagons[(k * 2 + j + i) % 6], x + j * 12, z):
                    m.put(wagons[(k * 2 + j + i) % 6], x + j * 12, z)
            x += (2 + (k * 7 + i) % 2) * 12 + 10 + (k * 5 + i * 3) % 9
            k += 1
    # Islands: the high town, the merchants, the customs house, the works, the market.
    tall = ["town-4", "terrace-1", "town-3", "town-5", "terrace-2", "town-1", "town-2"]
    set_(m, "church", -160, -210, 30)
    set_(m, "town-hall", 20, -196, 0)
    set_(m, "town-hall", -10, 178, 90, 0.9)
    set_(m, "saw-hall", 176, -70, 0)
    set_(m, "brick-chimney", 300, -60, pad=3)
    set_(m, "works-hall-1", 240, 10, 90)
    street(m, STREET[:9], tall, every=26, off=15, skip=50, end=10)
    street(m, STREET[8:], ["works-hall-2", "works-hall-1", "drying-shed"], every=40, off=17, skip=20, end=40)
    street(m, YARD[:4], tall[2:], every=26, off=15, skip=50, end=0)
    street(m, YARD[8:], ["works-hall-2", "town-3", "works-hall-1"], every=36, off=17, skip=6)
    street(m, CUSTOMS[3:7], tall[3:], every=26, off=15, skip=10, end=0)
    street(m, CUSTOMS[8:], ["town-2", "terrace-1", "town-5", "town-1"], every=28, off=15, skip=6)
    street(m, QUAY[1:6], ["cottage-1", "barn-1", "cottage-2", "cottage-3"], every=36, off=16, skip=20, end=0)
    street(m, QUAY[5:12], ["town-1", "works-hall-2", "terrace-2", "town-4"], every=32, off=18, skip=6, sides=(-1, -1, -1, 1))
    for x, z, yaw in ((-44, 272, 0), (4, 268, 0), (262, 296, 0), (84, 196, 90), (90, 60, 90), (-196, 20, 90), (160, -88, 0)):
        set_(m, "portal-crane", x, z, yaw, pad=None, steep=2)
    for x, z, yaw in ((-60, 330, 4), (60, 318, 178), (240, 350, 8), (118, 268, 84)):
        m.put("barge", x, z, yaw)
    strew(m, rect(-262, -330, 330, 206), [("cargo", 0.9), ("brick-stack", 1.2), ("cargo", 1.0), ("rock", 1.5)], 30)
    m.settle()
    m.h = quay()
    for line in (STREET, QUAY, CUSTOMS, YARD):
        for i, (x, z, nx, nz) in enumerate(spots(m, line, 46, 60)):
            px, pz = x + nx * 8 * (-1) ** i, z + nz * 8 * (-1) ** i
            if m.gap(px, pz) > 0.8 and m.height(px, pz) > -0.5:
                m.put("street-lamp", px, pz, math.degrees(math.atan2(nx, nz) + (math.pi if i % 2 else 0)))
    m.plant(["tree", "tree-3"], m.wood(rect(-376, -376, 376, -300), 18) + m.wood(rect(-376, -80, -190, 110), 24) + m.wood(rect(300, -300, 376, 100), 20))
    m.plant(["bush-light", "bush-medium", "bush-dense"], [p for p in m.wood(rect(-320, -320, 320, 300), 34) if m.height(*p) > -0.5])
    m.ambushes(16)
    return m


def fits_(m, model, x, z):
    from themed import fits
    # Wagons stand coupled: only the ways and the water matter.
    held, m.solids = m.solids, []
    good = fits(m, model, x, z, 0, lane=4.2)
    m.solids = held
    return good and m.height(x, z) > -0.5
