"""Faults found while checking 8.50 and in the game sitting of 23 Dec 2026 (the master plan's stage 3). Made-up files in
temporary folders only."""
import os
import shutil
import time
import unittest
from unittest import mock

from helpers import TempCase, bhav, make_hood, package, wait_for  # first: it puts the tracker's folder on the path

import ccscan
import ccsources
import dataopen
import db
import hoodversions
import modchanges
import server
import sims2data
import test_ccsources
import test_health
import test_map
from test_versions import VersionBase

try:
    import test_skins
    from studio import recolour, skins
except ImportError:
    skins = None

T = ccscan.T


class BigPools(TempCase):
    """145: the game's townie pools hold more than 64 Sims (128 and 191 seen), and the rest had no household."""

    def read(self, members, count=None):
        d = bytearray(test_health.fami(members) + bytes(12))
        if count is not None:
            d[0x20:0x24] = count.to_bytes(4, "little")
        path = os.path.join(self.tmp, "N009", "N009_Neighborhood.package")
        package(path, [(sims2data.T_FAMI, 0xFFFFFFFF, 0x7FFF, bytes(d), False)]
                + [(sims2data.T_SDSC, 0xFFFFFFFF, k + 1, test_map.sdsc(g), False) for k, g in enumerate(members)])
        with mock.patch.object(sims2data, "life_stage", lambda d, ver: "Adult"):
            return sims2data.load_neighborhood(os.path.dirname(path))

    def test_every_member_counts(self):
        members = [0x1000 + k for k in range(130)]
        got = self.read(members)
        self.assertEqual({s["family_id"] for s in got["sims"]}, {0x7FFF})

    def test_a_count_past_the_records_end_reads_only_whats_there(self):
        got = self.read([0x1000 + k for k in range(3)], 0xFFFFFFF0)
        self.assertEqual(len(got["sims"]), 3)


class OddAlbum(TempCase):
    """147: one album whose household number the tracker's data can't hold lost every picture."""

    def test_the_others_pictures_are_kept(self):
        folder = os.path.join(self.tmp, "N001", "Storytelling")
        os.makedirs(folder)
        for n, fam in enumerate(("5", "99999999999999999999999", "\u00b2")):
            with open(os.path.join(folder, f"snapshot_0000000{n}_00000001.jpg"), "wb") as f:
                f.write(b"\xff\xd8\xff")
            with open(os.path.join(folder, f"webentry_{n}.xml"), "w", encoding="utf-8") as f:
                f.write(f"<Albums><Album><FamilyId>{fam}</FamilyId><Entry><Snapshot>snapshot_0000000{n}_00000001.jpg</Snapshot></Entry></Album></Albums>")
        pics = sims2data.storytelling(os.path.dirname(folder))
        self.assertEqual(self.store.add_pictures(self.home, pics), 3)
        self.assertEqual([r[0] for r in self.store.conn.execute("SELECT family FROM pictures ORDER BY name")], [5, 0, 0])


class MissedDownload(test_ccsources.UpdateRouteTests):
    """146: one installed download marked the whole page as had, so one that failed was never offered again."""

    def test_a_download_that_couldnt_be_unpacked_is_offered_again(self):
        rel, desk = os.path.join("Hacks", "sofa.package"), os.path.join("Hacks", "desk.package")
        package(os.path.join(self.dl, desk), [(T["BHAV"], 0x7FD46CD0, 0x30, bhav("Old desk"), False)])
        self.page = test_ccsources.page_html("Set", [(1001, 500, "Sofa.zip"), (1002, 500, "Desk.zip")])
        self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "link", "files": [rel, desk], "url": "https://modthesims.info/d/289442"})
        self.page = test_ccsources.page_html("Set", [(1001, 900, "Sofa.zip"), (1002, 900, "Desk.zip")])
        good = self.zip
        ccsources._get = lambda url, limit=0: (b"half a zip" if "1002" in url else good) if "getfile.php" in url else self.page
        self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "pages": [289442]})
        job = self.ready()
        self.assertEqual((job["state"], len(job["skipped"])), ("ready", 1), job)
        self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "install"})[1]["installed"], [rel])
        found = self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "check"})[1]["updates"]
        self.assertEqual([u["page"] for u in found], [289442], "the desk is still to get")
        known = self.httpd.app.sources.all(self.inst)[rel]["known"]
        self.assertEqual(known, {"1001": 900, "1002": 500}, "and the sofa isn't offered again")


for _name in dir(test_ccsources.UpdateRouteTests):   # (its set-up is wanted here, not its tests a second time)
    if _name.startswith("test_"):
        setattr(MissedDownload, _name, None)


class CloseAfterALongRead(TempCase):
    """307: a long first reading looked like the PC sleeping, which counted as a window's request and called off the close."""

    def test_it_still_closes(self):
        import test_recovery
        setup = next(c.quit_setup for c in vars(test_recovery).values() if hasattr(c, "quit_setup"))
        w, app, stops = setup(self)
        w.idle_limit, w.last_contact = 300, time.time() - 400
        w._hk_idle(time.time() - 100)      # no window for 300 seconds: it asks to close
        self.assertTrue(app.quitting)
        w.backing_up = self.home           # and waits for this
        time.sleep(1.2)
        w._hk_idle(time.time() + 2)        # the next look is late: the reading took all that time
        w.backing_up = None
        wait_for(lambda: stops or not app.quitting, "the tracker to close")
        self.assertEqual((stops, app.quitting), ([1], True))


class EmptyData(TempCase):
    """305: an empty tracker.db was opened as a new one without a word, and its daily copies pushed the good ones out."""

    def setUp(self):
        super().setUp()
        self.path = os.path.join(self.tmp, "own", "tracker.db")
        self.copies = os.path.join(self.tmp, "own", "backups")
        os.makedirs(self.copies)

    def open(self):
        s = dataopen.open_store(self.path, self.copies, db.Store)
        self.addCleanup(s.conn.close)
        return s

    def good_copy(self, name):
        s = db.Store(os.path.join(self.copies, name))
        s.ingest({"id": "1~N001", "stamp": 1.0, "name": "Pleasantview", "families": [], "sims": [], "rels": []})
        s.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        s.conn.close()

    def test_a_good_daily_copy_takes_an_empty_files_place(self):
        self.good_copy("tracker-2026-12-20.db")
        open(self.path, "wb").close()
        s = self.open()
        self.assertEqual(s.hood_summary("1~N001")["name"], "Pleasantview")
        self.assertEqual(s.setting("data_put_back")["from"], "2026-12-20")

    def test_an_empty_file_without_copies_is_a_first_start(self):
        open(self.path, "wb").close()
        self.assertIsNone(self.open().setting("data_put_back"))

    def test_copies_of_nothing_never_push_out_good_ones(self):
        good = [f"tracker-2026-11-{d:02d}.db" for d in range(1, 9)]
        for n in good:
            self.good_copy(n)
        s = db.Store(self.path)
        self.addCleanup(s.conn.close)
        s.backup(self.copies)
        self.assertTrue(set(good) <= set(os.listdir(self.copies)), sorted(os.listdir(self.copies)))

    def test_only_the_newest_damaged_files_are_kept(self):
        """311: each is as big as the tracker's data, and none was ever removed."""
        own = os.path.dirname(self.path)
        for d in ("01", "02", "03"):
            open(os.path.join(own, f"tracker-damaged-2026-11-{d}-101010.db"), "wb").close()
        self.good_copy("tracker-2026-12-20.db")
        with open(self.path, "wb") as f:
            f.write(b"\1" * 9000)
        note = self.open().setting("data_put_back")
        self.assertEqual(sorted(n for n in os.listdir(own) if "damaged" in n),
                         ["tracker-damaged-2026-11-03-101010.db", note["kept"]])


class PowerCut(VersionBase):
    """311: a power cut as a version was stored could take back the version's record but not the folder's move."""

    def test_the_version_is_on_the_disk_before_its_folder_moves(self):
        alone, real, seen = os.path.join(self.tmp, "alone.db"), hoodversions.move_tree, []

        def moving(*a, **k):
            shutil.copyfile(self.store.path, alone)   # what a power cut leaves: the file, without the log beside it
            conn = db.sqlite3.connect(alone)
            seen.append(conn.execute("SELECT COUNT(*) FROM versions").fetchone()[0])
            conn.close()
            return real(*a, **k)
        with mock.patch.object(hoodversions, "move_tree", moving):
            self.vm._store_live(self.home, "Main")
        self.assertEqual(seen[0], 1)

    def test_a_moved_folder_whose_record_was_lost_is_listed_again(self):
        vid = hoodversions.new_id()
        stored = self.vm.stored_path({"id": vid, "home": self.home})
        self.vm.journal(add={"kind": "store", "vid": vid, "home": self.home, "live": self.live, "stored": stored,
                             "fp": hoodversions.fingerprint(self.live), "at": time.time()})
        hoodversions.move_tree(self.live, stored)
        vm = self.manager()
        vm.recover()
        self.assertEqual(self.store.version(vid)["state"], "stored")
        self.assertEqual(self.families(hoodversions.shelf_key(vid)), ["Goth"], "its history went with it")
        self.assertEqual(vm.journal(), [])


class DamagedList(TempCase):
    def test_it_says_the_way_out(self):
        """311: a damaged list refused every change for good, without saying what to do."""
        s = ccsources.Sources(self.tmp)
        with open(s.path, "w") as f:
            f.write("{half")
        with self.assertRaises(ValueError) as e:
            s.link(1, ["a.package"], "https://example.org/a")
        self.assertIn("close the tracker and rename " + s.path, str(e.exception))


@unittest.skipIf(skins is None, "Studio isn't part of this copy")
class ElderTone(unittest.TestCase):
    """325: a made skin tone far from skin came out stronger on elders than on adults."""

    ELDER_FACE = (205, 168, 148)   # (less colour than SKIN_FACE, as the game's elders have)

    def game(self):
        g = test_skins.FakeGame()
        name, got = test_skins.part("CASIE_efface_s2", 2, 16, 1, 7)
        got[2][2] = (got[2][2][0], got[2][2][1], 0xFF200009, 0)
        g._tones[test_skins.MEDIUM][2][name] = got
        m = test_skins.w.material("s2t_m9", "SimStandardMaterial", [("stdMatBaseTextureName", "efface-s2")], ["efface-s2"])
        g.mats[0xFF200009] = test_skins.cc.read_rcol(m[4], test_skins.cc.T["TXMT"])["block"]
        plain, elder = g.texture, (16, 16, (bytes(self.ELDER_FACE) + b"\xff") * 256)
        g.texture = lambda n, want=1024: elder if n == "efface-s2" else plain(n, want)
        return g

    def colours(self, target):
        """The chroma of the adult's and the elder's made face."""
        g, seen, real = self.game(), {}, skins.shift

        def shift(width, height, px, *a):
            out = real(width, height, px, *a)
            seen["elder" if px[:3] == bytes(self.ELDER_FACE) else "adult"] = recolour.mean_lab(width, height, out)
            return out
        with mock.patch.object(skins, "shift", shift):
            test_skins.make(target=target, game=g)
        return {k: (v[1] ** 2 + v[2] ** 2) ** 0.5 for k, v in seen.items()}

    def test_a_blue_is_no_stronger_on_an_elder(self):
        got = self.colours((64, 96, 192))
        self.assertLess(got["elder"], got["adult"], got)


if __name__ == "__main__":
    unittest.main()
