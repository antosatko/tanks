"""T-52: a camouflaged medium between the T-44 and the T-54, with a tall cupola cast into its
turret and a sieve for a muzzle brake, after one picture from ahead."""

import numpy as np

import parts
from byhand import SHAPED, Design, dished, few, frame, mesh, on, plates, toothed, turn
from parts import CANVAS, DARK, GLASS, HOLE, LINK, STEEL
from shapes import TAU, box, drum, flat, join, lathe, move, panel, pipe, rod

SAND = (0.62, 0.49, 0.31)


def link(wide=0.40, long=0.135):
    """A bare link of the track, its horn up."""
    return join(box((-wide / 2, 0, -long / 2 + 0.01), (wide / 2, 0.035, long / 2 - 0.01), 0.96), box((-0.03, 0.03, -0.045), (0.03, 0.11, 0.045), 0.45),
                *[box((s * wide * 0.33 - 0.045, 0.0, long / 2 - 0.035), (s * wide * 0.33 + 0.045, 0.05, long / 2 + 0.02)) for s in (-1, 1)])


def build():
    SHAPED.update({"p-road": few(dished(True, 0, 0.27, ((0.80, 0.80), (0.72, 0.35), (0.44, 0.55), (0.34, 0.9))), 18), "p-idle": few(dished(False, 6, 0.26, ((0.86, 0.9), (0.76, 0.4), (0.4, 0.5))), 16), "p-drive": toothed(5, 0.13, 0.52)})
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
    for row, z in enumerate((2.27, 2.47)):
        for k in range(7):
            x = -0.54 + 0.18 * k + (0.05 if row else 0)
            seat = d.seat("hull", (x, 5, z), (0, -1, 0))
            d.add("hull", move(link(0.17, 0.19), seat), colour=(0.21, 0.18, 0.155), material="metal")
    d.add("hull", move(box((-0.70, 0.0, -0.02), (0.70, 0.03, 0.02)), d.seat("hull", (0, 5, 2.60), (0, -1, 0))))
    for s in (-1, 1):
        d.add("hull", panel([(s * 0.80, 1.14, 2.14), (s * 0.80, 1.20, 2.26), (s * 0.80, 1.05, 2.60), (s * 0.80, 0.92, 2.62)][::s], 0.05))
        d.add("hull", move(lathe([(-0.035, 0.03), (-0.035, 0.055), (0.035, 0.055), (0.035, 0.03)], "x", 10), frame((s * 0.80, 1.13, 2.32))))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.62, 0.76, 2.80), turn(x=12)), 1.25)
        d.add("hull", box((s * 0.62 - 0.12, 0.70, 2.68), (s * 0.62 + 0.12, 0.86, 2.79), 0.8))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.70, 0.80, -2.96), turn(y=180)), 1.1)
    for x in np.linspace(-0.4, 0.4, 5):
        d.add("hull", move(box((-0.09, -0.01, -0.02), (0.09, 0.02, 0.02)), on((x, 0.60, 2.59), (0, -0.88, 0.47), (0.6, 0.4, 0.7))))

    # What lies on the glacis: lamps under a guard on the right, two sandy blocks on the left.
    spot = lambda x, z: d.seat("hull", (x, 5, z), (0, -1, 0))  # noqa: E731
    for x, r in ((0.60, 0.095), (0.38, 0.080)):
        y = d.hit("hull", (x, 5, 1.95), (0, -1, 0))[0][1]
        d.model("hull", parts.headlight(r, 0.10), frame((x, y - 0.02, 1.96)))
    d.add("hull", *[pipe([(x, 1.33, 2.08), (x, 1.54, 2.10), (x, 1.62, 1.98), (x, 1.44, 1.66)], 0.013, 5) for x in (0.27, 0.49, 0.71)], pipe([(0.27, 1.62, 1.98), (0.71, 1.62, 1.98)], 0.013, 5))
    for x in (-0.44, -0.74):
        d.add("hull", move(box((-0.135, 0, -0.085), (0.135, 0.075, 0.085), 0.97), spot(x, 1.96)), colour=SAND)
        d.add("hull", *[move(box((k - 0.006, 0.0, -0.09), (k + 0.006, 0.079, 0.09)), spot(x, 1.96)) for k in (-0.05, 0.05)], colour=(0.45, 0.35, 0.22))
    # The driver's hatch behind a hood on the left.
    d.add("hull", *[move(q, spot(-0.52, 1.30)) for q in (box((-0.23, 0, -0.16), (0.23, 0.10, 0.02), 0.95), box((-0.26, 0.09, -0.18), (0.26, 0.115, 0.07)))])
    d.dark("hull", move(box((-0.19, 0.015, 0.02), (0.19, 0.085, 0.028)), spot(-0.52, 1.30)))
    d.model("hull", [(box((-0.08, 0.02, 0.028), (0.08, 0.075, 0.034)), GLASS, "glass")], spot(-0.52, 1.30))
    d.add("hull", *[move(box((-0.012, -0.004, -0.30), (0.012, 0.010, 0.30)), spot(x, 1.62)) for x in (-0.02,)], move(drum(0.05, 0, 0.03, "y", 10), spot(0.2, 1.45)))

    # Guards: broad round mudguards ahead, narrower behind so that the belt shows beyond them.
    arc = [(1.62, 1.225), (2.10, 1.225), (2.42, 1.19), (2.68, 1.10), (2.88, 0.97), (3.00, 0.80)]
    for s in (-1, 1):
        for (z0, y0), (z1, y1) in zip(arc, arc[1:]):
            d.add("hull", panel([(s * 0.96, y0, z0), (s * 0.96, y1, z1), (s * 1.62, y1, z1), (s * 1.62, y0, z0)][::s], 0.016))
            d.add("hull", panel([(s * 1.62, y0 - 0.05, z0), (s * 1.62, y0, z0), (s * 1.62, y1, z1), (s * 1.62, y1 - 0.05, z1)][::-s], 0.014))
        d.add("hull", *[pipe([(s * x, y + 0.004, z) for z, y in arc[1:]], 0.009, 4) for x in (1.14, 1.29, 1.44)])
        d.add("hull", panel([(s * 0.96, 1.225, -3.05), (s * 0.96, 1.225, 1.62), (s * 1.40, 1.225, 1.62), (s * 1.40, 1.225, -3.05)][::s], 0.016))
        d.add("hull", panel([(s * 0.96, 1.05, -3.28), (s * 0.96, 1.225, -3.05), (s * 1.55, 1.225, -3.05), (s * 1.55, 1.05, -3.28)][::s], 0.016))
        for z in np.linspace(-2.6, 1.3, 7):
            d.add("hull", box((min(s * 0.98, s * 1.40), 1.17, z - 0.015), (max(s * 0.98, s * 1.40), 1.22, z + 0.015)))
        # Boxes and drums along the guards.
        x0, x1 = sorted((s * 1.14, s * 1.42))
        d.block("hull", (x0, 1.23, -2.75), (x1, 1.45, -1.72), 3, taper=(0.02, 0.02, 0.04, 0.04))
        d.add("hull", *[box((x0 - 0.008, 1.24, z - 0.02), (x1 + 0.008, 1.458, z + 0.02)) for z in (-2.5, -1.98)])
        x0, x1 = sorted((s * 1.33, s * 1.45))
        d.add("hull", box((x0, 1.23, -0.60), (x1, 1.36, 0.10), 0.95), box((x0, 1.23, -1.42), (x1, 1.40, -0.86), 0.95), *[box((x0 - 0.01, 1.36, z), (x1 + 0.01, 1.42, z + 0.10)) for z in (0.3, 0.52)])
    d.block("hull", (-1.46, 1.23, 0.72), (-1.06, 1.45, 1.46), 3, taper=(0.03, 0.03, 0.05, 0.22))  # The left box and the roll before it.
    d.add("hull", *[box((-1.47, 1.24, z - 0.02), (-1.05, 1.455, z + 0.02)) for z in (0.86, 1.18)])
    d.add("hull", move(lathe([(-0.26, 0), (-0.26, 0.05), (-0.25, 0.075), (0.25, 0.075), (0.26, 0.05), (0.26, 0)], "x", 10), frame((-1.27, 1.31, 1.60))), colour=CANVAS)
    d.add("hull", *[move(drum(0.080, k - 0.012, k + 0.012, "x", 10), frame((-1.27, 1.31, 1.60))) for k in (-0.14, 0.14)], colour=DARK, material="metal")
    d.add("hull", box((1.08, 1.23, 1.18), (1.44, 1.42, 1.62), 0.96))  # On the right a crate with a grating.
    d.dark("hull", box((1.13, 1.412, 1.24), (1.39, 1.424, 1.56)))
    d.add("hull", *[box((1.12, 1.418, z - 0.012), (1.40, 1.434, z + 0.012)) for z in np.linspace(1.27, 1.53, 5)])

    # The engine deck, its louvres and a pair of drums on the tail.
    for x in (-0.48, 0.48):
        d.model("hull", parts.slats(0.38, 0.16, -0.16, 0.035, 5), d.seat("hull", (x, 5, -2.42), (0, -1, 0)))
        d.model("hull", parts.slats(0.38, 0.22, -0.22, 0.035, 6), d.seat("hull", (x, 5, -1.88), (0, -1, 0)))
    d.bolts("hull", *[d.hit("hull", (x, 5, z), (0, -1, 0))[0] for x in (-0.94, -0.02, 0.94) for z in np.linspace(-2.75, -1.45, 6)], size=0.016)
    for s in (-1, 1):
        d.add("hull", move(lathe([(-0.36, 0), (-0.36, 0.20), (-0.34, 0.215), (0.34, 0.215), (0.36, 0.20), (0.36, 0)], "x", 16), frame((s * 0.50, 1.30, -3.18))), *[move(drum(0.224, k - 0.018, k + 0.018, "x", 16), frame((s * 0.50, 1.30, -3.18))) for k in (-0.2, 0.2)], box((s * 0.5 - 0.22, 1.05, -3.2), (s * 0.5 + 0.22, 1.12, -2.9)))
    d.add("hull", move(lathe([(-0.22, 0.02), (-0.22, 0.07), (0.12, 0.09), (0.12, 0)], "z", 8), frame((-1.20, 1.30, -2.98))), colour=(0.21, 0.17, 0.15), material="metal")

    # The turret: the low dome of a T-55, broadest at the deck; the gun's housing juts out ahead
    # and the cheeks sweep back from it.
    # Each row: height, half width, where it ends ahead and behind, how deep the slot is.
    rings = []
    for y, wide, ahead, behind, slot in ((1.62, 1.16, 1.46, 1.20, 0.30), (1.70, 1.24, 1.56, 1.30, 0.32), (1.92, 1.20, 1.56, 1.27, 0.32), (2.08, 1.11, 1.51, 1.17, 0.28), (2.19, 0.99, 1.42, 1.05, 0.16),
                                         (2.225, 0.95, 1.36, 1.01, 0.0), (2.33, 0.76, 0.98, 0.82, 0.0), (2.40, 0.50, 0.55, 0.56, 0.0), (2.43, 0.22, 0.15, 0.30, 0.0)):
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
    d.turret((0, 1.60, 0.0), 2.08)
    d.add("turret-0", drum(1.06, 1.58, 1.64, "y", 28))
    # The commander's cone grows out of the left wall in one line, as on the T-17; a low one on the right.
    at = frame((-0.50, -0.16, -0.28))
    d.solid("turret-0", *mesh(move(lathe([(1.80, 0), (1.80, 0.68), (2.15, 0.645), (2.36, 0.60), (2.52, 0.525), (2.66, 0.46), (2.76, 0.425), (2.78, 0.41), (2.78, 0)], "y", 22, 60), at)), 95, smooth=50)
    d.add("turret-0", move(lathe([(2.84, 0), (2.84, 0.40), (2.87, 0.395), (2.93, 0.30), (2.96, 0.16), (2.965, 0)], "y", 22, 60), at))
    d.dark("turret-0", move(drum(0.375, 2.77, 2.845, "y", 22), at))
    for a in range(0, 360, 45):  # Vision blocks in frames round the rim.
        here = at @ frame((0, 0, 0), turn(y=a))
        d.model("turret-0", [(box((-0.095, 2.79, 0.36), (0.095, 2.832, 0.402)), GLASS, "glass")], here)
        d.add("turret-0", *[move(q, here) for q in (box((-0.115, 2.772, 0.35), (0.115, 2.79, 0.425)), box((-0.115, 2.832, 0.35), (0.115, 2.85, 0.425)), box((-0.118, 2.772, 0.35), (-0.098, 2.85, 0.425)), box((0.098, 2.772, 0.35), (0.118, 2.85, 0.425)))])
    ring = frame((0.48, 2.40, -0.36))
    d.solid("turret-0", *mesh(move(lathe([(-0.42, 0), (-0.42, 0.56), (-0.20, 0.50), (-0.06, 0.42), (0.02, 0.37), (0.02, 0)], "y", 20, 60), ring)), 60, smooth=50)
    d.dark("turret-0", move(drum(0.35, 0.02, 0.12, "y", 18), ring))
    d.add("turret-0", move(lathe([(0.12, 0), (0.12, 0.365), (0.155, 0.35), (0.20, 0.2), (0.21, 0)], "y", 18), ring), *[move(box((-0.03, 0.02, 0.33), (0.03, 0.125, 0.372)), ring @ frame((0, 0, 0), turn(y=a))) for a in range(0, 360, 60)])
    # An antenna behind a black box, a small sight, a lug.
    d.add("turret-0", box((-0.02, 2.36, 0.10), (0.10, 2.53, 0.20)), rod((0.04, 2.36, 0.04), (0.04, 4.10, 0.0), 0.007, 4, end=0.003), colour=DARK, material="metal")
    d.add("turret-0", *[move(q, d.seat("turret-0", (0.40, 5, 0.42), (0, -1, 0))) for q in (box((-0.05, -0.02, -0.05), (0.05, 0.12, 0.05), 0.85),)], colour=SAND)
    d.add("turret-0", move(lathe([(-0.02, 0), (-0.02, 0.09), (0.03, 0.08), (0.05, 0.05), (0.05, 0)], "y", 12), d.seat("turret-0", (0.22, 5, -0.85), (0, -1, 0))))
    for s in (-1, 1):
        # The long gill behind mesh on each cheek, and a lug above it.
        if s > 0:
            continue
        ends = [d.seat("turret-0", (s * 4, 1.98, z), (-s, 0, 0)) for z in np.linspace(0.62, -0.42, 9)]
        for k, seat in enumerate(ends):
            high = 0.062 * np.sin(np.pi * (k + 0.55) / 9) + 0.010
            d.dark("turret-0", move(box((-high, -0.02, -0.070), (high, 0.010, 0.070)), seat))
            d.add("turret-0", move(box((-high, 0.008, -0.006), (high, 0.018, 0.006)), seat), colour=DARK, material="metal")
        upper = [d.hit("turret-0", (s * 4, 1.98 + 0.075 * np.sin(np.pi * k / 8), z), (-s, 0, 0))[0] for k, z in enumerate(np.linspace(0.70, -0.50, 9))]
        lower = [d.hit("turret-0", (s * 4, 1.98 - 0.075 * np.sin(np.pi * k / 8), z), (-s, 0, 0))[0] for k, z in enumerate(np.linspace(0.70, -0.50, 9))]
        d.add("turret-0", pipe(upper, 0.018, 5), pipe(lower, 0.014, 5))
        seat = d.seat("turret-0", (s * 4, 2.17, 0.10), (-s, 0, 0))
        d.add("turret-0", move(box((-0.045, -0.02, -0.04), (0.045, 0.09, 0.04), 0.6), seat))
        rail = [d.hit("turret-0", (s * 4, 2.06, z), (-s, 0, 0))[0] + [s * k, 0, 0] for z, k in ((-0.62, 0.0), (-0.62, 0.07), (-1.05, 0.07), (-1.05, 0.0))]
        d.add("turret-0", pipe(rail, 0.013, 5))
    # The gunner's sight, a slot cut in the left cheek.
    seat = d.seat("turret-0", (-0.58, 1.95, 5), (0, 0, -1), (0, 1, 0))
    d.dark("turret-0", move(box((-0.045, -0.02, -0.075), (0.045, 0.006, 0.075)), seat))
    d.add("turret-0", *[move(box((k - 0.010, -0.03, -0.085), (k + 0.010, 0.03, 0.085)), seat) for k in (-0.055, 0.055)], move(box((-0.065, -0.03, 0.075), (0.065, 0.05, 0.095)), seat))
    # Two spare rollers behind on the left, links on the right cheek.
    for y, z in ((2.30, -1.00), (1.99, -1.24)):
        d.add("turret-0", move(lathe([(-0.06, 0), (-0.06, 0.15), (0.06, 0.15), (0.06, 0.11), (0.02, 0.08), (0.06, 0.04), (0.06, 0)], "x", 14), frame((-0.80, y, z), turn(y=28))), colour=(0.10, 0.095, 0.09), material="rubber")
    d.add("turret-0", rod((-0.62, 2.18, -0.70), (-0.80, 2.30, -1.00), 0.03, 6), rod((-0.55, 2.0, -0.95), (-0.80, 1.99, -1.24), 0.03, 6))
    for k in range(4):
        d.add("turret-0", move(link(0.30, 0.15), d.seat("turret-0", (4, 2.02, 0.50 - 0.155 * k), (-1, 0, 0))), colour=(0.19, 0.165, 0.145), material="metal")

    # The gun: a cone of a mask in a dark slot, a sleeve, a slim barrel, the sieve at its end.
    pivot = np.array([0.0, 1.94, 1.22])
    d.dark("turret-0", box((-0.255, 1.68, 1.05), (0.255, 2.16, 1.27)))
    d.solid("gun-0", *mesh(move(lathe([(-0.05, 0), (-0.05, 0.215), (0.24, 0.215), (0.33, 0.195), (0.36, 0.17), (0.36, 0)], "z", 18), frame(pivot))), 180, base=False, smooth=40)
    d.gun(pivot, 0, 100, 800, [(0.30, 0.176), (0.95, 0.158), (0.97, 0.162), (1.00, 0.162), (1.02, 0.112), (4.10, 0.084), (4.12, 0.125), (4.20, 0.150), (4.72, 0.156)], (-6, 18))
    quads = []
    for ring_ in range(5):
        z = 4.28 + 0.085 * ring_
        for k in range(16):
            a = (k + 0.5 * (ring_ % 2)) / 16 * TAU
            r = 0.1575 + 0.0006 * ring_
            corner = lambda t, w: pivot + [r * np.cos(a + t), r * np.sin(a + t), z + w]  # noqa: E731, B023
            q = [corner(-0.095, -0.017), corner(0.095, -0.017), corner(0.095, 0.017), corner(-0.095, 0.017)]
            out = np.array([np.cos(a), np.sin(a), 0])
            q = q if np.cross(q[1] - q[0], q[2] - q[0]) @ out > 0 else q[::-1]
            quads += [np.array([q[0], q[1], q[2]]), np.array([q[0], q[2], q[3]])]
    d.dark("gun-0", flat(np.array(quads)))
    d.dark("gun-0", move(lathe([(4.715, 0.055), (4.715, 0.135), (4.724, 0.135), (4.724, 0.055)], "z", 18), frame(pivot)))
    d.add("gun-0", *[move(rod((0.056 * np.cos(a), 0.056 * np.sin(a), 4.722), (0.14 * np.cos(a), 0.14 * np.sin(a), 4.722), 0.009, 4), frame(pivot)) for a in np.arange(6) / 6 * TAU])
    mg = pivot + [0.24, 0.02, 0.30]
    d.small(mg, 0, (0, 0, 0.34), (-6, 18), charge=54)
    d.add("gun-1", move(rod((0, 0, 0), (0, 0, 0.34), 0.016, 7), frame(mg)), colour=DARK, material="metal")

    wheels = [("p-road", 0.485, z, 0.40, [(0.02, 0.17), (0.35, 0.17)]) for z in (-2.05, -1.20, -0.36, 0.48, 1.32, 2.12)]
    d.running(0.96, 1.02, 0.54, 0.085, 0.137, [*wheels, ("p-idle", 0.72, 2.66, 0.27, [(0.17, 0.20)]), ("p-drive", 0.72, -2.76, 0.31, [(0.07, 0.40)])], slack=0.09)
    d.inside("engine", (-0.55, 0.52, -2.5), (0.55, 1.3, -1.35), cylinders=12, cylinderDisplacement=3.24)
    d.inside("ammo", (0.10, 0.52, 1.1), (0.80, 1.05, 1.95))
    d.inside("ammo", (-0.5, 1.8, -1.2), (0.5, 2.2, -0.85), "turret-0")
    d.inside("fuel", (-0.85, 0.52, -1.2), (-0.55, 1.2, -0.4))
    d.optic("turret-0", frame((-0.50, 1.94, 1.28)))
    d.optic("turret-0", frame((-0.50, 2.65, 0.09)))
    return d
