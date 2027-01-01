"""The hull of the M10 by its published measures: 5.97 m long, 3.05 m wide, belts 2.11 m apart, 3.73 m of
them on the ground, 0.43 m clear below, a ring of 1.75 m. Plates lean 55 degrees ahead and 38 at the sides."""
import numpy as np
import mu_line as mu
import parts
import raptor_line as rp
from byhand import SHAPED, few, frame, on, plates, spoked, toothed, turn
from parts import DARK, RUST, STEEL
from shapes import box, drum, lathe, move, panel, pipe, rod

ROAD = (1.866, 1.134, 0.366, -0.366, -1.134, -1.866)


class M10(rp.Hull):
    def __init__(self):
        super().__init__(0.81, 1.525, 0.43, 1.10, 1.10, 1.73, 2.72, -3.0, 1.428, 0.0, 0.78)
        self.back = -2.56  # Where the deck ends.

    def shape(self, d):
        t, o, w, lo, y, top = self.tub, self.out, self.top, self.low, self.shelf, self.deck
        # The lower hull is a box, its rear plate upright.
        side = [(2.30, lo), (2.30, y), (-2.66, y), (-2.66, lo + 0.14), (-2.50, lo)]
        d.loft("hull", [[(x, h, z) for z, h in side] for x in (-t, t)], plates(25, 25, 25, 10, 12))
        # The final drive's housing, cast round in three pieces that are bolted together.
        arc = [(2.72, y)] + [(2.60 + 0.36 * np.cos(a), 0.79 + 0.36 * np.sin(a)) for a in np.radians((42, 20, 0, -22, -45, -68, -90))] + [(2.28, lo), (2.28, y)]
        d.loft("hull", [[(x, h, z) for z, h in arc] for x in (-t, t)], 51, smooth=30)
        for x in (-0.27, 0.27):
            d.loft("hull", [[(x + e, 0.79 + (h - 0.79) * 1.06, 2.56 + (z - 2.56) * 1.085) for z, h in arc[1:8]] + [(x + e, 0.6, 2.5), (x + e, 0.9, 2.5)] for e in (-0.035, 0.035)], 51, base=False)
            for (z, h) in arc[1:8]:
                for s in (-1, 1):
                    d.bolts("hull", (x + s * 0.035, 0.79 + (h - 0.79) * 1.01, 2.56 + (z - 2.56) * 1.03), size=0.019, high=0.016, out=(s, 0, 0))
        d.add("hull", box((-t, y - 0.045, 2.66), (t, y + 0.012, 2.80)))
        d.bolts("hull", *[(x, y + 0.012, 2.76) for x in np.linspace(-t + 0.06, t - 0.06, 15)], size=0.018, high=0.016)
        ring = lambda x, h, f, r: [(x, h, f), (x, h, r), (-x, h, r), (-x, h, f)]  # noqa: E731
        front = self.bow(0, top)
        d.loft("hull", [ring(o, y, self.nose, self.tail), ring(w, top, front, self.back)], plates(38, 19, 19, 19, 12))
        self.front = front
        for s in (-1, 1):  # A strip along the lower edge with holes for the sand shields; short guards ahead.
            a, b = mu.span(s, o - 0.012, o)
            d.add("hull", box((a, y - 0.07, self.tail + 0.10), (b, y, self.nose - 0.06)))
            d.bolts("hull", *[(s * o, y - 0.035, z) for z in np.arange(-2.8, 2.6, 0.30)], size=0.012, high=0.008, out=(s, 0, 0))
            a, b = mu.span(s, t, o)
            d.add("hull", panel([(a, y, 2.66), (a, y - 0.02, 2.84), (b, y - 0.02, 2.84), (b, y, 2.66)], 0.010), panel([(a, y - 0.02, 2.84), (a, y - 0.15, 2.94), (b, y - 0.15, 2.94), (b, y - 0.02, 2.84)], 0.010))

    def flank(self, d, s, y, z):
        return d.seat("hull", (s * 5, y, z), (-s, 0, 0), (0, 1, 0))

    def fit(self, d):
        """Bosses for more armour, two men's hatches, lamps, tools, grouser racks and the engine's doors."""
        for s in (-1, 1):
            for y in (1.24, 1.58):  # The bosses everyone knows it by.
                for z in (1.50, 0.85, 0.20, -0.45, -1.10, -1.75, -2.35):
                    if y < 1.5 or z < 1.3:
                        d.add("hull", move(lathe([(0, 0), (0, 0.042), (0.035, 0.036), (0.035, 0)], "y", 10), self.flank(d, s, y, z)))
        n = np.array([0, np.sin(np.radians(55)), np.cos(np.radians(55))])
        for x in (-0.95, -0.32, 0.32, 0.95):
            for y in (1.22, 1.50):
                d.add("hull", move(lathe([(0, 0), (0, 0.042), (0.035, 0.036), (0.035, 0)], "y", 10), on((x, y, self.bow(0, y)), n, (0, 1, 0))))
        for s in (-1, 1):
            self.driver(d, s * 0.47, self.front - 0.30)
            y = 1.32
            base = frame((s * 1.10, y - 0.01, self.bow(0, y) + 0.01))
            d.model("hull", parts.headlight(0.075, 0.12), base)
            d.add("hull", *[move(pipe([(k, -0.09, 0.14), (k, 0.18, 0.13), (k, 0.24, 0.02), (k, 0.16, -0.20)], 0.010, 4), base) for k in (-0.10, 0.10)], move(pipe([(-0.10, 0.18, 0.13), (0.10, 0.18, 0.13)], 0.010, 4), base))
            d.model("hull", parts.tow_loop(0.085), frame((s * 0.58, 0.72, 2.945)), 1.0)
            d.model("hull", parts.tow_loop(0.085), frame((s * 0.58, 0.66, -2.67), turn(y=180)), 1.0)
            seat = d.seat("hull", (s * 1.12, 1.45, -5), (0, 0, 1), (0, 1, 0))
            d.model("hull", parts.tail_light(), seat @ frame((0, 0, 0), turn(x=-90)), 0.9)
        # The lifting ring and the gun's rest on the bow.
        d.add("hull", *[rod((x, 1.44, self.bow(0, 1.44)), (0, 1.72, self.bow(0, 1.44) + 0.10), 0.018, 6) for x in (-0.16, 0.16)], move(pipe([(-0.10, 0.10, 0), (-0.085, 0.02, 0), (0, -0.02, 0), (0.085, 0.02, 0), (0.10, 0.10, 0)], 0.018, 6), frame((0, 1.72, self.bow(0, 1.44) + 0.10))))
        # The deck over the two Diesels: a raised frame, doors of slats, filler caps.
        y = self.deck
        d.add("hull", box((-0.80, y, self.back + 0.06), (0.80, y + 0.020, -1.18)))
        for s in (-1, 1):
            d.model("hull", parts.slats(0.33, 0.56, -0.56, 0.030, 15), frame((s * 0.39, y + 0.018, -1.86)))
            d.model("hull", parts.filler(0.085, 0.035), frame((s * 0.90, y, -1.05)))
            d.add("hull", move(mu.grip(0.08, 0.04, 0.008), frame((s * 0.39, y + 0.02, -1.24))))
        d.bolts("hull", *[(x, y + 0.02, z) for x in (-0.77, 0.77) for z in np.linspace(-2.44, -1.24, 7)], size=0.014, high=0.010)
        # Exhausts below the overhang, a deflector's lip, the sledge and crank on the rear plate.
        for s in (-1, 1):
            d.add("hull", pipe([(s * 0.42, 0.98, -2.60), (s * 0.42, 0.98, -2.78), (s * 0.42, 0.90, -2.92)], 0.055, 9), colour=RUST, material="metal")
        d.add("hull", panel([(-0.70, 1.10, -2.98), (0.70, 1.10, -2.98), (0.70, 0.98, -3.03), (-0.70, 0.98, -3.03)], 0.010))
        rear = lambda x, h: d.seat("hull", (x, h, -5), (0, 0, 1), (0, 1, 0))  # noqa: E731
        for a, b in (((-0.62, 1.30), (0.62, 1.30)), ((-0.55, 1.56), (0.45, 1.56))):
            p, q = (rear(*c)[:3, 3] + [0, 0.02, -0.03] for c in (a, b))
            d.add("hull", rod(p, q, 0.018, 6), colour=(0.36, 0.26, 0.15))
            d.add("hull", move(box((-0.05, -0.07, -0.04), (0.05, 0.07, 0.04)), frame(p)), colour=DARK, material="metal")
            d.add("hull", *[move(box((-0.02, -0.03, -0.02), (0.02, 0.03, 0.05)), frame(p + (q - p) * k)) for k in (0.3, 0.8)])
        for s in (-1, 1):  # Grousers in racks along the sides, as on the later ones.
            for z in np.arange(-1.06, -0.50, 0.085):
                d.add("hull", move(box((-0.030, 0.0, -0.11), (0.030, 0.045, 0.11), 0.8), self.flank(d, s, 1.41, z)), colour=rp.LINK, material="metal")
            for y in (1.33, 1.49):
                a, b = (self.flank(d, s, y, z)[:3, 3] + [s * 0.035, 0.03, 0] for z in (-0.44, -1.12))
                d.add("hull", rod(a, b, 0.012, 5))

    def gear(self, d):
        """Three bogies a side with volute springs, drive ahead, rollers on arms that trail."""
        SHAPED.update({"m10-road": few(spoked(5, True, 0.20), 20), "m10-drive": toothed(6, 0.13, 0.55, squash=1.3), "m10-idle": spoked(6, False, 0.17),
                       "m10-roll": lambda w, x, s, o: [(drum(w.radius, x, x + w.width, "x", 12), (0.20, 0.18, 0.16), "metal")]})
        t, thick, r = self.tub, 0.065, 0.254
        mid = (1.50, 0.0, -1.50)
        d.running(t, 0.845, 0.42, thick, 0.152, [("m10-drive", 0.71, 2.47, 0.315, [(0.05, 0.32)]), ("m10-idle", 0.62, -2.42, 0.28, [(0.09, 0.24)]), *[("m10-road", r + thick, z, r, [(0.10, 0.22)]) for z in ROAD], *[("m10-roll", 0.935, z - 0.20, 0.065, [(0.09, 0.24)], True) for z in mid]], slack=0.035)
        for z in mid:
            for s in (-1, 1):
                x = lambda a: s * (t + a)  # noqa: E731, B023
                b = lambda x0, x1, y0, y1, z0, z1, k=1.0: box((min(x(x0), x(x1)), y0, z + z0), (max(x(x0), x(x1)), y1, z + z1), k)  # noqa: E731, B023
                d.add("hull", b(0.0, 0.04, 0.46, 0.90, -0.27, 0.27))
                d.bolts("hull", *[(x(0.04), y, z + q) for y in (0.52, 0.66, 0.80) for q in (-0.23, 0.23)], size=0.020, high=0.016, out=(s, 0, 0))
                case = [(-0.20, 0.80), (0.20, 0.80), (0.17, 0.52), (0.10, 0.40), (-0.10, 0.40), (-0.17, 0.52)]  # The casting that holds the springs.
                d.loft("hull", [[(x(a), y, z + q) for q, y in case] for a in (0.03, 0.385)], 20, base=False)
                for q in (-0.095, 0.095):  # Two volutes show through its face.
                    d.add("hull", move(lathe([(-0.10, 0), (-0.10, 0.068), (-0.03, 0.060), (0.04, 0.050), (0.10, 0.040), (0.10, 0)], "y", 10), frame((x(0.375), 0.645, z + q))), colour=STEEL, material="metal")
                d.add("hull", b(0.385, 0.425, 0.755, 0.80, -0.20, 0.20), b(0.385, 0.425, 0.50, 0.545, -0.17, 0.17), *[b(0.385, 0.42, 0.50, 0.80, q - 0.018, q + 0.018) for q in (-0.18, 0.0, 0.18)])
                for w in (-1, 1):  # Arms from the middle to the wheels' axles, either side of them.
                    arm = [(w * 0.03, 0.50), (w * 0.15, 0.50), (w * 0.40, 0.37), (w * 0.43, 0.31), (w * 0.37, 0.265), (w * 0.10, 0.37), (w * 0.03, 0.40)]
                    for a in (0.105, 0.400):
                        face = [(x(a), y, z + q) for q, y in arm]
                        n = np.cross(np.subtract(face[1], face[0]), np.subtract(face[2], face[0]))[0]
                        d.add("hull", panel(face if n * s > 0 else face[::-1], 0.035))
                    d.add("hull", move(drum(0.045, 0.0, 0.03, "x", 8), frame((x(0.415) if s > 0 else x(0.445), r + thick, z + w * 0.366))))
                d.add("hull", b(0.16, 0.24, 0.80, 0.90, -0.24, 0.02), b(0.10, 0.36, 0.87, 0.945, 0.06, 0.24, 0.8))
