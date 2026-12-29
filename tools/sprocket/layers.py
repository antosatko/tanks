"""Tells spaced armour from the body by what lies behind every plate.

    python tools/sprocket/layers.py            show what would change in assets/tanks
    python tools/sprocket/layers.py --write    change it

A plate of the body is spaced armour if a shell through it is not inside yet:
another wall of the body comes close behind it, or it is a mudguard with only
the track under it. The last wall before the inside is the base. Where spaced
plates alone close a hole in it, the game counts a shell through them as inside
(`Thing::Inside` in crates/tanks-sim/src/armor.rs).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import edits  # noqa: E402
from rays import cast  # noqa: E402

TANKS = Path(__file__).resolve().parents[2] / "assets/tanks"
GAP = 0.4  # m between a plate and the wall behind it
SIDE = 1.1  # the same beside the hull, where a track fits in between
MIDDLE = 0.3  # m from the middle of the tank within which no such wall counts
SLAT = 0.03, 5  # m and mm: so near and so thin is a grille, not spaced armour
SLAB = 0.35  # m that a mudguard may be deep
SHEET = 15  # mm up to which a steep plate may be the lip of a mudguard
SHARE = 0.5  # of what shows of a triangle must have a wall behind it
ALIKE = 0.85  # share of a flat plate that decides for all of it
SAMPLES = np.array([[i, j, 6 - i - j] for i in range(7) for j in range(7 - i)], float) + 1 / 3
SAMPLES /= SAMPLES.sum(axis=1)[:, None]


def flat(shape):
    """All plates in the tank's frame: corners, node, group, index, body or not, mm."""
    place = edits.placed(shape)
    tris, info = [], []
    for g, group in enumerate(shape["armor"]):
        points = np.array([place(group["node"], p) for p in group["points"]], float)
        for i, t in enumerate(group["tris"]):
            tris.append(points[t[:3]])
            info.append((group["node"], g, i, group["layer"] == "main", t[3]))
    return np.array(tris), info


def joined(tris, same):
    """Numbers for what hangs together: triangles that share an edge and fit by `same`."""
    up = list(range(len(tris)))

    def top(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a

    edges = defaultdict(list)
    corners = [[tuple(p) for p in np.round(t, 3)] for t in tris]
    for i, t in enumerate(corners):
        for k in range(3):
            edges[frozenset((t[k], t[(k + 1) % 3]))].append(i)
    for sharing in edges.values():
        for a, b in zip(sharing, sharing[1:]):
            if same(a, b):
                up[top(a)] = top(b)
    return np.array([top(i) for i in range(len(tris))])


def wall_behind(tris, n, body, reach, way=None):
    """How far behind each sample the outside of another wall comes, or inf. `way`: the opposite of where to look."""
    way = n if way is None else way
    out = np.full((len(tris), len(SAMPLES)), np.inf)
    normals = np.cross(body[:, 1] - body[:, 0], body[:, 2] - body[:, 0])
    for s, w in enumerate(SAMPLES):
        start, gone, live = np.einsum("k,ikj->ij", w, tris) - n * .002, np.zeros(len(tris)), np.arange(len(tris))
        for _ in range(8):  # On through the inner sides of boxes.
            far, which = cast(start[live] - way[live] * gone[live, None], -way[live], body, reach)
            live, far, which = live[which >= 0], far[which >= 0], which[which >= 0]
            gone[live] += far + 1e-4
            outside = np.einsum("ij,ij->i", normals[which], way[live]) > 0
            out[live[outside], s] = gone[live[outside]]
            live = live[~outside & (gone[live] < reach)]
            if not len(live):
                break
    return out


def hidden(at, n, body, normals):
    """Whether a place on a plate lies inside the body, where no shell gets first."""
    far, which = cast(at + n * .002, n, body)
    return (which >= 0) & (np.einsum("ij,ij->i", normals[which], n) > 0)


def shut_out(at, way, body, normals, open_=False):
    """Whether rays from below a sheet meet the outside of the body, or nothing, once they left the sheet.
    With `open_` only nothing will do."""
    gone, live, out = np.zeros(len(at)), np.arange(len(at)), np.ones(len(at), bool)
    for _ in range(4):
        far, which = cast(at[live] + way[live] * gone[live, None], way[live], body)
        live, far, which = live[which >= 0], far[which >= 0], which[which >= 0]
        gone[live] += far + 1e-4
        inner = np.einsum("ij,ij->i", normals[which], way[live]) > 0
        out[live[inner & (gone[live] > SLAB)]] = False
        if open_:
            out[live[~inner]] = False
        live = live[inner & (gone[live] <= SLAB)]
        if not len(live):
            break
    return out


def spaced(shape):
    """The plates of the body that are spaced armour: [(group, index)]."""
    tris, info = flat(shape)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(n, axis=1)
    n, area = n / np.maximum(size, 1e-9)[:, None], size / 2 + 1e-9
    out = []
    for node in {i[0] for i in info}:
        mine = np.array([k for k, i in enumerate(info) if i[0] == node and i[3]])
        if not len(mine):
            continue
        t, normal, a, thick = tris[mine], n[mine], area[mine], np.array([info[k][4] for k in mine])
        gap = wall_behind(t, normal, t, SIDE)
        # Slats that lie on one another, as over an engine, are one cover.
        gap[(gap < SLAT[0]) & (thick <= SLAT[1])[:, None]] = np.inf
        side = (node == "hull") & (np.abs(normal[:, 0]) > .7)
        # Beside a track the hull must come before the middle of the tank, where a bulkhead may stand.
        most = np.where(side, np.clip(np.abs(t[:, :, 0].mean(axis=1)) - MIDDLE, GAP, SIDE), GAP)[:, None]
        good = gap < most
        # Most shells come level: they must find that wall too.
        lean = np.linalg.norm(normal[:, [0, 2]], axis=1)
        steep = np.flatnonzero(lean > .3)
        flat_way = normal[steep] * [1, 0, 1] / lean[steep, None]
        good[steep] &= wall_behind(t[steep], normal[steep], t, 3 * SIDE, flat_way) < (most[steep, 0] / lean[steep])[:, None] * 1.2
        seen, guard = np.ones(good.shape, bool), np.zeros(good.shape, bool)
        level = np.flatnonzero((np.abs(normal[:, 1]) > np.where(thick <= SHEET, .1, .5)) & (node == "hull"))
        for s, w in enumerate(SAMPLES):
            at = np.einsum("k,ikj->ij", w, t)
            seen[:, s] = ~hidden(at, normal, t, normal)
            # A mudguard: nothing of the tank below it, and the hull stands beside it.
            p, down = at[level] - normal[level] * .002, np.tile([0., -1, 0], (len(level), 1))
            down[normal[level, 1] < 0, 1] = 1
            free = shut_out(p, down, t, normal, True)
            for fall in (0, .1, .3):
                way = np.stack([-np.sign(p[:, 0] + 1e-9), down[:, 1] * fall, np.zeros(len(p))], axis=1)
                # Level rays stay in a sheet unless it leans to the side.
                free &= shut_out(p, way / np.linalg.norm(way, axis=1)[:, None], t, normal) | ((fall == 0) & (np.abs(normal[level, 0]) < .3))
            guard[level, s] = free
        good |= guard
        shows = (a[:, None] * seen).sum(axis=1)
        plate = joined(t, lambda a, b: thick[a] == thick[b] and normal[a] @ normal[b] > .999)
        for q in set(plate):
            one = np.flatnonzero(plate == q)
            covered = (a[one, None] * (seen[one] & good[one])).sum(axis=1)
            if not shows[one].sum():
                continue
            # All of a plate alike if it is clear, as a mudguard always is, else every triangle for itself.
            whole = covered.sum() / shows[one].sum()
            over_track = (a[one, None] * (seen[one] & guard[one])).sum() / shows[one].sum()
            if whole > ALIKE or over_track > SHARE:
                chosen = one
            elif whole < 1 - ALIKE:
                chosen = one[:0]
            else:
                chosen = one[covered > SHARE * np.maximum(shows[one], 1e-12)]
            out += [info[k][1:3] for k in mine[chosen]]
    return out


def shots(shape, count, seed):
    """Nearly level rays from all around at points all over the tank."""
    tris, info = flat(shape)
    body = tris[[i[3] for i in info]]
    rng = np.random.default_rng(seed)
    turn = rng.uniform(0, 2 * np.pi, count)
    way = np.stack([np.cos(turn), rng.uniform(-.35, .05, count), np.sin(turn)], axis=1)
    way /= np.linalg.norm(way, axis=1)[:, None]
    return rng.uniform(body.min(axis=(0, 1)), body.max(axis=(0, 1)), (count, 3)) - way * 15, way


def sorted_layers(shape):
    """Sorts the plates of a tank fresh from its blueprint. Returns how many are spaced now."""
    moves = {at: "spaced" for at in spaced(shape)}
    edits.move(shape, moves)
    return len(moves)


def ends(shape, start, way):
    """For each ray whether it comes to be inside, and how much armour stands before that, as in the game."""
    tris, info = flat(shape)
    body, thick = np.array([i[3] for i in info]), np.array([i[4] for i in info])
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    gone, total, live, hit = np.zeros(len(start)), np.zeros(len(start)), np.arange(len(start)), np.zeros(len(start), bool)
    for _ in range(60):
        far, which = cast(start[live] + way[live] * gone[live, None], way[live], tris, 30)
        live, far, which = live[which >= 0], far[which >= 0], which[which >= 0]
        gone[live] += far + 1e-4
        front = np.einsum("ij,ij->i", n[which], way[live]) < 0
        counts = front | ~body[which]
        total[live[counts]] += thick[which[counts]]
        done = body[which] & (front | (total[live] > 0))
        hit[live[done]] = True
        live = live[~done]
        if not len(live):
            break
    return hit, total


def main():
    write = "--write" in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith("-")]
    done = 0
    for path in sorted(TANKS.glob("*.json")):
        if path.name.endswith(".stats.json") or names and not any(n in path.name for n in names):
            continue
        shape = json.loads(path.read_text("utf-8"))
        if "armor" not in shape:
            continue
        start, way = shots(shape, 3000, 99)
        was_hit, was = ends(shape, start, way)
        plates = sum(i[3] for i in flat(shape)[1])
        moved = sorted_layers(shape)
        hit, now = ends(shape, start, way)
        both = was_hit & hit
        lost = (was_hit & ~hit).sum() / max(1, was_hit.sum())
        print(f"{shape['id']:32} {moved:5} of {plates:5} plates   armour in the way {was[both].mean():4.0f} -> {now[both].mean():4.0f} mm   shots that now do no harm {lost:6.2%}")
        if write and moved:
            path.write_text(edits.shape_text(shape), "utf-8", newline="\n")
            done += 1
    if write:
        print(done, "tanks written")


if __name__ == "__main__":
    main()
