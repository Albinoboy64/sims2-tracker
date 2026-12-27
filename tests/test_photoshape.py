"""(Phase 6 stage 6) Shapes for decor from a photo (studio/photoshape.py): turned from an outline, or taken from the
photo-to-3D model's grid, brought to the game's detail, stood in its tile and wrapped by the photo. The grids here
are made up (a ball, an egg); the model itself runs only in the page."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

try:
    from studio import photoshape as ps
except ImportError:   # (a copy without Studio)
    ps = None

PROFILE = [[0.5, 0], [1, 0.3], [0.7, 0.7], [0.4, 0.9], [0.5, 1]]


def ball(n=40, radius=12, stretch=(1, 1, 1), speck=False):
    """A made-up grid: a ball (or an egg) in the middle, bytes as the page sends them (128 at its surface)."""
    g = bytearray(n ** 3)
    c = (n - 1) / 2
    for z in range(n):
        for y in range(n):
            for x in range(n):
                d = math.sqrt(((x - c) * stretch[0]) ** 2 + ((y - c) * stretch[1]) ** 2 + ((z - c) * stretch[2]) ** 2)
                v = 128 + (radius - d) * 30
                if speck and abs(x - 3) <= 1 and abs(y - 3) <= 1 and abs(z - 3) <= 1:
                    v = 200   # (a speck of background read as solid)
                g[x + n * y + n * n * z] = max(0, min(255, int(v)))
    return bytes(g)


def outward(pos, tri, middle):
    """How many triangles face away from `middle`."""
    out = 0
    for f in tri:
        nrm = ps._normal(pos[f[0]], pos[f[1]], pos[f[2]])
        c = [sum(pos[j][k] for j in f) / 3 - middle[k] for k in range(3)]
        out += sum(a * b for a, b in zip(nrm, c)) > 0
    return out


@unittest.skipIf(ps is None, "Studio isn't part of this copy")
class Turned(unittest.TestCase):
    def test_spun_round_and_closed(self):
        pos, tri = ps.turned(PROFILE, sides=24)
        self.assertEqual(len(pos), 5 * 24 + 2, "a ring a point, and a middle for the bottom and top")
        self.assertEqual(len(tri), 4 * 24 * 2 + 2 * 24)
        sides = 4 * 24 * 2
        for f in tri[:sides]:   # (out from the upright, wherever the side slopes)
            n = ps._normal(*(pos[j] for j in f))
            c = [sum(pos[j][k] for j in f) / 3 for k in range(2)]
            self.assertGreater(n[0] * c[0] + n[1] * c[1], 0, "the sides face out")
        bottom, top = tri[sides:sides + 24], tri[sides + 24:]
        self.assertTrue(all(ps._normal(*(pos[j] for j in f))[2] < 0 for f in bottom), "the bottom faces down")
        self.assertTrue(all(ps._normal(*(pos[j] for j in f))[2] > 0 for f in top), "the top faces up")

    def test_outline_refused(self):
        for bad, why in (([[0.5, 0]], "from 2 to 40"), ([[0.5, 0], [2, 1]], "isn't one"), ([[0.5, 0], [0.5, 0.01]], "too flat"),
                         ("x", "from 2 to 40"), ([[0.5, 0], [0.5, float("nan")]], "isn't one")):
            with self.assertRaisesRegex(ps.ShapeError, why):
                ps.turned(bad)


@unittest.skipIf(ps is None, "Studio isn't part of this copy")
class FromTheModel(unittest.TestCase):
    def test_surface_of_a_ball(self):
        pos, tri = ps.from_grid(ball(), 40)
        self.assertGreater(len(tri), 1000)
        self.assertEqual(outward(pos, tri, (19.5, 19.5, 19.5)), len(tri), "every face looks out of the solid")
        r = [math.dist(p, (19.5, 19.5, 19.5)) for p in pos]
        self.assertLess(max(r) - min(r), 1.0, "its points on the ball's surface")
        self.assertAlmostEqual(sum(r) / len(r), 12, delta=0.5)

    def test_grid_refused(self):
        for grid, n, why in ((ball(), 41, "isn't one"), (b"\0" * 16 ** 3, 16, "nothing solid"), (ball(), 8, "isn't one"),
                             ("x" * 40 ** 3, 40, "isn't one")):
            with self.assertRaisesRegex(ps.ShapeError, why):
                ps.from_grid(grid, n)

    def test_stray_pieces_dropped(self):
        pos, tri = ps.from_grid(ball(speck=True), 40)
        kept = ps.biggest_pieces(tri)
        self.assertLess(len(kept), len(tri), "the speck's faces go")
        self.assertTrue(all(math.dist(pos[f[0]], (19.5, 19.5, 19.5)) < 14 for f in kept), "the ball stays")


@unittest.skipIf(ps is None, "Studio isn't part of this copy")
class ToTheGame(unittest.TestCase):
    def test_brought_to_the_detail_asked(self):
        pos, tri = ps.from_grid(ball(), 40)
        for budget in (200, 800, 2000):
            p2, t2 = ps.simplified(pos, tri, budget)
            self.assertLessEqual(len(t2), budget)
            self.assertGreater(len(t2), budget / 4, "not far below what was asked")
            self.assertTrue(all(len(set(f)) == 3 for f in t2))
        self.assertEqual(ps.simplified(pos, tri, len(tri)), (pos, tri), "already within it: unchanged")

    def test_placed_in_its_tile(self):
        pos, tri = ps.turned(PROFILE)
        got = ps.placed(pos, 0.45, 0, width=0.3)
        self.assertAlmostEqual(min(p[2] for p in got), 0)
        self.assertAlmostEqual(max(p[2] for p in got), 0.45)
        self.assertAlmostEqual(max(math.hypot(p[0], p[1]) for p in got), 0.15, places=6)
        turned = ps.placed(*ps.from_grid(ball(stretch=(2, 1, 1)), 40)[:1], 0.4, 90)   # (long in y, turned)
        xs, ys = [p[0] for p in turned], [p[1] for p in turned]
        self.assertGreater(max(xs) - min(xs), 1.5 * (max(ys) - min(ys)), "a quarter turn puts its long side across")
        with self.assertRaisesRegex(ps.ShapeError, "wider than its tile"):
            ps.placed(*ps.from_grid(ball(stretch=(1, 1, 3)), 40)[:1], 1.0, 0)

    def test_wrapped_without_a_smear_at_the_join(self):
        pos, tri = ps.turned(PROFILE)
        g = ps.wrapped(ps.placed(pos, 0.45, 0, width=0.3), tri)
        self.assertEqual(len(g["pos"]), len(g["uv"]))
        self.assertEqual(len(g["norm"]), len(g["pos"]))
        f = g["faces"]
        for k in range(0, len(f), 3):
            us = [g["uv"][f[k + j]][0] for j in range(3)]
            self.assertLessEqual(max(us) - min(us), 0.5)
        front = [uv for p, uv in zip(g["pos"], g["uv"]) if abs(p[0]) < 1e-6 and p[1] > 0.05]
        self.assertTrue(front and all(abs(u - 0.25) < 1e-6 for u, _ in front), "the game's front (+y) is the photo's middle")
        top = max(range(len(g["pos"])), key=lambda j: g["pos"][j][2])
        self.assertAlmostEqual(g["uv"][top][1], 0, "the top of the photo at the top")

    def test_picture_front_and_mirrored_back(self):
        px = bytearray()
        for y in range(256):
            for x in range(256):
                px += bytes((x, y, 7, 255))
        got = ps.picture((256, 256, bytes(px)))
        at = lambda x, y: got[4 * (y * 256 + x):4 * (y * 256 + x) + 4]
        self.assertEqual(at(0, 10)[:2], bytes((1, 10)), "the left half: the photo squeezed")
        self.assertEqual(at(127, 10)[0], 255)
        self.assertEqual(at(128, 10), at(127, 10), "the back mirrored, so the joins match")
        self.assertEqual(at(255, 10), at(0, 10))
        with self.assertRaisesRegex(ps.ShapeError, "256 by 256"):
            ps.picture((128, 128, bytes(128 * 128 * 4)))

    def test_made_shape_choices(self):
        g, n = ps.made_shape({"way": "model", "grid": ball(), "n": 40, "height": 30, "turn": 15, "detail": 600, "smooth": 2})
        self.assertLessEqual(n, 600)
        self.assertAlmostEqual(max(p[2] for p in g["pos"]), 0.3)
        base = {"way": "turned", "profile": PROFILE, "width": 30, "height": 45, "turn": 0, "detail": 1200, "smooth": 0}
        for kw, why in (({"height": 300}, "height"), ({"turn": 400}, "turn"), ({"detail": 50}, "detail"), ({"smooth": 4}, "smoothing"),
                        ({"width": 150}, "width"), ({"way": "drawn"}, "isn't one"), ({"height": True}, "height"),
                        ({"detail": 600.5}, "detail")):
            with self.assertRaisesRegex(ps.ShapeError, why):
                ps.made_shape(dict(base, **kw))


if __name__ == "__main__":
    unittest.main()
