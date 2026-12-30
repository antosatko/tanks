"""T-52: a camouflaged medium between the T-44 and the T-54, with a tall cupola cast into its
turret and a sieve for a muzzle brake, after one picture from ahead."""

import numpy as np

import parts
from byhand import SHAPED, Design, dished, few, frame, mesh, on, plates, toothed, turn
from parts import CANVAS, DARK, GLASS, HOLE, LINK, PAINT, STEEL
from shapes import TAU, box, drum, flat, join, lathe, move, panel, pipe, rod

SAND = (0.62, 0.49, 0.31)


def link(wide=0.40, long=0.135):
    """A bare link of the track, its horn up."""
    return join(box((-wide / 2, 0, -long / 2 + 0.01), (wide / 2, 0.035, long / 2 - 0.01), 0.96), box((-0.03, 0.03, -0.045), (0.03, 0.11, 0.045), 0.45),
                *[box((s * wide * 0.33 - 0.045, 0.0, long / 2 - 0.035), (s * wide * 0.33 + 0.045, 0.05, long / 2 + 0.02)) for s in (-1, 1)])


def build():
    SHAPED.update({"p-road": few(dished(False, 0, 0.22, ((0.86, 0.95), (0.78, 0.62), (0.34, 0.72)), PAINT), 20), "p-roll": few(dished(True, 0), 10), "p-idle": few(dished(False, 6, 0.26, ((0.86, 0.9), (0.76, 0.4), (0.4, 0.5))), 16), "p-drive": toothed(5, 0.13, 0.52)})
    d = Design("t8-t-52", "T-52", 8, 35600, {"cylinders": 12, "cylinderDisplacement": 3.24, "tech": 0.9, "targetMaxRPM": 2000})

    skin = plates(100, 75, 45, 30, 20)
    # The tub with its cast bow, and the upper hull whose glacis ends in a step.
    d.loft("hull", [[(x, y, z) for z, y in [(2.10, 1.17), (2.76, 0.90), (2.84, 0.80), (2.74, 0.68), (2.25, 0.42), (-2.55, 0.42), (-2.98, 0.76), (-2.88, 1.17)]] for x in (-0.96, 0.96)], skin)
    d.loft("hull", [[(x, y, z) for z, y in [(2.12, 1.10), (2.10, 1.33), (1.12, 1.60), (-1.10, 1.60), (-2.92, 1.40), (-2.92, 1.10)]] for x in (-1.02, 1.02)], skin)
    d.add("hull", box((-1.0, 1.29, 1.98), (1.0, 1.345, 2.17)), box((-0.96, 1.165, 2.10), (0.96, 1.18, 2.30)))
    d.dark("hull", box((-0.92, 1.185, 2.118), (0.92, 1.285, 2.124)))
    # Shoulders over the tracks beside the turret.
    for s in (-1, 1):
        low = [(0.98, 1.22, 1.30), (1.30, 1.22, 1.02), (1.34, 1.22, -1.20), (0.98, 1.22, -1.55)]
        high = [(0.98, 1.58, 1.02), (1.12, 1.58, 0.82), (1.12, 1.58, -1.05), (0.98, 1.58, -1.30)]
        d.loft("hull", [[(s * x, y, z) for x, y, z in r] for r in (low, high)], skin)

    # Two rows of links on the bow under a rail, tow hooks, a seam, a hook in the middle.
    face = np.array([0, 0.66, 0.27])
    face /= np.linalg.norm(face)
    for row, z in enumerate((2.26, 2.49)):
        for k in range(5):
            x = -0.48 + 0.235 * k + (0.06 if row else 0)
            seat = d.seat("hull", (x, 5, z), (0, -1, 0))
            d.add("hull", move(link(0.225, 0.23), seat), colour=(0.27, 0.235, 0.19), material="metal")
    d.add("hull", move(box((-0.70, 0.0, -0.02), (0.70, 0.03, 0.02)), d.seat("hull", (0, 5, 2.60), (0, -1, 0))))
    for s in (-1, 1):
        d.add("hull", panel([(s * 0.80, 1.14, 2.14), (s * 0.80, 1.20, 2.26), (s * 0.80, 1.05, 2.60), (s * 0.80, 0.92, 2.62)][::s], 0.05))
        d.add("hull", move(lathe([(-0.035, 0.03), (-0.035, 0.055), (0.035, 0.055), (0.035, 0.03)], "x", 10), frame((s * 0.80, 1.13, 2.32))))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.62, 0.64, 2.74), turn(x=12)), 1.25)
        d.add("hull", box((s * 0.62 - 0.10, 0.60, 2.62), (s * 0.62 + 0.10, 0.72, 2.74), 0.8))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.70, 0.80, -2.96), turn(y=180)), 1.1)
    for x in np.linspace(-0.4, 0.4, 5):
        d.add("hull", move(box((-0.09, -0.01, -0.02), (0.09, 0.02, 0.02)), on((x, 0.60, 2.59), (0, -0.88, 0.47), (0.6, 0.4, 0.7))))

    # What lies on the glacis: lamps under a guard on the right, two sandy blocks on the left.
    spot = lambda x, z: d.seat("hull", (x, 5, z), (0, -1, 0))  # noqa: E731
    for x, r in ((0.60, 0.100), (0.38, 0.088)):
        y = d.hit("hull", (x, 5, 1.95), (0, -1, 0))[0][1]
        lamp = frame((x, y + 0.09, 1.98))
        d.add("hull", move(lathe([(-0.10, 0), (-0.09, r * 0.5), (-0.03, r * 0.92), (0.03, r), (0.05, r), (0.05, r * 0.8), (0.035, r * 0.8), (0.035, 0)], "z", 14), lamp), box((x - 0.03, y - 0.03, 1.93), (x + 0.03, y + 0.03, 2.0)))
        d.add("hull", move(drum(r * 0.80, 0.036, 0.040, "z", 14), lamp), colour=(0.13, 0.115, 0.095), material="metal")
    d.add("hull", pipe([(0.72, 1.33, 2.06), (0.60, 1.60, 2.09), (0.50, 1.36, 2.09)], 0.016, 5), box((0.26, 1.325, 2.04), (0.74, 1.345, 2.12)))
    for x in (-0.44, -0.74):
        d.add("hull", move(box((-0.135, 0, -0.085), (0.135, 0.075, 0.085), 0.97), spot(x, 1.96)), colour=SAND)
        d.add("hull", *[move(box((k - 0.006, 0.0, -0.09), (k + 0.006, 0.079, 0.09)), spot(x, 1.96)) for k in (-0.05, 0.05)], colour=(0.45, 0.35, 0.22))
    # The driver's hatch behind a hood on the left.
    d.add("hull", *[move(q, spot(-0.52, 1.30)) for q in (box((-0.23, 0, -0.16), (0.23, 0.10, 0.02), 0.95), box((-0.26, 0.09, -0.18), (0.26, 0.115, 0.07)))])
    d.dark("hull", move(box((-0.19, 0.015, 0.02), (0.19, 0.085, 0.028)), spot(-0.52, 1.30)))
    d.model("hull", [(box((-0.08, 0.02, 0.028), (0.08, 0.075, 0.034)), GLASS, "glass")], spot(-0.52, 1.30))
    d.add("hull", *[move(box((-0.012, -0.004, -0.30), (0.012, 0.010, 0.30)), spot(x, 1.62)) for x in (-0.02,)], move(drum(0.05, 0, 0.03, "y", 10), spot(0.2, 1.45)))

    seat = spot(-0.45, 1.56)  # A small white cross.
    d.add("hull", *[move(box((-a, 0.0, -b), (a, 0.008, b)), seat) for a, b in ((0.018, 0.085), (0.075, 0.020))], colour=(0.78, 0.76, 0.70))

    # The hull is as long as the picture says: what stands on it moves along.
    d.stretch("hull", lambda z: np.interp(z, [-3.4, -1.4, 0.9, 2.1, 2.84, 3.1], [-3.75, -1.62, 1.60, 3.12, 3.68, 3.92]))

    # Guards: broad round mudguards ahead, narrower behind so that the belt shows beyond them.
    arc = [(2.20, 1.47), (2.90, 1.50), (3.22, 1.48), (3.50, 1.42), (3.72, 1.31), (3.86, 1.14)]
    for s in (-1, 1):
        for (z0, y0), (z1, y1) in zip(arc, arc[1:]):
            d.add("hull", panel([(s * 0.96, y0, z0), (s * 0.96, y1, z1), (s * 1.69, y1, z1), (s * 1.69, y0, z0)][::s], 0.016))
            d.add("hull", panel([(s * 1.69, y0 - 0.05, z0), (s * 1.69, y0, z0), (s * 1.69, y1, z1), (s * 1.69, y1 - 0.05, z1)][::-s], 0.014))
        d.add("hull", panel([(s * 0.965, 1.00, 2.9), (s * 0.965, 1.50, 2.9), (s * 0.965, 1.42, 3.50), (s * 0.965, 1.31, 3.72), (s * 0.965, 1.14, 3.86), (s * 0.965, 1.00, 3.70)][::-s], 0.014))
        d.add("hull", *[pipe([(s * x, y + 0.004, z) for z, y in arc[1:]], 0.009, 4) for x in (1.18, 1.35, 1.52)])
        d.add("hull", panel([(s * 0.96, 1.45, -3.40), (s * 0.96, 1.47, 2.22), (s * 1.46, 1.47, 2.22), (s * 1.46, 1.45, -3.40)][::s], 0.016))
        d.add("hull", panel([(s * 0.96, 1.22, -3.68), (s * 0.96, 1.45, -3.40), (s * 1.62, 1.45, -3.40), (s * 1.62, 1.22, -3.68)][::s], 0.016))
        for z in np.linspace(-3.0, 2.0, 9):
            d.add("hull", box((min(s * 0.98, s * 1.45), 1.40, z - 0.015), (max(s * 0.98, s * 1.45), 1.46, z + 0.015)))
        # Boxes along the guards.
        x0, x1 = sorted((s * 1.14, s * 1.45))
        d.block("hull", (x0, 1.46, -3.10), (x1, 1.66, -2.00), 3, taper=(0.02, 0.02, 0.04, 0.04))
        d.add("hull", *[box((x0 - 0.008, 1.47, z - 0.02), (x1 + 0.008, 1.668, z + 0.02)) for z in (-2.8, -2.3)])
        x0, x1 = sorted((s * 1.30, s * 1.46))
        d.add("hull", box((x0, 1.46, -1.75), (x1, 1.58, -1.10), 0.95), *[box((x0, 1.46, z), (x1, 1.60, z + 0.16), 0.9) for z in (-0.45, 0.35)])
    d.block("hull", (-1.50, 1.47, 1.35), (-1.02, 1.66, 2.62), 3, taper=(0.03, 0.06, 0.05, 0.40))  # The left box and the roll before it.
    d.dark("hull", box((-1.44, 1.49, 2.55), (-1.10, 1.56, 2.625)))
    d.add("hull", *[box((-1.51, 1.48, z - 0.02), (-1.01, 1.668, z + 0.02)) for z in (1.6, 2.0)])
    d.add("hull", move(lathe([(-0.33, 0), (-0.33, 0.05), (-0.31, 0.072), (0.31, 0.072), (0.33, 0.05), (0.33, 0)], "x", 10), frame((-1.30, 1.555, 2.78))), colour=CANVAS)
    d.add("hull", *[move(drum(0.077, k - 0.012, k + 0.012, "x", 10), frame((-1.30, 1.555, 2.78))) for k in (-0.18, 0.18)], colour=DARK, material="metal")
    d.add("hull", box((1.06, 1.47, 2.02), (1.50, 1.63, 2.60), 0.96))  # On the right a crate with an open face.
    d.dark("hull", box((1.10, 1.49, 2.595), (1.46, 1.61, 2.606)))
    d.add("hull", *[box((x - 0.02, 1.48, 2.59), (x + 0.02, 1.62, 2.62)) for x in (1.10, 1.28, 1.46)])

    # The engine deck, its louvres and a pair of drums on the tail.
    for x in (-0.48, 0.48):
        d.model("hull", parts.slats(0.38, 0.16, -0.16, 0.035, 5), d.seat("hull", (x, 5, -2.85), (0, -1, 0)))
        d.model("hull", parts.slats(0.38, 0.22, -0.22, 0.035, 6), d.seat("hull", (x, 5, -2.28), (0, -1, 0)))
    d.bolts("hull", *[d.hit("hull", (x, 5, z), (0, -1, 0))[0] for x in (-0.94, -0.02, 0.94) for z in np.linspace(-3.15, -1.75, 6)], size=0.016)
    for s in (-1, 1):
        d.add("hull", move(lathe([(-0.36, 0), (-0.36, 0.20), (-0.34, 0.215), (0.34, 0.215), (0.36, 0.20), (0.36, 0)], "x", 16), frame((s * 0.50, 1.34, -3.62))), *[move(drum(0.224, k - 0.018, k + 0.018, "x", 16), frame((s * 0.50, 1.34, -3.62))) for k in (-0.2, 0.2)], box((s * 0.5 - 0.22, 1.08, -3.66), (s * 0.5 + 0.22, 1.16, -3.2)))
    d.add("hull", move(lathe([(-0.22, 0.02), (-0.22, 0.07), (0.12, 0.09), (0.12, 0)], "z", 8), frame((-1.22, 1.53, -3.30))), colour=(0.21, 0.17, 0.15), material="metal")

    # The turret: the low dome of a T-55, broadest at the deck; the gun's housing juts out ahead
    # and the cheeks sweep back from it.
    # Each row: height, half width, where it ends ahead and behind, how deep the slot is.
    rings = []
    for y, wide, ahead, behind, slot in ((1.62, 1.33, 1.46, 1.36, 0.30), (1.70, 1.42, 1.56, 1.46, 0.32), (1.92, 1.38, 1.56, 1.43, 0.32), (2.06, 1.30, 1.51, 1.34, 0.28), (2.17, 1.20, 1.42, 1.23, 0.16),
                                         (2.205, 1.15, 1.35, 1.18, 0.0), (2.34, 0.93, 0.98, 0.95, 0.0), (2.43, 0.62, 0.55, 0.65, 0.0), (2.475, 0.27, 0.15, 0.33, 0.0)):
        small = min(1.0, wide / 0.95)
        gap, turn_ = 0.27 * small, 0.42 * small
        half = [(gap, y, ahead), (gap + 0.06 * small, y, ahead * 0.99), (gap + 0.11 * small, y, ahead * 0.965)]
        for t in np.linspace(0, 1, 7):  # The cheek sweeps back from the gun, nearly flat.
            half.append(((1 - t) ** 2 * turn_ + 2 * t * (1 - t) * 0.93 * wide + t * t * wide, y, ahead * ((1 - t) ** 2 * 0.925 + 2 * t * (1 - t) * 0.44)))
        for a in np.linspace(0, np.pi / 2, 9)[1:]:
            half.append((np.cos(a) ** 0.89 * wide if a < 1.57 else 0.0, y, -np.sin(a) ** 0.89 * behind))
        inner = (gap - 0.012, y, half[0][2] - slot + (0.0 if slot else 0.004))
        right = [inner, *half]
        rings.append([*right, *[(-x, y, z) for x, y, z in right[:-1][::-1]]])
    d.loft("turret-0", rings, plates(135, 95, 60, 35, 30), smooth=34)
    d.plates[-1].polished = True
    d.turret((0, 1.60, 0.0), 2.08)
    d.add("turret-0", drum(1.06, 1.58, 1.64, "y", 28))
    # The commander's cone grows out of the left wall in one line, as on the T-17; a low hatch on the right.
    at = frame((-0.55, 0, -0.30))
    d.solid("turret-0", *mesh(move(lathe([(1.68, 0), (1.68, 0.86), (1.95, 0.80), (2.20, 0.69), (2.40, 0.605), (2.58, 0.535), (2.60, 0.52), (2.60, 0)], "y", 26, 60), at)), 95, smooth=50)
    d.plates[-1].polished = True
    d.dark("turret-0", move(drum(0.475, 2.59, 2.71, "y", 24), at))
    d.add("turret-0", move(lathe([(2.70, 0), (2.70, 0.505), (2.72, 0.50), (2.77, 0.38), (2.795, 0.20), (2.80, 0)], "y", 24, 60), at))
    for a in range(0, 360, 40):  # Vision blocks in frames round the rim.
        here = at @ frame((0, 0, 0), turn(y=a))
        d.model("turret-0", [(box((-0.105, 2.625, 0.46), (0.105, 2.675, 0.508)), GLASS, "glass")], here)
        d.add("turret-0", *[move(q, here) for q in (box((-0.13, 2.595, 0.44), (0.13, 2.62, 0.525)), box((-0.13, 2.68, 0.44), (0.13, 2.705, 0.525)), box((-0.132, 2.595, 0.44), (-0.108, 2.705, 0.525)), box((0.108, 2.595, 0.44), (0.132, 2.705, 0.525)))])
    ring = frame((0.66, 2.38, -0.12))
    d.dark("turret-0", move(drum(0.43, -0.14, 0.16, "y", 20), ring))
    d.add("turret-0", move(lathe([(0.155, 0), (0.155, 0.45), (0.19, 0.44), (0.25, 0.27), (0.27, 0.10), (0.27, 0)], "y", 20), ring), *[move(box((-0.03, -0.12, 0.40), (0.03, 0.16, 0.446)), ring @ frame((0, 0, 0), turn(y=a))) for a in range(0, 360, 60)])
    # An antenna behind a black box, a small sight, a lug.
    d.add("turret-0", box((-0.02, 2.40, 0.16), (0.12, 2.58, 0.28)), rod((0.05, 2.42, 0.08), (0.05, 4.00, 0.08), 0.007, 4, end=0.003), colour=DARK, material="metal")
    d.add("turret-0", *[move(q, d.seat("turret-0", (0.40, 5, 0.42), (0, -1, 0))) for q in (box((-0.05, -0.02, -0.05), (0.05, 0.12, 0.05), 0.85),)], colour=SAND)
    d.add("turret-0", move(lathe([(-0.02, 0), (-0.02, 0.09), (0.03, 0.08), (0.05, 0.05), (0.05, 0)], "y", 12), d.seat("turret-0", (0.22, 5, -0.85), (0, -1, 0))))
    for s in (-1, 1):
        # The long gill behind mesh on each cheek, and a lug above it.
        if s > 0:
            continue
        ends = [d.seat("turret-0", (s * 4, 1.98, z), (-s, 0, 0)) for z in np.linspace(0.92, -0.30, 9)]
        for k, seat in enumerate(ends):
            high = 0.040 * np.sin(np.pi * (k + 0.55) / 9) + 0.010
            d.dark("turret-0", move(box((-high, -0.02, -0.080), (high, 0.010, 0.080)), seat))
            d.add("turret-0", move(box((-high, 0.008, -0.006), (high, 0.018, 0.006)), seat), colour=DARK, material="metal")
        upper = [d.hit("turret-0", (s * 4, 1.98 + 0.050 * np.sin(np.pi * k / 8), z), (-s, 0, 0))[0] for k, z in enumerate(np.linspace(1.02, -0.40, 9))]
        lower = [d.hit("turret-0", (s * 4, 1.98 - 0.050 * np.sin(np.pi * k / 8), z), (-s, 0, 0))[0] for k, z in enumerate(np.linspace(1.02, -0.40, 9))]
        d.add("turret-0", pipe(upper, 0.018, 5), pipe(lower, 0.014, 5))
        seat = d.seat("turret-0", (s * 4, 2.19, 0.30), (-s, 0, 0))
        d.add("turret-0", move(box((-0.045, -0.02, -0.04), (0.045, 0.09, 0.04), 0.6), seat))
        rail = [d.hit("turret-0", (s * 4, 2.06, z), (-s, 0, 0))[0] + [s * k, 0, 0] for z, k in ((-0.62, 0.0), (-0.62, 0.07), (-1.05, 0.07), (-1.05, 0.0))]
        d.add("turret-0", pipe(rail, 0.013, 5))
    # The gunner's sight, a slot cut in the left cheek.
    seat = d.seat("turret-0", (-0.58, 1.95, 5), (0, 0, -1), (0, 1, 0))
    d.dark("turret-0", move(box((-0.045, -0.02, -0.075), (0.045, 0.006, 0.075)), seat))
    d.add("turret-0", *[move(box((k - 0.010, -0.03, -0.085), (k + 0.010, 0.03, 0.085)), seat) for k in (-0.055, 0.055)], move(box((-0.065, -0.03, 0.075), (0.065, 0.05, 0.095)), seat))
    # Two spare rollers behind on the left, links on the right cheek.
    for y, z in ((2.32, -1.08), (2.00, -1.32)):
        d.add("turret-0", move(lathe([(-0.06, 0), (-0.06, 0.15), (0.06, 0.15), (0.06, 0.11), (0.02, 0.08), (0.06, 0.04), (0.06, 0)], "x", 14), frame((-0.95, y, z), turn(y=28))), colour=(0.10, 0.095, 0.09), material="rubber")
    d.add("turret-0", rod((-0.62, 2.18, -0.70), (-0.95, 2.32, -1.08), 0.03, 6), rod((-0.55, 2.0, -0.95), (-0.95, 2.00, -1.32), 0.03, 6))
    for k in range(4):
        d.add("turret-0", move(link(0.30, 0.15), d.seat("turret-0", (4, 2.02, 0.50 - 0.155 * k), (-1, 0, 0))), colour=(0.19, 0.165, 0.145), material="metal")

    # The gun: a cone of a mask in a dark slot, a sleeve, a slim barrel, the sieve at its end.
    pivot = np.array([0.0, 1.92, 1.22])
    d.dark("turret-0", box((-0.255, 1.68, 1.05), (0.255, 2.16, 1.27)))
    d.solid("gun-0", *mesh(move(lathe([(-0.05, 0), (-0.05, 0.215), (0.24, 0.215), (0.33, 0.195), (0.36, 0.17), (0.36, 0)], "z", 18), frame(pivot))), 180, base=False, smooth=40)
    d.gun(pivot, 0, 100, 800, [(0.30, 0.178), (0.62, 0.166), (0.63, 0.173), (0.67, 0.173), (0.69, 0.112), (3.80, 0.086), (3.82, 0.100), (3.88, 0.102), (3.93, 0.120), (4.32, 0.124)], (-6, 18))
    quads = []
    for ring_ in range(5):
        z = 3.975 + 0.072 * ring_
        for k in range(16):
            a = (k + 0.5 * (ring_ % 2)) / 16 * TAU
            r = 0.1235 + 0.0006 * ring_
            corner = lambda t, w: pivot + [r * np.cos(a + t), r * np.sin(a + t), z + w]  # noqa: E731, B023
            q = [corner(-0.095, -0.017), corner(0.095, -0.017), corner(0.095, 0.017), corner(-0.095, 0.017)]
            out = np.array([np.cos(a), np.sin(a), 0])
            q = q if np.cross(q[1] - q[0], q[2] - q[0]) @ out > 0 else q[::-1]
            quads += [np.array([q[0], q[1], q[2]]), np.array([q[0], q[2], q[3]])]
    d.dark("gun-0", flat(np.array(quads)))
    d.dark("gun-0", move(lathe([(4.315, 0.050), (4.315, 0.106), (4.324, 0.106), (4.324, 0.050)], "z", 18), frame(pivot)))
    d.add("gun-0", *[move(rod((0.05 * np.cos(a), 0.05 * np.sin(a), 4.322), (0.11 * np.cos(a), 0.11 * np.sin(a), 4.322), 0.009, 4), frame(pivot)) for a in np.arange(6) / 6 * TAU])
    mg = pivot + [0.24, 0.02, 0.30]
    d.small(mg, 0, (0, 0, 0.34), (-6, 18), charge=54)
    d.add("gun-1", move(rod((0, 0, 0), (0, 0, 0.34), 0.016, 7), frame(mg)), colour=DARK, material="metal")

    wheels = [("p-road", 0.465, z, 0.38, [(0.02, 0.17), (0.34, 0.17)]) for z in np.linspace(-2.34, 2.37, 6)]
    d.running(0.96, 1.00, 0.56, 0.085, 0.137, [*wheels, ("p-idle", 0.88, 3.36, 0.36, [(0.18, 0.20)]), ("p-drive", 0.88, -3.12, 0.38, [(0.08, 0.40)]), *[("p-roll", 1.16, z, 0.12, [(0.02, 0.14)], True) for z in (2.0, 0.0, -1.9)]], slack=0.05)
    d.inside("engine", (-0.55, 0.52, -2.5), (0.55, 1.3, -1.35), cylinders=12, cylinderDisplacement=3.24)
    d.inside("ammo", (0.10, 0.52, 1.1), (0.80, 1.05, 1.95))
    d.inside("ammo", (-0.5, 1.8, -1.2), (0.5, 2.2, -0.85), "turret-0")
    d.inside("fuel", (-0.85, 0.52, -1.2), (-0.55, 1.2, -0.4))
    d.optic("turret-0", frame((-0.50, 1.94, 1.28)))
    d.optic("turret-0", frame((-0.55, 2.66, 0.17)))
    return d
