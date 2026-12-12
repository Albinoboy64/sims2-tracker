"""v6.41: mods that can't be downloaded again are kept for good (the Mod Archive), and mod-list backups."""
import http.client
import json
import os
import time
import unittest

from helpers import TempCase, T, bhav, package, page_html, wait_for

import ccsources
import modarchive
import modchanges
import server


class ArchiveTests(TempCase):
    def test_kept_once_listed_and_deleted(self):
        arch = modarchive.Archive(self.data)
        a = package(os.path.join(self.tmp, "a", "mod.package"), [(T["BHAV"], 1, 1, bhav("A"), False)])
        e = arch.add(self.inst, a, os.path.join("Hacks", "mod.package"), {"url": "https://example.com", "title": "Example"}, "test")
        self.assertFalse(os.path.exists(a), "moved into the archive")
        self.assertTrue(os.path.isfile(arch.get(e["id"])["path"]))
        again = package(os.path.join(self.tmp, "b", "copy.package"), [(T["BHAV"], 1, 1, bhav("A"), False)])
        self.assertEqual(arch.add(self.inst, again, "copy.package")["id"], e["id"], "the same bytes are kept once")
        self.assertEqual(len(arch.list(self.inst)), 1)
        self.assertTrue(arch.delete(e["id"]))
        self.assertEqual(arch.list(), [])


    def test_the_same_mod_from_two_games_is_listed_for_both(self):
        """Audit CC1: the same bytes put aside from a second game stay in that game's archive, with its own path."""
        arch = modarchive.Archive(self.data)
        one = arch.add(1, package(os.path.join(self.tmp, "a", "mod.package"), [(T["BHAV"], 1, 1, bhav("A"), False)]), os.path.join("Hacks", "mod.package"))
        src = package(os.path.join(self.tmp, "b", "mod.package"), [(T["BHAV"], 1, 1, bhav("A"), False)])
        two = arch.add(2, src, os.path.join("Other", "mod.package"), {"url": "https://example.com/x", "title": "X"})
        self.assertFalse(os.path.exists(src))
        self.assertNotEqual(one["id"], two["id"])
        [mine] = arch.list(2)
        self.assertEqual((mine["rel"], mine["source"]["title"]), (os.path.join("Other", "mod.package"), "X"))
        self.assertEqual(arch.list(2)[0]["path"], arch.list(1)[0]["path"], "the bytes are stored once")
        self.assertTrue(os.path.isfile(mine["path"]))
        self.assertTrue(arch.delete(one["id"]))
        self.assertTrue(os.path.isfile(arch.list(2)[0]["path"]), "deleting game 1's entry keeps game 2's file")
        self.assertTrue(arch.delete(two["id"]))
        self.assertFalse(os.path.exists(mine["path"]))


class ArchiveSafetyTests(TempCase):
    def test_a_kept_copy_that_has_gone_doesnt_lose_the_file(self):
        """v6.48: the same bytes kept before, but that copy was deleted by hand: this one is kept, not thrown away."""
        arch = modarchive.Archive(self.data)
        first = arch.add(self.inst, package(os.path.join(self.tmp, "a", "mod.package"), [(T["BHAV"], 1, 1, bhav("A"), False)]), "mod.package")
        os.remove(arch.get(first["id"])["path"])
        again = package(os.path.join(self.tmp, "b", "mod.package"), [(T["BHAV"], 1, 1, bhav("A"), False)])
        e = arch.add(self.inst, again, "mod.package")
        self.assertTrue(os.path.isfile(arch.get(e["id"])["path"]))
        self.assertEqual(len(arch.list()), 1)

    def test_a_full_drive_stops_a_backup_with_files(self):
        import savebackup
        dl = os.path.join(self.game, "Downloads")
        package(os.path.join(dl, "a.package"), [(T["BHAV"], 1, 1, bhav("A"), False)])
        real, savebackup.free_space = savebackup.free_space, lambda p: 1000
        try:
            with self.assertRaises(ValueError):
                modarchive.Backups(self.data).make(self.inst, dl, {}, with_files=True)
            self.assertEqual(modarchive.Backups(self.data).make(self.inst, dl, {}, with_files=False)["count"], 1, "the list alone needs no room check")
            root = modarchive.Backups(self.data)._dir(self.inst)
            self.assertFalse([n for n in os.listdir(root) if n.endswith(".tracker-part")], "a refused backup leaves nothing half-made")
        finally:
            savebackup.free_space = real


class BackupTests(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        package(os.path.join(self.dl, "a.package"), [(T["BHAV"], 1, 1, bhav("A"), False)])
        package(os.path.join(self.dl, "Hair", "b.package"), [(T["BHAV"], 1, 2, bhav("B"), False)])
        self.bk = modarchive.Backups(self.data)

    def test_with_files_and_putting_back(self):
        info = self.bk.make(self.inst, self.dl, {}, with_files=True)
        self.assertEqual((info["count"], info["with_files"]), (2, True))
        os.remove(os.path.join(self.dl, "Hair", "b.package"))
        miss = self.bk.missing(self.inst, info["name"], self.dl)
        self.assertEqual([r[0] for r in miss], [os.path.join("Hair", "b.package")])
        got = self.bk.extract(self.inst, info["name"], [r[0] for r in miss], os.path.join(self.tmp, "x"))
        self.assertEqual(modchanges.sha256(got[os.path.join("Hair", "b.package")]), miss[0][2])

    def test_putting_back_checks_the_list_before_writing(self):
        """Audit C1: a file not in the backup's list was written first and only then refused (or raised KeyError)."""
        info = self.bk.make(self.inst, self.dl, {}, with_files=True)
        dest = os.path.join(self.tmp, "x")
        for rels in ([os.path.join("..", "evil.package")], ["nothere.package"]):
            with self.assertRaisesRegex(ValueError, "nothing was put back"):
                self.bk.extract(self.inst, info["name"], rels, dest)
        self.assertFalse(os.path.exists(dest), "nothing was written")

    def test_putting_back_leaves_room_for_the_game_to_save(self):
        """Audit P9: unpacking a backup wasn't checked against the 1 GB the game needs (rule SV3)."""
        import savebackup
        info = self.bk.make(self.inst, self.dl, {}, with_files=True)
        dest = os.path.join(self.tmp, "x")
        real = savebackup.free_space
        savebackup.free_space = lambda p: 10 ** 7
        try:
            with self.assertRaisesRegex(ValueError, "free disk space"):
                self.bk.extract(self.inst, info["name"], ["a.package"], dest)
        finally:
            savebackup.free_space = real
        self.assertFalse(os.path.exists(dest), "nothing was written")

    def test_two_backups_in_the_same_second_are_both_kept(self):
        """Audit CC8: a second mod-list backup in the same second failed and left its work folder."""
        import time as _time
        real = modarchive.time.time
        modarchive.time.time = lambda: 1767261600.0
        try:
            a = self.bk.make(self.inst, self.dl, {})
            b = self.bk.make(self.inst, self.dl, {})
        finally:
            modarchive.time.time = real
        self.assertNotEqual(a["name"], b["name"])
        self.assertEqual(len(self.bk.list(self.inst)), 2)
        self.assertFalse([n for n in os.listdir(self.bk._dir(self.inst)) if n.endswith(".tracker-part")])

    def test_list_only_and_delete(self):
        info = self.bk.make(self.inst, self.dl, {"a.package": {"title": "A mod"}}, with_files=False)
        self.assertFalse(info["with_files"])
        self.assertEqual([b["name"] for b in self.bk.list(self.inst)], [info["name"]])
        with self.assertRaises(ValueError):
            self.bk.missing(self.inst, "..\\..\\data", self.dl)
        self.bk.delete(self.inst, info["name"])
        self.assertEqual(self.bk.list(self.inst), [])


class RouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        package(os.path.join(self.dl, "linked.package"), [(T["BHAV"], 1, 1, bhav("Linked"), False)])
        package(os.path.join(self.dl, "unknown.package"), [(T["BHAV"], 1, 2, bhav("Unknown"), False)])
        self.page = page_html("A Mod", [(1001, 500, "Mod.zip")])
        self._get, ccsources._get = ccsources._get, lambda url, limit=0: self.page
        self._game, server.game_start_time = server.game_start_time, lambda: None
        self.httpd = self.start_server()
        self.httpd.app.sources.fetch = ccsources._get
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        ccsources._get, server.game_start_time = self._get, self._game
        super().tearDown()

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=None if body is None else json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_only_what_can_be_downloaded_again_is_binned(self):
        self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "link", "files": ["linked.package"], "url": "https://modthesims.info/d/42"})
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["linked.package", "unknown.package"]})
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "confirm"})
        self.assertEqual((code, r["kept"]), (200, 1))
        arch = self.req("GET", f"/api/ccarchive?instance={self.inst}")[1]["archive"]
        self.assertEqual([e["name"] for e in arch], ["unknown.package"])

    def test_a_page_that_is_gone_means_kept(self):
        self.req("POST", "/api/ccsources", {"instance": self.inst, "action": "link", "files": ["linked.package"], "url": "https://modthesims.info/d/42"})
        self.page = page_html("A Mod", [(2002, 900, "Other.zip")])      # the creator took that download down
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["linked.package"]})
        self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "confirm"})[1]["kept"], 1)

    def test_put_back_from_the_archive_can_be_undone(self):
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["unknown.package"]})
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "confirm"})
        item = self.req("GET", f"/api/ccarchive?instance={self.inst}")[1]["archive"][0]["id"]
        code, r = self.req("POST", "/api/ccarchive", {"instance": self.inst, "action": "archive_restore", "id": item})
        self.assertEqual(r["installed"], ["unknown.package"])
        self.assertTrue(os.path.exists(os.path.join(self.dl, "unknown.package")))
        self.assertEqual(len(self.req("GET", f"/api/ccarchive?instance={self.inst}")[1]["archive"]), 1, "the kept copy stays")
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        self.assertFalse(os.path.exists(os.path.join(self.dl, "unknown.package")))

    def test_the_choice_and_a_backup_put_back(self):
        self.assertIsNone(self.req("GET", f"/api/ccarchive?instance={self.inst}")[1]["choice"], "not asked yet")
        self.req("POST", "/api/ccarchive", {"instance": self.inst, "action": "choice", "value": "files"})
        st = wait_for(lambda: (lambda s: s if s["backups"] else None)(self.req("GET", f"/api/ccarchive?instance={self.inst}")[1]), "the backup")
        self.assertEqual((st["choice"], st["backups"][0]["with_files"]), ("files", True))
        os.remove(os.path.join(self.dl, "linked.package"))
        code, r = self.req("POST", "/api/ccarchive", {"instance": self.inst, "action": "restore_backup", "name": st["backups"][0]["name"]})
        self.assertEqual(r["installed"], ["linked.package"])
        self.assertTrue(os.path.exists(os.path.join(self.dl, "linked.package")))

    def test_a_backup_put_back_is_checked_for_space_before_the_first_file(self):
        """Audit P9: putting back a whole Downloads folder could fill the drive halfway through."""
        import savebackup
        self.req("POST", "/api/ccarchive", {"instance": self.inst, "action": "choice", "value": "files"})
        st = wait_for(lambda: (lambda s: s if s["backups"] else None)(self.req("GET", f"/api/ccarchive?instance={self.inst}")[1]), "the backup")
        os.remove(os.path.join(self.dl, "linked.package"))
        real = savebackup.free_space
        savebackup.free_space = lambda p: 10 ** 7
        try:
            code, r = self.req("POST", "/api/ccarchive", {"instance": self.inst, "action": "restore_backup", "name": st["backups"][0]["name"]})
        finally:
            savebackup.free_space = real
        self.assertEqual((code, r["installed"]), (400, []))
        self.assertIn("free disk space", r["error"])
        self.assertFalse(os.path.exists(os.path.join(self.dl, "linked.package")))
        incoming = os.path.join(self.data, modchanges.ROOT_NAME, "_incoming")
        self.assertEqual(os.listdir(incoming) if os.path.isdir(incoming) else [], [], "no work folder left")

    def test_bad_requests(self):
        for body in ({"instance": self.inst, "action": "choice", "value": "maybe"}, {"instance": self.inst, "action": "zap"}):
            self.assertEqual(self.req("POST", "/api/ccarchive", body)[0], 400, body)
        self.assertEqual(self.req("POST", "/api/ccarchive", {"instance": self.inst, "action": "delete_backup", "name": "..\\\\x"})[0], 404)
        self.assertEqual(self.req("POST", "/api/ccarchive", {"instance": self.inst, "action": "archive_restore", "id": "nope"})[0], 404)


if __name__ == "__main__":
    unittest.main()
