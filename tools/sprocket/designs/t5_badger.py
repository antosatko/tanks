"""Badger: a 76 mm gun in an open turret of sloping plates, on the hull of the M10."""
import numpy as np
import hunter_line as hu
import m10_hull as m10
import parts
import raptor_line as rp
from byhand import Design, frame, plates


def build():
    d = Design("t5-badger", "Badger", 5, 29600, {"cylinders": 12, "cylinderDisplacement": 1.16, "tech": 0.76, "targetMaxRPM": 2100})
    h = m10.M10()
    h.shape(d)
    h.fit(d)
    z, deck = 0.20, h.deck
    hu.tub(d, z, deck, 0.875, [(0.98, 0.46), (0.60, 0.80), (-0.62, 0.80), (-0.92, 0.58)], [(1.06, 0.48), (0.64, 0.92), (-0.72, 0.94), (-1.10, 0.66)], [(0.84, 0.40), (0.50, 0.72), (-0.76, 0.76), (-1.02, 0.56)], 0.74, plates(50, 25, 25, 12), 0.30)
    pivot = np.array([0, deck + 0.40, z + 0.72])
    d.gun(pivot, 0, 76, 540, [(0.42, 0.084), (0.90, 0.078), (0.94, 0.060), (3.45, 0.044), (3.46, 0.052), (3.52, 0.052)], (-10, 24))
    rp.mantlet(d, pivot, (0.10, 0.52), 0.40, 0.24, 57)
    hu.room(d, z, deck, pivot, 1.0, 0.92, 0.66)
    d.block("turret-0", (-0.50, deck + 0.36, z - 1.40), (0.50, deck + 0.68, z - 1.02), 30)  # The counterweight.
    hu.heavy(d, 0.0, deck + 0.74, z - 1.10)
    for s in (-1, 1):
        hu.stowage(d, h, s, -1.30, -2.20)
        h.links(d, s, (1.18, 1.00, 0.82))
    hu.star(d, deck + 0.42, z - 0.10, 0.36)
    hu.star(d, 1.42, 0.10, 0.36, "hull")
    d.model("turret-0", parts.antenna(), frame((-0.44, deck + 0.68, z - 1.24)), 1.1)
    h.gear(d)
    d.inside("engine", (-0.55, 0.55, -2.5), (0.55, 1.5, -1.1), cylinders=12, cylinderDisplacement=1.16)
    d.inside("ammo", (0.6, 1.20, -0.6), (1.1, 1.5, 0.7))
    d.inside("fuel", (-1.1, 1.20, -0.9), (-0.6, 1.5, -0.1))
    d.optic("turret-0", frame((-0.40, deck + 0.70, z + 0.5)))
    return d
