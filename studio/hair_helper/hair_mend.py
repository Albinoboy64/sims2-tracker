"""Made hair put right where the shape or the photo misleads (each seen on a try in the game, 29 Dec 2026): gaps in hanging hair, loose tufts beside it,
straggles down the neck of a crop, and the photo's light left in the colour."""
import numpy as np
from scipy import ndimage as nd
NA, DZ = 90, 2          # directions round the neck (4 degrees each), layers of the grid in one row
AX = np.array([0, -.02])


def reach(photo, cam, middle):
    """How low the photo shows hair on the Sim's two sides (x below 0, x above 0), in metres; 9 where it shows none. Cut off by the photo's edge counts as
    that low. middle: hair_math.MIDDLE (the camera looks nearly level, so a pixel's height is its place's)."""
    y, x = np.nonzero((photo["hair"] > .5) & photo["inside"])
    if not len(y):
        return 9., 9.
    side = (x - cam[4])/cam[3]*np.cos(cam[0])
    up = middle[2] - (y - cam[5])/cam[3]
    out = []
    for s in (-1, 1):
        m = (side*s > .035) & (side*s < .30)
        out.append(float(np.quantile(up[m], .02)) if m.sum() > 40 else 9.)
    return tuple(out)


def curtain(vol, fld, grid, VX, LO, low, chin=1.70, top=1.76):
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
    Rv = R[az, row]
    # (solid behind the neck: a thin sheet is lost when the mesh is brought to the game's detail)
    fill = want[az, row] & (r < Rv) & (r > np.where(np.abs(turn) < .25, 0, Rv - .045)) & (fld > .002) & ~((grid[..., 1] > .045) & (np.abs(grid[..., 0]) < .06))
    loose = vol & (z < chin + .02) & ((z < hem[az] - .004) | ~hung[az] | (r > Rv + .012))
    new = (vol & ~loose) | fill
    new = nd.binary_closing(np.pad(new, 4), iterations=2)[4:-4, 4:-4, 4:-4] | new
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
