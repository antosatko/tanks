"""Zimník: a mountain against its valley. One team starts up at the sanatorium, the other
down in the woods by a frozen lake.

The mountain team sees everything and must come down by hairpins, a few at a time; the
valley team has room, speed and dark woods, and is seen when it leaves them. Between them
lie a village that hangs on the slope and the ice, which is flat, quick and bare.
"""

import numpy as np

from land import Land, rect, smooth
from themed import banks, cover, dressed, ramp, set_, street, strew, way

W, E = (-286, -236), (292, 147)
RIDGE = [W, (-190, -300), (-70, -278), (40, -308), (140, -262), (226, -200), (296, -90), (326, 30), E]
STREET = [W, (-226, -170), (-150, -196), (-84, -128), (-24, -146), (30, -84), (106, -90), (160, -20), (236, 30), E]
ICE = [W, (-300, -150), (-238, -84), (-160, -50), (-130, 24), (-50, 60), (40, 40), (120, 84), (200, 74), E]
WOODS = [W, (-352, -150), (-344, -20), (-296, 90), (-220, 190), (-110, 232), (0, 290), (110, 250), (214, 262), (286, 224), E]
KEYS = [
    ("Sanatorium bend", (161, -247), (161, -247)),
    ("Village green", (54, -86), (54, -86)),
    ("Ice", (-40, 56), (-40, 56)),
    ("Woods' edge", (-151, 216), (-151, 216)),
]
# Hidden firing spots, in pairs: name, whose side, where one stands, what one hits.
ANGLES = [
    ("Knoll under the road", 0, (-102, 105), (-57, 55)),
    ("Barn above the slipway", 1, (113, -183), (211, -210)),
    ("Over the sanatorium", 0, (-25, -75), (2, 48)),
    ("Slab by the shore", 1, (316, -161), (249, -164)),
]


def build():
    m = Land("zimnik", "Zimník", "Deep winter: one team comes down the mountain from a sanatorium, the other up out of the woods round a frozen lake. A village hangs on the slope between them.", 1.75, sun=(150, 24), look="winter", seed=61)
    X, Z = m.X, m.Z
    # The mountain is the north-west, falling to the south-east in shoulders.
    fall = 0.55 * X + 0.84 * Z
    m.h += 9 * smooth((-60 - fall) / 90) + 11 * smooth((-185 - fall) / 100) + 16 * smooth((-345 - fall) / 130)
    m.h += 6 * smooth((np.abs(X) - 390) / 45) + 6 * smooth((Z - 330) / 90)
    m.level([(-330, -292), (-236, -300), (-226, -216), (-272, -186), (-344, -206)], 24.0, 26)
    m.ridge([(-210, -286), (-208, -214), (-262, -172), (-336, -186)], 22, 5.5, flat=0.15)
    m.hill(-10, -222, 60, 26, 7, yaw=10, flat=0.2)
    m.hill(90, -180, 56, 30, 6, yaw=30, flat=0.15)
    m.hill(-232, 20, 40, 50, 6, yaw=10, flat=0.2)
    # The valley: wooded knolls round the lake, a bank before the lower camp.
    for x, z, rx, rz, high in ((-150, 150, 50, 28, 6), (-40, 176, 56, 24, 6), (76, 176, 50, 26, 6), (170, 170, 34, 24, 5), (-60, 330, 60, 26, 6), (170, 320, 60, 26, 6), (240, -60, 40, 34, 6)):
        m.hill(x, z, rx, rz, high, yaw=x % 30, flat=0.15)
    m.ridge([(262, 70), (240, 120), (248, 184)], 30, 9.5, flat=0.12)
    banks(m, rect(-200, 200, 220, 310), spacing=54, yaw=80)
    banks(m, rect(120, -160, 300, 60), spacing=52, yaw=50)
    shore = np.hypot((X + 6 + 16 * np.sin(Z / 29)) / 178, (Z - 58 + 10 * np.sin(X / 37)) / 70)
    w = 1 - smooth((shore - 1) / 0.34)
    m.h = m.h * (1 - w) - 3.2 * w
    m.roughen(0.25)
    m.h = np.where(shore < 0.97, -3.2, m.h)
    m.paint("field", (shore < 1.3) | (m.h > 25))
    m.paint("rock", shore < 1.02)
    m.hill(-6, 92, 34, 20, 5.5, yaw=-15, flat=0.3)
    m.paint("grass", np.hypot((X + 6) / 30, (Z - 92) / 17) < 1)
    for line in ([(-112, 0), (-92, 44)], [(-96, 78), (-120, 110)], [(-30, 14), (-6, 26)], [(50, 66), (70, 98)], [(70, 6), (84, 34)], [(120, 40), (134, 62)], [(-60, 84), (-44, 106)], [(22, 28), (34, 54)], [(98, 14), (104, 42)], [(96, 84), (114, 104)]):
        m.balk(*line, height=2.5, width=7)

    way(m, RIDGE[1:], 9, "road", ease=50, blend=11)
    way(m, STREET[3:], 10, "cobble", ease=40)
    way(m, WOODS[3:], 9, "dirt", ease=36)
    way(m, ICE[7:], 9, "dirt", ease=36)
    from themed import keep
    keep(m, ICE)
    high = m.height
    ramp(m, RIDGE[:3], [(0, 24), (0.3, 24), (1, high(*RIDGE[2]))], 10, "road")
    ramp(m, STREET[:5], [(0, 24), (0.2, 24), (1, high(*STREET[4]))], 11, "cobble")
    ramp(m, ICE[:5], [(0, 24), (0.14, 24), (0.93, -3.2), (1, -3.2)], 10, "dirt")
    ramp(m, WOODS[:5], [(0, 24), (0.13, 24), (0.85, high(*WOODS[4])), (1, high(*WOODS[4]))], 10, "dirt")
    for line in ([(-70, -278), (-96, -200), (-84, -128)], [(140, -262), (128, -170), (106, -90)], [(30, -84), (10, -30), (14, 30)], [(160, -20), (140, 30), (120, 84)], [(-84, -128), (-110, -80), (-160, -50)], [(-110, 232), (-104, 160), (-80, 90)], [(0, 290), (24, 200), (44, 110)], [(226, -200), (200, -110), (160, -20)], [(-220, 190), (-190, 100), (-130, 40)], [(214, 262), (206, 190), (200, 74)]):
        way(m, line, 8, "dirt", ease=60, blend=11)

    m.team(W, 38, (-286, -250), (1, 0.75), gap=(12.0, 11.0))
    m.team(E, 38, (330, 155), (-1, -0.25))
    m.route("Sanatorium road", RIDGE, draw=0.25)
    m.route("Village", STREET, draw=0.2)
    m.route("Ice", ICE, draw=-0.1)
    m.route("Woods", WOODS, draw=-0.2)

    set_(m, "snow-hotel", -128, -312, 5, 1.25)
    set_(m, "snow-chapel", -6, 92, 200)
    houses = ["snow-cottage-1", "snow-hotel", "snow-cottage-2", "snow-farm", "snow-cottage-2", "snow-barn"]
    street(m, STREET[2:9], houses, every=30, off=15, skip=20)
    street(m, RIDGE, ["snow-hotel", "snow-barn", "snow-cottage-1"], every=88, off=18, skip=110)
    for line in ([(140, -262), (128, -170), (106, -90)], [(30, -84), (10, -30), (14, 30)], [(160, -20), (140, 30), (120, 84)]):
        street(m, line, houses, every=36, off=15, skip=24)
    street(m, WOODS[3:], ["snow-barn", "snow-cottage-1"], every=150, off=20, skip=90)
    for x, z, yaw in ((-62, 118, 60), (104, 104, 20)):
        m.put("rowboat", x, z, yaw)
    cover(m, ICE, [("ice", 1.6), ("ice", 1.4), ("ice", 1.8)], every=26, off=11, skip=90)
    strew(m, rect(-160, -10, 150, 130), [("ice", 1.6), ("ice", 1.8)], 34, room=4.7)
    for lane in (RIDGE, STREET, WOODS):
        cover(m, lane, [("rock", 1.6), ("rock", 1.8), ("rock", 1.7)], every=36, off=12, sink=0.2, skip=60)
    m.settle()
    strew(m, rect(-300, -230, 280, -30), [("rock", 1.8), ("rock", 1.6)], 44)

    firs = ["spruce-1", "spruce-1", "spruce-2"]
    m.plant(firs, m.wood(rect(-440, 150, 300, 440), 16))
    m.plant(firs, m.wood(rect(-440, -440, 440, -300), 18))
    m.plant(firs, m.wood(rect(300, -260, 440, 60), 16))
    m.plant(firs, m.wood(rect(-250, -240, 280, -30), 40))
    m.plant(["bush-light", "bush-medium", "bush-dense"], m.wood(rect(-330, -290, 300, 300), 44))
    m.ambushes(26)
    m.objects = [o for o in m.objects if o["kind"] == "solid" or o["model"] == "rowboat" or m.ground(o["x"], o["z"]) != "rock"]
    dressed(m, "snow-")
    return m
