"""Faults from the audit of 8.47 (22 Dec 2026), stability part: items 16 to 22. Made-up files in temporary folders only."""
import json
import os
import shutil
import sqlite3
import time
from unittest import mock

from helpers import TempCase, make_hood  # first: it puts the tracker's folder on the path

import dataopen
import db
import face3d
import hoodversions
import modarchive
import ccsources
import safefile
import server
from test_versions import VersionBase



class IdleTests(TempCase):
    """Item 16: the tracker closed itself as the PC woke from sleep, its window still open."""

    def watcher(self):
        w = server.Watcher.__new__(server.Watcher)
        w.idle_limit, w.last_contact = 300, 1000.0
        return w

    def test_sleep_isnt_time_without_a_window(self):
        w = self.watcher()
        with mock.patch.object(server, "request_quit") as quit_:
            w._hk_idle(1001)
            w._hk_idle(4600)            # the PC slept for an hour
            w._hk_idle(4602)
            self.assertFalse(quit_.called)
            for t in range(4604, 4960, 2):   # and nobody comes back: it closes after the usual time
                w._hk_idle(t)
            self.assertTrue(quit_.called)

    def test_a_clock_put_back_doesnt_keep_it_open_for_ever(self):
        w = self.watcher()
        with mock.patch.object(server, "request_quit") as quit_:
            w._hk_idle(1001)
            for t in range(100, 460, 2):
                w._hk_idle(t)
            self.assertTrue(quit_.called)


class VersionFaults(VersionBase):
    def test_a_stored_version_goes_back_after_its_folder_was_deleted(self):
        """Item 17: "The tracker already has data for ..." for good, once the live folder had been deleted by hand."""
        kept = self.vm._store_live(self.home, "Kept")
        make_hood(self.hoods_dir, self.CODE, "second")
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT OR REPLACE INTO hoods (id, name, stamp, ingested_at, decoder) VALUES (?,?,?,?,?)",
                                    (self.home, "Second", 1, 1, 1))
        self.store.set_note(self.home, "sim:1", "note", "typed in the second") if hasattr(self.store, "set_note") else None
        shutil.rmtree(self.live)
        self.vm.switch(kept)
        self.assertTrue(os.path.isdir(self.live))
        self.assertEqual(self.store.live_version(self.home)["id"], kept)
        [other] = [v for v in self.store.versions(self.home) if v["id"] != kept]
        self.assertEqual((other["state"], other["name"]), ("stored", "Second"), "the deleted one's history is kept")
        self.assertTrue(self.vm._has_data(hoodversions.shelf_key(other["id"])))
        self.assertEqual(self.vm.journal(), [])

    def test_the_game_is_looked_for_again_before_a_restore_swaps(self):
        """Item 19."""
        import savebackup
        name = savebackup.make_backup(self.live, self.data, self.home, "Before")
        game = []
        self.vm.game_open = lambda: bool(game)
        real = hoodversions.extract_backup

        def slow(*a, **k):
            real(*a, **k)
            game.append("started meanwhile")
        with mock.patch.object(hoodversions, "extract_backup", slow):
            with self.assertRaisesRegex(ValueError, "was opened, so nothing was changed"):
                self.vm.restore(self.home, name)
        self.assertTrue(hoodversions.is_hood_folder(self.live))
        self.assertEqual(self.vm.journal(), [])

    def test_the_data_is_on_the_disk_before_a_step_leaves_the_list(self):
        """Item 20: the database is settled while the step is still listed."""
        seen = []
        real = self.vm.journal.settle
        self.vm.journal.settle = lambda: (seen.append(len(self.vm.journal())), real())
        self.vm._store_live(self.home, "Main")
        self.assertEqual(seen, [0, 1], "and before it's noted: the version it names (311)")
        # everything saved is in the file itself now, not only in the log beside it
        alone = os.path.join(self.tmp, "alone.db")
        shutil.copyfile(self.store.path, alone)
        conn = sqlite3.connect(alone)
        self.addCleanup(conn.close)
        self.assertEqual(conn.execute("SELECT state FROM versions").fetchall(), [("stored",)])


class DamagedData(TempCase):
    """Item 18."""

    def setUp(self):
        super().setUp()
        self.path = os.path.join(self.tmp, "own", "tracker.db")
        self.copies = os.path.join(self.tmp, "own", "backups")
        os.makedirs(self.copies)
        s = db.Store(self.path)
        s.set_setting("mine", "kept")
        s.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        s.conn.close()

    def copy(self, name, damaged=False):
        shutil.copyfile(self.path, os.path.join(self.copies, name))
        if damaged:
            self.damage(os.path.join(self.copies, name))

    @staticmethod
    def damage(path):
        with open(path, "rb+") as f:
            f.write(b"\0" * 4096)

    def open(self):
        s = dataopen.open_store(self.path, self.copies, db.Store)
        self.addCleanup(s.conn.close)
        return s

    def test_the_newest_good_copy_takes_its_place(self):
        self.copy("tracker-2026-12-20.db")
        self.copy("tracker-2026-12-21.db", damaged=True)
        self.damage(self.path)
        s = self.open()
        self.assertEqual(s.setting("mine"), "kept")
        note = s.setting("data_put_back")
        self.assertEqual(note["from"], "2026-12-20")
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(self.path), note["kept"])), "nothing is deleted")
        self.assertFalse(os.path.exists(self.path + dataopen.READY))

    def test_no_copy_says_so_and_leaves_the_file(self):
        self.damage(self.path)
        with self.assertRaises(dataopen.Damaged):
            dataopen.open_store(self.path, self.copies, db.Store)
        self.assertTrue(os.path.isfile(self.path))

    def test_a_crash_between_the_renames_is_finished(self):
        shutil.copyfile(self.path, self.path + dataopen.READY)
        os.remove(self.path)
        with open(self.path + "-wal", "wb") as f:
            f.write(b"the damaged one's log")
        self.assertEqual(self.open().setting("mine"), "kept")

    def test_a_locked_file_isnt_called_damaged(self):
        def locked(path):
            raise sqlite3.OperationalError("database is locked")
        self.copy("tracker-2026-12-20.db")
        with self.assertRaises(sqlite3.OperationalError):
            dataopen.open_store(self.path, self.copies, locked)
        self.assertEqual([n for n in os.listdir(os.path.dirname(self.path)) if "damaged" in n], [])


class UnreadableLists(TempCase):
    """Item 21: a list another program held for a moment was taken for empty and written over."""

    def test_a_damaged_list_is_never_written_over(self):
        s = ccsources.Sources(self.tmp)
        s.link(1, ["a.package"], "https://example.org/a")
        with open(s.path, "w") as f:
            f.write("{half")
        self.assertEqual(s.all(1), {})
        with self.assertRaisesRegex(ValueError, "nothing was changed"):
            s.link(1, ["b.package"], "https://example.org/b")
        s.moved(1, "a.package", "c.package")   # (the file has moved already: only noted in the log)
        with open(s.path) as f:
            self.assertEqual(f.read(), "{half")

    def test_a_list_held_for_a_moment_is_waited_for(self):
        s = ccsources.Sources(self.tmp)
        s.link(1, ["a.package"], "https://example.org/a")
        real, tries = safefile.read_shared, []

        def held(path, limit=-1):
            tries.append(path)
            if len(tries) < 3:
                raise PermissionError(13, "in use", path)
            return real(path, limit)
        with mock.patch.object(safefile, "read_shared", held):
            s.link(1, ["b.package"], "https://example.org/b")
        self.assertEqual(sorted(s.all(1)), ["a.package", "b.package"])

    def test_the_archive_keeps_its_list(self):
        a = modarchive.Archive(self.tmp)
        os.makedirs(a.root)
        index = os.path.join(a.root, "index.json")
        with open(index, "w") as f:
            json.dump({"not": "a list"}, f)
        src = os.path.join(self.tmp, "mod.package")
        with open(src, "wb") as f:
            f.write(b"a mod")
        self.assertEqual(a.list(), [])
        with self.assertRaisesRegex(ValueError, "nothing was changed"):
            a.add(1, src, "mod.package")
        self.assertTrue(os.path.isfile(src), "the mod stays where it was")
        with open(index) as f:
            self.assertEqual(json.load(f), {"not": "a list"})


class StuckHelper(TempCase):
    """Item 22: Python waits for every helper before it exits, a hung one for ever."""

    def test_a_stuck_helper_is_ended(self):
        import concurrent.futures
        import multiprocessing
        pool = concurrent.futures.ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"))
        face3d._POOLS.add(pool)
        pool.submit(time.sleep, 120)
        procs = list(pool._processes.values())
        self.assertTrue(procs)
        face3d.end_helpers()
        for p in procs:
            p.join(20)
            self.assertFalse(p.is_alive())
        self.assertNotIn(pool, face3d._POOLS)


class CoreFaults(TempCase):
    """Items 23 to 28."""

    def stats_row(self, stamp, days, extra=None):
        d = {"pop": {}, "households": 1, "ages": {f"{g:08x}": ["adult", days] for g in range(150)}, "ages_from": db.AGES_FROM, **(extra or {})}
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT OR REPLACE INTO stats VALUES (?,?,?)", ("1~N001", stamp, json.dumps(d)))

    def test_after_a_save_only_its_own_row_is_read(self):
        """Item 23: every row was read again after every save."""
        for n in range(500):
            self.stats_row(1000 + n, 29 - n % 28)
        first = self.store._age_rows("1~N001")
        self.assertEqual(first[3][1].get("00000001"), ("adult", 26))
        self.assertIsNone(first[3][1].get("nobody"))
        self.stats_row(2000, 5)
        real, read = json.loads, []
        with mock.patch.object(db.json, "loads", lambda s, *a, **k: (read.append(1), real(s, *a, **k))[1]):
            rows = self.store._age_rows("1~N001")
        self.assertEqual((len(rows), len(read)), (501, 1))
        self.assertIs(rows[0], first[0])
        self.assertEqual(self.store._days_between(rows[0][1], rows[2][1], ["00000001"]), 2)
        # an earlier row put in or changed (old copies read): everything is read again
        self.stats_row(500, 29)
        self.assertEqual([r[0] for r in self.store._age_rows("1~N001")][:2], [500, 1000])
        self.stats_row(1000, 12, {"skills": 1})
        self.assertEqual(self.store._age_rows("1~N001")[1][1].get("00000001"), ("adult", 12))

    def test_the_chart_reads_only_the_rows_it_shows(self):
        for n in range(1000):
            self.stats_row(1000 + n, 5)
        real, read = json.loads, []
        with mock.patch.object(db.json, "loads", lambda s, *a, **k: (read.append(1), real(s, *a, **k))[1]):
            rows = self.store.stats("1~N001")["rows"]
        self.assertEqual((len(rows), len(read)), (401, 401))
        self.assertEqual((rows[0]["stamp"], rows[-1]["stamp"], "ages" in rows[0]), (1000, 1999, False))

    def test_a_part_that_claims_more_than_it_can_hold_is_refused(self):
        """Item 24: each made room for 16 MB first."""
        import dbpf
        block = b"\x0c\x00\x00\x00\x10\xfb\xff\xff\xff\xe0abcd"
        with mock.patch.object(dbpf, "bytearray", side_effect=AssertionError("room was made for it"), create=True):
            with self.assertRaisesRegex(dbpf.Damaged, "can't hold"):
                dbpf.qfs_decompress(block)

    def test_a_file_dated_ahead_doesnt_stop_the_reading(self):
        """Item 25."""
        hood = make_hood(self.tmp, "N009")
        now = time.time()
        os.utime(os.path.join(hood, "N009_Neighborhood.package"), (now - 500, now - 500))
        os.utime(os.path.join(hood, "Characters"), (now - 400, now - 400))
        extra = os.path.join(hood, "N009_University001.package")
        with open(extra, "wb") as f:
            f.write(b"x")
        os.utime(extra, (now + 9e6, now + 9e6))
        self.assertAlmostEqual(server.hood_stamp(hood), now - 400, delta=2)
        os.utime(os.path.join(hood, "N009_Neighborhood.package"), (now, now))   # the game saves: it's seen
        self.assertAlmostEqual(server.hood_stamp(hood), now, delta=2)

    def test_a_recolour_made_again_gets_a_new_id(self):
        """Item 26."""
        p = face3d.Planner(self.tmp)
        made = os.path.join(self.tmp, "made.package")

        def index(mtime):
            return {"pkgs": ["game.package", made], "cc_from": 1, "sig": [["game.package", 5, 5], [made, 100, mtime], ["", 0, 0]],
                    "tex": {"afhair_txtr": [0, 1, 2, None], "red_txtr": [1, 1, 2, None]}}
        first = index(10)
        p.install.idx = first
        p._index_changed(first)
        game, red = p._tid("h", "afhair"), p._tid("h", "red")
        p._png(red, lambda: (4, 4, 0, b"\1" * 64))
        same = index(10)
        p._index_changed(same)
        self.assertEqual(p._tid("h", "red"), red, "nothing changed: the same id")
        p._index_changed(index(20))
        self.assertNotEqual(p._tid("h", "##0x1c050000!red"), face3d.Planner._tid("h", "##0x1c050000!red"))
        self.assertNotEqual(p._tid("h", "red"), red)
        self.assertRegex(p._tid("h", "red"), r"^[a-z0-9_\-]{1,160}$")
        self.assertEqual(p._tid("h", "afhair"), game)
        self.assertIsNone(p.texture(red))

    def test_numbers_no_file_should_hold(self):
        """Item 28: Python refuses to read a number of thousands of digits, and that got out as an error page."""
        import sims2pack
        import stability
        self.assertEqual(stability._num(" 512 MB"), 512)
        self.assertLess(stability._num("9" * 5000), 10 ** 18)
        with self.assertRaises(sims2pack.Damaged):
            sims2pack.parse_manifest(b'<Sims2Package type="Lot">' + b"<a>" * 5000 + b"</a>" * 5000 + b"</Sims2Package>")
