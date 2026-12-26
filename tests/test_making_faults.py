"""The audit of 8.47, Studio's writing and the security items (10 to 15, 29 to 35, 60). Temporary folders only."""
import hashlib
import os
import shutil
import socket
import tempfile
import threading
import types
import unittest
import zipfile
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl

import phone
import server
from studio import cc_check, dbpf_write, helper, osm_outline, share, sharing, studio_server as ss


class Switches(unittest.TestCase):
    """Item 29: what's been switched off again doesn't go back in, in anyone's game."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        game = os.path.join(self.tmp, "game")
        for d in ("Downloads", "LotCatalog", "SavedSims"):
            os.makedirs(os.path.join(game, d))
        self.bin = os.path.join(game, "LotCatalog")
        self.made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.tmp, "g"), lambda: False)
        self.h = types.SimpleNamespace(_get_planner=lambda: None, _planner_ready=lambda p: True)
        for name, to in (("_ingame_place", lambda h, sc, hood: (game, "install", self.made)), ("_game_running", lambda: False)):
            p = mock.patch.object(ss, name, to)
            p.start()
            self.addCleanup(p.stop)

    KINDS = {"furniture": "FURNITURE_IN_GAME", "makeup": "MAKEUP_IN_GAME", "eyes": "EYES_IN_GAME", "skin": "SKINS_IN_GAME",
             "hairstyle": "HAIRSTYLES_IN_GAME", "covering": "COVERINGS_IN_GAME", "table": "MEASURED_IN_GAME", "decor": "DECOR_IN_GAME",
             "accessories": "ACCESSORIES_IN_GAME", "clothes": "SHAPES_IN_GAME", "petcoat": "PETS_IN_GAME"}

    def test_every_kind_has_its_switch(self):
        self.assertEqual(set(self.KINDS) | {"recolour"}, set(ss.MADE_KINDS), "a new kind: give it a switch here and in _made_switched_on")
        for kind, name in self.KINDS.items():
            rec = {"kind": kind, "what": "the thing"}
            self.assertTrue(ss._made_switched_on(rec), kind)
            with mock.patch.object(ss, name, False):
                self.assertFalse(ss._made_switched_on(rec), kind)
        self.assertFalse(ss._made_switched_on({"kind": "something else"}))
        moving = {"kind": "furniture", "what": "the thing", "uses": ["MOVING_IN_GAME"]}
        self.assertTrue(ss._made_switched_on(moving))
        with mock.patch.object(ss, "MOVING_IN_GAME", False):
            self.assertFalse(ss._made_switched_on(moving))

    def test_what_cant_be_shared_is_said_in_the_list(self):
        """(plan 321) A moving painting's pictures aren't kept, so it had a Share button that always refused."""
        os.makedirs(self.made.folder)
        shas = {"plain": "a" * 64, "sea": "b" * 64, "early": "c" * 64}
        with self.made._locked("test"):
            m = self.made.manifest()
            for name, sha in shas.items():
                m["made"].append({"file": name + ".package", "sha256": sha, "what": name, "made": 1, "state": "saved", "kind": "furniture",
                                  "uses": ["MOVING_IN_GAME"] if name == "sea" else []})
            self.made._write_manifest(m, "test")
        sharing.keep_recipe(self.tmp, shas["plain"], {"kind": "hair", "key": "0000000a:0000000b", "recipe": "#aa3300", "name": "Red", "small": True})
        listed = ss.recolours_in_game(self.h, types.SimpleNamespace(root=os.path.join(self.tmp, "studio")), "x")["recolours"]
        self.assertEqual({r["what"]: r["noshare"] for r in listed}, {"plain": "", "sea": "moving", "early": "old"})

    def test_put_it_back_asks_the_switch(self):
        os.makedirs(self.made.folder)
        with open(os.path.join(self.made.folder, "x.package"), "wb") as f:
            f.write(b"made")
        with self.made._locked("test"):
            m = self.made.manifest()
            m["made"].append({"file": "x.package", "sha256": hashlib.sha256(b"made").hexdigest(), "size": 4, "made": 1, "what": "the thing",
                              "state": "saved", "resources": [], "needs_downloads": [], "undone": None, "kind": "skin"})
            self.made._write_manifest(m, "test")
        self.made.undo("x.package")
        with mock.patch.object(ss, "SKINS_IN_GAME", False), mock.patch.object(self.made, "save", side_effect=AssertionError("saved")):
            self.assertIn("stopped putting in the game", ss.made_put_back(self.h, None, {"hood": "x", "file": "x.package"})["error"])

    def lot(self, name, uses):
        raw = dbpf_write.package_bytes(tl.made(name=name)["resources"]) if name else dbpf_write.package_bytes(tl.made()["resources"])
        rec = self.made.save(None, raw, tl.template(), what=name or "Lot", place="lotcatalog", kind="lot", uses=uses)
        self.made.undo(rec["file"], "lotcatalog")
        return rec, raw

    def back(self, rec, **more):
        from studio import lots
        with mock.patch.object(lots, "templates", lambda install: {("home", 30, 30): "template"}), mock.patch.object(ss, "_lot_parts", lambda path: tl.template()):
            return ss.made_put_back(self.h, None, {"hood": "x", "file": rec["file"], "place": "lotcatalog", **more})

    def test_a_lot_is_held_to_what_it_used(self):
        rec, _ = self.lot("", {"LOTS_IN_GAME", "ROOFS_IN_GAME"})
        with mock.patch.object(ss, "ROOFS_IN_GAME", False):
            self.assertIn("stopped putting", self.back(rec)["error"])
        with mock.patch.object(ss, "STAIRS_IN_GAME", False):   # (it has none)
            self.assertTrue(self.back(rec).get("ok"))

        with mock.patch.object(ss, "STAIRS_IN_GAME", False):
            self.assertFalse(ss._made_switched_on({"place": "lotcatalog", "kind": "lot"}), "an older record doesn't say: held to all of them")

    def test_every_lot_switch_is_known(self):
        for n in ss.LOT_SWITCHES:
            self.assertIs(getattr(ss, n), True, n)
        room = {"plan": {"walls": [], "floors": [[1, 1, "g", 2]], "roofs": [[0, 0, 2, 2, "mansard", 1]], "things": [["a", 1, 1, 0, 0]], "foundation": "brick"}}
        self.assertEqual(ss._lot_uses(room, {"uses": {"STAIRS_IN_GAME"}}),
                         {"LOTS_IN_GAME", "ROOMS_IN_GAME", "MODEL_IN_GAME", "TOTALS_IN_GAME", "ROOFS_IN_GAME", "MANSARDS_IN_GAME", "UPSTAIRS_IN_GAME", "TALL_IN_GAME",
                          "FOUNDATIONS_IN_GAME", "THINGS_IN_GAME", "MULTI_PART_THINGS_IN_GAME", "STAIRS_IN_GAME"})
        self.assertEqual(ss._lot_uses(None, {}), {"LOTS_IN_GAME"})

    def test_the_row_pressed_is_the_one_put_back(self):
        """Item 33: two undone lots called cx_00000001: the first comes back when the first is asked for."""
        a, raw_a = self.lot("Ash Row", {"LOTS_IN_GAME"})
        b, raw_b = self.lot("Birch Row", {"LOTS_IN_GAME"})
        self.assertEqual((a["file"], b["file"], raw_a == raw_b), ("cx_00000001.package", "cx_00000001.package", False))
        got = self.back(a, sha=a["sha256"])
        self.assertEqual((got.get("ok"), got.get("what")), (True, "Ash Row"), got)
        with open(os.path.join(self.bin, got["file"]), "rb") as f:
            self.assertEqual(f.read(), raw_a)
        self.assertEqual(self.back(b, sha=b["sha256"])["what"], "Birch Row", "and the other is still there to put back")

    def test_put_back_but_not_noted_is_still_put_back(self):
        rec, _ = self.lot("", {"LOTS_IN_GAME"})
        with mock.patch.object(self.made, "note_put_back", side_effect=dbpf_write.Refused("Couldn't record it")), self.assertLogs(level="WARNING"):
            self.assertTrue(self.back(rec).get("ok"))


class KeptWorld(unittest.TestCase):
    """Item 34: after a save only the new file is read, with its GUIDs, and never the game again."""

    def test_brought_up_to_date(self):
        from studio import savedsim
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        dl = os.path.join(tmp, "Downloads")
        os.makedirs(dl)
        built = []

        def build(pkgs, downloads):
            built.append(1)
            wld = cc_check.World(game=set(), premade_parts={"x"})
            wld.downloads_read = True
            return wld
        objd = bytes(0x5C) + (0x7A1B2C3D).to_bytes(4, "little") + bytes(32)

        def put(name, inst):
            path = os.path.join(dl, name)
            helpers.package(path, [(cc_check.T["OBJD"], 0x7F001122, inst, objd, False)])
            return path
        with mock.patch.object(cc_check.World, "from_install", side_effect=build), mock.patch.object(savedsim, "game_packages", lambda i: []), \
                mock.patch.dict(ss._saved_world, {"key": None, "world": None}):
            a = ss._saved_sim_world("i", dl)
            path = put("one.package", 0x41)
            a.add_download((cc_check.T["OBJD"], 0x7F001122, 0x41, 0), "one.package")   # as MadeFolder.save does
            st = os.stat(path)
            a.wrote.append((os.path.normcase(path), st.st_size, st.st_mtime_ns))
            b = ss._saved_sim_world("i", dl)
            self.assertIs(b._dl, a._dl)   # (one kept world, each look at it its own: World.for_one_check)
            self.assertIn(0x7A1B2C3D, b.object_guids)
            self.assertEqual(len(built), 1)
            put("two.package", 0x42)   # one the player added
            self.assertIs(ss._saved_sim_world("i", dl)._dl, a._dl)
            self.assertTrue(a.clash(cc_check.T["OBJD"], 0x42))
            os.remove(path)   # one gone: made again
            c = ss._saved_sim_world("i", dl)
            self.assertIsNot(c._dl, a._dl)
            put("three.package", 0x43)   # saved, then taken out again before the next look
            c.add_download((cc_check.T["OBJD"], 0x7F001122, 0x43, 0), "three.package")
            c.wrote.append((os.path.normcase(os.path.join(dl, "three.package")), 1, 1))
            os.remove(os.path.join(dl, "three.package"))
            self.assertIsNot(ss._saved_sim_world("i", dl)._dl, c._dl)


class SharedItems(unittest.TestCase):
    """Item 60: a friend's recipe into the game, through the real route function, checker, record and Undo."""

    def test_made_again_named_again_and_undone(self):
        import test_recolour
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        game = os.path.join(tmp, "game")
        os.makedirs(os.path.join(game, "Downloads"))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(tmp, "data", "studio", "games", "g"), lambda: running[0])
        running, world, fake = [False], test_recolour.world(), test_recolour.FakeGame()
        sc = ss.Scenes(os.path.join(tmp, "data"))
        os.makedirs(sc.root, exist_ok=True)
        recipe = sharing.check_recipe({"kind": "hair", "key": "2c17b74a:00000001", "recipe": "#2a5adc", "name": "Bea", "small": False})
        sharing.add_shared_made(sc, [recipe], "a friend.s2tshare")
        [item] = sharing.shared_made(sc)
        ask = {"id": item["id"], "hood": "x"}
        with mock.patch.object(ss, "_make_ready", lambda *a: (mock.Mock(), "install", made)), mock.patch.object(ss, "_recolour_source", lambda planner, install: fake), \
                mock.patch.object(ss, "_saved_sim_world", lambda install, downloads: world), mock.patch.object(ss, "_game_running", lambda: running[0]), \
                mock.patch.object(ss, "_replaced_names", lambda *a: []):
            running[0] = True
            self.assertIn("is open", ss.shared_into_game(mock.Mock(), sc, ask)["error"])
            running[0] = False
            got = ss.shared_into_game(mock.Mock(), sc, ask)
            self.assertEqual(got.get("file"), "Sims 2 Tracker Bea hair.package", got)
            self.assertEqual(sharing.shared_made(sc)[0]["done"], got["file"])
            [rec] = made.manifest()["made"]
            self.assertEqual((rec["what"], rec["state"]), ("the shared hair recolour “Bea”", "saved"))
            first = {tuple(r) for r in rec["resources"]}
            again = ss.shared_into_game(mock.Mock(), sc, ask)
            self.assertEqual(again.get("already"), got["file"], "the very same file: nothing written")
            made.undo(got["file"])   # (its IDs are still in the world, as if something in Downloads had them: the next name, no ID shared)
            got2 = ss.shared_into_game(mock.Mock(), sc, ask)
            self.assertEqual(got2.get("file"), "Sims 2 Tracker Bea 2 hair.package", got2)
            self.assertFalse(first & {tuple(r) for r in made.manifest()["made"][1]["resources"]})
            self.assertIn("isn't waiting", ss.shared_into_game(mock.Mock(), sc, {"id": "0" * 16, "hood": "x"})["error"])
            self.assertEqual(os.listdir(made.folder), [got2["file"]])


class LotPack(unittest.TestCase):
    def test_a_lot_the_checker_refuses_isnt_packed(self):
        """Item 30."""
        with tempfile.TemporaryDirectory() as out:
            lot, parts = tl.made(), tl.template()
            lot["resources"] = list(lot["resources"]) + [(0x42484156, 0xFFFFFFFF, 1, 0, b"code")]
            with mock.patch.object(ss, "_lot_ask", lambda body: (None,) * 6), mock.patch.object(ss, "_lot_build", lambda *a, **k: (lot, parts, mock.Mock(manifest=lambda: {"made": []}))), \
                    mock.patch.object(ss, "_share_dirs", lambda sc: (out, out)):
                self.assertIn("Couldn't make the Sims2Pack: ", ss.lots_sims2pack(None, None, {})["error"])
                self.assertEqual(os.listdir(out), [])
                lot["resources"].pop()
                self.assertIn("token", ss.lots_sims2pack(None, None, {}))


class SharedFile(unittest.TestCase):
    def test_a_file_of_a_million_parts_is_refused_unread(self):
        """Item 35: refused on what its end says, before its list is read."""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.s2tshare")
            with zipfile.ZipFile(path, "w") as z:
                for n in range(share.MAX_ENTRIES + 1):
                    z.writestr("p%d" % n, b"")
            with mock.patch.object(zipfile, "ZipFile", side_effect=AssertionError("its list was read")), self.assertRaisesRegex(share.ShareError, "more parts"):
                share.open_shared(path)

    def test_kept_pictures_are_held_to_their_form(self):
        """Item 13."""
        good = {"id": "0" * 16, "guids": ["0000a001"], "hood": "1~N001", "made": 5}
        self.assertEqual(sharing._kept_entry(dict(good, scene="a" * 16, extra="x")), dict(good, scene="a" * 16))
        self.assertEqual(sharing._kept_entry(dict(good, scene='"><b>x')), good)
        for bad in (None, [], dict(good, id="x"), dict(good, guids="0000a001"), dict(good, guids=['"><b>']), dict(good, guids=[]), dict(good, hood=5), dict(good, hood="a\nb")):
            self.assertIsNone(sharing._kept_entry(bad), bad)


class Security(unittest.TestCase):
    def test_the_video_helper_is_only_where_its_set(self):
        """Item 10."""
        with tempfile.TemporaryDirectory() as home:
            root = os.path.join(home, "Desktop", "Claude", "downloads", "capture-helper")
            for p in (("venv", "Scripts", "python.exe"), ("GVHMR", "tools", "demo", "demo.py")):
                os.makedirs(os.path.join(root, *p[:-1]))
                open(os.path.join(root, *p), "wb").close()
            with mock.patch.dict(os.environ, {"USERPROFILE": home, "HOME": home}):
                os.environ.pop(helper.HELPER_ENV, None)
                self.assertIsNone(helper.find())
                os.environ[helper.HELPER_ENV] = root
                self.assertEqual(helper.find(), root)

    def test_only_a_tracker_that_says_whose_it_is(self):
        """Item 11."""
        for got, want in (({"app": "sims2-tracker", "home": "ab"}, True), ({"app": "sims2-tracker", "home": "cd"}, False), ({"app": "sims2-tracker"}, False), (None, False)):
            with mock.patch.object(server, "tracker_ping", lambda port: got):
                self.assertIs(server.is_tracker(8801, "ab"), want, got)

    def test_a_map_file_in_another_encoding(self):
        """Item 15: UTF-16 hid the DOCTYPE from the look at the bytes."""
        text = '<?xml version="1.0" encoding="%s"?><!DOCTYPE osm [<!ENTITY a "b">]><osm version="0.6">&a;</osm>'
        for enc in ("utf-16", "utf-16-le", "utf-32"):
            with self.assertRaisesRegex(ValueError, "UTF-8"):
                osm_outline._read_xml((text % enc[:6]).encode(enc))
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            osm_outline._read_xml(b'<?xml version="1.0" encoding="utf-7"?><osm/>')
        for ok in (b"<osm/>", b'\xef\xbb\xbf<?xml version="1.0" encoding="UTF-8"?>\n<osm/>', b"<?xml version='1.0'?><osm/>"):
            osm_outline._read_xml(ok)

    def test_the_phone_view_holds_only_so_many_connections(self):
        """Item 14."""
        class Quiet(phone.PhoneHandler):
            phone = None
        srv = phone.PhoneServer(("127.0.0.1", 0), Quiet)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        socks = []
        try:
            for _ in range(srv.MOST_EACH + 5):
                socks.append(socket.create_connection(srv.server_address, timeout=10))
            helpers.wait_for(lambda: srv._open.get("127.0.0.1") == srv.MOST_EACH, "the first ones open")
            self.assertEqual(socks[-1].recv(1), b"", "one too many is closed at once")
            for s in socks:
                s.close()
            helpers.wait_for(lambda: not srv._open, "none left once they've gone")
        finally:
            for s in socks:
                s.close()
            srv.shutdown()
            srv.server_close()

    def test_numbers_hundreds_of_digits_long(self):
        from studio import building, roomscan, videoedit
        big = int("9" * 400)
        with self.assertRaises(roomscan.Bad):
            roomscan._num(big)
        with self.assertRaises(videoedit.EditError):
            videoedit._num(big, 0, 10, "length")
        with self.assertRaises(building.Bad):
            building._ring([[big, 0], [1, 1], [2, 2]], "outline")
        with self.assertRaises(ValueError):
            osm_outline._coord(big, 0, "It")


if __name__ == "__main__":
    unittest.main()
