"""Poštolka, the kestrel: our own idea of how the raptors began, before the war. A riveted box
with a step before the crew, four small wheels a side on leaf springs, an upright turret."""

import numpy as np

import mu_line as mu
import parts
import raptor_line as rp
from byhand import SHAPED, Design, dished, few, frame, holed, on, plates, toothed, turn
from parts import DARK, RUST
from shapes import box, drum, lathe, move, rod


def build():
    SHAPED.update({"ps-road": few(holed(8, 0.10, 0.62, hub=0.28, bolts=6), 22), "ps-roll": few(dished(True, 0), 10), "ps-idle": few(holed(6, 0.17, 0.60, rubber=False, hub=0.30), 16), "ps-drive": toothed(6, 0.12, 0.56)})
    d = Design("t3-postolka", "Poštolka", 3, 6300, {"cylinders": 8, "cylinderDisplacement": 1.45, "tech": 0.6, "targetMaxRPM": 2500})
    skin = plates(12, 10, 8, 6, 5)
    side, y0, deck = 0.62, 0.90, 1.32
    # A tub with a blunt nose, the fighting room over the guards, a low engine deck.
    d.loft("hull", [[(x, y, z) for z, y in [(1.52, 0.34), (1.90, 0.60), (1.90, 0.80), (1.02, 0.99), (-1.84, 0.99), (-1.92, 0.78), (-1.66, 0.34)]] for x in (-side, side)], skin)
    d.loft("hull", [[(x, y, z) for z, y in [(1.08, 0.92), (0.98, deck), (-0.76, deck), (-0.76, 0.92)]] for x in (-0.86, 0.86)], skin)
    d.loft("hull", [[(x, y, z) for z, y in [(-0.74, 0.95), (-0.74, 1.24), (-1.30, 1.22), (-1.88, 1.06), (-1.88, 0.95)]] for x in (-0.56, 0.56)], skin)

    face = np.array([0, 0.10, 0.40])
    mu.visor(d, on((-0.37, 1.14, 1.035), face, (0, 1, 0)))
    mu.visor(d, on((0.04, 1.14, 1.035), face, (0, 1, 0)))
    for y in (0.97, 1.28):
        d.bolts("hull", *[(x, y, 1.08 - (y - 0.92) * 0.25) for x in np.linspace(-0.80, 0.80, 12)], out=face)
    for x in (-0.61, 0.66):
        d.bolts("hull", *[(x, y, 1.08 - (y - 0.92) * 0.25) for y in (1.06, 1.18)], out=face)
    d.bolts("hull", *[(x, y, 1.90) for y in (0.64, 0.76) for x in np.linspace(-0.56, 0.56, 9)], out=(0, 0, 1))
    for s in (-1, 1):
        d.bolts("hull", *[(s * 0.86, y, z) for y in (0.97, 1.27) for z in np.linspace(-0.70, 0.94, 13)], *[(s * 0.86, y, z) for y in (1.07, 1.17) for z in (-0.70, 0.12, 0.92)], out=(s, 0, 0))
        d.bolts("hull", *[(s * 0.81, deck, z) for z in np.linspace(-0.70, 0.92, 13)])
        d.bolts("hull", *[(s * side, 0.42, z) for z in np.linspace(-1.5, 1.4, 14)], out=(s, 0, 0))
        d.model("hull", parts.tow_loop(0.09), frame((s * 0.40, 0.66, 1.90)), 0.65)
        d.model("hull", parts.headlight(0.075, 0.12), frame((s * 0.77, 0.90, 1.42)))
        d.model("hull", parts.tail_light(), frame((s * 0.44, 0.90, -1.89), turn(y=180)), 0.8)
        d.model("hull", parts.slats(0.19, 0.19, -0.19, 0.028, 9), on((s * 0.27, 1.142, -1.59), (0, 0.964, -0.266)))
    # The driver's hatch, a door in the nose, a door over the engine.
    mu.door(d, on((-0.37, deck, 0.76), (0, 1, 0)), 0.23, 0.17, 2)
    mu.door(d, on((0, 0.90, 1.44), (0, 0.977, 0.211)), 0.36, 0.20, 2)
    mu.door(d, on((0, 1.232, -1.02), (0, 1, 0.03)), 0.42, 0.20, 2)
    # What lies on the guards: a bin, a jack and bars, the silencer.
    mu.guards(d, side, 0.94, y0, -1.68, 1.62, 0.05)
    d.block("hull", (0.65, y0, 1.12), (0.90, y0 + 0.16, 1.32), 3)
    d.block("hull", (-0.91, y0, -1.42), (-0.62, y0 + 0.20, -0.82), 3)
    d.add("hull", box((-0.92, y0 + 0.20, -1.43), (-0.61, y0 + 0.215, -0.81)))
    at = frame((0.77, y0 + 0.13, -1.22))
    d.add("hull", move(lathe([(-0.44, 0), (-0.44, 0.035), (-0.30, 0.04), (-0.29, 0.085), (0.29, 0.085), (0.30, 0.04), (0.36, 0.04), (0.36, 0)], "z", 14), at), colour=RUST, material="metal")
    d.add("hull", *[move(drum(0.092, k - 0.015, k + 0.015, "z", 14), at) for k in (-0.2, 0.2)], *[box((0.74, y0, -1.22 + k - 0.015), (0.80, y0 + 0.06, -1.22 + k + 0.015)) for k in (-0.2, 0.2)])
    d.add("hull", rod((-0.89, y0 + 0.03, 0.95), (-0.89, y0 + 0.03, -0.70), 0.014, 6), colour=DARK, material="metal")

    # A narrow turret of upright riveted plates, a square shield round the gun.
    z, top = 0.08, 1.77
    half = [(z + 0.56, 0.24), (z + 0.42, 0.38), (z + 0.06, 0.48), (z - 0.32, 0.46), (z - 0.62, 0.27)]
    mu.walls(d, "turret-0", half, deck + 0.02, top, plates(12, 10, 8, 6), 0.88, step=0.115)
    d.add("turret-0", move(drum(0.50, -0.01, 0.03, "y", 24), frame((0, deck, z))))
    d.turret((0, deck, z), 0.94)
    pivot = np.array([0, deck + 0.24, z + 0.42])
    d.gun(pivot, 0, 47, 180, [(0.16, 0.058), (0.42, 0.056), (0.44, 0.038), (1.24, 0.032), (1.25, 0.039), (1.30, 0.039)], (-7, 20))
    d.block("gun-0", (-0.19, pivot[1] - 0.145, pivot[2] + 0.08), (0.24, pivot[1] + 0.145, pivot[2] + 0.17), 12, taper=(0.01, 0.01, 0, 0.02))
    d.bolts("gun-0", *[(x, pivot[1] + y, pivot[2] + 0.165) for x in (-0.16, 0.21) for y in (-0.11, 0.0, 0.10)], *[(x, pivot[1] + y, pivot[2] + 0.165) for x in (-0.03, 0.09) for y in (-0.115,)], size=0.013, high=0.012, out=(0, 0, 1))
    rp.coaxial(d, pivot, 0.145, 0.03, 0.17, 0.46)
    mu.bow_gun(d, 2, 0.44, 1.14, 1.02, k=0.88)
    mu.cupola(d, "turret-0", -0.15, top, z - 0.14, 0.20, 0.15, 5, 12)
    mu.lid(d, "turret-0", 0.21, top, z - 0.10, 180, 0.17)
    mu.hood(d, "turret-0", 0.15, top, z + 0.38, z + 0.16, 0.08, 0.07)
    rp.roundel(d, deck + 0.24, z - 0.13, 0.17)

    # Springs of leaves over each pair of wheels.
    for s in (-1, 1):
        for m in (0.66, -0.66):
            d.add("hull", *[box((min(s * 0.64, s * 0.71), 0.50 + 0.022 * i, m - 0.34 + 0.055 * i), (max(s * 0.64, s * 0.71), 0.518 + 0.022 * i, m + 0.34 - 0.055 * i)) for i in range(5)], colour=DARK, material="metal")
            d.add("hull", box((min(s * 0.62, s * 0.72), 0.47, m - 0.05), (max(s * 0.62, s * 0.72), 0.64, m + 0.05)))
    d.running(side, 0.69, 0.24, 0.045, 0.11, [("ps-drive", 0.56, 1.60, 0.235, [(0.04, 0.19)]), ("ps-idle", 0.52, -1.60, 0.215, [(0.05, 0.17)]), *[("ps-road", 0.325, q, 0.28, [(0.04, 0.18)]) for q in (0.99, 0.33, -0.33, -0.99)], *[("ps-roll", 0.70, q, 0.07, [(0.06, 0.13)], True) for q in (0.80, 0.0, -0.80)]], slack=0.04)
    d.inside("engine", (-0.40, 0.42, -1.60), (0.40, 1.05, -0.85), cylinders=8, cylinderDisplacement=1.45)
    d.inside("ammo", (0.30, 0.42, -0.2), (0.57, 0.80, 0.5))
    d.inside("fuel", (-0.57, 0.42, -0.75), (-0.32, 0.95, -0.25))
    d.optic("hull", frame((-0.37, 1.14, 1.05)))
    d.optic("turret-0", frame((-0.15, 1.86, 0.10)))
    return d
