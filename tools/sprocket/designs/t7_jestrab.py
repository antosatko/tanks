"""Jestřáb, the goshawk: our own idea of the raptors just after the war. The bow is cast in one
piece, round as a boat's, and so is the turret, with a tail behind and the ends of a rangefinder
at its flanks. A 75 mm gun has a brake of two slots."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
from byhand import Design, frame, plates
from parts import CANVAS, DARK, GLASS
from shapes import box, flat, lathe, move, pipe, rod

COVER = (0.235, 0.240, 0.165)


def build():
    rp.wheels(22)
    d = Design("t7-jestrab", "Jestřáb", 7, 22300, {"cylinders": 12, "cylinderDisplacement": 2.3, "tech": 0.88, "targetMaxRPM": 2700})
    h = rp.Hull(0.86, 1.36, 0.44, 0.84, 1.08, 1.49, 1.78, -3.04, 0.35, 0.0)
    h.shape(d, plates(60, 45, 32, 20, 15))
    # The bow: one casting that runs up from a blunt nose to the roof, bolted on by a flange.
    d.cast("hull", [(1.30, 0.44, 0.92, 1.475, 0.72, 0.855, 0.66), (1.62, 0.44, 0.92, 1.455, 0.72, 0.855, 0.60), (2.00, 0.46, 0.89, 1.335, 0.70, 0.85, 0.52), (2.34, 0.52, 0.86, 1.18, 0.62, 0.80, 0.43), (2.60, 0.60, 0.84, 1.035, 0.50, 0.68, 0.33), (2.76, 0.69, 0.83, 0.94, 0.34, 0.49, 0.20), (2.82, 0.76, 0.83, 0.88, 0.20, 0.32, 0.10)], plates(90, 60, 45, 25), count=12, bulge=(0.25, 0.62), belly=0.7)
    h.nose, h.sweep = 2.83, 0.18
    joint = [d.hit("hull", (x, 5, 1.70), (0, -1, 0))[0] for x in np.linspace(-0.76, 0.76, 13)]
    d.add("hull", pipe(joint, 0.016, 5))
    d.bolts("hull", *[p + [0, 0.004, 0.055] for p in joint], size=0.017, high=0.018)
    h.wings(d, 2.44, -2.78)
    h.corner = (np.array([1.13, 1.085, 1.98]),) * 2  # The lamps stand on the guards.
    h.lamps(d, 0.085)
    h.driver(d, -0.37, 1.24)
    h.eyes(d, 0.95)
    h.engine(d, -1.38, wide=0.28)
    h.case(d, -1, 0.30, 1.05, 0.20)
    h.case(d, -1, -0.75, 0.15, 0.20)
    h.case(d, 1, -0.95, 0.40, 0.20)
    h.links(d, 1, (1.10, 0.93, 0.76, 0.59))
    h.rope(d, 1, -1.10, -2.55)
    # A bent bar against splashes, a lock for the gun, links in a rack, a horn, eyes to lift it by.
    d.add("hull", pipe([d.hit("hull", (x, 5, 2.16 - 0.30 * (x / 0.62) ** 2), (0, -1, 0))[0] + [0, 0.012, 0] for x in np.linspace(-0.62, 0.62, 11)], 0.022, 5))
    d.model("hull", parts.travel_lock(), h.spot(d, 0.0, 1.90), 1.3)
    for x in np.linspace(-0.255, 0.255, 4):
        at = h.spot(d, x, 2.40)
        d.add("hull", move(box((-0.077, 0, -0.10), (0.077, 0.045, 0.10), 0.94), at), move(box((-0.02, 0.04, -0.04), (0.02, 0.095, 0.04), 0.5), at), colour=rp.LINK, material="metal")
    d.add("hull", *[pipe([h.spot(d, x, z)[:3, 3] + [0, 0.055, 0] for x in np.linspace(-0.36, 0.36, 5)], 0.011, 5) for z in (2.33, 2.47)])
    horn = h.spot(d, 0.55, 1.94)
    d.add("hull", move(lathe([(0, 0), (0, 0.05), (0.03, 0.05), (0.05, 0.03), (0.07, 0.03), (0.08, 0.055), (0.08, 0)], "y", 12), horn), move(pipe([(-0.08, 0, 0), (-0.08, 0.12, 0), (0.08, 0.12, 0), (0.08, 0, 0)], 0.009, 4), horn))
    for s in (-1, 1):
        at = h.spot(d, s * 0.68, 1.80)
        d.add("hull", move(pipe([(0, -0.02, -0.07), (0, 0.08, -0.045), (0, 0.08, 0.045), (0, -0.02, 0.07)], 0.018, 6), at))
    # Skirts over the upper wheels, in three lengths a side.
    for s in (-1, 1):
        x = s * (h.out + 0.055)
        for a, b in ((1.95, 0.72), (0.69, -0.72), (-0.75, -2.35)):
            d.loft("hull", [[(q, 1.05, a), (q, 0.76, a - (0.16 if a > 1.9 else 0)), (q, 0.76, b + (0.16 if b < -2 else 0)), (q, 1.05, b)] for q in (x, x + s * 0.012)], 8, base=False)
            d.bolts("hull", *[(x + s * 0.012, 1.01, z) for z in np.linspace(a - 0.10, b + 0.10, 5)], size=0.016, high=0.012, out=(s, 0, 0))

    z, deck = 0.0, h.deck
    # The turret is cast: cheeks that lie back, steep flanks, a tail that hangs over the deck.
    e = deck + 0.02
    d.cast("turret-0", [(1.00, e + 0.05, e + 0.24, e + 0.47, 0.42, 0.50, 0.34), (0.84, e + 0.01, e + 0.20, e + 0.52, 0.54, 0.66, 0.40), (0.42, e, e + 0.17, e + 0.59, 0.68, 0.86, 0.48), (-0.10, e, e + 0.17, e + 0.645, 0.74, 0.95, 0.55), (-0.55, e + 0.01, e + 0.20, e + 0.66, 0.70, 0.93, 0.56), (-0.95, e + 0.10, e + 0.27, e + 0.64, 0.62, 0.82, 0.51), (-1.40, e + 0.16, e + 0.31, e + 0.59, 0.54, 0.69, 0.43), (-1.58, e + 0.21, e + 0.34, e + 0.53, 0.46, 0.58, 0.36)], plates(100, 60, 45, 20), count=16, bulge=(0.16, 0.80), belly=0.6)
    d.add("turret-0", move(lathe([(-0.03, 0), (-0.03, 0.80), (0.03, 0.80), (0.03, 0)], "y", 28), frame((0, deck, z))))
    # A ring on the deck that keeps splinters from the gap.
    d.add("hull", move(lathe([(0, 0.89), (0.035, 0.90), (0.035, 0.93), (0, 0.98)], "y", 32), frame((0, deck, z))))
    d.turret((0, deck, z), 1.58)
    pivot, top = np.array([0, deck + 0.34, 0.66]), deck + 0.665
    roof = lambda x, q: d.hit("turret-0", (x, 5, z + q), (0, -1, 0))[0]  # noqa: E731
    flank = lambda s, y, q: d.seat("turret-0", (s * 3, deck + y, z + q), (-s, 0, 0), (0, 1, 0))  # noqa: E731
    # The rim the gun looks out of, and a canvas in folds between it and the mantlet.
    a = np.radians(np.arange(16) * 22.5 + 11.25)
    oval = lambda w, h, q: [(np.sign(np.cos(t)) * abs(np.cos(t)) ** 0.5 * w, pivot[1] + np.sign(np.sin(t)) * abs(np.sin(t)) ** 0.5 * h, q) for t in a]  # noqa: E731
    d.loft("turret-0", [oval(0.50, 0.265, 0.84), oval(0.49, 0.255, 1.06), oval(0.46, 0.235, 1.09)], 60, base=False)
    d.bolts("turret-0", *[np.array(p) for p in oval(0.465, 0.238, 1.085)], size=0.015, high=0.016, out=(0, 0, 1))
    folds = np.array([oval(w, h, pivot[2] + q) for w, h, q in ((0.43, 0.215, 0.40), (0.445, 0.225, 0.45), (0.39, 0.195, 0.48), (0.41, 0.205, 0.53), (0.35, 0.180, 0.56), (0.365, 0.190, 0.61), (0.29, 0.160, 0.64))])
    d.add("gun-0", flat([t for r, q in zip(folds, folds[1:]) for i in range(16) for t in ([r[i - 1], r[i], q[i]], [r[i - 1], q[i], q[i - 1]])]), colour=COVER)
    d.gun(pivot, 0, 75, 470, [(0.82, 0.088), (1.14, 0.084), (1.19, 0.070), (3.05, 0.052), (3.06, 0.080), (3.45, 0.080)], (-6, 18))
    rp.mantlet(d, pivot, (0.30, 0.84), 0.32, 0.175, 100)
    rp.muzzle(d, pivot, 3.45, 0.080, 2)
    rp.coaxial(d, pivot, 0.20, 0.03, 0.60, 0.92)
    # Both hatches stand on bosses of the casting.
    for x, r in ((-0.29, 0.35), (0.29, 0.27)):
        d.add("turret-0", move(lathe([(-0.16, 0), (-0.16, r + 0.05), (-0.03, r + 0.012), (0, r), (0, 0)], "y", 20), frame((x, top, z - 0.24))))
    mu.cupola(d, "turret-0", -0.29, top, z - 0.24, 0.265, 0.17, 8)
    mu.lid(d, "turret-0", 0.29, top, z - 0.24, 180, 0.22)
    # Heads of the rangefinder at both flanks, their windows ahead.
    for s in (-1, 1):
        at = frame((0, deck + 0.44, z + 0.26))
        d.add("turret-0", move(lathe([(x, r) for x, r in ((0.55, 0), (0.55, 0.135), (0.80, 0.130), (0.86, 0.105), (0.93, 0.100), (0.95, 0.080), (0.95, 0))][::1] if s > 0 else [(-x, r) for x, r in ((0.95, 0), (0.95, 0.080), (0.93, 0.100), (0.86, 0.105), (0.80, 0.130), (0.55, 0.135), (0.55, 0))], "x", 14), at))
        d.add("turret-0", box((s * 0.895 - 0.045, deck + 0.395, z + 0.33), (s * 0.895 + 0.045, deck + 0.485, z + 0.385)))
        d.model("turret-0", [(box((s * 0.895 - 0.030, deck + 0.412, z + 0.38), (s * 0.895 + 0.030, deck + 0.468, z + 0.389)), GLASS, "glass")], np.eye(4))
    rp.scope(d, 0.20, roof(0.20, 0.34)[1], z + 0.34, 1.1)
    d.add("turret-0", pipe([roof(0.05, 0.22) + [0, 0, 0], roof(0.05, 0.30) + [0, 0.15, 0], roof(0.35, 0.30) + [0, 0.17, 0], roof(0.35, 0.22)], 0.011, 5))  # A guard over the sight.
    d.model("turret-0", parts.ventilator(), d.seat("turret-0", (0, 5, z - 0.76), (0, -1, 0)), 1.0)
    # Where the roof is welded in, and the seam the mould left round the flanks.
    ring = [(0.40 * np.cos(t), 0.08 + 0.52 * np.sin(t)) for t in np.linspace(0.12, np.pi - 0.12, 12)]
    d.add("turret-0", pipe([roof(x, q) for x, q in ring], 0.009, 4))
    for s in (-1, 1):
        d.add("turret-0", pipe([flank(s, 0.20 if q > -0.5 else 0.20 + (-0.5 - q) * 0.13, q)[:3, 3] for q in np.linspace(0.78, -1.48, 14)], 0.009, 4))
        # Rails for riders, eyes to lift it by.
        for q0, q1 in ((0.04, -0.40), (-0.72, -1.22)):
            d.add("turret-0", pipe([flank(s, 0.50, q)[:3, 3] + [s * k, 0, 0] for q, k in ((q0, 0), (q0, 0.065), (q1, 0.065), (q1, 0))], 0.013, 5))
        for q, y in ((0.62, 0.40), (-1.30, 0.47)):
            at = flank(s, y, q)
            d.add("turret-0", move(pipe([(-0.05, -0.02, 0), (-0.04, 0.06, 0), (0.04, 0.06, 0), (0.05, -0.02, 0)], 0.016, 6), at))
    # Links on the right, on the left a flap that empty cases go out of.
    for q in (-0.66, -0.83, -1.00, -1.17):
        at = flank(1, 0.33, q)
        d.add("turret-0", move(box((-0.075, 0, -0.12), (0.075, 0.045, 0.12), 0.94), at), move(box((-0.02, 0.04, -0.04), (0.02, 0.09, 0.04), 0.5), at), colour=rp.LINK, material="metal")
    at = flank(-1, 0.34, -0.84)
    d.add("turret-0", move(lathe([(0, 0), (0, 0.135), (0.03, 0.13), (0.03, 0.10), (0.045, 0.09), (0.045, 0)], "y", 16), at), move(box((-0.16, 0, -0.05), (-0.11, 0.05, 0.05)), at), move(rod((-0.15, 0.045, -0.08), (-0.15, 0.045, 0.08), 0.017, 6), at), move(mu.grip(0.09, 0.04, 0.009), at @ frame((0, 0.043, 0))))
    # A basket round the tail: a rolled sheet, a crate, two cans.
    y, back = deck + 0.22, z - 1.52
    rail = lambda q: [(-0.56, y + q, back + 0.10), (-0.60, y + q, back - 0.30), (-0.50, y + q, back - 0.42), (0.50, y + q, back - 0.42), (0.60, y + q, back - 0.30), (0.56, y + q, back + 0.10)]  # noqa: E731
    d.add("turret-0", *[pipe(rail(q), 0.013, 5) for q in (0.0, 0.13, 0.26)], *[rod((x, y, w), (x, y + 0.26, w), 0.011, 4) for x, w in ((-0.60, back - 0.30), (-0.50, back - 0.42), (-0.17, back - 0.42), (0.17, back - 0.42), (0.50, back - 0.42), (0.60, back - 0.30))], *[rod((x, y, back + 0.05), (x, y, back - 0.42), 0.011, 4) for x in (-0.38, -0.19, 0.0, 0.19, 0.38)])
    at = frame((-0.12, y + 0.11, back - 0.27))
    d.add("turret-0", move(lathe([(-0.40, 0), (-0.40, 0.075), (-0.38, 0.10), (0.38, 0.10), (0.40, 0.075), (0.40, 0)], "x", 12), at), colour=CANVAS)
    d.add("turret-0", *[move(lathe([(k - 0.014, 0), (k - 0.014, 0.106), (k + 0.014, 0.106), (k + 0.014, 0)], "x", 12), at) for k in (-0.24, 0.24)], colour=DARK, material="metal")
    d.add("turret-0", box((0.32, y + 0.012, back - 0.38), (0.41, y + 0.34, back - 0.14), 0.95), box((0.43, y + 0.012, back - 0.36), (0.52, y + 0.34, back - 0.12), 0.95), box((-0.48, y + 0.012, back - 0.15), (0.10, y + 0.20, back + 0.02), 0.97))
    # A machine gun on the cupola's rim.
    gun = np.array([-0.29, top + 0.42, z + 0.14])
    d.small(gun, 0, (0, 0.01, 0.80), (-8, 55), (-180, 180), 60)
    d.add("gun-2", *[move(q, frame(gun)) for q in (box((-0.04, -0.05, -0.34), (0.04, 0.05, 0.08)), rod((0, 0.01, 0.06), (0, 0.01, 0.44), 0.026, 8), rod((0, 0.01, 0.42), (0, 0.01, 0.80), 0.014, 6), box((0.04, -0.05, -0.15), (0.16, 0.08, 0.03)))], colour=DARK, material="metal")
    d.add("turret-0", pipe([(-0.29, top + 0.12, z + 0.05), (-0.29, top + 0.24, z + 0.14), (-0.29, top + 0.38, z + 0.14)], 0.022, 6))
    d.model("turret-0", parts.antenna(), frame(roof(0.36, -1.12) - [0, 0.02, 0]), 1.0)
    rp.roundel(d, deck + 0.35, z - 0.26, 0.20)

    h.run(d, 0.41, 0.060, (1.74, 0.98, 0.22, -0.54, -1.30, -2.06), 0.360, (0.67, 2.36, 0.25), (0.68, -2.76, 0.285))
    d.inside("engine", (-0.52, 0.52, -2.55), (0.52, 1.35, -1.50), cylinders=12, cylinderDisplacement=2.3)
    d.inside("ammo", (0.42, 0.52, 0.2), (0.81, 1.05, 1.3))
    d.inside("ammo", (-0.34, 1.74, -1.28), (0.34, 2.05, -0.80), "turret-0")
    d.inside("fuel", (-0.81, 0.52, -1.25), (-0.47, 1.2, -0.4))
    d.optic("turret-0", frame((-0.28, 2.26, 0.08)))
    return d
