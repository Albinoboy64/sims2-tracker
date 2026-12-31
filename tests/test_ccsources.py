"""v6.40: where custom content came from, and updates. No network: Mod The Sims is stood in for by a small
page laid out like its download pages (checked on 14 real pages, 2026-12-01) and a fake zip download."""
import http.client
import io
import json
import os
import time
import unittest
import warnings
import zipfile

from helpers import TempCase, T, bhav, package, page_html, wait_for

import cc
import ccsources
import modchanges
import server


def zip_of(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


class PageTests(unittest.TestCase):
    def test_page_numbers(self):
        for url, n in (("https://modthesims.info/d/289442/easy-sofa.html", 289442), ("http://modthesims.info/download.php?t=150276", 150276),
                       ("https://db.modthesims.info/d/97800", 97800), ("https://example.com/d/1", None), ("not a url", None)):
            self.assertEqual(ccsources.page_number(url), n, url)

    def test_reading_a_page_and_its_updates(self):
        html = page_html("Easy Sofa &amp; More", [(1001, 500, "Sofa.zip"), (1002, 600, "Extra.zip")])
        page = ccsources.read_page(42, lambda url: html)
        self.assertEqual((page["title"], [f["file"] for f in page["files"]]), ("Easy Sofa & More", [1001, 1002]))
        self.assertEqual(page["images"], ["https://thumbs.modthesims.info/getimage.php?file=111"])
        self.assertEqual([f["file"] for f in ccsources.updates_on(page, {"1001": 500, "1002": 500})], [1002], "newer upload time")
        self.assertEqual([f["file"] for f in ccsources.updates_on(page, {"1001": 500})], [1002], "a new file")
        self.assertEqual(ccsources.updates_on(page, {"1001": 500, "1002": 600}), [])

    def test_a_reply_cut_short_fails_that_page_only(self):
        """Audit CC5: http.client errors aren't OSErrors, so one page cut short ended the whole update check."""
        import tempfile
        html = page_html("Sofa", [(1001, 500, "Sofa.zip")])
        calls = []

        def fetch(url):
            calls.append(url)
            if "/d/2" in url and len(calls) > 2:
                raise http.client.IncompleteRead(b"")
            return html.replace(b"Sofa", b"Sofa 2") if "/d/2" in url else html
        with tempfile.TemporaryDirectory() as tmp:
            src = ccsources.Sources(tmp, fetch)
            src.link(1, ["a.package"], "https://modthesims.info/d/1")
            src.link(1, ["b.package"], "https://modthesims.info/d/2")
            r = src.check(1)
        self.assertEqual((r["checked"], len(r["failed"])), (2, 1))
        real = ccsources._open
        ccsources._open = lambda *a, **k: (_ for _ in ()).throw(http.client.BadStatusLine("x"))
        try:
            with self.assertRaises(OSError):
                ccsources._get("https://modthesims.info/d/1")
        finally:
            ccsources._open = real

    def test_mod_the_sims_own_hosts(self):
        for host in ("modthesims.info", "chii.modthesims.info", "skuld.modthesims2.com", "SKULD.MODTHESIMS2.COM."):
            self.assertTrue(ccsources.mts_host(host), host)
        for host in ("modthesims.info.evil.com", "evilmodthesims.info", "example.com", "", None):
            self.assertFalse(ccsources.mts_host(host), host)

    def test_a_redirect_to_plain_http_is_refused(self):
        """v6.48: after redirects the address must still be https, not only Mod The Sims."""
        import urllib.request

        class Reply(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def geturl(self):
                return "http://skuld.modthesims2.com/file.zip"
        real, ccsources._open = ccsources._open, lambda *a, **k: Reply(b"data")
        try:
            with self.assertRaises(ValueError):
                ccsources._get("https://modthesims.info/d/1")
        finally:
            ccsources._open = real

    def test_each_redirect_is_checked_before_it_is_followed(self):
        """Audit CC6: a redirect to another site (or to plain http) was fetched first and refused afterwards."""
        import urllib.request
        h = ccsources._Redirects()
        req = urllib.request.Request("https://modthesims.info/d/1")
        for bad in ("http://example.com/x", "https://example.com/x", "http://modthesims.info/d/2"):
            with self.assertRaises(ValueError, msg=bad):
                h.redirect_request(req, None, 302, "Found", {}, bad)
        self.assertIsNotNone(h.redirect_request(req, None, 302, "Found", {}, "https://thumbs.modthesims.info/x.png"))

    def test_a_download_has_a_time_limit_in_all(self):
        """Readiness review: the 30 s limit was for each read, so a site sending a byte at a time held a request for hours."""
        import io
        now = [0.0]
        def clock():
            now[0] += 100
            return now[0]
        with self.assertRaises(TimeoutError):
            ccsources.read_within(io.BytesIO(b"x" * 3_000_000), 5_000_000, 250, clock=clock)
        self.assertEqual(ccsources.read_within(io.BytesIO(b"x" * 300_000), 5_000_000, 250), b"x" * 300_000)
        self.assertEqual(len(ccsources.read_within(io.BytesIO(b"x" * 300), 100, 250)), 101)   # limit + 1, as before

    def test_only_mod_the_sims_is_fetched(self):
        for url in ("https://example.com/x", "http://modthesims.info/d/1", "https://modthesims.info.evil.com/d/1"):
            with self.assertRaises(ValueError, msg=url):
                ccsources._get(url)


class UnpackTests(TempCase):
    def test_a_zip_and_a_package(self):
        z = os.path.join(self.tmp, "mod.zip")
        with open(z, "wb") as f:
            f.write(zip_of({"mod/a.package": b"DBPF", "readme.txt": b"hi"}))
        got = ccsources.unpack(z, os.path.join(self.tmp, "out"))
        self.assertEqual([os.path.basename(p) for p in got], ["a.package"])

    def test_a_folder_link_left_by_unpacking_is_refused(self):
        """Readiness review: the check after unpacking only looked at files, so a junction an archive tool made (one its
        listing didn't show as a link) led somewhere outside, and nothing looked at what it held."""
        import _winapi
        dest, outside = os.path.join(self.tmp, "out"), os.path.join(self.tmp, "elsewhere")
        os.makedirs(dest)
        os.makedirs(outside)
        with open(os.path.join(outside, "x.package"), "wb") as f:
            f.write(b"DBPF")
        with open(os.path.join(dest, "a.package"), "wb") as f:
            f.write(b"DBPF")
        self.assertEqual(len(ccsources._unpacked(dest)), 1)
        _winapi.CreateJunction(outside, os.path.join(dest, "sub"))
        with self.assertRaisesRegex(ValueError, "link to another folder"):
            ccsources._unpacked(dest)

    def test_a_listing_says_how_much_space_it_needs(self):
        """Readiness review: a 1 MB .rar listing 1.9 GB passed the space check, which guessed three times the archive."""
        from unittest import mock
        import savebackup
        entries = [("a.package", 1_900_000_000, "file")]
        with mock.patch.object(savebackup, "free_space", return_value=2_000_000_000):
            self.assertTrue(ccsources._safe_listing("x", lambda t: entries))   # (no folder given: no space check)
            with self.assertRaisesRegex(ValueError, "enough free disk space"):
                ccsources._safe_listing("x", lambda t: entries, self.tmp)

    def test_unpacking_always_leaves_the_space_the_game_needs(self):
        """Audit SV3: an update unpacked into the data folder could fill the drive the saves are on."""
        import savebackup
        z = os.path.join(self.tmp, "mod.zip")
        with open(z, "wb") as f:
            f.write(zip_of({"mod/a.package": b"DBPF" * 1000}))
        real = savebackup.free_space
        savebackup.free_space = lambda path: savebackup.RESERVE + 10
        try:
            with self.assertRaisesRegex(ValueError, "There isn't enough free disk space"):
                ccsources.unpack(z, os.path.join(self.tmp, "out"))
        finally:
            savebackup.free_space = real
        self.assertEqual(os.listdir(os.path.join(self.tmp, "out")), [], "nothing was unpacked")

    def test_an_archive_that_escapes_its_folder_is_refused(self):
        z = os.path.join(self.tmp, "bad.zip")
        with open(z, "wb") as f:
            f.write(zip_of({"../../evil.package": b"DBPF"}))
        with self.assertRaises(ValueError):
            ccsources.unpack(z, os.path.join(self.tmp, "out"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil.package")))

    def test_an_archive_that_unpacks_to_too_much_is_refused(self):
        z = os.path.join(self.tmp, "big.zip")
        with open(z, "wb") as f:
            f.write(zip_of({"a.package": b"DBPF" + b"0" * 5000}))
        old = ccsources.MAX_UNPACKED
        ccsources.MAX_UNPACKED = 1000
        try:
            with self.assertRaises(ValueError):
                ccsources.unpack(z, os.path.join(self.tmp, "out"))
        finally:
            ccsources.MAX_UNPACKED = old
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "out", "a.package")))

    def test_two_of_one_name_in_one_folder_are_never_chosen_between(self):
        """2376: the second one in the zip was unpacked over the first, unasked; Windows doesn't tell capitals apart."""
        for second, same in (("Mod/a.package", False), ("mod/A.package", False), ("Mod/a.package", True)):
            z = os.path.join(self.tmp, "two.zip")
            with warnings.catch_warnings(), zipfile.ZipFile(z, "w") as f:
                warnings.simplefilter("ignore")   # (Python says a name is there twice)
                f.writestr("Mod/a.package", b"one")
                f.writestr(second, b"one" if same else b"two")
            with self.subTest(second=second, same=same):
                if same:
                    self.assertEqual(len(ccsources.unpack(z, os.path.join(self.tmp, "same"))), 1)
                else:
                    with self.assertRaisesRegex(ValueError, "more than one [aA].package in the same folder"):
                        ccsources.unpack(z, os.path.join(self.tmp, "out"))
        with self.assertRaisesRegex(ValueError, "more than one A.package"):
            ccsources._safe_listing("x", lambda t: [("mod/a.package", 1, "file"), ("mod\\A.package", 1, "file")])

    def test_rar_and_7z_listings_are_checked_before_unpacking(self):
        """v6.48/v6.50: .rar/.7z archives are listed first; anything landing outside, links and huge totals are
        refused, wherever they are in the listing, with Windows line endings too; a listing that can't be read
        with confidence vouches for nothing."""
        row = lambda kind, size, name: f"{kind}rw-r--r--  0 0      0 {size:>11} Jan 01  2020 {name}\r\n"
        ok = row("-", 2048, "mod/a.package") + row("-", 10, "mod/b.package")
        self.assertTrue(ccsources._safe_listing(ok.replace("\r\n", "\n"), ccsources._parse_tar))
        for bad in (row("-", 2048, "../evil.package"), row("l", 0, "mod/link -> C:/Windows"), row("-", 2048, "C:/evil.package"),
                    row("-", 99999999999, "mod/huge.package")):
            with self.assertRaises(ValueError, msg=bad):   # the bad entry first, then good ones
                ccsources._safe_listing((bad + ok).replace("\r\n", "\n"), ccsources._parse_tar)
        self.assertFalse(ccsources._safe_listing(ok + "something tar printed that isn't an entry\n", ccsources._parse_tar))
        block = lambda *fields: "\r\n".join(fields) + "\r\n\r\n"
        head = block("Path = x.7z", "Type = 7z") + "----------\r\n"
        good = block("Path = mod\\a.package", "Folder = -", "Size = 10", "Attributes = A") + block("Path = mod\\b.package", "Size = 3", "Attributes = A")
        norm = lambda t: t.replace("\r\n", "\n")   # what _run hands over
        self.assertTrue(ccsources._safe_listing(norm(head + good), ccsources._parse_7z))
        for bad in (block("Path = ..\\..\\evil.package", "Size = 1", "Attributes = A"),
                    block("Path = mod\\link", "Size = 0", "Attributes = A -lrwxrwxrwx"),
                    block("Path = mod\\link", "Size = 0", "Mode = lrwxrwxrwx"),
                    block("Path = mod\\link", "Size = 0", "Symbolic Link = C:\\Windows", "Attributes = A")):
            with self.assertRaises(ValueError, msg=bad):
                ccsources._safe_listing(norm(head + bad + good), ccsources._parse_7z)
        self.assertFalse(ccsources._safe_listing(norm(good), ccsources._parse_7z), "no ---------- line: not a listing")
        dashes = block("Path = C:\\mods\\old----------new.7z", "Type = 7z") + "----------\r\n"   # dashes in the archive's own name
        self.assertTrue(ccsources._safe_listing(norm(dashes + good), ccsources._parse_7z), "split at the separator line, not inside the header")
        self.assertFalse(ccsources._safe_listing(None, ccsources._parse_tar), "couldn't list: try the other tool")

    def test_real_listings_of_a_crafted_archive(self):
        """With Windows' own tar and 7-Zip (when installed): an archive whose first entry escapes is refused by both."""
        zp = os.path.join(self.tmp, "bad.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("../evil.package", b"DBPF")
            z.writestr("mod/a.package", b"DBPF")
            z.writestr("mod/b.package", b"DBPF")
        tried = 0
        for tool, cmd, parse in (("tar", ["-tvf"], ccsources._parse_tar), ("7z", ["l", "-slt"], ccsources._parse_7z)):
            exe = ccsources._tool(tool)
            if not exe:
                continue
            tried += 1
            with self.assertRaises(ValueError, msg=tool):
                ccsources._safe_listing(ccsources._run([exe, *cmd, zp]), parse)
        if not tried:
            self.skipTest("neither tar nor 7-Zip is on this PC")

    def test_a_tool_that_never_finishes_is_stopped(self):
        """Audit M4: tar and 7-Zip had no time limit, so a damaged archive could leave the tracker waiting for ever."""
        import sys
        t0 = time.time()
        self.assertIsNone(ccsources._call([sys.executable, "-c", "import time; time.sleep(30)"], 0.5))
        self.assertLess(time.time() - t0, 10)

    def test_a_password_protected_archive_is_refused_without_asking(self):
        """Audit M4: 7-Zip waited for a password nobody could type. Made here with 7-Zip itself (no download)."""
        import subprocess
        seven = ccsources._tool("7z")
        if not seven:
            self.skipTest("7-Zip isn't on this PC")
        src = os.path.join(self.tmp, "mod.package")
        with open(src, "wb") as f:
            f.write(b"DBPF" + b"\0" * 60)
        arc = os.path.join(self.tmp, "locked.7z")
        subprocess.run([seven, "a", "-pSECRET", "-mhe=on", arc, src], capture_output=True, check=True, creationflags=0x08000000)
        out = os.path.join(self.tmp, "out")
        t0 = time.time()
        with self.assertRaises(ValueError):
            ccsources.unpack(arc, out)
        self.assertLess(time.time() - t0, 30)
        self.assertEqual(os.listdir(out), [], "nothing half-unpacked is left")

    def test_other_files_are_refused(self):
        with self.assertRaises(ValueError):
            ccsources.unpack(os.path.join(self.tmp, "setup.exe"), os.path.join(self.tmp, "out"))


class InstallTests(TempCase):
    def test_install_then_undo(self):
        dl = os.path.join(self.game, "Downloads")
        old = package(os.path.join(dl, "Hacks", "sofa.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Old"), False)])
        new = package(os.path.join(self.tmp, "new", "sofa.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("New"), False)])
        before = modchanges.snapshot(dl)
        ch = modchanges.Changes(self.data)
        self.assertEqual(ch.install(self.inst, dl, new, os.path.join("Hacks", "sofa.package")), os.path.join("Hacks", "sofa.package"))
        self.assertEqual(modchanges.sha256(old), modchanges.sha256(new), "the new file is in place")
        with self.assertRaises(ValueError):
            ch.install(self.inst, dl, new, os.path.join("..", "outside.package"))
        r = ch.undo(self.inst)
        self.assertEqual(r["differences"], [])
        self.assertEqual(modchanges.snapshot(dl), before, "the old file is back, exactly")


class UpdateRouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        package(os.path.join(self.dl, "Hacks", "sofa.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Old"), False)])
        self.page = page_html("Easy Sofa", [(1001, 500, "Sofa.zip")])
        new = io.BytesIO()
        with open(package(os.path.join(self.tmp, "new", "sofa.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("New"), False)]), "rb") as f:
            self.new_pkg = f.read()
        self.zip = zip_of({"Sofa/sofa.package": self.new_pkg})
        self.fetched = []

        def fake_get(url, limit=0):
            self.fetched.append(url)
            if "getfile.php" in url:
                return self.zip
            return self.page
        self._get, ccsources._get = ccsources._get, fake_get
        self._packages, cc.GameParts._packages = cc.GameParts._packages, staticmethod(lambda: [])
        self._game, server.game_start_time = server.game_start_time, lambda: None
        self.httpd = self.start_server()
        self.httpd.app.sources.fetch = fake_get
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        ccsources._get, cc.GameParts._packages, server.game_start_time = self._get, self._packages, self._game
        super().tearDown()

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=None if body is None else json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_link_check_update_and_undo(self):
        rel = os.path.join("Hacks", "sofa.package")
        code, r = self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "link", "files": [rel], "url": "https://modthesims.info/d/289442"})
        self.assertEqual((code, r["source"]["title"]), (200, "Easy Sofa"))
        self.assertEqual(self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "check"})[1]["updates"], [])
        self.page = page_html("Easy Sofa v2", [(1001, 900, "Sofa.zip")])      # the creator uploaded a new version
        found = self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "check"})[1]["updates"]
        self.assertEqual([(u["page"], u["files"]) for u in found], [(289442, [rel])])
        self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "pages": [289442]})[0], 200)
        job = wait_for(lambda: (lambda j: j if j["state"] != "running" else None)(self.req("GET", f"/api/ccsources?instance={self.inst}")[1]["update"]), "the update")
        self.assertEqual(job["state"], "ready", job)
        self.assertEqual([[r_ for r_, _ in it["replace"]] for it in job["items"]], [[rel]])
        with open(os.path.join(self.dl, rel), "rb") as f:
            self.assertNotEqual(f.read(), self.new_pkg, "nothing changes until you click Install")
        code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "install"})
        self.assertEqual(r["installed"], [rel])
        with open(os.path.join(self.dl, rel), "rb") as f:
            self.assertEqual(f.read(), self.new_pkg)
        self.assertEqual(self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "check"})[1]["updates"], [], "up to date now")
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        with open(os.path.join(self.dl, rel), "rb") as f:
            self.assertNotEqual(f.read(), self.new_pkg, "Undo brings the old version back")
        self.assertTrue(all("modthesims.info" in u for u in self.fetched))

    def test_add_a_new_item_from_a_page(self):
        """Studio 0.79: a page the player pasted, the downloads they picked, into its own folder, with Undo."""
        self.page = page_html("Easy Sofa: Comfy / edition?", [(1001, 500, "Sofa.zip"), (1002, 500, "Other.zip")])
        code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "look", "url": "https://modthesims.info/d/289442/easy-sofa.html"})
        self.assertEqual((code, r["title"], [f["file"] for f in r["files"]], r["have"]), (200, "Easy Sofa: Comfy / edition?", [1001, 1002], []))
        for bad in ("https://example.com/d/1", "", None, 5, "x" * 600):
            self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "look", "url": bad})[0], 400, bad)
        for bad in ([], None, ["1001"], [True], list(range(60))):
            self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "add", "url": "https://modthesims.info/d/289442", "files": bad})[0], 400, bad)
        self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "add", "url": "https://modthesims.info/d/289442", "files": [1001]})[0], 200)
        job = wait_for(lambda: (lambda j: j if j["state"] != "running" else None)(self.req("GET", f"/api/ccsources?instance={self.inst}")[1]["update"]), "the download")
        self.assertEqual(job["state"], "ready", job)
        home = os.path.join("Sims 2 Tracker downloads", "Easy Sofa Comfy edition")
        self.assertEqual(job["folder"], home)
        rel = os.path.join(home, "sofa.package")
        self.assertEqual([[r_ for r_, _ in it["add"]] for it in job["items"]], [[rel]])
        self.assertEqual([(f["kind"], f["files"]) for f in job["problems"]], [("conflict", [os.path.join("Hacks", "sofa.package"), rel])])
        self.assertEqual(job["damaged"], [])
        self.assertFalse(os.path.exists(os.path.join(self.dl, home)), "nothing changes until you click Install")
        code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "install"})
        self.assertEqual((code, r["installed"]), (200, [rel]))
        with open(os.path.join(self.dl, rel), "rb") as f:
            self.assertEqual(f.read(), self.new_pkg)
        self.assertEqual(self.httpd.app.sources.all(self.inst)[rel]["page"], 289442, "linked to its page, for updates")
        self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "look", "url": "https://modthesims.info/d/289442"})[1]["have"], [rel])
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        self.assertFalse(os.path.exists(os.path.join(self.dl, rel)), "Undo takes it out again")
        self.assertTrue(all("modthesims.info" in u for u in self.fetched))

    def test_a_damaged_download_isnt_installed(self):
        if not __import__("ccscan").deep_available():
            self.skipTest("Studio isn't part of this copy")
        from studio import dbpf_write as w
        from test_ccwriter import an_anim
        bad = list(an_anim())
        bad[4] = bad[4][:-6]
        self.zip = zip_of({"dance.package": w.package_bytes([tuple(bad)])})
        self.page = page_html("Dance", [(1001, 500, "Dance.zip")])
        self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "add", "url": "https://modthesims.info/d/5", "files": [1001]})
        job = wait_for(lambda: (lambda j: j if j["state"] != "running" else None)(self.req("GET", f"/api/ccsources?instance={self.inst}")[1]["update"]), "the download")
        self.assertEqual([d["file"] for d in job["damaged"]], [os.path.join("Sims 2 Tracker downloads", "Dance", "dance.package")])
        code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "install"})
        self.assertEqual(code, 409)
        self.assertIn("damaged inside", r["error"])
        self.assertFalse(os.path.exists(os.path.join(self.dl, "Sims 2 Tracker downloads")))
        self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "cancel"})[0], 200)

    def test_cancel_while_an_update_is_got_ready_stops_it(self):
        """Audit SV14: Cancel while an update was being got ready said ok and did nothing."""
        import threading as _threading
        gate, inside, real = _threading.Event(), _threading.Event(), ccsources._get

        def slow(url, limit=0):
            inside.set()
            gate.wait(10)
            return real(url, limit)
        ccsources._get = slow
        try:
            self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "pages": [289442]})[0], 200)
            self.assertTrue(inside.wait(10), "the download started")
            code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "cancel"})
            self.assertEqual((code, r), (200, {"ok": True, "stopping": True}))
            work = self.httpd.app.updates[self.inst]["_work"]
            gate.set()
            job = wait_for(lambda: (lambda j: j if j["state"] == "idle" else None)(self.req("GET", f"/api/ccsources?instance={self.inst}")[1]["update"]), "the cancel")
        finally:
            gate.set()
            ccsources._get = real
        self.assertEqual(job["state"], "idle")
        self.assertFalse(os.path.exists(work), "its work folder went too")

    def ready(self):
        return wait_for(lambda: (lambda j: j if j["state"] != "running" else None)(self.req("GET", f"/api/ccsources?instance={self.inst}")[1]["update"]), "the update")

    def test_a_picked_update_for_a_file_from_another_site_touches_only_that_item(self):
        """Audit P9: files linked to sites other than Mod The Sims have no page, so all of them were grouped
        together, and a picked update replaced an unrelated file with the same name."""
        hair, sofa = os.path.join("Hair", "AAA", "hair.package"), os.path.join("Hacks", "sofa.package")
        package(os.path.join(self.dl, hair), [(T["BHAV"], 0x7FD46CD0, 0x20, bhav("Hair"), False)])
        self.httpd.app.sources.link(self.inst, [hair], "https://example.org/hair")
        self.httpd.app.sources.link(self.inst, [sofa], "https://example.net/sofa")
        files = {}
        for name, inst in (("hair.package", 0x21), ("sofa.package", 0x10), ("sofa_extra.package", 0x22)):
            with open(package(os.path.join(self.tmp, "p", name), [(T["BHAV"], 0x7FD46CD0, inst, bhav(name), False)]), "rb") as f:
                files[name] = f.read()
        picked = os.path.join(self.tmp, "picked.zip")
        with open(picked, "wb") as f:
            f.write(zip_of(files))
        real, server.pick_file = server.pick_file, lambda *a, **k: picked
        try:
            self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "file": sofa})[0], 200)
            job = self.ready()
        finally:
            server.pick_file = real
        self.assertEqual(job["state"], "ready", job)
        it = job["items"][0]
        self.assertEqual([r_ for r_, _ in it["replace"]], [sofa])
        self.assertEqual(sorted(r_ for r_, _ in it["add"]), [os.path.join("Hacks", "hair.package"), os.path.join("Hacks", "sofa_extra.package")],
                         "the rest go next to the sofa, not over the hair or into its folder")

    def test_cancel_while_installing_is_refused_and_a_ready_update_is_tidied(self):
        """Audit P9: Cancel during Install deleted the files being installed; a new update left a ready one's work
        folder behind."""
        self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "link", "files": [os.path.join("Hacks", "sofa.package")],
                                            "url": "https://modthesims.info/d/289442"})
        self.page = page_html("Easy Sofa v2", [(1001, 900, "Sofa.zip")])
        self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "pages": [289442]})
        self.assertEqual(self.ready()["state"], "ready")
        work = self.httpd.app.updates[self.inst]["_work"]
        self.httpd.app.updates[self.inst]["state"] = "installing"
        code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "cancel"})
        self.assertEqual(code, 409)
        self.assertTrue(os.path.isdir(work), "its files stay while they're installed")
        self.httpd.app.updates[self.inst]["state"] = "ready"   # the page reloaded while the Install question was open
        self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "pages": [289442]})
        self.assertFalse(os.path.exists(work), "the old ready update's work folder went")
        self.assertEqual(self.ready()["state"], "ready")

    def test_install_errors_are_in_plain_words(self):
        self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "link", "files": [os.path.join("Hacks", "sofa.package")],
                                            "url": "https://modthesims.info/d/289442"})
        self.page = page_html("Easy Sofa v2", [(1001, 900, "Sofa.zip")])
        self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "pages": [289442]})
        self.assertEqual(self.ready()["state"], "ready")
        real = modchanges.shutil.copy2

        def refused(*a, **k):
            raise PermissionError(13, "Permission denied", a[1])
        modchanges.shutil.copy2 = refused
        try:
            code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "install"})
        finally:
            modchanges.shutil.copy2 = real
        self.assertEqual(r["installed"], [])
        self.assertNotIn("Errno", r["errors"][0])
        self.assertIn("Couldn't install it: Windows refused access to a file. Try again.", r["errors"][0])
        with open(os.path.join(self.dl, "Hacks", "sofa.package"), "rb") as f:
            self.assertNotEqual(f.read(), self.new_pkg)
        self.assertTrue(os.path.isfile(os.path.join(self.dl, "Hacks", "sofa.package")), "the old file is still in place")

    def test_a_download_goes_in_whole_or_not_at_all(self):
        """(Phase 7 item 9) A download with two files whose second couldn't go in left the first in Downloads (half a
        mod), and the file it replaced set aside. Now neither stays, and the old file is back."""
        with open(package(os.path.join(self.tmp, "new", "table.package"), [(T["BHAV"], 0x7FD46CD0, 0x11, bhav("Table"), False)]), "rb") as f:
            self.zip = zip_of({"Sofa/sofa.package": self.new_pkg, "Sofa/table.package": f.read()})
        self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "link", "files": [os.path.join("Hacks", "sofa.package")],
                                            "url": "https://modthesims.info/d/289442"})
        self.page = page_html("Easy Sofa v2", [(1001, 900, "Sofa.zip")])
        self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare", "pages": [289442]})
        job = self.ready()
        self.assertEqual(job["state"], "ready")
        self.assertEqual(sum(len(it["replace"]) + len(it["add"]) for it in job["items"]), 2, job["items"])
        before = modchanges.snapshot(self.dl)
        real, calls = modchanges.shutil.copy2, []

        def second_refused(src, dst, *a, **k):
            calls.append(dst)
            if len(calls) == 2:
                raise PermissionError(13, "Permission denied", dst)
            return real(src, dst, *a, **k)
        modchanges.shutil.copy2 = second_refused
        try:
            code, r = self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "install"})
        finally:
            modchanges.shutil.copy2 = real
        self.assertEqual(r["installed"], [])
        self.assertTrue(any("Nothing from Easy Sofa v2 was put in" in e for e in r["errors"]), r["errors"])
        self.assertEqual(modchanges.snapshot(self.dl), before, "Downloads exactly as it was")

    def test_bad_requests(self):
        for body in ({"instance": self.inst, "action": "link", "files": ["Hacks\\\\sofa.package"], "url": "javascript:alert(1)"},
                     {"instance": self.inst, "action": "link", "files": ["..\\\\x.package"], "url": "https://modthesims.info/d/1"},
                     {"instance": self.inst, "action": "zap"}):
            self.assertEqual(self.req("POST", "/api/ccsources", body)[0], 400, body)
        self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "install"})[0], 409, "nothing ready")
        self.assertEqual(self.req("POST", "/api/ccupdate", {"instance": self.inst, "action": "prepare"})[0], 400)


if __name__ == "__main__":
    unittest.main()
