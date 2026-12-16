"""Shapes for made decor from the player's photo (Phase 6 stage 6). Two ways in, one way out:

- turned: the player clicks down one side of the thing's outline in their photo, and the outline is spun round (a
  vase, a lamp base, a pot), as a lathe turns wood;
- from the model: the optional photo-to-3D model (TripoSR, run in the page) gives a grid of how solid each point is,
  and its surface is taken from that (surface nets).

Either way the shape is brought down to the game's detail (at most a budget of triangles), smoothed if the player
asks, turned to face where they want, stood on the floor in the middle of its tile at their height, and wrapped by
their photo: the front half of the way round is the photo as taken, the back half the same picture mirrored. Positions
are in metres, z up, as the game's meshes are."""
import math

PICTURE = 256
SIDES = 24                       # (a turned shape's steps round)
GRID = (16, 96)                  # (the model's grid: its side, in points)
BUDGET = (200, 2000)             # (triangles the player may ask for; 2,000 is the checker's ceiling)
HEIGHT = (5, 200)                # (cm)
TILE = 0.5                       # (half a tile: a made thing stays inside its tile)
LEVEL = 128                      # (the model's grid comes as bytes, the surface where they cross 128)


class ShapeError(Exception):
    """Why the shape couldn't be made, in words for the player."""


# ---------------------------------------------------------------- the two ways in
def turned(profile, sides=SIDES):
    """(positions, triangles) of `profile` spun round the upright: profile [(r, z)], r the distance out from the
    middle and z the height, both 0 to 1 as drawn (z from bottom to top, in order), 2 to 40 points. A closed bottom
    and top where the outline doesn't meet the middle. In units of the outline: place() sizes it."""
    if not isinstance(profile, list) or not 2 <= len(profile) <= 40:
        raise ShapeError("mark from 2 to 40 points down one side of it")
    pts = []
    for p in profile:
        if not (isinstance(p, (list, tuple)) and len(p) == 2 and all(_num(v) and 0 <= v <= 1 for v in p)):
            raise ShapeError("its outline isn't one the tracker reads")
        pts.append((float(p[0]), float(p[1])))
    pts.sort(key=lambda p: p[1])
    if pts[-1][1] - pts[0][1] < 0.05 or max(r for r, _ in pts) < 0.02:
        raise ShapeError("its outline is too flat to make a shape from")
    pos, tri = [], []
    for r, z in pts:
        for s in range(sides):
            a = 2 * math.pi * s / sides
            pos.append((r * math.cos(a), r * math.sin(a), z))
    for k in range(len(pts) - 1):
        for s in range(sides):
            a, b = k * sides + s, k * sides + (s + 1) % sides
            c, d = a + sides, b + sides
            tri += [(a, b, d), (a, d, c)]   # (counter-clockwise seen from outside)
    for k, up in ((0, False), (len(pts) - 1, True)):
        if pts[k][0] > 0.01:
            mid = len(pos)
            pos.append((0.0, 0.0, pts[k][1]))
            for s in range(sides):
                a, b = k * sides + s, k * sides + (s + 1) % sides
                tri.append((mid, a, b) if up else (mid, b, a))
    return pos, tri


def from_grid(grid, n):
    """(positions, triangles) of the surface in the model's grid: `grid` n*n*n bytes, x fastest then y then z (z up),
    solid where above LEVEL (naive surface nets: one point in each cell the surface crosses, a four-sided face across
    each crossed edge between cells). In grid units, 0 to n-1."""
    if type(n) is not int or not GRID[0] <= n <= GRID[1] or not isinstance(grid, (bytes, bytearray)) or len(grid) != n ** 3:
        raise ShapeError("the model's shape isn't one the tracker reads")
    nn = n * n
    solid = [v > LEVEL for v in grid]
    if not any(solid):
        raise ShapeError("the model found nothing solid in the photo")
    corners = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    offs = [x + n * y + nn * z for x, y, z in corners]
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if sum(u != v for u, v in zip(corners[a], corners[b])) == 1]
    cell, pos = {}, []
    for z in range(n - 1):
        for y in range(n - 1):
            row = n * y + nn * z
            for x in range(n - 1):
                i = row + x
                s = [solid[i + o] for o in offs]
                if all(s) or not any(s):
                    continue
                sx = sy = sz = 0.0
                c = 0
                for a, b in edges:
                    if s[a] != s[b]:
                        va, vb = grid[i + offs[a]], grid[i + offs[b]]
                        t = (LEVEL - va) / (vb - va) if vb != va else 0.5
                        t = min(1.0, max(0.0, t))
                        pa, pb = corners[a], corners[b]
                        sx += pa[0] + t * (pb[0] - pa[0])
                        sy += pa[1] + t * (pb[1] - pa[1])
                        sz += pa[2] + t * (pb[2] - pa[2])
                        c += 1
                cell[i] = len(pos)
                pos.append((x + sx / c, y + sy / c, z + sz / c))
    tri = []
    # each crossed edge between grid points joins the four cells round it
    for axis, step, around in ((0, 1, (n, nn)), (1, n, (1, nn)), (2, nn, (1, n))):
        u, v = around
        for z in range(n):
            for y in range(n):
                for x in range(n):
                    p = (x, y, z)
                    if p[axis] == n - 1:
                        continue
                    i = x + n * y + nn * z
                    if solid[i] == solid[i + step]:
                        continue
                    others = [q for k, q in enumerate(p) if k != axis]
                    if min(others) == 0:
                        continue
                    quad = [cell.get(i - u - v), cell.get(i - v), cell.get(i), cell.get(i - u)]
                    if None in quad:
                        continue
                    a, b, c, d = quad
                    want = 1 if solid[i] else -1   # (the face looks out: from solid to empty)
                    nrm = _normal(pos[a], pos[b], pos[c])
                    if nrm[axis] * want < 0:
                        a, b, c, d = d, c, b, a
                    tri += [(a, b, c), (a, c, d)]
    if not tri:
        raise ShapeError("the model found nothing solid in the photo")
    return pos, tri


# ---------------------------------------------------------------- the game's detail
def simplified(pos, tri, budget):
    """The shape with at most `budget` triangles: points merged on a grid made coarser step by step (vertex
    clustering), each merged point where its points were on average. Small pieces left floating are kept."""
    if len(tri) <= budget:
        return pos, tri
    lo = [min(p[k] for p in pos) for k in range(3)]
    span = max(max(p[k] for p in pos) - lo[k] for k in range(3)) or 1.0
    cells = 128
    while cells >= 2:
        size = span / cells
        key, sums = {}, []
        idx = []
        for p in pos:
            c = (int((p[0] - lo[0]) / size), int((p[1] - lo[1]) / size), int((p[2] - lo[2]) / size))
            j = key.get(c)
            if j is None:
                j = key[c] = len(sums)
                sums.append([0.0, 0.0, 0.0, 0])
            s = sums[j]
            s[0] += p[0]; s[1] += p[1]; s[2] += p[2]; s[3] += 1
            idx.append(j)
        out, seen = [], set()
        for a, b, c in tri:
            a, b, c = idx[a], idx[b], idx[c]
            if a == b or b == c or a == c:
                continue
            k = tuple(sorted((a, b, c)))
            if k in seen:
                continue
            seen.add(k)
            out.append((a, b, c))
        if len(out) <= budget:
            return [(s[0] / s[3], s[1] / s[3], s[2] / s[3]) for s in sums], out
        cells = int(cells / 1.2)
    raise ShapeError("its shape couldn't be brought down to the game's detail")


def biggest_pieces(tri, share=0.05):
    """The triangles of the pieces (joined by shared points) holding at least `share` of them all: a photo's shadow
    or a speck of background read as solid makes small stray pieces."""
    up = {}

    def top(a):
        while up.get(a, a) != a:
            up[a] = up.get(up[a], up[a])
            a = up[a]
        return a
    for a, b, c in tri:
        ra, rb, rc = top(a), top(b), top(c)
        up[rb] = ra
        up[top(rc)] = ra
    size = {}
    for f in tri:
        r = top(f[0])
        size[r] = size.get(r, 0) + 1
    keep = {r for r, n in size.items() if n >= share * len(tri)}
    return [f for f in tri if top(f[0]) in keep]


def smoothed(pos, tri, times):
    """The shape with each point moved halfway to the middle of its neighbours, `times` times (0 to 3)."""
    near = [set() for _ in pos]
    for a, b, c in tri:
        near[a].update((b, c)); near[b].update((a, c)); near[c].update((a, b))
    for _ in range(times):
        nxt = []
        for k, p in enumerate(pos):
            ns = near[k]
            if not ns:
                nxt.append(p)
                continue
            m = [sum(pos[j][d] for j in ns) / len(ns) for d in range(3)]
            nxt.append(tuple(p[d] + 0.5 * (m[d] - p[d]) for d in range(3)))
        pos = nxt
    return pos


def placed(pos, height, turn, width=None):
    """The shape in metres: `height` tall (m) from the floor up, `turn` degrees round the upright, the middle of
    its footprint at the tile's middle. `width` (m, a turned shape's): its widest across, else in proportion.
    ShapeError if it doesn't fit its tile."""
    lo = [min(p[k] for p in pos) for k in range(3)]
    hi = [max(p[k] for p in pos) for k in range(3)]
    if hi[2] - lo[2] <= 1e-9:
        raise ShapeError("its shape has no height")
    k = height / (hi[2] - lo[2])
    kw = k if width is None else width / max(1e-9, 2 * max(math.hypot(p[0], p[1]) for p in pos))
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    if width is not None:
        cx = cy = 0.0   # (a turned shape is round its own upright)
    a = math.radians(turn)
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for x, y, z in pos:
        x, y = (x - cx) * kw, (y - cy) * kw
        out.append((x * ca - y * sa, x * sa + y * ca, (z - lo[2]) * k))
    if max(max(abs(p[0]), abs(p[1])) for p in out) > TILE:
        raise ShapeError("at that height it's wider than its tile: make it shorter or narrower")
    return out


# ---------------------------------------------------------------- wrapped by the photo
def wrapped(pos, tri):
    """{"pos", "norm", "uv", "faces"} for dbpf_write.mesh: each point's place round the upright is its u (the front
    half, facing the game's front (+y: sofas' backs and toilets' tanks are at -y), from 0 to 0.5 left to right; the back from 0.5 to 1), its height its v (the
    top at 0). Faces across the join get points of their own a turn on, so the picture doesn't smear."""
    top = max(p[2] for p in pos) or 1.0
    uvs = [(_round_u(p), 1 - p[2] / top) for p in pos]
    norms = _normals(pos, tri)
    P, N, U, F = list(pos), list(norms), list(uvs), []
    on = {}
    for f in tri:
        us = [uvs[j][0] for j in f]
        if max(us) - min(us) > 0.5:
            g = []
            for j in f:
                if uvs[j][0] < 0.5:
                    if j not in on:
                        on[j] = len(P)
                        P.append(pos[j]); N.append(norms[j]); U.append((uvs[j][0] + 1, uvs[j][1]))
                    g.append(on[j])
                else:
                    g.append(j)
            f = tuple(g)
        F += f
    if len(P) > 0xFFFF:
        raise ShapeError("its shape has too many points")
    return {"pos": P, "norm": N, "uv": U, "faces": F}


def picture(crop):
    """The 256 by 256 picture a made shape wears: `crop` (256, 256, RGBA, the player's box round the thing in their
    photo) squeezed into the left half, and mirrored in the right, so the back matches the front at both joins."""
    w, h, px = crop
    if (w, h) != (PICTURE, PICTURE) or len(px) != PICTURE * PICTURE * 4:
        raise ShapeError("the picture of it must be %d by %d" % (PICTURE, PICTURE))
    half = PICTURE // 2
    out = bytearray(PICTURE * PICTURE * 4)
    for y in range(PICTURE):
        row = y * PICTURE * 4
        for x in range(half):
            a, b = row + 8 * x, row + 8 * x + 4
            c = bytes(((px[a] + px[b] + 1) // 2, (px[a + 1] + px[b + 1] + 1) // 2, (px[a + 2] + px[b + 2] + 1) // 2, 255))
            out[row + 4 * x:row + 4 * x + 4] = c
            m = PICTURE - 1 - x
            out[row + 4 * m:row + 4 * m + 4] = c
    return bytes(out)


def made_shape(spec):
    """The body of a made decor shape from the page's request: spec {"way": "turned", "profile", "width" (cm)} or
    {"way": "model", "grid" (bytes), "n"}, with "height" (cm), "turn" (degrees), "detail" (triangles), "smooth"
    (0 to 3). (the mesh group's {"pos", "norm", "uv", "faces"}, triangles)."""
    height = spec.get("height")
    if not _num(height) or not HEIGHT[0] <= height <= HEIGHT[1]:
        raise ShapeError("its height must be from %d to %d cm" % HEIGHT)
    turn = spec.get("turn", 0)
    detail = spec.get("detail", BUDGET[1])
    smooth = spec.get("smooth", 0)
    if not _num(turn) or not -360 <= turn <= 360:
        raise ShapeError("its turn must be from -360 to 360 degrees")
    if type(detail) is not int or not BUDGET[0] <= detail <= BUDGET[1]:
        raise ShapeError("its detail must be from %d to %d triangles" % BUDGET)
    if type(smooth) is not int or not 0 <= smooth <= 3:
        raise ShapeError("its smoothing must be from 0 to 3")
    way = spec.get("way")
    width = None
    if way == "turned":
        width = spec.get("width")
        if not _num(width) or not 2 <= width <= 100:
            raise ShapeError("its width must be from 2 to 100 cm")
        pos, tri = turned(spec.get("profile"))
        width /= 100
    elif way == "model":
        pos, tri = from_grid(spec.get("grid"), spec.get("n"))
    else:
        raise ShapeError("its shape isn't one the tracker makes")
    tri = biggest_pieces(tri)
    pos, tri = simplified(pos, tri, detail)
    if smooth:
        pos = smoothed(pos, tri, smooth)
    # (only the triangles used, and their points in order)
    used = sorted({j for f in tri for j in f})
    at = {j: k for k, j in enumerate(used)}
    pos = [pos[j] for j in used]
    tri = [(at[a], at[b], at[c]) for a, b, c in tri]
    pos = placed(pos, height / 100, turn, width)
    return wrapped(pos, tri), len(tri)


# ---------------------------------------------------------------- helpers
def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    return (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)


def _normals(pos, tri):
    acc = [[0.0, 0.0, 0.0] for _ in pos]
    for f in tri:
        n = _normal(pos[f[0]], pos[f[1]], pos[f[2]])
        for j in f:
            a = acc[j]
            a[0] += n[0]; a[1] += n[1]; a[2] += n[2]
    out = []
    for x, y, z in acc:
        d = math.sqrt(x * x + y * y + z * z)
        out.append((x / d, y / d, z / d) if d > 1e-12 else (0.0, 0.0, 1.0))
    return out


def _round_u(p):
    """Where p is round the upright, 0 to 1: 0 at the left as seen from the front (+y, so +x), 0.5 at the right (-x),
    1 back at the left."""
    a = math.atan2(p[1], p[0])          # (+x is 0, +y a quarter turn on, -x half a turn)
    return (a / (2 * math.pi)) % 1.0
