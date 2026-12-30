"""Semovente 105/40: the Italian casemate on the running gear of the P40, "Usque ad finem"
on its barrel, after a picture of two of them from ahead and behind."""

import numpy as np

import parts
from byhand import SHAPED, Design, dished, few, frame, mesh, on, plates, spoked, toothed, turn
from parts import DARK, GLASS, HOLE, LINK, STEEL
from shapes import TAU, box, drum, join, lathe, move, panel, pipe, rod

PIPE, WORN = (0.20, 0.17, 0.155), (0.23, 0.205, 0.19)


def chain(count):
    """Links hung end to end along Z, with a horn on each, seen from above on X and Z."""
    out = []
    for k in range(count):
        z = (k - (count - 1) / 2) * 0.112
        out += [box((-0.085, 0, z - 0.046), (0.085, 0.030, z + 0.046)), box((-0.026, 0.028, z - 0.035), (0.026, 0.085, z + 0.035), 0.4), *[box((s * 0.066 - 0.022, 0.0, z + 0.03), (s * 0.066 + 0.022, 0.045, z + 0.075)) for s in (-1, 1)]]
    return join(*out)


def build():
    SHAPED.update({"s-road": few(dished(True, 0, 0.30, ((0.84, 0.75), (0.70, 0.45), (0.45, 0.6))), 14), "s-idle": spoked(6, True, 0.09), "s-drive": toothed(8, 0.055, 0.60),
                   "s-roll": few(dished(True, 0, 0.3, ((0.84, 0.85), (0.7, 0.6), (0.4, 0.6))), 10)})
    d = Design("t7-semovente-105-40", "Semovente 105/40", 7, 27800, {"cylinders": 12, "cylinderDisplacement": 2.35, "tech": 0.75, "targetMaxRPM": 2300})

    # The hull: a long straight glacis, a rounded chin, an engine deck that falls to the tail.
    skin = plates(100, 60, 45, 25, 15)
    lower = [(1.62, 1.66), (2.72, 1.10), (2.84, 0.96), (2.80, 0.82), (2.30, 0.46), (-2.10, 0.46), (-2.78, 0.92), (-2.70, 1.28), (-1.20, 1.52), (0.0, 1.66)]
    d.loft("hull", [[(x, y, z) for z, y in lower] for x in (-0.92, 0.92)], skin)
    # The casemate: six walls that lean in, with cheeks cut across the corners.
    foot = [(0.60, 1.30), (1.24, 0.72), (1.24, -1.25)]
    roof = [(0.52, 1.02), (0.97, 0.52), (0.97, -0.92)]
    around = lambda half, y: [(x, y, z) for x, z in half] + [(-x, y, z) for x, z in half[::-1]]  # noqa: E731
    d.loft("hull", [around(foot, 1.42), around(roof, 2.42)], plates(110, 60, 40, 25))
    # Wedges between the cheeks and the guards, up to the driver's roof.
    for s in (-1, 1):
        low = [(0.70, 1.28, 2.25), (1.20, 1.28, 1.95), (1.24, 1.28, 0.35), (0.40, 1.28, 0.35)]
        high = [(0.66, 1.69, 1.52), (0.98, 1.69, 1.40), (1.15, 1.69, 0.40), (0.40, 1.69, 0.40)]
        d.loft("hull", [[(s * x, y, z) for x, y, z in r] for r in (low, high)], skin)
    d.ribs("hull", [(-2.62, [(0.55, 1.20), (0.52, 1.36), (0.40, 1.38)]), (-2.25, [(0.80, 1.25), (0.78, 1.46), (0.52, 1.60)]), (-1.62, [(0.86, 1.30), (0.84, 1.56), (0.56, 1.72)]), (-1.10, [(0.86, 1.40), (0.84, 1.60), (0.58, 1.76)])], skin)

    # The glacis: a visor, a door, links, bolts, a number, shackles and an eye.
    face = np.array([0, 1.10, 0.56])
    face /= np.linalg.norm(face)
    spot = lambda x, z: d.seat("hull", (x, 5, z), (0, -1, 0))  # noqa: E731
    d.add("hull", *[move(q, spot(-0.46, 1.86)) for q in (box((-0.19, -0.01, -0.11), (0.19, 0.075, 0.07), 0.94), box((-0.21, 0.06, 0.05), (0.21, 0.09, 0.09)))])
    d.dark("hull", move(box((-0.13, 0.03, 0.068), (0.13, 0.055, 0.075)), spot(-0.46, 1.86)))
    d.add("hull", *[move(q, spot(0.10, 1.75)) for q in (box((-0.14, -0.01, -0.06), (0.14, 0.05, 0.06), 0.92),)], move(box((-0.22, 0, -0.19), (0.22, 0.014, 0.19)), spot(-0.42, 2.20)), move(drum(0.035, 0.01, 0.028, "y", 10), spot(-0.38, 2.24)))
    d.dark("hull", move(box((-0.10, 0.015, 0.055), (0.10, 0.035, 0.063)), spot(0.10, 1.75)))
    for x in (0.34, 0.52):
        d.add("hull", move(chain(3), spot(x, 2.05)), colour=WORN, material="metal")
    for x, z in ((-0.42, 1.98), (-0.10, 2.32), (-0.04, 2.40), (-0.14, 2.42), (0.55, 2.42), (0.62, 2.36), (0.50, 2.36), (0.70, 2.52), (-0.70, 2.52), (-0.1, 2.02), (-0.02, 2.05)):
        d.bolts("hull", d.hit("hull", (x, 5, z), (0, -1, 0))[0], size=0.016, out=face)
    d.add("hull", *[move(q, spot(-0.60, 1.55)) for q in (lathe([(0, 0), (0, 0.075), (0.03, 0.07), (0.05, 0.045), (0.05, 0)], "y", 10), box((-0.02, 0.04, -0.05), (0.02, 0.075, 0.05)))])
    d.paste("hull", "targa", d.hit("hull", (0.42, 5, 2.62), (0, -1, 0))[0] + face * 0.005, (0.42, 0.42), face)
    for x in (-0.76, 0.76):
        d.model("hull", parts.tow_loop(0.07), frame((x, 1.02, 2.80)), 1.15)
    d.model("hull", parts.tow_loop(0.06), frame((0.0, 0.98, 2.83)), 1.35)

    # Guards: a deck and a skirt that leans out, a long rib pressed in each length.
    line = [(-3.05, 1.17), (-2.80, 1.34), (2.45, 1.34), (2.86, 1.20)]
    for (z0, y0), (z1, y1) in zip(line, line[1:]):
        d.add("hull", panel([(0.90, y0, z0), (0.90, y1, z1), (1.44, y1, z1), (1.44, y0, z0)], 0.014), both=True)
    lean = lambda y: 1.44 + (1.34 - y) * 0.16  # noqa: E731
    skirt = [(-3.05, 1.17, 1.16), (-2.78, 1.34, 1.03), (2.45, 1.34, 1.00), (2.72, 1.25, 0.98), (2.86, 1.20, 1.10)]
    for (z0, a0, b0), (z1, a1, b1) in zip(skirt, skirt[1:]):
        d.add("hull", panel([(lean(b0), b0, z0), (lean(a0), a0, z0), (lean(a1), a1, z1), (lean(b1), b1, z1)], 0.014), both=True)
    seams = np.linspace(-2.75, 2.45, 7)
    for a, b in zip(seams, seams[1:]):
        d.add("hull", rod((lean(1.17), 1.17, a + 0.13), (lean(1.17), 1.17, b - 0.13), 0.014, 5), box((lean(1.17) - 0.012, 1.02, b - 0.006), (lean(1.17) + 0.010, 1.335, b + 0.006)), both=True)
        d.bolts("hull", *[(lean(1.31), 1.31, a + (b - a) * k) for k in (0.1, 0.5, 0.9)], size=0.012, out=(1, 0.1, 0), both=True)
    for s in (-1, 1):  # The fins that keep mud off, and what the guards carry.
        d.add("hull", panel([(s * 0.94, 1.32, 2.52), (s * 0.94, 1.52, 2.10), (s * 0.94, 1.32, 1.90)][::s], 0.014), box((min(s * 0.94, s * 1.44), 1.335, 2.05), (max(s * 0.94, s * 1.44), 1.36, 2.09)))
        x0, x1 = sorted((s * 1.08, s * 1.42))
        d.block("hull", (x0, 1.34, -0.12), (x1, 1.64, 0.92), 4, taper=(0.0, 0.10, 0, 0.10) if s > 0 else (0.10, 0.0, 0, 0.10))
        d.add("hull", box((s * 1.36 - 0.008, 1.56, 0.30), (s * 1.36 + 0.03, 1.585, 0.52)))
        # A filter with its bent pipe, a filler and three plugs.
        x0, x1 = sorted((s * 1.02, s * 1.40))
        d.block("hull", (x0, 1.34, -1.72), (x1, 1.60, -1.34), 4)
        d.add("hull", move(box((-0.20, 0, -0.20), (0.20, 0.06, 0.20), 0.2), frame((s * 1.21, 1.60, -1.53))), pipe([(s * 1.21, 1.62, -1.53), (s * 1.21, 1.80, -1.53), (s * 1.18, 1.84, -1.47), (s * 1.12, 1.84, -1.30)], 0.034, 7))
        d.add("hull", *[move(drum(0.043, k - 0.007, k + 0.007, "z", 8), frame((s * 1.15, 1.84, -1.40))) for k in (-0.04, 0.0, 0.04)], *[rod((s * 1.40, 1.44, z), (s * 1.445, 1.44, z), 0.036, 8) for z in (-1.66, -1.56, -1.46)])
        d.add("hull", move(lathe([(0, 0), (0, 0.10), (0.03, 0.10), (0.03, 0.06), (0.16, 0.06), (0.16, 0.08), (0.19, 0.08), (0.20, 0)], "y", 12), frame((s * 1.22, 1.34, -1.92))))
        # The silencer and the box of fuel at the corner.
        can = [(-0.38, 0), (-0.38, 0.095), (-0.36, 0.105), (0.30, 0.105), (0.32, 0.095), (0.32, 0)]
        d.add("hull", move(lathe(can, "z", 12), frame((s * 0.95, 1.56, -2.18), turn(x=4))), pipe([(s * 0.95, 1.55, -2.42), (s * 1.02, 1.53, -2.50), (s * 1.06, 1.53, -2.62)], 0.045, 7), colour=PIPE, material="metal")
        d.add("hull", *[move(drum(0.110, k - 0.015, k + 0.015, "z", 12), frame((s * 0.95, 1.56, -2.18), turn(x=4))) for k in (-0.2, 0.15)])
        x0, x1 = sorted((s * 1.04, s * 1.43))
        d.block("hull", (x0, 1.32, -2.92), (x1, 1.62, -2.48), 4)
        d.add("hull", box((x0 - 0.01, 1.62, -2.93), (x1 + 0.01, 1.635, -2.47)), move(drum(0.045, 0, 0.04, "y", 9), frame((s * 1.23, 1.635, -2.70))))
        # Lamps on stalks before the cheeks.
        d.model("hull", parts.headlight(0.115, 0.13), frame((s * 1.0, 1.72, 1.10), turn(y=s * 8)))
        d.paste("hull", "regno", d.hit("hull", (s * 4, 1.50, 1.02), (-s, 0, 0))[0] + d.hit("hull", (s * 4, 1.50, 1.02), (-s, 0, 0))[1] * 0.004, (0.27, 0.27), d.hit("hull", (s * 4, 1.50, 1.02), (-s, 0, 0))[1])
        at, n = d.hit("hull", (s * 4, 2.06, 0.36), (-s, 0, 0))
        d.paste("hull", "platoon", at + n * 0.004, (0.20, 0.22), n)
        # Links hung on the walls in four strands, on two pins; a shovel below.
        for k in range(4):
            seat = d.seat("hull", (s * 4, 2.09, -0.10 - 0.19 * k), (-s, 0, 0), (0, 1, 0))
            seat[:3, 3] += seat[:3, 2] * (0.03 if k % 2 else -0.02)
            d.add("hull", move(chain(5), seat), colour=WORN, material="metal")
        for y, z in ((2.27, 0.10), (1.88, 0.06), (1.90, -0.84), (2.25, -0.86), (2.33, 0.40), (1.65, -0.35), (1.65, -1.0)):
            at, n = d.hit("hull", (s * 4, y, z), (-s, 0, 0))
            d.bolts("hull", at, size=0.026, high=0.035, out=n)
        a, b = d.hit("hull", (s * 4, 1.70, -0.10), (-s, 0, 0))[0] + [s * 0.05, 0, 0], d.hit("hull", (s * 4, 1.70, -1.05), (-s, 0, 0))[0] + [s * 0.05, 0, 0]
        d.add("hull", rod(a, b, 0.017, 6), rod(b, b + [0, 0, -0.03], 0.032, 6))
        d.add("hull", move(box((-0.10, -0.012, 0), (0.10, 0.012, 0.23), 1.0), on(a - [0, 0, 0.02], (s, 0.22, 0))), colour=STEEL, material="metal")
    d.add("hull", rod((-1.14, 1.375, 1.72), (-1.10, 1.375, 2.38), 0.017, 6), rod((-1.21, 1.375, 1.72), (-1.17, 1.375, 2.38), 0.015, 6), colour=(0.30, 0.28, 0.17))  # An axe and a pick on the left guard.
    d.add("hull", box((-1.27, 1.36, 2.32), (-1.09, 1.41, 2.42), 0.8), box((-1.25, 1.36, 1.68), (-1.10, 1.40, 1.75)), colour=STEEL, material="metal")

    # The gun: its ball in a thick ring, the barrel with a band, sooty at the mouth.
    pivot = np.array([0.0, 2.02, 1.12])
    ring = lathe([(-0.10, 0.25), (0.06, 0.31), (0.16, 0.29), (0.20, 0.24), (0.16, 0.19), (-0.02, 0.18)], "z", 20, 60)
    d.add("hull", move(ring, frame(pivot, turn(x=-14))), move(box((-0.38, -0.36, -0.04), (0.38, 0.33, 0.045)), frame(pivot, turn(x=-15.5))))
    d.solid("gun-0", *mesh(move(lathe([(-0.18, 0), (-0.18, 0.12), (-0.08, 0.20), (0.04, 0.215), (0.13, 0.18), (0.18, 0.12), (0.18, 0)], "z", 16), frame(pivot))), 110, base=False, smooth=50)
    d.gun(pivot, -1, 105, 550, [(0.05, 0.128), (1.10, 0.122), (1.12, 0.152), (1.26, 0.152), (1.28, 0.116), (3.55, 0.108)], (-7, 18), (-11, 11))
    d.add("gun-0", move(lathe([(0, 0.108), (0.01, 0.1095), (0.22, 0.1092), (0.225, 0.107)], "z", 16), frame(pivot + [0, 0, 3.325])), colour=(0.055, 0.055, 0.05))
    for s in (-1, 1):  # "To the very end", on either side of the barrel.
        for name, z in (("usque", 2.52),):
            lay_round(d, name, pivot + [0, 0, z], 0.114, 0.82, s)
    for x, y in ((0.40, 2.30), (0.50, 1.95), (0.54, 1.62), (-0.40, 2.30), (-0.50, 1.95), (-0.54, 1.62)):
        at, n = d.hit("hull", (x, y, 5), (0, 0, -1))
        d.bolts("hull", at, size=0.030, high=0.035, out=n)

    # The roof: bolts, two doors, periscopes, a sight's lid that stands open, the commander's ring.
    top = 2.42
    for x, z in [(s * 0.90, z) for s in (-1, 1) for z in (0.42, 0.0, -0.45, -0.85)] + [(0.45, 0.95), (-0.45, 0.95), (0.3, -0.86), (-0.1, -0.86), (0.7, 0.72), (-0.7, 0.72)]:
        d.bolts("hull", (x, top, z), size=0.030, high=0.022)
    for x, z in ((0.45, 0.06), (-0.48, 0.32)):
        d.add("hull", box((x - 0.24, top, z - 0.19), (x + 0.24, top + 0.016, z + 0.19)), *[box((x - 0.20 + 0.10 * k, top + 0.01, z - 0.235), (x - 0.15 + 0.10 * k, top + 0.045, z - 0.17)) for k in range(5)], pipe([(x + 0.12, top + 0.01, z + 0.12), (x + 0.12, top + 0.04, z + 0.12), (x + 0.20, top + 0.04, z + 0.12), (x + 0.20, top + 0.01, z + 0.12)], 0.007, 4))
    for x, z in ((0.10, 0.45), (-0.62, 0.66), (0.72, 0.38)):
        d.add("hull", move(lathe([(0, 0), (0, 0.085), (0.02, 0.085), (0.03, 0.06), (0.06, 0.06), (0.065, 0)], "y", 12), frame((x, top, z))), box((x - 0.055, top + 0.06, z - 0.05), (x + 0.055, top + 0.10, z + 0.055)))
        d.model("hull", [(box((x - 0.04, top + 0.068, z + 0.05), (x + 0.04, top + 0.092, z + 0.059)), GLASS, "glass")], np.eye(4))
    d.add("hull", move(drum(0.16, 0, 0.02, "y", 14), frame((0.45, top, 0.72))))
    d.dark("hull", move(drum(0.125, 0.02, 0.023, "y", 14), frame((0.45, top, 0.72))))
    d.add("hull", box((0.40, top, 0.68), (0.50, top + 0.15, 0.78)), move(drum(0.05, -0.05, 0.05, "x", 10), frame((0.45, top + 0.15, 0.73))), *[move(drum(0.115, -0.008, 0.008, "z", 14), frame((x, top + 0.13, 0.58))) for x in (0.38, 0.52)])
    cup = frame((-0.46, top, -0.42))
    d.add("hull", *[move(q, cup) for q in (lathe([(0, 0), (0, 0.38), (0.03, 0.38), (0.05, 0.33), (0.11, 0.33), (0.12, 0.29), (0.12, 0)], "y", 22), box((-0.12, 0.12, -0.27), (0.12, 0.15, 0.27)))])
    d.bolts("hull", *[(-0.46 + 0.355 * np.cos(a), top + 0.03, -0.42 + 0.355 * np.sin(a)) for a in np.arange(14) / 14 * TAU], size=0.013)
    d.add("hull", move(pipe([(0.33 * np.cos(a), 0.20, 0.33 * np.sin(a)) for a in np.linspace(0.3, TAU - 0.3, 17)], 0.016, 5), cup), *[move(rod((0.33 * np.cos(a), 0.10, 0.33 * np.sin(a)), (0.33 * np.cos(a), 0.20, 0.33 * np.sin(a)), 0.013, 5), cup) for a in np.linspace(0.3, TAU - 0.3, 6)])
    mount = np.array([-0.40, top + 0.45, -0.02])
    d.small(mount, -1, (0, 0.0, 0.62), (-10, 60), (-180, 180), 60)
    d.add("gun-1", *[move(q, frame(mount)) for q in (box((-0.035, -0.05, -0.26), (0.035, 0.06, 0.06)), box((-0.03, -0.15, -0.24), (0.03, -0.04, -0.18)), box((-0.016, 0.05, -0.12), (0.016, 0.26, -0.03)), rod((0, 0, 0.05), (0, 0, 0.62), 0.017, 7), rod((0, -0.035, 0.05), (0, -0.035, 0.46), 0.014, 6))], colour=DARK, material="metal")
    d.add("hull", pipe([(-0.43, top + 0.12, -0.10), (-0.43, top + 0.18, 0.02), (-0.41, top + 0.30, 0.02), (-0.40, top + 0.41, -0.02)], 0.013, 5), pipe([(-0.36, top + 0.12, -0.10), (-0.36, top + 0.18, 0.02), (-0.39, top + 0.30, 0.02), (-0.40, top + 0.41, -0.02)], 0.013, 5))

    # The rear wall: a ball with two machine guns, slits and spare wheels under straps.
    back = lambda x, y: d.hit("hull", (x, y, -6), (0, 0, 1))  # noqa: E731
    at, n = back(0.0, 2.10)
    d.add("hull", move(lathe([(-0.02, 0), (-0.02, 0.125), (0.02, 0.12), (0.07, 0.08), (0.09, 0)], "z", 14), frame(at, (np.cross((0, 1, 0), n), np.cross(n, np.cross((0, 1, 0), n)), n))))
    d.add("hull", *[rod(at + [x, 0.0, -0.05], at + [x, 0.0, -0.34], 0.019, 7) for x in (-0.03, 0.03)], colour=DARK, material="metal")
    for s in (-1, 1):
        at, n = back(s * 0.34, 2.17)
        d.add("hull", box(at - [0.11, 0.05, 0.05], at + [0.11, 0.05, 0.03]))
        d.dark("hull", box(at - [0.075, 0.012, 0.056], at + [0.075, 0.012, -0.04]))
        at, n = back(s * 0.66, 2.02)
        wheel = frame(at + n * 0.02, (np.cross((0, 1, 0), n), np.cross(n, np.cross((0, 1, 0), n)), n))
        d.add("hull", move(lathe([(0, 0), (0, 0.19), (0.17, 0.19), (0.17, 0.155)], "z", 16), wheel), colour=(0.10, 0.10, 0.10), material="rubber")
        d.add("hull", move(lathe([(0.10, 0.158), (0.17, 0.155), (0.15, 0.13), (0.11, 0.09), (0.16, 0.055), (0.18, 0.05), (0.18, 0)], "z", 14), wheel), move(box((-0.016, -0.20, 0.0), (0.016, 0.20, 0.19)), wheel))
    # The engine deck: a grille in the middle, doors beside it, plates on the tail.
    seat = d.seat("hull", (0, 5, -1.70), (0, -1, 0))
    d.model("hull", parts.slats(0.46, 0.40, -0.40, 0.045, 12), seat)
    for s in (-1, 1):
        for z in (-1.45, -2.0):
            seat = d.seat("hull", (s * 0.68, 5, z), (0, -1, 0))
            d.add("hull", move(box((-0.10, 0, -0.22), (0.10, 0.012, 0.22)), seat), *[move(drum(0.012, 0.01, 0.024, "y", 5), seat @ frame((x, 0, k))) for x in (-0.08, 0.08) for k in (-0.19, 0.19)])
        x0, x1 = sorted((s * 0.30, s * 0.78))
        d.block("hull", (x0, 1.10, -2.93), (x1, 1.30, -2.66), 5, taper=(0, 0, 0.05, 0))
        d.model("hull", parts.tow_loop(0.07), on((s * 0.70, 0.88, -2.76), (0, 1, 0.0)) @ frame((0, 0, 0), turn(y=180)), 1.3)
    d.paste("hull", "targa", (0.54, 1.20, -2.92), (0.40, 0.40), (0, 0.2, -1))
    d.bolts("hull", *[(x, 0.98, -2.775) for x in np.linspace(-0.85, 0.85, 14)], *[(x, 0.72, -2.49) for x in np.linspace(-0.85, 0.85, 10)], out=(0, -0.3, -1))

    # Two leaf-sprung bogies a side: a rocker with an arm of two wheels at either end.
    wheels = []
    for mid in (1.02, -1.02):
        for s in (-1, 1):
            a = lambda x0, x1, y0, y1, z0, z1, t=1.0: box((min(s * x0, s * x1), y0, mid + z0), (max(s * x0, s * x1), y1, mid + z1), t)  # noqa: E731, B023
            d.add("hull", a(0.92, 1.12, 0.62, 0.98, -0.20, 0.20, 0.9), a(0.92, 1.0, 0.50, 1.10, -0.34, 0.34), *[a(1.0, 1.16, 0.80 + 0.03 * k, 0.822 + 0.03 * k, -0.62 + 0.09 * k, 0.62 - 0.09 * k) for k in range(5)])
            hump = [(-0.62, 0.40), (-0.55, 0.52), (-0.30, 0.60), (-0.16, 0.70), (0.16, 0.70), (0.30, 0.60), (0.55, 0.52), (0.62, 0.40), (0.42, 0.38), (0.16, 0.50), (-0.16, 0.50), (-0.42, 0.38)]
            strip(d, [(z + mid, y) for z, y in hump], s, 1.36, 1.43)
            d.add("hull", *[move(drum(0.075, 0, 0.035, "x", 12), frame((s * 1.43, 0.60, mid + k)), (s, 1, 1)) for k in (-0.10, 0.10)], rod((s * 1.0, 0.60, mid), (s * 1.40, 0.60, mid), 0.07, 9))
            for way in (-1, 1):
                z = mid + way * 0.50
                arm = [(z - 0.30, 0.285), (z - 0.27, 0.355), (z, 0.475), (z + 0.27, 0.355), (z + 0.30, 0.285), (z + 0.25, 0.225), (z - 0.25, 0.225)]
                strip(d, arm, s, 1.40, 1.445)
                d.add("hull", *[move(drum(0.030, 0, 0.025, "x", 8), frame((s * 1.445, y, z + k)), (s, 1, 1)) for y, k in ((0.285, -0.25), (0.285, 0.25), (0.41, 0.0))])
        wheels += [("s-road", 0.285, mid + way * 0.50 + k, 0.205, [(0.03, 0.11), (0.24, 0.11)]) for way in (-1, 1) for k in (-0.25, 0.25)]
    d.running(0.92, 0.99, 0.42, 0.08, 0.125, [*wheels, ("s-drive", 0.74, 2.42, 0.345, [(0.05, 0.32)]), ("s-idle", 0.80, -2.44, 0.35, [(0.12, 0.20)]), *[("s-roll", 0.96, z, 0.11, [(0.12, 0.18)], True) for z in (1.4, 0.0, -1.4)]], slack=0.05)
    d.inside("engine", (-0.5, 0.60, -2.4), (0.5, 1.35, -1.35), cylinders=12, cylinderDisplacement=2.35)
    d.inside("ammo", (0.45, 1.3, -1.0), (0.90, 1.9, -0.3))
    d.inside("ammo", (-0.90, 0.7, -0.9), (-0.45, 1.25, 0.0))
    d.inside("fuel", (0.55, 0.60, -1.2), (0.88, 1.2, -0.5))
    d.optic("hull", frame((0.45, 2.50, 0.72)))
    d.optic("hull", frame((-0.46, 1.62, 1.86)))
    return d


def strip(d, outline, s, x0, x1):
    """A plate cut out along an outline (z, y), standing along the side."""
    tris = []
    from scipy.spatial import Delaunay
    points = np.array(outline)
    inside = lambda p: sum((a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(points, np.roll(points, -1, 0))) % 2  # noqa: E731
    for t in Delaunay(points).simplices:
        if inside(points[t].mean(axis=0)):
            for x, way in ((x1, 1), (x0, -1)):
                tri = np.array([(s * x, points[i][1], points[i][0]) for i in t])
                n = np.cross(tri[1] - tri[0], tri[2] - tri[0])[0]
                tris.append(tri if n * way * s > 0 else tri[::-1])
    middle = points.mean(axis=0)
    for a, b in zip(points, np.roll(points, -1, 0)):
        quad = [np.array((s * x, p[1], p[0])) for x, p in ((x0, a), (x1, a), (x1, b), (x0, b))]
        n = np.cross(quad[1] - quad[0], quad[2] - quad[0])
        away = np.array([0, *((a + b) / 2 - middle)[::-1]])
        quad = quad if n @ away > 0 else quad[::-1]
        tris += [np.array([quad[0], quad[1], quad[2]]), np.array([quad[0], quad[2], quad[3]])]
    from shapes import flat
    d.add("hull", flat(np.array(tris)))


def lay_round(d, name, middle, radius, long, s):
    """Letters bent round a barrel that lies along Z, on the side `s`."""
    import skin
    from shapes import flat
    tris = []
    for colour, pieces in skin.MARKINGS[name]:
        q = np.array(pieces, float) * long / 2
        turned = q[..., 1] / radius + 0.15
        points = np.stack([s * radius * np.cos(turned), radius * np.sin(turned), s * q[..., 0]], axis=-1) + middle
        for c in points:
            for pick in ((0, 1, 2), (0, 2, 3)):
                t = c[list(pick)]
                n = np.cross(t[1] - t[0], t[2] - t[0])
                tris.append(t if n[0] * s > 0 else t[::-1])
    d.add("gun-0", flat(np.array(tris)), colour=(0.80, 0.80, 0.76))
