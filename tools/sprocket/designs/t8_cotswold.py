"""Cotswold: our own idea of a British answer to the TVP study of 1946, which found that a worn
out loader sets the pace of the gun. A tall hull with upright sides and bins all along, a high
welded turret one can stand in, a cooker, and chests for five suits where the crew climbs up."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
import tvp_line as tvp
from parts import CANVAS
from byhand import SHAPED, Design, dished, few, frame, plates, turn
from shapes import box, flat, lathe, move, pipe, rod


class Tall(rp.Hull):
    """A narrow box between the tracks: a bow that lies back, then an upright plate for the driver."""

    def shape(self, d, skin):
        t, low, deck = self.tub, self.low, self.deck
        row = lambda y0, y1, w0=0.72, w1=1.0: [(t * w0, y0), (t, y0 + (y1 - y0) * 0.35), (t, y0 + (y1 - y0) * 0.70), (t * w1, y1)]  # noqa: E731
        step = self.step
        d.ribs("hull", [(self.nose, row(self.beak - 0.03, self.beak + 0.03, 0.98)), (self.nose - 0.62, row(low, self.bowline(self.nose - 0.62))), (step, row(low, self.bowline(step))),
                        (step - 0.13, row(low, deck, w1=0.94)), (self.tail + 0.45, row(low, deck, w1=0.94)), (self.tail, row(low + 0.30, deck - 0.10, 0.85, 0.94))], skin)

    def bowline(self, z):
        return self.beak + 0.03 + (self.nose - z) / self.lean


def build():
    rp.wheels(20)
    SHAPED.update({"rp-road": few(dished(True, 8, 0.24, ((0.84, 0.92), (0.70, 0.55), (0.42, 0.50))), 20)})
    d = Design("t8-cotswold", "Cotswold", 8, 36900, {"cylinders": 12, "cylinderDisplacement": 2.25, "tech": 0.85, "targetMaxRPM": 2550})
    h = Tall(0.94, 1.47, 0.48, 0.88, 1.10, 1.56, 3.22, -3.20, 2.15, 0.0)
    h.step, h.top = 2.40, h.tub
    h.shape(d, plates(76, 45, 40, 20, 17))
    h.wings(d, 2.84, -2.94, over=0.06)
    h.eyes(d, 1.05, 0.76)
    y = 1.40  # The driver's upright plate: a visor on the right, a machine gun in a ball on the left.
    at = d.hit("hull", (0.42, y, 6), (0, 0, -1))[0]
    d.model("hull", parts.viewport(0.20, 0.085, -0.075, 0.05), frame(at, turn(x=14)))
    d.bolts("hull", *[(x, 1.33, h.step - 0.045) for x in np.linspace(-0.86, 0.86, 13)], size=0.017, high=0.018, out=(0, 0.3, 1))
    for s in (-1, 1):  # Two hatches of their own ahead of the turret; nobody climbs over anybody.
        tvp.sliding_hatch(d, s * 0.42, h.deck, 1.88)
    # Lamps in pairs under a bent guard on the bow, a rack of links between them.
    for s in (-1, 1):
        for k in (0.50, 0.72):
            seat = frame((s * k, h.bowline(2.93) - 0.01, 2.93))
            d.model("hull", parts.headlight(0.078, 0.12), seat)
        d.add("hull", pipe([(s * 0.40, h.bowline(3.02), 3.02), (s * 0.40, h.bowline(3.02) + 0.22, 3.05), (s * 0.82, h.bowline(3.02) + 0.22, 3.05), (s * 0.82, h.bowline(3.02), 3.02)], 0.012, 5), pipe([(s * 0.61, h.bowline(3.02) + 0.22, 3.05), (s * 0.61, h.bowline(2.80), 2.80)], 0.012, 5))
    for k in range(4):
        at = h.spot(d, -0.26 + 0.173 * k, 2.84)
        d.add("hull", move(box((-0.080, 0, -0.10), (0.080, 0.045, 0.10), 0.94), at), move(box((-0.02, 0.04, -0.04), (0.02, 0.095, 0.04), 0.5), at), colour=rp.LINK, material="metal")

    # Bins all along both guards, and three plates over the wheels, hung clear of the hull.
    for s in (-1, 1):
        a, b = mu.span(s, h.tub, h.out - 0.02)
        for q0, q1, high in ((2.30, 1.45, 0.24), (1.40, 0.42, 0.30), (0.37, -0.60, 0.30), (-0.65, -1.60, 0.30), (-1.65, -2.60, 0.24)):
            d.block("hull", (a, h.shelf, q1), (b, h.shelf + high, q0), 4)
            d.add("hull", box((a, h.shelf + high, q1 - 0.01), (b, h.shelf + high + 0.016, q0 + 0.01)), *[box((min(s * h.out - s * 0.02, s * h.out), h.shelf + high - 0.06, q - 0.02), (max(s * h.out - s * 0.02, s * h.out), h.shelf + high + 0.02, q + 0.02)) for q in (q0 - 0.2, q1 + 0.2)], move(mu.grip(0.09, 0.035, 0.008), frame((s * (h.out - 0.16), h.shelf + high + 0.014, (q0 + q1) / 2), turn(y=90))))
        x = s * (h.out + 0.065)
        for q0, q1 in ((2.42, 0.86), (0.83, -0.80), (-0.83, -2.52)):
            f, r = (0.16 if q0 > 2 else 0), (0.16 if q1 < -2 else 0)
            d.loft("hull", [[(q, 1.08, q0), (q, 0.72, q0 - f), (q, 0.64, q0 - f * 1.6), (q, 0.64, q1 + r * 1.6), (q, 0.72, q1 + r), (q, 1.08, q1)] for q in (x, x + s * 0.010)], 6, base=False)
            d.add("hull", *[rod((x + s * 0.012, 0.66, q), (x + s * 0.012, 1.06, q), 0.013, 4) for q in np.linspace(q0 - 0.30, q1 + 0.30, 3)])
            d.bolts("hull", *[(x + s * 0.010, 1.03, q) for q in np.linspace(q0 - 0.12, q1 + 0.12, 5)], size=0.015, high=0.012, out=(s, 0, 0))
        # Silencers over the rear guards, wrapped, with mouths that turn out.
        d.add("hull", move(lathe([(-0.42, 0), (-0.42, 0.075), (-0.38, 0.09), (0.38, 0.09), (0.42, 0.075), (0.42, 0)], "z", 12), frame((s * (h.out - 0.20), h.shelf + 0.35, -2.18))), pipe([(s * (h.out - 0.20), h.shelf + 0.35, -2.58), (s * (h.out - 0.20), h.shelf + 0.33, -2.78), (s * (h.out - 0.10), h.shelf + 0.26, -2.90)], 0.036, 8), colour=parts.RUST, material="metal")
        d.add("hull", *[move(lathe([(k - 0.018, 0), (k - 0.018, 0.097), (k + 0.018, 0.097), (k + 0.018, 0)], "z", 12), frame((s * (h.out - 0.20), h.shelf + 0.35, -2.18))) for k in (-0.22, 0.22)])
    # The deck: five louvres across it, each a door that one man lifts.
    for k in range(4):
        q = -1.20 - 0.42 * k
        for s in (-1, 1):
            d.model("hull", parts.slats(0.38, 0.185, -0.185, 0.035, 5), frame((s * 0.41, h.deck, q)))
    tvp.cooker(d, frame((0.10, 1.12, h.tail - 0.10), turn(y=180)))
    d.add("hull", box((-0.42, 1.09, h.tail - 0.28), (0.42, 1.12, h.tail + 0.06)))
    tvp.candles(d, h.tail - 0.02, 0.86, 0.62, 2)

    z, deck = 0.10, h.deck
    # The turret: nearly upright walls, high enough to stand in, long behind for the radio.
    rp.turret(d, z, deck, 0.94, [(1.16, 0.40), (0.98, 0.66), (0.22, 1.03), (-0.80, 1.03), (-1.86, 0.74)], [(1.00, 0.36), (0.84, 0.58), (0.16, 0.88), (-0.80, 0.88), (-1.80, 0.64)], 0.78, plates(125, 76, 60, 25))
    pivot, top = np.array([0, deck + 0.41, z + 0.92]), deck + 0.80
    d.gun(pivot, 0, 84, 640, [(0.70, 0.125), (0.95, 0.112), (1.00, 0.086), (2.70, 0.069), (4.66, 0.060), (4.67, 0.076), (4.80, 0.076)], (-9, 20))
    # The gun looks out of a cast face like a coffin's end, a square block round it, canvas between.
    d.loft("turret-0", [tvp.oval(a, b, pivot[1], z + q, 0.32) for a, b, q in ((0.56, 0.345, 0.92), (0.55, 0.335, 1.14), (0.50, 0.30, 1.20))], 125, base=False)
    folds = np.array([tvp.oval(a, b, pivot[1], z + q, 0.36) for a, b, q in ((0.47, 0.275, 1.19), (0.485, 0.285, 1.23), (0.44, 0.255, 1.25), (0.45, 0.265, 1.29), (0.39, 0.215, 1.30))])
    d.add("gun-0", flat([t for r, q in zip(folds, folds[1:]) for k in range(16) for t in ([r[k - 1], r[k], q[k]], [r[k - 1], q[k], q[k - 1]])]), colour=tuple(np.array(CANVAS) * 0.55))
    d.loft("gun-0", [tvp.oval(a, b, pivot[1], pivot[2] + q, 0.34) for a, b, q in ((0.40, 0.225, 0.10), (0.40, 0.225, 0.46), (0.36, 0.19, 0.52))], 125, base=False)
    d.add("gun-0", move(lathe([(0.48, 0), (0.48, 0.17), (0.60, 0.155), (0.74, 0.125), (0.74, 0)], "z", 14), frame(pivot)))
    rp.coaxial(d, pivot, 0.27, 0.05, 0.52, 0.80)
    # The bow gun comes last, since the main gun has to be the first of all.
    at = d.hit("hull", (-0.40, y - 0.02, 6), (0, 0, -1))[0]
    mu.bow_gun(d, 2, -0.40, y - 0.02, at[2] - 0.04, k=1.0)
    d.model("gun-0", parts.sight(), frame(pivot + [-0.27, 0.06, 0.52]), 1.0)
    tvp.cupola(d, 0.40, top, z - 0.30, 0.30, 0.19)
    d.model("turret-0", parts.double_hatch(), frame((-0.40, top, z - 0.34)), 1.1)
    tvp.heavy_gun(d, -0.40, top, z - 0.30)
    tvp.thrower(d, -0.36, z + 0.36, -30)
    d.model("turret-0", parts.ventilator(), frame((0.0, top, z - 1.18)), 1.15)
    rp.scope(d, 0.36, top, z + 0.34, 1.0)
    rp.lift(d, [(0.52, top, z + 0.62), (0.62, top, z - 1.60)], 0.07)
    d.model("turret-0", parts.antenna(), frame((0.48, top, z - 1.42)), 1.05)
    d.model("turret-0", parts.antenna(), frame((-0.48, top, z - 1.42)), 0.7)
    wall = lambda s, y, q: tvp.upright(tvp.flank(d, s, deck + y, z + q), s)  # noqa: E731
    for s in (-1, 1):
        tvp.plug(d, s, deck + 0.50, z + 0.08)
        # Five suits with their boots want 70 by 50 by 30 cm; masks and gloves 40 by 35 by 30.
        tvp.chest(d, "turret-0", wall(s, 0.45, -0.62), (0.70, 0.50, 0.30))
        tvp.chest(d, "turret-0", wall(s, 0.45, -1.32), (0.40, 0.35, 0.30), band=s > 0)
        for k in range(3):  # Smoke throwers on the cheek.
            seat = tvp.flank(d, s, deck + 0.56, z + 0.66 - 0.13 * k)
            d.add("turret-0", move(lathe([(-0.09, 0), (-0.09, 0.043), (0.14, 0.043), (0.14, 0.033), (0.10, 0)], "y", 9), frame(seat[:3, 3] + [s * 0.055, 0.02, 0], turn(x=40, z=-26 * s))))
    # The round hatch in the back: rounds go in by it, and in need the loader comes out by it.
    at = d.seat("turret-0", (0, deck + 0.44, -6), (0, 0, 1), (0, 1, 0))
    d.add("turret-0", move(lathe([(0, 0), (0, 0.29), (0.02, 0.28), (0.02, 0.24), (0.045, 0.23), (0.055, 0.12), (0.055, 0)], "y", 22), at), move(mu.grip(0.09, 0.045, 0.010), at @ frame((0, 0.05, 0.05))), *[move(box((0.20, 0, k - 0.04), (0.34, 0.06, k + 0.04)), at) for k in (-0.10, 0.10)])
    y, back = deck + 0.18, z - 1.86
    d.add("turret-0", *[pipe([(-0.70, y + q, back + 0.14), (-0.70, y + q, back - 0.34), (-0.34, y + q, back - 0.34), (-0.34, y + q, back)], 0.012, 5) for q in (0, 0.15, 0.30)], *[pipe([(0.70, y + q, back + 0.14), (0.70, y + q, back - 0.34), (0.34, y + q, back - 0.34), (0.34, y + q, back)], 0.012, 5) for q in (0, 0.15, 0.30)])
    for s in (-1, 1):
        d.add("turret-0", *[rod((s * x, y, back - 0.34), (s * x, y + 0.30, back - 0.34), 0.010, 4) for x in (0.34, 0.52, 0.70)], box((min(s * 0.34, s * 0.70), y - 0.01, back - 0.34), (max(s * 0.34, s * 0.70), y + 0.004, back + 0.04)))
        tvp.rolled_sheet(d, "turret-0", frame((s * 0.52, y + 0.12, back - 0.20)), 0.17, 0.11)

    # The flag on the turret's cheeks, the red and white flash, a squadron's ring, name and number.
    tvp.signs(d, "union", deck + 0.30, z + 0.42, (0.34, 0.20), proud=0.010)
    tvp.signs(d, "squadron", deck + 0.66, z + 0.24, (0.19, 0.19), proud=0.010)
    tvp.signs(d, "cotswold", h.shelf + 0.15, -0.115, (0.70, 0.14), "hull")
    tvp.sign(d, "no-352", (0, 3.0, h.nose + 3.6), (0, -0.52, -1), (0.62, 0.11), "hull")
    tvp.sign(d, "flash", (-0.76, 3.0, h.nose + 3.6), (0, -0.52, -1), (0.22, 0.13), "hull")
    tvp.sign(d, "flash", (0.62, 1.20, -6), (0, 0, 1), (0.22, 0.13), "hull")
    h.run(d, 0.46, 0.060, (1.96, 1.20, 0.44, -0.32, -1.08, -1.84), 0.355, (0.70, 2.66, 0.255), (0.72, -2.86, 0.29), rollers=[(0.98, q) for q in (1.58, 0.06, -1.46)])
    d.inside("engine", (-0.55, 0.60, -2.60), (0.55, 1.45, -1.25), cylinders=12, cylinderDisplacement=2.25)
    d.inside("ammo", (0.3, 0.60, 0.9), (0.86, 1.2, 1.5))
    d.inside("ammo", (-0.86, 0.60, -0.8), (-0.4, 1.1, 0.4))
    d.inside("fuel", (0.5, 0.60, -1.15), (0.88, 1.4, -0.3))
    d.optic("turret-0", frame((0.40, 2.50, -0.0)))
    return d
