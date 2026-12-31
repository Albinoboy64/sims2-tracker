"""(P8, 30 Dec 2026) One of the game's own pairs of glasses given the shape of a photo's: the outline of its lenses, how far apart they are, how low
they sit and how thick the rim is. Only the game's own points move, so its mesh, materials, lenses and arms stay, and a saved Sim's checks
(studio/worn.py) hold as they do for any pair. The research chat's way (reshape_frame.py, three pairs looked at from the front and the side).

A photo Sim keeps it as "lens": {"r": how far the edge of the wearer's left lens is from its middle at LENS_N even angles, from the side away from
the nose, upwards first; "gap": between the lenses' middles; "drop": how far those are below the line through the eyes; "rim": how thick the
rim is; "side", only for drawing it on the photo again: how far the pair sits to one side there}, all as parts of the distance between the eyes' outer corners, which every one of the game's heads has at one place in its
texture (EYES)."""
import math

LENS_N = 16
LIMITS = {"r": (0.08, 0.6), "gap": (0.4, 1.1), "drop": (-0.25, 0.35), "rim": (0.004, 0.09)}
SIDE = (-1, 1)
EYES = ((0.2854, 0.3953), (0.2892, 0.3942))   # (the outer corners in the texture; its two halves lie over each other)
INNER = ((0.3563, 0.3770), (0.3601, 0.3759))
CLEAR, FORWARD = 0.0015, 0.010                # metres they keep in front of the face, and the most they move forward for it
MOST = 0.012                                  # metres a point may go forward or back to follow the lenses' curve


def checked(v):
    """A photo Sim's "lens", or None if there's none it could be."""
    num = lambda x, k: type(x) in (int, float) and math.isfinite(x) and LIMITS[k][0] <= x <= LIMITS[k][1]   # noqa: E731
    side = v.get("side", 0) if isinstance(v, dict) else 0
    if not isinstance(v, dict) or set(v) - {"side"} != set(LIMITS) or type(side) not in (int, float) or not SIDE[0] <= side <= SIDE[1] or not isinstance(v["r"], list) or len(v["r"]) != LENS_N or not all(num(x, "r") for x in v["r"]) \
            or not all(num(v[k], k) for k in ("gap", "drop", "rim")):
        return None
    return {"r": [round(float(x), 3) for x in v["r"]], **{k: round(float(v[k]), 3) for k in ("gap", "drop", "rim")}, **({"side": round(float(side), 3)} if side else {})}


def eyes_of(points, uv):
    """(middle x, height, distance between the outer corners) of the eyes on a face, metres; None on a head without them."""
    def at(places):
        out = []
        for side in (1, -1):
            best = min(((min((u - a) ** 2 + (v - b) ** 2 for a, b in places), k) for k, ((u, v), p) in enumerate(zip(uv, points)) if p[0] * side > 0.005), default=(1, 0))
            if best[0] > 1e-4:
                return None
            out.append(points[best[1]])
        return out
    outer, inner = at(EYES), at(INNER)
    if not outer or not inner:
        return None
    return (outer[0][0] + outer[1][0]) / 2, sum(p[2] for p in outer + inner) / 4, math.dist(outer[0], outer[1])


def _hull(P):
    P = sorted(set(P))
    out = []
    for pts in (P, P[::-1]):
        side = []
        for p in pts:
            while len(side) > 1 and (side[-1][0] - side[-2][0]) * (p[1] - side[-2][1]) <= (side[-1][1] - side[-2][1]) * (p[0] - side[-2][0]):
                side.pop()
            side.append(p)
        out += side[:-1]
    return out


def _radius(pts):
    """How far an outline round (0, 0) is at an angle."""
    at = sorted((math.atan2(z, x), math.hypot(x, z)) for x, z in pts)
    at = [(at[-1][0] - 2 * math.pi, at[-1][1])] + at + [(at[0][0] + 2 * math.pi, at[0][1])]

    def r(t):
        t = (t + math.pi) % (2 * math.pi) - math.pi
        k = next(k for k in range(1, len(at)) if at[k][0] >= t)
        (a, p), (b, q) = at[k - 1], at[k]
        return p if b - a < 1e-9 else p + (q - p) * (t - a) / (b - a)
    return r


def _asked(lens, d):
    """The same for the shape asked for, metres: a smooth line through its points."""
    R = [x * d for x in lens["r"]]

    def r(t):
        x = t / (2 * math.pi) * LENS_N % LENS_N
        k, f = int(x) % LENS_N, x - int(x)
        a, b, c, e = (R[(k + j) % LENS_N] for j in (-1, 0, 1, 2))
        return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - e + f * (3 * (b - c) + e - a)))
    return r


def _part(values, q):
    v = sorted(values)
    x = (len(v) - 1) * q
    k = int(x)
    return v[k] + (v[min(k + 1, len(v) - 1)] - v[k]) * (x - k)


def _solve(A, b):
    n = len(b)
    M = [row[:] + [y] for row, y in zip(A, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(M[k][i]))
        if abs(M[p][i]) < 1e-14:
            return None
        M[i], M[p] = M[p], M[i]
        for k in range(n):
            if k != i:
                f = M[k][i] / M[i][i]
                M[k] = [x - f * y for x, y in zip(M[k], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def _curve(pts):
    """The lenses' own curve: y from (x, z), least squares on 1, x squared, z and |x|."""
    rows = [(1.0, x * x, z, abs(x)) for x, _, z in pts]
    N = [[sum(r[i] * r[j] for r in rows) + (1e-9 if i == j else 0) for j in range(4)] for i in range(4)]
    c = _solve(N, [sum(r[i] * p[1] for r, p in zip(rows, pts)) for i in range(4)])
    return (lambda x, z: sum(a * b for a, b in zip(c, (1.0, x * x, z, abs(x))))) if c else (lambda x, z: 0.0)


def _face_at(face, tris, box):
    """The face's surface in front of it: a function (x, z) -> y, or None beside it. box: (x from, x to, z from, z to), all that's asked about."""
    near = []
    for t in tris:
        a, b, c = (face[k] for k in t)
        if max(a[0], b[0], c[0]) < box[0] or min(a[0], b[0], c[0]) > box[1] or max(a[2], b[2], c[2]) < box[2] or min(a[2], b[2], c[2]) > box[3]:
            continue
        area = (b[0] - a[0]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[0] - a[0])
        if abs(area) > 1e-12:
            near.append((a, b, c, area))

    def y(x, z):
        best = None
        for a, b, c, area in near:
            u = ((x - a[0]) * (c[2] - a[2]) - (z - a[2]) * (c[0] - a[0])) / area
            v = ((b[0] - a[0]) * (z - a[2]) - (b[2] - a[2]) * (x - a[0])) / area
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                q = a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])
                best = q if best is None or q > best else best
        return best
    return y


def reshaped(points, lens_points, lens, eyes, face=None, tris=()):
    """A pair's points (as worn on a face) with the lenses' outline asked for. lens_points: which of them are the lenses' own (a set of
    numbers); eyes: eyes_of() that face; face, tris: its points and triangles, for keeping the pair in front of it. The points as they were if the pair has no lens each side."""
    mid, up, d = eyes
    P = [(p[0] - mid, p[1], p[2]) for p in points]
    L = sorted(lens_points)
    if any(not [k for k in L if P[k][0] * s > 0.002] for s in (1, -1)):
        return [list(p) for p in points]
    back = min(P[k][1] for k in L)
    want, own = _asked(lens, d), set(L)
    D, known = {}, []
    for s in (1, -1):
        side = [(P[k][0] * s, P[k][2]) for k in L if P[k][0] * s > 0]
        H = _hull(side)
        c = [(min(p[i] for p in H) + max(p[i] for p in H)) / 2 for i in (0, 1)]
        ring = [(a[0] + (b[0] - a[0]) * t / 8 - c[0], a[1] + (b[1] - a[1]) * t / 8 - c[1]) for a, b in zip(H, H[1:] + H[:1]) for t in range(8)]
        was = _radius(ring)
        # (a point keeps its place round the lens by the lens's own width and height, so a wide one's corners stay corners on a round or square one)
        a, b = ((max(p[i] for p in H) - min(p[i] for p in H)) / 2 for i in (0, 1))
        rim = [(want(2 * math.pi * k / 72) * math.cos(2 * math.pi * k / 72), want(2 * math.pi * k / 72) * math.sin(2 * math.pi * k / 72)) for k in range(72)]
        A, B = ((max(p[i] for p in rim) - min(p[i] for p in rim)) / 2 for i in (0, 1))
        to = (lens["gap"] * d / 2, up - lens["drop"] * d)
        rows = []
        for k, p in enumerate(P):
            if p[0] * s > 0 and p[1] > back - 0.004:
                x, z = p[0] * s - c[0], p[2] - c[1]
                r, t = math.hypot(x, z), math.atan2(z, x)
                rows.append((k, x, z, r, t, r - was(t), k in own))
        rim = [e for *_, e, isl in rows if not isl and -0.004 < e < 0.012]
        wide = max(_part(rim, 0.75) - _part(rim, 0.10), 5e-4) if rim else 1.0
        for k, x, z, r, t, e, isl in rows:
            n = math.atan2(B * math.sin(t) / b, A * math.cos(t) / a)
            if isl:
                q = r * want(n) / max(was(t), 1e-6) if e < -0.002 else want(n) + e
            elif -0.004 < e < max(0.0035, wide * 1.4):
                q = want(n) + e * (lens["rim"] * d / wide if rim else 1.0)
            else:
                continue
            D[k] = ((math.cos(n) * q + to[0] - x - c[0]) * s, math.sin(n) * q + to[1] - z - c[1])
            known.append(k)
    curve = _curve([P[k] for k in L])
    out, fades = [], []
    for k, p in enumerate(P):
        fade = 1.0
        if k in D:
            dx, dz = D[k]
        else:   # (the bridge, the hinges and the arms go with the nearest of the rim, less and less towards the ears)
            near = sorted((math.dist(p, P[j]), j) for j in known)[:14]
            w = [1 / (a + 0.001) ** 2 for a, _ in near]
            fade = max(0.0, min(1.0, 1 - (back - p[1]) / 0.07))
            dx, dz = (fade * sum(a * D[j][i] for a, (_, j) in zip(w, near)) / sum(w) for i in (0, 1))
        q = (p[0] + dx, p[2] + dz)
        dy = fade * max(-MOST, min(MOST, curve(*q) - curve(p[0], p[2])))
        out.append([q[0] + mid, p[1] + dy, q[1]])
        fades.append(fade)
    if face:   # (a larger or lower pair would cut into the nose or the cheeks: all of it comes forward, less and less towards the ears)
        front = [k for k, f in enumerate(fades) if f > 0.9]
        box = [f(out[k][i] for k in front) for i in (0, 2) for f in (min, max)]
        y, before = _face_at(face, tris, box), _face_at(face, tris, [f(points[k][i] for k in front) for i in (0, 2) for f in (min, max)])
        def sunk(at, p, across):   # (the bridge crosses the nose between its points, so it's looked at there too)
            xs = [p[0]] + ([mid, (mid + p[0]) / 2] if across else [])
            return max(q + CLEAR - p[1] if q is not None else 0.0 for q in (at(x, p[2]) for x in xs))
        most = max(sunk(y, out[k], k not in D) - max(0.0, sunk(before, points[k], k not in D)) for k in front)
        if most > 0:
            for p, f in zip(out, fades):
                p[1] += min(most, FORWARD) * f
    return out
