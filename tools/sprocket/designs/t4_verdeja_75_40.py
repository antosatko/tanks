"""Verdeja 75/40: in 1945 the first Verdeja lost its turret and rear wall and got a 75 mm gun of Reinosa behind a
tall shield that is open above and behind.

7.1 t, 85 hp, the shield 10 mm; its barrel is 2.94 m long. The real gun swung 4.5 degrees each way and rose
from nearly level to 25: it gets 5 degrees of depression, the least our rules allow."""
import numpy as np

import mu_line as mu
import parts
import tvp_line as tvp
import verdeja_line as vj
from byhand import Design, frame, plates, turn
from hunter_line import BRASS, SEAT
from parts import DARK, STEEL
from shapes import box, drum, lathe, move, panel, pipe, rod

FRONT = -0.26  # Where the fighting compartment begins.
LEVELS = (vj.GUARD, 1.30, 1.56, 1.84, 2.00)
SLOT = 0.17


def shield(d):
    """One sheet bent round three sides: rows from below up, points from the right rear edge round to the left."""
    rows = []
    for y in LEVELS:
        t = (y - LEVELS[0]) / (LEVELS[-1] - LEVELS[0])
        w, f, c = 0.95 - 0.25 * t, -0.16 - 0.19 * t, 0.16
        rear = np.interp(y, (1.03, 1.30, 1.56, 1.84, 2.00), (-1.72, -1.53, -1.34, -1.09, -0.98))
        half = [(w, rear), (w, (rear + f) / 2), (w, f - c), (w - c * 0.10, f - c * 0.5), (w - c * 0.35, f - c * 0.16), (w - c, f), (SLOT, f)]
        rows.append([(x, y, z) for x, z in half] + [(-x, y, z) for x, z in half[::-1]])
    n, faces = len(rows[0]), []
    for i in range(len(rows) - 1):
        for k in range(n - 1):
            if k != n // 2 - 1 or LEVELS[i] >= 1.84:  # The gun's hole is below.
                faces.append([i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k])
    d.solid("hull", np.array(rows).reshape(-1, 3), faces, 10, smooth=32)
    for s in (slice(0, 1), slice(-1, None)):  # Edges rolled over.
        line = [row[s][0] for row in rows]
        d.add("hull", *[rod(a, b, 0.010, 5) for a, b in zip(line, line[1:])])
    d.add("hull", *[rod(a, b, 0.010, 5) for a, b in zip(rows[-1], rows[-1][1:])])
    for s in (-1, 1):
        d.bolts("hull", *[(s * 0.945, 1.06, z) for z in np.linspace(-1.60, -0.40, 9)], size=0.015, high=0.011, out=(s, 0, 0))
        low, high = (s * (SLOT + 0.02), 1.19, -0.19), (s * (SLOT + 0.02), 1.84, -0.318)
        d.add("hull", rod(low, high, 0.018, 6))
    # The sight's window, left of the gun, with its flap.
    at, n = d.hit("hull", (-0.38, 1.78, 6), (0, 0, -1))
    d.dark("hull", box(at - [0.055, 0.075, 0.006], at + [0.055, 0.075, 0.006]))
    d.add("hull", *[box(at + [x - 0.008, -0.085, -0.01], at + [x + 0.008, 0.085, 0.012]) for x in (-0.063, 0.063)], box(at + [-0.07, 0.075, -0.01], at + [0.07, 0.092, 0.045]))


def piece(d):
    """The gun, its cradle on a pedestal, and what its crew turns and pulls."""
    pivot = np.array([0.0, 1.60, -0.62])
    at, end = frame(pivot), 2.84
    d.gun(pivot, -1, 75, 240, [(-0.10, 0.100), (0.62, 0.096), (0.63, 0.082), (1.20, 0.074), (1.21, 0.066), (end - 0.24, 0.052), (end - 0.23, 0.060), (end, 0.060)], (-5, 25), (-4.5, 4.5))
    brake = lathe([(end - 0.24, 0), (end - 0.24, 0.066), (end - 0.20, 0.090), (end - 0.04, 0.090), (end, 0.072), (end, 0.040), (end - 0.02, 0)], "z", 8)
    d.add("gun-0", move(brake, at))
    d.dark("gun-0", *[move(box((s * 0.084 - 0.006, -0.045, end - 0.165), (s * 0.084 + 0.006, 0.045, end - 0.065)), at) for s in (-1, 1)], move(drum(0.038, end - 0.004, end + 0.003, "z", 12), at))
    # Breech, cradle, recoil cylinders below; springs that carry the muzzle's weight.
    d.add("gun-0", move(box((-0.130, -0.130, -0.47), (0.130, 0.125, -0.08), 0.97), at), move(box((-0.095, -0.215, -0.50), (0.095, -0.115, 0.58)), at), *[move(rod((x, -0.165, 0.55), (x, -0.165, 1.24), 0.042, 9), at) for x in (-0.045, 0.045)], move(box((-0.10, -0.215, 1.20), (0.10, -0.075, 1.245)), at), *[move(box((-0.108, -0.14, z), (0.108, 0.045, z + 0.04)), at) for z in (0.16, 0.50)])
    d.add("gun-0", move(box((-0.065, -0.075, -0.485), (0.065, 0.135, -0.455)), at), move(rod((0.12, 0.05, -0.36), (0.26, 0.13, -0.42), 0.014, 6), at), colour=STEEL, material="metal")
    d.add("gun-0", *[move(box((s * 0.20 - 0.006, -0.12, -0.82), (s * 0.20 + 0.006, 0.09, -0.20)), at) for s in (-1, 1)], move(rod((-0.17, 0, 0), (0.17, 0, 0), 0.045, 10), at))
    arc = [(0.34 * np.sin(a), -0.34 * np.cos(a)) for a in np.radians(np.linspace(-65, 30, 9))]
    d.add("gun-0", *[move(rod((-0.145, y, z), (-0.145, q, w), 0.018, 5), at) for (z, y), (w, q) in zip(arc, arc[1:])], colour=STEEL, material="metal")
    d.add("hull", *[panel([(s * 0.155, 1.18, -0.84), (s * 0.155, 1.18, -0.38), (s * 0.155, 1.64, -0.55), (s * 0.155, 1.64, -0.69)][::s], 0.02) for s in (-1, 1)], *[panel([(s * 0.175, 1.18, -0.84), (s * 0.175, 1.18, -0.38), (s * 0.175, 1.64, -0.55), (s * 0.175, 1.64, -0.69)][::-s], 0.02) for s in (-1, 1)])
    d.add("hull", move(lathe([(vj.FLOOR, 0), (vj.FLOOR, 0.30), (vj.FLOOR + 0.05, 0.28), (vj.FLOOR + 0.10, 0.17), (1.10, 0.15), (1.12, 0.24), (1.19, 0.24), (1.19, 0)], "y", 16), frame((0, 0, pivot[2]))))
    for s in (-1, 1):
        d.add("hull", rod((s * 0.215, 1.20, -0.50), (s * 0.215, 1.66, -0.36), 0.032, 8), rod((s * 0.215, 1.60, -0.38), (s * 0.215, 1.80, -0.32), 0.018, 6))
    for x, y, z, way in ((-0.40, 1.36, -0.84, 0), (-0.34, 1.50, -0.56, 90)):  # Hand wheels, both on the gunner's left.
        hub = frame((x, y, z), turn(y=way))
        d.add("hull", move(lathe([(0, 0.078), (0, 0.096), (0.016, 0.096), (0.016, 0.078), (0, 0.078)], "z", 14), hub), *[move(rod((-0.085 * np.cos(a), -0.085 * np.sin(a), 0.008), (0.085 * np.cos(a), 0.085 * np.sin(a), 0.008), 0.008, 4), hub) for a in (0.3, 1.35, 2.4)], rod((x, y, z), (-0.16, y - 0.04, -0.62), 0.014, 5), colour=DARK, material="metal")
    scope = frame((-0.34, 1.80, -0.60))
    d.add("hull", move(box((-0.045, -0.06, -0.06), (0.045, 0.06, 0.06)), scope), move(drum(0.026, -0.14, 0.20, "z", 9), scope), rod((-0.34, 1.76, -0.60), (-0.19, 1.60, -0.60), 0.018, 6), colour=DARK, material="metal")
    d.optic("hull", scope)


def build():
    d = Design("t4-verdeja-75-40", "Verdeja 75/40", 4, 7100, vj.FORD)
    # The hull of the first Verdeja; behind the driver only its floor and sides are left.
    vj.prism(d, [(FRONT, vj.FLOOR), (vj.STERN, vj.FLOOR), (vj.STERN, 0.50), (-1.45, vj.LOW), *vj.NOSE, (FRONT, vj.DECK)], vj.TUB, plates(25, 15, 15, 10, 7))
    for s in (-1, 1):
        x0, x1 = mu.span(s, vj.TUB - 0.016, vj.TUB)
        d.loft("hull", [[(x, y, z) for z, y in ((vj.STERN, vj.FLOOR - 0.01), (FRONT, vj.FLOOR - 0.01), (FRONT, vj.GUARD + 0.01), (vj.STERN, vj.GUARD + 0.01))] for x in (x0, x1)], 15)
        # What was the rear wall: a flange, and a shelf from the hull's side out to the shield's foot.
        d.add("hull", box((min(s * 0.58, s * vj.TUB), vj.FLOOR, vj.STERN), (max(s * 0.58, s * vj.TUB), 0.96, vj.STERN + 0.015)), box((min(s * 0.72, s * 0.95), vj.GUARD - 0.012, -1.70), (max(s * 0.72, s * 0.95), vj.GUARD + 0.004, -0.30)))
    shield(d)
    piece(d)

    # The tailgate with its step, a hook to tow the trailer with the other 24 rounds.
    d.loft("hull", [[(x, y, z) for z, y in ((vj.STERN - 0.012, 0.50), (vj.STERN + 0.003, 0.50), (vj.STERN + 0.003, 0.86), (vj.STERN - 0.012, 0.86))] for x in (-0.42, 0.42)], 10, base=False)
    d.add("hull", box((-0.36, 0.49, vj.STERN - 0.26), (0.36, 0.505, vj.STERN - 0.01)), *[rod((s * 0.34, 0.50, vj.STERN - 0.24), (s * 0.34, 0.70, vj.STERN - 0.01), 0.010, 5) for s in (-1, 1)], *[box((s * 0.34 - 0.04, 0.83, vj.STERN - 0.03), (s * 0.34 + 0.04, 0.89, vj.STERN + 0.02)) for s in (-1, 1)])
    d.model("hull", parts.tow_hook(), frame((0, 0.66, vj.STERN - 0.012), turn(y=180)), 0.6)
    for s in (-1, 1):
        d.model("hull", parts.tail_light(), frame((s * 0.67, 0.90, vj.STERN), turn(y=180)), 0.9)
        # A seat that folds to the wall, and four rounds in a rack above it.
        d.add("hull", box((min(s * 0.40, s * 0.72), 0.86, -1.42), (max(s * 0.40, s * 0.72), 0.89, -1.08)), rod((s * 0.44, 0.86, -1.25), (s * 0.72, 0.66, -1.25), 0.014, 5))
        d.add("hull", box((min(s * 0.41, s * 0.71), 0.89, -1.41), (max(s * 0.41, s * 0.71), 0.94, -1.09), 0.94), colour=SEAT)
        for k in range(4):
            shell = frame((s * (0.845 - 0.012 * k), 1.10 + 0.098 * k, -0.98))
            d.add("hull", move(lathe([(-0.30, 0), (-0.30, 0.044), (-0.28, 0.040), (0.12, 0.039), (0.12, 0)], "z", 9), shell), colour=BRASS, material="metal")
            d.add("hull", move(lathe([(0.12, 0), (0.12, 0.037), (0.22, 0.030), (0.32, 0.006), (0.32, 0)], "z", 9), shell), colour=(0.13, 0.15, 0.10))
        d.add("hull", *[box((min(s * 0.77, s * 0.84), 1.04, z - 0.012), (max(s * 0.77, s * 0.84), 1.43, z + 0.012)) for z in (-1.20, -0.90)])
    # The fuel, in one tank behind the driver.
    d.add("hull", box((0.28, vj.FLOOR, -0.62), (0.73, 1.08, FRONT - 0.005)), move(drum(0.045, 0, 0.03, "y", 10), frame((0.62, 1.08, -0.50))))

    vj.guards(d, vj.TUB, vj.tail_line(0.65, -1.92, 0.355, 0.95, vj.GUARD))
    vj.duct(d, 0.00, 0.26, vj.DECK, vj.TUB)
    vj.crew_front(d)
    vj.nose(d, 0.70, vj.TUB, (1.42, 1.86))
    # The rest for the barrel, folded down on the nose so that it is out of the gun's way.
    d.add("hull", *[pipe([(s * 0.20, vj.DECK + 0.01, 0.99), (s * 0.14, 1.085, 1.30), (0.0, 1.060, 1.62)], 0.017, 6) for s in (-1, 1)], *[box((s * 0.20 - 0.03, vj.DECK - 0.015, 0.955), (s * 0.20 + 0.03, vj.DECK + 0.035, 1.015)) for s in (-1, 1)], move(lathe([(-0.02, 0.060), (-0.02, 0.080), (0.02, 0.080), (0.02, 0.060), (-0.02, 0.060)], "y", 12), frame((0, 1.060, 1.69))))
    d.bolts("hull", *[(s * vj.TUB, 1.10, q) for s in (1,) for q in np.linspace(0.05, 0.85, 7)], size=0.014, high=0.010, out=(1, 0, 0))
    d.bolts("hull", *[(-vj.TUB, 1.10, q) for q in np.linspace(0.05, 0.85, 7)], size=0.014, high=0.010, out=(-1, 0, 0))
    vj.silencer(d, 0.30, 0.84)
    tvp.signs(d, "spain", 1.42, -0.72, (0.24, 0.16), "hull", 0.006)

    vj.first_gear(d)
    d.inside("engine", (-0.66, 0.44, 0.30), (-0.04, 1.02, 1.15), cylinders=8, cylinderDisplacement=0.4525)
    d.inside("ammo", (0.76, 1.06, -1.28), (0.90, 1.44, -0.68))
    d.inside("ammo", (-0.90, 1.06, -1.28), (-0.76, 1.44, -0.68))
    d.inside("fuel", (0.28, 0.64, -0.62), (0.73, 1.06, -0.28))
    return d
