"""(8.47, OUTSTANDING 18) Furniture from its sizes beside the end tables (studio/madeshapes.py): dining tables, a desk, chairs, sofas and a
bookcase, each a copy of the made-up game's table in test_measured, on one tile or several; and the checker's side."""
import struct
import unittest
from unittest import mock
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

import test_measured as tm

try:
    from studio import cc_check, lotmade, madeshapes, measured
    from studio import dbpf_write as w
except ImportError:   # (a copy without Studio)
    madeshapes = None

TILES = (0x1111AAAA, 0x2222BBBB, 0x3333CCCC)


def objd(name, guid, tile):
    d = bytearray(tm.objd(name, guid))
    struct.pack_into("<HH", d, 84, 0x99, tile)   # (its piece's number, and its tile)
    return bytes(d)


def objects(tiles):
    """test_measured's game, its table on several tiles: a record for each, and the whole's, which has the catalogue's name."""
    if tiles == 1:
        return tm.objects()
    out = [(t, g, i, i2, objd(tm.SOURCE, tm.GUID, 0xFFFF) if (t, g) == (measured.T_OBJD, tm.GROUP) else d) for t, g, i, i2, d in tm.objects()]
    return out + [(measured.T_OBJD, tm.GROUP, 0x41B0 + n, 0, objd("%s - %d" % (tm.SOURCE, n), TILES[n], n)) for n in range(tiles)]


def kinds():
    """madeshapes' kinds as copies of the made-up table."""
    out = {}
    for k, v in madeshapes.KINDS.items():
        tiles = v.get("tiles", 1)
        out[k] = dict(v, source=tm.SOURCE, model=tm.MODEL, objds=1 if tiles == 1 else tiles + 1, slot="slot_table_std_0" if v.get("slot") else None, hang=None)
    return out


def body(kind, base=None, **sizes):
    k = madeshapes.KINDS[kind]
    return {**{f: v[3] for f, v in k["sizes"].items()}, "base": base or list(k["bases"])[0], "price": 150, "top_finish": tm.FINISH, "frame_finish": tm.FRAME_FINISH, **sizes}


def make(kind, ask):
    tiles = madeshapes.KINDS[kind].get("tiles", 1)
    with mock.patch.dict(measured.KINDS, kinds()):
        return measured.make(objects(tiles), tm.scene_of(tm.scene_files()), kind, ask, "Oak piece", "Mine.", {tm.GUID, *TILES}, {tm.GROUP})


def check(kind, res):
    tiles = madeshapes.KINDS[kind].get("tiles", 1)
    wld = tm.world(guids=(tm.GUID, *TILES))
    wld.allow_objects(objects(tiles), tm.scene_of(tm.scene_files()))
    with mock.patch.dict(measured.KINDS, kinds()):
        return cc_check.check(w.package_bytes([tuple(r) for r in res]), wld)


@unittest.skipIf(madeshapes is None, "Studio isn't part of this copy")
class MadeShapes(unittest.TestCase):
    def test_every_kind_and_style_passes_the_checker(self):
        for kind, k in madeshapes.KINDS.items():
            for base in k["bases"]:
                ask = body(kind, base, **({"width": 56} if (kind, base) == ("diningchair", "arms") else {}))
                rep = check(kind, make(kind, ask)["resources"])
                self.assertTrue(rep.ok, (kind, base, rep.problems))

    def test_every_kind_can_be_made_as_it_starts(self):
        for kind, k in madeshapes.KINDS.items():   # (8.61: a dining chair started with arms, too narrow for them)
            sizes = [v[3] / (1 if (kind, f) == ("bookcase", "leg") else 100) for f, v in k["sizes"].items()]
            tops, frame = madeshapes.boxes(k, sizes, next(iter(k["bases"])), 0.8)
            self.assertTrue(tops and frame, kind)

    def test_a_guid_of_its_own_for_every_tile(self):
        got = make("sofa", body("sofa"))
        mine = {i: d for t, g, i, i2, d in got["resources"] if t == measured.T_OBJD}
        guids = [measured.guid_of(d) for d in mine.values()]
        self.assertEqual((len(mine), len(set(guids))), (4, 4))
        self.assertFalse(set(guids) & {tm.GUID, *TILES})
        self.assertEqual(measured.guid_of(mine[0x41AB]), got["guid"], "the whole piece's is the one that's recorded")
        prices = {i: measured._words(d)[measured.W_PRICE] for i, d in mine.items()}
        self.assertEqual([prices[i] for i in sorted(prices)], [150, 95, 95, 95], "only the whole's price is changed")
        for d in mine.values():
            self.assertEqual(measured._guid_at(d, measured.W_PROXY), measured.guid_of(d))

    def test_two_tiles_with_one_guid_or_the_games_refused(self):
        res = [list(r) for r in make("dininglong", body("dininglong"))["resources"]]
        tiles = [r for r in res if r[0] == measured.T_OBJD and r[2] != 0x41AB]
        for guid in (measured.guid_of(tiles[1][4]), TILES[0]):
            bad = [list(r) for r in res]
            r = next(r for r in bad if r[0] == measured.T_OBJD and r[2] == tiles[0][2])
            r[4] = measured.new_objd(r[4], "x", guid, 95)
            self.assertIn("GUID", check("dininglong", bad).problems[0])
        bad = [list(r) for r in res]
        r = next(r for r in bad if r[0] == measured.T_OBJD and r[2] == tiles[0][2])
        r[4] = measured.new_objd(r[4], "x", measured.guid_of(r[4]), 50)
        self.assertFalse(check("dininglong", bad).ok, "a tile's price is the game's")

    def test_sizes_and_styles_refused(self):
        for kind, bad, why in (("sofa", {"width": 100}, "width"), ("sofa", {"top": 60}, "back height"), ("bookcase", {"leg": 20}, "shelves must be from 2 to 8$"),
                               ("diningchair", {"base": "arms", "width": 45}, "at least 50 cm"), ("sofa", {"base": "four"}, "base"),
                               ("armchair", {"width": 70, "leg": 25}, "too little room for a Sim"), ("desk", {"depth": True}, "depth")):
            with self.assertRaisesRegex(measured.MeasuredError, why, msg=(kind, bad)):
                make(kind, body(kind, **bad))

    def test_the_checkers_own_look_at_a_shape(self):
        """Read by its numbers alone, whatever made the mesh."""
        box = lambda *b: [tuple(tuple(p) for p in (P[i] for i in F[n:n + 3])) for P, _, _, F in [measured._box(*b)] for n in range(0, len(F), 3)]
        none = {"top": [], "frame": [], "groundshadow": []}
        look = lambda kind, top, hang=0.0: madeshapes.check(kind, dict(none, top=[t for b in top for t in box(*b)]), hang)
        self.assertEqual(look("dininglong", [(-0.4, -0.4, 0, 1.4, 0.4, 0.8)]), "")
        self.assertIn("outside its tiles", look("diningsmall", [(-0.4, -0.4, 0, 1.4, 0.4, 0.8)]))
        self.assertIn("isn't at the height", look("dininglong", [(-0.4, -0.4, 0, 0.6, 0.4, 0.8)]), "no top over its second tile")
        self.assertIn("isn't at the height", look("desk", [(-0.4, -0.4, 0, 1.4, 0.4, 0.7)]))
        seat = (-0.4, -0.4, 0, 0.4, 0.4, 0.46)
        self.assertEqual(look("armchair", [seat, (-0.4, -0.42, 0.46, 0.4, -0.3, 0.9)]), "")
        self.assertIn("clear seat", look("armchair", [seat, (0.1, -0.4, 0.46, 0.4, 0.4, 0.6)]), "an arm over where they sit")
        self.assertIn("clear seat", look("sofa", [(-0.4, -0.4, 0, 1.4, 0.4, 0.46)]), "no seat for the third Sim")
        self.assertEqual(look("diningchair", [(-0.2, -0.2, 0, 0.2, 0.2, 0.16)], 0.3), "", "a shape hanging from 30 cm up")
        self.assertIn("outside its tiles", look("bookcase", [(-0.4, -0.4, 0, 0.4, 0, 2.5)]))

    def test_the_lot_maker_reads_a_piece_on_several_tiles(self):
        import dbpf
        got = make("sofa", body("sofa"))
        read = lotmade.read(dbpf.Package("", w.package_bytes(got["resources"])))
        self.assertEqual((read["guid"], read["cost"], len(read["objects"])), (got["guid"], 150, 4))
        with mock.patch.dict(measured.KINDS, kinds()):
            games = lotmade.sources([(p[1], p[4]) for p in objects(3) if p[0] == measured.T_OBJD])
        swaps = lotmade.swaps(read, games)
        self.assertEqual(set(swaps), {tm.GUID, *TILES})
        self.assertEqual(swaps[tm.GUID], got["guid"])
        self.assertEqual(len(set(swaps.values())), 4)


if __name__ == "__main__":
    unittest.main()
