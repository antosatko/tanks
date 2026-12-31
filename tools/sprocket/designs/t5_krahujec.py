"""Krahujec, the sparrowhawk: our own idea of the raptors at war. The first with sloping welded
plates and wheels as high as the belt, a broad six-sided turret and a long 57 mm gun."""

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
    d = Design("t5-krahujec", "Krahujec", 5, 12200, {"cylinders": 8, "cylinderDisplacement": 2.5, "tech": 0.72, "targetMaxRPM": 2600})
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

    z, deck = 0.20, h.deck
    # Six walls, low and as broad as the roof allows, a tail that balances the long gun.
    rp.turret(d, z, deck, 0.76, [(0.94, 0.42), (0.72, 0.60), (0.06, 0.86), (-0.56, 0.82), (-1.20, 0.52)], [(0.64, 0.34), (0.48, 0.46), (0.02, 0.62), (-0.52, 0.60), (-1.04, 0.42)], 0.52, plates(50, 30, 25, 14))
    pivot, top = np.array([0, deck + 0.29, z + 0.70]), deck + 0.54
    d.gun(pivot, 0, 57, 340, [(0.42, 0.064), (0.86, 0.060), (0.90, 0.049), (2.46, 0.037), (2.47, 0.047), (2.55, 0.047)], (-7, 22))
    rp.rolled(d, pivot, 0.36, 0.195, (0.44, 0.080), 50)
    rp.coaxial(d, pivot, 0.24, 0.02, 0.18, 0.46)
    mu.bow_gun(d, 2, 0.40, 1.20, h.bow(0.40, 1.20) - 0.03, k=1.0)
    mu.cupola(d, "turret-0", -0.27, top, z - 0.28, 0.235, 0.13, 7)
    mu.lid(d, "turret-0", 0.27, top, z - 0.24, 180, 0.20)
    d.model("turret-0", parts.ventilator(), frame((0.0, top, z - 0.72)), 0.8)
    rp.scope(d, 0.22, top, z + 0.20, 0.75)
    rp.scope(d, -0.24, top, z + 0.20, 0.75)
    rp.lift(d, [(0.36, top - 0.01, z + 0.38), (0.34, top - 0.01, z - 0.90)], 0.05)
    for s in (-1, 1):
        seat = d.seat("turret-0", (s * 3, deck + 0.33, z + 0.22), (-s, 0, 0), (0, 1, 0))  # Ports for a pistol.
        d.add("turret-0", move(lathe([(0, 0), (0, 0.06), (0.025, 0.05), (0.04, 0.025), (0.04, 0)], "y", 10), seat))
        d.add("turret-0", pipe([d.hit("turret-0", (s * 3, deck + 0.42, z + q), (-s, 0, 0))[0] + [s * e, 0, 0] for q, e in ((-0.52, 0), (-0.52, 0.05), (-0.98, 0.05), (-0.98, 0))], 0.012, 5))
    # A bin on the tail for what does not fit inside.
    d.add("turret-0", box((-0.38, deck + 0.17, z - 1.42), (0.38, deck + 0.40, z - 1.12), 0.96), box((-0.39, deck + 0.40, z - 1.43), (0.39, deck + 0.418, z - 1.11)), *[box((x - 0.02, deck + 0.33, z - 1.44), (x + 0.02, deck + 0.42, z - 1.42)) for x in (-0.2, 0.2)])
    d.model("turret-0", parts.antenna(), frame((0.34, top, z - 0.74)), 0.85)
    rp.roundel(d, deck + 0.26, z - 0.24, 0.20)

    h.run(d, 0.31, 0.055, (1.32, 0.59, -0.14, -0.87, -1.60), 0.350, (0.62, 1.94, 0.235), (0.63, -2.32, 0.265))
    d.inside("engine", (-0.44, 0.48, -2.10), (0.44, 1.20, -1.25), cylinders=8, cylinderDisplacement=2.5)
    d.inside("ammo", (0.38, 0.48, 0.1), (0.71, 0.95, 0.9))
    d.inside("ammo", (-0.30, 1.56, -0.78), (0.30, 1.80, -0.42), "turret-0")
    d.inside("fuel", (-0.71, 0.48, -1.0), (-0.40, 1.1, -0.35))
    d.optic("turret-0", frame((-0.27, 2.02, 0.08)))
    d.grow(1.13)  # It was drawn too small for its tier.
    return d
