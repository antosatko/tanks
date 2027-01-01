"""The mountains: Polish infantry tanks. Belts round the whole hull, but on pairs of wheels under leaf springs as on
the 7TP, a sloping plate before the driver, and turrets with a niche for the radio behind."""
import numpy as np
import mu_line as mu
import parts
from byhand import SHAPED, dished, few, frame, plates, toothed, turn
from parts import DARK, GLASS
from shapes import box, drum, lathe, move, panel, rod


class Gora:
    """`tub` half the hull between the belts, `wide` a belt, `front`/`rear` the middles of the end wheels, `up` their height."""

    lean = 0.42  # How far back the driver's plate runs.

    def __init__(self, tub, wide, front, rear, up, big, deck, step):
        self.tub, self.wide, self.front, self.rear, self.up, self.big, self.deck, self.step = tub, wide, front, rear, up, big, deck, step
        self.inner, self.out, self.shelf = tub + 0.05, tub + 0.05 + wide, up + big + 0.13

    def shape(self, d, skin, wide=0.0):
        t, f, r, deck, step = self.tub, self.front, self.rear, self.deck, self.step
        side = [(f - 0.55, 0.42), (f - 0.02, 0.68), (f + 0.04, 0.88), (step + self.lean, 1.06), (step, deck), (r + 0.10, deck), (r - 0.26, deck - 0.42), (r - 0.20, 0.72), (r + 0.35, 0.42)]
        d.loft("hull", [[(x, y, z) for z, y in side] for x in (-t, t)], skin)
        if wide:
            low, high = [[(x, z) for x, z in ((w, a), (w - 0.16, a + 0.16), (-w + 0.16, a + 0.16), (-w, a), (-w, -1.0), (w, -1.0))] for w, a in ((wide, step - 0.06), (wide - 0.10, step - 0.24))]
            d.loft("hull", [[(x, y, z) for x, z in ring] for ring, y in ((low, self.shelf + 0.03), (high, deck))], skin)

    def face(self, d, y, rivets=True):
        """Two visors in the sloping plate, a machine gun between them, one lamp in the middle of the bow."""
        plate = lambda x, h: d.seat("hull", (x, h, 6), (0, 0, -1), (0, 1, 0))  # noqa: E731
        for x in (-0.42, 0.42):
            at = plate(x, y + 0.04)
            d.add("hull", move(box((-0.17, 0, -0.10), (0.17, 0.045, 0.10), 0.92), at), *[move(box((q - 0.03, 0.0, 0.09), (q + 0.03, 0.05, 0.13)), at) for q in (-0.10, 0.10)])
            d.model("hull", [(move(box((-0.10, 0.044, -0.012), (0.10, 0.050, 0.012)), at), GLASS, "glass")], np.eye(4))
        z = d.hit("hull", (0, y, 6), (0, 0, -1))[0][2]
        mu.bow_gun(d, len(d.guns), 0.0, y, z - 0.02)
        if rivets:
            for q in (1.11, self.deck - 0.05):
                at, n = d.hit("hull", (0, q, 6), (0, 0, -1))
                d.bolts("hull", *[(x, at[1], at[2]) for x in np.linspace(-self.tub + 0.05, self.tub - 0.05, 12)], size=0.018, high=0.014, out=n)
        for s in (-1, 1):
            at = d.seat("hull", (s * (self.tub - 0.17), 5, self.step + self.lean + 0.20), (0, -1, 0))
            d.model("hull", parts.headlight(0.080, 0.11), frame(at[:3, 3] - [0, 0.02, 0]))
            d.model("hull", parts.tow_loop(0.09), frame((s * self.tub * 0.62, 0.78, self.front + 0.0)), 1.0)
            at = frame((s * 0.40, self.deck, self.step - 0.30))
            d.add("hull", *[move(q, at) for q in (box((-0.25, 0, -0.20), (0.25, 0.028, 0.20), 0.94), box((-0.27, 0, -0.03), (-0.23, 0.045, 0.03)), move(mu.grip(0.07, 0.04, 0.008), frame((0.08, 0.026, 0))))])

    def sides(self, d, thick, panels=3, high=0.25):
        """Armour close to the hull, and before the belt's upper run a skirt in panels with gaps for the mud."""
        top, out = self.up + self.big - 0.13, self.out + 0.004
        f, r, k = self.front - self.big * 1.05, self.rear + self.big * 1.05, 0.13
        for s in (-1, 1):
            a = [(f, 0.47), (f, top), (r, top), (r, 0.47)]
            d.loft("hull", [[(s * x, y, z) for z, y in a] for x in (self.tub, self.tub + 0.07)], plates(thick, thick, thick, 10))
            cuts = np.linspace(f + 0.10, r - 0.10, panels + 1)
            for a, b in zip(cuts, cuts[1:]):
                a, b = a - 0.03, b + 0.03
                edge = [(a, top + 0.03), (b, top + 0.03), (b, top - high + k), (b + k, top - high), (a - k, top - high), (a, top - high + k)]
                d.loft("hull", [[(s * x, y, z) for z, y in edge] for x in (out, out + 0.022)], 15, base=False)
                d.bolts("hull", *[(s * (out + 0.022), y, z) for y in (top - 0.01,) for z in np.linspace(a - 0.07, b + 0.07, 7)], *[(s * (out + 0.022), top - high + 0.05, z) for z in np.linspace(a - k - 0.05, b + k + 0.05, 5)], size=0.016, high=0.012, out=(s, 0, 0))
                for z in (a - 0.12, b + 0.12):  # Brackets that hold it.
                    d.add("hull", box((min(s * (self.tub + 0.05), s * out), top - 0.02, z - 0.03), (max(s * (self.tub + 0.05), s * out), top + 0.005, z + 0.03)))
            y, x0, x1 = self.shelf, *mu.span(s, self.tub, self.out + 0.04)
            line = [(r - self.big * 2.05 - 0.02, y - 0.26), (r - self.big * 1.05 - 0.10, y), (f + self.big * 1.05 + 0.02, y), (f + self.big * 2.0, y - 0.20)]
            for (z, p), (w, q) in zip(line, line[1:]):
                d.add("hull", panel([(x0, p, z), (x0, q, w), (x1, q, w), (x1, p, z)], 0.012), panel([(s * (self.out + 0.04), p - 0.05, z), (s * (self.out + 0.04), p, z), (s * (self.out + 0.04), q, w), (s * (self.out + 0.04), q - 0.05, w)][::-s], 0.010))
            for z in np.linspace(f - 0.1, r + 0.1, 5):  # Stays below the guard's edge.
                d.add("hull", rod((s * (self.out + 0.03), y - 0.01, z), (s * (self.out + 0.012), top + 0.02, z), 0.012, 5))

    def gear(self, d, pairs, r=0.20, thick=0.066):
        """`pairs` of wheels a side, each under a stack of leaves."""
        SHAPED.update({"go-road": few(dished(True, 6, 0.30, ((0.82, 0.9), (0.66, 0.5), (0.42, 0.5))), 18), "go-drive": toothed(6, 0.12, 0.58, squash=1.3), "go-idle": few(dished(False, 8, 0.26, ((0.86, 0.9), (0.74, 0.45), (0.4, 0.5))), 18), "go-roll": few(dished(True, 0), 10)})
        w, y = self.wide, r + thick
        ends = self.front - self.big - 0.16, self.rear + self.big + 0.16
        step = (ends[0] - ends[1]) / (2 * pairs - 1)
        road = [ends[0] - step * k for k in range(2 * pairs)]
        d.running(self.tub, self.inner, w, thick, 0.16, [("go-drive", self.up, self.front, self.big, [(0.05, w * 0.74)]), ("go-idle", self.up, self.rear, self.big * 0.96, [(0.05, w * 0.74)]), *[("go-road", y, z, r, [(0.05, w * 0.66)]) for z in road], *[("go-roll", self.up + self.big - 0.085, z, 0.085, [(0.05, w * 0.6)], True) for z in np.linspace(self.front - 0.8, self.rear + 0.8, 4)]], slack=0.02)
        for s in (-1, 1):
            x = lambda a: s * (self.inner + 0.05 + w * 0.66 + a)  # noqa: E731, B023
            b = lambda x0, x1, y0, y1, z0, z1, k=1.0: box((min(x(x0), x(x1)), y0, z0), (max(x(x0), x(x1)), y1, z1), k)  # noqa: E731, B023
            for a, c in zip(road[::2], road[1::2]):
                m, half = (a + c) / 2, (a - c) / 2
                d.add("hull", rod((s * self.tub, 0.53, m), (x(0.05), 0.53, m), 0.055, 9), b(-0.02, 0.055, 0.47, 0.62, m - 0.075, m + 0.075))
                for k in range(5):  # Leaves, each shorter than the one above it, bent down to the axles.
                    e, h = half * (1.0 - 0.17 * k), 0.585 - 0.020 * k
                    line = [(m + e * t, h - (0.13 * (1 - 0.17 * k) ** 2) * t * t) for t in np.linspace(-1, 1, 7)]
                    for (z0, h0), (z1, h1) in zip(line, line[1:]):
                        d.add("hull", panel([(x(-0.01), h0, z0), (x(-0.01), h1, z1), (x(0.045), h1, z1), (x(0.045), h0, z0)][::-s], 0.016), colour=(0.40, 0.38, 0.34), material="metal")
                for q in (a, c):
                    d.add("hull", b(0.0, 0.032, y - 0.03, 0.47, q - 0.028, q + 0.028), move(drum(0.055, 0.0, 0.035, "x", 9), frame((x(0.0) if s > 0 else x(0.035), y, q))))
                d.bolts("hull", *[(x(0.055), h, m + q) for h in (0.50, 0.59) for q in (-0.05, 0.05)], size=0.014, high=0.012, out=(s, 0, 0))

    def bins(self, d, places, high=0.18):
        for s in (-1, 1):
            a, b = mu.span(s, self.out - self.wide * 0.72, self.out - 0.01)
            for q1, q0 in places:
                d.block("hull", (a, self.shelf, q1), (b, self.shelf + high, q0), 4)
                d.add("hull", box((a - 0.008, self.shelf + high, q1 - 0.01), (b + 0.008, self.shelf + high + 0.014, q0 + 0.01)))

    def stern(self, d, a, b):
        """Grilles, one broad silencer across the tail as on the 7TP."""
        for s in (-1, 1):
            d.model("hull", parts.slats(self.tub * 0.38, (a - b) / 2, -(a - b) / 2, 0.035, 12), frame((s * self.tub * 0.45, self.deck, (a + b) / 2)))
            d.model("hull", parts.tail_light(), frame((s * self.tub * 0.84, 0.92, self.rear - 0.235), turn(y=180)))
            d.model("hull", parts.tow_loop(0.09), frame((s * self.tub * 0.55, 0.78, self.rear - 0.20), turn(y=180)), 1.0)
        p = d.hit("hull", (0, self.deck - 0.20, -8), (0, 0, 1))[0] + [0, 0.04, -0.13]
        t = self.tub * 0.80
        d.add("hull", move(lathe([(-t, 0), (-t, 0.085), (-t + 0.03, 0.105), (t - 0.03, 0.105), (t, 0.085), (t, 0)], "x", 14), frame(p)), rod(p + [t - 0.02, 0, 0], p + [t + 0.13, -0.10, -0.05], 0.036, 8), colour=parts.RUST, material="metal")
        d.add("hull", *[move(box((-0.022, -0.118, -0.118), (0.022, 0.118, 0.118)), frame(p + [q, 0, 0])) for q in (-t * 0.6, t * 0.6)], *[rod(p + [q, 0, 0], p + [q, -0.02, 0.22], 0.03, 6) for q in (-t * 0.6, t * 0.6)])

    def tools(self, d, s, z):
        """A jack, a shovel and a bar on the guard."""
        x, y = s * (self.out - 0.10), self.shelf + 0.012
        d.add("hull", rod((x, y + 0.03, z), (x, y + 0.03, z - 0.95), 0.018, 6), colour=(0.36, 0.26, 0.15))
        d.add("hull", box((x - 0.08, y + 0.005, z), (x + 0.08, y + 0.035, z + 0.24), 0.9), rod((x - s * 0.10, y + 0.03, z + 0.20), (x - s * 0.10, y + 0.03, z - 0.95), 0.014, 6), colour=DARK, material="metal")
        d.add("hull", *[box((min(x - s * 0.13, x + s * 0.04), y, q - 0.02), (max(x - s * 0.13, x + s * 0.04), y + 0.055, q + 0.02)) for q in (z - 0.15, z - 0.75)])


def niche(d, y, z, wide, high, deep, thick, rivets=True):
    """The box for the radio behind the turret, its floor rising, a door in its back."""
    a = [(z, y), (z, y + high), (z - deep, y + high - 0.03), (z - deep, y + 0.13)]
    d.loft("turret-0", [[(x, h, q) for q, h in a] for x in (-wide, wide)], thick, base=False)
    b = z - deep
    d.add("turret-0", box((-wide * 0.62, y + 0.17, b - 0.022), (wide * 0.62, y + high - 0.08, b)), *[box((x - 0.03, y + high - 0.11, b - 0.035), (x + 0.03, y + high - 0.05, b)) for x in (-wide * 0.4, wide * 0.4)])
    if rivets:
        d.bolts("turret-0", *[(x, h, b) for h in (y + 0.15, y + high - 0.05) for x in np.linspace(-wide + 0.04, wide - 0.04, 7)], size=0.015, high=0.012, out=(0, 0, -1))
        for s in (-1, 1):
            d.bolts("turret-0", *[(s * wide, y + high - 0.06, q) for q in np.linspace(z - 0.05, b + 0.05, 5)], size=0.015, high=0.012, out=(s, 0, 0))


def gundlach(d, x, y, z):
    """Gundlach's periscope, that sees all round: a turning drum with a tall head under a hood."""
    at = frame((x, y, z))
    d.add("turret-0", *[move(q, at) for q in (lathe([(-0.02, 0), (-0.02, 0.125), (0.025, 0.115), (0.025, 0)], "y", 16), lathe([(0.02, 0), (0.02, 0.085), (0.05, 0.08), (0.05, 0)], "y", 14), box((-0.062, 0.04, -0.05), (0.062, 0.20, 0.05), 0.92), box((-0.075, 0.195, -0.06), (0.075, 0.212, 0.085)))])
    d.model("turret-0", [(box((-0.045, 0.115, 0.046), (0.045, 0.180, 0.053)), GLASS, "glass")], at)
    d.optic("turret-0", at)


def shield(d, pivot, wide, high, reach, thick):
    """A broad plate bent round the gun, flat on top, with a collar."""
    b, f = reach
    rings = []
    for q, k, m in ((b, 1.0, 1.0), (b + (f - b) * 0.55, 1.0, 0.94), (f, 0.62, 0.62)):
        x, y, c = wide * k, high * m, 0.07 * k
        rings.append([(p, pivot[1] + h, pivot[2] + q) for p, h in ((x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c), (-x + c, -y), (x - c, -y))])
    d.loft("gun-0", rings, thick, base=False)
    for s in (-1, 1):
        d.bolts("gun-0", *[(s * wide, pivot[1] + h, pivot[2] + b + (f - b) * 0.30) for h in np.linspace(-high + 0.10, high - 0.10, 4)], size=0.018, high=0.014, out=(s, 0, 0))


def brake(d, pivot, end, r, count=2):
    """A brake of flared baffles."""
    d.add("gun-0", move(lathe([(end - r * (1.9 * count + 0.6), 0), (end - r * (1.9 * count + 0.6), r), (end - 0.01, r * 0.98), (end - 0.01, 0)], "z", 16), frame(pivot)))  # The tube that carries them.
    for k in range(count):
        z = end - r * 1.9 * k
        d.add("gun-0", move(lathe([(z - r * 1.1, 0), (z - r * 1.1, r * 0.95), (z - r * 0.45, r * 1.05), (z - r * 0.15, r * 1.75), (z, r * 1.75), (z, r * 0.7), (z - 0.02, 0)], "z", 16), frame(pivot)))
