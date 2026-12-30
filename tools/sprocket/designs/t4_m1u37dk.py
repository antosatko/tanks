"""M1U37DK, after its blueprint sheet: 5.92 m long, 3.12 m wide, 2.03 m high."""

import numpy as np

import parts
from byhand import SHAPED, Design, frame, holed, on, plates, spoked, toothed, turn
from parts import CANVAS, DARK, GLASS, LAMP, RUST, STEEL, WOOD
from shapes import TAU, box, drum, join, lathe, move, panel, pipe, rod


def build():
    SHAPED.update({"m1-road": holed(6, 0.155, 0.60, hub=0.30), "m1-drive": toothed(6, 0.10, 0.56, squash=1.7), "m1-idle": holed(6, 0.17, 0.60, rubber=False, hub=0.32, squash=1.25, bolts=6),
                   "m1-roll": holed(0, 0.1, 0.5, bolts=0)})
    SHAPED["m1-roll"] = lambda w, x, s, o: [(drum(w.radius, x, x + w.width, "x", 12), (0.10, 0.10, 0.10), "rubber"), (lathe([(x, 0), (x + w.width, w.radius * 0.75), (x + w.width * 1.02, w.radius * 0.6), (x + w.width * 1.25, w.radius * 0.35), (x + w.width * 1.25, 0)], "x", 12), None, "paint")]
    d = Design("t4-m1u37dk", "M1U37DK", 4, 19250, {"cylinders": 9, "cylinderDisplacement": 3.19, "tech": 0.55, "targetMaxRPM": 2200})

    # Hull: a riveted box with sponsonless sides, a step before the driver and a low engine deck.
    skin = plates(60, 40, 35, 20, 15)
    side = [(2.30, 0.335), (2.80, 0.73), (2.80, 1.125), (2.05, 1.25), (-2.62, 1.25), (-2.62, 0.62), (-2.25, 0.335)]
    d.loft("hull", [[(x, y, z) for z, y in side] for x in (-1.06, 1.06)], skin)
    upper = [(2.12, 1.20), (2.02, 1.481), (-1.72, 1.481), (-1.72, 1.20)]
    d.loft("hull", [[(x, y, z) for z, y in upper] for x in (-1.08, 1.08)], skin)
    deck = [(-1.70, 1.20), (-1.70, 1.500), (-1.95, 1.525), (-2.62, 1.36), (-2.62, 1.20)]
    d.loft("hull", [[(x, y, z) for z, y in deck] for x in (-0.80, 0.80)], skin)

    # Turret: upright walls round a drop of an outline, bolted to a flat roof.
    z0 = 0.52
    outline = [(1.45, 0.17), (1.40, 0.42), (1.30, 0.56), (1.10, 0.70), (0.90, 0.76), (0.70, 0.775), (0.45, 0.755), (0.20, 0.71), (0.0, 0.62), (-0.14, 0.48), (-0.22, 0.32), (-0.27, 0.12)]
    ring = [(x, z) for z, x in outline] + [(-x, z) for z, x in outline[::-1]]
    wall = lambda y, k=1.0: [(x * k, y, z0 + (z - z0) * k) for x, z in ring]  # noqa: E731
    d.loft("turret-0", [wall(1.510), wall(1.925)], plates(65, 50, 45, 20))
    d.add("turret-0", move(join(drum(0.72, 0, 0.05, "y", 28)), frame((0, 1.475, z0))))
    lip = []
    for i in range(len(ring)):
        a, b = np.array(ring[i]), np.array(ring[(i + 1) % len(ring)])
        for t in np.arange(0, 1, 1 / max(1, round(np.linalg.norm(b - a) / 0.13))):
            lip.append(a + (b - a) * t)
    d.bolts("turret-0", *[(x * 0.955, 1.925, z0 + (z - z0) * 0.965) for x, z in lip], size=0.017, high=0.016)
    for a, b in zip(lip, lip[1:] + lip[:1]):
        n = np.array([(b - a)[1], -(b - a)[0]])
        n = -n if n @ (a - [0, z0]) < 0 else n
        d.bolts("turret-0", (*[a[0], 1.875], a[1]), size=0.017, high=0.016, out=(n[0], 0, n[1]))
    for x, z, a in ((0.35, 0.58, 160), (-0.42, 0.755, 170)):  # Two round hatches with grips and hinges.
        at = frame((x, 1.925, z), turn(y=a))
        d.add("turret-0", *[move(s, at) for s in (lathe([(0, 0), (0, 0.245), (0.022, 0.24), (0.022, 0)], "y", 20), pipe([(-0.08, 0.02, 0.17), (-0.08, 0.05, 0.17), (0.08, 0.05, 0.17), (0.08, 0.02, 0.17)], 0.008, 4),
                                                  box((-0.05, 0, -0.29), (0.05, 0.035, -0.20)))])
    # The sight's hood, a wedge that rises to the rear.
    d.add("turret-0", join(panel([(-0.115, 1.925, 1.36), (-0.115, 2.03, 0.73), (0.115, 2.03, 0.73), (0.115, 1.925, 1.36)], 0.012), panel([(0.115, 1.92, 1.36), (0.115, 2.03, 0.73), (0.115, 1.92, 0.73)], 0.01),
                           panel([(-0.115, 1.92, 0.73), (-0.115, 2.03, 0.73), (-0.115, 1.92, 1.36)], 0.01)))
    d.dark("turret-0", box((-0.10, 1.93, 0.735), (0.10, 2.012, 0.75)))
    d.turret((0, 1.49, z0), 1.30)

    # The gun: a short 75 mm in a rolling mantlet, its recoil cylinder in a trough below.
    pivot = np.array([0, 1.76, 1.50])
    arc = [(0.19 * np.cos(a), 0.19 * np.sin(a)) for a in np.radians(np.linspace(-62, 118, 9))]
    faces = [(y + pivot[1], z + pivot[2]) for z, y in arc] + [(pivot[1] + 0.10, pivot[2] - 0.08), (pivot[1] - 0.10, pivot[2] - 0.08)]
    d.loft("gun-0", [[(x, y, z) for y, z in faces] for x in (-0.168, 0.168)], 65, base=False)
    d.block("turret-0", (-0.19, 1.55, 1.36), (0.19, 1.915, 1.52), 60, base=True)
    d.gun(pivot, 0, 75, 350, [(0.10, 0.062), (0.30, 0.062), (0.34, 0.070), (1.02, 0.070), (1.08, 0.060), (1.30, 0.060), (1.32, 0.056), (1.54, 0.056)], (-9, 18))
    y, z = pivot[1], pivot[2]
    d.add("gun-0", box((-0.075, y - 0.155, z + 0.10), (0.075, y - 0.055, z + 1.30)), move(lathe([(0, 0), (0, 0.045), (0.07, 0.052), (0.12, 0.03), (0.12, 0)], "z", 10), frame((0, y - 0.10, z + 1.29))))
    for s in (-1, 1):
        d.bolts("gun-0", *[(s * 0.075, y - 0.075, z + k) for k in np.linspace(0.2, 1.24, 8)], size=0.011, high=0.008, out=(s, 0, 0))

    # The bow machine gun in a cast bulge before the driver's plate, on the right.
    d.add("hull", move(lathe([(-0.05, 0), (-0.05, 1.0), (0.45, 0.95), (0.85, 0.72), (1.0, 0.4), (1.0, 0)], "z", 14), frame((0.555, 1.375, 2.03)), (0.17, 0.085, 0.22)))
    d.small((0.555, 1.375, 2.20), -1, (0, 0, 0.36), (-8, 15), (-15, 15), 30)
    d.add("gun-1", move(join(lathe([(-0.03, 0), (0.0, 0.05), (0.05, 0.035), (0.05, 0)], "z", 9), rod((0, 0, 0), (0, 0, 0.36), 0.013, 6), rod((0, 0, 0.02), (0, 0, 0.22), 0.022, 7)), frame((0.555, 1.375, 2.20))), colour=DARK, material="metal")

    # The driver's visor on the left, side ports, hatches of roof and nose.
    slope = (0, 0.33, 0.94)
    d.model("hull", [(box((-0.18, 0, -0.075), (0.18, 0.03, 0.075)), None, "paint"), (box((-0.10, 0.028, -0.008), (0.10, 0.034, 0.008)), GLASS, "glass")], on((-0.57, 1.37, 2.065), slope, (0, 1, 0)))
    hinge = lambda at, wide=0.045: d.add("hull", *[move(s, at) for s in (box((-wide, 0, -0.07), (wide, 0.012, 0.07)), rod((-wide * 1.1, 0.014, 0), (wide * 1.1, 0.014, 0), 0.012, 6))])  # noqa: E731
    hinge(on((-0.36, 1.37, 2.07), slope, (1, 0, 0)))
    for s in (-1, 1):
        d.add("hull", box((s * 1.08 - 0.008, 1.31, 1.62), (s * 1.08 + 0.008, 1.41, 1.86)))
        hinge(on((s * 1.085, 1.42, 1.735), (s, 0, 0), (0, 1, 0)))
        d.add("hull", box((s * 0.565 - 0.27, 1.481, 1.64), (s * 0.565 + 0.27, 1.497, 1.94)), pipe([(s * 0.315, 1.495, 1.70), (s * 0.315, 1.525, 1.70), (s * 0.315, 1.525, 1.88), (s * 0.315, 1.495, 1.88)], 0.007, 4))
        d.add("hull", *[rod((s * 0.75, 1.503, k), (s * 0.99, 1.503, k), 0.022, 6) for k in (1.71, 1.89)])
    flat_ = on((0, 1.19, 2.43), (0, 0.985, 0.165))
    for low, high in ((0.01, 0.33), (-0.95, -0.12)):  # Doors over the gearbox, two leaves each.
        mid = (low + high) / 2
        d.add("hull", *[move(box((a + 0.004, 0, -0.26), (b - 0.004, 0.014, 0.26)), flat_) for a, b in ((low, mid), (mid, high))])
        d.add("hull", *[move(pipe([(mid + s * 0.035, 0.01, -0.09), (mid + s * 0.035, 0.04, -0.09), (mid + s * 0.035, 0.04, 0.09), (mid + s * 0.035, 0.01, 0.09)], 0.006, 4), flat_) for s in (-1, 1)])
        d.add("hull", *[move(box((e - 0.035, 0.012, k - 0.035), (e + 0.035, 0.026, k + 0.035)), flat_) for e in (low + 0.06, high - 0.06) for k in (-0.24, 0.24)])
    # The door in the lower bow, with grips and hinges.
    low = on((0, 0.545, 2.566), (0, -0.785, 0.62), (0, 1, 0.3))
    d.add("hull", *[move(s, low) for s in (box((-0.97, 0, -0.16), (0.97, 0.016, 0.16)), *[pipe([(x - 0.18, 0.01, 0.08), (x - 0.18, 0.05, 0.08), (x + 0.18, 0.05, 0.08), (x + 0.18, 0.01, 0.08)], 0.011, 5) for x in (-0.48, 0.48)],
                                            *[box((x - 0.07, 0.01, -0.21), (x + 0.07, 0.03, -0.12)) for x in (-0.85, -0.14, 0.14, 0.85)])])
    for y_ in (0.78, 1.08):
        d.bolts("hull", *[(x, y_, 2.80) for x in np.linspace(-1.0, 1.0, 13)], out=(0, 0, 1))
    d.bolts("hull", *[(x, 1.30, 2.086) for x in (-1.0, -0.86, -0.2, 0.02, 0.2, 0.86, 1.0)], *[(x, 1.45, 2.033) for x in (-1.0, -0.86, -0.2, 0.0, 0.2, 0.3, 0.86, 1.0)], out=slope)

    # Straight mudguards with a deep edge, curved at both ends.
    line = [(-2.94, 1.035), (-2.80, 1.17), (-2.62, 1.235), (2.62, 1.235), (2.80, 1.17), (2.94, 1.035)]
    for s in (-1, 1):
        a, b = sorted((s * 1.06, s * 1.555))
        d.add("hull", *[panel([(a, y0, z_0), (a, y1, z_1), (b, y1, z_1), (b, y0, z_0)], 0.010) for (z_0, y0), (z_1, y1) in zip(line, line[1:])])
        rim = [(s * 1.555, y_, z_) for z_, y_ in (line if s > 0 else line[::-1])]
        d.add("hull", panel(rim[::-1], 0.012))
        # Straps between the hull's side and the boxes.
        for z_ in (1.435, 0.512, -0.35, -1.244):
            d.add("hull", box((min(s * 1.08, s * 1.10), 1.24, z_ - 0.05), (max(s * 1.08, s * 1.10), 1.485, z_ + 0.05)), box((min(s * 1.08, s * 1.52), 1.236, z_ - 0.05), (max(s * 1.08, s * 1.52), 1.252, z_ + 0.05)))
            d.bolts("hull", (s * 1.10, 1.43, z_), (s * 1.10, 1.28, z_), out=(s, 0, 0))
        for z_ in (0.98, -0.785):  # Stowage bins.
            d.block("hull", (min(s * 1.11, s * 1.515), 1.24, z_ - 0.352), (max(s * 1.11, s * 1.515), 1.462, z_ + 0.352), 3)
            d.add("hull", box((min(s * 1.105, s * 1.525), 1.462, z_ - 0.365), (max(s * 1.105, s * 1.525), 1.485, z_ + 0.365)), pipe([(s * 1.47, 1.48, z_ - 0.18), (s * 1.47, 1.535, z_ - 0.18), (s * 1.47, 1.535, z_ + 0.18), (s * 1.47, 1.48, z_ + 0.18)], 0.010, 5))
        for z_ in (-1.665, -2.31):  # Drums of fuel in two straps each.
            d.add("hull", move(lathe([(-0.305, 0), (-0.305, 0.135), (-0.29, 0.150), (0.29, 0.150), (0.305, 0.135), (0.305, 0)], "z", 18), frame((s * 1.315, 1.415, z_))))
            for k in (-0.152, 0.152):
                d.add("hull", *[move(q, frame((s * 1.315, 1.415, z_ + k))) for q in (drum(0.156, -0.018, 0.018, "z", 18), box((-0.17, -0.175, -0.02), (0.17, -0.145, 0.02)), box((-0.018, 0.15, -0.022), (0.018, 0.185, 0.022)))])
        # The lamp in its hood on the front of the guard.
        x = s * 1.31
        d.add("hull", panel([(x - 0.105, 1.24, 2.60), (x - 0.105, 1.235, 2.60), (x - 0.105, 1.465, 2.33), (x - 0.105, 1.465, 2.26), (x - 0.105, 1.24, 2.26)][1:], 0.012), panel([(x + 0.105, 1.24, 2.26), (x + 0.105, 1.465, 2.26), (x + 0.105, 1.465, 2.33), (x + 0.105, 1.235, 2.60)], 0.012),
              box((x - 0.105, 1.452, 2.25), (x + 0.105, 1.466, 2.36)), box((x - 0.09, 1.24, 2.25), (x + 0.09, 1.36, 2.262)))
        d.model("hull", parts.headlight(0.082, 0.115), frame((x, 1.235, 2.37)))
        # Rivets along the sides.
        d.bolts("hull", *[(s * 1.08, 1.45, z_) for z_ in (1.93, 1.73, 1.33, 0.10, -0.15, -1.33, -1.5)], *[(s * 1.08, 1.29, z_) for z_ in (1.98, 1.78, 1.55, 0.3, -0.12, -1.45)], out=(s, 0, 0))
        d.bolts("hull", *[(s * 1.06, 0.78, z_) for z_ in (1.93, 1.70, 1.45, 0.83, 0.57, 0.32, -0.24, -0.63, -1.2, -1.44, -1.67)], *[(s * 1.06, 0.38, z_) for z_ in (2.15, 1.12, 0.03, -1.08, -2.2)], out=(s, 0, 0))
        d.bolts("hull", *[(s * 1.03, 1.481, z_) for z_ in np.linspace(1.95, -1.62, 19)])
        # Air cleaners behind, one drum over another, and the exhausts with flat mouths.
        for y_, r, z_1 in ((1.575, 0.112, -1.80), (1.345, 0.105, -2.35)):
            d.add("hull", move(lathe([(0, 0), (0, r * 0.93), (0.03, r), (-z_1 * 0 + (2.72 + z_1) - 0.03, r), (2.72 + z_1, r * 0.93), (2.72 + z_1, 0)], "z", 14), frame((s * 0.87, y_, -2.72))))
        d.add("hull", pipe([(s * 0.87, 1.575, -1.80), (s * 0.90, 1.57, -1.72), (s * 0.98, 1.47, -1.68)], 0.05, 7), box((s * 0.87 - 0.115, 1.34, -2.45), (s * 0.87 + 0.115, 1.58, -2.42)))
        d.add("hull", pipe([(s * 0.70, 1.50, -2.55), (s * 0.60, 1.49, -2.50), (s * 0.34, 1.50, -2.36)], 0.030, 7), colour=RUST, material="metal")
        d.add("hull", move(lathe([(-0.13, 0), (-0.13, 0.4), (0.10, 1.0), (0.10, 0.9), (0.0, 0.7), (0.0, 0)], "z", 10), frame((s * 0.27, 1.50, -2.33), turn(y=s * -62 + 180)), (0.075, 0.035, 1)), colour=RUST, material="metal")
        # Louvres of the engine deck.
        slant = on((s * 0.37, 1.445, -2.29), (0, 0.97, -0.24))
        d.model("hull", parts.slats(0.335, 0.215, -0.215, 0.035, 13), slant)
        d.add("hull", pipe([(s * 0.36 - 0.18, 1.48, -1.69), (s * 0.36 - 0.18, 1.55, -1.69), (s * 0.36 + 0.18, 1.55, -1.69), (s * 0.36 + 0.18, 1.48, -1.69)], 0.010, 5))
        # Fillers and the humps over the engine.
        d.add("hull", box((s * 0.86 - 0.08, 1.481, -0.84), (s * 0.86 + 0.08, 1.492, -0.68)), move(drum(0.055, 0, 0.028, "y", 12), frame((s * 0.86, 1.485, -0.76))), box((s * 0.86 - 0.008, 1.512, -0.80), (s * 0.86 + 0.008, 1.528, -0.72)))
        d.bolts("hull", *[(s * 0.86 + a, 1.49, -0.76 + b) for a in (-0.065, 0.065) for b in (-0.065, 0.065)], size=0.009, high=0.007)
        # Towing eyes.
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.72, 0.98, 2.80)), 0.7)
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.72, 0.60, -2.62), turn(y=180)), 0.7)
    d.add("hull", box((-0.70, 1.481, -1.70), (0.70, 1.494, -0.92)))
    for x in (-0.50, 0.0, 0.50):
        hinge(on((x, 1.494, -0.96), (0, 1, 0), (0, 0, 1)), 0.07)

    # Tools on the deck: a jack, a crane's hook, a spanner, a bar and bolt cutters.
    top = 1.486
    steel = dict(colour=DARK, material="metal")
    d.add("hull", rod((0.40, top + 0.05, -0.61), (0.05, top + 0.05, -0.61), 0.045, 9), box((0.08, top, -0.665), (0.12, top + 0.10, -0.555)), box((0.33, top, -0.665), (0.37, top + 0.10, -0.555)), **steel)
    d.add("hull", rod((0.36, top + 0.02, -0.69), (-0.26, top + 0.02, -0.69), 0.011, 6), **steel)
    d.add("hull", rod((0.05, top + 0.02, -0.54), (-0.24, top + 0.02, -0.59), 0.016, 6), *[box((x - 0.045, top, z_ - 0.04), (x + 0.045, top + 0.03, z_ + 0.04), 0.8) for x, z_ in ((0.07, -0.535), (-0.26, -0.595))], **steel)
    ring_ = [(0.33 + 0.075 * np.cos(a), top + 0.035, -0.815 + 0.06 * np.sin(a)) for a in np.linspace(-0.4, 4.2, 8)]
    d.add("hull", pipe(ring_, 0.022, 6), pipe([(x - 0.13, y_, z_) for x, y_, z_ in ring_[::-1]], 0.020, 6), **steel)
    d.add("hull", *[pipe([(-0.02, top + 0.02, -0.80 + s * 0.02), (-0.12, top + 0.02, -0.80 + s * 0.015), (-0.53, top + 0.02, -0.80 + s * 0.065)], 0.013, 5) for s in (-1, 1)], box((-0.02, top, -0.835), (0.07, top + 0.03, -0.765), 0.7), **steel)
    # The rear: a crossed towing cable, spare bolts and lamps.
    turns = np.linspace(0, TAU, 25)
    d.add("hull", pipe([(0.52 * np.sin(a), 1.02 + 0.075 * np.sin(2 * a) + 0.05 * np.cos(2 * a), -2.645) for a in turns], 0.014, 5), pipe([(0.56 * np.cos(a), 1.01 + 0.09 * np.sin(a) - 0.03 * np.sin(a) ** 2, -2.66) for a in turns], 0.012, 5), colour=STEEL, material="metal")
    d.add("hull", *[box((s * 0.5 - 0.03, 0.99, -2.68), (s * 0.5 + 0.03, 1.07, -2.62)) for s in (-1, 1)])
    for y_ in (0.74, 0.82, 1.12, 1.20):
        d.bolts("hull", *[(x, y_, -2.62) for x in np.linspace(-1.0, 1.0, 11)], out=(0, 0, -1))
    d.model("hull", parts.tail_light(), frame((0.98, 1.14, -2.62), turn(y=180)))
    d.model("hull", parts.tail_light(), frame((-0.98, 1.14, -2.62), turn(y=180)))

    # Four bogies a side, two wheels each on upright volute springs.
    middle = [(739 - x) / 193.75 for x in (415, 630, 839, 1058)]
    for z_ in middle:
        for s in (-1, 1):
            x = lambda a: s * a  # noqa: E731, B023
            b = lambda x0, x1, y0, y1, z0_, z1_, t=1.0: box((min(x(x0), x(x1)), y0, z_ + z0_), (max(x(x0), x(x1)), y1, z_ + z1_), t)  # noqa: E731, B023
            d.add("hull", b(1.055, 1.075, 0.34, 0.725, -0.275, 0.275), b(1.075, 1.13, 0.68, 0.73, -0.275, 0.275), *[b(1.075, 1.12, 0.36, 0.70, k - 0.025, k + 0.025) for k in (-0.25, 0.25)])
            d.bolts("hull", *[(x(1.13), 0.705, z_ + k) for k in (-0.24, 0.0, 0.24)], *[(x(1.12), y_, z_ + k) for y_ in (0.62, 0.45) for k in (-0.25, 0.25)], out=(s, 0, 0))
            # The spring's case with its ribs and the arms down to the wheels.
            case = [(-0.15, 0.605), (0.15, 0.605), (0.15, 0.50), (0.085, 0.34), (0.085, 0.27), (-0.085, 0.27), (-0.085, 0.34), (-0.15, 0.50)]
            d.loft("hull", [[(x(a), y_, z_ + k) for k, y_ in case] for a in (1.11, 1.43)], 15, base=False)
            d.add("hull", *[b(1.43, 1.455, 0.38, 0.60, k - 0.022, k + 0.022) for k in (-0.055, 0.0, 0.055)])
            d.bolts("hull", (x(1.43), 0.31, z_ - 0.035), (x(1.43), 0.31, z_ + 0.035), out=(s, 0, 0))
            for w in (-1, 1):
                arm = [(z_ + w * 0.04, 0.42), (z_ + w * 0.10, 0.42), (z_ + w * 0.31, 0.29), (z_ + w * 0.31, 0.235), (z_ + w * 0.25, 0.235), (z_ + w * 0.04, 0.33)]
                for a in (1.145, 1.435):
                    face = [(x(a), y_, k) for k, y_ in arm]
                    n = np.cross(np.subtract(face[1], face[0]), np.subtract(face[2], face[0]))[0]
                    d.add("hull", panel(face if n * s > 0 else face[::-1], 0.022))
    drive, idle = ("m1-drive", 0.850, 2.508, 0.315, [(0.06, 0.28)]), ("m1-idle", 0.850, -2.462, 0.300, [(0.07, 0.26)])
    d.running(1.06, 1.11, 0.40, 0.075, 0.15, [drive, idle, *[("m1-road", 0.247, z_ + w * 0.276, 0.170, [(0.10, 0.20)]) for z_ in middle for w in (-1, 1)],
                                              *[("m1-roll", 1.005, (739 - k) / 193.75, 0.095, [(0.12, 0.16)], True) for k in (411, 751, 1091)]], slack=0.05)

    d.inside("engine", (-0.55, 0.45, -2.35), (0.55, 1.40, -1.45), cylinders=9, cylinderDisplacement=3.19, engineLayout="radial")
    d.inside("ammo", (0.45, 0.45, 0.6), (0.95, 0.95, 1.5))
    d.inside("ammo", (-0.95, 1.15, -0.6), (-0.6, 1.42, 0.1))
    d.inside("fuel", (0.55, 0.45, -1.35), (0.95, 1.0, -0.7))
    d.optic("hull", frame((-0.57, 1.37, 2.06)))
    d.optic("turret-0", frame((0, 1.97, 0.75)))
    return d
