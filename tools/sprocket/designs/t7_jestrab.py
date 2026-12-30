"""Jestřáb, the goshawk: our own idea of the raptors just after the war. The bow is folded into
a beak, the turret cast round, and a 75 mm gun has a brake of two slots."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
from byhand import Design, frame, plates
from parts import CANVAS, DARK
from shapes import box, lathe, move, panel, pipe, rod


def build():
    rp.wheels(22)
    d = Design("t7-jestrab", "Jestřáb", 7, 22300, {"cylinders": 12, "cylinderDisplacement": 2.3, "tech": 0.88, "targetMaxRPM": 2700})
    h = rp.Hull(0.86, 1.36, 0.44, 0.84, 1.08, 1.49, 3.08, -3.04, 2.1, 0.45)
    h.shape(d, plates(85, 45, 32, 20, 15))
    h.wings(d, 2.44, -2.78)
    h.lamps(d, 0.085)
    h.driver(d, -0.37, 1.22)
    h.eyes(d, 0.95)
    h.engine(d, -1.38, wide=0.28)
    h.case(d, -1, 0.30, 1.05, 0.20)
    h.case(d, -1, -0.75, 0.15, 0.20)
    h.case(d, 1, -0.95, 0.40, 0.20)
    h.links(d, 1, (1.10, 0.93, 0.76, 0.59))
    h.rope(d, 1, -1.10, -2.55)
    # A splash rail that follows the beak, with a lock for the gun behind it.
    y = 1.17
    d.add("hull", *[panel([(0, y - 0.01, h.bow(0, y)), (s * 0.67, y - 0.01, h.bow(0.67, y)), (s * 0.67, y + 0.07, h.bow(0.67, y) + 0.01), (0, y + 0.07, h.bow(0, y) + 0.01)][::s], 0.014) for s in (-1, 1)])
    d.model("hull", parts.travel_lock(), h.spot(d, 0.20, 1.92), 1.3)
    # Skirts over the upper wheels, in three lengths a side.
    for s in (-1, 1):
        x = s * (h.out + 0.055)
        for a, b in ((2.05, 0.72), (0.69, -0.72), (-0.75, -2.35)):
            d.loft("hull", [[(q, 1.05, a), (q, 0.76, a - (0.16 if a > 2 else 0)), (q, 0.76, b + (0.16 if b < -2 else 0)), (q, 1.05, b)] for q in (x, x + s * 0.012)], 8, base=False)
            d.bolts("hull", *[(x + s * 0.012, 1.01, z) for z in np.linspace(a - 0.10, b + 0.10, 5)], size=0.016, high=0.012, out=(s, 0, 0))

    z, deck = 0.0, h.deck
    # The turret is cast in one piece, round as an egg cut flat below.
    e = deck + 0.02
    d.cast("turret-0", [(1.08, e + 0.04, e + 0.23, e + 0.42, 0.30, 0.38, 0.21), (0.80, e + 0.01, e + 0.21, e + 0.54, 0.52, 0.64, 0.31), (0.30, e, e + 0.20, e + 0.64, 0.75, 0.90, 0.43), (-0.25, e, e + 0.20, e + 0.67, 0.77, 0.93, 0.49), (-0.80, e + 0.02, e + 0.23, e + 0.65, 0.61, 0.82, 0.43), (-1.22, e + 0.09, e + 0.29, e + 0.57, 0.37, 0.57, 0.31), (-1.42, e + 0.18, e + 0.34, e + 0.48, 0.17, 0.33, 0.17)], plates(100, 60, 45, 20), bulge=(0.25, 0.70), belly=0.7)
    d.add("turret-0", move(lathe([(-0.03, 0), (-0.03, 0.79), (0.03, 0.79), (0.03, 0)], "y", 28), frame((0, deck, z))))
    d.turret((0, deck, z), 1.58)
    pivot, top = np.array([0, deck + 0.34, 0.66]), deck + 0.665
    d.gun(pivot, 0, 75, 470, [(0.68, 0.088), (1.10, 0.084), (1.15, 0.070), (3.05, 0.052), (3.06, 0.080), (3.45, 0.080)], (-6, 18))
    rp.mantlet(d, pivot, (0.06, 0.70), 0.36, 0.215, 100)
    rp.muzzle(d, pivot, 3.45, 0.080, 2)
    rp.coaxial(d, pivot, 0.22, 0.03, 0.36, 0.86)
    mu.cupola(d, "turret-0", -0.28, top - 0.02, z - 0.20, 0.265, 0.18, 8)
    mu.lid(d, "turret-0", 0.25, d.hit("turret-0", (0.12, 5, z - 0.24), (0, -1, 0))[0][1], z - 0.24, 180, 0.22)
    d.add("turret-0", move(lathe([(-0.10, 0), (-0.10, 0.25), (0.0, 0.24), (0.0, 0)], "y", 18), frame((0.25, d.hit("turret-0", (0.12, 5, z - 0.24), (0, -1, 0))[0][1], z - 0.24))))
    rp.scope(d, 0.22, top - 0.04, z + 0.30, 1.1)
    d.model("turret-0", parts.ventilator(), d.seat("turret-0", (0, 5, z - 0.80), (0, -1, 0)), 0.9)
    for s in (-1, 1):  # Rails along the casting.
        d.add("turret-0", pipe([d.hit("turret-0", (s * 3, deck + 0.44, z + q), (-s, 0, 0))[0] + [s * k, 0, 0] for q, k in ((0.42, 0), (0.42, 0.06), (0.05, 0.07), (0.05, 0))], 0.014, 5))
    # A rolled sheet tied round the back.
    d.add("turret-0", move(lathe([(-0.37, 0), (-0.37, 0.075), (-0.35, 0.095), (0.35, 0.095), (0.37, 0.075), (0.37, 0)], "x", 10), frame((0, deck + 0.42, z - 1.50))), colour=CANVAS)
    d.add("turret-0", *[move(lathe([(k - 0.014, 0), (k - 0.014, 0.10), (k + 0.014, 0.10), (k + 0.014, 0)], "x", 10), frame((0, deck + 0.42, z - 1.50))) for k in (-0.24, 0.24)], colour=DARK, material="metal")
    # A machine gun on the cupola's rim.
    gun = np.array([-0.28, top + 0.42, z + 0.14])
    d.small(gun, 0, (0, 0.01, 0.80), (-8, 55), (-180, 180), 60)
    d.add("gun-2", *[move(q, frame(gun)) for q in (box((-0.04, -0.05, -0.34), (0.04, 0.05, 0.08)), rod((0, 0.01, 0.06), (0, 0.01, 0.44), 0.026, 8), rod((0, 0.01, 0.42), (0, 0.01, 0.80), 0.014, 6), box((0.04, -0.05, -0.15), (0.16, 0.08, 0.03)))], colour=DARK, material="metal")
    d.add("turret-0", pipe([(-0.28, top + 0.12, z + 0.08), (-0.28, top + 0.24, z + 0.14), (-0.28, top + 0.38, z + 0.14)], 0.022, 6))
    d.model("turret-0", parts.antenna(), frame(d.hit("turret-0", (0.34, 5, z - 1.00), (0, -1, 0))[0] - [0, 0.02, 0]), 1.0)
    rp.roundel(d, deck + 0.40, z - 0.36, 0.20)

    h.run(d, 0.41, 0.060, (2.02, 1.20, 0.38, -0.44, -1.26, -2.08), 0.385, (0.66, 2.70, 0.27), (0.68, -2.76, 0.285))
    d.inside("engine", (-0.52, 0.52, -2.55), (0.52, 1.35, -1.50), cylinders=12, cylinderDisplacement=2.3)
    d.inside("ammo", (0.42, 0.52, 0.2), (0.81, 1.05, 1.3))
    d.inside("ammo", (-0.34, 1.74, -1.28), (0.34, 2.05, -0.80), "turret-0")
    d.inside("fuel", (-0.81, 0.52, -1.25), (-0.47, 1.2, -0.4))
    d.optic("turret-0", frame((-0.28, 2.26, 0.08)))
    return d
