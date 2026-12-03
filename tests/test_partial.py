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
    def save(self, sims, t, unread=None, lot_saved=100.0, past=None):
        fams = [{"id": 1, "name": "Alto", "lot": 10, "funds": 1, "household": True, "members": [s["guid"] for s in sims],
                 "lot_saved": lot_saved, "area": ""}]
        d = {"id": self.home, "stamp": t, "name": "V", "families": fams, "sims": sims, "rels": []}
        if past is not None:
            d["past"] = past
        return self.store.ingest(d, unread=unread)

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
