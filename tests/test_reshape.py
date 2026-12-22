"""(8.47, OUTSTANDING 16 and 17) New shapes of the game's clothes, hair, glasses and jewellery (studio/reshape.py): what each slider moves and
what it leaves alone, a shape changed in Blender, and the made copy past the checker. In memory only, with test_hairstyles' and
test_accessories' stand-ins for the game."""
import math
import unittest

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import hairstyles as hs
    from studio import recolour as rc
    from studio import reshape as rs
except ImportError:
    rs = None

import test_accessories as ta
import test_hairstyles as th

CLOTH = {"body": (2, 1, bytes((200, 30, 30, 255, 0, 0, 0, 0)))}   # (its left half cloth, its right half see-through: skin)


def tube(x, r, heights, u, sides=8):
    """(points, normals, picture places, corners) of an upright tube round (x, 0), a ring at each height, r a number or one a ring."""
    pos, norm, uv, faces = [], [], [], []
    for k, z in enumerate(heights):
        rr = r[k] if isinstance(r, list) else r
        for s in range(sides):
            a = 2 * math.pi * s / sides
            pos.append((x + rr * math.cos(a), rr * math.sin(a), z)); norm.append((math.cos(a), math.sin(a), 0.0)); uv.append((u, 0.5))
    for k in range(len(heights) - 1):
        for s in range(sides):
            a, b = k * sides + s, k * sides + (s + 1) % sides
            faces += [a, b, a + sides, b, b + sides, a + sides]
    return pos, norm, uv, faces


def group(name, *tubes):
    out = {"name": name, "pos": [], "norm": [], "uv": [], "faces": []}
    for pos, norm, uv, faces in tubes:
        n = len(out["pos"])
        out["pos"] += pos; out["norm"] += norm; out["uv"] += uv; out["faces"] += [f + n for f in faces]
    return out


def dress():
    """A dress to the knee on a Sim 1.65 m to the neck: a tube of cloth, with bare legs of skin under it and a bare neck."""
    body = tube(0.0, [0.17, 0.16, 0.15, 0.14, 0.13, 0.12, 0.05], [0.5, 0.7, 0.95, 1.15, 1.35, 1.5, 1.6], 0.2)
    legs = [tube(x, 0.05, [0.0, 0.3, 0.6], 0.8) for x in (-0.08, 0.08)]
    neck = tube(0.0, 0.05, [1.6, 1.65], 0.8)
    middle = ([(0.0, 0.15, 0.5), (0.0, 0.16, 0.5), (0.0, 0.155, 0.55)], [(0.0, 1.0, 0.0)] * 3, [(0.2, 0.5)] * 3, [0, 1, 2])   # (a seam down its front)
    return w.mesh("s2t_dress_tslocator", [group("body", body, *legs, neck, middle)])[4]


def shape(what="clothes", d=None, outfit=8, ages=8, pictures=None, head=None, **sliders):
    d = d or dress()
    m = rs.read(d)
    mover = rs.Mover(what, rs.checked(what, sliders), outfit, ages, CLOTH if pictures is None else pictures, head)
    new = rs.read(mover.whole(d))
    return [v for p in m["parts"] for v in p["v"]], [v for p in new["parts"] for v in p["v"]]


@unittest.skipIf(rs is None, "Studio isn't part of this copy")
class Clothes(unittest.TestCase):
    def test_looser_moves_cloth_only_and_not_at_the_neck(self):
        old, new = shape(fit=20)
        out = lambda v: math.hypot(v[0], v[1])
        self.assertAlmostEqual(out(new[16]) - out(old[16]), 0.02, places=4, msg="the waist of a full outfit moves out 2 cm")
        n = 7 * 8
        self.assertEqual(new[n:n + 24 * 2], old[n:n + 24 * 2], "the legs are skin")
        self.assertEqual(new[6 * 8:7 * 8], new[n + 48:n + 56], "cloth and skin keep together where they meet")
        self.assertAlmostEqual(out(new[6 * 8]), out(old[6 * 8]), delta=0.003, msg="the neck is all but held")
        self.assertEqual(new[n + 56:n + 64], old[n + 56:n + 64], "and its top edge, where the head sits, doesn't move")

    def test_where_a_top_and_a_bottom_meet_is_held(self):
        old, new = shape(fit=20, outfit=4)
        self.assertAlmostEqual(math.dist(old[24], new[24]), 0.0, delta=0.003, msg="a top at the waist")
        self.assertGreater(math.dist(old[32], new[32]), 0.015)

    def test_a_skirt_lengthens_from_the_hips_with_its_waist_and_legs_still(self):
        old, new = shape(length=25)
        hip = 0.58 * 1.65
        self.assertAlmostEqual(new[0][2], hip - (hip - 0.5) * 1.25, places=4)
        self.assertEqual(new[3 * 8], old[3 * 8])
        self.assertEqual(new[7 * 8:7 * 8 + 48], old[7 * 8:7 * 8 + 48], "the legs under it")
        for v in shape(length=40)[1]:
            self.assertGreaterEqual(v[2], 0.0, "never through the floor")

    def test_the_slider_offers_only_what_the_skirt_can_do(self):
        lo, hi = rs.skirt_limits(rs.read(dress()), 8, CLOTH)
        self.assertEqual(hi, 40)
        self.assertGreater(lo, -40, "the legs begin at 60 cm, so it can't be shorter than that")
        old, new = shape(length=-40)
        self.assertLessEqual(new[0][2], 0.6)
        trousers = w.mesh("s2t_t_tslocator", [group("body", *[tube(x, 0.06, [0.1, 0.5, 0.8], 0.2) for x in (-0.08, 0.08)], tube(0, 0.15, [0.8, 1.15], 0.2))])[4]
        self.assertEqual(rs.skirt_limits(rs.read(trousers), 8, CLOTH), (0, 0))
        with self.assertRaisesRegex(rs.ShapeError, "no skirt"):
            shape(d=trousers, length=10)

    def test_flare_grows_towards_the_hem(self):
        old, new = shape(flare=60)
        gain = [math.hypot(*new[8 * k][:2]) - math.hypot(*old[8 * k][:2]) for k in range(4)]
        self.assertGreater(gain[0], gain[1])
        self.assertGreater(gain[1], 0)
        self.assertEqual(gain[3], 0, "nothing above the hips")

    def test_shape_of_the_file_kept(self):
        d = dress()
        new = rs.Mover("clothes", rs.checked("clothes", {"fit": 10}), 8, 8, CLOTH).whole(d)
        self.assertEqual(len(new), len(d))
        a, b = rs.read(d), rs.read(new)
        self.assertEqual(a["groups"], b["groups"])
        self.assertEqual([(p["n"], p["uv"]) for p in a["parts"]], [(p["n"], p["uv"]) for p in b["parts"]])
        cc.read_rcol(new, cc.T["GMDC"])   # (reads to its last byte)

    def test_sliders_refused(self):
        for bad in ({"fit": 41}, {"fit": 1.5}, {"fit": True}, {"size": 3}, [1], {"fit": "2"}):
            with self.assertRaises(rs.ShapeError, msg=bad):
                rs.checked("clothes", bad)


@unittest.skipIf(rs is None, "Studio isn't part of this copy")
class Hair(unittest.TestCase):
    HEAD = ((-0.1, -0.1, 1.6), (0.1, 0.1, 1.9))

    def test_length_below_the_ears_and_a_still_hairline(self):
        d = w.mesh("s2t_h_tslocator", [{"name": "hair", "pos": [(0.12, 0, 1.4), (0.12, 0, 1.8), (0.0, 0.1, 1.85), (0.0, -0.12, 1.8)], "norm": [(0, 0, 1.0)] * 4,
                                        "uv": [(0.2, 0.5)] * 4, "faces": [0, 1, 2, 1, 2, 3]}])[4]
        old, new = shape("hair", d, head=self.HEAD, length=50)
        self.assertLess(new[0][2], 1.4 - 0.1)
        self.assertEqual([round(v[2], 5) for v in new[1:]], [1.8, 1.85, 1.8])
        old, new = shape("hair", d, head=self.HEAD, full=20)
        self.assertAlmostEqual(new[3][1], -0.144, places=4)
        self.assertAlmostEqual(new[2][1], 0.1, places=4, msg="the hairline over the face")

    def test_made_in_every_colour_and_checked(self):
        mover = rs.Mover("hair", rs.checked("hair", {"length": 20, "full": 10}), 1, 8, None, self.HEAD)
        got = rs.make_part(th.FakeGame(), "2c17b74a:00000001", mover, "Bea", "ab12")
        rep = cc.check(w.package_bytes(got["resources"]), th.world(got["copied"]))
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(got["parts"], 2)

    def test_clothes_made_the_same_way(self):
        g = th.FakeGame()
        for k, items in g.parts.items():
            g.parts[k] = [(t, n, 8 if n == "outfit" else v) for t, n, v in items]
        mover = rs.Mover("clothes", rs.checked("clothes", {"fit": 10}), 8, 8, None)
        got = rs.make_part(g, "2c17b74a:00000001", mover, "Bea", "ab12")
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), th.world(got["copied"])).ok)
        with self.assertRaisesRegex(rs.ShapeError, "that isn't a piece of clothing"):
            rs.make_part(th.FakeGame(), "2c17b74a:00000001", mover, "Bea", "ab12")
        with self.assertRaises(hs.HairstyleError):
            hs.make(g, "2c17b74a:00000001", None, "Bea", "ab12")   # (the hairstyle maker still takes only hair)


@unittest.skipIf(rs is None, "Studio isn't part of this copy")
class Worn(unittest.TestCase):
    def pair(self, name="earring"):
        return w.mesh("s2t_e_tslocator", [group(name, tube(-0.08, 0.005, [1.70, 1.74], 0.2), tube(0.08, 0.005, [1.70, 1.74], 0.2))])[4]

    def test_earrings_grow_each_on_its_own_ear(self):
        old, new = shape("jewellery", self.pair(), length=100)
        self.assertAlmostEqual(min(v[2] for v in new), 1.66, places=4)
        self.assertAlmostEqual(max(v[2] for v in new), 1.74, places=4)
        old, new = shape("jewellery", self.pair(), size=50)
        for side in (new[:16], new[16:]):
            self.assertAlmostEqual((min(v[0] for v in side) + max(v[0] for v in side)) / 2, math.copysign(0.08, side[0][0]), places=4)
        with self.assertRaisesRegex(rs.ShapeError, "only earrings and necklaces"):
            shape("jewellery", self.pair("ring"), length=10)

    def test_glasses_grow_at_the_front_and_keep_their_arms(self):
        front, arm = tube(0.0, 0.03, [1.75, 1.80], 0.2), ([(0.07, -0.05, 1.78), (0.07, -0.05, 1.785), (0.07, -0.04, 1.78)], [(0, 0, 1.0)] * 3, [(0.2, 0.5)] * 3, [0, 1, 2])
        front = ([(x, y * 0.1 + 0.1, z) for x, y, z in front[0]],) + front[1:]
        old, new = shape("glasses", w.mesh("s2t_g_tslocator", [group("frame", front, arm)])[4], tall=50)
        self.assertGreater(max(v[2] for v in new[:16]) - min(v[2] for v in new[:16]), 0.07)
        self.assertEqual(new[16:], old[16:])

    def test_a_shape_of_its_own_passes_the_checker_without_a_new_material(self):
        game, scenes = ta.FakeGame(), th.FakeGame()
        items, props, refs = game.items()[ta.GLASSES]
        game.refs[ta.GLASSES] = [scenes.cres, scenes.shape] + refs[2:]
        mover = rs.Mover("glasses", rs.checked("glasses", {"size": 10}))
        got = rs.make_worn(game, scenes, ta.GLASSES, mover, "Bea", "ab12")
        wd = ta.world()
        wd.add_copied(got["copied"])
        rep = cc.check(w.package_bytes(got["resources"]), wd)
        self.assertTrue(rep.ok, rep.problems)
        # the game's own model and shape again, and no material of its own: refused, as before
        n = next(k for k, r in enumerate(got["resources"]) if r[0] == cc.T["3IDR"] and r[2] == next(x[2] for x in got["resources"] if x[0] == cc.T["XMOL"]))
        bad = list(got["resources"])
        bad[n] = bad[n][:4] + (w.part_list(ta.FakeGame().refs[ta.GLASSES]),)
        self.assertIn("no material of its own", cc.check(w.package_bytes(bad), wd).problems[0])


@unittest.skipIf(rs is None, "Studio isn't part of this copy")
class Blender(unittest.TestCase):
    def test_a_shape_out_and_back(self):
        d = dress()
        m = rs.read(d)
        text = rs.obj_text(m, "dress")
        with self.assertRaisesRegex(rs.ShapeError, "the same shape"):
            rs.read_obj(text, m, "clothes")
        rows = text.replace("\n", "\r\n").splitlines()
        k = next(i for i, r in enumerate(rows) if r.startswith("v "))
        x, y, z = (float(c) for c in rows[k].split()[1:])
        rows[k] = "v %f %f %f" % (x + 0.1, y, z)
        points = rs.read_obj("\n".join(rows), m, "clothes")
        new = rs.read(rs.Mover("clothes", near=m, points=points).whole(d))
        old = m["parts"][0]["v"][0]
        for a, b in zip(new["parts"][0]["v"][0], (old[0] + 0.1, old[1], old[2])):
            self.assertAlmostEqual(a, b, places=4)
        for a, b in zip(new["parts"][0]["v"][1], m["parts"][0]["v"][1]):
            self.assertAlmostEqual(a, b, places=5)

    def test_the_far_mesh_follows_the_near_one(self):
        m = rs.read(dress())
        points = [[(x, y, z + 0.05) for x, y, z in p["v"]] for p in m["parts"]]
        far = w.mesh("s2t_far_tslocator", [group("body", tube(0.0, 0.15, [0.5, 1.2], 0.2))])[4]
        old, new = rs.read(far), rs.read(rs.Mover("clothes", near=m, points=points).whole(far))
        for a, b in zip(old["parts"][0]["v"], new["parts"][0]["v"]):
            self.assertAlmostEqual(b[2] - a[2], 0.05, places=4)

    def test_files_refused(self):
        m = rs.read(dress())
        text = rs.obj_text(m, "dress")
        lines = text.splitlines()
        k = next(i for i, r in enumerate(lines) if r.startswith("v "))
        for bad, why in ((text.replace("v ", "w "), "with a shape in it"), ("\n".join(lines[:k] + lines[k + 1:]), "points and the game's has"),
                         ("\n".join(lines[:k] + ["v 5 0 0"] + lines[k + 1:]), "at most 60 cm"), ("\n".join(lines[:k] + ["v nan 0 0"] + lines[k + 1:]), "can read"),
                         ("\n".join(lines[:k] + ["v a b c"] + lines[k + 1:]), "can read")):
            with self.assertRaisesRegex(rs.ShapeError, why):
                rs.read_obj(bad, m, "clothes")


@unittest.skipIf(rs is None, "Studio isn't part of this copy")
class CatalogueLists(unittest.TestCase):
    def test_a_shared_list_becomes_the_items_own_four(self):
        """(8.47) one in ten of the game's clothes shares its catalogue list with others, with an empty slot for each one's missing picture."""
        U, S = 0xEB61E4F7, 0x0B8BEA18
        items = [(U, "binidx", 6), (S, "creatorid", "x"), (U, "iconidx", 4), (U, "objectidx", 7), (U, "sortindex", 3), (U, "stringindex", 4), (U, "stringsetidx", 5)]
        refs = [(0, 0, 0, 0), (1, 1, 1, 0), (2, 2, 2, 0), (3, 3, 3, 0), (0, 0, 0, 0), (5, 5, 5, 0), (6, 6, 6, 0), (7, 7, 7, 0), (8, 8, 8, 0)]
        got, mine = rc.catalogue_parts((items, refs), (9, 9, 9, 0))
        self.assertEqual(mine, [(0, 0, 0, 0), (5, 5, 5, 0), (6, 6, 6, 0), (9, 9, 9, 0)])
        p = rc.props_of(got)
        self.assertEqual([p[k] for k in ("iconidx", "stringsetidx", "binidx", "objectidx", "sortindex", "stringindex")], [0, 1, 2, 3, 3, 4])
        got, mine = rc.catalogue_parts(([(t, k, {"binidx": 2, "iconidx": 0, "objectidx": 3, "stringsetidx": 1}.get(k, v)) for t, k, v in items], refs), (9, 9, 9, 0))
        self.assertEqual(mine, refs[:3] + [(9, 9, 9, 0)], "one with a list of its own is kept as it was")


if __name__ == "__main__":
    unittest.main()
