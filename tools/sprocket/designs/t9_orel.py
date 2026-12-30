"""Orel, the eagle: our own idea of what the raptors came to in the sixties. A flat turret like
a wedge, small wheels on rollers behind skirts like feathers, a 100 mm gun with a fume bell."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
from byhand import Design, frame, on, plates, turn
from parts import DARK, GLASS
from shapes import box, drum, lathe, move, panel, pipe, rod


def build():
    rp.wheels(18)
    d = Design("t9-orel", "Orel", 9, 33500, {"cylinders": 12, "cylinderDisplacement": 3.2, "tech": 0.97, "targetMaxRPM": 2600})
    h = rp.Hull(0.92, 1.45, 0.46, 0.90, 1.14, 1.54, 3.46, -3.34, 2.3, 0.48)
    h.shape(d, plates(120, 60, 42, 28, 20))
    h.wings(d, 2.76, -3.06)
    h.lamps(d, 0.09)
    h.driver(d, 0.0, 1.52)
    h.eyes(d, 1.0)
    h.engine(d, -1.56, 0.31, False)
    seat = d.seat("hull", (0, 1.34, h.tail - 2), (0, 0, 1), (0, 1, 0))  # The exhaust comes out through a grille.
    d.model("hull", parts.slats(0.53, 0.12, -0.12, 0.035, 6), seat)
    h.case(d, -1, 0.05, 1.25, 0.21)
    h.case(d, -1, -1.35, -0.10, 0.21)
    h.case(d, 1, -0.35, 1.25, 0.21)
    h.rope(d, 1, -0.55, -2.75)
    h.links(d, -1, (-1.55, -1.73, -1.91, -2.09))
    y = 1.22
    d.add("hull", *[panel([(0, y - 0.01, h.bow(0, y)), (s * 0.75, y - 0.01, h.bow(0.75, y)), (s * 0.75, y + 0.08, h.bow(0.75, y) + 0.01), (0, y + 0.08, h.bow(0, y) + 0.01)][::s], 0.016) for s in (-1, 1)])
    # Feathers: each plate leans out over the next one behind it, cut slanting below.
    for s in (-1, 1):
        for k in range(9):
            a = 2.46 - 0.58 * k
            b, x = a - 0.66, h.out + 0.06
            face = lambda e: [(s * (x + e), 1.10, b), (s * (x + e + 0.035), 1.10, a), (s * (x + e + 0.035), 0.80, a), (s * (x + e), 0.60, b + 0.10)]  # noqa: E731, B023
            d.loft("hull", [face(0), face(0.013)], 10, base=False)
            d.bolts("hull", (s * (x + 0.045), 1.05, a - 0.10), (s * (x + 0.022), 1.05, b + 0.16), size=0.017, high=0.014, out=(s, 0, 0))

    z, deck = 0.02, h.deck
    # A flat wedge: the face lies back at sixty degrees, the tail reaches over the engine.
    rp.turret(d, z, deck, 0.92, [(1.30, 0.31), (1.02, 0.58), (0.10, 1.07), (-0.70, 1.06), (-2.00, 0.88)], [(0.56, 0.26), (0.42, 0.42), (0.02, 0.80), (-0.65, 0.81), (-1.84, 0.70)], 0.60, plates(150, 85, 60, 28))
    pivot, top = np.array([0, deck + 0.33, z + 0.86]), deck + 0.62
    # The barrel with its fume bell a third from the mouth.
    d.gun(pivot, 0, 100, 640, [(0.62, 0.115), (1.20, 0.108), (1.26, 0.088), (2.55, 0.076), (2.61, 0.112), (3.05, 0.112), (3.13, 0.073), (4.02, 0.068), (4.03, 0.084), (4.18, 0.084)], (-6, 18))
    rp.mantlet(d, pivot, (0.06, 0.66), 0.28, 0.205, 150)
    rp.coaxial(d, pivot, 0.20, 0.05, 0.46, 0.92)
    mu.cupola(d, "turret-0", 0.35, top, z - 0.20, 0.30, 0.18, 8)
    mu.lid(d, "turret-0", -0.36, top, z - 0.22, 180, 0.25)
    rp.scope(d, -0.31, top, z + 0.16, 1.4)
    rp.scope(d, 0.30, top, z + 0.20, 0.9)
    d.model("turret-0", parts.ventilator(), frame((0.0, top, z - 1.10)), 1.0)
    rp.lift(d, [(0.60, top - 0.01, z - 1.50), (0.45, top - 0.01, z + 0.16)], 0.07)
    for s in (-1, 1):
        # Smoke throwers on the cheeks, a rail behind them.
        for k in range(3):
            seat = d.seat("turret-0", (s * 3, deck + 0.34, z + 0.34 - 0.15 * k), (-s, 0, 0), (0, 1, 0))
            d.add("turret-0", move(lathe([(-0.09, 0), (-0.09, 0.045), (0.14, 0.045), (0.14, 0.034), (0.10, 0)], "y", 9), frame(seat[:3, 3] + [s * 0.055, 0.03, 0], turn(x=38, z=-28 * s))))
        d.add("turret-0", pipe([d.hit("turret-0", (s * 3, deck + 0.30, z + q), (-s, 0, 0))[0] + [s * e, 0, 0] for q, e in ((-0.60, 0), (-0.62, 0.06), (-1.78, 0.06), (-1.80, 0))], 0.013, 5))
    # A searchlight left of the gun.
    at = frame((-0.51, deck + 0.56, z + 0.74))
    d.add("turret-0", move(lathe([(-0.13, 0), (-0.12, 0.09), (-0.05, 0.13), (0.10, 0.13), (0.10, 0)], "z", 14), at), move(box((-0.03, -0.26, -0.10), (0.03, -0.10, 0.0)), at))
    d.model("turret-0", [(drum(0.112, 0.10, 0.106, "z", 14), GLASS, "glass")], at)
    # A rack round the tail with cans in it.
    y, back = deck + 0.17, z - 1.90
    d.add("turret-0", *[pipe([(-0.60, y + q, back + 0.06), (-0.60, y + q, back - 0.42), (0.60, y + q, back - 0.42), (0.60, y + q, back + 0.06)], 0.013, 5) for q in (0.02, 0.17, 0.32)], *[rod((x, y, back - 0.42), (x, y + 0.32, back - 0.42), 0.011, 4) for x in (-0.60, -0.30, 0.0, 0.30, 0.60)], box((-0.60, y, back - 0.42), (0.60, y + 0.012, back + 0.04)))
    d.add("turret-0", box((-0.55, y + 0.012, back - 0.38), (-0.08, y + 0.33, back - 0.08), 0.95), box((0.06, y + 0.012, back - 0.38), (0.55, y + 0.25, back - 0.08), 0.95))
    gun = np.array([0.35, top + 0.46, z + 0.16])
    d.small(gun, 0, (0, 0.01, 0.95), (-8, 55), (-180, 180), 90)
    d.add("gun-2", *[move(q, frame(gun)) for q in (box((-0.045, -0.055, -0.40), (0.045, 0.055, 0.10)), rod((0, 0.01, 0.08), (0, 0.01, 0.52), 0.030, 8), rod((0, 0.01, 0.5), (0, 0.01, 0.95), 0.016, 7), box((0.045, -0.06, -0.18), (0.20, 0.09, 0.04)))], colour=DARK, material="metal")
    d.add("turret-0", pipe([(0.35, top + 0.14, z + 0.08), (0.35, top + 0.28, z + 0.16), (0.35, top + 0.41, z + 0.16)], 0.024, 6))
    d.model("turret-0", parts.antenna(), frame((-0.57, top, z - 1.70)), 1.05)
    rp.roundel(d, deck + 0.44, z - 1.10, 0.20)

    h.run(d, 0.45, 0.065, (2.02, 1.30, 0.58, -0.14, -0.86, -1.58, -2.30), 0.325, (0.70, 2.66, 0.25), (0.72, -3.07, 0.29), rollers=[(0.94, q) for q in (1.7, 0.5, -0.7, -1.9)])
    d.inside("engine", (-0.56, 0.55, -2.85), (0.56, 1.40, -1.70), cylinders=12, cylinderDisplacement=3.2)
    d.inside("ammo", (0.44, 0.55, 0.3), (0.86, 1.1, 1.5))
    d.inside("ammo", (-0.48, 1.78, -1.75), (0.48, 2.08, -1.15), "turret-0")
    d.inside("fuel", (-0.86, 0.55, -1.4), (-0.48, 1.25, -0.4))
    d.optic("turret-0", frame((0.35, 2.38, 0.24)))
    return d
