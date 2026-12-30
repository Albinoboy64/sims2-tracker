"""The Sims' heads the hair is made on, worked out from the player's own game (nothing of the game's is kept in the program).

The game's head has no scalp: hair closes it. So the skull under it is read from the game's own hairstyles, the closest-fitting tenth of them all round, and
joined to the face. Every age's head is the same mesh with its points moved, so hair made for a grown Sim is carried to the other ages by those points."""
import os

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree

import hair_math as hm

VERSION = 2                       # (raise it when anything here changes what is kept)
MIDDLE = np.array([0, -.015, 1.765])
ROUND, UP = 72, 36                # the skull is kept as how far out it is each way
# where the eyes, nose and corners of the mouth are in the head's own picture (across, down), found once on both heads by the face finder
MARKS = {1: ((.3347, .3672), (.0796, .1408), (.4962, .4956), (.6138, .6404), (.3568, .6431)),
         2: ((.6572, .3446), (.0850, .1290), (.4940, .4906), (.6139, .6252), (.3578, .6365))}


def _ways(p):
    r = np.linalg.norm(p, axis=-1)
    return np.arctan2(p[..., 0], p[..., 1]), np.arcsin(p[..., 2]/(r + 1e-9)), r


def skull(hairs):
    """How far out a skull is each way from MIDDLE, and where that's known. hairs: [(points, triangles)] of the game's solid hair for one sex."""
    r, seen = np.random.default_rng(0), []
    for v, f in hairs:
        far = np.zeros((UP, ROUND))
        t = (np.asarray(v, float) - MIDDLE)[f]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        if area.sum() <= 0:
            continue
        j = r.choice(len(f), 40000, p=area/area.sum())
        az, el, d = _ways((t[j]*r.dirichlet([1, 1, 1], len(j))[..., None]).sum(1))
        np.maximum.at(far, (((el/np.pi + .5)*UP).astype(int).clip(0, UP - 1), ((az/(2*np.pi) + .5)*ROUND).astype(int) % ROUND), d)
        seen.append(np.where(far > .05, far, np.inf))
    seen = np.sort(np.array(seen), 0)
    many = np.isfinite(seen).sum(0)
    at = (many - 1).clip(0)*.1                                                 # (the closest tenth)
    lo = np.floor(at).astype(int)
    a, b = [np.take_along_axis(seen, k[None], 0)[0] for k in (lo, np.minimum(lo + 1, (many - 1).clip(0)))]
    known = many > min(12, .3*len(seen))
    q = np.where(known, np.where(known, a, 0) + (np.where(known, b, 0) - np.where(known, a, 0))*(at - lo), np.inf)
    q = np.minimum(q, q[:, ::-1])
    known = np.isfinite(q)

    def smooth(x):
        return nd.gaussian_filter(np.pad(x, ((3, 3), (0, 0)), mode="edge"), 1.0, mode=("nearest", "wrap"))[3:-3]
    share = smooth(known.astype(float))
    return smooth(np.where(known, q, 0))/np.maximum(share, 1e-3), share > .4


def winding(v, f, q):
    """How many times the mesh goes round each point: about 1 inside, 0 outside, even though the mesh is open."""
    t, out = v[f].astype(np.float32), np.empty(len(q), np.float32)
    for k in range(0, len(q), 4000):
        a, b, c = [t[None, :, j] - q[k:k + 4000, None].astype(np.float32) for j in range(3)]
        la, lb, lc = [np.sqrt((x*x).sum(2)) for x in (a, b, c)]
        num = (a*np.cross(b, c)).sum(2)
        den = la*lb*lc + (a*b).sum(2)*lc + (b*c).sum(2)*la + (c*a).sum(2)*lb
        out[k:k + 4000] = np.arctan2(num, den).sum(1)/(2*np.pi)
    return out


def field(v, f, skin, bones, grid):
    """Metres to the head's surface at every place of the grid, less than 0 inside; and to its skin alone, up to 5 cm."""
    size = grid.shape[:3]
    near = cKDTree(skin).query(grid.reshape(-1, 3), distance_upper_bound=.05, workers=-1)[0].reshape(size)
    box = ((grid > v.min(0) - .01) & (grid < v.max(0) + .01)).all(-1)
    inside, rim = np.zeros(size, bool), box & (near < .008)
    inside[rim] = np.abs(winding(v, f, grid[rim])) > .5
    step = 4                                                                   # (away from the skin a coarse look is enough)
    rest = box & ~rim
    lb, many = nd.label(rest)
    c = np.zeros(size, bool)
    c[::step, ::step, ::step] = True
    c &= rest
    say = np.abs(winding(v, f, grid[c])) > .5
    votes = np.bincount(lb[c], np.where(say, 1., -1.), many + 1)
    votes[0] = 0
    if many > 1 and (np.abs(votes[1:]) == np.bincount(lb[c], minlength=many + 1)[1:]).all():
        inside |= (votes > 0)[lb]                                              # (each separate space is wholly in or out)
    else:
        spread = nd.distance_transform_edt(~c, return_distances=False, return_indices=True)
        told = np.zeros(size, bool)
        told[c] = say
        inside |= told[tuple(spread)] & rest
    far, known = bones
    az, el, r = _ways(grid - MIDDLE)
    at = np.array([(el/np.pi + .5)*UP - .5, ((az/(2*np.pi) + .5)*ROUND - .5) % ROUND])
    out = nd.map_coordinates(np.pad(far, ((0, 0), (0, 1)), mode="wrap"), at, order=1, mode="nearest")
    sure = nd.map_coordinates(np.pad(known.astype(float), ((0, 0), (0, 1)), mode="wrap"), at, order=1, mode="nearest") > .5
    y, z = grid[..., 1], grid[..., 2]
    inside |= (r < out - .003) & sure & (z > 1.69) & (y < np.interp(z, [1.69, 1.76, 1.80], [-.0, .03, .06]))
    inside = nd.gaussian_filter(nd.binary_closing(inside, iterations=5).astype(np.float32), 1.0) > .5
    d = (nd.distance_transform_edt(~inside) - nd.distance_transform_edt(inside))*hm.STEP
    return d.astype(np.float32), near.clip(0, .05).astype(np.float32)


def seen(p):
    """Places or directions in the game's space as a picture of the Sim's front has them, or back again: the game's x runs to the left seen from there (it's the
    Sim's own right), a picture's to the right. A triangle's corners go the other way round with it (`f[:, ::-1]`)."""
    return np.asarray(p, float)*[-1, 1, 1]


def marks(v, f, uv, sex):
    """The five points of the face on a head, from where they are in its picture."""
    out, t = [], uv[f]
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    d = (b[:, 0] - a[:, 0])*(c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0])*(b[:, 1] - a[:, 1])
    d = np.where(np.abs(d) < 1e-12, 1e-12, d)
    for k, (x, y) in enumerate(MARKS[sex]):
        p = ((x - a[:, 0])*(c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0])*(y - a[:, 1]))/d
        q = ((b[:, 0] - a[:, 0])*(y - a[:, 1]) - (x - a[:, 0])*(b[:, 1] - a[:, 1]))/d
        w = np.stack([1 - p - q, p, q], 1)
        other = v[f].mean(1)[:, 0]*(-1 if k in (0, 3) else 1) < 0 if k != 2 else np.zeros(len(f), bool)
        j = int(np.argmax(np.where(other, -9, w.min(1))))                      # (both eyes share one place in the picture)
        out.append((w[j][:, None]*v[f[j]]).sum(0))
    return np.array(out)


def head(sex, v, f, n, uv, hairs, keep=None):
    """A grown Sim's head as the other steps want it, from the game's own (v, f, n, uv, and `hairs` its hairstyles' solid parts). It's handed on the way round a
    photo shows it (`seen`), and everything made on it is that way round until hair_make puts it back. sex: 1 a woman's, 2 a man's. keep: a file its slow part is
    kept in between runs."""
    grid = hm.grid()
    v, n, uv = [np.asarray(x, float) for x in (v, n, uv)]
    f = np.asarray(f, np.int64)
    points = seen(marks(v, f, uv, sex))[[1, 0, 2, 4, 3]]                       # (the eye and mouth corner on the picture's left come first)
    v, n, f, hairs = seen(v), seen(n), f[:, ::-1], [(seen(a), b[:, ::-1]) for a, b in hairs]
    skin = np.einsum("tkj,tjc->tkc", np.random.default_rng(0).dirichlet([1, 1, 1], (len(f), 40)), v[f]).reshape(-1, 3)
    mine = np.array([VERSION, hm.STEP, *hm.LOW, *hm.SIZE, len(v), len(hairs), float(np.abs(v).sum())])
    d = gap = None
    if keep and os.path.exists(keep):
        try:
            with np.load(keep) as z:
                if np.array_equal(z["mine"], mine):
                    d, gap = z["field"], z["gap"].astype(np.float32)
        except (OSError, ValueError, KeyError, EOFError):
            d = None
    if d is None:
        d, gap = field(v, f, skin, skull(hairs), grid)
        if keep:
            part = "%s.%d.npz" % (keep, os.getpid())
            np.savez_compressed(part, mine=mine, field=d, gap=gap.astype(np.float16))
            os.replace(part, keep)
    return dict(sex=sex, V=v, F=f, N=n, marks=points, field=d, gap=gap, slope=np.gradient(nd.gaussian_filter(d, 2)), grid=grid, skin=skin, near=cKDTree(skin),
                top=float(grid[..., 2][d < 0].max()))


class Carried:
    """Takes places round one head to the same places round another age's (the same mesh with its points moved)."""

    def __init__(self, old, old_uv, new, new_uv):
        """The two heads' points, matched by where they are in the face's picture, which every age shares."""
        old, new = np.asarray(old, float), np.asarray(new, float)
        d, k = cKDTree(np.asarray(new_uv, float)).query(np.asarray(old_uv, float))
        if d.max() > .002:
            raise ValueError("not the same head")
        _, one = np.unique(np.round(old, 5), axis=0, return_index=True)
        self.go = RBFInterpolator(old[one], new[k[one]], kernel="linear", degree=1)

    def __call__(self, p):
        return self.go(p)

    def turned(self, p, n):
        """Normals n at p, carried too."""
        e = .002
        q = self.go(p)
        jac = np.stack([(self.go(p + e*np.eye(3)[k]) - q)/e for k in range(3)], 2)
        m = np.einsum("nij,nj->ni", np.linalg.inv(jac).transpose(0, 2, 1), n)
        return m/(np.linalg.norm(m, axis=1, keepdims=True) + 1e-12)
