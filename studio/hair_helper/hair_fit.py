"""The hair of a head's shape (hair_shape.py), put on a Sim's head: lined up by the face, hair told from skin by the photo, and what's left as solid
hair in a grid of 3 mm cubes round the head. No graphics card."""
import cv2
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

import hair_math as hm

FACE, HAIR, NOTHING = 1, 2, 0                 # what each pixel of the photo is; 3 is anything else (hair_shape's caller tells them apart)
EYES = 1.735                                  # about the height of a grown Sim's eyes
CHIN = 1.645                                  # and of a woman's chin


class FitError(RuntimeError):
    pass


def similarity(a, b, w):
    """The size, turn and move that bring points a to b."""
    ma, mb = np.average(a, 0, w), np.average(b, 0, w)
    x, y = a - ma, b - mb
    u, s, vt = np.linalg.svd((x*w[:, None]).T @ y)
    d = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    r = (u @ d @ vt).T
    k = (s*np.diag(d)).sum()/(w[:, None]*x**2).sum()
    return k, r, mb - k*r @ ma


def spread(v, n, f, near, reach, step):
    """Points all over the part of the shape within `reach` of `near`, no further than `step` apart, with their normals."""
    t = f[(np.abs(v[f].mean(1) - near) < reach).all(1)]
    if not len(t):
        return np.zeros((0, 3)), np.zeros((0, 3))
    long = np.sqrt(np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1))
    many = int(np.clip(np.ceil(np.quantile(long, .9)/step), 1, 9))
    w = np.array([(i + 1/3, j + 1/3) for i in range(many) for j in range(many - i)] + [(i + 2/3, j + 2/3) for i in range(many - 1) for j in range(many - 1 - i)])/many
    w = np.c_[1 - w.sum(1), w]
    return np.einsum("kj,tjc->tkc", w, v[t]).reshape(-1, 3), np.einsum("kj,tjc->tkc", w, n[t]).reshape(-1, 3)


def drawn(p, n, middle, half, size=512):
    """The points seen from the front (x right, y up, z near), `half` of a unit each way from `middle`: the picture, and the place behind each pixel."""
    q = (p - middle)/half
    i = hm.spots(np.c_[q[:, :2], q[:, 2]], size)
    y, x = np.nonzero(i >= 0)
    j = i[y, x]
    im = np.full((size, size, 3), 235, np.uint8)
    lit = np.clip(.25 + .8*(n[j] @ np.array([.15, .35, .92])), 0, 1)
    im[y, x] = (lit[:, None]*np.array([150, 178, 222])).astype(np.uint8)
    return cv2.GaussianBlur(cv2.medianBlur(im, 3), (0, 0), 1.0), i


def points_in(find, im, i, p):
    """[(how sure, how wide, five places on the shape)] of each face in a drawing."""
    find.setInputSize(im.shape[1::-1])
    out, r = [], find.detect(im)[1]
    for g in (r if r is not None else []):
        a = []
        for px, py in g[4:14].reshape(5, 2):
            near = i[max(0, int(py) - 3):int(py) + 4, max(0, int(px) - 3):int(px) + 4]
            near = near[near >= 0]
            a.append(np.median(p[near], 0) if len(near) else np.full(3, np.nan))
        if not np.isnan(a).any():
            out.append((float(g[-1]), float(max(g[2], g[3])), np.array(a)))
    return out


def turn_of(yaw, pitch, roll=0.):
    ca, sa, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    return np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])


CLOSE = [(a, b) for a in (-.22, -.11, 0, .11, .22) for b in (-.2, -.07, .07, .2)]
MARK_SHARE = np.array([1, 1, .6, .8, .8])


def face_marks(v, f, find, goal, close=CLOSE):
    """The shape's eyes, nose and mouth corners: looked for on drawings of the whole of it, then close up and straight on, from a few slight angles, keeping
    what those agree on. find: a cv2.FaceDetectorYN of 512 x 512. (size, turn, move, the points, how many drawings agreed), or None."""
    n = hm.normals(v, f)
    q = hm.spots(v, 256)
    if n[q[q >= 0]][:, 2].mean() < 0:
        n = -n
    p, m = spread(v, n, f, np.zeros(3), 9, .012)
    swap = [0, 2, 1]
    first = []
    for yaw in (0, -.35, .35):
        for pitch in (0, -.25, .25):
            q = turn_of(yaw, pitch)
            im, i = drawn(p @ q.T, m @ q.T, np.zeros(3), 1., 320)
            for sure, _, a in points_in(find, im, i, p):
                k, r, t = similarity(a[:, swap], goal, MARK_SHARE)
                e = np.linalg.norm(k*a[:, swap] @ r.T + t - goal, axis=1).mean()
                first.append((e + .012*(1 - sure), a, k, r, t))
    if not first:
        return None
    _, a, k, r, t = min(first, key=lambda x: x[0])
    many = 0
    for angles in (close[::3], close):
        # seen as the Sim's own face would be from straight in front
        s = np.eye(3)[swap] @ r @ np.eye(3)[swap]
        middle = a.mean(0)
        half = .15/k
        p, m = spread(v, n, f, middle, half*1.1, half/130)
        on = m @ s.T[:, 2] > -.1                                               # (what faces away can't be seen)
        p, m = p[on], m[on]
        got = []
        for yaw, pitch in angles:
            q = turn_of(yaw, pitch) @ s
            im, i = drawn((p - middle) @ q.T, m @ q.T, np.zeros(3), half, 400)
            for sure, wide, b in points_in(find, im, i, p):
                if 70 < wide < 360:
                    got.append((sure, b))
        if len(got) < 3:
            return (k, r, t, a[:, swap], many) if many else None
        b = np.array([x for _, x in got])
        mid = np.median(b, 0)
        off = np.linalg.norm(b - mid, axis=2).max(1)
        b = b[off <= np.quantile(off, .7)]
        a, many = np.median(b, 0), len(b)
        k, r, t = similarity(a[:, swap], goal, MARK_SHARE)
    return k, r, t, a[:, swap], many


def on_the_face(p, head, start=1.0):
    """The shape's points settled on the Sim's face, its size a little too: (size, turn, move) to put on them. p: the points of the shape, lined up."""
    r = np.random.default_rng(0)
    front = (p[:, 1] > .035) & (p[:, 2] < 1.785) & (p[:, 2] > 1.655) & (np.abs(p[:, 0]) < .07) & (hm.at(head["field"], p) < .03) & (hm.at(head["field"], p) > -.03)
    if front.sum() < 500:
        return 1.0, np.eye(3), np.zeros(3)
    q0 = p[r.choice(np.nonzero(front)[0], min(5000, front.sum()), replace=False)]
    size, turn, move = 1.0, np.eye(3), np.zeros(3)
    for _ in range(25):
        q = size*q0 @ turn.T + move
        d, j = head["near"].query(q)
        keep = d < max(.004, np.quantile(d, .8))
        k, rr, t = similarity(q0[keep], head["skin"][j[keep]], np.ones(keep.sum()))
        size, turn, move = float(np.clip(k, .92, 1.08)), rr, None
        move = head["skin"][j[keep]].mean(0) - size*turn @ q0[keep].mean(0)
    return size, turn, move


def labels(p, n, head, cam, photo):
    """For each point of the shape: 1 hair, 0 not. Points the photo sees take its word; the rest follow the nearest that did, or where they are."""
    f = hm.project(p, cam)
    facing = (n @ hm.turned(*cam[:3]).T)[:, 1]
    h, w = photo["what"].shape
    near = np.full((h//4 + 1, w//4 + 1), -9., np.float32)
    iu, iv = (f[:, 0]/4).astype(int).clip(0, w//4), (f[:, 1]/4).astype(int).clip(0, h//4)
    np.maximum.at(near, (iv, iu), f[:, 2].astype(np.float32))
    near = nd.maximum_filter(near, 3)
    x, y = f[:, 0].round().astype(int), f[:, 1].round().astype(int)
    on = (x >= 0) & (y >= 0) & (x < w) & (y < h)
    x, y = x.clip(0, w - 1), y.clip(0, h - 1)
    seen = on & photo["inside"][y, x] & (f[:, 2] > near[iv, iu] - .012) & (facing > .15)
    is_hair = photo["hair"][y, x] > .5
    lab = np.where(seen & is_hair, 1, np.where(seen & (photo["what"][y, x] != NOTHING), 0, -1))
    back = (p[:, 2] > np.where(p[:, 1] < 0, 1.668, 1.722)) & (p[:, 1] < np.where(p[:, 2] < 1.76, .03, .055))
    back |= (np.hypot(p[:, 0], p[:, 1]) > .085) & (p[:, 1] < .06)
    told = np.nonzero(lab >= 0)[0][::7]
    rest = lab < 0
    if not len(told) or not (lab == 1).any():
        raise FitError("no_hair")
    d, j = cKDTree(p[told]).query(p[rest], distance_upper_bound=.012)
    val = back[rest].astype(int)
    m = np.isfinite(d)
    val[m] = lab[told[j[m]]]
    lab[rest] = val
    sure = lab*seen == 1
    far = cKDTree(p[sure][::5]).query(p, distance_upper_bound=.035)[0]
    close = far < .035
    lab[~close & ~seen & (p[:, 2] < min(1.62, np.quantile(p[sure][:, 2], .02) - .005))] = 0               # (shoulders)
    lab[~seen & (p[:, 2] < 1.715) & (p[:, 1] > .025) & (hm.at(head["field"], p) < .02) & (far > .015)] = 0  # (the throat, not the inside of a lock over the cheek)
    return lab, sure


def solid(p, lab, head, photo, cam, high):
    """The hair as cubes, and how hairy each place near the head is (0 to 1)."""
    size, step, low, grid, field = hm.SIZE, hm.STEP, hm.LOW, head["grid"], head["field"]
    i = ((p - low)/step).astype(int)
    ok = ((i >= 0) & (i < size)).all(1)
    flat = np.ravel_multi_index(tuple(i[ok].T), tuple(size))
    count = np.bincount(flat, minlength=size.prod()).reshape(size)
    word = np.bincount(flat, lab[ok], size.prod()).reshape(size)/np.maximum(count, 1)
    there = count > 0
    full = nd.binary_fill_holes(nd.binary_closing(np.pad(there, 6), iterations=4))[6:-6, 6:-6, 6:-6]
    nearest = nd.distance_transform_edt(~there, return_distances=False, return_indices=True)
    word = word[tuple(nearest)].astype(np.float32)
    # a Sim's skull is taller than the shape's: everything over the eyes is stretched to it
    zs = low[2] + step*(np.arange(size[2]) + .5)
    skull = head["top"] + .012                                                 # (and what stands on top, a bun say, is only moved up)
    from_z = np.where(zs > EYES, EYES + (np.minimum(zs, skull) - EYES)/high + np.maximum(zs - skull, 0), zs)
    si = ((from_z - low[2])/step - .5).round().astype(int).clip(0, size[2] - 1)
    full, word = full[..., si], word[..., si]
    hairy = nd.gaussian_filter(word, 2.8)
    # the hairline from the photo, over the forehead and temples (from whichever side shows it best)
    c = np.argwhere((field < .02) & (field > -.006) & (grid[..., 1] > .015) & (grid[..., 2] > (1.66 if head["sex"] == 2 else CHIN)) & (grid[..., 2] < 1.88))
    q = grid[tuple(c.T)].astype(float)
    g = hm.slope(head["slope"], q)
    soft = cv2.GaussianBlur(photo["hair"], (0, 0), .25*cam[3]/100)
    h, w = soft.shape
    side = []
    for m in (np.array([1, 1, 1]), np.array([-1, 1, 1])):
        a = hm.project(q*m, cam)
        x, y = a[:, 0].round().astype(int).clip(0, w - 1), a[:, 1].round().astype(int).clip(0, h - 1)
        side.append((np.where(photo["inside"][y, x], ((g*m) @ hm.turned(*cam[:3]).T)[:, 1], -1), soft[y, x]))
    own = (side[0][0] > .35) | (side[0][0] >= side[1][0])
    facing, hair = np.where(own, side[0][0], side[1][0]), np.where(own, side[0][1], side[1][1])
    bare = np.zeros(size, np.float32)
    bare[tuple(c.T)] = (facing > .3) & (hair < .35) & (q[:, 2] < 1.80)
    hairy = np.where(nd.gaussian_filter(bare, 1.0) > .4, np.minimum(hairy, .2), hairy)
    told = np.zeros(size, np.float32)                                          # (and a lock or fringe over the forehead that the shape has lost)
    told[tuple(c.T)] = (facing > np.where(q[:, 2] > 1.82, .1, .45)) & (hair > .6) & (q[:, 2] > EYES) & (np.abs(q[:, 0]) < .065)
    told = nd.grey_closing(np.pad(np.clip(nd.gaussian_filter(told, 1.8)*1.9, 0, 1), 8), 7)[8:-8, 8:-8, 8:-8]
    hairy = np.maximum(hairy, told)
    body = full & (hairy > .5)
    body = nd.binary_opening(body, iterations=2) & body
    # what hangs below the chin is often thinner than that, and all of it is kept, at least 1.5 cm thick (the finish's smoothing loses thinner)
    thin = there[..., si] & (word > .5) & (grid[..., 2] < 1.74) & (field > .004)
    thin = nd.binary_closing(np.pad(thin, 6), iterations=4)[6:-6, 6:-6, 6:-6]
    lb, k = nd.label(thin, np.ones((3, 3, 3)))
    if k:
        many = np.bincount(lb.ravel())
        many[0] = 0
        thin = (many > .08*many.max())[lb]
    body |= nd.binary_dilation(thin, iterations=2) & (field > .002)
    hairy = np.maximum(hairy, nd.gaussian_filter((nd.binary_dilation(thin, iterations=3) & (field > .002)).astype(np.float32), 1.0))   # (and shown: the blur above loses a thin lock)
    return body, hairy


def full_enough(body, hairy, head, up=False):
    """The scalp's own layer over the skull, and a crown no flatter than the hair round it."""
    grid, field, top = head["grid"], head["field"], head["top"]
    ring = (np.abs(field) < 1.5*hm.STEP) & (grid[..., 2] > top - .06) & (hairy > .5)
    q = grid[ring].astype(float)
    if len(q):
        g, inside = hm.slope(head["slope"], q), (body | (field < .003)).astype(np.float32)
        deep = np.stack([hm.at(inside, q + g*s) > .5 for s in np.arange(.003, .09, .003)], 1).sum(1)*.003
        crown = q[:, 2] > top - .015
        side = ~crown & (q[:, 1] < .05)
        at_side = float(np.median(deep[side])) if side.any() else .01
        at_crown = float(np.median(deep[crown])) if crown.any() else at_side
        want = .007 if up else np.clip(max(at_crown, .75*at_side), .006, .035)   # (tied up it's flat to the head, and what's on top is the bun)
        body = body | (field < want*np.clip((grid[..., 2] - top + .06)/.045, 0, 1)) & (hairy > .5) & (grid[..., 2] > top - .06)
    low = np.where((grid[..., 1] > .04) & (head["sex"] == 1), CHIN, 1.69)   # (a lock over the cheek runs on down it; a beard isn't one)
    return body | (field < np.where(grid[..., 1] > .055, .0045, .0075)) & (hairy > .5) & (grid[..., 2] > low)


def ears_seen(head, photo, cam):
    """Square centimetres of bare ear the photo shows on the picture's left and right: skin where the head's ears fall."""
    v, out = head["V"], [0., 0.]
    a = hm.project(v, cam)
    middle = hm.project(np.array([[0, .06, 1.75]]), cam)[0, 0]
    bare = ((photo["what"] == FACE) & (photo["hair"] < .5) & photo["inside"]).astype(np.uint8)
    for side in (-1, 1):
        ear = (v[:, 0]*side > .0725) & (v[:, 2] < 1.765) & (v[:, 2] > 1.69)
        if not ear.any():
            continue
        spot = np.zeros(bare.shape, np.uint8)
        cv2.fillConvexPoly(spot, cv2.convexHull(a[ear, :2].round().astype(np.int32)), 1)
        out[int(a[ear, 0].mean() > middle)] = float((spot & bare).sum()*(100/cam[3])**2)
    return out


def show_ears(body, head, photo, cam, up=False):
    """The ears the photo shows are left out of the hair, and with short hair or hair tied up the other one too: it wouldn't cover just one. (hair, the sides whose
    ear shows: -1, 1)"""
    ears = photo["ears"] if "ears" in photo else ears_seen(head, photo, cam)
    if max(ears) <= 2.5:
        return body, []
    x = hm.project(np.array([[0, .06, 1.75], [.07, 0, 1.75]]), cam)[:, 0]
    right = np.sign(x[1] - x[0])
    turned_away = min(ears) < .3 and abs(cam[0]) > .25
    keep = [s for s, e in ((-right, ears[0]), (right, ears[1])) if e > 2.5 or turned_away and e == min(ears)]
    if up or float(head["grid"][..., 2][body].min()) > 1.64:
        keep = [-1, 1]
    v = head["V"]
    ear = v[(np.abs(v[:, 0]) > .0725) & (v[:, 2] < 1.765) & np.isin(np.sign(v[:, 0]), keep)]
    if not len(ear):
        return body, []
    d = cKDTree(ear).query(head["grid"].reshape(-1, 3), distance_upper_bound=.02)[0].reshape(hm.SIZE)
    return body & ~(d < .011), [int(s) for s in keep]


def fit(shape, head, photo, find, up=False):
    """The hair on a Sim's head. shape: (points, triangles), hair_shape's; head: hair_head's; photo: {rgb, hair (0 to 1), what (FACE...), inside, marks (five points)}; find: the face finder. {body, hairy, cam, off (mm), ears (the sides whose ear shows), front (the hair's edge over the forehead), low}"""
    v, f = shape[0].astype(np.float64), shape[1].astype(np.int64)
    middle, big = (v.min(0) + v.max(0))/2, 1.9/np.ptp(v, 0).max()
    v = (v - middle)*big
    n = hm.normals(v, f)
    i = hm.spots(v, 512)
    if n[i[i >= 0]][:, 2].mean() < 0:
        n = -n
    found = face_marks(v, f, find, head["marks"])
    if found is None:
        raise FitError("no_face")
    k, r, t, a, _ = found
    p, n = k*v[:, [0, 2, 1]] @ r.T + t, n[:, [0, 2, 1]] @ r.T
    size, turn, move = on_the_face(p, head)
    p, n = size*p @ turn.T + move, n @ turn.T
    off = float((np.linalg.norm(size*(k*a @ r.T + t) @ turn.T + move - head["marks"], axis=1)*1000).max())
    cam = hm.camera(head["marks"], photo["marks"])
    lab, sure = labels(p, n, head, cam, photo)
    top = head["top"] + .012
    mid = p[(lab == 1) & (np.abs(p[:, 0]) < .05), 2]
    high = max(1., (top - EYES)/max(.03, (np.quantile(mid, .985) if len(mid) else top) - EYES))
    body, hairy = solid(p, lab, head, photo, cam, min(high, 1.5))
    body = full_enough(body, hairy, head, up)
    body, ears = show_ears(body, head, photo, cam, up)
    lb, k = nd.label(body, np.ones((3, 3, 3)))
    if not k:
        raise FitError("no_hair")
    many = np.bincount(lb.ravel())
    many[0] = 0
    body = (many > .06*many.max())[lb] & (head["field"] > -.006)
    grid, front = head["grid"], []
    for x in (-.03, 0, .03):
        m = body & (np.abs(grid[..., 0] - x) < .012) & (grid[..., 1] > .055) & (head["field"] < .03)
        front.append(float(grid[..., 2][m].min()) if m.any() else 1.9)
    return dict(body=body, hairy=hairy, cam=cam, off=off, ears=ears, front=front, low=float(grid[..., 2][body].min()), high=high)
