"""A tank's paint: its colours and pattern at any point, and the maps of its tracks."""

import zlib

import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter

from looks import LOOKS


def linear(colour):
    colour = np.asarray(colour, float)
    return np.where(colour <= 0.04045, colour / 12.92, ((np.maximum(colour, 0.04045) + 0.055) / 1.055) ** 2.4)


@njit(cache=True)
def _noise(points, seed):
    out = np.empty(len(points))
    for i in range(len(points)):
        cell, part, total = np.empty(3, np.int64), np.empty(3), 0.0
        for k in range(3):
            value = points[i, k] + 1000.0
            cell[k] = int(np.floor(value))
            share = value - cell[k]
            part[k] = share * share * (3 - 2 * share)
        for corner in range(8):
            h, weight = seed * 2654435761, 1.0
            for k, prime in enumerate((73856093, 19349663, 83492791)):
                step = corner >> k & 1
                h ^= (cell[k] + step) * prime
                weight *= part[k] if step else 1 - part[k]
            h = (h ^ (h >> 13)) * 1274126177 & 0x7FFFFFFF
            total += weight * ((h ^ (h >> 16)) % 65536 / 32767.5 - 1)
        out[i] = total
    return out


def noise(points, seed):
    """Smooth noise about 0, within 1, with features about 1 unit wide."""
    points = np.ascontiguousarray(points, float)
    return _noise(points.reshape(-1, 3), seed).reshape(points.shape[:-1])


@njit(cache=True)
def _cells(points, seed):
    """For each point the two nearest seeds of a jittered grid: the first one's
    number, 0 to 1, and how much further the second is."""
    pick, edge = np.empty(len(points)), np.empty(len(points))
    for i in range(len(points)):
        x, y, z = np.floor(points[i, 0]), np.floor(points[i, 1]), np.floor(points[i, 2])
        one, two, best = 1e9, 1e9, 0
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    h = (int(x + a) * 73856093 ^ int(y + b) * 19349663 ^ int(z + c) * 83492791 ^ seed * 2654435) & 0x7FFFFFFF
                    h = (h ^ h >> 13) * 1274126177 & 0x7FFFFFFF
                    p, q, r = (h & 1023) / 1023, (h >> 10 & 1023) / 1023, (h >> 20 & 1023) / 1023
                    d = np.sqrt((x + a + p - points[i, 0]) ** 2 + (y + b + q - points[i, 1]) ** 2 + (z + c + r - points[i, 2]) ** 2)
                    if d < one:
                        one, two, best = d, one, h
                    elif d < two:
                        two = d
        pick[i], edge[i] = (best * 7919 & 0xFFFF) / 65535, two - one
    return pick, edge


def cells(points, seed):
    return _cells(np.ascontiguousarray(points, float), seed)


def step(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


class Paint:
    """What `looks.py` says of a tank, worked out for points in the vehicle's frame."""

    def __init__(self, name):
        self.seed = zlib.crc32(name.encode()) % 100000
        self.look = look = LOOKS[name]
        self.colours = np.array(look.colours, float)
        self.wheels = self.colours[look.wheels]

    def at(self, points):
        """The colour in sRGB of each point."""
        look, points = self.look, np.asarray(points, float).reshape(-1, 3)
        out = np.repeat(self.colours[:1], len(points), axis=0)
        # A brush leaves a hard edge, a spray gun one some centimetres wide.
        soft = look.soft / look.size
        slant = np.array([[1, 0, 0], [0, np.cos(0.9), -np.sin(0.9)], [0, np.sin(0.9), np.cos(0.9)]])
        p = points @ slant.T / look.size

        def lay(k, field):
            nonlocal out
            share = step(-soft, soft, field)[:, None]
            out = out * (1 - share) + self.colours[k] * share

        if look.pattern == "patches":
            for k in range(len(self.colours) - 1, 0, -1):
                q = p * [1, 1 / look.pull, 1]
                lay(k, noise(q, self.seed + 2 * k) + 0.35 * noise(q * 2.3, self.seed + 2 * k + 1) - look.rare)
        elif look.pattern == "splinter":
            pick, edge = cells(p * [1, 1 / look.pull, 1] * 0.8, self.seed)
            which = np.minimum((pick * len(self.colours)).astype(int), len(self.colours) - 1)
            out = self.colours[which]
        elif look.pattern == "stripes":
            bend = 0.35 * noise(points * 0.9, self.seed) + 0.12 * noise(points * 3.1, self.seed + 1)
            along = (points[:, 2] + 0.45 * points[:, 1]) / look.size + bend
            for k in range(1, len(self.colours)):
                lay(k, (np.sin((along + (k - 1) / 2) * 2 * np.pi) - 0.35 - look.rare) * 0.4)
        elif look.pattern == "spots":
            for k in range(1, len(self.colours)):
                pick, _ = cells(p * 1.6 + 7.7 * k, self.seed + k)
                lay(k, noise(p * 2.6, self.seed + k) - 0.25 - look.rare)
        elif look.pattern == "winter":
            lay(1, 0.55 + 0.5 * noise(points * 1.7, self.seed) + 0.45 * noise(points * 7, self.seed + 1) + 0.25 * noise(points * [30, 5, 30], self.seed + 2) - look.rare)
        return out


# --- tracks -------------------------------------------------------------------

TRACK = 512


def track_maps(links, seed, mud, blocks=False):
    """One metre of track by 1 in V as (colour in linear light, height in metres,
    roughness, metal, wear, dirt): the outer face of the links, the inner face with
    its guide teeth, and their edge."""
    n = TRACK
    u = (np.arange(n) + 0.5) / n * links % 1
    v = (np.arange(n) + 0.5) / n
    U, V = np.meshgrid(u, v)
    turn = np.meshgrid((np.arange(n) + 0.5) / n * 2 * np.pi, v)[0]
    # Points on a cylinder, so that the noise closes after a metre.
    ring = np.stack([np.cos(turn) / 2 / np.pi, np.sin(turn) / 2 / np.pi, V], axis=-1)
    rough, fine = noise(ring * 24, seed), noise(ring * 90, seed + 1)
    outer, inner = V < 0.44, (V >= 0.44) & (V < 0.885)
    across = np.where(outer, V / 0.44, (V - 0.44) / 0.445)
    mid, off = np.abs(U - 0.5), np.abs(across - 0.5)
    bump = lambda d, half, slope: np.clip((half - d) / slope, 0, 1)  # noqa: E731
    high = np.full((n, n), 0.010)
    # Outside: a broad grouser, a pad on either side of it and rims.
    high += outer * 0.016 * bump(mid, 0.13, 0.05) * bump(off, 0.47, 0.03)
    high += outer * 0.007 * bump(np.abs(mid - 0.30), 0.06, 0.04) * bump(np.abs(off - 0.24), 0.12, 0.04)
    # Inside: two smooth paths for the wheels, a tooth between them.
    path = inner * bump(np.abs(off - 0.27), 0.15, 0.03)
    high += 0.006 * path + inner * 0.022 * bump(off, 0.075, 0.03) * bump(mid, 0.28, 0.14)
    # The joint between two links with the ends of its pin.
    gap = bump(0.5 - mid, 0.085, 0.03)
    pins = bump(np.hypot((0.5 - mid) * 1.0, np.abs((off * 8) % 1 - 0.5) * 0.5), 0.10, 0.05) * (off < 0.48)
    high = high * (1 - gap) + gap * (0.001 + 0.007 * pins)
    high += 0.0011 * rough + 0.0004 * fine
    top = np.clip((high - 0.018) / 0.008, 0, 1)
    worn = np.clip(np.maximum(top * outer, 0.85 * path) * (0.75 + 0.6 * rough), 0, 1)
    steel, rust = np.array([0.26, 0.255, 0.25]), np.array([0.075, 0.048, 0.032])
    base = np.array([0.055, 0.050, 0.046])
    colour = base + (rust - base) * np.clip(0.45 + 0.9 * rough, 0, 1)[..., None]
    colour += (steel - colour) * (worn * 0.8)[..., None]
    low = gaussian_filter(high, 9, mode="wrap") - high
    dirt = np.clip(0.42 + low * 45 + 0.35 * rough + 0.2 * fine - 0.55 * worn, 0, 1)
    cover = np.clip((dirt - 0.85 + 0.85 * mud) / 0.45, 0, 1) * 0.85
    colour += (np.array([0.135, 0.100, 0.066]) - colour) * cover[..., None]
    shade = np.clip(1 - np.clip(low * 60, 0, 0.75), 0.25, 1)
    roughness = 0.80 - 0.42 * worn + (0.95 - 0.80 + 0.42 * worn) * cover
    metal = (0.35 + 0.55 * worn) * (1 - cover)
    if blocks:  # Seen from its side the belt is a row of blocks with bright edges and nothing between them.
        ends = V >= 0.885
        colour *= 1 - (ends * 0.55 + ~ends * 0.35)[..., None] * np.clip((mid - 0.33) / 0.03, 0, 1)[..., None]
        colour *= 1 - 0.85 * (ends * np.clip((mid - 0.35) / 0.03, 0, 1))[..., None]
        rim = ends * np.clip(1 - np.maximum(np.abs(V - 0.928) / 0.005, (mid - 0.34) / 0.02), 0, 1)
        colour += (steel - colour) * (0.6 * rim)[..., None]
    return colour * (0.55 + 0.45 * shade)[..., None], high, roughness, metal, shade, worn, dirt
