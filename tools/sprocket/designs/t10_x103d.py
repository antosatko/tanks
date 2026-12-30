"""X103D, after its sheet and one picture: a Polish heavy of 73 t with a 140 mm gun."""

import numpy as np

import parts
from byhand import SHAPED, Design, dished, frame, on, plates, toothed, turn, twin
from fittings import cans, links, smoke, tarp
from parts import CANVAS, DARK, HOLE, RUST, STEEL, WOOD
from shapes import TAU, box, drum, join, lathe, move, panel, pipe, rod

CRATE, NET = (0.60, 0.50, 0.33), (0.36, 0.30, 0.20)


def crate(d, x0, x1, y, z0, z1, high):
    """A wooden box with bands and a rope handle."""
    d.add("hull", box((x0, y, z0), (x1, y + high, z1)), colour=CRATE)
    d.add("hull", *[box((x0 - 0.012, y + high * k, z0 - 0.012), (x1 + 0.012, y + high * k + 0.035, z1 + 0.012)) for k in (0.12, 0.72)], colour=WOOD)
    d.add("hull", *[box((x0 - 0.008, y - 0.0, z - 0.02), (x1 + 0.008, y + high + 0.010, z + 0.02)) for z in (z0 + (z1 - z0) * 0.25, z0 + (z1 - z0) * 0.75)], colour=DARK, material="metal")


def build():
    SHAPED.update({"x1-road": dished(False, 10, 0.24, ((0.93, 0.80), (0.86, 0.45), (0.46, 0.55))), "x1-idle": dished(False, 0, 0.22, ((0.92, 0.85), (0.80, 0.40), (0.40, 0.5))), "x1-drive": toothed(0)})
    d = Design("t10-x103d", "X103D", 10, 73310, {"cylinders": 22, "cylinderDisplacement": 2.0, "tech": 1.0, "targetMaxRPM": 3500})

    # Hull 7.74 m by 2.25 m by 1.23 m, its bow drawn out to a keel in the middle.
    def ring(z, low, waist, side, top, wide, keel=0.0):
        half = [(0, low, 1), (0.95, low, 0.1), (1.125, waist, 0), (1.125, side, 0), (wide, top, 0.15), (0, top, 1)]
        return [(x, y, z + keel * k) for x, y, k in half] + [(-x, y, z + keel * k) for x, y, k in half[-2:0:-1]]
    d.loft("hull", [ring(-3.86, 1.00, 1.08, 1.50, 1.70, 1.05), ring(-3.45, 0.65, 0.80, 1.53, 1.80, 1.05), ring(-2.9, 0.65, 0.80, 1.53, 1.86, 1.05), ring(2.05, 0.65, 0.80, 1.53, 1.84, 1.05),
                    ring(2.85, 0.65, 0.80, 1.52, 1.74, 0.98), ring(3.45, 0.68, 0.84, 1.36, 1.50, 1.00, 0.12), ring(3.86, 1.04, 1.06, 1.12, 1.22, 1.05, 0.34)], plates(165, 90, 70, 40, 25))
    # Mudguards over the tracks, with a skirt that arches up over the wheels.
    top = [(-4.10, 1.08), (-4.02, 1.30), (-3.84, 1.45), (-3.55, 1.53), (3.45, 1.53), (3.85, 1.47), (4.12, 1.32), (4.28, 1.10), (4.32, 0.94)]
    line = [(-4.10, 1.08), (-4.0, 1.07), (-3.0, 1.07), (-2.0, 1.25), (1.35, 1.25), (3.0, 0.98), (4.32, 0.94)]
    x = 2.02
    for (z0, y0), (z1, y1) in zip(top, top[1:]):
        d.add("hull", panel([(1.10, y0, z0), (1.10, y1, z1), (x, y1, z1), (x, y0, z0)], 0.014), both=True)
    marks_ = sorted({*[z for z, _ in top], *[z for z, _ in line]})
    at = lambda what, z: np.interp(z, *np.array(what).T)  # noqa: E731
    for a, b in zip(marks_, marks_[1:]):
        face = [(x, at(line, a), a), (x, at(top, a), a), (x, at(top, b), b), (x, at(line, b), b)]
        face = [p for i, p in enumerate(face) if i == 0 or np.linalg.norm(np.subtract(p, face[i - 1])) > 1e-3]
        if len(face) > 2:
            d.add("hull", panel(face, 0.014), both=True)
    d.bolts("hull", *[(x, 1.495, z) for z in np.linspace(-3.6, 3.5, 36)], size=0.013, out=(1, 0, 0), both=True)

    # What the guards carry: bins ahead, a row of boxes, crates, silencers, logs and rolls.
    d.block("hull", (1.13, 1.53, 1.98), (1.94, 1.78, 2.95), 4, both=True, taper=(0, 0.04, 0, 0.26))
    d.add("hull", pipe([(1.55, 1.775, 2.28), (1.55, 1.81, 2.28), (1.55, 1.81, 2.48), (1.55, 1.775, 2.48)], 0.009, 4), box((1.13, 1.772, 2.60), (1.93, 1.79, 2.63)), both=True)
    for z0, z1 in ((-0.30, 0.18), (0.22, 0.74), (0.78, 1.24)):
        d.block("hull", (1.13, 1.53, z0), (1.86, 1.745, z1), 4, both=True)
        d.add("hull", box((1.12, 1.745, z0 - 0.01), (1.875, 1.762, z1 + 0.01)), *[box((1.86, 1.62, z), (1.875, 1.70, z + 0.04)) for z in (z0 + 0.10, z1 - 0.14)], both=True)
    crate(d, 1.16, 1.90, 1.535, 1.30, 1.92, 0.26)
    crate(d, -1.90, -1.16, 1.535, 1.30, 1.92, 0.26)
    crate(d, 1.18, 1.97, 1.535, -1.95, -1.30, 0.42)
    d.add("hull", pipe([(1.98, 1.72, -1.72), (2.0, 1.86, -1.68), (2.0, 1.86, -1.57), (1.98, 1.72, -1.53)], 0.012, 5), colour=CANVAS)
    d.model("hull", cans(3), frame((-1.52, 1.535, -1.62)), 1.0)
    for s in (-1, 1):
        d.add("hull", move(lathe([(-1.35, 0), (-1.35, 0.05), (-1.13, 0.05), (-1.12, 0.12), (-1.08, 0.135), (-0.05, 0.135), (0, 0.12), (0, 0)], "z", 16), frame((s * 1.32, 1.72, -2.55))), colour=(0.36, 0.33, 0.31), material="metal")
        d.dark("hull", move(drum(0.036, 0, 0.006, "z", 10), frame((s * 1.32, 1.72, -3.906))))
        d.add("hull", *[box((s * 1.32 - 0.10, 1.53, z - 0.02), (s * 1.32 + 0.10, 1.62, z + 0.02)) for z in (-3.45, -2.75)])
        # Canvas rolled behind the guards.
        roll = [(-0.44, 0), (-0.43, 0.10), (-0.38, 0.145), (-0.15, 0.155), (0.0, 0.14), (0.18, 0.155), (0.38, 0.14), (0.43, 0.10), (0.44, 0)]
        d.add("hull", move(lathe(roll, "x", 11, 60), frame((s * 1.56, 1.30, -4.14)), (1, 1.2, 0.95)), colour=(0.44, 0.37, 0.26))
        d.add("hull", *[move(drum(0.158, k - 0.014, k + 0.014, "x", 11), frame((s * 1.56, 1.30, -4.14)), (1, 1.22, 0.97)) for k in (-0.24, 0.26)], colour=CRATE)
        # The ladder on the side.
        d.add("hull", *[box((min(s * 2.03, s * 2.06), 0.98, z - 0.025), (max(s * 2.03, s * 2.06), 1.66, z + 0.025)) for z in (-0.33, 0.29)], *[rod((s * 2.045, y, -0.33), (s * 2.045, y, 0.29), 0.018, 6) for y in (1.05, 1.24, 1.50)])
        d.paste("hull", "szachownica", (s * 2.02, 1.19, 3.80), (0.32, 0.40), (s, 0, 0))
        # Lamps in guards and spare links on either cheek of the bow.
        lamp = d.seat("hull", (s * 0.86, 4, 3.05), (0, -1, 0))
        d.model("hull", parts.guarded_light(), frame(lamp[:3, 3] - [0, 0.02, 0]), 1.15)
        for k in (0, 1):
            seat = d.seat("hull", (s * (0.72 - 0.02 * k), 4, 3.42 + 0.21 * k), (0, -1, 0), (1, 0, s * -0.22))
            d.model("hull", links(4, 0.19, 0.155), seat)
    d.add("hull", *[move(drum(0.085, -0.45, 0.45, "z", 9), frame((1.62 + 0.19 * k, 1.63, -2.95))) for k in (0, 1)], colour=(0.33, 0.24, 0.16))
    d.add("hull", *[box((1.52, 1.53, z - 0.018), (1.92, 1.725, z + 0.018)) for z in (-3.2, -2.7)], colour=CRATE)
    d.add("hull", move(drum(0.13, -0.18, 0.18, "z", 12), frame((1.74, 1.67, -2.25))))
    for s, y in ((1, 0), (-1, 0)):  # Cables along the guards.
        z = np.linspace(-1.1, 0.95, 11) if s > 0 else np.linspace(-3.2, 1.0, 17)
        wave = 0.05 * np.sin(np.linspace(0, TAU * (0.5 if s > 0 else 0.15), len(z)))
        d.add("hull", *[pipe([(s * (1.93 - abs(w) * 0 + k * (0.012 + abs(w) * 0.4)), 1.775 if -0.32 < q < 1.26 else 1.55, q) for q, w in zip(z, wave)], 0.011, 5) for k in (-1, 1)], colour=(0.55, 0.55, 0.52), material="metal")

    # The bow: ribs that turn shells, the driver's block, the cable under the keel.
    for z, w, h in ((2.95, 0.52, 0.05), (3.32, 0.36, 0.045), (3.68, 0.12, 0.03)):
        seat = d.seat("hull", (0.0, 4, z), (0, -1, 0))
        d.add("hull", move(box((-w, -0.02, -0.035), (w, h, 0.035)), seat), colour=(0.10, 0.11, 0.10))
    front = lambda x_, y: d.hit("hull", (x_, y, 7), (0, 0, -1))[0] + [0, 0, 0.05]  # noqa: E731
    for r in (0.0, 0.055):
        d.add("hull", pipe([front(q, 0.955 - r - 0.05 * np.cos(q * 2.4)) for q in np.linspace(-0.70, 0.70, 9)], 0.017, 5), colour=DARK, material="metal")
        d.add("hull", *[pipe([front(s * q, 0.905 - r * s * 0.2) for q in (0.40, 0.70)], 0.022, 6) for s in (-1, 1)], colour=(0.60, 0.60, 0.58), material="metal")
    for s in (-1, 1):
        d.add("hull", box(front(s * 0.72, 0.89) - [0.045, 0.06, 0.03], front(s * 0.72, 0.89) + [0.045, 0.06, 0.05]), colour=(0.60, 0.60, 0.58), material="metal")
        d.add("hull", pipe([front(s * 0.92 - 0.04, 1.0), front(s * 0.92 - 0.04, 0.90), front(s * 0.92 + 0.04, 0.90), front(s * 0.92 + 0.04, 1.0)], 0.014, 5), colour=DARK, material="metal")

    # The deck and the rear plate.
    d.add("hull", box((-0.46, 1.84, 1.55), (0.46, 1.862, 2.0)), *[box((a - 0.24, 1.835, 1.98), (a + 0.24, 1.90, 2.07)) for a in (-0.5, 0.5)])
    for s in (-1, 1):
        d.model("hull", parts.slats(0.44, 0.24, -0.24, 0.04, 8), frame((s * 0.50, 1.855, -2.10)))
        d.model("hull", parts.slats(0.44, 0.24, -0.24, 0.04, 9), on((s * 0.50, 1.84, -2.68), (0, 1, -0.05)))
        seat = d.seat("hull", (s * 0.55, 4, -3.38), (0, -1, 0))
        d.add("hull", *[move(q, seat) for q in (lathe([(-0.01, 0), (-0.01, 0.19), (0.03, 0.17), (0.045, 0.10), (0.045, 0)], "y", 16), pipe([(-0.07, 0.04, 0), (-0.07, 0.075, 0), (0.07, 0.075, 0), (0.07, 0.04, 0)], 0.009, 4))])
        d.add("hull", box((s * 0.62 - 0.17, 0.92, -3.83), (s * 0.62 + 0.17, 1.28, -3.79)), box((s * 0.62 - 0.12, 1.02, -3.90), (s * 0.62 + 0.12, 1.18, -3.80), 0.8), box((s * 0.62 - 0.22, 1.38, -3.90), (s * 0.62 + 0.22, 1.49, -3.85)))
        d.block("hull", (min(s * 0.90, s * 1.12), 0.98, -3.98), (max(s * 0.90, s * 1.12), 1.34, -3.80), 10)
        d.model("hull", parts.tow_loop(0.07), frame((s * 1.0, 1.20, -3.98), turn(y=180)), 0.75)
        d.model("hull", parts.tail_light(), frame((s * 1.02, 1.44, -3.86), turn(y=180)), 1.2)
    d.add("hull", box((-0.25, 0.98, -3.90), (0.25, 1.47, -3.80)), *[box((-0.21, y, -3.915), (0.21, y + 0.045, -3.90)) for y in (1.32, 1.40)], move(lathe([(0, 0.13), (0.10, 0.15), (0.14, 0.15), (0.14, 0.10), (0.02, 0.10)], "z", 14), frame((0, 1.10, -3.88), turn(y=180))))
    d.dark("hull", move(drum(0.10, 0.02, 0.03, "z", 12), frame((0, 1.10, -3.88), turn(y=180))))
    d.add("hull", move(lathe([(0, 0), (0, 0.055), (0.05, 0.045), (0.09, 0.02), (0.16, 0.014), (0.16, 0)], "y", 8), frame((0, 1.81, -3.10))))
    d.add("hull", rod((0, 1.95, -3.10), (0, 3.80, -3.10), 0.007, 4, end=0.003), colour=DARK, material="metal")
    d.bolts("hull", *[(q, 1.745, -3.72) for q in np.linspace(-0.95, 0.95, 11)], *[(q, 1.866, -2.38) for q in np.linspace(-0.95, 0.95, 9)])

    # Turret: a cast wedge 5.06 m long, widest over the ring, drawn out round the gun.
    shell = [(-2.02, 2.44, 2.55, 2.74, 0.22, 0.36, 0.20), (-1.85, 2.24, 2.47, 2.96, 0.42, 0.68, 0.38), (-1.50, 2.06, 2.38, 3.05, 0.66, 0.99, 0.52), (-1.0, 1.95, 2.30, 3.075, 0.92, 1.24, 0.62), (-0.4, 1.90, 2.24, 3.07, 1.08, 1.41, 0.66),
             (0.3, 1.88, 2.20, 3.02, 1.16, 1.465, 0.60), (1.0, 1.88, 2.18, 2.91, 1.10, 1.42, 0.46), (1.7, 1.88, 2.18, 2.82, 0.88, 1.17, 0.35), (2.4, 1.92, 2.22, 2.73, 0.52, 0.76, 0.26), (2.85, 2.03, 2.32, 2.66, 0.30, 0.44, 0.20), (3.04, 2.14, 2.37, 2.60, 0.20, 0.31, 0.16)]
    d.cast("turret-0", shell, plates(235, 120, 80, 50, 40), 15, bulge=(0.24, 0.42))
    d.add("turret-0", drum(1.02, 1.84, 1.92, "y", 28))
    d.turret((0, 1.86, 0.10), 2.05)
    d.gun((0, 2.39, 2.92), 0, 140, 1150, [(0.0, 0.17), (0.14, 0.16), (0.20, 0.128), (1.2, 0.118), (4.50, 0.110), (4.54, 0.138), (5.50, 0.138), (5.54, 0.112), (5.92, 0.108), (5.95, 0.125), (6.42, 0.125)], (-6, 14))
    y, z = 2.39, 2.92
    d.add("gun-0", move(box((-0.13, -0.135, 0), (0.13, 0.135, 0.46), 1.0), frame((0, y, z + 5.955))), pipe([(0, y + 0.10, z + 0.35), (0, y + 0.155, z + 0.35), (0, y + 0.155, z + 0.62)], 0.012, 5))
    d.dark("gun-0", *[move(drum(0.062, -0.137, 0.137, "x", 10), frame((0, y, z + 5.955 + k))) for k in (0.10, 0.245, 0.385)][:3], move(drum(0.075, 0, 0.004, "z", 12), frame((0, y, z + 6.42))))
    # The rangefinder across the roof, a sight's box, the cooker of an antenna.
    d.add("turret-0", move(lathe([(-1.23, 0), (-1.23, 0.09), (-1.21, 0.108), (1.21, 0.108), (1.23, 0.09), (1.23, 0)], "x", 14), frame((0, 3.00, 0.10))), box((-0.74, 2.90, -0.08), (0.74, 3.075, 0.28), 0.86))
    d.dark("turret-0", *[box((s * 1.10 - 0.06, 2.95, 0.205), (s * 1.10 + 0.06, 3.05, 0.213)) for s in (-1, 1)])
    d.block("turret-0", (-0.62, 2.80, 0.20), (-0.40, 3.055, 1.35), 20, taper=(0, 0, 0, 0))
    d.dark("turret-0", box((-0.58, 2.96, 1.35), (-0.44, 3.03, 1.354)))
    d.add("turret-0", pipe([(0, 2.68, 2.50), (0, 2.80, 2.44), (0, 2.85, 2.52), (0, 2.80, 2.60), (0, 2.68, 2.54)], 0.018, 6))
    d.bolts("turret-0", *[(q, 3.055, 0.34) for q in np.linspace(-0.5, 0.5, 7)], *[(q, 3.08, -0.14) for q in np.linspace(-0.5, 0.5, 7)])
    # The rail round the rear, on struts.
    turns = np.radians(np.linspace(-232, 52, 23))
    rail = [(1.62 * np.cos(a), 2.78, -0.62 + 1.62 * np.sin(a)) for a in turns]
    d.add("turret-0", pipe(rail, 0.024, 6))
    for a in np.radians([-215, -172, -125, -90, -55, -8, 35]):
        far = np.array([1.62 * np.cos(a), 2.78, -0.62 + 1.62 * np.sin(a)])
        near, _ = d.hit("turret-0", far * [1, 0, 1] + [0, 2.58, 0], (-np.cos(a), 0, -np.sin(a)))
        d.add("turret-0", rod(near, far, 0.016, 5))
    for s in (-1, 1):
        seat = d.seat("turret-0", (s * 4, 2.25, 0.84), (-s, 0, 0), (0, 0, 1), 0.02)
        d.model("turret-0", smoke(), seat, 1.25)
        d.mark("turret-0", "szachownica", (s * 0.93, 2.46, 1.72), (0.48, 0.44), (s * 0.80, 0.52, 0.30))
        d.mark("turret-0", "swiss", (s * 0.86, 2.42, -1.60), (0.20, 0.20), (s * 0.80, 0.05, -0.60))
        hook = d.seat("turret-0", (s * 0.52, 5, -1.55), (0, -1, 0), (1, 0, 0), 0.01)
        d.add("turret-0", move(pipe([(0, 0, -0.07), (0, 0.10, -0.06), (0, 0.13, 0), (0, 0.10, 0.06), (0, 0, 0.07)], 0.016, 5), hook))
    d.add("turret-0", move(join(lathe([(0, 0), (0, 0.12), (0.20, 0.12), (0.22, 0.07), (0.34, 0.05), (0.34, 0)], "y", 12)), frame((-0.52, 2.83, -1.62))))
    d.add("turret-0", rod((-0.52, 3.15, -1.62), (-0.52, 4.80, -1.62), 0.009, 4, end=0.004), colour=DARK, material="metal")

    # The commander's own little turret with its machine gun.
    low, high = 3.04, 3.33
    face = [(0.47, -0.42), (0.52, -0.05), (0.42, 0.26), (0.18, 0.46)]
    ring8 = lambda k, y_: [(q * k, y_, -1.02 + w * k) for q, w in (*face, *[(-q, w) for q, w in face[::-1]])]  # noqa: E731
    d.loft("turret-1", [ring8(0.90, low), ring8(1.0, low + 0.09), ring8(0.60, high)], plates(60, 50, 40, 30))
    d.turret((0, 3.05, -1.02), 0.80, parent=0)
    d.add("turret-1", box((-0.20, high, -1.24), (0.20, high + 0.025, -0.94)), *[box((q - 0.05, high + 0.02, w - 0.03), (q + 0.05, high + 0.06, w + 0.03)) for q, w in ((0, -0.92), (0.13, -1.0), (-0.13, -1.0))], pipe([(-0.10, high + 0.02, -1.14), (-0.10, high + 0.06, -1.14), (0.10, high + 0.06, -1.14), (0.10, high + 0.02, -1.14)], 0.009, 4))
    d.small((0, 3.17, -0.58), 1, (0, 0, 0.98), (-8, 45), charge=100)
    d.add("gun-1", box((-0.06, 3.115, -0.66), (0.06, 3.225, -0.44), 0.8), rod((0, 3.17, -0.50), (0, 3.17, 0.12), 0.024, 7), rod((0, 3.17, 0.10), (0, 3.17, 0.40), 0.016, 7))

    drive = [("x1-drive", 0.90, -3.42, 0.42, [(0.12, 0.52)]), ("x1-idle", 0.98, 3.56, 0.37, [(0.10, 0.22), (0.45, 0.22)])]
    d.running(1.125, 1.165, 0.769, 0.085, 0.16, [*drive, *[("x1-road", 0.465, q, 0.38, [(0.08, 0.24), (0.45, 0.24)]) for q in (-2.82, -1.92, -1.05, -0.15, 0.75, 1.63, 2.72)], *[("x1-idle", 1.12, q, 0.10, [(0.12, 0.12)], True) for q in (-2.0, 0.2, 2.1)]], slack=0.06)
    d.inside("engine", (-0.60, 0.80, -3.1), (0.60, 1.60, -1.6), cylinders=22, cylinderDisplacement=2.0)
    d.inside("ammo", (-0.95, 0.75, 1.6), (-0.15, 1.35, 2.6))
    d.inside("ammo", (-0.55, 2.3, -1.6), (0.55, 2.75, -0.9), "turret-0")
    d.inside("fuel", (0.62, 0.8, -2.6), (1.05, 1.5, -1.5))
    d.optic("turret-0", frame((0.4, 3.0, 0.4)))
    d.optic("turret-0", frame((-0.51, 3.0, 1.30)))
    return d
