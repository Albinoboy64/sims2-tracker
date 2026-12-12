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

    def test_an_error_after_the_swap_still_says_updated(self):
        """Audit LN2: a damaged launcher entry after the folders were swapped said "Nothing was changed"."""
        import zipfile as zf
        u = self.updater(release_zip())
        u.data_dir = self.data

        def broken(z):
            raise zf.BadZipFile("damaged entry")
        u._swap_launcher = broken
        ok, msg = u.install()
        self.assertTrue(ok, msg)
        self.assertEqual(u.state["installed"], "9.9")
        self.assertEqual(self.read(self.app, "index.html"), "<html>new</html>")

    def test_a_first_rename_that_fails_leaves_no_mark(self):
        """Audit Part 9: the first folder rename failing (a file in app held open) left update-pending.txt, so a
        later crash in that run was restarted silently as if it were an update; and the message named the error."""
        u = self.updater(release_zip())
        real = os.rename

        def held(a, b, *k):
            if os.path.normcase(a) == os.path.normcase(self.app):
                raise PermissionError(13, "in use")
            return real(a, b, *k)
        updater.os.rename = held
        try:
            ok, msg = u.install()
        finally:
            updater.os.rename = real
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(os.path.join(self.data, updater.PENDING)))
        self.assertEqual(self.read(self.app, "index.html"), "old")
        self.assertTrue(msg.startswith("Couldn't install the update: Windows"), msg)
        self.assertNotIn("PermissionError", msg)

    def test_a_damaged_launcher_in_the_zip_keeps_the_old_one(self):
        u = self.updater(release_zip())
        z = zipfile.ZipFile(io.BytesIO(release_zip()))
        z.read = lambda name: (_ for _ in ()).throw(zipfile.BadZipFile("bad crc"))
        z.namelist = lambda: [updater.LAUNCHER_ZIP_NAME]
        u._swap_launcher(z)   # no error: the launcher is optional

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
        os.makedirs(os.path.join(self.root, "update-ab1_cd2e"))
        os.makedirs(os.path.join(self.root, "update-notes"))
        u = updater.Updater("9.9", self.app, True, self.data)
        u.cleanup()
        self.assertTrue(os.path.exists(os.path.join(self.data, updater.PENDING)),
                        "kept until the page is served: a version that starts but can't serve it is still put back")
        u.started()
        self.assertFalse(os.path.exists(os.path.join(self.data, updater.PENDING)))
        self.assertFalse(os.path.exists(os.path.join(self.root, "update-ab1_cd2e")))
        self.assertTrue(os.path.isdir(os.path.join(self.root, "update-notes")), "audit LN4: a folder of the owner's stays")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "app.previous")), "kept for a manual roll-back")

    def test_a_missing_checksum_is_refused(self):
        ok, msg = self.updater(release_zip(), digest=None).install()
        self.assertFalse(ok)
        self.assertIn("GitHub didn't say", msg)
        self.assertEqual(self.read(self.app, "index.html"), "old")

    def test_a_check_during_an_install_doesnt_change_what_is_installed(self):
        blob = release_zip()
        u = self.updater(blob)
        real = u._get
        def get(url, accept=None):
            u.state.update(digest="sha256:" + "1" * 64, latest="10.0")   # a check finishing mid-download
            return real(url, accept)
        u._get = get
        ok, msg = u.install()
        self.assertTrue(ok, msg)
        self.assertEqual(self.read(self.data, updater.PENDING), "9.9")

    def launcher_zip(self):
        return release_zip(extra={updater.LAUNCHER_ZIP_NAME: b"MZnew"})

    def test_the_launcher_is_replaced_even_when_an_old_one_is_still_running(self):
        exe = os.path.join(self.root, "Sims 2 Tracker.exe")
        old = os.path.join(self.root, "Sims 2 Tracker.old.exe")
        for path, data in ((exe, b"MZcur"), (old, b"MZrunning")):
            with open(path, "wb") as f:
                f.write(data)
        held = open(old, "rb")   # Windows won't delete a file that is open, like a launcher still running
        try:
            ok, msg = self.updater(self.launcher_zip()).install()
            self.assertTrue(ok, msg)
            with open(exe, "rb") as f:
                self.assertEqual(f.read(), b"MZnew")
            with open(os.path.join(self.root, "Sims 2 Tracker.old-1.exe"), "rb") as f:
                self.assertEqual(f.read(), b"MZcur")
        finally:
            held.close()
        u = updater.Updater("9.9", self.app, True, self.data)
        u.cleanup()
        left = [n for n in os.listdir(self.root) if ".old" in n and n.endswith(".exe")]
        self.assertEqual(left, [], "every old launcher goes once nothing holds it")

    def test_two_updates_in_a_row_both_replace_the_launcher(self):
        exe = os.path.join(self.root, "Sims 2 Tracker.exe")
        with open(exe, "wb") as f:
            f.write(b"MZfirst")
        self.assertTrue(self.updater(self.launcher_zip()).install()[0])
        held = open(os.path.join(self.root, "Sims 2 Tracker.old.exe"), "rb")
        try:
            shutil.rmtree(os.path.join(self.root, "app.previous"), ignore_errors=True)
            with open(os.path.join(self.app, "server.py"), "w") as f:
                f.write('VERSION = "6.15"\n')
            blob = release_zip(extra={updater.LAUNCHER_ZIP_NAME: b"MZsecond"})
            self.assertTrue(self.updater(blob).install()[0])
            with open(exe, "rb") as f:
                self.assertEqual(f.read(), b"MZsecond")
        finally:
            held.close()

    def test_the_check_reads_githubs_checksum(self):
        import json
        rel = {"tag_name": "v9.9", "assets": [{"name": "Sims.2.Tracker.zip", "browser_download_url": ASSET, "digest": "sha256:ab"}]}
        u = updater.Updater("6.15", self.app, True, self.data)
        u._get = lambda url, accept=None: FakeResponse(json.dumps(rel).encode())
        st = u.check()
        self.assertEqual((st["available"], st["digest"]), (True, "sha256:ab"))

    def test_the_check_takes_the_trackers_own_zip(self):
        """Audit LN5: the first zip in the release was taken, whatever it was."""
        import json
        other = {"name": "Extras.zip", "browser_download_url": ASSET + "x", "digest": "sha256:00"}
        mine = {"name": "Sims.2.Tracker.zip", "browser_download_url": ASSET, "digest": "sha256:ab"}
        u = updater.Updater("6.15", self.app, True, self.data)
        for assets, want in (([other, mine], (ASSET, "sha256:ab")), ([other], (ASSET + "x", "sha256:00")),
                             ([other, dict(other, name="More.zip")], (None, None))):
            u._get = lambda url, accept=None, a=assets: FakeResponse(json.dumps({"tag_name": "v9.9", "assets": a}).encode())
            st = u.check()
            self.assertEqual((st["asset"], st["digest"]), want)


if __name__ == "__main__":
    unittest.main()
