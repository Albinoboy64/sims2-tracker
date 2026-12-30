"""(P9, 30 Dec 2026) The game's own solid beard (amfacebeardfull) given the outline of a photo's: how far down it goes and how wide it is on the
way. Only its points move, so its mesh, material and mouth movements stay, and a saved Sim's checks (studio/worn.py) hold as they do for the
game's own beard. The research chat's way (beard_fit.py).

A photo Sim keeps it as "solid": {"tip": how far below the line through the eyes it ends; "w": how wide it is at the mouth, a third and two
thirds of the way down from there, and just above the tip}, all as parts of the distance between the eyes' outer corners (studio/lensshape.py)."""
import math

LEVELS = (0.0, 1 / 3, 2 / 3, 0.92)      # (the places of "w" between the mouth, 0, and the tip, 1)
END = 0.6                               # (the end itself, as a part of the last width: an outline closes there)
OWN = tuple(k / 10 for k in range(11))   # (where the beard's own width is measured, on the same scale)
LIMITS = {"tip": (1.4, 2.5), "w": (0.15, 2.4)}
MOUTH = 1.668                           # the mouth's height on the plain adult head the beard was made for, metres
CHIN = 0.45                             # the chin's distance below the mouth, as a part of the eyes' (it never goes inside the jaw above that)
STRETCH, WIDER = (0.95, 2.6), (0.35, 2.2)
LIP = 0.3                               # (down to there, a part of the way to the tip, it stays by the lip; longer only below)
FRONT = 0.075                           # points further forward than this hang from the chin, and come forward as it grows longer
MOST = 0.098                            # metres a point may be from the game's own, the face's shape included (a saved Sim's checker takes 0.1)


def checked(v):
    """A photo Sim's "solid", or None if there's none it could be."""
    num = lambda x, k: type(x) in (int, float) and math.isfinite(x) and LIMITS[k][0] <= x <= LIMITS[k][1]   # noqa: E731
    if not isinstance(v, dict) or set(v) != set(LIMITS) or not num(v["tip"], "tip") or not isinstance(v["w"], list) or len(v["w"]) != len(LEVELS) or not all(num(x, "w") for x in v["w"]):
        return None
    return {"tip": round(float(v["tip"]), 3), "w": [round(float(x), 3) for x in v["w"]]}


def _line(xs, ys, x):
    if x <= xs[0]:
        return ys[0]
    for a, b, p, q in zip(xs, xs[1:], ys, ys[1:]):
        if x <= b:
            return p + (q - p) * (x - a) / (b - a)
    return ys[-1]


def widths(points, was, eyes):
    """(the mouth's height, the tip's, its half width at each of OWN) of a beard as it's worn. was: its points on the plain head."""
    mid, _, d = eyes
    near = sorted(range(len(was)), key=lambda k: abs(was[k][2] - MOUTH))[:12]
    mouth, tip = sum(points[k][2] for k in near) / len(near), min(p[2] for p in points)
    span = max(mouth - tip, 1e-3)
    at, own = [((mouth - p[2]) / span, abs(p[0] - mid)) for p in points], []
    for t in OWN:
        own.append(max(next(filter(None, ([x for u, x in at if abs(u - t) < w] for w in (0.07, 0.12, 0.2))), [0.0])) or 0.2 * d)
    return mouth, tip, own


def reshaped(points, was, solid, eyes):
    """The beard's points (as worn on a face) with the outline asked for. eyes: lensshape.eyes_of() that face."""
    mid, up, d = eyes
    mouth, tip, own = widths(points, was, eyes)
    span = max(mouth - tip, 1e-3)
    k = max(STRETCH[0], min(STRETCH[1], (mouth - (up - solid["tip"] * d)) / span))
    chin = CHIN * d
    want = solid["w"] + [END * solid["w"][-1]]
    out = []
    for p, a in zip(points, was):
        t = (mouth - p[2]) / span
        z = p[2] - (k - 1) * span * (max(0.0, t - LIP) / (1 - LIP)) ** 1.3
        r = _line(LEVELS + (1.0,), want, (mouth - z) / span / k) * d / 2 / _line(OWN, own, t)
        inside = max(0.0, min(1.0, (mouth - z - chin) / (0.25 * d)))   # (beside the jaw it can only be wider; below the chin, narrower too)
        r = max(1 - (1 - WIDER[0]) * inside, min(WIDER[1], r))
        r = 1 + (r - 1) * max(0.0, min(1.0, 1 + t / 0.45))             # (up the cheeks, less and less)
        y = p[1]
        if y > FRONT and t > 0:
            y = FRONT + (y - FRONT) * (1 + (k ** 0.25 - 1) * min(1.0, t / 0.45))
        q = [mid + (p[0] - mid) * r, y, z]
        far = math.dist(a, q)
        out.append(q if far <= MOST else [u + (v - u) * MOST / far for u, v in zip(a, q)])
    return out
