"""Studio 0.77: recolours of the game's own hairstyles and clothes (studio/recolour.py) and the checker's rules for
catalogue entries. Everything happens in memory or in a temporary folder: a stand-in for the game's parts, nothing
read from a real install. Skipped where the studio folder isn't present (Sims 2 Tracker Classic)."""
import json
import os
import shutil
import tempfile
import unittest
import unittest.mock

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import recolour as rc
except ImportError:
    cc = w = rc = None

GAME = 0x1C0532FA
SKINS = 0x2C17B74A
CRES = (0xE519C933, GAME, 0xFFE4E09C, 0xB77679DA)
SHPE = (0xFC6EB1F7, GAME, 0xFF5E8692, 0x92D0B032)
STR = (0x53545223, 0x7FC1695F, 1, 0)
COLL = (0x6C4F359D, 0x7FC1695F, 0x0CDBC411, 0)
FAMILY = "1bfa1cac-5e22-483e-9304-a15a7baf1caf"


def game_part(name, age, tone="00000002-0000-0000-0000-000000000000", outfit=1, flags=0):
    """A game part's property items, kinds as the game's own binary ones."""
    S, U, I, F = 0x0B8BEA18, 0xEB61E4F7, 0x0C264712, 0xABC78708
    return [(U, "age", age), (U, "category", 895), (S, "creator", "00000000-0000-0000-0000-000000000000"),
            (S, "family", FAMILY), (U, "fitness", 0), (U, "flags", flags), (U, "gender", 1), (F, "genetic", 0.0),
            (S, "hairtone", tone), (S, "name", name), (U, "numoverrides", 1), (U, "outfit", outfit),
            (U, "override0resourcekeyidx", 2), (I, "override0shape", 0), (S, "override0subset", "hair"),
            (U, "product", 1), (U, "resourcekeyidx", 0), (U, "shapekeyidx", 1), (S, "type", "skin")]


class FakeGame:
    """The game's parts, materials, textures and catalogue entries, in memory."""

    def __init__(self, size=16):
        self.mat = w.material("s2t_game_hair_brown", "SimSkin", [("stdMatBaseTextureName", "ufhair-brown"),
                                                             ("stdMatAlphaBlendMode", "none"),
                                                             ("stdMatNormalMapTextureName", "ufhair-bump")], ["ufhair-brown"])
        self.mkey = self.mat[:3]
        self.parts = {"2c17b74a:00000001": game_part("afhairtest_brown", 72),
                      "2c17b74a:00000002": game_part("tfhairtest_brown", 4),
                      "2c17b74a:00000003": game_part("afhairtest_black", 72, tone="00000001-0000-0000-0000-000000000000"),
                      "2c17b74a:00000004": game_part("afhairtest_hidden", 72, flags=1),
                      "2c17b74a:00000005": game_part("efhairtest_grey", 16, tone="00000005-0000-0000-0000-000000000000"),
                      "2c17b74a:00000010": game_part("afbodytest_orange", 72, tone="00000000-0000-0000-0000-000000000000", outfit=8),
                      "2c17b74a:00000011": game_part("afhairface", 72, outfit=2)}
        px = bytearray()
        for k in range(size * size):
            v = 60 + (k * 7) % 80
            px += bytes((v, v * 2 // 3, v // 2, 255 if k % 5 else 0))
        self.px = (size, size, bytes(px))

    def part(self, key):
        return rc.with_outfit(self.parts[key]) if key in self.parts else None   # (as InstallSource's)

    def parts_list(self, key):
        return [CRES, SHPE, self.mat[:4]]

    def family(self, fam):
        return [k for k, v in self.parts.items() if rc.props_of(v)["family"] == fam]

    def catalogue(self, key):
        if key not in self.parts:
            return None
        U, S = 0xEB61E4F7, 0x0B8BEA18
        items = [(U, "binidx", 2), (S, "creatorid", "00000000-0000-0000-0000-000000000000"), (U, "iconidx", 0),
                 (U, "objectidx", 3), (U, "sortindex", 30), (U, "stringindex", 36), (U, "stringsetidx", 1)]
        g, i = (int(x, 16) for x in key.split(":"))
        return items, [(0, 0, 0, 0), STR, COLL, (cc.T["GZPS"], g, i, 0)]

    def ref(self, t, g, i):
        return self.mat[4] if (t, g, i) == self.mkey else None

    def texture(self, name, want=1024):
        return self.px if name == "ufhair-brown" else None


def world(*more):
    # (the bump map the material names is the game's, found by its name's instance in any group)
    i, i2 = cc.ccscan.name_key("ufhair-bump", cc.T["TXTR"])[-2:]
    game = {CRES, SHPE, STR, COLL, (cc.T["TXTR"], GAME, i, i2), *more}
    return cc.World(game, {GAME, SKINS, 0x7FC1695F}, {}, set(), {})


@unittest.skipIf(rc is None, "Studio isn't part of this copy")
class PropertySets(unittest.TestCase):
    def test_binary_round_trip_keeps_each_kind(self):
        items = game_part("afhairtest_brown", 72) + [(0x0C264712, "signed", -5), (0xCBA908E1, "yes", True)]
        self.assertEqual(rc.cpf_items(rc.cpf_bytes(items)), [(t, k, v) for t, k, v in items])
        self.assertEqual(cc.read_cpf(rc.cpf_bytes(items), "x")["signed"], 2 ** 32 - 5)   # (the checker reads it unsigned)

    def test_xml(self):
        x = b'<?xml version="1.0"?><cGZPropertySetString><AnyUint32 key="age">8</AnyUint32><AnyString key="name">a</AnyString></cGZPropertySetString>'
        self.assertEqual(rc.cpf_items(x), [(0xEB61E4F7, "age", 8), (0x0B8BEA18, "name", "a")])


@unittest.skipIf(rc is None, "Studio isn't part of this copy")
class Names(unittest.TestCase):
    def test_parts_alike_once_shortened_keep_their_own_ids(self):
        """(end plan 1.4) An adult's and a teen's outfit, or two long names alike in their first 24 letters, had the same
        made name, so the same IDs, and the second was refused as already there."""
        from studio import recolour
        adult = recolour.slug_kept("afbodydress_red", recolour.slug("bodydress_red"))
        teen = recolour.slug_kept("tfbodydress_red", recolour.slug("bodydress_red"))
        self.assertNotEqual(adult, teen)
        self.assertTrue(adult.startswith("bodydressred"))
        a = recolour.slug_kept("topvnecklongsleeve_orange", recolour.slug("topvnecklongsleeve_orange"))
        b = recolour.slug_kept("topvnecklongsleeve_orangestripe", recolour.slug("topvnecklongsleeve_orangestripe"))
        self.assertNotEqual(a, b)
        self.assertEqual(recolour.slug_kept("short", "short"), "short", "nothing dropped: kept as it was")
        self.assertEqual(adult, recolour.slug_kept("afbodydress_red", recolour.slug("bodydress_red")), "the same each time")


class Colours(unittest.TestCase):
    def test_lab_round_trip(self):
        for c in ((0, 0, 0), (255, 255, 255), (40, 90, 220), (200, 120, 30)):
            self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(rc.rgb(rc.lab(c)), c)), c)

    def test_the_texture_moves_to_the_colour_and_keeps_its_shading(self):
        size, _, px = FakeGame().px
        new, src = rc.recolour_pixels(size, size, px, (40, 90, 220))
        self.assertEqual(new[3::4], px[3::4])                       # (transparency untouched)
        got = rc.mean_lab(size, size, new)
        want = rc.lab((40, 90, 220))
        self.assertLess(max(abs(a - b) for a, b in zip(got, want)), 4, (got, want))
        lum = lambda d, k: sum(d[4 * k:4 * k + 3])
        pairs = [(a, b) for a in range(0, 60, 7) for b in range(1, 60, 11) if lum(px, a) > lum(px, b) + 30]
        self.assertTrue(pairs)
        self.assertTrue(all(lum(new, a) >= lum(new, b) for a, b in pairs))   # (lighter places stay lighter)

    def test_too_big_or_wrong_size(self):
        with self.assertRaises(rc.RecolourError):
            rc.recolour_pixels(2048, 1024, bytes(2048 * 1024 * 4), (1, 2, 3))
        with self.assertRaises(rc.RecolourError):
            rc.recolour_pixels(4, 4, bytes(10), (1, 2, 3))

    def test_every_size_smallest_first_in_the_games_order(self):
        levels = rc.mip_levels(4, 2, bytes([10, 20, 30, 40]) * 8)
        self.assertEqual([len(x) for x in levels], [4, 8, 32])
        self.assertEqual(levels[-1][:4], bytes([30, 20, 10, 40]))     # (BGRA)

    def test_hair_colours(self):
        self.assertEqual(rc.nearest_hair(rc.lab((20, 15, 12))), "black")
        self.assertEqual([rc.nearest_hair(rc.lab(c)) for c in ((0x2f, 0x2e, 0x2f), (60, 40, 25))], ["black", "brown"], "1149: the game's own lighter blacks")
        self.assertEqual({h: rc.nearest_hair(rc.lab(bytes.fromhex(h))) for h in ("5a3a1a", "603000", "8b5a2b", "6f4e37", "3b2414", "b98a50", "e0c080", "8a2f10", "b5522a")},
                         {"5a3a1a": "brown", "603000": "brown", "8b5a2b": "brown", "6f4e37": "brown", "3b2414": "brown", "b98a50": "blond", "e0c080": "blond",
                          "8a2f10": "red", "b5522a": "red"}, "1181: mid browns were called blond, or red")
        self.assertEqual([rc.nearest_hair(v) for k, v in rc.HAIR_LAB.items() if k != "grey"], [k for k in rc.HAIR_LAB if k != "grey"])   # (the game's own)
        self.assertEqual(rc.nearest_hair(rc.lab((200, 200, 200))), "blond")     # (never grey below elder)
        self.assertEqual(rc.nearest_hair(rc.lab((200, 200, 200)), elder=True), "grey")


@unittest.skipIf(rc is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def kinds(self, res):
        return [r[0] for r in res]

    def test_hats_with_a_part_that_cannot_be_coloured(self):
        """(1116) A fire fighter's helmet names no picture, a snow hat lists another colour's material that isn't in the game, and some hats' other
        ages have no catalogue entry: all were refused. Now the hair is coloured, the rest stays the game's, and an age never listed isn't."""
        class Hat(FakeGame):
            def __init__(self):
                super().__init__()
                self.bare = w.material("s2t_game_helmet", "SimSkin", [("stdMatAlphaBlendMode", "none")], [])
                U, I, S = 0xEB61E4F7, 0x0C264712, 0x0B8BEA18
                for k in ("2c17b74a:00000001", "2c17b74a:00000002"):
                    items = [(t, n, 2 if n == "numoverrides" else v) for t, n, v in self.parts[k]]
                    self.parts[k] = items + [(U, "override1resourcekeyidx", 3), (I, "override1shape", 0), (S, "override1subset", "hat")]
                self.bkey = (cc.T["TXMT"], GAME, *self.bare[2:4])
                self.stale = (cc.T["TXMT"], GAME, 0xFF123456, 0x12345678)

            def parts_list(self, key):
                return [CRES, SHPE, self.mat[:4], self.bkey, self.stale]

            def ref(self, t, g, i):
                return self.bare[4] if (t, g, i) == self.bkey[:3] else super().ref(t, g, i)

            def catalogue(self, key):
                return None if key == "2c17b74a:00000002" else super().catalogue(key)
        g = Hat()
        plan = rc.plan(g, "2c17b74a:00000001")
        self.assertEqual((plan["textures"], plan["labels"]), (["ufhair-brown"], ["hair"]))
        got = rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Hat")
        res, kinds = got["resources"], self.kinds(got["resources"])
        self.assertEqual((kinds.count(cc.T["GZPS"]), kinds.count(cc.T["BINX"]), kinds.count(cc.T["TXTR"])), (3, 2, 1), "adult, teen and the elder's grey; the teen isn't listed")
        rep = cc.check(w.package_bytes(res), world(g.bkey))
        self.assertTrue(rep.ok, rep.problems)
        g.texture = lambda name, want=1024: None
        with self.assertRaisesRegex(rc.RecolourError, "can't be read from the game"):
            rc.plan(g, "2c17b74a:00000001")

    def test_a_list_shared_with_a_catalogue_entry(self):
        """(2401) Some hair from Downloads shares one list with its catalogue entry: an empty slot for the missing picture, the words, a built-in
        collection no file holds. It was listed, then refused ("needs a resource (ID 00000000)"). Its own model holds the places the part doesn't
        name, so the rest keep theirs; a missing file is still missing."""
        built_in = (cc.T["COLL"], 0x0FFEFEFE, 0x0FFE0080, 0)
        empty, gone = (0, 0, 0, 0), (cc.T["STR#"], GAME, 0x77, 0)

        class Shared(FakeGame):
            extra = (empty, STR, built_in)
            def parts_list(self, key): return [CRES, SHPE, self.mat[:4], *self.extra]
        g = Shared()
        res = rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Moonlight")["resources"]
        rep = cc.check(w.package_bytes(res), world())
        self.assertTrue(rep.ok, rep.problems)
        ids = {r[2] for r in res if r[0] == cc.T["GZPS"]}
        self.assertEqual(len(ids), 3, "adult, teen and the elder's grey")
        for r in res:
            if r[0] == cc.T["3IDR"] and r[2] in ids:
                refs = [tuple(x) for x in cc.read_idr(r[4])]
                self.assertEqual((len(refs), refs[:2], refs[3:]), (6, [CRES, SHPE], [CRES, CRES, CRES]), "the same number, in the same order")

        for extra, said in (((gone, STR), "(ID 00000077) that isn't in the package"), (((cc.T["STR#"], 0, 0, 0), STR), "(ID 00000000) that isn't in the package")):
            g.extra = extra   # (a real file that's missing, and one with only its number nought)
            rep = cc.check(w.package_bytes(rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Moonlight")["resources"]), world())
            self.assertIn(said, " ".join(rep.problems))

        for shape, said in ((empty, "00000000"), ((cc.T["SHPE"], GAME, 0x78, 0), "00000078")):   # (the same list, but what the part does name isn't there)
            class Bare(Shared):
                def parts_list(self, key, shape=shape): return [CRES, shape, self.mat[:4], empty, STR, built_in]
            rep = cc.check(w.package_bytes(rc.make(Bare(), "2c17b74a:00000001", (40, 90, 220), "Moonlight")["resources"]), world())
            self.assertIn("(ID %s) that isn't in the package" % said, " ".join(rep.problems))

    def test_another_ages_hat_is_named_by_its_age(self):
        """(1116) it was "picture 3", so Keep the game's colours for the hat passed it over."""
        class Two(FakeGame):
            hat = w.material("s2t_game_hat", "SimSkin", [("stdMatBaseTextureName", "teenhat")], ["teenhat"])
            def parts_list(self, key): return [CRES, SHPE, self.mat[:4], self.hat[:4]]
            def ref(self, t, g, i): return self.hat[4] if (t, g, i) == self.hat[:3] else super().ref(t, g, i)
            def texture(self, name, want=1024): return self.px
        g = Two()
        g.parts["2c17b74a:00000002"] = [(t, n, 2 if n == "numoverrides" else v) for t, n, v in g.parts["2c17b74a:00000002"]] + [
            (0xEB61E4F7, "override1resourcekeyidx", 3), (0x0C264712, "override1shape", 0), (0x0B8BEA18, "override1subset", "hat")]
        self.assertEqual(rc.plan(g, "2c17b74a:00000001")["labels"], ["hair", "hat, teen"])

    def test_a_made_hairstyle_is_filed_by_its_hair(self):
        """(1271, 1274) A black-haired hat went under blond: its colour box followed the hat, and black hair's own picture is a mid grey."""
        class Hat(FakeGame):
            hat = w.material("s2t_game_hat", "SimSkin", [("stdMatBaseTextureName", "snowhat")], ["snowhat"])
            def parts_list(self, key): return [CRES, SHPE, self.mat[:4], self.hat[:4]]
            def ref(self, t, g, i): return self.hat[4] if (t, g, i) == self.hat[:3] else super().ref(t, g, i)
            def texture(self, name, want=1024): return (1, 1, bytes((110, 108, 109, 255))) if name == "ufhair-brown" else self.px
        g, key = Hat(), "2c17b74a:00000003"   # (black)
        g.parts[key] = [(t, n, 2 if n == "numoverrides" else v) for t, n, v in g.parts[key]] + [
            (0xEB61E4F7, "override1resourcekeyidx", 3), (0x0C264712, "override1shape", 0), (0x0B8BEA18, "override1subset", "hat")]
        plan = rc.plan(g, key)
        self.assertEqual(plan["labels"], ["hair", "hat"])
        paint = lambda *c: ["keep" if x is None else {"colour": x} for x in c]   # noqa: E731
        cases = [((None, (200, 30, 30)), "black"), (((110, 108, 109), (200, 30, 30)), "black"), (((224, 192, 128), (20, 15, 12)), "blond"),
                 (((138, 47, 16), None), "red"), ((None, (224, 192, 128)), "black")]
        self.assertEqual([rc.filed_under(g, plan, paint(*c)) for c, _ in cases], [t for _, t in cases])
        g.parts[key] = [(t, n, "00000004-0000-0000-0000-000000000000" if n == "hairtone" else v) for t, n, v in g.parts[key]]
        self.assertEqual(rc.filed_under(g, rc.plan(g, key), paint((110, 109, 108), None)), "red", "a made one opened again, its colour as it was")
        self.assertFalse(plan["unread"])
        g.texture = lambda name, want=1024: None if name == "snowhat" else Hat.texture(g, name)
        self.assertTrue(rc.plan(g, key)["unread"], "1258: the page says one stays the game's")

    def test_something_from_downloads_is_listed_as_the_games_nearest_is(self):
        """(1208) A made colour's own texture is asked for by the index's name for it, and its place in the catalogue is the game's nearest part's:
        neither was found, so the colour box opened on the last colour used and Put in the game always said no."""
        asked = []
        idx = {"cc_from": 5, "gzps": {"g:1": ["amhair", 1, 0, 8, [], 0, 1, 2, ""], "g:2": ["afhair", 1, 0, 8, [], 0, 1, 1, ""], "d:1": ["mine", 6, 0, 8, [], 0, 1, 1, ""], "g:3": ["afhairold", 1, 0, 8, [], 0, 1, 1, ""]},
               "outfits": {"g:4": ["aftop", 1, 8, 1, 7, 4, 0], "d:2": ["mytop", 6, 8, 1, 7, 4, 0], "d:3": ["mybottom", 6, 8, 1, 7, 16, 0]}}
        src = rc.InstallSource(unittest.mock.Mock(idx=idx), unittest.mock.Mock(rgba=lambda name, want: asked.append(name) or (1, 1, bytes(4))), named=lambda n: "5:" + n)
        cat = lambda n, strings=True: ([(0, "stringsetidx", 0)], [STR if strings else (0, 0, 0, 0), n])
        src._cat = {"g:1": cat(1), "g:2": cat(2), "g:4": cat(4)}
        self.assertEqual([src.catalogue(k) for k in ("g:1", "d:1", "d:2", "g:3")], [cat(1), cat(2), cat(4), None], "a woman's hair as a woman's hair; the game's own with no entry stays unlisted")
        self.assertIsNone(src.catalogue("d:3"), "the game lists nothing of that kind")
        src._cat["g:2"], src._like = cat(2, False), None
        self.assertEqual(src.catalogue("g:2"), cat(1), "1116: the pirate hat's entry has no words")
        src.texture("mine")
        self.assertEqual(asked, ["5:mine"])

    def test_a_hair_recolour_covers_the_style_in_that_colour_and_passes_the_checker(self):
        g = FakeGame()
        del g.parts["2c17b74a:00000005"]   # (its grey has a test of its own, below)
        got = rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")
        self.assertEqual((got["parts"], got["kind"], got["hairtone"]), (2, "hair", "black"))   # (not the black or hidden ones)
        res = got["resources"]
        # (657) the part a photo Sim then wears: the first of its own new parts, by the key the 3D index gives it
        self.assertEqual(got["worn"], next("%08x:%08x" % (r[1], r[2]) for r in res if r[0] == cc.T["GZPS"]))
        k = self.kinds(res)
        self.assertEqual((k.count(cc.T["GZPS"]), k.count(cc.T["BINX"]), k.count(cc.T["3IDR"]), k.count(cc.T["TXMT"]), k.count(cc.T["TXTR"])), (2, 2, 4, 1, 1))
        raw = w.package_bytes(res)
        rep = cc.check(raw, world())
        self.assertTrue(rep.ok, rep.problems)
        parts = [rc.props_of(rc.cpf_items(r[4])) for r in res if r[0] == cc.T["GZPS"]]
        self.assertEqual({p["family"] for p in parts}.__len__(), 1)
        self.assertNotEqual(parts[0]["family"], FAMILY)
        self.assertEqual(got["family"], parts[0]["family"], "the new family is given back, so a photo Sim can wear it (13 Dec 2026)")
        self.assertEqual({p["hairtone"] for p in parts}, {"00000001-0000-0000-0000-000000000000"})
        self.assertTrue(all("product" not in p and p["name"].startswith("s2t_beashair_") for p in parts))
        mat = next(r for r in res if r[0] == cc.T["TXMT"])
        block = cc.read_rcol(mat[4], cc.T["TXMT"])["block"]
        self.assertTrue(block["props"]["stdMatBaseTextureName"].startswith(w.PREFIX + "s2t_"))
        self.assertEqual(block["props"]["stdMatNormalMapTextureName"], "ufhair-bump")     # (the bump map stays the game's)
        for r in res:
            if r[0] == cc.T["3IDR"]:
                refs = cc.read_idr(r[4])
                self.assertNotIn(g.mat[:4], refs)       # (the game's material swapped for the new one)
        self.assertEqual(rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")["resources"], res)   # (the same every time)

    def test_a_colour_steps_past_a_number_the_game_has(self):
        """(1101, 1107) A material's number is a 24-bit hash of its name: now and then one is the game's own, and the colour was refused."""
        g = FakeGame()
        make = lambda clash=None: rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Bea's hair", clash=clash)   # noqa: E731
        first = make()
        self.assertEqual(make(lambda t, i: False)["resources"], first["resources"], "nothing in the way: the same file as ever")
        for kind in ("TXTR", "TXMT", "GZPS", "BINX", "3IDR"):
            for r in (r for r in first["resources"] if r[0] == cc.T[kind]):
                got = make(lambda t, i, r=r: (t, i) == (r[0], r[2]))
                self.assertEqual(got["name"], first["name"] + "n2", kind)
                self.assertNotIn((r[0], r[2]), {(x[0], x[2]) for x in got["resources"]})
                self.assertNotEqual(got["family"], first["family"])
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), world()).ok)
        self.assertEqual(make(lambda t, i: True)["name"], first["name"], "none free: as it was, for the checker to refuse")
        clothes = lambda clash=None: rc.make(g, "2c17b74a:00000010", (40, 170, 70), "Bea's clothes", clash=clash)   # noqa: E731   (1155)
        first = clothes()
        for r in first["resources"]:
            if r[0] in {cc.T[k] for k in ("TXTR", "TXMT", "GZPS", "BINX", "3IDR")}:
                got = clothes(lambda t, i, r=r: (t, i) == (r[0], r[2]))
                self.assertEqual(got["name"], first["name"] + "n2")
                self.assertTrue(cc.check(w.package_bytes(got["resources"]), world()).ok)

    def test_an_elders_own_part_of_the_games_pink_is_made_grey(self):
        """(1149) The game files its pink and purple hair apart from its five colours, the elder's part too: made in a colour it stayed there, where
        the game doesn't look as a Sim ages."""
        g = FakeGame()
        for key in ("2c17b74a:00000001", "2c17b74a:00000002", "2c17b74a:00000003", "2c17b74a:00000004", "2c17b74a:00000005"):
            g.parts[key] = [(t, k, "00000006-0000-0000-0000-000000000000" if k == "hairtone" else v) for t, k, v in g.parts.get(key, [])] or g.parts.get(key)
        g.parts = {k: v for k, v in g.parts.items() if v}
        got = rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")
        made = [rc.props_of(rc.cpf_items(r[4])) for r in got["resources"] if r[0] == cc.T["GZPS"]]
        self.assertIn(16, [p["age"] for p in made])
        self.assertEqual({p["hairtone"][:8] for p in made if p["age"] != 16}, {"00000001"})
        self.assertEqual({p["hairtone"][:8] for p in made if p["age"] == 16}, {"00000005"})
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), world()).ok)

    def test_one_grey_where_a_family_has_two(self):
        """(1158) A download's family can have an elder's own part in the colour and a grey: both were made grey, two for one elder."""
        def greys(own, grey=1):
            g = FakeGame()
            g.parts["2c17b74a:00000006"] = [(t, k, own if k == "gender" else v) for t, k, v in game_part("efhairtest_brown", 16)]
            g.parts["2c17b74a:00000005"] = [(t, k, grey if k == "gender" else v) for t, k, v in g.parts["2c17b74a:00000005"]]
            res = rc.make(g, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")["resources"]
            self.assertTrue(cc.check(w.package_bytes(res), world()).ok)
            made = [rc.props_of(rc.cpf_items(r[4])) for r in res if r[0] == cc.T["GZPS"]]
            return sorted(p["gender"] for p in made if p["age"] == 16 and p["hairtone"][:8] == "00000005")
        self.assertEqual(greys(1), [1], "their own part, in the made colour, and not the game's grey as well")
        self.assertEqual(greys(2, 1), [1, 2], "a man's own part doesn't stand in for a woman's grey")

    def test_a_hair_colour_takes_the_games_grey_with_it(self):
        """(935) An elder in a made colour got another hairstyle, and kept it: the game looks in the hair's own family for a grey one. The game's own
        grey goes in as it is, but for what it shares with the colour (a hat); the rest of the file is what it was without."""
        class Game(FakeGame):
            def __init__(self, listed=None):
                super().__init__()
                self.grey = w.material("s2t_game_hair_grey", "SimSkin", [("stdMatBaseTextureName", "ufhair-grey"), ("stdMatAlphaBlendMode", "none")], ["ufhair-grey"])
                self.gkey = (cc.T["TXMT"], GAME) + self.grey[2:4]
                self.listed = listed or [CRES, SHPE, self.mat[:4], self.gkey]
                U, I, S = 0xEB61E4F7, 0x0C264712, 0x0B8BEA18
                self.parts["2c17b74a:00000005"] = [(t, k, {"numoverrides": 2, "override0resourcekeyidx": 3}.get(k, v)) for t, k, v in self.parts["2c17b74a:00000005"]] \
                    + [(U, "override1resourcekeyidx", 2), (I, "override1shape", 0), (S, "override1subset", "hat")]
            def parts_list(self, key):
                return self.listed if key.endswith("5") else super().parts_list(key)
            def ref(self, t, g, i):
                return self.grey[4] if (t, g, i) == self.gkey[:3] else super().ref(t, g, i)
        part = lambda res: [rc.props_of(rc.cpf_items(r[4])) for r in res if r[0] == cc.T["GZPS"]]   # noqa: E731
        got = rc.make(Game(), "2c17b74a:00000001", (40, 90, 220), "Bea's hair")
        old, teen, elder = part(got["resources"])
        self.assertEqual((got["parts"], got["hairtone"], elder["age"], elder["hairtone"][:8], elder["family"]), (3, "black", 16, "00000005", got["family"]))
        self.assertEqual((old["hairtone"], teen["hairtone"]), ("00000001-0000-0000-0000-000000000000",) * 2)
        res = got["resources"]
        rep = cc.check(w.package_bytes(res), world(Game().gkey))
        self.assertTrue(rep.ok, rep.problems)
        made = next(r[:4] for r in res if r[0] == cc.T["TXMT"])
        key = [r[:3] for r in res if r[0] == cc.T["GZPS"]][2]
        self.assertEqual(cc.read_idr(next(r[4] for r in res if r[0] == cc.T["3IDR"] and r[1:3] == key[1:3])), [CRES, SHPE, made, Game().gkey], "its hair the game's, its hat the made one")
        plain = Game(); del plain.parts["2c17b74a:00000005"]
        before = rc.make(plain, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")
        self.assertEqual([r for r in res if r in before["resources"]], before["resources"], "the same colour made before keeps its IDs")
        self.assertEqual(got["worn"], before["worn"])
        gone = Game([CRES, SHPE, Game().mat[:4], (cc.T["TXMT"], GAME, 1, 2)])
        self.assertEqual(rc.make(gone, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")["resources"], before["resources"], "a grey with a material that's gone is left out")
        # the game's grey top hat names its material twice, once without the second half of its ID: both are written whole
        g = Game().gkey
        slip = Game([CRES, SHPE, Game().mat[:4], g, g[:3] + (0,)])
        refs = [cc.read_idr(r[4]) for r in rc.make(slip, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")["resources"] if r[0] == cc.T["3IDR"]]
        self.assertIn([CRES, SHPE, made, g, g], refs)
        both = Game()
        both.parts["2c17b74a:00000005"] = [(t, k, 8 | 16 if k == "age" else v) for t, k, v in both.parts["2c17b74a:00000005"]]
        self.assertEqual(part(rc.make(both, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")["resources"])[2]["hairtone"][:8], "00000005", "grey for adults too stays grey")
        hidden = Game()   # (1127: the bad salon hair and work hats are hidden from Create-a-Sim, their greys too)
        for k in ("2c17b74a:00000001", "2c17b74a:00000005"):
            hidden.parts[k] = [(t, n, 1 if n == "flags" else v) for t, n, v in hidden.parts[k]]
        got = rc.make(hidden, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")
        self.assertEqual([(p["age"], p["flags"]) for p in part(got["resources"]) if p["hairtone"][:8] == "00000005"], [(16, 0)])
        for change in ({"flags": 1}, {"gender": 2}, {"age": 8}):
            other = Game()
            other.parts["2c17b74a:00000005"] = [(t, k, change.get(k, v)) for t, k, v in other.parts["2c17b74a:00000005"]]
            self.assertEqual(rc.make(other, "2c17b74a:00000001", (40, 90, 220), "Bea's hair")["parts"], 2, change)

    def test_a_style_marked_the_later_packs_way(self):
        """(941) Caesar bald and two more say what they are under "parts" alone: "Couldn't start from that"."""
        game = FakeGame()
        for key, items in game.parts.items():
            game.parts[key] = [(typ, "parts" if k == "outfit" else k, v) for typ, k, v in items]
        key = "2c17b74a:00000001"
        got = rc.make(game, key, (200, 40, 40), "Red")
        self.assertEqual((got["kind"], got["parts"]), ("hair", rc.make(FakeGame(), key, (200, 40, 40), "Red")["parts"]))
        both = rc.props_of(rc.cpf_items(next(r[4] for r in got["resources"] if r[0] == cc.T["GZPS"])))
        self.assertEqual((both["parts"], both["outfit"]), (1, 1), "written with both, as most of the game's own are")
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)
        with self.assertRaises(rc.RecolourError):
            rc.make(game, "2c17b74a:00000011", (200, 40, 40), "Red")

    def test_clothes(self):
        got = rc.make(FakeGame(), "2c17b74a:00000010", (40, 170, 70), "Bea's clothes")
        self.assertEqual((got["parts"], got["kind"], got["hairtone"]), (1, "body", None))
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), world()).ok)

    def test_refusals(self):
        g = FakeGame()
        for key, col, why in (("2c17b74a:00000099", (1, 2, 3), "can't find"), ("2c17b74a:00000011", (1, 2, 3), "only hair"),
                              ("2c17b74a:00000001", (1, 2), "isn't one"), ("2c17b74a:00000001", (1, 2, 300), "isn't one"),
                              ("2c17b74a:00000001", (1.0, 2, 3), "isn't one")):
            with self.assertRaisesRegex(rc.RecolourError, why):
                rc.make(g, key, col, "x")
        g.catalogue = lambda key: None
        with self.assertRaisesRegex(rc.RecolourError, "catalogue entry"):
            rc.make(g, "2c17b74a:00000001", (1, 2, 3), "x")
        g = FakeGame()
        g.texture = lambda name, want=1024: None
        with self.assertRaisesRegex(rc.RecolourError, "texture can't be read"):
            rc.make(g, "2c17b74a:00000001", (1, 2, 3), "x")
        g = FakeGame()
        g.ref = lambda t, gg, i: None
        with self.assertRaisesRegex(rc.RecolourError, "materials isn't in the game"):
            rc.make(g, "2c17b74a:00000001", (1, 2, 3), "x")

    def test_an_elder_only_hairstyle_stays_under_grey(self):
        got = rc.make(FakeGame(), "2c17b74a:00000005", (40, 90, 220), "x")
        self.assertEqual((got["parts"], got["hairtone"]), (1, "grey"))
        part = next(r for r in got["resources"] if r[0] == cc.T["GZPS"])
        self.assertEqual(rc.props_of(rc.cpf_items(part[4]))["hairtone"], "00000005-0000-0000-0000-000000000000")

    def test_a_style_with_too_many_parts_is_refused_not_cut_short(self):
        g = FakeGame()
        for k in range(20, 20 + rc.MAX_PARTS):
            g.parts["2c17b74a:%08x" % k] = game_part("afhairtest_more%d" % k, 72)
        with self.assertRaisesRegex(rc.RecolourError, "more parts"):
            rc.make(g, "2c17b74a:00000001", (1, 2, 3), "x")

    def test_preview(self):
        w_, h, px = rc.previews(FakeGame(), "2c17b74a:00000001", (40, 90, 220), 128)[0][1]
        self.assertEqual((w_, h, len(px)), (16, 16, 16 * 16 * 4))


@unittest.skipIf(rc is None, "Studio isn't part of this copy")
class CatalogueEntryChecks(unittest.TestCase):
    def setUp(self):
        self.res = rc.make(FakeGame(), "2c17b74a:00000010", (40, 170, 70), "x")["resources"]

    def swap(self, kind, fn):
        out = []
        for r in self.res:
            if r[0] == kind:
                r = r[:4] + (fn(r),)
            out.append(r)
        return out

    def refused(self, res, why):
        rep = cc.check(w.package_bytes(res), world())
        self.assertFalse(rep.ok)
        self.assertIn(why, rep.problems[0])

    def test_its_values(self):
        def extra(r):
            return rc.cpf_bytes(rc.cpf_items(r[4]) + [(0xEB61E4F7, "more", 1)])
        self.refused(self.swap(cc.T["BINX"], extra), "values the game's own have")

    def test_its_list(self):
        binx = next(r for r in self.res if r[0] == cc.T["BINX"])
        bad = [r for r in self.res if r[:3] != (cc.T["3IDR"],) + binx[1:3]]
        self.refused(bad, "no list of parts")
        game_part_ = (cc.T["GZPS"], SKINS, 0x10, 0)
        for refs, why in (([(0, 0, 0, 0), STR, COLL], "doesn't hold"), ([(0, 0, 0, 0), STR, STR, binx[:4]], "doesn't hold"),
                          ([(0, 0, 0, 0), STR, COLL, game_part_], "isn't in the package")):
            res = [r if r[:3] != (cc.T["3IDR"],) + binx[1:3] else r[:4] + (w.part_list(refs),) for r in self.res]
            self.refused(res, why)

    def test_an_empty_slot_only_at_the_icon(self):
        gz = next(r for r in self.res if r[0] == cc.T["GZPS"])
        idr = next(r for r in self.res if r[:3] == (cc.T["3IDR"],) + gz[1:3])
        res = [r if r is not idr else r[:4] + (w.part_list(cc.read_idr(r[4]) + [(0, 0, 0, 0)]),) for r in self.res]
        self.refused(res, "isn't in the package, the game or Downloads")
        binx = next(r for r in self.res if r[0] == cc.T["BINX"])

        def icon_at_1(r):
            return rc.cpf_bytes([(t, k, 1 if k == "iconidx" else v) for t, k, v in rc.cpf_items(r[4])])
        self.refused(self.swap(cc.T["BINX"], icon_at_1), "doesn't hold")    # (slot 1 holds the text list)

    def test_a_package_never_holds_a_collection(self):
        self.refused(self.res + [(cc.T["COLL"], w.GROUP, 5, 0, b"x" * 8)], "doesn't make")


@unittest.skipIf(rc is None, "Studio isn't part of this copy")
class Saving(unittest.TestCase):
    def test_saved_recorded_and_undone(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        dl = os.path.join(tmp, "Downloads")
        os.makedirs(dl)
        made = w.MadeFolder(dl, os.path.join(tmp, "data"), lambda: False)
        raw = w.package_bytes(rc.make(FakeGame(), "2c17b74a:00000001", (40, 90, 220), "x")["resources"])
        rec = made.save("Sims 2 Tracker x hair", raw, world(), "the hair recolour", kind="recolour", full_colour=True)
        self.assertEqual((rec["state"], rec["kind"]), ("saved", "recolour"))
        self.assertTrue(os.path.isfile(os.path.join(dl, w.FOLDER, "Sims 2 Tracker x hair.package")))
        self.assertEqual(made.manifest()["made"][0]["kind"], "recolour")
        made.undo("Sims 2 Tracker x hair.package")
        self.assertEqual(os.listdir(os.path.join(dl, w.FOLDER)), [])
        # (a kind a later copy made is left alone; one that isn't a plain word means the record is damaged)
        path = os.path.join(tmp, "data", "made", "manifest.json")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace('"kind": "recolour"', '"kind": "dance"'))
        self.assertEqual(made.manifest()["made"][0]["kind"], "dance")
        # (1585) and so is one a later copy put somewhere this one doesn't know: the rest can still be saved and undone
        m = json.loads(text)
        later = {**m["made"][0], "file": "Sims 2 Tracker cat.later", "place": "elsewhere", "station": "Somewhere", "kind": None}
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"made": [later]}, f)
        made.save("Sims 2 Tracker z hair", raw, world(), "the hair recolour", kind="recolour", full_colour=True)
        self.assertEqual([r["file"] for r in made.manifest()["made"]], ["Sims 2 Tracker cat.later", "Sims 2 Tracker z hair.package"])
        with self.assertRaises(w.Refused):
            made.undo("Sims 2 Tracker cat.later", "elsewhere", "Somewhere")
        made.undo("Sims 2 Tracker z hair.package")
        self.assertEqual(made.manifest()["made"][0], later)
        for odd in ({"place": "Else where"}, {"place": 5}, {"place": ["elsewhere"]}, {"file": "../x.later"}, {"file": None}, {"state": "odd"}):
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"made": [{**later, **odd}]}, f)
            with self.subTest(odd=odd), self.assertRaises(w.Refused):
                made.manifest()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace('"kind": "recolour"', '"kind": "<b>"'))
        with self.assertRaises(w.Refused):
            made.save("Sims 2 Tracker y hair", raw, world(), "the hair recolour", kind="recolour", full_colour=True)


if __name__ == "__main__":
    unittest.main()
