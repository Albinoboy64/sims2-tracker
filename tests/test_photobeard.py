"""A photo Sim's facial hair in the photo's own outline (P2): what a saved one may hold, its picture, where it's worn, and into the game."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import helpers  # noqa: F401, E402 - (keeps the tests away from the PC's real game)

try:
    from studio import cc_check as cc, dbpf_write as w, makeup as mu
    from studio import studio_server as ss
except ImportError:
    ss = None
import test_makeup as tm  # noqa: E402

FULL = {"rgb": "#4a3020", "m": 1, "c": 1, "l": 1, "h": 1, "j": 1, "k": 1, "u": 1}


def spec(**over):
    return {"name": "Dev", "sex": "m", "age": "Adult", "fit": {}, "tone": 2, "eye": "brown", "brow": "combed", "hair": "brown", "beard": "uuface-beard", "fhair": dict(FULL), **over}


class Planner:
    pass


def mean(px, x0, y0, x1, y1):
    """The mean strength of a picture's area, in parts of its sides."""
    n, _, raw = px
    got = [raw[4 * (y * n + x) + 3] for y in range(int(y0 * n), int(y1 * n)) for x in range(int(x0 * n), int(x1 * n))]
    return sum(got) / len(got) / 255


@unittest.skipIf(ss is None, "Studio isn't part of this copy")
class WhatItMayHold(unittest.TestCase):
    def test_checked(self):
        self.assertEqual(ss._photo_fhair({"rgb": "#4a3020", "m": 0.777, "h": 0.01}), {"rgb": "#4a3020", "m": 0.78}, "too little to see isn't kept")
        self.assertIsNone(ss._photo_fhair({"rgb": "#4a3020"}))
        for bad in ({"m": 1}, {"rgb": "brown", "m": 1}, {"rgb": "#4A3020", "m": 1}, {"rgb": "#4a3020", "m": 2}, {"rgb": "#4a3020", "m": "1"}, {"rgb": "#4a3020", "m": float("nan")},
                    {"rgb": "#4a3020", "m": True}, {"rgb": "#4a3020", "x": 1}, [1], "m"):
            with self.assertRaises(ss.Bad, msg=bad):
                ss._photo_fhair(bad)

    def test_the_page_reads_the_same_parts(self):
        import pagefiles
        web = os.path.join(ROOT, "studio", "web")
        js = pagefiles.page_text(web, "scene.js")
        for part in ss.FHAIR_PARTS[:-1]:
            self.assertRegex(js, r"FH_WORDS = \{[^}]*\b%s: " % part)
        self.assertIn('"marks", "fhair", "lens", "solid", "shape", "wears"]', js, "a change to it asks to be saved")
        with open(os.path.join(web, "beard_looks.json"), encoding="utf-8") as f:
            table = json.load(f)
        self.assertEqual(set(table["rules"]), {"any", "m1", "m2", "h1", "h2", "j1", "j2"})
        self.assertEqual({len(v) for v in table["rules"].values()}, {51}, "a weight for each number read, and one more")


@unittest.skipIf(ss is None, "Studio isn't part of this copy")
class ItsPicture(unittest.TestCase):
    AREAS = {"m": (.40, .615, .60, .635), "h": (.42, .84, .58, .88), "j": (.24, .79, .29, .81), "k": (.27, .72, .29, .74)}

    def test_each_part_where_it_lies_and_no_further(self):
        for part, at in self.AREAS.items():
            px = ss.fhair_picture({"rgb": "#4a3020", part: 1}, 256)
            self.assertEqual((px[0], px[1], len(px[2])), (256, 256, 4 * 256 * 256))
            self.assertGreater(mean(px, *at), 0.7, part)
            for other, there in self.AREAS.items():
                if other != part:
                    self.assertLess(mean(px, *there), 0.1, (part, other))
        px = ss.fhair_picture(FULL, 256)
        self.assertGreater(mean(px, .71, .79, .76, .81), 0.7, "both sides of the face")
        for bare in ((0, 0, 1, .31), (0, .93, 1, 1), (0, 0, .07, 1), (.93, 0, 1, 1), (.42, .68, .58, .74), (.3, .3, .7, .58)):   # (round it, the lips, the nose and eyes)
            self.assertLess(mean(px, *bare), 0.01, bare)

    def test_thicker_shows_more_and_the_same_is_the_same(self):
        got = [mean(ss.fhair_picture({"rgb": "#4a3020", "h": d}, 256), *self.AREAS["h"]) for d in (.25, .45, .7, 1)]
        self.assertEqual(got, sorted(got))
        self.assertTrue(got[0] < 0.2 < got[-1] * 0.25, got)
        self.assertEqual(ss.fhair_picture(FULL, 128), ss.fhair_picture(dict(FULL), 128))

    def test_cheeks_leave_a_bare_jaw_bare(self):
        """(2338) the cheeks' shape reaches over the jaw line."""
        with_jaw, without = (ss.fhair_picture({"rgb": "#4a3020", "k": 1, "u": 1, **more}, 256) for more in ({"j": 1}, {}))
        self.assertGreater(mean(with_jaw, *self.AREAS["j"]), 0.7)
        self.assertLess(mean(without, *self.AREAS["j"]), 0.1)
        self.assertGreater(mean(without, *self.AREAS["k"]), 0.5, "the cheeks themselves stay")

    def test_its_colour(self):
        n, _, raw = ss.fhair_picture({"rgb": "#a04020", "h": 1}, 256)
        got = [[raw[4 * (y * n + x) + k] for k in range(3)] for y in range(217, 225) for x in range(110, 146)]
        r, g, b = (sum(c[k] for c in got) / len(got) for k in range(3))
        self.assertTrue(r > 2 * g > 2.5 * b and 90 < r < 170, (r, g, b))


@unittest.skipIf(ss is None, "Studio isn't part of this copy")
class WhereItsWorn(unittest.TestCase):
    def test_in_the_games_place_for_it_on_men_and_elders(self):
        planner, plain = Planner(), spec(fhair=None)
        for age in (0, 1, 2, 5):
            self.assertEqual(ss._photo_names(spec(), age, planner), ss._photo_names(plain, age, planner), "no beards on children or teens")
        for age, hair in ((3, "brown"), (4, "grey")):
            was, now = ss._photo_names(plain, age, planner), ss._photo_names(spec(), age, planner)
            at = was.index("uuface-beard-" + hair)
            self.assertRegex(now[at], "^s2t-fhair-[0-9a-f]{8}$")
            self.assertEqual(now[:at] + now[at + 1:], was[:at] + was[at + 1:], "the rest in the same order")
            w_, h_, _, px = planner.made_layers[now[at]](512)
            self.assertEqual((w_, h_, len(px)), (512, 512, 4 * 512 * 512))
        self.assertNotIn("s2t-fhair", " ".join(ss._photo_names(spec(sex="f"), 3, planner)))
        self.assertEqual(ss._photo_names(spec(), 3), ss._photo_names(plain, 3), "without the game's files, the game's nearest")

    def test_grey_on_an_elder_who_wasnt_one_in_the_photo(self):
        c = ss._fhair_worn(spec(), 4)["rgb"]
        r, g, b = (int(c[k:k + 2], 16) for k in (1, 3, 5))
        self.assertTrue(max(r, g, b) - min(r, g, b) < 30 and min(r, g, b) > 80, c)
        self.assertEqual(ss._fhair_worn(spec(age="Elder"), 4)["rgb"], FULL["rgb"])
        self.assertEqual(ss._fhair_worn(spec(), 3), FULL)


    def test_a_colour_for_each_of_the_games_hair_colours(self):
        got = ss._fhair_set(spec())
        self.assertEqual(set(got), {"black", "brown", "blond", "red", "grey"})
        self.assertEqual((got["brown"], got["grey"]), (FULL, ss._fhair_worn(spec(), 4)), "their own as in the photo, grey as they'd wear it")
        self.assertEqual({k: v for k, v in got["red"].items() if k != "rgb"}, {k: v for k, v in FULL.items() if k != "rgb"}, "the same outline in each")
        self.assertEqual(ss._fhair_set(spec(fhair=None)), {})


@unittest.skipIf(ss is None, "Studio isn't part of this copy")
class IntoTheGame(unittest.TestCase):
    TONES = {"black": 1, "brown": 2, "blond": 3, "red": 4, "grey": 5}

    def game(self, size=64, without=()):
        g = tm.FakeGame(size)
        for tone, n in self.TONES.items():
            if tone in without:
                continue
            key, inst = "2c17b74a:6c1e5a7%d" % n, 0xFF5A1E70 + n
            g.over[key] = tm.overlay("uuface_goatee_" + tone, 0, 2, 70, age=208 if tone == "grey" else 204, gender=2, hairtone="%08x-0000-0000-0000-000000000000" % n, mki=1)
            g.refs[key] = [(cc.T["TXMT"], tm.MAT_GROUP, inst, 0)] * 2
            m = w.material("s2t_uuface_goatee_" + tone, "SimSkin", [("stdMatBaseTextureName", "uuface-goatee-" + tone)], ["uuface-goatee-" + tone])
            g.mats[inst] = cc.read_rcol(m[4], cc.T["TXMT"])["block"]
            g.cat[key] = (g.cat[tm.SHADOW][0], g.cat[tm.SHADOW][1][:2] + [(cc.T["XTOL"], tm.SKIN_GROUP, 0x6C1E5A70 + n, 0), (0, 0, 0, 0)])
        return g

    def test_made_once_from_the_games_goatee_and_checked(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        dl = os.path.join(tmp.name, "Downloads")
        os.makedirs(dl)
        made, g = w.MadeFolder(dl, os.path.join(tmp.name, "data"), lambda: False), self.game()
        with mock.patch.object(ss, "_makeup_source", lambda *a: g), mock.patch.object(ss, "_saved_sim_world", lambda *a: tm.world()):
            fam, file = ss._fhair_into_game(None, None, made, spec(), 3)
            self.assertEqual(file, "Sims 2 Tracker Facial hair Dev.package")
            with open(os.path.join(made.folder, file), "rb") as f:
                raw = f.read()
            self.assertIn(fam.encode(), raw)
            # (2353: in every hair colour under one family ID, as the game's own; with no grey one the game took the beard off a new elder)
            self.assertEqual(raw.count(fam.encode()), 5)
            for n in self.TONES.values():
                self.assertEqual(raw.count(b"%08x-0000-0000-0000-000000000000" % n), 1, n)
            self.assertEqual(ss._fhair_into_game(None, None, made, spec(), 4), (fam, None), "the same file for them as an elder")
            rec = made.manifest()["made"][-1]
            self.assertEqual((rec["kind"], rec["uses"], rec["what"]), ("makeup", ["FHAIR_IN_GAME"], "the facial hair “Facial hair Dev”"))
            self.assertEqual(ss._fhair_into_game(None, None, made, spec(), 3), (fam, None), "the very same one is used again")
            self.assertEqual(ss._fhair_into_game(None, None, made, spec(fhair=None), 3), (None, None))
            self.assertEqual(ss._fhair_into_game(None, None, made, spec(), 2), (None, None))
            with self.assertRaisesRegex(mu.MakeupError, "goatee couldn't be read"):
                g.over.pop("2c17b74a:6c1e5a75")
                ss._fhair_into_game(None, None, made, spec(name="Deb"), 3)
        made.undo(file, "downloads")
        self.assertEqual(os.listdir(made.folder), [])

    def test_made_again_after_a_change_of_colour(self):
        """(2354) most of the five pictures are the same as before, so their names clashed with the ones already in Downloads."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        dl = os.path.join(tmp.name, "Downloads")
        os.makedirs(dl)
        made, g, known = w.MadeFolder(dl, os.path.join(tmp.name, "data"), lambda: False), self.game(), tm.world()
        with mock.patch.object(ss, "_makeup_source", lambda *a: g), mock.patch.object(ss, "_saved_sim_world", lambda *a: known):
            got = [ss._fhair_into_game(None, None, made, x, 3) for x in
                   (spec(), spec(hair="blond"), spec(hair="black"), spec(fhair=dict(FULL, rgb="#5a3828")), spec(fhair=dict(FULL, j=.5)), spec())]
        self.assertEqual([f for _, f in got], ["Sims 2 Tracker Facial hair Dev%s.package" % x for x in ("", " 2", " 3", " 4", " 5")] + [None])
        self.assertEqual((len({fam for fam, _ in got}), got[0][0]), (5, got[-1][0]))

    def put(self, on, found=True, refuse=False, cannot=None, **over):
        """What photo_sim_into_game hands the writer: (its answer, the face layers, whose families, what was taken out again)."""
        from studio import savedsim
        seen = {"undone": []}

        class Install:
            idx = {"outfits": {}}

            def ready(self, folder):
                seen["ready"] = folder

        class P:
            install = Install()

            def game_faces(self):
                return {}

            def _hair_db(self):
                return {"by_key": {}}

            def overlay_layer(self, fam, age, sex, **tones):
                return ("##0x1c050000!facialhair", "facial", 70) if fam == "own-family" and found and "ready" in seen else None

        class Made:
            downloads, saved_sims, home, folder = "DL", "SS", os.path.join("nowhere", "made"), "DL"

            def manifest(self):
                return {"made": []}

            def save(self, stem, raw, world, what, **kw):
                if refuse:
                    raise w.Refused("No.")
                return {"file": stem + ".package"}

            def undo(self, file, place):
                seen["undone"].append(file)

        class H:
            def _get_planner(self):
                return P()

            def _planner_ready(self, planner):
                return True

        class SC:
            def photo_sims(self):
                return {"sims": [spec(id="a9f494337c6e8bcc", **over)]}

        def make(planner, install, sp, names, age, **kw):
            seen["names"], seen["extra"] = names(sp, 3), kw.get("extra_families")
            return {"file": "Sims 2 Tracker Dev", "raw": b"x", "age": "Adult", "held": 0, "kept_clothes": False, "bottom": None, "wear": ""}
        with mock.patch.object(ss, "FHAIR_IN_GAME", on), mock.patch.object(ss, "_ingame_place", lambda *a: ("game", "install", Made())), \
                mock.patch.object(ss, "_game_running", lambda: False), mock.patch.object(ss, "_fhair_into_game", **({"side_effect": cannot} if cannot else {"return_value": ("own-family", "own.package")})), \
                mock.patch.object(ss, "_saved_sim_world", lambda *a: mock.Mock()), mock.patch.object(savedsim, "make", make):
            return ss.photo_sim_into_game(H(), SC(), {"id": "a9f494337c6e8bcc", "hood": "x"}), seen

    def test_worn_in_place_of_the_games_nearest(self):
        got, seen = self.put(False)
        self.assertNotIn("error", got)
        self.assertIn("uuface-beard-brown", seen["names"], "the game's nearest until its sitting")
        was = seen["names"]
        got, seen = self.put(True)
        self.assertNotIn("error", got)
        self.assertEqual(seen["names"], ["##0x1c050000!facialhair" if x == "uuface-beard-brown" else x for x in was])
        self.assertEqual(seen["extra"], {"##0x1c050000!facialhair": "own-family"})
        self.assertEqual((got["details"], seen["undone"]), (["own.package"], []))

    def test_taken_out_again_when_they_dont_go_in(self):
        for how in ({"found": False}, {"refuse": True}):
            got, seen = self.put(True, **how)
            self.assertIn("error", got)
            self.assertEqual(seen["undone"], ["own.package"], how)

    def test_the_games_nearest_when_theirs_cannot_be_made(self):
        """they still go in, and the player is told; a file that can't be written stops it, as before."""
        got, seen = self.put(True, cannot=mu.MakeupError("the game's goatee couldn't be read"))
        self.assertNotIn("error", got)
        self.assertIn("uuface-beard-brown", seen["names"])
        self.assertIn("fhair", got["off"])
        got, seen = self.put(True, cannot=w.Refused("No."))
        self.assertIn("error", got)
        self.assertNotIn("fhair", self.put(True)[0].get("off", []))

    def test_told_with_hair_in_a_colour_of_its_own(self):
        """the game takes off facial hair made for another hair colour, so they have the game's nearest, and are told"""
        from studio import savedsim
        tone = "11111111-2222-3333-4444-555555555555"
        with mock.patch.object(savedsim, "pick_own_hair", lambda *a: True), mock.patch.object(ss, "_custom_looks", lambda planner, s, stage: (s, {})), \
                mock.patch.object(ss, "_custom_left", lambda *a: []):
            got, seen = self.put(True, hairg=tone)
        self.assertNotIn("error", got)
        self.assertIn("uuface-beard-brown", seen["names"])
        self.assertIn("fhair", got["off"])

    def test_on_since_its_sitting(self):
        rec = {"place": "downloads", "kind": "makeup", "what": "the facial hair “Facial hair Dev”", "uses": ["FHAIR_IN_GAME"]}
        self.assertIs(ss.FHAIR_IN_GAME, True, "31 Dec 2026")
        self.assertTrue(ss._made_switched_on(rec))
        with mock.patch.object(ss, "FHAIR_IN_GAME", False):
            self.assertFalse(ss._made_switched_on(rec), "Put it back waits with it")


if __name__ == "__main__":
    unittest.main()
