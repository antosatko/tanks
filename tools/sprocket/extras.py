"""Details of our own for tanks whose blueprint is plain. They are only to be seen:
the armour and the modules come from the blueprint alone.

Each function gives a list of (node, shape, colour, material) in Sprocket's frame of
the vehicle: X to the right, Y up, Z ahead.
"""

import numpy as np

import parts
from parts import CANVAS, DARK, GLASS, HOLE, LAMP, PAINT, STEEL
from shapes import box, drum, join, move, pipe, rod

ORANGE = (0.60, 0.25, 0.04)


def frame(point, out, lies=True, ahead=(0, 0, 1)):
    """Where a part goes that leads away along `out`: with its Y if it `lies` there,
    else with its Z and upright."""
    out = np.array(out, float) / np.linalg.norm(out)
    if lies:
        z = np.array(ahead, float) - out * (np.array(ahead) @ out)
        z /= np.linalg.norm(z)
        axes = np.cross(out, z), out, z
    else:
        x = np.cross((0, 1, 0), out)
        x /= np.linalg.norm(x)
        axes = x, np.cross(out, x), out
    at = np.eye(4)
    at[:3, :3], at[:3, 3] = np.array(axes).T, point
    return at


def dana():
    out = []

    def put(node, model, *place, scale=1.0, **how):
        at = frame(*place, **how) if place else np.eye(4)
        out.extend((node, move(s, at, (scale,) * 3), c, m) for s, c, m in model)

    def paint(node, *shapes):
        put(node, [(join(*shapes), PAINT, "paint")])

    def window(node, point, normal, wide, high):
        """An armoured pane in its frame, with the shutter folded away above it."""
        rim, w, h = 0.045, wide / 2, high / 2
        bars = [box((-w - rim, -h - rim, 0), (w + rim, -h, 0.035)), box((-w - rim, h, 0), (w + rim, h + rim, 0.035)),
                box((-w - rim, -h, 0), (-w, h, 0.035)), box((w, -h, 0), (w + rim, h, 0.035))]
        lid = box((-w, h + rim * 1.4, 0.0), (w, h + rim * 1.4 + high * 0.55, 0.025))
        put(node, [(join(*bars, lid), PAINT, "paint"), (box((-w, -h, 0), (w, h, 0.012)), GLASS, "glass")], point, normal, False)

    def door(node, point, normal, wide, high, hinges=2):
        w, h = wide / 2, high / 2
        put(node, [(box((-w, -h, 0), (w, h, 0.018)), PAINT, "paint")], point, normal, False)
        ears = [rod((-w, y - 0.05, 0.02), (-w, y + 0.05, 0.02), 0.018, 6) for y in np.linspace(-h * 0.6, h * 0.6, hinges)]
        grip = pipe([(w * 0.7, -0.07, 0.015), (w * 0.7, -0.07, 0.06), (w * 0.7, 0.07, 0.06), (w * 0.7, 0.07, 0.015)], 0.011, 5)
        put(node, [(join(*ears), PAINT, "paint"), (grip, DARK, "metal")], point, normal, False)

    def rail(node, a, b, off, radius=0.013):
        a, b, off = (np.array(v, float) for v in (a, b, off))
        paint(node, pipe([a, a + off, b + off, b], radius, 5))

    screen, nose = (0, 0.74, 0.68), (0, 0.7, 0.7)
    paint("hull", box((-1.05, 0.2, 4.86), (1.05, 0.33, 5.06)))  # The bumper.
    for s in (-1, 1):
        # The cab.
        window("hull", (s * 0.62, 1.0, 4.27), screen, 0.66, 0.30)
        paint("hull", rod((s * 0.62, 0.83, 4.475), (s * 0.75, 1.08, 4.215), 0.008, 4))  # A wiper.
        side = (s * 0.95, 0.317, 0)
        door("hull", (s * 1.355, 1.02, 3.45), side, 0.72, 0.48)
        window("hull", (s * 1.33, 1.1, 3.5), side, 0.36, 0.17)
        put("hull", parts.round_hatch(), (s * 0.78, 1.33, 3.35), (0, 1, 0), scale=0.85)
        put("hull", parts.sight(), (s * 0.45, 1.33, 3.74), (0, 1, 0))
        put("hull", parts.guarded_light(), (s * 1.12, 0.72, 4.57), (0, 1, 0))
        paint("hull", box((s * 0.88 - 0.07, 0.62, 4.62), (s * 0.88 + 0.07, 0.7, 4.72)))
        out.append(("hull", box((s * 0.88 - 0.055, 0.632, 4.72), (s * 0.88 + 0.055, 0.69, 4.727)), ORANGE, "glass"))
        put("hull", parts.tow_loop(0.1), (s * 0.55, 0.5, 4.80), nose, lies=False)
        # Mirrors on their arms.
        arm = [(s * 1.38, 0.9, 4.35), (s * 1.66, 0.98, 4.42), (s * 1.66, 1.25, 4.42)]
        paint("hull", pipe(arm, 0.013, 5), box((s * 1.66 - 0.085, 1.0, 4.40), (s * 1.66 + 0.085, 1.26, 4.44)))
        out.append(("hull", box((s * 1.66 - 0.07, 1.015, 4.392), (s * 1.66 + 0.07, 1.245, 4.40)), LAMP, "glass"))
        # A step below the cab, mud flaps behind the wheels.
        rail("hull", (s * 1.2, 0.38, 4.6), (s * 1.2, 0.38, 4.2), (0, -0.24, 0), 0.016)
        for z in (1.02, -3.06):
            out.append(("hull", box((s * 1.15 - 0.27, -0.33, z), (s * 1.15 + 0.27, 0.05, z + 0.02)), DARK, "rubber"))
        # Lockers between the axles.
        for z in (0.68, 0.18):
            door("hull", (s * 1.44, 0.28, z), (s, 0, 0), 0.42, 0.40)
        rail("hull", (s * 1.3, 0.76, 1.3), (s * 1.3, 0.76, 2.6), (0, 0.09, 0))
        paint("hull", box((s * 1.44 - 0.005, 0.735, -1.42), (s * 1.44 + 0.03, 0.765, 2.86)))
        # The engine bay: louvres, lids, lights.
        slots = [box((s * 1.44 - 0.01, 0.84, z), (s * 1.44 + 0.022, 1.04, z + 0.035)) for z in np.arange(-2.5, -1.6, 0.11)]
        paint("hull", *slots)
        put("hull", parts.slats(0.30, 0.42, -0.42, 0.05, 9), (s * 1.0, 1.21, -2.0), (0, 1, -0.07))
        door("hull", (s * 1.44, 0.87, -3.42), (s, 0, 0), 0.62, 0.22)
        put("hull", parts.handle(), (s * 1.0, 1.045, -3.42), (0, 1, -0.07))
        put("hull", parts.tail_light(), (s * 1.24, 0.86, -3.84), (0, 0, -1), lies=False)
        put("hull", parts.tow_loop(0.1), (s * 0.62, 0.6, -3.84), (0, 0, -1), lies=False)
        for y in (0.62, 0.8, 0.96):
            rail("hull", (s * 0.95 - 0.13, y, -3.84), (s * 0.95 + 0.13, y, -3.84), (0, 0, -0.07))
        # The halves of the turret.
        slope, belly, back = (s * 0.8, 0.6, 0), (s * 0.91, -0.41, 0), (0, 0.61, -0.79)
        put("turret-0", parts.round_hatch(), (s * 0.78, 1.99, 0.15), (0, 1, 0))
        put("turret-0", parts.ventilator(), (s * 0.62, 1.99, -0.42), (0, 1, 0))
        put("turret-0", parts.viewport(0.13, 0.075, -0.01, 0.13), (s * 0.95, 1.99, 0.72), (0, 1, 0))
        window("turret-0", (s * 0.74, 1.58, 2.14), (0, 0.47, 0.88), 0.30, 0.13)
        door("turret-0", (s * 0.78, 1.69, -0.95), back, 0.62, 0.52, 3)
        rail("turret-0", (s * 1.29, 1.9, 0.1), (s * 1.29, 1.9, 1.3), np.array(slope) * 0.07)
        rail("turret-0", (s * 1.5, 1.61, -0.3), (s * 1.5, 1.61, 0.5), np.array(slope) * 0.07)
        for z in (-0.2, 1.7):
            put("turret-0", parts.lug(0.09, 0.07, 0.015), (s * 1.12, 1.99, z), (0, 1, 0))
        # Tarpaulins and boxes on brackets along the sides.
        low = np.array([s * 1.53, 1.17, 0])
        put("turret-0", [(box((-0.32, -0.15, 0), (0.32, 0.15, 0.16), 1.0), PAINT, "paint"),
                         (join(*[box((x - 0.015, -0.155, -0.0), (x + 0.015, 0.155, 0.168)) for x in (-0.2, 0.2)]), DARK, "paint")],
            low + (0, 0, 0.95 if s > 0 else 0.2), belly, lies=False)
        # Recoil cylinders on both sides of the barrel.
        tube = drum(0.055, 0.75, 2.15, "z", 10), drum(0.035, 2.15, 2.3, "z", 8)
        side_ = np.eye(4)
        side_[:3, 3] = s * 0.115 - 0.016, 1.505, 0
        out.append(("gun-0", move(join(*tube), side_), PAINT, "paint"))
    clamps = [box((-0.2, 1.44, z), (0.17, 1.60, z + 0.05)) for z in (1.7, 2.05)]
    paint("gun-0", *clamps)
    # The loader's tray and arm between the halves, open to the sky.
    paint("turret-0", box((-0.17, 1.94, -0.1), (0.17, 1.965, 0.95)), box((-0.17, 1.965, -0.1), (-0.14, 2.05, 0.95)), box((0.14, 1.965, -0.1), (0.17, 2.05, 0.95)))
    out.append(("turret-0", join(rod((0.0, 1.98, -0.05), (0.0, 1.98, 0.9), 0.05, 8), rod((0.0, 1.98, 0.9), (0.0, 1.98, 1.02), 0.075, 10)), STEEL, "metal"))
    # What only one side has.
    put("turret-0", parts.cupola(0.27, 0.0, 0.13, 6), (-0.78, 1.99, 0.95), (0, 1, 0))
    put("turret-0", parts.headlight(0.12, 0.14), (0.62, 1.99, 1.62), (0, 1, 0))
    put("turret-0", parts.antenna(), (1.0, 1.99, -0.5), (0, 1, 0))
    put("turret-0", parts.antenna(), (-1.0, 1.99, -0.5), (0, 1, 0), scale=0.7)
    # The barrel's rest on the cab, a grille and the exhaust behind, tools on the deck.
    paint("hull", *[pipe([(s * 0.3, 1.33, 3.6), (s * 0.17, 1.52, 3.6), (s * 0.12, 1.47, 3.6)], 0.025, 6) for s in (-1, 1)], box((-0.34, 1.33, 3.55), (0.34, 1.35, 3.65)))
    put("hull", parts.slats(0.42, 0.32, -0.32, 0.05, 8), (0, 1.125, -3.42), (0, 1, -0.07))
    put("hull", parts.slats(0.42, 0.38, -0.38, 0.04, 8), (0, 1.29, -2.0), (0, 1, -0.07))
    out.append(("hull", join(drum(0.1, -2.95, -2.1, "z", 12), rod((0, 0, -2.95), (0.0, 0.1, -3.15), 0.045, 8)), (0.34, 0.22, 0.15), "metal"))
    out[-1] = ("hull", move(out[-1][1], frame((-1.24, 1.27, 0), (0, 1, 0))), *out[-1][2:])
    put("hull", parts.shovel_and_axe(), (0.9, 0.76, 2.1), (0, 1, 0))
    put("hull", parts.jerry_can(), (-1.15, 0.76, 1.55), (0, 1, 0))
    put("hull", parts.jerry_can(), (-1.15, 0.76, 1.95), (0, 1, 0))
    roll, x = drum(0.11, -0.5, 0.5, "x", 10), np.eye(4)
    x[:3, 3] = 0, 1.31, -1.62
    out.append(("hull", move(roll, x), CANVAS, "paint"))
    out.append(("hull", join(*[move(drum(0.114, k - 0.02, k + 0.02, "x", 10), x) for k in (-0.3, 0.3)]), HOLE, "paint"))
    return out


EXTRAS = {"vz. 77 DANA": dana}
