"""v6.16: the updater checks what it downloads and swaps the whole app folder (no network: a fake GitHub)."""
import hashlib
import json
import io
import os
import random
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

    def test_the_new_launcher_is_written_before_the_old_one_moves(self):
        """Readiness review: the running launcher was moved aside before the new one was written, so a stop or a full
        disk in between left no Sims 2 Tracker.exe at all."""
        exe = os.path.join(self.root, os.path.basename(updater.LAUNCHER_ZIP_NAME))
        with open(exe, "wb") as f:
            f.write(b"MZ old")
        new = b"MZ" + b"n" * 5000
        u, real, moves = updater.Updater("6.15", self.app, True, self.data), updater.os.replace, []
        def watch(src, dst):
            if os.path.normcase(src) == os.path.normcase(exe):
                moves.append(os.path.getsize(exe + ".part") if os.path.exists(exe + ".part") else None)
            return real(src, dst)
        updater.os.replace = watch
        try:
            u._put_launcher(new)
        finally:
            updater.os.replace = real
        self.assertEqual(moves, [len(new)])
        with open(exe, "rb") as f:
            self.assertEqual(f.read(), new)

    def test_names_windows_would_change_are_refused(self):
        """Readiness review: the update's own names were trusted with empty parts, trailing dots and device names."""
        for good in ("server.py", "studio/web/shell.js", "ts2gen/genetics.py", "console.txt"):
            self.assertTrue(updater._safe_rel(good), good)
        for bad in ("", "/x", "a//b", "a/./b", "../x", "a/b.", "a/b ", "CON", "con.py", "studio/LPT1.js", "COM3",
                    "aux .txt", "CONOUT$", "COM\u00b9", "a\\b", "c:x"):
            self.assertFalse(updater._safe_rel(bad), bad)

    def test_each_redirect_is_checked_before_it_is_followed(self):
        """Readiness review: the updater followed a redirect anywhere and only checked where it ended."""
        import urllib.request
        h, req = updater._Hops(), urllib.request.Request(ASSET)
        for bad in ("http://objects.githubusercontent.com/x", "https://192.168.1.1/x", "https://example.com/x",
                    "https://github.com.evil.example/x"):
            with self.assertRaises(ValueError, msg=bad):
                h.redirect_request(req, None, 302, "Found", {}, bad)
        for good in ("https://objects.githubusercontent.com/x", "https://release-assets.githubusercontent.com/x",
                     "https://api.github.com/x"):
            self.assertIsNotNone(h.redirect_request(req, None, 302, "Found", {}, good), good)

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

    def test_an_update_that_needs_a_newer_python_is_refused_with_what_to_do(self):
        """(audit of 8.47, item 58) an update can't replace the Python a copy came with; it would be put back every time."""
        import sys
        u = self.updater(release_zip(extra={"Sims 2 Tracker/app/updater.py": "import re\nOLDEST_PYTHON = (3, 99)\n"}))
        ok, msg = u.install()
        self.assertFalse(ok)
        self.assertIn("Download the tracker again", msg)
        self.assertEqual(self.read(self.app, "index.html"), "old")
        v = sys.version_info
        u = self.updater(release_zip(extra={"Sims 2 Tracker/app/updater.py": f"OLDEST_PYTHON = ({v[0]}, {v[1]})\n"}))
        self.assertTrue(u.install()[0])
        self.assertLessEqual(updater.OLDEST_PYTHON, updater.NEW_PYTHON)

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

    def test_a_trial_version_is_offered_only_to_a_copy_that_asks(self):
        """(item 56) GitHub's latest leaves pre-releases out; Try new versions first reads the whole list."""
        import json
        zips = [{"name": "Sims.2.Tracker.zip", "browser_download_url": ASSET, "digest": "sha256:ab"}]
        full = {"tag_name": "v9.9", "assets": zips}
        rels = [{"tag_name": "models-1", "prerelease": True, "assets": []}, {"tag_name": "v10.1", "draft": True, "assets": zips}, full,
                {"tag_name": "v10.0", "prerelease": True, "assets": zips}]
        u, asked = updater.Updater("6.15", self.app, True, self.data), []
        u._get = lambda url, accept=None: asked.append(url) or FakeResponse(json.dumps(full if url.endswith("/latest") else rels).encode())
        self.assertEqual((u.check()["latest"], u.state["trial"], asked), ("9.9", False, [updater.API_LATEST]))
        u.early = lambda: True
        self.assertEqual((u.check()["latest"], u.state["trial"], u.state["available"]), ("10.0", True, True))
        u.early = lambda: False
        self.assertEqual((u.check()["latest"], u.state["trial"]), ("9.9", False))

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


LIST = "https://github.com/Albinoboy64/sims2-tracker/releases/download/v9.9/Sims.2.Tracker.files.json"


class RangeResponse(io.BytesIO):
    """A fake GitHub download that honours Range like GitHub's release downloads (206 and Content-Range)."""
    def __init__(self, data, status=200, headers=None):
        super().__init__(data)
        self.status, self.headers = status, headers or {}

    def geturl(self):
        return "https://release-assets.githubusercontent.com/x"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class ChangedFilesTests(unittest.TestCase):
    """Phase 5 step 8: only the files that changed are downloaded, checked against the release's file list; anything
    wrong on that way falls back to the whole zip."""
    BIG = random.Random(5).randbytes(700_000)   # doesn't compress: more than RANGE_GAP in the zip
    OLD = {"server.py": b'VERSION = "9.8"\n', "index.html": b"<html>same</html>", "studio/big.bin": BIG,
           "gone.py": b"dropped in 9.9"}
    NEW = {"server.py": b'VERSION = "9.9"\n', "index.html": b"<html>same</html>", "studio/big.bin": BIG,
           "new.py": b"print('new')", "zz_after.py": b"after the big file"}

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="s2t-upd2-")
        self.app = os.path.join(self.root, "app")
        self.data = os.path.join(self.root, "data")
        os.makedirs(self.data)
        for rel, text in self.OLD.items():
            os.makedirs(os.path.dirname(os.path.join(self.app, rel)), exist_ok=True)
            with open(os.path.join(self.app, rel), "wb") as f:
                f.write(text)
        with open(os.path.join(self.root, "Sims 2 Tracker.exe"), "wb") as f:
            f.write(b"MZold")
        zpath = os.path.join(self.root, "rel.zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for rel, text in self.NEW.items():
                z.writestr("Sims 2 Tracker/app/" + rel, text)
            z.writestr("Sims 2 Tracker/Sims 2 Tracker.exe", b"MZnew launcher")
            z.writestr("Sims 2 Tracker/runtime/python.exe", b"not updated")
        with open(zpath, "rb") as f:
            self.zip = f.read()
        self.list = updater.file_list(zpath, "9.9")
        self.requests = []

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def make(self, listing=None, serve=None, list_digest=None):
        raw = json.dumps(listing or self.list).encode()
        u = updater.Updater("9.8", self.app, True, self.data)
        u.state.update(available=True, latest="9.9", asset=ASSET, digest="sha256:" + hashlib.sha256(self.zip).hexdigest(),
                       list_asset=LIST, list_digest=list_digest or "sha256:" + hashlib.sha256(raw).hexdigest())
        blob = serve if serve is not None else self.zip

        def get(url, accept=None, headers=None):
            rng = (headers or {}).get("Range")
            self.requests.append((url, rng))
            if url == LIST:
                return RangeResponse(raw)
            if rng:
                a, b = (int(x) for x in rng[6:].split("-"))
                return RangeResponse(blob[a:b + 1], 206, {"Content-Range": f"bytes {a}-{b}/{len(blob)}"})
            return RangeResponse(self.zip, 200, {"Content-Length": str(len(self.zip))})
        u._get = get
        return u

    def read(self, *parts):
        with open(os.path.join(*parts), "rb") as f:
            return f.read()

    def whole_downloads(self):
        return [r for r in self.requests if r[0] == ASSET and not r[1]]

    def check_new(self):
        for rel, text in self.NEW.items():
            self.assertEqual(self.read(self.app, rel), text, rel)
        self.assertFalse(os.path.exists(os.path.join(self.app, "gone.py")), "files dropped from a release don't linger")
        self.assertEqual(self.read(self.root, "Sims 2 Tracker.exe"), b"MZnew launcher")

    def test_the_list_says_where_each_file_is(self):
        z = zipfile.ZipFile(io.BytesIO(self.zip))
        paths = {f["path"] for f in self.list["files"]}
        self.assertEqual(paths, {"app/" + r for r in self.NEW} | {"Sims 2 Tracker.exe"}, "app and launcher only, not the runtime")
        self.assertEqual(self.list["zip_sha256"], hashlib.sha256(self.zip).hexdigest())
        for f in self.list["files"]:
            info = z.getinfo("Sims 2 Tracker/" + f["path"])
            self.assertEqual(f["csize"], info.compress_size)
            import zlib
            piece = self.zip[f["at"]:f["at"] + f["csize"]]
            self.assertEqual(hashlib.sha256(zlib.decompressobj(-15).decompress(piece)).hexdigest(), f["sha256"])

    def test_only_the_changed_files_are_downloaded(self):
        ok, msg = self.make().install()
        self.assertTrue(ok, msg)
        self.check_new()
        self.assertEqual(self.whole_downloads(), [], "the whole zip isn't downloaded")
        fetched = sum(int(r.split("-")[1]) - int(r[6:].split("-")[0]) + 1 for _, r in self.requests if r)
        big = next(f for f in self.list["files"] if f["path"] == "app/studio/big.bin")
        self.assertTrue(all(not (int(r[6:].split("-")[0]) <= big["at"] < int(r.split("-")[1])) for _, r in self.requests if r),
                        "the unchanged big file isn't fetched")
        self.assertLess(fetched, len(self.zip) / 2)
        self.assertEqual(self.read(self.root, "app.previous", "gone.py"), b"dropped in 9.9")
        self.assertEqual(self.read(self.data, updater.PENDING), b"9.9")

    def test_a_damaged_piece_falls_back_to_the_whole_zip(self):
        bad = bytearray(self.zip)
        for f in self.list["files"]:
            if f["path"] == "app/server.py":
                bad[f["at"]] ^= 0xFF
        ok, msg = self.make(serve=bytes(bad)).install()
        self.assertTrue(ok, msg)
        self.check_new()
        self.assertEqual(len(self.whole_downloads()), 1)

    def test_a_list_that_doesnt_match_githubs_checksum_falls_back(self):
        ok, msg = self.make(list_digest="sha256:" + "0" * 64).install()
        self.assertTrue(ok, msg)
        self.check_new()
        self.assertEqual(len(self.whole_downloads()), 1)

    def test_a_list_for_another_zip_falls_back(self):
        other = dict(self.list, zip_sha256="1" * 64)
        ok, msg = self.make(listing=other).install()
        self.assertTrue(ok, msg)
        self.assertEqual(len(self.whole_downloads()), 1)

    def test_a_server_that_ignores_range_falls_back(self):
        u = self.make()
        real = u._get
        u._get = lambda url, accept=None, headers=None: (RangeResponse(self.zip, 200) if headers else real(url, accept))
        ok, msg = u.install()
        self.assertTrue(ok, msg)
        self.check_new()

    def test_a_damaged_whole_zip_after_a_damaged_piece_changes_nothing(self):
        bad = bytearray(self.zip)
        for f in self.list["files"]:
            if f["path"] == "app/server.py":
                bad[f["at"]] ^= 0xFF
        u = self.make(serve=bytes(bad))
        real = u._get
        u._get = lambda url, accept=None, headers=None: (RangeResponse(bytes(bad), 200) if url == ASSET and not headers else real(url, accept, headers))
        ok, msg = u.install()
        self.assertFalse(ok)
        self.assertIn("damaged", msg)
        self.assertEqual(self.read(self.app, "server.py"), b'VERSION = "9.8"\n')
        self.assertTrue(os.path.exists(os.path.join(self.app, "gone.py")))
        self.assertFalse(os.path.exists(os.path.join(self.data, updater.PENDING)))

    def test_a_locally_damaged_file_is_downloaded_again(self):
        with open(os.path.join(self.app, "index.html"), "wb") as f:
            f.write(b"<html>changed here</html>")
        ok, msg = self.make().install()
        self.assertTrue(ok, msg)
        self.check_new()
        self.assertEqual(self.whole_downloads(), [])

    def test_most_of_the_zip_changed_takes_the_whole_zip(self):
        with open(os.path.join(self.app, "studio", "big.bin"), "wb") as f:
            f.write(b"y" * 700_000)
        ok, msg = self.make().install()
        self.assertTrue(ok, msg)
        self.check_new()
        self.assertEqual(len(self.whole_downloads()), 1)
        self.assertEqual([r for r in self.requests if r[1]], [], "no pieces first")

    def test_unsafe_names_in_the_list_fall_back(self):
        listing = json.loads(json.dumps(self.list))
        listing["files"][0]["path"] = "app/../evil.py"
        ok, _ = self.make(listing=listing).install()
        self.assertTrue(ok)
        self.assertFalse(os.path.exists(os.path.join(self.root, "evil.py")))
        self.assertEqual(len(self.whole_downloads()), 1)

    def test_the_check_reads_the_file_list(self):
        u = updater.Updater("9.8", self.app, True, self.data)
        rel = {"tag_name": "v9.9", "assets": [
            {"name": "Sims.2.Tracker.zip", "browser_download_url": ASSET, "digest": "sha256:" + "a" * 64},
            {"name": "Sims.2.Tracker.files.json", "browser_download_url": LIST, "digest": "sha256:" + "b" * 64}]}
        u._get = lambda url, accept=None: RangeResponse(json.dumps(rel).encode())
        st = u.check()
        self.assertEqual((st["asset"], st["list_asset"], st["list_digest"]), (ASSET, LIST, "sha256:" + "b" * 64))
