"""8.47: roof coverings, ground paints and fences in Make for the game (studio/outdoors.py, studio/fences.py) and the checker's own reading of
them (studio/cc_outdoors.py). In memory only, on made-up game items laid out as the game's."""
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_coverings as tc
import test_measured as tm

from studio import cc_check as cc, coverings as co, dbpf_write as w, fences, outdoors as od

ROOF, GROUND, RAIL = 0x51515151, 0x52525252, 0x53535353
MODEL = tm.MODEL + "_root_rot"      # (test_measured's shape names its mesh "<this>_tslocator_gmnd", as a fence's does)
ALL = {tc.WALL, tc.FLOOR, tc.FENCE, tc.OBJECT, ROOF, GROUND, RAIL}


def _entry(t, guid, **own):
    return dict({"name": "Test", "description": "A test.", "guid": guid, "cost": 0, "deprecated": 0, "showincatalog": 1, "version": 2, "nicenessmultiplier": 1.0,
                 "crapscore": 0.0, "resourcerestypeid": t, "resourcegroupid": tc.GAME, "resourceid": 9, "stringsetrestypeid": co.STRINGSET,
                 "stringsetgroupid": tc.GAME, "stringsetid": 123}, **own)


class FakeGame(tc.FakeGame):
    def __init__(self):
        super().__init__()
        roof = od.entry_xml(od.KEYS["roof"], _entry(od.ROOF, ROOF, type="roof", cost=5, texturetop="roof-test", texturetopbump="roof-test-bump", textureunder="roof-test-under",
                                                    textureedges="roof-test-edges", texturetrim="roof-test-trim", mayusebump=0))
        ground = od.entry_xml(od.KEYS["terrain"], _entry(od.GROUND, GROUND, type="terrainPaint", texturetname="terrain-test", soundsuffix="dirt", brushwidth=3))
        fence = od.entry_xml(fences.KEYS, _entry(fences.FENCE, RAIL, type="fence", cost=35, rail=MODEL, diagrail=MODEL, post="", height=1.17, maywalkover=1, posttilespacing=0,
                                                 ishalfwall=0, bearsload=0, noshadow=0, isgreenhouse=0))
        self.entries.update({"%08x" % ROOF: od.entry_props(roof, od.ROOF), "%08x" % GROUND: od.entry_props(ground, od.GROUND), "%08x" % RAIL: fences.entry_props(fence)})
        files = tm.scene_files()
        self.files = files
        self.mats[tm.MODEL + "_wood"] = (0, 0, 0, 0, files[("txmt", tm.MODEL + "_wood_txmt")])
        self.mats[tm.MODEL + "_shadow_alpha"] = (0, 0, 0, 0, files[("txmt", tm.MODEL + "_shadow_alpha_txmt")])

    def texture(self, name, want=1024):
        if name.startswith(("roof-test", "terrain-test", "tablefake_wood")):
            return (16, 16, bytes((120 + k % 40, 90, 60, 255)[j] for k in range(256) for j in range(4)))
        return super().texture(name, want)

    def model(self, name):
        return self.files[("cres", tm.MODEL + "_cres")] if name == MODEL else None

    def linked(self, kind, key):
        return self.files[("shpe", MODEL + "_shpe")] if (kind, key[0]) == ("shpe", cc.T["SHPE"]) else None


def world(game=None, **over):
    out = tc.world(covering_guids=ALL - {tc.OBJECT}, **over)
    out.made_fences = game or FakeGame()
    return out


def made(guid, target=(40, 120, 70), label="Mine", **kw):
    return co.make(FakeGame(), "%08x" % guid, target, label, set(ALL), **kw)


def check(m, change=None, wld=None):
    res = [r for r in (change(r) if change else r for r in m["resources"]) if r]
    return cc.check(w.package_bytes(res), wld or world())


class Outdoors(unittest.TestCase):
    def test_a_roof_and_a_ground_paint(self):
        m = made(ROOF)
        rep = check(m)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(sorted(r["kind"] for r in rep.resources), ["ROOF", "STR#"] + ["TXTR"] * 4)
        p = cc.read_cpf(next(r for r in m["resources"] if r[0] == od.ROOF)[4], "entry")
        self.assertEqual((list(p), p["cost"], p["texturetopbump"]), (list(od.KEYS["roof"]), 5, "roof-test-bump"))
        sizes = [(b["width"], b["height"]) for b in (cc.read_rcol(r[4], r[0])["block"] for r in m["resources"] if r[0] == cc.T["TXTR"])]
        self.assertEqual(sizes, [(512, 512)] + [(64, 64)] * 3)
        self.assertTrue(check(made(ROOF, label="Caf\u00e9 \u0416\u0443\u043a", description="Zo\u00eb\u2019s")).ok, "accents, as walls have")
        for size in (None, (256, 256)):
            m = made(GROUND, size=size)
            rep = check(m)
            self.assertTrue(rep.ok, rep.problems)
            p = cc.read_cpf(next(r for r in m["resources"] if r[0] == od.GROUND)[4], "entry")
            self.assertEqual((p["type"], p["soundsuffix"], p["brushwidth"], p["cost"]), ("terrainPaint", "dirt", 3, 0))
            # (its other picture, laid over it close to: without one the game writes the missing name on the ground, 22 Dec 2026)
            two = {b["name"][-12:]: b["block"] for b in (cc.read_rcol(r[4], r[0]) for r in m["resources"] if r[0] == cc.T["TXTR"])}
            self.assertEqual((len(two), two["_detail_txtr"]["format"], two["_detail_txtr"]["width"]), (2, 5, (size or (512, 512))[0]))
        gone = lambda r: None if r[0] == cc.T["TXTR"] and b"_detail_txtr" in bytes(r[4])[:200] else r
        self.assertFalse(check(m, gone).ok)
        other = lambda r: r[:4] + (bytes(r[4])[:-200] + bytes(8) + bytes(r[4])[-192:],) if gone(r) is None else r
        self.assertIn("isn't its own again", check(m, other).problems[0])
        with self.assertRaises(co.CoveringError):
            made(GROUND, size=(1024, 1024))

    def test_each_goes_into_downloads(self):
        """1590: a ground paint passed its checker and was then refused by the gate for its second picture, so none could be put in the game."""
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "Downloads")
            os.makedirs(dl)
            folder = w.MadeFolder(dl, os.path.join(tmp, "data"), lambda: False)
            for guid, name in ((ROOF, "s2t_roof_mine"), (GROUND, "s2t_ground_mine"), (RAIL, "s2t_fence_mine")):
                folder.save(name, w.package_bytes(made(guid)["resources"]), world(), "the " + name)
            self.assertEqual(len([n for _, _, names in os.walk(dl) for n in names if n.endswith(".package")]), 3)
        # (any other DXT3 picture is still refused)
        raw = w.package_bytes(made(GROUND)["resources"])
        self.assertIn("isn't in DXT1 or DXT5", w.gate_problems(raw, mock.Mock(resources=[]))[0])

    def test_a_roofs_edges_take_its_main_colour(self):
        g = FakeGame()
        px = od._source(g, g.items()["%08x" % ROOF], "texturetop", (512, 512))
        with mock.patch.object(od.w, "texture", side_effect=lambda n, tw, th, f, lv: (cc.T["TXTR"], 0, 0, 0, b"")), \
                mock.patch.object(od.recolour, "painted", side_effect=lambda tw, th, p, r, m: (seen.append(r["colour"]), p)[1]) as _p:
            seen = []
            made(ROOF, (10, 200, 10))
        self.assertEqual(seen, [(10, 200, 10)] + [od._mean(px)] * 3)

    def test_a_fence_keeps_the_games_models(self):
        m = made(RAIL)
        rep = check(m)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(sorted(r["kind"] for r in rep.resources), sorted(["FENCE", "STR#", "TXMT", "TXTR"] + ["CRES", "SHPE"] * 2))
        p = cc.read_cpf(next(r for r in m["resources"] if r[0] == fences.FENCE)[4], "entry")
        self.assertEqual((p["cost"], p["maywalkover"], p["posttilespacing"], p["post"]), (35, 1, 0, ""))
        self.assertAlmostEqual(p["height"], 1.17, 4)
        shape = cc.read_rcol(next(r for r in m["resources"] if r[0] == cc.T["SHPE"])[4], cc.T["SHPE"])["block"]
        names = [cc.read_rcol(r[4], r[0])["name"] for r in m["resources"] if r[0] == cc.T["SHPE"]]
        self.assertTrue(all(n.endswith(("_rail_fence_shpe", "_diagrail_fence_shpe")) for n in names), names)   # (the only name the game draws a fence by)
        self.assertEqual(shape["items"], [MODEL + "_tslocator_gmnd"], "the game's own mesh, not a copy")
        self.assertEqual([(a, b.startswith(w.PREFIX)) for a, b in shape["parts"]], [("groundshadow", False), ("wood", True)])

    def test_previews_and_plans(self):
        g = FakeGame()
        self.assertEqual((co.plan(g, "%08x" % ROOF)["what"], co.plan(g, "%08x" % GROUND)["sizes"]), ("roof", [[256, 256], [512, 512]]))
        self.assertEqual([t["texture"] for t in co.plan(g, "%08x" % RAIL)["textures"]], ["tablefake_wood_base"])
        from studio import paint
        self.assertEqual(fences.previews(g, "%08x" % RAIL, paint.OWN)[0][1], g.texture("tablefake_wood_base"))
        self.assertEqual(co.previews(g, "%08x" % ROOF, (9, 9, 9))[:2], (256, 256))
        with self.assertRaises(co.CoveringError):
            made(RAIL, {"textures": ["keep"]})

    def test_the_checker_refuses(self):
        def cpf(t, **change):
            def go(r):
                if r[0] != t:
                    return r
                p = dict(cc.read_cpf(r[4], "entry"), **change)
                return r[:4] + (od.entry_xml(list(p), p),)
            return go
        for guid, change in ((ROOF, cpf(od.ROOF, cost=90)), (ROOF, cpf(od.ROOF, mayusebump=1)), (ROOF, cpf(od.ROOF, texturetop="roof-test")), (ROOF, cpf(od.ROOF, guid=ROOF)),
                             (ROOF, cpf(od.ROOF, extra="x")), (GROUND, cpf(od.GROUND, brushwidth=9)), (GROUND, cpf(od.GROUND, resourceid=5)),
                             (RAIL, cpf(fences.FENCE, height=9.0)), (RAIL, cpf(fences.FENCE, maywalkover=0)), (RAIL, cpf(fences.FENCE, ishalfwall=1)), (RAIL, cpf(fences.FENCE, guid=RAIL)),
                             (RAIL, lambda r: r[:4] + (r[4][:-1] + bytes([r[4][-1] ^ 1]),) if r[0] == cc.T["CRES"] else r),
                             (RAIL, lambda r: r[:4] + (r[4].replace(b"\x04wood", b"\x04woof", 1),) if r[0] == cc.T["SHPE"] else r),
                             (RAIL, lambda r: r[:4] + (r[4].replace(b"0.2,0.2,0.2", b"0.9,0.2,0.2"),) if r[0] == cc.T["TXMT"] else r),
                             (RAIL, lambda r: None if r[0] == cc.T["TXTR"] else r)):
            with self.subTest(guid=hex(guid)):
                self.assertFalse(check(made(guid), change).ok)
        no_game = tc.world()
        no_game.made_fences = None
        self.assertIn("couldn't be read", check(made(RAIL), wld=no_game).problems[0])
        extra = made(ROOF)
        extra["resources"] = extra["resources"] + [w.texture("s2t_more", 64, 64, 4, [b"\0" * 8] * 4 + [b"\0" * 32, b"\0" * 128, b"\0" * 512, b"\0" * 2048][:3])]
        self.assertFalse(check(extra).ok)

    def test_held_until_their_sitting(self):
        for guid, t in ((ROOF, "ROOF"), (GROUND, "GROUND"), (RAIL, "FENCE")):
            self.assertIn(cc.T[t], cc.MADE)
            self.assertIn(cc.T[t], cc.WAITING_WHAT)


if __name__ == "__main__":
    unittest.main()
