"""Durmitor: our own idea of how the Yugoslav line ended. A medium on five of its bogies, its hull
out over the belts, plates bolted on wherever they fit, a long 90 mm between two recoil troughs."""

import numpy as np

import mu_line as mu
import parts
import tvp_line as tvp
from byhand import Design, frame, on, plates
from parts import CANVAS, DARK, GLASS
from shapes import box, drum, lathe, move, pipe, rod


def build():
    mu.wheels(12)
    d = Design("t7-durmitor", "Durmitor", 7, 28500, {"cylinders": 12, "cylinderDisplacement": 2.9, "tech": 0.8, "targetMaxRPM": 2600})
    skin = plates(80, 45, 35, 22, 16)
    side, out, y0, deck = 1.12, 1.50, 1.36, 1.78
    # The tub between the belts, and a wider box on top of it that is cut off across its corners.
    d.loft("hull", [[(x, y, z) for z, y in [(2.70, 0.40), (3.28, 0.86), (3.28, 1.06), (2.72, 1.40), (-3.12, 1.40), (-3.12, 0.78), (-2.72, 0.40)]] for x in (-side, side)], skin)
    foot = [(3.02, 0.94), (2.52, out), (-1.92, out), (-2.02, 1.36)]
    roof = [(2.18, 0.86), (1.98, out - 0.09), (-1.88, out - 0.09), (-1.94, 1.28)]
    ring = lambda half, y: [(x, y, z) for z, x in half] + [(-x, y, z) for z, x in half[::-1]]  # noqa: E731
    d.loft("hull", [ring(foot, 1.24), ring(roof, deck)], skin)
    d.loft("hull", [[(x, y, z) for z, y in [(-1.95, 1.30), (-1.95, 1.72), (-2.45, 1.72), (-3.12, 1.50), (-3.12, 1.30)]] for x in (-0.88, 0.88)], skin)

    # Extra plates bolted on: two on the glacis, three on each side.
    for s in (-1, 1):
        at = d.seat("hull", (s * 0.47, 5, 2.58), (0, -1, 0))
        d.add("hull", move(box((-0.38, 0, -0.33), (0.38, 0.035, 0.33), 0.97), at))
        d.bolts("hull", *[(at @ [x, 0.035, z, 1])[:3] for x in (-0.33, 0.0, 0.33) for z in (-0.28, 0.28)], size=0.026, high=0.022, out=at[:3, 1])
        for z in (1.36, 0.20, -0.96):
            at = d.seat("hull", (s * 4, 1.50, z), (-s, 0, 0), (0, 1, 0))
            d.add("hull", move(box((-0.52, 0, -0.17), (0.52, 0.03, 0.17), 0.98), at))
            d.bolts("hull", *[(at @ [x, 0.03, k, 1])[:3] for x in (-0.46, 0.0, 0.46) for k in (-0.12, 0.12)], size=0.022, high=0.018, out=at[:3, 1])
        d.bolts("hull", *[(s * (out - 0.14), deck, z) for z in np.linspace(-1.75, 1.85, 17)])
        d.bolts("hull", *[(s * side, 0.90, z) for z in np.linspace(-2.9, 2.9, 16)], out=(s, 0, 0))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.80, 0.96, 3.28)), 0.95)
        # Hatches of the two men ahead, each with a periscope.
        d.add("hull", box((s * 0.62 - 0.25, deck, 1.52), (s * 0.62 + 0.25, deck + 0.02, 1.92)), move(mu.grip(0.09, 0.045, 0.009), frame((s * 0.62, deck + 0.018, 1.62))), *[rod((s * 0.62 + e - 0.06, deck + 0.018, 1.50), (s * 0.62 + e + 0.06, deck + 0.018, 1.50), 0.022, 6) for e in (-0.15, 0.15)])
        d.add("hull", box((s * 0.62 - 0.08, deck, 1.96), (s * 0.62 + 0.08, deck + 0.08, 2.06), 0.9))
        d.model("hull", [(box((s * 0.62 - 0.055, deck + 0.03, 2.055), (s * 0.62 + 0.055, deck + 0.06, 2.062)), GLASS, "glass")], np.eye(4))
    d.bolts("hull", *[(x, 0.91, 3.28) for x in np.linspace(-1.05, 1.05, 14)], out=(0, 0, 1))
    for k in range(6):  # Spare links across the bow.
        d.add("hull", move(box((-0.075, 0, -0.10), (0.075, 0.05, 0.10), 0.92), on((-0.42 + 0.168 * k, 0.97, 3.29), (0, 0, 1), (0, 1, 0))), move(box((-0.02, 0.045, -0.05), (0.02, 0.11, 0.05), 0.5), on((-0.42 + 0.168 * k, 0.97, 3.29), (0, 0, 1), (0, 1, 0))), colour=(0.21, 0.18, 0.155), material="metal")

    # The turret: still a drop with a flat roof, but of leaning plates, with a broad bustle.
    z, low, top = 0.40, 1.81, 2.50
    half = [(1.72, 0.30), (1.66, 0.60), (1.38, 0.88), (1.00, 1.05), (0.40, 1.12), (-0.20, 1.06), (-0.80, 0.90), (-1.42, 0.78), (-1.50, 0.70), (-1.52, 0.30)]
    mu.walls(d, "turret-0", half, low, top, plates(90, 52, 42, 22), 0.90, step=0.16)
    d.add("turret-0", move(drum(0.98, 0, 0.05, "y", 30), frame((0, 1.77, z))))
    d.turret((0, 1.78, z), 1.86)
    mu.cupola(d, "turret-0", 0.48, top, 0.10, 0.29, 0.21, 8)
    mu.lid(d, "turret-0", -0.48, top, 0.42, 170, 0.26)
    mu.hood(d, "turret-0", -0.22, top, 1.44, 0.86, 0.12, 0.12)
    d.model("turret-0", parts.ventilator(), frame((-0.10, top, -0.62)), 1.0)
    for s in (-1, 1):  # Cheeks of extra plate, links on the walls, eyes to lift it by.
        at = d.seat("turret-0", (s * 4, 2.14, 0.98), (-s, 0, -0.35), (0, 1, 0))
        d.add("turret-0", move(box((-0.30, -0.015, -0.24), (0.30, 0.035, 0.24), 0.96), at))
        d.bolts("turret-0", *[(at @ [x, 0.035, k, 1])[:3] for x in (-0.25, 0.25) for k in (-0.18, 0.18)], size=0.026, high=0.022, out=at[:3, 1])
        for k in range(4):
            seat = d.seat("turret-0", (s * 4, 2.16, -0.32 - 0.17 * k), (-s, 0, 0), (0, 1, 0))
            d.add("turret-0", move(box((-0.075, 0, -0.17), (0.075, 0.05, 0.17), 0.94), seat), *[move(box((-0.022, 0.045, q - 0.04), (0.022, 0.11, q + 0.04), 0.5), seat) for q in (-0.08, 0.08)], colour=(0.21, 0.18, 0.155), material="metal")
        d.add("turret-0", pipe([(s * 0.62, top - 0.01, 1.05), (s * 0.62, top + 0.07, 1.02), (s * 0.62, top + 0.07, 0.92), (s * 0.62, top - 0.01, 0.89)], 0.018, 5))
    # A rack behind, with a rolled sheet in it.
    d.add("turret-0", *[pipe([(-0.62, y, -1.40), (-0.62, y, -1.84), (0.62, y, -1.84), (0.62, y, -1.40)], 0.014, 5) for y in (1.98, 2.18, 2.36)], *[rod((x, 1.98, -1.84), (x, 2.36, -1.84), 0.012, 4) for x in (-0.62, -0.31, 0.0, 0.31, 0.62)])
    d.add("turret-0", move(lathe([(-0.52, 0), (-0.52, 0.10), (-0.49, 0.135), (0.49, 0.135), (0.52, 0.10), (0.52, 0)], "x", 12), frame((0, 2.13, -1.67))), colour=CANVAS)
    d.add("turret-0", *[move(drum(0.141, k - 0.015, k + 0.015, "x", 12), frame((0, 2.13, -1.67))) for k in (-0.28, 0.28)], colour=DARK, material="metal")

    # The gun with a trough above and one below, and a plain brake.
    pivot = np.array([0, 2.15, 1.76])
    mu.mantlet(d, 0, pivot, 95, 1.50)
    d.block("turret-0", (-0.30, 1.86, 1.50), (0.30, 2.46, 1.79), 90, base=True)
    d.gun(pivot, 0, 90, 600, [(0.15, 0.098), (0.90, 0.096), (0.95, 0.084), (3.45, 0.066), (3.47, 0.092), (3.58, 0.096), (3.59, 0.070), (3.69, 0.070), (3.70, 0.096), (3.80, 0.092)], (-8, 20))
    mu.trough(d, 0, pivot, 0.12, 1.55, 0.090, 0.082, 0.115)
    mu.trough(d, 0, pivot, 0.12, 0.98, 0.075, -0.080, 0.095)
    at, _ = d.hit("hull", (0.50, 1.62, 6), (0, 0, -1))
    mu.bow_gun(d, 1, 0.50, 1.64, at[2] - 0.02, k=1.15)
    # A heavy machine gun over the cupola.
    gun = np.array([0.48, top + 0.44, 0.42])
    d.small(gun, 0, (0, 0.01, 0.95), (-8, 60), (-180, 180), 90)
    d.add("gun-2", *[move(q, frame(gun)) for q in (box((-0.045, -0.055, -0.40), (0.045, 0.055, 0.10)), rod((0, 0.01, 0.08), (0, 0.01, 0.52), 0.030, 8), rod((0, 0.01, 0.5), (0, 0.01, 0.95), 0.016, 7), box((0.045, -0.06, -0.18), (0.20, 0.09, 0.04)), *[rod((x, 0, -0.40), (x, 0.0, -0.50), 0.012, 5) for x in (-0.035, 0.035)])], colour=DARK, material="metal")
    d.add("turret-0", pipe([(0.48, top + 0.18, 0.36), (0.48, top + 0.28, 0.42), (0.48, top + 0.39, 0.42)], 0.024, 6))

    # Guards ahead and behind, where the hull leaves room for the old bins and drums.
    mu.guards(d, side, 1.62, y0, -3.18, 3.24, 0.20)
    mu.lamps(d, 1.38, y0, 2.86)
    mu.drums(d, 1.32, y0, (-2.44,), 0.20, 0.74)
    for s in (-1, 1):
        a, b = mu.span(s, 1.44, 1.60)
        d.add("hull", *[box((a, y0, z - 0.03), (b, y0 + 0.10, z + 0.03)) for z in (1.94, 0.78, -0.38, -1.54)])
        d.model("hull", parts.slats(0.36, 0.25, -0.25, 0.040, 12), on((s * 0.42, 1.618, -2.76), (0, 0.95, -0.312)))
        d.add("hull", move(box((-0.30, 0, -0.16), (0.30, 0.02, 0.16)), frame((s * 0.92, deck, -1.30))), move(mu.grip(0.10, 0.045, 0.009), frame((s * 0.92, deck + 0.018, -1.30))))
        d.add("hull", move(lathe([(0, 0), (0, 0.07), (0.03, 0.07), (0.035, 0)], "y", 12), frame((s * 1.18, deck, -0.75))))
    mu.door(d, on((0, 1.72, -2.20), (0, 1, 0)), 0.68, 0.19, 2)
    mu.cleaners(d, 1.0, 1.58, -3.10, 0.98, 0.115)
    mu.exhausts(d, 0.32, 1.695, -2.56)
    mu.cable(d, 1.14, -3.12, 0.66)
    mu.tail(d, 1.0, 1.32, -3.12)
    d.bolts("hull", *[(x, y, -3.12) for x in np.linspace(-1.05, 1.05, 12) for y in (0.84, 1.36)], out=(0, 0, -1))

    middle = (2.16, 1.08, 0.0, -1.08, -2.16)
    mu.bogies(d, side, middle, 1.12)
    mu.gear(d, side, 0.46, middle, 1.12, (0.87, 3.00, 0.345), (0.87, -2.94, 0.335), [(1.10, z) for z in (1.62, 0.0, -1.62)])
    d.inside("engine", (-0.60, 0.52, -2.75), (0.60, 1.55, -1.60), cylinders=12, cylinderDisplacement=2.9)
    d.inside("ammo", (0.55, 0.52, 0.3), (1.02, 1.15, 1.5))
    d.inside("ammo", (-0.55, 1.95, -1.35), (0.55, 2.25, -0.95), "turret-0")
    d.inside("fuel", (-1.02, 0.52, -1.4), (-0.62, 1.3, -0.5))
    d.optic("hull", frame((-0.62, 1.82, 2.05)))
    d.optic("turret-0", frame((0.48, 2.62, 0.38)))
    # The partisans' star on the turret, the flag on the bow and behind.
    tvp.signs(d, "partisan", 2.16, 0.42, (0.32, 0.32))
    tvp.sign(d, "yugoslavia", (0.0, 5, 3.05), (0, -1, 0), (0.28, 0.17), "hull", up=(0, 1, -1))
    tvp.sign(d, "yugoslavia", (0.84, 1.13, -6), (0, 0, 1), (0.21, 0.13), "hull")
    d.grow(0.935)  # Avala and Durmitor share one size.
    return d
