"""Cihla, "brick": a long low heavy tank hidden under loose slabs of steel, after one picture
from ahead of its left side. The slabs are armour that stands before the hull's own."""

import numpy as np

import parts
from byhand import SHAPED, Design, dished, few, frame, mesh, on, plates, toothed, turn
from parts import CANVAS, DARK, GLASS, HOLE, STEEL
from shapes import TAU, box, drum, lathe, move, panel, pipe, rod

PALE = (0.74, 0.70, 0.60)


def build():
    SHAPED.update({"c-road": few(dished(False, 6, 0.24, ((0.88, 0.95), (0.80, 0.55), (0.42, 0.45))), 20), "c-idle": few(dished(False, 0, 0.24), 16), "c-drive": toothed(6, 0.10, 0.52)})
    d = Design("t8-cihla", "Cihla", 8, 51200, {"cylinders": 12, "cylinderDisplacement": 3.24, "tech": 0.8, "targetMaxRPM": 2000})
    rng = np.random.default_rng(8)
    jog = lambda much: float(rng.uniform(-much, much))  # noqa: E731

    # The hull under the slabs: a tub between the tracks and a deck that slopes over them.
    skin = plates(80, 60, 50, 25, 20)
    d.loft("hull", [[(x, y, z) for z, y in [(3.72, 1.06), (3.76, 0.94), (3.05, 0.44), (-3.55, 0.44), (-4.05, 0.85), (-3.95, 1.25), (2.45, 1.30)]] for x in (-0.95, 0.95)], skin)
    half = lambda out, top, y: [(0.90, 1.12), (out, 1.12), (out, 1.24), (top, y), (top - 0.10, y + 0.005)]  # noqa: E731
    d.ribs("hull", [(-3.98, half(1.58, 1.22, 1.44)), (-3.40, half(1.62, 1.12, 1.62)), (1.62, half(1.62, 1.08, 1.66)), (2.56, half(1.62, 1.30, 1.31))], plates(85, 60, 50, 25))

    def slab(node, middle, size, axes=((1, 0, 0), (0, 1, 0), (0, 0, 1)), thick=20, both=False):
        """A slab by its middle and size, in its own axes."""
        half_ = np.array(size) / 2
        d.block(node, -half_, half_, thick, at=frame(middle, axes), both=both)

    # The bow between the pods: a lip, two broad plates that do not quite meet, narrow steps.
    fall = turn(x=np.degrees(np.arctan2(0.25, 1.25)))
    slab("hull", (0.0, 0.99, 3.80), (1.74, 0.17, 0.10), turn(x=12), 20)
    for x, z, wide, long in ((0.46, 3.30, 0.86, 0.86), (-0.42, 3.22, 0.88, 0.80), (0.50, 2.72, 0.80, 0.42), (-0.40, 2.68, 0.94, 0.42)):
        slab("hull", (x, 1.325 - 0.2 * (z - 2.45), z), (wide, 0.07, long), fall, 20)
    for k in range(3):
        slab("hull", (0, 1.30 + 0.025 * k, 2.58 - 0.09 * k), (1.90, 0.06, 0.12), thick=30)
    under = turn(x=-54)
    for x in (-0.44, 0.44):
        slab("hull", (x, 0.71, 3.46), (0.84, 0.06, 0.62), under, 20)
    # The glacis before the turret, in two plates, with a periscope at the seam.
    steep = turn(x=np.degrees(np.arctan2(0.35, 0.94)))
    for x, wide in ((-0.56, 1.00), (0.58, 1.06)):
        slab("hull", (x, 1.525, 2.08), (wide, 0.075, 0.86), steep, 25)
    d.add("hull", box((-0.17, 1.56, 1.98), (0.09, 1.66, 2.10)), box((-0.11, 1.64, 1.94), (0.03, 1.70, 2.16)), box((-0.21, 1.53, 2.08), (0.13, 1.585, 2.18)))
    d.model("hull", [(box((-0.09, 1.655, 2.155), (0.01, 1.69, 2.165)), GLASS, "glass")], np.eye(4))

    # Pods over the front of the tracks: steps of slabs ahead, shingles on top.
    for s in (-1, 1):
        mid = s * 1.36
        d.block("hull", (mid - 0.39, 0.74, 2.40), (mid + 0.39, 1.16, 3.98), 20)
        slab("hull", (mid, 1.09, 4.02), (0.80, 0.21, 0.13), thick=40)
        slab("hull", (mid + s * 0.02, 0.66, 4.23), (0.82, 0.25, 0.10), thick=40)
        slab("hull", (mid + s * 0.36, 0.86, 4.12), (0.09, 0.34, 0.16), thick=40)
        slab("hull", (mid - s * 0.36, 0.84, 4.12), (0.07, 0.24, 0.16), thick=40)
        guard = [(mid - 0.33, 0.97, 4.06), (mid - 0.33, 0.94, 4.14), (mid - 0.33, 0.86, 4.18), (mid - 0.33, 0.78, 4.18)]
        for a, b in zip(guard, guard[1:]):
            d.add("hull", strip(a, b, 0.66))
        d.add("hull", rod((mid - 0.42, 0.79, 4.205), (mid + 0.42, 0.79, 4.205), 0.014, 6), colour=STEEL, material="metal")
        d.bolts("hull", *[(mid + k, 0.815, 4.19) for k in (-0.26, 0.0, 0.26)], size=0.014, out=(0, 0, 1))
        for k in range(5):  # Each shingle lies on the one ahead of it.
            z = 3.74 - 0.30 * k
            tilt = turn(x=27 + jog(3))
            for x, wide in ((mid - 0.19, 0.42), (mid + 0.20, 0.40)):
                slab("hull", (x + jog(0.015), 1.20 + 0.022 * k + jog(0.008), z + (0.05 if x > mid else 0)), (wide, 0.06, 0.40), tilt, 25)
        for k in range(2):
            slab("hull", (mid, 1.345 + 0.02 * k, 2.32 - 0.13 * k), (0.82, 0.06, 0.16), thick=25)
        d.model("hull", parts.headlight(0.125, 0.10), frame((mid - s * 0.04, 1.30, 3.18)), 1.0)
        d.add("hull", *[move(box((-0.007, -0.108, 0), (0.007, 0.108, 0.008)), frame((mid - s * 0.04 + k, 1.425, 3.30))) for k in (-0.05, 0, 0.05)], colour=DARK, material="metal")
        # The first slabs beside a pod are tall and stand off it.
        slab("hull", (s * 1.80, 1.03, 3.72), (0.10, 0.33, 0.62), thick=40)
        slab("hull", (s * 1.83, 0.76, 3.80), (0.10, 0.22, 0.66), thick=40)
        slab("hull", (s * 1.81, 0.53, 3.86), (0.10, 0.22, 0.60), thick=40)

    # Three rows of slabs down each side, their joints never in line.
    for s in (-1, 1):
        for low, high, start, step in ((1.13, 1.31, 3.40, 0.72), (0.895, 1.115, 3.46, 0.86), (0.665, 0.88, 3.44, 0.90)):
            z = start
            while z > -4.05:
                long = min(step * float(rng.uniform(0.86, 1.14)), z + 4.12)
                if long > 0.36:
                    x = 1.765 + jog(0.045)
                    d.block("hull", (min(s * x, s * (x + 0.085)), low + jog(0.018), z - long + 0.012), (max(s * x, s * (x + 0.085)), high + jog(0.018), z), 30)
                z -= long
        d.add("hull", rod((s * 1.74, 0.655, 3.4), (s * 1.74, 0.655, -4.0), 0.018, 5), *[box((min(s * 1.60, s * 1.77), 1.05, z - 0.03), (max(s * 1.60, s * 1.77), 1.09, z + 0.03)) for z in np.linspace(-3.8, 3.2, 8)])
        # Slabs thrown on the slope over the tracks, dusted by the light ground.
        z = 1.98
        while z > -3.75:
            long = float(rng.uniform(0.42, 0.72))
            if not (s < 0 and -2.95 < z - long / 2 < -1.05):
                y = 1.44 + jog(0.05)
                at, out = d.hit("hull", (s * 1.40, 5, min(z - long / 2, 1.5)), (0, -1, 0))
                axes = on(at, (s * 0.60, 0.80, 0), (jog(0.12), jog(0.06), 1))
                slab("hull", (s * (1.36 + jog(0.03)), y + 0.05, z - long / 2), (0.50, 0.055, long + 0.06), axes[:3, :3].T, 25)
            z -= long
        for z in np.arange(1.5, -3.8, -0.66):
            slab("hull", (s * 1.68, 1.335 + jog(0.012), z), (0.24, 0.05, 0.60), turn(z=-s * 12), 20)
    # The canvas on the left, rolled and tied; a shorter slab behind it.
    roll = [(-0.78, 0), (-0.78, 0.07), (-0.77, 0.135), (-0.35, 0.145), (0.10, 0.138), (0.55, 0.146), (0.77, 0.135), (0.78, 0.07), (0.76, 0.05), (0.76, 0)]
    d.add("hull", move(lathe(roll, "z", 12), frame((-1.36, 1.60, -1.98))), colour=(0.52, 0.40, 0.27))
    d.add("hull", *[move(drum(0.150, k - 0.015, k + 0.015, "z", 12), frame((-1.36, 1.60, -1.98))) for k in (-0.40, 0.42)], colour=DARK, material="metal")
    slab("hull", (-1.62, 1.44, -1.95), (0.07, 0.17, 0.5), turn(z=20), 20)

    # The engine deck: a raised grille, a filler, a pipe across, exhausts at the tail.
    d.block("hull", (-0.92, 1.60, -3.72), (0.92, 1.79, -2.95), 20)
    for x in (-0.46, 0.46):
        d.model("hull", parts.slats(0.40, 0.30, -0.30, 0.03, 9), frame((x, 1.79, -3.33)))
    for x in np.linspace(-0.85, 0.85, 16):
        d.dark("hull", box((x - 0.035, 1.64, -2.952), (x + 0.035, 1.76, -2.945)))
    d.add("hull", pipe([(-0.90, 1.64, -2.45), (-0.70, 1.74, -2.45), (-0.10, 1.74, -2.45), (0.1, 1.64, -2.45)], 0.035, 7))
    d.add("hull", move(lathe([(-0.24, 0), (-0.22, 0.07), (-0.10, 0.10), (0.14, 0.10), (0.24, 0.05), (0.24, 0)], "z", 12), frame((-1.12, 1.76, -3.35))))
    d.add("hull", *[box((x - 0.24, 1.655, -2.85), (x + 0.24, 1.68, -2.10)) for x in (-0.62, 0.0, 0.62)])
    for s in (-1, 1):
        d.model("hull", parts.small_exhaust(), frame((s * 0.62, 1.12, -4.02), turn(y=180)))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.80, 0.82, -4.02), turn(y=180)))
        d.model("hull", parts.tail_light(), frame((s * 1.40, 1.32, -3.99), turn(y=180)))
        slab("hull", (s * 1.36, 0.98, -4.08), (0.80, 0.30, 0.08), thick=25)
    for x in (-0.46, 0.46):
        slab("hull", (x, 1.02, -4.06), (0.86, 0.32, 0.07), turn(x=-14), 25)

    # The turret: a box with leaning walls, and slabs on every one of them.
    wall = plates(110, 70, 50, 35, 30)
    ring = lambda y, x0, x1, z0, z1, z2: [(x0, y, z2), (x1, y, z1), (x1, y, z0 + 0.35), (x1 - 0.32, y, z0), (-x1 + 0.32, y, z0), (-x1, y, z0 + 0.35), (-x1, y, z1), (-x0, y, z2)]  # noqa: E731
    d.loft("turret-0", [ring(1.71, 0.74, 1.10, -1.32, 0.62, 1.22), ring(1.96, 0.78, 1.17, -1.40, 0.66, 1.30), ring(2.42, 0.58, 0.88, -1.10, 0.36, 0.78)], wall)
    d.add("turret-0", drum(1.02, 1.64, 1.73, "y", 28))
    d.turret((0, 1.66, -0.05), 2.04)
    # Ahead: a long slab over the gun, two courses above it, short ones either side.
    lean = turn(x=48)
    for s in (-1, 1):
        slab("turret-0", (s * 0.52, 1.98, 1.32), (0.50, 0.40, 0.09), turn(x=-4, y=s * 6), 25)
        slab("turret-0", (s * 0.42, 1.76, 1.26), (0.86, 0.10, 0.12), thick=40)
    slab("turret-0", (0, 2.215, 1.20), (1.56, 0.075, 0.36), lean, 25)
    slab("turret-0", (0.02, 2.33, 1.00), (1.48, 0.07, 0.34), turn(x=36), 25)
    slab("turret-0", (-0.02, 2.425, 0.76), (1.36, 0.06, 0.34), turn(x=20), 20)
    slab("turret-0", (0, 2.46, 0.48), (1.40, 0.05, 0.34), turn(x=5), 30)
    for z, wide in ((0.12, 1.56), (-0.24, 1.66), (-0.62, 1.60)):
        slab("turret-0", (0, 2.44, z), (wide, 0.045, 0.33), turn(x=3), 25)
    # The sides, in two crooked courses over a skirt; the left cheek has lost its paint.
    for s in (-1, 1):
        for z, long in ((0.80, 0.56), (0.28, 0.50), (-0.24, 0.56), (-0.80, 0.52)):
            ahead = max(0.0, z - 0.45)
            slab("turret-0", (s * (1.17 - ahead * 0.55), 1.80, z), (0.08, 0.17, long), turn(y=-s * (30 if ahead else 0)), 30)
        for z, long, y in ((0.86, 0.50, 2.03), (0.42, 0.46, 2.02), (0.0, 0.44, 2.05), (-0.42, 0.46, 2.02), (-0.88, 0.48, 2.04)):
            ahead = max(0.0, z - 0.55)
            slab("turret-0", (s * (1.165 - ahead * 0.60), y, z), (0.075, 0.30 + jog(0.02), long), turn(x=jog(3), y=-s * (32 if ahead else 0), z=s * 20), 20)
        for z, long, y in ((0.70, 0.40, 2.28), (0.30, 0.42, 2.29), (-0.10, 0.44, 2.27), (-0.50, 0.40, 2.30), (-0.88, 0.42, 2.27)):
            ahead = max(0.0, z - 0.45)
            slab("turret-0", (s * (1.045 - ahead * 0.75), y, z), (0.07, 0.27, long), turn(x=jog(4), y=-s * (34 if ahead else 0), z=s * 38), 30)
    for z, y0, y1, long in ((0.86, -0.13, 0.145, 0.48), (0.42, -0.14, 0.145, 0.44), (0.02, 0.0, 0.14, 0.40)):  # Bare patches.
        ahead = max(0.0, z - 0.55)
        at = frame((-(1.165 - ahead * 0.60), 2.03, z), turn(y=32 if ahead else 0, z=-20))
        d.add("turret-0", move(box((-0.0415, y0, -long / 2), (-0.036, y1, long / 2)), at), colour=PALE)
    for z, long in ((0.68, 0.38), (0.30, 0.34), (-0.12, 0.26)):
        ahead = max(0.0, z - 0.45)
        at = frame((-(1.045 - ahead * 0.75), 2.28, z), turn(y=34 if ahead else 0, z=-38))
        d.add("turret-0", move(box((-0.039, -0.10, -long / 2), (-0.033, 0.12, long / 2)), at), colour=PALE)
    d.add("turret-0", move(box((-0.10, -0.09, -0.05), (0.0, 0.07, 0.05), 0.7), frame((-1.17, 2.05, 0.22))))  # A lens under a hood on the bare cheek.
    d.model("turret-0", [(box((-1.262, 2.0, 0.265), (-1.20, 2.07, 0.273)), GLASS, "glass")], np.eye(4))
    slab("turret-0", (0, 2.05, -1.42), (1.50, 0.40, 0.07), turn(x=8), 30)
    # The commander's ring, a hatch, a hood, an antenna.
    cup = frame((-0.36, 2.44, -0.52))
    d.add("turret-0", move(lathe([(0, 0), (0, 0.34), (0.05, 0.34), (0.06, 0.37), (0.12, 0.37), (0.14, 0.34), (0.15, 0.30), (0.15, 0)], "y", 24), cup), move(rod((-0.16, 0.17, 0.1), (0.16, 0.17, 0.1), 0.014, 5), cup))
    d.model("turret-0", [(move(box((-0.05, 0.06, 0.365), (0.05, 0.11, 0.376)), frame((0, 0, 0), turn(y=a))), GLASS, "glass") for a in range(0, 360, 45)], cup)
    d.add("turret-0", move(lathe([(0, 0), (0, 0.27), (0.04, 0.26), (0.05, 0.2), (0.05, 0)], "y", 18), frame((0.44, 2.45, -0.45))), box((0.30, 2.45, 0.10), (0.48, 2.54, 0.26), 0.9))
    d.add("turret-0", rod((0.70, 2.42, -0.85), (0.70, 3.6, -0.85), 0.006, 4, end=0.003), rod((0.70, 2.42, -0.85), (0.70, 2.56, -0.85), 0.022, 6), colour=DARK, material="metal")
    # The basket behind, of tubes with netting.
    for y in (1.92, 2.40):
        d.add("turret-0", pipe([(-0.98, y, -1.02), (-0.98, y, -1.86), (0.98, y, -1.86), (0.98, y, -1.02)], 0.020, 6))
    d.add("turret-0", *[rod((x, 1.92, z), (x, 2.40, z), 0.018, 5) for x, z in ((-0.98, -1.02), (-0.98, -1.86), (0.98, -1.02), (0.98, -1.86), (0, -1.86))])
    d.add("turret-0", *[rod((x, 1.92, -1.86), (x, 2.40, -1.86), 0.006, 3) for x in np.linspace(-0.9, 0.9, 19)], *[rod((s * 0.98, 1.92, z), (s * 0.98, 2.40, z), 0.006, 3) for s in (-1, 1) for z in np.linspace(-1.78, -1.1, 8)],
          *[pipe([(-0.98, y, -1.02), (-0.98, y, -1.86), (0.98, y, -1.86), (0.98, y, -1.02)], 0.006, 3) for y in np.linspace(2.0, 2.32, 5)], colour=DARK, material="metal")
    d.add("turret-0", box((-0.97, 1.91, -1.85), (0.97, 1.925, -1.40)), box((0.05, 1.93, -1.80), (0.80, 2.22, -1.48), 0.94))
    d.add("turret-0", move(drum(0.13, -0.40, 0.40, "x", 10), frame((-0.45, 2.06, -1.64))), colour=CANVAS)

    # The gun: smooth, a collar at its root, a brake with a window either side of each baffle.
    pivot = np.array([0.0, 2.0, 1.05])
    d.solid("gun-0", *mesh(move(box((-0.30, -0.17, 0.10), (0.30, 0.17, 0.36), 0.86), frame(pivot))), 120, base=False)
    d.gun(pivot, 0, 122, 900, [(0.30, 0.125), (0.44, 0.125), (0.46, 0.108), (3.98, 0.086), (4.0, 0.110), (4.10, 0.172), (4.26, 0.174), (4.36, 0.135), (4.44, 0.140), (4.50, 0.160), (4.72, 0.152)], (-6, 15))
    for s in (-1, 1):
        for z0, z1, r in ((4.12, 4.25, 0.1745), (4.51, 4.64, 0.1585)):
            for a, b in zip(np.linspace(-0.55, 0.55, 5), np.linspace(-0.55, 0.55, 5)[1:]):
                c = (a + b) / 2
                at = frame(pivot + [s * r * np.cos(c), r * np.sin(c), (z0 + z1) / 2], turn(z=np.degrees(c) if s > 0 else -np.degrees(c)))
                d.dark("gun-0", move(box((-0.004, -r * 0.145, -(z1 - z0) / 2), (0.004, r * 0.145, (z1 - z0) / 2)), at))
    mg = pivot + [0.42, 0.0, 0.0]
    d.small(mg, 0, (0, 0, 0.62), (-6, 15), charge=54)
    d.add("gun-1", move(rod((0, 0, 0.0), (0, 0, 0.62), 0.016, 7), frame(mg)), colour=DARK, material="metal")

    wheels = [("c-road", 0.455, z, 0.365, [(0.02, 0.20), (0.40, 0.20)]) for z in np.linspace(-2.95, 2.95, 8)]
    d.running(0.95, 1.04, 0.62, 0.09, 0.16, [*wheels, ("c-idle", 0.72, 3.62, 0.31, [(0.21, 0.20)]), ("c-drive", 0.72, -3.60, 0.33, [(0.09, 0.44)])], slack=0.02)
    d.inside("engine", (-0.6, 0.55, -3.5), (0.6, 1.4, -2.2), cylinders=12, cylinderDisplacement=3.24)
    d.inside("ammo", (0.15, 0.55, 1.6), (0.85, 1.05, 2.6))
    d.inside("ammo", (-0.6, 1.8, -1.2), (0.6, 2.2, -0.8), "turret-0")
    d.inside("fuel", (-0.85, 0.55, 1.6), (-0.25, 1.1, 2.6))
    d.optic("turret-0", frame((0.40, 2.52, 0.18)))
    d.optic("hull", frame((-0.04, 1.66, 2.05)))
    return d


def strip(a, b, wide):
    """A strip of plate from one edge to the next, `wide` across."""
    (x, y0, z0), (_, y1, z1) = a, b
    return panel([(x, y0, z0), (x, y1, z1), (x + wide, y1, z1), (x + wide, y0, z0)], 0.014)
