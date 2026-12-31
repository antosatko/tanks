"""Vercors: our own idea of a French answer to the specification of 1949. A big brother of the
AMX-13: one long flat plate for a bow, a turret in two halves of which the upper rocks with the gun
between two tall cheeks, so that the machine in its long tail always lines up with the barrel, and
under it all the double wheels of a lorry on tyres filled with air."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
import tvp_line as tvp
from byhand import SHAPED, Design, few, frame, plates, turn
from parts import CANVAS, GLASS, PAINT, STEEL
from shapes import TAU, box, drum, flat, join, lathe, move, pipe, rod


def tyre(wheel, x, sides, outer):
    """A lorry's wheel: a fat grooved tyre, a rim with a lip, and deep inside it a disc with hand
    holes and a ring of nuts round the hub."""
    r, w = wheel.radius, wheel.width
    rim = r * 0.58
    if not outer:  # Its twin behind it shows only its shoulders.
        return [(lathe([(x, 0), (x, r * 0.88), (x + w * 0.2, r), (x + w * 0.8, r), (x + w, r * 0.88), (x + w, 0)], "x", min(sides, 14)), rp.TYRE, "rubber")]
    tread = [(k, r * (1, 1, 0.965, 0.965, 1, 1)[i]) for i, k in enumerate((0.18, 0.34, 0.37, 0.63, 0.66, 0.82))]
    fat = lathe([(x + w * 0.12, rim), (x - w * 0.02, r * 0.74), (x - w * 0.01, r * 0.88), *[(x + w * k, q) for k, q in tread], (x + w * 1.01, r * 0.88), (x + w * 1.02, r * 0.74), (x + w * 0.88, rim)], "x", sides)
    face = x + w * 0.42
    dish = lathe([(x + w * 0.80, rim), (x + w * 1.02, rim * 1.05), (x + w * 1.04, rim * 0.97), (x + w * 0.92, rim * 0.90), (face, rim * 0.86), (face + w * 0.10, rim * 0.50), (face + w * 0.10, rim * 0.34), (x + w * 0.96, rim * 0.28), (x + w * 1.02, rim * 0.20), (x + w * 1.02, 0)], "x", sides)
    ring = lambda n, q: [(0, rim * q * np.cos(a), rim * q * np.sin(a)) for a in np.arange(n) / n * TAU]  # noqa: E731
    nuts = [move(drum(0.017, face + w * 0.08, face + w * 0.26, "x", 4), frame(p)) for p in ring(8, 0.43)]
    holes = [move(drum(rim * 0.135, face + w * 0.02, face + w * 0.07, "x", 6), frame(p)) for p in ring(6, 0.68)]
    return [(fat, rp.TYRE, "rubber"), (dish, PAINT, "paint"), (join(*nuts), STEEL, "metal"), (join(*holes), (0.02, 0.02, 0.02), "rubber")]


def build():
    rp.wheels(20)
    SHAPED.update({"rp-road": few(tyre, 20)})
    d = Design("t9-vercors", "Vercors", 9, 37600, {"cylinders": 12, "cylinderDisplacement": 2.46, "tech": 0.95, "targetMaxRPM": 2600})
    h = rp.Hull(0.92, 1.50, 0.48, 0.74, 1.12, 1.50, 3.00, -3.30, 1.62, 0.0, 0.30)
    h.shape(d, plates(90, 50, 40, 25, 20))
    h.wings(d, 2.60, -3.02)
    h.eyes(d, 1.05)
    h.lamps(d, 0.085)
    h.driver(d, -0.42, 1.30)
    # Across the bow a bar against splashes, a spare tyre, links, the two eyes of the towing cable.
    plate = lambda x, q: h.spot(d, x, q)  # noqa: E731
    d.add("hull", move(box((-0.84, 0, -0.010), (0.84, 0.06, 0.010)), plate(0, 1.92)), *[move(box((x - 0.008, 0, -0.07), (x + 0.008, 0.05, 0.0)), plate(0, 1.92)) for x in (-0.6, -0.2, 0.2, 0.6)])
    at = plate(0.50, 2.36)
    d.add("hull", move(lathe([(0.0, 0.16), (0.0, 0.28), (0.04, 0.315), (0.13, 0.315), (0.17, 0.28), (0.17, 0.16)], "y", 20), at), colour=rp.TYRE, material="rubber")
    d.add("hull", move(lathe([(0.0, 0), (0.0, 0.17), (0.15, 0.18), (0.08, 0.13), (0.08, 0)], "y", 16), at), move(rod((-0.31, 0.18, 0), (0.31, 0.18, 0), 0.016, 5), at))
    # The deck: a round fan between long grilles, two silencers that lie on the rear guards.
    y, back = h.deck, h.tail + 0.40
    d.add("hull", box((-0.80, y, back), (0.80, y + 0.022, -1.62)))
    d.model("hull", parts.round_vent(), frame((0, y + 0.02, -2.32)), 0.98)
    for s in (-1, 1):
        d.model("hull", parts.slats(0.15, 0.58, -0.58, 0.032, 12), frame((s * 0.63, y + 0.02, -2.32)))
        at = frame((s * 1.32, h.shelf + 0.13, -2.40))
        d.add("hull", move(lathe([(-0.46, 0), (-0.46, 0.085), (-0.42, 0.105), (0.42, 0.105), (0.46, 0.085), (0.46, 0)], "z", 14), at), move(pipe([(0, 0, -0.44), (0, 0.02, -0.66), (0, 0.10, -0.76)], 0.045, 8), at), colour=parts.RUST, material="metal")
        d.add("hull", *[move(lathe([(k - 0.02, 0), (k - 0.02, 0.112), (k + 0.02, 0.112), (k + 0.02, 0)], "z", 14), at) for k in (-0.25, 0.25)])
        # Chests along the guards, rounded off at both ends; the band marks the suits.
        for q, long, band in ((1.05, 0.70, True), (0.22, 0.80, False), (-0.68, 0.86, False)):
            at = tvp.upright(d.seat("hull", (s * 5, h.shelf + 0.20, q), (-s, 0, 0), (0, 0, 1)), s)
            tvp.chest(d, "hull", at, (long, 0.30, 0.22), band=band)
    tvp.candles(d, h.tail - 0.03, 1.16, 1.22, 2)

    z, deck = -0.10, h.deck
    e = deck + 0.02
    # The lower half: a ring, a sloping plate ahead, and the two cheeks that hold the pins.
    ring = lambda w, y: [(w * np.cos(a), e + y, z + w * np.sin(a)) for a in np.radians(np.arange(24) * 15.0)]  # noqa: E731
    d.loft("turret-0", [ring(0.94, 0.0), ring(0.98, 0.06), ring(0.93, 0.15)], plates(100, 70, 55, 25), smooth=50)
    d.loft("turret-0", [[(x, e + y, z + q) for q, y in ((-0.50, 0.10), (-0.50, 0.17), (0.66, 0.24), (0.76, 0.22), (0.92, 0.04), (0.60, 0.04))] for x in (-0.70, 0.70)], 100)
    cheek = ((-0.62, 0.10), (-0.54, 0.40), (-0.30, 0.66), (0.22, 0.66), (0.52, 0.46), (0.84, 0.12), (0.70, 0.06))
    for s in (-1, 1):
        d.loft("turret-0", [[(s * (x - k * (0.4 if y > 0.3 else 0)), e + y, z + q * (1 - k)) for q, y in cheek[::s]] for x, k in ((0.69, 0.0), (0.84, 0.0), (0.88, 0.10))], 80, base=False)
        at = frame((s * 0.84, e + 0.42, z - 0.02))
        d.add("turret-0", move(lathe([(0, 0), (0, 0.165), (0.045, 0.15), (0.045, 0.10), (0.065, 0.085), (0.065, 0)], "x", 18), at @ frame((0, 0, 0), turn(y=0 if s > 0 else 180))))
        d.bolts("turret-0", *[(s * 0.883, e + 0.42 + 0.125 * np.cos(a), z - 0.02 + 0.125 * np.sin(a)) for a in np.arange(8) / 8 * TAU], size=0.014, high=0.012, out=(s, 0, 0))
        d.bolts("turret-0", *[(s * 0.862, e + 0.20, z + q) for q in np.linspace(-0.48, 0.60, 7)], size=0.014, high=0.024, out=(s, 0, 0))
    d.turret((0, deck, z), 1.84)
    pivot, top = np.array([0, e + 0.42, z]), e + 0.88
    # The gun, with the broad brake of one window.
    d.gun(pivot, 0, 100, 700, [(1.22, 0.150), (1.30, 0.128), (1.62, 0.115), (1.68, 0.092), (3.50, 0.078), (4.98, 0.068), (4.99, 0.098), (5.04, 0.125), (5.30, 0.125), (5.35, 0.100), (5.42, 0.100)], (-6, 10))
    for s in (-1, 1):
        d.dark("gun-0", move(box((-0.004, -0.055, -0.09), (0.004, 0.055, 0.09)), frame((s * 0.123, pivot[1], pivot[2] + 5.17))))
    # The upper half, welded of flat plates: a wedge ahead, a flat roof, a tail like a long box.
    d.ribs("gun-0", [(z + q, [(x, e + y) for x, y in half]) for q, half in (
        (1.08, ((0.17, 0.29), (0.22, 0.35), (0.22, 0.49), (0.16, 0.55))),
        (0.86, ((0.40, 0.24), (0.48, 0.32), (0.48, 0.54), (0.36, 0.66))),
        (0.34, ((0.52, 0.20), (0.62, 0.32), (0.62, 0.70), (0.47, 0.88))),
        (-0.62, ((0.54, 0.20), (0.64, 0.34), (0.64, 0.74), (0.50, 0.89))),
        (-0.86, ((0.55, 0.30), (0.78, 0.42), (0.76, 0.74), (0.58, 0.885))),
        (-1.86, ((0.55, 0.46), (0.76, 0.53), (0.72, 0.74), (0.55, 0.84))))], plates(140, 70, 50, 25))
    # A cast collar round the barrel. Canvas in folds closes the gap under the wedge.
    d.loft("gun-0", [tvp.oval(a, b, pivot[1], z + q, 0.5) for a, b, q in ((0.205, 0.125, 1.06), (0.21, 0.135, 1.14), (0.17, 0.125, 1.22))], 140, base=False, smooth=45)
    fold = [(0.21, 0.72), (0.24, 0.92), (0.275, 0.80), (0.30, 0.94), (0.335, 0.80), (0.36, 0.86)]
    d.add("turret-0", flat([t for (y, q), (v, w) in zip(fold, fold[1:]) for i in range(8) for a, b in [(-0.60 + 0.15 * i, -0.45 + 0.15 * i)] for t in ([(a, e + y, z + q), (b, e + y, z + q), (b, e + v, z + w)], [(a, e + y, z + q), (b, e + v, z + w), (a, e + v, z + w)])]), colour=tuple(np.array(CANVAS) * 0.62))
    rp.coaxial(d, pivot, 0.30, 0.10, 0.80, 1.16)
    up = lambda x, q: tvp.roof(d, x, z + q, "gun-0")  # noqa: E731
    d.model("gun-0", parts.sight(), frame((-0.30, e + 0.52, z + 0.90)), 0.9)
    tvp.cupola(d, -0.22, top, z - 0.30, 0.27, 0.22, node="gun-0")
    mu.lid(d, "gun-0", 0.28, top, z - 0.36, 180, 0.21)
    tvp.thrower(d, 0.24, z + 0.12, 30, node="gun-0")
    at = up(-0.24, 0.20)[:3, 3]
    d.add("gun-0", box(at + [-0.10, -0.03, -0.09], at + [0.10, 0.12, 0.09], 0.88))
    d.model("gun-0", [(box(at + [-0.07, 0.035, 0.080], at + [0.07, 0.095, 0.092]), GLASS, "glass")], np.eye(4))
    # Doors over the two drums of the machine, a flap behind for empty cases, a fan before them.
    for s in (-1, 1):
        at = up(s * 0.26, -1.38)
        d.add("gun-0", move(box((-0.21, -0.01, -0.36), (0.21, 0.022, 0.36), 0.985), at), move(mu.grip(0.08, 0.04, 0.008), at @ frame((0, 0.02, 0))), *[move(rod((s * 0.21, 0.02, k - 0.06), (s * 0.21, 0.02, k + 0.06), 0.018, 6), at) for k in (-0.22, 0.22)])
        tvp.lift_eye(d, up(s * 0.40, 0.28), 0.06, "gun-0")
        tvp.lift_eye(d, up(s * 0.48, -1.76), 0.06, "gun-0")
        tvp.plug(d, s, e + 0.58, z - 1.02, "gun-0")
        for k in range(2):  # Smoke throwers in pairs on the cheeks.
            for q in (0.24, 0.36):
                seat = tvp.flank(d, s, e + q, z - 0.30 - 0.11 * k)
                d.add("turret-0", move(lathe([(-0.08, 0), (-0.08, 0.040), (0.13, 0.040), (0.13, 0.031), (0.09, 0)], "y", 8), frame(seat[:3, 3] + [s * 0.045, 0.0, 0], turn(x=50, z=-22 * s))))
        d.add("gun-0", pipe([tvp.flank(d, s, e + 0.76, z + q, "gun-0")[:3, 3] + [s * k, 0, 0] for q, k in ((0.10, 0), (0.08, 0.05), (-0.44, 0.05), (-0.46, 0))], 0.012, 5))
        d.add("gun-0", *[pipe([(s * x, e + y, z + q) for q, x, y in ((-0.88, 0.782, 0.42), (-1.84, 0.762, 0.53))], 0.012, 4)])
    # Two round lids behind, as on every French turret of the kind, a rack with sheets under them.
    for s in (-1, 1):
        at = d.seat("gun-0", (s * 0.28, e + 0.66, -6), (0, 0, 1), (0, 1, 0))
        d.add("gun-0", move(lathe([(0, 0), (0, 0.125), (0.03, 0.115), (0.04, 0.05), (0.04, 0)], "y", 14), at))
    y, back = e + 0.48, z - 1.84
    d.add("gun-0", *[pipe([(-0.52, y + q, back), (-0.52, y + q, back - 0.28), (0.52, y + q, back - 0.28), (0.52, y + q, back)], 0.012, 5) for q in (0.0, 0.12)], *[rod((x, y, back - 0.28), (x, y + 0.12, back - 0.28), 0.010, 4) for x in (-0.52, -0.17, 0.17, 0.52)])
    tvp.rolled_sheet(d, "gun-0", frame((0, y + 0.09, back - 0.15)), 0.44, 0.09)
    d.model("gun-0", parts.ventilator(), up(0.0, -0.82), 0.85)
    d.model("gun-0", parts.antenna(), up(-0.52, -0.92), 1.0)
    # Its name on the flanks as every French crew paints it, the roundel, the cross of Lorraine.
    tvp.signs(d, "vercors", e + 0.62, z - 1.46, (0.62, 0.15), "gun-0", 0.010)
    tvp.signs(d, "cc982c8f", e + 0.60, z - 0.73, (0.20, 0.20), "gun-0", 0.030)
    tvp.sign(d, "lorraine", (-0.05, 5, 2.36), (0, -1, 0), (0.24, 0.34), "hull", up=(0, 1, -1))
    tvp.sign(d, "france", (-0.50, 5, 2.62), (0, -1, 0), (0.30, 0.19), "hull", up=(0, 1, -1))
    tvp.sign(d, "france", (-0.62, 1.32, -6), (0, 0, 1), (0.13, 0.13), "hull")
    tvp.sign(d, "no-47", (-0.28, 1.32, -6), (0, 0, 1), (0.48, 0.13), "hull")

    # Five double wheels a side, four rollers over them.
    inner = h.tub + 0.07
    road, r, thick = (1.76, 0.83, -0.10, -1.03, -1.96), 0.415, 0.060
    d.running(h.tub, inner, 0.50, thick, 0.14, [("rp-idle", 0.72, 2.56, 0.28, [(0.06, 0.34)]), ("rp-drive", 0.74, -2.80, 0.30, [(0.05, 0.38)]), *[("rp-road", r + thick, q, r, [(0.03, 0.20), (0.27, 0.20)]) for q in road], *[("rp-roll", 0.985, q, 0.080, [(0.08, 0.30)], True) for q in (1.30, 0.36, -0.56, -1.50)]], slack=0.03)
    for s in (-1, 1):
        for q in road:  # Arms that trail, with a rubber block over each.
            d.add("hull", rod((s * (h.tub + 0.03), r + thick, q), (s * (h.tub + 0.03), 0.62, q + 0.38), 0.05, 6), move(drum(0.085, 0, 0.055, "x", 10), frame((h.tub if s > 0 else -h.tub - 0.055, 0.62, q + 0.38))))
    d.inside("engine", (-0.55, 0.60, -2.90), (0.55, 1.42, -1.65), cylinders=12, cylinderDisplacement=2.46)
    d.inside("ammo", (0.2, 0.60, 1.0), (0.84, 1.1, 1.9))
    d.inside("ammo", (-0.46, e + 0.54, z - 1.75), (0.46, e + 0.72, z - 1.10), "gun-0")
    d.inside("fuel", (-0.85, 0.60, -1.6), (-0.45, 1.3, -0.6))
    d.optic("gun-0", frame((-0.22, top + 0.13, z - 0.04)))
    return d
