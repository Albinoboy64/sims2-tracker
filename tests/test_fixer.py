"""The Legacy Collection Fixer (7.21): linked only, spotted by its extra store items, and TS2 Extender put right after
it (its older TS2Extender.asi and second loader, winmm.dll). Also GH8: a neighbourhood folder whose files carry
another name is labelled as a probable copy. Fake game folders only; nothing is downloaded."""
import os

from helpers import LC_FILES, Fake, make_zip

import gamemods
import modinstall
import server
from test_modinstall import Base


class Fixer(Base):
    def run_fixer(self):
        """What the Fixer's installer leaves next to the game (from its installer script, v1.5.0)."""
        self.write(os.path.join(self.install, "Base", "TSData", "Res", "Catalog", "Bins", "Extra-Items1.package"), b"DBPF")
        self.write(os.path.join(self.tsbin, "TS2Extender.asi"), b"asi-0.40")
        self.write(os.path.join(self.tsbin, "TS2Extender.ini"), b"[General]\n")
        self.write(os.path.join(self.tsbin, "winmm.dll"), b"fixer loader")
        gamemods._cache.clear()

    def setUp(self):
        super().setUp()
        self.fake = Fake({"LC": make_zip(LC_FILES)})
        self.inst = self.installer(self.fake)

    def install_extender(self, answers=None):
        plan = self.inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(self.fake))
        res = self.inst.apply(plan["id"], answers)
        self.assertTrue(res["ok"], res)
        gamemods._cache.clear()
        return plan, {"version": plan["version"], "files": res["files"]}, res

    def test_not_there(self):
        st = gamemods.scan(self.install)
        self.assertTrue(st["legacy"])
        self.assertFalse(st["fixer"])
        self.assertFalse(st["ikea"], "the Legacy Collection has no IKEA Home Stuff")
        self.assertIn("Legacy-Collection-Fixer", st["links"]["fixer"])

    def test_after_the_trackers_own_install(self):
        _, record, _ = self.install_extender()
        latest = {"version": "1.0.0"}
        self.assertIsNone(gamemods.note(gamemods.scan(self.install), record, None, latest)["kind"], "all well before")
        self.run_fixer()
        st = gamemods.scan(self.install)
        self.assertTrue(st["fixer"])
        self.assertEqual(sorted(x.lower() for x in st["loaders"]), ["wininet.dll", "winmm.dll"])
        n = gamemods.note(st, record, None, latest)
        self.assertEqual(n["kind"], "fixer", "the tracker's record no longer matches the file")
        plan, _, res = self.install_extender()
        q = plan["questions"][0]
        self.assertEqual((q["existing"], q["default"]), (["winmm.dll"], "replace"))
        self.assertEqual(self.read(os.path.join(self.tsbin, "TS2Extender.asi")), b"asi-1.0")
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "winmm.dll")), "the second loader is set aside")
        self.assertTrue(os.path.exists(os.path.join(self.tsbin, "wininet.dll")))
        self.inst.undo(res["backup"], self.root, self.docs)
        self.assertEqual(self.read(os.path.join(self.tsbin, "winmm.dll")), b"fixer loader", "Undo puts it back")
        self.assertEqual(self.read(os.path.join(self.tsbin, "TS2Extender.asi")), b"asi-0.40")

    def test_fixer_on_its_own(self):
        self.run_fixer()
        st = gamemods.scan(self.install)
        self.assertEqual(st["loaders"], ["winmm.dll"])
        self.assertEqual(gamemods.note(st, None, None, {"version": "1.0.0"})["kind"], "fixer", "its version can't be read")
        plan, _, _ = self.install_extender()
        self.assertEqual(plan["questions"][0]["default"], "keep", "one loader either way: the Fixer's is kept")
        self.assertEqual(self.read(os.path.join(self.tsbin, "TS2Extender.asi")), b"asi-1.0")
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "wininet.dll")))

    def test_put_right_stays_quiet(self):
        self.run_fixer()
        _, record, _ = self.install_extender({"loader": "replace"})
        st = gamemods.scan(self.install)
        self.assertEqual(st["loaders"], ["wininet.dll"])
        self.assertIsNone(gamemods.note(st, record, None, {"version": "1.0.0"})["kind"])

    def test_other_editions(self):
        uc = os.path.join(self.tmp, "EA Games", "The Sims 2 Ultimate Collection")
        self.write(os.path.join(uc, "Fun with Pets", "SP9", "TSBin", "Sims2EP9.exe"), b"MZ")
        st = gamemods.scan(uc)
        self.assertFalse(st["legacy"] or st["fixer"])
        self.assertIsNone(st["ikea"])


class CopiedFolders(Base):
    """GH8."""

    def test_copy_of(self):
        nb = os.path.join(self.docs, "Neighborhoods")
        for folder in ("N001", "N001 - Copy"):
            self.write(os.path.join(nb, folder, "N001_Neighborhood.package"), b"DBPF")
        self.assertIsNone(server.copy_of("N001", os.path.join(nb, "N001")))
        self.assertEqual(server.copy_of("N001 - Copy", os.path.join(nb, "N001 - Copy")), "N001")
        self.assertIsNone(server.copy_of("n001", os.path.join(nb, "N001")), "letter case doesn't count")
        self.assertIsNone(server.copy_of("N002", None))
