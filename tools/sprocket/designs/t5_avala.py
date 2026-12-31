"""Avala: our own idea of a Yugoslav medium. The bogies and guards of the Kosmaj under a hull
with a sloped bow, a longer gun, and a small turret with a machine gun on the great one's roof."""

import numpy as np

import mu_line as mu
import parts
import tvp_line as tvp
from byhand import Design, frame, mesh, on, plates, turn
from parts import DARK, GLASS
from shapes import box, drum, lathe, move, pipe, rod


def build():
    mu.wheels(16)
    d = Design("t5-avala", "Avala", 5, 20200, {"cylinders": 9, "cylinderDisplacement": 3.6, "tech": 0.65, "targetMaxRPM": 2300})
    skin = plates(52, 34, 28, 16, 12)
    side, y0, deck = 1.08, 1.30, 1.60
    d.loft("hull", [[(x, y, z) for z, y in [(2.42, 0.36), (2.94, 0.78), (2.94, 1.00), (2.06, deck), (-1.62, deck), (-1.62, 1.28), (-2.82, 1.28), (-2.82, 0.70), (-2.42, 0.36)]] for x in (-side, side)], skin)
    d.loft("hull", [[(x, y, z) for z, y in [(-1.60, 1.24), (-1.60, 1.63), (-2.08, 1.63), (-2.82, 1.40), (-2.82, 1.24)]] for x in (-0.82, 0.82)], skin)
    # Two hoods in the glacis for the driver and the gunner beside the driver.
    for s in (-1, 1):
        d.block("hull", (s * 0.56 - 0.31, 1.18, 1.70), (s * 0.56 + 0.31, 1.70, 2.46), 52, taper=(0.05, 0.05, 0.0, 0.16))
        at = frame((s * 0.56, 1.70, 1.98))
        d.add("hull", move(box((-0.22, 0, -0.20), (0.22, 0.016, 0.20)), at), move(mu.grip(0.09, 0.04, 0.008), at @ frame((0, 0.014, 0.08))), *[move(rod((x - 0.05, 0.018, -0.20), (x + 0.05, 0.018, -0.20), 0.018, 6), at) for x in (-0.14, 0.14)])
        d.bolts("hull", *[(s * 0.56 + x, 1.23, 2.452) for x in (-0.25, -0.1, 0.1, 0.25)], out=(0, 0.3, 1))
    mu.visor(d, on((-0.56, 1.50, 2.365), (0, 0.29, 0.957), (0, 1, 0)))

    # The turret: a drop drawn out behind into a bustle.
    z, top, low = 0.42, 2.20, 1.63
    half = [(1.52, 0.20), (1.47, 0.46), (1.34, 0.64), (1.08, 0.80), (0.74, 0.88), (0.36, 0.88), (-0.02, 0.83), (-0.40, 0.72), (-0.86, 0.60), (-0.98, 0.52), (-1.00, 0.20)]
    mu.walls(d, "turret-0", half, low, top, plates(60, 42, 34, 16), 0.95)
    d.add("turret-0", move(drum(0.80, 0, 0.05, "y", 28), frame((0, 1.59, z))))
    d.turret((0, 1.60, z), 1.50)
    mu.lid(d, "turret-0", -0.40, top, 0.62, 170)
    mu.hood(d, "turret-0", 0.0, top, 1.38, 0.86)
    d.model("turret-0", parts.ventilator(), frame((0.0, top, 0.30)), 0.8)
    for s in (-1, 1):  # Ports with a plug and a slit.
        at = d.seat("turret-0", (s * 4, 1.95, 0.48), (-s, 0, 0), (0, 1, 0))
        d.add("turret-0", move(box((-0.13, 0, -0.07), (0.13, 0.022, 0.07)), at), move(lathe([(0, 0), (0, 0.045), (0.03, 0.035), (0.03, 0)], "y", 10), at @ frame((0, 0.02, -0.035))))
        d.model("turret-0", [(box((-0.08, 0.020, 0.02), (0.08, 0.026, 0.036)), GLASS, "glass")], at)
        d.add("turret-0", pipe([d.hit("turret-0", (s * 4, 2.02, q), (-s, 0, 0))[0] + [s * e, 0, 0] for q, e in ((-0.02, 0), (-0.02, 0.05), (-0.50, 0.05), (-0.50, 0))], 0.012, 5))
    # A door in the bustle, a box hung behind it.
    d.block("turret-0", (-0.42, 1.74, -1.24), (0.42, 2.08, -0.97), 4, taper=(0.02, 0.02, 0.03, 0))
    d.add("turret-0", box((-0.44, 2.08, -1.24), (0.44, 2.10, -0.96)), *[box((q - 0.03, 1.73, -1.252), (q + 0.03, 2.10, -1.20)) for q in (-0.25, 0.25)])

    # The small turret on the right, with its own machine gun.
    c = np.array([0.40, top, 0.28])
    d.solid("turret-1", *mesh(move(lathe([(0.0, 0), (0.0, 0.31), (0.20, 0.30), (0.25, 0.24), (0.27, 0)], "y", 20, 60), frame(c))), 30, smooth=40)
    d.add("turret-1", move(lathe([(0, 0.31), (0, 0.36), (0.025, 0.355), (0.025, 0.31)], "y", 20), frame(c)))
    d.turret(c, 0.6, parent=0)
    for a in (75, 135, 180, 225, 285):
        here = frame(c, turn(y=a))
        d.add("turret-1", move(box((-0.075, 0.08, 0.28), (0.075, 0.16, 0.32)), here))
        d.model("turret-1", [(box((-0.05, 0.112, 0.318), (0.05, 0.128, 0.325)), GLASS, "glass")], here)
    mu.lid(d, "turret-1", c[0], c[1] + 0.265, c[2] - 0.03, 180, 0.19)

    # A 75 mm of 40 calibres with a swell at its mouth.
    pivot = np.array([0, 1.92, 1.56])
    mu.mantlet(d, 0, pivot, 60, 1.18)
    d.block("turret-0", (-0.225, 1.68, 1.38), (0.225, 2.175, 1.58), 60, base=True)
    d.gun(pivot, 0, 75, 420, [(0.12, 0.074), (0.55, 0.074), (0.60, 0.066), (2.30, 0.053), (2.33, 0.066), (2.52, 0.066), (2.55, 0.058)], (-6, 20))
    mu.trough(d, 0, pivot, 0.12, 1.45, 0.082, 0.062, 0.105)
    at = c + [0, 0.12, 0.29]
    d.small(at, 1, (0, 0, 0.55), (-10, 45), charge=40)
    d.add("gun-1", *[move(q, frame(at)) for q in (rod((0, 0, 0), (0, 0, 0.55), 0.014, 6), rod((0, 0, 0), (0, 0, 0.36), 0.027, 8), lathe([(-0.04, 0), (-0.04, 0.07), (0.02, 0.06), (0.05, 0.03), (0.05, 0)], "z", 10))], colour=DARK, material="metal")

    mu.bow_gun(d, 2, 0.56, 1.46, 2.36)

    # Bolts, eyes, a rail that breaks splashes on the glacis.
    glacis = np.array([0, 0.88, 0.60])
    for s in (-1, 1):
        d.bolts("hull", *[(s * side, 1.53, z) for z in np.linspace(-1.5, 1.95, 15)], *[(s * side, 0.80, z) for z in np.linspace(-2.6, 2.6, 15)], out=(s, 0, 0))
        d.bolts("hull", *[(s * (side - 0.05), deck, z) for z in np.linspace(-1.5, 1.6, 17)])
        d.bolts("hull", *[d.hit("hull", (s * (side - 0.05), 5, z), (0, -1, 0))[0] for z in np.linspace(2.15, 2.88, 6)], out=glacis)
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.78, 0.88, 2.94)), 0.8)
    d.bolts("hull", *[(x, 0.84, 2.94) for x in np.linspace(-1.0, 1.0, 14)], out=(0, 0, 1))
    seat = d.seat("hull", (0, 5, 2.70), (0, -1, 0))
    d.add("hull", move(box((-0.80, 0, -0.012), (0.80, 0.055, 0.012)), seat))
    mu.door(d, on((0, 0.56, 2.67), (0, -0.78, 0.63), (0, 1, 0.3)), 0.80, 0.14, 2)
    for row in range(2):  # Spare links between the hoods.
        for k in (-1, 0, 1):
            seat = d.seat("hull", (0.155 * k, 5, 2.18 + 0.19 * row), (0, -1, 0))
            d.add("hull", move(box((-0.07, 0, -0.08), (0.07, 0.045, 0.08), 0.92), seat), move(box((-0.02, 0.04, -0.05), (0.02, 0.10, 0.05), 0.5), seat), colour=(0.21, 0.18, 0.155), material="metal")

    mu.guards(d, side, 1.58, y0, -2.80, 2.88)
    mu.bins(d, side + 0.05, 1.53, y0, (1.05, 0.20), 0.38, 0.25)
    mu.drums(d, 1.33, y0, (-0.72, -1.42, -2.12), 0.165, 0.62)
    mu.lamps(d, 1.33, y0, 2.36)
    for s in (-1, 1):
        d.model("hull", parts.slats(0.34, 0.24, -0.24, 0.038, 12), on((s * 0.39, 1.527, -2.41), (0, 0.955, -0.297)))
    mu.door(d, on((0, 1.63, -1.84), (0, 1, 0)), 0.62, 0.19, 2)
    mu.door(d, on((0, deck, -1.10), (0, 1, 0)), 0.72, 0.30, 3)
    mu.cleaners(d, 0.95, 1.52, -2.80, 1.02, 0.120)
    mu.exhausts(d, 0.30, 1.605, -2.22)
    mu.cable(d, 1.02, -2.82, 0.62)
    mu.tail(d, 0.98, 1.18, -2.82)
    d.bolts("hull", *[(x, y, -2.82) for x in np.linspace(-1.0, 1.0, 12) for y in (0.76, 1.22)], out=(0, 0, -1))

    middle = (1.68, 0.56, -0.56, -1.68)
    mu.bogies(d, side, middle, 1.08)
    mu.gear(d, side, 0.44, middle, 1.08, (0.84, 2.64, 0.325), (0.84, -2.58, 0.315), [(1.05, z) for z in (1.68, 0.0, -1.68)])
    d.inside("engine", (-0.55, 0.48, -2.45), (0.55, 1.45, -1.50), cylinders=9, cylinderDisplacement=3.6, engineLayout="radial")
    d.inside("ammo", (0.50, 0.48, 0.5), (0.98, 1.0, 1.5))
    d.inside("ammo", (-0.45, 1.75, -0.85), (0.45, 2.0, -0.55), "turret-0")
    d.inside("fuel", (-0.98, 0.48, -1.3), (-0.60, 1.2, -0.6))
    d.optic("hull", frame((-0.56, 1.50, 2.36)))
    d.optic("turret-0", frame((0, 2.25, 0.88)))
    # The partisans' star on the turret, the flag on the bow and behind.
    tvp.signs(d, "partisan", 1.86, 0.92, (0.30, 0.30))
    tvp.sign(d, "yugoslavia", (0.0, 5, 2.83), (0, -1, 0), (0.30, 0.19), "hull", up=(0, 1, -1))
    tvp.sign(d, "yugoslavia", (0.80, 1.00, -6), (0, 0, 1), (0.21, 0.13), "hull")
    d.grow(1.04)  # Avala and Durmitor share one size.
    return d
