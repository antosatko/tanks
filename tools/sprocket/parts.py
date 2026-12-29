"""Our own models for the parts built into Sprocket, by the start of their GUID.

None of the game's meshes are used: each model is written here from simple solids
at about the size of the part it stands for. In a part's frame +Y or +Z leads
away from the armour it sits on. A model is a list of (shape, colour, material);
the colour PAINT stands for the tank's own paint.
"""

import numpy as np

from shapes import box, drum, flat, join, lathe, move, panel, pipe, rod, turned

PAINT = None
STEEL, DARK, RUST = (0.33, 0.32, 0.30), (0.12, 0.12, 0.12), (0.34, 0.22, 0.15)
LINK = (0.21, 0.165, 0.135)  # Spare links, rusty and dirty.
WOOD, CANVAS, CREAM = (0.48, 0.33, 0.19), (0.42, 0.39, 0.27), (0.62, 0.55, 0.40)
LAMP, RED, HOLE = (0.75, 0.75, 0.68), (0.45, 0.05, 0.03), (0.03, 0.03, 0.03)
GLASS = (0.10, 0.14, 0.16)


def paint(*shapes):
    return (join(*shapes), PAINT, "paint")


def metal(colour, *shapes):
    return (join(*shapes), colour, "metal")


def coloured(colour, *shapes):
    return (join(*shapes), colour, "paint")


def glass(colour, *shapes):
    return (join(*shapes), colour, "glass")


def handle():
    return [paint(pipe([(-0.18, 0, 0), (-0.18, 0, 0.055), (0.18, 0, 0.055), (0.18, 0, 0)], 0.012, 4))]


def hinge(wide, moving):
    leaf = box((-wide, 0, 0.0), (wide, 0.012, 0.045)) if moving else box((-wide, 0, -0.045), (wide, 0.012, 0.0))
    return [paint(leaf, rod((-wide, 0.014, 0), (wide, 0.014, 0), 0.013, 5))]


def strap():
    return [paint(box((-0.015, 0, -0.11), (0.015, 0.012, 0.04)))]


def lug(high, long, thick):
    """An eye to lift by: a plate with a dark hole on either face."""
    plate = panel([(-thick, 0, long), (-thick, high, long * 0.45), (-thick, high, -long * 0.45), (-thick, 0, -long)], thick * 2)
    hole = [drum(high * 0.2, s * thick * 0.9, s * thick * 1.1, "x", 6) for s in (1,)]
    return [paint(plate), metal(HOLE, *hole, *[move(h, np.eye(4), (-1, 1, 1)) for h in hole])]


def tow_loop(wide):
    base = box((-wide, -0.08, 0), (wide, 0.08, 0.025))
    ears = [box((s * 0.05 - 0.014, -0.035, 0.02), (s * 0.05 + 0.014, 0.035, 0.10)) for s in (-1, 1)]
    ring = pipe([(-0.085, 0, 0.08), (-0.085, -0.10, 0.10), (-0.04, -0.17, 0.11), (0.04, -0.17, 0.11), (0.085, -0.10, 0.10), (0.085, 0, 0.08)], 0.018, 5)
    return [paint(base, *ears), metal(STEEL, ring, rod((-0.1, 0, 0.08), (0.1, 0, 0.08), 0.016, 5))]


def tow_hook():
    base = box((-0.25, -0.09, 0), (0.25, 0.09, 0.02))
    hook = pipe([(-0.14, 0, 0.02), (-0.14, 0, 0.13), (0.14, 0, 0.13), (0.14, 0, 0.02)], 0.02, 5)
    return [paint(base), metal(STEEL, hook)]


def tail_light():
    can = drum(0.045, 0, 0.03, "z", 10)
    small = move(drum(0.022, 0, 0.025, "z", 8), at(0.075, 0, 0))
    return [paint(can, small), glass(RED, drum(0.036, 0.03, 0.038, "z", 10))]


def at(x, y, z):
    frame = np.eye(4)
    frame[:3, 3] = x, y, z
    return frame


def headlight(radius=0.10, high=0.13):
    """A lamp on a stalk: its glass looks along +Z."""
    can = lathe([(-0.10, 0), (-0.095, radius * 0.55), (-0.03, radius), (0.075, radius), (0.075, 0)], "z", 12)
    lens = drum(radius * 0.86, 0.075, 0.085, "z", 12)
    return [paint(move(can, at(0, high, 0)), rod((0, 0, 0), (0, high - 0.03, 0), 0.022, 5)), glass(LAMP, move(lens, at(0, high, 0)))]


def guarded_light():
    bars = [pipe([(x, -0.05, 0.12), (x, 0.26, 0.15), (x, 0.28, -0.05), (x, 0, -0.30)], 0.009, 4) for x in (-0.11, 0.08)]
    return headlight(0.085, 0.13) + [paint(*bars, rod((-0.11, 0.26, 0.15), (0.08, 0.26, 0.15), 0.009, 4))]


def viewport(wide, high, low, out, back=-0.05):
    """A driver's visor or periscope: a block with a slit of glass that looks +Z."""
    body = box((-wide, low, back), (wide, high, out))
    middle, slit = (high + low) / 2, (high - low) * 0.12
    return [paint(body, box((-wide * 1.05, high - 0.01, back), (wide * 1.05, high + 0.012, out + 0.025))),
            glass(GLASS, box((-wide * 0.72, middle - slit, out - 0.01), (wide * 0.72, middle + slit, out + 0.004)))]


def sight():
    return [paint(drum(0.05, -0.03, 0.035, "z", 10)), glass(GLASS, drum(0.032, 0.035, 0.04, "z", 10))]


def slats(wide, front, back, high, count):
    """A grille: a frame round dark slats that lie across it."""
    rim = 0.05
    frame = [box((-wide, 0, back), (-wide + rim, high, front)), box((wide - rim, 0, back), (wide, high, front)),
             box((-wide, 0, front - rim), (wide, high, front)), box((-wide, 0, back), (wide, high, back + rim))]
    step = (front - back - 2 * rim) / count
    bars = []
    for i in range(count):
        z = back + rim + (i + 0.2) * step
        bars.append(flat([[(-wide + rim, 0.01, z), (-wide + rim, high * 0.8, z + step * 0.6), (wide - rim, high * 0.8, z + step * 0.6)],
                          [(-wide + rim, 0.01, z), (wide - rim, high * 0.8, z + step * 0.6), (wide - rim, 0.01, z)]]))
    bed = box((-wide + rim, 0, back + rim), (wide - rim, 0.008, front - rim))
    return [paint(*frame), metal(HOLE, bed), paint(*bars)]


def round_vent():
    ring = lathe([(-0.02, 0.48), (0.07, 0.47), (0.07, 0.40), (0.02, 0.40)], "y", 20)
    blades = [turned(box((0.09, 0.02, -0.02), (0.41, 0.045, 0.02)), [(np.cos(a), 0, np.sin(a)), (0, 1, 0), (-np.sin(a), 0, np.cos(a))]) for a in np.arange(8) * np.pi / 4]
    return [paint(ring, *blades, drum(0.12, 0.02, 0.09, "y", 12)), metal(HOLE, drum(0.42, 0, 0.02, "y", 16))]


def elbow_vent():
    hood = panel([(-0.45, 0, -0.24), (-0.45, 0, 0.16), (-0.45, 0.12, 0.16), (-0.45, 0.24, -0.02), (-0.45, 0.24, -0.24)][::-1], 0.9)
    hood = (hood[0] + [0.9 if hood[0][:, :, 0].min() < -0.6 else 0, 0, 0], hood[1])
    return [paint(hood), metal(HOLE, box((-0.40, 0.03, -0.255), (0.40, 0.21, -0.235)))]


def ventilator():
    return [paint(move(lathe([(-0.03, 0), (-0.03, 0.17), (0.02, 0.165), (0.045, 0.09), (0.045, 0)], "y", 14), at(0, 0, 0.17)))]


def small_exhaust():
    return [metal(RUST, pipe([(0, 0.03, 0.15), (0, 0.07, 0.05), (0, 0.075, -0.40)], 0.052, 8)), paint(box((-0.10, 0, 0.04), (0.10, 0.03, 0.19))),
            metal(HOLE, move(drum(0.042, 0, 0.008, "z", 8), at(0, 0.075, -0.408)))]


def drum_exhaust(back, front, x=-0.1):
    """A silencer lying along Z with its pipe behind."""
    can = move(lathe([(back * 0.55, 0), (back * 0.5, 0.105), (front * 0.8, 0.105), (front * 0.85, 0)], "z", 12), at(x, 0.11, 0))
    pipes = pipe([(x, 0.11, back * 0.5), (x, 0.11, back)], 0.04, 7), pipe([(x, 0.11, front * 0.8), (x + 0.15, 0.05, front * 0.9), (x + 0.2, 0, front * 0.9)], 0.045, 6)
    straps = [move(drum(0.112, z, z + 0.03, "z", 12), at(x, 0.11, 0)) for z in (back * 0.35, front * 0.5)]
    return [metal(RUST, can, *pipes), paint(*straps)]


def round_hatch():
    lid = lathe([(-0.02, 0), (-0.02, 0.26), (0.02, 0.26), (0.045, 0.21), (0.045, 0)], "y", 16)
    return [paint(lid, box((-0.08, 0, -0.30), (0.08, 0.04, -0.22)), move(handle()[0][0], at(0, 0, 0) @ LYING, (0.4, 1, 1)))]


# Turns a part made to stand on a wall so that it stands on a floor.
LYING = np.array([[1, 0, 0, 0], [0, 0, 1, 0.04], [0, -1, 0, 0], [0, 0, 0, 1.0]])


def double_hatch():
    leaf = box((0.004, 0.005, -0.22), (0.24, 0.042, 0.22), 0.96)
    return [paint(box((-0.27, -0.005, -0.24), (0.27, 0.012, 0.24)), leaf, move(leaf, np.eye(4), (-1, 1, 1))),
            paint(*[move(handle()[0][0], at(x, 0, 0) @ LYING, (0.3, 1, 1)) for x in (-0.12, 0.12)])]


def oval_hatch():
    return [paint(box((-0.25, 0, -0.28), (0.25, 0.05, 0.28), 0.86), rod((-0.2, 0.025, -0.33), (0.2, 0.025, -0.33), 0.03, 6))]


def cupola(radius, low, high, slits, lid=0.05):
    body = lathe([(low, 0), (low, radius), (high - 0.03, radius * 0.96), (high, radius * 0.86), (high, 0)], "y", 16)
    cover = lathe([(high, 0), (high, radius * 0.74), (high + lid * 0.7, radius * 0.7), (high + lid, radius * 0.5), (high + lid, 0)], "y", 14)
    turn = [(np.sin(a), np.cos(a)) for a in np.arange(slits) * 2 * np.pi / slits]
    y = high - 0.09
    ports = [turned(box((-0.07, y, radius * 0.9), (0.07, y + 0.045, radius * 1.03)), [(c, 0, -s), (0, 1, 0), (s, 0, c)]) for s, c in turn]
    panes = [turned(box((-0.055, y + 0.01, radius * 1.02), (0.055, y + 0.032, radius * 1.04)), [(c, 0, -s), (0, 1, 0), (s, 0, c)]) for s, c in turn]
    return [paint(body, cover, *ports), glass(GLASS, *panes)]


def machine_gun(high, body, barrel, jacket=0.03):
    """A roof machine gun that points to +Z, from where it turns, and its post."""
    gun = [box((-0.035, -0.06, body), (0.035, 0.05, 0.12)), rod((0, 0, 0.1), (0, 0, barrel * 0.45), jacket, 7),
           rod((0, 0, barrel * 0.45), (0, 0, barrel), 0.014, 6), box((-0.03, -0.09, body - 0.06), (0.03, 0.0, body))]
    ammo = box((-0.22, -0.12, -0.10), (-0.03, 0.06, 0.08))
    post = [rod((0, 0, 0), (0, high - 0.05, 0), 0.028, 7), drum(0.07, 0, 0.03, "y", 8)]
    return [metal(DARK, *gun), paint(ammo)], [paint(*post)]


def jerry_can():
    ribs = [rod((s * 0.082, 0.08, -0.11), (s * 0.082, 0.34, 0.11), 0.01, 4) for s in (-1, 1)]
    top = [box((-0.012 + x, 0.40, -0.11), (0.012 + x, 0.445, 0.05)) for x in (-0.045, 0, 0.045)]
    return [paint(box((-0.08, 0, -0.165), (0.08, 0.40, 0.165)), *ribs, *top, box((-0.03, 0.40, 0.07), (0.03, 0.45, 0.13)))]


def fuel_drum():
    can = move(lathe([(-0.31, 0), (-0.31, 0.14), (-0.28, 0.15), (0.28, 0.15), (0.31, 0.14), (0.31, 0)], "x", 14), at(0, 0, 0.17))
    straps = [move(drum(0.158, x - 0.018, x + 0.018, "x", 14), at(0, 0, 0.17)) for x in (-0.17, 0.17)]
    return [paint(can), paint(*straps, *[box((x - 0.018, -0.12, 0), (x + 0.018, 0.12, 0.08)) for x in (-0.17, 0.17)])]


def roll(low, high, radius, axis, middle, straps):
    """Canvas rolled up and tied."""
    ends = (low, 0), (low, radius * 0.86), (low + radius * 0.2, radius), (high - radius * 0.2, radius), (high, radius * 0.86), (high, 0)
    ties = [move(drum(radius * 1.04, a - 0.015, a + 0.015, axis, 9), at(*middle)) for a in straps]
    return [coloured(CANVAS, move(lathe(ends, axis, 9), at(*middle))), coloured(WOOD, *ties)]


def cable(points, radius=0.018):
    ends = [drum_at(points[i], 0.032) for i in (0, -1)]
    return [metal(STEEL, pipe(points, radius, 5), *ends)]


def drum_at(point, radius):
    return move(drum(radius, -0.02, 0.02, "y", 8), at(*point))


def hanging_cable():
    line = [(x, 0.03 - 0.16 * (1 - (x / 0.55) ** 2), 0.05) for x in np.linspace(-0.55, 0.55, 9)]
    second = [(x, y - 0.035 * (1 - (x / 0.55) ** 2) - 0.012, 0.085) for x, y, _ in line]
    return [metal(STEEL, pipe(line, 0.014, 5), pipe(second, 0.014, 5)), paint(*[box((s * 0.55 - 0.02, 0, 0), (s * 0.55 + 0.02, 0.06, 0.10)) for s in (-1, 1)])]


def shovel_and_axe():
    shovel = [rod((-0.1, 0.03, -0.45), (-0.1, 0.03, 0.12), 0.016, 6)]
    axe = [rod((0.1, 0.03, -0.42), (0.1, 0.03, 0.30), 0.016, 6)]
    blade = panel([(-0.19, 0.03, 0.12), (-0.19, 0.03, 0.28), (-0.10, 0.03, 0.34), (-0.01, 0.03, 0.28), (-0.01, 0.03, 0.12)], 0.012)
    head = box((0.02, 0.012, 0.22), (0.20, 0.048, 0.29))
    clamps = [box((x - 0.035, 0, z), (x + 0.035, 0.05, z + 0.03)) for x in (-0.1, 0.1) for z in (-0.25, 0.05)]
    return [coloured(WOOD, *shovel, *axe), metal(STEEL, blade, head), paint(*clamps)]


def cleaning_rods():
    rods = [rod((-0.475, -0.055 + 0.036 * i, 0.045), (0.475, -0.055 + 0.036 * i, 0.045), 0.016, 5) for i in range(4)]
    return [coloured(WOOD, *rods), paint(*[box((x - 0.02, -0.085, 0), (x + 0.02, 0.085, 0.07)) for x in (-0.3, 0, 0.3)])]


def extinguisher():
    can = move(lathe([(-0.30, 0), (-0.30, 0.06), (0.12, 0.06), (0.17, 0.03), (0.21, 0.02), (0.21, 0)], "z", 10), at(-0.12, 0.06, 0))
    cutters = pipe([(0.09, 0.03, -0.45), (0.12, 0.03, 0.2), (0.12, 0.03, 0.46)], 0.018, 5), pipe([(0.17, 0.03, -0.45), (0.13, 0.03, 0.2)], 0.016, 5)
    return [coloured((0.30, 0.09, 0.07), can), metal(STEEL, *cutters), paint(box((-0.19, 0, -0.2), (0.19, 0.03, -0.16)), box((-0.19, 0, 0.02), (0.19, 0.03, 0.06)))]


def stowage(x, y, z, z2):
    lid = box((-x * 1.02, y - 0.05, -z * 1.02), (x * 1.02, y, z2 * 1.02), 0.97)
    locks = [box((s * x * 0.5 - 0.02, y * 0.55, z2), (s * x * 0.5 + 0.02, y * 0.8, z2 + 0.015)) for s in (-1, 1)]
    return [paint(box((-x, 0, -z), (x, y - 0.05, z2)), lid, *locks)]


def sloped_box():
    side = [(0, 0), (0.50, 0), (0.50, -0.22), (0.30, -0.36), (0, -0.36)]
    left = [(-0.51, y, z) for z, y in side]
    body = panel(left[::-1], 1.02)
    if body[0][:, :, 0].min() < -0.6:
        body = panel(left, 1.02)
    return [paint(body, *[box((x - 0.02, -0.12, 0.49), (x + 0.02, 0.01, 0.515)) for x in (-0.3, 0.3)])]


def crate():
    slats_ = [box((-0.6, 0.01 + 0.15 * i, s * 0.31 - 0.015), (0.6, 0.14 + 0.15 * i, s * 0.31 + 0.015)) for i in range(3) for s in (-1, 1)]
    return [coloured(WOOD, box((-0.585, 0.0, -0.30), (0.585, 0.45, 0.30)), *slats_)]


def track_panel():
    return [paint(box((-0.31, -0.33, 0), (0.31, 0.33, 0.52)), *[box((x - 0.015, -0.30, 0.52), (x + 0.015, 0.30, 0.535)) for x in (-0.28, 0.28)])]


def smoke_launcher():
    tubes = [turned(lathe([(-0.12, 0), (-0.12, 0.05), (0.14, 0.05), (0.14, 0.036), (0.08, 0.036), (0.08, 0)], "z", 9), UP_TILT, (0.22, y, 0)) for y in (-0.09, 0.03, 0.15)]
    return [paint(*tubes, box((0, -0.12, -0.03), (0.2, 0.2, 0.01)))]


_t = np.radians(35)
UP_TILT = [(1, 0, 0), (0, np.cos(_t), -np.sin(_t)), (0, np.sin(_t), np.cos(_t))]


def travel_lock():
    arms = [rod((s * 0.10, 0.02, -0.06), (s * 0.05, 0.05, 0.12), 0.014, 5) for s in (-1, 1)]
    return [paint(box((-0.12, 0, -0.08), (0.12, 0.025, -0.03)), *arms, box((-0.065, 0.03, 0.10), (0.065, 0.07, 0.15)))]


def antenna():
    return [metal(DARK, rod((0, 0.12, 0), (0, 1.33, 0), 0.007, 4, end=0.003)), paint(lathe([(0, 0), (0, 0.055), (0.03, 0.05), (0.04, 0.03), (0.13, 0.02), (0.13, 0)], "y", 8))]


def filler(radius=0.08, high=0.035):
    return [paint(lathe([(0, 0), (0, radius), (high * 0.7, radius), (high, radius * 0.8), (high, 0)], "y", 12), box((-radius, high * 0.6, -0.012), (radius, high + 0.012, 0.012)))]


def spool():
    ends = [drum(0.175, z, z + 0.015, "z", 12) for z in (-0.13, 0.13)]
    return [coloured(WOOD, *ends), metal(DARK, drum(0.12, -0.12, 0.13, "z", 12))]


def trim_vane():
    return [coloured(WOOD, box((-1.0, -0.14, 0.0), (1.0, 0.0, 0.03))), paint(*[box((x - 0.03, -0.146, 0.03), (x + 0.03, 0.0, 0.05)) for x in (-0.7, 0, 0.7)])]


def log():
    trunk = move(lathe([(-1.6, 0), (-1.6, 0.14), (1.6, 0.13), (1.6, 0)], "x", 9), at(0, -0.12, 0.16))
    return [coloured((0.33, 0.24, 0.16), trunk), metal(STEEL, *[move(drum(0.15, x - 0.02, x + 0.02, "x", 9), at(0, -0.12, 0.16)) for x in (-1, 1)])]


def ball_mantlet():
    return [paint(turned(lathe([(-0.1, 0), (-0.1, 0.13), (0.10, 0.13), (0.10, 0)], "z", 12), np.eye(3)), box((-0.13, -0.25, -0.02), (0.13, 0.25, 0.10), 1.0))]


def ball_shield():
    return [paint(lathe([(0, 0), (0, 0.075), (0.45, 0.07), (0.45, 0)], "z", 10), box((-0.075, -0.19, 0.0), (0.075, 0.19, 0.14)))]



def applique(long, thick, rivets, cut=False):
    """A plate laid on the armour."""
    x, z = 0.135, long
    if cut:
        rim = [(-x, 0, -z * 0.7), (-x * 0.6, 0, -z), (x * 0.6, 0, -z), (x, 0, -z * 0.7), (x, 0, z * 0.7), (x * 0.6, 0, z), (-x * 0.6, 0, z), (-x, 0, z * 0.7)]
        plate = panel(rim, thick)
    else:
        plate = box((-x, 0, -z), (x, thick, z))
    heads = [drum_y(sx * (x - 0.025), sz * (z * (0.68 if cut else 1) - 0.03), thick) for sx in (-1, 1) for sz in (-1, 0, 1)] if rivets else []
    return [paint(plate, *heads)]


def drum_y(x, z, low):
    return move(drum(0.011, low, low + 0.009, "y", 5), at(x, 0, z))


def fender_line(front, back, drop, rise=0.0):
    """How a mudguard runs from its back to its front, as points (z, y): at the front
    it bends down by `rise`."""
    line = [(back, 0.0), (0.0 if front > 0 and rise else front, 0.0)]
    return line + [(front * 0.6, -rise * 0.35), (front, -rise)] if rise else line


def fender(line, drop, out=0.5):
    """A mudguard over the right track, X outward: its top along `line`, and an edge
    that hangs `drop` down at `out`."""
    top = [panel([(0, y0, a), (0, y1, b), (out, y1, b), (out, y0, a)], 0.012) for (a, y0), (b, y1) in zip(line, line[1:]) if b - a > 1e-6]
    level = [(p, q) for p, q in zip(line, line[1:]) if q[0] < 1e-6 or len(line) == 2]
    lip = [panel([(out, y0, a), (out, y1, b), (out, y1 - drop, b), (out, y0 - drop, a)], 0.015) for (a, y0), (b, y1) in level]
    return [paint(*top, *lip)]


def low_track_panel(slope=0.0):
    side = [(-0.127, 0), (-0.127 + slope, 0.53), (0.144, 0.53), (0.144, 0)]
    if slope:
        body = panel([(-0.255 - 0.255, y, z) for y, z in side], 0.51)
        body = (body[0] - [body[0][:, :, 0].max(), 0, 0], body[1])
        return [paint(body)]
    return [paint(box((-0.5, -0.127, 0), (0.5, 0.144, 0.52)), *[box((x - 0.015, -0.11, 0.52), (x + 0.015, 0.13, 0.535)) for x in (-0.46, 0, 0.46)])]


def mud_chute():
    chute = panel([(-0.20, 0.10, 0.525), (0.20, 0.10, 0.525), (0.20, -0.25, 0.525), (-0.20, -0.25, 0.525)], 0.01)
    return track_panel() + [metal(HOLE, chute)]


def bustle_rack():
    rail = lambda y, z: pipe([(-0.72, y, -0.1), (-0.72, y, z), (0.72, y, z), (0.72, y, -0.1)], 0.014, 5)  # noqa: E731
    posts = [rod((x, -0.22, 0.49), (x, 0.24, 0.49), 0.012, 5) for x in (-0.72, -0.36, 0, 0.36, 0.72)]
    return [paint(rail(-0.22, 0.49), rail(0.24, 0.49), rail(0.0, 0.49), *posts, box((-0.72, -0.235, 0.0), (0.72, -0.22, 0.49))),
            *roll(-0.62, 0.05, 0.13, "x", (0, -0.08, 0.30), (-0.45, -0.1)), coloured((0.33, 0.33, 0.22), box((0.12, -0.21, 0.10), (0.62, 0.10, 0.44), 0.9))]


def hooks():
    bars = [pipe([(x, 0.0, 0.01), (x, 0.0, 0.045), (x, 0.59, 0.045), (x, 0.59, 0.01)], 0.010, 4) for x in (-0.25, 0.25)]
    return [paint(*bars, *[rod((-0.25, y, 0.045), (0.25, y, 0.045), 0.010, 4) for y in (0.05, 0.30, 0.55)])]


def air_filter():
    cans = [move(lathe([(-0.24, 0), (-0.24, 0.12), (0.12, 0.12), (0.18, 0.07), (0.18, 0)], "y", 12), at(x, 0, 0.17)) for x in (-0.17, 0.14)]
    return [paint(*cans, box((-0.30, -0.18, -0.02), (0.28, 0.12, 0.08))), metal(DARK, pipe([(-0.17, 0.17, 0.17), (-0.10, 0.19, 0.10), (0.05, 0.19, 0.10), (0.14, 0.17, 0.17)], 0.045, 6))]


def engine_door():
    return [paint(box((-0.40, 0, -0.30), (0.40, 0.035, 0.30), 0.9), *[rod((x, 0.02, -0.31), (x + 0.12, 0.02, -0.31), 0.02, 5) for x in (-0.3, 0.18)], move(handle()[0][0], LYING, (0.5, 1, 1)))]


def ladder():
    sides = [rod((x, 0.13, -0.3), (x, 0.13, 0.3), 0.014, 5) for x in (-0.33, 0.33)]
    rungs = [rod((-0.33, 0.13, z), (0.33, 0.13, z), 0.012, 5) for z in (-0.2, 0, 0.2)]
    return [paint(*sides, *rungs, *[rod((x, 0, z), (x, 0.13, z), 0.012, 5) for x in (-0.33, 0.33) for z in (-0.2, 0.2)])]


def square_shield():
    return [paint(box((-0.365, -0.357, -0.10), (0.365, 0.364, 0.16), 0.92), box((-0.20, -0.20, 0.10), (0.20, 0.20, 0.256), 0.85))]


def round_shield(wide, high, back, front):
    """A cast mantlet that narrows round the gun."""
    dome = lathe([(back, 0), (back, 1.0), (back + (front - back) * 0.35, 0.93), (front - 0.05, 0.42), (front, 0.36), (front, 0)], "z", 16)
    return [paint(move(dome, np.eye(4), (wide, high, 1)))]


def ball_gun(radius, front):
    """A machine gun's ball in the front plate."""
    ball = lathe([(-0.06, 0), (-0.06, radius), (0.02, radius), (0.03, radius * 0.75), (radius * 0.6, radius * 0.5), (radius * 0.75, 0)], "z", 12)
    return [paint(ball), metal(DARK, rod((0, 0, radius * 0.6), (0, 0, front * 0.75), radius * 0.16, 7), rod((0, 0, front * 0.75), (0, 0, front + 0.12), 0.014, 6))]


def side_port():
    return [paint(lathe([(-0.1, 0), (-0.1, 0.17), (0.03, 0.165), (0.055, 0.12), (0.055, 0)], "z", 12)), metal(HOLE, drum(0.025, 0.055, 0.058, "z", 7))]


def split_hatch(wide, deep, high):
    leaf = box((0.006, 0, -deep), (wide, high, deep), 0.94)
    return [paint(box((-wide * 1.06, -0.08, -deep * 1.04), (wide * 1.06, 0.012, deep * 1.04)), leaf, move(leaf, np.eye(4), (-1, 1, 1))),
            paint(*[move(handle()[0][0], at(x, high - 0.03, 0) @ LYING, (0.3, 1, 1)) for x in (-wide / 2, wide / 2)])]


def tail_skid():
    """The skid that helps a tank over trenches."""
    side = [pipe([(x, 0.05, 0.0), (x, 0.03, 0.55), (x, -0.10, 1.02), (x, -0.38, 0.62), (x, -0.56, 0.05)], 0.025, 5) for x in (-0.60, 0.60)]
    bars = [rod((-0.60, y, z), (0.60, y, z), 0.022, 5) for y, z in ((0.05, 0.02), (0.03, 0.55), (-0.10, 1.02), (-0.38, 0.62), (-0.56, 0.06))]
    struts = [rod((x, 0.04, 0.5), (x, -0.45, 0.35), 0.018, 5) for x in (-0.6, 0.6)]
    return [paint(*side, *bars, *struts, panel([(-0.6, -0.12, 1.01), (0.6, -0.12, 1.01), (0.6, -0.38, 0.63), (-0.6, -0.38, 0.63)], 0.012))]



def engine_deck():
    """A grille over a whole engine bay, on a plate."""
    return [paint(box((-0.86, -0.02, -1.03), (0.86, -0.01, 1.03)))] + slats(0.86, 1.03, -1.03, 0.045, 18)


MODELS = {
    "deck0000": engine_deck,
    "b4df9073": lambda: applique(0.204, 0.011, True), "15e64e21": lambda: applique(0.204, 0.011, False),
    "b7ed7dc6": lambda: applique(0.258, 0.011, True, True), "4402fc6f": low_track_panel, "572d5203": lambda: low_track_panel(0.10), "2985c80f": mud_chute,
    "f8118423": lambda: hinge(0.09, True), "91656f07": filler, "8d56c041": bustle_rack, "69774c13": lambda: stowage(0.41, 0.218, 0.25, 0.25),
    "618917bc": lambda: [(move(s, np.eye(4), (0.47, 0.9, 0.53)), c, m) for s, c, m in round_vent()], "6bcf0b91": hooks, "41215a42": air_filter,
    "947713ad": engine_door, "2433ae9c": ladder, "46bcafa2": square_shield, "db949dca": lambda: round_shield(0.50, 0.30, -0.15, 0.10),
    "54dcafa2": lambda: round_shield(0.576, 0.245, -0.10, 0.248), "e5f49f1b": lambda: round_shield(0.375, 0.382, -0.10, 0.25),
    "76dcafa2": lambda: round_shield(0.44, 0.386, 0.06, 0.60), "e0dadac7": lambda: ball_gun(0.19, 0.30), "c1dcc582": lambda: ball_gun(0.118, 0.236),
    "04f80b7f": side_port, "8af72408": side_port, "b3fa39bc": lambda: split_hatch(0.375, 0.25, 0.07), "d38950d4": tail_skid,
    "9ae5fb63": lambda: cupola(0.50, -0.45, 0.17, 6), "d93c804b": lambda: cupola(0.467, -0.45, 0.25, 8), "c82e3eab": lambda: cupola(0.42, -0.10, 0.12, 4),
    "045a311d": handle, "f9126d84": strap, "e9126d84": lambda: hinge(0.03, False),
    "c9244093": lambda: hinge(0.075, False), "d9244093": lambda: hinge(0.07, True), "e8118423": lambda: hinge(0.09, False),
    "7be1d525": lambda: lug(0.107, 0.099, 0.018), "804d1ab3": lambda: lug(0.074, 0.093, 0.016),
    "eeb1e294": lambda: lug(0.147, 0.099, 0.018), "138645ee": lambda: lug(0.065, 0.077, 0.012),
    "4caacced": lambda: tow_loop(0.15), "c65c7187": lambda: tow_loop(0.13), "cbdd318c": tow_hook,
    "c11cc137": tail_light, "b586f0b7": headlight, "41ea7129": guarded_light, "5fd63d4b": lambda: headlight(0.07, 0.09),
    "70a2c0e8": lambda: viewport(0.127, 0.098, -0.075, 0.06, -0.12), "12b6e525": lambda: viewport(0.11, 0.075, -0.03, 0.10, -0.10),
    "6b1251dc": lambda: viewport(0.19, 0.15, -0.14, 0.045, -0.02), "f90f373f": sight,
    "756a2a65": lambda: slats(0.53, 0.58, -0.58, 0.08, 9), "363d57bc": lambda: slats(0.42, 0.80, -0.70, 0.09, 11),
    "119d2f0a": lambda: slats(0.40, 1.0, -1.0, 0.09, 13), "1c90eddb": round_vent, "5ee2edca": elbow_vent, "bd2616db": ventilator,
    "8bdfa0e2": small_exhaust, "94925e52": lambda: drum_exhaust(-0.60, 0.48, -0.25), "da8aa46d": lambda: drum_exhaust(-0.64, 0.69, -0.1),
    "45331d7f": round_hatch, "d071d36b": double_hatch, "6486f082": oval_hatch,
    "2f577205": lambda: cupola(0.277, -0.18, 0.23, 5), "b5568cfd": lambda: cupola(0.45, -0.25, 0.215, 4), "f898e58a": lambda: cupola(0.50, -0.45, 0.19, 7),
    "381303cf": jerry_can, "ecd3341c": fuel_drum, "7d9815e2": lambda: roll(-0.45, 0.45, 0.13, "x", (0.04, -0.13, 0.14), (-0.25, 0.28)),
    "a89dc3f5": lambda: roll(-0.49, 0.47, 0.08, "z", (-0.16, 0.08, 0), (-0.25, 0.25)) + roll(-0.45, 0.42, 0.075, "z", (0.0, 0.075, 0), (-0.25, 0.25)) + roll(-0.47, 0.45, 0.08, "z", (0.17, 0.08, 0), (-0.25, 0.25)),
    "32be9fff": hanging_cable, "33148e32": lambda: cable([(0.0, 0.022, -2.0), (0.02, 0.022, -1.2), (-0.05, 0.022, -0.4), (0.03, 0.022, 0.6), (0.0, 0.022, 1.6), (0.02, 0.022, 2.6)]),
    "2f657c6e": shovel_and_axe, "4ebf2706": cleaning_rods, "e8fb9555": extinguisher,
    "200a4bde": lambda: stowage(0.30, 0.25, 0.195, 0.165), "ba0853cd": sloped_box, "ee365e3e": crate, "47e83e22": lambda: [coloured(CREAM, box((-0.13, 0, -0.14), (0.13, 0.09, 0.14)))],
    "0e7be1cc": track_panel, "d0ef8659": smoke_launcher, "789f9b43": travel_lock, "30f71011": antenna,
    "18e06294": filler, "a04be2ce": lambda: filler(0.11, 0.045), "7300ee08": spool, "80fc743a": trim_vane, "5ab6e921": log,
    "63e46849": ball_mantlet, "87bcafa2": ball_shield,
}

# Mudguards: how far ahead and back they reach, their edge, and how far they bend down.
FENDERS = {"2bd0bb3b": (1.0, 0.0, 0.12), "12cd5286": (1.0, 0.0, 0.10), "e45e4ac6": (0.35, -1.0, 0.12, 0.18), "59fcb867": (0.227, -0.02, 0.03, 0.24)}

# Machine guns on the roof, which work: height of the post, back and front end.
ROOF_GUNS = {"845303c3": (0.36, -0.40, 0.90), "01c4af63": (0.26, -0.55, 0.96)}

# Inside the tank or no more than a tool of Sprocket's: never drawn.
HIDDEN = {
    "4481135e": "crew seat", "85b83f8c": "ammunition rack", "5e8ab5c7": "fuel tank", "ebcf5eda": "engine", "fbbe2fd4": "steering",
    "5081f19f": "powertrain", "6192f19f": "powertrain", "6b417b04": "transmission", "7a508b04": "transmission", "147d4042": "traverse motor",
    "0c396ede": "laying drive", "e11ce433": "trunnions", "222f379f": "blank mantlet", "99281776": "turret ring",
}
# Built from the blueprint elsewhere: plates, guns, running gear and markings.
ELSEWHERE = {"8f8a9d20", "7f8a9d20", "ef551781", "a57b9148", "7cbbe780", "bfa86d1e", "c56166b7", "e59ff736", "3c589b94", "293e9b84"}
# Parts that stand off the armour and stop a shell: name and thickness in mm.
SPACED = {"200a4bde": 3, "ba0853cd": 3, "ecd3341c": 3, "0e7be1cc": 15, "4402fc6f": 15, "572d5203": 15, "2985c80f": 15, "69774c13": 3, "ee365e3e": 5}
# Cupolas and decks are part of the tank's body.
CUPOLAS = {"2f577205", "b5568cfd", "f898e58a", "9ae5fb63", "d93c804b", "c82e3eab", "deck0000"}
# Modelled for the right side of the tank; mirrored on the left.
SIDED = {*FENDERS, "572d5203"}
