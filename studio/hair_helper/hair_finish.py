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
    "straight": dict(n=88, w=.026, long=.15, over=.018, thick=(.011, .022), pitch=6),
    "wavy": dict(n=88, w=.028, long=.14, over=.018, thick=(.014, .028)),
    "curly": dict(n=104, w=.026, long=.12, over=.02, thick=(.018, .035)),
    "tight": dict(n=124, w=.021, long=.12, over=.022, thick=(.018, .026)),
    "afro": dict(n=130, w=.036, long=.045, over=.0, thick=(.04, .09)),
    "braids": dict(n=100, w=.019, long=.17, over=.012, thick=(.012, .02)),
}
SHORT = dict(n=110, w=.021, long=.042, over=.004)
COILED = ("tight", "curly", "braids")
DARK = {"braids": .72, "tight": .66, "curly": .72, "afro": .9}      # (how much darker the skin under the strips is)
INSIDE = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, 0], [0, .5, .5], [.5, 0, .5], [1/3]*3, [.7, .15, .15], [.15, .7, .15], [.15, .15, .7]])


def clear(v, f, head, want=.0012):
    """Every triangle moved out until no point tried on it is in the head."""
    v = v.copy()
    for _ in range(14):
        p = np.einsum("bk,tkc->tbc", INSIDE, v[f])
        w = np.clip(want - hm.at(head["field"], p.reshape(-1, 3)).reshape(len(f), -1), 0, .012)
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


def mesh(solid, triangles, head, soft=1.1):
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
    v2, f2 = clear(v2.astype(np.float64), f2, head), f2.astype(np.int64)
    n = hm.normals(v2, f2)
    if (n*(v2 - v2.mean(0))).sum() < 0:
        f2, n = f2[:, ::-1], -n
    return v2, f2, n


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
    u = rim(f)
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
    head["scalp"] = (v, f, n*np.sign((n*(v - v.mean(0))).sum()))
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
        body, self.filled, self.dropped = hair_mend.curtain(fit["body"], head["field"], head["grid"], hm.STEP, hm.LOW, look["low"])
        # (what was filled in is hair too, and drawn as such; what was dropped isn't)
        new, gone = [nd.gaussian_filter(q.astype(np.float32), 1.2) for q in (body & ~fit["body"], fit["body"] & ~body)]
        fit = dict(fit, hairy=np.where(gone > .3, 0, np.maximum(fit["hairy"].astype(np.float32), np.clip(new*2, 0, 1))))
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
        return np.c_[self.seen[0] + np.clip((q[:, 0] - self.seen[0])*light, -12, 12), self.own[1:] + np.clip((q[:, 1:] - self.seen[1:])*keep, -5, 5)]

    def shape(self, body, fit):
        """The solid as it's to be covered: no bare scalp, the crown as high as the photo shows it."""
        head, photo, kind = self.head, self.photo, self.kind
        grid, field, gap, top = head["grid"], head["field"], head["gap"], head["top"]
        x, y, z = grid[..., 0], grid[..., 1], grid[..., 2]
        hairy = np.maximum(fit["hairy"].astype(np.float32), np.clip((top - .030 - z)/-.012, 0, 1)*np.clip((.052 - y)/.012, 0, 1))
        close = nd.binary_closing(np.pad(hairy > .5, 8), iterations=6)[8:-8, 8:-8, 8:-8] & (z > 1.745) & (y < .072)
        if fit["ears"]:
            v = head["V"]
            ear = v[(np.abs(v[:, 0]) > .0725) & (v[:, 2] < 1.765)]
            close &= cKDTree(ear).query(grid.reshape(-1, 3), distance_upper_bound=.05)[0].reshape(hm.SIZE) > .012
        hairy = np.maximum(hairy, nd.gaussian_filter(close.astype(np.float32), 1.2))
        body = body | (field < .0065) & (hairy > .5) & (z > 1.745) | (field < .0065) & (gap > .004) & (z > 1.70)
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
        if self.short:
            self.strands = (lambda *a: hs.ringlet(*a, 1.5, 1)) if kind == "curly" else (lambda *a: hs.straight(*a, wave*.6, 3.6, 64, .3, .12))
        else:
            self.strands = {
                "straight": lambda *a: hs.straight(*a, wave, 6), "wavy": lambda *a: hs.straight(*a, .26, 4.6),
                "curly": lambda *a: hs.ringlet(*a, 2.1, 1), "tight": lambda *a: hs.ringlet(*a, 1.5, 1),
                "afro": lambda *a: hs.frizz(*a, .2, 34), "braids": lambda *a: hs.braid(*a, 2)}[kind]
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
        area = area*(hm.at(self.out, mid) > -.02)
        p = mid[rng.choice(len(mid), 6000, p=area/area.sum())]
        got = [int(rng.integers(len(p)))]
        d = np.linalg.norm(p - p[got[0]], axis=1)
        while len(got) < k["n"]:                                               # (each as far from the others as it can be)
            j = int(np.argmax(d))
            got.append(j)
            d = np.minimum(d, np.linalg.norm(p - p[j], axis=1))
        q, n = p[got], len(got)
        seg = 5 if k["long"] > .08 else 3
        step, own, tip = k["long"]/(seg*2), rng.uniform(.8, 1.2, n), rng.uniform(.3, .85, n)
        flat = self.up or self.short
        rise, apart, lay = (.0015, .0007, None) if flat else (.003, .0012, None)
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
        back, fore = trace(q, -1, before, .001, -.003, 1), trace(q, 1, seg*2 - before, .001, rise, k["over"])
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
        v = np.stack([path - b*w_ + nn*w_*tw, path + b*w_ - nn*w_*tw], 2).reshape(-1, 3)
        ix = np.arange(n*m*2).reshape(n, m, 2)
        f = np.concatenate([np.stack(q, -1).reshape(-1, 3) for q in ((ix[:, :-1, 0], ix[:, 1:, 0], ix[:, :-1, 1]), (ix[:, :-1, 1], ix[:, 1:, 0], ix[:, 1:, 1]))])
        v = clear(v, f, self.head, .0016)
        size, pad = 1024, 2
        tall = min(float(np.median(size_m)/k["w"]), 6)
        across = min(range(6, 40), key=lambda c: abs(np.log((size//int(np.ceil(n/c)))/(size//c)/tall)))
        cw, ch = size//across, size//int(np.ceil(n/across))
        w, h = cw - 2*pad, ch - 2*pad
        tt, ss = (np.arange(h) + .5)/h, (np.arange(w) + .5)/w
        plain = self.kind in ("straight", "wavy")
        uv, drawn = np.zeros((len(v), 2)), []
        for j in range(n):
            s, a = self.strands(w, h, k["w"]*100, float(size_m[j])*100, rng)
            ragged = (np.sin(ss*37 + j) + np.sin(ss*61 + 2*j) + np.sin(ss*113 + 3*j))[None]*(.38 if plain else .2)
            thin = (.25 if plain else 0)*np.clip(1 - (1 - tt)[:, None]/.3, 0, 1)
            a = a*np.clip((tt + .02)/.10, 0, 1)[:, None]*np.clip((1 - tt)[:, None]/(.24 if plain else .14) + ragged - thin, 0, 1)
            p = np.stack([np.interp(tt*(m - 1), np.arange(m), path[j, :, c]) for c in range(3)], 1)
            x, y = (j % across)*cw + pad, (j//across)*ch + pad
            drawn.append((s, a, self.colour(p), x, y))
            u = np.stack([np.full(m, x + .5), np.full(m, x + w - .5)], 1)/size
            uv[ix[j].ravel()] = np.stack([u, np.repeat((y + .5 + np.linspace(0, 1, m)*(h - 1))[:, None], 2, 1)/size], -1).reshape(-1, 2)
        shade = np.mean([s[a > .3].std() for s, a, *_ in drawn if (a > .3).any()])
        amp = max(self.amp, 9.) if coiled else self.amp

        def paint(gain):
            tex = np.zeros((size, size, 4), np.float32)
            for s, a, col, x, y in drawn:
                own = np.clip(col[:, 0] + gain, 1, 98)[:, None]
                room = np.clip((own + 8)/26, .85 if coiled else .5, 1)
                root = 1 + self.lit*(np.interp(tt, [0, .3, 1], [.86, 1, 1.03])[:, None] - 1)
                light = np.clip(own*root + s/shade*amp*room*(1.25 if coiled else 1), 0, 99)
                c = np.clip((light + 6)/(col[:, 0][:, None] + 6), .4, 1.35)
                rgb = hm.unlab(np.dstack([light, col[:, 1][:, None]*c, col[:, 2][:, None]*c]).reshape(-1, 3)).reshape(h, w, 3)
                tex[y - pad:y + h + pad, x - pad:x + w + pad, :3] = cv2.copyMakeBorder(rgb.astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
                tex[y:y + h, x:x + w, 3] = a*255
            return tex.clip(0, 255).astype(np.uint8)
        layers = [f[np.tile(np.repeat(lay == j, m - 1), 2)] for j in range(3)]
        return dict(V=v, N=np.repeat(nn[:, :, None], 2, 2).reshape(-1, 3), UV=uv), layers, paint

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
        col, line = self.colour(p), np.zeros(len(p))
        plain = self.kind in ("straight", "wavy")
        grain = .0024 if self.kind in ("afro", "tight", "curly") else .0010
        for sign in (1, -1):                                                   # (noise smeared the way the hair runs)
            q = p.copy()
            for _ in range(22 if plain else {"afro": 2, "tight": 5}.get(self.kind, 14)):   # (an afro is fuzz, not streaks)
                line += nd.map_coordinates(self.noise, (q/grain).T % 72, order=1, mode="grid-wrap")
                q = q + sign*.0011*self.along(q, pn)
        line /= line.std() + 1e-9
        a, shown, own = np.ones(len(p)), np.zeros(len(p)), 0
        if soft:
            if self.bare is not None:
                a = np.clip((hm.at(hairy, p) - .5)/.22 + line*.28 + .12, 0, 1)
            if self.long:
                turn = ((np.arctan2(p[:, 0], p[:, 1]) + np.pi)/(2*np.pi)*96).astype(int) % 96
                low = np.full(96, 9.)
                np.minimum.at(low, turn, p[:, 2])
                low = nd.gaussian_filter1d(nd.minimum_filter1d(low, 3, mode="wrap"), 1, mode="wrap")
                a = a*np.clip((p[:, 2] - low[turn])/(.022 if self.kind != "afro" else .008)*2 - .9 + line*.45, 0, 1)
            if plain:                                                          # (the photo's own strands, where it shows them)
                c, px, py = self.pixel(p)
                shown = np.clip(((pn @ self.turn.T)[:, 1] - .35)/.3, 0, 1)*(self.near[py, px] - c[:, 2] < .014)*(self.sure[py, px] > 0)
                own = hm.picture_at(self.fine[..., None], c[:, 0], c[:, 1])[:, 0]
        empty = np.ones((size, size), bool)
        empty[y, x] = False
        fill = tuple(nd.distance_transform_edt(empty, return_distances=False, return_indices=True))
        amp = self.amp*(.75 if self.seen[0] < 50 else .5)

        def go(gain):
            r = np.clip(col[:, 0] + gain, 1, 98)
            light = np.clip(r*dark + line*amp*np.clip((r + 8)/26, .5, 1)*(1 - .7*shown) + own*shown, 0, 99)
            c = np.clip((light + 6)/(col[:, 0] + 6), .35, 1.5)
            im = np.zeros((size, size, 4), np.float32)
            im[y, x, :3] = hm.unlab(np.c_[light, col[:, 1:]*c[:, None]])
            im[y, x, 3] = a*255
            return im[fill].clip(0, 255).astype(np.uint8)
        return dict(V=v, N=n, F=f, UV=uv), go

    def make(self):
        """The hair's groups, from the inside out: [{name, V, N, UV, F, tex, solid}]."""
        head, hair = self.head, self.photo["hair"]
        grid, field, gap, z = head["grid"], head["field"], head["gap"], head["grid"][..., 2]
        a, b = hm.blurred(self.lab, self.sure, .8/self.px)
        self.fine = self.lab[..., 0] - (a/np.maximum(b, 1e-4)[..., None])[..., 0]
        self.amp = float(np.clip(float(np.std(self.fine[self.sure > 0]))*1.1, 5, 10))
        self.lit = float(np.clip((92 - self.seen[0])/55, .15, 1))
        strips, layers, paint = self.strips()
        # the skin and the cap
        hairy = nd.grey_closing(self.hairy, 7)
        hole = nd.binary_closing(self.body, iterations=3) & (hairy > .5) & (z > 1.78) & (field > 0)
        body, out = self.body | hole, np.where(hole, np.minimum(self.out, -.0021), self.out)
        sv, sf, sn = mesh((out < -.002) & body | (field < .004) & (self.hairy > .5) & body, 620, head)
        inner = (out < -.007) & (self.hairy > .75) | (field < .0032) & (nd.gaussian_filter(self.hairy, 1.5) > .80) & (z > 1.70) & body
        cv, cf, cn = mesh(inner & ~((grid[..., 1] > .03) & (gap < .024) & (z > 1.74)), 440, head)
        top = scalp(head)
        self.own_cap = (cv, cf)
        dark = 1 - (1 - DARK.get(self.kind, .9))*self.lit
        cap, cap_go = self.surface(np.concatenate([cv, top[0]]), np.concatenate([cf, top[1] + len(cv)]), np.concatenate([cn, top[2]]), 256, False, dark*(1 - .15*self.lit), hairy)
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
        return parts(gain)

    def nearest(self, parts):
        """How near the head any of it comes, in metres (less than 0: inside it)."""
        some = [self.own_cap] + [(p["V"], p["F"]) for p in parts[1:]]
        return min(float(hm.at(self.head["field"], np.einsum("bk,tkc->tbc", INSIDE, np.asarray(v, float)[f]).reshape(-1, 3)).min()) for v, f in some)
