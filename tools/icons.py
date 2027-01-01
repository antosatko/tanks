"""Draws the icons of the battle HUD: python3 tools/icons.py

Writes assets/icons/<name>.png, white, to be tinted in the game. Shapes are SVG
paths: fills cut holes where they overlap, strokes are lines of the width given.
Several come from Mrow's `driving-icons.svg`. Needs nothing but Python.
"""

import math
import re
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).parent.parent / "assets" / "icons"
HIGH = 64  # pixels: about twice what the HUD shows
FINE = 4  # samples a pixel, each way

# Name: (width, height, [(path, stroke width or 0 for a fill)]).
SQUARE, LONG = (24, 24), (64, 22)


def gear(x, y, far, near, hole, teeth=8):
    """A cogwheel, as a path."""
    points = []
    for k in range(teeth):
        for r, off in ((near, -0.30), (far, -0.19), (far, 0.19), (near, 0.30)):
            a = (k + off) * math.tau / teeth
            points.append(f"{x + r * math.cos(a):.2f} {y + r * math.sin(a):.2f}")
    ring = f"M{x - hole} {y}a{hole} {hole} 0 1 0 {2 * hole} 0a{hole} {hole} 0 1 0 {-2 * hole} 0z"
    return f"M{'L'.join(points)}z{ring}"


ICONS = {
    # Shells.
    "ap": (*SQUARE, [("M12 1.5c3 3.300 4.200 6.800 4.200 10.500v6.500H7.800V12c0-3.700 1.200-7.200 4.200-10.500zM7.800 20h8.400v2.500H7.800z", 0)]),
    "apcr": (*SQUARE, [
        ("M12 2.500c2.700 3.300 3.800 6.300 3.800 9.500v9.500H8.200V12c0-3.200 1.100-6.200 3.800-9.500z", 1.7),
        ("M12 6.500l1.700 4.500v8.500h-3.400V11z", 0),
    ]),
    "heat": (*SQUARE, [("M11 1h2v4.500h1l2.500 5.500v11.500h-9V11L10 5.500h1zM12 11.500L9.200 20h5.600z", 0)]),
    "aphe": (*SQUARE, [("M12 1.5c3 3.300 4.200 6.800 4.200 10.500v6.500H7.800V12c0-3.700 1.200-7.200 4.200-10.500zM12 8.500c-1.300 1.300-1.900 2.700-1.900 4.200v3.600h3.800v-3.600c0-1.500-.6-2.900-1.900-4.200zM7.800 20h8.400v2.500H7.800z", 0)]),
    "hesh": (*SQUARE, [("M2.500 1.500h19v2.300h-19zM7.200 18.500V11c0-3.300 1.700-5.700 4.800-5.700s4.800 2.400 4.800 5.700v7.500zM7.200 20h9.600v2.500H7.200z", 0)]),
    "he": (*SQUARE, [("M12 1l2.200 6 5.600-3-3 5.600 6.200 2.400-6.200 2.400 3 5.600-5.600-3L12 23l-2.200-6-5.600 3 3-5.600L1 12l6.200-2.400-3-5.600 5.600 3z", 0)]),
    "flame": (*SQUARE, [("M13 1.500c.5 4 5.800 7 5.800 13a6.800 6.800 0 0 1-13.600 0c0-3.200 1.600-5.200 2.800-7.500.8 1 1.300 2 1.600 3.200C11.600 8 12.800 5 13 1.500z", 0)]),
    # Guns.
    "gun-mg": (*LONG, [("M0 7h3V4h5v2h17V3h7v3h16v1.200h16v2H48v1.300H32v2.500h-6l-2 6h-4.500l1.500-6H9l-1 3.500H3l1-3.500H0z", 0)]),
    "gun-cannon": (*LONG, [("M0 9l6-5h16l5 4.500h28v-2h8v8h-8v-2H27l-4 4H4l-4-3z", 0)]),
    "gun-rocket": (*LONG, [("M12 7h34c6 0 11 2 15 4-4 2-9 4-15 4H12zM2 1.500h9l5 4H7zM2 20.500h9l5-4H7zM3 8.500h7v5H3z", 0)]),
    "gun-flame": (*LONG, [("M0 6h20v10H0zM21.500 8.500H31v5h-9.500zM34 11c6-7 15-9 28-8-6 1.500-7 3-3 4.500 2 1 4 2 4 3.500s-2 2.500-4 3.500c-4 1.500-3 3 3 4.500-13 1-22-1-28-8z", 0)]),
    # Totals.
    "damage": (*SQUARE, [("M1 9.800h9V5l8 7-8 7v-4.800H1zM20 1.500h3V9l-1.800 3L23 15v7.500h-3z", 0)]),
    "blocked": (*SQUARE, [("M12 1.500l8.500 3.200v6.800c0 5.500-3.700 9-8.500 11-4.800-2-8.500-5.500-8.500-11V4.700z", 0)]),
    "kills": (*SQUARE, [("M12 1.800c-5.200 0-8.700 3.500-8.700 8 0 2.900 1.400 4.900 3.600 6v6.400h2.600v-2.700h1.700v2.700h1.600v-2.700h1.700v2.700h2.600v-6.400c2.200-1.100 3.600-3.100 3.600-6 0-4.500-3.500-8-8.700-8zM6.300 10.500a2.200 2.200 0 1 0 4.400 0a2.200 2.200 0 1 0-4.400 0zM13.300 10.500a2.200 2.200 0 1 0 4.400 0a2.200 2.200 0 1 0-4.400 0z", 0)]),
    # Parts of the tank. Tracks and wheels are the left ones, seen from above.
    "engine": (*SQUARE, [("M7 7h9v3h3v2h3v7h-3v-2h-2v3H9l-3-3H4v-6h3zM9 3.500h6v2H9z", 0)]),
    "ammo": (*SQUARE, [("M6.500 3c2 2.500 2.800 5 2.800 7.500V18H3.700v-7.500C3.700 8 4.500 5.500 6.500 3zM17.500 3c2 2.500 2.800 5 2.800 7.500V18h-5.600v-7.500c0-2.500.8-5 2.800-7.500zM3.700 19.300h5.600v2.200H3.700zM14.700 19.300h5.600v2.200h-5.600z", 0)]),
    "fuel": (*SQUARE, [("M12 8l2.200 3.400a2.500 2.500 0 1 1-4.400 0z", 0), ("M5 2.500h14v19H5zM5 7h14M5 17h14", 2)]),
    "turret-ring": (*SQUARE, [("M10.700 1h2.600v9h-2.600zM8.500 14a3.500 3.500 0 1 0 7 0a3.500 3.500 0 1 0-7 0z", 0), ("M4 14a8 8 0 1 0 16 0a8 8 0 1 0-16 0z", 2.200)]),
    "gun": (*SQUARE, [("M1 8h8.500v8H1zM10.500 10.300H19v3.400h-8.500zM19.500 8.500H23v7h-3.500z", 0)]),
    "optics": (*SQUARE, [("M8.800 12a3.200 3.200 0 1 0 6.400 0a3.200 3.200 0 1 0-6.400 0z", 0), ("M1.800 12C4.500 7.500 8 5.300 12 5.300s7.500 2.200 10.200 6.700c-2.700 4.500-6.200 6.700-10.200 6.700S4.500 16.500 1.800 12z", 2)]),
    "track": (*SQUARE, [("M1.500 2h7v20h-7z", 0), ("M12 5h5v14h-5zM21 3v18", 1.600)]),
    "wheels": (*SQUARE, [("M2 2h6v5.500H2zM2 9.300h6v5.500H2zM2 16.500h6V22H2z", 0), ("M12 5h5v14h-5zM21 3v4M21 10v4M21 17v4", 1.600)]),
    # Keys.
    "mouse": (*SQUARE, [("M12 1.800a6.500 6.500 0 0 0-6.500 6.500V10H12z", 0), ("M5.500 8.300a6.500 6.500 0 0 1 13 0v7.400a6.500 6.500 0 0 1-13 0z", 1.800)]),
    "space": (*SQUARE, [("M2 9v6.500h20V9", 2.600)]),
    # What is earned. A token is a flask in a hexagon.
    "silver": (*SQUARE, [
        ("M2 6.500c0-2 3-3.500 7-3.500s7 1.500 7 3.500-3 3.500-7 3.500-7-1.500-7-3.500zM2 9c1.500 1.700 4 2.500 7 2.500s5.500-.8 7-2.500v2.500c-3 .6-5.300 1.700-6.300 3.400-4.400 0-7.700-1.400-7.700-3.400zM2 14c1.500 1.700 4 2.400 7 2.500v3.500c-4 0-7-1.500-7-3.500z", 0),
        ("M10.500 15.800c0-1.800 2.600-3.100 6-3.100s6 1.300 6 3.100-2.600 3.100-6 3.100-6-1.300-6-3.100zM10.500 18.300c1.300 1.400 3.500 2.100 6 2.100s4.700-.7 6-2.100v1.500c0 1.800-2.600 3.100-6 3.100s-6-1.300-6-3.100z", 0),
    ]),
    "token": (*SQUARE, [
        ("M12 1.800l9 5.100v10.200l-9 5.100-9-5.100V6.900z", 1.900),
        ("M9.300 5.800h5.400v1.700h-.9v3.300l3.400 5.400c.6 1-.1 2-1.200 2H8c-1.100 0-1.800-1-1.200-2l3.400-5.400V7.500h-.9zM11.600 8v3.200L10 13.800h4l-1.600-2.600V8z", 0),
    ]),
    "experience": (*SQUARE, [("M12 1.500l3.100 6.700 7.400.9-5.400 5 1.400 7.300-6.500-3.600-6.500 3.600 1.400-7.300-5.400-5 7.400-.9z", 0)]),
    "heart": (*SQUARE, [("M12 21.500C5 16 1.500 12.300 1.500 8c0-3.200 2.400-5.500 5.300-5.500 2.100 0 4 1.100 5.200 3.200 1.200-2.100 3.100-3.200 5.200-3.200 2.900 0 5.300 2.300 5.300 5.500 0 4.300-3.500 8-10.500 13.500z", 0)]),
    "medal": (*SQUARE, [("M5 1h4.500l2.500 5 2.500-5H19l-4.200 8H9.200zM12 8.500a7 7 0 1 0 0 14a7 7 0 1 0 0-14zM12 11l1.400 3 3.300.4-2.400 2.200.6 3.200-2.900-1.600-2.900 1.600.6-3.200-2.400-2.200 3.300-.4z", 0)]),
    "victory": (*SQUARE, [("M6.500 2h11v7.500c0 3.300-2.200 5.700-4.400 6.200v2.800h3.400V22h-9v-3.500h3.400v-2.800C8.700 15.200 6.500 12.800 6.500 9.500z", 0), ("M6.500 4.500H2.500c0 4 1.500 6.300 4.700 6.800M17.500 4.500h4c0 4-1.500 6.300-4.700 6.800", 1.700)]),
    "defeat": (*SQUARE, [("M5.200 1.500v21", 2.200), ("M7.500 2.500h13.800l-3.300 4.800 3.300 4.700h-5.200l-2-2.300-1.800 2.600-2.300-2.200-2.500 2.400z", 0)]),
    # The garage.
    "garage": (*SQUARE, [("M12 1.500l10.500 6V22H19V10.500H5V22H1.500V7.500zM6.800 12.300h10.400v2.200H6.800zM6.800 16h10.400v2.200H6.800zM6.800 19.700h10.400V22H6.800z", 0)]),
    "tree": (*SQUARE, [("M9 1.500h6v5.500H9zM1.500 17h6v5.500h-6zM9 17h6v5.500H9zM16.500 17h6v5.500h-6z", 0), ("M12 6.500V17.500M4.500 17.500V12h15v5.500", 1.700)]),
    "lock": (*SQUARE, [("M4 10.500h16V22H4zM12 13.300a1.900 1.900 0 0 0-1 3.500V19.500h2v-2.700a1.900 1.900 0 0 0-1-3.500z", 0), ("M7.300 11V7.500a4.700 4.700 0 0 1 9.400 0V11", 2.300)]),
    "paint": (*SQUARE, [("M2.500 2.500h15.500v6.500H2.500zM9.800 15h3.400v7.500H9.800z", 0), ("M18 5.700h3.200v6H11.500V15.500", 1.700)]),
    "upgrade": (*SQUARE, [("M21.700 6.200a6 6 0 0 1-8.100 7.400L6.300 21a2.400 2.400 0 0 1-3.400-3.400l7.400-7.300a6 6 0 0 1 7.400-8.100L14 5.900l.7 3.400 3.400.7z", 0)]),
    "battles": (*SQUARE, [
        ("M2.500 2.500c3.300.3 5.700 1.300 7.500 3.100l11 11-4.400 4.400-11-11C3.800 8.200 2.800 5.800 2.500 2.500z", 0),
        ("M21.500 2.500c-3.300.3-5.700 1.300-7.500 3.100L13.300 6.300l4.400 4.400.7-.7c1.800-1.800 2.800-4.200 3.100-7.500zM6.300 13.300L3 16.600 7.400 21l3.300-3.300z", 0),
    ]),
    "play": (*SQUARE, [("M5 2.500l16 9.500-16 9.500z", 0)]),
    "players": (*SQUARE, [
        ("M4.800 7.500a3.700 3.700 0 1 0 7.400 0a3.700 3.700 0 1 0-7.400 0zM1.500 20.500v-2.500c0-3.300 2.800-5.300 7-5.300s7 2 7 5.300v2.500z", 0),
        ("M14 4.300a3.500 3.500 0 1 1 0 6.400c.8-2 .8-4.400 0-6.400zM16 12.800c3.900.2 6.500 2 6.500 5v2.700h-5.200v-2.700c0-2-.4-3.700-1.300-5z", 0),
    ]),
    "settings": (*SQUARE, [(gear(12, 12, 11, 8, 3.4), 0)]),
    "shot": (*SQUARE, [("M22.800 12c-2.900 2.800-5.900 4-9.300 4H9.800V8h3.700c3.400 0 6.400 1.200 9.300 4z", 0), ("M7.500 8.900H3M7.500 12H.8M7.500 15.100H3", 1.700)]),
    # How the garage shows a tank.
    "view-classic": (*SQUARE, [("M5.500 6h7l1.500 1.200v3.800h6.500l2 2.500-2.800 5.700H4L1.200 15.500 2.500 11h3z", 0), ("M14 8.500H23.500", 1.900)]),
    "view-armour": (*SQUARE, [("M12 2.500l7.700 3v6c0 4.900-3.300 8-7.700 9.900-4.400-1.900-7.700-5-7.700-9.900v-6z", 1.900), ("M12 5.300v12.900c-3-1.500-5-3.700-5-6.900V7.200z", 0)]),
    "view-effective": (*SQUARE, [("M12 3.500l2.500-1 7.300 2.800v6.200c0 4.900-3.100 8-7.300 9.900-3.500-1.500-6.200-3.900-7-7.400M1.300 4.500l9.200 5.300", 2), ("M16 13l-8-.5 3.500-6.100z", 0)]),
    "view-modules": (*SQUARE, [("M1.500 20.500V9.500h3.700V4h10.300v5.500h7v11z", 1.800), (gear(12, 14.2, 5, 3.5, 1.5), 0)]),
}


def flat(path):
    """The lines of a path: for each, its points and whether it is closed."""
    parts = re.findall(r"[a-zA-Z]|-?(?:\d+\.?\d*|\.\d+)", path)
    lines, line, at, i, do = [], [], (0.0, 0.0), 0, ""
    bend = None

    def take(n):
        nonlocal i
        i += n
        return [float(x) for x in parts[i - n : i]]

    while i < len(parts):
        if parts[i].isalpha():
            do = parts[i]
            i += 1
        kind = do.upper()
        base = at if do.islower() else (0.0, 0.0)
        old = bend
        bend = None
        if kind == "Z":
            lines.append((line, True))
            at = line[0]
            line = [at]
            continue
        if kind == "M":
            if len(line) > 1:
                lines.append((line, False))
            x, y = take(2)
            at = (base[0] + x, base[1] + y)
            line = [at]
            do = "l" if do == "m" else "L"
            continue
        if kind == "H":
            at = (base[0] + take(1)[0], at[1])
            line.append(at)
        elif kind == "V":
            at = (at[0], base[1] + take(1)[0])
            line.append(at)
        elif kind == "L":
            x, y = take(2)
            at = (base[0] + x, base[1] + y)
            line.append(at)
        elif kind in "CS":
            n = take(6 if kind == "C" else 4)
            p = [(base[0] + n[k], base[1] + n[k + 1]) for k in range(0, len(n), 2)]
            if kind == "S":
                p.insert(0, (2 * at[0] - old[0], 2 * at[1] - old[1]) if old else at)
            for k in range(1, 13):
                t = k / 12
                w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
                line.append(tuple(sum(a * q[c] for a, q in zip(w, [at, *p])) for c in (0, 1)))
            bend, at = p[1], p[2]
        elif kind == "A":
            r, _, _, large, sweep, x, y = take(7)
            to = (base[0] + x, base[1] + y)
            line += arc(at, to, r, large > 0, sweep > 0)
            at = to
        else:
            raise ValueError(f"{do} in {path}")
    if len(line) > 1:
        lines.append((line, False))
    return lines


def arc(a, b, r, large, sweep):
    """Points on a circle of radius r from a to b, as SVG goes."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    r = max(r, d / 2)
    off = math.sqrt(max(0.0, r * r - d * d / 4)) * (1 if large != sweep else -1)
    c = ((a[0] + b[0]) / 2 - dy / d * off, (a[1] + b[1]) / 2 + dx / d * off)
    start = math.atan2(a[1] - c[1], a[0] - c[0])
    turn = (math.atan2(b[1] - c[1], b[0] - c[0]) - start) % math.tau
    turn = turn if sweep else turn - math.tau
    n = max(4, int(abs(turn) * 6))
    return [(c[0] + r * math.cos(start + turn * k / n), c[1] + r * math.sin(start + turn * k / n)) for k in range(1, n + 1)]


def outlines(lines, wide):
    """What covers a stroke: a box along every piece, and a disc at every corner."""
    for points, closed in lines:
        loop = points + points[:1] if closed else points
        for (ax, ay), (bx, by) in zip(loop, loop[1:]):
            d = math.hypot(bx - ax, by - ay)
            if d < 1e-6:
                continue
            nx, ny = (ay - by) / d * wide / 2, (bx - ax) / d * wide / 2
            yield [(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)]
        for x, y in points if closed else points[1:-1]:
            yield [(x + wide / 2 * math.cos(k * math.tau / 16), y + wide / 2 * math.sin(k * math.tau / 16)) for k in range(16)]


def fill(rows, polygons, scale):
    """Marks the samples inside an odd number of the polygons."""
    for j, row in enumerate(rows):
        y = (j + 0.5) / scale
        cuts = []
        for p in polygons:
            for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
                if (ay > y) != (by > y):
                    cuts.append((ax + (y - ay) * (bx - ax) / (by - ay)) * scale)
        cuts.sort()
        for a, b in zip(cuts[::2], cuts[1::2]):
            for i in range(max(0, math.ceil(a - 0.5)), min(len(row), math.ceil(b - 0.5))):
                row[i] = 1


def draw(wide, high, shapes):
    scale = HIGH / high * FINE
    width = round(wide * HIGH / high)
    rows = [bytearray(width * FINE) for _ in range(HIGH * FINE)]
    for path, stroke in shapes:
        lines = flat(path)
        if stroke:
            for polygon in outlines(lines, stroke):
                fill(rows, [polygon], scale)
        else:
            fill(rows, [p for p, _ in lines], scale)
    out = bytearray()
    for y in range(HIGH):
        out.append(0)
        for x in range(width):
            n = sum(sum(rows[y * FINE + k][x * FINE : (x + 1) * FINE]) for k in range(FINE))
            out += bytes((255, 255, 255, n * 255 // FINE**2))
    return width, out


def png(width, height, pixels):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(bytes(pixels), 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, icon in ICONS.items():
        width, pixels = draw(*icon)
        (OUT / f"{name}.png").write_bytes(png(width, HIGH, pixels))
    print(f"{len(ICONS)} icons in {OUT}")
