"""The hair of a head's shape (hair_shape.py), put on a Sim's head: lined up by the face, hair told from skin by the photo, and what's left as solid
hair in a grid of 3 mm cubes round the head. No graphics card."""
import cv2
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

import hair_math as hm

FACE, HAIR, OTHER, NOTHING = 1, 2, 3, 0       # what each pixel of the photo is (hair_shape's caller tells them apart)
EYES = 1.735                                  # about the height of a grown Sim's eyes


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


def face_marks(v, n, find, goal):
    """The shape's eyes, nose and mouth corners, found on drawings of it from the front and a little to each side. find: a cv2.FaceDetectorYN of 512 x 512.
    (how far off, size, turn, move, the points)"""
    w, best = np.array([1, 1, .6, .8, .8]), None
    for yaw in (0, -.35, .35):
        for pitch in (0, -.25, .25):
            for roll in (0, -.2, .2):
                ca, sa, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
                q = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
                i = hm.spots(v @ q.T, 512)
                y, x = np.nonzero(i >= 0)
                j = i[y, x]
                lit = np.clip(.3 + .75*((n[j] @ q.T) @ np.array([.2, .45, .85])), 0, 1)
                im = np.full((512, 512, 3), 235, np.uint8)
                im[y, x] = (lit[:, None]*np.array([150, 178, 222])).astype(np.uint8)
                im = cv2.GaussianBlur(cv2.medianBlur(im, 3), (0, 0), 1.2)
                r = find.detect(im)[1]
                for g in (r if r is not None else []):
                    a = []
                    for px, py in g[4:14].reshape(5, 2):
                        near = i[max(0, int(py) - 3):int(py) + 4, max(0, int(px) - 3):int(px) + 4]
                        near = near[near >= 0]
                        a.append(np.median(v[near], 0) if len(near) else np.full(3, np.nan))
                    a = np.array(a)[:, [0, 2, 1]]
                    if np.isnan(a).any():
                        continue
                    k, rr, t = similarity(a, goal, w)
                    e = np.linalg.norm(k*a @ rr.T + t - goal, axis=1).mean() + .004*(1 - g[-1])
                    if best is None or e < best[0]:
                        best = (e, k, rr, t, a)
                if best and best[0] < .003:
                    return best
    return best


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
    close = cKDTree(p[sure][::5]).query(p, distance_upper_bound=.035)[0] < .035
    lab[~close & ~seen & (p[:, 2] < min(1.62, np.quantile(p[sure][:, 2], .02) - .005))] = 0               # (shoulders)
    lab[~seen & (p[:, 2] < 1.715) & (p[:, 1] > .025) & (hm.at(head["field"], p) < .02)] = 0                 # (the throat)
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
    c = np.argwhere((field < .02) & (field > -.006) & (grid[..., 1] > .015) & (grid[..., 2] > 1.66) & (grid[..., 2] < 1.80))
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
    bare[tuple(c.T)] = (facing > .3) & (hair < .35)
    hairy = np.where(nd.gaussian_filter(bare, 1.0) > .4, np.minimum(hairy, .2), hairy)
    body = full & (hairy > .5)
    body = nd.binary_opening(body, iterations=2) & body
    # what hangs below the chin is often thinner than that, and all of it is kept, at least 1 cm thick
    thin = there[..., si] & (word > .5) & (grid[..., 2] < 1.74) & (field > .004)
    thin = nd.binary_closing(np.pad(thin, 6), iterations=4)[6:-6, 6:-6, 6:-6]
    lb, k = nd.label(thin, np.ones((3, 3, 3)))
    if k:
        many = np.bincount(lb.ravel())
        many[0] = 0
        thin = (many > .08*many.max())[lb]
    body |= nd.binary_dilation(thin, iterations=1) & (field > .002)
    return body, hairy


def full_enough(body, hairy, head):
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
        want = np.clip(max(at_crown, .75*at_side), .006, .035)
        body = body | (field < want*np.clip((grid[..., 2] - top + .06)/.045, 0, 1)) & (hairy > .5) & (grid[..., 2] > top - .06)
    return body | (field < np.where(grid[..., 1] > .055, .0045, .0075)) & (hairy > .5) & (grid[..., 2] > 1.69)


def show_ears(body, head, photo, cam):
    """The ears the photo shows are left out of the hair. (hair, whether any do)"""
    ears = photo["ears"]                       # square centimetres of ear seen on the picture's left and right
    if max(ears) <= 2.5:
        return body, False
    x = hm.project(np.array([[0, .06, 1.75], [.07, 0, 1.75]]), cam)[:, 0]
    right = np.sign(x[1] - x[0])
    turned_away = min(ears) < .3 and abs(cam[0]) > .25
    keep = [s for s, e in ((-right, ears[0]), (right, ears[1])) if e > 2.5 or turned_away and e == min(ears)]
    v = head["V"]
    ear = v[(np.abs(v[:, 0]) > .0725) & (v[:, 2] < 1.765) & np.isin(np.sign(v[:, 0]), keep)]
    if not len(ear):
        return body, False
    d = cKDTree(ear).query(head["grid"].reshape(-1, 3), distance_upper_bound=.02)[0].reshape(hm.SIZE)
    return body & ~(d < .011), True


def fit(shape, head, photo, find):
    """The hair on a Sim's head. shape: (points, triangles); head: hair_head's; photo: {rgb, hair (0 to 1), what (FACE...), inside, marks (five points),
    ears}; find: the face finder. {body, hairy, cam, off (mm), ears, front (the hair's edge over the forehead), low}"""
    v, f = shape[0].astype(np.float64), shape[1].astype(np.int64)
    v = (v - (v.min(0) + v.max(0))/2)*(1.9/np.ptp(v, 0).max())
    n = hm.normals(v, f)
    i = hm.spots(v, 512)
    if n[i[i >= 0]][:, 2].mean() < 0:
        n = -n
    best = face_marks(v, n, find, head["marks"])
    if best is None:
        raise FitError("no_face")
    _, k, r, t, a = best
    off = float((np.linalg.norm(k*a @ r.T + t - head["marks"], axis=1)*1000).max())
    p, n = k*v[:, [0, 2, 1]] @ r.T + t, n[:, [0, 2, 1]] @ r.T
    # its depth and height settled on the face itself
    face = (hm.at(head["field"], p) < .02) & (p[:, 1] > .06) & (p[:, 2] < 1.765) & (p[:, 2] > 1.65) & (np.abs(p[:, 0]) < .055)
    if face.any():
        j = np.random.default_rng(0).choice(np.nonzero(face)[0], min(4000, face.sum()), replace=False)
        for _ in range(12):
            e = head["skin"][head["near"].query(p[j])[1]] - p[j]
            p = p + np.clip(np.median(e, 0), -.004, .004)*np.array([0, 1, .3])
    cam = hm.camera(head["marks"], photo["marks"])
    lab, sure = labels(p, n, head, cam, photo)
    top = head["top"] + .012
    mid = p[(lab == 1) & (np.abs(p[:, 0]) < .05), 2]
    high = max(1., (top - EYES)/max(.03, (np.quantile(mid, .985) if len(mid) else top) - EYES))
    body, hairy = solid(p, lab, head, photo, cam, min(high, 1.5))
    body = full_enough(body, hairy, head)
    body, ears = show_ears(body, head, photo, cam)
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
