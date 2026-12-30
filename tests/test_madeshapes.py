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

TILES = (0x1111AAAA, 0x2222BBBB, 0x3333CCCC, 0x4444DDDD)
# the bones of the game's wardrobes and dressers, as their meshes keep them: (its turn, and back to where it stands)
BONES = {k: [((0.0, 0.0, 0.0, 1.0), tuple(-c for c in at)) for at in v] for k, v in {
    "wardrobe": ((0, 0, 0), (0, 0, 0), (0.5, 0, 0), (-0.1474, 0.4152, 0.25), (1.1476, 0.4152, 0.2525)),
    "drawers": ((0, 0, 0), (0.5877, 0, 0), (0.5879, 0, 0), (0.4977, 0.424, 1.02))}.items()}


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
        out[k] = dict(v, source=tm.SOURCE, model=tm.MODEL, objds=v.get("objds", 1) if records(k) > 1 else 1, slot="slot_table_std_0" if v.get("slot") else None, hang=None, **({"material": tm.MODEL + "_wood"} if v.get("bones") else {}))
    return out


def records(kind):   # (one a tile, when it has more than one)
    return madeshapes.KINDS[kind].get("objds", 1) - 1 or 1


def scene(kind):
    """test_measured's 3D files, with the game's mesh where a kind has parts that move: only its bones are read."""
    files = tm.scene_files()
    if kind in BONES:
        P, N, U, F = measured._box(0, 0, 0, 0.1, 0.1, 0.1)
        g = {"name": "wood", "pos": P, "norm": N, "uv": U, "faces": F, "bones": [2], "assign": [(0, 255, 255, 255)] * len(P), "weights": [(1.0, 0.0, 0.0)] * len(P)}
        files["gmdc", tm.MODEL + "_root_rot_tslocator_gmdc"] = w.mesh("s2t_game", [g], BONES[kind], click=True)[4]
    return tm.scene_of(files)


def body(kind, base=None, **sizes):
    k = madeshapes.KINDS[kind]
    return {**{f: v[3] for f, v in k["sizes"].items()}, "base": base or list(k["bases"])[0], "price": 150, "top_finish": tm.FINISH, "frame_finish": tm.FRAME_FINISH, **sizes}


def make(kind, ask):
    with mock.patch.dict(measured.KINDS, kinds()):
        return measured.make(objects(records(kind)), scene(kind), kind, ask, "Oak piece", "Mine.", {tm.GUID, *TILES}, {tm.GROUP})


def check(kind, res):
    wld = tm.world(guids=(tm.GUID, *TILES))
    wld.allow_objects(objects(records(kind)), scene(kind))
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

    def test_a_photo_sits_in_the_middle_of_every_kind(self):
        """(2322) in the mesh as it's made, and where the page's drawing is told to put it."""
        import face3d
        from studio import studio_server as studio
        for kind, k in madeshapes.KINDS.items():
            with self.subTest(kind=kind):
                ask = body(kind)
                got = make(kind, dict(ask, top_finish=tm.picture(), frame_finish=tm.picture(2)))
                self.assertTrue(check(kind, got["resources"]).ok)
                mesh = face3d.Mesh(next(r[4] for r in got["resources"] if r[0] == cc_check.T["GMDC"]))
                on = sorted({j for tri in mesh.t[:sum(mesh.group_sizes[:2])] for j in tri})
                mid = measured.middle_of([mesh.v[j] for j in on])
                for j in on:
                    (a, b), (ua, vb) = measured.FACE_WAYS[tuple(round(c) for c in mesh.n[j])]
                    self.assertAlmostEqual(mesh.uv[j][0], 0.5 + ua * (mesh.v[j][a] - mid[a]), places=4)
                    self.assertAlmostEqual(mesh.uv[j][1], 0.5 + vb * (mesh.v[j][b] - mid[b]), places=4)
                with mock.patch.object(studio, "_table_asked"):
                    page = studio.tables_shape(dict(ask, kind=kind, top_finish="photo", frame_finish="photo"))["middle"]
                for p, m in zip(page, mid):
                    self.assertAlmostEqual(p, m, places=4)

    def test_every_kind_can_be_made_as_it_starts(self):
        for kind, k in madeshapes.KINDS.items():   # (8.61: a dining chair started with arms, too narrow for them)
            sizes = [v[3] / 100 for v in k["sizes"].values()]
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

    def test_what_opens_moves_with_the_games_own_bones(self):
        """(28 Dec 2026) A wardrobe's doors and a chest's top drawer: every corner on one bone, the clickable shape on each bone, at every size."""
        for kind in madeshapes.MOVING:
            for pick in (1, 2):
                res = make(kind, body(kind, **{f: v[pick] for f, v in madeshapes.KINDS[kind]["sizes"].items()}))["resources"]
                self.assertTrue(check(kind, res).ok, (kind, pick, check(kind, res).problems))
                b = cc_check.read_rcol(next(r[4] for r in res if r[0] == cc_check.T["GMDC"]), cc_check.T["GMDC"])["block"]
                self.assertEqual([bool(s) for s in b["bone_shapes"]], [n in madeshapes.KINDS[kind]["bones"] for n in range(len(BONES[kind]))])
                self.assertFalse(b["shape"], "the game's have none for the whole")
        # each door, turned about its hinge as the game's own animation does, clears the case; its own numbers say where that is
        tops, case, move = madeshapes.moving(madeshapes.KINDS["wardrobe"], (1.98, 0.84, 2.1, 0.08), "rail")
        for bone, (hx, turn) in {3: (-0.1474, 1), 4: (1.1476, -1)}.items():
            for _, b, (x0, y0, z0, x1, y1, z1) in move:
                if b == bone:
                    xs = [hx - turn * (y - 0.4152) for y in (y0, y1)]
                    ys = [0.4152 + turn * (x - hx) for x in (x0, x1)]
                    for c in tops + case:
                        inside = max(xs) > c[0] + 1e-3 and min(xs) < c[3] - 1e-3 and max(ys) > c[1] + 1e-3 and min(ys) < c[4] - 1e-3 and z1 > c[2] + 1e-3 and z0 < c[5] - 1e-3
                        self.assertFalse(inside, (bone, (x0, y0, z0, x1, y1, z1), c))

    def test_what_the_page_draws_of_one_that_opens(self):
        for kind in madeshapes.MOVING:
            k = madeshapes.KINDS[kind]
            for base in k["bases"]:
                tops, frame = madeshapes.boxes(k, [v[3] / 100 for v in k["sizes"].values()], base, 1.0)
                shown = madeshapes.shut(k, tops, frame)
                self.assertEqual(shown[0], tops, "every door and drawer front")
                self.assertTrue(0 < len(shown[1]) < len(frame), "and not its inside")
                self.assertEqual(max(b[5] for b in shown[1]), max(b[5] for b in frame))
        sofa = madeshapes.KINDS["sofa"]
        got = madeshapes.boxes(sofa, [v[3] / 100 for v in sofa["sizes"].values()], "arms", 1.0)
        self.assertEqual(madeshapes.shut(sofa, *got), got)

    def test_a_moving_piece_put_together_wrongly_is_refused(self):
        res = make("wardrobe", body("wardrobe"))["resources"]
        at = next(n for n, r in enumerate(res) if r[0] == cc_check.T["GMDC"])
        k = kinds()["wardrobe"]
        name = cc_check.read_rcol(res[at][4], cc_check.T["GMDC"])["name"].split("!")[-1][:-len("_gmdc")]
        sizes = [v[3] / 100 for v in k["sizes"].values()]

        def look(change, bones=BONES["wardrobe"]):
            groups = madeshapes.groups(k, sizes, "rail", 1.0, 0.0)
            change(groups)
            bad = [tuple(r) for r in res]
            bad[at] = bad[at][:4] + (w.mesh(name, groups, bones, click=True)[4],)
            return check("wardrobe", bad).problems[:1]
        self.assertEqual(look(lambda g: None), [], "put together as it was")
        self.assertIn("move as the game's do", look(lambda g: None, [(q, (t[0] + 0.1, *t[1:])) for q, t in BONES["wardrobe"]])[0])
        self.assertIn("goes outside its place", look(lambda g: g[0].update(assign=[(1, 255, 255, 255)] * len(g[0]["pos"])))[0])
        self.assertIn("doesn't move as one piece", look(lambda g: g[0].update(assign=[(0, 1, 255, 255)] * len(g[0]["pos"]), weights=[(0.5, 0.5, 0.0)] * len(g[0]["pos"])))[0])
        self.assertIn("moving parts aren't the game's", look(lambda g: [x.update(assign=[(0, 255, 255, 255)] * len(x["pos"])) for x in g[:2]])[0])
        still = {2: [((0, 0, 0), (0, 0.1, 0), (0, 0, 0.1))]}
        self.assertIn("goes outside its place", madeshapes.check_moving("drawers", {**still, 3: still[2]}))
        self.assertIn("nothing to hold", madeshapes.check_moving("drawers", {**still, 3: [((0, 0.4, 1.0), (0.1, 0.4, 1.0), (0, 0.4, 1.1))]}))
        self.assertIn("in the way", madeshapes.check_moving("wardrobe", {2: [((0, 0.45, 1), (0, 0.1, 1), (0, 0, 1))], 3: [], 4: []}))

    def test_the_lot_maker_reads_a_piece_on_several_tiles(self):
        import dbpf
        got = make("sofa", body("sofa"))
        read = lotmade.read(dbpf.Package("", w.package_bytes(got["resources"])))
        self.assertEqual((read["guid"], read["cost"], len(read["objects"])), (got["guid"], 150, 4))
        with mock.patch.dict(measured.KINDS, kinds()):
            games = lotmade.sources([(p[1], p[4]) for p in objects(3) if p[0] == measured.T_OBJD])
        swaps = lotmade.swaps(read, games)
        self.assertEqual(set(swaps), {tm.GUID, *TILES[:3]})
        self.assertEqual(swaps[tm.GUID], got["guid"])
        self.assertEqual(len(set(swaps.values())), 4)
        for kind in ("sofa", *madeshapes.MOVING):   # (one that opens has its clickable shape on its bones)
            self.assertTrue(lotmade.clickable(dbpf.Package("", w.package_bytes(make(kind, body(kind))["resources"]))), kind)


if __name__ == "__main__":
    unittest.main()
