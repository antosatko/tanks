"""Vercors: our own idea of a French answer to the specification of 1949. The Czech general who
wished for a loading machine gets one: a drum in the round tail of the turret. That does away
with the tired loader, so four men have the room of five. Large wheels overlap, a long low hull."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
import tvp_line as tvp
from byhand import SHAPED, Design, dished, few, frame, plates, turn
from parts import DARK, GLASS
from shapes import box, lathe, move, pipe, rod


def build():
    rp.wheels(22)
    SHAPED.update({"rp-road": few(dished(True, 10, 0.20, ((0.82, 0.90), (0.72, 0.40), (0.34, 0.30)), parts.PAINT), 22), "rp-roll": few(dished(True, 0, 0.20, ((0.82, 0.90), (0.72, 0.40), (0.34, 0.30)), parts.PAINT), 22)})
    d = Design("t9-vercors", "Vercors", 9, 37600, {"cylinders": 12, "cylinderDisplacement": 2.46, "tech": 0.95, "targetMaxRPM": 2600})
    h = rp.Hull(0.90, 1.47, 0.48, 0.86, 1.14, 1.55, 3.34, -3.34, 1.95, 0.0, 0.80)
    h.shape(d, plates(100, 50, 40, 25, 20))
    h.wings(d, 2.70, -3.04)
    h.eyes(d, 1.0)
    h.lamps(d, 0.085)
    d.add("hull", pipe([(-0.90, h.beak, h.nose + 0.004), (0.90, h.beak, h.nose + 0.004)], 0.016, 5), *[pipe([(s * 0.90, h.beak, h.nose), (s * 0.90, h.shelf, h.bow(0, h.shelf))], 0.014, 5) for s in (-1, 1)])
    # The driver sits high behind a cast hood, steeper than the bow, and looks out in three ways.
    hood = lambda t, k: [(-0.36 - x * k, h.deck - 0.16 + t, 1.80 + q * k) for x, q in ((-0.36, -0.30), (0.36, -0.30), (0.36, 0.20), (0.22, 0.40), (-0.22, 0.40), (-0.36, 0.20))]  # noqa: E731
    d.loft("hull", [hood(0, 1.0), hood(0.27, 0.90)], plates(90, 50, 40, 25))
    tvp.sliding_hatch(d, -0.36, h.deck + 0.11, 1.74)
    for a in (-36, 0, 36):
        at = frame((-0.36 - np.sin(np.radians(a)) * 0.30, h.deck + 0.045, 1.80 + np.cos(np.radians(a)) * 0.365 - (0.05 if a else 0)), turn(y=-a))
        d.model("hull", [(box((-0.075, -0.035, -0.04), (0.075, 0.035, 0.030)), None, "paint"), (box((-0.055, -0.018, 0.028), (0.055, 0.018, 0.036)), GLASS, "glass")], at)
    # Beside the driver, where a second man used to sit: rounds below, the fixed machine gun above.
    d.model("hull", parts.travel_lock(), h.spot(d, 0.18, 2.30), 1.2)
    d.add("hull", pipe([h.spot(d, x, 2.62 - abs(x) * 0.25)[:3, 3] + [0, 0.012, 0] for x in np.linspace(-0.74, 0.74, 9)], 0.022, 5))
    h.engine(d, -1.72, 0.34, False)
    seat = d.seat("hull", (0, 1.34, h.tail - 2), (0, 0, 1), (0, 1, 0))
    d.model("hull", parts.slats(0.50, 0.11, -0.11, 0.035, 6), seat)
    tvp.candles(d, h.tail - 0.03, 1.18, 1.20, 2)
    # Lockers let into the sides, flush, so that nothing burns or tears off: suits left, masks right.
    for s in (-1, 1):
        for q, long, band in ((0.95, 0.80, True), (0.02, 0.92, False), (-0.96, 0.92, False)):
            at = d.seat("hull", (s * 5, 1.345, q), (-s, 0, 0), (0, 0, 1))
            d.add("hull", move(box((-0.155, -0.01, -long / 2), (0.155, 0.030, long / 2), 0.985), at), *[move(rod((s * 0.158, 0.022, k - 0.05), (s * 0.158, 0.022, k + 0.05), 0.015, 6), at) for k in (-long * 0.3, long * 0.3)], move(mu.grip(0.07, 0.035, 0.008), at @ frame((-s * 0.10, 0.028, 0), turn(y=90))))
            if band:
                d.add("hull", move(box((-0.028, 0.028, -long * 0.46), (0.028, 0.034, long * 0.46)), at), colour=tvp.SIGN)
    h.rope(d, 1, -1.60, -2.90)

    z, deck = 0.24, h.deck
    e = deck + 0.02
    # The turret: a narrow nose, straight cheeks that lie back, and a round tail about the drum.
    drum_z, r = -1.34, 0.80
    arc = [(drum_z - r * np.sin(a), r * np.cos(a)) for a in np.radians(np.linspace(4, 82, 6))]
    rp.turret(d, z, deck, 0.92, [(1.24, 0.30), (1.02, 0.52), (0.06, 1.01), (-0.62, 0.99), *arc], [(0.86, 0.26), (0.72, 0.40), (-0.02, 0.72), (-0.60, 0.74), *[(drum_z + (q - drum_z) * 0.88, x * 0.88) for q, x in arc]], 0.66, plates(130, 70, 55, 25))
    pivot, top = np.array([0, deck + 0.39, z + 0.82]), deck + 0.68
    d.gun(pivot, 0, 100, 700, [(0.80, 0.115), (1.20, 0.105), (1.26, 0.090), (3.00, 0.076), (4.62, 0.066), (4.63, 0.110), (4.98, 0.110)], (-7, 18))
    # A cone of cast steel, after the last German ones, that throws shots off to the side.
    d.loft("gun-0", [tvp.oval(w, q, pivot[1], pivot[2] + t, 0.8) for w, q, t in ((0.33, 0.235, 0.08), (0.345, 0.25, 0.22), (0.335, 0.24, 0.40), (0.255, 0.19, 0.62), (0.17, 0.145, 0.80), (0.125, 0.12, 0.90))], 130, base=False, smooth=45)
    rp.coaxial(d, pivot, 0.215, 0.05, 0.50, 0.90)
    # The bow gun comes last, since the main gun has to be the first of all.
    at = d.hit("hull", (0.40, 1.24, 6), (0, 0, -1))[0]
    mu.bow_gun(d, 2, 0.40, 1.25, at[2] - 0.08, k=0.9)
    d.model("gun-0", parts.sight(), frame(pivot + [-0.225, 0.06, 0.52]), 0.9)
    for s in (-1, 1):  # A brake with one large window a side.
        d.dark("gun-0", move(box((-0.004, -0.060, -0.10), (0.004, 0.060, 0.10)), frame((s * 0.108, pivot[1], pivot[2] + 4.80))))
    tvp.cupola(d, -0.33, top, z - 0.34, 0.30, 0.18)
    mu.lid(d, "turret-0", 0.38, top, z - 0.30, 180, 0.25)
    tvp.thrower(d, 0.34, z + 0.20, 30)
    rp.scope(d, -0.30, top, z + 0.26, 1.1)
    # The drum: a plate over it that comes off to fill it, with its bolts, and the flap the cases leave by.
    at = frame((0, top, z + drum_z))
    d.add("turret-0", move(lathe([(0, 0), (0, 0.60), (0.025, 0.595), (0.025, 0.50), (0.05, 0.47), (0.05, 0)], "y", 30), at), *[move(box((-0.03, 0.045, 0.14), (0.03, 0.062, 0.44)), at @ frame((0, 0, 0), turn(y=a))) for a in np.arange(9) * 40.0])
    d.bolts("turret-0", *[(0.55 * np.cos(a), top + 0.025, z + drum_z + 0.55 * np.sin(a)) for a in np.arange(18) / 18 * 2 * np.pi], size=0.016, high=0.015)
    d.model("turret-0", parts.double_hatch(), frame((0, top + 0.045, z + drum_z)), 0.55)
    at = d.seat("turret-0", (0, deck + 0.36, -6), (0, 0, 1), (0, 1, 0))
    d.add("turret-0", move(lathe([(-0.02, 0), (-0.02, 0.16), (0.03, 0.15), (0.03, 0.10), (0.05, 0.09), (0.05, 0)], "y", 16), at), move(rod((-0.10, 0.03, 0.17), (0.10, 0.03, 0.17), 0.02, 6), at))
    d.model("turret-0", parts.ventilator(), frame((0.0, top, z - 0.50)), 0.95)
    d.model("turret-0", parts.antenna(), frame((-0.62, top - 0.03, z - 0.86)), 1.05)
    rp.lift(d, [(0.36, top - 0.01, z + 0.50), (0.58, top - 0.01, z - 0.88)], 0.065)
    for s in (-1, 1):
        tvp.plug(d, s, deck + 0.44, z - 0.02)
        for k in range(4):  # Smoke throwers in a row.
            seat = tvp.flank(d, s, deck + 0.28, z + 0.62 - 0.125 * k)
            d.add("turret-0", move(lathe([(-0.08, 0), (-0.08, 0.040), (0.13, 0.040), (0.13, 0.031), (0.09, 0)], "y", 8), frame(seat[:3, 3] + [s * 0.05, 0.03, 0], turn(x=34, z=-32 * s))))
        d.add("turret-0", pipe([tvp.flank(d, s, deck + 0.44, z + q)[:3, 3] + [s * k, 0, 0] for q, k in ((-0.34, 0), (-0.36, 0.065), (-0.90, 0.065), (-0.92, 0))], 0.013, 5))
    # Mesh round the tail, 20 cm off it, since the drum is behind.
    ring = [(-(r + 0.20) * np.cos(a), (r + 0.20) * np.sin(a)) for a in np.radians(np.linspace(8, 172, 15))]
    bent = lambda y: [(x, y, z + drum_z - q) for x, q in ring]  # noqa: E731
    d.add("turret-0", *[pipe(bent(deck + y), 0.014, 5) for y in (0.14, 0.56)])
    d.add("turret-0", *[pipe(bent(deck + y), 0.0055, 3) for y in (0.225, 0.31, 0.395, 0.48)], *[rod((x, deck + 0.14, z + drum_z - q), (x, deck + 0.56, z + drum_z - q), 0.0055, 3) for x, q in [((r + 0.2) * -np.cos(a), (r + 0.2) * np.sin(a)) for a in np.radians(np.linspace(8, 172, 34))]], colour=DARK, material="metal")
    d.add("turret-0", *[rod((-(r - 0.03) * np.cos(a), deck + y, z + drum_z - (r - 0.03) * np.sin(a)), (-(r + 0.20) * np.cos(a), deck + y, z + drum_z - (r + 0.20) * np.sin(a)), 0.013, 4) for a in np.radians((14, 58, 122, 166)) for y in (0.20, 0.50)])

    # Two rows of wheels that overlap; the inner row shows between the outer.
    inner = h.tub + 0.07
    d.running(h.tub, inner, 0.50, 0.060, 0.14, [("rp-idle", 0.70, 2.62, 0.27, [(0.06, 0.34)]), ("rp-drive", 0.74, -3.00, 0.30, [(0.05, 0.38)]),
              *[("rp-road", 0.47, q, 0.41, [(0.30, 0.17)]) for q in (1.98, 0.92, -0.14, -1.20, -2.26)], *[("rp-road", 0.47, q, 0.41, [(0.06, 0.17)]) for q in (1.45, 0.39, -0.67, -1.73)]], slack=0.05)
    d.inside("engine", (-0.55, 0.60, -2.90), (0.55, 1.42, -1.75), cylinders=12, cylinderDisplacement=2.46)
    d.inside("ammo", (0.2, 0.60, 1.0), (0.84, 1.1, 1.9))
    d.inside("ammo", (-0.52, deck + 0.14, z + drum_z - 0.5), (0.52, deck + 0.50, z + drum_z + 0.45), "turret-0")
    d.inside("fuel", (-0.85, 0.60, -1.6), (-0.45, 1.3, -0.6))
    d.optic("turret-0", frame((-0.33, 2.38, 0.18)))
    return d
