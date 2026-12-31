"""What the rivals of the Czechoslovak TVP share. All four are our own inventions, but each of
these fittings answers a finding of the real papers of 1945 to 1950; docs/design/tvp-rivals.md
says which. Sizes come from the papers where they give any."""

import numpy as np

import mu_line as mu
import parts
from byhand import frame, mesh, turn
from parts import CANVAS, DARK, GLASS, RUST, STEEL
from shapes import box, drum, lathe, move, panel, pipe, rod

SIGN = (0.50, 0.40, 0.12)  # The band on lids that hide gas kit.


def flank(d, s, y, z, node="turret-0"):
    """A seat on the side of the turret, its Y out and its Z forward."""
    return d.seat(node, (s * 4, y, z), (-s, 0, 0), (0, 0, 1))


def roof(d, x, z, node="turret-0", sink=0.0):
    return d.seat(node, (x, 5, z), (0, -1, 0), sink=sink)


def cupola(d, x, y, z, radius=0.30, high=0.17, flag=False, node="turret-0"):
    """The commander's cupola as the study of 1946 wants it: a ball race that lets its top stand
    still while the turret turns, five episcopes, a rotating one in the lid, a hole for the flag."""
    at = frame((x, y, z))
    d.add(node, move(lathe([(-0.10, 0), (-0.10, radius + 0.09), (0.0, radius + 0.055), (0.03, radius + 0.055), (0.03, radius + 0.02), (0.045, radius + 0.02), (0.045, 0)], "y", 22), at))
    d.solid(node, *mesh(move(lathe([(0.03, 0), (0.03, radius), (high * 0.75, radius * 0.985), (high, radius * 0.86), (high, 0)], "y", 18), at)), 45, base=False, smooth=40)
    for a in np.arange(5) * 72.0:  # The housings stand proud, the glass looks out between two lips.
        here = at @ frame((0, 0, 0), turn(y=a))
        d.add(node, move(box((-0.095, 0.05, radius - 0.06), (0.095, high * 0.98, radius + 0.035), 0.93), here))
        d.model(node, [(box((-0.065, 0.085, radius + 0.030), (0.065, high * 0.74, radius + 0.040)), GLASS, "glass")], here)
    a = np.radians(np.arange(24) * 15.0)  # The scale of 6000 parts round its foot.
    d.add(node, *[move(box((-0.004, 0.028, radius + 0.022), (0.004, 0.034, radius + 0.050)), at @ frame((0, 0, 0), turn(y=np.degrees(k)))) for k in a], colour=STEEL, material="metal")
    mu.lid(d, node, x, y + high, z, 180, radius * 0.80)
    top = at @ frame((0.0, high + 0.02, radius * 0.30))
    d.add(node, move(lathe([(0, 0), (0, 0.065), (0.02, 0.06), (0.02, 0)], "y", 10), top), move(box((-0.045, 0.015, -0.035), (0.045, 0.075, 0.035), 0.9), top))
    d.model(node, [(box((-0.032, 0.035, 0.033), (0.032, 0.062, 0.037)), GLASS, "glass")], top)
    hole = at @ frame((radius * 0.42, high + 0.02, -radius * 0.12))
    d.add(node, move(lathe([(0, 0), (0, 0.042), (0.03, 0.036), (0.03, 0)], "y", 8), hole))
    if flag:
        d.add(node, move(rod((0, 0, 0), (0, 0.62, 0), 0.008, 5), hole), colour=STEEL, material="metal")
        d.add(node, move(panel([(0, 0.36, 0), (0, 0.60, 0), (0, 0.58, -0.30), (0, 0.38, -0.30)], 0.004), hole), colour=(0.55, 0.10, 0.07))


def thrower(d, x, z, aim=0.0, y=None, node="turret-0"):
    """The grenade thrower: a short tube in a ball of its own in the roof, for the twenty metres
    round the tank that no other gun reaches."""
    at = roof(d, x, z, node)
    if y is not None:
        at[1, 3] = y
    at = frame(at[:3, 3], turn(y=aim))
    d.add(node, move(lathe([(-0.05, 0), (-0.05, 0.185), (0.015, 0.175), (0.04, 0.125), (0.04, 0)], "y", 16), at), move(lathe([(0.02, 0), (0.02, 0.115), (0.07, 0.10), (0.105, 0.06), (0.115, 0)], "y", 14), at))
    tube = at @ frame((0, 0.05, 0.02), turn(x=-48))
    d.add(node, move(lathe([(0.0, 0), (0.0, 0.052), (0.17, 0.052), (0.17, 0.062), (0.20, 0.062), (0.20, 0.044), (0.13, 0.044), (0.13, 0)], "z", 12), tube))
    d.dark(node, move(drum(0.043, 0.13, 0.135, "z", 10), tube))
    d.bolts(node, *[at[:3, 3] + [0.155 * np.cos(a), 0.022, 0.155 * np.sin(a)] for a in np.arange(8) / 8 * 2 * np.pi], size=0.013, high=0.012)


def plug(d, s, y, z, node="turret-0"):
    """The conical plug of a port for a submachine gun, wide enough to push a grenade out, on a chain."""
    at = flank(d, s, y, z, node)
    d.add(node, move(lathe([(-0.03, 0), (-0.03, 0.10), (0.018, 0.092), (0.018, 0.062), (0.0, 0.058), (0.0, 0)], "y", 14), at), move(lathe([(0, 0), (0, 0.055), (0.045, 0.040), (0.045, 0.018), (0.075, 0.018), (0.075, 0)], "y", 10), at))
    d.add(node, move(pipe([(0, 0.06, 0), (0, 0.04, 0.07), (0, 0.012, 0.13)], 0.006, 4), at), colour=STEEL, material="metal")


def chest(d, node, at, size, band=True, clasps=2):
    """A chest on a plate, its Y out: `size` is its length, height and depth. The papers ask for
    0.70 by 0.50 by 0.30 for five suits with boots, 0.40 by 0.35 by 0.30 for masks and gloves.
    The band says there is gas kit inside. Its front opens, so nobody has to climb up for it."""
    long, high, deep = np.array(size) / 2 * [1, 1, 2]
    d.add(node, move(box((-high, -0.05, -long), (high, deep, long)), at), move(box((-high - 0.008, deep, -long - 0.008), (high + 0.008, deep + 0.018, long + 0.008), 0.985), at))
    d.add(node, *[move(box((high - 0.07, deep + 0.012, z - 0.022), (high + 0.018, deep + 0.034, z + 0.022)), at) for z in (np.linspace(-long * 0.62, long * 0.62, clasps) if clasps > 1 else (0.0,))])
    d.add(node, *[move(box((-high * 0.75, deep + 0.016, z - 0.012), (high * 0.62, deep + 0.026, z + 0.012)), at) for z in (-long * 0.30, long * 0.30)])
    if band:
        d.add(node, move(box((-high * 0.18, deep + 0.017, -long * 0.96), (high * 0.18, deep + 0.021, long * 0.96)), at), colour=SIGN)


def upright(at, s):
    """A seat on a sloping side, turned upright: its X up, its Y out."""
    return frame(at[:3, 3], ((0, 1, 0), (s, 0, 0), (0, 0, -s)))


def candles(d, z, y, wide, count=4, node="hull"):
    """Smoke candles across the tail: solid ones, since liquid burns. They are lit from inside."""
    for s in (-1, 1) if wide else (1,):
        d.add(node, box((s * wide - 0.03 - 0.075 * count, y - 0.13, z - 0.14), (s * wide + 0.03 + 0.075 * count, y - 0.10, z + 0.03)))
        for k in range(count):
            x = s * wide + (k - (count - 1) / 2) * 0.15
            d.add(node, move(lathe([(-0.12, 0), (-0.12, 0.058), (0.12, 0.058), (0.135, 0.045), (0.135, 0)], "y", 10), frame((x, y, z - 0.075))))
            d.add(node, move(drum(0.062, -0.012, 0.012, "y", 10), frame((x, y, z - 0.075))), colour=DARK, material="metal")


def netting(d, s, x, low, high, front, back, bays=1, step=0.11, hold=0.20, node="hull"):
    """Steel mesh in frames, 20 cm off the side: it sets a Panzerfaust off before the armour."""
    for k in range(bays):
        a = front + (back - front) * k / bays - 0.012
        b = front + (back - front) * (k + 1) / bays + 0.012
        d.add(node, pipe([(s * x, low, a), (s * x, high, a), (s * x, high, b), (s * x, low, b), (s * x, low, a)], 0.016, 4))
        d.add(node, *[rod((s * x, y, a), (s * x, y, b), 0.0055, 3, caps=False) for y in np.arange(low + step, high - step * 0.5, step)], *[rod((s * x, low, z), (s * x, high, z), 0.0055, 3, caps=False) for z in np.arange(b + step, a - step * 0.5, step)], colour=DARK, material="metal")
        for z in (a - 0.12, b + 0.12):
            d.add(node, rod((s * (x - hold), high - 0.02, z), (s * x, high - 0.02, z), 0.014, 4), rod((s * (x - hold), high - 0.18, z), (s * x, high - 0.04, z), 0.010, 4))


def cooker(d, at, node="hull"):
    """The little oil stove's box, with its flue, and the ten litres of water beside it."""
    d.add(node, move(box((-0.20, 0, -0.15), (0.20, 0.24, 0.15)), at), move(box((-0.21, 0.24, -0.16), (0.21, 0.258, 0.16)), at), move(mu.grip(0.07, 0.035, 0.007), at @ frame((0.05, 0.256, 0.06))))
    d.add(node, move(pipe([(-0.13, 0.25, -0.08), (-0.13, 0.36, -0.08)], 0.026, 7), at), move(lathe([(0.36, 0), (0.36, 0.05), (0.385, 0.012), (0.385, 0)], "y", 8), at @ frame((-0.13, 0, -0.08))), colour=RUST, material="metal")
    d.dark(node, *[move(box((x - 0.012, 0.05, 0.148), (x + 0.012, 0.13, 0.153)), at) for x in (-0.12, -0.08, -0.04)])
    d.model(node, parts.jerry_can(), at @ frame((0.31, 0, 0)), 0.72)


def sliding_hatch(d, x, y, z):
    """The driver's hatch: flush, lifted by a lever and swung aside over the roof, with the heads
    of two episcopes in its front part, which look ahead over the bow."""
    at = frame((x, y, z))
    d.add("hull", move(box((-0.30, 0, -0.27), (0.30, 0.012, 0.27)), at), move(box((-0.265, 0.01, -0.235), (0.265, 0.034, 0.235), 0.96), at), move(lathe([(0, 0), (0, 0.055), (0.05, 0.05), (0.05, 0)], "y", 10), at @ frame((0.29, 0, -0.20))), move(mu.grip(0.08, 0.04, 0.008), at @ frame((0, 0.03, -0.08))))
    for k in (-0.125, 0.125):
        d.add("hull", move(box((k - 0.095, 0.02, 0.10), (k + 0.095, 0.115, 0.21), 0.9), at))
        d.model("hull", [(box((k - 0.068, 0.05, 0.20), (k + 0.068, 0.092, 0.212)), GLASS, "glass")], at)
    d.optic("hull", frame((x, y + 0.08, z + 0.15)))


def heavy_gun(d, x, y, z):
    """A 12.7 mm gun on the ring of the loader's hatch, with a shield of its own."""
    n = len(d.guns)
    pin = np.array([x, y + 0.40, z + 0.16])
    d.small(pin, 0, (0, 0.01, 1.10), (-8, 80), (-180, 180), 100)
    d.add(f"gun-{n}", *[move(q, frame(pin)) for q in (box((-0.05, -0.06, -0.46), (0.05, 0.06, 0.12)), rod((0, 0.01, 0.10), (0, 0.01, 0.46), 0.032, 8), rod((0, 0.01, 0.44), (0, 0.01, 1.03), 0.017, 7), lathe([(1.01, 0), (1.01, 0.03), (1.10, 0.036), (1.10, 0)], "z", 8), box((0.05, -0.09, -0.24), (0.23, 0.10, 0.02)), pipe([(-0.07, -0.02, -0.44), (-0.07, -0.02, -0.54), (0.07, -0.02, -0.54), (0.07, -0.02, -0.44)], 0.012, 5))], colour=DARK, material="metal")
    d.add(f"gun-{n}", *[move(panel([(a, -0.16, 0.14 - abs(a) * 0.2), (b, -0.16, 0.14 - abs(b) * 0.2), (b, 0.20, 0.08 - abs(b) * 0.2), (a, 0.20, 0.08 - abs(a) * 0.2)], 0.010), frame(pin)) for a, b in ((-0.34, -0.055), (0.055, 0.34))])
    d.add("turret-0", pipe([(x, y + 0.02, z + 0.24), (x, y + 0.16, z + 0.24), (x, y + 0.36, z + 0.16)], 0.024, 6), move(lathe([(0, 0.255), (0.0, 0.31), (0.035, 0.31), (0.035, 0.255)], "y", 22), frame((x, y, z))))


def lift_eye(d, at, k=0.07, node="turret-0"):
    d.add(node, move(pipe([(0, -0.02, -k), (0, k, -k * 0.6), (0, k, k * 0.6), (0, -0.02, k)], 0.015, 6), at))


def rolled_sheet(d, node, at, half=0.40, radius=0.10):
    """Canvas for the crew to sleep under, tied with two straps; it lies along X."""
    d.add(node, move(lathe([(-half, 0), (-half, radius * 0.75), (-half + 0.02, radius), (half - 0.02, radius), (half, radius * 0.75), (half, 0)], "x", 12), at), colour=CANVAS)
    d.add(node, *[move(lathe([(k - 0.014, 0), (k - 0.014, radius + 0.006), (k + 0.014, radius + 0.006), (k + 0.014, 0)], "x", 12), at) for k in (-half * 0.6, half * 0.6)], colour=DARK, material="metal")


def oval(wide, high, y, z, power=0.5, count=16, x=0.0):
    """A ring that is round only at its corners, for loft: mantlets and rims."""
    a = np.radians(np.arange(count) * 360 / count + 180 / count)
    return [(x + np.sign(np.cos(t)) * abs(np.cos(t)) ** power * wide, y + np.sign(np.sin(t)) * abs(np.sin(t)) ** power * high, z) for t in a]


def sign(d, name, start, way, size, node="turret-0", proud=0.008, up=(0, 1, 0)):
    """A marking where a ray meets the plates of a node, `proud` of them; more where they are round."""
    at, n = d.hit(node, start, way)
    d.paste(node, name, at + n * proud, size, n, up)


def signs(d, name, y, z, size, node="turret-0", proud=0.008):
    """The same marking on both sides."""
    for s in (-1, 1):
        sign(d, name, (s * 4, y, z), (-s, 0, 0), size, node, proud)
