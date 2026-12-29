"""madefiles: what Studio's Make for the game put in a game, read from its record without importing Studio (end plan
1.3). Records and files are made up in temporary folders."""
import hashlib
import json
import os
import shutil
import tempfile
import unittest

import helpers  # noqa: F401 - puts the tracker on the path
import madefiles


class MadeFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.data = os.path.join(self.tmp, "data")
        self.game = os.path.join(self.tmp, "game")
        self.downloads = os.path.join(self.game, "Downloads")
        os.makedirs(os.path.join(self.downloads, madefiles.FOLDER))

    def record(self, made):
        path = madefiles.record_path(self.data, self.game)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"made": made}, f)
        return path

    def put(self, name, raw):
        with open(os.path.join(self.downloads, madefiles.FOLDER, name), "wb") as f:
            f.write(raw)
        return hashlib.sha256(raw).hexdigest()

    def test_same_place_and_names_as_studio(self):
        """The record's folder is the one Studio files it in (studio_server._ingame_place) and the Downloads folder is
        dbpf_write's."""
        from studio import dbpf_write
        self.assertEqual(madefiles.FOLDER, dbpf_write.FOLDER)
        self.assertEqual(os.path.basename(madefiles.record_path(self.data, self.game)), dbpf_write.MANIFEST)
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        from studio import studio_server   # (its code is in studio_server.py and the parts it runs, 8.30)
        src = ""
        for path in [os.path.join(here, "studio", "studio_server.py")] + [
                os.path.join(here, "studio", "server_parts", n + ".py") for n in studio_server.SERVER_PARTS]:
            with open(path, encoding="utf-8") as f:
                src += f.read()
        self.assertIn('gid = madefiles.game_id(game)', src)   # (Studio files the record under madefiles' own id)
        self.assertEqual(madefiles.game_id(self.game),   # (and the id itself has stayed as it was, or old records go missing)
                         hashlib.sha1(os.path.normcase(os.path.abspath(self.game)).encode("utf-8")).hexdigest()[:12])
        self.assertIn('os.path.join(sc.root, "games", gid)', src)
        self.assertIn('self.root = os.path.join(data_dir, "studio")', src)
        self.assertIn('self.home = os.path.join(os.path.abspath(data_dir), "made")', open(dbpf_write.__file__, encoding="utf-8").read())

    def test_lists_what_is_still_in_downloads(self):
        h = self.put("s2t_eyes_sea.package", b"DBPF1")
        self.record([{"file": "s2t_eyes_sea.package", "sha256": h, "state": "saved", "what": "the eye colour", "kind": "eyes", "made": 5},
                     {"file": "gone.package", "sha256": h, "state": "saved", "undone": {"when": 6}},
                     {"file": "Sim.package", "sha256": h, "state": "saved", "place": "savedsims"},
                     {"file": "../escape.package", "sha256": h, "state": "saved"},
                     {"file": "song.mp3", "sha256": h, "state": "saved", "place": "music", "station": "pop"},
                     "not a record"])
        made = madefiles.made_in_downloads(self.data, self.game)
        key = f"{madefiles.FOLDER}/s2t_eyes_sea.package"
        self.assertEqual(list(made), [key])
        self.assertEqual((made[key]["what"], made[key]["kind"], made[key]["made"]), ("the eye colour", "eyes", 5))
        self.assertIs(madefiles.made_of(madefiles.FOLDER + chr(92) + "s2t_eyes_sea.package", made), made[key])
        self.assertFalse(madefiles.changed_since_made(self.downloads, key, made[key]))
        self.put("s2t_eyes_sea.package", b"DBPF2")
        self.assertTrue(madefiles.changed_since_made(self.downloads, key, made[key]))
        os.remove(os.path.join(self.downloads, madefiles.FOLDER, "s2t_eyes_sea.package"))
        self.assertIsNone(madefiles.changed_since_made(self.downloads, key, made[key]))

    def test_every_kind_studio_puts_in_downloads_is_named_with_undo(self):
        """(16 Dec) skin tones, hairstyles, tables and decor were missing here, so once switched on the crash
        explanation wouldn't have named them and Tracker's changes wouldn't have offered their Undo."""
        import gamechanges
        from studio import studio_server
        self.assertEqual(set(studio_server.MADE_KINDS) - set(madefiles.KINDS), set())
        self.assertEqual(set(madefiles.KINDS), set(gamechanges.MADE_WORDS))
        h = self.put("s2t_table.package", b"DBPF1")
        self.record([{"file": "s2t_table.package", "sha256": h, "state": "saved", "what": "Low table", "kind": "table", "made": 5}])
        self.assertEqual(madefiles.made_in_downloads(self.data, self.game)[f"{madefiles.FOLDER}/s2t_table.package"]["kind"], "table")
        line = gamechanges._made(self.data, self.game, True, 10)[0]
        self.assertEqual(line["what"], "Furniture: Low table put in the game")   # (2314: beds, sofas and wardrobes are of this kind too)
        self.assertEqual(line["undo"]["route"], "/api/studio/recolour/undo")

    def test_a_kind_that_is_a_list_or_dict_is_no_kind(self):
        """(16 Dec) a damaged record's list or dict kind raised TypeError (unhashable) in made_in_downloads."""
        import gamechanges
        h = self.put("odd.package", b"DBPF1")
        for odd in ([1], {"a": 1}, 7, None):
            self.record([{"file": "odd.package", "sha256": h, "state": "saved", "what": "x", "kind": odd, "made": 5}])
            self.assertIsNone(madefiles.made_in_downloads(self.data, self.game)[f"{madefiles.FOLDER}/odd.package"]["kind"])
            line = gamechanges._made(self.data, self.game, True, 10)[0]
            self.assertEqual(line["what"], "x put in the game")
            self.assertIsNone(line["undo"])

    def test_no_record_or_a_damaged_one_names_nothing(self):
        self.assertEqual(madefiles.made_in_downloads(self.data, self.game), {})
        self.assertEqual(madefiles.made_in_downloads(None, self.game), {})
        path = self.record([])
        for bad in (b"{not json", b"\xff\xfe\x00", b"[1, 2]", b'{"made": 3}', b'{"made": [{"file": 7}]}'):
            with open(path, "wb") as f:
                f.write(bad)
            self.assertEqual(madefiles.made_in_downloads(self.data, self.game), {}, bad)

    def test_an_oversized_record_is_not_read(self):
        path = self.record([])
        with open(path, "wb") as f:
            f.write(b" " * (madefiles.MAX_BYTES + 1))
        self.assertEqual(madefiles.made_in_downloads(self.data, self.game), {})


if __name__ == "__main__":
    unittest.main()
