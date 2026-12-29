"""Simple solids as triangles, for everything that is modelled here rather than
taken from the plates of a blueprint.

A shape is a pair of arrays, points and normals, both `(triangles, 3, 3)`, wound
so that the right-hand rule points out of the solid.
"""

import numpy as np

TAU = np.pi * 2


def flat(tris):
    """Flat shading: every corner takes its triangle's normal."""
    tris = np.asarray(tris, float).reshape(-1, 3, 3)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(n, axis=1)
    tris, n = tris[size > 1e-12], n[size > 1e-12] / size[size > 1e-12, None]
    return tris, np.repeat(n[:, None], 3, axis=1)


def join(*shapes):
    return np.concatenate([s[0] for s in shapes]), np.concatenate([s[1] for s in shapes])


def move(shape, at, scale=(1, 1, 1)):
    """The shape scaled in its own frame and then set in the frame `at`."""
    points, normals = shape
    scale = np.asarray(scale, float) * np.ones(3)
    points = (points * scale) @ at[:3, :3].T + at[:3, 3]
    normals = (normals / scale) @ at[:3, :3].T
    normals = normals / np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1e-12)
    if np.linalg.det(at[:3, :3]) * np.prod(scale) < 0:
        points, normals = points[:, ::-1], normals[:, ::-1]
    return points, normals


def turned(shape, axes, at=(0, 0, 0)):
    """The shape with its x, y and z laid along three directions."""
    frame = np.eye(4)
    frame[:3, :3] = np.array(axes, float).T
    frame[:3, 3] = at
    return move(shape, frame)


def box(low, high, top=1.0):
    """From corner to corner; `top` narrows its upper face in x and z."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    p = [(x, y0, z) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
    p += [(cx + (x - cx) * top, y1, cz + (z - cz) * top) for x, _, z in p]
    quads = ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0))
    return flat([[p[a], p[b], p[c]] for q in quads for a, b, c in (q[:3], (q[0], q[2], q[3]))])


def lathe(profile, axis="y", sides=12, crease=40.0):
    """Spins `profile`, a list of (along, radius), about an axis. The profile runs
    from the low end of the solid to its high end, as a closed cylinder's does:
    (0, 0), (0, r), (1, r), (1, 0)."""
    profile = np.array(profile, float)
    step = np.diff(profile, axis=0)
    out = np.stack([-step[:, 1], step[:, 0]], axis=1)  # (along, radius)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
    ends = np.repeat(out[:, None], 2, axis=1)
    for i in range(len(step) - 1):  # Smooth over the joints that are not creases.
        if out[i] @ out[i + 1] > np.cos(np.radians(crease)):
            mean = out[i] + out[i + 1]
            ends[i, 1] = ends[i + 1, 0] = mean / np.linalg.norm(mean)
    turn = np.arange(sides + 1) / sides * TAU
    c, d = np.cos(turn), np.sin(turn)

    def spun(line, k):
        """Points (along, radius) of every step, turned by every angle in `k`."""
        along, radius = line[:, None, 0], line[:, None, 1]
        return np.stack([c[k] * radius, along * np.ones(sides), d[k] * radius], axis=-1)

    here, there = np.arange(sides), np.arange(1, sides + 1)
    p0, p1, n0, n1 = profile[:-1], profile[1:], ends[:, 0], ends[:, 1]
    tris, normals = [], []
    for near, corners in ((p1, ((0, here), (1, here), (1, there))), (p0, ((0, here), (1, there), (0, there)))):
        real = near[:, 1] > 1e-6  # Else the triangle has two corners on the axis.
        tris.append(np.stack([spun((p0, p1)[e][real], k) for e, k in corners], axis=2).reshape(-1, 3, 3))
        normals.append(np.stack([spun((n0, n1)[e][real], k) for e, k in corners], axis=2).reshape(-1, 3, 3))
    tris, normals = np.concatenate(tris), np.concatenate(normals)
    shape = tris, normals
    # Wind each triangle the way its normals point.
    face = np.cross(shape[0][:, 1] - shape[0][:, 0], shape[0][:, 2] - shape[0][:, 0])
    wrong = np.einsum("ij,ij->i", face, shape[1].sum(axis=1)) < 0
    shape[0][wrong], shape[1][wrong] = shape[0][wrong][:, ::-1], shape[1][wrong][:, ::-1]
    axes = {"y": np.eye(3), "x": [(0, 1, 0), (1, 0, 0), (0, 0, -1)], "z": [(1, 0, 0), (0, 0, 1), (0, -1, 0)]}[axis]
    return turned(shape, axes)


def drum(radius, low, high, axis="y", sides=12, top=None):
    """A closed cylinder, or a cone if `top` is another radius."""
    top = radius if top is None else top
    return lathe([(low, 0), (low, radius), (high, top), (high, 0)], axis, sides)


def rod(a, b, radius, sides=6, caps=True, end=None):
    """A bar between two points."""
    a, b = np.array(a, float), np.array(b, float)
    size = np.linalg.norm(b - a)
    y = (b - a) / size
    x = np.cross(y, (0, 0, 1) if abs(y[2]) < 0.9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    end = radius if end is None else end
    line = [(0, 0), (0, radius), (size, end), (size, 0)] if caps else [(0, radius), (size, end)]
    return turned(lathe(line, "y", sides), (x, y, np.cross(x, y)), a)


def pipe(path, radius, sides=6):
    """Bars end to end along a path, open at the joints."""
    path = [np.array(p, float) for p in path]
    return join(*[rod(a, b, radius, sides, caps=i in (0, len(path) - 2)) for i, (a, b) in enumerate(zip(path, path[1:]))])


def panel(points, thick=0.01):
    """A flat plate: its outline, wound to face out, given a thickness behind."""
    points = np.array(points, float)
    n = np.cross(points[1] - points[0], points[2] - points[0])
    back = points - n / np.linalg.norm(n) * thick
    count = len(points)
    tris = [[points[0], points[i], points[i + 1]] for i in range(1, count - 1)]
    tris += [[back[0], back[i + 1], back[i]] for i in range(1, count - 1)]
    for i in range(count):
        j = (i + 1) % count
        tris += [[points[i], back[i], back[j]], [points[i], back[j], points[j]]]
    return flat(tris)
