"""What the hair maker's steps share: the camera over the photo, a small drawing routine, colours, and the grid round a Sim's head.

Places are the game's: metres, x to the side, y towards the face, z up."""
import cv2
import numpy as np
from scipy import ndimage as nd
from scipy.optimize import least_squares

STEP = .003                                   # the grid round the head: 3 mm cubes
LOW = np.array([-.24, -.24, 1.38])
SIZE = np.array([160, 160, 235])             # (up to 2.08 m: a bun or a big afro stands 20 cm over the head)
MIDDLE = np.array([0, .03, 1.735])            # what the camera turns about
SKIN = np.array([222, 178, 150.])


def grid():
    """The middle of every cube."""
    return np.stack(np.meshgrid(*[LOW[k] + STEP*(np.arange(SIZE[k]) + .5) for k in range(3)], indexing="ij"), -1).astype(np.float32)


def at(field, points):
    """A field's value at any point, between the cubes."""
    return nd.map_coordinates(field, ((points - LOW)/STEP - .5).T, order=1, mode="nearest")


def slope(fields, points):
    """Which way a field rises, one long. fields: its np.gradient."""
    g = np.stack([at(q, points) for q in fields], 1)
    return g/(np.linalg.norm(g, axis=1, keepdims=True) + 1e-9)


def normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    o = np.zeros_like(v)
    for k in range(3):
        for c in range(3):
            o[:, c] += np.bincount(f[:, k], n[:, c], len(v))
    return o/(np.linalg.norm(o, axis=1, keepdims=True) + 1e-12)


def turned(yaw, pitch=0., roll=0.):
    a, b = np.cos(yaw), np.sin(yaw)
    y = np.array([[a, -b, 0], [b, a, 0], [0, 0, 1]])
    a, b = np.cos(pitch), np.sin(pitch)
    p = np.array([[1, 0, 0], [0, a, -b], [0, b, a]])
    a, b = np.cos(roll), np.sin(roll)
    return np.array([[a, 0, -b], [0, 1, 0], [b, 0, a]]) @ p @ y


def project(v, cam):
    """x and y in the picture's pixels, and how near (larger is nearer). cam: yaw, pitch, roll, pixels a metre, x, y."""
    q = (v - MIDDLE) @ turned(*cam[:3]).T
    return np.c_[cam[3]*q[:, 0] + cam[4], -cam[3]*q[:, 2] + cam[5], q[:, 1]]


def camera(points, marks):
    """The camera that puts the head's five points (eyes, nose, mouth corners) on the photo's."""
    s0 = np.linalg.norm(marks[1] - marks[0])/np.linalg.norm(points[1] - points[0])
    c = marks.mean(0)
    best = None

    def off(p):
        return np.r_[((project(points, p)[:, :2] - marks)/s0*100).ravel(), .25*p[0], 3*p[1], .3*p[2], 2*np.log(max(p[3], 1)/s0)]
    for y0 in (-.4, 0, .4):
        r = least_squares(off, [y0, 0, 0, s0, c[0], c[1]], x_scale=[1, 1, 1, s0, s0*.1, s0*.1])
        if best is None or r.cost < best.cost:
            best = r
    return best.x


def raster(p, f, w, h, layers=1):
    """For each of the nearest layers: how near, which triangle, and where in it. p: x, y and nearness."""
    near = np.full((layers, h, w), -1e9, np.float32)
    which = np.full((layers, h, w), -1, np.int32)
    where = np.zeros((layers, h, w, 2), np.float32)
    for t, (a, b, c) in enumerate(p[f]):
        x0, x1 = max(0, int(np.floor(min(a[0], b[0], c[0])))), min(w - 1, int(np.ceil(max(a[0], b[0], c[0]))))
        y0, y1 = max(0, int(np.floor(min(a[1], b[1], c[1])))), min(h - 1, int(np.ceil(max(a[1], b[1], c[1]))))
        d = (b[0] - a[0])*(c[1] - a[1]) - (c[0] - a[0])*(b[1] - a[1])
        if x1 < x0 or y1 < y0 or abs(d) < 1e-9:
            continue
        x, y = np.arange(x0, x1 + 1)[None] + .5, np.arange(y0, y1 + 1)[:, None] + .5
        u = ((x - a[0])*(c[1] - a[1]) - (c[0] - a[0])*(y - a[1]))/d
        v = ((b[0] - a[0])*(y - a[1]) - (x - a[0])*(b[1] - a[1]))/d
        ok = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001)
        if not ok.any():
            continue
        z = np.where(ok, a[2] + u*(b[2] - a[2]) + v*(c[2] - a[2]), -1e9).astype(np.float32)
        s = np.s_[y0:y1 + 1, x0:x1 + 1]
        if layers == 1:
            m = z > near[0][s]
            near[0][s][m], which[0][s][m] = z[m], t
            where[0][s][m] = np.stack([u, v], 2)[m]
            continue
        ti, uv = np.where(ok, t, -1).astype(np.int32), np.stack([u, v], 2).astype(np.float32)
        for k in range(layers):
            m = z > near[k][s]
            if not m.any():
                continue
            for kept, new in ((near[k][s], z), (which[k][s], ti), (where[k][s], uv)):
                old = kept[m].copy()
                kept[m] = new[m]
                new[m] = old
    return near, which, where


def facing(p, f):
    """Which triangles are seen from their own outside. The game draws no others: hair seen from the inside isn't there. p: x, y and nearness."""
    a, b, c = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
    return (b[:, 0] - a[:, 0])*(c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0])*(b[:, 1] - a[:, 1]) > 0


def outline(p, f, w, h):
    """Every triangle's pixels, one behind another and in no order: (pixel, triangle, where in it, how near). All that an outline needs, and many times as fast
    as raster's layers. p: x, y and nearness."""
    a, b, c = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
    low, high = np.floor(np.minimum(np.minimum(a, b), c)[:, :2]).astype(int).clip(0), np.ceil(np.maximum(np.maximum(a, b), c)[:, :2]).astype(int)
    high = np.minimum(high, [w - 1, h - 1])
    d = (b[:, 0] - a[:, 0])*(c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0])*(b[:, 1] - a[:, 1])
    wide, tall = (high - low + 1).T
    t = np.nonzero((wide > 0) & (tall > 0) & (np.abs(d) > 1e-9))[0]
    many = wide[t]*tall[t]
    t, n = np.repeat(t, many), np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many)
    x, y = low[t, 0] + n % wide[t], low[t, 1] + n//wide[t]
    u = ((x + .5 - a[t, 0])*(c[t, 1] - a[t, 1]) - (c[t, 0] - a[t, 0])*(y + .5 - a[t, 1]))/d[t]
    v = ((b[t, 0] - a[t, 0])*(y + .5 - a[t, 1]) - (x + .5 - a[t, 0])*(b[t, 1] - a[t, 1]))/d[t]
    ok = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001)
    t, u, v = t[ok], u[ok], v[ok]
    return y[ok]*w + x[ok], t, np.stack([u, v], 1), a[t, 2] + u*(b[t, 2] - a[t, 2]) + v*(c[t, 2] - a[t, 2])


def spots(v, size):
    """The nearest point of a dense shape behind every pixel of a size x size picture, -1 for none. v: x right, y up, z near, all within 1."""
    x, y = ((v[:, 0] + 1)*size/2).astype(int), ((1 - v[:, 1])*size/2).astype(int)
    ok = (x >= 0) & (x < size) & (y >= 0) & (y < size)
    i = np.nonzero(ok)[0]
    i = i[np.argsort(v[i, 2], kind="stable")]
    out = np.full((size, size), -1)
    out[y[i], x[i]] = i                       # (the last one written is the nearest)
    return out


def texture_at(tx, uv):
    h, w = tx.shape[:2]
    x, y = (uv[:, 0] % 1)*w - .5, (uv[:, 1] % 1)*h - .5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    a, b = (x - x0)[:, None], (y - y0)[:, None]

    def g(i, j):
        return tx[j % h, i % w].astype(np.float32)
    return (g(x0, y0)*(1 - a) + g(x0 + 1, y0)*a)*(1 - b) + (g(x0, y0 + 1)*(1 - a) + g(x0 + 1, y0 + 1)*a)*b


def picture_at(im, x, y):
    h, w = im.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    a, b = (x - i)[:, None], (y - j)[:, None]
    g = im.astype(np.float32, copy=False)
    return (g[j, i]*(1 - a) + g[j, i + 1]*a)*(1 - b) + (g[j + 1, i]*(1 - a) + g[j + 1, i + 1]*a)*b


def lab(x):
    return cv2.cvtColor((np.asarray(x, np.float32).reshape(-1, 1, 3)/255).clip(0, 1), cv2.COLOR_RGB2LAB).reshape(-1, 3)


def unlab(x):
    return (cv2.cvtColor(np.asarray(x, np.float32).reshape(-1, 1, 3), cv2.COLOR_LAB2RGB).reshape(-1, 3)*255).clip(0, 255)


def blurred(x, w, s):
    """x smoothed where w counts it, and how much was counted."""
    a, b = (x*w[..., None]).astype(np.float32), w.astype(np.float32)
    k = int(s/5)
    if k > 1:                                                                  # (a wide blur is the same on a small picture, and many times as fast)
        size = (max(1, b.shape[1]//k), max(1, b.shape[0]//k))
        a, b = [cv2.resize(cv2.GaussianBlur(cv2.resize(q, size, interpolation=cv2.INTER_AREA), (0, 0), s/k), b.shape[::-1], interpolation=cv2.INTER_LINEAR) for q in (a, b)]
        return a.reshape(x.shape), b
    return cv2.GaussianBlur(a, (0, 0), s).reshape(x.shape), cv2.GaussianBlur(b, (0, 0), s)


def draw(parts, cam, size, skin=SKIN, bg=235., layers=8, ss=2):
    """The parts as they'd look in the game, and how much of each pixel is hair. parts: [{V, N, F, UV, tex, solid, head}]."""
    n = size*ss
    c2 = np.array(cam, float)
    c2[3:] *= ss
    o, faces, own = 0, [], []
    for k, q in enumerate(parts):
        faces.append(q["F"] + o)
        own.append(np.full(len(q["F"]), k))
        o += len(q["V"])
    v, uv0, nn0 = [np.concatenate([q[k] for q in parts]) for k in ("V", "UV", "N")]
    f0, own, p = np.concatenate(faces), np.concatenate(own), project(v, c2)
    seen = facing(p, f0) | np.array([bool(q.get("head")) for q in parts])[own]
    f0, own = f0[seen], own[seen]
    _, which, where = raster(p, f0, n, n, layers)
    r = turned(*c2[:3])
    img, cov = np.full((n, n, 3), bg, np.float32), np.zeros((n, n), np.float32)
    for l in range(layers - 1, -1, -1):
        y, x = np.nonzero(which[l] >= 0)
        if not len(y):
            continue
        f, b = which[l, y, x], where[l, y, x]
        w = np.c_[1 - b.sum(1), b][..., None]
        uv, nn = (uv0[f0[f]]*w).sum(1), (nn0[f0[f]]*w).sum(1) @ r.T
        nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-6
        nn[nn[:, 1] < 0] *= -1
        lit = np.clip(.66 + .36*(nn @ np.array([.25, .8, .5])), 0, 1.05)[:, None]
        col, a, hair = np.tile(np.asarray(skin, np.float32), (len(f), 1)), np.ones(len(f), np.float32), np.zeros(len(f), np.float32)
        for k, q in enumerate(parts):
            i = own[f] == k
            if q.get("head") or not i.any():
                continue
            t = texture_at(q["tex"], uv[i])
            hair[i], col[i], a[i] = 1, t[:, :3], 1. if q.get("solid") else t[:, 3]/255.
        img[y, x] = img[y, x]*(1 - a[:, None]) + col*lit*a[:, None]
        cov[y, x] = cov[y, x]*(1 - a) + hair*a
    small = (size, size)
    return cv2.resize(img, small, interpolation=cv2.INTER_AREA).clip(0, 255).astype(np.uint8), cv2.resize(cov, small, interpolation=cv2.INTER_AREA)
