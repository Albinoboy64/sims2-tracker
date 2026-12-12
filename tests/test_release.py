"""Audit M8: the release tool's zip check (the rest talks to GitHub, so it's checked by hand at each release)."""
import os
import sys
import unittest
import zipfile

from helpers import TempCase

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build_portable  # noqa: E402
import release  # noqa: E402


class ZipCheckTests(TempCase):
    def make(self, ver="9.9", drop=None, extra=(), name="rel.zip"):
        path = os.path.join(self.tmp, name)
        top = "Sims 2 Tracker/"
        with zipfile.ZipFile(path, "w") as z:
            for f in build_portable.APP_FILES + build_portable.studio_files() + [build_portable.STUDIO_ON]:   # (7.83: Studio too)
                if f != drop:
                    z.writestr(top + "app/" + f, f'VERSION = "{ver}"\n' if f == "server.py" else "x")
            for n in ("Sims 2 Tracker.exe", "Read me.txt", *extra):
                z.writestr(top + n, "x")
        return path

    def check(self, path, ver="9.9"):
        real = release.ZIP
        release.ZIP = path
        try:
            release.check_zip(ver)
        finally:
            release.ZIP = real

    def test_a_good_zip_passes(self):
        self.check(self.make())

    def test_a_missing_file_a_stray_file_or_the_wrong_version_stops_it(self):
        for path, ver in ((self.make(drop="db.py", name="a.zip"), "9.9"), (self.make(drop=build_portable.STUDIO_ON, name="d.zip"), "9.9"), (self.make(extra=("data/tracker.db",), name="b.zip"), "9.9"), (self.make(name="c.zip"), "9.8")):
            with self.assertRaises(SystemExit):
                self.check(path, ver)

    def test_files_git_ignores_stay_out(self):
        """Audit Part 9: every file in studio\\ went in the zip, even ones git ignores (a measuring-only model, a stray
        log), so the zip didn't match the commit. They're left out, and the zip check refuses them."""
        real = build_portable.ignored_files
        files = build_portable.studio_files()
        self.assertTrue(files)
        build_portable.ignored_files = lambda where="studio": {files[0], "studio/web/face_points_model.json"}
        try:
            self.assertNotIn(files[0], build_portable.studio_files())
            path = self.make(extra=("app/studio/web/face_points_model.json",))
            with self.assertRaises(SystemExit):
                self.check(path)
        finally:
            build_portable.ignored_files = real
        self.assertIsInstance(real(), set)


if __name__ == "__main__":
    unittest.main()
