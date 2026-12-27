"""(Phase 7 item 8) Files made by earlier versions still open: shared files, Studio's daily copy (an "all" share),
photo Sims, saved scenes and the Lot maker's lots, as 7.92 and 8.05 wrote them (tests/data/old_files, made with those
versions' own code). A change that stops one opening fails here, and needs a way to read the old shape."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)
try:
    from studio import share, sharing, studio_server
except ImportError:   # (a copy without Studio)
    share = None

OLD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "old_files")
VERSIONS = ("7.92", "8.05")


@unittest.skipUnless(share, "the studio folder isn't here")
class OldFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_shared_files_open_and_go_in(self):
        want = {"photo": ["1 photo Sim"], "scene": ["1 photo Sim", "1 scene"], "lot": ["1 lot"],
                "all": ["1 photo Sim", "1 scene"]}
        for ver in VERSIONS:
            for name in sorted(os.listdir(os.path.join(OLD, ver))):
                if not name.endswith(".s2tshare"):
                    continue
                kind = name[:-9]
                with self.subTest(ver=ver, kind=kind):
                    data = os.path.join(self.tmp, ver + kind)
                    sc = studio_server.Scenes(data)
                    with share.open_shared(os.path.join(OLD, ver, name)) as s:
                        self.assertEqual((s.kind, s.manifest["made_with"]), (kind, ver))
                        sharing.check_contents(s)
                        self.assertTrue(sharing.preview(s))
                        got = sharing.add_to_studio(s, sc, data, "1~N001")
                    added = " / ".join(got["added"])
                    for line in want[kind]:
                        self.assertIn(line, added)
                    if kind in ("scene", "all"):
                        [row] = sc.list()
                        self.assertNotIn("error", row)
                        self.assertEqual(sc.get(row["id"])["scene"]["name"], "Roselands at home")
                        self.assertEqual(sc._photo_file(strict=True)[0]["name"], "Dolma")

    def test_studio_folders_as_they_were_kept(self):
        for ver in VERSIONS:
            with self.subTest(ver=ver):
                data = os.path.join(self.tmp, ver)
                shutil.copytree(os.path.join(OLD, ver, "studio"), os.path.join(data, "studio"))
                sc = studio_server.Scenes(data)
                [photo] = sc._photo_file(strict=True)
                self.assertEqual(photo["name"], "Dolma")
                self.assertTrue(os.path.isfile(os.path.join(data, "studio", "pictures", photo["photo"] + ".jpg")))
                [row] = sc.list()
                self.assertNotIn("error", row)
                self.assertIn("Dolma", [x["name"] for x in sc.get(row["id"])["scene"]["sims"]])
                lots = studio_server.LotPlans(data)
                if os.path.isdir(lots.dir):
                    [lot] = lots.list()
                    self.assertNotIn("error", lot)
                    self.assertEqual(lots.get(lot["id"])["lot"]["name"], "Maple Corner")


if __name__ == "__main__":
    unittest.main()
