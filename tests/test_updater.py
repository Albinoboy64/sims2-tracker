"""v6.16: the updater checks what it downloads and swaps the whole app folder (no network: a fake GitHub)."""
import hashlib
import io
import os
import shutil
import tempfile
import unittest
import zipfile

import helpers  # noqa: F401 (puts the app folder on the import path)
import updater

ASSET = "https://github.com/Albinoboy64/sims2-tracker/releases/download/v9.9/Sims.2.Tracker.zip"


def release_zip(version="9.9", extra=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Sims 2 Tracker/app/server.py", f'VERSION = "{version}"\n')
        z.writestr("Sims 2 Tracker/app/index.html", "<html>new</html>")
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return buf.getvalue()


class FakeResponse(io.BytesIO):
    def geturl(self):
        return "https://objects.githubusercontent.com/x"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="s2t-upd-")
        self.app = os.path.join(self.root, "app")
        self.data = os.path.join(self.root, "data")
        os.makedirs(self.app)
        os.makedirs(self.data)
        for name, text in (("server.py", 'VERSION = "6.15"\n'), ("index.html", "old"), ("careers.json", "{}"), ("gone.py", "old file")):
            with open(os.path.join(self.app, name), "w") as f:
                f.write(text)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def updater(self, blob, digest=True):
        u = updater.Updater("6.15", self.app, True, self.data)
        u.state.update(available=True, latest="9.9", asset=ASSET,
                       digest=("sha256:" + hashlib.sha256(blob).hexdigest()) if digest is True else digest)
        u._get = lambda url, accept=None: FakeResponse(blob)
        return u

    def read(self, *parts):
        with open(os.path.join(*parts)) as f:
            return f.read()

    def test_installs_and_keeps_the_previous_version(self):
        ok, msg = self.updater(release_zip()).install()
        self.assertTrue(ok, msg)
        self.assertEqual(self.read(self.app, "index.html"), "<html>new</html>")
        self.assertEqual(self.read(self.app, "careers.json"), "{}", "names read from the player's game come along")
        self.assertFalse(os.path.exists(os.path.join(self.app, "gone.py")), "files dropped from a release don't linger")
        self.assertEqual(self.read(self.root, "app.previous", "index.html"), "old")
        self.assertEqual(self.read(self.data, updater.PENDING), "9.9")

    def test_a_download_that_doesnt_match_githubs_checksum_is_refused(self):
        ok, msg = self.updater(release_zip(), digest="sha256:" + "0" * 64).install()
        self.assertFalse(ok)
        self.assertIn("damaged", msg)
        self.assertEqual(self.read(self.app, "index.html"), "old")

    def test_the_wrong_version_inside_is_refused(self):
        ok, msg = self.updater(release_zip(version="1.0")).install()
        self.assertFalse(ok)
        self.assertEqual(self.read(self.app, "index.html"), "old")

    def test_unsafe_names_are_refused(self):
        ok, _ = self.updater(release_zip(extra={"Sims 2 Tracker/app/../evil.py": "x"})).install()
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(os.path.join(self.root, "evil.py")))

    def test_one_install_at_a_time(self):
        u = self.updater(release_zip())
        u.state["busy"] = True
        self.assertFalse(u.install()[0])

    def test_a_rollback_is_told_once(self):
        os.makedirs(os.path.join(self.root, "app.failed"))
        with open(os.path.join(self.data, updater.ROLLED_BACK), "w") as f:
            f.write("9.9")
        u = updater.Updater("1.0", self.app, True, self.data)
        u.cleanup()
        self.assertEqual(u.state["rolled_back"], "9.9")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "app.failed")), "kept until the page has said so")
        u.rollback_seen()
        self.assertIsNone(u.state["rolled_back"])
        self.assertFalse(os.path.exists(os.path.join(self.root, "app.failed")))
        self.assertFalse(os.path.exists(os.path.join(self.data, updater.ROLLED_BACK)))

    def test_a_good_start_clears_the_mark_and_leftovers(self):
        self.assertTrue(self.updater(release_zip()).install()[0])
        os.makedirs(os.path.join(self.root, "update-abc"))
        u = updater.Updater("9.9", self.app, True, self.data)
        u.cleanup()
        self.assertTrue(os.path.exists(os.path.join(self.data, updater.PENDING)),
                        "kept until the page is served: a version that starts but can't serve it is still put back")
        u.started()
        self.assertFalse(os.path.exists(os.path.join(self.data, updater.PENDING)))
        self.assertFalse(os.path.exists(os.path.join(self.root, "update-abc")))
        self.assertTrue(os.path.isdir(os.path.join(self.root, "app.previous")), "kept for a manual roll-back")

    def test_the_check_reads_githubs_checksum(self):
        import json
        rel = {"tag_name": "v9.9", "assets": [{"name": "Sims.2.Tracker.zip", "browser_download_url": ASSET, "digest": "sha256:ab"}]}
        u = updater.Updater("6.15", self.app, True, self.data)
        u._get = lambda url, accept=None: FakeResponse(json.dumps(rel).encode())
        st = u.check()
        self.assertEqual((st["available"], st["digest"]), (True, "sha256:ab"))


if __name__ == "__main__":
    unittest.main()
