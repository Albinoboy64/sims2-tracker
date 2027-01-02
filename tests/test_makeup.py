"""Make for the game, stage 2: new colours of the game's make-up, eyebrows and facial hair (studio/makeup.py) and the
checker's rules for them (cc_check.check_xtol). In memory or a temporary folder only: a stand-in for the game's
overlays, materials, catalogue entries and textures, nothing read from a real install. Skipped where the studio
folder isn't present (Sims 2 Tracker Classic)."""
import os
import shutil
import struct
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import face3d

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import makeup as mu
    from studio import recolour as rc
except ImportError:
    mu = None

U, S, F = 0xEB61E4F7, 0x0B8BEA18, 0xABC78708
SKIN_GROUP, MAT_GROUP, CAT_GROUP, ICON_GROUP = 0x2C17B74A, 0x1C0532FA, 0x7F9C49C4, 0x499DB772
LIP, BROW, LINER, SHADOW = "2c17b74a:8c249102", "2c17b74a:ec229308", "2c17b74a:ac24a066", "2c17b74a:cc1e5a10"
EYE_G, EYE_B, ALIEN = "2c17b74a:ac229306", "2c17b74a:4c229304", "2c17b74a:0c9c468e"
EYE = dict(age=255, gender=255, flags=0, category=65535, mki=0)
ZERO = "00000000-0000-0000-0000-000000000000"


def overlay(name, subtype, bin_, layer, age=222, gender=3, flags=8, category=895, hairtone=ZERO, mki=2, extra=(), genetic=0.0):
    """One of the game's texture overlays, each value of the kind (and in the order) the game's own have."""
    return [(U, "age", age), (U, "bin", bin_), (U, "category", category), (S, "creator", ZERO),
            (S, "family", "1b2c3d4e-0000-4000-8000-%012x" % (hash(name) & 0xFFFFFFFFFFFF)), (U, "flags", flags),
            (U, "gender", gender), (F, "genetic", genetic), (S, "hairtone", hairtone), (U, "layer", layer),
            (U, "materialkeyidx", mki), (S, "name", name), (U, "outfit", 2), (S, "skintone", ZERO), (U, "species", 1),
            (U, "subtype", subtype), (S, "type", "textureoverlay")] + list(extra)


class FakeGame:
    def __init__(self, size=16):
        self.over = {LIP: overlay("uuface_lip_brightpink", 2, 10, 90, extra=[(U, "product", 1), (U, "version", 6)]),
                     BROW: overlay("uuface_browbushy_black", 1, 3, 80, age=239, gender=255, flags=0, category=65407,
                                   hairtone="00000001-0000-0000-0000-000000000000", mki=1),
                     LINER: overlay("uuface_eyeliner", 7, 6, 40),
                     SHADOW: overlay("uuface_eyeshadowyellow", 7, 7, 30, extra=[(U, "product", 2), (U, "version", 6)]),
                     # (eye colours: the base game's have no catalogue entry; the hidden alien eyes, in their collection, do)
                     EYE_G: overlay("uuface_eye_green", 3, 11, 0, genetic=2.0, **EYE),
                     EYE_B: overlay("uuface_eye_dkbrown", 3, 11, 0, genetic=1.0, **EYE),
                     ALIEN: overlay("uuface_eye_alien", 3, 11, 0, genetic=1.0, **dict(EYE, flags=9))}
        self.refs = {LIP: [(cc.T["TXMT"], MAT_GROUP, 0xFFEC5AEE, 0)] * 3, BROW: [(cc.T["TXMT"], MAT_GROUP, 0xFF743D4E, 0)] * 2,
                     LINER: [(cc.T["TXMT"], MAT_GROUP, 0xFF43E372, 0)] * 3, SHADOW: [(cc.T["TXMT"], MAT_GROUP, 0xFF5A1E0C, 0)] * 3,
                     EYE_G: [(cc.T["TXMT"], MAT_GROUP, 0xFF7C8634, 0)], EYE_B: [(cc.T["TXMT"], MAT_GROUP, 0xFF4DF0DA, 0)],
                     ALIEN: [(cc.T["TXMT"], MAT_GROUP, 0xFF7C9B13, 0)] * 4}
        self.mats = {}
        for key, tex in ((LIP, "uuface-lip-brightpink"), (BROW, "uuface-browbushy-black"), (LINER, "uuface-eyeliner"), (SHADOW, "uuface-eyeshadowyellow"),
                         (EYE_G, "uuface-eye-green"), (EYE_B, "uuface-eye-dkbrown"), (ALIEN, "uuface-eye-alien")):
            m = w.material("s2t_" + tex.replace("-", "_"), "SimSkin", [("stdMatBaseTextureName", tex), ("stdMatSpecPower", "2")], [tex])
            self.mats[self.refs[key][0][2]] = cc.read_rcol(m[4], cc.T["TXMT"])["block"]
        # (the packs' items have a catalogue entry naming the game's picture of them; the base game's eyeliner has none,
        # and shares the eye make-up collection with the eyeshadows)
        self.cat = {LIP: ([(U, "binidx", 6), (S, "creatorid", ZERO), (U, "iconidx", 4), (U, "objectidx", 7), (U, "sortindex", 14),
                           (U, "stringindex", 16), (U, "stringsetidx", 5)],
                          [(0, 0, 0, 0), (cc.T["STR#"], CAT_GROUP, 1, 0), (cc.T["COLL"], CAT_GROUP, 0xCCD8E7B0, 0),
                           (cc.T["XTOL"], SKIN_GROUP, 0x8C249102, 0), (cc.T["IMG"], ICON_GROUP, 0xCA2A0300, 0),
                           (cc.T["STR#"], CAT_GROUP, 1, 0), (cc.T["COLL"], CAT_GROUP, 0xCCD8E7B0, 0),
                           (cc.T["XTOL"], SKIN_GROUP, 0x8C249102, 0)]),
                    BROW: ([(U, "binidx", 1), (S, "creatorid", ZERO), (U, "iconidx", 3), (U, "objectidx", 2), (U, "sortindex", 3),
                            (U, "stringindex", 2), (U, "stringsetidx", 0)],
                           [(cc.T["STR#"], CAT_GROUP, 2, 0), (cc.T["COLL"], CAT_GROUP, 0xECD8CC1B, 0),
                            (cc.T["XTOL"], SKIN_GROUP, 0xEC229308, 0), (0, 0, 0, 0)]),
                    SHADOW: ([(U, "binidx", 1), (S, "creatorid", ZERO), (U, "iconidx", 3), (U, "objectidx", 2), (U, "sortindex", 9),
                              (U, "stringindex", 4), (U, "stringsetidx", 0)],
                             [(cc.T["STR#"], CAT_GROUP, 1, 0), (cc.T["COLL"], CAT_GROUP, 0xCCD8E7B0, 0),
                              (cc.T["XTOL"], SKIN_GROUP, 0xCC1E5A10, 0), (cc.T["IMG"], ICON_GROUP, 0xCA2A0301, 0)]),
                    # (the alien eyes' entry is in the game's collection of things Create-a-Sim hides, as in the game)
                    ALIEN: ([(U, "binidx", 2), (S, "creatorid", ZERO), (U, "iconidx", 0), (U, "objectidx", 3), (U, "sortindex", 421),
                             (U, "stringindex", 2), (U, "stringsetidx", 1)],
                            [(0, 0, 0, 0), (cc.T["STR#"], CAT_GROUP, 4, 0), (cc.T["COLL"], CAT_GROUP, 0x6DC12DAB, 0),
                             (cc.T["XTOL"], SKIN_GROUP, 0x0C9C468E, 0)])}
        self.colls = {(CAT_GROUP, 0xCCD8E7B0): ("cosmetics", (cc.T["STR#"], CAT_GROUP, 1, 0), ["eyemakeup", "uuface_eyeliner", "uuface_eyeshadowyellow"]),
                      (CAT_GROUP, 0xECD8CC1B): ("cosmetics", (cc.T["STR#"], CAT_GROUP, 2, 0), ["lipstick", "uuface_lip_brightpink"]),
                      (CAT_GROUP, 0x8CD8E6F7): ("cosmetics", (cc.T["STR#"], CAT_GROUP, 3, 0), ["eyecolor", "uuface_eye_alien", "uuface_eye_dkbrown", "uuface_eye_green"]),
                      (CAT_GROUP, 0x6DC12DAB): ("clothing", (cc.T["STR#"], CAT_GROUP, 4, 0), ["hidden in cas", "afbodyburglar", "uuface_eye_alien"])}
        px = bytearray()
        for k in range(size * size):
            v = 40 + (k * 13) % 150
            px += bytes((v, v // 3, v // 2, 0 if k % 5 == 0 else 60 + k % 190))   # (make-up: mostly see-through)
        self.px = (size, size, bytes(px))

    def items(self):
        return {k: (it, rc.props_of(it), self.refs[k]) for k, it in self.over.items() if mu.kind_of(rc.props_of(it))}

    def overlays(self):
        return {k: rc.props_of(it) for k, it in self.over.items()}

    def item(self, key):
        return self.items().get(key)

    def material(self, ref):
        return self.mats.get(ref[2])

    def catalogue(self, key):
        return self.cat.get(key)

    _old, square = {}, mu.GameSource.square

    def collections(self):
        return self.colls

    def texture(self, name, want=1024):
        if not name.startswith("uuface-"):
            return None
        if not name.startswith("uuface-eye-"):
            return self.px
        # (an eye: white all round, the same in every eye colour, and an iris, every fourth texel, its own colour)
        tint = sum(name.encode()) % 200
        w_, h_, px = self.px
        out = bytearray(px)
        for q in range(w_ * h_):
            out[4 * q:4 * q + 4] = bytes((tint, 255 - tint, 90, 255)) if q % 4 == 1 else bytes((235, 230, 228, 255))
        return (w_, h_, bytes(out))


GAME_KEYS = {(cc.T["STR#"], CAT_GROUP, 1, 0), (cc.T["STR#"], CAT_GROUP, 2, 0), (cc.T["COLL"], CAT_GROUP, 0xCCD8E7B0, 0),
             (cc.T["COLL"], CAT_GROUP, 0xECD8CC1B, 0), (cc.T["IMG"], ICON_GROUP, 0xCA2A0300, 0),
             (cc.T["XTOL"], SKIN_GROUP, 0x8C249102, 0), (cc.T["IMG"], ICON_GROUP, 0xCA2A0301, 0),
             (cc.T["XTOL"], SKIN_GROUP, 0xCC1E5A10, 0), (cc.T["STR#"], CAT_GROUP, 3, 0),
             (cc.T["COLL"], CAT_GROUP, 0x8CD8E6F7, 0)} if mu else set()   # (what the stand-in game's catalogue entries name)


def world(**over):
    args = dict(game=GAME_KEYS, game_groups={SKIN_GROUP, MAT_GROUP, CAT_GROUP, ICON_GROUP}, downloads={})
    args.update(over)
    return cc.World(**args)


def make(key=LIP, target=(40, 90, 200), **kw):
    return mu.make(FakeGame(), key, target, "Bea", **kw)


@unittest.skipIf(mu is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def test_each_kind_passes_the_checker(self):
        for key, n, binx in ((LIP, 6, 1), (BROW, 6, 1), (LINER, 6, 1), (SHADOW, 6, 1)):
            with self.subTest(key=key):
                got = make(key)
                kinds = [r[0] for r in got["resources"]]
                self.assertEqual((len(kinds), kinds.count(cc.T["BINX"])), (n, binx))
                rep = cc.check(w.package_bytes(got["resources"]), world())
                self.assertTrue(rep.ok, rep.problems)
                self.assertEqual(make(key)["resources"], got["resources"])        # (the same every time)

    def hair_colours(self):
        """The stand-in game with its bushy brow in all five hair colours, one family; and one more brow of its own."""
        g = FakeGame()
        cat, ref = g.cat[BROW], g.refs[BROW]
        keys = [BROW] + ["2c17b74a:ec22930%d" % n for n in (9, 10 - 9, 2, 3)]
        for n, (k, tone) in enumerate(zip(keys, ("black", "brown", "blond", "red", "grey")), 1):
            g.over[k] = overlay("uuface_browbushy_" + tone, 1, 3, 80, age=239, gender=255, flags=0, category=65407, hairtone="%08x-0000-0000-0000-000000000000" % n, mki=1)
            g.over[k] = [(t, a, "1b2c3d4e-0000-4000-8000-000000000001" if a == "family" else v) for t, a, v in g.over[k]]
            g.refs[k], g.cat[k] = ref, cat
        g.over["2c17b74a:ec229304"] = [(t, a, "uuface_browcombed_blond" if a == "name" else "1b2c3d4e-0000-4000-8000-000000000002" if a == "family" else v) for t, a, v in g.over[keys[2]]]
        g.refs["2c17b74a:ec229304"], g.cat["2c17b74a:ec229304"] = ref, cat
        return g, keys

    def test_brows_and_beards_come_in_every_hair_colour(self):
        """(2352) the game puts on the one of a family for a Sim's new hair colour, grey at the birthday that makes them an elder, and with none it takes them off."""
        g, keys = self.hair_colours()
        got = mu.make_all(g, keys[1], (40, 90, 200), "Bea")
        made = {p["hairtone"][7]: p for p in (rc.props_of(rc.cpf_items(r[4])) for r in got["resources"] if r[0] == cc.T["XTOL"])}
        self.assertEqual((sorted(made), len(got["resources"]), {p["family"] for p in made.values()}), (list("12345"), 5 * got["one"], {got["family"]}))
        self.assertEqual(got["family"], mu.make(g, keys[1], (40, 90, 200), "Bea")["family"], "one made before is known by the same family")
        self.assertEqual(len({r[:4] for r in got["resources"]}), len(got["resources"]))
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)

        # the same look started from another hair colour is a set of its own, as before 2352
        ids = lambda res: {(r[0], r[2]) for r in res["resources"]}
        self.assertFalse(ids(got) & ids(mu.make_all(g, keys[0], (40, 90, 200), "Bea")))
        self.assertTrue(ids(mu.make(g, keys[1], (40, 90, 200), "Bea")) <= ids(got), "the one started from is named as before")

        def looks(res):   # {hair colour: its picture's mean colour}
            out = {}
            for k in range(0, len(res["resources"]), res["one"]):
                part = res["resources"][k:k + res["one"]]
                tone = next(rc.props_of(rc.cpf_items(r[4]))["hairtone"][7] for r in part if r[0] == cc.T["XTOL"])
                out[tone] = next(r[4] for r in part if r[0] == cc.T["TXTR"])[-400:]
            return out
        pics = looks(got)
        self.assertTrue(pics["1"][-80:] == pics["2"][-80:] == pics["4"][-80:] and pics["5"][-80:] != pics["2"][-80:], "the player's look in each, greyed for elders")
        old = looks(mu.make_all(g, keys[4], (40, 90, 200), "Bea"))
        self.assertEqual(old["5"][-80:], old["1"][-80:], "started from the grey one: as chosen")
        self.assertEqual([len(mu.make_all(g, k, (40, 90, 200), "Bea")["resources"]) for k in (LIP, "2c17b74a:ec229304")], [6, 6], "nothing else has more than the one")

    def test_greyed_as_an_elders(self):
        px = bytes((40, 90, 200, 255, 30, 70, 160, 128)) * 8
        r, g, b, _ = mu.greyed(4, 4, px)[:4]
        self.assertTrue(max(r, g, b) - min(r, g, b) < 45 and 110 < g < 190, (r, g, b))
        pale = bytes((190, 185, 180, 255)) * 16
        self.assertEqual(mu.greyed(4, 4, pale), pale, "pale and grey already")

    def test_the_overlay_keeps_the_games_values(self):
        got = make()
        xt = next(r for r in got["resources"] if r[0] == cc.T["XTOL"])
        p = rc.props_of(rc.cpf_items(xt[4]))
        game = rc.props_of(FakeGame().over[LIP])
        self.assertEqual(set(p), cc.XTOL_FIELDS)                                 # (no pack number)
        self.assertEqual({k: p[k] for k in ("age", "bin", "layer", "subtype", "materialkeyidx")}, {k: game[k] for k in ("age", "bin", "layer", "subtype", "materialkeyidx")})
        self.assertNotEqual(p["family"], game["family"])
        self.assertTrue(p["name"].startswith("s2t_bea_lipbrightpink_"))
        idr = next(r for r in got["resources"] if r[0] == cc.T["3IDR"] and r[2] == xt[2])
        mat = next(r for r in got["resources"] if r[0] == cc.T["TXMT"])
        self.assertEqual(cc.read_idr(idr[4]), [mat[:4]] * 3)                     # (as often as the game's list names it)

    def test_the_catalogue_entry_is_short_and_names_the_games_picture(self):
        got = make()
        bx = next(r for r in got["resources"] if r[0] == cc.T["BINX"])
        p = rc.props_of(rc.cpf_items(bx[4]))
        refs = cc.read_idr(next(r for r in got["resources"] if r[0] == cc.T["3IDR"] and r[2] == bx[2])[4])
        self.assertEqual((p["stringsetidx"], p["binidx"], p["objectidx"], p["iconidx"], p["sortindex"]), (0, 1, 2, 3, 14))
        self.assertEqual([r[0] for r in refs], [cc.T["STR#"], cc.T["COLL"], cc.T["XTOL"], cc.T["IMG"]])

    def test_its_square_is_the_games_nearest_the_new_colour(self):
        """(1284) A purple made from bright pink kept the pink square: it takes the game's nearest, from the base game or its own pack only."""
        g, plum, violet = FakeGame(), "2c17b74a:ec63a596", "2c17b74a:90a96d82"
        for n, (key, extra) in enumerate(((plum, ()), (violet, [(U, "product", 4)]))):
            g.over[key] = overlay("uuface_other", 2 if key == plum else 7, 10 if key == plum else 7, 90 if key == plum else 30, extra=extra)
            g.refs[key] = g.refs[LIP]
            items, refs = g.cat[LIP]
            g.cat[key] = (items, [r if r[0] != cc.T["IMG"] else (cc.T["IMG"], ICON_GROUP, 0xCA2A0400 + n, 0) for r in refs])

        def square(target, key=LIP):
            res = mu.make(g, key, target, "Bea")["resources"]
            bx = next(r for r in res if r[0] == cc.T["BINX"])
            return cc.read_idr(next(r for r in res if r[0] == cc.T["3IDR"] and r[2] == bx[2])[4])[3][2]
        self.assertEqual(square((122, 31, 160)), 0xCA2A0400)   # (the plum one)
        self.assertEqual(square((190, 90, 130)), 0xCA2A0300)   # (still pink: its own)
        self.assertEqual(square((70, 50, 130), violet), 0xCA2A0401)   # (the pack's own may use the pack's)
        self.assertNotEqual(square((70, 50, 130)), 0xCA2A0401)        # (the base game's may not)
        self.assertEqual(square((122, 31, 160), SHADOW), 0xCA2A0301)  # (one that isn't measured keeps its own)
        # (1581) one listed in the game's older way, its square named in the entry itself, counts too: green took a brown one
        mint = "2c17b74a:ac63a69f"
        g.over[mint], g.refs[mint] = overlay("uuface_eyeshadowmintlight", 7, 7, 30), g.refs[LIP]
        g._old = {mint: (cc.T["IMG"], ICON_GROUP, 0xCA2A0105, 0)}
        self.assertEqual(square((47, 174, 74)), 0xCA2A0105)
        # (1581) and the one orange the base game has, on a blush, for an orange or a peach, but not for a red
        sioux = "2c17b74a:4da97ffb"
        g.over[sioux], g.refs[sioux] = overlay("uuface_makeupsioux", 6, 8, 20), g.refs[LIP]
        g._old[sioux] = (cc.T["IMG"], ICON_GROUP, 0xCA2A0310, 0)
        for colour, orange in (((224, 128, 26), True), ((240, 180, 140), True), ((200, 30, 30), False)):
            self.assertEqual(square(colour) == 0xCA2A0310, orange, colour)
        # (1512) and the package passes the safety check with it, where the game has that square, and not where it hasn't
        got = mu.make(g, LIP, (47, 174, 74), "Bea")
        raw = w.package_bytes(got["resources"])
        self.assertTrue(cc.check(raw, world(game=GAME_KEYS | {g._old[mint]})).ok)
        self.assertFalse(cc.check(raw, world(game=GAME_KEYS)).ok)

    def test_an_entry_in_the_games_older_way(self):
        """(1581) The game lists eight of its eyeshadows by entries with no list of parts: the group and number of each are in the entry."""
        q = [(U, k, v) for k, v in (("iconrestypeid", cc.T["IMG"]), ("icongroupid", ICON_GROUP), ("iconid", 0xCA2A0105),
                                    ("objectrestypeid", cc.T["XTOL"]), ("objectgroupid", SKIN_GROUP), ("objectid", 0xAC63A69F))]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "globalcatbin.package")
            with open(p, "wb") as f:
                f.write(w.package_bytes([(cc.T["BINX"], CAT_GROUP, 7, 0, rc.cpf_bytes(q)), (cc.T["BINX"], CAT_GROUP, 8, 0, rc.cpf_bytes(q[:3]))]))
            src = mu.GameSource(d, None, [p])
            self.assertEqual(src.square("2c17b74a:ac63a69f"), (cc.T["IMG"], ICON_GROUP, 0xCA2A0105, 0))
            self.assertIsNone(src.catalogue("2c17b74a:ac63a69f"))

    def test_an_item_without_an_entry_borrows_one_without_its_picture(self):
        """Create-a-Sim lists a made item only through a catalogue entry (Legacy, 12 Dec 2026): the eyeliner, which has
        none, takes the eyeshadow's (same subtype, same collection), with no picture, and names its own overlay."""
        got = make(LINER)
        bx = next(r for r in got["resources"] if r[0] == cc.T["BINX"])
        xt = next(r for r in got["resources"] if r[0] == cc.T["XTOL"])
        refs = cc.read_idr(next(r for r in got["resources"] if r[0] == cc.T["3IDR"] and r[2] == bx[2])[4])
        self.assertEqual(refs, [(cc.T["STR#"], CAT_GROUP, 1, 0), (cc.T["COLL"], CAT_GROUP, 0xCCD8E7B0, 0), xt[:4], (0, 0, 0, 0)])
        self.assertEqual(rc.props_of(rc.cpf_items(bx[4]))["sortindex"], 9)
        g = FakeGame()
        del g.cat[SHADOW]       # (no entry of the same subtype to borrow: one made from the collection that lists it)
        got = mu.make(g, LINER, (40, 90, 200), "Bea")["resources"]
        bx = next(r for r in got if r[0] == cc.T["BINX"])
        self.assertEqual(rc.props_of(rc.cpf_items(bx[4]))["stringindex"], 2)
        self.assertEqual(cc.read_idr(next(r for r in got if r[0] == cc.T["3IDR"] and r[2] == bx[2])[4])[:2],
                         [(cc.T["STR#"], CAT_GROUP, 1, 0), (cc.T["COLL"], CAT_GROUP, 0xCCD8E7B0, 0)])
        g.colls = {}
        with self.assertRaises(mu.MakeupError):      # (and nothing at all)
            mu.make(g, LINER, (40, 90, 200), "Bea")

    def test_an_eye_colour_changes_only_the_iris_and_keeps_its_strength(self):
        """An eye colour: only the iris (where the game's eye colours differ) moves, the white keeps the game's
        bytes; its genetic strength stays the game item's; its catalogue entry isn't the alien eyes' (in the game's
        collection of things Create-a-Sim hides) but one in the eye colour collection, at its game item's line of that
        collection's text list, without a picture; and it passes the checker."""
        g = FakeGame()
        got = mu.make(g, EYE_G, (40, 90, 200), "Bea")
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), world()).ok)
        xt = next(r for r in got["resources"] if r[0] == cc.T["XTOL"])
        self.assertEqual(rc.props_of(rc.cpf_items(xt[4]))["genetic"], 2.0)
        self.assertEqual(got["family"], rc.props_of(rc.cpf_items(xt[4]))["family"])   # (Phase 4b: what a photo Sim then wears)
        bx = next(r for r in got["resources"] if r[0] == cc.T["BINX"])
        refs = cc.read_idr(next(r for r in got["resources"] if r[0] == cc.T["3IDR"] and r[2] == bx[2])[4])
        self.assertEqual(refs, [(cc.T["STR#"], CAT_GROUP, 3, 0), (cc.T["COLL"], CAT_GROUP, 0x8CD8E6F7, 0), xt[:4], (0, 0, 0, 0)])
        self.assertEqual(rc.props_of(rc.cpf_items(bx[4]))["stringindex"], 4)      # ("uuface_eye_green", line 3)
        # (the checker refuses a made overlay put in the hidden collection)
        hid = [r if r is not next(x for x in got["resources"] if x[0] == cc.T["3IDR"] and x[2] == bx[2])
               else r[:4] + (w.part_list([(cc.T["STR#"], CAT_GROUP, 4, 0), (cc.T["COLL"], cc.HIDDEN_COLLECTION[0], cc.HIDDEN_COLLECTION[1], 0), xt[:4], (0, 0, 0, 0)]),)
               for r in got["resources"]]
        rep = cc.check(w.package_bytes(hid), world(game=GAME_KEYS | {(cc.T["COLL"], cc.HIDDEN_COLLECTION[0], cc.HIDDEN_COLLECTION[1], 0), (cc.T["STR#"], CAT_GROUP, 4, 0)}))
        self.assertIn("Create-a-Sim hides", rep.problems[0])
        (_, (pw, ph, px)), = mu.previews(g, EYE_G, (40, 90, 200), size=16)
        src = g.texture("uuface-eye-green")[2]
        for q in range(pw * ph):
            same = px[4 * q:4 * q + 4] == src[4 * q:4 * q + 4]
            self.assertEqual(same, q % 4 != 1, q)
        self.assertEqual(got["what"], "eye colour")
        for genetic in (0.0, 3.0):
            items = [(t, k, genetic if k == "genetic" else v) for t, k, v in rc.cpf_items(xt[4])]
            rep = cc.check(w.package_bytes([r if r is not xt else r[:4] + (rc.cpf_bytes(items),) for r in got["resources"]]), world())
            self.assertIn("never use", rep.problems[0])

    def test_an_eye_colour_is_saved_and_an_overlay_kind_can_be_held_back(self):
        """Eye colours are saved since their game test and the owner's yes (12 Dec 2026); a kind in
        AWAITING_OVERLAYS (as they were) is refused with its reason, and nothing is written."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        dl = os.path.join(tmp, "Downloads")
        os.makedirs(dl)
        made = w.MadeFolder(dl, os.path.join(tmp, "data"), lambda: False)
        res = mu.make(FakeGame(), EYE_G, (40, 90, 200), "Bea")["resources"]
        with mock.patch.object(cc, "AWAITING_OVERLAYS", {"eye colour": "eye colours aren't switched on in the tracker yet"}):
            with self.assertRaisesRegex(w.Refused, "eye colours aren't switched on in the tracker yet"):
                made.save("Sims 2 Tracker Bea eyes", w.package_bytes(res), world(), "the eye colour", kind="eyes", full_colour=True)
        self.assertFalse(os.path.isdir(os.path.join(dl, w.FOLDER)) and os.listdir(os.path.join(dl, w.FOLDER)))
        self.assertEqual(made.save("Sims 2 Tracker Bea eyes", w.package_bytes(res), world(), "the eye colour", kind="eyes", full_colour=True)["state"], "saved")

    def test_smaller_format_and_previews(self):
        got = make(small=True)
        tex = [cc.read_rcol(r[4], r[0])["block"] for r in got["resources"] if r[0] == cc.T["TXTR"]]
        self.assertIn(tex[0]["format"], (4, 8))
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), world()).ok)
        (k, (pw, ph, px)), = mu.previews(FakeGame(), LIP, (200, 0, 0), size=16)
        self.assertEqual((k, pw, ph, px[3::4]), (0, 16, 16, FakeGame().px[2][3::4]))   # (see-through as the game's)

    def test_dark_make_up_moves_to_a_light_colour(self):
        dark = bytes(sum(([5, 5, 5, 200] for _ in range(16)), []))
        out, _ = mu.recolour_pixels(4, 4, dark, (240, 200, 40))
        self.assertGreater(out[0], 120)                                        # (black eyeliner made yellow, not left black)
        clear = bytes([10, 20, 30, 0] * 16)
        self.assertEqual(mu.recolour_pixels(4, 4, clear, (240, 200, 40))[0], clear)   # (unseen texels keep the game's bytes)

    def test_refusals(self):
        g = FakeGame()
        for key, why in (("2c17b74a:00000001", "can't find"),):
            with self.assertRaisesRegex(mu.MakeupError, why):
                mu.plan(g, key)
        g.mats.clear()
        with self.assertRaisesRegex(mu.MakeupError, "material isn't in the game"):
            mu.plan(g, LIP)
        with self.assertRaisesRegex(mu.MakeupError, "nothing new to make"):
            mu.make(FakeGame(), LIP, {"textures": ["keep"]}, "Bea")

    def test_hidden_and_other_kinds_are_not_offered(self):
        g = FakeGame()
        g.over["2c17b74a:00000002"] = overlay("uuface_eyeshadowhidden", 7, 7, 30, flags=12)
        g.over["2c17b74a:00000003"] = overlay("uuface_eye_green", 3, 11, 0, flags=0)
        g.over["2c17b74a:00000004"] = overlay("uuface_zit_s1", 4, 30, 10, flags=9)
        g.refs.update({k: g.refs[LIP] for k in g.over if k not in g.refs})
        self.assertEqual(sorted(g.items()), sorted([LIP, BROW, LINER, SHADOW, EYE_G, EYE_B]))   # (not the hidden alien eyes)

    def test_game_lists_of_either_version(self):
        v1 = struct.pack("<3I", 0xDEADBEEF, 1, 2) + struct.pack("<3I", 1, 2, 3) + struct.pack("<3I", 4, 5, 6)
        self.assertEqual(mu.game_refs(v1), [(1, 2, 3, 0), (4, 5, 6, 0)])
        self.assertEqual(mu.game_refs(w.part_list([(1, 2, 3, 9)])), [(1, 2, 3, 9)])
        for bad in (b"", b"\0" * 12, struct.pack("<3I", 0xDEADBEEF, 3, 0)):
            with self.assertRaises(ValueError):
                mu.game_refs(bad)


@unittest.skipIf(mu is None, "Studio isn't part of this copy")
class Checks(unittest.TestCase):
    def setUp(self):
        self.res = make()["resources"]

    def changed(self, **values):
        """The made package with its overlay's values changed (None: left out)."""
        out = []
        for r in self.res:
            if r[0] == cc.T["XTOL"]:
                items = [(t, k, values.get(k, v)) for t, k, v in rc.cpf_items(r[4]) if values.get(k, 0) is not None]
                r = r[:4] + (rc.cpf_bytes(items),)
            out.append(r)
        return out

    def refused(self, res, why, wld=None):
        rep = cc.check(w.package_bytes(res), wld or world())
        self.assertFalse(rep.ok)
        self.assertIn(why, rep.problems[0])

    def test_every_rule(self):
        for values, why in (({"type": "facearchetype"}, "isn't marked"), ({"name": "uuface_lip_mine"}, "isn't named"),
                            ({"subtype": 3, "bin": 11}, "eye colour"), ({"subtype": 4, "bin": 30}, "kind the tracker doesn't make"),
                            ({"layer": 50}, "never use"), ({"age": 255}, "never use"), ({"gender": 2}, "never use"),
                            ({"flags": 12}, "never use"), ({"category": 1}, "never use"),
                            ({"hairtone": "00000001-0000-0000-0000-000000000000"}, "never use"),
                            ({"skintone": "00000002-0000-0000-0000-000000000000"}, "never use"),
                            ({"outfit": 1}, "doesn't make"), ({"species": 2}, "doesn't make"), ({"genetic": 1.0}, "never use"),
                            ({"creator": "12345678-0000-0000-0000-000000000000"}, "doesn't make"), ({"family": "red"}, "no family"),
                            ({"family": None}, "fields the game's own"), ({"materialkeyidx": 3}, "isn't just its material")):
            with self.subTest(values=values):
                self.refused(self.changed(**values), why)

    def test_a_value_of_another_kind_or_an_extra_one(self):
        xt = next(r for r in self.res if r[0] == cc.T["XTOL"])
        items = [(F if k == "layer" else t, k, 90.0 if k == "layer" else v) for t, k, v in rc.cpf_items(xt[4])]
        self.refused([r if r is not xt else r[:4] + (rc.cpf_bytes(items),) for r in self.res], "kind the game's own don't use")
        items = rc.cpf_items(xt[4]) + [(U, "product", 1)]
        self.refused([r if r is not xt else r[:4] + (rc.cpf_bytes(items),) for r in self.res], "fields the game's own")

    def test_its_list_of_parts(self):
        xt = next(r for r in self.res if r[0] == cc.T["XTOL"])
        idr = next(r for r in self.res if r[0] == cc.T["3IDR"] and r[2] == xt[2])
        mat = next(r for r in self.res if r[0] == cc.T["TXMT"])
        self.refused([r for r in self.res if r is not idr], "no list of parts")
        for refs, why in (([], "isn't just its material"), ([mat[:4]] * 9, "isn't just its material"),
                          ([mat[:4], (cc.T["TXMT"], MAT_GROUP, 0xFFEC5AEE, 0)], "isn't just its material"),
                          ([(cc.T["TXMT"], MAT_GROUP, 0xFFEC5AEE, 0)] * 3, "material isn't in the package")):
            with self.subTest(refs=refs):
                self.refused([r if r is not idr else r[:4] + (w.part_list(refs),) for r in self.res], why)

    def test_a_catalogue_entry_for_it_needs_the_games_picture(self):
        self.refused(self.res, "isn't in the package, the game or Downloads", world(game={k for k in GAME_KEYS if k[0] != cc.T["IMG"]}))

    def test_a_picture_only_for_make_up(self):
        """A clothes part's catalogue entry still can't name a picture (only make-up's do, as the game's)."""
        bx = next(r for r in self.res if r[0] == cc.T["BINX"])
        xt = next(r for r in self.res if r[0] == cc.T["XTOL"])
        idr = next(r for r in self.res if r[0] == cc.T["3IDR"] and r[2] == bx[2])
        refs = cc.read_idr(idr[4])
        refs[2] = (cc.T["GZPS"],) + xt[1:4]
        self.refused([r if r is not idr else r[:4] + (w.part_list(refs),) for r in self.res], "doesn't hold what its values say")

    def test_saved_since_its_game_test_and_held_back_while_one_waits(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        dl = os.path.join(tmp, "Downloads")
        os.makedirs(dl)
        made = w.MadeFolder(dl, os.path.join(tmp, "data"), lambda: False)
        with mock.patch.object(cc, "AWAITING_GAME_TEST", cc.AWAITING_GAME_TEST | {cc.T["XTOL"]}),                 mock.patch.object(cc, "WAITING_WHAT", {cc.T["XTOL"]: "make-up"}):
            with self.assertRaisesRegex(w.Refused, "make-up goes into the game only after it's been tested in it"):
                made.save("Sims 2 Tracker Bea lipstick", w.package_bytes(self.res), world(), "the lipstick colour", kind="makeup", full_colour=True)
        self.assertFalse(os.path.isdir(os.path.join(dl, w.FOLDER)) and os.listdir(os.path.join(dl, w.FOLDER)))
        rec = made.save("Sims 2 Tracker Bea lipstick", w.package_bytes(self.res), world(), "the lipstick colour", kind="makeup", full_colour=True)
        self.assertEqual((rec["state"], rec["kind"]), ("saved", "makeup"))
        self.assertTrue(os.path.isfile(os.path.join(dl, w.FOLDER, "Sims 2 Tracker Bea lipstick.package")))


@unittest.skipIf(mu is None, "Studio isn't part of this copy")
class TheWorld(unittest.TestCase):
    def test_from_install_knows_the_games_overlays_and_pictures(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        game = FakeGame()
        res = [(cc.T["XTOL"], SKIN_GROUP, 0x8C249102, 0, rc.cpf_bytes(game.over[LIP])),
               (cc.T["IMG"], ICON_GROUP, 0xCA2A0300, 0, b"\xff\xd8\xff\xe0 a picture")]
        path = os.path.join(tmp, "Skins.package")
        with open(path, "wb") as f:
            f.write(w.package_bytes(res))
        wld = cc.World.from_install([path], "")
        self.assertEqual(wld.has(cc.T["IMG"], ICON_GROUP, 0xCA2A0300), "game")
        self.assertEqual(wld.clash(cc.T["XTOL"], 0x8C249102), "game")


@unittest.skipIf(mu is None, "Studio isn't part of this copy")
class FaceDetails(unittest.TestCase):
    """(Phase 4b, 2b) A photo Sim's marks and age lines made as their own make-up item, a copy of the game's blush."""
    BLUSH = "2c17b74a:6c1e5a12"

    def game(self):
        g = FakeGame()
        g.over[self.BLUSH] = overlay("uuface_blushpink", 6, 8, 20)
        g.refs[self.BLUSH] = [(cc.T["TXMT"], MAT_GROUP, 0xFF5A1E0D, 0)] * 3
        m = w.material("s2t_uuface_blushpink", "SimSkin", [("stdMatBaseTextureName", "uuface-blushpink")], ["uuface-blushpink"])
        g.mats[0xFF5A1E0D] = cc.read_rcol(m[4], cc.T["TXMT"])["block"]
        g.cat[self.BLUSH] = (g.cat[SHADOW][0], g.cat[SHADOW][1][:2] + [(cc.T["XTOL"], SKIN_GROUP, 0x6C1E5A12, 0), (0, 0, 0, 0)])
        return g

    def test_made_from_a_picture_and_checked(self):
        from studio import studio_server as ss
        g = self.game()
        n = g.px[0]
        pic = bytes((90, 60, 40, 200 if q % 7 == 0 else 0)[k] for q in range(n * n) for k in range(4))
        got = mu.make(g, self.BLUSH, None, "Face details Bea", pixels=(n, n, pic))
        self.assertEqual(got["what"], "blush")
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)
        tx = next(r for r in got["resources"] if r[0] == cc.T["TXTR"])
        bgra = bytes(pic[q - q % 4 + (2 - q % 4 if q % 4 < 3 else 3)] for q in range(64))   # (stored blue first)
        self.assertIn(bgra, tx[4], "the picture itself, not a recolour of the game's")
        with self.assertRaises(mu.MakeupError):
            mu.make(g, self.BLUSH, None, "Face details Bea", pixels=(n // 2, n // 2, pic[:len(pic) // 4]))
        self.assertEqual(ss._details_base(g), self.BLUSH)

    def test_age_lines_and_marks_laid_together(self):
        import struct as st
        from studio import studio_server as ss

        class Planner:
            pngs = {}

            def _png(self, key, maker):
                r = maker()
                self.pngs[key] = b"S2TX" + st.pack("<3I", *r[:3]) + r[3]
                return self.pngs[key]

        g = self.game()
        n = g.px[0]
        lines = bytes((60, 40, 30, 255 if q < n else 0)[k] for q in range(n * n) for k in range(4))   # (the top row only)
        g.texture = lambda name, want=1024: (n, n, lines) if name == "uuface-aging2" else self.game().texture(name)
        spec = {"name": "Bea", "agel": 2, "marks": [{"k": "mole", "u": 0.5, "v": 0.5, "r": 0.02, "e": 1, "t": 0, "c": "#301810", "a": 0.9}]}
        key, (w_, h_, px) = ss.face_details(Planner(), g, spec)
        self.assertEqual((key, w_, h_), (self.BLUSH, n, n))
        self.assertEqual(px[3], 128, "the age lines, held to half the game's strength (Sitting A)")
        mid = 4 * ((n // 2) * n + n // 2)
        self.assertGreater(px[mid + 3], 100, "the mole")
        self.assertEqual(px[4 * (n * n - 1) + 3], 0, "the rest clear")
        self.assertIsNone(ss.face_details(Planner(), g, {"name": "Bea", "marks": [dict(spec["marks"][0], off=True)]}))
        self.assertEqual(ss.details_label({"name": "Bea!"}), "Face details Bea")
        self.assertTrue(ss.DETAILS_IN_GAME, "switched on in 8.06: Sitting A and the short sitting, 16 Dec 2026")


@unittest.skipIf(mu is None, "Studio isn't part of this copy")
class FaceDetailsIntoTheGame(unittest.TestCase):
    """Sitting A (16 Dec): with face details on, age lines still went in while their own switch was off, and the saved
    Sim didn't wear the details because the 3D index didn't hold the file just made."""
    SPEC = {"id": "a9f494337c6e8bcc", "name": "Bea", "sex": "f", "agel": 3,
            "marks": [{"k": "mole", "u": 0.5, "v": 0.5, "r": 0.02, "e": 1, "t": 0, "c": "#301810", "a": 0.9}]}

    def test_what_was_left_out_is_named(self):
        """(660, 661, 668) blush under face details, glasses, and a hairstyle the game's copy doesn't wear."""
        got, _ = self.put()
        self.assertNotIn("off", got)
        got, _ = self.put(more={"makeup": {"blush": "x"}, "acc": {"glasses": "g"}})
        self.assertEqual(got["off"], ["blush", "acc_glasses"])
        got, _ = self.put(more={"body": "fat"})
        self.assertEqual(got["off"], ["body"], "(914) what only Studio draws")
        # (2428) make-up from a pack this game hasn't got: they go in without it, and it's named; the rest stays on
        amber, red = "uufaceonlynewmakeup-lip-alwaysamber", "uuface-lip-classicred"
        worn = {"lipstick": amber, "eyeliner": "uuface-eyeliner"}
        for has, lip, off, on in ((("uuface_eyeliner",), amber, ["mk_lipstick"], {"eyeliner": "uuface-eyeliner"}), (("uuface_eyeliner", amber.replace("-", "_")), amber, None, worn),
                                  (("uuface_lip_classicred",), red, ["mk_eyeliner"], {"lipstick": red})):
            seen = {}
            with mock.patch("studio.savedsim.overlay_families", lambda install, has=has: dict.fromkeys(has, "g")):
                got, _ = self.put(more={"makeup": dict(worn, lipstick=lip)}, seen=seen, painted=(lip, worn["eyeliner"]))
            self.assertEqual((got.get("off"), seen["spec"]["makeup"]), (off, on))
        for bottom, off in (("2C17B74A:00000001", None), ("2c17b74a:00000002", ["bottom"])):
            got, _ = self.put(more={"outfit": "2c17b74a:00000009", "bottom": bottom}, bottom="2c17b74a:00000001")
            self.assertEqual(got.get("off"), off, "(943) a chosen bottom swapped for another")
        from studio import studio_server as ss
        old = {"a:1": {"group": "g"}, "a:2": {"group": "g"}, "a:3": {"group": "h"}}
        new = {"a:1": {"fam": "g"}, "m:1": {"fam": "made"}, "m:2": {"fam": "made"}}
        planner = type("P", (), {"_hair_db": lambda self: {"by_key": old}})()
        with mock.patch.object(ss, "photo_hair_db", lambda p: {"by_key": new}):
            for style, worn, want in (("", "a:1", True), ("a:1", "a:1", True), ("a:1", "a:2", True), ("a:1", "a:3", False), ("m:1", "m:2", True), ("m:1", "a:1", False), ("gone", "a:1", False)):
                self.assertIs(ss._wears_style(planner, style, worn), want, (style, worn))

    def test_the_ages_a_made_hairstyle_is_for(self):
        """(942) The window promised a child the new hair colour, then said it couldn't go in: now it asks which ages the style has."""
        from studio import studio_server as ss
        part = lambda key, fam, ages: {"key": key, "fam": fam, "ages": ages}
        parts = [part("m:1", "made", 8 | 64), part("m:2", "made", 4), part("g:1", "own", 16), part("o:1", "other", 2)]
        db = {"parts": parts, "by_key": {p["key"]: p for p in parts}}
        planner = type("P", (), {"install": type("I", (), {"ready": lambda self, d: None})()})()
        made = type("M", (), {"downloads": "d"})()
        handler = lambda ready: type("H", (), {"_get_planner": lambda self: planner, "_planner_ready": lambda self, p: ready})()
        with mock.patch.object(ss, "photo_hair_db", lambda p: db), mock.patch.object(ss, "_style_made_from", lambda made, style: "g:1"):
            self.assertEqual(ss._hair_ages(handler(True), made, "m:1"), ["Teen", "Adult", "Elder"])
            self.assertIsNone(ss._hair_ages(handler(False), made, "m:1"), "the 3D files aren't read yet")
            for p in parts:
                p["colour"] = "grey" if p["key"] == "g:1" else "brown"
            self.assertFalse(ss._hair_grey(handler(True), made, "m:1"), "(935) made before colours took a grey with them: the game's own style is worn")
            parts.append({**part("m:3", "made", 16), "colour": "brown"})
            self.assertFalse(ss._hair_grey(handler(True), made, "m:1"), "an elder part that isn't grey")
            parts[-1]["colour"] = "grey"
            parts[-1]["sex"] = "m"   # (1127: a grey for men only isn't an elder woman's)
            self.assertEqual([ss._hair_grey(handler(True), made, "m:1", s) for s in ("f", "m", "")], [False, True, True])
            parts[-1]["sex"] = "u"
            self.assertTrue(ss._hair_grey(handler(True), made, "m:1", "f"))
            self.assertFalse(ss._hair_grey(handler(False), made, "m:1"))
            self.assertFalse(ss._hair_grey(handler(True), made, "gone"))
        with mock.patch.object(ss, "photo_hair_db", lambda p: db), mock.patch.object(ss, "_style_made_from", lambda made, style: style):
            self.assertIsNone(ss._hair_ages(handler(True), made, "gone"))

    def test_the_hairstyle_a_made_one_came_from(self):
        """(901) A Sim in Hair in the photo's colour went in wearing a hairstyle picked for them: now the one it was made from."""
        import tempfile
        from studio import sharing
        from studio import studio_server as ss
        with tempfile.TemporaryDirectory() as d:
            rows = []

            class Made:
                home = os.path.join(d, "made")

                def manifest(self):
                    return {"made": rows}

            def made(n, key, kind="hair", note=True):
                sha = ("%x" % n) * 64
                rows.append({"file": "x.package", "sha256": sha, "resources": [[0x1C4A276C, 0x1C050000, n, 0], [0xEBCF3E27, 0x1C050000, n, 0]]})
                if note and kind != "shape":
                    sharing.keep_recipe(d, sha, {"kind": kind, "key": key, "recipe": "#884422", "name": "Bea", "small": True})
                elif note:
                    ss._shape_note(d, sha, {"kind": "hair", "key": key})
                return "1c050000:%08x" % n
            game = "2c17b74a:00000001"
            red = made(1, game)
            for style, want in ((red, game), (red.upper(), game), (made(2, red), game), (made(3, game, "shape"), game), (game, game), ("", ""), (None, ""),
                                (made(4, game, note=False), "1c050000:00000004"), (made(5, game, "clothes"), "1c050000:00000005"), ("1c050000:0000000f", "1c050000:0000000f")):
                with self.subTest(style=style):
                    self.assertEqual(ss._style_made_from(Made(), style), want)
            for style, want in ((red, True), (made(2, red), True), (made(3, game, "shape"), False), (made(8, "1c050000:00000003"), False), (made(9, game, "hairstyles"), False),
                                (game, False), ("", False), (None, False), ("1c050000:0000000f", False)):
                with self.subTest(colour_only=style):
                    self.assertIs(ss._new_colour(Made(), style), want, "a new colour, not a new shape")
            theirs = {"1c050000:0000000f": {"cc": True}, "g:cc": {"cc": True}, game: {"cc": False}}
            with mock.patch.object(ss, "photo_hair_db", lambda p: {"by_key": theirs}):   # (28 Dec 2026) which switch each goes in by
                self.assertEqual([ss._hair_switch(None, Made(), k) for k in (red, "1c050000:00000003", "1c050000:00000008", "1c050000:0000000f", "g:cc", game, "gone", "")],
                                 ["MADE_HAIR_IN_GAME", *["MADE_SHAPES_IN_GAME"] * 2, *["DOWNLOADS_HAIR_IN_GAME"] * 2, "", "", ""])
            self.assertEqual([ss._hair_kind(Made(), "1c050000:%08x" % n) for n in (1, 2, 3, 8, 4, 15)], ["hair", "hair", "shape", "shape", "", ""],
                             "(915) the last two aren't Studio's: Body Shop's go in the same group")
            loop = made(6, "1c050000:00000007")
            made(7, loop)
            self.assertRegex(ss._style_made_from(Made(), loop), "^1c050000:0000000[67]$", "a record that goes round in a ring ends")

    def test_put_in_the_game_wears_the_style_it_was_made_from(self):
        """(901) and says so, rather than "another hairstyle"."""
        from studio import studio_server as ss
        db = {"g:1": {"group": "a"}, "g:2": {"group": "b"}}
        for wears, off in (("g:1", ["made_style"]), ("g:2", ["style"])):
            seen = {}
            with mock.patch.object(ss, "_style_made_from", lambda made, style: "g:1" if style == "1c050000:00000001" else style), \
                    mock.patch.object(ss, "photo_hair_db", lambda p: {"by_key": {}}), mock.patch.object(ss, "_hair_switch", lambda planner, made, style: ""):
                got, _ = self.put(more={"style": "1c050000:00000001"}, seen=seen, hair=wears, hairs=db)
            self.assertEqual((seen["spec"]["style"], got["off"]), ("g:1", off))

    def test_a_made_hairstyle_for_the_game(self):
        """(657) picked from photo Sims' own list, only with its switch on, for their age and sex; (935) the grey made with it for an elder."""
        from studio import studio_server as ss
        part = lambda key, **k: {"key": key, "fam": "made", "sex": "f", "ages": 8, "colour": "brown", "name": key, **k}
        parts = [part("m:adult"), part("m:black", colour="black"), part("m:teen", ages=4), part("m:man", sex="m"), part("o:1", fam="other")]
        db = {"parts": parts, "by_key": {p["key"]: p for p in parts}}
        planner = type("P", (), {"_hair_db": lambda self: {"by_key": {"g:1": {}}}})()
        spec = {"style": "m:black", "sex": "f", "hair": "brown"}
        with mock.patch.object(ss, "photo_hair_db", lambda p: db):
            with mock.patch.object(ss, "MADE_HAIR_IN_GAME", False):
                self.assertEqual(ss._made_hair(planner, spec, 3), (None, spec))
            self.assertTrue(ss.MADE_HAIR_IN_GAME, "seen on the Legacy copy, 25 Dec 2026")
            with self.subTest("on"):
                black = dict(spec, hair="black")
                self.assertEqual([ss._made_hair(planner, spec, st) for st in (3, 2, 1, 4)], [("m:black", black), ("m:teen", spec), (None, spec), (None, spec)], "(2202) the one chosen, as Studio shows them")
                self.assertEqual(ss._made_hair(planner, dict(spec, style="g:1"), 3), (None, dict(spec, style="g:1")), "the game's own: savedsim.pick_hair's")
                blond = dict(spec, hair="blond", hairg="own")
                self.assertEqual(ss._made_hair(planner, blond, 3), ("m:black", dict(spec, hair="black")), "(934) given the made hair's own colour")
                self.assertEqual(blond["hair"], "blond", "the photo Sim kept in Studio isn't changed")
                parts += [part("m:man grey", sex="m", ages=16, colour="grey"), part("m:grey", ages=16, colour="grey"), part("o:grey", fam="other", ages=16, colour="grey")]
                self.assertEqual(ss._made_hair(planner, spec, 4), ("m:grey", spec), "(935) their hair colour stays theirs for when they're younger")
                self.assertEqual(ss._made_hair(planner, spec, 3), ("m:black", black), "and only an elder wears it")

    def test_hair_from_downloads_for_the_game(self):
        """(28 Dec 2026) in a custom hair colour chosen for them where it comes in it, else (2202) as it's shown, in one of its own while that's
        switched on; only at the ages it's made for."""
        from studio import cc_check
        from studio import studio_server as ss
        own, other = "00000009-1111-2222-3333-444444444444", "0000000a-1111-2222-3333-444444444444"
        game = {c: "0000000%d-0000-0000-0000-000000000000" % n for n, c in enumerate(("black", "brown"), 1)}
        part = lambda key, tone="", **k: {"key": key, "fam": "dl", "sex": "f", "ages": 8, "colour": "brown", "name": key, "tone": tone, "cc": True, **k}   # noqa: E731
        parts = [part("d:brown", game["brown"]), part("d:black", game["black"], colour="black"), part("d:own", own), part("d:other", other), part("d:teen own", own, ages=4)]
        db = {"parts": parts, "by_key": {p["key"]: p for p in parts}}
        planner = type("P", (), {"_hair_db": lambda self: {"by_key": {"d:brown": {}}}})()
        spec = {"style": "d:own", "sex": "f", "hair": "brown", "hairg": own}
        plain = {"style": "d:own", "sex": "f", "hair": "brown"}
        with mock.patch.object(ss, "photo_hair_db", lambda p: db):
            self.assertTrue(cc_check.CUSTOM_HAIR and ss.DOWNLOADS_HAIR_IN_GAME and ss.MADE_SHAPES_IN_GAME, "seen on the Legacy copy, 28 Dec 2026")
            for ask, stage, want in ((spec, 3, ("d:own", spec)), (dict(spec, style="d:brown"), 3, ("d:own", dict(spec, style="d:brown"))),
                                     (spec, 2, ("d:teen own", spec)), (spec, 1, (None, spec)), (spec, 4, (None, spec)),
                                     (plain, 3, ("d:own", spec)), (plain, 2, ("d:teen own", spec)),
                                     (dict(plain, style="d:brown", hair="black"), 3, ("d:brown", dict(plain, style="d:brown"))),
                                     (dict(plain, style="d:other", hairg=own), 3, ("d:own", dict(spec, style="d:other"))), (dict(plain, style="d:other", hairg="gone"), 3, ("d:other", dict(plain, style="d:other", hairg=other)))):
                with self.subTest(ask=ask, stage=stage):
                    self.assertEqual(ss._made_hair(planner, ask, stage), want)
            with mock.patch.object(cc_check, "CUSTOM_HAIR", False):   # (the part's own colour would be taken off again: it's never worn under one of the game's)
                self.assertEqual(ss._made_hair(planner, spec, 3), ("d:brown", plain))
                self.assertEqual(ss._made_hair(planner, spec, 2), (None, spec))

    def test_hair_from_downloads_is_put_on_them(self):
        """(28 Dec 2026) and its switch is kept with the file, so Put it back asks it too."""
        from studio import studio_server as ss
        part = {"key": "d:1", "fam": "dl", "sex": "u", "ages": 0xFFFF, "colour": "brown", "name": "x", "tone": "", "cc": True}
        for on, worn in ((True, "d:1"), (False, "g:1")):
            seen = {}
            with mock.patch.object(ss, "photo_hair_db", lambda p: {"parts": [part], "by_key": {"d:1": part, "g:1": {"fam": "g", "cc": False}}}), \
                    mock.patch.object(ss, "DOWNLOADS_HAIR_IN_GAME", on):
                got, _ = self.put(more={"style": "d:1", "hair": "brown"}, seen=seen, hair=worn)
            self.assertEqual((seen["kw"].get("hair_part"), seen["saved"][1], got.get("off")),
                             ("d:1", ("DOWNLOADS_HAIR_IN_GAME",), None) if on else (None, None, ["style"]))

    def test_hair_in_a_colour_of_its_own_goes_in(self):
        """(2201) Downloads hair in its own colour was dropped on a Sim with one of the game's hair colours and no other custom look. (2218) A custom
        colour the style doesn't come in is said to be left out. (2214) and (then) the brows are named for the colour they'll really have."""
        from studio import cc_check
        from studio import studio_server as ss
        blue, pink = "0000000a-1111-2222-3333-444444444444", "0000000b-1111-2222-3333-444444444444"
        part = {"key": "d:1", "fam": "dl", "sex": "u", "ages": 0xFFFF, "colour": "brown", "name": "x", "tone": blue, "cc": True}
        with mock.patch.object(ss, "photo_hair_db", lambda p: {"parts": [part], "by_key": {"d:1": part, "g:1": {"fam": "g", "cc": False}}}), mock.patch.object(cc_check, "CUSTOM_LOOKS", True):
            for more, own, left in (({}, blue, None), ({"hairg": pink, "fmt": ss.PHOTO_FORMAT}, blue, ["hair colour"])):
                with self.subTest(more=more):
                    seen = {}
                    got, _ = self.put(more={"style": "d:1", "hair": "brown", **more}, seen=seen, hair="d:1")
                    self.assertEqual((seen["kw"].get("hair_part"), seen["kw"].get("own_hair"), got.get("off")), ("d:1", own, None))
                    self.assertEqual(got.get("left"), left)
            seen = {}
            with mock.patch("studio.savedsim.pick_own_hair", lambda *a: None):   # (the game's own style, which doesn't come in pink)
                got, _ = self.put(more={"style": "g:1", "hair": "brown", "hairg": pink, "fmt": ss.PHOTO_FORMAT}, seen=seen, hair="g:1")
            self.assertEqual((seen["kw"].get("own_hair"), "hairg" in seen["spec"], got.get("left")), (None, False, ["hair colour"]))

    def test_made_hair_put_in_at_once(self):
        """(933) Hair made a moment ago wasn't in the list yet, so they went in wearing the style it was made from. (934) And in a colour the made
        hair isn't listed under, the game took it off again."""
        from studio import studio_server as ss
        style = {"style": "1c050000:00000001", "hair": "brown"}
        part = {"key": style["style"], "fam": "made", "sex": "u", "ages": 0xFFFF, "colour": "blond", "name": "x"}
        seen = {}
        def db(planner):
            return {"parts": [part], "by_key": {part["key"]: part}} if seen["ready"] else {"parts": [], "by_key": {}}
        with mock.patch.object(ss, "photo_hair_db", db), mock.patch.object(ss, "_hair_switch", lambda planner, made, s: "MADE_HAIR_IN_GAME"), \
                mock.patch.object(ss, "_style_made_from", lambda made, s: s):
            got, _ = self.put(more=style, seen=seen, hair=part["key"])
        self.assertEqual((seen["kw"]["hair_part"], seen["spec"]["hair"]), (part["key"], "blond"))
        self.assertNotIn("off", got)
        for key in ("outfit", "bottom"):
            seen = {}
            with mock.patch.object(ss, "BOTTOM_IN_GAME", True):
                self.put(more={key: "1c050000:00000002"}, seen=seen)
            self.assertEqual(seen["ready"], ["DL", "DL"], "made clothes too: once before anything is looked up, once after the details")

    def put(self, found_after_ready=True, more=None, refuse=False, new="Sims 2 Tracker Face details Bea.package", crash=False, seen=None, hair=None, hairs=None, bottom=None, wear="", outfits=None, painted=()):
        from studio import dbpf_write, savedsim
        from studio import studio_server as ss
        seen = {} if seen is None else seen
        seen.update({"details": None, "ready": [], "names": None, "undone": []})

        class Install:
            idx = {"outfits": outfits or {}}

            def ready(self, folder):
                seen["ready"].append(folder)

        class Planner:
            install = Install()

            def game_faces(self):
                return {}

            def _hair_db(self):
                return {"by_key": hairs or {}}

            def overlay_layer(self, fam, age, sex):
                return ("##0x1c050000!details", 6, 20) if found_after_ready and seen["ready"] else None

        class Made:
            downloads, saved_sims, home = "DL", "SS", os.path.join("nowhere", "made")

            def manifest(self):   # (1275: nothing of theirs in the game yet)
                return {"made": []}

            def save(self, stem, raw, world, what, **kw):
                seen["saved"] = (what, kw.get("uses"))
                if crash:
                    raise RuntimeError("odd")
                if refuse:
                    raise dbpf_write.Refused("The saved Sim's face material has a layer the game's own faces don't use.")
                return {"file": stem + ".package"}

            def undo(self, file, place):
                seen["undone"].append((file, place))

        class H:
            def _get_planner(self):
                return Planner()

            def _planner_ready(self, planner):
                return True

        class SC:
            def photo_sims(self):
                return {"sims": [dict(FaceDetailsIntoTheGame.SPEC, **(more or {}))]}

        def details(planner, install, made, spec):
            seen["details"] = spec
            return "fam-guid", new

        def make(planner, install, spec, names, age, **kw):
            seen["names"], seen["spec"], seen["kw"] = names(spec, 3), spec, kw
            return {"file": "Sims 2 Tracker Bea", "raw": b"x", "age": "Adult", "held": 0, "kept_clothes": False, **({"hair": hair} if hair else {}), "bottom": bottom, "wear": wear}
        with mock.patch.object(ss, "DETAILS_IN_GAME", True), mock.patch.object(ss, "AGE_LINES_IN_GAME", False), \
                mock.patch.object(ss, "_ingame_place", lambda h, sc, hood: ("game", "install", Made())), \
                mock.patch.object(ss, "_game_running", lambda: False), mock.patch.object(ss, "_details_into_game", details), \
                mock.patch.object(ss, "_saved_sim_world", lambda *a: mock.Mock()), \
                mock.patch.object(ss, "_photo_names", lambda sp, stage, planner=None: ["skin", "eyes", *painted, "brows"]), \
                mock.patch.object(ss, "photo_makeup", lambda: {}), mock.patch.object(savedsim, "make", make):
            got = ss.photo_sim_into_game(H(), SC(), {"id": self.SPEC["id"], "hood": "x"})
        return got, seen

    def test_clothes_not_for_every_day_are_named(self):
        """1096: the window says which wear the clothes chosen went in as, and nothing for everyday ones."""
        self.assertEqual([self.put(wear=w)[0].get("wear") for w in ("formal", "")], ["formal", None])

    def test_clothes_not_for_every_day_have_a_switch(self):
        """(1133, 1134) Tracker's changes says what they wear; and like the other things that reach the game, it can be switched off."""
        from studio import studio_server as ss
        self.assertTrue(ss.WEAR_IN_GAME, "seen on the Legacy copy, 26 Dec 2026")
        self.assertEqual([self.put(wear=x)[1]["saved"] for x in ("swimwear", "")],
                         [("the saved Sim “Bea” as an adult in swimwear", ("WEAR_IN_GAME",)), ("the saved Sim “Bea” as an adult", None)])
        rec = {"place": "savedsims", "uses": ["WEAR_IN_GAME"]}
        self.assertEqual((ss._made_switched_on(rec), ss._made_switched_on({"place": "savedsims"})), (True, True))
        outfits = {"a:1": ["afbodygown_red", 0, 8, 1, 32, 8, 0], "a:2": ["afbodydress_red", 0, 8, 1, 7, 8, 0]}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        planner = face3d.Planner(tmp.name)
        planner.install.idx = {"outfits": outfits}
        ages = {"Child": "age", "Teen": "age", "Elder": "age"}
        self.assertEqual(ss.clothes_in_game(planner, "a:1", "f"), ages)
        with mock.patch.object(ss, "WEAR_IN_GAME", False):
            self.assertEqual((ss._made_switched_on(rec), ss._made_switched_on({"place": "savedsims"})), (False, True))
            self.assertEqual((ss.clothes_in_game(planner, "a:1", "f"), ss.clothes_in_game(planner, "a:2", "f")), (dict.fromkeys(("Child", "Teen", "Adult", "Elder"), "off"), ages))
            got, seen = self.put(more={"outfit": "a:1", "bottom": "a:9"}, outfits=outfits)
            self.assertEqual((got["kept_clothes"], seen["spec"].get("outfit"), seen["spec"].get("bottom")), ("off", None, None))
            self.assertEqual(self.put(more={"outfit": "a:2"}, outfits=outfits)[1]["spec"]["outfit"], "a:2")
        self.assertEqual(self.put(more={"outfit": "a:1"}, outfits=outfits)[1]["spec"]["outfit"], "a:1")

    def test_age_lines_held_back_and_details_worn(self):
        got, seen = self.put()
        self.assertNotIn("error", got)
        self.assertNotIn("agel", seen["details"], "age lines stay out while AGE_LINES_IN_GAME is off")
        self.assertIn("marks", seen["details"])
        self.assertEqual(seen["ready"], ["DL"], "Downloads read again after the details are made")
        self.assertIn("##0x1c050000!details", seen["names"], "the saved Sim wears them")

    def test_details_not_found_again_is_said(self):
        got, seen = self.put(found_after_ready=False)
        self.assertIn("couldn't be found again", got.get("error", ""))
        self.assertEqual(seen["undone"], [("Sims 2 Tracker Face details Bea.package", "downloads")])

    def test_details_made_now_come_out_when_the_sim_is_refused(self):
        """(Short sitting, 16 Dec) the saved Sim was refused, but the face details made for them a moment before stayed
        in Downloads. They come out again; details made earlier (found, not made now) and a Sim that goes in stay."""
        got, seen = self.put(refuse=True)
        self.assertIn("layer the game's own faces don't use", got.get("error", ""))
        self.assertEqual(seen["undone"], [("Sims 2 Tracker Face details Bea.package", "downloads")])
        got, seen = self.put(refuse=True, new=None)
        self.assertEqual(seen["undone"], [], "already in the game before: left for the made list's Undo")
        got, seen = self.put()
        self.assertNotIn("error", got)
        self.assertEqual(seen["undone"], [])
        self.assertEqual(got["details"], ["Sims 2 Tracker Face details Bea.package"], "named, for a family put in together")

    def test_details_made_now_come_out_on_anything_unexpected(self):
        """(audit 20 Dec) an unexpected error left the face details made a moment before in Downloads."""
        seen = {}
        with self.assertRaises(RuntimeError):
            self.put(crash=True, seen=seen)
        self.assertEqual(seen.get("undone"), [("Sims 2 Tracker Face details Bea.package", "downloads")])

    def test_age_lines_left_out_until_switched_on(self):
        from studio import studio_server as ss
        with mock.patch.object(ss, "AGE_LINES_IN_GAME", False):
            self.assertEqual(ss._details_spec({"agel": 1, "marks": []}), {"marks": []})


if __name__ == "__main__":
    unittest.main()
