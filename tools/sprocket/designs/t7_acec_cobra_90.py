"""ACEC Cobra 90: the Belgian light tank of the eighties with an electric drive, after the photographs in
Tanks Encyclopedia, "ACEC Cobra Tank". A round bow between the tracks under a ledge that runs all about the hull,
a hood with three windows for the driver, and the AK90E turret: a narrow nose, two great flat cheeks that
reach out and down to a low corner, a tail that hangs free.

Length 4.77 m, 6.89 m with the gun, width 2.75 m, hull 1.38 m and turret 2.0 m high, 9.5 t, 190 hp: from the same
page. It gives no plates in mm, only that the front stops rifle AP and the sides ball: the thicknesses here are our
estimate from that."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
import tvp_line as tvp
from byhand import SHAPED, Design, dished, few, frame, mesh, on, plates, toothed, turn
from parts import DARK, GLASS, STEEL
from shapes import box, drum, lathe, move, pipe, rod

ROAD = (1.45, 0.735, 0.02, -0.695, -1.41)
DECK, Z = 1.38, 0.10  # The roof of the hull, and where the turret's ring is.
AMBER, BRIGHT = (0.62, 0.25, 0.03), (0.60, 0.59, 0.55)


def window(d, at, wide, high):
    """A block of glass in a frame, in a plate whose Y leads out and whose Z leads up."""
    d.add("hull", *[move(q, at) for q in (box((-wide - 0.025, -0.01, high), (wide + 0.025, 0.022, high + 0.022)), box((-wide - 0.025, -0.01, -high - 0.022), (wide + 0.025, 0.022, -high)),
                                         box((-wide - 0.025, -0.01, -high), (-wide, 0.022, high)), box((wide, -0.01, -high), (wide + 0.025, 0.022, high)))])
    d.model("hull", [(box((-wide, -0.005, -high), (wide, 0.008, high)), GLASS, "glass")], at)


def hull(d):
    skin = plates(20, 13, 10, 8, 8)
    # The tub: its bow is a drum that lies across, and runs on into the belly.
    bow = [(2.055 + 0.275 * np.cos(a), 0.705 + 0.275 * np.sin(a)) for a in np.radians(np.linspace(90, -62, 15))]
    d.loft("hull", [[(x, y, z) for z, y in [*bow, (1.62, 0.40), (-1.95, 0.40), (-2.32, 0.68), (-2.345, 0.98)]] for x in (-0.93, 0.93)], skin, smooth=32)
    # The ledge, and on it the upper hull, whose sides lean in.
    ring = lambda y, x, front, rear: [(x, y, rear), (x, y, front), (-x, y, front), (-x, y, rear)]  # noqa: E731
    d.loft("hull", [ring(0.975, 1.375, 2.20, -2.385), ring(1.045, 1.375, 2.20, -2.385), ring(1.05, 1.325, 2.13, -2.345), ring(DECK, 0.99, 1.10, -2.17)], skin)

    # Bands round the drum's ends with a lug on each, and the shackles they carry.
    for s in (-1, 1):
        at = frame((s * 0.80, 0.705, 2.055))
        d.add("hull", move(lathe([(-0.022, 0.20), (-0.022, 0.288), (0.022, 0.288), (0.022, 0.20)], "x", 26), at))
        d.add("hull", box((s * 0.74 - 0.03, 0.86, 2.20), (s * 0.74 + 0.03, 0.985, 2.33), 0.8), move(drum(0.030, -0.045, 0.045, "x", 8), frame((s * 0.74, 0.93, 2.30))))
        d.model("hull", parts.tow_loop(0.08), frame((s * 0.55, 0.70, -2.335), turn(y=180)), 0.85)

    # The driver's hood in the middle: a window ahead, one on either slanting cheek.
    low = [(0.25, 1.06, 1.90), (0.56, 1.06, 1.46), (0.60, 1.06, 0.96)]
    high = [(0.215, 1.325, 1.79), (0.46, 1.365, 1.38), (0.50, 1.400, 0.96)]
    both = lambda half: half + [(-x, y, z) for x, y, z in half[::-1]]  # noqa: E731
    d.loft("hull", [both(low), both(high)], plates(20, 15, 10, 10))
    window(d, d.seat("hull", (0, 1.240, 5), (0, 0, -1), (0, 1, 0)), 0.165, 0.048)
    for s in (-1, 1):
        mid, out = np.array([s * 0.385, 1.265, 1.62]), np.array([s * 0.82, 0, 0.57])
        window(d, d.seat("hull", mid + out * 2, -out, (0, 1, 0)), 0.120, 0.040)
        d.add("hull", rod((s * 0.30 - 0.06, 1.395, 1.08), (s * 0.30 + 0.06, 1.395, 1.08), 0.020, 7))
    d.add("hull", move(mu.grip(0.08, 0.035, 0.008), d.seat("hull", (0, 5, 1.55), (0, -1, 0))))
    d.optic("hull", frame((0, 1.20, 1.62)))

    # On the glacis: two lamps a side in an open box, an amber light behind, a bar across with its latch.
    top = lambda x, z: d.hit("hull", (x, 5, z), (0, -1, 0))[0][1]  # noqa: E731
    for s in (-1, 1):
        x, z = s * 0.95, 1.80
        y = top(x, z + 0.06) - 0.01
        d.add("hull", box((x - 0.185, y, z - 0.10), (x + 0.185, y + 0.03, z + 0.10)), *[box((x + e - 0.008, y, z - 0.10), (x + e + 0.008, y + 0.19, z + 0.08)) for e in (-0.18, 0.18)], box((x - 0.185, y + 0.18, z - 0.10), (x + 0.185, y + 0.194, z + 0.06)))
        d.dark("hull", box((x - 0.172, y + 0.03, z - 0.10), (x + 0.172, y + 0.18, z - 0.085)))
        for e, r, colour in ((s * 0.085, 0.066, parts.LAMP), (-s * 0.080, 0.054, (0.10, 0.10, 0.10))):
            at = frame((x + e, y + 0.105, z))
            d.add("hull", move(lathe([(-0.09, 0), (-0.08, r * 0.6), (-0.01, r), (0.055, r), (0.055, r * 0.84), (0.045, r * 0.84), (0.045, 0)], "z", 14), at))
            d.model("hull", [(drum(r * 0.84, 0.045, 0.050, "z", 14), colour, "glass")], at)
        at = frame((s * 0.86, top(s * 0.86, 1.50), 1.50))
        d.add("hull", move(drum(0.042, -0.01, 0.035, "y", 10), at))
        d.add("hull", move(lathe([(0.035, 0), (0.035, 0.034), (0.080, 0.030), (0.092, 0)], "y", 10), at), colour=AMBER)
        d.add("hull", box((s * 0.70 - 0.03, top(0.7, 2.05) - 0.01, 2.02), (s * 0.70 + 0.03, top(0.7, 2.05) + 0.035, 2.08)))
    d.add("hull", rod((-0.70, top(0.7, 2.05) + 0.022, 2.05), (0.70, top(0.7, 2.05) + 0.022, 2.05), 0.014, 7), box((-0.40, top(0.4, 2.0) - 0.01, 1.96), (-0.24, top(0.4, 2.0) + 0.075, 2.06), 0.9))

    # The engine's deck: a low box with louvres, the bright bend of the exhaust beside it, a can at the corner.
    d.block("hull", (-0.70, DECK - 0.01, -2.08), (0.70, DECK + 0.085, -1.20), 8, base=True, taper=(0.03, 0.03, 0.05, 0.05))
    for x in (-0.34, 0.34):
        d.model("hull", parts.slats(0.28, 0.33, -0.33, 0.028, 10), frame((x, DECK + 0.082, -1.64)))
    d.add("hull", pipe([(-0.84, DECK - 0.03, -1.86), (-0.84, DECK + 0.09, -1.87), (-0.86, DECK + 0.145, -1.91), (-0.90, DECK + 0.165, -1.98), (-0.94, DECK + 0.165, -2.06)], 0.050, 10), colour=BRIGHT, material="metal")
    d.dark("hull", move(drum(0.042, 0, 0.004, "y", 10), on((-0.9415, DECK + 0.165, -2.063), (-0.45, 0, -0.9), (0, 1, 0))))
    for s in (-1, 1):
        d.add("hull", rod((s * 1.06, 1.24, -2.02), (s * 1.06, 1.24, -2.34), 0.050, 10), box((s * 1.06 - 0.03, 1.10, -2.24), (s * 1.06 + 0.03, 1.22, -2.10)))
        d.model("hull", parts.tail_light(), frame((s * 1.22, 1.012, -2.385), turn(y=180)), 0.75)
    d.add("hull", box((-0.55, 0.60, -2.375), (0.55, 0.96, -2.325)))
    d.bolts("hull", *[(x, y, -2.375) for x in np.linspace(-0.48, 0.48, 6) for y in (0.64, 0.92)], size=0.014, out=(0, 0, -1))
    d.model("hull", parts.filler(0.075), frame((0.84, DECK, -1.50)))


def turret(d):
    """Right half: nose above and below, the corners of the roof, the tail, the low corners of the cheek."""
    half = {"n": (0.150, 0.46, 1.40), "m": (0.255, 0.28, 1.40), "r": (0.40, 0.60, 0.60), "t": (0.66, 0.60, -0.36), "k": (0.60, 0.60, -1.25),
            "q": (0.58, 0.17, -1.25), "b": (0.79, 0.17, -0.14), "l": (0.95, 0.05, 0.10), "f": (0.590, 0.05, 0.95)}
    names = list(half)
    points = [(x, DECK + y, Z + z) for x, y, z in half.values()] + [(-x, DECK + y, Z + z) for x, y, z in half.values()]
    of = lambda word, side=0: [names.index(c) + side * len(names) for c in word]  # noqa: E731
    faces = []
    for word in ("nrl", "nlf", "nfm", "rtl", "tbl", "tkqb"):  # The cheek, the three-cornered plate behind it, the tail.
        faces += [of(word), of(word, 1)[::-1]]
    for a, b in ("nm", "mf", "fl", "lb", "bq", "qk", "rn"):  # What goes across from side to side.
        faces.append([*of(a + b), *of(b + a, 1)])
    faces.append([*of("ktr"), *of("rtk", 1)])
    d.solid("turret-0", points, faces, plates(22, 13, 10, 8))
    # The neck: armour from the ring up into the floor of the tail, so that nothing is open behind.
    d.solid("turret-0", *mesh(move(lathe([(-0.02, 0), (-0.02, 0.80), (0.03, 0.80), (0.19, 0.745), (0.19, 0)], "y", 30), frame((0, DECK, Z)))), 13, base=False, smooth=40)
    d.turret((0, DECK, Z), 1.60)
    place = lambda x, y, z: np.array([x, DECK + y, Z + z])  # noqa: E731
    top = DECK + 0.60

    # The gun: a round collar at the nose, a wrapped sleeve, a brake of two rings.
    pivot = place(0, 0.365, 1.22)
    far = 4.505 - pivot[2]  # So that it is 6.89 m from the tail to the mouth.
    d.solid("gun-0", *mesh(move(lathe([(0.0, 0), (0.0, 0.150), (0.20, 0.150), (0.29, 0.140), (0.34, 0.112), (0.34, 0)], "z", 20), frame(pivot))), 22, base=False, smooth=40)
    d.gun(pivot, 0, 90, 600, [(0.0, 0.10), (0.36, 0.098), (0.78, 0.084), (0.79, 0.066), (far - 0.56, 0.058), (far - 0.55, 0.071), (far - 0.33, 0.071), (far - 0.31, 0.100), (far - 0.20, 0.100), (far - 0.18, 0.074), (far - 0.13, 0.074), (far - 0.11, 0.108), (far - 0.01, 0.108), (far, 0.098)], (-10, 25))
    for t in (0.40, 0.50, 0.60, 0.70):  # Bands of the wrapping.
        r = 0.098 - (t - 0.36) * 0.033 + 0.004
        d.add("gun-0", move(lathe([(t, r - 0.01), (t, r), (t + 0.035, r), (t + 0.035, r - 0.01)], "z", 16), frame(pivot)))
    d.dark("gun-0", move(drum(0.062, far - 0.002, far + 0.003, "z", 16), frame(pivot)), *[move(box((-0.004, -0.040, far - 0.185), (0.004, 0.040, far - 0.125)), frame(pivot + [s * 0.073, 0, 0])) for s in (-1, 1)])
    d.small(pivot, 0, (-0.195, -0.02, 0.27), (-10, 25), charge=35)
    d.add("gun-1", move(rod((-0.195, -0.02, 0.10), (-0.195, -0.02, 0.27), 0.016, 7), frame(pivot)), colour=DARK, material="metal")

    # The great lamp left of the gun, on a pin in the cheek.
    lamp = frame(place(-0.52, 0.47, 0.92))
    d.add("turret-0", move(lathe([(-0.13, 0), (-0.12, 0.06), (-0.05, 0.125), (0.03, 0.145), (0.05, 0.145), (0.05, 0.128), (0.03, 0.128), (0.03, 0)], "z", 20), lamp), rod(place(-0.52, 0.47, 0.84), d.hit("turret-0", place(-0.52, 2, 0.70), (0, -1, 0))[0] - [0, 0.02, 0], 0.022, 7))
    d.model("turret-0", [(drum(0.128, 0.030, 0.038, "z", 20), (0.80, 0.80, 0.76), "glass")], lamp)
    for s in (-1, 1):  # A round plate let into either cheek.
        d.add("turret-0", move(drum(0.085, -0.01, 0.010, "y", 18), d.seat("turret-0", place(s * 3, 0.30, 0.68), (-s, 0, 0))))

    # Commander left, gunner right: a tall sight that widens upwards, and behind it a hatch in a ring of periscopes.
    for s in (-1, 1):
        x, z = s * 0.285, Z + 0.34 + (0.06 if s > 0 else 0.0)
        d.add("turret-0", move(box((-0.155, 0, -0.115), (0.155, 0.19, 0.115), 0.84), frame((x, top + 0.185, z), ((1, 0, 0), (0, -1, 0), (0, 0, -1)))), box((x - 0.165, top + 0.183, z - 0.125), (x + 0.165, top + 0.197, z + 0.135)))
        face = on((x, top + 0.105, z + 0.109), (0, -0.10, 1), (0, 1, 0))
        d.model("turret-0", [(box((-0.105, 0, -0.050), (0.105, 0.006, 0.050)), GLASS, "glass")], face)
        d.add("turret-0", *[move(q, face) for q in (box((-0.125, -0.005, 0.050), (0.125, 0.014, 0.066)), box((-0.125, -0.005, -0.066), (0.125, 0.014, -0.050)))])
        x, z = s * 0.315, Z - 0.10
        at = frame((x, top, z))
        d.add("turret-0", move(lathe([(-0.01, 0), (-0.01, 0.300), (0.022, 0.295), (0.040, 0.262), (0.040, 0)], "y", 26), at), move(lathe([(0.040, 0), (0.040, 0.235), (0.060, 0.230), (0.078, 0.14), (0.082, 0)], "y", 26, 60), at))
        for a in (20, 62, 104, 146, 188):  # Out to its own side, round to the rear.
            here = at @ frame((0, 0, 0), turn(y=a * s))
            d.add("turret-0", move(box((-0.072, 0.0, 0.225), (0.072, 0.070, 0.300), 0.92), here))
            d.model("turret-0", [(box((-0.055, 0.022, 0.296), (0.055, 0.056, 0.3015)), GLASS, "glass")], here)
        d.add("turret-0", move(mu.grip(0.07, 0.035, 0.008), at @ frame((0, 0.072, 0.06))), box((x - 0.07, top, z - 0.30), (x + 0.07, top + 0.070, z - 0.215)))
        # Four smoke throwers in a row along the tail, their caps ahead.
        for k in range(4):
            here = frame(place(s * 0.765, 0.375 + 0.018 * k, -0.34 - 0.125 * k), turn(y=s * 32, x=-16))
            d.add("turret-0", move(lathe([(-0.13, 0), (-0.13, 0.038), (0.02, 0.038), (0.02, 0.050), (0.085, 0.050), (0.085, 0.040), (0.070, 0)], "z", 11), here))
        x0, x1 = mu.span(s, 0.60, 0.79)
        d.add("turret-0", box((x0, DECK + 0.29, Z - 0.82), (x1, DECK + 0.315, Z - 0.30)))
        # An aerial on a bracket at each corner of the tail.
        foot = place(s * 0.675, 0.50, -1.12)
        d.add("turret-0", box(foot - [0.075, 0.06, 0.05], foot + [0.05, 0.0, 0.05]))
        d.model("turret-0", parts.antenna(), frame(foot), 1.20)
        tvp.sign(d, "belgium", place(s * 4, 0.28, -1.02), (-s, 0, 0), (0.18, 0.12))
    # A round lid in the roof of the tail.
    d.add("turret-0", move(lathe([(-0.01, 0), (-0.01, 0.235), (0.022, 0.235), (0.030, 0.20), (0.030, 0)], "y", 24), frame((0, top, Z - 0.90))))
    d.bolts("turret-0", *[(0.215 * np.cos(a), top + 0.022, Z - 0.90 + 0.215 * np.sin(a)) for a in np.arange(10) / 10 * 2 * np.pi], size=0.010, high=0.008)
    rp.lift(d, [(0.52, top - 0.01, Z - 0.62)], 0.045)

    # The basket: mesh, its floor bent up behind.
    side = [(-1.24, 0.60), (-1.24, 0.19), (-1.42, 0.19), (-1.60, 0.27), (-1.68, 0.42), (-1.70, 0.60)]
    bars = [pipe([place(s * 0.56, y, z) for z, y in side], 0.011, 5) for s in (-1, 1)] + [rod(place(-0.56, y, z), place(0.56, y, z), 0.011, 5) for z, y in side[1:]]
    d.add("turret-0", *bars, *[rod(place(s * 0.56, 0.60, -1.24), place(s * 0.56, 0.60, -1.70), 0.013, 5) for s in (-1, 1)])
    bend = lambda z: np.interp(-z, [1.24, 1.42, 1.60, 1.68, 1.70], [0.19, 0.19, 0.27, 0.42, 0.60])  # noqa: E731
    wires = [pipe([place(x, y, z) for z, y in side[1:]], 0.0035, 3) for x in np.linspace(-0.50, 0.50, 15)]
    wires += [rod(place(-0.56, y, z), place(0.56, y, z), 0.0035, 3) for z, y in ((-1.33, 0.19), (-1.51, 0.23), (-1.64, 0.345), (-1.69, 0.50))]
    wires += [rod(place(s * 0.56, bend(z), z), place(s * 0.56, 0.60, z), 0.0035, 3) for s in (-1, 1) for z in np.linspace(-1.64, -1.30, 6)]
    wires += [rod(place(s * 0.56, y, -1.24), place(s * 0.56, y, -1.67), 0.0035, 3) for s in (-1, 1) for y in (0.46, 0.53)] + [rod(place(s * 0.56, y, -1.24), place(s * 0.56, y, -1.60), 0.0035, 3) for s in (-1, 1) for y in (0.32, 0.39)]
    d.add("turret-0", *wires, colour=DARK, material="metal")


def build():
    SHAPED.update({"cb-road": few(dished(True, 0, 0.24, ((0.92, 0.88), (0.80, 0.80), (0.34, 0.74))), 22), "cb-idle": few(dished(True, 6, 0.26), 16),
                   "cb-drive": toothed(8, 0.085, 0.53), "cb-roll": few(dished(True, 0, 0.3), 10)})
    d = Design("t7-acec-cobra-90", "ACEC Cobra 90", 7, 9500, {"cylinders": 6, "cylinderDisplacement": 1.376, "tech": 0.0, "targetMaxRPM": 3000})
    hull(d)
    turret(d)
    for s in (-1, 1):
        tvp.sign(d, "no-9601135", (s * 4, 1.19, 1.02), (-s, 0, 0), (0.50, 0.085), "hull", 0.004)
        for w in ROAD:  # Trailing arms; springs and dampers on the first and the last.
            d.add("hull", rod((s * 0.955, 0.385, w), (s * 0.955, 0.53, w + 0.27), 0.040, 6), move(drum(0.065, 0, 0.05, "x", 9), frame((0.93 if s > 0 else -0.98, 0.53, w + 0.27))))
        for w, lean in ((ROAD[0], 0.14), (ROAD[-1], -0.14)):
            a, b = np.array([s * 0.965, 0.44, w]), np.array([s * 0.965, 0.90, w + lean])
            d.add("hull", *[move(drum(0.046, -0.010, 0.010, "y", 9), frame(a + (b - a) * t)) for t in np.linspace(0.2, 0.9, 9)], rod(a, b, 0.024, 6))
    d.running(0.93, 0.985, 0.35, 0.048, 0.11, [*[("cb-road", 0.383, w, 0.335, [(0.03, 0.11), (0.21, 0.11)]) for w in ROAD], ("cb-idle", 0.680, 2.065, 0.215, [(0.05, 0.25)]), ("cb-drive", 0.680, -2.06, 0.225, [(0.03, 0.29)]),
              *[("cb-roll", 0.835, w, 0.065, [(0.07, 0.18)], True) for w in (1.09, 0.38, -0.34, -1.05)]], slack=0.04)
    d.inside("engine", (-0.55, 0.50, -2.12), (0.55, 1.28, -1.25), cylinders=6, cylinderDisplacement=1.376)
    d.inside("ammo", (0.45, 0.50, 0.55), (0.88, 0.95, 1.30))
    d.inside("ammo", (-0.45, DECK + 0.22, Z - 1.20), (0.45, DECK + 0.52, Z - 0.75), "turret-0")
    d.inside("fuel", (-0.88, 0.50, -1.15), (-0.45, 0.95, -0.45))
    d.optic("turret-0", frame((0.285, DECK + 0.66, Z + 0.36)))
    return d
