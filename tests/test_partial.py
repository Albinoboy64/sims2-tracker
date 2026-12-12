"""Audit batch A2.2: a reading that left something out isn't logged as changes (DB1, DB2), putting back a backup
keeps the game's file times and isn't logged as plays or changes (VB1, VB2), the tracker's own half-done folders
aren't read as neighbourhoods (VB5), and a Steam copy added by hand still counts as Steam (GH1)."""
import os
import time
import zipfile

from helpers import TempCase, make_hood

import gamemods
import hoodversions
import server


def sim(**extra):
    s = {"guid": "00000001", "first": "Ann", "last": "Alto", "age": "Adult", "dead": False, "gone": False, "playable": True,
         "household": "Alto", "family_id": 1, "partner": "Bo Alto (Married)", "ltw": "Become a Hall of Famer",
         "asp2": "Knowledge", "expecting": "twins", "memories": [["Got Married", "00000002"]], "aspiration": "Family", "tree": {}}
    s.update(extra)
    return s


class Partial(TempCase):
    def save(self, sims, t, unread=None, lot_saved=100.0, past=None, rels=None, skipped=0):
        fams = [{"id": 1, "name": "Alto", "lot": 10, "funds": 1, "household": True, "members": [s["guid"] for s in sims],
                 "lot_saved": lot_saved, "area": ""}]
        d = {"id": self.home, "stamp": t, "name": "V", "families": fams, "sims": sims, "rels": rels or []}
        if past is not None:
            d["past"] = past
        return self.store.ingest(d, unread=unread, skipped=skipped)

    def logged(self):
        with self.store.lock:
            return [(r["subject"], r["field"]) for r in self.store.conn.execute(
                "SELECT subject, field FROM changes WHERE hood=? AND source='save' ORDER BY id", (self.home,))]

    def test_unread_memories_keep_what_was_stored(self):
        self.save([sim(), sim(guid="00000002", first="Bo")], 1000.0)
        blank = {k: v for k, v in sim().items() if k not in ("memories", "expecting")}
        blank["asp2"] = ""
        self.save([blank, sim(guid="00000002", first="Bo")], 2000.0, unread={"sims": 0, "households": 0, "sections": ["memories, badges and inventories"]})
        self.assertEqual(self.logged(), [], "no false 'secondary aspiration gone' or 'baby born'")
        stored = self.store.hood(self.home)["sims"]
        ann = next(s for s in stored if s["guid"] == "00000001")
        self.assertEqual((ann["asp2"], ann["expecting"], ann["memories"]), ("Knowledge", "twins", [["Got Married", "00000002"]]))
        self.save([sim(memories=[["Got Married", "00000002"], ["First Kiss", "00000002"]]), sim(guid="00000002", first="Bo")], 3000.0)
        self.assertIn(("00000001", "memory"), self.logged(), "memories made in between are still logged")

    def test_an_unread_record_isnt_a_sim_leaving(self):
        self.save([sim(), sim(guid="00000002", first="Bo")], 1000.0)
        self.save([sim(household="", partner="", ltw="")], 2000.0, unread={"sims": 1, "households": 1, "sections": []})
        self.assertEqual(self.logged(), [])
        self.assertFalse(any(s.get("gone") for s in self.store.hood(self.home)["sims"]))

    def test_a_damaged_relationship_record_isnt_logged_as_ended(self):
        """Part 9: a skipped SREL leaves its pair out of the reading; no "ended", then no "started" again."""
        two = [sim(), sim(guid="00000002", first="Bo")]
        best = [["00000001", "00000002", 80, 80, 1 << 5, 0], ["00000002", "00000001", 80, 80, 1 << 5, 0]]
        self.save(two, 1000.0, rels=best)
        self.save(two, 2000.0, rels=best[1:], skipped=1)
        self.save(two, 3000.0, rels=best)
        self.assertEqual(self.logged(), [], "no false 'best friends ended' and 'started' rows")
        self.save(two, 4000.0, rels=best[1:])
        self.assertEqual(self.logged(), [("00000001", "best")], "a real ending in a complete reading is still logged")

    def test_the_story_waits_when_memories_cant_be_read(self):
        self.save([sim()], 1000.0, unread={"sims": 0, "households": 0, "sections": ["memories, badges and inventories"]}, past={})
        self.assertIsNone(self.store.hood_prefs(self.home).get("past_told"))

    def test_a_put_back_backup_is_not_logged_as_changes_or_plays(self):
        self.save([sim(age="Adult")], 1000.0, lot_saved=100.0)
        self.save([sim(age="Elder")], 2000.0, lot_saved=150.0)
        before = len(self.logged())
        with self.store.lock:
            plays = self.store.conn.execute("SELECT COUNT(*) FROM plays").fetchone()[0]
        self.store.mark_restored(self.home)
        self.assertNotIn("restored", self.store.hood(self.home)["prefs"])
        self.save([sim(age="Adult")], 3000.0, lot_saved=4000.0)
        self.assertEqual(len(self.logged()), before, "no 'grew younger'")
        with self.store.lock:
            self.assertEqual(self.store.conn.execute("SELECT COUNT(*) FROM plays").fetchone()[0], plays, "no fake play")
        self.assertIsNone(self.store.setting(f"hood:{self.home}:restored"), "only that one reading")
        self.save([sim(age="Elder")], 5000.0, lot_saved=4000.0)
        self.assertEqual(len(self.logged()), before + 1)

    def test_extracting_a_backup_keeps_file_times(self):
        zp = os.path.join(self.tmp, "b.zip")
        old = (2020, 5, 17, 10, 30, 0)
        with zipfile.ZipFile(zp, "w") as z:
            for n in ("N001/N001_Neighborhood.package", "N001/Lots/N001_Lot1.package"):
                z.writestr(zipfile.ZipInfo(n, old), b"x")
        dst = os.path.join(self.tmp, "out", "N001")
        os.makedirs(os.path.dirname(dst))
        hoodversions.extract_backup(zp, dst)
        want = time.mktime(old + (0, 0, -1))
        self.assertAlmostEqual(os.path.getmtime(os.path.join(dst, "Lots", "N001_Lot1.package")), want, delta=2)

    def test_the_trackers_half_done_folders_arent_neighbourhoods(self):
        make_hood(self.hoods_dir, "N001")
        for leftover in ("N001.moving", "N001.tracker-part"):
            os.makedirs(os.path.join(self.hoods_dir, leftover))
            with open(os.path.join(self.hoods_dir, leftover, "N001_Neighborhood.package"), "wb") as f:
                f.write(b"DBPF")
        w = server.Watcher(self.store, self.data, [])
        self.assertEqual([d[1] for d in w._hood_dirs()], ["N001"])

    def test_a_steam_copy_added_by_hand_is_still_steam(self):
        import discovery
        lc = os.path.join(self.tmp, "Lib", "steamapps", "common", "The Sims 2 Legacy Collection")
        for sub in ("Base", "EP9"):
            os.makedirs(os.path.join(lc, sub, "TSData"))
        was = discovery.added_folders
        discovery.added_folders = lambda: [lc]
        try:
            self.assertEqual(gamemods.install_kind(lc), "legacy-steam")
            elsewhere = os.path.join(self.tmp, "Games", "The Sims 2 Legacy Collection")
            for sub in ("Base", "EP9"):
                os.makedirs(os.path.join(elsewhere, sub, "TSData"))
            discovery.added_folders = lambda: [elsewhere]
            self.assertEqual(gamemods.install_kind(elsewhere), "legacy-added")
        finally:
            discovery.added_folders = was


class DamagedFiles(TempCase):
    """Audit batch A2.5: a cut-short package or compressed block is an error, not zeros (SR1); a wants record that
    can't be read keeps the stored wants (SR3); tables made with a file left out are read again (SR5)."""
    def test_a_cut_short_compressed_block_is_refused(self):
        import dbpf
        from helpers import qfs_literal
        block = qfs_literal(b"Pleasantview " * 10)
        self.assertEqual(dbpf.qfs_decompress(block), b"Pleasantview " * 10)
        for bad in (block[:-5], block[:-1]):
            with self.assertRaises(dbpf.Damaged):
                dbpf.qfs_decompress(bad)
        before_start = bytes.fromhex("00000000" "10fb000003" "0005")   # copy 3 bytes from 6 back, at the start
        with self.assertRaises(ValueError):
            dbpf.qfs_decompress(before_start)
        self.assertEqual(len(dbpf.qfs_decompress(block[:-5], limit=10)) >= 10, True, "a header read stays lenient")
        import struct
        self.assertTrue(issubclass(dbpf.Damaged, (struct.error)) and issubclass(dbpf.Damaged, IndexError))

    def test_a_package_that_points_past_its_end_is_refused(self):
        import dbpf
        from helpers import package
        path = package(os.path.join(self.tmp, "p", "a.package"), [(0x1234, 1, 1, b"x" * 40, False)])
        with open(path, "rb") as f:
            raw = f.read()
        with self.assertRaises(dbpf.Damaged):
            dbpf.Package(path, raw=raw[:-8])
        big = bytearray(raw)
        big[-4:] = (10 ** 6).to_bytes(4, "little")    # the one resource's size: far past the end
        p = dbpf.Package(path, raw=bytes(big))
        with self.assertRaises(dbpf.Damaged):
            p.data(p.entries[0])

    def test_an_unread_wants_record_keeps_the_stored_wants(self):
        Partial.save(self, [sim()], 1000.0)
        Partial.save(self, [sim(ltw="")], 2000.0, unread={"sims": 0, "households": 0, "sections": ["wants and fears of 1 Sim"],
                                                         "wants_of": ["00000001"]})
        self.assertEqual(Partial.logged(self), [])
        self.assertEqual(self.store.hood(self.home)["sims"][0]["ltw"], "Become a Hall of Famer")

    def test_tables_with_a_file_left_out_are_read_again(self):
        import build_tables
        import json
        root = os.path.join(self.tmp, "Game")
        os.makedirs(os.path.join(root, "TSData", "Res", "Objects"))
        with open(os.path.join(root, "TSData", "Res", "Objects", "objects.package"), "wb") as f:
            f.write(b"not a package")
        old = build_tables.HERE
        build_tables.HERE = self.tmp
        try:
            build_tables.scan_wants = lambda path, wants: wants.update(x={"name": "Kiss", "folder": ""}) or 1
            os.makedirs(os.path.join(root, "TSData", "Res", "Wants"))
            open(os.path.join(root, "TSData", "Res", "Wants", "Wants.package"), "wb").close()
            self.assertTrue(build_tables.build([root], say=lambda m: None))
        finally:
            build_tables.HERE = old
            import importlib
            importlib.reload(build_tables)
        with open(os.path.join(self.tmp, "careers.json"), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["_skipped"]), 1)
        import sims2data
        was = sims2data.TABLES_SKIPPED
        try:
            sims2data.TABLES_SKIPPED = ["x"]
            self.assertIs(server.Watcher._tables_partial(), os.path.getmtime(os.path.join(server.HERE, "careers.json")) < time.time() - 86400)
            sims2data.TABLES_SKIPPED = []
            self.assertFalse(server.Watcher._tables_partial())
        finally:
            sims2data.TABLES_SKIPPED = was


class AreaCacheTests(TempCase):
    def test_the_area_cache_has_a_limit(self):
        """Audit D10: the area cache grew with every area file ever read."""
        import sims2data
        was = dict(sims2data._AREA_CACHE)
        try:
            sims2data._AREA_CACHE.clear()
            for i in range(sims2data.AREA_CACHE_MAX + 50):
                with sims2data._AREA_LOCK:
                    sims2data._AREA_CACHE[f"p{i}"] = ((0, 0), set(), "", {})
            real = sims2data.Package
            sims2data.Package = lambda path: None
            real_lots, real_name = sims2data.lot_records, sims2data.neighborhood_name
            sims2data.lot_records, sims2data.neighborhood_name = (lambda p: []), (lambda p: "x")
            try:
                sims2data._area_info(__file__)
            finally:
                sims2data.Package, sims2data.lot_records, sims2data.neighborhood_name = real, real_lots, real_name
            self.assertEqual(len(sims2data._AREA_CACHE), sims2data.AREA_CACHE_MAX)
            self.assertIn(__file__, sims2data._AREA_CACHE, "the newest is kept")
            self.assertNotIn("p0", sims2data._AREA_CACHE, "the oldest went first")
        finally:
            sims2data._AREA_CACHE.clear()
            sims2data._AREA_CACHE.update(was)


class Database(TempCase):
    """Audit batch A2.5: migrations run once per database (D7); compacting needs room for a full copy (D4)."""
    def test_migrations_run_once(self):
        import db
        path = os.path.join(self.tmp, "m.db")
        first = db.Store(path)
        self.assertEqual(first.conn.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)
        first.conn.close()
        was = db.Store._migrate
        db.Store._migrate = lambda self: (_ for _ in ()).throw(AssertionError("ran again"))
        try:
            db.Store(path).conn.close()
        finally:
            db.Store._migrate = was

    def test_an_older_database_gets_its_columns(self):
        import db
        import sqlite3
        path = os.path.join(self.tmp, "old.db")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE changes (id INTEGER PRIMARY KEY AUTOINCREMENT, hood TEXT, subject TEXT, stamp REAL, field TEXT, old TEXT, new TEXT, source TEXT)")
        c.commit()
        c.close()
        s = db.Store(path)
        self.addCleanup(s.conn.close)   # (Part 9: an open database kept its temp folder from being removed)
        self.assertIn("offscreen", {r["name"] for r in s.conn.execute("PRAGMA table_info(changes)")})

    def test_every_neighbourhood_table_is_versioned(self):
        import db
        tables = [r[0] for r in self.store.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        loose = [t for t in tables if "hood" in {r[1] for r in self.store.conn.execute(f"PRAGMA table_info({t})")}
                 and t not in db.VERSIONED_TABLES]
        self.assertEqual(loose, [], "a table with a hood column must move, copy and delete with its neighbourhood")

    def test_compacting_waits_for_room(self):
        import collections
        import db
        was = db.shutil.disk_usage
        db.shutil.disk_usage = lambda p: collections.namedtuple("u", "total used free")(10, 10, 1000)
        try:
            self.assertFalse(self.store.compact())
        finally:
            db.shutil.disk_usage = was
        self.assertTrue(self.store.compact())


class Spreadsheet(TempCase):
    def test_a_quote_in_a_neighbourhood_name_keeps_the_workbook_valid(self):
        """Audit FE5: the sheet name is an XML attribute, so its quotes must be escaped."""
        import io
        import xml.etree.ElementTree as ET
        import xlsx
        z = zipfile.ZipFile(io.BytesIO(xlsx.write_workbook([('The "Old" Town', [["x"]], None)])))
        names = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).iter(
            "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheet")]
        self.assertEqual(names, ['The "Old" Town'])
