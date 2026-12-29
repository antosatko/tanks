"""Výlov: highland on the day a fishpond is drained for its harvest.

Its idea is the chain of ponds along the valley between the teams: one full, one empty.
Their dams are the crossings, high and narrow; the empty pond is a wide low floor in front
of everyone's guns. The teams come from two corners, so the map is laid out in a frame of
its own: v leads from team 0 to team 1, u along the valley. Lanes along u: the quarry, the
dams with the pond floor, the hamlet, and the forest.
"""

import math

import numpy as np

from land import Land, facing, smooth

R = math.sqrt(0.5)


def at(u, v):
    return ((u + v) * R, (u - v) * R)


KEYS = [
    ("Quarry floor", at(-318, 0), at(-318, 0)),
    ("Middle dam", at(-47, 0), at(-47, 0)),
    ("Pond floor", at(88, 0), at(88, 0)),
    ("Hamlet green", at(262, 0), at(262, 0)),
    ("Forest crossing", at(402, 0), at(402, 0)),
    ("Own shore farm", at(70, -196), at(70, 196)),
    ("Own quarry mouth", at(-290, -120), at(-290, 120)),
]


def build():
    m = Land("vylov", "Výlov", "Granite highland round a chain of fishponds, one of them drained: dams, a hamlet, a quarry and a wide open pond bed.", 2.0, water=-6.0, sun=(120, 32), look="autumn", seed=37)
    U, V = (m.X + m.Z) * R, (m.X - m.Z) * R
    A = np.abs(V)
    both = lambda f: [f(s) for s in (-1, 1)]
    turn = lambda u, v, face: facing(*at(*face))
    def put(name, u, v, face=(0, 1), scale=1.0, loose=False, **k):
        """`face`: where the model's front looks, in (u, v)."""
        x, z = at(u, v)
        (m.scatter if loose else m.put)(name, x, z, turn(u, v, face), scale, **k)
    line = lambda points: [at(*p) for p in points]
    road = lambda points, width=9, kind="dirt", **k: m.road(line(points), width, kind, ease=k.pop("ease", 18), blend=k.pop("blend", 9), **k)

    # The valley, falling towards the quarry, and the brows from which the teams look down.
    valley = 0.012 * (U - 0) - 1.0
    m.h += valley + 12 * smooth((A - 95) / 165) * (1 - 0.35 * smooth((U - 160) / 120))
    m.h -= 5.5 * smooth((A - 268) / 90)
    m.h += 5 * smooth((A - 456) / 70)
    # The granite hill in the west corner, and wooded rises in the east.
    m.h += 24 * smooth((-215 - U) / 170) * (1 - 0.35 * smooth((A - 60) / 160))
    m.h += 7 * smooth((U - 330) / 140)
    for u, v, r, high in ((352, 70, 46, 5), (438, 60, 50, 6), (398, 150, 50, 5), (330, 170, 44, 4.5), (470, 0, 40, 5)):
        both(lambda s: m.hill(*at(u, v * s), r, r, high) if v or s > 0 else None)
    # Shoulders on the way to the quarry and the hamlet break the long views along the slopes.
    for u, v, ru, rv, high in ((-150, 235, 48, 28, 8), (-226, 158, 38, 26, 8), (232, 176, 44, 24, 8), (-205, 62, 26, 34, 5), (40, 262, 40, 22, 4.5)):
        for s in (-1, 1):
            if v or s > 0:
                m.hill(*at(u, v * s), ru, rv, high, yaw=-45 + 14 * s, flat=0.12)
    # Rocky ridges across the valley part it into three chambers: quarry, ponds, hamlet.
    ridge = lambda points, width, height: m.ridge([at(*p) for p in points], width, height, flat=0.1)
    ridge([(-222, -178), (-214, -60), (-218, 60), (-226, 178)], 34, 9.5)
    ridge([(198, -150), (203, -50), (203, 50), (198, 150)], 26, 8.5)
    ridge([(344, -36), (338, 0), (344, 36)], 28, 8)
    both(lambda s: ridge([(-66, 142 * s), (-72, 220 * s), (-58, 312 * s)], 34, 9.5))
    both(lambda s: ridge([(146, 150 * s), (158, 190 * s), (150, 280 * s)], 32, 8))
    both(lambda s: ridge([(384, 78 * s), (352, 92 * s), (330, 88 * s)], 22, 5))
    both(lambda s: ridge([(318, 128 * s), (306, 170 * s), (330, 260 * s)], 32, 9))
    # Field banks along the contours: each hides a hull from the other side of the valley.
    for u0, v0, u1, v1 in ((-330, 176, -250, 186), (-270, 238, -190, 262), (-200, 292, -120, 304), (-130, 194, -60, 186), (4, 128, 40, 132), (76, 156, 130, 162), (150, 208, 180, 206), (216, 146, 286, 150), (300, 200, 360, 176), (250, 266, 300, 242), (366, 96, 440, 100), (374, 24, 432, 28), (60, 312, 130, 330), (-40, 262, -18, 262), (2, 262, 40, 268)):
        for s in (-1, 1):
            m.balk(at(u0, v0 * s), at((u0 + u1) / 2, (v0 + v1) / 2 * s + 5 * s), at(u1, v1 * s), height=2.7)
    # Low spurs along the shores, to fight hull-down from.
    both(lambda s: m.hill(*at(120, 142 * s), 46, 30, 3.0, yaw=45, flat=0.2))
    both(lambda s: m.hill(*at(20, 150 * s), 46, 30, 3.0, yaw=45, flat=0.2))
    both(lambda s: m.hill(*at(-110, 172 * s), 50, 38, 4.0, yaw=45, flat=0.2))
    m.roughen(0.3, 16)
    m.paint("field", (A > 215) & (A < 300) & (U > -120) & (U < 40))
    m.paint("field", (A > 150) & (A < 262) & (U > 120) & (U < 210))

    # Ponds: the full one below, the drained one above, a dam at the end of each.
    oval = lambda u, v, a, b, power=2.6: (np.abs((U - u) / a) ** power + np.abs((V - v) / b) ** power) ** (1 / power)
    full, dry = oval(-92, 0, 62, 100), oval(88, 0, 72, 112)
    def basin(r, floor, bank):
        w = 1 - smooth((r - 1) / bank)
        m.h = m.h * (1 - w) + floor * w
    basin(full, -9.5, 0.32)
    basin(dry, -4.6, 0.3)
    m.paint("dirt", dry < 1.05)
    m.paint("rock", (full < 1.16) & (full > 0.95))
    # The harvest ditch, too shallow to matter to a tank, and mud banks on the pond floor.
    ditch, _, _ = m.along(line([(20, 0), (60, 14), (100, -10), (156, 0)]), 20)
    m.h -= 0.8 * (1 - smooth((ditch - 2) / 9))
    both(lambda s: m.hill(*at(62, 44 * s), 26, 16, 3.0, yaw=45 + 20 * s, flat=0.2))
    both(lambda s: m.hill(*at(118, 52 * s), 28, 16, 3.2, yaw=45 - 25 * s, flat=0.2))
    m.hill(*at(92, 0), 22, 14, 2.9, yaw=30, flat=0.2)
    both(lambda s: m.hill(*at(88 + 8 * s, 84 * s), 24, 13, 2.8, yaw=45 + 12 * s, flat=0.2))

    # The dams.
    def dam(u, crown, reach, wide=13):
        points = [(u, -reach), (u + 5, -reach * 0.4), (u + 5, reach * 0.4), (u, reach)]
        d, _, _ = m.along(line(points), 60)
        w = 1 - smooth((d - wide / 2) / 15)
        m.h = np.where(m.h < crown, m.h * (1 - w) + crown * w, m.h)
        road(points, 9, ease=20, blend=3)
    dam(-10, 1.6, 124, 14)
    dam(176, 2.6, 118, 12)
    dam(-172, -0.5, 116, 12)
    # The middle dam widens to an island for the fishery, which shuts the view along it.
    m.level(line([(-57, -20), (-38, -30), (17, -27), (17, 27), (-38, 30), (-57, 20)]), 1.6, 18)
    both(lambda s: road([(-5, 48 * s), (-28, 26 * s), (-46, 14 * s), (-47, 0)], 8, ease=20, blend=3))
    # Banks along its edges, by turns, hide a hull from the shores, and the first a whole tank.
    for u, v0, v1, high in ((-18.5, 40, 70, 3.0), (3.5, 58, 88, 1.6), (-20.5, 82, 112, 1.6)):
        both(lambda s: m.balk(at(u, v0 * s), at(u, v1 * s), height=high, width=5.5 + high / 3))

    # The quarry: a cut into the hill's flank, open to both sides, with one high bench.
    pit = [(-268, -92), (-300, -112), (-352, -84), (-374, 0), (-352, 84), (-300, 112), (-268, 92), (-262, 0)]
    m.level(line(pit), 4.0, 9)
    d = m.inside(line(pit))
    m.paint("rock", d < 10)
    bench = [(-352, -46), (-374, 0), (-352, 46), (-336, 0)]
    m.level(line(bench), 8.2, 6)
    both(lambda s: road([(-345, 34 * s), (-330, 62 * s), (-304, 74 * s)], 9, "rock", ease=20))

    # Roads. The brow road ties each team's lanes together.
    both(lambda s: road([(0, 420 * s), (0, 330 * s), (-10, 235 * s), (-29, 200 * s), (-31, 160 * s), (-10, 124 * s)], 10, "road"))
    both(lambda s: road([(0, 330 * s), (-120, 268 * s), (-230, 205 * s), (-290, 128 * s), (-300, 60 * s), (-300, 0)], 9, ease=50, cut=1.8, blend=14))
    both(lambda s: road([(-230, 205 * s), (-172, 116 * s)], 9))
    both(lambda s: road([(-10, 235 * s), (80, 214 * s), (190, 190 * s), (262, 120 * s), (262, 0)], 10, "road", ease=50, cut=1.8, blend=14))
    both(lambda s: road([(190, 190 * s), (176, 118 * s)], 9))
    both(lambda s: road([(62, 214 * s), (56, 150 * s), (70, 96 * s), (76, 30 * s), (76, 0)], 9, ease=22))
    both(lambda s: road([(0, 330 * s), (140, 296 * s), (270, 232 * s), (352, 130 * s), (402, 60 * s), (402, 0)], 9, cut=1.2, blend=10))
    both(lambda s: road([(262, 60 * s), (330, 74 * s), (380, 84 * s)], 8))
    # Passes through the ridges, so that a tank can change lanes in mid-map.
    both(lambda s: road([(-300, 40 * s), (-262, 50 * s), (-216, 54 * s), (-168, 40 * s)], 10, ease=60, blend=12))
    both(lambda s: road([(178, 58 * s), (203, 64 * s), (236, 66 * s), (260, 62 * s)], 10, ease=26, blend=8))
    both(lambda s: road([(-300, 90 * s), (-388, 96 * s), (-424, 0)], 9, ease=50))

    base = lambda s: m.team(tuple(round(c) for c in at(0, 392 * s)), 42, at(0, 428 * s), tuple(-s * c for c in at(0, 1)), gap=(13, 12))
    base(-1)
    base(1)

    # The hamlet: walled farmsteads round a green, close enough to brawl between.
    for s in (-1, 1):
        inward = (0, -s)
        put("farm-1" if s < 0 else "farm-2", 234, 36 * s, (1, 0), pad=5)
        put("cottage-1" if s < 0 else "cottage-3", 236, 88 * s, (1, 0), pad=5)
        put("cottage-2" if s < 0 else "cottage-4", 291, 26 * s, (-1, 0), pad=5)
        put("farm-2" if s < 0 else "farm-1", 292, 72 * s, (-1, 0), pad=5)
        put("barn-2", 318, 34 * s, (1, 0), 0.9, pad=5)
        put("barn-1", 296, 116 * s, inward, 0.9, pad=5)
        put("cottage-4" if s < 0 else "cottage-2", 230, 124 * s, inward, pad=5)
        m.run("yard-wall", at(277, 38 * s), at(277, 56 * s))
        m.run("yard-wall", at(306, 92 * s), at(306, 106 * s))
    put("chapel", 262, 0, (-1, 0), pad=4)
    put("tall-silo", 230, 4, pad=3)

    # Farmsteads above the shores: each team's strong point over the pond.
    for s in (-1, 1):
        put("farm-1" if s > 0 else "farm-2", 96, 184 * s, (0, -s), pad=5)
        put("barn-2", 22, 186 * s, (0, -s), pad=5)
        put("cottage-3" if s < 0 else "cottage-1", 122, 236 * s, (-1, 0), pad=5)
        # Before the dam: nobody shoots down its length from the brow.
        put("barn-1", -4, 162 * s, (0, -s), pad=4)
        put("barn-1", -62, 226 * s, (1, 0), pad=5)
        put("barn-1", 206, 226 * s, (1, 0), pad=5)
        put("cottage-2", -140, 226 * s, (0, -s), pad=5)
        put("barn-2", -36, 296 * s, (0, -s), pad=5)
        m.run("yard-wall", at(76, 172 * s), at(88, 172 * s))
        m.run("field-wall", at(-110, 212 * s), at(-30, 212 * s))
        m.run("field-wall", at(130, 150 * s), at(130, 200 * s))
    put("works-hall-2", -4, 0, (0, 1), 0.95, pad=3)
    # With this beside it nobody shoots from shore to shore past the fishery: the road goes round both.
    put("barn-2", -27, 0, (0, 1), pad=3)
    both(lambda s: put("granite-block", -55, 14 * s, (1, 0), 1.2, loose=True))
    both(lambda s: put("sluice", 12 if s < 0 else 166, (20 if s < 0 else 14) * s, (-1, 0), pad=2))

    # The quarry's blocks, crane and shed; boulders over hill and wood.
    put("crane", -322, 0, (1, 0), pad=2)
    put("works-hall-2", -276, 0, (-1, 0), 0.8, pad=4)
    for u, v in ((-311, 28), (-284, 40), (-318, 42), (-324, 38), (-280, 76), (-310, 92), (-316, 20), (-334, 66), (-270, 52), (-352, 14)):
        for s in (-1, 1):
            put("granite-block", u, v * s, (math.cos(u), math.sin(u) * s), 1.0 + 0.15 * (int(-u) % 3), loose=True)
    for u, v, scale in ((-398, 30, 2.0), (-410, 74, 1.8), (-370, 128, 2.0), (-250, 150, 1.8), (-214, 40, 1.7), (-212, 92, 1.8), (-332, 160, 1.9), (356, 34, 1.9), (372, 112, 1.9), (424, 26, 2.0), (430, 100, 2.0), (340, 128, 1.8), (314, 196, 1.9), (40, 60, 1.2), (104, 84, 1.2), (140, 28, 1.2), (24, 118, 1.7), (140, 128, 1.7), (-60, 150, 1.8), (-140, 140, 1.8), (-450, 40, 1.9), (-128, 256, 1.9), (-176, 226, 1.8), (-212, 226, 1.9), (-246, 176, 1.9), (-278, 158, 1.8), (-60, 288, 1.8), (-8, 204, 1.7), (16, 146, 1.7), (-44, 140, 1.6), (14, 292, 1.8), (120, 212, 1.8), (160, 184, 1.8), (222, 152, 1.9), (252, 158, 1.8), (100, 318, 1.9), (170, 270, 1.9), (218, 270, 1.8), (286, 204, 1.9), (330, 176, 1.8), (392, 90, 1.8), (412, 52, 1.8), (-184, 134, 1.8), (-182, 78, 1.7), (-160, 40, 1.6), (70, 126, 1.7), (84, 60, 1.4)):
        for s in (-1, 1):
            put("rock", u + (4 if s > 0 else 0), v * s, (math.sin(u), math.cos(u) * s), scale, loose=True, sink=0.25)

    end = lambda points: line([(0, -392), (0, -330), *points, (0, 330), (0, 392)])
    mirror = lambda half, middle: end(half + middle + [(u, -v) for u, v in reversed(half)])
    m.route("Quarry", mirror([(-120, -268), (-230, -205), (-290, -128), (-300, -60)], [(-300, 0)]))
    m.route("Lower dam", mirror([(-120, -268), (-230, -205), (-172, -116), (-167, -46)], []), draw=-0.15)
    m.route("Middle dam", mirror([(-10, -235), (-29, -200), (-31, -160), (-10, -122), (-5, -50), (-28, -26), (-46, -14)], [(-47, 0)]), draw=-0.9)
    m.route("Pond floor", mirror([(-10, -235), (62, -214), (56, -150), (70, -96), (76, -30)], []), draw=-0.35)
    m.route("Hamlet", mirror([(-10, -235), (80, -214), (190, -190), (262, -120), (258, -40)], [(248, 0)]))
    m.route("Forest", mirror([(140, -296), (270, -232), (352, -130), (402, -60)], [(402, 0)]))
    m.settle()

    # Oaks on the dams, spruce on the heights, reeds along the shores.
    spread = lambda models, points, spacing, scale=(0.85, 1.2): both(lambda s: m.plant(models, m.wood(line([(u, v * s) for u, v in points]), spacing), scale))
    m.plant(["tree", "tree", "tree-3"], line([(u, v) for u in (-20, 6) for v in range(-108, 109, 18)]), room=1.5)
    m.plant(["tree"], line([(u, v) for u in (168, 189) for v in range(-100, 101, 20)]), room=1.5)
    spread(["tree-2", "tree-4", "tree-2", "tree-8"], [(326, 10), (326, 240), (400, 300), (560, 120), (600, 4), (330, 4)], 13)
    spread(["tree-2", "tree-4"], [(-390, 6), (-260, 170), (-300, 330), (-480, 180), (-640, 10)], 14)
    spread(["tree-2", "tree", "tree-8"], [(90, 330), (300, 260), (330, 300), (160, 470), (80, 480)], 15)
    spread(["tree-2", "tree", "tree-4"], [(-90, 330), (-260, 260), (-330, 300), (-180, 470), (-80, 480)], 15)
    spread(["bush-light", "bush-medium", "bush-dense"], [(-200, 130), (150, 130), (160, 200), (-200, 210)], 19)
    m.plant(["reeds", "reeds-1"], [at(-92 + 68 * math.cos(a) * 1.02, 108 * math.sin(a)) for a in np.linspace(0, 6.28, 60)], room=1)
    for x, z in (at(-60, 104), at(-70, -104)):
        m.put("rowboat", x, z, 30)
    m.ambushes(28)
    return m
