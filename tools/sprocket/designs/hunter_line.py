"""The hunters: American gun carriages. Thin sloping hulls, and turrets that are open to the sky."""
import numpy as np
import parts
import tvp_line as tvp
from byhand import frame
from parts import DARK, STEEL
from shapes import box, drum, lathe, move, rod

BRASS, SEAT = (0.42, 0.33, 0.13), (0.30, 0.24, 0.15)


def tub(d, z, deck, radius, foot, wide, top, high, thick, mid=0.45, wall=0.045):
    """An open turret: walls round a floor. Outlines are the right half, (z from the ring, x) from ahead to behind."""
    y = deck + 0.03
    ring = lambda half, h: [(0.0, h, z + half[-1][0])] + [(x, h, z + q) for q, x in half[::-1]] + [(-x, h, z + q) for q, x in half] + [(0.0, h, z + half[-1][0])]  # noqa: E731
    outer = [ring(foot, y), ring(wide, y + high * mid), ring(top, y + high)]

    def inside(p, more=0.0):
        v = np.array([p[0], 0, p[2] - z])
        n = np.linalg.norm(v)
        return tuple(np.array(p) - v / n * (wall + more) * 1.15)
    for a, b in zip(outer, outer[1:]):
        d.loft("turret-0", [[lo, hi, inside(hi), inside(lo)] for lo, hi in zip(a, b)], thick)
    d.add("turret-0", *[rod(p, q, 0.022, 6) for p, q in zip(outer[2], outer[2][1:])])
    d.loft("turret-0", [[(x, h, z + q) for q, x in foot] + [(-x, h, z + q) for q, x in foot[::-1]] for h in (y - 0.01, y + 0.02)], 12)
    d.add("turret-0", move(drum(radius, -0.04, 0.03, "y", 28), frame((0, deck, z))))
    d.turret((0, deck, z), radius * 2)


def room(d, z, deck, pivot, k=1.0, back=0.8, side=0.62):
    """What one sees from above: breech, guard, seats, rounds on the wall, a radio."""
    p = np.array(pivot)
    d.add("gun-0", box(p + [-0.12 * k, -0.14 * k, -0.62 * k], p + [0.12 * k, 0.13 * k, 0.04]), box(p + [-0.07, -0.24 * k, -0.42 * k], p + [0.07, -0.13 * k, 0.06]), *[box(p + [s * 0.19 * k - 0.008, -0.14 * k, -0.96 * k], p + [s * 0.19 * k + 0.008, 0.10 * k, -0.24 * k]) for s in (-1, 1)])
    d.add("gun-0", rod(p + [0.14 * k, 0.04, -0.52 * k], p + [0.26 * k, 0.16 * k, -0.52 * k], 0.016, 6), colour=STEEL, material="metal")
    for x, q in ((-0.48 * k, 0.05), (0.48 * k, -0.02), (-0.46 * k, -0.52 * k)):
        d.add("turret-0", rod((x, deck + 0.04, z + q), (x, deck + 0.24, z + q), 0.025, 6))
        d.add("turret-0", move(drum(0.145, 0.24, 0.29, "y", 12), frame((x, deck, z + q))), colour=SEAT)
    for n in range(4):
        at = frame((side - 0.02, deck + 0.10, z - 0.30 - 0.13 * n))
        d.add("turret-0", move(lathe([(0, 0), (0, 0.050), (0.30, 0.046), (0.30, 0)], "y", 9), at), colour=BRASS, material="metal")
        d.add("turret-0", move(lathe([(0.30, 0), (0.30, 0.040), (0.40, 0.030), (0.48, 0.006), (0.48, 0)], "y", 9), at), colour=(0.13, 0.15, 0.10))
    d.add("turret-0", box((-0.30, deck + 0.30, z - back), (0.06, deck + 0.52, z - back + 0.22)), colour=(0.16, 0.18, 0.13))
    d.add("turret-0", box((-0.27, deck + 0.33, z - back + 0.22), (0.03, deck + 0.49, z - back + 0.226)), colour=DARK, material="metal")


def heavy(d, x, y, z):
    """The .50 on a pin at the turret's rear edge."""
    n, p = len(d.guns), np.array([x, y + 0.24, z])
    d.small(p, 0, (0, 0, 0.98), (-8, 60), (-180, 180), 90)
    d.add(f"gun-{n}", *[move(q, frame(p)) for q in (box((-0.045, -0.055, -0.42), (0.045, 0.055, 0.12)), rod((0, 0, 0.10), (0, 0, 0.50), 0.030, 8), rod((0, 0, 0.48), (0, 0, 0.98), 0.016, 7), box((-0.19, -0.07, -0.20), (-0.045, 0.09, 0.02)))], colour=DARK, material="metal")
    d.add("turret-0", rod((x, y - 0.20, z), tuple(p - [0, 0.04, 0]), 0.026, 7))


def star(d, y, z, size=0.34, node="turret-0"):
    tvp.signs(d, "66f3174c", y, z, (size, size), node, proud=0.010)


def stowage(d, h, s, a, b):
    """Rolled canvas and a case strapped along the flank's shoulder."""
    y = h.deck
    d.add("hull", move(lathe([(-(a - b) / 2, 0), (-(a - b) / 2, 0.085), ((a - b) / 2, 0.085), ((a - b) / 2, 0)], "z", 10), frame((s * (h.top - 0.12), y + 0.075, (a + b) / 2))), colour=tuple(parts.CANVAS))
    d.add("hull", *[move(drum(0.092, -0.018, 0.018, "z", 10), frame((s * (h.top - 0.12), y + 0.075, q))) for q in (a - 0.18, b + 0.18)], colour=DARK)
