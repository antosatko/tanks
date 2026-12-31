"""Kosmaj: our own idea of where the Yugoslav line began. A small scout with its turret to the
left of the middle, so that the bow gunner finds room beside it, and a rail for an aerial on top."""

import numpy as np

import mu_line as mu
import parts
import tvp_line as tvp
from byhand import Design, frame, on, plates
from parts import DARK
from shapes import box, drum, move, pipe, rod


def build():
    mu.wheels()
    d = Design("t2-kosmaj", "Kosmaj", 2, 5600, {"cylinders": 7, "cylinderDisplacement": 1.55, "tech": 0.5, "targetMaxRPM": 2300})
    skin = plates(22, 14, 12, 8, 8)
    side, y0 = 0.84, 1.08
    # A riveted box, a tall step before the crew, a low deck behind.
    d.loft("hull", [[(x, y, z) for z, y in [(1.68, 0.30), (2.05, 0.62), (2.05, 0.92), (1.46, 1.06), (-1.98, 1.06), (-1.98, 0.55), (-1.68, 0.30)]] for x in (-side, side)], skin)
    d.loft("hull", [[(x, y, z) for z, y in [(1.52, 1.00), (1.36, 1.38), (-0.72, 1.38), (-0.72, 1.00)]] for x in (-side - 0.02, side + 0.02)], skin)
    d.loft("hull", [[(x, y, z) for z, y in [(-0.70, 1.00), (-0.70, 1.32), (-1.30, 1.32), (-1.98, 1.14), (-1.98, 1.00)]] for x in (-0.62, 0.62)], skin)

    # The turret, a short drop of an outline.
    x, z, top = -0.17, 0.42, 1.80
    half = [(1.02, 0.15), (0.97, 0.33), (0.85, 0.47), (0.64, 0.56), (0.40, 0.58), (0.16, 0.53), (-0.04, 0.40), (-0.14, 0.24), (-0.17, 0.09)]
    mu.walls(d, "turret-0", half, 1.40, top, plates(25, 16, 16, 8), x=x, step=0.125, foot=False)
    d.add("turret-0", move(drum(0.52, 0, 0.04, "y", 24), frame((x, 1.37, z))))
    d.turret((x, 1.38, z), 0.98)
    mu.cupola(d, "turret-0", x + 0.20, top, 0.22, 0.20, 0.13, 5)
    mu.lid(d, "turret-0", x - 0.24, top, 0.36, 170, 0.18)
    mu.hood(d, "turret-0", x - 0.05, top, 0.95, 0.62, 0.075, 0.08)
    # The aerial: a rail on posts, open ahead.
    rail = [(x + 0.68 * np.sin(a), top + 0.16, z + 0.66 * -np.cos(a)) for a in np.radians(np.linspace(-140, 140, 19))]
    d.add("turret-0", pipe(rail, 0.013, 5), *[pipe([(px, top + 0.16, pz), (x + (px - x) * 0.80, top - 0.05, z + (pz - z) * 0.80)], 0.010, 4) for px, _, pz in rail[1::4]])

    # A long 37 mm, its mantlet and trough, and a machine gun beside it.
    pivot = np.array([x, 1.61, 1.04])
    mu.mantlet(d, 0, pivot, 25, 0.80)
    d.block("turret-0", (x - 0.16, 1.44, 0.92), (x + 0.16, 1.775, 1.05), 25, base=True)
    d.gun(pivot, 0, 37, 200, [(0.08, 0.036), (0.42, 0.036), (0.45, 0.030), (1.40, 0.025), (1.42, 0.031), (1.50, 0.031)], (-10, 20))
    mu.trough(d, 0, pivot, 0.08, 0.62, 0.042, 0.035, 0.065)
    d.small(pivot + [0.10, 0.03, 0.10], 0, (0, 0, 0.42), (-10, 20), charge=30)
    d.add("gun-1", move(rod((0, 0, 0), (0, 0, 0.42), 0.011, 6), frame(pivot + [0.10, 0.03, 0.10])), move(rod((0, 0, 0), (0, 0, 0.28), 0.021, 8), frame(pivot + [0.10, 0.03, 0.10])), colour=DARK, material="metal")
    mu.bow_gun(d, 2, 0.46, 1.22, 1.42, k=0.92)

    # The driver's plate, doors, rivets.
    slope = np.array([0, 0.16, 0.38])
    mu.visor(d, on((-0.36, 1.24, 1.425), slope, (0, 1, 0)))
    mu.door(d, on((0.0, 0.99, 1.755), (0, 0.973, 0.23)), 0.52, 0.22, 3)
    mu.door(d, on((0.46, 1.38, 0.98), (0, 1, 0)), 0.24, 0.20, 1)
    d.add("hull", box((0.24, 1.38, 0.62), (0.70, 1.394, 0.74)))
    for y in (0.68, 0.87):
        d.bolts("hull", *[(q, y, 2.05) for q in np.linspace(-0.78, 0.78, 11)], out=(0, 0, 1))
    d.bolts("hull", *[(q, y, 1.52 - (y - 1.0) * 0.42) for q in (-0.80, -0.62, -0.08, 0.12, 0.72, 0.80) for y in (1.10, 1.34)], out=slope)
    for s in (-1, 1):
        d.bolts("hull", *[(s * (side + 0.02), y, z) for y in (1.13, 1.34) for z in np.linspace(-0.62, 1.30, 11)], *[(s * side, 0.72, z) for z in np.linspace(-1.8, 1.8, 12)], out=(s, 0, 0))
        d.bolts("hull", *[(s * (side - 0.03), 1.38, z) for z in np.linspace(-0.66, 1.30, 13)])
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.56, 0.78, 2.05)), 0.65)
        d.add("hull", box((s * 0.86 - 0.008, 1.20, 1.00), (s * 0.86 + 0.012, 1.29, 1.22)))  # Ports in the side.
        d.dark("hull", box((s * 0.875 - 0.003, 1.238, 1.04), (s * 0.875 + 0.003, 1.25, 1.18)))
    d.bolts("hull", *[(q, y, -1.98) for q in np.linspace(-0.76, 0.76, 9) for y in (0.62, 1.00)], out=(0, 0, -1))

    # The guards with a bin and a drum on each, the deck with its louvres.
    mu.guards(d, side, 1.26, y0, -1.85, 1.85, 0.12)
    mu.bins(d, side + 0.05, 1.22, y0, (0.72,), 0.30, 0.18)
    mu.drums(d, 1.06, y0, (-1.12,), 0.13, 0.62)
    mu.lamps(d, 1.05, y0, 1.66)
    for s in (-1, 1):
        for z in (1.30, 0.20, -0.55):
            d.add("hull", box((mu.span(s, side, 1.23)[0], y0, z - 0.04), (mu.span(s, side, 1.23)[1], y0 + 0.014, z + 0.04)))
        d.model("hull", parts.slats(0.24, 0.20, -0.20, 0.030, 10), on((s * 0.29, 1.235, -1.63), (0, 0.967, -0.256)))
    mu.door(d, on((0, 1.32, -1.0), (0, 1, 0)), 0.46, 0.24, 2)
    mu.cleaners(d, 0.74, 1.21, -1.95, 0.62, 0.095)
    mu.exhausts(d, 0.24, 1.295, -1.42)
    mu.cable(d, 0.82, -1.98, 0.42)
    mu.tail(d, 0.74, 0.96, -1.98, 0.28)

    middle = (0.98, 0.0, -0.98)
    mu.bogies(d, side, middle, 0.86)
    mu.gear(d, side, 0.33, middle, 0.86, (0.72, 1.78, 0.27), (0.70, -1.76, 0.255), [(0.88, z) for z in (0.62, -0.62)])
    d.inside("engine", (-0.42, 0.42, -1.75), (0.42, 1.15, -1.05), cylinders=7, cylinderDisplacement=1.55, engineLayout="radial")
    d.inside("ammo", (0.30, 0.45, 0.0), (0.72, 0.85, 0.6))
    d.inside("fuel", (-0.72, 0.42, -0.95), (-0.40, 0.95, -0.45))
    d.optic("hull", frame((-0.36, 1.24, 1.42)))
    d.optic("turret-0", frame((x + 0.20, 1.88, 0.40)))
    # The partisans' star on the turret, the flag on the bow and behind.
    tvp.signs(d, "partisan", 1.60, 0.52, (0.22, 0.22))
    tvp.sign(d, "yugoslavia", (0.0, 0.775, 6), (0, 0, -1), (0.24, 0.15), "hull")
    tvp.sign(d, "yugoslavia", (0.62, 0.80, -6), (0, 0, 1), (0.18, 0.11), "hull")
    return d
