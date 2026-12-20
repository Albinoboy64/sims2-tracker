"""v6.13: keeping quiet while you play (fewer reads, deferred extras, backups that give way to the game)."""
import os
import struct
import time
import unittest
import unittest.mock

from helpers import TempCase, make_hood, sim

import savebackup
import server
import sims2data


def empty_package(path):
    """A valid package with no resources (enough for the area reader), laid out as the game's own empty packages:
    index place and size 0 (the game refuses an index placed at the very end of the file, research G8)."""
    head = bytearray(96)
    head[:4] = b"DBPF"
    struct.pack_into("<2I", head, 4, 1, 1)
    struct.pack_into("<I", head, 0x3C, 1)
    with open(path, "wb") as f:
        f.write(bytes(head))


class AreaCacheTests(TempCase):
    def test_area_files_are_read_once_until_the_game_changes_them(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        area = os.path.join(folder, f"{self.CODE}_University001.package")
        empty_package(area)
        reads = []
        real = sims2data.Package
        sims2data.Package = lambda p: reads.append(p) or real(p)
        try:
            for _ in range(5):   # the neighborhood list asks every few seconds
                got = sims2data.attached_areas(folder, self.CODE)
            self.assertEqual([a["kind"] for a in got], ["university"])
            self.assertEqual(len(reads), 1)
            later = time.time() + 5
            os.utime(area, (later, later))   # the game saved the area
            sims2data.attached_areas(folder, self.CODE)
            self.assertEqual(len(reads), 2)
        finally:
            sims2data.Package = real


class PortraitCacheTests(TempCase):
    def test_portraits_are_handed_over_not_kept(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        f = os.path.join(folder, "Characters", f"{self.CODE}_User00000.package")
        calls = []
        real = sims2data._read_character
        sims2data._read_character = lambda p: calls.append(p) or (0xABC, ("Rick", "Contrary"), {"Teen": b"\xff\xd8\xffjpeg"})
        try:
            faces = {}
            sims2data._character_names(folder, faces, 0.0)
            self.assertEqual(faces, {0xABC: {"Teen": b"\xff\xd8\xffjpeg"}})
            self.assertEqual(sims2data.CHARACTERS.get(f), (0xABC, ("Rick", "Contrary")), "the cache keeps no picture bytes")
            sims2data._character_names(folder)   # names only: no re-read
            self.assertEqual(len(calls), 1)
            faces = {}
            sims2data._character_names(folder, faces, 0.0)   # all faces wanted again (e.g. a full re-read)
            self.assertEqual(len(calls), 2)
            self.assertIn(0xABC, faces)
        finally:
            sims2data._read_character = real
            sims2data.CHARACTERS.forget(self.tmp)

    def test_a_file_that_couldnt_be_read_is_tried_again(self):
        """Audit 20 Dec: a failed read was remembered, so the Sim stayed nameless until the game saved them again."""
        folder = make_hood(self.hoods_dir, self.CODE)
        calls = []
        real = sims2data._read_character
        sims2data._read_character = lambda p: calls.append(p) or (None, None, None)
        try:
            sims2data._character_names(folder)
            sims2data._character_names(folder)
            self.assertEqual(len(calls), 2, "read again, not remembered as nobody")
        finally:
            sims2data._read_character = real
            sims2data.CHARACTERS.forget(self.tmp)

    def test_a_save_folder_with_a_square_bracket_still_has_its_names(self):
        """Audit 20 Dec: the Characters folder was looked up with an unescaped pattern, so "[" in a path found nothing."""
        folder = make_hood(os.path.join(self.tmp, "Saves [old]"), self.CODE)
        real = sims2data._read_character
        sims2data._read_character = lambda p: (0xABC, ("Rick", "Contrary"), {})
        try:
            self.assertEqual(sims2data._character_names(folder), {0xABC: ("Rick", "Contrary")})
        finally:
            sims2data._read_character = real
            sims2data.CHARACTERS.forget(self.tmp)


class BackupGivesWayTests(TempCase):
    def test_an_automatic_backup_stops_when_the_game_starts(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        with self.assertRaises(ValueError) as e:
            savebackup.make_backup(folder, self.data, self.home, "Test", should_stop=lambda: True)
        self.assertIn("after you play", str(e.exception))
        dest = savebackup.folder_for(self.data, self.home)
        self.assertEqual([f for f in os.listdir(dest)], [], "no half-made zip is left behind")

    def test_backups_still_work_otherwise(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        name = savebackup.make_backup(folder, self.data, self.home, "Test", should_stop=lambda: False)
        self.assertTrue(os.path.isfile(os.path.join(savebackup.folder_for(self.data, self.home), name)))


class DeferredWorkTests(TempCase):
    def test_extras_wait_until_the_game_closes(self):
        w = server.Watcher(self.store, self.data, [])
        done = []
        w._after_save = lambda key, path, name, stamp: done.append(key)
        w._deferred[self.home] = (self.hoods_dir, "Test", 1.0)
        w.game_running = True
        w._run_deferred()
        self.assertEqual(done, [])
        w.game_running = False
        w._run_deferred()
        self.assertEqual(done, [self.home])
        self.assertEqual(w._deferred, {})


class UnreadableSaveTests(TempCase):
    def test_saves_that_cant_be_read_are_counted_until_one_can(self):
        """R6: the page says "last read OK" and, after 2 unreadable saves in a row, warns of possible damage."""
        folder = make_hood(self.hoods_dir, "N001")   # not a real package: it can't be read
        w = server.Watcher(self.store, self.data, [])
        pkg = os.path.join(folder, "N001_Neighborhood.package")
        for n, marker in ((1, b"v1"), (2, b"v2")):
            with open(pkg, "wb") as f:
                f.write(marker)
            old = time.time() - 600 + 60 * n   # a settled save, newer each time (a new stamp)
            for root, dirs, files in os.walk(folder):
                for name in files + dirs:
                    os.utime(os.path.join(root, name), (old, old))
            w._scan()
            key = next(iter(w.errors))
            self.assertEqual(w.read_fails[key], n)
        w._scan()   # the same save again (within 5 minutes) isn't counted twice
        self.assertEqual(w.read_fails[key], 2)


class RestingTests(TempCase):
    def test_resting_lowers_only_the_processor_priority(self):
        """7.59: Windows' background mode also put reading files at "very low" priority, so on a friend's PC (1,000+
        Sims) saves took 20-40 s to read while playing. Resting is below-normal priority now, and back to normal."""
        import ctypes
        asked = []

        class K32:
            def __init__(self, *_a, **_k):
                self.GetCurrentProcess = lambda: 1
                self.SetPriorityClass = lambda proc, cls: asked.append(cls) or 1
        real = ctypes.WinDLL
        ctypes.WinDLL = K32
        try:
            w = server.Watcher(self.store, self.data, [])
            with unittest.mock.patch.object(server.os, "name", "nt"):
                w._set_resting(True)
                w._set_resting(True)    # (already resting: nothing asked)
                w._set_resting(False)
        finally:
            ctypes.WinDLL = real
        self.assertEqual(asked, [server.BELOW_NORMAL, server.NORMAL_PRIORITY])
        self.assertNotIn(0x00100000, asked, "never Windows' background mode")

    def test_a_save_that_changes_while_it_is_read_is_logged_and_read_again(self):
        """7.59: a reading thrown away because the game wrote again meanwhile used to leave no trace in tracker.log."""
        folder = make_hood(self.hoods_dir, "N001")
        old = time.time() - 600
        for root, dirs, files in os.walk(folder):
            for name in files + dirs:
                os.utime(os.path.join(root, name), (old, old))
        w = server.Watcher(self.store, self.data, [])
        real_load, calls = sims2data.load_neighborhood, []

        def load(path, **k):   # the game writes again while the tracker is reading
            calls.append(path)
            t = time.time() - 300
            os.utime(os.path.join(path, "N001_Neighborhood.package"), (t, t))
            return {"name": "Test", "sims": [], "families": []}
        sims2data.load_neighborhood = load
        try:
            with self.assertLogs("tracker", level="INFO") as got:
                w._scan()
        finally:
            sims2data.load_neighborhood = real_load
        self.assertEqual(len(calls), 1)
        self.assertTrue(any("changed while it was being read" in m for m in got.output), got.output)
        self.assertIsNone(self.store.stamp(self.home), "not recorded: it's read again next round")


class QuietSaveTests(TempCase):
    def save(self, sims, when):
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True,
                 "members": [s["guid"] for s in sims], "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": when, "name": "Test Valley", "families": fams, "sims": sims, "rels": []})

    def test_departed_sims_keep_the_last_time_they_were_seen(self):
        t = time.time()
        self.save([sim(), sim(guid="00000def", first="Ripp")], t)
        self.save([sim()], t + 100)
        rows = {r["guid"]: r for r in self.store.conn.execute("SELECT guid, last_seen, gone FROM sims")}
        self.assertEqual((rows["00000def"]["gone"], rows["00000def"]["last_seen"]), (1, t))
        self.assertEqual(rows["00000abc"]["last_seen"], t + 100)

    def test_picture_details_update_in_one_go(self):
        pic = os.path.join(self.tmp, "snapshot_00000001_00000002.jpg")
        with open(pic, "wb") as f:
            f.write(b"\xff\xd8\xff photo")
        p = {"family": 1, "album": "A", "lot": "", "caption": "", "taken": 5.0, "path": pic, "thumb": None}
        self.assertEqual(self.store.add_pictures(self.home, {"snapshot_00000001_00000002.jpg": p}), 1)
        self.assertEqual(self.store.add_pictures(self.home, {"snapshot_00000001_00000002.jpg": {**p, "caption": "Hi"}}), 0)
        r = self.store.conn.execute("SELECT caption FROM pictures").fetchone()
        self.assertEqual(r["caption"], "Hi")


if __name__ == "__main__":
    unittest.main()
