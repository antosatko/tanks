"""CATI 90: a Loyd Carrier that the Belgians gave a MECAR gun of 90 mm in the fifties. An open box of
7 mm plate on two bogies a side, the gun through a hole in its front.

5.7 m long with the gun, 2.06 m wide, 1.42 m high, 4.8 t, 85 hp, 22 degrees of traverse each way, -13 to +15 of
elevation, a shaped charge at 633 m/s: from Tanks Encyclopedia, "Canon Antitank d'Infanterie 90mm"."""

import numpy as np

import mu_line as mu
import parts
import tvp_line as tvp
from byhand import SHAPED, Design, frame, plates, spoked, toothed, turn
from hunter_line import BRASS, SEAT
from parts import CANVAS, DARK, GLASS, STEEL
from shapes import box, drum, lathe, move, panel, pipe, rod

TUB, OUT, TOP = 0.72, 1.00, 1.42
REAR = -2.03


def front(y):
    """How far ahead the sloping front plate is."""
    return 1.62 - (y - 0.93) * 0.42 / 0.49


def build():
    SHAPED.update({"ct-road": spoked(6, True, 0.11), "ct-drive": toothed(6, 0.12, 0.53), "ct-idle": toothed(6, 0.10, 0.53), "ct-roll": spoked(5, False, 0.12)})
    d = Design("t5-cati-90", "CATI 90", 5, 4800, {"cylinders": 8, "cylinderDisplacement": 0.4525, "tech": 0.0, "targetMaxRPM": 3020})

    # One shell of single plates, open to the sky: a tub between the belts, a wider box over them.
    half = [(TUB, 0.40), (TUB, 0.90), (OUT, 0.93), (OUT - 0.015, TOP)]
    line = half + [(-x, y) for x, y in half[::-1]]
    ahead = {0.40: 1.25, 0.90: 1.60, 0.93: front(0.93), TOP: front(TOP)}
    points = [(x, y, REAR if y > 0.5 else -1.84) for x, y in line] + [(x, y, ahead[y]) for x, y in line]
    slot, lip = 0.21, 1.335
    points += [(slot, 0.93, front(0.93)), (slot, lip, front(lip)), (-slot, lip, front(lip)), (-slot, 0.93, front(0.93))]  # 16 to 19, the hole for the gun.
    sides = [[k, k + 1, k + 9, k + 8] for k in (0, 1, 2, 4, 5, 6)] + [[7, 0, 8, 15]]
    rear = [[0, 7, 6, 1], [1, 6, 5, 2], [2, 5, 4, 3]]
    bow = [[8, 9, 14, 15], [9, 10, 16, 19, 13, 14], [10, 11, 17, 16], [17, 11, 12, 18], [18, 12, 13, 19]]
    d.solid("hull", points, [*sides, *rear, *bow], plates(7, 7, 7, 6, 5))
    # Edges rolled over, so that the plates look their part.
    d.add("hull", *[rod((s * (OUT - 0.015), TOP, REAR), (s * (OUT - 0.015), TOP, front(TOP)), 0.011, 6) for s in (-1, 1)], rod((-OUT, TOP, REAR), (OUT, TOP, REAR), 0.011, 6))
    d.add("hull", panel([(-0.98, TOP, front(TOP)), (0.98, TOP, front(TOP)), (0.98, TOP + 0.022, front(TOP) - 0.11), (-0.98, TOP + 0.022, front(TOP) - 0.11)], 0.008))
    lean = np.array([0, 0.42, 0.49])
    for s in (-1, 1):
        d.bolts("hull", *[(s * x, y, front(y)) for x in (0.25, 0.94) for y in np.linspace(0.99, 1.37, 6)], *[(s * x, 0.96, front(0.96)) for x in np.linspace(0.38, 0.82, 4)], size=0.012, high=0.009, out=lean)

    # The flanks: a middle part that hinges down, its seams, hinges and rivets.
    for s in (-1, 1):
        wall = lambda y, p=0.0: s * (OUT - 0.015 * (y - 0.93) / 0.49 + p)  # noqa: E731, B023
        for z in (0.70, -0.66):
            d.add("hull", box((min(wall(1.2), wall(1.2, 0.012)), 0.94, z - 0.022), (max(wall(1.2), wall(1.2, 0.012)), 1.415, z + 0.022)))
            d.bolts("hull", *[(wall(y, 0.011), y, z + e) for y in np.linspace(0.99, 1.37, 5) for e in (-0.045, 0.045)], size=0.011, high=0.008, out=(s, 0, 0))
            x0, x1 = mu.span(s, OUT - 0.01, OUT + 0.030)  # The latch.
            d.add("hull", box((x0, 1.27, z - 0.075), (x1, 1.315, z + 0.075)))
        d.bolts("hull", *[(wall(y), y, z) for y in (0.97, 1.38) for z in np.linspace(-1.95, 1.05, 21)], *[(wall(y), y, -1.97) for y in np.linspace(1.03, 1.33, 5)], size=0.011, high=0.008, out=(s, 0, 0))
        for z in (0.55, 0.02, -0.51):
            d.add("hull", rod((s * (OUT + 0.012), 0.945, z - 0.05), (s * (OUT + 0.012), 0.945, z + 0.05), 0.014, 6), box((min(wall(1.0), wall(1.0, 0.010)), 0.945, z - 0.04), (max(wall(1.0), wall(1.0, 0.010)), 1.03, z + 0.04)))
        # Brackets that carry the bogies down from the box.
        for z in (0.70, -0.66):
            leg = [(0.935, z - 0.13), (0.935, z + 0.13), (0.42, z + 0.055), (0.42, z - 0.055)]
            d.add("hull", panel([(s * 1.018, y, w) for y, w in leg][::-s], 0.016))
            for a, b in ((leg[1], leg[2]), (leg[3], leg[0])):
                d.add("hull", rod((s * 1.016, *a), (s * 1.016, *b), 0.012, 5))
            d.add("hull", move(drum(0.045, 0, 0.02, "x", 9), frame((s * 1.018 if s > 0 else -1.038, 0.47, z))), rod((s * TUB, 0.47, z), (s * 1.01, 0.47, z), 0.030, 7))
            for w in (-1, 1):
                hub = z + w * 0.355
                d.add("hull", rod((s * 0.745, 0.47, z), (s * 0.745, 0.305, hub), 0.034, 6), rod((s * 0.985, 0.47, z), (s * 0.985, 0.305, hub), 0.020, 6))
                a, b = np.array([s * 0.985, 0.60, z + w * 0.06]), np.array([s * 0.985, 0.40, z + w * 0.30])  # A coil spring to each arm.
                way = (b - a) / np.linalg.norm(b - a)
                d.add("hull", *[rod(a + (b - a) * t, a + (b - a) * t + way * 0.014, 0.036, 8) for t in np.linspace(0.05, 0.92, 8)], rod(a, b, 0.016, 5))

        # Front guards, each with its lamp behind bent bars.
        x0, x1 = mu.span(s, 0.72, 1.03)
        d.add("hull", panel([(x0, 0.945, 1.50), (x0, 0.945, 1.92), (x1, 0.945, 1.92), (x1, 0.945, 1.50)], 0.010), panel([(x0, 0.945, 1.92), (x0, 0.80, 2.20), (x1, 0.80, 2.20), (x1, 0.945, 1.92)], 0.010))
        d.add("hull", panel([(s * 0.72, 0.80, 1.62), (s * 0.72, 0.945, 1.62), (s * 0.72, 0.945, 1.92), (s * 0.72, 0.80, 2.20)][::s], 0.010))
        lamp = frame((s * 0.84, 0.945, 1.72))
        d.model("hull", parts.headlight(0.080, 0.16), lamp)
        d.add("hull", *[move(pipe([(x, 0, 0.13), (x, 0.17, 0.16), (x, 0.27, 0.05), (x, 0.25, -0.10)], 0.007, 4), lamp) for x in (-0.11, 0, 0.11)], move(rod((-0.11, 0.17, 0.16), (0.11, 0.17, 0.16), 0.007, 4), lamp), move(drum(0.028, 0.0, 0.05, "y", 8), lamp @ frame((-0.10 * s, 0, 0.14))))
        # The box that lay across the nose, halved to make room for the gun.
        x0, x1 = mu.span(s, 0.28, 0.69)
        d.block("hull", (x0, 0.76, 1.56), (x1, 0.99, 1.94), 3, taper=(0.0, 0.0, 0.0, 0.05))
        d.add("hull", box((x0 - 0.008, 0.99, 1.55), (x1 + 0.008, 1.004, 1.90)), *[box((x - 0.018, 0.93, 1.885), (x + 0.018, 1.01, 1.912)) for x in (x0 + 0.09, x1 - 0.09)])
        d.model("hull", parts.tow_loop(0.07), frame((s * 0.50, 0.58, 1.545), turn(x=-20)), 0.8)
    # The axle between the sprockets, its gears in a casing like a boat.
    d.add("hull", move(lathe([(-0.74, 0), (-0.74, 0.07), (-0.34, 0.065), (-0.14, 0.17), (0.14, 0.17), (0.34, 0.065), (0.74, 0.07), (0.74, 0)], "x", 14, 60), frame((0, 0.62, 1.83))))
    d.add("hull", *[rod((s * 0.52, 0.62, 1.80), (s * 0.52, 0.66, 1.50), 0.040, 7) for s in (-1, 1)])
    d.block("hull", (-0.30, 0.42, 1.66), (0.30, 0.60, 2.03), 3, taper=(-0.05, -0.05, 0, -0.03))

    # The gun on its pedestal, the recoil cylinder under it.
    pivot = np.array([0.0, 1.215, 1.12])
    end = 3.60 - pivot[2]
    d.gun(pivot, -1, 90, 350, [(-0.10, 0.082), (0.55, 0.078), (0.56, 0.068), (end - 0.29, 0.058), (end - 0.28, 0.068), (end, 0.068)], (-13, 15), (-22, 22))
    at = frame(pivot)
    d.dark("gun-0", move(drum(0.046, end - 0.002, end + 0.003, "z", 14), at))
    d.add("gun-0", move(lathe([(-0.34, 0), (-0.34, 0.050), (0.74, 0.050), (0.74, 0.060), (0.84, 0.060), (0.86, 0.040), (0.86, 0)], "z", 12), frame(pivot - [0, 0.130, 0])), move(box((-0.075, -0.19, -0.30), (0.075, -0.07, 0.50)), at),
          *[move(box((-0.095, -0.17, z), (0.095, 0.075, z + 0.035)), at) for z in (0.10, 0.42)])
    d.add("gun-0", move(box((-0.125, -0.125, -0.46), (0.125, 0.115, -0.08), 0.96), at), *[move(box((s * 0.19 - 0.006, -0.13, -0.86), (s * 0.19 + 0.006, 0.09, -0.16)), at) for s in (-1, 1)])
    d.add("gun-0", move(box((-0.060, -0.060, -0.475), (0.060, 0.125, -0.455)), at), move(rod((0.12, 0.05, -0.34), (0.25, 0.12, -0.40), 0.014, 6), at), colour=STEEL, material="metal")
    d.add("hull", move(lathe([(0.45, 0), (0.45, 0.22), (0.50, 0.20), (0.56, 0.12), (0.98, 0.10), (1.00, 0)], "y", 14), frame((0, 0, pivot[2]))))
    d.add("gun-0", *[move(box((s * 0.12 - 0.012, -0.24, -0.09), (s * 0.12 + 0.012, 0.03, 0.09)), at) for s in (-1, 1)], move(box((-0.13, -0.245, -0.10), (0.13, -0.215, 0.10)), at))
    # The gunner on its left: two wheels, and the sight that looks over the edge.
    for y, z, way in ((-0.10, -0.30, 0), (-0.02, -0.12, 25)):
        d.add("gun-0", move(lathe([(0, 0.078), (0, 0.095), (0.016, 0.095), (0.016, 0.078), (0, 0.078)], "x", 14), at @ frame((-0.36, y, z), turn(y=way))), move(rod((0.0, 0, -0.085), (0.0, 0, 0.085), 0.008, 4), at @ frame((-0.352, y, z), turn(y=way))), move(rod((0, 0, 0), (0.24, 0, 0), 0.012, 5), at @ frame((-0.355, y, z), turn(y=way))))
    sight = frame((-0.42, TOP + 0.02, 0.96))
    d.add("hull", *[move(q, sight) for q in (rod((0, -0.30, 0), (0, 0.06, 0), 0.022, 7), box((-0.055, 0.03, -0.15), (0.055, 0.075, 0.15)), box((-0.075, 0.075, -0.13), (0.075, 0.22, -0.10), 0.75))])
    d.add("hull", move(drum(0.034, -0.17, 0.17, "z", 10), sight @ frame((0, 0.112, 0))), colour=DARK, material="metal")
    d.model("hull", [(drum(0.028, 0.170, 0.174, "z", 10), GLASS, "glass")], sight @ frame((0, 0.112, 0)))
    d.optic("hull", sight @ frame((0, 0.11, 0.1)))

    # Inside: a floor, four seats, the driver's wheel and levers on the right, rounds in racks.
    d.add("hull", box((-0.71, 0.43, -0.92), (0.71, 0.45, 1.20)), *[box((s * 0.965 - 0.03, 0.935, -1.98), (s * 0.965 + 0.03, 0.95, 1.10)) for s in (-1, 1)])
    for x, z in ((-0.48, 0.52), (0.48, 0.52), (-0.46, -0.45), (0.46, -0.45)):
        d.add("hull", box((x - 0.15, 0.45, z - 0.14), (x + 0.15, 0.66, z + 0.14), 0.9))
        d.add("hull", box((x - 0.17, 0.66, z - 0.16), (x + 0.17, 0.73, z + 0.16), 0.95), box((x - 0.17, 0.74, z - 0.19), (x + 0.17, 1.02, z - 0.14)), colour=SEAT)
    ring = frame((0.48, 0.98, 0.90), turn(x=-62))
    d.add("hull", move(lathe([(-0.010, 0.150), (-0.010, 0.170), (0.010, 0.170), (0.010, 0.150), (-0.010, 0.150)], "y", 18), ring), *[move(rod((-0.155 * np.cos(a), 0, -0.155 * np.sin(a)), (0.155 * np.cos(a), 0, 0.155 * np.sin(a)), 0.008, 4), ring) for a in (0.5, 1.55, 2.6)], rod((0.48, 0.98, 0.90), (0.48, 0.55, 1.14), 0.018, 6), colour=DARK)
    d.add("hull", *[rod((x, 0.45, 0.78), (x, 0.95, 0.70), 0.011, 5) for x in (0.24, 0.29)], colour=STEEL, material="metal")
    d.add("hull", box((0.30, 1.10, 1.10), (0.66, 1.24, 1.16)), colour=DARK, material="metal")
    # Eighteen rounds: nine a side on the shelf over the belts, their noses ahead.
    for s in (-1, 1):
        for row in range(3):
            for k in range(3):
                shell = frame((s * (0.79 + 0.072 * (row % 2) + 0.01), 1.005 + 0.105 * row, -0.30 - 0.53 * k))
                d.add("hull", move(lathe([(-0.25, 0), (-0.25, 0.047), (0.07, 0.045), (0.07, 0)], "z", 9), shell), colour=BRASS, material="metal")
                d.add("hull", move(lathe([(0.07, 0), (0.07, 0.044), (0.13, 0.042), (0.20, 0.016), (0.24, 0.010), (0.24, 0)], "z", 9), shell), colour=(0.13, 0.15, 0.10))
        d.add("hull", *[box((min(s * 0.74, s * 0.97), 0.95, z - 0.012), (max(s * 0.74, s * 0.97), 0.965, z + 0.012)) for z in (-0.15, -0.75, -1.45)], *[rod((s * 0.735, 0.95, z), (s * 0.735, 1.33, z), 0.010, 5) for z in (-0.15, -0.75, -1.45)])

    # The engine in the tail under a lid with louvres, its radiator, a tarpaulin.
    d.block("hull", (-0.46, 0.46, -1.97), (0.46, 1.27, -0.98), 4, base=False, taper=(0.03, 0.03, 0.02, 0.06))
    for x in (-0.20, 0.20):
        d.model("hull", parts.slats(0.15, 0.26, -0.26, 0.024, 8), frame((x, 1.268, -1.46)))
    d.add("hull", move(mu.grip(0.10, 0.04, 0.008), frame((0, 1.268, -1.10))), move(drum(0.05, 0, 0.04, "y", 10), frame((0, 1.268, -1.86))))
    tvp.rolled_sheet(d, "hull", frame((0.0, 1.345, -1.84)), 0.60, 0.085)
    d.add("hull", box((-0.60, 0.46, -1.90), (-0.48, 0.90, -1.15)), box((0.48, 0.46, -1.90), (0.60, 0.90, -1.15)))
    # The rear wall: a grille, a pintle, lamps, a silencer across.
    d.model("hull", parts.slats(0.34, 0.15, -0.15, 0.028, 7), frame((0, 1.16, REAR), ((-1, 0, 0), (0, 0, -1), (0, -1, 0))))
    d.add("hull", box((-0.14, 0.62, REAR - 0.03), (0.14, 0.86, REAR)), box((-0.05, 0.69, REAR - 0.16), (0.05, 0.79, REAR - 0.02)))
    d.add("hull", pipe([(-0.0, 0.74, REAR - 0.14), (0, 0.67, REAR - 0.19), (0, 0.69, REAR - 0.25), (0, 0.76, REAR - 0.25)], 0.022, 6), colour=STEEL, material="metal")
    d.add("hull", move(lathe([(-0.30, 0), (-0.30, 0.055), (-0.28, 0.065), (0.28, 0.065), (0.30, 0.055), (0.30, 0)], "x", 12), frame((-0.36, 0.53, REAR - 0.02))), pipe([(-0.66, 0.53, REAR - 0.02), (-0.70, 0.53, REAR - 0.04), (-0.71, 0.52, REAR - 0.12)], 0.024, 7), colour=parts.RUST, material="metal")
    for s in (-1, 1):
        d.model("hull", parts.tail_light(), frame((s * 0.84, 1.02, REAR), turn(y=180)))
        x0, x1 = mu.span(s, 0.74, 1.02)
        d.add("hull", panel([(x0, 0.935, -1.95), (x1, 0.935, -1.95), (x1, 0.86, -2.20), (x0, 0.86, -2.20)], 0.010))
    d.add("hull", rod((0.30, 1.455, -1.70), (0.30, 1.455, -0.95), 0.016, 6), colour=parts.WOOD)

    # What is painted on it: the army's plate with its little flag ahead and behind, the gun's number.
    out = np.array([0, 0.28, 0.145])
    d.paste("hull", "no-59502", (0.905, 0.870, 2.066), (0.185, 0.062), out)
    d.paste("hull", "belgium", (0.775, 0.870, 2.066), (0.055, 0.062), out)
    d.paste("hull", "no-59502", (0.66, 1.25, REAR - 0.003), (0.28, 0.08), (0, 0, -1))
    d.paste("hull", "belgium", (0.87, 1.25, REAR - 0.003), (0.08, 0.08), (0, 0, -1))
    for s in (-1, 1):
        tvp.sign(d, "no-018", (s * 4, 1.19, 0.92), (-s, 0, 0), (0.22, 0.10), "hull", 0.004)

    d.running(TUB, 0.765, 0.235, 0.038, 0.09, [*[("ct-road", 0.303, z + w * 0.355, 0.262, [(0.065, 0.095)]) for z in (0.70, -0.66) for w in (-1, 1)],
              ("ct-drive", 0.625, 1.83, 0.235, [(0.02, 0.19)]), ("ct-idle", 0.625, -1.83, 0.230, [(0.02, 0.19)]), *[("ct-roll", 0.765, z, 0.070, [(0.06, 0.10)], True) for z in (0.70, -0.66)]], slack=0.05)
    d.inside("engine", (-0.36, 0.48, -1.90), (0.36, 1.15, -1.05), cylinders=8, cylinderDisplacement=0.4525)
    d.inside("ammo", (0.74, 0.96, -1.58), (0.97, 1.30, -0.10))
    d.inside("ammo", (-0.97, 0.96, -1.58), (-0.74, 1.30, -0.10))
    d.inside("fuel", (0.48, 0.47, -1.90), (0.68, 0.90, -1.15))
    return d
