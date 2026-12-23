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


if __name__ == "__main__":
    unittest.main()
