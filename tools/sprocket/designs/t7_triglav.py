"""Triglav: our own idea of a Yugoslav answer to the TVP's first requirement, of October 1945.
A cast dome on a sloping welded hull, five large wheels a side, a crew of five. The driver sits
behind a plate steeper than the bow, mesh hangs off the sides, a grenade thrower sits in the roof."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
import tvp_line as tvp
from byhand import SHAPED, Design, few, frame, holed, plates, spoked, turn
from parts import GLASS
from shapes import box, lathe, move, pipe


def build():
    rp.wheels(24)
    SHAPED.update({"rp-road": few(holed(5, 0.135, 0.60, hub=0.30, squash=1.7), 24), "rp-idle": spoked(6)})
    d = Design("t7-triglav", "Triglav", 7, 32400, {"cylinders": 12, "cylinderDisplacement": 3.24, "tech": 0.72, "targetMaxRPM": 1900})
    h = rp.Hull(0.88, 1.40, 0.42, 0.90, 1.05, 1.52, 3.02, -3.12, 1.55, 0.0, 0.62)
    h.shape(d, plates(65, 40, 40, 20, 20))
    h.wings(d, 2.62, -2.86)
    h.eyes(d, 1.0)
    # A steeper box stands out of the bow before the driver, on the left; the lid is on the roof.
    y0, zf = 1.12, h.bow(0, 1.16)
    d.loft("hull", [[(-0.66, y, h.bow(0, y) - 0.03), (-0.10, y, h.bow(0, y) - 0.03), (-0.10, y, zf - 0.16 * (y - y0)), (-0.66, y, zf - 0.16 * (y - y0))] for y in (y0, 1.50)] + [[(-0.62, 1.56, h.bow(0, 1.50) - 0.10), (-0.14, 1.56, h.bow(0, 1.50) - 0.10), (-0.14, 1.56, zf - 0.13), (-0.62, 1.56, zf - 0.13)]], plates(65, 40, 40, 20))
    face = frame((-0.38, 1.40, zf - 0.040), turn(x=9))
    d.model("hull", parts.viewport(0.17, 0.075, -0.06, 0.035), face)
    tvp.sliding_hatch(d, -0.38, h.deck, 1.80)
    mu.lid(d, "hull", 0.42, h.deck, 1.72, 180, 0.25)
    d.model("hull", [(box((-0.09, 0, -0.045), (0.09, 0.085, 0.045), 0.88), None, "paint"), (box((-0.06, 0.03, 0.040), (0.06, 0.066, 0.047)), GLASS, "glass")], frame((0.42, h.deck, 2.04)))
    deck, z = h.deck, 0.32
    e = deck + 0.03
    # A dome like a loaf: round in plan, its cheeks lie back, a short tail with the ready rounds.
    d.cast("turret-0", [(1.04, e + 0.10, e + 0.26, e + 0.44, 0.36, 0.44, 0.26), (0.86, e + 0.03, e + 0.21, e + 0.53, 0.55, 0.70, 0.34), (0.48, e, e + 0.17, e + 0.63, 0.75, 0.95, 0.45), (0.02, e, e + 0.16, e + 0.70, 0.84, 1.06, 0.56), (-0.45, e, e + 0.17, e + 0.71, 0.82, 1.03, 0.56), (-0.88, e + 0.03, e + 0.21, e + 0.67, 0.66, 0.86, 0.48), (-1.18, e + 0.11, e + 0.28, e + 0.58, 0.44, 0.62, 0.34), (-1.34, e + 0.20, e + 0.33, e + 0.47, 0.22, 0.36, 0.16)], plates(100, 70, 60, 20), count=18, bulge=(0.14, 0.86), belly=0.7)
    for p in d.plates:
        if p.node == "turret-0":
            p.points[:, 2] += z
    d.add("turret-0", move(lathe([(-0.02, 0), (-0.02, 0.90), (0.05, 0.90), (0.05, 0)], "y", 30), frame((0, deck, z))))
    d.turret((0, deck, z), 1.78)
    pivot, top = np.array([0, e + 0.31, z + 0.72]), e + 0.70
    d.loft("turret-0", [tvp.oval(0.42, 0.225, pivot[1], z + 0.86), tvp.oval(0.40, 0.215, pivot[1], z + 1.06), tvp.oval(0.37, 0.19, pivot[1], z + 1.10)], 70, base=False)
    # One mount for the gun, the machine gun and the sight: a single hole in the turret's face.
    d.gun(pivot, 0, 88, 560, [(0.74, 0.108), (1.05, 0.102), (1.10, 0.082), (2.50, 0.066), (3.78, 0.058), (3.79, 0.070), (3.89, 0.070)], (-6, 20))
    d.loft("gun-0", [tvp.oval(w, q, pivot[1], pivot[2] + t) for w, q, t in ((0.345, 0.17, 0.20), (0.35, 0.175, 0.46), (0.30, 0.155, 0.56), (0.17, 0.125, 0.68), (0.13, 0.12, 0.76))], 100, base=False, smooth=40)
    rp.coaxial(d, pivot, 0.225, 0.02, 0.50, 0.82)
    d.model("gun-0", parts.sight(), frame(pivot + [-0.235, 0.04, 0.53]), 0.9)
    # The bow gun is the second gun of the requirement; its cradle would take the flamethrower too.
    mu.bow_gun(d, 2, 0.42, 1.27, h.bow(0, 1.27) - 0.05, k=1.05)

    tvp.cupola(d, -0.34, top, z - 0.36, 0.29, 0.17, flag=True)
    roof = lambda x, q: tvp.roof(d, x, z + q)  # noqa: E731
    d.add("turret-0", move(lathe([(-0.12, 0), (-0.12, 0.31), (0, 0.285), (0, 0)], "y", 20), frame((0.33, top - 0.01, z - 0.36))))
    mu.lid(d, "turret-0", 0.33, top - 0.01, z - 0.36, 180, 0.25)
    tvp.thrower(d, 0.30, z + 0.16, 25)
    d.model("turret-0", parts.ventilator(), roof(0.0, -0.92), 0.95)
    at = roof(-0.27, 0.30)
    d.add("turret-0", move(lathe([(-0.03, 0), (-0.03, 0.11), (0.03, 0.10), (0.03, 0)], "y", 14), at), move(box((-0.06, 0.02, -0.05), (0.06, 0.11, 0.05), 0.9), frame(at[:3, 3])))
    d.model("turret-0", [(box((-0.045, 0.05, 0.046), (0.045, 0.09, 0.052)), GLASS, "glass")], frame(at[:3, 3]))
    for s in (-1, 1):
        tvp.plug(d, s, e + 0.36, z + 0.10)
        for q, y in ((0.55, 0.42), (-0.86, 0.46)):
            tvp.lift_eye(d, tvp.flank(d, s, e + y, z + q))
        rail = [tvp.flank(d, s, e + 0.42, z + q)[:3, 3] + [s * k, 0, 0] for q, k in ((-0.12, 0), (-0.12, 0.07), (-0.40, 0.075), (-0.68, 0.07), (-0.68, 0))]
        d.add("turret-0", pipe(rail, 0.014, 5))
        # The seam that the two halves of the mould left.
        d.add("turret-0", pipe([tvp.flank(d, s, e + (0.20 if q > -0.6 else 0.20 + (-0.6 - q) * 0.14), z + q)[:3, 3] for q in np.linspace(0.80, -1.18, 13)], 0.010, 4))
    d.model("turret-0", parts.antenna(), roof(0.52, -0.62), 1.05)
    d.add("turret-0", move(box((-0.46, 0.0, -0.14), (0.46, 0.012, 0.14)), frame((0, e + 0.21, z - 1.44))), *[pipe([(k, e + 0.215, z - 1.25), (k, e + 0.215, z - 1.57), (k, e + 0.36, z - 1.58)], 0.012, 5) for k in (-0.44, -0.15, 0.15, 0.44)], pipe([(-0.46, e + 0.36, z - 1.58), (0.46, e + 0.36, z - 1.58)], 0.012, 5))
    tvp.rolled_sheet(d, "turret-0", frame((0, e + 0.32, z - 1.45)), 0.42, 0.095)

    # Mesh 20 cm off the side of the hull, in three frames that lift off.
    for s in (-1, 1):
        tvp.netting(d, s, h.out + 0.20, 0.80, 1.42, 1.55, -2.35, 3, 0.105)
    h.engine(d, -1.12, 0.30, True)
    tvp.candles(d, h.tail - 0.02, 0.92, 0.0, 4)
    # Drums of fuel, a chest for the suits on the left where the crew mounts, masks behind it.
    for s in (-1, 1):
        side = lambda q: d.seat("hull", (s * 4, 1.30, q), (-s, 0, 0), (0, 0, 1))  # noqa: E731, B023
        for q in (-1.95,) if s < 0 else (-1.95, -1.15):
            at = side(q)
            d.add("hull", move(lathe([(-0.34, 0), (-0.34, 0.12), (-0.32, 0.135), (0.32, 0.135), (0.34, 0.12), (0.34, 0)], "z", 14), at @ frame((0, 0.10, 0))), *[move(lathe([(k - 0.02, 0), (k - 0.02, 0.142), (k + 0.02, 0.142), (k + 0.02, 0)], "z", 14), at @ frame((0, 0.10, 0))) for k in (-0.2, 0.2)])
    h.links(d, 1, (0.75, 0.58, 0.41, 0.24))
    at = d.seat("hull", (-4, 1.30, -0.55), (1, 0, 0), (0, 0, 1))
    d.add("hull", move(box((-0.16, -0.05, -0.36), (0.16, 0.16, 0.36), 0.96), at), move(box((-0.17, 0.158, -0.37), (0.17, 0.172, 0.37), 0.96), at))
    d.add("hull", move(box((-0.03, 0.17, -0.33), (0.03, 0.176, 0.33)), at), colour=tvp.SIGN)
    h.lamps(d, 0.09)
    d.model("hull", parts.shovel_and_axe(), frame((0.62, h.deck, -0.80), turn(y=0)), 0.9)

    h.run(d, 0.44, 0.055, (1.90, 1.00, 0.02, -0.96, -1.92), 0.405, (0.66, 2.55, 0.27), (0.66, -2.76, 0.30), slack=0.05)
    d.inside("engine", (-0.5, 0.52, -2.35), (0.5, 1.4, -1.2), cylinders=12, cylinderDisplacement=3.24)
    d.inside("ammo", (0.3, 0.52, -0.6), (0.84, 0.9, 1.0))
    d.inside("ammo", (-0.3, 1.80, -0.92), (0.3, 2.10, -0.55), "turret-0")
    d.inside("fuel", (-0.84, 0.52, -1.1), (-0.5, 1.3, 0.3))
    d.optic("turret-0", frame((-0.34, 2.36, 0.06)))
    # The partisans' star on the dome, the flag on the bow and the tail, a number behind the star.
    tvp.signs(d, "partisan", e + 0.27, z + 0.30, (0.27, 0.27), proud=0.024)
    tvp.signs(d, "no-1204", e + 0.27, z - 0.44, (0.44, 0.17), proud=0.034)
    tvp.sign(d, "yugoslavia", (0.0, 1.12 + 1.5, 2.68 + 3.0), (0, -0.5, -1), (0.32, 0.20), "hull")
    tvp.sign(d, "yugoslavia", (0.70, 1.28, -6), (0, 0, 1), (0.28, 0.17), "hull")
    d.grow(1.11)
    return d
