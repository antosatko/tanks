"""Rays against triangles, by brute force: fast enough for one tank."""

import numpy as np
from numba import njit


@njit(cache=True, fastmath=True)
def _cast(start, way, tris, reach):
    rays = len(start)
    far, which = np.full(rays, np.inf), np.full(rays, -1, np.int64)
    a, e, f = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    for r in range(rays):
        o, d = start[r], way[r]
        for t in range(len(tris)):
            px, py, pz = d[1] * f[t, 2] - d[2] * f[t, 1], d[2] * f[t, 0] - d[0] * f[t, 2], d[0] * f[t, 1] - d[1] * f[t, 0]
            det = e[t, 0] * px + e[t, 1] * py + e[t, 2] * pz
            if abs(det) < 1e-12:
                continue
            tx, ty, tz = o[0] - a[t, 0], o[1] - a[t, 1], o[2] - a[t, 2]
            u = (tx * px + ty * py + tz * pz) / det
            if u < -1e-6 or u > 1 + 1e-6:
                continue
            qx, qy, qz = ty * e[t, 2] - tz * e[t, 1], tz * e[t, 0] - tx * e[t, 2], tx * e[t, 1] - ty * e[t, 0]
            v = (d[0] * qx + d[1] * qy + d[2] * qz) / det
            if v < -1e-6 or u + v > 1 + 1e-6:
                continue
            s = (f[t, 0] * qx + f[t, 1] * qy + f[t, 2] * qz) / det
            if 1e-5 < s < far[r] and s < reach:
                far[r], which[r] = s, t
    return far, which


def cast(start, way, tris, reach=np.inf):
    """Distance to the first triangle each ray meets, and its index or -1."""
    if not len(tris):
        return np.full(len(start), np.inf), np.full(len(start), -1)
    as_floats = lambda a: np.ascontiguousarray(a, float)  # noqa: E731
    return _cast(as_floats(start), as_floats(way), as_floats(tris), float(reach))


def around(count):
    """Directions spread evenly over a sphere."""
    i = np.arange(count) + 0.5
    y, turn = 1 - 2 * i / count, np.pi * (1 + 5**0.5) * i
    r = np.sqrt(1 - y * y)
    return np.stack([np.cos(turn) * r, y, np.sin(turn) * r], axis=1)
