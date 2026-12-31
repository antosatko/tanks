"""What the tanks of the Kosmaj's line share: riveted walls, bogies of two wheels on upright
springs, long mudguards that carry bins and drums, lamps under hoods, a gun in a rolling mantlet
over a trough for its recoil cylinder. Each function adds one such thing to a design."""

import numpy as np

import parts
from byhand import SHAPED, few, frame, holed, mesh, toothed, turn
from parts import DARK, GLASS, RUST, STEEL
from shapes import TAU, box, drum, join, lathe, move, panel, pipe, rod


def wheels(sides=20):
    """Shapes the wheels. `sides` caps the road wheels', for tanks that have many."""
    SHAPED.update({"mu-road": few(holed(6, 0.155, 0.60, hub=0.30, bolts=0 if sides < 16 else 6), sides), "mu-drive": toothed(6, 0.10, 0.56, squash=1.7),
                   "mu-idle": holed(6, 0.17, 0.60, rubber=False, hub=0.32, squash=1.25, bolts=6),
                   "mu-roll": lambda w, x, s, o: [(drum(w.radius, x, x + w.width, "x", 10), (0.10, 0.10, 0.10), "rubber"),
                                                 (lathe([(x + w.width, w.radius * 0.75), (x + w.width * 1.02, w.radius * 0.6), (x + w.width * 1.25, w.radius * 0.35), (x + w.width * 1.25, 0)], "x", 10), None, "paint")]})


def span(s, a, b):
    return min(s * a, s * b), max(s * a, s * b)


def grip(wide=0.18, high=0.05, thick=0.009):
    return pipe([(-wide, 0, 0), (-wide, high, 0), (wide, high, 0), (wide, 0, 0)], thick, 4)


def bogies(d, side, middle, k=1.0):
    """Bogies at `middle` along the hull's side at x = `side`, `k` times their common size."""
    for z_ in middle:
        for s in (-1, 1):
            x = lambda a: s * (side + (a - 1.06) * k)  # noqa: E731, B023
            b = lambda x0, x1, y0, y1, z0, z1: box((min(x(x0), x(x1)), y0 * k, z_ + z0 * k), (max(x(x0), x(x1)), y1 * k, z_ + z1 * k))  # noqa: E731, B023
            d.add("hull", b(1.055, 1.075, 0.34, 0.725, -0.275, 0.275), b(1.075, 1.13, 0.68, 0.73, -0.275, 0.275), *[b(1.075, 1.12, 0.36, 0.70, q - 0.025, q + 0.025) for q in (-0.25, 0.25)])
            d.bolts("hull", *[(x(1.13), 0.705 * k, z_ + q * k) for q in (-0.24, 0.24)], *[(x(1.12), y * k, z_ + q * k) for y in (0.62, 0.45) for q in (-0.25, 0.25)], out=(s, 0, 0))
            case = [(-0.15, 0.605), (0.15, 0.605), (0.15, 0.50), (0.085, 0.34), (0.085, 0.27), (-0.085, 0.27), (-0.085, 0.34), (-0.15, 0.50)]
            d.loft("hull", [[(x(a), y * k, z_ + q * k) for q, y in case] for a in (1.11, 1.43)], 15, base=False)
            d.add("hull", *[b(1.43, 1.455, 0.38, 0.60, q - 0.022, q + 0.022) for q in (-0.055, 0.0, 0.055)])
            for w in (-1, 1):
                arm = [(w * 0.04, 0.42), (w * 0.10, 0.42), (w * 0.31, 0.29), (w * 0.31, 0.235), (w * 0.25, 0.235), (w * 0.04, 0.33)]
                for a in (1.145, 1.435):
                    face = [(x(a), y * k, z_ + q * k) for q, y in arm]
                    n = np.cross(np.subtract(face[1], face[0]), np.subtract(face[2], face[0]))[0]
                    d.add("hull", panel(face if n * s > 0 else face[::-1], 0.022))


def gear(d, side, wide, middle, k, drive, idle, rollers, slack=0.05):
    """The wheels and belts on such bogies. `drive` and `idle` are (y, z, radius)."""
    d.running(side, side + 0.05, wide, 0.075 * k, 0.15, [("mu-drive", *drive, [(0.05, wide * 0.72)]), ("mu-idle", *idle, [(0.06, wide * 0.66)]),
              *[("mu-road", 0.17 * k + 0.077 * k, z + w * 0.276 * k, 0.170 * k, [(wide * 0.25, wide * 0.5)]) for z in middle for w in (-1, 1)],
              *[("mu-roll", y, z, 0.095 * k, [(wide * 0.3, wide * 0.4)], True) for y, z in rollers]], slack=slack)


def guards(d, x0, x1, y, rear, front, deep=0.16):
    """Straight mudguards with a deep edge, curved down at both ends."""
    line = [(rear - 0.32, y - 0.20), (rear - 0.18, y - 0.065), (rear, y), (front, y), (front + 0.18, y - 0.065), (front + 0.32, y - 0.20)]
    for s in (-1, 1):
        a, b = span(s, x0, x1)
        d.add("hull", *[panel([(a, p, z), (a, q, w), (b, q, w), (b, p, z)], 0.010) for (z, p), (w, q) in zip(line, line[1:])])
        for (z, p), (w, q) in zip(line, line[1:]):
            d.add("hull", panel([(s * x1, p - deep, z), (s * x1, p, z), (s * x1, q, w), (s * x1, q - deep, w)][::-s], 0.012))


def bins(d, x0, x1, y, places, long=0.35, high=0.222):
    for s in (-1, 1):
        a, b = span(s, x0, x1)
        for z in places:
            d.block("hull", (a, y, z - long), (b, y + high, z + long), 3)
            d.add("hull", box((a - 0.008, y + high, z - long - 0.012), (b + 0.008, y + high + 0.022, z + long + 0.012)), move(grip(0.17, 0.055), frame((s * (x1 - 0.05), y + high + 0.02, z), turn(y=90))))


def drums(d, x, y, places, radius=0.15, long=0.61):
    """Drums of fuel on their sides, two straps round each; `y` is what they stand on."""
    h = long / 2
    for s in (-1, 1):
        for z in places:
            at = frame((s * x, y + radius + 0.028, z))
            d.add("hull", move(lathe([(-h, 0), (-h, radius * 0.9), (-h + 0.015, radius), (h - 0.015, radius), (h, radius * 0.9), (h, 0)], "z", 16), at))
            for k in (-h / 2, h / 2):
                d.add("hull", *[move(q, at) for q in (drum(radius + 0.006, k - 0.018, k + 0.018, "z", 16), box((-radius - 0.02, -radius - 0.026, k - 0.02), (radius + 0.02, -radius + 0.008, k + 0.02)), box((-0.018, radius, k - 0.022), (0.018, radius + 0.035, k + 0.022)))])


def lamps(d, x, y, z):
    for s in (-1, 1):
        c = s * x
        for e in (-0.105, 0.105):
            d.add("hull", panel([(c + e, y, z + 0.23), (c + e, y + 0.225, z - 0.04), (c + e, y + 0.225, z - 0.11), (c + e, y, z - 0.11)], 0.012))
        d.add("hull", box((c - 0.105, y + 0.215, z - 0.12), (c + 0.105, y + 0.229, z - 0.01)), box((c - 0.09, y, z - 0.12), (c + 0.09, y + 0.12, z - 0.108)))
        d.model("hull", parts.headlight(0.082, 0.115), frame((c, y, z)))


def seam(points, step=0.13):
    """Places every `step` along a line of points."""
    out = []
    for a, b in zip(points, points[1:]):
        a, b = np.array(a, float), np.array(b, float)
        out += [a + (b - a) * t for t in np.arange(0, 1, 1 / max(1, round(np.linalg.norm(b - a) / step)))]
    return out


def walls(d, node, half, low, high, thick, lean=1.0, x=0.0, step=0.14, foot=True):
    """A turret of upright riveted plates under a flat roof. `half` is the outline (z, x) of its
    right side from ahead to behind; `lean` is how much smaller the roof is."""
    ring = [(b, a) for a, b in half] + [(-b, a) for a, b in half[::-1]]
    mid = (half[0][0] + half[-1][0]) / 2
    wall = lambda y, k: [(x + p * k, y, mid + (z - mid) * k) for p, z in ring]  # noqa: E731
    d.loft(node, [wall(low, 1.0), wall(high, lean)], thick)
    lip = np.array(seam([*ring, ring[0]], step))
    at = lambda y, k: [(x + p * k, y, mid + (z - mid) * k) for p, z in lip]  # noqa: E731
    d.bolts(node, *at(high, lean * 0.95), size=0.017, high=0.016)
    for level in (0.10, 0.90) if foot else (0.90,):
        rows = at(low + (high - low) * level, 1 + (lean - 1) * level)
        for i, p in enumerate(rows):
            n = np.subtract(rows[(i + 1) % len(rows)], rows[i - 1])
            n = np.array([n[2], 0, -n[0]])
            d.bolts(node, p, size=0.017, high=0.016, out=n if n @ (np.array(p) - [x, p[1], mid]) > 0 else -n)


def lid(d, node, x, y, z, a=0, radius=0.245):
    """A round hatch with its grip and hinge."""
    at = frame((x, y, z), turn(y=a))
    d.add(node, *[move(q, at) for q in (lathe([(0, 0), (0, radius), (0.022, radius - 0.005), (0.022, 0)], "y", 18), move(grip(0.08, 0.04, 0.008), frame((0, 0.02, radius * 0.6))), box((-0.05, 0, -radius - 0.045), (0.05, 0.035, -radius + 0.045)))])


def hood(d, node, x, y, front, back, high=0.105, wide=0.115):
    """The sight's hood on the roof, a wedge that rises to the rear."""
    a, b = x - wide, x + wide
    d.add(node, panel([(a, y, front), (a, y + high, back), (b, y + high, back), (b, y, front)], 0.012), *[panel([(e, y, front), (e, y + high, back), (e, y, back)][::w], 0.01) for e, w in ((b, 1), (a, -1))])
    d.dark(node, box((a + 0.015, y + 0.005, back + 0.005), (b - 0.015, y + high - 0.018, back + 0.02)))


def mantlet(d, gun, pivot, thick, k=1.0):
    """The rolling mantlet: a part of a drum about the gun's own axis."""
    arc = [(0.19 * k * np.cos(a), 0.19 * k * np.sin(a)) for a in np.radians(np.linspace(-62, 118, 9))]
    faces = [(y + pivot[1], z + pivot[2]) for z, y in arc] + [(pivot[1] + 0.10 * k, pivot[2] - 0.08 * k), (pivot[1] - 0.10 * k, pivot[2] - 0.08 * k)]
    d.loft(f"gun-{gun}", [[(pivot[0] + x, y, z) for y, z in faces] for x in (-0.168 * k, 0.168 * k)], thick, base=False)


def trough(d, gun, pivot, start, end, wide=0.075, drop=0.055, deep=0.10):
    """The trough for the recoil cylinder, below the barrel, or above it if `drop` is negative."""
    x, y, z = pivot
    top = y - drop if drop > 0 else y - drop + deep
    d.add(f"gun-{gun}", box((x - wide, top - deep, z + start), (x + wide, top, z + end)), move(lathe([(0, 0), (0, deep * 0.45), (0.07, deep * 0.52), (0.12, deep * 0.3), (0.12, 0)], "z", 10), frame((x, top - deep / 2, z + end - 0.01))))
    for s in (-1, 1):
        d.bolts(f"gun-{gun}", *[(x + s * wide, top - 0.02, z + q) for q in np.arange(start + 0.1, end - 0.05, 0.15)], size=0.011, high=0.008, out=(s, 0, 0))


def bow_gun(d, gun, x, y, z, node="hull", turret=-1, k=1.0):
    """A machine gun in a cast bulge."""
    d.add(node, move(lathe([(-0.05, 0), (-0.05, 1.0), (0.45, 0.95), (0.85, 0.72), (1.0, 0.4), (1.0, 0)], "z", 14), frame((x, y, z)), (0.17 * k, 0.085 * k, 0.22 * k)))
    at = (x, y, z + 0.17 * k)
    d.small(at, turret, (0, 0, 0.36), (-8, 15), (-15, 15) if turret < 0 else (0, 0), 30)
    d.add(f"gun-{gun}", move(join(lathe([(-0.03, 0), (0.0, 0.05), (0.05, 0.035), (0.05, 0)], "z", 9), rod((0, 0, 0), (0, 0, 0.36), 0.013, 6), rod((0, 0, 0.02), (0, 0, 0.22), 0.022, 7)), frame(at)), colour=DARK, material="metal")


def visor(d, at):
    d.model("hull", [(box((-0.18, 0, -0.075), (0.18, 0.03, 0.075)), None, "paint"), (box((-0.10, 0.028, -0.008), (0.10, 0.034, 0.008)), GLASS, "glass")], at)
    d.add("hull", *[move(rod((x - 0.05, 0.02, 0.085), (x + 0.05, 0.02, 0.085), 0.014, 6), at) for x in (-0.11, 0.11)])


def door(d, at, wide, long, leaves=2):
    """A door in the armour: its leaves with grips, hinges at the corners."""
    step = 2 * wide / leaves
    for i in range(leaves):
        a = -wide + step * i
        d.add("hull", move(box((a + 0.004, 0, -long), (a + step - 0.004, 0.014, long)), at), move(grip(min(0.09, step * 0.3), 0.035, 0.007), at @ frame((a + step / 2, 0.012, 0))))
    d.add("hull", *[move(box((x - 0.035, 0.012, z - 0.035), (x + 0.035, 0.026, z + 0.035)), at) for x in (-wide + 0.06, wide - 0.06) for z in (-long + 0.03, long - 0.03)])


def cleaners(d, x, y, rear, long=0.92, radius=0.112):
    """Air cleaners beside the engine deck, one drum over another, with a pipe into the hull."""
    for s in (-1, 1):
        for k, (r, share) in enumerate(((radius, 1.0), (radius * 0.94, 0.4))):
            n = long * share
            d.add("hull", move(lathe([(0, 0), (0, r * 0.93), (0.03, r), (n - 0.03, r), (n, r * 0.93), (n, 0)], "z", 12), frame((s * x, y - k * radius * 2.05, rear))))
        z = rear + long
        d.add("hull", pipe([(s * x, y, z), (s * (x + 0.02), y - 0.01, z + 0.08), (s * (x + 0.03), y - 0.16, z + 0.13)], 0.05, 7))


def exhausts(d, x, y, z):
    """Two rusty pipes that lie across the deck and end in flat mouths."""
    for s in (-1, 1):
        d.add("hull", pipe([(s * (x + 0.36), y, z - 0.19), (s * (x + 0.26), y, z - 0.14), (s * x, y + 0.01, z)], 0.030, 7), move(lathe([(-0.13, 0), (-0.13, 0.4), (0.10, 1.0), (0.10, 0.9), (0.0, 0.7), (0.0, 0)], "z", 10), frame((s * (x - 0.07), y + 0.01, z + 0.03), turn(y=s * -62 + 180)), (0.075, 0.035, 1)), colour=RUST, material="metal")


def cable(d, y, z, wide=0.56):
    """A towing cable crossed over the tail."""
    a = np.linspace(0, TAU, 25)
    d.add("hull", pipe([(wide * 0.93 * np.sin(t), y + 0.075 * np.sin(2 * t) + 0.05 * np.cos(2 * t), z - 0.025) for t in a], 0.014, 5), pipe([(wide * np.cos(t), y - 0.01 + 0.09 * np.sin(t), z - 0.04) for t in a], 0.012, 5), colour=STEEL, material="metal")
    d.add("hull", *[box((s * wide * 0.9 - 0.03, y - 0.04, z - 0.06), (s * wide * 0.9 + 0.03, y + 0.04, z)) for s in (-1, 1)])


def tail(d, x, y, z, drop=0.5):
    """Two red lamps, and `drop` below them the loops to tow it by."""
    for s in (-1, 1):
        d.model("hull", parts.tail_light(), frame((s * x, y, z), turn(y=180)))
        d.model("hull", parts.tow_loop(0.09), frame((s * x * 0.74, y - drop, z), turn(y=180)), 0.7)


def cupola(d, node, x, y, z, radius=0.27, high=0.17, slits=6, thick=40):
    """A drum with slits, bolted down by a flange, its hatch on top."""
    at = frame((x, y, z))
    d.solid(node, *mesh(move(drum(radius, -0.02, high, "y", 18), at)), thick, base=False, smooth=40)
    d.add(node, move(lathe([(0, radius), (0, radius + 0.05), (0.02, radius + 0.05), (0.02, radius)], "y", 18), at))
    ring = np.arange(12) / 12 * TAU
    d.bolts(node, *[(x + (radius + 0.027) * np.cos(a), y + 0.02, z + (radius + 0.027) * np.sin(a)) for a in ring], size=0.012, high=0.01)
    for a in np.arange(slits) / slits * 360:
        here = at @ frame((0, 0, 0), turn(y=a))
        d.add(node, move(box((-0.08, high * 0.42, radius - 0.02), (0.08, high * 0.80, radius + 0.014)), here))
        d.model(node, [(box((-0.055, high * 0.56, radius + 0.012), (0.055, high * 0.66, radius + 0.018)), GLASS, "glass")], here)
    lid(d, node, x, y + high, z, 180, radius * 0.86)


def tools(d, x, y, z):
    """A jack, a bar and a pair of cutters laid across the deck."""
    steel = dict(colour=DARK, material="metal")
    d.add("hull", rod((x + 0.40, y + 0.05, z), (x + 0.05, y + 0.05, z), 0.045, 9), *[box((x + e, y, z - 0.055), (x + e + 0.04, y + 0.10, z + 0.055)) for e in (0.08, 0.33)], rod((x + 0.36, y + 0.02, z - 0.08), (x - 0.26, y + 0.02, z - 0.08), 0.011, 6),
          *[pipe([(x - 0.02, y + 0.02, z - 0.19 + s * 0.02), (x - 0.12, y + 0.02, z - 0.19 + s * 0.015), (x - 0.53, y + 0.02, z - 0.19 + s * 0.065)], 0.013, 5) for s in (-1, 1)], **steel)
