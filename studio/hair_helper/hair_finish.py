"""The finish of made hair, as the game's own is built: a solid cap, a see-through skin over it with a soft hairline, and three layers of strips of
strands laid the way the hair runs. Everything drawn here is drawn, never copied from the photo: only its colours and the way its strands run are used."""
import cv2
import fast_simplification
import numpy as np
import xatlas
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

import hair_math as hm
import hair_mend
import hair_strands as hs

# strips: how many, how wide and long (m), how far one hangs past the skin's edge. thick: the crown's usual height and the most it can be (m)
KINDS = {
    "straight": dict(n=88, w=.026, long=.15, over=.011, thick=(.011, .022), pitch=6),
    "wavy": dict(n=88, w=.028, long=.14, over=.011, thick=(.014, .028)),
    "curly": dict(n=104, w=.026, long=.12, over=.012, thick=(.018, .035)),
    "tight": dict(n=124, w=.021, long=.12, over=.012, thick=(.018, .026)),
    "afro": dict(n=130, w=.036, long=.045, over=.0, thick=(.04, .09)),
    "braids": dict(n=100, w=.019, long=.17, over=.012, thick=(.012, .02)),
}
SHORT = dict(n=110, w=.021, long=.042, over=.004)
COILED = ("tight", "curly", "braids")
DARK = {"braids": .82, "tight": .80, "curly": .84, "afro": .9}      # (how much darker the skin under the strips is)
BEGIN = {"afro": .05, "braids": .45}      # (how much of a strip's length it takes to come in: one that began at once showed as a point laid on the hair)
ROOM = .0032    # how much further off the plain head hair that falls beside the face is held there (m): four in five of the game's face shapes stand out by less than this and `clear`'s own
INSIDE = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, 0], [0, .5, .5], [.5, 0, .5], [1/3]*3, [.7, .15, .15], [.15, .7, .15], [.15, .15, .7]])


def beside(p):
    """How much of the room by the face a place gets, 0 to 1: beside the brow, the cheekbone and the cheek, where Sims' faces differ most."""
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    return np.clip((x - .036)/.01, 0, 1)*np.clip((y - .010)/.015, 0, 1)*np.clip((z - 1.685)/.015, 0, 1)*np.clip((1.800 - z)/.015, 0, 1)


def clear(v, f, head, want=.0012, crown=0.):
    """Every triangle moved out until no point tried on it is in the head. crown: how much further out over the forehead, where the head's own mesh has its rim.
    head's room: how much further out beside the face."""
    v = v.copy()
    for _ in range(14):
        p = np.einsum("bk,tkc->tbc", INSIDE, v[f])
        w = np.clip(want + head.get("room", 0)*beside(p).reshape(len(f), -1) + crown*np.clip((p[..., 2] - 1.80)/.01, 0, 1) - hm.at(head["field"], p.reshape(-1, 3)).reshape(len(f), -1), 0, .012)
        if w.max() < 1e-5:
            break
        g = hm.slope(head["slope"], p.reshape(-1, 3)).reshape(p.shape)
        num, den = np.zeros_like(v), np.zeros(len(v))
        for k in range(3):
            share = INSIDE[None, :, k]*(w > 0)
            np.add.at(num, f[:, k], (g*w[..., None]*share[..., None]).sum(1))
            np.add.at(den, f[:, k], share.sum(1))
        v += 1.25*num/np.maximum(den, 1e-6)[:, None]
    return v


def mesh(solid, triangles, head, soft=1.1, crown=0.):
    """The outside of a solid, at the game's detail: (points, triangles, normals)."""
    field, slope = head["field"], head["slope"]
    while True:
        v, f, _, _ = marching_cubes(np.pad(nd.gaussian_filter(solid.astype(np.float32), soft), 1), .5)
        v = (v - .5)*hm.STEP + hm.LOW
        d = hm.at(field, v)
        f = f[(d[f] > -.0045).any(1)]
        e = np.r_[f[:, [0, 1]], f[:, [1, 2]]]
        part = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v), len(v))), directed=False)[1][f[:, 0]]
        big = np.bincount(part)
        f = f[big[part] > .12*big.max()]
        v = v + hm.slope(slope, v)*np.clip(.0015 - d, 0, .01)[:, None]
        used, back = np.unique(f, return_inverse=True)
        v, f = v[used], back.reshape(-1, 3)
        cut = float(np.clip(1 - triangles/len(f), 0, .995))
        v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_reduction=cut, agg=7)
        if len(f2) < triangles*1.15 or soft > 4:
            break
        soft *= 1.5
    v2, f2 = clear(v2.astype(np.float64), f2, head, crown=crown), f2.astype(np.int64)
    n = hm.normals(v2, f2)
    if (n*(v2 - v2.mean(0))).sum() < 0:
        f2, n = f2[:, ::-1], -n
    return v2, f2, n


def spread(v, down, across):
    """The places on a strip, (points down it, 3 across, xyz), under each dot of its picture: down and across from 0 to 1."""
    long = np.stack([[np.interp(down*(len(v) - 1), np.arange(len(v)), v[:, k, c]) for c in range(3)] for k in range(3)])   # (across, xyz, down)
    a = across[None, :, None]*2
    left, mid, right = [q.T[:, None] for q in long]
    return np.where(a < 1, left*(1 - a) + mid*a, mid*(2 - a) + right*(a - 1))


def scalp(head):
    """The head's own mesh is open on top, as the game's hair closes it: the missing scalp, sewn to its edge. (points, triangles, normals)"""
    if "scalp" in head:
        return head["scalp"]
    grid, field = head["grid"], head["field"]
    _, k = np.unique(np.round(head["V"], 5), axis=0, return_inverse=True)
    k = k.ravel()
    f = k[head["F"]]
    place = np.zeros((k.max() + 1, 3))
    place[k] = head["V"]

    def rim(f):
        e, c = np.unique(np.sort(np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], 1), axis=0, return_counts=True)
        return e[c == 1]
    u = every = rim(f)
    face = f
    u = u[place[u].mean(1)[:, 2] > 1.67]
    t = np.linspace(0, 1, 40)[:, None]
    loop = np.concatenate([place[a]*(1 - t) + place[b]*t for a, b in u])
    v, f, _ = mesh((field < .0032) & (head["gap"] > .0055) & (grid[..., 2] > 1.672), 190, head)
    edge = np.unique(rim(f))
    d, j = cKDTree(loop).query(v[edge])
    near = d < .015
    v[edge[near]] = loop[j[near]] + .0004*hm.slope(head["slope"], loop[j[near]])
    tri = head["V"][head["F"]]
    out = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
    out *= np.sign((out*head["N"][head["F"]].mean(1)).sum(1))[:, None]
    skin = np.einsum("bk,tkc->tbc", np.random.default_rng(0).dirichlet([1, 1, 1], 60), tri).reshape(-1, 3)
    tried = np.einsum("bk,tkc->tbc", INSIDE, v[f]).reshape(-1, 3)
    d, j = cKDTree(skin).query(tried)
    under = (d < .006) & (cKDTree(loop).query(skin[j])[0] > .004) & (((tried - skin[j])*out[j//60]).sum(1) < -.0008)
    f = f[~under.reshape(len(f), -1).any(1)]                                  # (none in the root of an ear)
    n = hm.normals(v, f)
    n *= np.sign((n*(v - v.mean(0))).sum())
    a, b, c = hair_mend.tucked(head, place, face, every)                       # (it cuts the edge's corners, and the inside of the head showed at the nape)
    head["scalp"] = (np.concatenate([v, a]), np.concatenate([f, b + len(v)]), np.concatenate([n, c]))
    return head["scalp"]


def colours(rgb, hair, px):
    """The photo's hair colours carried on past its edges, the photo in Lab, and which pixels are surely hair. px: centimetres a pixel."""
    lab = hm.lab(rgb).reshape(rgb.shape).astype(np.float32)
    sure = (hair > min(.8, np.quantile(hair[hair > .3], .4))).astype(np.uint8)
    sure = cv2.erode(sure, np.ones((3, 3)), iterations=max(1, int(.25/px))).astype(np.float32)
    if not sure.any():
        sure = (hair > .5).astype(np.float32)
    lo, hi = np.quantile(lab[sure > 0][:, 0], [.02, .97])
    sure *= (lab[..., 0] >= lo) & (lab[..., 0] <= hi)
    out, have = np.zeros_like(lab), np.zeros(hair.shape, np.float32)
    for s in (1.0, 2.0, 4.0, 9.0, 25.0):
        a, b = hm.blurred(lab, sure, s/px)
        k = (1 - have)*np.clip(b/.08, 0, 1)
        out += (a/np.maximum(b, 1e-4)[..., None])*k[..., None]
        have += k
    return out + np.median(lab[sure > 0], 0)*(1 - have)[..., None], lab, sure


def runs(light, sure, px):
    """Which way the photo's strands run at each pixel (an angle), and how clearly."""
    g = cv2.GaussianBlur(light, (0, 0), max(1, .05/px))
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    a, b, c = [cv2.GaussianBlur(q*sure, (0, 0), .6/px) for q in (gx*gx, gy*gy, gx*gy)]
    way = .5*np.arctan2(2*c, a - b) + np.pi/2
    clear_ = np.sqrt((a - b)**2 + 4*c*c)/(a + b + 1e-6)*(cv2.GaussianBlur(sure, (0, 0), .5/px) > .5)
    c2, s2 = [cv2.GaussianBlur(q(2*way)*clear_, (0, 0), .7/px) for q in (np.cos, np.sin)]
    return .5*np.arctan2(s2, c2), np.clip(np.hypot(c2, s2)*1.4, 0, 1)


class Finish:
    """One head of hair being finished. fit: hair_fit.fit's; look: {kind, up (tied up), share (how sure the reading is of each kind)}."""

    def __init__(self, fit, head, photo, look, seed=5):
        self.head, self.cam, self.photo = head, fit["cam"], photo
        self.kind, self.up = look["kind"], bool(look.get("up"))
        self.rng = np.random.default_rng(seed)
        self.px = 100/self.cam[3]
        self.turn = hm.turned(*self.cam[:3])
        self.smooth, self.lab, self.sure = colours(photo["rgb"], photo["hair"], self.px)
        self.way, self.clear = runs(self.lab[..., 0], self.sure, self.px)
        strong = photo["hair"] > .7
        self.seen = np.median(self.lab[strong], 0) if strong.any() else np.array([30, 3, 6.])
        self.own = hair_mend.plain_light(self.seen)
        r = np.random.default_rng(3)
        self.noise = nd.gaussian_filter(r.standard_normal((72, 72, 72)), .7, mode="wrap")
        self.noise /= self.noise.std()
        body, self.filled, self.dropped = hair_mend.curtain(fit["body"], head["field"], head["grid"], hm.STEP, hm.LOW, look["low"], {"afro": .24, "curly": .14, "tight": .14}.get(self.kind, .108))
        # (what was filled in is hair too, and drawn as such; what was dropped isn't)
        new, gone = [nd.gaussian_filter(q.astype(np.float32), 1.2) for q in (body & ~fit["body"], fit["body"] & ~body)]
        hairy = np.where(gone > .3, 0, np.maximum(fit["hairy"].astype(np.float32), np.clip(new*2, 0, 1)))
        if self.filled:                                                        # (hair that hangs is hair right up to where the rest was trimmed off it)
            hangs = nd.binary_dilation(body, iterations=3) & (head["grid"][..., 2] < 1.72) & (head["field"] > .004)
            hairy = np.maximum(hairy, nd.gaussian_filter(hangs.astype(np.float32), .8))
        fit = dict(fit, hairy=hairy)
        self.shape(body, fit)
        self.plan(look.get("share") or [1, 0, 0, 0, 0, 0])

    def pixel(self, p):
        h, w = self.photo["hair"].shape
        a = hm.project(p, self.cam)
        return a, a[:, 0].round().astype(int).clip(0, w - 1), a[:, 1].round().astype(int).clip(0, h - 1)

    def colour(self, p):
        """The hair's own colour at a place: the photo's, both sides mixed, with most of the photo's light and shade taken out."""
        q = sum(k*hm.picture_at(self.smooth, *hm.project(p*m, self.cam)[:, :2].T) for k, m in ((.7, np.array([1, 1, 1])), (.3, np.array([-1, 1, 1]))))
        keep = .35 if np.hypot(*self.seen[1:]) < 40 else .6
        light = .6 if self.seen[0] < 50 else .3
        # lit over the crown and darker towards the ends, as the game's artists paint it
        z = p[:, 2] - self.head["top"]
        paint = np.clip(self.seen[0]/55, .25, 1)*(5*np.exp(-((z + .05)/.032)**2) - 4*np.clip((-.14 - z)/.16, 0, 1))
        return np.c_[self.seen[0] + np.clip((q[:, 0] - self.seen[0])*light, -9, 9) + paint, self.own[1:] + np.clip((q[:, 1:] - self.seen[1:])*keep, -5, 5)]

    def shape(self, body, fit):
        """The solid as it's to be covered: no bare scalp, the crown as high as the photo shows it."""
        head, photo, kind = self.head, self.photo, self.kind
        grid, field, gap, top = head["grid"], head["field"], head["gap"], head["top"]
        x, y, z = grid[..., 0], grid[..., 1], grid[..., 2]
        hairy = np.maximum(fit["hairy"].astype(np.float32), np.clip((top - .030 - z)/-.012, 0, 1)*np.clip((.052 - y)/.012, 0, 1))
        if kind in ("afro", "tight") or fit["low"] > 1.665:                    # (a thin tongue down the cheek is where the edge was misread, not a lock)
            on = hairy > .5
            wide = nd.binary_dilation(nd.binary_opening(np.pad(on, 8, mode="edge"), nd.generate_binary_structure(3, 1), iterations=4), iterations=2)[8:-8, 8:-8, 8:-8]
            thin = on & ~wide & (y > (-.03 if kind in ("afro", "tight") else .035)) & (z < 1.72) & (field < .02)
            hairy = np.where(nd.gaussian_filter(thin.astype(np.float32), .8) > .3, np.minimum(hairy, .2), hairy)
        close = nd.binary_closing(np.pad(hairy > .5, 8), iterations=6)[8:-8, 8:-8, 8:-8] & (z > 1.745) & (y < .072)
        if fit["ears"]:
            v = head["V"]
            ear = v[(np.abs(v[:, 0]) > .0725) & (v[:, 2] < 1.765)]
            close &= cKDTree(ear).query(grid.reshape(-1, 3), distance_upper_bound=.05)[0].reshape(hm.SIZE) > .012
        hairy = np.maximum(hairy, nd.gaussian_filter(close.astype(np.float32), 1.2))
        body = body | (field < .0065) & (hairy > .5) & (z > 1.745) | (field < .0065) & (gap > .004) & (z > 1.70)
        self.ears = fit["ears"]
        body, hairy, self.eared = hair_mend.over_ears(body, hairy, head, self.ears)
        # the crown
        c = hm.project(np.array([[0, -.03, top]]), self.cam)[0]
        w = photo["hair"].shape[1]
        a, b = int(np.clip(c[0] - .03*self.cam[3], 0, w - 1)), int(np.clip(c[0] + .03*self.cam[3], 1, w))
        up_to = np.array([np.nonzero(q)[0].min() if q.any() else np.nan for q in (photo["hair"] > .5)[:, a:b].T])
        first = np.nonzero(photo["inside"].any(1))[0].min()
        usual, most = KINDS[kind]["thick"]
        if self.up:
            high = .008
        elif not np.isfinite(up_to).any() or np.nanmedian(up_to) < first + 6:     # (not shown, or cut off by the photo's edge)
            high = usual
        else:
            high = float(np.clip((c[1] - np.nanmedian(up_to))/self.cam[3], .007, most))
        body |= (field < high*np.clip((z - top + .07)/.05, 0, 1)) & (hairy > .5) & (z > top - .07)
        if kind == "afro" and not self.up:
            big = nd.binary_closing(np.pad(body | (field < 0), 14), iterations=9)[14:-14, 14:-14, 14:-14]
            body |= big & (hairy > .5) & ~((y > .055) & (np.abs(x) < .075) & (z < top - .03))
            body = hair_mend.ball(body, hairy, grid, top)
            body = nd.gaussian_filter(body.astype(np.float32), 2.2) > .5
            body |= (field < .0065) & (hairy > .5) & (z > 1.72)
        lb, n = nd.label(body)
        if n > 1:
            many = np.bincount(lb.ravel())
            many[0] = 0
            body = (many > .15*many.max())[lb]
        both = body | (field < 0)
        out = (nd.distance_transform_edt(~both) - nd.distance_transform_edt(both)).astype(np.float32)*hm.STEP
        self.out = nd.gaussian_filter(out, 1.6)                                # (metres outside the hair and head together)
        self.out_slope = np.gradient(self.out)
        side = body & (np.abs(x) > .06) & (y < .08)
        self.long = (float(np.quantile(z[side], .02)) if side.any() else fit["low"]) < 1.70
        self.fringe = float(np.median(fit["front"])) < 1.800
        self.body, self.hairy, self.high = body, hairy, high
        v = head["V"]
        bare = v[(hm.at(hairy, v) < .45) & (v[:, 1] > .02) & (v[:, 2] > 1.66)]
        self.bare = (bare, cKDTree(bare)) if len(bare) else None
        self.bun = None
        if self.up and float(z[body].max()) > top + .035:
            m = body & (z > top + .03)
            self.bun = np.array([q[m].mean() for q in (x, y, z)])
        sv, sf, _ = mesh(body, 2500, head)
        p = hm.project(np.concatenate([v, sv]), self.cam)
        self.near = hm.raster(p, np.concatenate([head["F"], sf + len(v)]), w, photo["hair"].shape[0])[0][0]

    def plan(self, share):
        """The strips for this kind of hair, and how one strip's picture is drawn."""
        kind = self.kind
        wave = .02 + .55*share[1] + .3*share[2]                                 # (how wavy: as sure as the reading is)
        self.short = kind in ("straight", "wavy", "curly") and not self.long
        k = dict(SHORT if self.short else KINDS[kind])
        locks = {                                                               # (how broad a lock is, how it swings and what of it is lit)
            "straight": dict(wave=wave*.5, pitch=6), "wavy": dict(wide=.30, wave=.26, pitch=4.2, own=.25, lit=.55),
            "curly": dict(wide=.36, wave=.42, pitch=2.7, own=.6, lit=.75, tip=.12), "tight": dict(wide=.27, wave=.24, pitch=1.5, own=.8, lit=.7, tip=.12)}
        if self.short:
            locks = dict(locks, straight=dict(wide=.24, wave=wave*.3, pitch=3.6), wavy=dict(wide=.26, wave=.12, pitch=3.0, own=.4, lit=.35), curly=dict(locks["curly"], wide=.30, wave=.30, pitch=1.9))
        q = dict(dict(wide=.27, wave=0, pitch=4, own=0, lit=0), **locks.get(kind, {}))
        if kind == "braids":
            q.update(wide=.55)
        # (the same locks, in metres, for the skin under the strips)
        self.lock = dict(q, wide=q["wide"]*.021, wave=q["wave"]*.01, pitch=q["pitch"]*.01, long=.035 if self.short or self.up else {"curly": .06, "tight": .05}.get(kind, .11))
        if kind in locks:
            self.strands = lambda *a: hs.locks(*a, **locks[kind])
        else:
            self.strands = {"afro": lambda *a: hs.frizz(*a, .2, 34), "braids": lambda *a: hs.braid(*a, 2)}[kind]
        if self.up:
            k.update(long=min(k["long"], .06), n=110, over=.003)
        self.k = k

    def along(self, q, n):
        """Which way the hair runs at each place on it: down from the crown (or to the bun), but as the photo's strands do where it shows them."""
        crown = np.array([0, -.035, self.head["top"]])
        r = (q - crown)*[1, 1, .3]
        r /= np.linalg.norm(r, axis=1, keepdims=True) + 1e-9
        t = np.exp(-np.maximum(crown[2] - q[:, 2], 0)/.05)[:, None]
        v = r*t + np.array([0, 0, -1.])*(1 - t)
        if self.up:
            v = (self.bun if self.bun is not None else np.array([0, -.13, 1.80])) - q
            v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
        elif self.bare is not None and not self.fringe:                        # (hair swept off the forehead leaves the hairline)
            d, j = self.bare[1].query(q)
            away = q - self.bare[0][j]
            away /= np.linalg.norm(away, axis=1, keepdims=True) + 1e-9
            k = (np.clip(1 - d/.05, 0, 1)*(q[:, 2] > 1.79))[:, None]
            v = v*(1 - k) + away*k
        a, x, y = self.pixel(q)
        see = (self.near[y, x] - a[:, 2] < .014)*self.clear[y, x]*(.5 if self.kind in ("afro", "tight", "curly") else 1)
        p = np.c_[np.cos(self.way[y, x]), np.zeros(len(q)), -np.sin(self.way[y, x])] @ self.turn
        p *= np.where((p*v).sum(1) < 0, -1, 1)[:, None]
        v = v*(1 - see[:, None]) + p*see[:, None]*1.5
        v -= n*(v*n).sum(1, keepdims=True)
        return v/(np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)

    def settle(self, q, c):
        for _ in range(3):
            q = q - hm.slope(self.out_slope, q)*np.clip(hm.at(self.out, q) - c, -.01, .01)[:, None]
        return q

    def lines(self):
        """The middle line of every strip, how long each is, and its layer (0 to 2)."""
        k, rng, hairy, field = self.k, self.rng, self.hairy, self.head["field"]
        skin, f, _ = mesh(self.body, 9000, self.head)
        area = np.linalg.norm(np.cross(skin[f[:, 1]] - skin[f[:, 0]], skin[f[:, 2]] - skin[f[:, 0]]), axis=1)
        mid = skin[f].mean(1)
        area = area*(hm.at(self.out, mid) > -.02)*~((hm.slope(self.out_slope, mid)[:, 2] < -.45) & (mid[:, 2] < 1.74))   # (none from under the hem)
        p = mid[rng.choice(len(mid), 6000, p=area/area.sum())]
        got = [int(rng.integers(len(p)))]
        d = np.linalg.norm(p - p[got[0]], axis=1)
        while len(got) < k["n"]:                                               # (each as far from the others as it can be)
            j = int(np.argmax(d))
            got.append(j)
            d = np.minimum(d, np.linalg.norm(p - p[j], axis=1))
        q, n = p[got], len(got)
        seg = 4 if k["long"] > .08 else 3
        step, own, tip = k["long"]/(seg*2), rng.uniform(.8, 1.2, n), rng.uniform(.3, .85, n)
        flat = self.up or self.short
        rise, apart = (.0018, .0006) if flat else (.0026, .0009)              # (close to the skin: any higher and they show as loose from the side)
        lay = rng.permutation(n) % 3

        def trace(q, sign, steps, a, b, over):
            out, live, last, past = [], np.ones(n), None, np.zeros(n)
            for s in range(steps):
                nn = hm.slope(self.out_slope, q)
                v = self.along(q, nn)*sign
                end = (nn[:, 2] < -.55) & (sign > 0) & (q[:, 2] < 1.76)        # (at the hair's lower edge it hangs free)
                if last is not None:
                    v = np.where(end[:, None], last, v)
                v = np.where(end[:, None], v*.6 + np.array([0, 0, -.6]), v)
                v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
                last = v
                go = step*own*live
                go = np.where(end, np.minimum(go, np.maximum(over*tip - past, 0)), go)
                past += np.where(end, go, 0)
                on = q + v*go[:, None]
                on = np.where(end[:, None], on, self.settle(on, a + (b - a)*(s + 1)/steps))
                least = .42 if sign < 0 or not self.fringe else .30
                live = live*np.where((hm.at(hairy, on) < least) & (hm.at(field, on) < .02), 0., 1)
                q = np.where(live[:, None] > 0, on, q)
                out.append(q.copy())
            return out
        q = self.settle(q, lay*apart)
        before = int(round(seg*2*.45))
        back, fore = trace(q, -1, before, .0014, -.0025, 1), trace(q, 1, seg*2 - before, .0014, rise, k["over"])
        path = np.stack(back[::-1] + [q] + fore, 1)
        path = path + (lay[:, None, None]*apart)*self.outward(path)
        path = hair_mend.even(nd.gaussian_filter1d(path, 1.0, axis=1, mode="nearest"), path.shape[1]//2 + 1)
        size = np.linalg.norm(np.diff(path, axis=1), axis=2).sum(1)
        keep = size > .35*k["long"]
        path, size, lay = path[keep], size[keep], lay[keep]
        # one that would lie over bare skin or stand off the hair is left out
        t = np.gradient(path, axis=1)
        t /= np.linalg.norm(t, axis=2, keepdims=True) + 1e-9
        b = np.cross(t, self.outward(path))
        b /= np.linalg.norm(b, axis=2, keepdims=True) + 1e-9
        c = np.stack([path - b*k["w"]*.42, path, path + b*k["w"]*.42], 2).reshape(-1, 3)
        over = (hm.at(hairy, c) < .45) & (hm.at(field, c) < .022) & (hm.at(self.head["gap"], c) < .02) & (c[:, 1] > -.01) & (c[:, 2] < (1.79 if self.fringe else 1.9))
        off = hm.at(self.out, path[:, :max(2, int(path.shape[1]*.6))].reshape(-1, 3)).reshape(len(path), -1).max(1) > .012
        keep = (over.reshape(len(path), -1).mean(1) < .16) & ~off
        return path[keep], size[keep], lay[keep]

    def outward(self, path):
        return hm.slope(self.out_slope, path.reshape(-1, 3)).reshape(path.shape)

    def strips(self):
        """The strips' mesh, one layer a group, and paint(gain): the one picture they share."""
        k, rng, coiled = self.k, self.rng, self.kind in COILED
        path, size_m, lay = self.lines()
        n, m = path.shape[:2]
        if not n:
            raise RuntimeError("no_strips")
        t = np.gradient(path, axis=1)
        t /= np.linalg.norm(t, axis=2, keepdims=True) + 1e-9
        nn = self.outward(path)
        b = np.cross(t, nn)
        b /= np.linalg.norm(b, axis=2, keepdims=True) + 1e-9
        w_ = k["w"]*rng.uniform(.85, 1.15, n)[:, None, None]*np.interp(np.linspace(0, 1, m), [0, .25, .8, 1], [.8, 1, 1, .85])[None, :, None]/2
        tw = rng.normal(0, .12, n)[:, None, None]
        v = np.stack([path - b*w_ + nn*w_*tw, path, path + b*w_ - nn*w_*tw], 2).reshape(-1, 3)
        ix = np.arange(n*m*3).reshape(n, m, 3)
        f = np.concatenate([np.stack(q, -1).reshape(-1, 3) for c in (0, 1) for q in (
            (ix[:, :-1, c], ix[:, :-1, c + 1], ix[:, 1:, c]), (ix[:, :-1, c + 1], ix[:, 1:, c + 1], ix[:, 1:, c]))])   # (seen from outside: the game shows no other side)
        at = np.repeat(hm.at(self.out, path.reshape(-1, 3)), 3)                # (bent round the hair, its sides tucked into it so none stands off, but where it hangs free)
        lies = np.clip(1 - (at - .005)/.004, 0, 1)[:, None]
        v = v*(1 - lies) + lies*self.settle(v, np.where(np.arange(len(v)) % 3 == 1, np.minimum(at, .005), -.003))
        v = clear(v, f, self.head, .0016)
        size, pad = 1024, 2
        tall = min(float(np.median(size_m)/k["w"]), 6)
        across = min(range(6, 40), key=lambda c: abs(np.log((size//int(np.ceil(n/c)))/(size//c)/tall)))
        cw, ch = size//across, size//int(np.ceil(n/across))
        w, h = cw - 2*pad, ch - 2*pad
        tt, ss = (np.arange(h) + .5)/h, (np.arange(w) + .5)/w
        plain, begin, afro = self.kind in ("straight", "wavy"), BEGIN.get(self.kind, .30), self.kind == "afro"
        uv, drawn = np.zeros((len(v), 2)), []
        for j in range(n):
            s, a = self.strands(w, h, k["w"]*100, float(size_m[j])*100, rng)
            ragged = (np.sin(ss*37 + j) + np.sin(ss*61 + 2*j) + np.sin(ss*113 + 3*j))[None]*(.10 if plain else .08)
            thin = 0*np.clip(1 - (1 - tt)[:, None]/.3, 0, 1)
            top = .07*(1 + np.sin(ss*43 + 5*j)*np.sin(ss*17 + 2*j))[None]              # (its locks start at different heights: a straight edge would show)
            a = a*np.clip((tt[:, None] - top)/begin, 0, 1)*np.clip((1 - tt)[:, None]/(.06) + ragged - thin, 0, 1)
            p = np.stack([np.interp(tt*(m - 1), np.arange(m), path[j, :, c]) for c in range(3)], 1)
            if self.kind == "braids":                                          # (on the head itself the skin's own plaits are enough: bits of a loose one glinted there)
                a = a*np.clip((self.head["top"] - .045 - p[:, 2:])/.03, 0, 1)
            x, y = (j % across)*cw + pad, (j//across)*ch + pad
            if afro:                                                           # (the same coils as the skin's: coils of its own stood out on it as patches)
                s = self.fuzz(spread(v[ix[j]], tt, ss).reshape(-1, 3)).reshape(h, w)
            else:
                s = s - (s*a).sum()/max(a.sum(), 1)
            drawn.append((s, a, self.colour(p), x, y))
            u = np.stack([np.full(m, x + .5), np.full(m, x + w/2), np.full(m, x + w - .5)], 1)/size
            uv[ix[j].ravel()] = np.stack([u, np.repeat((y + .5 + np.linspace(0, 1, m)*(h - 1))[:, None], 3, 1)/size], -1).reshape(-1, 2)
        shade = np.mean([s[a > .3].std() for s, a, *_ in drawn if (a > .3).any()])
        amp = max(self.amp, 9.) if coiled else self.amp

        def paint(gain):
            tex = np.zeros((size, size, 4), np.float32)
            for s, a, col, x, y in drawn:
                own = np.clip(col[:, 0] + gain, 1, 98)[:, None]
                room = np.clip((own + 8)/26, .85 if coiled else .5, 1)
                if afro:
                    light = np.clip(own*self.dark() + s*self.amp*self.much()*np.clip((own + 8)/26, .5, 1), 0, 99)
                else:
                    root = 1 + self.lit*(np.interp(tt, [0, .3, 1], [.86, 1, 1.03])[:, None] - 1)
                    light = np.clip(own*root + s/shade*amp*room*(1.25 if coiled else 1), 0, 99)
                c = np.clip((light + 6)/(col[:, 0][:, None] + 6), .4, 1.35)
                warm = np.clip((own - light)*.10, 0, 3)                         # (the game's shadows are warm)
                rgb = hm.unlab(np.dstack([light, col[:, 1][:, None]*c + warm, col[:, 2][:, None]*c]).reshape(-1, 3)).reshape(h, w, 3)
                tex[y - pad:y + h + pad, x - pad:x + w + pad, :3] = cv2.copyMakeBorder(rgb.astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
                tex[y:y + h, x:x + w, 3] = np.clip((a - .2)/.7, 0, 1)*255
            return tex.clip(0, 255).astype(np.uint8)
        layers = [f[np.tile(np.repeat(lay == j, m - 1), 4)] for j in range(3)]
        return dict(V=v, N=np.repeat(nn[:, :, None], 3, 2).reshape(-1, 3), UV=uv), layers, paint

    def dark(self):
        """How light the skin under the strips is, against the hair's own."""
        return 1 - (1 - DARK.get(self.kind, .94))*self.lit

    def much(self):
        """How strongly the skin's light and dark are painted."""
        return .9 if self.seen[0] < 50 else .8

    def fuzz(self, p):
        """An afro's close coils: small soft spots, light and dark."""
        line = sum(k*nd.map_coordinates(self.noise, (p/g).T % 72, order=1, mode="grid-wrap") for k, g in ((.9, .0013), (1, .0024), (.6, .0048)))
        return line/(line.std() + 1e-9)

    def painted(self, p, v, f):
        """How light each place of the skin is: locks painted one over another the way the hair runs, each light down its middle, as the game's are. And how
        far over the hem (m) its lock ends there: each has a length of its own, and a point."""
        rng, k = np.random.default_rng(11), self.lock
        area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)/2
        n = int(np.clip(area.sum()/(k["wide"]*k["long"])*2.6, 300, 5200))
        t = rng.choice(len(f), n, p=area/area.sum())
        q = np.einsum("nk,nkc->nc", rng.dirichlet([1, 1, 1], n), v[f[t]])
        flat, p = p, self.settle(p, -.002)                                     # (the skin's flat triangles stand a little off the hair's own outside)
        line, ends, bare = np.full(len(p), -1.2), np.full(len(p), .03), np.arange(len(p))
        for back in (.12, .04, 0, 0):
            line[bare], ends[bare], done = self.laid(self.settle(q, -.002), p[bare], rng)
            bare = bare[~done]
            if len(bare) < .02*len(p):
                break
            q = p[rng.choice(bare, max(20, int(n*1.5*len(bare)/len(p))))]      # (more where the first ones left it bare, begun a little higher up)
            q = q - self.along(q, hm.slope(self.out_slope, q))*k["long"]*back   # (not far, or it would begin over the parting and run off the other way)
        line[bare] = self.patched(flat, line, bare)
        return (line - line.mean())/(line.std() + 1e-9), ends

    def patched(self, p, line, bare, near=.002):
        """How light the places no lock reached are: as the hair a little further up or down its own way is. Left plain, a whole triangle showed as a patch,
        or as a notch in the hairline."""
        done = np.ones(len(p), bool)
        done[bare] = False
        out = line[bare]
        if not len(bare) or not done.any():
            return out
        tree, light, left = cKDTree(p[done]), line[done], np.arange(len(bare))
        way = self.along(p[bare], hm.slope(self.out_slope, p[bare]))
        for by in (k*side for k in np.arange(.004, .061, .004) for side in (-1, 1)):
            far, j = tree.query(p[bare[left]] + way[left]*by, distance_upper_bound=near)
            got = np.isfinite(far)
            out[left[got]] = light[j[got]]
            left = left[~got]
            if not len(left):
                return out
        out[left] = light[tree.query(p[bare[left]])[1]]
        return out

    def laid(self, q, p, rng, steps=26):
        """Locks from the places q, as they show at the places p: (how light, how far over the hem each ends, whether there's one there)."""
        k, n, path = self.lock, len(q), []
        step = k["long"]*rng.uniform(.7, 1.3, n)/steps
        for _ in range(steps):
            nn = hm.slope(self.out_slope, q)
            d = self.along(q, nn)
            path.append(np.stack([q, np.cross(d, nn)], 1))
            q = self.settle(q + d*step[:, None], -.002)
        path = np.stack(path, 1)                                               # (lock, step, place or the way across)
        tree = cKDTree(path[:, :, 0].reshape(-1, 3))
        high, half, start, tone = rng.permutation(n), k["wide"]/2*rng.uniform(.7, 1.4, n), rng.uniform(0, 6.28, n), rng.normal(0, .30, n)
        short = .020*rng.random(n)**1.5
        start = start*k["own"] + (1 - k["own"])*6.28*(path[:, 0, 0, 2]/k["pitch"])
        best, line, ends, reach = np.full(len(p), -1), np.full(len(p), -1.2), np.full(len(p), .03), k["wide"]*.8 + k["wave"]
        for part in np.array_split(np.arange(len(p)), max(1, len(p)//60000)):
            far, j = tree.query(p[part], k=32, distance_upper_bound=reach)
            ok = np.isfinite(far)
            j = np.where(ok, j, 0)
            who, at = j//steps, j % steps
            o = p[part][:, None] - path[who, at, 0]
            across = path[who, at, 1]
            side = (o*across).sum(2)
            way = np.cross(hm.slope(self.out_slope, p[part])[:, None], across)
            ahead = (o*way).sum(2)
            u = np.clip((at + ahead/step[who])/(steps - 1), 0, 1)
            a = 2*np.pi*u*(steps - 1)*step[who]/k["pitch"] + start[who]
            taper = np.clip(u*4, .2, 1)**.7*np.clip((1 - u)*3.2, 0, 1)**.75
            d = (side - k["wave"]*np.sin(a))/(half[who]*taper + 1e-6)
            ok &= (np.abs(d) < 1) & (np.abs(ahead) < step[who]*1.6)
            top = np.where(ok, high[who], -1)
            c = top.argmax(1)
            r = np.arange(len(part))
            d, a, w1, best[part] = d[r, c], a[r, c], who[r, c], top.max(1)
            s = tone[w1] + .85*(1 - np.abs(d + .15)**2.2*1.7) + .25*np.sin(d*3 + start[w1]*7) + k["lit"]*np.cos(a - .5)
            if self.kind == "braids":
                s = tone[w1]*.4 + 1.3*np.cos(2*np.pi*u[r, c]*(steps - 1)*step[w1]/.0075 + np.abs(d)*3) - 1.6*d**4
            line[part] = np.where(best[part] >= 0, s, -1.2)
            ends[part] = np.where(best[part] >= 0, short[w1] + .022*np.abs(d)**1.5, .03)
        return line, ends, best >= 0

    def surface(self, v, f, n, size, soft, dark, hairy):
        """A mesh wrapped in a picture of its own: (mesh, go(gain) for the picture). soft: its edges fade out."""
        rows, ix, uv = xatlas.parametrize(v.astype(np.float32), f.astype(np.uint32))
        v, n, f = v[rows], n[rows], ix.astype(np.int64)
        _, which, where = hm.raster(np.c_[uv*size, np.zeros(len(uv))], f, size, size)
        y, x = np.nonzero(which[0] >= 0)
        t, b = f[which[0][y, x]], where[0][y, x]
        w = np.c_[1 - b.sum(1), b][..., None]
        p, pn = (v[t]*w).sum(1), (n[t]*w).sum(1)
        pn /= np.linalg.norm(pn, axis=1, keepdims=True) + 1e-9
        col, plain = self.colour(p), self.kind in ("straight", "wavy")
        line, ends = (self.fuzz(p), 0) if self.kind == "afro" else self.painted(p, v, f)
        if self.kind != "afro":                                                # (a lock's edge as sharp as one dot of the picture shows as a row of teeth)
            im = np.zeros((2, size, size), np.float32)
            im[0, y, x], im[1, y, x] = line, 1
            im = [cv2.GaussianBlur(q, (0, 0), .8) for q in im]
            line = im[0][y, x]/im[1][y, x]
        a, shown, own = np.ones(len(p)), np.zeros(len(p)), 0
        if soft:
            if self.bare is not None:
                a = np.clip((hm.at(hairy, p) - .5)/.13 + np.maximum(line, -.6)*.45 + .3, 0, 1)
            if self.long:
                turn = ((np.arctan2(p[:, 0], p[:, 1]) + np.pi)/(2*np.pi)*96).astype(int) % 96
                low = np.full(96, 9.)
                np.minimum.at(low, turn, p[:, 2])
                low = nd.gaussian_filter1d(nd.minimum_filter1d(low, 3, mode="wrap"), 1, mode="wrap")
                up = np.where(low[turn] > 1.70, 1, p[:, 2] - low[turn])        # (over the face its lower edge is the hairline, not a hem)
                a = a*np.clip(up/.008*2 - .9 + line*.3 if self.kind == "afro" else (up - .004 - ends)/.0025 + .5, 0, 1)
                if self.kind not in ("afro", "tight"):                         # (those are as thick below as above)
                    a = np.where((pn[:, 2] < -.6) & (up < .035), 0, a)        # (the solid's underside, which would show as a line under the points)
            if plain:                                                          # (the photo's own strands, where it shows them)
                c, px, py = self.pixel(p)
                shown = np.clip(((pn @ self.turn.T)[:, 1] - .35)/.3, 0, 1)*(self.near[py, px] - c[:, 2] < .014)*(self.sure[py, px] > 0)
                own = .5*hm.picture_at(self.broad[..., None], c[:, 0], c[:, 1])[:, 0]
        empty = np.ones((size, size), bool)
        empty[y, x] = False
        fill = tuple(nd.distance_transform_edt(empty, return_distances=False, return_indices=True))
        amp = self.amp*self.much()

        def go(gain):
            r = np.clip(col[:, 0] + gain, 1, 98)
            light = np.clip(r*dark + line*amp*np.clip((r + 8)/26, .5, 1)*(1 - .35*shown) + own*shown, 0, 99)
            c = np.clip((light + 6)/(col[:, 0] + 6), .35, 1.5)
            im = np.zeros((size, size, 4), np.float32)
            im[y, x, :3] = hm.unlab(np.c_[light, col[:, 1]*c + np.clip((r - light)*.10, 0, 3), col[:, 2]*c])
            im[y, x, 3] = a*255
            return im[fill].clip(0, 255).astype(np.uint8)
        return dict(V=v, N=n, F=f, UV=uv), go

    def make(self):
        """The hair's groups, from the inside out: [{name, V, N, UV, F, tex, solid}]."""
        self.head = head = dict(self.head, room=0. if self.up or self.short and not self.eared else ROOM)    # (cut above the ears or tied up, it lies flat at the temples, as the game's does)
        hair = self.photo["hair"]
        grid, field, gap, z = head["grid"], head["field"], head["gap"], head["grid"][..., 2]
        a, b = hm.blurred(self.lab, self.sure, .8/self.px)
        self.fine = self.lab[..., 0] - (a/np.maximum(b, 1e-4)[..., None])[..., 0]
        self.broad = cv2.GaussianBlur(self.fine, (0, 0), .10/self.px)          # (locks, not single hairs: the game's are painted)
        self.amp = float(np.clip(float(np.std(self.fine[self.sure > 0]))*1.1, 5, 10))
        self.lit = float(np.clip((92 - self.seen[0])/55, .15, 1))
        strips, layers, paint = self.strips()
        # the skin and the cap
        hairy = nd.grey_closing(self.hairy, 7)
        hole = nd.binary_closing(self.body, iterations=3) & (hairy > .5) & (z > 1.78) & (field > 0)
        body, out = self.body | hole, np.where(hole, np.minimum(self.out, -.0021), self.out)
        sv, sf, sn = mesh((out < -.0015) & body | (field < .0055) & (self.hairy > .5) & body, 1100, head, crown=.0026)
        over = np.zeros_like(body)                                             # (none near the hem: its ends are the skin's points and the strips')
        over[..., 10:] = body[..., :-10]
        inner = (out < -.008) & (self.hairy > .75) & (over | (z > 1.70)) | (field < .0018) & (nd.gaussian_filter(self.hairy, 1.5) > .80) & (z > 1.70) & body
        cv, cf, cn = mesh(inner & ~((grid[..., 1] > .03) & (gap < .024) & (z > 1.74)), 440, head)
        top = scalp(head)
        cv = hair_mend.sunk(cv, cf, sv, sf, sn, head, lambda v: clear(v, cf, head))
        sv = hair_mend.lifted(sv, sf, sn, np.concatenate([cv, top[0]]), np.concatenate([cf, top[1] + len(cv)]), head, lambda v: clear(v, sf, head, crown=.0026))
        self.own_cap = (cv, cf)
        dark = self.dark()
        cap, cap_go = self.surface(np.concatenate([cv, top[0]]), np.concatenate([cf, top[1] + len(cv)]), np.concatenate([cn, top[2]]), 512, False, dark*(1 - .15*self.lit), hairy)
        skin, skin_go = self.surface(sv, sf, sn, 1024 if self.long else 512, True, dark, hairy)

        def parts(gain):
            tex = paint(gain)
            return [dict(cap, name="hair", tex=cap_go(gain), solid=True), dict(skin, name="hairalpha3", tex=skin_go(gain), solid=False)] + [
                dict(strips, name="hairalpha%d" % (5 + 2*k), F=f, tex=tex, solid=False) for k, f in enumerate(layers) if len(f)]
        # its colour, as drawn, brought to the photo's
        gain, face = 0., dict(V=head["V"], N=head["N"], F=head["F"], UV=np.zeros((len(head["V"]), 2)), head=True)
        small = hair.shape[1]//4
        there = cv2.resize((hair > .7).astype(np.uint8), None, fx=.25, fy=.25, interpolation=cv2.INTER_NEAREST) > 0
        for _ in range(2):
            im, cov = hm.draw([face] + parts(gain), np.r_[self.cam[:3], self.cam[3:]/4], small, layers=6, ss=1)
            h = min(small, there.shape[0])
            m = (cov[:h] > .85) & there[:h, :small]
            if m.sum() > 50:
                gain += float(np.clip(self.seen[0] - np.median(hm.lab(im[:h][m]), 0)[0], -14, 14))*.9
        self.gain = gain
        return hair_mend.lined(hair_mend.swept(hair_mend.joined(hair_mend.off_ears(parts(gain), head, self.ears)), head, short=self.short), head)

    def nearest(self, parts):
        """How near the head any of it comes, in metres (less than 0: inside it)."""
        some = [self.own_cap] + [(p["V"], p["F"]) for p in parts[1:]]
        return min(float(hm.at(self.head["field"], np.einsum("bk,tkc->tbc", INSIDE, np.asarray(v, float)[f]).reshape(-1, 3)).min()) for v, f in some)
