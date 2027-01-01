"""Verdeja No. 2: the same idea grown up, finished in 1944. The engine went behind, the sprockets with it, and
the plates before the crew became 40 mm thick.

5.12 by 2.26 by 1.74 m, 10.9 t, 120 hp from a Lincoln Zephyr. The machine gun in the bow is in the drawings."""
import numpy as np

import mu_line as mu
import parts
import tvp_line as tvp
import verdeja_line as vj
from byhand import Design, frame, on, plates, turn
from parts import GLASS
from shapes import box, move, rod

TUB, DECK, TOP, GUARD = 0.79, 1.335, 1.735, 1.115
BOW = lambda y: 1.60 - (y - 1.10) * 0.35  # noqa: E731


def build():
    d = Design("t3-verdeja-no-2", "Verdeja No. 2", 3, 10900, {"cylinders": 12, "cylinderDisplacement": 0.3667, "tech": 0.0, "targetMaxRPM": 3520})
    out = TUB + vj.WIDE + 0.045
    vj.prism(d, [(-2.02, 0.42), (1.88, 0.42), (2.24, 0.53), (2.42, 0.68), (2.46, 0.84), (2.38, 0.98), (2.18, 1.07), (1.60, 1.13), (-1.90, 1.13), (-2.22, 1.06), (-2.40, 0.92), (-2.43, 0.74), (-2.30, 0.54)], TUB, plates(32, 20, 24, 12, 10))
    box_ = lambda y, x, a, b: [(-x, y, a), (x, y, a), (x, y, b), (-x, y, b)]  # noqa: E731
    d.loft("hull", [box_(1.10, out, -0.53, BOW(1.10)), box_(1.20, out, -0.53, BOW(1.20)), box_(DECK, 0.80, -0.53, BOW(DECK))], plates(40, 20, 24, 12, 8))
    vj.prism(d, [(-0.50, 1.08), (-0.50, DECK), (-1.28, 1.255), (-2.02, 1.14), (-2.02, 1.08)], 0.76, plates(20, 20, 24, 12, 8))

    z = 0.35
    vj.cone(d, z, DECK, TOP, (0.735, z), (0.518, z + 0.02), (z + 0.665, z + 0.50), plates(28, 20, 20, 12))
    pivot, r = np.array([0, 1.535, z + 0.60]), 0.165
    vj.mantlet(d, pivot, 0.37, r, 24)
    vj.forty_five(d, pivot, 1.55, (-8, 40), r)
    vj.twins(d, pivot, 0.235, r, 0.50)
    vj.ports(d, 1.54, z, (108, -108, 152, -152))
    vj.half_lid(d, "turret-0", 0, TOP, z - 0.06, 0.40)
    d.add("turret-0", *[rod((-0.34, TOP + 0.012, q), (0.34, TOP + 0.012, q), 0.014, 6) for q in (z + 0.06, z + 0.26)])
    d.bolts("turret-0", *[(x, TOP, q) for x in (-0.28, -0.10, 0.10, 0.28) for q in (z + 0.11, z + 0.21)], size=0.013, high=0.010)
    d.add("turret-0", box((-0.30, TOP - 0.01, z + 0.32), (-0.18, TOP + 0.05, z + 0.44), 0.9))
    d.model("turret-0", [(box((-0.275, TOP + 0.014, z + 0.433), (-0.205, TOP + 0.040, z + 0.442)), GLASS, "glass")], np.eye(4))
    d.optic("turret-0", frame((-0.24, TOP + 0.03, z + 0.38)))

    # The bow: two flaps with slits, the gun between them, two half-round hatches above.
    mu.bow_gun(d, len(d.guns), 0.0, 1.215, BOW(1.215) - 0.02, k=0.85)
    for s in (-1, 1):
        at = d.seat("hull", (s * 0.46, 1.235, 6), (0, 0, -1), (0, 1, 0))
        d.add("hull", move(box((-0.17, 0, -0.058), (0.17, 0.030, 0.058), 0.95), at), *[move(rod((q - 0.04, 0.016, 0.066), (q + 0.04, 0.016, 0.066), 0.014, 6), at) for q in (-0.10, 0.10)])
        d.model("hull", [(move(box((-0.10, 0.028, -0.011), (0.10, 0.034, 0.011)), at), GLASS, "glass")], np.eye(4))
        vj.half_lid(d, "hull", s * 0.44, DECK, BOW(DECK) - 0.05, 0.21)
        d.optic("hull", at)
        d.model("hull", parts.headlight(0.068, 0.10), frame((s * 0.64, 1.085, 1.86)))
        # Doors over the guards, their grips and hinges; the guards behind them, with lids of their own.
        for a, b in ((1.50, 0.86), (0.80, 0.16), (0.10, -0.48)):
            lid = on((s * (out + 0.80) / 2, (1.20 + DECK) / 2, (a + b) / 2), (s * 0.135, out - 0.80, 0), (0, 0, 1))
            d.add("hull", move(box((-0.13, -0.004, -(a - b) / 2), (0.13, 0.012, (a - b) / 2)), lid), move(mu.grip(0.06, 0.03, 0.007), lid @ frame((0, 0.010, 0), turn(y=90))))
        for a, b in ((-0.56, -1.22), (-1.27, -1.92)):
            x0, x1 = mu.span(s, TUB + 0.01, out - 0.02)
            d.add("hull", box((x0, GUARD - 0.006, b), (x1, GUARD + 0.016, a)), move(mu.grip(0.06, 0.035, 0.007), frame((s * (TUB + 0.18), GUARD + 0.014, (a + b) / 2), turn(y=90))))
        # Louvres in the flank of the engine's housing, a grille above, pipes along the guards.
        for k in range(4):
            y = 1.155 + 0.032 * k
            d.add("hull", box((min(s * 0.755, s * 0.785), y, -1.10), (max(s * 0.755, s * 0.785), y + 0.012, -0.58)))
        d.dark("hull", box((min(s * 0.755, s * 0.763), 1.14, -1.10), (max(s * 0.755, s * 0.763), 1.275, -0.58)))
        top = lambda q: d.seat("hull", (s * 0.37, 5, q), (0, -1, 0))  # noqa: E731, B023
        d.model("hull", parts.slats(0.33, 0.30, -0.30, 0.030, 12), top(-0.92))
        d.add("hull", move(box((-0.33, 0, -0.27), (0.33, 0.014, 0.27)), top(-1.63)), move(mu.grip(0.08, 0.035, 0.008), top(-1.63) @ frame((0, 0.012, 0))))
        d.add("hull", move(rod((0, 0, -0.06), (0, 0, 0.06), 0.014, 6), top(-1.36)))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.42, 0.78, -2.425), turn(y=180)), 1.0)
        d.model("hull", parts.tail_light(), frame((s * 0.66, 1.01, -2.285), turn(y=180)), 0.9)
        d.bolts("hull", *[(s * out, 1.15, q) for q in np.linspace(-0.45, 1.48, 14)], size=0.014, high=0.010, out=(s, 0, 0))
    d.bolts("hull", *[(x, 1.13, BOW(1.13)) for x in np.linspace(-1.02, 1.02, 15)], *[(x, DECK - 0.03, BOW(DECK - 0.03)) for x in np.linspace(-0.74, 0.74, 11)], size=0.015, high=0.011, out=(0, 0.33, 0.94))
    d.add("hull", box((-TUB + 0.01, 1.125, -0.560), (TUB - 0.01, DECK + 0.004, -0.530)))  # Where the hull comes apart.
    vj.nose(d, 0.76, TUB, (1.72, 2.20))
    d.model("hull", parts.shovel_and_axe(), frame((-(TUB + 0.18), GUARD + 0.016, -1.24)), 0.70)
    # Guards behind the box only, down round the sprockets, and short flaps ahead.
    vj.guards(d, TUB, vj.tail_line(0.67, -2.16, 0.40, -0.50, GUARD))
    vj.guards(d, TUB, [(1.55, 1.125), (1.80, 1.125)])
    tvp.signs(d, "spain", 1.53, z + 0.14, (0.19, 0.125), proud=0.012)
    tvp.sign(d, "spain", (0.0, 0.84, -6), (0, 0, 1), (0.21, 0.14), "hull")

    vj.gear(d, TUB, (0.67, -2.16, 0.30), (0.80, 2.27, 0.245), (-1.71, -1.23, -0.75, -0.27, 0.26, 0.74, 1.22, 1.70), 0.188, (-0.99, 0.98), 0.49, (0.925, (-1.32, -0.44, 0.44, 1.32)))
    d.inside("engine", (-0.40, 0.46, -1.95), (0.40, 1.15, -0.75), cylinders=12, cylinderDisplacement=0.3667)
    d.inside("ammo", (-0.70, 0.46, -0.10), (0.70, 0.74, 0.90))
    d.inside("fuel", (-0.74, 0.46, -1.80), (-0.46, 1.00, -0.90))
    d.inside("fuel", (0.46, 0.46, -1.80), (0.74, 1.00, -0.90))
    return d
