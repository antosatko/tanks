"""Hetman: the sand-coloured Polish heavy with "Własność Polski" on its turret, after one
picture from its side. What the picture hides follows the tanks it takes after."""

import numpy as np
from scipy.interpolate import PchipInterpolator

import parts
from byhand import SHAPED, Design, dished, few, frame, holed, mesh, on, plates, spoked, toothed, turn
from parts import CANVAS, DARK, GLASS, HOLE, STEEL
from shapes import TAU, box, drum, join, lathe, move, panel, pipe, rod

BRIGHT, TUBE = (0.72, 0.72, 0.70), (0.36, 0.40, 0.33)


def heavy_gun(long):
    """A heavy machine gun that points to +Z from where it turns: 12.7 mm, with its sight."""
    return [(join(box((-0.045, -0.06, -0.42), (0.045, 0.06, 0.05)), box((-0.05, -0.085, 0.02), (0.05, 0.05, 0.14)), rod((0, 0.015, 0.12), (0, 0.015, long * 0.72), 0.024, 8), rod((0, -0.022, 0.12), (0, -0.022, long * 0.62), 0.012, 5),
                  rod((0, 0.015, long * 0.70), (0, 0.015, long), 0.015, 7), drum(0.026, 0, 0.05, "y", 6), box((-0.008, 0.02, long * 0.80), (0.008, 0.085, long * 0.82)), box((-0.05, 0.06, -0.30), (0.05, 0.13, -0.18)),
                  pipe([(-0.05, 0.03, -0.42), (-0.05, 0.03, -0.52), (-0.05, -0.06, -0.54)], 0.012, 5), pipe([(0.05, 0.03, -0.42), (0.05, 0.03, -0.52), (0.05, -0.06, -0.54)], 0.012, 5)), DARK, "metal")]


def build():
    SHAPED.update({"h-road": few(holed(6, 0.165, 0.62, hub=0.30, bolts=7, flat_hub=True, face_to=0.94), 16), "h-idle": spoked(5, True, 0.055), "h-drive": toothed(5, 0.14, 0.52),
                   "h-roll": few(dished(True, 0, 0.3, ((0.86, 0.95), (0.70, 0.60), (0.5, 0.6))), 12)})
    d = Design("t9-hetman", "Hetman", 9, 56400, {"cylinders": 12, "cylinderDisplacement": 3.24, "tech": 0.95, "targetMaxRPM": 2100})

    # The hull widens over the tracks and falls back above them, as on an IS-3.
    side = lambda low, waist, out, edge, wide, top: [(waist - 0.18, low), (waist, low + 0.2), (waist, edge - 0.12), (out, edge - 0.05), (out, edge), (wide, top)]  # noqa: E731
    d.ribs("hull", [(-3.62, side(0.95, 1.05, 1.45, 1.42, 1.12, 1.56)), (-3.30, side(0.60, 1.08, 1.68, 1.49, 1.14, 1.72)), (-2.40, side(0.50, 1.08, 1.74, 1.50, 1.10, 1.98)), (1.85, side(0.50, 1.08, 1.74, 1.50, 1.10, 2.00)),
                    (2.60, side(0.50, 1.08, 1.46, 1.50, 0.86, 1.86)), (3.35, side(0.62, 1.06, 1.12, 1.44, 0.60, 1.60)), (4.02, side(1.00, 0.86, 0.90, 1.24, 0.46, 1.27))], plates(170, 105, 65, 35, 20))
    # The raised engine deck, with louvres and rows of bolts.
    d.ribs("hull", [(-3.34, [(0.70, 1.60), (0.76, 1.92), (0.62, 2.00)]), (-2.80, [(0.84, 1.70), (0.88, 2.16), (0.70, 2.26)]), (-2.44, [(0.88, 1.80), (0.90, 2.32), (0.72, 2.46)]), (-2.26, [(0.86, 1.80), (0.88, 2.02), (0.72, 2.08)])], plates(60, 60, 50, 30))
    for x in (-0.36, 0.36):
        d.model("hull", parts.slats(0.29, 0.34, -0.34, 0.04, 10), d.seat("hull", (x, 5, -2.86), (0, -1, 0)))
    seat = d.seat("hull", (1.02, 5, -2.3), (0, -1, 0))
    for s in (-1, 1):
        d.bolts("hull", *[d.hit("hull", (s * 0.96, 5, z), (0, -1, 0))[0] for z in np.linspace(-3.25, -2.3, 10)], size=0.015, out=(s * 0.4, 0.9, 0))
        d.bolts("hull", *[d.hit("hull", (s * 0.70, 5, z), (0, -1, 0))[0] for z in np.linspace(-3.2, -2.5, 7)], size=0.015)

    # Mudguards: ribbed ahead and behind, bent down at both ends.
    top = [(-4.34, 1.16), (-3.92, 1.485), (4.20, 1.485), (4.55, 0.98)]
    for (z0, y0), (z1, y1) in zip(top, top[1:]):
        d.add("hull", panel([(1.06, y0, z0), (1.06, y1, z1), (1.76, y1, z1), (1.76, y0, z0)], 0.018), both=True)
        low = 0.07
        d.add("hull", panel([(1.76, y0 - low, z0), (1.76, y0, z0), (1.76, y1, z1), (1.76, y1 - low, z1)], 0.016), both=True)
    d.add("hull", panel([(1.76, 1.42, 4.02), (1.76, 1.485, 4.20), (1.76, 0.98, 4.55), (1.76, 0.86, 4.42)], 0.016), both=True)
    for x in np.linspace(1.18, 1.68, 6):
        d.add("hull", box((x - 0.018, 1.485, 2.62), (x + 0.018, 1.508, 4.18)), box((x - 0.018, 1.485, -3.90), (x + 0.018, 1.508, -3.35)), both=True)
    d.add("hull", panel([(1.10, 1.46, -3.4), (1.10, 1.46, 2.3), (1.76, 1.46, 2.3), (1.76, 1.46, -3.4)], 0.01), both=True)

    # Between the wheels the hull is black with mud and shade.
    d.add("hull", box((1.082, 0.69, -3.2), (1.088, 1.44, 3.4)), panel([(1.090, 0.70, -3.2), (1.090, 0.70, 3.0), (0.915, 0.495, 2.5), (0.915, 0.495, -2.4)], 0.004), colour=(0.045, 0.038, 0.032), material="metal", both=True)
    # The mudguards ahead are closed towards the bow.
    d.add("hull", panel([(1.06, 1.10, 3.05), (1.06, 1.485, 3.05), (1.06, 1.485, 4.20), (1.06, 0.98, 4.55), (1.06, 0.80, 4.42), (1.06, 1.05, 3.90)], 0.014), both=True)

    # Three bins let into the slope on either side, their lids on hinges.
    out = np.array([0.50, 0.64, 0]) / np.hypot(0.50, 0.64)
    for z0, z1 in ((-1.97, -0.90), (-0.53, 0.56), (0.87, 1.92)):
        at = on((1.445, 1.735, (z0 + z1) / 2), out)
        half = (z1 - z0) / 2
        lid = move(join(box((-0.17, -0.02, -half), (0.21, 0.006, half), 0.99), *[box((q, 0.004, -half * 0.75), (q + 0.010, 0.012, half * w)) for q, w in ((-0.02, 0.45), (0.05, -0.1), (0.12, 0.6))]), at)
        d.add("hull", lid, both=True)
        for q in (-half + 0.16, half - 0.16):
            hinge = join(rod((-0.17, 0.008, q - 0.10), (-0.17, 0.008, q + 0.10), 0.012, 5), *[box((e - 0.010, 0.0, q + k - 0.010), (e + 0.010, 0.014, q + k + 0.010)) for e in (-0.205, -0.135) for k in (-0.07, 0.0, 0.07)])
            d.add("hull", move(hinge, at), both=True)
    # Two rows of bare links over the rear, held by a strap.
    at = on((1.41, 1.68, -2.83), out)
    for s in (0, 1):
        q = -0.10 + 0.20 * s
        shapes = [move(box((q - 0.085, 0.0, k - 0.125), (q + 0.085, 0.045, k + 0.125), 0.9), at) for k in (-0.27, 0, 0.27)] + [move(box((q - 0.035, 0.04, k - 0.05), (q + 0.035, 0.085, k + 0.05), 0.6), at) for k in (-0.13, 0.14)]
        d.add("hull", *shapes, colour=BRIGHT, material="paint", both=True)
        d.add("hull", *[move(box((q - 0.080, 0.0, k - 0.028), (q + 0.080, 0.040, k + 0.028)), at) for k in (-0.135, 0.135)], colour=(0.06, 0.055, 0.05), both=True)
    d.add("hull", move(box((-0.20, 0.045, -0.03), (0.20, 0.075, 0.03)), at), both=True)
    # The bow: a pike with the driver's hatch, vision blocks, tow hooks and lamps.
    d.add("hull", move(join(box((-0.30, -0.01, -0.24), (0.30, 0.035, 0.24), 0.95), box((-0.16, 0.03, 0.04), (0.16, 0.10, 0.14)), box((-0.05, 0.03, -0.16), (0.05, 0.07, -0.10))), d.seat("hull", (0, 5, 2.55), (0, -1, 0))))
    d.model("hull", [(box((-0.12, 0.04, 0.138), (0.12, 0.085, 0.143)), GLASS, "glass")], d.seat("hull", (0, 5, 2.55), (0, -1, 0)))
    for s in (-1, 1):
        for k in np.linspace(0.1, 0.9, 5):
            seat = d.seat("hull", (s * (0.72 - 0.22 * k), 5, 2.65 + 1.1 * k), (0, -1, 0), (-s * 0.2, 0, 1))
            d.add("hull", move(box((-0.045, 0, -0.09), (0.045, 0.045, 0.09), 0.8), seat))
        lamp = frame((s * 1.30, 1.50, 2.86))
        d.model("hull", parts.guarded_light(), lamp, 1.35)
        d.add("hull", box((s * 1.30 - 0.10, 1.49, 2.40), (s * 1.30 + 0.10, 1.53, 3.0)))
        d.model("hull", parts.tow_hook(), on((s * 0.55, 1.05, 3.90), (0, -0.3, 1), (0, 1, 0)) @ turn_flat(), 0.55)
        d.model("hull", parts.tow_loop(0.1), frame((s * 0.8, 1.15, -3.60), turn(y=180)), 0.9)
        d.model("hull", parts.tail_light(), frame((s * 0.98, 1.40, -3.62), turn(y=180)), 1.2)
    # The turret, by its height once all has settled. Behind, a drum with upright walls under a nearly
    # flat roof, its floor rising to the tail; ahead, a smooth nose that flows out of its widest line.
    up = lambda y: 2.0 + (np.asarray(y) - 1.90) / 0.89  # noqa: E731
    around = np.arange(36) / 36 * TAU
    plan = np.stack([1.28 * np.sign(np.cos(around)) * np.abs(np.cos(around)) ** 0.85, 1.22 * np.sign(np.sin(around)) * np.abs(np.sin(around)) ** 0.85], axis=1)
    plan[:, 1] = np.where(plan[:, 1] > 0, plan[:, 1] * 0.25, plan[:, 1])  # Its front half ends inside the nose.
    rings = []
    for part, y in ((0.82, 0.0), (1.0, 0.09), (1.0, 2.55), (0.985, 2.83), (0.94, 2.89), (0.70, 2.955), (0.40, 2.985), (0.15, 2.99)):
        rings.append([(x * part, up(1.915 + 0.27 * np.clip(-0.25 - (z * part - 0.48), 0, 2) + y if y < 1 else y - (y > 2.6) * 0.14 * np.clip(z * part - 0.18, 0, 1)), z * part - 0.48) for x, z in plan])
    d.loft("turret-0", rings, plates(110, 100, 75, 45, 30), smooth=60)
    d.plates[-1].polished = True  # Its casting is smooth, without the usual grain.
    # Each row: z, then half width and height of eight points from the foot over the cheek to the roof.
    rows = np.array([(-0.48, 1.05, 1.975, 1.28, 2.065, 1.28, 2.30, 1.28, 2.55, 1.26, 2.83, 1.20, 2.89, 0.90, 2.955, 0.45, 2.985),
                     (0.15, 1.10, 1.90, 1.28, 1.98, 1.31, 2.15, 1.27, 2.42, 1.16, 2.68, 1.02, 2.80, 0.76, 2.90, 0.38, 2.95),
                     (0.65, 1.00, 1.92, 1.19, 1.99, 1.24, 2.14, 1.19, 2.38, 1.04, 2.60, 0.88, 2.72, 0.62, 2.82, 0.30, 2.87),
                     (1.15, 0.84, 1.965, 1.04, 2.02, 1.10, 2.15, 1.03, 2.36, 0.86, 2.54, 0.70, 2.65, 0.48, 2.74, 0.24, 2.79),
                     (1.60, 0.62, 2.01, 0.80, 2.05, 0.87, 2.17, 0.79, 2.36, 0.63, 2.51, 0.50, 2.60, 0.36, 2.68, 0.18, 2.71),
                     (1.95, 0.44, 2.05, 0.58, 2.08, 0.64, 2.18, 0.58, 2.35, 0.46, 2.48, 0.38, 2.55, 0.28, 2.61, 0.14, 2.64),
                     (2.08, 0.34, 2.09, 0.45, 2.11, 0.50, 2.19, 0.45, 2.34, 0.36, 2.45, 0.30, 2.50, 0.22, 2.55, 0.11, 2.57)])
    # Towards the nose the sections lean, so that the cheeks reach out further below than above.
    lean = lambda z, y: z - 0.95 * np.clip((z - 0.3) / 1.65, 0, 1) ** 1.4 * (y - 2.32)  # noqa: E731
    sections = []
    for z in (-0.48, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.72, 1.95, 2.08):
        half = PchipInterpolator(rows[:, 0], rows[:, 1:])(z).reshape(-1, 2)
        sections.append([(x, up(y), lean(z, y)) for x, y in half] + [(-x, up(y), lean(z, y)) for x, y in half[::-1]])
    d.loft("turret-0", sections, plates(250, 125, 75, 45, 30), smooth=60)
    d.plates[-1].polished = True
    for s in (-1, 1):  # A long handrail over each cheek, dipping in its middle.
        rail = [d.hit("turret-0", (s * 4, up(y), z), (-s, 0, 0))[0] for z, y in ((-0.14, 2.72), (0.10, 2.70), (0.38, 2.675), (0.66, 2.65), (0.94, 2.63), (1.18, 2.62), (1.36, 2.625))]
        d.add("turret-0", pipe([rail[0], *[p + [s * 0.055, 0.015, 0] for p in rail], rail[-1]], 0.019, 6), *[rod(rail[k], rail[k] + [s * 0.055, 0.015, 0], 0.014, 5) for k in (2, 4)])
    d.add("turret-0", drum(1.05, 1.98, 2.10, "y", 28))
    d.turret((0, 2.0, 0.05), 2.10)
    for s in (-1, 1):
        for z, y in ((0.52, up(2.50)), (0.70, up(2.24))):  # Vents behind mesh.
            at = d.seat("turret-0", (s * 4, y, z), (-s, 0, 0))
            d.dark("turret-0", move(box((-0.024, 0, -0.17), (0.024, 0.006, 0.17)), at))
            d.add("turret-0", *[move(box((q - 0.006, 0, -0.185), (q + 0.006, 0.016, 0.185)), at) for q in (-0.03, 0.03)])
        at = d.seat("turret-0", (s * 4, up(2.40), 1.12), (-s, 0, 0))
        d.add("turret-0", move(lathe([(-0.02, 0), (-0.02, 0.065), (0.02, 0.055), (0.07, 0.02), (0.07, 0)], "y", 10), at))
        at = d.seat("turret-0", (s * 4, up(2.74), -0.56), (-s, 0, 0))  # A round blister.
        d.add("turret-0", move(lathe([(-0.10, 0), (-0.10, 0.11), (0.03, 0.12), (0.10, 0.09), (0.13, 0.045), (0.14, 0)], "y", 14), at))
        for k, (z, y) in enumerate(((-1.22, 3.02), (-1.06, 2.95), (-1.00, 2.80))):  # Smoke tubes.
            foot, _ = d.hit("turret-0", (s * 4, y, z), (-s, 0, 0))
            tube = lathe([(0, 0), (0, 0.056), (0.25, 0.056), (0.25, 0.044), (0.06, 0.044), (0.06, 0)], "z", 9)
            d.add("turret-0", move(tube, frame(foot + [s * 0.05, -0.02, -0.02], turn(x=-(62 - 16 * k), y=s * 28))), box(foot - [0.05, 0.03, 0.05], foot + [0.05, 0.03, 0.05]))
        # Bins at the rear corners, their doors pressed with a star.
        x0, x1 = sorted((s * 0.84, s * 1.24))
        d.block("turret-0", (x0, 2.38, -1.84), (x1, 3.06, -1.44), 6)
        for a, b in (((2.44, -1.80), (3.00, -1.48)), ((3.00, -1.80), (2.44, -1.48))):
            d.add("turret-0", rod((s * 1.242, *a), (s * 1.242, *b), 0.009, 4))
        d.add("turret-0", move(lathe([(-0.01, 0), (-0.01, 0.085), (0.016, 0.075), (0.016, 0)], "x", 12), frame((s * 1.242, 2.72, -1.64)), (s, 1, 1)))
    d.mark("turret-0", "wlasnosc", (1.36, up(2.44), -0.52), (0.66, 0.66), (1, 0, 0))
    d.mark("turret-0", "wlasnosc", (-1.36, up(2.44), -0.52), (0.66, 0.66), (-1, 0, 0))
    # The basket at the rear, of flat bars.
    for y in (2.42, 2.58, 2.74, 2.90):
        d.add("turret-0", *[box(low, high) for low, high in (((-0.84, y, -2.17), (0.84, y + 0.085, -2.155)), ((-0.84, y, -2.17), (-0.825, y + 0.085, -1.55)), ((0.825, y, -2.17), (0.84, y + 0.085, -1.55)))])
    d.add("turret-0", *[box((x - 0.02, 2.40, -2.18), (x + 0.02, 2.99, -2.15)) for x in (-0.82, -0.4, 0.0, 0.4, 0.82)], box((-0.84, 2.385, -2.17), (0.84, 2.40, -1.60)))
    d.add("turret-0", box((-0.55, 2.41, -2.08), (0.35, 2.72, -1.76), 0.94), colour=CANVAS)
    # The snorkel, laid across the back of the roof with its collar and flange.
    tube = [(-0.72, 0), (-0.72, 0.085), (-0.66, 0.122), (-0.34, 0.122), (-0.32, 0.185), (-0.27, 0.185), (-0.25, 0.130), (0.58, 0.130), (0.60, 0.165), (0.68, 0.165), (0.68, 0)]
    d.add("turret-0", move(lathe(tube, "z", 16), frame((-0.12, 3.30, -1.90), turn(x=-12))), colour=TUBE)
    d.add("turret-0", *[box((-0.18, 2.9, z - 0.025), (-0.06, 3.24 + 0.21 * (z + 1.9), z + 0.025)) for z in (-1.62, -1.45)])
    # The commander's ring with its glasses, a hatch beside it and two machine guns.
    cup = frame((0.30, 3.215, -0.44))
    d.add("turret-0", *[move(s, cup) for s in (lathe([(-0.10, 0), (-0.10, 0.40), (0.04, 0.38), (0.05, 0.31), (0.13, 0.30), (0.15, 0.26), (0.15, 0)], "y", 20), lathe([(0.15, 0), (0.15, 0.24), (0.175, 0.20), (0.175, 0)], "y", 16))])
    d.model("turret-0", [(box((0.28, 0.065, -0.045), (0.305, 0.11, 0.045)), GLASS, "glass")], cup)
    for a in np.arange(8) / 8 * TAU:
        at = cup @ frame((0, 0, 0), turn(y=np.degrees(a)))
        d.add("turret-0", move(box((-0.06, 0.055, 0.285), (0.06, 0.13, 0.33), 0.9), at))
        d.model("turret-0", [(box((-0.045, 0.075, 0.325), (0.045, 0.108, 0.335)), GLASS, "glass")], at)
    d.add("turret-0", move(join(lathe([(-0.03, 0), (-0.03, 0.29), (0.03, 0.28), (0.045, 0.2), (0.045, 0)], "y", 18), rod((-0.12, 0.03, -0.30), (0.12, 0.03, -0.30), 0.025, 6)), d.seat("turret-0", (-0.40, 5, -0.62), (0, -1, 0))))
    d.add("turret-0", move(lathe([(-0.02, 0), (-0.02, 0.07), (0.05, 0.05), (0.10, 0.03), (0.10, 0)], "y", 10), d.seat("turret-0", (0.45, 5, 0.12), (0, -1, 0))))
    d.add("turret-0", move(lathe([(0, 0), (0, 0.05), (0.06, 0.04), (0.10, 0.02), (0.10, 0)], "y", 8), d.seat("turret-0", (0.62, 5, -0.90), (0, -1, 0))))
    d.add("turret-0", rod((0.62, 3.18, -0.90), (0.62, 4.25, -0.90), 0.006, 4, end=0.003), colour=DARK, material="metal")

    pivot = np.array([0, 2.41, 1.72])
    d.gun(pivot, 0, 122, 1100, [(0.30, 0.172), (0.62, 0.170), (2.75, 0.150), (3.36, 0.142), (3.38, 0.156), (3.46, 0.156), (3.48, 0.132), (6.52, 0.110), (6.54, 0.121), (6.62, 0.121), (6.66, 0.112), (7.24, 0.110)], (-6, 16))
    # The mantlet: a cast collar with a rope mat over it.
    collar = [(-0.10, 0), (-0.10, 0.98), (0.16, 1.0), (0.32, 0.90), (0.42, 0.68), (0.46, 0.45), (0.46, 0)]
    d.solid("gun-0", *mesh(move(lathe(collar, "z", 20), frame(pivot), (0.42, 0.345, 1))), 200, base=False, smooth=40)
    ys = np.linspace(-0.32, 0.32, 15)
    d.add("gun-0", *[pipe([(x, 2.41 + 0.345 * np.sqrt(1 - (x / 0.42) ** 2) + 0.012, 1.66), (x, 2.41 + 0.32 * np.sqrt(1 - (x / 0.42) ** 2) + 0.012, 2.05)], 0.018, 5) for x in ys], colour=CANVAS)
    for z in np.linspace(6.74, 7.16, 10):  # Slots of the brake.
        d.dark("gun-0", move(drum(0.1165, 0, 0.020, "z", 12), frame(pivot + [0, 0, z])))
    d.add("gun-0", move(lathe([(0.88, 0.165), (0.88, 0.176), (2.70, 0.1585), (2.70, 0.145)], "z", 16), frame(pivot)), colour=(0.235, 0.185, 0.125))  # A stretch in darker paint.
    # The gun that ranges the great one, on top of its barrel.
    mount = pivot + [0, 0.36, 1.42]
    d.model("gun-0", heavy_gun(1.25), frame(mount))
    d.add("gun-0", box(mount + [-0.03, -0.24, -0.20], mount + [0.03, -0.05, -0.12]), pipe([mount + [0, -0.22, -0.22], mount + [0, -0.07, -0.02]], 0.018, 5))
    mg = np.array([0.30, 3.625, 0.14])
    d.small(mg, 0, (0, 0.015, 0.95), (-8, 60), (-180, 180), 100)
    d.model("gun-1", heavy_gun(0.95), frame(mg))
    d.add("turret-0", pipe([(0.30, 3.36, -0.18), (0.30, 3.48, 0.02), (0.30, 3.56, 0.12)], 0.026, 6), pipe([(0.30, 3.39, -0.72), (0.30, 3.42, -0.30), (0.30, 3.47, 0.0)], 0.014, 5), box((0.25, 3.54, 0.08), (0.35, 3.58, 0.20)))

    d.inside("engine", (-0.60, 0.70, -3.0), (0.60, 1.65, -1.6), cylinders=12, cylinderDisplacement=3.24)
    d.inside("ammo", (-0.95, 0.60, 1.3), (-0.2, 1.2, 2.3))
    d.inside("ammo", (-0.6, 2.4, -1.4), (0.6, 2.8, -0.8), "turret-0")
    d.inside("fuel", (0.55, 0.60, 1.4), (1.0, 1.3, 2.4))
    d.optic("turret-0", frame((0.45, 3.1, 0.18)))
    d.optic("turret-0", frame((0.30, 3.22, -0.08)))
    # All of it sits low: the deck, the turret on it and what the turret carries.
    d.settle("hull", lambda y: np.where(y > 1.49, 1.49 + (y - 1.49) * 0.80, y))
    for s in (-1, 1):  # Drums of fuel on the tail, toed in, two bands on each.
        at = frame((s * 1.27, 1.96, -3.50), turn(y=-s * 35))
        d.add("hull", move(lathe([(-0.39, 0), (-0.39, 0.235), (-0.375, 0.255), (0.375, 0.255), (0.39, 0.235), (0.39, 0)], "x", 20), at), *[move(drum(0.266, k - 0.018, k + 0.018, "x", 20), at) for k in (-0.2, 0.2)], *[move(box((k - 0.03, -0.48, -0.12), (k + 0.03, -0.2, 0.12)), at) for k in (-0.2, 0.2)])
    d.settle("turret-0", lambda y: 1.90 + (y - 2.0) * 0.89)
    d.turrets[0].ring.pos[1] = 1.90
    d.lower(0, 0.16)
    d.lower(1, 0.268)

    wheels = [("h-road", 0.517, z, 0.385, [(0.06, 0.20), (0.34, 0.20)]) for z in (-2.80, -1.87, -0.93, 0.01, 0.94, 1.87, 2.80)]
    d.running(1.08, 1.12, 0.60, 0.13, 0.20, [*wheels, ("h-idle", 1.00, -3.68, 0.345, [(0.34, 0.20)]), ("h-drive", 0.95, 3.90, 0.41, [(0.08, 0.44)]), *[("h-roll", 1.16, z, 0.155, [(0.32, 0.16)], True) for z in (-2.47, 0.19, 2.88)]], slack=0.05)
    return d


def turn_flat():
    """Lays a part made to stand on a wall, its Z out, on a plate whose Y leads out."""
    return np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])

