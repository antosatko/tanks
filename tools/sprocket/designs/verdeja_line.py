"""Captain Verdeja's tanks, Spain 1938 to 1945: low hulls with a round nose, eight small wheels a side on two
levers of four under stacks of leaves, four rollers, and a turret like a cut cone.

After the drawings and photographs in Tanks Encyclopedia, "Verdeja No. 1", "Verdeja No. 2" and "Cañón
Autopropulsado de 75/40mm Verdeja"."""
import numpy as np

import mu_line as mu
import parts
from byhand import SHAPED, dished, few, frame, mesh, on, spoked, toothed, turn
from parts import DARK, GLASS, RUST
from shapes import box, drum, flat, lathe, move, panel, pipe, rod

FORD = {"cylinders": 8, "cylinderDisplacement": 0.4525, "tech": 0.0, "targetMaxRPM": 3020}  # Model 48, 85 hp.
TUB, WIDE, THICK = 0.76, 0.29, 0.055
LOW, FLOOR, GUARD, DECK, STERN = 0.36, 0.62, 1.03, 1.17, -1.67  # Of the first hull, which the gun carriage took over.
NOSE = [(1.45, LOW), (1.90, 0.46), (2.07, 0.61), (2.10, 0.78), (2.00, 0.92), (1.82, 1.00), (1.33, 1.03), (0.98, DECK)]


def prism(d, line, half, thick, node="hull"):
    """A body of one outline (z, y) between two upright walls. All of it must be in sight of its first point."""
    n = len(line)
    points = [(x, y, z) for x in (-half, half) for z, y in line]
    d.solid(node, points, [*[[k, (k + 1) % n, (k + 1) % n + n, k + n] for k in range(n)], [0, *range(n - 1, 0, -1)], list(range(n, 2 * n))], thick)


def gear(d, tub, drive, idle, road, r, pivots, high, rollers):
    """`drive` and `idle` are (height, place, radius), `road` the places of the wheels, `pivots` those of the
    levers at the height `high`, `rollers` (height, places)."""
    SHAPED.update({"vj-road": few(dished(True, 0, 0.30, ((0.80, 0.9), (0.66, 0.5), (0.42, 0.5))), 16), "vj-drive": few(toothed(0), 20), "vj-idle": few(spoked(6, False, 0.10), 20), "vj-roll": few(dished(True, 0), 10)})
    inner, y = tub + 0.015, r + THICK
    d.running(tub, inner, WIDE, THICK, 0.095, [("vj-drive", *drive, [(0.04, 0.20)]), ("vj-idle", *idle, [(0.05, 0.19)]), *[("vj-road", y, z, r, [(0.05, 0.13)]) for z in road],
              *[("vj-roll", rollers[0], z, 0.075, [(0.07, 0.13)], True) for z in rollers[1]]], slack=0.02)
    for s in (-1, 1):
        x = lambda a: s * (inner + a)  # noqa: E731, B023
        b = lambda x0, x1, y0, y1, z0, z1, k=1.0: box((min(x(x0), x(x1)), y0, z0), (max(x(x0), x(x1)), y1, z1), k)  # noqa: E731, B023
        for i, m in enumerate(pivots):
            mine = sorted(road)[4 * i:4 * i + 4]
            # The fixed axle with its cap, and the saddle that holds the leaves.
            d.add("hull", rod((s * tub, high, m), (x(0.285), high, m), 0.050, 10), move(drum(0.066, 0, 0.03, "x", 10), frame((x(0.265) if s > 0 else x(0.295), high, m))), b(0.185, 0.272, high - 0.13, high + 0.01, m - 0.062, m + 0.062))
            d.bolts("hull", *[(x(0.272), high - 0.10, m + q) for q in (-0.04, 0.04)], size=0.012, high=0.010, out=(s, 0, 0))
            for pair in (mine[:2], mine[2:]):
                c, way = sum(pair) / 2, np.sign(sum(pair) / 2 - m)
                for k in range(5):  # Leaves, the lowest the longest.
                    end = m + (c - m) * (1.0 - 0.13 * k)
                    lift = 0.021 * k
                    a, e, f = (m, high - 0.105 + lift), ((m + end) / 2, high - 0.118 + lift), (end, high - 0.145 + lift)
                    for (z0, h0), (z1, h1) in ((a, e), (e, f)):
                        line = [(x(0.195), h0, z0), (x(0.195), h1, z1), (x(0.255), h1, z1), (x(0.255), h0, z0)]
                        d.add("hull", panel(line if way * s < 0 else line[::-1], 0.017), colour=(0.36, 0.34, 0.30), material="metal")
                # The short lever between two wheels, hung from the leaves' end.
                d.add("hull", b(0.198, 0.240, y - 0.036, y + 0.036, pair[0] + 0.02, pair[1] - 0.02), b(0.192, 0.262, y - 0.03, high - 0.125, c - 0.045, c + 0.045, 0.85),
                      *[move(drum(0.056, 0, 0.060, "x", 9), frame((x(0.190) if s > 0 else x(0.250), y, q))) for q in pair], *[move(drum(0.024, 0, 0.018, "x", 6), frame((x(0.250) if s > 0 else x(0.268), y, q))) for q in pair])
        for z in rollers[1]:  # Each roller on a bracket from below.
            h = rollers[0]
            d.add("hull", b(-0.015, 0.05, h - 0.13, h + 0.03, z - 0.05, z + 0.05), b(0.0, 0.215, h - 0.125, h - 0.098, z - 0.045, z + 0.045), b(0.203, 0.220, h - 0.125, h + 0.03, z - 0.032, z + 0.032))
        # The idler's fork, by which the belt is drawn tight.
        way = np.sign(idle[1])
        q0, q1 = sorted((idle[1] - way * 0.02, idle[1] - way * (idle[2] + 0.16)))
        d.add("hull", box((min(s * (tub - 0.01), x(0.035)), idle[0] - 0.035, q0), (max(s * (tub - 0.01), x(0.035)), idle[0] + 0.035, q1)))


def guards(d, tub, line):
    """Mudguards along a line of (place, height), with a lip along the edge."""
    for s in (-1, 1):
        a, b = mu.span(s, tub, tub + WIDE + 0.035)
        edge = s * (tub + WIDE + 0.035)
        for (z, p), (w, q) in zip(line, line[1:]):
            d.add("hull", panel([(a, p, z), (a, q, w), (b, q, w), (b, p, z)], 0.010), panel([(edge, p - 0.035, z), (edge, p, z), (edge, q, w), (edge, q - 0.035, w)][::-s], 0.008))


def tail_line(y, z, r, front, top, low=-35, steps=6):
    """The line of a guard from behind the wheel at (z, y), round it and ahead to `front`."""
    arc = [(z - r * np.cos(a), y + (top - y) * np.sin(a)) for a in np.radians(np.linspace(low, 90, steps + 1))]
    return [*arc, (front, top)]


def nose(d, line, tub, rows):
    """The bolted plate over the gears, and eyes to tow by."""
    for z in rows:
        at, n = d.hit("hull", (0, 5, z), (0, -1, 0))
        d.bolts("hull", *[(x, at[1], at[2]) for x in np.linspace(-tub + 0.05, tub - 0.05, 9)], size=0.017, high=0.011, out=n)
    for s in (-1, 1):
        at, _ = d.hit("hull", (s * tub * 0.62, line, 6), (0, 0, -1))
        d.model("hull", parts.tow_loop(0.09), frame(at - [0, 0, 0.012]), 0.9)


def cone(d, middle, low, high, foot, top, cut, thick, count=20):
    """The turret: a cut cone with a flat front. `foot` and `top` are (radius, place of the middle), `cut` how
    far ahead the front stands below and above."""
    a = (np.arange(count) + 0.5) / count * 2 * np.pi
    ring = lambda y, r, z, c: [(r * np.sin(q), y, min(z + r * np.cos(q), c)) for q in a]  # noqa: E731
    d.loft("turret-0", [ring(low, *foot, cut[0]), ring(high, *top, cut[1])], thick, smooth=24)
    d.add("turret-0", move(lathe([(-0.03, 0), (-0.03, foot[0] + 0.012), (0.022, foot[0] + 0.012), (0.022, 0)], "y", 32), frame((0, low, middle))))
    d.turret((0, low, middle), foot[0] * 1.8)


def ports(d, y, middle, angles):
    """Flaps in the turret's wall, each with a slit, angles from straight ahead."""
    for a in angles:
        way = np.array([np.sin(np.radians(a)), 0, np.cos(np.radians(a))])
        at = d.seat("turret-0", way * 3 + [0, y, middle], -way, (0, 1, 0))
        d.add("turret-0", move(box((-0.105, 0, -0.060), (0.105, 0.022, 0.060), 0.93), at), *[move(box((q - 0.022, 0, 0.050), (q + 0.022, 0.032, 0.080)), at) for q in (-0.07, 0.07)])
        d.model("turret-0", [(move(box((-0.065, 0.020, -0.010), (0.065, 0.026, 0.010)), at), GLASS, "glass")], np.eye(4))


def half_lid(d, node, x, y, z, r, face=180.0, high=0.022):
    """A hatch like half a disc, hinged along its straight edge."""
    at, a = frame((x, y, z), turn(y=face)), np.linspace(0, np.pi, 11)
    rings = [[(k * r * np.cos(q), h, k * r * np.sin(q)) for q in a] for h, k in ((-0.004, 1.0), (high, 0.975))]
    points = np.array(rings, float).reshape(-1, 3) @ at[:3, :3].T + at[:3, 3]
    n = len(a)
    faces = [*[[k, k + n, (k + 1) % n + n, (k + 1) % n] for k in range(n)], list(range(n, 2 * n))[::-1]]
    tris = np.array([[points[f[0]], points[f[i]], points[f[i + 1]]] for f in faces for i in range(1, len(f) - 1)])
    d.add(node, flat(tris), *[move(q, at) for q in (*[rod((e - 0.05, 0.012, -0.008), (e + 0.05, 0.012, -0.008), 0.015, 6) for e in (-r * 0.6, r * 0.6)], move(mu.grip(0.07, 0.04, 0.008), frame((0, high - 0.004, r * 0.62))))])


def mantlet(d, pivot, wide, r, thick):
    """A shield that rolls about the gun's pin, round before and flat at its ends, with collars for three barrels."""
    arc = [(r * np.cos(a), r * np.sin(a)) for a in np.radians(np.linspace(-72, 72, 8))]
    rings = [[(x, pivot[1] + y * k, pivot[2] + z * k) for z, y in [*arc, (-0.02, r * 0.95), (-0.02, -r * 0.95)]] for x, k in ((-wide, 0.80), (-wide + 0.05, 1.0), (wide - 0.05, 1.0), (wide, 0.80))]
    d.loft("gun-0", rings, thick, base=False, smooth=24)
    # The turret's cheeks reach out to it.
    d.block("turret-0", (-wide + 0.03, pivot[1] - r * 0.86, pivot[2] - 0.22), (wide - 0.03, pivot[1] + r * 0.86, pivot[2] + 0.02), thick, base=True)
    d.add("gun-0", move(lathe([(r - 0.03, 0), (r - 0.03, 0.082), (r + 0.06, 0.072), (r + 0.06, 0)], "z", 14), frame(pivot)))


def twins(d, pivot, x, r, reach):
    """A Dreyse MG 13 on each side of the gun, in jackets with holes."""
    for s in (-1, 1):
        n, at = len(d.guns), frame(pivot + [s * x, 0, 0])
        d.small(pivot, 0, (s * x, 0, reach), d.guns[0].pitch, charge=35)
        d.add("gun-0", move(lathe([(r - 0.05, 0), (r - 0.05, 0.044), (r + 0.025, 0.038), (r + 0.025, 0)], "z", 10), at))
        d.add(f"gun-{n}", move(rod((0, 0, 0), (0, 0, reach - 0.05), 0.019, 8), at), move(rod((0, 0, 0), (0, 0, reach), 0.010, 6), at), move(rod((0, 0, reach - 0.055), (0, 0, reach - 0.015), 0.016, 7), at), move(box((-0.004, 0.018, reach - 0.10), (0.004, 0.042, reach - 0.08)), at), colour=DARK, material="metal")


def forty_five(d, pivot, end, pitch, r):
    """The 45/44 Mark I of Plasencia, after the Soviet gun: its barrel, its thick sleeve and the recoil gear below."""
    d.gun(pivot, 0, 45, 240, [(end - 1.98, 0.050), (r + 0.34, 0.050), (r + 0.36, 0.040), (r + 0.62, 0.038), (r + 0.64, 0.031), (end - 0.06, 0.027), (end - 0.05, 0.033), (end, 0.033)], pitch)
    d.add("gun-0", move(lathe([(0.0, 0), (0.0, 0.030), (r + 0.25, 0.030), (r + 0.28, 0.018), (r + 0.28, 0)], "z", 10), frame(pivot - [0, 0.070, 0])))


def duct(d, z0, z1, deck, tub):
    """The box for cooling air that lies across the hull, an arch at each end."""
    d.block("hull", (-tub + 0.02, deck - 0.01, z0 + 0.02), (tub - 0.02, deck + 0.045, z1 - 0.02), 5, taper=(0, 0, 0.02, 0.02))
    for s in (-1, 1):
        a, b = tub - 0.01, tub + WIDE + 0.01
        arch = [(a, GUARD), (b, GUARD), (b, GUARD + 0.07), (b - 0.05, GUARD + 0.155), (b - 0.13, GUARD + 0.19), (a, GUARD + 0.19)]
        d.loft("hull", [[(s * x, y, z) for x, y in arch] for z in (z0, z1)], 5, base=False)
        for z in (z0 - 0.003, z1 + 0.003):
            d.dark("hull", *[box((min(s * (a + 0.03), s * (b - 0.05)), h, z - 0.003), (max(s * (a + 0.03), s * (b - 0.05)), h + 0.016, z + 0.003)) for h in np.arange(GUARD + 0.03, GUARD + 0.13, 0.034)])


def silencer(d, z0, z1):
    """On the left guard, its pipe out of the engine's cover."""
    x, y, r = -(TUB + 0.16), GUARD + 0.085, 0.065
    d.add("hull", move(lathe([(z0, 0), (z0, r * 0.85), (z0 + 0.03, r), (z1 - 0.03, r), (z1, r * 0.85), (z1, 0)], "z", 14), frame((x, y, 0))), pipe([(x, y, z1 - 0.01), (x + 0.01, y, z1 + 0.07), (x + 0.09, y + 0.01, z1 + 0.13), (x + 0.18, y - 0.01, z1 + 0.14)], 0.024, 7), pipe([(x, y, z0 + 0.01), (x, y - 0.01, z0 - 0.12), (x - 0.04, y - 0.015, z0 - 0.20)], 0.022, 7), colour=RUST, material="metal")
    d.add("hull", *[box((x - r - 0.008, GUARD, z - 0.014), (x + r + 0.008, y + r + 0.006, z + 0.014)) for z in (z0 + 0.10, z1 - 0.10)])


def crew_front(d, deck=DECK):
    """The first hull's forward deck: the driver's hatch and periscope on the right, the engine's cover on the left."""
    for x0, x1 in ((0.08, 0.66), (-0.68, -0.06)):
        d.add("hull", box((x0, deck - 0.01, 0.34), (x1, deck + 0.016, 0.94), 0.985))
    d.bolts("hull", *[(x, deck + 0.015, z) for x in np.linspace(-0.64, -0.10, 5) for z in (0.37, 0.91)], *[(x, deck + 0.015, z) for x in (-0.64, -0.10) for z in (0.55, 0.73)], size=0.014, high=0.010)
    d.model("hull", parts.slats(0.22, 0.16, -0.16, 0.030, 8), frame((-0.37, deck + 0.014, 0.62)))
    d.add("hull", move(mu.grip(0.08, 0.04, 0.008), frame((0.37, deck + 0.014, 0.50))), *[rod((x - 0.05, deck + 0.016, 0.945), (x + 0.05, deck + 0.016, 0.945), 0.015, 6) for x in (0.20, 0.54)])
    at = frame((0.37, deck + 0.014, 0.76))
    d.add("hull", move(box((-0.075, 0, -0.05), (0.075, 0.085, 0.05), 0.9), at))
    d.model("hull", [(move(box((-0.055, 0.030, 0.045), (0.055, 0.065, 0.052)), at), GLASS, "glass")], np.eye(4))
    d.optic("hull", frame((0.37, deck + 0.05, 0.76)))
    plate = d.seat("hull", (0.37, 1.105, 6), (0, 0, -1), (0, 1, 0))  # The driver's flap in the slope.
    d.add("hull", move(box((-0.16, 0, -0.055), (0.16, 0.022, 0.055), 0.95), plate))
    d.model("hull", [(move(box((-0.09, 0.020, -0.010), (0.09, 0.026, 0.010)), plate), GLASS, "glass")], np.eye(4))
    for s in (-1, 1):
        d.model("hull", parts.headlight(0.062, 0.095), frame((s * (TUB - 0.10), 1.025, 1.40)))


def first_gear(d):
    gear(d, TUB, (0.63, 1.94, 0.285), (0.65, -1.92, 0.255), (-1.49, -1.07, -0.65, -0.23, 0.20, 0.62, 1.04, 1.46), 0.172, (-0.86, 0.83), 0.44, (0.845, (-1.17, -0.39, 0.39, 1.17)))
