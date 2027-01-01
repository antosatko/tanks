"""Verdeja No. 1: Spain's own light tank of 1940, lower than all it could meet, with the engine beside the driver
and the turret behind them.

4.50 by 2.15 by 1.57 m, 6.8 t, 85 hp; 25 mm ahead, 15 mm around, 10 mm above, 7 mm below. The gun was said to
rise to 72 degrees, which nobody tried: here it is 40."""
import numpy as np

import parts
import tvp_line as tvp
import verdeja_line as vj
from byhand import Design, frame, plates, turn
from shapes import box


def build():
    d = Design("t2-verdeja-no-1", "Verdeja No. 1", 2, 6800, vj.FORD)
    vj.prism(d, [(-1.45, vj.LOW), *vj.NOSE, (vj.STERN, vj.DECK), (vj.STERN, 0.50)], vj.TUB, plates(25, 15, 15, 10, 7))
    z, top = -0.88, 1.57
    vj.cone(d, z, vj.DECK, top, (0.74, z), (0.53, -0.80), (-0.20, -0.31), plates(15, 15, 15, 10))
    pivot, r = np.array([0, 1.385, -0.26]), 0.155
    vj.mantlet(d, pivot, 0.30, r, 15)
    vj.forty_five(d, pivot, 1.33, (-8, 40), r)
    vj.twins(d, pivot, 0.20, r, 0.62)
    vj.ports(d, 1.38, z, (62, -62, 118, -118))
    vj.half_lid(d, "turret-0", 0, top, -0.84, 0.40)
    d.add("turret-0", box((-0.24, top - 0.01, -0.58), (-0.12, top + 0.055, -0.44), 0.9))  # The sight's head.
    d.model("turret-0", [(box((-0.215, top + 0.015, -0.447), (-0.145, top + 0.042, -0.438)), parts.GLASS, "glass")], np.eye(4))
    d.optic("turret-0", frame((-0.18, top + 0.03, -0.50)))

    vj.guards(d, vj.TUB, vj.tail_line(0.65, -1.92, 0.355, 0.95, vj.GUARD))
    vj.duct(d, 0.02, 0.28, vj.DECK, vj.TUB)
    vj.silencer(d, -0.74, -0.16)
    vj.crew_front(d)
    vj.nose(d, 0.70, vj.TUB, (1.42, 1.86))
    for s in (-1, 1):
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.44, 0.60, vj.STERN), turn(y=180)), 0.9)
        d.add("hull", box((s * 0.44 - 0.045, 0.74, vj.STERN - 0.028), (s * 0.44 + 0.045, 1.06, vj.STERN)))  # Straps on the rear wall.
        d.model("hull", parts.tail_light(), frame((s * 0.66, 1.06, vj.STERN), turn(y=180)), 0.9)
        d.bolts("hull", *[(s * vj.TUB, 1.13, q) for q in np.linspace(-1.60, -0.05, 12)], size=0.014, high=0.010, out=(s, 0, 0))
    d.bolts("hull", *[(x, y, vj.STERN) for y in (0.56, 1.13) for x in np.linspace(-0.70, 0.70, 10)], size=0.015, high=0.011, out=(0, 0, -1))
    d.model("hull", parts.shovel_and_axe(), frame((vj.TUB + 0.16, vj.GUARD, -0.75)), 0.75)
    tvp.sign(d, "spain", (0.0, 0.86, -6), (0, 0, 1), (0.21, 0.14), "hull")
    tvp.signs(d, "spain", 1.36, -0.88, (0.18, 0.12), proud=0.012)

    vj.first_gear(d)
    d.inside("engine", (-0.66, 0.44, 0.30), (-0.04, 1.02, 1.15), cylinders=8, cylinderDisplacement=0.4525)
    d.inside("ammo", (-0.60, 0.42, -0.95), (0.60, 0.66, -0.25))
    d.inside("fuel", (-0.60, 0.44, -1.58), (0.60, 0.86, -1.30))
    return d
