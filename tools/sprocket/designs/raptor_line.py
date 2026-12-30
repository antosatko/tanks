"""What our line of raptors hands down from one tank to the next. The first is riveted and has
none of it yet; the second brings the sloping hull and the large wheels, the third is
cast round ahead, and the last folds its bow into a beak, on smaller wheels with rollers."""

import numpy as np

import mu_line as mu
import parts
from byhand import SHAPED, dished, few, frame, on, plates, toothed, turn
from parts import DARK, GLASS, PAINT, RUST, STEEL
from shapes import TAU, box, drum, join, lathe, move, panel, pipe, rod

LINK, TYRE = (0.21, 0.18, 0.155), (0.10, 0.10, 0.10)


def road(wheel, x, sides, outer, count=8):
    """A road wheel: a shallow dish with ribs, like a tail spread out."""
    r, w = wheel.radius, wheel.width
    rim = r * 0.88
    tyre = lathe([(x, rim), (x, r * 0.985), (x + w * 0.06, r), (x + w * 0.94, r), (x + w, r * 0.985), (x + w, rim)], "x", sides)
    if not outer:
        return [(tyre, TYRE, "rubber"), (drum(rim, x, x + w * 0.9, "x", sides), PAINT, "paint")]
    face, hub = x + w * 0.72, x + w * 1.02
    dish = lathe([(x, 0), (x, rim), (x + w * 0.97, rim), (x + w * 0.95, rim * 0.93), (face, rim * 0.86), (face, r * 0.30), (hub, r * 0.24), (hub + 0.02, r * 0.17), (hub + 0.02, 0)], "x", sides)
    ribs = []
    for k in range(count):
        rib = panel([(face - 0.01, r * 0.24, 0.011), (hub - 0.02, r * 0.24, 0.011), (x + w * 0.86, rim * 0.90, 0.011), (face - 0.01, rim * 0.90, 0.011)], 0.022)
        ribs.append(move(rib, frame((0, 0, 0), turn(x=360 / count * k))))
    nut = drum(r * 0.07, hub + 0.02, hub + 0.035, "x", 6)
    return [(tyre, TYRE, "rubber"), (join(dish, *ribs), PAINT, "paint"), (nut, STEEL, "metal")]


def plain(wheel, x, sides, outer):
    """The same without ribs, bolts round its rim."""
    r, w = wheel.radius, wheel.width
    out = road(wheel, x, sides, outer, 0)
    if outer:
        out.append((join(*[move(box((x + w * 0.70, -0.014, -0.014), (x + w * 0.76, 0.014, 0.014)), frame((0, r * 0.42 * np.cos(a), r * 0.42 * np.sin(a)))) for a in np.arange(8) / 8 * TAU]), PAINT, "paint"))
    return out


def wheels(sides=24, face=road):
    SHAPED.update({"rp-road": few(face, sides), "rp-roll": few(dished(True, 0), 10), "rp-idle": few(dished(False, 6, 0.28, ((0.86, 0.9), (0.76, 0.4), (0.4, 0.5)), PAINT), 16), "rp-drive": toothed(5, 0.13, 0.54)})


class Hull:
    """The measures of a hull. `tub` and `out` are half its width between and over the belts,
    `low`, `beak`, `shelf` and `deck` heights from below up, `lean` how far the bow runs back for
    each metre it rises, `sweep` for each metre from the middle."""

    def __init__(self, tub, out, low, beak, shelf, deck, nose, tail, lean=2.0, sweep=0.35, flank=0.42):
        self.tub, self.out, self.low, self.beak, self.shelf, self.deck, self.nose, self.tail, self.lean, self.sweep = tub, out, low, beak, shelf, deck, nose, tail, lean, sweep
        self.top = out - (deck - shelf) * flank  # Half the width of the deck.

    def bow(self, x, y):
        """How far ahead the beak's upper plates are."""
        return self.nose - self.sweep * abs(x) - self.lean * (y - self.beak)

    def shape(self, d, skin):
        around = lambda half, y: [(x, y, z) for z, x in half] + [(-x, y, z) for z, x in half[:0:-1]]  # noqa: E731
        t, o, w = self.tub, self.out, self.top
        under = 1.05 * (self.beak - self.low)
        d.loft("hull", [around([(self.nose - under, 0), (self.nose - under - self.sweep * t, t), (self.tail + 0.42, t)], self.low),
                        around([(self.nose, 0), (self.bow(t, self.beak), t), (self.tail + 0.02, t)], self.beak),
                        around([(self.bow(0, self.shelf), 0), (self.bow(t, self.shelf), t), (self.tail, t)], self.shelf)], skin)
        a, cut = t * 0.86, 0.62 * (o - t)
        self.corner = np.array([(t + o) / 2, self.shelf, self.bow(t, self.shelf) - cut / 2]), np.array([(a + w) / 2, self.deck, self.bow(a, self.deck) - (w - a) * 0.31])
        d.loft("hull", [around([(self.bow(0, self.shelf), 0), (self.bow(t, self.shelf), t), (self.bow(t, self.shelf) - cut, o), (self.tail + 0.06, o), (self.tail, t)], self.shelf),
                        around([(self.bow(0, self.deck), 0), (self.bow(a, self.deck), a), (self.bow(a, self.deck) - (w - a) * 0.62, w), (self.tail + 0.34, w), (self.tail + 0.30, a)], self.deck)], skin)
        # Welds along the beak's edge and where its plates meet the roof.
        if not self.sweep:
            return
        edge = [(0, y, self.bow(0, y) + 0.004) for y in (self.beak, self.deck)]
        d.add("hull", pipe(edge, 0.016, 5), pipe([(-t, self.beak, self.bow(t, self.beak)), (0, self.beak, self.nose), (t, self.beak, self.bow(t, self.beak))], 0.014, 5))

    def spot(self, d, x, z, node="hull", sink=0.0):
        return d.seat(node, (x, 5, z), (0, -1, 0), sink=sink)

    def wings(self, d, front, rear, edge=0.05, over=0.05):
        """Thin guards with ends that are folded down, a gusset at each fold."""
        y, x0, x1 = self.shelf - 0.012, self.tub, self.out + over
        line = [(rear - 0.24, y - 0.24), (rear, y), (front, y), (front + 0.26, y - 0.13), (front + 0.34, y - 0.30)]
        for s in (-1, 1):
            a, b = mu.span(s, x0, x1)
            for (z, p), (w, q) in zip(line, line[1:]):
                d.add("hull", panel([(a, p, z), (a, q, w), (b, q, w), (b, p, z)], 0.010), panel([(s * x1, p - edge, z), (s * x1, p, z), (s * x1, q, w), (s * x1, q - edge, w)][::-s], 0.010))
            x = s * (x0 + x1) / 2
            for e in (-0.10, 0.10):  # Ribs pressed into the front part.
                d.add("hull", pipe([(x + e, y + 0.004, front - 0.25), (x + e, y + 0.004, front), (x + e, y - 0.126, front + 0.26)], 0.012, 4))

    def lamps(self, d, radius=0.075):
        """One lamp a side on the cut corner, two bent bars before it."""
        for s in (-1, 1):
            low, high = self.corner
            p = low + (high - low) * 0.20
            at = frame((s * p[0], p[1] - 0.01, p[2] + 0.13))
            d.model("hull", parts.headlight(radius, 0.115), at)
            d.add("hull", *[move(pipe([(x, 0.0, -0.10), (x, 0.0, 0.10), (x, 0.17, 0.12), (x, 0.24, 0.0), (x, 0.22, -0.13)], 0.009, 4), at) for x in (-0.10, 0.10)], move(box((-0.12, -0.012, -0.14), (0.12, 0.004, 0.12)), at))

    def driver(self, d, x, z):
        """A hatch that swings aside, with three periscopes ahead of it."""
        y = self.deck
        d.add("hull", *[move(q, frame((x, y, z))) for q in (box((-0.24, 0, -0.19), (0.24, 0.03, 0.19), 0.93), box((-0.20, 0.0, -0.25), (-0.08, 0.05, -0.16)), move(mu.grip(0.08, 0.04, 0.008), frame((0.05, 0.028, -0.06))))])
        for k, a in ((-0.20, 24), (0.0, 0), (0.20, -24)):
            here = frame((x + k, y, z + 0.25 - abs(k) * 0.22), turn(y=-a))
            d.add("hull", move(box((-0.075, 0, -0.045), (0.075, 0.075, 0.045), 0.88), here))
            d.model("hull", [(box((-0.055, 0.028, 0.040), (0.055, 0.058, 0.0475)), GLASS, "glass")], here)
        d.optic("hull", frame((x, y + 0.05, z + 0.28)))

    def eyes(self, d, scale=0.8, red=None):
        """Eyes to tow it by, ahead and behind, and lamps behind at x = `red`."""
        n = np.array([self.sweep, 0, 1.0])
        for s in (-1, 1):
            x = self.tub * 0.62
            d.model("hull", parts.tow_loop(0.08), on((s * x, self.beak - 0.05, self.bow(x, self.beak) - 0.07), (0, 1, 0), n * [s, 1, 1]), scale)
            d.add("hull", box((s * x - 0.07, self.beak - 0.14, self.bow(x, self.beak) - 0.24), (s * x + 0.07, self.beak + 0.02, self.bow(x, self.beak) - 0.03)))
            d.model("hull", parts.tow_loop(0.08), frame((s * x, self.beak - 0.04, self.tail + 0.02), turn(y=180)), scale)
            seat = d.seat("hull", (s * (red or self.tub + 0.08), (self.shelf + self.deck) / 2, self.tail - 2), (0, 0, 1), (0, 1, 0))
            d.model("hull", parts.tail_light(), seat @ frame((0, 0, 0), turn(x=-90)), 0.9)

    def engine(self, d, front, wide=0.30, tails=True):
        """Grilles on the deck, and fishtails that come out behind or a grille there instead."""
        y, back = self.deck, self.tail + 0.42
        d.add("hull", box((-self.tub * 0.86, y, back), (self.tub * 0.86, y + 0.022, front)))
        for s in (-1, 1):
            d.model("hull", parts.slats(wide, (front - back) * 0.42, -(front - back) * 0.42, 0.030, 11), frame((s * self.tub * 0.45, y + 0.020, (front + back) / 2)))
            if not tails:
                continue
            seat = d.seat("hull", (s * self.tub * 0.42, (self.shelf + self.deck) / 2 + 0.03, self.tail - 2), (0, 0, 1), (0, 1, 0))
            d.add("hull", move(lathe([(0, 0), (0, 0.5), (0.03, 0.62), (0.10, 1.0), (0.10, 0.88), (0.05, 0.6), (0.05, 0)], "y", 12), seat, (0.15, 1, 0.05)), colour=RUST, material="metal")
        d.bolts("hull", *[(x, y + 0.022, z) for x in (-self.tub * 0.82, 0, self.tub * 0.82) for z in np.linspace(back + 0.05, front - 0.05, 4)], size=0.014, high=0.01)

    def links(self, d, side, places, long=0.16):
        """Spare links hung on the sloping flank."""
        for z in places:
            seat = d.seat("hull", (side * 5, (self.shelf + self.deck) / 2, z), (-side, 0, 0), (0, 1, 0))
            d.add("hull", move(box((-long / 2 + 0.008, 0, -0.13), (long / 2 - 0.008, 0.045, 0.13), 0.94), seat), move(box((-0.02, 0.04, -0.04), (0.02, 0.095, 0.04), 0.5), seat), colour=LINK, material="metal")

    def case(self, d, side, low, high, deep=0.17):
        """A flat case on the flank, its lid on top with two clasps."""
        y, x = self.shelf + 0.01, side * (self.out + 0.03)
        a, b = mu.span(side, self.top - 0.05, self.out + 0.03)
        d.add("hull", box((a, y, low), (b, y + deep, high)), box((a - 0.01, y + deep, low - 0.012), (b + 0.01, y + deep + 0.02, high + 0.012)), *[box((min(x, x + side * 0.014), y + deep - 0.05, z - 0.02), (max(x, x + side * 0.014), y + deep + 0.02, z + 0.02)) for z in (low + (high - low) * 0.25, low + (high - low) * 0.75)])

    def rope(self, d, side, front, back):
        """The towing cable along the flank."""
        y = lambda t: self.shelf + (self.deck - self.shelf) * t  # noqa: E731
        points = [d.hit("hull", (side * 5, y(t), z), (-side, 0, 0))[0] + [side * 0.02, 0, 0] for z, t in ((front, 0.72), (front - 0.3, 0.45), ((front + back) / 2, 0.40), (back + 0.3, 0.45), (back, 0.72))]
        d.model("hull", parts.cable(points, 0.016), np.eye(4))

    def run(self, d, wide, thick, road, radius, idle, drive, slack=0.03, rollers=()):
        """Wheels at `road` along the belt; `idle` and `drive` are (y, z, radius), `rollers` (y, z).
        Arms behind the wheels."""
        inner = self.tub + 0.07
        d.running(self.tub, inner, wide, thick, 0.14, [("rp-idle", *idle, [(0.05, wide * 0.68)]), ("rp-drive", *drive, [(0.04, wide * 0.76)]), *[("rp-road", radius + thick, z, radius, [(0.04, wide * 0.80)]) for z in road], *[("rp-roll", y, z, 0.085, [(0.05, wide * 0.55)], True) for y, z in rollers]], slack=slack)
        for s in (-1, 1):
            for z in road:
                d.add("hull", rod((s * (self.tub + 0.03), radius + thick, z), (s * (self.tub + 0.03), self.low + 0.10, z + radius * 0.85), 0.045, 6), move(drum(0.075, 0, 0.055, "x", 8), frame((s * self.tub if s > 0 else -self.tub - 0.055, self.low + 0.10, z + radius * 0.85))))
            for z in (road[0], road[-1]):  # Dampers at both ends.
                d.add("hull", rod((s * (self.tub + 0.035), self.shelf - 0.06, z - radius * 0.7), (s * (self.tub + 0.035), radius + thick + 0.05, z), 0.030, 6))


def turret(d, z, deck, radius, half, roof, high, thick):
    """Welded walls on a ring of `radius` at `z`. `half` is the right side's outline where the
    turret is widest, `roof` its outline on top, both as (z from the ring, x) from ahead to
    behind. Below its widest line the turret draws in to the ring, so that the tail overhangs."""
    y = deck + 0.02
    around = lambda side, h: [(x, h, z + q) for q, x in side] + [(-x, h, z + q) for q, x in side[::-1]]  # noqa: E731
    foot = [(max(q * 0.92, -radius), x * 0.90) for q, x in half]
    d.loft("turret-0", [around(foot, y), around(half, y + high * 0.24), around(roof, y + high)], thick)
    d.add("turret-0", move(lathe([(-0.03, 0), (-0.03, radius), (0.03, radius), (0.03, 0)], "y", 28), frame((0, deck, z))))
    d.turret((0, deck, z), radius * 2)


def mantlet(d, pivot, reach, wide, high, thick):
    """A cast block before the turret's face, round at its corners, that narrows to the gun.
    `reach` is how far from the pin its back and its front are."""
    back, front = reach
    a = np.radians(np.arange(12) * 30 + 15)
    out = lambda k: (np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.55 * wide * k, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.55 * high * k)  # noqa: E731
    rings = []
    for t, k in ((0.0, 1.0), (0.45, 0.97), (0.72, 0.80), (1.0, 0.46)):
        x, y = out(k)
        rings.append([(p, pivot[1] + q, pivot[2] + back + (front - back) * t) for p, q in zip(x, y)])
    d.loft("gun-0", rings, thick, base=False, smooth=40)


def rolled(d, pivot, wide, radius, front, thick):
    """A mantlet rolled from one plate: part of a drum across the turret, a sleeve before it."""
    arc = [(radius * np.sin(a), radius * np.cos(a)) for a in np.radians(np.linspace(-105, 105, 10))]
    d.loft("gun-0", [[(x, pivot[1] + y, pivot[2] + z) for y, z in arc] for x in (-wide, wide)], thick, base=False, smooth=40)
    d.add("gun-0", move(lathe([(radius * 0.8, 0), (radius * 0.8, front[1] * 1.45), (front[0] - 0.03, front[1] * 1.3), (front[0], front[1] * 1.05), (front[0], 0)], "z", 14), frame(pivot)))


def roundel(d, y, z, size):
    """The roundel on both flanks of the turret."""
    for s in (-1, 1):
        at, n = d.hit("turret-0", (s * 3, y, z), (-s, 0, 0))
        d.paste("turret-0", "czech_round", at + n * 0.006, (size, size), n)


def coaxial(d, pivot, x, y, start, end):
    """A machine gun in the mantlet, right of the gun, that turns about the same pin."""
    n = len(d.guns)
    d.small(pivot, 0, (x, y, end), d.guns[0].pitch, charge=35)
    at = frame(np.array(pivot) + [x, y, 0])
    d.add(f"gun-{n}", move(rod((0, 0, start - 0.05), (0, 0, end), 0.013, 6), at), move(rod((0, 0, start - 0.05), (0, 0, start + (end - start) * 0.55), 0.024, 8), at), colour=DARK, material="metal")


def muzzle(d, pivot, end, radius, slots=2):
    """A brake with slots on both sides, before `end`."""
    for k in range(slots):
        z = pivot[2] + end - radius * 1.5 - k * radius * 2.6
        d.dark("gun-0", *[move(box((-0.004, -radius * 0.55, -radius * 0.75), (0.004, radius * 0.55, radius * 0.75)), frame((s * radius * 1.0, pivot[1], z))) for s in (-1, 1)])


def scope(d, x, y, z, k=1.0):
    """A sight's head on the roof, looking ahead."""
    d.add("turret-0", box((x - 0.09 * k, y - 0.02, z - 0.10 * k), (x + 0.09 * k, y + 0.12 * k, z + 0.08 * k), 0.88))
    d.model("turret-0", [(box((x - 0.06 * k, y + 0.035 * k, z + 0.066 * k), (x + 0.06 * k, y + 0.09 * k, z + 0.082 * k)), GLASS, "glass")], np.eye(4))


def lift(d, places, scale=0.07):
    for x, y, z in places:
        for s in (-1, 1):
            d.add("turret-0", pipe([(s * x, y - 0.02, z - scale), (s * x, y + scale, z - scale * 0.6), (s * x, y + scale, z + scale * 0.6), (s * x, y - 0.02, z + scale)], 0.014, 5))
