"""Studio 0.73b: photo Sims as saved Sims (studio/savedsim.py), their checker (cc_check.check_saved_sim) and saving
them into a SavedSims folder (dbpf_write.MadeFolder). The saved Sims here are built from the game's own premades, so
the tests read the Legacy copy's install (read only) and are skipped where it isn't installed; everything written goes
into a temporary folder. The face itself is left plain here (a stand-in for the game's face model): the real face
model is checked by the scratch runs and the in-game test in studio/STAGE_LEDGER.md."""
import copy
import hashlib
import os
import random
import shutil
import struct
import tempfile
import types
import unittest
from unittest import mock

import helpers  # noqa: F401 - (puts the tracker folder on the path)
import ccscan
import dbpf
import face3d

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import savedsim as ss
    from studio import studio_server
except ImportError:
    cc = w = ss = studio_server = None

LEGACY = os.environ.get("S2T_TEST_GAME") or r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection"
INTERNAL = "couldn't be read ("
HAVE = ss is not None and os.path.isdir(os.path.join(LEGACY, "Base", "TSData", "Res", "Catalog", "Bins"))


class FakeFaces:
    """A stand-in for face3d.GameFaces with no templates or sliders: every face comes out as the plain head."""
    TEMPLATES = ["Base"]
    names_sliders = []

    def __init__(self):
        self.stages = {"%d|%d|0|0" % (a, s): {"uv": [], "v": [], "alpha": {}} for a in range(6) for s in (0, 1)}

    def project(self, w, age, sex):
        return []

    def scale(self, name, age, value):
        return 1.0


class PickClothes(unittest.TestCase):
    def test_the_chosen_bottom_goes_with_the_top(self):
        """(O2) the one chosen for them where it's a bottom made for that age and sex, else the one picked, as before"""
        outfits = {"a:1": ["aftopshirt_blue", 0, 8, 1, 7, 4, 0], "a:2": ["afbottomjeans_blue", 0, 8, 1, 7, 16, 0], "a:3": ["afbottomskirt_red", 0, 8, 1, 7, 16, 0],
                   "a:4": ["ambottomjeans_blue", 0, 8, 2, 7, 16, 0], "a:5": ["afbodydress_red", 0, 8, 1, 7, 8, 0]}
        p = types.SimpleNamespace(install=types.SimpleNamespace(idx={"outfits": outfits}), bottom_for=lambda top, age, sex: "a:2")
        low = lambda got: [k for _, k in got]
        self.assertEqual(low(ss.pick_clothes(p, "a:1", "f", 3)), ["a:1", "a:2"])
        self.assertEqual(low(ss.pick_clothes(p, "a:1", "f", 3, "a:3")), ["a:1", "a:3"])
        for odd in ("a:4", "a:5", "a:9"):
            self.assertEqual(low(ss.pick_clothes(p, "a:1", "f", 3, odd)), ["a:1", "a:2"], odd)
        self.assertEqual(low(ss.pick_clothes(p, "a:5", "f", 3, "a:3")), ["a:5"], "a full outfit has none")

    def test_clothes_go_under_the_wear_they_are_for(self):
        """(1096) under everyday, the game swapped any that aren't for every day for something of its own"""
        outfits = {"a:1": ["afbodygown_red", 0, 8, 1, 32, 8, 0], "a:2": ["aftopcoat_blue", 0, 8, 1, 4096, 4, 0], "a:3": ["afbottomjeans_blue", 0, 8, 1, 7, 16, 0],
                   "a:4": ["afbottomski_blue", 0, 8, 1, 4096, 16, 0], "a:5": ["afbodyboth_red", 0, 8, 1, 33, 8, 0], "a:6": ["afbodyodd_red", 0, 8, 1, 0, 8, 0]}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = face3d.Planner(tmp.name)
        p.install.idx = {"outfits": outfits}
        self.assertEqual(ss.pick_clothes(p, "a:1", "f", 3), [(0x200008, "a:1")])
        self.assertEqual(ss.pick_clothes(p, "a:2", "f", 3), [(0x10000004, "a:2"), (0x10000010, "a:4")])
        self.assertEqual(ss.pick_clothes(p, "a:2", "f", 3, "a:3")[1], (0x10000010, "a:4"), "everyday trousers don't go with a coat's place")
        self.assertEqual([ss.pick_clothes(p, k, "f", 3) for k in ("a:5", "a:6")], [[(ss.K_BODY, "a:5")], [(ss.K_BODY, "a:6")]])

    def test_a_downloads_top_that_isnt_for_every_day(self):
        """(1123, 1124) The game's bottoms are all for every day, so pyjama tops from Downloads were dropped, "not made for that age"."""
        outfits = {"a:1": ["mypjs", 1, 8, 1, 16, 4, 0], "a:2": ["afbottomjeans_blue", 0, 8 | 16, 1, 7, 16, 0], "a:3": ["afbodygown_red", 0, 8, 1, 32, 8, 0]}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = face3d.Planner(tmp.name)
        p.install.idx = {"outfits": outfits, "cc_from": 1}
        p._index_changed(p.install.idx)
        why = lambda key, stage, low=None: ss.clothes_kept_off(p, key, "f", stage, low)   # noqa: E731
        self.assertEqual((ss.pick_clothes(p, "a:1", "f", 3), why("a:1", 3), why("a:1", 4)), (None, "bottom", "age"))
        self.assertEqual((why("a:3", 3), why("a:3", 2), why("gone", 3), ss.clothes_kept_off(p, "a:3", "m", 3)), ("", "age", "gone", "age"))
        p.install.idx = {"outfits": {**outfits, "a:4": ["my pj trousers", 1, 8, 1, 16, 16, 0], "a:5": ["some shorts", 1, 8, 1, 7, 16, 0]}, "cc_from": 1}
        p._index_changed(p.install.idx)
        self.assertEqual((ss.pick_clothes(p, "a:1", "f", 3), why("a:1", 3)), ([(0x100004, "a:1"), (0x100010, "a:4")], ""), "one from Downloads, whatever it's called")
        self.assertEqual(p.bottom_for("a:2", 3, "f"), "a:2", "and none of theirs in place of the game's own")

    def test_scene_and_the_game_pick_the_same_bottom(self):
        """(1129) A top for every day and formal wear could be drawn with a formal bottom and go in with another."""
        outfits = {"a:1": ["aftopboth_red", 0, 8, 1, 33, 4, 0], "a:2": ["afbottomgown_red", 0, 8, 1, 32, 16, 0], "a:3": ["afbottomjeans_blue", 0, 8, 1, 7, 16, 0]}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = face3d.Planner(tmp.name)
        p.install.idx = {"outfits": outfits}
        self.assertEqual((p.bottom_for("a:1", 3, "f"), p.bottom_for("a:1", 3, "f", 32)), ("a:3", "a:2"))
        self.assertEqual(ss.pick_clothes(p, "a:1", "f", 3), [(ss.K_TOP, "a:1"), (ss.K_BOTTOM, "a:3")])


class FarFaces(unittest.TestCase):
    def test_a_slider_counts_once_at_each_place(self):
        """2430: a slider's far-detail mesh has a point for each triangle's corner, so its move went on five to ten times over and a photo Sim's face
        was far too strong from across the room."""
        mesh = lambda v, uv: types.SimpleNamespace(v=v, uv=uv)   # noqa: E731
        a, b = (0.1, 0.2), (0.3, 0.4)
        meshes = {"amFaceLOD15": mesh([(0.0, 0.0, 1.0), (0.1, 0.0, 1.0)], [a, b]), "afFaceLOD15": mesh([(0.0, 0.0, 1.0), (0.1, 0.0, 1.0)], [a, b]),
                  "uumodnoseLOD15": mesh([(0.01, 0.0, 1.0)] * 5 + [(0.1, 0.0, 1.0)] * 2, [a] * 5 + [b] * 2)}
        gf = types.SimpleNamespace(stages={}, TEMPLATES=[], names_sliders=["uumodnose"], scale=lambda s, age, x: 1.0)
        _, off = ss._far_offsets(types.SimpleNamespace(model=types.SimpleNamespace(mesh=meshes.get)), gf, {"uumodnose": 0.5}, 3, 0)
        self.assertAlmostEqual(off[0][0], -0.005, 9)
        self.assertEqual(off[1], [0.0, 0.0, 0.0])


class FakePlanner:
    """Enough of face3d.Planner for savedsim.make: the faces above, no far-detail meshes, one hairstyle (the
    premade's own, in every colour) and no outfits (so the premade's own clothes are kept)."""

    def __init__(self, hair_key, sex):
        self.model = types.SimpleNamespace(mesh=lambda name: None)
        self.install = types.SimpleNamespace(idx={"outfits": {}})
        parts = [{"key": hair_key, "group": "g", "sex": sex, "colour": c, "ages": 0xFF, "clone": False, "name": "hair_" + c}
                 for c in ss.HAIR_TONES]
        self.db = {"parts": parts, "by_key": {hair_key: parts[0]}}

    def game_faces(self):
        return FakeFaces()

    def _hair_db(self):
        return self.db

    def hair_plan(self, sex, colour, prefer, rnd):   # (B: the hairstyle Studio draws a photo Sim in with none chosen)
        return {age: ["hair_" + ("grey" if age == 4 else colour)] for age in range(5)}

    def bottom_for(self, top, age, sex):
        return None


def spec(sex="f", tone=2, **over):
    s = {"name": "Test Person", "sex": sex, "fit": {"uumodnosesize": 0.5}, "tone": tone, "eye": "green", "brow": "bushy",
         "hair": "black", "beard": "", "style": "", "outfit": "", "v": 2}
    s.update(over)
    return s


_built = {}


def build(age="Adult", sex="f", tone=2, **over):
    """A saved Sim (savedsim.make's result), made once a test run for each set of arguments."""
    key = repr((age, sex, tone, sorted(over.items())))
    if key not in _built:
        _built[key] = _build(age, sex, tone, **over)
    return _built[key]


def _build(age, sex, tone, **over):
    flag, gender = ss.AGES[age][0], 1 if sex == "f" else 2
    base = next(p for p in ss.premades(LEGACY) if (p["age"], p["gender"], p["tone"]) == (flag, gender, tone))
    pkg = dbpf.Package(base["path"])
    aged = next(e for e in pkg.entries if e[1] == base["group"] and e[0] == ss.T_AGED)
    idr = next(e for e in pkg.entries if e[1] == base["group"] and e[0] == ss.T_IDR and e[2] == 1)
    a, refs = ss.props(pkg.data(aged)), ss.read_parts(pkg.data(idr))[1]
    hair = next(refs[a["le%d_0" % k]] for k in range(a["listcnt"]) if int(a["lk%d" % k]) == ss.K_HAIR)
    planner = FakePlanner("%08x:%08x" % hair[1:3], sex)
    return ss.make(planner, LEGACY, spec(sex, tone, **over), studio_server._photo_names, age)


_worlds = {}


def world_for(raws, **over):
    """A world holding what the saved Sims link to (their parts and face textures) and the game's premade pieces (a
    fresh copy each call: tests change their own)."""
    key = (tuple(hashlib.sha256(r).hexdigest() for r in raws), repr(sorted(over.items())))
    if key not in _worlds:
        _worlds[key] = _world_for(raws, **over)
    return copy.deepcopy(_worlds[key])


def _world_for(raws, **over):
    game = set()
    for raw in raws:
        pkg = dbpf.Package("x", raw=raw)
        own = {0, ss.GROUP} | {e[1] for e in pkg.entries}   # (links to the file's own records aren't the game's)
        for e in pkg.entries:
            d = pkg.data(e)
            if e[0] == ss.T_IDR:
                game |= {tuple(r) for r in ss.read_parts(d)[1] if r[1] not in own}
            if e[0] == ss.T_TXMT:
                for k, v in cc.read_rcol(d, e[0])["block"]["props"].items():
                    if k.startswith("baseTexture"):
                        game.add((cc.T["TXTR"], 0x1C0532FA) + ccscan.name_key(v, cc.T["TXTR"])[1:])
    args = {"game": game, "game_groups": {0x1C0532FA}, "downloads": {}}
    args.update(over)
    wld = cc.World(**args)
    for p in ss.bins_files(LEGACY):
        wld.add_premades(p)
    return wld


def replace(raw, t, change, inst=None):
    """The package with one resource's bytes changed by change(bytes)."""
    pkg = dbpf.Package("x", raw=raw)
    res = []
    for e in pkg.entries:
        d = pkg.data(e)
        if e[0] == t and (inst is None or e[2] == inst):
            d = change(d)
        res.append(tuple(e[:4]) + (d,))
    return w.package_bytes(res)


@unittest.skipUnless(ss is not None, "needs the Studio")
class PickHairTests(unittest.TestCase):
    """(B) With no hairstyle chosen, a photo Sim goes into the game in the hairstyle Studio draws them in, never the
    premade's own (often a hat) or the alphabetically first style (Bigfoot's, for men)."""

    def planner(self):
        parts = [{"key": "k:" + nm, "group": nm.rsplit("_", 1)[0], "sex": "m", "colour": nm.rsplit("_", 1)[1], "ages": 8, "clone": False, "name": nm}
                 for nm in ("amhairbigfoot_brown", "amhairshort_brown", "amhairshort_black", "amhairmessy_brown")]
        db = {"parts": parts, "by_key": {p["key"]: p for p in parts}}
        return types.SimpleNamespace(install=types.SimpleNamespace(idx={"gzps": {}}), _hair_db=lambda: db, hair_plan=lambda sex, colour, prefer, rnd: {3: ["amhairmessy_" + colour, "amhairshort_" + colour]})

    def test_chosen_style_in_its_colour(self):
        self.assertEqual(ss.pick_hair(self.planner(), "k:amhairshort_black", None, "m", 3, "brown"), "k:amhairshort_brown")

    def test_never_one_in_a_custom_colour(self):
        """(2250) the game takes hair off that isn't in the Sim's own colour: a man's grey style was a woman's blue one's elder part"""
        p = self.planner()
        p.install.idx["gzps"] = {"k:amhairmessy_brown": [0] * 8 + ["ef85c7ec-1111-2222-3333-444444444444"], "k:amhairshort_brown": [0] * 8 + ["00000002-0000-0000-0000-000000000000"]}
        self.assertEqual([ss.pick_hair(p, x, None, "m", 3, "brown") for x in ("k:amhairmessy_brown", "")], ["k:amhairshort_brown"] * 2)

    def test_never_the_hair_under_a_hat(self):
        """(2432) The game keeps a hairstyle again, name and all, under a hat's family, for when the hat is off: with that one Mortimer Goth wore the
        camouflage beret every day, and Alexander a propeller cap."""
        p = self.planner()
        parts = [{"key": "k:%s%d" % (c, n), "group": "amhairshort", "fam": "f%d" % n, "sex": "m", "colour": c, "ages": a, "clone": False, "name": "amhairshort_" + c}
                 for c, a, kinds in (("brown", 8, (888, 895, 895)), ("grey", 16, (888, 888, 895))) for n in range(len(kinds))]
        db = {"parts": parts, "by_key": {q["key"]: q for q in parts}}
        p._hair_db, p.hair_plan = lambda: db, lambda *a: {3: ["amhairshort_brown"], 4: ["amhairshort_grey"]}
        p.install.idx["gzps"] = {"k:%s%d" % (c, n): ["", 1, "", 0, [], 0, cats] for c, kinds in (("brown", (888, 895, 895)), ("grey", (888, 888, 895))) for n, cats in enumerate(kinds)}
        pick = lambda style, stage: ss.pick_hair(p, style, None, "m", stage, "brown")
        self.assertEqual([pick("k:brown%d" % n, 3) for n in range(3)], ["k:brown1", "k:brown1", "k:brown2"])   # (the very one chosen where it's for every day)
        self.assertEqual([pick("k:brown%d" % n, 4) for n in (1, 2)] + [pick("", 4)], ["k:grey2"] * 3)
        self.assertIn(pick("", 3), ("k:brown1", "k:brown2"))
        # a set with earmuffs in it, for winter, is taken only for a Sim who has it
        p.install.idx["gzps"]["k:earmuffs"] = ["afhairearmuffs", 1, "f1", 0, [], 2, 4096]
        for v in p.install.idx["gzps"].values():
            v[2] = v[2] or "f0"
        self.assertEqual(ss.hat_families(p.install.idx["gzps"]), {"f1"})
        self.assertEqual([pick("", 3), pick("k:brown0", 3), pick("k:brown1", 3)], ["k:brown2", "k:brown2", "k:brown1"])   # (a Sim who has the earmuffs keeps them)

    def test_no_style_gets_what_studio_draws(self):
        self.assertEqual(ss.pick_hair(self.planner(), "", "k:amhairhatcowboydome_brown", "m", 3, "brown"), "k:amhairmessy_brown")
        self.assertEqual(ss.pick_hair(self.planner(), "", "k:amhairshort_brown", "m", 3, "black"), "k:amhairshort_black")   # (the plan's first that comes in black)


@unittest.skipUnless(HAVE, "needs the Studio and the Legacy copy's install")
class SavedSimTests(unittest.TestCase):
    REAL_GAME = "a saved Sim is built from the Legacy copy's own premades; skipped without it"   # (tools/testgroup.py: reads the real game on purpose)
    @classmethod
    def setUpClass(cls):
        cls.adult = build()
        cls.teen = build("Teen", "m", 4, hair="red", beard="uuface-stubble2")
        cls.world = world_for([cls.adult["raw"], cls.teen["raw"]])

    def refused(self, raw, words=None, wld=None):
        rep = cc.check_saved_sim(raw, wld or self.world)
        self.assertFalse(rep.ok, "should have been refused")
        self.assertFalse(any(INTERNAL in p for p in rep.problems), rep.problems)
        if words:
            self.assertTrue(any(words in p for p in rep.problems), rep.problems)

    def test_made_saved_sims_pass(self):
        for got in (self.adult, self.teen):
            rep = cc.check_saved_sim(got["raw"], self.world)
            self.assertTrue(rep.ok, rep.problems)
            self.assertEqual(len(rep.resources), 14)
            self.assertEqual(sorted(r["group"] == 0xFFFFFFFF for r in rep.resources), [False] * 7 + [True] * 7)
            self.assertEqual(len({r["group"] for r in rep.resources}), 2)

    def test_own_group_for_the_sim_bin_picture(self):
        """(research r74, OWN_GROUP_IN_GAME, on since the 18 Dec sitting) the Sim Bin keys a saved Sim's picture on
        its group, and the game numbers FFFFFFFF saved Sims by load order, so Sims took each other's pictures. With the
        switch on, the Sim's own records and their part-list links are in a group of its own from its contents, and
        (r78) the face set stays exactly as the game writes it."""
        from unittest import mock
        self.assertTrue(ss.OWN_GROUP_IN_GAME)
        with mock.patch.object(ss, "OWN_GROUP_IN_GAME", False):
            off = _build("Adult", "f", 2)
        self.assertEqual({e[1] for e in dbpf.Package("o", raw=off["raw"]).entries}, {ss.GROUP}, "off: Body Shop's layout")
        on, other = self.adult, build("Adult", "f", 2, name="Someone Else")
        g = ss.own_group(ss.file_stem(spec()["name"]), hashlib.sha256(off["raw"]).hexdigest())
        self.assertEqual(g & 0xFF000000, 0x7F000000)
        a, b = dbpf.Package("a", raw=off["raw"]), dbpf.Package("b", raw=on["raw"])
        face = (ss.T_CRES, ss.T_SHPE, ss.T_GMND, ss.T_GMDC, ss.T_TXMT)
        self.assertEqual(sorted(ss.FACE_SET), sorted(face))
        self.assertEqual({e[1] for e in b.entries if e[0] not in face}, {g}, "the Sim's own records in its own group")
        self.assertEqual(sorted(e[0] for e in b.entries if e[0] not in face),
                         sorted([ss.T_AGED, ss.T_FACE, ss.T_GZPS, ss.T_BINX, ss.T_IDR, ss.T_IDR, ss.T_IDR]))
        # (r78) the face set as the game writes it: index, names and links 0xffffffff. Its names in the Sim's group
        # (r76) drew the Sim Bin face blank; its links too (r77) crashed the game as the Sim Bin opened (18 Dec)
        self.assertEqual({e[1] for e in b.entries if e[0] in face}, {ss.GROUP})
        self.assertNotIn(b"#0x%08x!" % g, on["raw"])
        self.assertNotEqual({e[1] for e in dbpf.Package("c", raw=other["raw"]).entries if e[0] not in face}, {g},
                            "another Sim: another group")
        self.assertEqual(on["sha256"], hashlib.sha256(on["raw"]).hexdigest())
        for ea, eb in zip(sorted(a.entries, key=lambda e: e[0::2]), sorted(b.entries, key=lambda e: e[0::2])):
            da, db = a.data(ea), b.data(eb)
            if ea[0] == ss.T_IDR:
                ra, rb = ss.read_parts(da)[1], ss.read_parts(db)[1]
                self.assertEqual([tuple(r) if r[1] != ss.GROUP or r[0] in face else (r[0], g, r[2], r[3]) for r in ra],
                                 [tuple(r) for r in rb])
            else:
                self.assertEqual(da, db, "nothing inside the other records changes")
        parts = next(ss.read_parts(b.data(e))[1] for e in b.entries if e[0] == ss.T_IDR and e[2] == 1)
        self.assertEqual(tuple(parts[0])[:2], (ss.T_CRES, ss.GROUP), "the part list's link to the face model stays")
        rep = cc.check_saved_sim(on["raw"], self.world)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual({r["group"] for r in rep.resources}, {g, ss.GROUP})

        def changed(t, how):
            return w.package_bytes([tuple(e[:4]) + (how(b.data(e)) if e[0] == t else b.data(e),) for e in b.entries])

        def link_to(group):
            def how(d):
                d = bytearray(d)
                struct.pack_into("<I", d, 8, group)
                return bytes(d)
            return how
        for t in (ss.T_CRES, ss.T_GMND):   # (r77's crash) a face link in the Sim's group
            self.refused(changed(t, link_to(g)), None)
        for t in (ss.T_SHPE, ss.T_TXMT, ss.T_GMND, ss.T_CRES):   # (r76's blank face) a face name in the Sim's group
            self.refused(changed(t, lambda d: d.replace(b"#0xffffffff!", b"#0x%08x!" % g, 1)), None)
        for t in face + (ss.T_GZPS,):   # a record in the wrong group
            moved = w.package_bytes([(e[0], (g if e[1] == ss.GROUP else 0x7F000001) if e[0] == t else e[1], e[2], e[3], b.data(e))
                                     for e in b.entries])
            self.refused(moved, "own group")
        stray = w.package_bytes([(t, 0x12345678 if gg != ss.GROUP else gg, i, i2, d) for t, gg, i, i2, d in ss.in_group(
            [tuple(e[:4]) + (a.data(e),) for e in a.entries], g)])
        self.refused(stray, "a group of its own")
        everything = w.package_bytes([(e[0], g, e[2], e[3], b.data(e)) for e in b.entries])   # r76's layout
        self.refused(everything, "own group")

    def test_every_age_and_tone_has_a_premade(self):
        have = {(p["age"], p["gender"], p["tone"]) for p in ss.premades(LEGACY)}
        for flag, _ in ss.AGES.values():
            for gender in (1, 2):
                for tone in (1, 2, 3, 4):
                    self.assertIn((flag, gender, tone), have)

    def test_same_photo_sim_same_bytes(self):
        self.assertEqual(_build("Adult", "f", 2)["raw"], self.adult["raw"])

    def test_the_ordinary_checker_refuses_a_saved_sim(self):
        """Saved Sims go only into SavedSims: the Downloads checker (cc_check.check) never passes one."""
        self.assertFalse(cc.check(self.adult["raw"], self.world).ok)

    def test_what_the_sim_is(self):
        pkg = dbpf.Package("x", raw=self.teen["raw"])
        a = ss.props(next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_AGED))
        self.assertEqual((a["age"], a["gender"], a["skincolor"][:8], a["haircolor"][:8]), (4, 2, "00000004", "00000004"))
        self.assertAlmostEqual(a["stretch"], 0.94, 5)
        mat = cc.read_rcol(next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_TXMT), ss.T_TXMT)["block"]["props"]
        self.assertEqual([mat["baseTexture%d" % k] for k in range(int(mat["numTexturesToComposite"]))],
                         ["tmface-s4", "uuface-eye-green", "uuface-browbushy-red"])   # (no stubble on teens, as the game)
        self.assertIn(a["eyecolor"] + ",", [mat["cafOverlay%d" % k] for k in range(int(mat["cafNumOverlays"]))])
        bx = next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_BINX)
        self.assertEqual((ss.props(bx)["binidx"], ss.props(bx)["objectidx"]), (1, 2))

    def test_an_elders_hair_colour_is_grey(self):
        """(r82, 18 Dec sitting) the game's elders all store grey hair (5) in their description, skin part and face;
        a black-haired elder put in said black under a grey hairstyle, and the game re-dressed him in a clown wig."""
        got = build("Elder", "m", 1, hair="black")
        pkg = dbpf.Package("x", raw=got["raw"])
        a = ss.props(next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_AGED))
        skin = ss.props(next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_GZPS))
        mat = cc.read_rcol(next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_TXMT), ss.T_TXMT)["block"]["props"]
        grey = "00000005-0000-0000-0000-000000000000"
        self.assertEqual((a["haircolor"], skin["hairtone"], mat["cafHairTone"]), (grey, grey, grey))
        rep = cc.check_saved_sim(got["raw"], self.world)   # (this test world has no elder parts: only the colour rule)
        self.assertFalse(any("hair colour" in p for p in rep.problems), rep.problems)
        black = "00000001-0000-0000-0000-000000000000"
        self.refused(got["raw"].replace(grey.encode(), black.encode()), "hair colour")

    def test_written_values_are_create_a_sims(self):
        got, held = ss.written_fit({"uumodnosesize": 2.4, "uumodjawwidth": -0.05, "uumodeyesize": 0.5, "Heart": 1.2})
        self.assertEqual(got, {"uumodnosesize": 2.0, "uumodeyesize": 0.5, "Heart": 1.0})
        self.assertEqual(held, 3)
        # (N4) what's drawn goes in: a slider past 100 isn't brought back to it
        self.assertEqual(ss.written_fit({"uumodnosesize": 1.7, "uumodeyesize": -1.25}), ({"uumodnosesize": 1.7, "uumodeyesize": -1.25}, 0))

    def test_file_names(self):
        self.assertEqual(ss.file_stem("Ada  O'Brien!"), "Sims 2 Tracker Ada OBrien")
        self.assertEqual(ss.file_stem("Zoë’s twin"), "Sims 2 Tracker Zoes twin")
        self.assertEqual(ss.file_stem(""), "Sims 2 Tracker photo Sim")
        # (17 Dec sitting, r49) a tag from the file's hash, so a changed Sim never reuses an old Sim Bin picture
        self.assertEqual(ss.file_stem("Mia deep tone", "3f9a2c" + "0" * 58), "Sims 2 Tracker Mia deep tone 3f9a2c")
        self.assertEqual(ss.file_stem("Mia", "not hex"), "Sims 2 Tracker Mia")
        self.assertTrue(w._good_name(ss.file_stem("x" * 200, "a" * 64) + ".package"))
        self.assertTrue(w._good_name(ss.file_stem("x" * 200) + ".package"))

    def test_needs_the_games_premades(self):
        wld = world_for([self.adult["raw"]])
        wld.premade_parts = set()
        self.refused(self.adult["raw"], "game's own Sims couldn't be read", wld)

    def test_unread_game_or_downloads_refused(self):
        self.refused(self.adult["raw"], wld=world_for([self.adult["raw"]], game=None))
        self.refused(self.adult["raw"], wld=world_for([self.adult["raw"]], downloads=None))

    def test_a_part_the_game_hasnt_got_refused(self):
        wld = world_for([self.adult["raw"]])
        wld._game = {k for k in wld._game if k >> 96 != ss.T_GZPS}
        self.refused(self.adult["raw"], "isn't in the game or Downloads", wld)

    def test_a_part_in_downloads_is_noted(self):
        pkg = dbpf.Package("x", raw=self.adult["raw"])
        refs = ss.read_parts(next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_IDR and e[2] == 1))[1]
        hair = tuple(refs[3])
        wld = world_for([self.adult["raw"]])
        wld._game.discard(cc._k4(*hair))
        wld.add_download(hair, "hair.package")
        rep = cc.check_saved_sim(self.adult["raw"], wld)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(rep.needs_downloads, [hair[:3] + ("hair.package",)])

    def test_never_over_one_of_the_games_own(self):
        pkg = dbpf.Package("x", raw=self.adult["raw"])
        mesh = next(tuple(e[:4]) for e in pkg.entries if e[0] == ss.T_GMDC)
        wld = world_for([self.adult["raw"]])
        wld._game.add(cc._k4(*mesh))
        self.refused(self.adult["raw"], "would replace it", wld)

    def test_description_changes_refused(self):
        for change, words in (({"age": (ss.U32, 32)}, "age or sex"), ({"gender": (ss.U32, 3)}, "age or sex"),
                              ({"stretch": (ss.F32, 0.94)}, "height"), ({"product": (ss.U32, 1)}, "fields"),
                              ({"listcnt": (ss.U32, 6)}, None), ({"fitness": (ss.U32, 2)}, "settings"),
                              ({"skincolor": (ss.STR, "00000005-0000-0000-0000-000000000000")}, "colour"),
                              ({"eyecolor": (ss.STR, ss.ZERO_GUID)}, "ID"), ({"lk0": (ss.STR, "65536")}, "wear"),
                              ({"le0_0": (ss.U32, 4)}, "wear"), ({"lk2": (ss.STR, "65537")}, None)):
            self.refused(replace(self.adult["raw"], ss.T_AGED, lambda d: ss.with_values(d, change)), words)

    def test_skin_part_must_match(self):
        for change in ({"skintone": (ss.STR, "00000001-0000-0000-0000-000000000000")}, {"flags": (ss.U32, 0)},
                       {"hairtone": (ss.STR, "00000002-0000-0000-0000-000000000000")}, {"extra": (ss.U32, 0)}):
            self.refused(replace(self.adult["raw"], ss.T_GZPS, lambda d: ss.with_values(d, change)))

    def test_catalogue_entry_filed_as_body_shops(self):
        for change in ({"binidx": (ss.U32, 4)}, {"objectidx": (ss.U32, 3)}, {"iconidx": (ss.STR, "0")}):
            self.refused(replace(self.adult["raw"], ss.T_BINX, lambda d: ss.with_values(d, change)), "Body Shop")

    def test_face_record_checked(self):
        from ts2gen import lxnr

        def edit(fn):
            def change(d):
                got = lxnr.parse(d)
                keys = list(got["shapes"])
                fn(got["shapes"], keys)
                return lxnr.build(got["version"], keys, got["shapes"])
            return change

        def far(sh, keys):
            sh[3][0] = (0.0, 0.5, 0.0)

        def drop(sh, keys):
            keys.remove(0xF0105)

        def short(sh, keys):
            sh[3] = sh[3][:-2]
        for fn, words in ((far, "further"), (drop, "laid out"), (short, "number of corners")):
            self.refused(replace(self.adult["raw"], cc.SAVED["FACE_RECORD"], edit(fn)), words)
        self.refused(replace(self.adult["raw"], cc.SAVED["FACE_RECORD"], lambda d: d + b"\0"), "left over")

        def pool(d, at_vector, first):   # (a pooled vector's numbers set by hand)
            n = struct.unpack_from("<I", d, 4)[0]
            at = 8 + 4 * n + 4 + 2 + 12 * at_vector
            return d[:at] + struct.pack("<3f", *first) + d[at + 12:]

        def twin(d):   # (the second vector within 1e-4 of the first: the game's writer would have merged them)
            n = struct.unpack_from("<I", d, 4)[0]
            a = struct.unpack_from("<3f", d, 8 + 4 * n + 6)
            return pool(d, 1, (a[0] + 5e-5, a[1], a[2]))
        self.refused(replace(self.adult["raw"], cc.SAVED["FACE_RECORD"], lambda d: pool(d, 0, (float("nan"), 0, 0))), "real number")
        self.refused(replace(self.adult["raw"], cc.SAVED["FACE_RECORD"], twin), "written the way")

    def test_premade_pieces_must_be_unchanged(self):
        for t in (ss.T_GMND, ss.T_CRES, ss.T_SHPE):
            self.refused(replace(self.adult["raw"], t, lambda d: d[:-1] + bytes([d[-1] ^ 1])), "unchanged" if t != ss.T_SHPE else None)

    def test_material_checked(self):
        def prop(k, v):
            def change(d):
                m = cc.read_rcol(d, ss.T_TXMT)["block"]
                old = dict(m, props=list(m["props"].items()))
                props = dict(m["props"])
                if v is None:
                    props.pop(k)
                else:
                    props[k] = v
                return d[:-len(ss._material_body(old))] + ss._material_body(dict(m, props=sorted(props.items())))
            return change
        for k, v in (("stdMatSpecPower", "3"), ("baseTexture0", "afface-s1"), ("compositeBaseTextureName", "x-diffuse"),
                     ("cafOverlay0", "zz,"), ("paramAge", "4"), ("extra", "1"), ("baseTexture1", "uuface eye"),
                     ("cafSkinTone", "00000001-0000-0000-0000-000000000000"), ("numTexturesToComposite", "40")):
            self.refused(replace(self.adult["raw"], ss.T_TXMT, prop(k, v)), None)

    def test_a_face_texture_the_game_hasnt_got_refused(self):
        wld = world_for([self.adult["raw"]])
        wld._game_ti = {k for k in wld._game_ti if k >> 32 != cc.T["TXTR"]}
        self.refused(self.adult["raw"], "isn't one of the game's own", wld)

    def test_every_piece_of_make_up_offered_goes_in(self):
        """(2428) Thirteen couldn't: their records are named another way than their textures, and the checker didn't know the twelve that came with
        Open for Business. Studio puts five of those on by itself. Every one in the list, and every eye, brow and beard, at an age that wears it."""
        from unittest import mock
        table = studio_server.photo_makeup()
        self.assertTrue(all("adult" in item["ages"] for items in table.values() for item in items.values()))
        face = []   # (the same face each time, worked out once: one of each kind on a Sim, 26 Sims)

        def shapes(*a, real=ss.face_shapes):
            face[:] = face or [real(*a)]
            return face[0]
        sims = []
        with mock.patch.object(ss, "face_shapes", shapes):
            for n in range(max(map(len, table.values()))):
                wears = {kind: list(items)[n] for kind, items in table.items() if n < len(items)}
                with self.subTest(wears=wears):
                    sims.append((wears, _build("Adult", "f", 2, makeup=wears)["raw"]))
        self.assertEqual(sum(len(wears) for wears, _ in sims), 53)
        world = world_for([raw for _, raw in sims])
        for wears, raw in sims:
            with self.subTest(wears=wears):
                self.assertLessEqual(set(wears.values()), set(self.layers(raw)))
                rep = cc.check_saved_sim(raw, world)
                self.assertTrue(rep.ok, rep.problems)
        known = ss.overlay_families(LEGACY)
        beards = ["%s-%s" % (b, c) for b in studio_server.PHOTO_BEARDS if b for c in ss.HAIR_TONES]
        brows = ["uuface-brow%s-%s" % (b, c) for b in studio_server.PHOTO_BROWS for c in ss.HAIR_TONES]
        self.assertEqual([x for x in beards + brows + ["uuface-eye-" + e for e in studio_server.PHOTO_EYES] if x.replace("-", "_") not in known], [])

    @staticmethod
    def layers(raw):
        pkg = dbpf.Package("x", raw=raw)
        m = cc.read_rcol(next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_TXMT), ss.T_TXMT)["block"]["props"]
        return [m["baseTexture%d" % k] for k in range(int(m["numTexturesToComposite"]))]

    def test_make_up_the_checker_knows_by_name(self):
        """(2428) The longer names are let through one by one, and only as the game's own texture."""
        amber = "uufaceonlynewmakeup-lip-alwaysamber"
        self.assertEqual([bool(cc.LAYER.fullmatch(x)) for x in (amber, amber + "2", "uufaceonlynewmakeup-lip-other", "uufaceonlynewmakeup", "xx" + amber)],
                         [True, False, False, False, False])
        got = build(makeup={"lipstick": amber})
        wld = world_for([got["raw"]])
        wld._game_ti -= {cc.T["TXTR"] << 32 | ccscan.name_key(amber, cc.T["TXTR"])[1]}
        self.refused(got["raw"], "“%s”, which isn't one of the game's own" % amber, wld)

    def test_face_details_layer_made_by_the_tracker(self):
        """(Short sitting, 16 Dec) A photo Sim wearing face details (Make for the game's make-up, "##0x<group>!s2t_...")
        goes in when that texture is in the tracker's own made folder, and is refused when it's anywhere else or
        missing. The checker used to refuse every such layer, so no Sim with face details could go into the game."""
        from unittest import mock
        layer, fam = "##0x7f001234!s2t_face_details_test", "5e5510a0-c0ff-ee01-0000-000000000001"

        def names(sp, stage):
            out = studio_server._photo_names(sp, stage)
            return out[:2] + [layer] + out[2:]
        flag = ss.AGES["Adult"][0]
        base = next(p for p in ss.premades(LEGACY) if (p["age"], p["gender"], p["tone"]) == (flag, 1, 2))
        pkg = dbpf.Package(base["path"])
        aged = next(e for e in pkg.entries if e[1] == base["group"] and e[0] == ss.T_AGED)
        idr = next(e for e in pkg.entries if e[1] == base["group"] and e[0] == ss.T_IDR and e[2] == 1)
        a, refs = ss.props(pkg.data(aged)), ss.read_parts(pkg.data(idr))[1]
        hair = next(refs[a["le%d_0" % k]] for k in range(a["listcnt"]) if int(a["lk%d" % k]) == ss.K_HAIR)
        raw = ss.make(FakePlanner("%08x:%08x" % hair[1:3], "f"), LEGACY, spec("f", 2), names, "Adult",
                      extra_families={layer: fam})["raw"]
        g, i, i2 = ccscan.name_key(layer, cc.T["TXTR"])

        def world_with(where):
            wld = world_for([raw])
            wld._game = {k for k in wld._game if not (k >> 96 == cc.T["TXTR"] and (k >> 32) & 0xFFFFFFFF == i)}
            wld._game_ti.discard(cc._k2(cc.T["TXTR"], i))
            if where:
                wld.add_download((cc.T["TXTR"], g, i, i2), where)
            return wld
        rep = cc.check_saved_sim(raw, world_with(os.path.join("Sims 2 Tracker made", "Sims 2 Tracker Face details Test.package")))
        self.assertTrue(rep.ok, rep.problems)
        other = layer.replace("s2t_", "abc_")   # (anyone else's custom content: a layer the game's faces don't use)
        with mock.patch.object(cc, "CUSTOM_LOOKS", False):
            self.refused(raw, "isn't in a file the tracker made", world_with(os.path.join("Someone's CC", "details.package")))
            self.refused(raw, "isn't in a file the tracker made", world_with(None))
            self.refused(raw.replace(layer.encode(), other.encode()), None, world_with(os.path.join("Sims 2 Tracker made", "x.package")))
        # (8.44) with custom looks on: taken when that very texture is in Downloads, group and all, and counted
        with mock.patch.object(cc, "CUSTOM_LOOKS", True):
            rep = cc.check_saved_sim(raw, world_with(os.path.join("Someone's CC", "details.package")))
            self.assertTrue(rep.ok, rep.problems)
            self.refused(raw, "isn't in Downloads", world_with(None))
            elsewhere = world_with(None)
            elsewhere.add_download((cc.T["TXTR"], 0x1C0500AA, i, i2), "another.package")   # (the same name in another group)
            self.refused(raw, "isn't in Downloads", elsewhere)
            theirs = ss.make(FakePlanner("%08x:%08x" % hair[1:3], "f"), LEGACY, spec("f", 2), lambda sp, st: [x if x != layer else other for x in names(sp, st)],
                             "Adult", extra_families={other: fam})["raw"]
            g3, j, j2 = ccscan.name_key(other, cc.T["TXTR"])
            wld = world_for([theirs])
            wld._game = {k for k in wld._game if not (k >> 96 == cc.T["TXTR"] and (k >> 32) & 0xFFFFFFFF == j)}
            wld._game_ti.discard(cc._k2(cc.T["TXTR"], j))
            wld.add_download((cc.T["TXTR"], g3, j, j2), "blush.package")
            rep = cc.check_saved_sim(theirs, wld)
            self.assertTrue(rep.ok, rep.problems)
            self.assertIn("blush.package", [x[3] for x in rep.needs_downloads])

    def test_made_skin_tone_worn(self):
        """(17 Dec 2026, MADE_TONE_IN_GAME) a photo Sim in a skin tone made in Studio goes in wearing it: the
        description's skincolor, the skin part's and face material's tone are its family, the face layer is its face
        texture, and the bare-skin parts the premade wore are the tone's own. The checker takes it only with that
        face texture in the tracker's made folder."""
        from unittest import mock
        guid, layer = "7ec03008-47da-5442-afce-f2327bb82d0c", "##0x1c050000!s2t_sittingdeep_skin_5c3b2a_g90_3"
        flag = ss.AGES["Adult"][0]
        base = next(p for p in ss.premades(LEGACY) if (p["age"], p["gender"], p["tone"]) == (flag, 1, 2))
        pkg = dbpf.Package(base["path"])
        aged = next(e for e in pkg.entries if e[1] == base["group"] and e[0] == ss.T_AGED)
        idr = next(e for e in pkg.entries if e[1] == base["group"] and e[0] == ss.T_IDR and e[2] == 1)
        a, refs = ss.props(pkg.data(aged)), ss.read_parts(pkg.data(idr))[1]
        worn = {int(a["lk%d" % k]): refs[a["le%d_0" % k]] for k in range(a["listcnt"])}
        hair = worn[ss.K_HAIR]
        bare = {0x800001: 1, 0x800002: 2, 0x800004: 4, 0x800010: 16}   # (bald head, face, bare top, bare bottom)
        theirs = {tuple(worn[k]): {"age": 8, "gender": 1, "outfit": o, "fitness": 0, "type": "skin", "species": 1,
                                   "skintone": a["skincolor"]} for k, o in bare.items()}
        mine = {(8, 1, o, 0, "skin", 1): (0x1C050000, 0x8000_0000 | o) for o in bare.values()}
        planner = FakePlanner("%08x:%08x" % hair[1:3], "f")
        planner.skin_face = lambda g, stage, sex: layer if g == guid else None
        with mock.patch.object(ss, "worn_part_props", lambda pl, r, cache: theirs.get(tuple(r))), \
                mock.patch.object(ss, "made_tone_parts", lambda pl, g, cache, any_maker=False: mine if g == guid else {}):
            got = ss.make(planner, LEGACY, spec("f", 2), studio_server._photo_names, "Adult", skin_tone=guid.upper())
            plain = ss.make(planner, LEGACY, spec("f", 2), studio_server._photo_names, "Adult")
        self.assertEqual(plain["raw"], build()["raw"], "without a made tone, the same bytes as before")
        # (r49) the two differ, so their files are named apart and each gets its own Sim Bin picture
        self.assertNotEqual(got["file"], plain["file"])
        self.assertTrue(plain["file"].endswith(" " + plain["sha256"][:6]), plain["file"])
        out = dbpf.Package("x", raw=got["raw"])
        data = {(e[0], e[2]): out.data(e) for e in out.entries}
        a2 = ss.props(data[(ss.T_AGED, 1)])
        self.assertEqual(a2["skincolor"], guid)
        self.assertEqual(ss.props(next(d for (t, _), d in data.items() if t == ss.T_GZPS))["skintone"], guid)
        m = cc.read_rcol(next(d for (t, _), d in data.items() if t == ss.T_TXMT), ss.T_TXMT)["block"]["props"]
        self.assertEqual((m["cafSkinTone"], m["baseTexture0"], m["stdMatBaseTextureName"]), (guid, layer, layer))
        new = ss.read_parts(data[(ss.T_IDR, 1)])[1]
        now = {int(a2["lk%d" % k]): tuple(new[a2["le%d_0" % k]]) for k in range(a2["listcnt"])}
        for k, o in bare.items():
            self.assertEqual(now[k], (ss.T_GZPS, 0x1C050000, 0x8000_0000 | o, 0))
        self.assertEqual(now[ss.K_HAIR], tuple(hair))
        g, i, i2 = ccscan.name_key(layer, cc.T["TXTR"])

        def world_with(where):
            wld = world_for([got["raw"]])
            wld._game = {k for k in wld._game if not (k >> 96 == cc.T["TXTR"] and (k >> 32) & 0xFFFFFFFF == i)}
            wld._game_ti.discard(cc._k2(cc.T["TXTR"], i))
            if where:
                wld.add_download((cc.T["TXTR"], g, i, i2), where)
                for o in bare.values():
                    wld.add_download((ss.T_GZPS, 0x1C050000, 0x8000_0000 | o, 0), where)
            return wld
        made = os.path.join("Sims 2 Tracker made", "Sims 2 Tracker Sitting deep skin tone.package")
        rep = cc.check_saved_sim(got["raw"], world_with(made))
        self.assertTrue(rep.ok, rep.problems)
        with mock.patch.object(cc, "CUSTOM_LOOKS", False):
            self.refused(got["raw"], "isn't in a file the tracker made", world_with(os.path.join("Someone's CC", "skin.package")))
        with mock.patch.object(cc, "CUSTOM_LOOKS", True):   # (8.44: a tone from Downloads)
            rep = cc.check_saved_sim(got["raw"], world_with(os.path.join("Someone's CC", "skin.package")))
            self.assertTrue(rep.ok, rep.problems)
        game_layer = studio_server._photo_names(spec("f", 2), 3)[0]
        self.refused(got["raw"].replace(layer.encode(), game_layer.encode()), None, world_with(made))
        with mock.patch.object(ss, "worn_part_props", lambda pl, r, cache: theirs.get(tuple(r))), \
                mock.patch.object(ss, "made_tone_parts", lambda pl, g, cache, any_maker=False: {k: v for k, v in mine.items() if k[2] != 4}):
            with self.assertRaisesRegex(ss.Cannot, "no bare body"):
                ss.make(planner, LEGACY, spec("f", 2), studio_server._photo_names, "Adult", skin_tone=guid)
        planner.skin_face = lambda g, stage, sex: None
        with mock.patch.object(ss, "worn_part_props", lambda pl, r, cache: theirs.get(tuple(r))), \
                mock.patch.object(ss, "made_tone_parts", lambda pl, g, cache, any_maker=False: mine):
            with self.assertRaisesRegex(ss.Cannot, "no face"):
                ss.make(planner, LEGACY, spec("f", 2), studio_server._photo_names, "Adult", skin_tone=guid)


@unittest.skipUnless(ss is not None, "needs the Studio")
class MadeToneTests(unittest.TestCase):
    """(17 Dec 2026) finding a Studio-made skin tone's parts, and the switch that keeps it out of the game for now."""

    def tone_package(self, folder, guid, names):
        from studio import recolour as rc
        U, S = 0xEB61E4F7, 0x0B8BEA18
        res = []
        for n, (name, outfit) in enumerate(names):
            items = [(U, "age", 8), (U, "fitness", 0), (U, "gender", 1), (S, "name", name), (U, "outfit", outfit),
                     (S, "skintone", guid), (U, "species", 1), (S, "type", "skin")]
            res.append((ss.T_GZPS, 0x1C050000, 0x80000000 | n, 0, rc.cpf_bytes(items)))
        path = os.path.join(folder, "tone.package")
        with open(path, "wb") as f:
            f.write(w.package_bytes(res))
        return path

    def planner(self, path, guid):
        idx = {"pkgs": [path], "skinfaces": {"1c050000:80000001": ["s2t_face", 0, guid, 8, 1]}}
        return types.SimpleNamespace(install=types.SimpleNamespace(idx=idx))

    def test_parts_by_place(self):
        guid = "7ec03008-47da-5442-afce-f2327bb82d0c"
        with tempfile.TemporaryDirectory() as d:
            path = self.tone_package(d, guid, [("s2t_tone_bald", 1), ("s2t_tone_face", 2), ("s2t_tone_top", 4)])
            got = ss.made_tone_parts(self.planner(path, guid), guid, {})
            self.assertEqual(got, {(8, 1, o, 0, "skin", 1): (0x1C050000, 0x80000000 | n) for n, o in enumerate((1, 2, 4))})
            with self.assertRaisesRegex(ss.Cannot, "isn't in Downloads"):
                ss.made_tone_parts(self.planner(path, guid), "11111111-2222-3333-4444-555555555555", {})
            path = self.tone_package(d, guid, [("s2t_tone_bald", 1), ("SleepyTabby_face", 2)])
            with self.assertRaisesRegex(ss.Cannot, "wasn't made in Studio"):
                ss.made_tone_parts(self.planner(path, guid), guid, {})
            self.assertEqual(len(ss.made_tone_parts(self.planner(path, guid), guid, {}, any_maker=True)), 2, "(8.44) anyone's, when asked")

    def test_on_after_the_game_test(self):
        self.assertTrue(studio_server.MADE_TONE_IN_GAME)   # (on since 18 Dec, after its Legacy copy test)
        spec = {"skin": "7ec03008-47da-5442-afce-f2327bb82d0c", "fmt": studio_server.PHOTO_FORMAT}
        from unittest import mock
        with mock.patch.object(studio_server, "MADE_TONE_IN_GAME", False):   # (switched off: the nearest game tone, as before)
            self.assertIsNone(studio_server._made_tone(None, spec))
        with mock.patch.object(studio_server, "MADE_TONE_IN_GAME", True), \
                mock.patch.object(ss, "made_tone_parts", lambda pl, g, cache, any_maker=False: {(1,): (1, 2)}):
            self.assertEqual(studio_server._made_tone(None, spec), spec["skin"])
            self.assertIsNone(studio_server._made_tone(None, dict(spec, skin="00000002-0000-0000-0000-000000000000")), "a game tone")
            self.assertIsNone(studio_server._made_tone(None, dict(spec, fmt=1)))
        with mock.patch.object(studio_server, "MADE_TONE_IN_GAME", True):
            def none(pl, g, cache, any_maker=False):
                raise ss.Cannot("their skin tone isn't in Downloads")
            with mock.patch.object(ss, "made_tone_parts", none):
                self.assertIsNone(studio_server._made_tone(None, spec), "an undone or Downloads tone: the nearest game tone")

    def test_custom_looks_kept_only_where_they_can_be_worn(self):
        """(8.44) What goes in of a photo Sim's own colours and make-up, and what's said to have been left off."""
        from unittest import mock
        eye, lip, beard, brow = ("%08x-1111-2222-3333-444444444444" % n for n in range(1, 5))
        have = {eye: ("##0x1c050001!violet", "eye", 5), lip: ("##0x1c050002!red_lips", "lipstick", 90),
                beard: ("##0x1c050003!bristles", "beard", 60), brow: ("brows_without_a_group", "brows", 100)}
        asked = []
        planner = types.SimpleNamespace(overlay_layer=lambda fam, stage, sex, **kw: asked.append(kw) or have.get(fam))
        spec = {"name": "Bea", "sex": "m", "fmt": studio_server.PHOTO_FORMAT, "eyeg": eye, "hairg": "00000009-1111-2222-3333-444444444444",
                "skin": "00000008-1111-2222-3333-444444444444", "cmk": {"lipstick": lip, "beard": beard, "brows": brow}}
        with mock.patch.object(cc, "CUSTOM_LOOKS", False):
            self.assertEqual(studio_server._custom_looks(planner, spec, 3), ({"name": "Bea", "sex": "m", "fmt": spec["fmt"]}, {}))
        with mock.patch.object(cc, "CUSTOM_LOOKS", True), mock.patch.object(cc, "CUSTOM_HAIR", False):
            kept, layers = studio_server._custom_looks(planner, spec, 3)
            self.assertEqual((kept["eyeg"], kept["cmk"], "hairg" in kept), (eye, {"lipstick": lip, "beard": beard}, False))
            self.assertEqual(layers, {have[f][0]: f for f in (eye, lip, beard)})
            self.assertEqual(studio_server._custom_left(spec, kept, "a tone", {}), ["hair colour", "eyebrows"])
            self.assertEqual(studio_server._custom_left(spec, kept, None, {"own_hair": True}), ["skin tone", "eyebrows"])
            self.assertNotIn("beard", studio_server._custom_looks(planner, spec, 2)[0]["cmk"], "no beard on a teen")
            asked.clear()
            studio_server._custom_looks(planner, dict(spec, hair="brown"), 3)
            studio_server._custom_looks(planner, dict(spec, hair="brown", skin=None, tone=2), 4)
            self.assertEqual([asked[0], asked[-1]], [
                {"only": True, "hair": "00000002-0000-0000-0000-000000000000", "skin": spec["skin"]},
                {"only": True, "hair": "00000005-0000-0000-0000-000000000000", "skin": "00000002-0000-0000-0000-000000000000"}],
                "only what's made for their hair colour (an elder's is grey, a custom one off for now) and skin tone")

    def test_hair_in_a_colour_of_its_own(self):
        """(8.44) the style in the custom colour at this age and sex, or none; never for elders."""
        tone = "00000009-1111-2222-3333-444444444444"
        parts = [{"key": "1:%d" % n, "name": "h%d" % n, "group": g, "ages": a, "sex": s, "clone": False, "colour": "black"}
                 for n, (g, a, s) in enumerate((("x", 8, "f"), ("x", 8, "f"), ("x", 4, "f"), ("y", 8, "f")))]
        row = lambda t: ["", 0, "", 0, 0, 0, 0, 0, t]   # noqa: E731
        planner = types.SimpleNamespace(_hair_db=lambda: {"parts": parts, "by_key": {p["key"]: p for p in parts}},
                                        install=types.SimpleNamespace(idx={"gzps": {"1:0": row(""), "1:1": row(tone), "1:2": row(tone), "1:3": row(tone)}}))
        self.assertEqual(ss.pick_own_hair(planner, "1:0", "f", 3, tone), "1:1")
        self.assertEqual(ss.pick_own_hair(planner, "1:0", "f", 2, tone), "1:2")
        for style, sex, stage, fam in (("1:0", "m", 3, tone), ("1:0", "f", 4, tone), ("9:9", "f", 3, tone), ("1:0", "f", 3, None)):
            self.assertIsNone(ss.pick_own_hair(planner, style, sex, stage, fam))
        self.assertEqual([ss.part_tone(planner, k) for k in ("1:0", "1:1", "9:9")], ["", tone, ""])

    def test_a_tone_made_a_moment_ago_is_found(self):
        """(Sitting, 18 Dec 2026) a photo Sim put in straight after its tone was made went in wearing a game tone: the
        3D index hadn't read Downloads since, so the tone's parts weren't found. Downloads is read first now."""
        from unittest import mock
        spec = {"skin": "7ec03008-47da-5442-afce-f2327bb82d0c", "fmt": studio_server.PHOTO_FORMAT}
        read = []
        planner = mock.Mock()
        planner.install.ready = lambda downloads=None: read.append(downloads)
        def parts(pl, g, cache, any_maker=False):
            if not read:
                raise ss.Cannot("their skin tone isn't in Downloads")
            return {(1,): (1, 2)}
        with mock.patch.object(studio_server, "MADE_TONE_IN_GAME", True), mock.patch.object(ss, "made_tone_parts", parts):
            self.assertEqual(studio_server._made_tone(planner, spec, r"C:\game\Downloads"), spec["skin"])
        self.assertEqual(read, [r"C:\game\Downloads"])

@unittest.skipUnless(HAVE, "needs the Studio and the Legacy copy's install")
class SavedSimFuzzTests(unittest.TestCase):
    """Broken saved Sims: the checker never raises, refuses every broken header, index and cut, and a damaged byte
    inside passes only where it's a free value (a position, a texture place)."""
    REAL_GAME = "a saved Sim is built from the Legacy copy's own premades; skipped without it"   # (tools/testgroup.py: reads the real game on purpose)

    @classmethod
    def setUpClass(cls):
        cls.good = build()["raw"]
        cls.world = world_for([cls.good])

    def refused(self, raw, case):
        rep = cc.check_saved_sim(raw, self.world)
        self.assertFalse(rep.ok, case)
        self.assertTrue(rep.problems[0].endswith("."), (case, rep.problems))
        self.assertFalse(any(INTERNAL in p for p in rep.problems), (case, rep.problems))

    def test_cuts_and_additions(self):
        for cut in range(0, len(self.good), len(self.good) // 150):
            self.refused(self.good[:cut], "cut at %d" % cut)
        for extra in (b"\0", b"\0" * 24, b"DBPF"):
            self.refused(self.good + extra, "added")

    def test_header_and_index(self):
        rnd = random.Random(73)
        raw = self.good
        for off in range(4, 96, 4):
            cur = struct.unpack_from("<I", raw, off)[0]
            for val in {0, 1, 0xFFFFFFFF, cur + 1, rnd.getrandbits(32)} - {cur}:
                bad = bytearray(raw)
                struct.pack_into("<I", bad, off, val)
                self.refused(bytes(bad), "header %#x" % off)
        count, off = struct.unpack_from("<2I", raw, 0x24)
        for k in range(count):
            for field in range(6):
                at = off + 24 * k + 4 * field
                cur = struct.unpack_from("<I", raw, at)[0]
                for val in {cur ^ 1, 0, rnd.getrandbits(32)} - {cur}:
                    bad = bytearray(raw)
                    struct.pack_into("<I", bad, at, val)
                    self.refused(bytes(bad), "entry %d field %d" % (k, field))

    def test_each_resource_cut_or_padded(self):
        pkg = dbpf.Package("x", raw=self.good)
        res = [tuple(e[:4]) + (pkg.data(e),) for e in pkg.entries]
        for k, r in enumerate(res):
            for d in (r[4][:-1], r[4] + b"\0", r[4][:len(r[4]) // 2]):
                bad = list(res)
                bad[k] = r[:4] + (d,)
                self.refused(w.package_bytes(bad), "resource %d" % k)

    def test_random_damage(self):
        rnd = random.Random(2027)
        pkg = dbpf.Package("x", raw=self.good)
        free = []   # (where the meshes' and the face record's numbers are: a changed one there can still be a good Sim)
        for e in pkg.entries:
            if e[0] in (ss.T_GMDC, cc.SAVED["FACE_RECORD"]):
                free.append((e[4], e[4] + e[5]))
        refused = 0
        for n in range(300):
            bad = bytearray(self.good)
            spots = sorted({rnd.randrange(len(bad)) for _ in range(rnd.choice((1, 2, 4)))})
            for s in spots:
                bad[s] ^= rnd.randrange(1, 256)
            rep = cc.check_saved_sim(bytes(bad), self.world)
            self.assertFalse(any(INTERNAL in p for p in rep.problems), rep.problems)
            if rep.ok:
                self.assertTrue(all(any(a <= s < b for a, b in free) for s in spots), "a change outside the free values passed")
            else:
                refused += 1
        self.assertGreater(refused, 50)

    def test_junk(self):
        rnd = random.Random(10)
        for n in range(200):
            size = rnd.choice((0, 1, 96, 120, 1000))
            self.refused(bytes(rnd.getrandbits(8) for _ in range(size)), "junk")
        self.refused(None, "not bytes")


@unittest.skipUnless(HAVE, "needs the Studio and the Legacy copy's install")
class WornTests(unittest.TestCase):
    """(656) Glasses and jewellery on a saved Sim (studio/worn.py): built as the game's own premade Sims have them, and
    nothing else let through by the checker."""
    REAL_GAME = "a saved Sim is built from the Legacy copy's own premades; skipped without it"
    ALL = {"glasses": "eyeglassesnoframe_black", "earrings": "earringhoopsmall_gold", "nose": "nosepin_gold", "necklace": "necklacechain_gold"}

    @classmethod
    def setUpClass(cls):
        cls.table = studio_server.photo_accessories()
        cls.one = cls.make({"glasses": cls.ALL["glasses"]})
        cls.all = cls.make(cls.look())
        cls.world = world_for([cls.one["raw"], cls.all["raw"]])
        cls.world._game.update(cc._k4(*x["key"]) for x in cls.one["worn"] + cls.all["worn"])   # (glasses are named only by their pieces)

    @classmethod
    def look(cls):
        """One look from each menu that comes in adult women's sizes."""
        return {m: next(k for k, v in looks.items() if v["at"].get("3f")) for m, looks in cls.table["looks"].items() if m not in ("necklace", "beard")}

    @classmethod
    def make(cls, acc, stage=3, sex="f", bit=8, fit=None, plain=False, made=None):
        from studio import worn
        base = next(p for p in ss.premades(LEGACY) if (p["age"], p["gender"], p["tone"]) == (bit, 1 if sex == "f" else 2, 2))
        pkg = dbpf.Package(base["path"])
        d = {e[0]: pkg.data(e) for e in pkg.entries if e[1] == base["group"] and e[2] == 1}
        a, refs = ss.props(d[ss.T_AGED]), ss.read_parts(d[ss.T_IDR])[1]
        hair = next(refs[a["le%d_0" % k]] for k in range(a["listcnt"]) if int(a["lk%d" % k]) == ss.K_HAIR)
        planner = FakePlanner("%08x:%08x" % hair[1:3], sex)
        planner.model.mesh = lambda name: None if name.endswith("LOD15") else types.SimpleNamespace(v=[(0.0, 0.0, 1.6)], uv=[(0.5, 0.5)])
        wanted, left = worn.chosen(acc, cls.table, stage, 1 if sex == "f" else 0, ("glasses", "earrings", "nose", "necklace", "beard"))
        assert not left, left
        return ss.make(planner, LEGACY, spec(sex=sex), studio_server._photo_names, ("Child", "Teen", "Adult", "Elder")[stage - 1],
                       **({} if plain else {"acc": (wanted, fit or (lambda name, pts, rest, now: [(x, y + 0.001, z) for x, y, z in pts])) + ((made,) if made else ())}))

    def test_a_solid_beard_goes_in_as_the_games_own_do(self):
        """P9: a piece of its own for every kind of clothes, with a pair of glasses too, and nothing else in its place."""
        got = self.make({"beard": "beardfull_brown", "glasses": "eyeglassesthinrims"}, sex="m")
        worn_ = {dict(x["parts"]).get("beard"): x for x in got["worn"]}
        self.assertEqual((len(got["worn"]), worn_["amfacebeardfull_brown"]["category"], worn_["amfacebeardfull_brown"]["jewellery"]), (2, 895, False))
        world = self.world_of(got)
        self.assertEqual(self.report(got, world=world).problems, [])
        self.assertTrue(self.report(got, notes=[x for x in got["worn"] if "beard" not in dict(x["parts"])], world=world).problems)
        from studio import worn
        again = worn.notes_for(LEGACY, self.table, got["raw"])
        self.assertTrue([n for n in again if n["family"] == worn_["amfacebeardfull_brown"]["family"]], "read again from the game's files, for Put it back")

    def test_a_plain_sim_needs_none_of_the_games_files_read_for_glasses(self):
        """1059: only a Sim who wears some can be refused because the files they come from can't be read."""
        from studio import worn
        plain = self.make({}, plain=True)["raw"]
        with mock.patch.object(worn, "_game", side_effect=OSError("gone")):
            self.assertEqual(worn.notes_for(LEGACY, self.table, plain), [])
            with self.assertRaises(OSError):
                worn.notes_for(LEGACY, self.table, self.one["raw"])

    @staticmethod
    def world_of(got):
        world = world_for([got["raw"]])
        world._game.update(cc._k4(*x["key"]) for x in got["worn"])
        return world

    def report(self, got, raw=None, notes=None, world=None):
        world = world or self.world
        world.add_worn(got["worn"] if notes is None else notes)
        return cc.check_saved_sim(raw or got["raw"], world)

    def refused(self, got, raw):
        rep = self.report(got, raw)
        self.assertTrue(rep.problems)
        self.assertNotIn(INTERNAL, rep.problems[0])
        return rep.problems[0]

    def aged(self, got):
        pkg = dbpf.Package("x", raw=got["raw"])
        return ss.props(pkg.data(next(e for e in pkg.entries if e[0] == ss.T_AGED)))

    def test_glasses_go_beside_the_face(self):
        self.assertEqual(self.report(self.one).problems, [])
        a = self.aged(self.one)
        k = next(k for k in range(a["listcnt"]) if a["lk%d" % k] == str(ss.K_FACE))
        self.assertEqual((a["ls%d" % k], a["le%d_1" % k] - a["le%d_0" % k]), ("2", 1))
        self.assertNotIn(str(0x10020), [a["lk%d" % n] for n in range(a["listcnt"])], "glasses have no place of their own")
        self.assertEqual(len(dbpf.Package("x", raw=self.one["raw"]).entries), 20)

    def test_jewellery_has_its_own_place_too(self):
        self.assertEqual(self.report(self.all).problems, [])
        a, n = self.aged(self.all), len(self.all["worn"])
        self.assertEqual(n, 4, "glasses, two earrings and a nose piece")
        said = {a["lk%d" % k]: a["ls%d" % k] for k in range(a["listcnt"])}
        self.assertEqual((said[str(ss.K_FACE)], said[str(0x10020)]), (str(1 + n), str(n - 1)))

    def test_only_the_games_own_as_noted(self):
        self.assertIn("aren't one of the game's own", self.report(self.one, notes=[]).problems[0])
        self.assertIn("aren't one of the game's own", self.report(self.one, notes=self.all["worn"][1:]).problems[0])
        without = copy.deepcopy(self.world)
        without._game.discard(cc._k4(*self.one["worn"][0]["key"]))
        without.add_worn(self.one["worn"])
        self.assertTrue(cc.check_saved_sim(self.one["raw"], without).problems, "an item that isn't in the game")

    def test_glasses_in_a_made_colour(self):
        """(P3, 30 Dec 2026) in a colour made in Make for the game: their own material and family, and only while that material is in a file
        the tracker made. On since its Legacy sitting, 31 Dec 2026."""
        from studio import worn
        self.assertIs(studio_server.MADE_ACC_IN_GAME, True)
        mat, fam = "##0x1c050000!s2t_red_glasses_m0", "f0214530-46fe-5d3b-a81e-23991fbf68d7"
        own = {"family": fam, "items": ["afaccessoryeyeglassesnoframe_black"], "mats": {"frame": mat}}
        got = self.make({"glasses": self.ALL["glasses"]}, made={"glasses": own})
        self.assertEqual([x["made"] for x in got["worn"]], [[mat]])
        self.assertIn(fam.encode(), got["raw"])
        key = cc.name_key(mat, cc.T["TXMT"])

        def world(where):
            out = self.world_of(got)
            out._game = {k for k in out._game if k != cc._k4(cc.T["TXMT"], *key)}
            out._game_ti.discard(cc._k2(cc.T["TXMT"], key[1]))
            if where:
                out.add_download((cc.T["TXMT"], *key), where)
            return out
        file = os.path.join("Sims 2 Tracker made", "Sims 2 Tracker Red glasses.package")
        rep = self.report(got, world=world(file))
        self.assertEqual(rep.problems, [])
        self.assertIn(file, [x[3] for x in rep.needs_downloads], "their Undo and the made list know of it")
        for where in (None, os.path.join("Someone's CC", "red.package")):
            self.assertIn("isn't in a file the tracker made", self.report(got, world=world(where)).problems[0])
        self.assertTrue(self.report(got, notes=self.one["worn"], world=world(file)).problems, "not without the note that they're made")
        notes = worn.notes_for(LEGACY, self.table, got["raw"], [own])   # (Put it back, with the world read afresh)
        self.assertEqual(self.report(got, notes=notes, world=world(file)).problems, [])
        self.assertTrue(self.report(got, notes=worn.notes_for(LEGACY, self.table, got["raw"]), world=world(file)).problems)
        self.assertEqual([x["made"] for x in self.make({"glasses": self.ALL["glasses"]}, made={"glasses": {**own, "items": ["another"]}})["worn"]], [[]], "another frame's colour isn't used")

    def test_a_necklace_is_only_named(self):
        """(P7, 30 Dec 2026) as the game's one premade Sim with a necklace has it: its key in the jewellery's place and its family in the face
        material's list, and no records of its own; and nothing but the game's own necklace for their age and sex."""
        from studio import worn
        look = {"necklace": self.ALL["necklace"]}
        got, plain = self.make(look), self.make({}, plain=True)
        note = got["worn"][0]
        self.assertEqual((len(got["worn"]), note["necklace"], note["key"][0], got["unworn"]), (1, True, worn.T_XMOL, []))
        self.assertEqual(self.report(got, world=self.world_of(got)).problems, [])
        kinds = lambda raw: sorted(e[:4] for e in dbpf.Package("x", raw=raw).entries)   # noqa: E731
        self.assertEqual([k[0] for k in kinds(got["raw"])], [k[0] for k in kinds(plain["raw"])], "no records of its own")
        a = self.aged(got)
        k = next(k for k in range(a["listcnt"]) if a["lk%d" % k] == str(worn.K_JEWEL))
        pkg = dbpf.Package("x", raw=got["raw"])
        lists = lambda raw: ss.read_parts(next(pkg.data(e) for pkg in [dbpf.Package("x", raw=raw)] for e in pkg.entries if e[0] == ss.T_IDR and e[2] == 1))[1]   # noqa: E731
        self.assertEqual((a["ls%d" % k], tuple(lists(got["raw"])[a["le%d_0" % k]])), ("1", note["key"]))
        self.assertIn(note["family"].encode(), next(pkg.data(e) for e in pkg.entries if e[0] == ss.T_TXMT))
        # refused: without the note, another item in its place, one for another age or sex, two of them, and a family left out
        for notes in ([], self.one["worn"], [{**note, "fits": (4, 1)}], [{**note, "fits": (8, 2)}], [{**note, "jewellery": False}]):
            self.assertTrue(self.report(got, notes=notes, world=self.world_of(got)).problems, notes and notes[0].get("fits"))
        gone = self.world_of(got)
        gone._game.discard(cc._k4(*note["key"]))
        self.assertTrue(self.report(got, world=gone).problems, "one that isn't in the game")
        fam = note["family"].encode()
        self.assertTrue(self.report(got, got["raw"].replace(fam, b"0" * 8 + fam[8:]), world=self.world_of(got)).problems)
        self.assertEqual(self.report(got, notes=worn.notes_for(LEGACY, self.table, got["raw"]), world=self.world_of(got)).problems, [], "Put it back reads it again")
        # with everything else, on others
        for stage, sex, bit in ((3, "m", 8), (4, "f", 16), (1, "f", 2)):
            at = "%d%s" % (stage, sex)
            acc = {m: next((k for k, v in looks.items() if v["at"].get(at)), None) for m, looks in self.table["looks"].items()}
            both = self.make({m: v for m, v in acc.items() if v}, stage, sex, bit)
            self.assertTrue(both["worn"][-1].get("necklace"), at)
            self.assertEqual(self.report(both, world=self.world_of(both)).problems, [], at)
            self.assertEqual(self.report(both, notes=worn.notes_for(LEGACY, self.table, both["raw"]), world=self.world_of(both)).problems, [], at)
        # every one in the table can be read, and is jewellery the game's own list shows
        found = worn._game(LEGACY)
        for look in self.table["looks"]["necklace"].values():
            for at, names in look["at"].items():
                it = worn.necklace(LEGACY, names[0], int(at[0]), 1 if at[1] == "f" else 0, found)
                self.assertEqual({g for g, _ in it["parts"]}, set(self.table["items"][names[0]]["mats"]))

    def test_changed_pieces_refused(self):
        from studio import worn
        names = worn.piece_names(3, 1)
        at = {t: worn._key(n, t)[0] for t, n in names.items()}
        mesh = next(dbpf.Package("x", raw=self.one["raw"]).data(e) for e in dbpf.Package("x", raw=self.one["raw"]).entries if e[0] == ss.T_GMDC and e[2] == at[ss.T_GMDC])
        pts = worn.points(mesh)
        far = [(x + 0.2, y, z) if n == 5 else (x, y, z) for n, (x, y, z) in enumerate(pts)]
        nan = [(float("nan"), y, z) if n == 5 else (x, y, z) for n, (x, y, z) in enumerate(pts)]
        for t, i, change in ((ss.T_GMDC, at[ss.T_GMDC], lambda d: worn.with_points(d, far)),
                             (ss.T_GMDC, at[ss.T_GMDC], lambda d: worn.with_points(d, nan)),
                             (ss.T_GMDC, at[ss.T_GMDC], lambda d: d[:-9] + bytes([d[-9] ^ 1]) + d[-8:]),
                             (ss.T_GMDC, at[ss.T_GMDC], lambda d: d + bytes(4)),
                             (ss.T_GMND, at[ss.T_GMND], lambda d: d[:12] + b"abcd" + d[16:]),
                             (ss.T_GMND, at[ss.T_GMND], lambda d: d + b"x"),
                             (ss.T_CRES, at[ss.T_CRES], lambda d: d[:-9] + bytes([d[-9] ^ 1]) + d[-8:]),
                             (ss.T_SHPE, at[ss.T_SHPE], lambda d: d.replace(b"noframe_frameblack", b"noframe_framexlack")),
                             (ss.T_GZPS, 2, lambda d: ss.with_values(d, {"category": (ss.U32, 1)})),
                             (ss.T_GZPS, 2, lambda d: ss.with_values(d, {"outfit": (ss.U32, 1)})),
                             (ss.T_IDR, 2, lambda d: d[:-1] + b"x")):
            self.refused(self.one, replace(self.one["raw"], t, change, i))

    def dressed(self, clothes, acc=None):
        with mock.patch.object(ss, "pick_clothes", return_value=clothes):
            return self.make(acc or {}, plain=not acc)

    def test_clothes_not_for_every_day_beside_the_everyday_ones(self):
        """1096: under their own kind of wear, with the everyday hair, face and jewellery again, as the game lists its own Sims'."""
        a = self.aged(self.make({}, plain=True))
        parts = [k for k in range(a["listcnt"]) if int(a["lk%d" % k]) in (ss.K_TOP, ss.K_BODY, ss.K_BOTTOM)]
        self.assertTrue(parts)
        for n, bit in enumerate(b for b in cc.SAVED_WEAR if b != 64):   # (a whole outfit and a top with a bottom by turns, two of them with glasses and jewellery)
            clothes = [(bit << 16 | 4, "2c17b74a:00000004"), (bit << 16 | 16, "2c17b74a:00000010")] if n % 2 else [(bit << 16 | 8, "2c17b74a:00000008")]
            acc = self.look() if n in (1, 2) else None
            got = self.dressed(clothes, acc)
            self.assertEqual(self.report(got, world=self.world_of(got)).problems, [])
            self.assertEqual((ss.WEAR_KINDS[got["wear"]], got["kept_clothes"]), (bit, False))
            self.assertEqual(ss.wears(got["raw"]), got["wear"])
            now = self.aged(got)
            at = {int(now["lk%d" % k]): [now["le%d_%d" % (k, m)] for m in range(int(now["ls%d" % k]))] for k in range(now["listcnt"])}
            self.assertEqual(list(at), sorted(at))
            for part in (1, 2) + ((0x20,) if acc else ()):
                self.assertEqual(at[bit << 16 | part], at[0x10000 | part])
            self.assertTrue(all(int(a["lk%d" % k]) in at for k in parts), "their everyday clothes stay")

    def test_an_outfit_for_every_occasion(self):
        """N3: each kind beside the everyday clothes, with the same hair, face and jewellery; ones not made for the age are named and left off."""
        picks = {"a:%d" % n: [(bit << 16 | 8, "2c17b74a:00000008")] if n % 2 else [(bit << 16 | 4, "2c17b74a:00000004"), (bit << 16 | 16, "2c17b74a:00000010")]
                 for n, bit in enumerate(ss.WEARS.values())}
        chosen = {name: ["a:%d" % n, ""] for n, name in enumerate(ss.WEARS)}
        real = spec
        with mock.patch.object(ss, "pick_clothes", side_effect=lambda p, k, sex, stage, low=None, worn_as=0: picks.get(k)), \
                mock.patch.dict(globals(), {"spec": lambda **kw: real(**kw, wears=dict(chosen, swimwear=["a:9", ""]))}):
            got = self.make(self.look())
        self.assertEqual((got["unwears"], got["wears"]), (["swimwear"], sorted(set(ss.WEARS) - {"swimwear"})))
        self.assertEqual(self.report(got, world=self.world_of(got)).problems, [])
        now = self.aged(got)
        at = {int(now["lk%d" % k]): [now["le%d_%d" % (k, m)] for m in range(int(now["ls%d" % k]))] for k in range(now["listcnt"])}
        self.assertEqual(list(at), sorted(at))
        for name, bit in ss.WEARS.items():
            self.assertEqual([p for p in (1, 2, 4, 8, 16, 32) if bit << 16 | p in at], [] if name == "swimwear" else [1, 2, 8, 32] if ss.WEARS[name] in (64, 8, 4096) else [1, 2, 4, 16, 32], name)
        # one of them half dressed, or with somebody else's face: still refused
        k = {int(now["lk%d" % n]): n for n in range(now["listcnt"])}
        world = self.world_of(got)
        world.add_worn(got["worn"])
        for vals in ({"lk%d" % k[32 << 16 | 4]: str(32 << 16 | 8)}, {"le%d_0" % k[64 << 16 | 2]: now["le%d_0" % k[64 << 16 | 8]]}, {"lk%d" % k[64 << 16 | 1]: str(128 << 16 | 1)}):
            rep = cc.check_saved_sim(replace(got["raw"], ss.T_AGED, lambda d, vals=vals: ss.with_values(d, {x: (ss.STR if isinstance(v, str) else ss.U32, v) for x, v in vals.items()})), world)
            self.assertTrue(rep.problems, vals)

    def test_switched_off_the_ones_from_before_the_note_stay_out(self):
        """1143: 8.80 and 8.81 kept no note of the kind of wear, so Put it back returned them with the switch off."""
        formal, plain = self.dressed([(0x200008, "2c17b74a:00000008")])["raw"], self.make({}, plain=True)["raw"]
        self.assertEqual(ss.wears(plain), "")
        on = lambda raw, rec: studio_server._made_switched_on(rec, raw)   # noqa: E731
        sim, song = {"place": "savedsims"}, {"place": "music"}
        self.assertTrue(on(formal, sim))
        with mock.patch.object(studio_server, "WEAR_IN_GAME", False):
            self.assertEqual([on(formal, sim), on(plain, sim), on(b"x", sim), on(None, sim), on(formal, song)], [False, True, True, True, True])

    def test_other_wear_changed_is_refused(self):
        got = self.dressed([(0x200008, "2c17b74a:00000008")], self.look())
        a, world = self.aged(got), self.world_of(got)
        world.add_worn(got["worn"])
        k = {int(a["lk%d" % n]): n for n in range(a["listcnt"])}
        hair, face, body, own = (k[0x200000 | x] for x in (1, 2, 8, 0x20))
        for vals in ({"lk%d" % body: str(0x80008)}, {"lk%d" % body: str(0x200004)}, {"lk%d" % body: str(0x200040)}, {"lk%d" % body: str(0x400008)}, {"lk%d" % body: str(0x200001)},
                     {"le%d_0" % hair: a["le%d_0" % body]}, {"le%d_1" % face: a["le%d_0" % face]}, {"ls%d" % face: "1"}, {"ls%d" % own: "1"}, {"le%d_0" % body: a["le%d_0" % hair]},
                     {"ls%d" % hair: "01"}, {"ls%d" % body: "2"}, {"lk%d" % hair: str(0x200008)}, {"lk%d" % own: str(0x400020)}, {"lk%d" % hair: "0" + str(0x200001)},
                     {"lk%d" % k[ss.K_HAIR]: str(0x80001)}, {"listcnt": a["listcnt"] - 1}):
            rep = cc.check_saved_sim(replace(got["raw"], ss.T_AGED, lambda d: ss.with_values(
                d, {x: (ss.STR if isinstance(v, str) else ss.U32, v) for x, v in vals.items()})), world)
            self.assertTrue(rep.problems, vals)
            self.assertNotIn(INTERNAL, rep.problems[0])

    def test_the_description_must_name_what_they_wear(self):
        def other(**vals):
            return lambda d: ss.with_values(d, {k: (ss.STR if isinstance(v, str) else ss.U32, v) for k, v in vals.items()})
        a = self.aged(self.all)
        face, own = (next(k for k in range(a["listcnt"]) if a["lk%d" % k] == str(x)) for x in (ss.K_FACE, 0x10020))
        for vals in ({"ls%d" % face: "4"}, {"ls%d" % face: "05"}, {"ls%d" % own: "2"}, {"lk%d" % own: str(0x10040)}, {"le%d_1" % face: 3},
                     {"lk%d" % own: str(ss.K_FACE)}):
            self.refused(self.all, replace(self.all["raw"], ss.T_AGED, other(**vals)))
        pkg = dbpf.Package("x", raw=self.one["raw"])
        less = [tuple(e[:4]) + (pkg.data(e),) for e in pkg.entries if not (e[0] == ss.T_IDR and e[2] == 2)]
        self.assertIn("exactly the records", self.refused(self.one, w.package_bytes(less)))
        fam = self.one["worn"][0]["family"].encode()
        self.assertIn("doesn't name", self.refused(self.one, replace(self.one["raw"], ss.T_TXMT, lambda d: d.replace(
            fam, fam[:-1] + (b"0" if fam[-1:] != b"0" else b"1")))))

    def test_as_the_games_own_sims_wear_them(self):
        """A premade adult man's glasses (Base, 7FBED07D), made again from the game's item: the same mesh, shape, part and list."""
        from studio import worn
        g = 0x7FBED07D
        pkg = next(p for p in map(dbpf.Package, ss.bins_files(LEGACY)) if any(e[1] == g for e in p.entries))
        d = {(e[0], e[2], e[3]): pkg.data(e).replace(b"0x7fbed07d", b"0xffffffff") for e in pkg.entries if e[1] == g}
        got = worn.item(LEGACY, "amaccessoryeyeglassesnoframe_black", 3, 0)
        at = {t: (t,) + worn._key(n, t) for t, n in worn.piece_names(3, 1).items()}
        res = {(t, i, i2): x for t, _, i, i2, x in worn.make_piece(got, worn.model_for(LEGACY, 3), d[(ss.T_GZPS, 1, 0)], 3, 1, worn.points(d[at[ss.T_GMDC]]))}
        self.assertEqual(res[at[ss.T_GMDC]], d[at[ss.T_GMDC]])
        self.assertEqual(ss.props(res[(ss.T_GZPS, 2, 0)]), ss.props(d[(ss.T_GZPS, 2, 0)]))
        self.assertEqual(sorted(cc.read_rcol(res[at[ss.T_SHPE]], ss.T_SHPE)["block"]["parts"]), sorted(cc.read_rcol(d[at[ss.T_SHPE]], ss.T_SHPE)["block"]["parts"]))
        self.assertEqual((len(res[at[ss.T_GMND]]), len(res[at[ss.T_CRES]])), (len(d[at[ss.T_GMND]]), len(d[at[ss.T_CRES]])))
        self.assertEqual(res[(ss.T_IDR, 2, 0)][12:28], d[(ss.T_IDR, 2, 0)][12:16] + b"\xff" * 4 + d[(ss.T_IDR, 2, 0)][20:28])

    def test_a_piece_that_cannot_be_fitted_is_left_off(self):
        """The Sim still goes in, and "worn" says they've none."""
        planner = FakePlanner("0:0", "f")
        with mock.patch.object(ss, "pick_hair", lambda *a, **k: "00000001:00000002"):
            got = ss.make(planner, LEGACY, spec(), studio_server._photo_names, "Adult", acc=([("glasses", ["afaccessoryeyeglassesnoframe_black"])], None))
        self.assertEqual((got["worn"], len(dbpf.Package("x", raw=got["raw"]).entries)), ([], 14))

    def test_put_back_with_their_glasses_read_again(self):
        """(1001) Undone, then put back with a world that knows nothing of what they wear, as after the tracker starts again: the
        game's items are found from the file alone, at every age. It was refused as not the game's own."""
        from studio import worn
        for stage, sex, base in ((1, "m", 2), (1, "f", 2), (2, "f", 4), (3, "f", 8), (4, "m", 16)):
            look = {m: next(k for k, v in looks.items() if v["at"].get("%d%s" % (stage, sex))) for m, looks in self.table["looks"].items() if m not in ("necklace", "beard") and (m != "nose" or stage > 2)}
            got = self.make(look, stage, sex, base)
            self.assertEqual(len(got["worn"]), 4 if stage > 2 else 3, (stage, "nose pieces are for adults and elders only"))
            world = self.world_of(got)
            self.assertTrue(cc.check_saved_sim(got["raw"], world).problems)
            notes = worn.notes_for(LEGACY, self.table, got["raw"])
            world._game.update(cc._k4(*x["key"]) for x in notes)   # (all the game's: a girl's earrings are a boy's too, point for point)
            world.add_worn(notes)
            self.assertEqual(cc.check_saved_sim(got["raw"], world).problems, [], (stage, sex))
        self.assertEqual(worn.notes_for(LEGACY, self.table, build()["raw"]), [], "one who wears none")

    def test_one_that_cannot_be_fitted_is_left_off_alone(self):
        """(1004) the nose piece can't go on their face, so the glasses and earrings do; one moved too far is left off, not refused."""
        from studio import worn

        def none(name, pts, rest, now):
            if "nose" in name:
                raise worn.Cannot("no")
            return pts
        far = lambda name, pts, rest, now: [(x + (0.2 if "glasses" in name else 0), y, z) for x, y, z in pts]   # noqa: E731
        for fit, unworn, n in ((none, ["nose"], 3), (far, ["glasses"], 3)):
            got = self.make(self.look(), fit=fit)
            self.assertEqual((got["unworn"], len(got["worn"])), (unworn, n))
            self.assertEqual(self.report(got, world=self.world_of(got)).problems, [])

    def test_a_sim_with_none_is_written_as_before(self):
        """(1016) nothing chosen, or none that can go in: byte for byte what a Sim without glasses and jewellery is.
        (1046) and that's what 8.72 wrote, before there were any: the figure is its own code's answer for this same Sim. A change
        meant to alter every saved Sim gives a new one; then say so here."""
        from studio import worn
        plain = self.make({}, plain=True)["raw"]
        self.assertEqual(hashlib.sha256(plain).hexdigest(), "f8f8646118c85d2d19c2e7e0a23acf0a0e717c43f5092eb50eb8272fff685787")
        self.assertEqual(self.make({})["raw"], plain)

        def no(*a):
            raise worn.Cannot("no")
        got = self.make(self.look(), fit=no)
        self.assertEqual((got["raw"] == plain, got["worn"], sorted(got["unworn"])), (True, [], ["earrings", "glasses", "nose"]))
        self.assertEqual(sorted(e[0] for e in dbpf.Package("x", raw=plain).entries), sorted(cc.SAVED_KINDS))

    def test_the_everyday_only_glasses_are_marked(self):
        """(1003) the game files three designer sunglasses with jewellery, everyday only: the table says so, for the window to."""
        from studio import worn
        found = worn._game(LEGACY)
        for key, look in self.table["looks"]["glasses"].items():
            for at, names in look["at"].items():
                got = worn.item(LEGACY, names[0], int(at[0]), 1 if at[1] == "f" else 0, found)
                self.assertEqual((got["jewellery"], got["category"] == 7), (at in look.get("day", ()),) * 2, (key, at))

    def test_which_are_let_in(self):
        from studio import worn
        table = {"looks": {"glasses": {"g": {"at": {"3f": ["a"]}}}, "earrings": {"e": {"at": {"3f": ["l", "r"], "1f": ["l"]}}}, "nose": {}}}
        acc = {"earrings": "e", "glasses": "g"}
        self.assertEqual(worn.chosen(acc, table, 3, 1, ()), ([], ["glasses", "earrings"]))
        self.assertEqual(worn.chosen(acc, table, 3, 1, ("glasses",)), ([("glasses", ["a"])], ["earrings"]))
        self.assertEqual(worn.chosen(acc, table, 1, 1, ("glasses", "earrings")), ([("earrings", ["l"])], ["glasses"]), "none made for a child")
        self.assertEqual(worn.chosen(None, table, 3, 1, ("glasses",)), ([], []))
        self.assertEqual(sorted(studio_server.ACC_IN_GAME + ("necklace", "beard")), sorted(studio_server.photo_accessories()["looks"]), "every menu's, seen in the Legacy copy")
        self.assertIs(studio_server.NECKLACE_IN_GAME, True, "P7: since its own sitting, 31 Dec 2026")


@unittest.skipUnless(HAVE, "needs the Studio and the Legacy copy's install")
class SavedSimFolderTests(unittest.TestCase):
    """Saving into SavedSims: the same temporary name, read back, record and Undo as Downloads."""
    REAL_GAME = "a saved Sim is built from the Legacy copy's own premades; skipped without it"   # (tools/testgroup.py: reads the real game on purpose)

    @classmethod
    def setUpClass(cls):
        cls.raw = build()["raw"]
        cls.world = world_for([cls.raw])

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.user = os.path.join(self.tmp, "The Sims 2")
        self.downloads = os.path.join(self.user, "Downloads")
        os.makedirs(self.downloads)
        self.open = False
        self.made = w.MadeFolder(self.downloads, os.path.join(self.tmp, "data"), lambda: self.open)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.user) for d, _, fs in os.walk(self.user) for f in fs)

    def test_saved_into_savedsims_and_undone(self):
        rec = self.made.save("Sims 2 Tracker Test", self.raw, self.world, "the saved Sim", place="savedsims")
        self.assertEqual(self.files(), [os.path.join("SavedSims", "Sims 2 Tracker Test.package")])
        self.assertEqual((rec["place"], rec["state"]), ("savedsims", "saved"))
        self.assertEqual(self.made.manifest()["made"][0]["place"], "savedsims")
        with self.assertRaises(w.Refused):
            self.made.undo("Sims 2 Tracker Test.package")        # (not in Downloads)
        self.made.undo("Sims 2 Tracker Test.package", "savedsims")
        self.assertEqual(self.files(), [])
        kept = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(self.tmp, "data", "made", "undone")) for f in fs]
        self.assertEqual(len(kept), 1)

    def test_never_while_the_game_is_open(self):
        self.open = True
        with self.assertRaises(w.Refused) as e:
            self.made.save("Sims 2 Tracker Test", self.raw, self.world, place="savedsims")
        self.assertIn("SavedSims", str(e.exception))
        self.assertEqual(self.files(), [])

    def test_never_over_a_file(self):
        os.makedirs(os.path.join(self.user, "SavedSims"))
        with open(os.path.join(self.user, "SavedSims", "Sims 2 Tracker Test.package"), "wb") as f:
            f.write(b"theirs")
        with self.assertRaises(w.Refused):
            self.made.save("Sims 2 Tracker Test", self.raw, self.world, place="savedsims")
        with open(os.path.join(self.user, "SavedSims", "Sims 2 Tracker Test.package"), "rb") as f:
            self.assertEqual(f.read(), b"theirs")

    def test_each_place_takes_only_its_own(self):
        with self.assertRaises(w.Refused):
            self.made.save("Sims 2 Tracker Test", self.raw, self.world)       # a saved Sim into Downloads
        recolour = [(cc.T["TXTR"], cc.GROUP) + cc.name_key("##0x1c050000!s2t_x_txtr", cc.T["TXTR"])[1:] + (b"x",)]
        with self.assertRaises(w.Refused):
            self.made.save("Something", w.package_bytes(recolour), self.world, place="savedsims")
        with self.assertRaises(w.Refused):
            self.made.save("Something", self.raw, self.world, place="elsewhere")
        self.assertEqual(self.files(), [])


if __name__ == "__main__":
    unittest.main()
