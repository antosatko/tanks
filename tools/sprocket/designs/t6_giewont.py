"""Giewont: longer and thicker, its fighting room out over the belts, a 75 mm gun in a welded wedge of a turret."""
import numpy as np
import gora_line as gora
import parts
import raptor_line as rp
import tvp_line as tvp
from byhand import Design, frame, plates
from shapes import box, move


def build():
    d = Design("t6-giewont", "Giewont", 6, 39000, {"cylinders": 12, "cylinderDisplacement": 1.8, "tech": 0.74, "targetMaxRPM": 2300})
    h = gora.Gora(0.92, 0.46, 2.94, -2.98, 0.88, 0.40, 1.74, 1.74)
    h.lean = 0.60
    h.shape(d, plates(95, 62, 48, 20, 18), 1.34)
    h.sides(d, 55, 4, 0.28)
    z, deck = 0.46, h.deck
    rp.turret(d, z, deck, 0.92, [(1.16, 0.44), (0.62, 0.94), (-0.62, 0.98), (-1.10, 0.66)], [(0.84, 0.38), (0.46, 0.72), (-0.62, 0.76), (-1.02, 0.56)], 0.74, plates(100, 68, 56, 20))
    top, pivot = deck + 0.76, np.array([0, deck + 0.38, z + 0.84])
    d.gun(pivot, 0, 75, 540, [(0.36, 0.092), (0.76, 0.086), (0.80, 0.066), (2.85, 0.050), (2.86, 0.056), (3.10, 0.056)], (-10, 20))
    gora.shield(d, pivot, 0.44, 0.26, (0.10, 0.48), 100)
    gora.brake(d, pivot, 3.10, 0.062)
    rp.coaxial(d, pivot, 0.25, 0.03, 0.36, 0.66)
    gora.niche(d, deck + 0.20, z - 0.96, 0.58, 0.50, 0.66, 40, False)
    h.face(d, 1.42, False)
    h.stern(d, -1.20, -2.66)
    h.bins(d, ((-1.72, -1.06),), 0.20)
    h.tools(d, 1, -1.95)
    h.tools(d, -1, -1.95)
    tvp.cupola(d, 0.34, top, z - 0.32, 0.27, 0.16)
    d.model("turret-0", parts.double_hatch(), frame((-0.36, top, z - 0.32)), 0.90)
    gora.gundlach(d, -0.30, top, z + 0.22)
    d.model("turret-0", parts.ventilator(), frame((0.06, top, z + 0.34)), 1.0)
    for s in (-1, 1):
        for k in range(3):
            at = tvp.upright(tvp.flank(d, s, deck + 0.40, z - 0.20 - 0.20 * k), s)
            d.add("turret-0", move(box((-0.19, 0, -0.085), (0.19, 0.05, 0.085), 0.95), at), colour=rp.LINK, material="metal")
        for q in (1.0, 0.2, -0.6):
            at = d.seat("hull", (s * 5, (h.shelf + deck) / 2 + 0.02, q), (-s, 0, 0), (0, 1, 0))
            d.add("hull", move(box((-0.20, 0, -0.10), (0.20, 0.022, 0.10)), at))
    d.model("turret-0", parts.antenna(), frame((-0.44, deck + 0.68, z - 1.45)), 1.05)
    tvp.signs(d, "szachownica", deck + 0.40, z + 0.16, (0.26, 0.26), proud=0.010)
    tvp.sign(d, "szachownica", (0.0, deck + 0.47, -8), (0, 0, 1), (0.20, 0.20), proud=0.030)
    rp.lift(d, [(0.52, top, z + 0.36), (0.48, top, z - 0.84)], 0.06)
    h.gear(d, 5, 0.215)
    d.inside("engine", (-0.6, 0.5, -2.8), (0.6, 1.5, -1.3), cylinders=12, cylinderDisplacement=1.8)
    d.inside("ammo", (-0.85, 0.5, 0.9), (0.85, 1.0, 1.5))
    d.inside("fuel", (-0.85, 0.5, -1.1), (0.85, 0.9, -0.6))
    return d
