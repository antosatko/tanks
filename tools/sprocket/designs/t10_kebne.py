"""Kebne: our own idea of a Swedish answer to the joint project of 1950, for a crew that stays
inside for two days in the cold. One flat plate as wide as the tank is its whole front, over the
tracks too. The turret is in two pieces, as the Swedes themselves drew one: its cast front stands
still, its middle and its tail rock with the gun, a loading machine and drums that clean the air."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
import tvp_line as tvp
from byhand import SHAPED, Design, few, frame, holed, plates, turn
from parts import DARK, GLASS
from shapes import box, drum, lathe, move, panel, pipe, rod


class Wide(rp.Hull):
    """A tub between the tracks under a lid that reaches over them, all one wedge ahead."""

    def shape(self, d, skin):
        t, o, low, sh, deck = self.tub, self.out, self.low, self.shelf, self.deck
        d.ribs("hull", [(self.nose - 0.10, [(t * 0.94, sh - 0.10), (t, sh - 0.06), (t, sh)]), (self.nose - 0.78, [(t * 0.80, low), (t, low + 0.14), (t, sh)]), (self.tail + 0.55, [(t * 0.80, low), (t, low + 0.14), (t, sh)]), (self.tail, [(t * 0.94, sh - 0.22), (t, sh - 0.12), (t, sh)])], skin)
        back = self.nose - self.lean * (deck - sh - 0.06)
        side = lambda y1, y2, k=1.0, w=0.0: [(o * k - 0.03, y1), (o * k, y1 + (y2 - y1) * 0.35), (o * k - w, y2)]  # noqa: E731
        d.ribs("hull", [(self.nose, side(sh - 0.01, sh + 0.06, 0.80)), (self.nose - 0.34, side(sh - 0.02, sh + 0.06 + 0.34 / self.lean, 1.0, 0.03)), (back, side(sh, deck, 1.0, 0.16)), (self.tail + 0.50, side(sh, deck, 1.0, 0.16)), (self.tail - 0.02, side(sh, deck - 0.12, 0.96, 0.12))], skin)

    def bow(self, x, y):
        return self.nose - self.lean * max(0.0, y - self.shelf - 0.06) if y > self.shelf else self.nose - 0.12


def build():
    rp.wheels(20)
    SHAPED.update({"rp-road": few(holed(8, 0.085, 0.62, hub=0.34, bolts=0), 20)})
    d = Design("t10-kebne", "Kebne", 10, 39800, {"cylinders": 16, "cylinderDisplacement": 1.85, "tech": 1.0, "targetMaxRPM": 2500})
    h = Wide(0.88, 1.52, 0.44, 0.92, 1.02, 1.42, 3.36, -3.30, 3.0, 0.0)
    h.shape(d, plates(120, 60, 45, 30, 20))
    n = np.array([0, 1.0, 1 / h.lean])
    glacis = lambda x, z: tvp.roof(d, x, z, "hull")  # noqa: E731
    for s in (-1, 1):
        d.model("hull", parts.tow_loop(0.08), frame((s * 0.62, 0.93, h.nose - 0.12)), 1.05)
        d.model("hull", parts.tow_loop(0.08), frame((s * 0.62, 0.90, h.tail), turn(y=180)), 1.05)
        d.model("hull", parts.tail_light(), frame((s * 1.18, 1.22, h.tail - 0.02), turn(y=180)), 1.0)
        # Two lamps a side behind a bent bar, one of them masked.
        for k, r in ((1.02, 0.085), (1.24, 0.065)):
            d.model("hull", parts.headlight(r, 0.115), frame(glacis(s * k, 2.88)[:3, 3]))
        d.add("hull", pipe([glacis(s * 0.88, 3.06)[:3, 3], glacis(s * 0.88, 2.98)[:3, 3] + [0, 0.20, 0], glacis(s * 1.38, 2.98)[:3, 3] + [0, 0.20, 0], glacis(s * 1.38, 3.06)[:3, 3]], 0.013, 5))
        # Mud flaps ahead of the tracks, under the plate.
        a, b = mu.span(s, h.tub + 0.04, h.out - 0.06)
        d.add("hull", box((a, 0.80, h.nose - 0.36), (b, 1.02, h.nose - 0.345)), colour=(0.10, 0.10, 0.10), material="rubber")
    # Cleats for ice, in two racks on the bow: they save hanging them on the turret.
    for s in (-1, 1):
        for k in range(5):
            at = glacis(s * (0.22 + 0.105 * k), 2.86)
            d.add("hull", move(box((-0.036, 0, -0.17), (0.036, 0.030, 0.17)), at), move(box((-0.010, 0.03, -0.16), (0.010, 0.075, 0.16), 0.8), at), colour=rp.LINK, material="metal")
        d.add("hull", *[pipe([glacis(s * x, q)[:3, 3] + n * 0.05 for x in (0.16, 0.70)], 0.012, 5) for q in (2.76, 2.96)])
    d.add("hull", *[panel([(x0, h.shelf + 0.05 + (h.nose - z0) / h.lean, z0), (x1, h.shelf + 0.05 + (h.nose - z1) / h.lean, z1), (x1, h.shelf + 0.13 + (h.nose - z1) / h.lean, z1 + 0.02), (x0, h.shelf + 0.13 + (h.nose - z0) / h.lean, z0 + 0.02)], 0.016) for x0, z0, x1, z1 in ((-1.24, 2.42, 0, 2.60), (0, 2.60, 1.24, 2.42))])
    d.bolts("hull", *[glacis(x, 3.18)[:3, 3] for x in np.linspace(-1.12, 1.12, 13)], size=0.018, high=0.016, out=n)
    # The driver lies back in the middle; his hatch and episcopes are flush with the roof.
    tvp.sliding_hatch(d, 0.0, h.deck, 1.72)
    d.model("hull", parts.travel_lock(), glacis(0.0, 2.24), 1.2)
    # The deck: two round fans and long grilles; the exhaust warms the crew before it leaves.
    for s in (-1, 1):
        d.model("hull", parts.round_vent(), frame((s * 0.50, h.deck, -2.28)), 0.92)
        d.model("hull", parts.slats(0.17, 0.52, -0.52, 0.030, 11), frame((s * 1.12, h.deck, -2.15)))
    d.model("hull", parts.slats(0.62, 0.12, -0.12, 0.032, 4), frame((0, h.deck, -1.62)))
    d.add("hull", move(lathe([(-0.34, 0), (-0.34, 0.09), (-0.30, 0.11), (0.30, 0.11), (0.34, 0.09), (0.34, 0)], "x", 14), frame((0.0, 1.16, h.tail - 0.10))), pipe([(0.32, 1.16, h.tail - 0.10), (0.46, 1.16, h.tail - 0.10), (0.46, 1.30, h.tail - 0.16)], 0.045, 8), colour=parts.RUST, material="metal")
    tvp.candles(d, h.tail - 0.04, 0.80, 1.12, 3)
    # Skirts: hollow boxes over the wheels that hold kit, their lids along the top.
    for s in (-1, 1):
        x = s * h.out
        for q0, q1 in ((2.52, 1.30), (1.27, 0.02), (-0.01, -1.26), (-1.29, -2.72)):
            f, r = (0.20 if q0 > 2 else 0), (0.20 if q1 < -2 else 0)
            d.loft("hull", [[(k, 1.10, q0), (k, 0.80, q0 - f * 0.6), (k, 0.68, q0 - f), (k, 0.68, q1 + r), (k, 0.80, q1 + r * 0.6), (k, 1.10, q1)] for k in (x - s * 0.03, x + s * 0.028)], 10, base=False)
            d.add("hull", *[move(rod((x + s * 0.03, 1.08, k - 0.06), (x + s * 0.03, 1.08, k + 0.06), 0.016, 6), np.eye(4)) for k in (q0 - 0.25, q1 + 0.25)], *[box((min(x + s * 0.026, x + s * 0.034), 0.76, k - 0.02), (max(x + s * 0.026, x + s * 0.034), 1.02, k + 0.02)) for k in np.linspace(q0 - 0.32, q1 + 0.32, 3)])
    h.rope(d, 1, 0.9, -1.2)
    d.model("hull", parts.shovel_and_axe(), frame((-1.17, h.deck, 0.95)), 0.9)

    z, deck = 0.10, h.deck
    e = deck + 0.02
    # The turret is in two pieces. The front stands still: a deep cast face with two long cheeks.
    d.cast("turret-0", [(1.50 + z, e + 0.10, e + 0.24, e + 0.38, 0.42, 0.60, 0.40), (1.28 + z, e + 0.03, e + 0.22, e + 0.54, 0.62, 0.86, 0.52), (0.90 + z, e, e + 0.21, e + 0.65, 0.78, 1.06, 0.66), (0.35 + z, e, e + 0.21, e + 0.70, 0.88, 1.18, 0.78), (-0.35 + z, e, e + 0.21, e + 0.68, 0.90, 1.19, 0.80), (-0.90 + z, e + 0.01, e + 0.21, e + 0.52, 0.80, 1.08, 0.74), (-1.12 + z, e + 0.04, e + 0.20, e + 0.36, 0.68, 0.94, 0.62)], plates(180, 90, 60, 30), count=18, bulge=(0.10, 0.90), belly=0.6)
    d.add("turret-0", move(lathe([(-0.02, 0), (-0.02, 0.98), (0.05, 0.98), (0.05, 0)], "y", 32), frame((0, deck, z))))
    d.turret((0, deck, z), 1.94)
    pivot, top = np.array([0, e + 0.42, z + 0.10]), e + 0.94
    # The gun: a sleeve against frost on its rear half, a fume bell, a plain mouth.
    d.gun(pivot, 0, 105, 900, [(1.55, 0.150), (1.80, 0.135), (1.84, 0.100), (3.10, 0.092), (3.12, 0.082), (3.66, 0.078), (3.74, 0.122), (4.22, 0.122), (4.32, 0.075), (5.82, 0.068), (5.84, 0.082), (5.94, 0.082)], (-6, 12))
    # The middle and the tail rock with the gun: a ridge between the cheeks that broadens behind them.
    w = 0.60
    d.ribs("gun-0", [(q + z, [(a, e + y0), (b, e + y1), (b * 0.98, e + y2 - 0.10), (b - 0.12, e + y2)]) for q, y0, y1, y2, a, b in ((1.66, 0.28, 0.34, 0.56, 0.20, 0.26), (1.30, 0.24, 0.32, 0.72, 0.34, 0.44), (0.80, 0.24, 0.34, 0.86, 0.48, w), (0.20, 0.24, 0.36, 0.94, 0.50, w), (-0.90, 0.26, 0.40, 0.94, 0.50, w), (-1.18, 0.36, 0.46, 0.92, 0.62, 0.84), (-1.95, 0.46, 0.54, 0.86, 0.60, 0.80), (-2.12, 0.50, 0.58, 0.82, 0.54, 0.72))], plates(170, 80, 55, 30), True, 0)
    at = lambda x, q: tvp.roof(d, x, z + q, "gun-0")  # noqa: E731
    # A collar round the barrel, rubber lips along the slot, bolts that hold the snout.
    d.loft("gun-0", [tvp.oval(a, b, pivot[1], pivot[2] + t, 0.75) for a, b, t in ((0.22, 0.140, 1.46), (0.235, 0.150, 1.62), (0.21, 0.145, 1.72), (0.155, 0.125, 1.80))], 150, base=False, smooth=45)
    for s in (-1, 1):
        lip = [d.hit("turret-0", (s * (w + 0.035), 5, z + q), (0, -1, 0))[0] + [0, 0.012, 0] for q in np.linspace(1.05, -0.86, 9)]
        d.add("turret-0", pipe(lip, 0.026, 5), colour=(0.09, 0.09, 0.09), material="rubber")
        d.add("gun-0", pipe([(s * (w - 0.12), e + y, z + q) for q, y in ((0.80, 0.862), (0.20, 0.942), (-0.90, 0.942))], 0.010, 4))
        d.bolts("gun-0", *[(s * (w * 0.985), e + 0.80, z + q) for q in np.linspace(0.45, -0.85, 8)], size=0.016, high=0.014, out=(s, 0, 0))
    d.add("gun-0", *[move(lathe([(k, 0), (k, 0.108), (k + 0.03, 0.108), (k + 0.03, 0)], "z", 14), frame(pivot)) for k in (2.10, 2.45, 2.80)], colour=DARK, material="metal")
    rp.coaxial(d, pivot, 0.19, 0.05, 1.50, 1.92)
    tvp.cupola(d, -0.27, top, z - 0.46, 0.28, 0.18, node="gun-0")
    mu.lid(d, "gun-0", 0.29, top, z - 0.40, 180, 0.22)
    d.model("gun-0", parts.ventilator(), at(0.02, -1.05), 0.8)
    q = at(-0.24, 0.12)[:3, 3]
    d.add("gun-0", box(q + [-0.13, -0.03, -0.13], q + [0.13, 0.16, 0.10], 0.88))
    d.model("gun-0", [(box(q + [-0.095, 0.045, 0.092], q + [0.095, 0.125, 0.106]), GLASS, "glass")], np.eye(4))
    # A thrower on each side: one looks ahead from the right cheek, one behind from the left.
    tvp.thrower(d, 0.86, z + 0.10, 35)
    tvp.thrower(d, -0.86, z - 0.20, 215)
    # The machine's doors in the roof of the tail, and the flap that cases leave by.
    for s in (-1, 1):
        q = at(s * 0.30, -1.62)
        d.add("gun-0", move(box((-0.25, -0.01, -0.28), (0.25, 0.022, 0.28), 0.985), q), move(mu.grip(0.09, 0.04, 0.008), q @ frame((0, 0.02, 0))))
        # Clean air: two drums of charcoal and cloth behind the tail, a pipe from each into it.
        c = np.array([s * 0.33, e + 0.70, z - 2.27])
        d.add("gun-0", move(lathe([(-0.24, 0), (-0.24, 0.12), (-0.21, 0.145), (0.21, 0.145), (0.24, 0.12), (0.24, 0)], "x", 16), frame(c)), *[move(lathe([(k - 0.016, 0), (k - 0.016, 0.152), (k + 0.016, 0.152), (k + 0.016, 0)], "x", 16), frame(c)) for k in (-0.13, 0.13)], pipe([c + [s * 0.02, 0.13, 0], c + [s * 0.02, 0.19, 0.10], c + [s * 0.02, 0.18, 0.26], c + [s * 0.02, 0.10, 0.34]], 0.040, 8))
        d.dark("gun-0", move(drum(0.085, s * 0.241 - 0.004, s * 0.241 + 0.004, "x", 12), frame(c)))
        d.add("gun-0", *[move(rod((s * 0.248, 0.095 * np.cos(a), 0.095 * np.sin(a)), (s * 0.248, -0.095 * np.cos(a), -0.095 * np.sin(a)), 0.007, 4), frame(c)) for a in (0, np.pi / 3, 2 * np.pi / 3)])
        # Suits in the left chest, masks and food in the right, both on the tail.
        tvp.chest(d, "gun-0", tvp.upright(tvp.flank(d, s, e + 0.66, z - 1.58, "gun-0"), s), (0.70, 0.32, 0.22), band=s < 0)
        tvp.plug(d, s, e + 0.40, z + 0.02)
        for k in range(3):
            seat = tvp.flank(d, s, e + 0.40, z + 0.86 - 0.13 * k)
            d.add("turret-0", move(lathe([(-0.09, 0), (-0.09, 0.043), (0.14, 0.043), (0.14, 0.033), (0.10, 0)], "y", 8), frame(seat[:3, 3] + [s * 0.05, 0.02, 0], turn(x=40, z=-28 * s))))
        tvp.lift_eye(d, tvp.roof(d, s * 0.80, z + 0.62), 0.07)
        tvp.lift_eye(d, at(s * 0.62, -1.96), 0.06, "gun-0")
        d.add("turret-0", pipe([tvp.flank(d, s, e + 0.50, z + q)[:3, 3] + [s * k, 0, 0] for q, k in ((-0.16, 0), (-0.18, 0.07), (-0.66, 0.07), (-0.68, 0))], 0.013, 5))
    d.model("gun-0", parts.antenna(), at(0.62, -1.28), 1.0)
    # Three crowns on the cheeks, the flag on the bow and behind, a number.
    tvp.signs(d, "crowns", e + 0.36, z + 0.30, (0.27, 0.27), proud=0.022)
    tvp.signs(d, "no-083", h.shelf + 0.20, -1.95, (0.46, 0.24), "hull")
    tvp.sign(d, "sweden", (-0.0, 5, 3.10), (0, -1, 0), (0.34, 0.21), "hull", up=(0, 1, -1))
    tvp.sign(d, "sweden", (-0.62, 1.22, -6), (0, 0, 1), (0.30, 0.19), "hull")

    h.run(d, 0.54, 0.060, (2.02, 1.28, 0.54, -0.20, -0.94, -1.68, -2.36), 0.335, (0.66, 2.62, 0.25), (0.68, -2.92, 0.28), rollers=[(0.90, q) for q in (1.65, 0.17, -1.31)])
    d.inside("engine", (-0.55, 0.56, -2.90), (0.55, 1.35, -1.70), cylinders=16, cylinderDisplacement=1.85)
    d.inside("ammo", (0.3, 0.56, 0.6), (0.82, 1.0, 1.9))
    d.inside("ammo", (-0.50, e + 0.54, z - 1.90), (0.50, e + 0.80, z - 1.20), "gun-0")
    d.inside("fuel", (-0.82, 0.56, 0.6), (-0.3, 1.0, 1.9))
    d.optic("gun-0", frame((-0.27, top + 0.12, z - 0.18)))
    return d
