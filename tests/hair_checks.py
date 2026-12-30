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

    def ball_head():
        """A ball for a head, open at the back below, with a flap for an ear each side: what the mends ask of hair_head's."""
        from scipy import ndimage as nd
        from skimage.measure import marching_cubes
        grid = hm.grid()
        r = np.linalg.norm(grid - [0, 0, 1.76], axis=-1)
        ear = (np.abs(np.abs(grid[..., 0]) - .078) < .009) & (np.abs(grid[..., 1] + .012) < .010) & (np.abs(grid[..., 2] - 1.74) < .022)
        inside = (r < .070) | ear
        field = ((nd.distance_transform_edt(~inside) - nd.distance_transform_edt(inside))*hm.STEP).astype(np.float32)
        v, f, _, _ = marching_cubes(nd.gaussian_filter(field, .8), 0)
        v = (v + .5)*hm.STEP + hm.LOW
        f = f[~((v[f][..., 1] < -.02) & (v[f][..., 2] > 1.72)).any(1)]
        slope = np.gradient(nd.gaussian_filter(field, 2))
        return dict(V=v, F=f, N=hm.slope(slope, v), field=field, slope=slope, grid=grid), r

    head, r = ball_head()

    def the_heads_edge_is_closed():
        """The band under the scalp starts at the very points of the head's open edge, lies on the head, and reaches behind what the scalp leaves out by an ear."""
        f = head["F"]
        e, many = np.unique(np.sort(np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], 1), axis=0, return_counts=True)
        rim = e[many == 1]
        v, t, n = hair_mend.tucked(head, head["V"], f, rim)
        edges = {tuple(sorted(map(tuple, np.round(head["V"][x], 6)))) for x in rim}
        mine = {tuple(sorted((tuple(np.round(v[a], 6)), tuple(np.round(v[b], 6))))) for q in t for a, b in zip(q, np.roll(q, 1))}
        assert len(rim) > 20 and edges <= mine, (len(rim), len(edges - mine))
        k = len(v)//3                                                          # (the edge, under the scalp, under the face)
        assert np.abs(hm.at(head["field"], v[:2*k])).max() < .004
        assert np.median(np.linalg.norm(v[k:2*k] - v[:k], axis=1)) > .030
        deep = v[np.unique(t[t >= 2*k])]
        assert len(deep) and np.abs(deep[:, 0]).min() > .02 and hm.at(head["field"], deep).max() < -.004, len(deep)
        turned = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        assert ((turned*n[t].mean(1)).sum(1) > 0).all()

    def nowhere_left_plain():
        """A triangle no lock reached is painted as the hair above or below it is, and the rest is left alone."""
        import types
        import hair_finish
        x, z = [q.ravel() for q in np.meshgrid(np.arange(-.03, .03, .001), np.arange(1.60, 1.70, .001), indexing="ij")]
        p = np.stack([x, np.full(len(x), .1), z], 1)
        line = np.where(np.round(x/.001).astype(int) % 6 < 3, 1., -1.)         # (upright stripes)
        bare = np.nonzero((np.abs(x) < .009) & (np.abs(z - 1.65) < .012))[0]
        plain = line.copy()
        plain[bare] = -1.2
        it = types.SimpleNamespace(along=lambda q, n: np.tile([0., 0, -1], (len(q), 1)), out_slope=head["slope"])
        got = hair_finish.Finish.patched(it, p, plain, bare)
        assert len(bare) > 300 and (got == line[bare]).mean() > .85 and got.min() > -1.1, (len(bare), (got == line[bare]).mean())
        assert not len(hair_finish.Finish.patched(it, p, line, bare[:0]))

    def nothing_comes_through_the_skin():
        """Two balls simplified apart, the inner showing through the outer: afterwards it doesn't, and neither is in the head."""
        import fast_simplification
        import hair_finish
        from skimage.measure import marching_cubes

        def around(far, triangles):
            v, f, _, _ = marching_cubes((r - far).astype(np.float32), 0)
            v = ((v + .5)*hm.STEP + hm.LOW).astype(np.float32)
            v, f = fast_simplification.simplify(v, f.astype(np.int32), target_count=triangles)
            f = f.astype(np.int64)
            n = hm.normals(v.astype(float), f)
            return (v.astype(float), f, n) if (n*(v - v.mean(0))).sum() > 0 else (v.astype(float), f[:, ::-1], -n)
        (iv, inner, _), (ov, outer, on) = around(.0995, 300), around(.101, 90)
        bare = dict(head, field=(r - .07).astype(np.float32), slope=np.gradient(r - .07))
        assert len(hair_mend.poking(iv, inner, ov, outer, on, 0, bare)[0]) > 50
        iv = hair_mend.sunk(iv, inner, ov, outer, on, bare, lambda v: hair_finish.clear(v, inner, bare))
        ov = hair_mend.lifted(ov, outer, on, iv, inner, bare, lambda v: hair_finish.clear(v, outer, bare))
        assert not len(hair_mend.poking(iv, inner, ov, outer, on, 0, bare)[0])
        assert hm.at(bare["field"], iv).min() > .001

    def ears_that_stand_out():
        """Hair close over an ear stands off it by what faces' ears do; hair behind one doesn't reach round it."""
        ear = (np.abs(head["grid"][..., 1] + .012) < .006) & (np.abs(head["grid"][..., 2] - 1.74) < .015) & (head["grid"][..., 0] > 0)
        close = (head["field"] > 0) & (head["field"] < .004)
        far = ear & (head["field"] > .0055) & (head["field"] < .007) & (head["grid"][..., 0] > .085)
        got, _, covered = hair_mend.over_ears(close, np.ones(close.shape, np.float32), head)
        assert covered and far.any() and got[far].mean() > .95, got[far].mean()
        behind = close & (head["grid"][..., 1] < -.02)
        got, hairy, covered = hair_mend.over_ears(behind, behind.astype(np.float32), head)
        assert not covered and not (got & ~behind).any()
        got, hairy, covered = hair_mend.over_ears(close, np.ones(close.shape, np.float32), head, (1,))   # (the photo shows this one, the shape has hair over it)
        flap = close & (np.abs(head["grid"][..., 1] + .010) < .006) & (np.abs(head["grid"][..., 2] - 1.735) < .008) & (np.abs(head["grid"][..., 0]) > .087)
        right = head["grid"][..., 0] > 0
        assert covered and (flap & right).any() and not (got & flap & right).any() and (got & flap & ~right).any() and hairy[flap & right].max() == 0

    def both_ears_of_short_hair():
        """The photo shows one ear: with short hair the other shows as well, with long hair it's that side's alone."""
        import hair_fit
        z = head["grid"][..., 2]
        for low, up, want in ((1.68, False, [-1, 1]), (1.50, False, [1]), (1.50, True, [-1, 1])):
            body = (r < .10) & (r > .07) | (np.abs(head["grid"][..., 1] + .09) < .01) & (z > low) & (z < 1.76) & (r < .3)
            got, sides = hair_fit.show_ears(body, head, dict(ears=[0., 4.]), [0, 0, 0, 1000., 256, 256], up)
            assert sorted(sides) == want and got.sum() < body.sum(), (low, up, sides)
        assert hair_fit.show_ears(body, head, dict(ears=[0., 1.]), [0, 0, 0, 1000., 256, 256])[1] == []

    def the_photos_way_round():
        """Hair on the right of a photo is on the right of the Sim as they're seen from in front: the game's x runs the other way there (their own right is +x), so
        it's at x under 0, on their left shoulder. The whole of hair_make but the parts that need a photo or the big download."""
        import json
        import tempfile

        import cv2
        import hair_finish
        import hair_fit
        import hair_head
        import hair_make
        flat = lambda x0, x1, down: dict(v=[[x0, .1 - abs(x0), 1.6 - down], [x1, .1 - abs(x1), 1.6 - down], [x1, .09 - abs(x1), 1.9], [x0, .09 - abs(x0), 1.9]],
                                         uv=[[0, 1 - down], [1 - down, 1 - down], [1 - down, 0], [0, 0]], f=[[0, 2, 1], [0, 3, 2]])
        one, two = flat(-.08, -.001, 0), flat(.001, .08, .05)                  # (the half of the face at +x, the Sim's right, hangs lower)
        face = dict(v=one["v"] + two["v"], uv=one["uv"] + two["uv"], n=[[0, 1, 0]]*8, f=one["f"] + [[k + 4 for k in t] for t in two["f"]])
        young = dict(face, v=[[x*.8, y*.8, z*.8] for x, y, z in face["v"]])
        real = hair_head.field, hair_fit.fit, hair_finish.Finish, hair_mend.reach, hair_make.marks_of, hair_make.view, cv2.FaceDetectorYN.create
        heads = []

        class Lock:
            def __init__(self, fit, head, *a):
                heads.append(head)

            def make(self):
                return [part("hairalpha5", False, .05, .09, 1.40, 1.45)]       # (a lock low on the photo's right)

            def nearest(self, parts):
                return 0.
        with tempfile.TemporaryDirectory() as folder:
            job = os.path.join(folder, "job")
            os.mkdir(job)
            for name, side in (("photo.png", 3), ("hair.png", 1), ("what.png", 1)):
                cv2.imwrite(os.path.join(job, name), np.full((64, 64, side), 255, np.uint8))
            for name, what in (("game.json", {"heads": {"af": face, "cu": young}, "hair": {"af": [face], "am": []}}),
                               ("job.json", {"sex": 1, "kind": "wavy", "up": False, "marks": [[0, 0]]*5, "ages": ["af", "cu"]})):
                with open(os.path.join(job, name), "w", encoding="utf-8") as f:
                    json.dump(what, f)
            try:
                hair_head.field = lambda v, f, skin, bones, grid: (np.full(grid.shape[:3], -1, np.float32), np.zeros(grid.shape[:3], np.float32))
                hair_fit.fit = lambda *a: dict(off=1., cam=None)
                hair_finish.Finish, hair_mend.reach = Lock, lambda *a: (9., 9.)
                hair_make.marks_of, hair_make.view = lambda *a: None, lambda *a: np.zeros((8, 8, 3), np.uint8)
                cv2.FaceDetectorYN.create = lambda *a: None
                hair_make.say = lambda *a: None
                hair_make.make(job, folder, made_shape=(np.zeros((3, 3)), np.zeros((1, 3), int)))
            finally:
                hair_head.field, hair_fit.fit, hair_finish.Finish, hair_mend.reach, hair_make.marks_of, hair_make.view, cv2.FaceDetectorYN.create = real
            with open(os.path.join(job, "hair.json"), encoding="utf-8") as f:
                made = json.load(f)
        low = heads[0]["V"][heads[0]["V"][:, 2].argmin()]
        assert low[0] < 0, low                                                 # (their right is on the photo's left)
        eyes = heads[0]["marks"]
        assert eyes[0][0] < eyes[1][0] and eyes[3][0] < eyes[4][0], eyes       # (in the order a photo's are)
        group = made["groups"][0]
        for age in ("af", "cu"):
            v, n = np.array(made["ages"][age][0]["v"]), np.array(made["ages"][age][0]["n"])
            assert (v[:, 0] < 0).all(), (age, v)
            t = np.array(group["f"]).reshape(-1, 3)
            assert np.sign(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])[:, 1]).tolist() == [facing]*2 and (n[:, 1] > .9).all(), (age, v, n)
        assert {b for x in group["bones"] for b, _ in x} <= {5, 6, 7, 24} and any(b == 24 for x in group["bones"] for b, _ in x), group["bones"]

    def the_picture_is_the_games():
        """The page's picture is of what's written for the game, seen as the game shows it (+x on the left from in front), and all of a wide hair is in it (2326, 2327)."""
        import hair_make
        ball = lambda x, y, z, r: np.array([[x + r, y, z], [x - r, y, z], [x, y + r, z], [x, y - r, z], [x, y, z + r], [x, y, z - r]])
        f = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
        n = ball(0, 0, 0, 1.)
        wide = dict(V=ball(.24, 0, 1.75, .05), N=n, F=f, UV=np.zeros((6, 2)), tex=np.full((4, 4, 4), 255, np.uint8)*np.array([0, 0, 1, 1], np.uint8), solid=True, name="hair")
        im = hair_make.view([wide], dict(V=ball(0, 0, 1.7, .1), N=n, F=f), 120).astype(int)
        blue = (im[..., 2] > im[..., 0] + 60)
        front, back = blue[:120, :120], blue[120:, 120:]
        assert front.any() and np.nonzero(front)[1].max() < 60, "on the left from in front"
        assert back.any() and np.nonzero(back)[1].min() > 60, "on the right from behind"
        assert not (blue[:, 0].any() or blue[:, -1].any() or front[:, -1].any() or back[:, 0].any()), "cut off at the side"

    def seen_from_outside_only():
        """The game draws a triangle from its outside only. So do the drawings here, the strips are made the right way out, and what's needed gets an inside too."""
        from hair_finish import Finish
        import hair_finish
        cam = [0, 0, 0, 400., 40, 40 + 400*(1.7 - hm.MIDDLE[2])]
        skin = dict(sheet(-.05, .05, 1.65, 1.75), tex=np.full((4, 4, 4), [0, 0, 255, 255], np.uint8), solid=True, name="hair")
        out = hm.facing(hm.project(skin["V"], cam), skin["F"])[0]
        one, two = skin, dict(skin, F=skin["F"][:, ::-1])
        if not out:
            one, two = two, one                                                # (one faces the front, the other the back)
        blue = lambda p, c=cam: bool((hm.draw([p], c, 80)[0].astype(int) @ [-1, 0, 1] > 60).any())
        assert blue(one) and not blue(two)
        assert not blue(one, [np.pi, *cam[1:]]) and blue(two, [np.pi, *cam[1:]])
        both = hair_mend.lined([one], nobody)[0]                               # (nothing else in the way, so its back shows the room)
        assert blue(both) and blue(both, [np.pi, *cam[1:]]) and len(both["F"]) == 4
        behind = dict(one, V=(one["V"] - [0, 0, 1.7])*3 + [0, -.001, 1.7], F=one["F"][:, ::-1])
        assert len(hair_mend.lined([one, behind], nobody)[0]["F"]) == 2        # (its back is covered)
        lock = object.__new__(Finish)
        path = np.stack([np.zeros(5), np.full(5, .1), np.linspace(1.8, 1.7, 5)], 1)[None]
        lock.k, lock.rng, lock.kind, lock.amp, lock.lit, lock.head = dict(w=.02), np.random.default_rng(1), "straight", 9., 0., None
        lock.out = np.zeros(hm.SIZE, np.float32)
        lock.lines = lambda: (path, np.array([.1]), np.array([0]))
        lock.outward = lambda p: np.broadcast_to([0., 1, 0], p.shape)
        lock.settle = lambda q, c: q
        lock.strands = lambda w, h, *a: (np.tile(np.linspace(-1, 1, w), (h, 1)), np.ones((h, w)))
        lock.colour = lambda p: np.tile([40., 5, 5], (len(p), 1))
        real, hair_finish.clear = hair_finish.clear, lambda v, *a: v
        try:
            mesh, layers, _ = lock.strips()
        finally:
            hair_finish.clear = real
        assert len(layers[0]) == 16 and (hm.facing(hm.project(mesh["V"], cam), layers[0])).all(), "strips inside out"

    def thin_strands_of_a_short_cut():
        """One that reaches out of a short cut is cleared, but not from long hair, nor a flat lock of the hair's own skin."""
        body, wisp = part("hair", True, -.08, .08, 1.60, 1.85), part("hairalpha5", False, .07, .11, 1.70, 1.703)
        assert shown(hair_mend.swept([body, wisp], nobody, short=True)[1]) < .5
        assert shown(hair_mend.swept([body, wisp], nobody)[1]) > .8
        lock = dict(wisp, name="hairalpha3")
        assert shown(hair_mend.swept([body, lock], nobody, short=True)[1]) > .8

    def strands_off_a_bare_ear():
        ear = dict(V=np.array([[.08, 0, z] for z in np.linspace(1.70, 1.76, 13)]), F=np.array([[0, 1, 2]]))
        p = part("hairalpha5", False, .074, .086, 1.71, 1.74)
        assert shown(hair_mend.off_ears([p], ear, [1])[0]) < .1 and shown(hair_mend.off_ears([p], ear, [-1])[0]) > .9
        assert shown(hair_mend.off_ears([dict(p, name="hairalpha3")], ear, [1])[0]) > .9

    def strips_of_close_coils_match_the_skin():
        """An afro's strips are painted with the very pattern of the skin under them: drawn apart, they stood out as patches."""
        import hair_finish
        from scipy import ndimage as nd
        path = np.stack([np.zeros(5), np.full(5, .1), np.linspace(1.76, 1.72, 5)], 1)
        wide = np.stack([path - [.01, 0, 0], path, path + [.01, 0, 0]], 1)
        down, across = (np.arange(24) + .5)/24, (np.arange(12) + .5)/12
        at = hair_finish.spread(wide, down, across)
        assert np.allclose(at[..., 0], (across*.02 - .01)[None]) and np.allclose(at[..., 2], (1.76 - .04*down)[:, None])
        lock = object.__new__(hair_finish.Finish)
        noise = nd.gaussian_filter(np.random.default_rng(3).standard_normal((72,)*3), .7, mode="wrap")
        lock.k, lock.rng, lock.kind, lock.amp, lock.lit, lock.noise = dict(w=.02), np.random.default_rng(1), "afro", 8., .5, noise/noise.std()
        lock.seen, lock.head, lock.out = np.array([40., 5, 5]), dict(top=1.87), np.zeros(hm.SIZE, np.float32)
        lock.lines = lambda: (path[None], np.array([.04]), np.array([0]))
        lock.outward = lambda p: np.broadcast_to([0., 1, 0], p.shape)
        lock.settle = lambda q, c: q
        lock.strands = lambda w, h, *a: (np.random.default_rng(2).normal(0, 9, (h, w)), np.ones((h, w)))   # (a drawing of its own, which mustn't be used)
        lock.colour = lambda p: np.tile([40., 5, 5], (len(p), 1))
        real, hair_finish.clear = hair_finish.clear, lambda v, *a: v
        try:
            mesh, layers, paint = lock.strips()
        finally:
            hair_finish.clear = real
        tex = paint(0.)
        y, x = np.nonzero(tex[..., 3] > 200)
        _, which, where = hm.raster(np.c_[mesh["UV"]*1024, np.zeros(len(mesh["UV"]))], layers[0], 1024, 1024)
        on = which[0][y, x] >= 0
        y, x = y[on], x[on]
        b = where[0][y, x]
        q = (mesh["V"][layers[0][which[0][y, x]]]*np.c_[1 - b.sum(1), b][..., None]).sum(1)
        want = np.clip(40*lock.dark() + lock.fuzz(q)*lock.amp*lock.much(), 0, 99)
        got = hm.lab(tex[y, x, :3].astype(np.float32))[:, 0]
        assert len(got) > 500 and np.abs(got - want).mean() < 1.5, np.abs(got - want).mean()

    def room_beside_the_face():
        """Hair by the brow and the cheek stands off the plain head, as Sims' faces are wider there; elsewhere, or for a short cut, it doesn't."""
        import hair_finish
        size, grid = hm.SIZE, hm.grid()
        flat = dict(field=(grid[..., 0] - .05).astype(np.float32), slope=np.gradient((grid[..., 0] - .05).astype(np.float32)))   # (a head whose side is a plain wall at x = 5 cm)
        def off(y, z, **more):
            v = np.array([[.051, y, z], [.051, y + .004, z], [.051, y, z + .004]])
            return float(hair_finish.clear(v, np.array([[0, 1, 2]]), dict(flat, **more))[:, 0].min() - .05)
        assert len(size) == 3 and off(.05, 1.75, room=hair_finish.ROOM) > .0040, off(.05, 1.75, room=hair_finish.ROOM)
        assert off(.05, 1.75) < .0020 and off(-.05, 1.75, room=hair_finish.ROOM) < .0020 and off(.05, 1.82, room=hair_finish.ROOM) < .0020

    def sharp_corners_on_the_cheek():
        """A corner of the hair's own skin that points across the cheek is cleared; the same on the forehead, or a strand's, isn't."""
        face = sheet(-.09, .09, 1.60, 1.85, y=.05)
        def corner(name, z):
            return dict(part(name, False, -.05, -.02, z, z + .003, y=.055), tex=np.full((16, 16, 4), 255, np.uint8))   # (a dot of its picture about as big as a real one's)
        hair = part("hairalpha3", False, -.09, -.05, 1.60, 1.85, y=.055)
        body = part("hair", True, -.09, .09, 1.86, 1.90)
        up = part("hairalpha3", False, -.09, -.05, 1.84, 1.87, y=.055)
        low, high, lock = [hair_mend.swept([body, up, hair, corner(n, z)], face)[3] for n, z in (("hairalpha3", 1.70), ("hairalpha3", 1.80), ("hairalpha5", 1.70))]
        assert shown(low) < .4 and shown(high) > .8 and shown(lock) > .8, (shown(low), shown(high), shown(lock))
        skin, on, straight = np.zeros((60, 60), bool), np.zeros((60, 60), bool), np.ones((60, 60))
        skin[:, :20], on[:, :50] = True, True
        skin[30:32, 20:32] = True                                              # (a corner over the face)
        assert hair_mend.corners(skin, skin, on, straight, 1000)[30, 28]
        assert not hair_mend.corners(skin, skin, on, straight*.3, 1000).any(), "a lock seen edge on"
        skin[:, 32:52] = True                                                  # (the hair on the face's far side)
        rim = np.zeros((60, 60), bool)
        rim[:, 47:50] = True                                                   # (the face's far edge: hair on it, the room beside it)
        assert not hair_mend.corners(rim, rim, on, straight, 1000).any(), "the far edge"

    def a_tuft_across_the_cheek():
        """(2333) A thick tuft that reaches forward over the cheek is cleared; a sideburn, a wide lock and the hairline's own waves stay."""
        skin, on, straight = np.zeros((90, 90), bool), np.zeros((90, 90), bool), np.ones((90, 90))
        skin[:, :20], on[:, :80] = True, True                                  # (1 mm a point)
        was = skin.copy()
        skin[40:51, 20:33] = True                                              # (11 mm thick, 13 mm out)
        got = hair_mend.corners(skin, skin, on, straight, 1000)
        assert got[41:50, 21:32].all() and not (got & was).any(), int(got.sum())
        for name, (y, x) in dict(sideburn=(slice(0, 40), slice(20, 34)), lock=(slice(30, 60), slice(20, 40)), wave=(slice(40, 51), slice(20, 24))).items():
            other = was.copy()
            other[y, x] = True
            assert not hair_mend.tongues(other, on & ~other, 1000).any(), name

    q = sheet(0, 1, 0, 1)
    facing = float(np.sign(np.cross(q["V"][1] - q["V"][0], q["V"][2] - q["V"][0])[1]))   # (turned over and its corners taken the other way round, it faces the way it did)

    for check in (strips_of_close_coils_match_the_skin, room_beside_the_face, sharp_corners_on_the_cheek, a_tuft_across_the_cheek, seen_from_outside_only, thin_strands_of_a_short_cut, strands_off_a_bare_ear, the_photos_way_round, the_picture_is_the_games, loose_pieces, touching_but_apart_from_the_side, an_outline_is_the_layers, hair_the_photo_cuts_off, the_side_that_cant_be_seen,
                  the_heads_edge_is_closed, nowhere_left_plain, nothing_comes_through_the_skin, ears_that_stand_out, both_ears_of_short_hair):
        check()
        print("ok", check.__name__, flush=True)
