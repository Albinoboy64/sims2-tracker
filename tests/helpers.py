"""Shared pieces for the tests. Everything happens in a temporary folder: fake neighborhood folders,
a fresh tracker database and data folder. Real saves are never touched."""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db  # noqa: E402
import hoodversions  # noqa: E402


def make_hood(parent, code, marker="v1"):
    """A folder that looks like a neighborhood to the tracker (it only needs the main package)."""
    folder = os.path.join(parent, code)
    os.makedirs(os.path.join(folder, "Characters"), exist_ok=True)
    with open(os.path.join(folder, f"{code}_Neighborhood.package"), "w") as f:
        f.write("pretend neighborhood " + marker)
    with open(os.path.join(folder, "Characters", f"{code}_User00000.package"), "w") as f:
        f.write("pretend Sim " + marker)
    return folder


def read_marker(folder, code):
    with open(os.path.join(folder, f"{code}_Neighborhood.package")) as f:
        return f.read().rsplit(" ", 1)[-1]


class TempCase(unittest.TestCase):
    """A temporary data folder, a fresh Store, and a fake game folder with one neighborhood."""
    CODE = "N001"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.data = os.path.join(self.tmp, "data")
        self.game = os.path.join(self.tmp, "game")
        os.makedirs(self.data)
        self.hoods_dir = os.path.join(self.game, "Neighborhoods")
        os.makedirs(self.hoods_dir)
        self.store = db.Store(os.path.join(self.data, "tracker.db"))
        self.inst, _ = self.store.add_instance(self.game, "manual")
        self.home = f"{self.inst}~{self.CODE}"
        hoodversions._maxis = {}          # don't search the PC for the game's original neighborhoods
        self._recycle = hoodversions.recycle
        hoodversions.recycle = lambda p: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)

    def tearDown(self):
        hoodversions.recycle = self._recycle
        hoodversions._maxis = None
        try:
            self.store.conn.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add_family(self, hood, fam_id, name, members, lot=1):
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT OR REPLACE INTO families (hood, fam_id, name, lot, funds, household, members, present) "
                                    "VALUES (?,?,?,?,?,?,?,1)", (hood, fam_id, name, lot, 0, 1, json.dumps(members)))

    def add_play(self, hood, fam_id, stamp):
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT INTO plays VALUES (?,?,?)", (hood, fam_id, stamp))
