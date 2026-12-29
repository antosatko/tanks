"""Chmelnice: a street village between an orchard hill and hop gardens.

Its idea is what one can hide behind: walls and barns stop shells, hop rows only stop the
eye, and tanks wear them away. West and east mirror each other in distance, not in looks.
Lanes from north to south: the orchard hill (knolls to fight hull-down from), the back lane
behind the barns, the village street round its green, the brook, and the hop gardens.
"""

from land import Land, facing, rect, smooth

import numpy as np

# Name, team 0's point, team 1's point (the same where both fight for one).
KEYS = [
    ("Chapel knoll", (0, -238), (0, -238)),
    ("Village green", (0, 24), (0, 24)),
    ("Hop farm", (0, 206), (0, 206)),
    ("Back lane crossing", (0, -112), (0, -112)),
    ("Own knoll", (-128, -222), (128, -222)),
    ("Own alley", (-64, 34), (64, 34)),
    ("Own hop garden", (-125, 205), (125, 205)),
]


# Lanes that roads and routes share.
# The back lane winds round barns that stand across it: (x, 1 where it passes north of one).
ACROSS = [(-160, 1), (-92, 0), (-31, 1), (31, 0), (92, 1), (160, 0)]
BACK = [(-245, -92), (-200, -106), *((x + a, -124 if north else -102) for x, north in ACROSS for a in (-7, 7)), (200, -106), (245, -92)]
HILL = [(-226, -150), (-190, -176), (-150, -206), (-104, -182), (-62, -204), (-24, -182), (0, -204), (24, -182), (62, -204), (104, -182), (150, -206), (190, -176), (226, -150)]
HOPS = [(-275, 110), (-262, 176), (-214, 198), (-170, 222), (-100, 208), (-58, 218), (0, 206), (58, 218), (100, 208), (170, 222), (214, 198), (262, 176), (275, 110)]


def street(x):
    """How far the two streets round the green run from the village's middle line."""
    return 27.0 * float(smooth((132 - abs(x)) / 62))


def build():
    m = Land("chmelnice", "Chmelnice", "A street village between an orchard hill and tall hop gardens that hide tanks but stop no shell.", 1.75, water=-3.3, sun=(35, 48), look="summer", seed=11)
    X, Z = m.X, m.Z
    both = lambda f: [f(s) for s in (-1, 1)]

    # The land: a hill in the north, the village on a shelf, the brook, a flat hop plain.
    m.h += 21 * smooth((-118 - Z) / 100) - 9 * smooth((-262 - Z) / 120)
    m.h += 9 * smooth((Z - 300) / 120)
    m.h += 6 * smooth((np.abs(X) - 330) / 110)
    # Knolls along the hill, with saddles between them.
    m.hill(0, -236, 50, 56, 8.0, flat=0.15)
    both(lambda s: m.hill(128 * s, -212, 38, 62, 8.5, yaw=12 * s, flat=0.12))
    both(lambda s: m.hill(66 * s, -200, 38, 50, -4.0))
    both(lambda s: m.hill(212 * s, -206, 40, 56, 6.5, yaw=-15 * s, flat=0.1))
    # Banks between the orchards run down the slope, across the lane.
    m.balk((-94, -262), (-98, -212), (-90, -150))
    m.balk((94, -258), (90, -205), (100, -146))
    m.balk((-38, -200), (-30, -140))
    m.balk((34, -196), (30, -138))
    m.balk((-176, -262), (-168, -150))
    m.balk((172, -268), (178, -156))
    # And between the fields on either side of the village.
    both(lambda s: m.balk((214 * s, 18), (206 * s, 92), height=2.6))
    both(lambda s: m.balk((208 * s, -18), (216 * s, -100), height=2.6))
    # A swell before each base hides the spawns, and gives defenders a crest.
    both(lambda s: m.ridge([(262 * s, -95), (252 * s, 0), (262 * s, 95)], 60, 7.0, flat=0.12))
    # Long swells across the hop plain keep it from being one shooting range.
    both(lambda s: m.ridge([(222 * s, 150), (206 * s, 230), (222 * s, 310)], 36, 6.5))
    both(lambda s: m.ridge([(74 * s, 236), (52 * s, 330)], 32, 4.5))
    m.balk((-262, 160), (-268, 250), (-250, 320), height=2.8)
    m.balk((266, 150), (258, 240), (270, 320), height=2.8)
    both(lambda s: m.balk((128 * s, 146), (124 * s, 200), height=2.4))
    both(lambda s: m.balk((130 * s, 226), (136 * s, 330), height=2.6))
    # The brook runs in a shallow valley, passable along its whole length.
    brook = [(-448, 128), (-330, 138), (-230, 118), (-150, 124), (-70, 112), (0, 120), (70, 112), (150, 124), (230, 118), (330, 138), (448, 128)]
    d, _, _ = m.along(brook)
    w = 1 - smooth((d - 5) / 24)
    m.h = m.h * (1 - w) + (-3.9) * w
    m.roughen(0.22)

    # Fields and roads.
    m.paint("field", (Z > 150) & (np.abs(X) < 205) & (np.abs(X) > 48) & (Z < 268))
    m.paint("field", (Z > 20) & (Z < 90) & (np.abs(X) > 170) & (np.abs(X) < 236))
    m.paint("field", (Z < -30) & (Z > -92) & (np.abs(X) > 172) & (np.abs(X) < 240))
    m.paint("dirt", d < 6)
    both(lambda s: m.road([(s * 448, 14), (s * 380, 8), (s * 300, 0), (s * 255, 16), (s * 200, -6), (s * 132, 0)], 9, "road"))
    for side in (-1, 1):
        m.road([(x, side * street(x)) for x in np.linspace(-134, 134, 40)], 12, "cobble")
    m.road(BACK, 9, "dirt", ease=24, cut=0.6)
    m.road([(-300, 0), (-280, -80), (-245, -92)], 7, "dirt")
    m.road([(300, 0), (280, -80), (245, -92)], 7, "dirt")
    for x in (-62, 0, 62):
        m.road([(x, -114), (x, -27)], 8, "dirt")
        m.road([(x, 27), (x, 90), (x * 1.0, 140), (x * 0.9, 216)], 8, "dirt", ease=16)
    m.road([(-300, 0), *HOPS, (300, 0)], 8, "dirt", ease=14)
    # More ways up, so that the hill can be reached from the village and left again.
    m.road([(-120, -106), (-124, -140), (-110, -168), (-104, -182)], 7, "dirt", ease=30)
    m.road([(120, -106), (112, -138), (116, -166), (104, -182)], 7, "dirt", ease=30)
    m.road([(-245, -92), *HILL, (245, -92)], 7, "dirt", ease=12)
    m.road([(0, -120), (6, -160), (0, -204)], 7, "dirt", ease=30)
    # Low banks on the hill road's southern edge: hull-down over the roofs of the village.
    for line in (((-168, -186), (-150, -194), (-126, -184)), ((-84, -184), (-64, -193), (-44, -183)), ((38, -184), (60, -194), (78, -187)), ((128, -186), (148, -195), (172, -184))):
        m.balk(*line, height=1.5, width=6)

    m.team((-338, 6), 38, (-372, 6), (1, 0))
    m.team((338, 6), 38, (372, 6), (-1, 0))

    # The green: the church on its island, and chestnuts.
    m.put("church", 5, 0, 90, pad=4)
    m.put("plague-column", -50, 0)
    m.put("chapel", 50, 0, -90, pad=3)
    m.run("yard-wall", (-24, -12.5), (24, -12.5), gates=[(24, 9)])
    m.run("yard-wall", (-24, 12.5), (24, 12.5), gates=[(24, 9)])

    # Houses on the green: they part the two streets and stop fire from the hill.
    m.put("town-2", -35, -1, 0, pad=3)
    m.put("town-5", 34, 2, 180, pad=3)
    m.put("town-1", -79, 1, 90, pad=3)
    m.put("cottage-2", 82, -1, 90, pad=3)

    # Farms along both streets: a house with its gable to the street, a gate, a yard, and a
    # barn that closes the plot at the back.
    houses = {
        -1: ["cottage-1", "cottage-3", "farm-1", "cottage-2", "cottage-4", "cottage-4", "cottage-1", "farm-2", "cottage-3", "cottage-2"],
        1: ["cottage-2", "farm-2", "cottage-4", "cottage-1", "cottage-3", "cottage-1", "cottage-2", "cottage-3", "farm-1", "cottage-4"],
    }
    plots = [-131, -105, -79, -44, -18.5, 18.5, 44, 79, 105, 131]
    for side in (-1, 1):
        for i, x in enumerate(plots):
            out = 1 if x > 0 else -1  # houses stand on the side of the plot away from the middle
            front = side * (street(x) + (9.5 if abs(x) > 100 else 8))
            depth = side * 92
            name = houses[side][i]
            yaw = 0 if side < 0 else 180
            wide = 7.0 if name.startswith("farm") else 4.2
            hx = x + out * (12.0 - wide)
            m.put(name, hx, front + side * (12.4 if name.startswith("farm") else 7.6), yaw, pad=4)
            # The gate fills the rest of the front.
            if not name.startswith("farm") and abs(x) != 105:
                gx = x - out * 7.6
                m.put("gate", gx, front + side * 1.0, yaw)
                m.run("yard-wall", (gx + out * 4.5, front + side * 1.0), (hx - out * 4.3, front + side * 1.0), length=6)
            barn = "barn-2" if (i + (side > 0)) % 3 == 0 else "barn-1"
            if i not in (2, 7):
                m.put(barn, x + out * 0.4, depth, 0 if side > 0 else 180, 0.8 if barn == "barn-2" else 0.92, pad=4)
            else:
                m.put("haystack", x, depth - side * 6)
        # Walls between neighbouring yards, each with a way through.
        for a, b in ((-118, 1), (-92, -1), (-31.3, 1), (31.3, 1), (92, -1), (118, 1)):
            z0, z1 = side * (street(a) + 37), side * 79
            m.run("yard-wall", (a, z0), (a, z1), gates=[(abs(z1 - z0) * (0.3 if b > 0 else 0.7), 9)])
    # Houses and sheds within the yards, not the same on both sides.
    for model, x, z, yaw in (
        ("terrace-2", -105, -65, 0), ("cottage-4", -79, -72, 90), ("cottage-1", -44, -66, 90), ("cottage-3", 18.5, -66, 90), ("open-barn", 44, -64, 0), ("terrace-2", 105, -67, 180), ("cottage-2", 131, -62, 90),
        ("cottage-2", -131, 64, 90), ("open-barn", -79, 66, 0), ("cottage-1", -18.5, 66, 90), ("cottage-4", 18.5, 68, 90), ("terrace-2", 79, 68, 0), ("cottage-3", 105, 64, 90),
        ("cottage-1", -154, 30, 0), ("cottage-3", 156, -28, 180),
    ):
        m.put(model, x, z, yaw, pad=3)
    for x, z, yaw in ((-131, -64, 20), (131, 66, 100), (-18, -66, 80), (-44, 68, 10), (44, 68, 30), (79, -64, 95)):
        m.put(("hay-wagon", "trailer", "tractor")[int(abs(x)) % 3], x, z, yaw)

    # The hop farm by the brook: the kiln, two barns and walls, all open to the south.
    m.put("hop-kiln", 0, 172, 0, pad=5)
    both(lambda s: m.put("barn-2", 37 * s, 168, 90 * s, pad=4))
    both(lambda s: m.run("yard-wall", (28 * s, 186), (12 * s, 190)))
    both(lambda s: m.put("cottage-2" if s > 0 else "cottage-4", 34 * s, 242, 180 + 12 * s, pad=4))
    m.put("barn-1", 0, 246, 0, pad=4)

    # Barns and copses give cover on the way to the village.
    both(lambda s: m.put("barn-1", (172 if s < 0 else 180) * s, -36, 90 + 8 * s, pad=4))
    both(lambda s: m.put("farm-1" if s < 0 else "farm-2", 178 * s, 44, facing(-s, 0), pad=4))
    both(lambda s: m.put("barn-2" if s < 0 else "farm-1", 232 * s, 164, 60 * s, pad=4))
    both(lambda s: m.put("barn-1", (150 if s > 0 else 138) * s, 284, 15 * s, pad=4))
    both(lambda s: m.put("cottage-3" if s < 0 else "cottage-1", 285 * s, 214, facing(-s, 0.2), pad=4))
    both(lambda s: m.put("barn-1", 284 * s, (-136 if s < 0 else -146), 70 * s, pad=4))
    # Barns across the back lane, by turns from its south and its north side: nobody sees far along it.
    for x, north in ACROSS:
        m.put("barn-1", x, -106.5 if north else -118.5, 90, 0.85, pad=4)
    # Sheds above it keep the hill from raking all of it.
    for model, x, yaw in (("barn-1", -154, 4), ("barn-1", -48, -4), ("open-barn", 60, 5), ("barn-1", 94, 0)):
        m.put(model, x, -137, yaw, pad=4)
    # Crags on the slope: cover for those who climb, and in the way of guns on the brow.
    for k, (x, z) in enumerate(((-206, -146), (-187, -160), (-146, -160), (-134, -148), (-101, -146), (-76, -164), (-58, -150), (-45, -166), (-18, -148), (-10, -170),
                                (14, -142), (22, -160), (48, -154), (64, -168), (82, -148), (104, -152), (133, -160), (150, -146), (163, -158), (194, -150))):
        m.scatter("rock", x, z, 90 * (k % 2) + 23 * k % 50, 2.3 + 0.3 * (k % 3), sink=0.25)
    # The hill: a walled chapel on the top, and stone heaps cleared from the orchards.
    m.put("chapel", 0, -262, 0, pad=4)
    both(lambda s: m.run("yard-wall", (8 * s, -254), (20 * s, -254)))
    for x, z, scale in ((36, -214, 1.5), (92, -236, 1.6), (100, -176, 1.5), (150, -246, 1.7), (172, -170, 1.6), (205, -205, 1.8), (62, -258, 1.6), (62, -156, 1.5), (128, -152, 1.5), (236, -190, 1.6), (40, -168, 1.7), (76, -190, 1.6), (116, -198, 1.8), (142, -188, 1.6), (12, -218, 1.5), (196, 214, 1.7), (150, 208, 1.6), (240, 206, 1.7), (106, 224, 1.6), (252, 100, 1.7), (160, -100, 1.6), (206, -118, 1.7)):
        for s in (-1, 1):
            m.scatter("rock", x * s + (5 if s > 0 else 0), z + (4 if s > 0 else 0), 40 * s + x, scale, sink=0.2)

    # Hop gardens. Their rows lean, so that no alley looks straight along the lane.
    for s in (-1, 1):
        for i in range(17):
            z = 154 + i * 6.6
            for j in range(11):
                x = s * (62 + 12 * j)
                zz = z + 0.10 * (x * s - 62)
                if zz < 262 and m.gap(x, zz) > 7 and all(m.ground(x + a, zz) != "dirt" for a in (-6, 0, 6)):
                    m.put("hop-row", x, zz, facing(-s * 0.1, 1), 1.0)

    m.route("Village street", [(-338, 6), (-300, 0), (-255, 16), (-200, -6), (-140, 0), *((x, -street(x)) for x in (-110, -90, -60, 0, 60, 90, 110)), (140, 0), (200, -6), (255, 16), (300, 0), (338, 6)])
    m.route("South street", [(-338, 6), (-300, 0), (-255, 16), (-200, -6), (-140, 0), *((x, street(x)) for x in (-110, -90, -60, 0, 60, 90, 110)), (140, 0), (200, -6), (255, 16), (300, 0), (338, 6)])
    m.route("Orchard hill", [(-338, 6), (-300, 0), (-280, -80), (-245, -92), *HILL, (245, -92), (280, -80), (300, 0), (338, 6)], draw=0.8)
    m.route("Back lane", [(-338, 6), (-300, 0), (-280, -80), *BACK, (280, -80), (300, 0), (338, 6)], draw=-0.8)
    m.route("Hop gardens", [(-338, 6), (-300, 0), *HOPS, (300, 0), (338, 6)])
    m.settle()

    # Orchards in rows on the slope, willows by the brook, woods along the edges.
    rows = [(x + (4 if int(z / 11) % 2 else 0), z) for z in range(-182, -128, 11) for x in range(-236, 240, 17)]
    m.plant(["tree-5", "tree-9", "tree-5"], rows, (0.75, 0.95))
    rows = [(x, z) for z in range(-300, -262, 12) for x in range(-200, 201, 20)]
    m.plant(["tree-9", "tree-5"], rows, (0.75, 0.95))
    m.plant(["tree-10", "tree-11"], [(x, z + (13 if i % 2 else -13)) for i, (x, z) in enumerate((x, 120) for x in range(-300, 301, 27))])
    m.plant(["tree", "tree-3", "tree-9"], [(-30, 6), (-40, -8), (33, 9), (38, -8), (62, 5), (-64, -4), (-78, 3), (78, -3), (-92, 0), (92, 0)], room=1.5)
    for s in (-1, 1):
        m.plant(["tree", "tree-3", "tree-2"], m.wood([(s * 250, -330), (s * 440, -300), (s * 440, -100), (s * 330, -130), (s * 290, -190)], 15))
        m.plant(["tree", "tree-8", "tree-3"], m.wood([(s * 60, 345), (s * 440, 300), (s * 440, 440), (s * 20, 440)], 17))
        m.plant(["tree", "tree-3"], m.wood([(s * 300, 150), (s * 440, 130), (s * 440, 290), (s * 320, 270)], 18))
        m.plant(["tree-2", "tree-4"], m.wood([(s * 10, -330), (s * 250, -340), (s * 250, -430), (s * 10, -430)], 19))
        m.plant(["bush-light", "bush-medium", "bush-dense"], m.wood([(s * 215, -80), (s * 262, -90), (s * 262, 90), (s * 215, 80)], 13))
        m.run("field-fence", (s * 172, 92), (s * 236, 92), length=3.2)
        m.run("hedge", (s * 170, -95), (s * 238, -80), length=2.6)
    for x in range(-420, 421, 40):
        if abs(x) > 140:
            m.put("pole", x, 26 if 230 < abs(x) < 280 else -14, 90)
    m.ambushes(28)
    return m
