"""Beskid: the first of the Polish infantry tanks, riveted, a 57 mm gun in a six-sided turret with a niche."""
import numpy as np
import gora_line as gora
import mu_line as mu
import parts
import raptor_line as rp
import tvp_line as tvp
from byhand import Design, frame, plates
from shapes import drum, move


def build():
    d = Design("t4-beskid", "Beskid", 4, 24500, {"cylinders": 12, "cylinderDisplacement": 1.3, "tech": 0.68, "targetMaxRPM": 2300})
    h = gora.Gora(0.78, 0.36, 2.36, -2.40, 0.80, 0.35, 1.56, 1.40)
    h.shape(d, plates(65, 45, 38, 18, 16))
    h.sides(d, 42, 3)
    z, deck = 0.30, h.deck
    y, top = deck + 0.03, deck + 0.66
    mu.walls(d, "turret-0", [(z + 0.84, 0.44), (z + 0.30, 0.78), (z - 0.42, 0.78), (z - 0.84, 0.50)], y, top, plates(65, 50, 42, 18), 0.80)
    d.add("turret-0", move(drum(0.72, -0.03, 0.05, "y", 28), frame((0, deck, z))))
    d.turret((0, deck, z), 1.40)
    pivot = np.array([0, deck + 0.33, z + 0.62])
    d.gun(pivot, 0, 57, 420, [(0.28, 0.072), (0.62, 0.066), (0.66, 0.050), (2.50, 0.036), (2.51, 0.046), (2.58, 0.046)], (-9, 20))
    gora.shield(d, pivot, 0.36, 0.22, (0.04, 0.34), 65)
    rp.coaxial(d, pivot, 0.20, 0.02, 0.26, 0.52)
    gora.niche(d, deck + 0.14, z - 0.66, 0.44, 0.46, 0.62, 30)
    h.face(d, 1.32)
    h.bins(d, ((0.20, 0.95), (-0.60, 0.15)), 0.17)
    h.stern(d, -0.98, -2.15)
    h.tools(d, 1, -0.95)
    h.tools(d, -1, -0.95)
    gora.gundlach(d, 0.26, top, z + 0.26)
    mu.lid(d, "turret-0", 0.27, top, z - 0.22, 180, 0.22)
    mu.lid(d, "turret-0", -0.27, top, z - 0.22, 180, 0.22)
    d.model("turret-0", parts.ventilator(), frame((-0.20, top, z + 0.28)), 0.9)
    for s in (-1, 1):
        tvp.plug(d, s, deck + 0.38, z - 0.24)
    d.model("turret-0", parts.antenna(), frame((-0.30, deck + 0.58, z - 1.10)), 0.95)
    tvp.signs(d, "szachownica", deck + 0.34, z + 0.10, (0.21, 0.21), proud=0.010)
    h.gear(d, 4)
    d.inside("engine", (-0.5, 0.5, -2.2), (0.5, 1.4, -1.0), cylinders=12, cylinderDisplacement=1.3)
    d.inside("ammo", (-0.7, 0.5, 0.6), (0.7, 0.9, 1.3))
    d.inside("fuel", (-0.7, 0.5, -0.9), (0.7, 0.8, -0.5))
    return d
