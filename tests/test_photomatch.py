"""Phase 2 of the end-of-work plan: photo Sims can wear custom skins, colours and make-up (by GUID), and Studio's
hairstyles are chosen by their parts' fields."""
import hashlib
import json
import os
import re
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import face3d  # noqa: E402
import pagefiles  # noqa: E402
import helpers  # noqa: E402
from studio import studio_server as studio  # noqa: E402
from test_face3d import CC, cc_material, cc_prop, cc_refs, cc_texture  # noqa: E402

SKIN = "6a1c6f3e-0b4e-4a35-9d0e-1c2b3a4d5e6f"
LIP = "11111111-2222-4333-8444-555555555555"
BROW = "21111111-2222-4333-8444-555555555555"
EYE = "31111111-2222-4333-8444-555555555555"
HAIRC = "41111111-2222-4333-8444-555555555555"
OLD = {"name": "Ann", "sex": "f", "fit": {"uumodnosesmallbig": 0.25}, "tone": 2, "eye": "green", "brow": "combed", "hair": "red",
       "style": "", "sname": "", "outfit": "", "oname": "", "photo": "", "pick": 0, "strength": 1.5, "v": 2}


def props(**fields):
    d = b"\xe0\x50\xe7\xcb" + struct.pack("<HI", 2, len(fields))
    for k, v in fields.items():
        d += cc_prop("s" if isinstance(v, str) else "u", k.encode(), v.encode() if isinstance(v, str) else v)
    return d


def overlay(name, family, sub, bin_, layer, flags=0):
    return props(type="textureoverlay", name=name, family=family, subtype=sub, bin=bin_, layer=layer, age=222, gender=3, species=1, flags=flags)


class Index(unittest.TestCase):
    def test_clothes_that_say_what_they_are_in_the_older_way(self):
        """(962) 90 of the game's outfits have "parts" and no "outfit": listed like the others, and what the game hides stays out. A pet's body,
        marked the same way, isn't clothes, and neither are the hats the game lists so."""
        with tempfile.TemporaryDirectory() as tmp:
            old = dict(type="skin", age=2, gender=1, category=7, flags=0, version=5, species=1, shapekeyidx=1, numoverrides=1, override0subset="body",
                       override0resourcekeyidx=2, hairtone="", family="")
            game = helpers.package(os.path.join(tmp, "Skins.package"), [
                (face3d.T_GZPS, 0x2C17B74A, n, props(**{**old, **change}), False) for n, change in enumerate((
                    dict(name="CFbodyDressSpring_fish", parts=8), dict(name="cfbodydress_lemon", outfit=8), dict(name="cftoptee_red", outfit=4, parts=8),
                    dict(name="cfbodydiver_tan", parts=8, flags=9), dict(name="fubody", parts=8, species=8), dict(name="cfhat_red", parts=1),
                    dict(name="cfbodyparka_red", parts=8, category=4096)))])
            idx = face3d._merge_index(face3d._scan_packages([(game, False)]), [game], 1, "sig")
            got = {v[0]: v[5] for v in idx["outfits"].values()}
            self.assertEqual(got, {"cfbodydressspring_fish": 8, "cfbodydress_lemon": 8, "cftoptee_red": 4, "cfbodydiver_tan": 8, "cfbodyparka_red": 8})
            self.assertEqual(idx["gzps"], {}, "the game's hats aren't added to its hair")
            p = face3d.Planner(tmp, None)
            p.install.idx = idx
            names = lambda cat: [idx["outfits"][k][0] for k in p.outfit_choices(1, "f", cat)]
            self.assertEqual(names("everyday"), ["cfbodydress_lemon", "cfbodydressspring_fish", "cftoptee_red"])
            self.assertEqual(names("outerwear"), ["cfbodyparka_red"])

    def test_custom_overlays_and_skin_faces_found_and_resolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "Downloads")
            res = []
            for n, (name, fam, sub, bin_, layer, tex) in enumerate((
                    (b"my lipstick", LIP, 2, 10, 90, b"mylip"), (b"my brows", BROW, 1, 3, 80, b"mybrow"), (b"my eyes", EYE, 3, 11, 0, b"myeye"))):
                i = 0x100 + 0x10 * n
                res += [(face3d.T_OVERLAY, CC, i, overlay(name.decode(), fam, sub, bin_, layer), False),
                        (face3d.T_3IDR, CC, i, cc_refs([(face3d.T_TXMT, i + 1)]), False),
                        (face3d.T_TXMT, CC, i + 1, cc_material(tex, tex, b"none", b"SimSkin"), False),
                        (face3d.T_TXTR, CC, i + 2, cc_texture(tex), False)]
            # a pet's coat (subtype 5) and an overlay with no family: neither is make-up a Sim can wear
            res += [(face3d.T_OVERLAY, CC, 0x200, overlay("coat", "51111111-2222-4333-8444-555555555555", 5, 0, 0), False),
                    (face3d.T_OVERLAY, CC, 0x201, props(type="textureoverlay", name="x", subtype=2, bin=10, layer=90), False)]
            # a custom skin tone's face part, for adult women
            res += [(face3d.T_GZPS, CC, 0x300, props(type="skin", name="myskin_face", outfit=2, age=8 | 64, gender=1, skintone=SKIN), False),
                    (face3d.T_3IDR, CC, 0x300, cc_refs([(face3d.T_TXMT, 0x301)]), False),
                    (face3d.T_TXMT, CC, 0x301, cc_material(b"myskin_face", b"myskin-face", b"none", b"SimSkin"), False),
                    (face3d.T_TXTR, CC, 0x302, cc_texture(b"myskin-face"), False)]
            helpers.package(os.path.join(dl, "Faces", "mine.package"), res)
            game = helpers.package(os.path.join(tmp, "Skins.package"), [
                (face3d.T_OVERLAY, 0x2C17B74A, 9, overlay("game lipstick", "61111111-2222-4333-8444-555555555555", 2, 10, 90), False)])
            cc = face3d.Install._cc_packages(dl)
            idx = face3d._merge_index(face3d._scan_packages([(game, False)] + [(p, True) for p in cc]), [game] + cc, 1, "sig")
            ov = idx["overlays"]
            self.assertEqual(sorted(v[3] for v in ov.values()), ["brows", "eye", "lipstick"], "only a Sim's, and only custom content's")
            self.assertEqual(ov["1c050000:00000100"][:4], ["my lipstick", 1, LIP, "lipstick"])
            self.assertEqual(list(idx["skinfaces"].values()), [["myskin_face", 1, SKIN, 8 | 64, 1]])

            p = face3d.Planner(tmp)
            p.install.idx = idx
            self.assertEqual(p.skin_face(SKIN, 3, "f"), "##0x1c050000!myskin-face")
            self.assertIsNone(p.skin_face(SKIN, 3, "m"), "made for women only")
            self.assertIsNone(p.skin_face("00000002-0000-0000-0000-000000000000", 3, "f"), "the game's tones are named as before")
            self.assertEqual(p.overlay_layer(LIP, 3, "f"), ("##0x1c050000!mylip", "lipstick", 90))
            self.assertIsNone(p.overlay_layer("71111111-2222-4333-8444-555555555555"))
            # (8.44) one made for a hair colour or skin tone: the Sim's own first, any other only when `only` isn't asked
            tone = "0000000%d-0000-0000-0000-000000000000"
            brow = next(v for v in ov.values() if v[3] == "brows")
            was, brow[8:] = brow[8:], [tone % 2, tone % 0]
            self.assertTrue(p.overlay_layer(BROW, 3, "f", hair=tone % 1))
            self.assertIsNone(p.overlay_layer(BROW, 3, "f", hair=tone % 1, only=True))
            self.assertTrue(p.overlay_layer(BROW, 3, "f", hair=tone % 2, only=True))
            brow[8:] = [tone % 0, tone % 2]
            self.assertIsNone(p.overlay_layer(BROW, 3, "f", hair=tone % 2, skin=LIP, only=True))
            brow[8:] = [tone % 2, ""]
            other = [ov["1c050000:00000100"][0], brow[1], BROW, "brows", 80, 255, 255, 0, tone % 1, ""]
            ov["1c050000:00000100"], lip = other, ov["1c050000:00000100"]
            self.assertEqual([p.overlay_layer(BROW, 3, "f", hair=tone % n)[0] for n in (1, 2)], ["##0x1c050000!mylip", "##0x1c050000!mybrow"])
            ov["1c050000:00000100"], brow[8:] = lip, was

            # a photo Sim wearing them: each custom layer in the game's order, the game's values beside them unused
            spec = studio._photo_spec(dict(OLD, skin=SKIN, eyeg=EYE, cmk={"lipstick": LIP, "brows": BROW}))
            self.assertEqual(studio._photo_names(spec, 3, p), ["##0x1c050000!myskin-face", "##0x1c050000!myeye", "##0x1c050000!mylip", "##0x1c050000!mybrow"])
            self.assertEqual(studio._photo_names(spec, 3), ["afface-s2", "uuface-eye-green", "uuface-browcombed-red"], "without the index: the game's values")
            man = dict(spec, sex="m")   # (the skin is made for women: a man is drawn in his game tone)
            self.assertEqual(studio._photo_names(man, 3, p)[0], "amface-s2")
            self.assertEqual(studio.photo_parent(spec, planner=p)["skin_guid"], SKIN, "the custom skin's body too")
            self.assertEqual(studio.photo_parent(studio._photo_spec(OLD), planner=p)["skin_guid"], "")


class Spec(unittest.TestCase):
    def test_old_photo_sims_unchanged_and_new_fields_checked(self):
        old = studio._photo_spec(dict(OLD))
        self.assertNotIn("fmt", old)
        self.assertEqual(studio._photo_spec(old), old, "an older photo Sim opens and saves exactly as before")
        new = studio._photo_spec(dict(OLD, skin=SKIN, hairg=HAIRC, cmk={"lipstick": LIP}))
        self.assertEqual((new["fmt"], new["skin"], new["hairg"], new["cmk"]), (2, SKIN, HAIRC, {"lipstick": LIP}))
        self.assertEqual(studio._photo_spec(new), new)
        self.assertEqual((new["tone"], new["hair"]), (2, "red"), "the game's values stay beside them")
        for bad in ({"skin": "00000002-0000-0000-0000-000000000000"}, {"skin": "not a guid"}, {"eyeg": 5}, {"cmk": {"tattoo": LIP}},
                    {"cmk": {"lipstick": "nope"}}, {"cmk": []}, {"fmt": 3}, {"fmt": 2, "skin": SKIN.upper()}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio._photo_spec(dict(OLD, **bad))
        self.assertNotIn("fmt", studio._photo_spec(dict(OLD, fmt=2)), "nothing custom: written as before")

    def test_genes_carry_custom_colours(self):
        g = studio.photo_genes(studio._photo_spec(dict(OLD, skin=SKIN, eyeg=EYE, hairg=HAIRC)), "0123456789abcdef")
        self.assertEqual((g["raw"]["1"], g["raw"]["2"], g["raw"]["3"], g["raw"]["6"]), ([HAIRC] * 2, [SKIN] * 2, [EYE] * 2, [SKIN] * 2))
        plain = studio.photo_genes(studio._photo_spec(dict(OLD)), "0123456789abcdef")
        self.assertNotIn(SKIN, plain["raw"]["2"])


class HairByFields(unittest.TestCase):
    def test_photo_hair_chosen_by_fields(self):
        fam = "1f81d7fd-60f4-4f94-bd34-66d4b6c67ff7"
        brown = "00000002-0000-0000-0000-000000000000"

        class Install:
            idx = {"pkgs": ["game", "cc"], "cc_from": 1, "gzps": {
                "a:1": ["afhairbob_brown", 0, fam, 8, [["hair", 2]], 0, 895, 1, brown],                  # plain hair
                "a:2": ["afhairbob_brown", 0, fam, 8, [["hair", 2]], 9, 888, 1, brown],                  # a hidden copy
                "a:3": ["afhairhattrucker_brownhat_brown", 0, fam, 8, [["hair", 2]], 2, 7, 1, brown],    # a hat (flag 2)
                "a:4": ["afhairsanta_brown", 0, fam, 8, [["hat", 2]], 24, 7, 1, brown],                  # a hat (its subset)
                "a:5": ["afhairformalbun_brown", 0, fam, 8, [["hair", 2]], 0, 32, 1, brown],             # not everyday
                "c:6": ["s2t_teal_afhairbob_brown_1", 1, "", 8, [], 0, 895, 1, brown],                   # Studio's own recolour
                "c:7": ["My Long Hair", 1, "", 16, [], 0, 7, 3, "a1111111-2222-4333-8444-555555555555"],  # Downloads hair, any name
                "a:8": ["emhairshort_grey", 0, "", 16, [["hair", 2]]],                                   # read without the fields
            }}

        class Planner:
            install = Install()

        pl = Planner()
        db = studio.photo_hair_db(pl)
        self.assertEqual(sorted(db["by_key"]), ["a:1", "a:8", "c:6", "c:7"])
        self.assertEqual(db["by_key"]["a:1"]["ages"], 8 | 64, "adult hair with a family is young adults' too, as the game makes it")
        self.assertEqual((db["by_key"]["c:6"]["colour"], db["by_key"]["c:6"]["sex"]), ("brown", "f"), "by its hairtone and gender")
        self.assertEqual((db["by_key"]["c:7"]["colour"], db["by_key"]["c:7"]["sex"]), ("", "u"))
        self.assertIs(studio.photo_hair_db(pl), db, "kept while the index is the same")
        self.assertEqual([(studio.hat_hair(pl, k) or {}).get("ages") for k in ("a:3", "a:1", "z:9")], [8, None, None], "(974) a hairstyle with a hat can be drawn in Make for the game")
        # (1273) a hat made here, for teens only: by its own fields, as its name isn't the game's
        with mock.patch.dict(Install.idx["gzps"], {"c:9": ["s2t_teal_tfhairhattrucker_1", 1, "", 4, [["hair", 2]], 2, 7, 1, brown], "c:10": ["My Beret", 1, "", 4, [["hat", 2]], 0, 7, 2, brown],
                                                   "c:11": ["My Bob", 1, "", 4, [["hair", 2]], 0, 7, 1, brown]}):
            self.assertEqual([(h["sex"], h["ages"]) if (h := studio.hat_hair(pl, k)) else None for k in ("c:9", "c:10", "c:11")], [("f", 4), ("m", 4), None])
        # (1020) through the drawing itself: let past the "isn't made for them" stop, as far as turning the Sim's head
        class Drawn(Exception):
            pass

        def drawn(*a):
            raise Drawn()
        pl._hair_db, pl._pose_turns = (lambda: {"by_key": {}}), drawn
        for age, sex, key, how in ((3, "f", "a:3", Drawn), (3, "m", "a:3", studio.Bad), (2, "f", "a:3", studio.Bad), (3, "f", "z:9", studio.Bad)):
            with self.assertRaises(how, msg=key):
                studio.wear_on(pl, "game", {}, age, sex, "", hair=key)
        Install.idx = dict(Install.idx, gzps={"a:1": Install.idx["gzps"]["a:1"]})
        self.assertEqual(list(studio.photo_hair_db(pl)["by_key"]), ["a:1"], "made again when the index is read again")
        self.assertEqual([x[0] for x in studio.wardrobe(pl, 3, "f", "hair")], ["a:1"])

    def test_make_for_the_game_finds_every_hairstyle(self):
        """(941) Hair colours' Find gave nothing for "Caesar bald": its list goes by names, and that one has "bald" in it and a gap."""
        from unittest import mock
        fam = "1f81d7fd-60f4-4f94-bd34-66d4b6c67ff7"
        row = lambda name, ages=8, pkg=0: [name, pkg, fam, ages, [["hair", 2]], 0, 895, 1, ""]   # noqa: E731
        gzps = {"a:1": row("afhairbob_brown"), "a:2": row("tfhairbob_brown", 4), "a:3": row("amhaircaesar_bald_brown"), "a:4": row("tmhaircaesar_bald_brown", 4),
                "a:5": row("amhaircaesar_bald_brown_clone"), "a:6": row("amhairbald_bare_black"), "a:7": row("afhairmohawk_green"), "c:8": row("afhairodd_green", 8, 1), "a:9": row("afhairhatbaker_black"),
                "a:b": row("afhairup2_ep5_red"), "a:d": row("afhairhatballcapupep3_red"), "a:h": row("afhairhatfirefighter_helmetyellow_red"), "a:c": row("afhair70s_long_blond"), "a:f": row("afhairhatearmuffs_whitepink_brown"), "a:g": row("cfhairpigtails_brown", 2), "a:e": row("amhairhataviator_blck_black"),
                # (1101) copies with no catalogue entry, which a colour can't be made from: read before the real one, or the only one there is
                "0:1": row("afhairbob_brown"), "0:2": row("tfhairbob_brown", 4), "0:3": row("afhairtownie_brown"), "0:4": row("afhairhatelf_bluehair"), "0:5": row("amhaircaesar_bald_brown")}
        gzps = {k: gzps[k] for k in sorted(gzps)}
        catalogue = lambda key: None if key.startswith(("0:", "c:")) else ({}, [])   # noqa: E731   (Downloads' own aren't in the game's catalogue)

        class Planner:
            install = type("I", (), {"idx": {"pkgs": ["game", "cc"], "cc_from": 1, "gzps": gzps}})()

            def _hair_db(self):
                return {"parts": [{"key": k, "name": gzps[k][0], "sex": "f", "stem": stem, "colour": "brown", "clone": False, "ages": gzps[k][3]}
                                  for k, stem in (("0:1", "bob"), ("0:2", "bob"), ("0:3", "townie"), ("a:1", "bob"), ("a:2", "bob"))]}

        with mock.patch.object(studio, "_make_ready", lambda *a: (Planner(), None, type("M", (), {"downloads": None})())), \
                mock.patch.object(studio, "_recolour_source", lambda *a: type("S", (), {"catalogue": staticmethod(catalogue)})), \
                mock.patch.object(studio, "_cc_file", lambda _p, pi, _d=None: "mine.package" if pi else ""):
            got = {x["label"]: x["key"] for x in studio.make_items(None, None, {"kind": ["hair"]})["items"]}
            found = studio.make_items(None, None, {"kind": ["hair"], "find": ["Caesar"]})
            aged = {a: studio.make_items(None, None, {"kind": ["hair"], "age": [a]}) for a in ("teen", "adult", "child")}
            by = {f: [x["label"] for x in studio.make_items(None, None, {"kind": ["hair"], "find": [f]})["items"]] for f in ("5", "2", "70s", "up2", "ep", "3", "capup", "pigt", "igtai", "girl")}
            who = {x["label"]: x["who"] for x in studio.make_items(None, None, {"kind": ["hair"]})["items"]}
        self.assertEqual({k: v for k, v in got.items() if "hat" not in k}, {"Bob, brown": "a:1", "Caesar bald, brown": "a:3", "Mohawk, green": "a:7", "Mine": "c:8",   # (1089: Downloads' too, by its file)
                                                                                 "Up 2, red": "a:b", "70s long, blond": "a:c", "Pigtails, brown": "a:g"}, got)   # (1011: numbers in a name too)
        self.assertEqual(got["Aviator hat, black, black hair"], "a:e")   # (1089: "blck")
        self.assertEqual(found["total"], 1)
        # (1090) the Age filter goes by every age a style is made for, not only by a hat's
        self.assertEqual([sorted(x["label"] for x in aged["teen"]["items"]), aged["adult"]["total"], [x["label"] for x in aged["child"]["items"]], aged["adult"]["ages"]],
                         [["Bob, brown", "Caesar bald, brown"], len(got) - 1, ["Pigtails, brown"], ["child", "teen", "adult"]])
        self.assertEqual({x["label"]: x["key"] for x in aged["teen"]["items"]}, {"Bob, brown": "a:2", "Caesar bald, brown": "a:4"})   # (that age's own)
        self.assertFalse({"by_age", "sex"} & set(aged["teen"]["items"][0]))
        self.assertEqual((who["Pigtails, brown"], who["Bob, brown"], who["Caesar bald, brown"]), ("girls", "women", "men"))   # (1115)
        # (1039) a file name's pack number is nowhere to be seen, so Find doesn't go by it. The name itself still counts
        # (1061) nor by other digits only its name in the game's files has. A hat's name is in words, and its pack isn't looked for by its letters (1087)
        self.assertEqual(by, {"5": [], "2": ["Up 2, red"], "70s": ["70s long, blond"], "up2": ["Up 2, red"], "ep": [], "3": [],
                              # (1108: nor "ep" inside a word, "whitepink" here; from three letters, where a word starts or ends)
                              "capup": ["Ball cap up hat, red hair"], "pigt": ["Pigtails, brown"], "igtai": ["Pigtails, brown"], "girl": ["Pigtails, brown"]})

    def test_downloads_list_while_a_long_job_holds_the_folder(self):
        """(1110) with a list to give already it's given after a moment, marked waiting, and the page asks again; read afresh otherwise."""
        from unittest import mock
        read = []

        class Install:
            idx = {"pkgs": ["game"], "cc_from": 1, "gzps": {}}

            def ready(self, downloads):
                read.append(downloads)
        planner = type("P", (), {"install": Install(), "_hair_db": lambda self: {"parts": []}})()
        ask = lambda: studio.make_items(None, None, {"kind": ["hair"], "from": ["downloads"]})   # noqa: E731
        with mock.patch.object(studio, "_make_ready", lambda *a: (planner, None, type("M", (), {"downloads": "dl"})())), \
                mock.patch.object(studio, "_recolour_source", lambda *a: type("S", (), {"catalogue": None})):
            self.assertEqual((ask(), read), ({"items": [], "total": 0, "whats": [], "ages": []}, ["dl"]))
            with planner.__dict__["_work"]:
                self.assertEqual((ask().get("waiting"), read), (True, ["dl"]))
            self.assertEqual((ask().get("waiting"), read), (None, ["dl", "dl"]))

    def test_who_a_style_is_for(self):   # (1115)
        who = lambda ages, sex: studio.who_ages(ages.split(), sex)   # noqa: E731
        self.assertEqual([who("elder", "f"), who("child", "m"), who("toddler child", "f"), who("teen adult elder", "f"), who("child adult", "f"), who("child adult", "m"), who("child adult", "u")],
                         ["elder women", "boys", "girls", "women", "women and girls", "men and boys", "everyone"])


class MadeClothes(unittest.TestCase):
    def test_made_and_custom_clothes_offered_whatever_their_names(self):
        class Install:
            idx = {"pkgs": ["game", "made"], "cc_from": 1, "outfits": {
                "a:1": ["afbodyjeans_blue", 0, 8, 1, 1, 8, 0],
                "m:2": ["s2t_teal_afbodyjeans_blue_1", 1, 8, 1, 1, 8, 0],     # Studio's own recolour
                "m:3": ["s2t_teal_amtopshirt_1", 1, 8, 2, 1, 4, 0],           # a man's
                "m:4": ["s2t_hidden_1", 1, 8, 1, 1, 8, 1],                    # hidden from Create-a-Sim
                "m:5": ["Nice Dress", 1, 8, 1, 32, 8, 0]}}                   # formal only

        class Planner:
            install = Install()

            def outfit_choices(self, age, sex, cat):   # (the game's own rule: by the age's letter)
                return ["a:1"] if (age, sex, cat) == (3, "f", "everyday") else []
        self.assertEqual(studio.studio_outfits(Planner(), 3, "f", "everyday"), ["a:1", "m:2"])
        self.assertEqual(studio.studio_outfits(Planner(), 3, "f", "formal"), ["m:5"])
        self.assertEqual(studio.studio_outfits(Planner(), 3, "m", "everyday"), ["m:3"])

    def test_body_shops_names_are_offered_from_downloads(self):
        """(1156) What Body Shop makes from one of the game's Create-a-Sim copies keeps its "CASIE_" name, and wasn't in any list."""
        class Install:
            idx = {"pkgs": ["game", "made"], "cc_from": 1, "outfits": {
                "g:1": ["casie_afbodygown_red", 0, 8, 1, 1, 8, 0], "g:2": ["casie_afbottomjeans_red", 0, 8, 1, 1, 16, 0],   # the game's own
                "m:1": ["casie_afbodygown_teal", 1, 8, 1, 1, 8, 0], "m:2": ["casie_aftopshirt_teal", 1, 8, 1, 2, 4, 0], "m:3": ["casie_afbottomjeans_teal", 1, 8, 1, 1, 16, 0],
                "m:4": ["casie_aftopnaked_nude_s2", 1, 8, 1, 1, 4, 0], "m:5": ["casie_afbodygown_blue", 1, 8, 1, 1, 8, 1]}}   # a skin's bare top, and one that's hidden

        class Planner:
            install = Install()

            def outfit_choices(self, age, sex, cat):
                return []
        p = Planner()
        self.assertEqual((studio.studio_outfits(p, 3, "f", "everyday"), studio.other_everyday(p, 3, "f"), studio.studio_bottoms(p, 3, "f")), (["m:1"], ["m:2"], ["m:3"]))
        self.assertEqual([x[0] for x in studio.wardrobe(p, 3, "f", "outfit")], ["m:1", "m:2"])


class SkinNames(unittest.TestCase):
    def test_a_skin_named_only_as_a_game_tone_shows_its_file_name(self):
        pkg = os.path.join("Downloads", "Skins", "SleepyTabby_Imperfection_Ebony.package")
        self.assertEqual(studio.custom_skin_name("Light", pkg), "SleepyTabby Imperfection Ebony")
        self.assertEqual(studio.custom_skin_name("medium-dark", pkg), "SleepyTabby Imperfection Ebony")
        self.assertEqual(studio.custom_skin_name("", pkg), "SleepyTabby Imperfection Ebony")
        self.assertEqual(studio.custom_skin_name("Warm Coffee", pkg), "Warm Coffee", "its own name when it has one")
        self.assertEqual(studio.custom_skin_name("Light", ""), "Light", "no package to name it by")
        self.assertEqual(studio.custom_skin_name("", ""), "Custom")


class CustomSkinLight(unittest.TestCase):
    def test_no_custom_skin_from_a_face_too_dark_to_read(self):
        """(13 Dec 2026) a custom skin is suggested only when the face reads at L* 30 or lighter: on Google's Monk
        Skin Tone photos no well-lit face read darker, and the darker readings were dim photos (STAGE_LEDGER)."""
        page = pagefiles.page_text(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web"), "scene.js")   # (8.33: with its parts)
        self.assertIn("const CUSTOM_SKIN_MIN_L = 30;", page)
        calls = re.findall(r"const sk = (.*?)customColour\(", page)
        self.assertEqual(len(calls), 2, "the photo reader and Check for closer matches")
        self.assertTrue(all("skinLitEnough(" in c for c in calls))


class Marks(unittest.TestCase):
    def test_marks_checked_and_drawn_as_one_layer(self):
        mole = {"k": "mole", "u": 0.4, "v": 0.55, "r": 0.004, "e": 1.2, "t": 0.3, "c": "#5a3a2a", "a": 0.8, "where": "left cheek"}
        freck = {"k": "freckles", "u": 0.5, "v": 0.5, "r": 0.05, "e": 1, "t": 0, "c": "#8a5a40", "a": 0.5, "n": 20}
        spec = studio._photo_spec(dict(OLD, marks=[mole, dict(freck, off=True)]))
        self.assertEqual(spec["marks"][0], mole)
        self.assertTrue(spec["marks"][1]["off"])
        self.assertNotIn("fmt", spec, "marks need nothing custom")
        for bad in ([{"k": "tattoo", "u": 0, "v": 0, "c": "#000000"}], [dict(mole, c="red")], [dict(mole, extra=1)], [dict(mole, where="<b>")],
                    [mole] * 41, "mole", [dict(mole, off=False)], [dict(mole, u=7)], [dict(mole, r=1)]):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio._photo_spec(dict(OLD, marks=bad))

        class P:
            def __init__(self):
                self.pngs = {}

            def _png(self, key, maker):
                self.pngs.setdefault(key, maker())
                return self.pngs[key]
        p = P()
        tid = studio.marks_layer(p, spec["marks"], size=128)
        w, h, fmt, px = p.pngs[tid]
        self.assertEqual((w, h, fmt, len(px)), (128, 128, 0, 128 * 128 * 4))
        at = lambda u, v: px[4 * (int(v * 128) * 128 + int(u * 128)) + 3]
        self.assertGreater(at(0.4, 0.55), 150, "the mole is drawn where it was placed")
        self.assertEqual(at(0.5, 0.5), 0, "the freckles turned off aren't")
        self.assertEqual(studio.marks_layer(p, spec["marks"], size=128), tid, "the same marks, the same picture")
        self.assertIsNone(studio.marks_layer(p, [dict(mole, off=True)]), "none on: no layer")
        self.assertNotEqual(studio.marks_layer(p, [dict(freck)], size=128), tid)


if __name__ == "__main__":
    unittest.main()


class MorePhotos(unittest.TestCase):
    """(13 Dec 2026) Photos from other angles: kept beside the main photo when asked, checked like it, and used in the
    fit (each turned photo compared with the Sim drawn at its turn, wearing its own expression)."""

    def test_other_photos_kept_and_checked(self):
        more = [{"photo": "0123456789abcdef", "kind": "side", "yaw": 1.23456}, {"photo": "fedcba9876543210", "kind": "back", "yaw": 0}]
        spec = studio._photo_spec(dict(OLD, photos=more))
        self.assertEqual(spec["photos"][0], {"photo": "0123456789abcdef", "kind": "side", "yaw": 1.235})
        self.assertEqual(studio._photo_spec(spec), spec, "opens and saves the same")
        self.assertNotIn("fmt", spec, "other photos need nothing custom")
        self.assertNotIn("photos", studio._photo_spec(dict(OLD)), "none: written as before")
        for bad in ([dict(more[0], kind="top")], [dict(more[0], photo="../x")], [dict(more[0], photo=7)], [more[0]] * 6, "side",
                    [dict(more[0], yaw=9)], ["0123456789abcdef"]):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio._photo_spec(dict(OLD, photos=bad))

    def test_page_uses_the_other_photos_and_shows_the_sim_in_3d(self):
        page = pagefiles.page_text(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web"), "scene.js")   # (8.33: with its parts)
        for marker in ("const YAW_READ", "const ANGLE_KINDS", "const extraViews", "const joinViews", "photoExpr(m)", "const hairPh",
                       'id="scPh3d"', "data-ph-view", "data-ph-turn", "data-ph-tab", 'id="scPhMoreIn"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, page)
        self.assertEqual(page.count("PH.dlgView?.close?.()"), 3, "the 3D view is closed with the window and before a new one")
        self.assertNotIn("flatMoves", page, "the flat reading was measured and left out")


class LookAndHair(unittest.TestCase):
    """(13 Dec 2026) What the photo showed, kept with the Sim; hairstyle outlines seen from a turned photo."""

    def test_look_kept_and_checked(self):
        import base64
        grid = base64.b64encode(bytes(range(256)) * 2).decode()
        look = {"v": 1, "skin": {"forehead": "#c08a70", "cheekL": "#b07a60"}, "cast": [1.1, 1.0, 0.9], "hair": [{"turn": 0, "grid": grid}, {"turn": 0.9, "grid": grid}]}
        spec = studio._photo_spec(dict(OLD, look=look))
        self.assertEqual(spec["look"]["skin"], {"cheekL": "#b07a60", "forehead": "#c08a70"})
        self.assertEqual(studio._photo_spec(spec), spec, "opens and saves the same")
        self.assertNotIn("fmt", spec)
        for bad in ({"v": 2}, {"v": 1, "skin": {"ear": "#000000"}}, {"v": 1, "skin": {"nose": "red"}}, {"v": 1, "cast": [1, 1]},
                    {"v": 1, "cast": [9, 1, 1]}, {"v": 1, "hair": [{"turn": 0, "grid": "abc"}]}, {"v": 1, "hair": [{"turn": 0, "grid": grid}] * 7},
                    {"v": 1, "hair": [{"turn": 9, "grid": grid}]}, {"v": 1, "other": 1}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio._photo_spec(dict(OLD, look=bad))

    def test_outline_turned(self):
        # a thin slab across the head's front (x across, y depth, z up): wide seen face on, narrow from the side
        V = [(-0.08, -0.1, 0.1), (0.08, -0.1, 0.1), (0.08, -0.1, 0.2), (-0.08, -0.1, 0.2)]
        T = [(0, 1, 2), (0, 2, 3)]
        box = (-0.12, 0.12, 0.05, 0.25)
        count = lambda b: sum(bin(x).count("1") for x in b)
        front, side = count(studio.hair_outline(V, T, box)), count(studio.hair_outline(V, T, box, turn=1.5))
        self.assertGreater(front, 4 * max(1, side), "seen from the side, a slab across the face is thin")
        self.assertEqual(studio.hair_outline(V, T, box, turn=0.0), studio.hair_outline(V, T, box))

    def test_outline_turned_round_the_middle(self):
        # turned round the head's middle, a slab centred there stays centred; round the origin it would slide across
        V = [(0.12, -0.1, 0.1), (0.28, -0.1, 0.1), (0.28, -0.1, 0.2), (0.12, -0.1, 0.2)]
        T = [(0, 1, 2), (0, 2, 3)]
        box = (0.08, 0.32, 0.05, 0.25)
        def middle(b):
            cols = [i % 64 for i in range(64 * 64) if b[i >> 3] >> (i & 7) & 1]
            return sum(cols) / len(cols)
        self.assertAlmostEqual(middle(studio.hair_outline(V, T, box, turn=0.5, mid=(0.2, -0.1))), 31.5, delta=1.5)
        self.assertGreater(abs(middle(studio.hair_outline(V, T, box, turn=0.5)) - 31.5), 4)

    def test_page_guesses_sex_and_turns_hair(self):
        js = pagefiles.page_text(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web"), "scene.js")   # (8.33: with its parts)
        w = re.search(r"const SEX_W = \[([-0-9.,e]+)\], SEX_SURE = ([0-9.]+)", js)
        self.assertTrue(w, "the sex rule is in the page")
        self.assertEqual(len(w.group(1).split(",")), 129, "128 weights and the offset")
        self.assertEqual(float(w.group(2)), 0.9)
        self.assertIn("len = Math.sqrt(len) || 1", js, "features made unit length, as fitted")
        self.assertIn("&mid=${((mir ? -1 : 1) * map.mid[0]).toFixed(4)}", js, "turned outlines round the head's middle, mirrored for the server")
        self.assertIn("c[5] === own ? 2 : 0 : c[3] === want || !c[3] ? 1 : 0", js, "(2249) a Downloads colour that's only nearest to theirs isn't theirs")
        self.assertRegex(js, r"(?s)if \(of && of\[5\]\) \{ sp\.hairg = of\[5\];.{0,260}delete sp\.hairg; sp\.hair = of\[3\]", "(2253) their hair colour follows the style chosen")
        self.assertIn("out.sort((a, b) => (b[5] || 0) - (a[5] || 0) || last(a) - last(b) || has(b) - has(a) || b[3] - a[3] || !!a[2] - !!b[2])", js, "(2272) those that can't go into the game last, but bald ones; (2203) those in the Sim's colour first; (1283) of two with the same shape, the game's own")
        for name in ("const photoQuality = async", "const photoLookOf = (", "function headMapAt("):
            self.assertIn(name, js)


class ColourReading(unittest.TestCase):
    """(Phase 4b, items 20-25) Colour reading: the best-lit photo leads, hair from its middle tones, a clicked white or
    grey, the photo beside the chosen colours, and the tones lit like the photo (built, measured, off)."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.js = pagefiles.page_text(os.path.join(root, "studio", "web"), "scene.js")   # (8.33: with its parts)
        with open(os.path.join(root, "studio", "web", "studio.css"), encoding="utf-8") as f:
            cls.css = f.read()

    def test_the_whole_face_decides_skin_and_dark_hair(self):
        """(1221) Skin tone and hair colour from the whole face: the rule's file fits the model's numbers, and the page
        keeps to the cases it was measured for."""
        js, web = self.js, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web")
        with open(os.path.join(web, "photo_look.json"), encoding="utf-8") as f:
            rule = json.load(f)
        for part, rows, beside in (("skin", 4, 6), ("hair", 4, 3), ("drawn", 1, 0)):   # (two crops of 512 numbers, and the pixels' reading)
            with self.subTest(part=part):
                self.assertEqual([len(w) for w in rule[part]["w"]], [1024 + beside] * rows)
                self.assertEqual(len(rule[part]["b"]), rows)
                self.assertGreater(rule[part]["scale"], 0)
        self.assertIn("FairFace", rule["about"], "whose photos it was fitted on")
        # (1454: the numbers themselves, as the page check makes its photos up from them. A new fit changes this line, once tools/studio_colours.py has
        # been run on the labelled photos and its figures are no worse)
        self.assertEqual(hashlib.sha256(json.dumps({k: rule[k] for k in ("skin", "hair", "drawn")}, sort_keys=True).encode()).hexdigest(), "eff81251e611235ce268e1034e7390afd345a7bd9f08c5e58fb58821a5e61303")
        self.assertIn("const PHOTO_LOOK = true;", js)
        self.assertRegex(js, r"tone = whole\.tone;\s+if \(!opts\.ref\) \{\s+(?://[^\n]*\s+)*grey = whole\.grey \|\| ", "a clicked white or grey keeps its say over the hair")
        self.assertIn('grey = whole.grey || opts.age === "Elder" && hair === "blond" && whole.greyer;', js, "(1578) blond read as grey on the closer score for elders only")
        guess = js[js.index("async function wholeGuess("):]
        self.assertLess(guess.index("return {drawn: true}"), guess.index("score(rule.skin"), "a picture of a Sim is left to the pixels")
        self.assertIn('hair !== "red" && !(hair === "blond" && whole.light)', js, "red and clear blond stay the pixels'")
        self.assertEqual(js.count("&& agree(toLab("), 2, "a custom skin or hair colour only where both readings agree")
        self.assertIn('console.warn("photo colours: the whole face", e)', js, "without the model, the pixels alone, as before")

    def test_the_labelled_photos_can_be_scored(self):
        """(1295) What the colour reading's figures come from is in the project: every photo's labels, and the scorer."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sys.path.insert(0, os.path.join(root, "tools"))
        try:
            import studio_colours as sc
        finally:
            sys.path.pop(0)
        with open(sc.LABELS, encoding="utf-8") as f:
            labels = json.load(f)
        self.assertEqual((len(labels["fairface"]), len(labels["portraits"])), (2182, 166))
        for part in ("fairface", "portraits"):
            for name, said in labels[part].items():
                self.assertRegex(name + " " + said, r"^[\w.-]+\.jpg ([1-4]{1,2}|-) ([knbrg]{1,3}|-)$")
        read = lambda tone, hair: {"whole": {"tone": tone, "hair": hair}}   # noqa: E731
        items = [{"pid": "a", "v": read(2, "brown")}, {"pid": "b", "v": read(4, "black")}, {"pid": "c", "v": read(1, "grey")}, {"pid": "d", "missed": True}, {"pid": "e", "v": read(1, "red")}]
        self.assertEqual(sc.score_labelled(items, {"a": "23 kn", "b": "12 n", "c": "4 -", "d": "1 k"}, "whole"),
                         {"tones": 3, "right": 1, "two out": 2, "three out": 1, "hair": 2, "hair right": 1})

    def test_settings_as_measured(self):
        js = self.js
        self.assertIn("const PHOTO_HAIR_MID = true, HAIR_MID = [0.3, 0.7];", js)
        self.assertIn("const PHOTO_COLOUR_LEAD = true, LEAD_MARGIN = 20;", js)
        self.assertIn('const PHOTO_REF_MODE = "hairEyes";', js)
        self.assertIn("const HAIR_FAR = 19;", js)
        tab = re.search(r"let GAME_HAIR_LAB_MID = \{(.*?)\};", js).group(1)
        self.assertEqual(sorted(re.findall(r"(\w+): \[", tab)), ["black", "blond", "brown", "grey", "red"], "the game's four and grey")

    def test_the_photo_window_wires_them_up(self):
        js = self.js
        for marker in ('id="scPhRef"', 'id="scPhRefNo"', 'id="scPhRefOff"', "data-ph-crop", "drawColourCrops(set, ph)",
                       "const colourLead = () =>", "const recolour = async () =>", "{ref: lead.src === ph.src ? ph.ref : null, sex, age: ph.age}",
                       "Hair in the photo's colour</strong>", "ph.ref = null; ph.refPick = false;"):
            with self.subTest(marker=marker):
                self.assertIn(marker, js)
        for cls in (".sc-phccs", ".sc-phccrow", ".sc-phcc", ".sc-phsw", ".sc-phfar"):
            with self.subTest(cls=cls):
                self.assertIn(cls, self.css)

    def test_words(self):
        """Tooltips of 12 words or fewer; no exclamation marks in the new text."""
        for title in re.findall(r'id="scPhRef(?:Off)?" title="([^"]+)"', self.js):
            self.assertLessEqual(len(title.split()), 12, title)
        new = self.js[self.js.index("function colourCheckHtml"):self.js.index("function drawColourCrops")]
        self.assertNotIn("!", new.replace("!sp.", "").replace("!ph.", "").replace("!=", ""))

    def test_draw_head_unchanged_without_a_light(self):
        """drawHead's own lighting is kept when no light is given, so faces drawn elsewhere don't move."""
        self.assertIn("const lit = N ? 0.55 + 0.45 * Math.max(0, flip * (w0 * N[3 * a + 1] + w1 * N[3 * b + 1] + w2 * N[3 * c + 1])) : 1;", self.js)
        self.assertIn("if (opts.light && N) {", self.js)


class EyesFromPhoto(unittest.TestCase):
    """(Phase 4b, item 9) An eye colour made from the photo's, which the photo Sim then wears."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.js = pagefiles.page_text(os.path.join(root, "studio", "web"), "scene.js")   # (8.33: with its parts)
        cls.maker = pagefiles.page_text(os.path.join(root, "studio", "web"), "maker.js")

    def test_made_names_read_from_the_file(self):
        f = studio.made_item_name
        self.assertEqual(f(r"C:\Game\Downloads\Sims 2 Tracker Anna s green eyes.package"), "Anna s green")
        self.assertEqual(f("Sims 2 Tracker Anna eyes 2.package"), "Anna")
        self.assertEqual(f("Sims 2 Tracker Bob facial hair 3.package"), "Bob")
        self.assertEqual(f("Sims 2 Tracker Red lipstick.package"), "Red")
        self.assertEqual(f("SleepyTabby_Eyes.package"), "")
        self.assertEqual(f(""), "")

    def test_the_button_starts_from_their_eyes_and_they_wear_it(self):
        js = self.js
        self.assertIn('id="scPhRecEye"', js)
        self.assertIn('x.name === "uuface_eye_" + sp.eye', js)
        self.assertIn("sp.eyeg = got.family;", js)
        self.assertIn("[0] >= 12);", js, "not offered when the iris was too dark to read")
        # (the maker calls back for the item it was started on, even after it lets the start colour go)
        self.assertIn("M.onMadeKey = opts.start?.key || null;", self.maker)
        self.assertIn("if (M.onMade && M.item?.key === M.onMadeKey)", self.maker)
        self.assertNotIn("if (M.preset && M.onMade)", self.maker)
        self.assertIn("'s (hairstyle|everyday clothes|eyes|brows|skin|lipstick|eyeshadow|eyeliner|blush|glasses|facial hair)$/", self.maker)

    def test_words(self):
        m = re.search(r'id="scPhRecEye" title="([^"]+)">([^<]+)<', self.js)
        self.assertLessEqual(len(m.group(1).split()), 12)
        self.assertEqual(m.group(2), "Eyes in the photo's colour…")


class BrowsFromPhoto(unittest.TestCase):
    """(Phase 4b, item 8) The brows most like the photo's, and brows made in the photo's brow colour."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.js = pagefiles.page_text(os.path.join(root, "studio", "web"), "scene.js")   # (8.33: with its parts)
        cls.maker = pagefiles.page_text(os.path.join(root, "studio", "web"), "maker.js")

    def test_combed_unless_asked(self):
        """(Round 7, 27 Dec 2026) Combed every time; the photo's brow colour is still read, or Brows in the photo's
        colour would go."""
        js = self.js
        self.assertIn("const PHOTO_BROW_PICK = false;", js)
        read = js[js.index("async function photoBrow(ph) {"):]
        self.assertLess(read.index("return {rgb, skin};"), read.index("drawHead("), "nothing is drawn just for the colour")
        self.assertIn("ph.browRead = br;", js)
        self.assertNotIn("if (PH.browPick ?? PHOTO_BROW_PICK) {", js, "the colour is read with the choice off")
        self.assertIn("function browPatch(cv, L, NU = 24, NV = 12) {", js)
        self.assertIn("if (br?.brow && !ph.spec.cmk?.brows) ph.spec.brow = br.brow;", js, "a custom brow they chose stays")
        for b in ("combed", "bushy", "tweased"):
            self.assertIn('["%s", ' % b, re.search(r"const BROWS = \[(.*?)\];", js).group(1))

    def test_made_brows_are_worn(self):
        js = self.js
        self.assertIn('id="scPhRecBrow"', js)
        self.assertIn("uuface_brow${sp.brow}_${sp.hair}", js)
        self.assertIn("sp.cmk = {...(sp.cmk || {}), brows: got.family};", js)
        self.assertIn("'s (hairstyle|everyday clothes|eyes|brows|skin|lipstick|eyeshadow|eyeliner|blush|glasses|facial hair)$/", self.maker)
        m = re.search(r'id="scPhRecBrow" title="([^"]+)">([^<]+)<', js)
        self.assertLessEqual(len(m.group(1).split()), 12)
        self.assertEqual(m.group(2), "Brows in the photo's colour…")

    def test_glasses_the_same_way(self):
        """(P3, 30 Dec 2026) their frames in the photo's colour, from the very pair they wear, and only a pair Make for the game can colour."""
        js = self.js
        m = re.search(r'id="scPhRecGlasses" title="([^"]+)">([^<]+)<', js)
        self.assertLessEqual(len(m.group(1).split()), 12)
        self.assertEqual(m.group(2), "Glasses in the photo's colour…")
        self.assertIn("sp.macc = {...(sp.macc || {}), glasses: got.family};", js)
        put_on = re.findall(r"Save to keep (?:it|them)\.</p>`;\s*redraw\((\w*)\);", js)   # (2336: what's been made is drawn on them at once)
        self.assertEqual((len(put_on) >= 5, set(put_on)), (True, {"true"}), put_on)
        self.assertIn("...(Object.keys(sp.macc || {}).length ? {macc: sp.macc} : {})", js, "kept with them when they're saved")
        self.assertIn("const photoFrameOn = ph => frameSeen(ph) && !framePlain(ph);", js)
        self.assertIn("they go in with the game's own colour.", js, "said until its sitting")

    def test_lipstick_and_facial_hair_the_same_way(self):
        """(664) from the game's item they wear, in the photo's colour, worn once made."""
        js = self.js
        for ident, words in (("scPhRecLip", "Lipstick in the photo's colour…"), ("scPhRecBeard", "Facial hair in the photo's colour…")):
            with self.subTest(button=ident):
                m = re.search(r'id="%s" title="([^"]+)">([^<]+)<' % ident, js)
                self.assertLessEqual(len(m.group(1).split()), 12)
                self.assertEqual(m.group(2), words)
        self.assertIn("{...(sp.cmk || {}), lipstick: got.family}", js)

    def test_eyeshadow_eyeliner_and_blush_the_same_way(self):
        """(P4) a button for each kind they wear, never one they don't."""
        js = self.js
        title = re.search(r'id="scPhRec-\$\{k\}" title="([^"]+)">([^<]+)<', js)
        self.assertLessEqual(len(title.group(1).split()), 12)
        self.assertEqual(title.group(2), "${MK_KINDS_SAID[k]} in the photo's colour…")
        self.assertIn('MK_KINDS_SAID = {eyeshadow: "Eyeshadow", eyeliner: "Eyeliner", blush: "Blush"}', js)
        self.assertIn("MK_MADE.filter(k => photoMkOn(ph, k))", js)
        self.assertIn("[kind]: got.family}", js)
        self.assertIn("const BEARD_MADE = /^uuface-(goatee|mustache|stubble[123])$/;", js)


class MarkByClick(unittest.TestCase):
    """(Phase 4b, item 11) A skin mark added by clicking it in the photo."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.js = pagefiles.page_text(os.path.join(root, "studio", "web"), "scene.js")   # (8.33: with its parts)

    def test_wired_and_kept_to_the_saved_form(self):
        js = self.js
        self.assertIn('id="scPhMarkAdd" title="Click the photo where the mark is"', js)
        self.assertIn("if (ph.markPick && ph.src && ph.L && ph.spec", js)
        self.assertIn("sp.marks = [...(sp.marks || []), m].slice(0, 40);", js)
        self.assertEqual(studio.MARKS_MAX, 40)
        for k in re.findall(r'\["(\w+)", "\w+"\]', re.search(r"const MARK_KINDS_ADD = \[(.*?)\];", js).group(1)):
            self.assertIn(k, studio.MARK_KINDS)
        # (a mark as marksOnHead lays it passes the server's check)
        m = {"k": "mole", "u": 0.8242, "v": 0.4006, "r": 0.00757, "e": 2.34, "t": 1.63, "c": "#88563e", "a": 0.75, "where": "right cheek"}
        self.assertEqual(studio._photo_marks([m])[0]["where"], "right cheek")


class UnderEyesAndMarksByHand(unittest.TestCase):
    """(16 Dec 2026) The shadow under the eyes (from the photo or chosen) and marks placed by hand on the face."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.js = pagefiles.page_text(os.path.join(root, "studio", "web"), "scene.js")   # (8.33: with its parts)

    class P:
        def __init__(self):
            self.pngs = {}

        def _png(self, key, maker):
            self.pngs.setdefault(key, maker())
            return self.pngs[key]

    def test_the_shadow_is_a_mark_kind_drawn_with_a_soft_edge(self):
        ue = {"k": "undereye", "u": 0.5, "v": 0.5, "r": 0.1 / 2, "e": 1, "t": 0, "c": "#604040", "a": 0.8, "where": "under the eyes as in the photo"}
        got = studio._photo_marks([ue])[0]
        self.assertEqual((got["k"], got["where"]), ("undereye", "under the eyes as in the photo"))
        p = self.P()

        def alpha(m, u):
            tid = studio.marks_layer(p, [m], size=128)
            px = p.pngs[tid][3]
            return px[4 * (64 * 128 + int(u * 128)) + 3]
        mole = dict(ue, k="mole")
        self.assertGreater(alpha(ue, 0.5), 190, "strongest in the middle")
        at = 0.5 + 0.7 * ue["r"]   # (seven tenths of the way to the edge)
        self.assertLess(alpha(ue, at), alpha(mole, at) / 2, "fading over its whole size, not only at the edge as a mole does")
        self.assertEqual(alpha(ue, 0.5 + 1.1 * ue["r"]), 0, "nothing past its edge")

    def test_wired_in_the_photo_window(self):
        js = self.js
        for s in ('id="scPhHand" title="Click their face to add moles and other marks"', 'id="scPhHandCv"', 'id="scPhUeOn"',
                  "data-ph-mark-del=", "sp.marks = [...(sp.marks || []), m].slice(0, 40);"):
            self.assertIn(s, js)
        for where in re.findall(r'const UE_PHOTO = "([^"]+)", UE_HAND = "([^"]+)";', js)[0]:
            self.assertRegex(where, r"^[a-z ]{1,40}$", "a place the server keeps")
        self.assertIn('"undereye"', js)
        self.assertIn("undereye", studio.MARK_KINDS)
        for k in re.findall(r"(\w+): \[[\d., ]+\]", re.search(r"const HAND_TINT = \{(.*?)\};", js).group(1)):
            self.assertIn(k, studio.MARK_KINDS)
        # (a mark as handMarkAt makes it passes the server's check)
        m = {"k": "freckles", "u": 0.31, "v": 0.52, "r": 0.012, "e": 1, "t": 0.1, "c": "#8a6a50", "a": 0.55, "n": 16, "where": "left cheek"}
        self.assertEqual(studio._photo_marks([m])[0]["n"], 16)


class AgeLines(unittest.TestCase):
    """(Phase 4b, item 12) The game's age lines, chosen by the player, at their own layer, for adults and elders."""

    def test_kept_and_drawn_at_their_layer(self):
        base = {"name": "A", "sex": "f", "fit": {}, "tone": 2, "eye": "green", "brow": "combed", "hair": "red"}
        self.assertNotIn("agel", studio._photo_spec(dict(base)))
        self.assertNotIn("agel", studio._photo_spec(dict(base, agel=7)), "only the game's three")
        spec = studio._photo_spec(dict(base, agel=2))
        self.assertEqual(spec["agel"], 2)
        self.assertEqual(studio._photo_names(spec, 3), ["afface-s2", "uuface-eye-green", "uuface-aging2", "uuface-browcombed-red"])
        self.assertEqual(studio._photo_names(spec, 4)[2], "uuface-aging2")
        self.assertNotIn("uuface-aging2", studio._photo_names(spec, 2), "not on teens")
        lip = dict(base, sex="m", beard="uuface-stubble1", agel=3)
        self.assertEqual(studio._photo_names(studio._photo_spec(lip), 3)[2:4], ["uuface-stubble1-red", "uuface-aging3"], "over the stubble, as the game's layer 60")

    def test_held_to_half_the_games_strength(self):
        """Sitting A (16 Dec): at the game's own strength an adult showed deep elder wrinkles, so Studio draws them,
        and face details carry them, at AGE_LINES_HELD of the game's picture."""
        import face3d
        base = {"name": "A", "sex": "f", "fit": {}, "tone": 2, "eye": "green", "brow": "combed", "hair": "red", "agel": 3}
        spec = studio._photo_spec(base)
        game = bytes((15, 5, 2, 200, 15, 5, 2, 0, 15, 5, 2, 255, 40, 30, 20, 51))
        read = []

        class Tex:
            def rgba(self, name, want=256):
                read.append((name, want))
                return (2, 2, game) if name == "uuface-aging3" else None

            def raw(self, name, want=256):
                return (2, 2, 0, b"\0" * 16)

        planner = face3d.Planner.__new__(face3d.Planner)
        planner.tex, planner.pngs = Tex(), {}
        names = studio._photo_names(spec, 3, planner)
        self.assertEqual(names[2], "s2t-agel3-held50")
        self.assertNotIn("uuface-aging3", names)
        ids = planner._layers(names)
        self.assertEqual(len(ids), len(names))
        data = planner.pngs[ids[2]]
        self.assertEqual(struct.unpack_from("<3I", data, 4), (2, 2, 0))
        self.assertEqual(list(data[16:][3::4]), [100, 0, 128, 26], "alpha halved")
        self.assertEqual(data[16:][0:3], game[0:3], "the game's colour kept")
        self.assertEqual(read[0][0], "uuface-aging3")
        self.assertEqual(studio._photo_names(spec, 3)[2], "uuface-aging3", "without a planner nothing is drawn")
        self.assertEqual(studio.AGE_LINES_HELD, 0.5)

    def test_page_offers_them(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js = pagefiles.page_text(os.path.join(root, "studio", "web"), "scene.js")   # (8.33: with its parts)
        self.assertIn('id="scPhAgeOn"', js)
        self.assertIn("...(sp.agel ? {agel: sp.agel} : {}),", js)
        self.assertEqual(studio.PHOTO_AGE_LINES, (1, 2, 3))
        self.assertTrue(studio.AGE_LINES_IN_GAME, "switched on in 8.06: a saved adult wore them right in the short sitting")


class CustomSuggestions(unittest.TestCase):
    """(Phase 4b) Lipstick and facial hair suggestions weigh Downloads and Studio-made items, by each area's colour."""

    def test_areas_read_by_alpha(self):
        size = 64
        px = bytearray(size * size * 4)
        for y in range(int(0.80 * size), int(0.92 * size)):   # (a chin only, mid-grey, half opaque)
            for x in range(int(0.36 * size), int(0.64 * size)):
                px[4 * (y * size + x):4 * (y * size + x) + 4] = bytes((100, 100, 100, 128))

        class Tex:
            def _load(self, name, w, decode=False):
                return (size, size, bytes(px))

        class P:
            tex = Tex()

        got = studio._tex_areas(P(), "uuface-test")
        self.assertEqual(got[0][3], 0, "no moustache")
        self.assertEqual(got[0][:3], [0, 0, 0])
        self.assertEqual(got[1][:3], [100.0, 100.0, 100.0])
        self.assertGreater(got[1][3], 0.2, "about half the chin box at half alpha")
        self.assertEqual(got[2][3], 0, "no jaw")

    def test_page_weighs_custom_items(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js = pagefiles.page_text(os.path.join(root, "studio", "web"), "scene.js")   # (8.33: with its parts)
        self.assertIn("const PHOTO_CUSTOM_SUGGEST = true;", js)
        self.assertIn("suggestLipstick(makeupColours(ph.src, ph.L), sex, ph.age, custom)", js)
        self.assertIn('suggestBeard(m, sp.sex, age, cu) : null', js)   # (P2: only where the photo clearly shows some)
        self.assertIn("let cbd = bd - 5, pick = best;", js, "a custom beard must beat the game's best by 5 units")
