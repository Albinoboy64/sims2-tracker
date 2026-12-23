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


if __name__ == "__main__":
    unittest.main()
