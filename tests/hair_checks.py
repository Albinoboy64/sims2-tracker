"""The hair maker's own sums on made-up shapes (29 Dec 2026). Run by test_photohair in the hair maker's Python, which has numpy: hair_checks.py <hair_helper folder> <its lib folder>.
Prints "ok <name>" for each, or stops with what was wrong."""
import os
import sys

if __name__ == "__main__":
    sys.path[:0] = [sys.argv[1], sys.argv[2]]
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

    import hair_math as hm
    import hair_mend
    import numpy as np

    def sheet(x0, x1, z0, z1, y=0.):
        """A flat piece facing the front, its picture the whole of it."""
        v = np.array([[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], float)
        return dict(V=v, N=np.tile([0., 1, 0], (4, 1)), F=np.array([[0, 1, 2], [0, 2, 3]]), UV=np.array([[.02, .98], [.98, .98], [.98, .02], [.02, .02]]))

    def part(name, solid, *a, **k):
        return dict(sheet(*a, **k), name=name, solid=solid, tex=np.full((128, 128, 4), 255, np.uint8))

    def shown(p):                                                              # (a twelfth of the picture is a border no point uses)
        return float((p["tex"][..., 3] > 0).mean())

    nobody = dict(V=np.array([[0, -.3, 1.7], [.001, -.3, 1.7], [0, -.3, 1.701]]), F=np.array([[0, 1, 2]]))

    def loose_pieces():
        head = part("hair", True, -.08, .08, 1.60, 1.85)
        near, far = part("hairalpha3", False, .07, .12, 1.65, 1.80), part("hairalpha5", False, .20, .23, 1.65, 1.70)
        got = hair_mend.joined([head, near, far])
        assert shown(got[1]) > .9 and shown(got[2]) < .15, [shown(p) for p in got]
        got = hair_mend.swept([head, near, far], nobody)
        assert shown(got[1]) > .8 and shown(got[2]) < .10, [shown(p) for p in got]
        assert (got[0]["tex"] == 255).all() and (far["tex"] == 255).all()      # (the solid part, and what was handed in, untouched)

    def touching_but_apart_from_the_side():
        """In front of the rest, so it looks joined from the front, but there's air between them from the side."""
        got = hair_mend.swept([part("hair", True, -.08, .08, 1.60, 1.85), part("hairalpha3", False, -.02, .02, 1.65, 1.80, y=.06)], nobody)
        assert shown(got[1]) < .10, shown(got[1])

    def an_outline_is_the_layers():
        r = np.random.default_rng(1)
        p, f = r.uniform(5, 60, (30, 3)), r.integers(0, 30, (12, 3))
        near, which, _ = hm.raster(p, f, 64, 64, 12)
        spot, t, where, z = hm.outline(p, f, 64, 64)
        assert (np.bincount(spot, minlength=64*64) == (which >= 0).sum(0).ravel()).all()
        top = np.full(64*64, -1e9)
        np.maximum.at(top, spot, z)
        assert np.allclose(top, near[0].ravel(), atol=1e-3)

    def hair_the_photo_cuts_off():
        """A photo that ends at the shoulders: the hair goes on. One that shows the ends: they're where it shows them."""
        cam = [0, 0, 0, 1000., 256, 256]
        hair = np.zeros((420, 512), np.float32)
        hair[150:420, 180:215] = hair[150:420, 300:335] = 1
        photo = dict(hair=hair, inside=np.ones(hair.shape, bool))
        low = hair_mend.reach(photo, cam, hm.MIDDLE)
        edge = hm.MIDDLE[2] - (420 - 256)/1000
        assert max(low) <= edge - .02 and min(low) >= 1.49, (low, edge)
        hair[350:] = 0
        low = hair_mend.reach(photo, cam, hm.MIDDLE)
        assert all(abs(q - (hm.MIDDLE[2] - (350 - 256)/1000)) < .01 for q in low), low
        assert hair_mend.reach(dict(photo, hair=hair*0), cam, hm.MIDDLE) == (9., 9.)

    def the_side_that_cant_be_seen():
        """Hair on a ball of a head, one side lost, a bump and a hole in it: it hangs evenly, with no hole and nothing standing out over what was filled in."""
        grid = hm.grid()
        x, y, z = grid[..., 0], grid[..., 1] + .02, grid[..., 2]
        r = np.hypot(x, y)
        field = (np.sqrt(x**2 + y**2 + (np.clip(z, None, 1.76) - np.clip(z, 1.45, 1.76))**2 + np.clip(z - 1.76, 0, None)**2) - .08).astype(np.float32)
        body = (r < .10) & (r > .08) & (z > 1.60) & (z < 1.80) & ~((y > .03) & (np.abs(x) < .07)) & ~((x > .02) & (z < 1.70))
        body |= (np.abs(x + .11) < .02) & (np.abs(y) < .03) & (np.abs(z - 1.66) < .012)
        body &= ~((np.abs(z - 1.64) < .008) & (np.abs(y) < .008) & (x < 0))
        got, filled, _ = hair_mend.curtain(body, field, grid, hm.STEP, hm.LOW, (1.55, 1.62))
        ends = [float(z[got & (np.abs(y) < .03) & (x*s > .05)].min()) for s in (-1, 1)]
        assert filled > 50 and ends[0] < 1.56 and 0 <= ends[1] - ends[0] < .025, (filled, ends)
        side = got & (np.abs(y) < .015) & (x < 0)
        rows = np.nonzero(side.any((0, 1)))[0]
        rows = [k for k in rows if hm.LOW[2] + hm.STEP*k < 1.69]
        out = [float(r[..., k][side[..., k]].max()) for k in rows]
        assert max(abs(a - b) for a, b in zip(out, out[1:])) < .008, out
        assert all(side[..., k].any() for k in range(rows[0], rows[-1]))

    for check in (loose_pieces, touching_but_apart_from_the_side, an_outline_is_the_layers, hair_the_photo_cuts_off, the_side_that_cant_be_seen):
        check()
        print("ok", check.__name__, flush=True)
