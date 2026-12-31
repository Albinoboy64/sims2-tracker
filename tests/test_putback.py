"""8.44: Put it back for everything Studio makes (studio/server_parts/put_back.py): songs, lots, photo Sims, and the made
hairstyles, tables and decor whose checks need the game's own files. Temporary folders only."""
import os
import shutil
import struct
import tempfile
import types
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl

from studio import dbpf_write, gamemusic, hairstyles, sharing, studio_server as ss


class PutBack(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = os.path.join(self.tmp, "game")
        for d in ("Downloads", "LotCatalog", "SavedSims", os.path.join("Music", "pop")):
            os.makedirs(os.path.join(self.game, d))
        self.open = False
        self.made = dbpf_write.MadeFolder(os.path.join(self.game, "Downloads"), os.path.join(self.tmp, "g"), lambda: self.open)
        self.world = types.SimpleNamespace(copied=[], objects=None)
        self.world.add_copied = self.world.copied.extend
        self.world.add_worn = lambda notes: setattr(self.world, "worn", notes)
        self.world.allow_objects = lambda objects, scene: setattr(self.world, "objects", (objects, scene))
        self.planner = object()
        self.ready = True
        self.sc = types.SimpleNamespace(root=os.path.join(self.tmp, "data", "studio"))
        self.h = types.SimpleNamespace(_get_planner=lambda: self.planner, _planner_ready=lambda p: self.ready)
        for name, to in (("_ingame_place", lambda h, sc, hood: (self.game, "install", self.made)), ("_game_running", lambda: self.open),
                         ("_saved_sim_world", lambda install, downloads: self.world)):
            p = mock.patch.object(ss, name, to)
            p.start()
            self.addCleanup(p.stop)

    def back(self, file, **more):
        return ss.made_put_back(self.h, self.sc, {"hood": "x", "file": file, **more})

    def record(self, file, kind=None, place="downloads", raw=b"made", **more):
        """A made file as Undo leaves it: a record and its kept copy, without a real package behind it."""
        folder = {"downloads": self.made.folder, "savedsims": self.made.saved_sims}[place]
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, file), "wb") as f:
            f.write(raw)
        import hashlib
        with self.made._locked("test"):
            m = self.made.manifest()
            m["made"].append({"file": file, "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw), "made": 1, "what": "the thing", "state": "saved",
                              "resources": [], "needs_downloads": [], "undone": None, **({"kind": kind} if kind else {}),
                              **({"place": place} if place != "downloads" else {}), **more})
            self.made._write_manifest(m, "test")
        self.made.undo(file, place)

    def saved(self):
        """MadeFolder.save watched, not done: [(name, bytes, world, keywords)]."""
        calls = []

        def save(name, raw, world, what="", **kw):
            calls.append((name, raw, world, dict(kw, what=what)))
            return {"file": (name or "cx_00000009") + ".package"}
        p = mock.patch.object(self.made, "save", save)
        p.start()
        self.addCleanup(p.stop)
        return calls

    def test_a_song_goes_back_to_its_own_station(self):
        os.makedirs(os.path.join(self.game, "Music", "metal"))
        with mock.patch.object(gamemusic, "check_song", lambda raw: ("mp3", 3.0)), \
                mock.patch.object(gamemusic, "stations", lambda folder: [("pop", "pop"), ("metal", "metal")]):
            for station, raw in (("pop", b"one"), ("metal", b"two")):
                self.made.save_song("Sims 2 Tracker Tune.mp3", raw, station, "the song “Tune”")
                got = ss.game_song_out(self.h, None, {"hood": "x", "file": "Sims 2 Tracker Tune.mp3", "station": station})
                self.assertEqual(got, {"ok": True, "put_back": True})
            got = self.back("Sims 2 Tracker Tune.mp3", place="music", station="pop")
            self.assertEqual((got.get("ok"), got.get("file")), (True, "Sims 2 Tracker Tune.mp3"), got)
            with open(os.path.join(self.game, "Music", "pop", "Sims 2 Tracker Tune.mp3"), "rb") as f:
                self.assertEqual(f.read(), b"one", "that station's copy, not the other's")
            self.assertEqual(os.listdir(os.path.join(self.game, "Music", "metal")), [])
            self.assertIn("no copy", self.back("Sims 2 Tracker Tune.mp3", place="music", station="pop")["error"], "once")
            self.assertTrue(self.made.has_undone("Sims 2 Tracker Tune.mp3", "music", "metal"))

    def test_a_lot_takes_the_next_free_number(self):
        parts, raw = tl.template(), dbpf_write.package_bytes(tl.made()["resources"])
        rec = self.made.save(None, raw, parts, what="Maple Corner", place="lotcatalog", kind="lot")
        self.assertEqual(ss.lots_undo(self.h, None, {"hood": "x", "file": rec["file"]}), {"ok": True, "put_back": True})
        with open(os.path.join(self.game, "LotCatalog", "cx_00000001.package"), "wb") as f:
            f.write(b"one the game made meanwhile")
        from studio import lots
        with mock.patch.object(lots, "templates", lambda install: {("home", 30, 30): "template"}), mock.patch.object(ss, "_lot_parts", lambda path: parts):
            got = self.back(rec["file"], place="lotcatalog")
            self.assertEqual(got, {"ok": True, "file": "cx_00000002.package", "what": "Maple Corner"})
        with open(os.path.join(self.game, "LotCatalog", "cx_00000002.package"), "rb") as f:
            self.assertEqual(f.read(), raw)
        self.assertFalse(self.made.has_undone(rec["file"], "lotcatalog"))

    def test_a_lot_the_game_has_no_template_for(self):
        rec = self.made.save(None, dbpf_write.package_bytes(tl.made()["resources"]), tl.template(), what="Maple Corner", place="lotcatalog", kind="lot")
        self.made.undo(rec["file"], "lotcatalog")
        from studio import lots
        with mock.patch.object(lots, "templates", lambda install: {}):
            self.assertIn("own empty lot", self.back(rec["file"], place="lotcatalog")["error"])
        self.assertEqual(os.listdir(os.path.join(self.game, "LotCatalog")), [])

    def test_a_photo_sim_keeps_its_tag(self):
        self.record("Sims 2 Tracker Bea 1.package", place="savedsims", tag="0123456789abcdef")
        calls = self.saved()
        self.assertTrue(self.back("Sims 2 Tracker Bea 1.package", place="savedsims")["ok"])
        self.assertEqual(calls, [("Sims 2 Tracker Bea 1", b"made", self.world, {"what": "the thing", "place": "savedsims", "tag": "0123456789abcdef"})])
        self.assertEqual(self.world.worn, [], "(1001) one who can't be read is left for the check to refuse")

    def test_a_photo_sim_when_the_games_files_cant_be_read(self):
        """1040: a game file that had gone, or a list cut short, was a bare error."""
        from studio import worn
        self.record("Sims 2 Tracker Bea 1.package", place="savedsims")
        calls = self.saved()
        with mock.patch.object(worn, "notes_for", side_effect=FileNotFoundError("Sims10.package")):
            self.assertIn("glasses or jewellery come from couldn't be read. Try again.", self.back("Sims 2 Tracker Bea 1.package", place="savedsims")["error"])
        self.assertEqual(calls, [])
        with mock.patch.object(worn, "notes_for", side_effect=struct.error("short")):
            self.assertTrue(self.back("Sims 2 Tracker Bea 1.package", place="savedsims")["ok"], "left for the check")
        self.assertEqual((len(calls), self.world.worn), (1, []))

    def test_a_photo_sim_in_made_glasses(self):
        """(P3, 31 Dec 2026) the colours made in Make for the game are looked up once the index is read, and only for a Sim who wears one."""
        from studio import worn
        seen, self.planner = [], types.SimpleNamespace(install=types.SimpleNamespace(ready=lambda downloads: seen.append(downloads)))
        self.record("Sims 2 Tracker Bea 1.package", place="savedsims", uses=["MADE_ACC_IN_GAME"])
        calls = self.saved()
        notes = mock.Mock(return_value=[])
        with mock.patch.object(worn, "notes_for", notes), mock.patch.object(ss, "made_accessories", lambda planner: {"fam": "a made pair"} if seen else None):
            self.ready = False
            self.assertIn("aren't read yet", self.back("Sims 2 Tracker Bea 1.package", place="savedsims")["error"])
            self.assertEqual((calls, seen), ([], []))
            self.ready = True
            self.assertTrue(self.back("Sims 2 Tracker Bea 1.package", place="savedsims")["ok"])
        self.assertEqual((list(notes.call_args.args[3]), seen, calls[-1][3]["uses"]), (["a made pair"], [self.made.downloads], ["MADE_ACC_IN_GAME"]))

    def test_a_photo_sim_whose_made_things_are_out_too(self):
        """(2355) names what to put back first, for facial hair and for glasses: the check's own words didn't say."""
        import test_makeup as tm
        fam = "f0214530-46fe-5d3b-a81e-23991fbf68d7"
        res = tm.make()["resources"]
        res = [(t, *k, d.replace(tm.make()["family"].encode(), fam.encode())) for t, *k, d in res]
        self.record("Sims 2 Tracker beard.package", "makeup", raw=dbpf_write.package_bytes(res), what="the facial hair “Bea”")
        self.record("Sims 2 Tracker Bea 1.package", place="savedsims", raw=b"lists " + fam.encode())
        self.record("Sims 2 Tracker Cy 1.package", place="savedsims", raw=b"lists none of it")
        for said in ("The saved Sim's face uses the texture “x”, which isn't in Downloads.", "The Sim's glasses or jewellery aren't one of the game's own, unchanged."):
            with mock.patch.object(self.made, "save", mock.Mock(side_effect=dbpf_write.Refused("Couldn't save the thing: " + said))):
                got = self.back("Sims 2 Tracker Bea 1.package", place="savedsims")
                self.assertEqual(got, {"error": "Couldn't put back the thing: it needs the facial hair “Bea”, which was taken out too. Put that back first.", "final": True})
                self.assertIn(said, self.back("Sims 2 Tracker Cy 1.package", place="savedsims")["error"])

    def test_a_table_and_decor_are_checked_against_the_games_objects(self):
        source = types.SimpleNamespace(objects=lambda: "the game's objects", scene="the game's models")
        for kind in ("table", "decor"):
            self.record("Sims 2 Tracker %s.package" % kind, kind)
        calls = self.saved()
        with mock.patch.object(ss, "_table_source", lambda planner, install: source):
            for kind in ("table", "decor"):
                self.world.objects = None
                self.assertTrue(self.back("Sims 2 Tracker %s.package" % kind)["ok"])
                self.assertEqual((self.world.objects, calls[-1][3]["kind"]), (("the game's objects", "the game's models"), kind))
            self.record("Sims 2 Tracker later.package", "table")
            self.ready = False
            self.assertIn("aren't read yet", self.back("Sims 2 Tracker later.package")["error"])

    def test_a_hairstyle_needs_the_style_it_was_made_from(self):
        import hashlib
        for n in (1, 2):
            self.record("Sims 2 Tracker hair %d.package" % n, "hairstyle", raw=b"hair %d" % n)
        calls = self.saved()
        chains = {"near": {"cres": b"model", "nodes": [b"node"]}, "teen": {"cres": b"teen model", "nodes": []}}

        def chain(src, key):
            if key not in chains:
                raise hairstyles.HairstyleError("missing")
            return chains[key]
        recipes = {hashlib.sha256(b"hair 1").hexdigest(): {"kind": "hairstyles", "key": "near"}}
        with mock.patch.object(sharing, "recipe_of", lambda data, sha: recipes.get(sha)), mock.patch.object(ss, "_hair_source", lambda p, i: "source"), \
                mock.patch.object(hairstyles, "chain", chain), mock.patch.object(hairstyles, "other_ages", lambda s, k, c: [(4, "teen"), (16, "gone")]):
            self.assertTrue(self.back("Sims 2 Tracker hair 1.package")["ok"])
            self.assertEqual(self.world.copied, [b"model", b"node", b"teen model"])
            self.assertIn("no note of which hairstyle", self.back("Sims 2 Tracker hair 2.package")["error"])
        self.assertEqual(len(calls), 1)

    def test_a_switch_turned_off_again_keeps_it_out(self):
        """(plan 308) what a thing was made with is in its record, so Put it back asks that switch as well as its kind's."""
        rows = ((["clothes"], ("SHAPES_IN_GAME",), "SHAPES_IN_GAME"), (["table"], ("FURNITURE_SIZES_IN_GAME",), "FURNITURE_SIZES_IN_GAME"),
                (["hairstyle"], ("HAIRSTYLE_AGES_IN_GAME",), "HAIRSTYLE_AGES_IN_GAME"), (["table"], ss._sizes_uses("wardrobe"), "MOVING_FURNITURE_IN_GAME"), (["makeup"], ("AGE_LINES_IN_GAME",), "AGE_LINES_IN_GAME"))
        for (kind,), uses, switch in rows:
            rec = {"kind": kind, "what": "the table “x”" if kind == "table" else "the thing", "uses": list(uses)}
            with mock.patch.object(ss, switch, True):
                self.assertTrue(ss._made_switched_on(rec), kind)
            with mock.patch.object(ss, switch, False):
                self.assertFalse(ss._made_switched_on(rec), kind)
        with mock.patch.object(ss, "FURNITURE_SIZES_IN_GAME", False):   # (records from before 8.61 hold no switch: told by their words)
            self.assertFalse(ss._made_switched_on({"kind": "table", "what": "the sofa “x”"}))
            self.assertTrue(ss._made_switched_on({"kind": "table", "what": "the table “x”"}))
        ages = lambda *a: ss._make_uses({}, {"kind": "hairstyle", "ages": list(a)})   # noqa: E731
        self.assertEqual([ages(72), ages(72, 4), ages(4), ss._make_uses({"moving": True}, {"kind": "recolour", "ages": [4]})],
                         [(), ("HAIRSTYLE_AGES_IN_GAME",), ("HAIRSTYLE_AGES_IN_GAME",), ("MOVING_IN_GAME",)])

    def test_what_isnt_put_back(self):
        self.record("Sims 2 Tracker x.package", "recolour")
        self.open = True
        self.assertIn("is open", self.back("Sims 2 Tracker x.package")["error"])
        self.open = False
        with open(os.path.join(self.made.folder, "Sims 2 Tracker x.package"), "wb") as f:
            f.write(b"another")
        self.assertIn("a file with its name", self.back("Sims 2 Tracker x.package")["error"])
        os.remove(os.path.join(self.made.folder, "Sims 2 Tracker x.package"))
        with mock.patch.object(self.made, "save", side_effect=dbpf_write.Refused("Couldn't save the thing: it clashes.")):
            self.assertEqual(self.back("Sims 2 Tracker x.package")["error"], "Couldn't put back the thing: it clashes.")
        for bad in ({"place": "windows"}, {"place": "music", "station": 5}):
            with self.assertRaises(ss.Bad):
                self.back("Sims 2 Tracker x.package", **bad)
        got = self.back("..\\x.package")
        self.assertIn("no copy", got["error"])
        self.assertTrue(got["final"], "(1059) trying again can't help")
        kept = os.path.join(self.made.home, self.made.manifest()["made"][-1]["undone"]["kept"])
        for change, said in ((lambda: open(kept, "ab").write(b"!"), "has changed since Undo"), (lambda: os.remove(kept), "isn't there any more")):
            change()
            got = self.back("Sims 2 Tracker x.package")
            self.assertIn(said, got["error"])
            self.assertTrue(got["final"])

    def test_what_it_was_made_from_goes_back_first(self):
        """(1276) "needs a material (ID FF10D7AA)... Try again." didn't say it was the other thing taken out."""
        mat = [0x49596978, 0x1C050000, 0xFF10D7AA]
        self.record("Sims 2 Tracker a.package", "recolour", raw=b"a", what="the hair recolour “Trucker T”", resources=[mat + [0]])
        self.record("Sims 2 Tracker b.package", "recolour", raw=b"b", what="the hair recolour “Trucker again T”", needs_downloads=[mat + ["a.package"]])
        said = "Couldn't save the hair recolour “Trucker again T”: a list of parts needs a material (ID FF10D7AA) that isn't in the package, the game or Downloads."
        with mock.patch.object(self.made, "save", side_effect=dbpf_write.Refused(said)):
            got = self.back("Sims 2 Tracker b.package")
            self.assertEqual(got["error"], "Couldn't put back the hair recolour “Trucker again T”: it needs the hair recolour “Trucker T”, which was taken out too. Put that back first.")
            self.assertTrue(got["final"], "trying again can't help")
            self.made.note_put_back("Sims 2 Tracker a.package", "Sims 2 Tracker a.package")
            self.assertIn("FF10D7AA", self.back("Sims 2 Tracker b.package")["error"], "the other's back, so it's something else")

    def test_one_taken_out_by_hand_isnt_offered(self):
        rec = self.made.save(None, dbpf_write.package_bytes(tl.made()["resources"]), tl.template(), what="Maple Corner", place="lotcatalog", kind="lot")
        os.remove(os.path.join(self.game, "LotCatalog", rec["file"]))
        self.assertEqual(ss.lots_undo(self.h, None, {"hood": "x", "file": rec["file"]}), {"ok": True, "put_back": False})


class ListedInChanges(unittest.TestCase):
    def test_every_place_offers_it(self):
        import gamechanges
        import madefiles
        rows = [{"file": f, "made": 100, "what": f, "place": p, "kind": k, "undone": {"when": 200, "kept": "undone/x/" + f}, **more}
                for f, p, k, more in (("a.package", "downloads", "table", {}), ("b.package", "savedsims", None, {}), ("c.mp3", "music", None, {"station": "pop"}),
                                      ("cx_00000001.package", "lotcatalog", "lot", {}), ("old.package", "downloads", None, {}))]
        rows.append(dict(rows[0], file="twice.package", undone=dict(rows[0]["undone"], back={"when": 300})))
        with mock.patch.object(madefiles, "all_made", lambda data, user: rows):
            got = {r["put_back"]["file"]: r["put_back"] for r in gamechanges._made("data", "user", True, 300) if "put_back" in r}
        self.assertEqual(set(got), {"a.package", "b.package", "c.mp3", "cx_00000001.package"})
        self.assertEqual((got["c.mp3"].get("place"), got["c.mp3"].get("station"), got["a.package"].get("place")), ("music", "pop", None))


if __name__ == "__main__":
    unittest.main()
