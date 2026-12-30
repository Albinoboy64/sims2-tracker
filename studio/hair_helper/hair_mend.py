"""Made hair put right where the shape or the photo misleads (each seen on a try in the game, 29 Dec 2026): gaps in hanging hair, loose tufts beside it,
straggles down the neck of a crop, and the photo's light left in the colour."""
import cv2
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

import hair_math as hm

NA, DZ = 90, 2          # directions round the neck (4 degrees each), layers of the grid in one row
AX = np.array([0, -.02])


def reach(photo, cam, middle):
    """How low the photo shows hair on the Sim's two sides (x below 0, x above 0), in metres; 9 where it shows none. Hair cut off by the photo's edge is
    taken as going on: to the shoulders, or a little past where it was cut. middle: hair_math.MIDDLE (the camera looks nearly level, so a pixel's height is its place's)."""
    y, x = np.nonzero((photo["hair"] > .5) & photo["inside"])
    if not len(y):
        return 9., 9.
    side = (x - cam[4])/cam[3]*np.cos(cam[0])
    up = middle[2] - (y - cam[5])/cam[3]
    last, out = np.nonzero(photo["inside"].any(1))[0].max(), []
    for s in (-1, 1):
        m = (side*s > .035) & (side*s < .30)
        q = float(np.quantile(up[m], .02)) if m.sum() > 40 else 9.
        cut = x[m & (y > last - 4)]
        if q < 1.72 and len(cut) and np.ptp(cut) > .012*cam[3]:
            q = min(q, max(1.50, min(q - .03, 1.55)))
        out.append(q)
    return tuple(out)


def curtain(vol, fld, grid, VX, LO, low, wide=.108, chin=1.70, top=1.76):
    """Hair below the head as a curtain: out(direction, height) = how far out its outside is. low: reach()'s, which says how long the hair is: the shape made
    from one photo often loses the ends or the back, or takes the neck for hair. What's missing is filled, the hem is evened, and what hangs outside it
    or by itself is dropped. Hair above `top` is left as it is. (volume, how much was filled, how much was dropped, in cubic centimetres)"""
    x, y, z = grid[..., 0] - AX[0], grid[..., 1] - AX[1], grid[..., 2]
    cm3 = VX**3*1e6
    known = [q for q in low if q < 5]
    lowest = min(known) if known else None
    if lowest is not None and lowest > 1.665 or lowest is None:                # (a crop: it ends at the nape, whatever the shape has there)
        nape = 1.690 - .012*np.clip(1 - np.abs(x)/.035, 0, 1)
        if lowest is None or lowest > 1.74:                                    # (the hairline rises from the nape to behind the ear)
            nape = nape + np.clip(grid[..., 1] + .045, 0, .05)*(grid[..., 1] < .012)
        cut = vol & (z < (nape if lowest is None or lowest > 1.70 else lowest - .006))
        return vol & ~cut, 0., float(cut.sum()*cm3)
    r = np.hypot(x, y)
    turn = np.arctan2(x, -y)/(2*np.pi)                                         # (0 straight back, a quarter each side)
    az = ((turn + .5)*NA).astype(int) % NA
    row = (np.arange(vol.shape[2])//DZ)[None, None].repeat(vol.shape[0], 0).repeat(vol.shape[1], 1)
    nr = row.max() + 1
    out = np.zeros((NA, nr))
    np.maximum.at(out, (az[vol], row[vol]), r[vol])
    zc = LO[2] + VX*DZ*(np.arange(nr) + .5)
    a = (np.arange(NA) + .5)/NA - .5
    has = nd.binary_opening(np.pad(out > 0, ((6, 6), (0, 0)), mode="wrap"), np.ones((5, 3)))[6:-6]   # (narrower than 20 degrees is a tuft)
    # how low it goes each way: the photo's word at the sides, a little higher and level between them at the back
    left, right = [q if q < 1.72 else None for q in low]
    one = left is None or right is None
    left, right = left if left is not None else right, right if right is not None else left
    if one:                                                                    # (over one shoulder, or the other side can't be seen)
        shape = [min([zc[np.nonzero(has[k])[0].min()] for k in range(NA) if has[k].any() and s*a[k] > .1], default=9.) for s in (-1, 1)]
        if low[0] > 1.72:
            left = float(np.clip(shape[0], right, 1.70))
        else:
            right = float(np.clip(shape[1], left, 1.70))
    else:                                                                      # (cut to one length: the side that looks shorter has gone behind the shoulder)
        least = min(left, right)
        left, right = [least + .25*(q - least) for q in (left, right)]
    back = (left + right)/2
    hem = np.interp(a, [-.33, -.2, 0, .2, .33], [left, left + .01, back + .015, right + .01, right])
    hung = np.abs(a) < .33                                                     # (within 60 degrees of the front it's the face's and the throat's)
    front = ~hung & (np.abs(a) < .46)                                          # (locks in front of the shoulders, where the shape has them)
    own = np.array([zc[np.nonzero(has[k] & (zc < top))[0].min()] if (has[k] & (zc < top)).any() else 9. for k in range(NA)])
    hung |= front & (own < chin - .02)
    want = (zc[None] >= hem[:, None]) & hung[:, None] & (zc < top)[None]
    # how far out: the outsides that are there, the odd ones out taken away; below them, straight down
    val = np.where(has, out, 0.)
    wt = has.astype(float)
    for k in range(nr - 2, -1, -1):
        gone = (wt[:, k] == 0) & (wt[:, k + 1] > 0) & (zc[k] < top)
        val[gone, k], wt[gone, k] = val[gone, k + 1]*1.0, wt[gone, k + 1]*.8

    def smooth(q, s):
        return nd.gaussian_filter(np.pad(q, ((20, 20), (0, 0)), mode="wrap"), s)[20:-20]
    near, far = smooth(val*wt, 1.2)/np.maximum(smooth(wt, 1.2), 1e-6), smooth(val*wt, 5)/np.maximum(smooth(wt, 5), 1e-6)
    R = np.minimum(np.where(smooth(wt, 1.2) > .1, near, far), far + .035)
    R = np.maximum(R, np.where(np.abs(a) < .33, .082, 0)[:, None])             # (clear of the neck)
    at = int(np.argmin(np.abs(zc - chin)))                                     # (it hangs: blown or spread over a shoulder it would stand out in the air on a Sim)
    R = np.minimum(R, R[:, at:at + 1] + .22*np.maximum(chin - zc, 0)[None] + .004)
    most = np.minimum(wide/np.maximum(np.abs(np.sin(2*np.pi*a)), .01), wide + .06)[:, None]
    R = np.where(zc < chin + .04, np.minimum(R, most), R)                      # (nor any wider from side to side than the game's own hangs)
    Rv = R[az, row]
    # (solid behind the neck: a thin sheet is lost when the mesh is brought to the game's detail)
    fill = want[az, row] & (r < Rv) & (r > np.where(np.abs(turn) < .25, 0, Rv - .045)) & (fld > .002) & ~((grid[..., 1] > .045) & (np.abs(grid[..., 0]) < .06))
    loose = vol & (z < chin + .02) & ((z < hem[az] - .004) | ~hung[az] | (r > Rv + .012*np.clip((z - chin + .02)/.04, 0, 1) + .001))   # (level with what's filled in below, or it stands over it as a ledge)
    new = (vol & ~loose) | fill
    new = nd.binary_closing(np.pad(new, 4), iterations=2)[4:-4, 4:-4, 4:-4] | new
    holes = nd.binary_closing(np.pad(new, 10), iterations=8)[10:-10, 10:-10, 10:-10] & ~new & (z < chin - .03) & (r < Rv + .008) & (z > hem[az] + .02) & (fld > .004)
    new = new | holes                                                          # (a hole through hanging hair)
    new &= ~((fld < .0015) & ~vol)
    lb, n = nd.label(new)
    if n > 1:
        many = np.bincount(lb.ravel())
        many[0] = 0
        new = (many > .15*many.max())[lb]
    return new, float((new & ~vol).sum()*cm3), float(loose.sum()*cm3)


def ball(body, hairy, grid, top):
    """An afro's outside as one round shape: how far out it is each way, the bumps and ledges smoothed off."""
    c = np.array([0, -.015, 1.765])
    q = grid - c
    r = np.linalg.norm(q, axis=-1)
    across, up = 72, 36
    i = (np.arctan2(q[..., 0], q[..., 1])/(2*np.pi) + .5)*across
    j = (np.arcsin(q[..., 2]/(r + 1e-9))/np.pi + .5)*up
    far = np.zeros((up, across))
    np.maximum.at(far, (j[body].astype(int).clip(0, up - 1), i[body].astype(int) % across), r[body])
    have = (far > 0).astype(float)

    def smooth(a):
        return nd.gaussian_filter(np.pad(a, ((4, 4), (0, 0)), mode="edge"), (2.2, 2.2), mode=("nearest", "wrap"))[4:-4]
    far = smooth(far)/np.maximum(smooth(have), 1e-3)
    far = .65*far + .35*far[:, ::-1]                                           # (both sides alike, or nearly: one blown out or pressed flat in the photo is not how it's worn)
    out = nd.map_coordinates(np.pad(far, ((0, 0), (1, 1)), mode="wrap"), np.array([j - .5, i + .5]), order=1, mode="nearest")
    face = (grid[..., 1] > .055) & (np.abs(grid[..., 0]) < .075) & (grid[..., 2] < top - .03)
    low = float(np.quantile(grid[..., 2][body], .01))
    return (body & (r < out + .006)) | (r < out) & (hairy > .5) & ~face & (grid[..., 2] > low)


def plain_light(med):
    """The hair's own colour from what the photo shows (Lab). Hair that dark has no blue or green of its own: it's the sky or a screen."""
    L, a, b = [float(q) for q in med]
    c = np.hypot(a, b)
    if b < 3 and (L < 26 or c < 9) and c < 26:                              # (dyed blue or green is stronger, and lighter)
        a, b = float(np.clip(a, 1.5, 5)), 3.0
    elif a < 1 and b > 0 and c < 45:                                        # (green cast on fair hair)
        a = 1.0 + .1*b
    return np.array([L, a, b])


def even(path, m):
    """Each strip's line with m points the same way apart. (One that stopped early has its last points in one place, which squeezed its picture's tip away.)"""
    out = np.empty((len(path), m, 3))
    for k, q in enumerate(path):
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        d = d + np.arange(len(d))*1e-9
        for c in range(3):
            out[k, :, c] = np.interp(np.linspace(0, d[-1], m), d, q[:, c])
    return out


def places(p):
    """Where on the hair each used point of a part's picture lies: (rows, columns, places)."""
    t = p["tex"].shape[0]
    _, which, where = hm.raster(np.c_[p["UV"]*t, np.zeros(len(p["UV"]))], p["F"], t, t)
    y, x = np.nonzero(which[0] >= 0)
    c, b = p["F"][which[0][y, x]], where[0][y, x]
    return y, x, (p["V"][c]*np.c_[1 - b.sum(1), b][..., None]).sum(1)


def off_ears(parts, head, bare, reach=.009):
    """The strands kept off an ear that shows: an end that lay across one, or hooked round it, looked like a speck or a stray hair. bare: the sides (-1, 1) it's bare on."""
    v, new = head["V"], {}
    ear = v[(np.abs(v[:, 0]) > .0725) & (v[:, 2] < 1.765) & np.isin(np.sign(v[:, 0]), list(bare))]
    if not len(ear):
        return parts
    tree, top = cKDTree(ear), ear[:, 2].max() - .004
    for p in parts:
        if strand(p):
            y, x, q = places(p)
            on = np.isfinite(tree.query(q, distance_upper_bound=reach)[0]) & (q[:, 2] < top)
            tex = new.setdefault(id(p["tex"]), p["tex"].copy())
            tex[y[on], x[on], 3] = 0
    return [dict(p, tex=new.get(id(p["tex"]), p["tex"])) for p in parts]


def joined(parts, cell=.0025, solid=90):
    """The parts with nothing loose on them: what doesn't touch the rest of the hair (seen as places on it, 2.5 mm apart) is made see-through."""
    got, seen = [], {}
    for k, p in enumerate(parts):
        y, x, q = places(p)
        got.append((k, y, x, q, p["tex"][y, x, 3] >= (0 if p["solid"] else solid)))
    low = np.min([q.min(0) for _, _, _, q, _ in got], 0) - 2*cell
    size = ((np.max([q.max(0) for _, _, _, q, _ in got], 0) - low)/cell).astype(int) + 3
    there = np.zeros(size, bool)
    at = [tuple(((q - low)/cell).astype(int).T) for _, _, _, q, _ in got]
    for i, (_, _, _, _, a) in zip(at, got):
        there[tuple(c[a] for c in i)] = True
    lb, n = nd.label(there, np.ones((3, 3, 3)))
    if n < 2:
        return parts
    many = np.bincount(lb.ravel())
    many[0] = 0
    main = nd.binary_dilation(lb == many.argmax(), np.ones((3, 3, 3)))
    for i, (k, y, x, _, a) in zip(at, got):
        tex = parts[k]["tex"]
        if parts[k]["solid"]:
            continue
        off = ~main[i]
        new = seen.setdefault(id(tex), tex.copy())
        new[y[off], x[off], 3] = 0
    return [dict(p, tex=seen.get(id(p["tex"]), p["tex"])) for p in parts]


def framed(v, size):
    """How large and how high to draw all of it."""
    low, high = v[:, 2].min(), v[:, 2].max()
    k = size/max(.36, high - low + .03)
    return k, size/2 + k*((high + low)/2 - hm.MIDDLE[2])


def strand(p):
    """Whether a part is one of the strands' layers, not the hair's own skin or what's under it."""
    return not p["solid"] and p["name"] != "hairalpha3"


def shell(p):
    """Whether a part is the hair's own skin."""
    return p["name"] == "hairalpha3"


def no_solid(p):
    return not p["solid"]


def lined(parts, head, size=420, sides=24, least=.35):
    """The parts with an inside where one is needed. The game shows a triangle only from its outside, so a look in behind the hair, by the forehead or under its ends, went right through
    to the room. Every strand gets one, as it bends away at the hair's edge; of the rest, each triangle that would fill such a place."""
    v = np.concatenate([p["V"] for p in parts])
    k, middle = framed(v, size)
    wanted = [np.zeros(len(p["F"]), int) for p in parts]
    for pitch in (.05, .3, -.25):
        for yaw in np.arange(sides)*2*np.pi/sides + pitch:
            cam = [yaw, pitch, 0, k, size/2, middle]
            there = np.zeros(size*size, bool)
            there[hm.outline(hm.project(head["V"], cam), head["F"], size, size)[0]] = True
            out, inside = np.zeros(size*size), []
            for p, w in zip(parts, wanted):
                q = hm.project(p["V"], cam)
                spot, t, b, _ = hm.outline(q, p["F"], size, size)
                uv = (p["UV"][p["F"][t]]*np.c_[1 - b.sum(1), b][..., None]).sum(1)
                y, x = [np.clip((uv[:, c]*p["tex"].shape[0]).astype(int), 0, p["tex"].shape[0] - 1) for c in (1, 0)]
                a = np.ones(len(t)) if p["solid"] else p["tex"][y, x, 3]/255
                own = hm.facing(q, p["F"])[t]
                np.maximum.at(out, spot[own], a[own])
                back = ~own & (a >= least)
                inside.append((w, spot[back], t[back]))
            bare = ~there & (out < least)
            for w, spot, t in inside:
                w += np.bincount(t[bare[spot]], minlength=len(w))
    return [dict(p, F=np.concatenate([p["F"], p["F"][(w > 1) | strand(p)][:, ::-1]])) for p, w in zip(parts, wanted)]


BROW = 1.755     # below this (m) the hair's edge beside the face has no sharp corners


def spikes(full, skin, k, slim=.006, out=.004):
    """Thin strands that reach out of an outline: what of it is narrower than slim and gets further than out from the rest (m). k: picture points a metre."""
    e = lambda m: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*int(round(m*k/2)) + 1,)*2)
    broad = cv2.morphologyEx(full.astype(np.uint8), cv2.MORPH_OPEN, e(slim)) | skin.astype(np.uint8)
    away = cv2.distanceTransform(1 - broad, cv2.DIST_L2, 5)
    thin = full & (away > .0012*k)
    n, lb = cv2.connectedComponents(thin.astype(np.uint8), connectivity=8)
    far = np.zeros(n)
    np.maximum.at(far, lb[thin], away[thin])
    return thin & (far > out*k)[lb]


def tongues(skin, face, k, high=.016, out=.005):
    """Hair that reaches forward across the cheek with bare face both above and below it, as no sideburn or lock does (2333): no higher than high, and further out than out (m)."""
    tall = 2*int(round(high*k/2)) + 1
    between = cv2.morphologyEx(np.pad(face.astype(np.uint8), tall), cv2.MORPH_CLOSE, np.ones((tall, 1), np.uint8))[tall:-tall, tall:-tall] > 0
    found = between & skin
    n, lb, st, _ = cv2.connectedComponentsWithStats(found.astype(np.uint8), connectivity=8)
    return found & (st[:, cv2.CC_STAT_WIDTH] > out*k)[lb]


def corners(skin, hair, bare, square, k):
    """The sharp corners the hair's own skin points across the face with. bare: where the head is; square: how squarely each place is seen. Edge on, a broad lock is thin too, and
    past the cheek it's the room that lies beside it, not the face: neither is a corner."""
    burr = spikes(skin, np.zeros(skin.shape, bool), k, .005, .0025) | tongues(skin, bare & ~hair, k)
    n, lb = cv2.connectedComponents(burr.astype(np.uint8), connectivity=8)
    for j in range(1, n):
        piece = lb == j
        by = (cv2.dilate(piece.astype(np.uint8), np.ones((3, 3))) > 0) & ~hair
        if square[piece].min() < .5 or not by.any() or not bare[by].all():
            burr[piece] = False
    return burr


def swept(parts, head, size=420, sides=12, times=5, short=False):
    """The parts looked at from all round, nothing else in the way: any piece of hair that stands apart from the rest in the outline is made see-through where
    it was seen. (Two places can touch and still show a gap from the side.) So is a small patch by itself on the bare face or neck, as the top of a beard leaves.
    short: a short cut, whose thin strands don't reach out of the rest either (long hair's ends do)."""
    v = np.concatenate([p["V"] for p in parts])
    uv, own = np.concatenate([p["UV"] for p in parts]), np.concatenate([np.full(len(p["F"]), k) for k, p in enumerate(parts)])
    f = np.concatenate([p["F"] + n for p, n in zip(parts, np.cumsum([0] + [len(p["V"]) for p in parts]))])
    k, middle = framed(v, size)
    new = {id(p["tex"]): p["tex"] if p["solid"] else p["tex"].copy() for p in parts}
    pics = [new[id(p["tex"])] for p in parts]
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)*k*k + 1e-9
    views, angles = [], [(y, 0) for y in np.arange(sides//2)*2*np.pi/sides] + [(y, .3) for y in np.arange(sides)*2*np.pi/sides + .3]   # (level, the other side's outline is the same)
    for angle in angles + [(y, 0) for y in (-1.6, -.8, 0, .8, 1.6)]:
        face, bare, square, cam = None, None, None, [*angle, 0, k, size/2, middle]
        seen_as = hm.project(v, cam)
        spot, t, b, near = hm.outline(seen_as, f, size, size)
        if len(views) >= len(angles):                                          # (what lies on the skin, not what's seen past the neck)
            skin = hm.raster(hm.project(head["V"], cam), head["F"], size, size)[0][0].ravel()
            seen = near > skin[spot]
            spot, t, b = spot[seen], t[seen], b[seen]
            face = np.full(size*size, -9.)
            np.maximum.at(face, spot, near[seen])
            face, bare = ((skin > -9) & (face - skin < .03)).reshape(size, size), (skin > -9).reshape(size, size)
            e, g = [(seen_as[f[t, c]] - seen_as[f[t, 0]])[:, :2] for c in (1, 2)]
            mine, square = np.array([shell(p) for p in parts])[own[t]], np.zeros(size*size)
            np.maximum.at(square, spot[mine], (np.abs(e[:, 0]*g[:, 1] - e[:, 1]*g[:, 0])/area[t])[mine])
            square = square.reshape(size, size)
        elif short:
            there = np.zeros(size*size, bool)
            there[hm.outline(hm.project(head["V"], cam), head["F"], size, size)[0]] = True
        views.append((spot, own[t], (uv[f[t]]*np.c_[1 - b.sum(1), b][..., None]).sum(1), face, there.reshape(size, size) if short and face is None else None, bare, square))
    for _ in range(times):
        found = 0
        for spot, who, at, face, there, bare, square in views:
            a, places = np.zeros(len(who), np.float32), []
            for j, (p, tex) in enumerate(zip(parts, pics)):
                m = np.nonzero(who == j)[0]
                y, x = [np.clip((at[m, c]*tex.shape[0]).astype(int), 0, tex.shape[0] - 1) for c in (1, 0)]
                a[m] = 1 if p["solid"] else tex[y, x, 3]/255
                places.append((m, y, x))
            shows = (1 - np.exp(np.bincount(spot, np.log(np.maximum(1 - a, 1e-6)), size*size))).reshape(size, size)
            apart, thin, burr = np.zeros((size, size), bool), None, None
            if face is not None:                                               # (a sharp corner of the hair's own skin on the cheek; a fringe may come to points)
                own = np.zeros(size*size)
                for p, (m, _, _) in zip(parts, places):
                    if shell(p):
                        np.maximum.at(own, spot[m], a[m])
                burr = corners(own.reshape(size, size) > .35, shows > .35, bare, square, k)
                burr[:max(0, int(middle - k*(BROW - hm.MIDDLE[2])))] = False
            if there is not None:                                              # (a flat lock seen edge on is thin too, but the hair's own skin is in it)
                skins = np.zeros(size*size)
                for p, (m, _, _) in zip(parts, places):
                    if not strand(p):
                        np.maximum.at(skins, spot[m], a[m])
                thin = spikes((shows > .35) | there, there, k) & (skins.reshape(size, size) < .35)
            for least in (.10, .35) if face is None else (.3,):                # (joined only by strands too faint to see isn't joined)
                n, lb, st, _ = cv2.connectedComponentsWithStats((shows > least).astype(np.uint8), connectivity=8)
                if n < 3:
                    continue
                off = (lb > 0) & (lb != 1 + st[1:, cv2.CC_STAT_AREA].argmax())
                if face is not None:
                    many = np.bincount(lb.ravel(), minlength=n)
                    off &= ((np.bincount(lb[face], minlength=n) > .8*many) & (many < .0008*k*k))[lb]
                apart |= off
            for where, only, wide in ((apart, no_solid, 5), (thin, strand, 11), (burr, shell, 5)):
                if where is None or not where.any():
                    continue
                hit = where.ravel()[spot]
                found += int(where.sum())
                for p, tex, (m, y, x) in zip(parts, pics, places):
                    if only(p) and hit[m].any():
                        mark = np.zeros(tex.shape[:2], np.uint8)
                        mark[y[hit[m]], x[hit[m]]] = 1
                        tex[cv2.dilate(mark, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (wide, wide))) > 0, 3] = 0
        if not found:
            break
    for t in {id(t): t for p, t in zip(parts, pics) if strand(p)}.values():   # (what the clearing left of a strip)
        for least in (12, 70, 128):                                            # (held on only by dots too faint to see, a bead at a strand's end looks loose)
            n, lb, st, _ = cv2.connectedComponentsWithStats((t[..., 3] > least).astype(np.uint8), connectivity=8)
            small = (st[:, cv2.CC_STAT_AREA] < 160)[lb] & (lb > 0)
            t[..., 3][cv2.dilate(small.astype(np.uint8), np.ones((3, 3))) > 0] = 0
    return [dict(p, tex=t) for p, t in zip(parts, pics)]


# ---------------------------------------------------------------- one layer over another

EAR = .0075     # how far hair that covers an ear stands off the plain head's (m): nearly all of the game's face shapes hold theirs less than 6 mm further out


def tucked(head, place, f, rim, wide=.038):
    """A band from the head's own open edge, just under the scalp sewn to it: (points, triangles, normals). Wide enough to lie behind the triangles the scalp leaves
    out by the root of an ear, where the room showed right through the head. Behind the ears it goes on deep under the face too: a Sim's features carry
    the ears out, and a slit opened there. place, f: the head with each place once. rim: its open edges."""
    group = {}

    def end(k):
        while group.setdefault(k, k) != k:
            k = group[k]
        return k
    for a, b in rim:
        group[end(int(a))] = end(int(b))
    top = end(int(rim.ravel()[place[rim.ravel()][:, 2].argmax()]))
    rim = np.array([e for e in rim if end(int(e[0])) == top])
    third = {}                                                                 # (the corner across from each open edge says which side the face is)
    for t in f:
        for k in range(3):
            third[tuple(sorted((int(t[k]), int(t[(k + 1) % 3]))))] = int(t[(k + 2) % 3])
    away = {}
    for a, b in rim:
        p, q, c = place[a], place[b], place[third[tuple(sorted((int(a), int(b))))]]
        d = (q - p)/(np.linalg.norm(q - p) + 1e-12)
        out = (p - c) - ((p - c) @ d)*d
        for k in (int(a), int(b)):
            away[k] = away.get(k, 0) + out/(np.linalg.norm(out) + 1e-12)
    ids = {k: n for n, k in enumerate(away)}
    p, d = place[list(away)], np.array(list(away.values()))
    n = hm.slope(head["slope"], p)
    d -= n*(d*n).sum(1, keepdims=True)
    q = p + wide*d/(np.linalg.norm(d, axis=1, keepdims=True) + 1e-12)
    for _ in range(3):
        q = q - hm.slope(head["slope"], q)*np.clip(hm.at(head["field"], q) - .0004, -.01, .01)[:, None]
    u = p - .014*d/(np.linalg.norm(d, axis=1, keepdims=True) + 1e-12)
    for _ in range(3):
        u = u - hm.slope(head["slope"], u)*np.clip(hm.at(head["field"], u) + .009, -.01, .01)[:, None]
    ear = (np.abs(p[:, 0]) > .058) & (p[:, 1] < .02) & (p[:, 2] < 1.775)
    v, n, tri, m = np.concatenate([p, q, u]), np.concatenate([n, hm.slope(head["slope"], q), hm.slope(head["slope"], u)]), [], len(p)
    for a, b in rim:
        a, b = ids[int(a)], ids[int(b)]
        for t in ((a, b, m + a), (b, m + b, m + a)) + (((a, b, 2*m + a), (b, 2*m + b, 2*m + a)) if ear[a] and ear[b] else ()):
            turn = np.cross(v[t[1]] - v[t[0]], v[t[2]] - v[t[0]]) @ n[list(t)].sum(0)
            tri.append(t if turn > 0 else t[::-1])
    return v, np.array(tri), n


def _tried(f, many, seed=0):
    r = np.random.default_rng(seed)
    b = np.concatenate([np.eye(3), r.dirichlet([1, 1, 1], many - 3)])
    return np.repeat(np.arange(len(f)), many), np.tile(b, (len(f), 1))


def poking(iv, inner, ov, outer, on, room, head, reach=.014):
    """Where the inner mesh comes nearer than `room` to the outside of the outer one, or through it: (how far, the inner's triangles and places in them, the outer's
    triangles and places, the outer's way out there)."""
    (a, wa), (b, wb) = _tried(inner, 40), _tried(outer, 60, 1)
    p, q, n = [(x[f[t]]*w[..., None]).sum(1) for x, f, t, w in ((iv, inner, a, wa), (ov, outer, b, wb), (on, outer, b, wb))]
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    d, j = cKDTree(q).query(p, distance_upper_bound=reach)
    m = np.isfinite(d)
    j = j[m]
    off = p[m] - q[j]
    deep = (off*n[j]).sum(1)
    level = np.linalg.norm(off - deep[:, None]*n[j], axis=1) < .003            # (past the outer one's edge there's nothing to come through)
    k = level & (deep > -room) & ((n[j]*hm.slope(head["slope"], q[j])).sum(1) > .1)   # (nor does it matter on the side towards the neck)
    m, j = np.nonzero(m)[0][k], j[k]
    return deep[k] + room, a[m], wa[m], b[j], wb[j], n[j]


def _moved(v, f, t, w, by):
    """The points moved so that the places tried move by about `by`, the furthest asked for each."""
    out, most = np.zeros_like(v), np.zeros(len(v))
    size = np.linalg.norm(by, axis=1)
    for c in range(3):
        m = w[:, c] > .15
        o = np.nonzero(m)[0][np.argsort(size[m])]
        k = f[t[o], c]
        more = np.zeros(len(v))
        far = np.zeros_like(v)
        more[k], far[k] = size[o], by[o]                                       # (the last written is the furthest)
        n = more > most
        out[n], most[n] = far[n], more[n]
    return v + out


def sunk(v, f, ov, of, on, head, clear, room=.0016):
    """The cap drawn in wherever it comes through the skin over it, as far as the head lets it: the two are simplified apart, so one cuts a corner the other doesn't.
    clear: keeps it out of the head."""
    for _ in range(6):
        far, t, w, _, _, n = poking(v, f, ov, of, on, room, head)
        if not len(far):
            break
        v = clear(_moved(v, f, t, w, -n*np.minimum(far, .003)[:, None]))
    return v


def lifted(v, f, n, iv, inner, head, clear, room=.0009):
    """The skin moved out where what's under it still comes through."""
    for _ in range(10):
        far, _, _, t, w, way = poking(iv, inner, v, f, n, room, head)
        if not len(far):
            break
        v = clear(_moved(v, f, t, w, way*np.minimum(far, .003)[:, None]))
    return v


def over_ears(body, hairy, head, bare=()):
    """Hair that covers an ear, stood off it: Sims' ears stand out by as much as their faces like, and hair laid on the plain head's would let them through. An ear
    that shows has the odd patch taken off its outer side. bare: the sides (-1, 1) whose ear the photo shows. (the solid, where there's hair, whether any ear is covered)"""
    v, f, field = head["V"], head["F"], head["field"]
    t, w = _tried(f, 40)
    p, n = [(q[f[t]]*w[..., None]).sum(1) for q in (v, head["N"])]
    ear = (np.abs(p[:, 0]) > .0715) & (p[:, 2] < 1.768) & (p[:, 1] < .012) & (n[:, 0]*np.sign(p[:, 0]) > .55)   # (its outer side)
    front = p[(np.abs(p[:, 0]) > .058) & (p[:, 1] > -.014) & (p[:, 1] < .020) & (p[:, 2] > 1.698) & (p[:, 2] < 1.757)]   # (where it meets the cheek)
    front = front[np.isin(np.sign(front[:, 0]), list(bare))]
    p = p[ear] + n[ear]*.0035
    over = (hm.at(hairy, p) > .5) & (hm.at(body.astype(np.float32), p) > .3)
    keep, shows, grid = np.zeros(len(p), bool), np.zeros(len(p), bool), head["grid"]
    for s in (-1, 1):
        mine = p[:, 0]*s > 0
        if mine.any() and s not in bare and over[mine].mean() > .35:       # (hair behind an ear, or just touching it, leaves it showing)
            keep |= mine & over
        elif mine.any():
            shows |= mine & (p[:, 2] < p[mine][:, 2].max() - .012)
    clear = np.concatenate([p[shows], front])
    if len(clear):
        off = np.isfinite(cKDTree(clear).query(grid.reshape(-1, 3), distance_upper_bound=.006)[0]).reshape(field.shape)
        body, hairy = body & ~off, np.where(off, 0, hairy).astype(np.float32)
    p = p[keep]
    if not len(p):
        return body, hairy, False
    near = cKDTree(p).query(grid.reshape(-1, 3), distance_upper_bound=.03)[0].reshape(field.shape)
    add = (near < EAR) & (field > 0) & (hairy > .3)
    both = body | add | (field < 0)
    round_ = nd.binary_closing(both, iterations=7) & (near < .024) & (field > 0) & (hairy > .5)   # (so it's a swell in the hair, not the shape of an ear)
    return body | add | round_, hairy, True
