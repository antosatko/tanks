"""Krahujec, the sparrowhawk: our own idea of the raptors at war. The first with sloping welded
plates and wheels as high as the belt, a six-sided turret and a long 57 mm gun."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
from byhand import Design, frame, plates, turn
from parts import GLASS, RUST
from shapes import box, drum, lathe, move, pipe, rod


def build():
    # Wheels pressed from plain sheet, as large as the belt is high.
    rp.wheels(24, rp.plain)
    d = Design("t5-krahujec", "Krahujec", 5, 11000, {"cylinders": 8, "cylinderDisplacement": 2.5, "tech": 0.72, "targetMaxRPM": 2600})
    # One sloping plate ahead, right across; steep flanks.
    h = rp.Hull(0.76, 1.13, 0.40, 0.76, 1.00, 1.40, 2.40, -2.58, 1.55, 0.0, 0.22)
    h.shape(d, plates(48, 25, 20, 14, 10))
    mu.guards(d, 0.76, 1.19, 0.99, -2.40, 2.06, 0.05)
    slope = np.array([0, 1.55, 1.0])
    # The driver looks out of a hatch in the plate, left of a machine gun in a ball.
    at = h.spot(d, -0.36, 1.72)
    d.add("hull", move(box((-0.23, 0, -0.21), (0.23, 0.045, 0.21), 0.94), at), *[move(rod((x - 0.06, 0.03, 0.22), (x + 0.06, 0.03, 0.22), 0.022, 7), at) for x in (-0.13, 0.13)], *[move(box((x - 0.075, 0.04, 0.02), (x + 0.075, 0.105, 0.13), 0.85), at) for x in (-0.11, 0.11)])
    for x in (-0.11, 0.11):
        d.model("hull", [(move(box((x - 0.05, 0.060, -0.004), (x + 0.05, 0.088, 0.024)), frame((0, 0, 0))), GLASS, "glass")], at)
    d.add("hull", *[move(box((-0.075, 0, -0.085), (0.075, 0.045, 0.085), 0.94), h.spot(d, 0.06 + 0.165 * k, 2.04)) for k in range(-2, 3)], *[move(box((-0.02, 0.04, -0.05), (0.02, 0.10, 0.05), 0.5), h.spot(d, 0.06 + 0.165 * k, 2.04)) for k in range(-2, 3)], colour=rp.LINK, material="metal")
    d.model("hull", parts.headlight(0.09, 0.14), frame((-0.94, 1.0, 1.72)))
    d.model("hull", parts.headlight(0.06, 0.12), frame((0.94, 1.0, 1.72)))
    for s in (-1, 1):
        d.model("hull", parts.tow_hook(), frame((s * 0.48, 0.72, 2.37), turn(x=8)), 0.45)
        d.model("hull", parts.tow_loop(0.08), frame((s * 0.48, 0.72, h.tail + 0.02), turn(y=180)), 0.8)
        # Pipes straight out of the tail, in armoured collars.
        seat = d.seat("hull", (s * 0.35, 1.16, h.tail - 2), (0, 0, 1), (0, 1, 0))
        d.add("hull", move(lathe([(0, 0), (0, 0.115), (0.05, 0.10), (0.05, 0)], "y", 14), seat))
        d.add("hull", rod(seat[:3, 3], seat[:3, 3] + [0, -0.07, -0.20], 0.055, 10), colour=RUST, material="metal")
        d.model("hull", parts.tail_light(), frame((s * 0.96, 1.04, h.tail + 0.05), turn(y=180)), 0.9)
        for z in (1.10, 0.0):  # Rails to hold on by.
            d.add("hull", pipe([d.hit("hull", (s * 4, 1.28, z + q), (-s, 0, 0))[0] + [s * e, 0, 0] for q, e in ((0.20, 0), (0.20, 0.06), (-0.20, 0.06), (-0.20, 0))], 0.012, 5))
    # Fuel in drums along the flanks behind.
    for s in (-1, 1):
        for z in (-0.86, -1.62):
            at = frame((s * 1.17, 1.17, z))
            d.add("hull", move(lathe([(-0.33, 0), (-0.33, 0.125), (-0.31, 0.14), (0.31, 0.14), (0.33, 0.125), (0.33, 0)], "z", 16), at), *[move(drum(0.147, k - 0.018, k + 0.018, "z", 16), at) for k in (-0.18, 0.18)])
    h.engine(d, -1.20, 0.25, False)
    d.model("hull", parts.shovel_and_axe(), frame((0.96, 1.0, 0.95)), 0.85)

    z, deck = 0.12, h.deck
    # Six walls, high and narrow, a short tail.
    rp.turret(d, z, deck, 0.65, [(0.78, 0.33), (0.60, 0.47), (0.05, 0.68), (-0.45, 0.65), (-0.96, 0.40)], [(0.60, 0.28), (0.46, 0.39), (0.03, 0.53), (-0.42, 0.51), (-0.84, 0.32)], 0.60, plates(50, 30, 25, 14))
    pivot, top = np.array([0, deck + 0.33, z + 0.60]), deck + 0.62
    d.gun(pivot, 0, 57, 340, [(0.40, 0.060), (0.80, 0.058), (0.84, 0.048), (2.44, 0.036), (2.45, 0.045), (2.52, 0.045)], (-7, 22))
    rp.rolled(d, pivot, 0.30, 0.20, (0.42, 0.075), 50)
    rp.coaxial(d, pivot, 0.21, 0.02, 0.18, 0.46)
    mu.bow_gun(d, 2, 0.40, 1.20, h.bow(0.40, 1.20) - 0.03, k=1.0)
    mu.cupola(d, "turret-0", -0.20, top, z - 0.22, 0.25, 0.20, 6)
    mu.lid(d, "turret-0", 0.25, top, z - 0.14, 180, 0.19)
    d.model("turret-0", parts.ventilator(), frame((0.10, top, z + 0.26)), 0.75)
    for s in (-1, 1):
        seat = d.seat("turret-0", (s * 3, deck + 0.36, z + 0.20), (-s, 0, 0), (0, 1, 0))  # Ports for a pistol.
        d.add("turret-0", move(lathe([(0, 0), (0, 0.06), (0.025, 0.05), (0.04, 0.025), (0.04, 0)], "y", 10), seat))
        d.add("turret-0", pipe([d.hit("turret-0", (s * 3, deck + 0.48, z + q), (-s, 0, 0))[0] + [s * e, 0, 0] for q, e in ((-0.08, 0), (-0.08, 0.05), (-0.42, 0.05), (-0.42, 0))], 0.012, 5))
    d.model("turret-0", parts.antenna(), frame((0.22, top, z - 0.68)), 0.85)
    rp.roundel(d, deck + 0.28, z - 0.26, 0.20)

    h.run(d, 0.31, 0.055, (1.32, 0.59, -0.14, -0.87, -1.60), 0.350, (0.62, 1.94, 0.235), (0.63, -2.32, 0.265))
    d.inside("engine", (-0.44, 0.48, -2.10), (0.44, 1.20, -1.25), cylinders=8, cylinderDisplacement=2.5)
    d.inside("ammo", (0.38, 0.48, 0.1), (0.71, 0.95, 0.9))
    d.inside("ammo", (-0.28, 1.60, -0.72), (0.28, 1.85, -0.42), "turret-0")
    d.inside("fuel", (-0.71, 0.48, -1.0), (-0.40, 1.1, -0.35))
    d.optic("turret-0", frame((-0.20, 2.12, 0.0)))
    return d
