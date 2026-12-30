"""Make for the game (Phase 4b): new colours of the game's glasses and jewellery (studio/accessories.py) and the
checker's rules for them (cc_check.check_xmol). In memory only: a stand-in for the game's mesh overlays, materials,
catalogue entries and textures, nothing read from a real install. Skipped where the studio folder isn't present."""
import unittest

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import accessories as ac
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import recolour as rc
except ImportError:
    ac = None

U, S, F = 0xEB61E4F7, 0x0B8BEA18, 0xABC78708
SKIN, MAT, CAT, ICON = 0x2C17B74A, 0x1C0532FA, 0x7F9C49C4, 0x499DB772
GLASSES, RING = "2c17b74a:8ce34ee2", "2c17b74a:70ffab0c"
ZERO = "00000000-0000-0000-0000-000000000000"


def xmol(name, subsets, extra=()):
    """One of the game's mesh overlays (the base game's form: subtype 5, no outfit), overrides from slot 4 on."""
    out = [(U, "age", 24), (U, "bin", 15), (U, "category", 807), (S, "creator", ZERO),
           (S, "family", "8d531d03-6250-4d90-92e3-%012x" % (hash(name) & 0xFFFFFFFFFFFF)), (U, "flags", 8), (U, "gender", 1),
           (F, "genetic", 0.0), (S, "hairtone", ZERO), (U, "maskresourcekeyidx", 2), (U, "maskshapekeyidx", 3), (S, "name", name),
           (U, "numoverrides", len(subsets))]
    for k, sub in enumerate(subsets):
        out += [(U, "override%dresourcekeyidx" % k, 4 + k), (U, "override%dshape" % k, 0), (S, "override%dsubset" % k, sub)]
    return out + [(U, "resourcekeyidx", 0), (U, "shapekeyidx", 1), (S, "skintone", ZERO), (U, "species", 1), (U, "subtype", 5),
                  (S, "type", "meshoverlay")] + list(extra)


class FakeGame:
    def __init__(self, size=16):
        self.over = {GLASSES: xmol("afaccessoryeyeglassesnoframe_black", ["frame", "lens"], extra=[(U, "product", 1), (U, "version", 2)]),
                     RING: xmol("afacclring_silver", ["ring"])}
        model = [(cc.T["CRES"], MAT, 0xFF4B253C, 0x085B1E27), (cc.T["SHPE"], MAT, 0xFF536241, 0x7A71ADF4), (0, 0, 0, 0),
                 (cc.T["SHPE"], MAT, 0xFFC00FDF, 0x8C81373E)]
        self.refs = {GLASSES: model + [(cc.T["TXMT"], MAT, 0xFF8F25EE, 0xEB79FE77), (cc.T["TXMT"], MAT, 0xFF9E1F3A, 0x5801C2F2)],
                     RING: model + [(cc.T["TXMT"], MAT, 0xFF0000AA, 0)]}
        self.mats = {}
        for inst, kind, props, texs in ((0xFF8F25EE, "SimStandardMaterial", [("stdMatBaseTextureName", "uuaccessoryeyeglasses-black")], ["uuaccessoryeyeglasses-black"]),
                                        (0xFF9E1F3A, "StandardMaterial", [("stdMatEnvCubeMode", "reflection"), ("stdMatEnvCubeTextureName", "reflectionglass-envcube")], ["reflectionglass-envcube"]),
                                        (0xFF0000AA, "SimStandardMaterial", [("stdMatEnvCubeMode", "reflection"), ("stdMatEnvCubeTextureName", "reflectionsilver-envcube")], ["reflectionsilver-envcube"])):
            m = w.material("s2t_m%x" % inst, kind, props, texs)
            self.mats[inst] = cc.read_rcol(m[4], cc.T["TXMT"])["block"]
        self.cat = {GLASSES: ([(U, "binidx", 1), (S, "creatorid", ZERO), (U, "iconidx", 3), (U, "objectidx", 2), (U, "sortindex", 4),
                               (U, "stringindex", 3), (U, "stringsetidx", 0)],
                              [(cc.T["STR#"], CAT, 7, 0), (cc.T["COLL"], CAT, 0xACD8E7B1, 0), (cc.T["XMOL"], SKIN, 0x8CE34EE2, 0),
                               (cc.T["IMG"], ICON, 0xCA2A0400, 0)]),
                    RING: ([(U, "binidx", 1), (S, "creatorid", ZERO), (U, "iconidx", 3), (U, "objectidx", 2), (U, "sortindex", 5),
                            (U, "stringindex", 4), (U, "stringsetidx", 0)],
                           [(cc.T["STR#"], CAT, 7, 0), (cc.T["COLL"], CAT, 0xACD8E7B1, 0), (cc.T["XMOL"], SKIN, 0x70FFAB0C, 0), (0, 0, 0, 0)])}
        px = bytearray()
        for k in range(size * size):
            v = 30 + (k * 7) % 200
            px += bytes((v, v, v, 0 if k % 3 == 0 else 255))
        self.px = (size, size, bytes(px))

    def items(self):
        return {k: (it, rc.props_of(it), self.refs[k]) for k, it in self.over.items() if ac.kind_of(rc.props_of(it))}

    def item(self, key):
        return self.items().get(key)

    def material(self, ref):
        return self.mats.get(ref[2])

    def catalogue(self, key):
        return self.cat.get(key)

    def texture(self, name, want=1024):
        return self.px if name.startswith("uuaccessory") else None


GAME_KEYS = {(cc.T["STR#"], CAT, 7, 0), (cc.T["COLL"], CAT, 0xACD8E7B1, 0), (cc.T["IMG"], ICON, 0xCA2A0400, 0),
             (cc.T["XMOL"], SKIN, 0x8CE34EE2, 0), (cc.T["CRES"], MAT, 0xFF4B253C, 0x085B1E27), (cc.T["SHPE"], MAT, 0xFF536241, 0x7A71ADF4),
             (cc.T["SHPE"], MAT, 0xFFC00FDF, 0x8C81373E), (cc.T["TXMT"], MAT, 0xFF9E1F3A, 0x5801C2F2),
             (cc.T["TXMT"], MAT, 0xFF8F25EE, 0xEB79FE77)} if ac else set()


def world():
    return cc.World(game=GAME_KEYS, game_groups={SKIN, MAT, CAT, ICON}, downloads={})


def make(key=GLASSES, target=(200, 50, 40), **kw):
    return ac.make(FakeGame(), key, target, "Bea", **kw)


@unittest.skipIf(ac is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def test_passes_the_checker_and_keeps_the_lens(self):
        got = make()
        kinds = [r[0] for r in got["resources"]]
        self.assertEqual(sorted(cc.NAMES[t] for t in kinds), ["3IDR", "3IDR", "BINX", "TXMT", "TXTR", "XMOL"])
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)
        xm = next(r for r in got["resources"] if r[0] == cc.T["XMOL"])
        idr = cc.read_idr(next(r for r in got["resources"] if r[0] == cc.T["3IDR"] and r[2] == xm[2])[4])
        game = FakeGame().refs[GLASSES]
        self.assertEqual([tuple(x) for x in idr[:4]], game[:4], "the game's model, shape and empty slot")
        self.assertEqual(tuple(idr[5]), game[5], "the lens keeps the game's material")
        self.assertNotEqual(tuple(idr[4]), game[4], "the frame has its own")
        self.assertEqual(make()["resources"], got["resources"], "the same every time")
        self.assertEqual(got["what"], "glasses")

    def test_offered_to_photo_sims_by_the_frame_it_was_made_from(self):
        """(P3, 30 Dec 2026) a made pair is known by the game's own model, which it keeps: for the same frame, ages and sex, and no other."""
        import os
        import tempfile
        import types
        import ccscan
        from studio import studio_server as ss
        crest = ccscan.name_key("afaccessoryeyeglassesnoframe_cres", cc.T["CRES"])
        game = FakeGame()
        game.refs[GLASSES][0] = (cc.T["CRES"], MAT) + tuple(crest[1:])
        with tempfile.TemporaryDirectory() as tmp:
            raw = w.package_bytes(ac.make(game, GLASSES, (200, 50, 40), "Bea")["resources"])
            paths = []
            for folder, name in ((cc.MADE_DIR, "Sims 2 Tracker Bea glasses.package"), ("Someone's", "Sims 2 Tracker Ann glasses.package"), (cc.MADE_DIR, "broken.package")):
                os.makedirs(os.path.join(tmp, folder), exist_ok=True)
                paths.append(os.path.join(tmp, folder, name))
                with open(paths[-1], "wb") as f:
                    f.write(raw if "broken" not in name else b"not a package")
            planner = types.SimpleNamespace(install=types.SimpleNamespace(idx={"pkgs": ["game.package"] + paths, "cc_from": 1, "tex": {}}), _texname=lambda n: n.split("!")[-1])
            found = ss.made_accessories(planner)
            (fam, x), = found.items()
            self.assertEqual(x["family"], fam, "2337: read by worn.item, when they go into the game")
            self.assertEqual((x["name"], x["menu"], x["look"], x["at"]), ("Bea", "glasses", "eyeglassesnoframe_black", ["3f", "4f"]))
            self.assertEqual((list(x["mats"]), x["tex"]["frame"].startswith("s2t_bea")), (["frame"], True))
            spec = {"sex": "f", "acc": {"glasses": "eyeglassesnoframe_black"}, "macc": {"glasses": fam}}
            self.assertEqual(ss.made_worn(planner, spec, 3), {"glasses": x})
            for other in ({**spec, "sex": "m"}, {**spec, "acc": {"glasses": "eyeglassesthickrims"}}, {**spec, "macc": {"glasses": fam[:-1] + "x"}}, {**spec, "macc": {}}):
                self.assertEqual(ss.made_worn(planner, other, 3), {}, other)
            self.assertEqual(ss.made_worn(planner, spec, 1), {}, "a child's are another model")

    def test_the_overlay_keeps_the_games_values(self):
        got = make()
        p = rc.props_of(rc.cpf_items(next(r for r in got["resources"] if r[0] == cc.T["XMOL"])[4]))
        game = rc.props_of(FakeGame().over[GLASSES])
        self.assertNotIn("product", p)
        self.assertEqual({k: v for k, v in p.items() if k not in ("name", "family")},
                         {k: v for k, v in game.items() if k not in ("name", "family", "product", "version")})
        self.assertNotEqual(p["family"], game["family"])
        self.assertTrue(p["name"].startswith("s2t_bea_"))

    def test_metal_coloured_by_reflection_isnt_made(self):
        with self.assertRaises(ac.AccessoryError):
            make(RING)

    def test_holiday_shop_items_arent_offered(self):
        # (Sitting A, 16 Dec) a colour of Bon Voyage's fan earring (only sold on holiday) wasn't in Create-a-Sim
        g = FakeGame()
        self.assertIsNotNone(ac.plan(g, GLASSES))
        g.collections = lambda: {(CAT, 0xACD8E7B1): ("cosmetics", (cc.T["STR#"], CAT, 9, 0), ["EP6 - Far East", "fan"])}
        with self.assertRaisesRegex(ac.AccessoryError, "holiday"):
            ac.plan(g, GLASSES)
        g.collections = lambda: {(CAT, 0xACD8E7B1): ("cosmetics", (cc.T["STR#"], CAT, 9, 0), ["EP6 - Non Vacation"])}
        self.assertIsNotNone(ac.plan(g, GLASSES))

    def test_switched_on_after_its_game_test(self):
        """(8.06) Made glasses (Sitting A) and a made earring (the short sitting, 16 Dec 2026) were listed first with a
        star in the Legacy copy's Create-a-Sim and worn right, so they're saved now."""
        from studio import studio_server as ss
        self.assertTrue(ss.ACCESSORIES_IN_GAME)
        self.assertNotIn(cc.T["XMOL"], cc.AWAITING_GAME_TEST)


@unittest.skipIf(ac is None, "Studio isn't part of this copy")
class Checker(unittest.TestCase):
    def _with(self, change):
        got = make()
        res = []
        for r in got["resources"]:
            if r[0] == cc.T["XMOL"]:
                items = [(t, k, change.get(k, v)) for t, k, v in rc.cpf_items(r[4])]
                r = r[:4] + (rc.cpf_bytes(items),)
            res.append(r)
        return cc.check(w.package_bytes(res), world())

    def test_refuses_values_the_game_never_uses(self):
        for change in ({"subtype": 4}, {"flags": 9}, {"age": 255}, {"override0resourcekeyidx": 0}, {"override1resourcekeyidx": 2},
                       {"type": "textureoverlay"}, {"creator": "11111111-0000-0000-0000-000000000000"}):
            with self.subTest(change=change):
                self.assertFalse(self._with(change).ok)

    def test_refuses_a_copy_with_no_material_of_its_own(self):
        got = make()
        res = []
        for r in got["resources"]:
            if r[0] == cc.T["3IDR"] and any(x[0] == cc.T["XMOL"] and x[2] == r[2] for x in got["resources"]):
                r = r[:4] + (w.part_list(FakeGame().refs[GLASSES]),)
            if r[0] in (cc.T["TXMT"], cc.T["TXTR"]):
                continue
            res.append(r)
        rep = cc.check(w.package_bytes(res), world())
        self.assertFalse(rep.ok)


if __name__ == "__main__":
    unittest.main()
