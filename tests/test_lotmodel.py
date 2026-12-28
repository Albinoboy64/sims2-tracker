"""8.44: a made lot's distance model (studio/lotmodel.py): the house as the neighbourhood view draws it, in the game's own
form, worked out again by the checker. Made-up templates only; the game's own form was compared byte for byte on lots the
game wrote (docs/TECHNICAL.md)."""
import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl

import hoodmap
from studio import cc_check, dbpf_write, lotfoundation
from studio import lotmodel as lm
from studio import lots
from studio import lotwalls as lw

OUT, IN = "2cc64250", "ace48517"
COLOURS = {OUT: (200, 40, 30), IN: (30, 60, 200)}


def template(w=40, h=30):
    """tl.built_template with the flat model a real one has."""
    kinds = {k: cc_check.T[k] for k in ("GMDC", "GMND", "SHPE")}
    import ccscan
    return tl.built_template(w, h) + [(t, tl.G) + tuple(ccscan.name_key("imposter_" + k.lower(), t)[1:]) + (b"N007_Lot15!imposter flat",) for k, t in kinds.items()]


def house(parts, storeys=1, roofs=(), x0=14, y0=8, x1=20, y1=13):
    """A room x0-x1 by y0-y1 on each storey, OUT outside and IN inside, with a floor."""
    walls = []
    for lev in range(storeys):
        walls += [((x, y0), (x + 1, y0), OUT, IN, lev) for x in range(x0, x1)] + [((x + 1, y1), (x, y1), OUT, IN, lev) for x in range(x0, x1)]
        walls += [((x0, y + 1), (x0, y), OUT, IN, lev) for y in range(y0, y1)] + [((x1, y), (x1, y + 1), OUT, IN, lev) for y in range(y0, y1)]
    return lw.built_lot(parts, "Maple Corner", "", walls, {(x, y, 0): "8d5b8978" for x in range(x0, x1) for y in range(y0, y1)}, roofs, 0x2CDCC1F8 if roofs else 0)


def paint(kind, g):
    if kind == "wall":
        return [[COLOURS[g]] * lm.PER for _ in range(int(lw.STOREY * lm.PER))]
    return (90, 160, 70) if kind == "floor" else (120, 80, 60)


def read(resources):
    """({group: triangles}, {picture's name: (w, h, rgba)}) as the tracker's own reader of the game's models sees them."""
    mesh, tex = None, {}
    for t, _, _, _, d in resources:
        if t == cc_check.T["GMDC"]:
            mesh = hoodmap._gmdc_parts(d)
        elif t == cc_check.T["TXTR"]:
            tex[d[:d.find(b"_txtr")].rsplit(b"!", 1)[1].decode()] = hoodmap._texture(d)
    return mesh, tex


class LotModel(unittest.TestCase):
    def setUp(self):
        self.parts = template()

    def check(self, resources):
        return cc_check.check_lot(dbpf_write.package_bytes(resources), self.parts)

    def test_each_side_of_each_wall_faces_out_in_its_own_covering(self):
        lot = house(self.parts, 2)
        res = lm.add(lot["resources"], paint)
        rep = self.check(res)
        self.assertTrue(rep.ok, rep.problems)
        mesh, tex = read(res)
        seen = set()
        for name, tris in mesh.items():
            if not name.startswith("walls_"):
                continue
            w, h, px = tex[name]
            for a, b, c in tris:
                n = lm._normal(a[0], b[0], c[0])
                x, y = (sum(v[0][i] for v in (a, b, c)) / 3 for i in (0, 1))
                u, v = (sum(p[1][i] for p in (a, b, c)) / 3 for i in (0, 1))
                k = 4 * (int(v * h) * w + int(u * w))
                outside = (n[0] * (x - 17) + n[1] * (y - 10.5)) > 0
                light = lm.INSIDE if not outside else lm.SUN if n[0] < -0.5 or n[1] < -0.5 else lm.SHADE   # (the sun is over the low corner)
                self.assertEqual(tuple(px[k:k + 3]), lm._times(COLOURS[OUT if outside else IN], light), (name, n, (x, y)))
                seen.add((round(n[0]), round(n[1]), outside, round(max(p[0][2] for p in (a, b, c)))))
        self.assertEqual(len(seen), 16, "four walls, two sides, two storeys")

    def test_roofs_floors_and_ground(self):
        for shape, covered in (("hipped", 6), ("gable", 4), ("tall", 4)):
            lot = house(self.parts, 1, [((14, 8), (20, 13), shape)])
            res = lm.add(lot["resources"], paint)
            rep = self.check(res)
            self.assertTrue(rep.ok, rep.problems)
            mesh, tex = read(res)
            self.assertEqual(len(mesh["rooves_0"]), covered, shape)
            for tri in mesh["rooves_0"]:
                self.assertGreater(lm._normal(*(p[0] for p in tri))[2], 0.5, "roofs face up")
            ends = [t for k, v in mesh.items() if k.startswith("walls_") for t in v if max(p[0][2] for p in t) > 3.01]
            self.assertEqual(bool(ends), shape != "hipped", "a gable's ends are filled")
            at = lambda name, x, y: tuple(tex[name][2][4 * ((127 - 2 * y) * 128 + 2 * x):][:4])
            self.assertEqual((at("terrain", 16, 10), at("terrain", 30, 20)), (lm._times((90, 160, 70), lm.FLOOR) + (255,), (0, 0, 0, 0)))
            for tri in mesh["rooves_0"]:   # (each slope drawn in its own light)
                n, (x, y) = lm._normal(*(p[0] for p in tri)), (sum(p[0][i] for p in tri) / 3 for i in (0, 1))
                self.assertEqual(at("roofs", int(x), int(y)), lm._times((120, 80, 60), lm.ROOF_SUN if min(n[:2]) < -0.5 else lm.ROOF_SHADE) + (255,), (shape, n))
            self.assertEqual((at("terrainLmap", 12, 6), at("terrainLmap", 21, 14), at("terrainLmap", 30, 6)), (lm.LIT + (255,), lm.SHADOW + (255,), lm.LIT + (255,)))
            ground = {p[0][:2] for t in mesh["terrain"] for p in t}
            self.assertEqual(ground, {(10.0 * i, 10.0 * j) for i in range(1, 5) for j in range(4)}, "the street's strip left out")

    def flat(self, resources):
        return lm.read({tuple(r[:4]): r[4] for r in resources})["flat"]

    def test_a_house_without_a_roof_has_a_flat_top(self):
        """(22 Dec 2026) the game draws nothing of a lot whose model has no roof piece, so a roofless house gets a flat one."""
        lot = house(self.parts)
        res = lm.add(lot["resources"], paint)
        rep = self.check(res)
        self.assertTrue(rep.ok, rep.problems)
        mesh, tex = read(res)
        self.assertIn("roofs", tex)
        base = lm.read({tuple(r[:4]): r[4] for r in lot["resources"]})["runs"][0]["z0"]
        self.assertEqual({round(p[0][2] - base, 3) for t in mesh["rooves_0"] for p in t}, {lw.STOREY})
        self.assertEqual({(p[0][0], p[0][1]) for t in mesh["rooves_0"] for p in t}, {(x, y) for x in range(14, 21) for y in (8, 13)})
        self.assertTrue(all(lm._normal(*(p[0] for p in t))[2] > 0.99 for t in mesh["rooves_0"]), "facing up")

    def test_a_flat_top_only_where_no_roof_is(self):
        self.assertEqual(self.flat(house(self.parts, 1, [((14, 8), (20, 13), "gable")])["resources"]), [])
        half = self.flat(house(self.parts, 1, [((14, 8), (17, 13), "gable")])["resources"])
        self.assertEqual([r[:3] for r in half], [[x, 8, 13] for x in (17, 18, 19)])

    def test_a_terrace_and_a_porch(self):
        """Upstairs floor with no room shows in its own colour; a porch on a foundation has no slab over it."""
        walls = [(a, b, OUT, IN, 0) for a, b in lw.room_walls(14, 8, 20, 13)]
        floors = {(x, y, lev): "8d5b8978" for lev in (0, 1) for x in range(14, 20) for y in range(8, 13)}
        got = self.flat(lw.built_lot(self.parts, "Terrace", "", walls, floors)["resources"])
        self.assertEqual({r[4] for r in got}, {"8d5b8978"})
        floors = {(x, y, 0): "8d5b8978" for x in range(12, 20) for y in range(8, 13)}
        got = self.flat(lw.built_lot(self.parts, "Porch", "", walls, floors, foundation=lotfoundation.BRICK)["resources"])
        self.assertEqual({r[0] for r in got}, set(range(14, 20)), "the room's own top, and nothing over the porch")

    def test_the_roof_is_the_lot_makers_own(self):
        from studio import studio_server
        for box in ((0, 6, 0, 4), (0, 4, 0, 6), (0, 5, 0, 5)):
            for shape in lw.ROOF_SHAPES:
                key = lambda faces: sorted((c, sorted(tuple(round(v, 4) for v in p) for p in f)) for c, f in faces)
                self.assertEqual(key(lm.roof_faces(*box, 3.0, shape)), key(studio_server.roof_faces(*box, 3.0, shape)), (box, shape))

    def test_doors_and_windows_show(self):
        lot = house(self.parts)
        res = lm.add(lot["resources"], paint, [(16, 8, False, 0, "door"), (14, 10, True, 0, "window")])
        self.assertTrue(self.check(res).ok)
        _, tex = read(res)
        px = b"".join(t[2] for n, t in tex.items() if n.startswith("walls_"))
        found = {tuple(px[k:k + 3]) for k in range(0, len(px), 4)}
        self.assertLessEqual({lm._times(c, lm.SUN) for c in (lm.WOOD, lm.GLASS, lm.FRAME)}, found)

    def test_an_unreadable_covering_is_plain(self):
        res = lm.add(house(self.parts)["resources"], lambda kind, g: None)
        self.assertTrue(self.check(res).ok)

    def test_nothing_built_keeps_the_games_own(self):
        lot = lots.empty_lot(self.parts, "Maple Corner")
        self.assertEqual(lm.add(lot["resources"], paint), lot["resources"])

    def test_the_same_lot_gives_the_same_bytes_and_another_a_name_of_its_own(self):
        a, b, c = (lm.add(house(self.parts, x1=x)["resources"], paint) for x in (20, 20, 19))
        self.assertEqual(a, b)
        tag = lambda res: lm.TAG.search(next(r[4] for r in res if r[0] == cc_check.T["GMDC"])).group()
        self.assertNotEqual(tag(a), tag(c))

    def test_the_checker_refuses_any_other_model(self):
        good = lm.add(house(self.parts)["resources"], paint)
        T = cc_check.T

        def swap(t, change):
            return [r[:4] + (change(r[4]),) if r[0] == T[t] else r for r in good]
        flip = lambda at: lambda d: d[:at] + bytes([d[at] ^ 1]) + d[at + 1:]
        for t in ("GMDC", "GMND", "SHPE", "CRES", "TXMT"):
            for at in (-1, 70, -30):
                self.assertFalse(self.check(swap(t, lambda d, at=at: flip(at % len(d))(d))).ok, (t, at))
        self.assertFalse(self.check(swap("TXTR", lambda d: d[:-9])).ok, "a picture cut short")
        self.assertFalse(self.check(swap("TXTR", flip(40))).ok, "a picture's header")
        self.assertFalse(self.check([r for r in good if r[0] != T["CRES"]]).ok, "a part missing")
        self.assertFalse(self.check(good + [(T["TXTR"], tl.G, 5, 5, b"more")]).ok, "a part more")
        other = lm.add(house(self.parts, x1=19)["resources"], paint)
        mixed = [r for r in good if r[0] not in lm.KINDS()] + [r for r in other if r[0] in lm.KINDS()]
        self.assertFalse(self.check(mixed).ok, "another house's model")

    def test_a_big_house_has_smaller_wall_pictures(self):
        """(128) Four full storeys were refused: more pages of wall pictures than the game's own houses ever have. This is the size of
        the house tried in the game on 27 Dec 2026: 16 rooms of 6 by 6 on each storey, 960 tiles of wall."""
        walls = [((x, y), (x + 1, y), IN, IN, lev) for lev in range(4) for x in range(13, 37) for y in range(3, 28, 6)]
        walls += [((x, y), (x, y + 1), IN, IN, lev) for lev in range(4) for x in range(13, 38, 6) for y in range(3, 27)]
        self.assertEqual(len(walls), 960)
        floors = {(x, y, lev): "8d5b8978" for lev in range(4) for x in range(13, 37) for y in range(3, 27)}
        plain = lw.built_lot(self.parts, "Big house", "", walls, floors)["resources"]
        cells = lm.layout(lm.read({r[:4]: r[4] for r in plain}))
        self.assertEqual({c["per"] for c in cells if "run" in c}, {4})
        self.assertEqual(max(c["page"] for c in cells) + 1, lm.PAGES_TRIED)
        res = lm.add(plain, paint)
        rep = self.check(res)
        self.assertTrue(rep.ok, rep.problems)
        small = lm.layout(lm.read({r[:4]: r[4] for r in house(self.parts, storeys=2)["resources"]}))
        self.assertEqual({c["per"] for c in small if "run" in c}, {8}, "any other house's are as they were")
        # (1253: the same house on a foundation hasn't been tried in the game; one that fits at full size has)
        with self.assertRaisesRegex(lots.LotError, "on a foundation"):
            lm.add(lw.built_lot(self.parts, "Big house", "", walls, floors, foundation=lotfoundation.BRICK)["resources"], paint)
        low = [w for w in walls if w[-1] < 1]
        few = lm.layout(lm.read({r[:4]: r[4] for r in lw.built_lot(self.parts, "Low", "", low, {k: v for k, v in floors.items() if not k[2]}, foundation=lotfoundation.BRICK)["resources"]}))
        self.assertEqual({c["per"] for c in few if "run" in c}, {8})
        # (1291: three storeys of it haven't been tried in the game either; two fit at full size)
        up_to = lambda n: lm.read({r[:4]: r[4] for r in lw.built_lot(self.parts, "Part", "", [w for w in walls if w[-1] < n], {k: v for k, v in floors.items() if k[2] < n})["resources"]})   # noqa: E731
        with self.assertRaisesRegex(lm.Untried, "hasn't been tried in the game yet. Take some walls out"):
            lm.layout(up_to(3))
        self.assertEqual({c["per"] for c in lm.layout(up_to(2)) if "run" in c}, {8})
        # (one made by 8.88, which let it in, isn't called damaged)
        made = dbpf_write.package_bytes(res)
        with mock.patch.object(lm, "PAGES_TRIED", 7):
            rep = cc_check.check_lot(made, self.parts)
        self.assertFalse(rep.ok)
        self.assertRegex(" ".join(map(str, rep.problems)), "This lot can't go in the game: it has too many walls")
        self.assertNotIn("Take some walls out", " ".join(map(str, rep.problems)))   # (1292: which can't be done to a made file)

    def test_big_houses_nobody_tried_are_refused(self):
        """(1291) At half the size, only four storeys with no more wall than the house tried in the game."""
        def rooms(n, size, storeys):   # (rooms with a tile between them, so each has walls of its own)
            spots = [(12 + (size + 1) * i, 2 + (size + 1) * j) for j in range(26 // (size + 1)) for i in range(26 // (size + 1))][:n]
            self.assertEqual(len(spots), n)
            walls = []
            for lev in range(storeys):
                for x0, y0 in spots:
                    x1, y1 = x0 + size, y0 + size
                    walls += [((x, y0), (x + 1, y0), OUT, IN, lev) for x in range(x0, x1)] + [((x + 1, y1), (x, y1), OUT, IN, lev) for x in range(x0, x1)]
                    walls += [((x0, y + 1), (x0, y), OUT, IN, lev) for y in range(y0, y1)] + [((x1, y), (x1, y + 1), OUT, IN, lev) for y in range(y0, y1)]
            floors = {(x, y, lev): "8d5b8978" for lev in range(storeys) for a, b in spots for x in range(a, a + size) for y in range(b, b + size)}
            return lm.read({r[:4]: r[4] for r in lw.built_lot(self.parts, "Rooms", "", walls, floors)["resources"]})
        for what, sight in (("two storeys of 36 small rooms", rooms(36, 3, 2)), ("three storeys", rooms(16, 5, 3)), ("four larger storeys", rooms(16, 5, 4))):
            with self.subTest(what):
                self.assertGreater(lm._packed(sight, 8)[1], lm.PAGES_MOST)
                self.assertLessEqual(lm._packed(sight, 4)[1], lm.PAGES_MOST, "8.88 let it in")
                self.assertRaises(lm.Untried, lm.layout, sight)
        self.assertEqual({c["per"] for c in lm.layout(rooms(16, 5, 2)) if "run" in c}, {8})
        # (1321, 1409: as many pages, but more wall than was tried, or two big storeys with a room on top)
        low, small = rooms(36, 3, 2), rooms(1, 3, 4)
        topped = {**low, "runs": low["runs"] + [r for r in small["runs"] if r["level"] > 1]}
        four = rooms(11, 5, 4)
        self.assertLessEqual(lm._packed(topped, 4)[1], lm.PAGES_TRIED, "8.89 let it in")
        self.assertRaises(lm.Untried, lm.layout, topped)
        self.assertLessEqual(sum(len(r["right"]) for r in four["runs"]), lm.WALLS_TRIED)
        with mock.patch.object(lm, "WALLS_TRIED", 879):
            self.assertRaises(lm.Untried, lm.layout, four)
        # (1410: the house tried in the game, with a roof on it: the gables' ends made it too much, and it said to take walls out)
        with mock.patch.object(lm, "PAGES_TRIED", lm._packed(four, 4)[1]):
            roofed = lambda shape: {**four, "roofs": [(12 + 6 * i, 17 + 6 * i, 2 + 6 * j, 7 + 6 * j, 12.0, shape, None) for i in range(4) for j in range(3)] * 6}   # noqa: E731
            with self.assertRaisesRegex(lm.Untried, "upright sides or ends.*Hipped"):
                lm.layout(roofed("gable"))
        # (1452: a gable that does fit wasn't on the house tried either; nor were storeys unlike each other)
        few = lambda shape: {**four, "roofs": [(12, 17, 2, 7, 12.0, shape, None)]}   # noqa: E731
        self.assertLessEqual(lm._packed(few("gable"), 4)[1], lm.PAGES_TRIED, "8.92 let it in")
        with self.assertRaisesRegex(lm.Untried, "upright sides or ends.*Hipped"):
            lm.layout(few("gable"))
        self.assertEqual({c["per"] for c in lm.layout(few("mansard")) if "run" in c}, {4})
        with mock.patch.object(lm, "PAGES_TRIED", lm._packed(four, 4)[1]):
            self.assertEqual({c["per"] for c in lm.layout(roofed("mansard")) if "run" in c}, {4})
        uneven = {**four, "runs": [r for r in four["runs"] if r["level"] < 3] + [r for r in four["runs"] if r["level"] == 3][8:]}
        with mock.patch.object(lm, "PAGES_MOST", lm.PAGES_TRIED), self.assertRaisesRegex(lm.Untried, "its storeys have different amounts of wall.*Make them alike"):
            lm.layout(uneven)
        self.assertEqual({c["per"] for c in lm.layout(rooms(11, 5, 4)) if "run" in c}, {4}, "four storeys, a little smaller than the one tried")

    def test_a_very_big_house_says_so(self):
        cells = {"runs": [], "roofs": [], "floors": {}, "size": (60, 60)}
        cells["runs"] = [{"a": (12, y), "b": (27, y), "z0": 0.0, "z1": 0.0, "level": 0, "up": False, "right": [OUT] * 15, "left": [IN] * 15, "in right": [False] * 15, "in left": [True] * 15, "h": 3.0} for y in range(1000)]
        with self.assertRaisesRegex(lots.LotError, "too many walls"):
            lm.layout(cells)
        # (1253: walls that would only fit at a quarter of the size, which hasn't been tried in the game)
        cells["runs"] = cells["runs"][:400]
        self.assertLessEqual(lm._packed(cells, 2)[1], lm.PAGES_MOST)
        self.assertGreater(lm._packed(cells, 4)[1], lm.PAGES_MOST)
        with self.assertRaisesRegex(lots.LotError, "too many walls"):
            lm.layout(cells)

    def test_it_goes_in_the_lot_bin(self):
        """The writer's rules for pictures (small copies, DXT) hold for everything but the model's own, checked on their own."""
        with tempfile.TemporaryDirectory() as tmp:
            game = os.path.join(tmp, "game")
            os.makedirs(os.path.join(game, "Downloads"))
            os.makedirs(os.path.join(game, "LotCatalog"))
            made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(tmp, "data"), lambda: False)
            raw = dbpf_write.package_bytes(lm.add(house(self.parts)["resources"], paint))
            rec = made.save(None, raw, self.parts, what="Maple Corner", place="lotcatalog", kind="lot")
            with open(os.path.join(game, "LotCatalog", rec["file"]), "rb") as f:
                self.assertEqual(f.read(), raw)

    def test_the_node_and_model_are_the_games_own_form(self):
        """(Sitting, 22 Dec 2026) both were first written in the hairstyles' form, which has names and a list a lot's own
        doesn't. The game's bytes, from a lot it wrote (its one shape kept of the model's three children)."""
        node = ("0100ffff01000000ffffffff9eb81fff397ddb3a87864fac010000008c83a37b0d6347656f6d657472794e6f64658c83a37b0c00000010634f626a65637447726170684e6f"
                "6465000000000400000000000000000b6353475265736f757263650000000002000000184e3030325f4c6f74363921696d706f737465725f676d6e6400010100000000")
        self.assertEqual(lm.node_bytes("N002_Lot69!imposter_gmnd", (0xFFFFFFFF, 0xFF1FB89E, 0x3ADB7D39)).hex(), node)
        got = lm.model_bytes("N002_Lot69!imposter_cres", (0xFFFFFFFF, 0xFFDAEFDD, 0xF873F50C)).hex()
        root = ("0d635265736f757263654e6f646533c919e507000000010b6353475265736f757263650000000002000000184e3030325f4c6f74363921696d706f737465725f63726573"
                "1463436f6d706f736974696f6e547265654e6f6465000000000b00000010634f626a65637447726170684e6f64650000000004000000000000000001000000010001000000"
                "0000000000")
        shape = ("0d6353686170655265664e6f646517552465150000000f6352656e64657261626c654e6f646500000000050000000c63426f756e6465644e6f64650000000005000000"
                 "0e635472616e73666f726d4e6f646562642465070000001463436f6d706f736974696f6e547265654e6f6465000000000b00000010634f626a65637447726170684e6f"
                 "646500000000040000000000000000000000000000000000000000000000000000000000000000000000000000803fffffff7f0100010000000950726163746963616c"
                 "000000000101000000010100000000000000000000000000000000ffffffff")
        self.assertEqual(got[-len(root + shape):], root + shape)

    def test_heights_follow_the_ground(self):
        parts = tl.built_template(bumps={(x, y): 0.5 for x in range(41) for y in range(31)}) + template()[-3:]
        res = lm.add(house(parts)["resources"], paint)
        z = [p[0][2] for k, v in read(res)[0].items() if k.startswith("walls_") for t in v for p in t]
        self.assertEqual((min(z), max(z)), (0.5, 3.5))


if __name__ == "__main__":
    unittest.main()
