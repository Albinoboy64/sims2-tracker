"""Make for the game (E13 to E16, 1281): furniture by the game's own names, an outfit's garments each in their own colour, a made
item's recipe kept for all kinds, and the game's Downloads folder made on the player's yes."""
import os
import struct
import time
import unittest
from unittest import mock

import helpers
from test_lottotals import objd

import gamechanges
from studio import dbpf_write, garments, paint, recolour, share, sharing
from studio import studio_server as studio

RED, BLUE, WHITE = (170, 40, 40), (40, 60, 170), (235, 235, 235)


def outfit(n=64):
    """A picture with a white top, blue shorts and white shoes, down its height, and what's see-through between; and its height map."""
    px = bytearray()
    for y in range(n):
        c = WHITE if y < 24 else BLUE if y < 40 else None if y < 54 else WHITE
        px += (bytes(c) + b"\xff" if c else bytes(4)) * n
    side = paint.MAP
    return n, n, bytes(px), [(y + 0.5) / side for y in range(side) for _ in range(side)]


class Garments(unittest.TestCase):
    def test_a_top_its_shorts_and_its_shoes(self):
        w, h, px, hs = outfit()
        areas = garments.areas_of(w, h, px, hs, recolour.lab)
        self.assertEqual([garments.where(a) for a in areas], ["Top half", "Bottom half", "Feet"])   # (the shoes are as white as the top, but apart)
        self.assertEqual([garments.where({"worn": w}) for w in ((0.09, 0.31), (0.35, 0.40), (0.40, 0.58), (0.26, 0.45), (0.20, 0.75), (0.97, 0.99))],
                         ["Top half", "Bottom half", "Bottom half", "Top and bottom", "All over", "Feet"])   # (measured: 1407's short shorts, 1285's others)
        self.assertEqual(garments.areas_of(w, h, (bytes(RED) + b"\xff") * (w * h), hs, recolour.lab), [])   # (all one)

    def test_a_colour_worn_in_two_places_is_named_by_most_of_it(self):
        """(1285) Shorts whose blue is in the shirt's stripes too are the bottom half, though they start as high as the shirt."""
        n = 128
        px = b"".join((bytes(BLUE if 50 <= y < 80 or y < 50 and y % 10 == 5 else WHITE) + b"\xff" if y < 80 else bytes(4)) * n for y in range(n))
        side = paint.MAP
        areas = garments.areas_of(n, n, px, [(y + 0.5) / side for y in range(side) for _ in range(side)], recolour.lab)
        self.assertEqual([(garments.where(a), a["from"] < 0.25) for a in areas], [("Top half", True), ("Bottom half", True)])

    def test_a_dark_top_and_dark_jeans_are_two_garments(self):
        """(1575) "Adam top jeans, green": one colour by the numbers, and called the bottom half. A dress a little darker lower down stays one."""
        n, side = 128, paint.MAP
        hs = [(y + 0.5) / side for y in range(side) for _ in range(side)]

        def of(top, bottom):
            px = b"".join((bytes(top if y < 46 else bottom) + b"\xff") * n for y in range(n))
            areas = garments.areas_of(n, n, px, hs, recolour.lab)
            return areas, [garments.where(a) for a in areas]
        areas, names = of((38, 62, 52), (56, 58, 68))
        self.assertEqual(names, ["Bottom half", "Top half"])
        self.assertAlmostEqual(areas[0]["from"], 46 / n, delta=0.03)
        self.assertEqual(of((60, 40, 45), (70, 48, 53))[0], [])
        self.assertEqual(garments.where({"worn": (0.34, 0.7), "above": 0.17}), "Top and bottom")

    def test_black_trousers_and_their_brown_boots_are_two(self):
        """(2339) near enough in colour to be taken for one garment. Trousers that only darken as they go down stay one, and so does a dress."""
        n, side = 128, paint.MAP
        hs = [(y + 0.5) / side for y in range(side) for _ in range(side)]

        def of(colour, piece=16):
            px = b"".join((bytes(colour(y)) + b"\xff" if y > 40 else bytes(4)) * n for y in range(n))
            return garments.areas_of(n, n, px, hs, recolour.lab, piece)

        def boots(y):
            return (28, 28, 30) if y < 100 else (44, 34, 26)
        parts = of(boots)
        self.assertEqual(len(parts), 2)
        self.assertAlmostEqual(min(a["to"] for a in parts), 100 / n, delta=0.04)
        self.assertEqual(of(boots, 8), [], "a whole outfit is left to its own rules")
        self.assertEqual(of(lambda y: [round(60 - 0.3 * (y - 40)) + k for k in (0, 0, 2)]), [])

    def test_tights_and_shadows_on_the_skin_arent_cloth(self):
        """(2335) wide see-through parts with little colour stay as the game has them; a soft edge, coloured gauze or a garment all of it doesn't."""
        n = 128

        def picture(at):
            return b"".join(bytes(at(x, y)) for y in range(n) for x in range(n))

        def dress(x, y, sheer=(40, 38, 44, 90)):
            return (170, 40, 40, 255) if y < 60 else (170, 40, 40, 100) if y < 62 else sheer if 80 <= y < 120 else (0, 0, 0, 0)
        px = picture(dress)
        skin = garments.on_skin(n, n, px, recolour.lab)
        self.assertEqual(sorted({k // n for k, v in enumerate(skin) if v}), list(range(80, 120)))
        self.assertIsNone(garments.on_skin(n, n, picture(lambda x, y: dress(x, y, (200, 20, 30, 90))), recolour.lab), "red net is cloth")
        self.assertIsNone(garments.on_skin(n, n, picture(lambda x, y: (40, 38, 44, 90)), recolour.lab), "all see-through: the garment itself")
        self.assertIsNone(garments.on_skin(n, n, picture(lambda x, y: (*RED, 255)), recolour.lab))
        blue = picture(lambda x, y: (20, 30, 200, dress(x, y)[3]))
        kept = recolour._skin_kept(n, n, px, blue, "outfit")
        self.assertEqual((kept[4 * n * 90:4 * n * 90 + 4], kept[4 * n * 30:4 * n * 30 + 4], kept[4 * n * 61:4 * n * 61 + 4]), (bytes((40, 38, 44, 90)), bytes((20, 30, 200, 255)), bytes((20, 30, 200, 100))))
        self.assertIs(recolour._skin_kept(n, n, px, blue, "hair"), blue)

    def test_an_outfits_waist(self):
        """(P1) Where its top meets its bottom, past a belt and pockets; a belt's height when it's all one colour."""
        n, side = 64, paint.MAP
        hs = [(y + 0.5) / side for y in range(side) for _ in range(side)]
        def of(colour):
            return garments.waist_of(n, n, b"".join((bytes(colour(y / n)) + b"\xff") * n for y in range(n)), hs, recolour.lab)
        self.assertEqual(of(lambda v: WHITE), garments.BELT)
        self.assertAlmostEqual(of(lambda v: RED if v < 0.4 else BLUE), 0.4, delta=0.02)
        self.assertAlmostEqual(of(lambda v: (150, 156, 162) if v < 0.3 else (20, 22, 26) if v < 0.32 or 0.42 < v < 0.44 else (90, 94, 100)), 0.3, delta=0.02)

    def test_a_top_or_a_bottom_on_its_own(self):
        """(1582) A swimming top's hem was called its feet, and a T-shirt's front a bottom half."""
        for piece, worn, want in ((4, (0.95, 0.97), "Lower part"), (4, (0.17, 0.39), "Upper part"), (4, (0.60, 0.84), "Lower part"), (4, (0.29, 0.69), "All over"),
                                  (16, (0.92, 0.98), "Feet"), (16, (0.12, 0.36), "Upper part"), (16, (0.30, 0.78), "All over"), (16, (0.80, 0.87), "Lower part")):
            self.assertEqual(garments.where({"worn": worn}, piece), want, (piece, worn))

    def test_each_its_own_colour(self):
        w, h, px, hs = outfit()
        areas = [{**{k: a[k] for k in ("lab", "from", "to")}, "colour": c} for a, c in zip(garments.areas_of(w, h, px, hs, recolour.lab), [RED, None, (20, 120, 60)])]
        recipe = paint.recipe_from({"textures": [{"colour": RED, "areas": areas}]}, 1)
        out = recolour.painted(w, h, px, recipe[0], (hs, hs, hs))
        at = lambda y: tuple(out[4 * (y * w + 5):4 * (y * w + 5) + 4])   # noqa: E731
        self.assertEqual(at(30), BLUE + (255,))   # (left as the game has it)
        self.assertEqual(at(47), (0, 0, 0, 0))
        for y, want in ((10, RED), (60, (20, 120, 60))):
            self.assertLess(max(abs(a - b) for a, b in zip(at(y), want)), 4, at(y))
        half = b"".join(px[4 * (y * w + x):4 * (y * w + x) + 4] for y in range(0, h, 2) for x in range(0, w, 2))
        small = recolour.painted(w // 2, h // 2, half, recipe[0], (hs, hs, hs))   # (the preview's small one, divided the same)
        self.assertEqual(small, b"".join(out[4 * (y * w + x):4 * (y * w + x) + 4] for y in range(0, h, 2) for x in range(0, w, 2)))

    def test_the_recipe(self):
        a = {"lab": [50, 0, 0], "from": 0.0, "to": 0.4, "colour": None}
        with self.assertRaises(paint.PaintError):   # (every part left as it is: nothing to make)
            paint.recipe_from({"textures": [{"colour": RED, "areas": [a, a]}]}, 1)
        for bad in ([a], "x", [a, {**a, "lab": [1, 2]}], [a, {**a, "colour": [1, 2, 300]}], [a, {**a, "more": 1}], [a] * 9):
            self.assertIsNone(garments.checked(bad), bad)
        plain = paint.recipe_from({"textures": [{"colour": RED}]}, 1)
        parts = paint.recipe_from({"textures": [{"colour": RED, "areas": [a, {**a, "colour": BLUE}]}]}, 1)
        other = paint.recipe_from({"textures": [{"colour": RED, "areas": [a, {**a, "colour": RED}]}]}, 1)
        self.assertEqual(len({paint.recipe_key(x) for x in (plain, parts, other)}), 3)


class Recipes(unittest.TestCase):
    MADE = {"kind": "furniture", "key": "sofatest_cres", "recipe": {"textures": [{"colour": "#208040"}, "keep"]}, "name": "Green"}

    def test_furniture_keeps_what_it_started_from(self):   # (1281)
        starts = {"fabric": "sofatest_fabric_blue", "frame": "sofa-test~1_frame"}
        self.assertEqual(sharing.check_recipe({**self.MADE, "starts": starts})["starts"], starts)
        self.assertEqual(sharing.check_recipe({**self.MADE, "starts": [1, 2]})["starts"], [1, 2])   # (as older ones have them)
        for bad in ({"fabric": 3}, {"fabric": "../x"}, {str(i): "a" for i in range(65)}, "x", [-1]):
            with self.assertRaises(share.ShareError):
                sharing.check_recipe({**self.MADE, "starts": bad})

    def test_garments_are_kept(self):
        a = {"lab": [50, 0, 0], "from": 0.0, "to": 0.4, "colour": "#112233"}
        r = {"kind": "clothes", "key": "2c17b74a:00000001", "recipe": {"textures": [{"colour": "#208040", "areas": [a, {**a, "colour": None}]}]}, "name": "Two"}
        got = studio.again_from(sharing.check_recipe(r), "Clothes")
        self.assertEqual(got["state"]["recipes"][0]["areas"][0]["colour"], "#112233")
        r["recipe"]["textures"][0]["areas"][0]["colour"] = "red"
        with self.assertRaises(share.ShareError):
            sharing.check_recipe(r)

    def test_opened_again_from_its_recipe(self):
        got = studio.again_from(sharing.check_recipe({"kind": "makeup", "key": "2c17b74a:00000001", "recipe": "#8030c0", "name": "Violet"}), "Make-up")
        self.assertEqual((got["state"]["even"], got["state"]["recipes"][0]["colour"], got["name"]), (True, "#8030c0", "Violet"))
        steps = {"kind": "hairstyles", "key": "2c17b74a:00000001", "recipe": {"steps": []}}
        self.assertIsNone(studio.again_from(steps, ""))   # (needs its photo Sim)


class FurnitureNames(helpers.TempCase):
    def test_names_from_the_catalogue(self):
        folder = os.path.join(self.tmp, "Base", "TSData", "Res", "Objects")
        os.makedirs(folder)
        words = lambda *t: bytes(64) + struct.pack("<HH", 0xFFFD, len(t)) + b"".join(b"\1" + s.encode() + b"\0\0" for s in t)   # noqa: E731
        O, C = 0x4F424A44, 0x43545353
        parts = [(O, 0x7F000001, 1, 0, objd(0x111, 1450, 0, 1)), (C, 0x7F000001, 1, 0, words("Club Sofa")),
                 (O, 0x7F000002, 1, 0, objd(0x222, 95, 8)), (C, 0x7F000002, 1, 0, words("Gone Legit")),
                 (O, 0x7F000003, 1, 0, objd(0x333, 95, 8)), (C, 0x7F000003, 1, 0, words("Gone Legit")),
                 (O, 0x7F000004, 1, 0, objd(0x444, 0, 0)), (C, 0x7F000004, 1, 0, words("Test Object")),
                 (O, 0x7F000005, 1, 0, objd(0x555, 300, 0, 1))]
        with open(os.path.join(folder, "objects.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(parts))
        studio._OBJD_TILES.clear()
        self.addCleanup(studio._OBJD_TILES.clear)
        got = studio.furniture_words(self.tmp, {"sofaclub_cres": [0x111, 0x444], "windowlegit_cres": [0x222], "windowlegitdiagonal_cres": [0x333], "yacasmat_cres": [0x444],
                                                "sleighholiday_cres": [0x999], "bedodd_cres": [0x555]})
        self.assertEqual(got["sofaclub_cres"], {"name": "Club Sofa", "cost": 1450, "group": "Comfort"})
        self.assertEqual((got["windowlegit_cres"]["name"], got["windowlegitdiagonal_cres"]["name"], got["windowlegit_cres"]["group"]), ("Gone Legit", "Gone Legit, diagonal", "Windows"))
        self.assertEqual((got["yacasmat_cres"], got["sleighholiday_cres"]), (None, None))   # (a test piece, and one whose pack isn't installed)
        self.assertEqual((got["bedodd_cres"]["name"], got["bedodd_cres"]["cost"]), (None, 300))   # (listed by its own words)
        self.assertEqual(studio.furniture_words(os.path.join(self.tmp, "nowhere"), {"a": [1]}), {})


class ChangedFrom(helpers.TempCase):
    def test_what_it_was_changed_from_is_kept_by_the_tracker(self):
        """(1406, 1453, 1493) Undo of a thing made with Change it again names what it was changed from, once that's out too."""
        made = dbpf_write.MadeFolder(os.path.join(self.tmp, "Downloads"), os.path.join(self.tmp, "data", "studio", "games", "g"), lambda: False)
        os.makedirs(made.folder)
        sc = mock.Mock(root=os.path.join(self.tmp, "data", "studio"))
        rows = []
        for name in ("Old.package", "New.package"):
            path = os.path.join(made.folder, name)
            with open(path, "wb") as f:
                f.write(name.encode() * 20)
            rows.append({"file": name, "sha256": dbpf_write.sha256(path), "size": os.path.getsize(path), "made": 1, "state": "saved", "kind": "furniture", "what": "the " + name[:3]})
        made._write_manifest({"made": rows}, "test")
        draft = {"kind": "furniture", "only": "", "item": {"key": "sofa_cres", "label": "Sofa", "who": "", "what": "furniture"}, "name": "", "title": "", "state": {}}
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (self.tmp, self.tmp, made)), mock.patch.object(studio.MakerDrafts, "check", lambda d: d):
            keep = lambda **k: studio.made_again_keep(None, sc, {"hood": "x", "file": "New.package", "draft": draft, **k})   # noqa: E731
            undo = lambda f: studio.recolour_out_of_game(None, sc, {"hood": "x", "file": f})   # noqa: E731
            self.assertRaises(studio.Bad, keep, **{"from": 3})
            self.assertEqual(keep(**{"from": "Old.package"}), {"ok": True})
            self.assertEqual(undo("Old.package"), {"ok": True, "put_back": True})   # (the order that offered only one back)
            self.assertEqual(undo("New.package"), {"ok": True, "put_back": True, "from": {"file": "Old.package", "sha": rows[0]["sha256"], "what": "the Old"}})
            made.note_put_back("Old.package", "Old.package", sha=rows[0]["sha256"])   # (back in the game: nothing to say of it)
            self.assertIsNone(studio.made_from(sc, made, rows[1]))
            self.assertIsNone(studio.made_from(sc, made, {"sha256": "../x"}))


class DownloadsFolder(helpers.TempCase):
    def test_made_on_a_yes(self):   # (E15)
        game = os.path.join(self.tmp, "The Sims 2")
        os.makedirs(os.path.join(game, "Neighborhoods"))
        place = os.path.join(game, "Downloads")
        kept, made = {}, mock.Mock(downloads=place, folder=os.path.join(place, dbpf_write.FOLDER))
        h = mock.Mock(store=mock.Mock(set_setting=kept.__setitem__, setting=kept.get))
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, self.tmp, made)), \
                mock.patch.object(studio, "_game_running", lambda: is_open[0]):
            is_open = [True]   # (1323: not while the game's running)
            self.assertIn("The Sims 2 is open", studio.make_downloads(h, None, {"hood": "x"})["error"])
            self.assertFalse(os.path.exists(place) or kept)
            is_open = [False]
            self.assertEqual(studio.made_ready(None, None, {"hood": ["x"]}), {"downloads": False})
            self.assertEqual(studio.make_downloads(h, None, {"hood": "x"}), {"ok": True})
            self.assertTrue(os.path.isdir(place))
            self.assertEqual([x["what"] for x in gamechanges._downloads_folder(h.store, game)], ["Downloads folder made"])   # (1365)
            self.assertEqual(studio.make_downloads(h, None, {"hood": "x"}), {"ok": True})
            self.assertEqual(studio.made_ready(None, None, {"hood": ["x"]}), {"downloads": True})
            # Undo (1365): only while it's empty, and the game closed
            line = lambda **k: [(x["what"], bool(x["undo"]), bool(x["undone"])) for x in gamechanges._downloads_folder(h.store, game, **k)]   # noqa: E731
            made.folder = os.path.join(place, dbpf_write.FOLDER)
            os.mkdir(made.folder)
            self.assertEqual(line(), [("Downloads folder made", True, False)])
            is_open = [True]
            self.assertIn("The Sims 2 is open", studio.unmake_downloads(h, None, {"hood": "x"})["error"])
            is_open = [False]
            for where in (place, made.folder):
                open(os.path.join(where, "sofa.package"), "wb").close()
                self.assertIn("there are things in the Downloads folder", studio.unmake_downloads(h, None, {"hood": "x"})["error"])
                self.assertTrue(os.path.isfile(os.path.join(where, "sofa.package")))
                os.remove(os.path.join(where, "sofa.package"))
            self.assertEqual(studio.unmake_downloads(h, None, {"hood": "x"}), {"ok": True})
            self.assertFalse(os.path.exists(place))
            self.assertTrue(os.path.isdir(os.path.join(game, "Neighborhoods")))
            self.assertEqual(line(), [("Downloads folder made", False, True)])
            self.assertEqual(line(now=time.time() + 40 * 86400), [])
            self.assertIn("no record", studio.unmake_downloads(h, None, {"hood": "x"})["error"])
            self.assertEqual(studio.make_downloads(h, None, {"hood": "x"}), {"ok": True})   # (and made again)
            self.assertEqual(line(), [("Downloads folder made", True, False)])
            # (1602) taken away by hand, and another made there by the player: not the tracker's to take away
            key = next(iter(kept))
            kept[key] -= 3600
            self.assertIn("isn't the one the tracker made", studio.unmake_downloads(h, None, {"hood": "x"})["error"])
            self.assertTrue(os.path.isdir(place))
            os.rmdir(place)
            self.assertEqual(line(), [])   # (taken away by hand since)
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, self.tmp, mock.Mock(downloads=os.path.join(self.tmp, "Other", "Downloads")))):
            self.assertIn("wasn't found", studio.make_downloads(None, None, {"hood": "x"})["error"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "Other")))


if __name__ == "__main__":
    unittest.main()
