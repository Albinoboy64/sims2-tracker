"""Backups: making them, clearing out old ones, and never losing the last good copy."""
import os
import time
import unittest

from helpers import TempCase, make_hood

import savebackup


class BackupTests(TempCase):
    def setUp(self):
        super().setUp()
        self.hood = make_hood(self.hoods_dir, self.CODE)
        self.folder = savebackup.folder_for(self.data, self.home)

    def backup(self, keep=1, check=None):
        name = savebackup.make_backup(self.hood, self.data, self.home, "Pleasantview", keep=keep, check=check)
        # Backups made in the same second need distinct times for "newest first": each one is moved
        # into the past once made (in order), so the next new one is always the newest.
        t = time.time() - 10_000 + len(os.listdir(self.folder))
        os.utime(os.path.join(self.folder, name), (t, t))
        return name

    def names(self):
        return sorted(b["name"] for b in savebackup.list_backups(self.data, self.home))

    def test_a_cut_short_second_copy_is_tidied_next_time(self):
        """Audit S7: a .part left in the second backup folder by a crash or a pulled-out drive stayed for good."""
        copy_root = os.path.join(self.tmp, "usb")
        name = self.backup()
        dest = savebackup.copy_folder_for(copy_root, self.home)
        os.makedirs(dest)
        with open(os.path.join(dest, "Old 2026-01-01 10.00.zip.part"), "wb") as f:
            f.write(b"half")
        savebackup.copy_out(os.path.join(self.folder, name), copy_root, self.home)
        self.assertEqual(os.listdir(dest), [name])

    def test_too_many_safety_backups_go_to_the_recycle_bin(self):
        import hoodversions
        for i in range(5):
            p = os.path.join(self.folder, f"Pleasantview 2026-01-0{i + 1} 10.00{savebackup.KEPT_MARK}.zip")
            os.makedirs(self.folder, exist_ok=True)
            with open(p, "wb") as f:
                f.write(b"PK")
            os.utime(p, (1000 + i, 1000 + i))
        gone = []
        real, hoodversions.recycle = hoodversions.recycle, gone.append
        try:
            savebackup._trim_safety(self.data, self.home)
        finally:
            hoodversions.recycle = real
        self.assertEqual(len(gone), 5 - savebackup.SAFETY_KEEP)
        self.assertTrue(all("01-01" in g or "01-02" in g for g in gone), "the oldest go first")

    def test_reading_a_backup_finds_the_neighbourhood_whatever_comes_first(self):
        """A zip whose first entry is a readme still reads the neighbourhood folder."""
        import zipfile
        import sims2data
        z = os.path.join(self.tmp, "b.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("readme.txt", "hi")
            f.writestr("N001/N001_Neighborhood.package", b"DBPF")
            f.writestr("N001/Characters/N001_User00001.package", b"DBPF")
        seen = []
        real, sims2data.load_neighborhood = sims2data.load_neighborhood, lambda folder, **k: seen.append(sorted(os.listdir(folder))) or {"sims": []}
        try:
            savebackup.read_backup(z, self.tmp)
        finally:
            sims2data.load_neighborhood = real
        self.assertEqual(seen, [["Characters", "N001_Neighborhood.package"]])

    def test_the_usual_choice_keeps_three_and_one_a_week(self):
        """7.56: the newest 3 backups, and one in each of the 4 calendar weeks before (it kept only 1 before). Applied
        after every backup, as the tracker does: weeks counted back from the newest backup moved each time, so the
        final review found the weekly ones were always cleared out first."""
        day = 86400
        for step, want in ((1, ["99", "98", "97", "96", "90", "83", "76"]), (7, ["98", "91", "84", "77", "70", "63"])):
            have = []
            for d in range(0, 100, step):
                have = savebackup.keep_backups([{"name": str(d), "made": d * day + 3600}] + have, "auto")
            self.assertEqual([b["name"] for b in have], want, f"a backup every {step} day(s)")
        backups = [{"name": str(i), "made": 1000 * day - i * day} for i in range(10)]
        self.assertEqual(len(savebackup.keep_backups(backups, 2)), 2)
        self.assertEqual(savebackup.KEEP_DEFAULT, "auto")

    def test_the_daily_data_copies_keep_one_a_week_too(self):
        """The same flaw in the tracker's own daily data copies (found in the 7.56 review): fixed the same way."""
        import datetime
        import db
        names = []
        for d in range(100):
            names = db.keep_copies(names + ["tracker-%s.db" % (datetime.date(2026, 1, 1) + datetime.timedelta(d)).isoformat()])
        self.assertEqual(len(names), 7)
        self.assertLessEqual(names[0], "tracker-2026-03-21.db", "goes back about three weeks or more")

    def test_moving_owner_data_keeps_what_was_typed_later(self):
        """Review after 7.56: on a clash, the version's older note or goal stayed and the one typed after the crash
        was then deleted with the reading it belonged to."""
        st = self.store
        st.conn.execute("INSERT INTO notes VALUES ('shelf', 'sim1', 'text', 'older')")
        st.conn.execute("INSERT INTO notes VALUES ('home', 'sim1', 'text', 'typed later')")
        st.conn.execute("INSERT INTO notes VALUES ('home', 'sim2', 'text', 'new one')")
        st.conn.execute("INSERT INTO goals VALUES ('shelf', 'g1', 'Old goal', '{}', 1, NULL)")
        st.conn.execute("INSERT INTO goals VALUES ('home', 'g1', 'New goal', '{}', 2, NULL)")
        st.move_owner_data("home", "shelf")
        notes = dict(st.conn.execute("SELECT key, value FROM notes WHERE hood='shelf'").fetchall())
        self.assertEqual(notes, {"sim1": "typed later", "sim2": "new one"})
        self.assertEqual(st.conn.execute("SELECT title FROM goals WHERE hood='shelf'").fetchone()[0], "New goal")
        self.assertEqual(st.conn.execute("SELECT COUNT(*) FROM notes WHERE hood='home'").fetchone()[0], 0)

    def test_old_backups_go_to_the_recycle_bin(self):
        import hoodversions
        gone = []
        real, hoodversions.recycle = hoodversions.recycle, lambda p, **k: (gone.append(os.path.basename(p)), os.remove(p))
        try:
            first = self.backup()
            self.backup()
        finally:
            hoodversions.recycle = real
        self.assertEqual(gone, [first])

    def test_save_files_are_read_shared(self):
        """Audit 7.56: the backup read each save file the way zipfile opens it, which stops the game deleting or
        renaming that file meanwhile ("Back up anyway" runs with the game open). It reads them shared now, and a
        file renamed while it's held open doesn't fail."""
        import safefile
        seen, real = [], safefile.open_shared

        mine = os.path.join(os.path.abspath(self.hood), "")

        def spy(p, *a, **k):
            f = real(p, *a, **k)
            if not os.path.abspath(p).startswith(mine):   # (another test's thread, still reading the real game: never rename that)
                return f
            seen.append(os.path.basename(p))
            if len(seen) == 1:   # the game renames the file being read, and puts it back
                os.replace(p, p + ".x")
                os.replace(p + ".x", p)
            return f
        safefile.open_shared = spy
        try:
            name = self.backup()
        finally:
            safefile.open_shared = real
        self.assertTrue(seen and name)
        import face3d
        pkg = next(os.path.join(dp, f) for dp, _, fs in os.walk(self.hood) for f in fs if f.endswith(".package"))
        safefile.open_shared = lambda p: seen.append("face3d") or real(p)
        try:
            face3d._package_index(pkg)
        finally:
            safefile.open_shared = real
        self.assertIn("face3d", seen)

    def test_progress_rises_to_the_end_and_the_save_is_only_read(self):
        """Part 8, P12: Back up now shows how far it has got. make_backup reports the bytes zipped so far after each
        file, percent() turns that into 0-99 (never past the end if a file grows), and the save itself isn't touched."""
        with open(os.path.join(self.hood, "Characters", "big.bin"), "wb") as f:
            f.write(os.urandom(300_000))
        before = {}
        for dirpath, _, files in os.walk(self.hood):
            for name in files:
                p = os.path.join(dirpath, name)
                with open(p, "rb") as f:
                    before[p] = (os.stat(p).st_mtime_ns, f.read())
        seen = []
        savebackup.make_backup(self.hood, self.data, self.home, "Pleasantview", progress=lambda done, total: seen.append((done, total)))
        self.assertEqual(len(seen), len(before))   # once per file
        self.assertEqual([d for d, _ in seen], sorted(d for d, _ in seen))
        self.assertEqual(seen[-1][0], seen[-1][1])   # every byte counted by the end
        pcts = [savebackup.percent(d, t) for d, t in seen]
        self.assertEqual(pcts, sorted(pcts))
        self.assertEqual(pcts[-1], 99)
        self.assertEqual(savebackup.percent(150, 100), 99)
        self.assertEqual(savebackup.percent(5, 0), 0)
        after = {}
        for dirpath, _, files in os.walk(self.hood):
            for name in files:
                p = os.path.join(dirpath, name)
                with open(p, "rb") as f:
                    after[p] = (os.stat(p).st_mtime_ns, f.read())
        self.assertEqual(after, before)

    def test_keeps_only_the_newest(self):
        self.backup()
        newest = self.backup()
        self.assertEqual(self.names(), [newest])

    def test_keep_more(self):
        a = self.backup(keep=2)
        b = self.backup(keep=2)
        c = self.backup(keep=2)
        self.assertEqual(self.names(), sorted([b, c]))
        self.assertNotIn(a, self.names())

    def test_backup_before_a_restore_is_never_cleared(self):
        safety = savebackup.make_backup(self.hood, self.data, self.home, "Pleasantview (before restoring)", keep=10 ** 6)
        os.utime(os.path.join(self.folder, safety), (1, 1))
        self.backup()
        newest = self.backup()
        self.assertEqual(self.names(), sorted([safety, newest]))

    def test_older_backup_kept_when_something_went_missing(self):
        first = self.backup()
        seen = []

        def check(prev):
            seen.append(os.path.basename(prev))
            return "2 Sims"
        newest = self.backup(check=check)
        self.assertEqual(seen, [first])
        kept = first[:-4] + savebackup.KEPT_MARK + ".zip"
        self.assertEqual(self.names(), sorted([kept, newest]))
        self.assertTrue(savebackup.is_kept(kept) and savebackup.is_safety(kept))
        # a later, healthy backup still doesn't clear out the kept one
        third = self.backup(check=lambda prev: None)
        self.assertEqual(self.names(), sorted([kept, third]))

    def test_a_check_that_fails_never_stops_the_backup(self):
        first = self.backup()

        def broken(prev):
            raise RuntimeError("could not read it")
        newest = self.backup(check=broken)
        # v6.15: a check that can't run keeps the older backup too, just in case
        self.assertEqual(self.names(), sorted([first[:-4] + savebackup.KEPT_MARK + ".zip", newest]))

    def test_check_only_asked_when_something_would_be_cleared(self):
        calls = []
        self.backup(keep=3, check=lambda p: calls.append(p))
        self.backup(keep=3, check=lambda p: calls.append(p))
        self.assertEqual(calls, [])

    def test_second_copy_keeps_the_safety_backups(self):
        copy_root = os.path.join(self.tmp, "usb")
        os.makedirs(copy_root)
        safety = savebackup.make_backup(self.hood, self.data, self.home, "P (before restoring)", keep=10 ** 6)
        savebackup.copy_out(os.path.join(self.folder, safety), copy_root, self.home, keep=1)
        for _ in range(2):
            name = self.backup()
            savebackup.copy_out(os.path.join(self.folder, name), copy_root, self.home, keep=1)
        there = sorted(os.listdir(savebackup.copy_folder_for(copy_root, self.home)))
        self.assertEqual(len(there), 2)
        self.assertIn(safety, there)

    def read_as(self, result):
        """sims2data.load_neighborhood stood in for (a made-up neighbourhood has no real save to read); the folders it
        was asked to read are noted."""
        import sims2data
        seen = []

        def fake(folder, **k):
            seen.append((folder, sorted(os.listdir(folder))))
            if isinstance(result, Exception):
                raise result
            return result
        real, sims2data.load_neighborhood = sims2data.load_neighborhood, fake
        self.addCleanup(setattr, sims2data, "load_neighborhood", real)
        return seen

    def test_a_backup_is_proved_to_restore_in_a_scratch_folder(self):
        """(Phase 7) The backup check unpacks a backup the way Restore does, somewhere of the tracker's own, reads it,
        and leaves nothing behind; the game's folder isn't touched."""
        import zipfile
        name = self.backup()
        zp = os.path.join(self.folder, name)
        before = {f: os.path.getmtime(os.path.join(dp, f)) for dp, _, fs in os.walk(self.hood) for f in fs}
        seen = self.read_as({"sims": [{"guid": "0000a001"}]})
        self.assertEqual(savebackup.restore_check(zp, self.data), (True, ""))
        [(folder, inside)] = seen
        self.assertTrue(folder.startswith(os.path.join(self.data, "_restore-check")), folder)
        self.assertEqual(inside, ["Characters", f"{self.CODE}_Neighborhood.package"])
        self.assertFalse(os.path.exists(os.path.join(self.data, "_restore-check")), "the scratch folder goes")
        self.assertEqual(before, {f: os.path.getmtime(os.path.join(dp, f)) for dp, _, fs in os.walk(self.hood) for f in fs})

        self.read_as({"sims": []})
        self.assertEqual(savebackup.restore_check(zp, self.data), (False, "no Sims could be read from it"))
        self.read_as(ValueError("not a save"))
        self.assertEqual(savebackup.restore_check(zp, self.data), (False, "its neighbourhood couldn't be read"))
        self.assertFalse(os.path.exists(os.path.join(self.data, "_restore-check")))

        self.read_as({"sims": [{"guid": "0000a001"}]})
        with open(zp, "rb") as f:
            whole = f.read()
        cut = os.path.join(self.tmp, "cut.zip")
        with open(cut, "wb") as f:
            f.write(whole[:len(whole) // 2])
        self.assertEqual(savebackup.restore_check(cut, self.data), (False, "the file is damaged"))
        with zipfile.ZipFile(cut, "w", zipfile.ZIP_STORED) as z:   # a file inside changed: its checksum no longer matches
            z.writestr(f"{self.CODE}/{self.CODE}_Neighborhood.package", b"pretend neighborhood")
        with open(cut, "rb") as f:
            flipped = bytearray(f.read())
        flipped[flipped.index(b"pretend")] ^= 0xFF
        with open(cut, "wb") as f:
            f.write(bytes(flipped))
        ok, why = savebackup.restore_check(cut, self.data)
        self.assertEqual((ok, why), (False, "the file is damaged"))
        two = os.path.join(self.tmp, "two.zip")
        with zipfile.ZipFile(two, "w") as z:
            z.writestr("N001/N001_Neighborhood.package", b"x")
            z.writestr("N002/N002_Neighborhood.package", b"x")
        self.assertEqual(savebackup.restore_check(two, self.data), (False, "it doesn't hold one neighbourhood folder"))
        notahood = os.path.join(self.tmp, "nh.zip")
        with zipfile.ZipFile(notahood, "w") as z:
            z.writestr("N001/readme.txt", b"x")
        ok, why = savebackup.restore_check(notahood, self.data)
        self.assertEqual(ok, False)
        self.assertIn("Restore would refuse it", why)

        # what isn't the backup's fault is tried again later, not counted against it
        self.assertEqual(savebackup.restore_check(os.path.join(self.tmp, "gone.zip"), self.data)[0], None)
        real = savebackup.free_space
        savebackup.free_space = lambda p: 0
        try:
            ok, why = savebackup.restore_check(zp, self.data)
        finally:
            savebackup.free_space = real
        self.assertEqual(ok, None)
        self.assertIn("free disk space", why)

    def test_the_weekly_backup_check(self):
        """(Phase 7) The watcher checks the neighbourhood's newest backup about once a week, keeps the result for Look
        after, tries a newer backup at once after one failed, and does nothing while the game runs."""
        import server
        w = server.Watcher(self.store, self.data, [])
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Pleasantview", "families": [], "sims": [], "rels": []})
        self.assertIsNone(w.restore_check_one(), "no backups yet")
        first = self.backup()
        self.read_as({"sims": [{"guid": "0000a001"}]})
        w.game_running = True
        self.assertIsNone(w.restore_check_one())
        w.game_running = False
        now = time.time()
        self.assertEqual(w.restore_check_one(now), self.home)
        self.assertEqual(self.store.setting("restore_check:" + self.home), {"name": first, "at": now, "ok": True, "why": ""})
        self.assertIsNone(w.restore_check_one(now + 86400), "checked this week")
        self.assertEqual(w.restore_check_one(now + savebackup.CHECK_EVERY + 1), self.home, "a week on, again")
        self.read_as(ValueError("not a save"))
        later = now + 3 * savebackup.CHECK_EVERY
        self.assertEqual(w.restore_check_one(later), self.home)
        self.assertEqual(self.store.setting("restore_check:" + self.home)["ok"], False)
        self.assertIsNone(w.restore_check_one(later + 60), "the same backup isn't tried again straight away")
        self.read_as({"sims": [{"guid": "0000a001"}]})
        second = self.backup(keep=5)
        os.utime(os.path.join(self.folder, second), (time.time(), time.time()))
        self.assertEqual(w.restore_check_one(later + 120), self.home, "a newer backup is tried at once")
        self.assertEqual(self.store.setting("restore_check:" + self.home)["name"], second)
        self.assertTrue(self.store.setting("restore_check:" + self.home)["ok"])

    def test_empty_folder_is_refused(self):
        empty = os.path.join(self.hoods_dir, "N002")
        os.makedirs(empty)
        with self.assertRaises(ValueError):
            savebackup.make_backup(empty, self.data, "1~N002", "Empty")


if __name__ == "__main__":
    unittest.main()


class DataCopiesTests(unittest.TestCase):
    """v6.47: the daily copies of the tracker's own data: recent days, then one a week for a month."""

    def test_recent_days_then_weekly(self):
        import db
        names = ["tracker-2026-%02d-%02d.db" % (m, d) for m in (10, 11) for d in range(1, 31)] + ["tracker-2026-12-01.db"]
        got = db.keep_copies(names)
        self.assertEqual(got[-3:], ["tracker-2026-11-29.db", "tracker-2026-11-30.db", "tracker-2026-12-01.db"])
        self.assertLessEqual(len(got), 7)
        self.assertEqual(got[0], "tracker-2026-11-07.db", "about a month back (by calendar week since 7.56)")
        self.assertEqual(db.keep_copies(names, 3), got[-3:])
        self.assertEqual(db.keep_copies(["tracker-2026-12-01.db"]), ["tracker-2026-12-01.db"])

    def test_gaps_when_not_played_every_day(self):
        import db
        names = ["tracker-2026-09-01.db", "tracker-2026-11-01.db", "tracker-2026-11-20.db", "tracker-2026-12-01.db"]
        self.assertEqual(db.keep_copies(names), ["tracker-2026-11-01.db", "tracker-2026-11-20.db", "tracker-2026-12-01.db"])


class FolderNames(TempCase):
    """Audit WC1 (7.15): two neighbourhood folders whose names differ only in characters a backup folder name can't
    hold ("Ä001" and "Ö001", "N 001" and "N-001") shared one backup folder before, and keeping the newest could then
    delete the other one's backups."""

    def zip_in(self, folder, name, t):
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
        with open(path, "wb") as f:
            f.write(b"PK")
        os.utime(path, (t, t))
        return path

    def test_every_neighbourhood_gets_its_own_folder_and_plain_names_keep_theirs(self):
        self.assertEqual(savebackup.folder_name("1~N001"), "1-N001", "unchanged for plain folder names")
        self.assertEqual(savebackup.folder_name("shelf~20261203-101500-ab12"), "shelf-20261203-101500-ab12")
        keys = ["1~Ä001", "1~Ö001", "1~N 001", "1~N-001", "1~N_001", "2~Ä001"]
        names = [savebackup.folder_name(k) for k in keys]
        self.assertEqual(len(set(names)), len(keys), names)
        self.assertTrue(savebackup.folder_name("1~Ä001").startswith("1--001-"))
        self.assertEqual(savebackup.copy_folder_for("X:\\usb", "1~Ä001"),
                         os.path.join("X:\\usb", savebackup.COPY_NAME, savebackup.folder_name("1~Ä001")))

    def test_an_old_folder_moves_to_its_new_name_once(self):
        root = os.path.join(self.data, savebackup.ROOT_NAME)
        old = self.zip_in(os.path.join(root, "1--001"), "Ä 2026-12-01 10.00.zip", 1000)
        self.assertEqual(savebackup.migrate_names(root, ["1~Ä001", "1~N001"]), 1)
        self.assertFalse(os.path.exists(old))
        self.assertEqual([b["name"] for b in savebackup.list_backups(self.data, "1~Ä001")], ["Ä 2026-12-01 10.00.zip"])
        self.assertEqual(savebackup.migrate_names(root, ["1~Ä001", "1~N001"]), 0, "only once")

    def test_a_folder_two_neighbourhoods_shared_is_read_by_both_and_cleared_by_neither(self):
        root = os.path.join(self.data, savebackup.ROOT_NAME)
        shared = os.path.join(root, "1--001")
        self.zip_in(shared, "Ä 2026-12-01 10.00.zip", 1000)
        self.zip_in(shared, "Ö 2026-12-01 11.00.zip", 2000)
        self.assertEqual(savebackup.migrate_names(root, ["1~Ä001", "1~Ö001"]), 0)
        self.assertTrue(savebackup.is_shared(shared))
        for key in ("1~Ä001", "1~Ö001"):
            got = savebackup.list_backups(self.data, key)
            self.assertEqual(sorted(b["name"] for b in got), ["Ä 2026-12-01 10.00.zip", "Ö 2026-12-01 11.00.zip"])
            self.assertTrue(all(b.get("shared") for b in got))
            self.assertEqual(savebackup.backup_path(self.data, key, "Ö 2026-12-01 11.00.zip"), os.path.join(shared, "Ö 2026-12-01 11.00.zip"))
            self.assertEqual(savebackup.list_backups(self.data, key, own_only=True), [])
        # a new backup of either goes in its own folder and clears out only its own older ones
        hood = make_hood(self.hoods_dir, "N001")
        for _ in range(2):
            name = savebackup.make_backup(hood, self.data, "1~Ö001", "Ö", keep=1)
            t = time.time() - 5000 + len(os.listdir(savebackup.folder_for(self.data, "1~Ö001")))
            os.utime(os.path.join(savebackup.folder_for(self.data, "1~Ö001"), name), (t, t))
        self.assertEqual(len(savebackup.list_backups(self.data, "1~Ö001", own_only=True)), 1)
        self.assertEqual(sorted(e for e in os.listdir(shared) if e.endswith(".zip")), ["Ä 2026-12-01 10.00.zip", "Ö 2026-12-01 11.00.zip"],
                         "nothing in the shared folder is cleared out")

    def test_a_plain_name_that_shared_its_folder_never_clears_it_out(self):
        """'N-001' kept its folder name, but 'N 001' used the same one before 7.15."""
        root = os.path.join(self.data, savebackup.ROOT_NAME)
        shared = os.path.join(root, "1-N-001")
        self.zip_in(shared, "Other 2026-12-01 10.00.zip", 1000)
        savebackup.migrate_names(root, ["1~N-001", "1~N 001"])
        self.assertTrue(savebackup.is_shared(shared))
        self.assertEqual(savebackup.folder_for(self.data, "1~N-001"), shared, "the plain name keeps its folder")
        hood = make_hood(self.hoods_dir, "N001")
        for _ in range(3):
            name = savebackup.make_backup(hood, self.data, "1~N-001", "Plain", keep=1)
            t = time.time() - 5000 + len(os.listdir(shared))
            os.utime(os.path.join(shared, name), (t, t))
        self.assertIn("Other 2026-12-01 10.00.zip", os.listdir(shared), "the other neighbourhood's backup is never cleared out")
        self.assertEqual(len([n for n in os.listdir(shared) if n.endswith(".zip")]), 4)

    def test_the_second_backup_drive_follows(self):
        copy_root = os.path.join(self.tmp, "usb", savebackup.COPY_NAME)
        old = self.zip_in(os.path.join(copy_root, "1--001"), "Ä 2026-12-01 10.00.zip", 1000)
        self.assertEqual(savebackup.migrate_names(copy_root, ["1~Ä001"]), 1)
        self.assertTrue(os.path.isfile(os.path.join(copy_root, savebackup.folder_name("1~Ä001"), os.path.basename(old))))
