"""Cihelna: a small town and the hole it was built out of.

Its idea is height without hills: a clay pit 13 m deep, the works at its edge, and streets
that climb to a market place. Each step is a lane with its own range. North and south
mirror each other in distance. Lanes from west to east: the pit, the kiln yard, the market
street and the terraces.
"""

import numpy as np

from land import Land, facing, rect, smooth

# The rim track winds between the waste heaps; the yard track round its stacks.
PIT = [(-176, 196), (-214, 160), (-212, 104), (-186, 66), (-196, 34), (-184, 0)]
RIM = [(-348, 150), (-336, 106), (-356, 62), (-338, 24), (-344, 0)]
YARD = [(-40, 206), (-30, 160), (-42, 120), (-24, 78), (-34, 40), (-24, 0)]
half = lambda points, s: [(x, z * s) for x, z in points]

KEYS = [
    ("Pit floor", (-188, 0), (-188, 0)),
    ("Ring kiln", (-62, 0), (-62, 0)),
    ("Works gate", (96, 34), (96, -34)),
    ("Market place", (145, 0), (145, 0)),
    ("Terraces", (266, 0), (266, 0)),
    ("Own pit ramp", (-212, -140), (-212, 140)),
    ("Own town end", (170, -190), (170, 190)),
]


def build():
    m = Land("cihelna", "Cihelna", "A brickworks town: a deep clay pit, a yard of kilns and drying sheds, and streets that climb to the market place.", 1.5, water=-13.6, sun=(-50, 38), look="autumn", seed=23)
    X, Z = m.X, m.Z
    both = lambda f: [f(s) for s in (-1, 1)]

    # The town stands on a low swell whose top is the market, so its streets crest there.
    m.h += 6.5 * smooth((X - 60) / 110) * (1 - smooth(np.abs(Z) / 215))
    m.h += 5 * smooth((X - 285) / 70)
    # Swells between the bases and everything else.
    both(lambda s: m.ridge([(-150, 222 * s), (-20, 214 * s), (110, 226 * s)], 34, 4.5, flat=0.15))
    both(lambda s: m.ridge([(230, 240 * s), (330, 215 * s)], 36, 4.0))
    m.h += 5 * smooth((np.abs(Z) - 330) / 60)
    # Waste heaps along the pit's outer rim.
    for x, z, rx, rz, high in ((-330, 146, 15, 24, 7), (-362, 106, 24, 26, 8), (-334, 62, 13, 22, 5), (-364, 24, 22, 20, 7), (-330, 0, 9, 12, 2.5), (-290, 196, 22, 14, 5), (-250, 178, 18, 12, 4)):
        for s in (-1, 1):
            if z or s > 0:
                m.hill(x, z * s, rx, rz, high, flat=0.15)
    # Clay tips and field banks round the works.
    for s in (-1, 1):
        m.hill(-128, (66 if s < 0 else 72) * s, 9, 13, 3.0, flat=0.2)
        m.hill(-124, 152 * s, 12, 20, 3.6, flat=0.2)
        m.balk((-90, 190 * s), (-52, 184 * s), height=2.6)
        m.balk((-14, 182 * s), (14, 184 * s), height=2.4)
        m.balk((-70, 262 * s), (-40, 240 * s), height=2.4)
        m.balk((40, 262 * s), (60, 214 * s), height=2.6)
        m.balk((190, 222 * s), (260, 214 * s), height=2.6)
    m.roughen(0.2)

    # The pit: two benches, a floor, and a stub of clay left standing in the middle.
    rim = [(-318, -96), (-296, -138), (-240, -152), (-178, -140), (-150, -96), (-142, -30), (-142, 30), (-150, 96), (-178, 140), (-240, 152), (-296, 138), (-318, 96), (-326, 0)]
    middle = (-232, 0)
    inner = lambda share, dx=0: [(middle[0] + dx + (x - middle[0]) * share, z * share) for x, z in rim]
    d = m.inside(rim)
    m.h -= 5.5 * smooth(-d / 7)
    d2 = m.inside(inner(0.74, -4))
    m.h -= 7.5 * smooth(-d2 / 9)
    m.paint("rock", d < 0)
    m.paint("dirt", d2 < -9)
    m.hill(-226, 0, 30, 44, 8.0, flat=0.45)
    m.hill(-262, -64, 17, 22, 3.2, flat=0.2)
    m.hill(-262, 64, 17, 22, 3.2, flat=0.2)
    m.hill(-288, 0, 13, 26, -1.6, flat=0.3)

    # Ramps: one from each team's end, and one up to the works.
    ramp = lambda points, width=12, ease=80: m.road(points, width, "dirt", ease=ease, blend=9)
    both(lambda s: ramp([(-120, 214 * s), *half(PIT, s)]))
    both(lambda s: ramp([(-186, 14 * s), (-176, 44 * s), (-146, 58 * s), (-104, 58 * s)], 10, ease=30))
    both(lambda s: ramp([(-120, 214 * s), (-230, 196 * s), (-306, 176 * s), *((x, z * s) for x, z in RIM)], 9))

    # From the pit floor along the west bench up to the rim: the way between those two lanes.
    both(lambda s: ramp([(-288, 34 * s), (-293, 74 * s), (-300, 110 * s), (-306, 140 * s), (-312, 172 * s)], 9))

    # Streets: cobbles in the town, dirt in the works.
    m.level(rect(126, -40, 214, 40), 6.3, 16)
    road = lambda points, width, kind, **k: m.road(points, width, kind, ease=k.pop("ease", 24), blend=6, **k)
    both(lambda s: road([(-20, 300 * s), (0, 250 * s), (20, 196 * s)], 10, "road"))
    both(lambda s: road([(20, 192 * s), (-120, 214 * s)], 9, "dirt"))
    both(lambda s: road([(-20, 296 * s), (-20, 262 * s), (-120, 214 * s)], 9, "dirt", ease=40))
    both(lambda s: road([(-20, 262 * s), (-40, 206 * s)], 9, "dirt", ease=16))
    both(lambda s: road([(20, 192 * s), (88, 188 * s), (170, 190 * s), (250, 188 * s), (292, 180 * s)], 11, "road"))
    both(lambda s: road([(-20, 300 * s), (90, 262 * s), (170, 190 * s)], 9, "road"))
    both(lambda s: road([(88, 188 * s), (92, 100 * s), (97, 38 * s), (112, 0)], 12, "cobble"))
    both(lambda s: road([(170, 190 * s), (170, 100 * s), (170, 34 * s)], 13, "cobble"))
    both(lambda s: road([(243, 188 * s), (243, 100 * s), (243, 62 * s), (268, 56 * s), (268, 0)], 12, "cobble"))
    both(lambda s: road([(92, 100 * s), (170, 100 * s), (243, 100 * s), (300, 96 * s)], 12, "cobble"))
    road([(100, 0), (125, 0)], 14, "cobble")
    both(lambda s: road([(212, 27 * s), (268, 27 * s)], 10, "cobble"))
    both(lambda s: road([(300, 180 * s), (322, 96 * s), (326, 0)], 9, "dirt"))
    m.paint("cobble", (np.abs(X - 170) < 46) & (np.abs(Z) < 40))
    both(lambda s: road(half(YARD, s), 11, "dirt"))
    both(lambda s: road([(-96, 206 * s), (-98, 120 * s), (-100, 0)], 10, "dirt"))
    both(lambda s: road([(-100, 78 * s), (30, 78 * s), (92, 72 * s)], 10, "dirt"))
    m.paint("dirt", (X > -112) & (X < 30) & (np.abs(Z) < 60))

    m.team((-20, -306), 34, (-20, -330), (0, 1), gap=(13, 11))
    m.team((-20, 306), 34, (-20, 330), (0, -1), gap=(13, 11))

    # The works. The ring kiln in the middle, its chimney, sheds and stacks round it.
    m.put("ring-kiln", -62, 0, 90, pad=4)
    m.put("brick-chimney", -8, 0, pad=3)
    both(lambda s: m.put("drying-shed", -66, 104 * s, 90, 0.95, pad=4))
    both(lambda s: m.put("drying-shed", -66, 150 * s, 90, 0.95, pad=4))
    m.put("saw-hall", 40, 0, 90, pad=4)
    m.put("works-hall-1", 4, -106, 90, pad=4)
    m.put("works-hall-1", 4, 106, -90, pad=4)
    m.put("works-hall-2", 42, -112, 0, pad=4)
    m.put("saw-hall", 46, 116, 180, 0.8, pad=4)
    both(lambda s: m.put("works-hall-2", 6, 158 * s, 0, pad=4))
    both(lambda s: m.put("barn-2", 48, 156 * s, 90, 0.85, pad=4))
    stacks = [(-20, 30), (-20, 37), (-20, 96), (-46, 78), (-46, 71), (-38, 22), (-46, 128), (-46, 136), (-10, 60), (-10, 67), (12, 44), (20, 44), (28, 44), (-84, 42), (-76, 42), (-52, 48), (-88, 78), (-88, 85), (-118, 30), (-118, 38), (-118, 100), (-118, 108), (-118, 116), (-84, 128), (-108, 14), (-108, 21), (58, 44), (66, 60), (24, 66)]
    for i, (x, z) in enumerate(stacks):
        for s in (-1, 1):
            m.scatter("brick-stack", x + (2 if s > 0 else 0), z * s, (90 if i % 3 else 0) + 4 * s)
    # A wall parts the works from the town; its gates are the crossings between lanes.
    both(lambda s: m.run("brick-wall", (76, 24 * s), (76, 96 * s), gates=[(48, 11)]))
    both(lambda s: m.run("brick-wall", (74, 104 * s), (70, 176 * s), gates=[(30, 10)]))

    # The town. Houses stand wall to wall round each block, with gateways into its yard.
    def front(a, b, face, names, side=0):
        """Houses along a street from a to b, looking towards `face`. Numbers are gateways."""
        a, b = np.array(a, float), np.array(b, float)
        length = np.hypot(*(b - a))
        u, out = (b - a) / length, np.array(face, float)
        sizes = [n if not isinstance(n, str) else HOUSES[n][0] for n in names]
        built = sum(s for n, s in zip(names, sizes) if isinstance(n, str))
        gates = [n for n in names if not isinstance(n, str)]
        # Houses touch, a little larger or smaller to fit; what is left widens the gateways.
        scale = round(min(max((length - sum(gates)) / built, 0.8), 1.1), 3)
        spare = length - built * scale - sum(gates)
        assert spare > -2, (names, round(spare, 1))
        at = 0.0 if gates else spare / 2
        for name, size in zip(names, sizes):
            size = size * scale if isinstance(name, str) else size + spare / len(gates)
            mid = a + u * (at + size / 2)
            if isinstance(name, str):
                p = mid - out * (HOUSES[name][1] * scale / 2 + 0.6)
                m.put(name, p[0], p[1], facing(*out), scale, pad=4)
            at += size

    HOUSES = {"town-1": (12.2, 11), "town-2": (11.2, 11), "town-3": (14.2, 11), "town-4": (14.2, 11), "town-5": (12.2, 11), "terrace-1": (24.2, 8.6), "terrace-2": (18.2, 8.6)}
    N, S, W, E = (0, -1), (0, 1), (-1, 0), (1, 0)
    # Blocks between the works street, the market street and the terraces, for each half.
    for s in (-1, 1):
        flip = lambda f: (f[0], f[1] * s)
        # West inner block: between the works street and the market.
        front((105, 92 * s), (162, 92 * s), flip(S), ["town-1", 9, "town-2", "town-4", "town-5"] if s < 0 else ["town-5", 9, "town-4", "town-1", "town-2"])
        front((162, 80 * s), (162, 47 * s), E, ["town-2", "town-3", "town-1"] if s < 0 else ["town-1", "town-5", "town-2"])
        front((103, 80 * s), (107, 46 * s), W, ["town-5", 8, "town-1"])
        # East inner block.
        front((178, 80 * s), (178, 47 * s), W, ["town-3", 9, "town-2"])
        front((178, 92 * s), (236, 92 * s), flip(S), ["town-4", "town-2", 9, "town-1", "town-5"] if s < 0 else ["town-1", "town-5", 9, "town-2", "town-4"])
        front((236, 80 * s), (236, 66 * s), E, ["town-1"])
        # West outer block.
        front((102, 108 * s), (162, 108 * s), flip(N), ["town-5", "town-2", 9, "town-3", "town-1"])
        front((162, 121 * s), (162, 182 * s), E, ["town-2", "town-4", 10, "town-1", "town-5"] if s < 0 else ["town-5", "town-1", 10, "town-4", "town-2"])
        front((98, 121 * s), (96, 180 * s), W, ["terrace-2", 10, "terrace-1", 5])
        # East outer block.
        front((178, 108 * s), (236, 108 * s), flip(N), ["town-1", 9, "town-3", "town-2", "town-5"])
        front((178, 121 * s), (178, 182 * s), W, ["town-4", 10, "town-2", "town-1", "town-2"])
        front((236, 121 * s), (236, 174 * s), E, ["terrace-1", 9, "terrace-2"])
        # The terraces past the last street, and the gardens behind them.
        front((250, 182 * s), (250, 106 * s), W, ["terrace-1", 10, "terrace-2", "terrace-2"])
        front((276, 88 * s), (276, 8 * s), W, ["terrace-1", 10, "terrace-2", "terrace-1"])
        front((258, 46 * s), (219, 46 * s), flip(S), ["town-4", 9, "town-2"])
        m.run("yard-wall", (190, 145 * s), (224, 145 * s), gates=[(17, 9)])
        m.run("yard-wall", (112, 152 * s), (148, 152 * s), gates=[(18, 9)])
    # The market: the town hall on its island, houses along the far side.
    m.put("town-hall", 178, 0, -90, pad=3)
    m.put("plague-column", 146, 0, pad=2)
    m.put("town-3", 226, 0, -90, 1.0, pad=3)
    m.put("town-4", 247, 0, 90, 0.95, pad=3)

    # Between bases and lanes: farm buildings, heaps and hedges.
    both(lambda s: m.put("barn-1", -86, 246 * s, 12 * s, pad=4))
    both(lambda s: m.put("barn-2", 58, 236 * s, -20 * s, pad=4))
    both(lambda s: m.put("cottage-1" if s < 0 else "cottage-3", 150, 246 * s, facing(-0.7, -0.7 * s), pad=4))
    both(lambda s: m.put("cottage-2" if s < 0 else "cottage-4", 212, 212 * s, facing(0, -s), pad=4))
    both(lambda s: m.put("barn-1", 288, 222 * s, 30 * s, pad=4))
    both(lambda s: m.put("barn-1", -200, 226 * s, -14 * s, pad=4))
    m.put("chapel", 338, 0, -90, pad=4)
    for x, z, scale in ((-218, 58, 1.5), (-172, 84, 1.3), (-246, 118, 1.4), (-276, 24, 1.5), (-312, 40, 1.3), (-160, 24, 1.3), (-198, 76, 1.6), (-206, 40, 1.6), (-216, 132, 1.4), (-200, 134, 1.4), (-196, 208, 1.6), (-146, 192, 1.5), (-250, 208, 1.6), (-326, 160, 1.6), (-90, 220, 1.6), (-54, 230, 1.6), (4, 226, 1.6), (120, 232, 1.6), (322, 60, 1.6), (322, 130, 1.6)):
        for s in (-1, 1):
            m.scatter("rock", x, z * s, x + 50 * s, scale, sink=0.2)

    m.route("Clay pit", [(-20, -306), (-20, -262), (-120, -214), *half(PIT, -1), *half(PIT[-2::-1], 1), (-120, 214), (-20, 262), (-20, 306)])
    m.route("Kiln yard", [(-20, -306), (-20, -262), *half(YARD, -1), *half(YARD[-2::-1], 1), (-20, 262), (-20, 306)])
    m.route("Works street", [(-20, -306), (0, -250), (20, -196), (88, -188), (92, -100), (97, -38), (112, 0), (97, 38), (92, 100), (88, 188), (20, 196), (0, 250), (-20, 306)])
    m.route("Market street", [(-20, -306), (90, -262), (170, -190), (170, -100), (170, -42), (154, -24), (154, 24), (170, 42), (170, 100), (170, 190), (90, 262), (-20, 306)])
    m.route("Terraces", [(-20, -306), (90, -262), (170, -190), (243, -188), (243, -100), (243, -62), (268, -56), (268, 0), (268, 56), (243, 62), (243, 100), (243, 188), (170, 190), (90, 262), (-20, 306)])
    m.route("Pit rim", [(-20, -306), (-20, -262), (-120, -214), (-230, -196), (-306, -176), *half(RIM, -1), *half(RIM[-2::-1], 1), (-306, 176), (-230, 196), (-120, 214), (-20, 262), (-20, 306)])
    m.settle()

    m.plant(["tree", "tree-3", "tree-5"], [(x, z * s) for s in (-1, 1) for x, z in ((-8, 214), (-34, 226), (40, 212), (110, 236), (158, 214), (186, 226), (236, 214), (254, 232), (-150, 236), (-160, 220), (330, 214))])
    m.plant(["tree-5", "tree-9"], [(x, z * s) for s in (-1, 1) for x in range(300, 376, 14) for z in range(14, 176, 14)], (0.6, 0.85), 3)
    m.plant(["tree-3", "tree-6"], m.wood(rect(-378, -300, -306, 300), 17), (0.6, 0.9))
    m.plant(["tree", "tree-3", "tree-8"], [(p[0], p[1] * s) for s in (-1, 1) for p in m.wood(rect(-378, 236, -110, 378), 16)])
    m.plant(["tree", "tree-3", "tree-2"], [(p[0], p[1] * s) for s in (-1, 1) for p in m.wood(rect(120, 262, 378, 378), 16)])
    m.plant(["bush-light", "bush-medium", "bush-dense"], [(p[0], p[1] * s) for s in (-1, 1) for p in m.wood(rect(-140, 208, 130, 262), 14)])
    m.plant(["tree-5", "tree-9"], [(x, z * s) for s in (-1, 1) for x, z in ((120, 66), (140, 70), (206, 66), (218, 76), (130, 136), (146, 170), (206, 134), (214, 166), (122, 170), (192, 168))], (0.7, 0.9), 3)
    for s in (-1, 1):
        m.run("hedge", (306, 40 * s), (306, 86 * s), length=2.6)
        m.run("garden-fence", (296, 100 * s), (296, 172 * s), length=2.4)
        for x, z in ((178, 60), (162, 130), (102, 60), (236, 150), (150, 30), (190, 34)):
            m.put("street-lamp", x + (0.9 if x in (178, 102) else 1.2), z * s)
    m.ambushes(28)
    return m
