"""The check of the last mends (31 Dec 2026): set aside, Undo and the Mod archive through the tracker's own routes, with a
made item's record where Studio keeps it and files that really are held open (2374, 2375, 2393)."""
import http.client
import json
import os
import unittest
from unittest import mock

from helpers import TempCase, T, bhav, make_hood, package

import discovery
import hoodversions
import madefiles
import modchanges
import server
from studio import dbpf_write, studio_server

MADE = "s2t_x.package"


class Routes(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        for name in ("a.package", "b.package", "c.package"):
            package(os.path.join(self.dl, name), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav(name), False)])
        make_hood(self.hoods_dir, self.CODE)
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT OR REPLACE INTO hoods (id, name, stamp, ingested_at, decoder) VALUES (?,?,?,?,?)", (self.home, "Pleasantview", 1, 1, 1))
        for p in (mock.patch.object(server, "STUDIO", studio_server), mock.patch.object(server, "game_start_time", lambda: None),
                  mock.patch.object(server, "running_game", lambda *a: None), mock.patch.object(discovery, "install_for", lambda *a, **k: self.tmp)):
            p.start()
            self.addCleanup(p.stop)
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]
        self.changes = self.httpd.app.changes

    def post(self, path, **body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("POST", path, json.dumps({"instance": self.inst, **body}), {"Content-Type": "application/json"})
        r = c.getresponse()
        out = r.status, json.loads(r.read() or b"null")
        c.close()
        return out

    def made(self):
        """A made item in the game, recorded where Studio records it."""
        self.rel = os.path.join(dbpf_write.FOLDER, MADE)
        self.path = package(os.path.join(self.dl, self.rel), [(T["BHAV"], 0x7FD46CD0, 0x20, bhav("m"), False)])
        self.record = madefiles.record_path(self.data, self.game)
        os.makedirs(os.path.dirname(self.record))
        with open(self.record, "w", encoding="utf-8") as f:
            json.dump({"made": [{"file": MADE, "what": "Red bob", "sha256": dbpf_write.sha256(self.path), "kind": "recolour", "state": "saved", "made": 1}]}, f)

    def undo_made(self):
        return self.post("/api/studio/recolour/undo", hood=self.home, file=MADE)[1]

    def in_the_game(self):
        return [r["file"] for r in madefiles.all_made(self.data, self.game) if not r.get("undone")]

    def test_a_made_item_set_aside_keeps_its_undo(self):
        self.made()
        self.assertEqual(self.post("/api/mods", action="aside", files=[self.rel])[0], 200)
        self.assertFalse(os.path.exists(self.path))
        self.assertIn("is set aside in the Downloads check", self.undo_made()["error"])
        self.assertEqual(self.post("/api/mods", action="undo")[0], 200)
        self.assertTrue(os.path.exists(self.path))
        self.assertTrue(self.undo_made()["ok"])
        self.assertFalse(os.path.exists(self.path))

    def test_so_does_one_the_search_set_aside(self):
        self.made()
        for name in ("a.package", "b.package", "c.package"):
            os.remove(os.path.join(self.dl, name))
        self.assertEqual(self.post("/api/halves", action="start")[0], 200)
        self.assertFalse(os.path.exists(self.path))
        self.assertIn("is set aside", self.undo_made()["error"])
        self.assertEqual(self.post("/api/halves", action="stop")[0], 200)
        self.assertTrue(self.undo_made()["ok"])

    def test_one_put_back_from_the_mod_archive_can_be_undone_again(self):
        self.made()
        self.post("/api/mods", action="aside", files=[self.rel])
        self.assertEqual(self.post("/api/mods", action="confirm")[1]["kept"], 1)
        self.assertTrue(self.undo_made()["gone"], "it isn't in the game, so it leaves the list")
        self.assertEqual(self.in_the_game(), [])
        item = self.httpd.app.archive.list(self.inst)[0]["id"]
        self.assertEqual(self.post("/api/ccarchive", action="archive_restore", id=item)[0], 200)
        self.assertTrue(os.path.exists(self.path))
        self.assertEqual(self.in_the_game(), [MADE])
        self.assertIn(f"{dbpf_write.FOLDER}/{MADE}", madefiles.made_in_downloads(self.data, self.game))
        self.assertTrue(self.undo_made()["ok"])
        self.assertFalse(os.path.exists(self.path))
        self.assertEqual(self.in_the_game(), [])

    def test_only_the_very_file_counts_as_back(self):
        self.made()
        os.remove(self.path)
        self.assertTrue(self.undo_made()["gone"])
        package(self.path, [(T["BHAV"], 0x7FD46CD0, 0x21, bhav("another"), False)])
        self.assertEqual(self.in_the_game(), [])

    def sets(self):
        self.assertIsNone(self.changes.status(self.inst))
        at = os.path.join(self.data, modchanges.ROOT_NAME, f"game-{self.inst}")
        return [e.name for e in os.scandir(at) if e.is_dir()] if os.path.isdir(at) else []

    @unittest.skipUnless(os.name == "nt", "Windows holds an open file")
    def test_a_file_held_open_leaves_no_empty_set(self):
        a = os.path.join(self.dl, "a.package")
        new = package(os.path.join(self.tmp, "new.package"), [(T["BHAV"], 0x7FD46CD0, 0x30, bhav("new"), False)])
        with open(a, "rb"):
            self.assertGreaterEqual(self.post("/api/mods", action="aside", files=["a.package"])[0], 400)
            self.assertEqual(self.sets(), [])
            self.assertGreaterEqual(self.post("/api/mods", action="load_last", file="a.package", others=["b.package"])[0], 400)
            self.assertEqual(self.sets(), [])
            with self.assertRaises((OSError, ValueError)):
                self.changes.install(self.inst, self.dl, new, "a.package")
            self.assertEqual(self.sets(), [])
        self.assertEqual(sorted(os.listdir(self.dl)), ["a.package", "b.package", "c.package"])
        self.assertEqual(self.post("/api/mods", action="aside", files=["a.package"])[0], 200)
        self.assertEqual(len(self.changes.status(self.inst)["actions"]), 1)

    @unittest.skipUnless(os.name == "nt", "Windows holds an open file")
    def test_nor_in_the_next_half_of_a_search(self):
        self.assertEqual(self.post("/api/halves", action="start")[0], 200)
        away = [n for n in ("a.package", "b.package", "c.package") if not os.path.exists(os.path.join(self.dl, n))]
        held = [open(os.path.join(self.dl, n), "rb") for n in os.listdir(self.dl)]
        try:
            code, got = self.post("/api/halves", action="answer", still=True)
        finally:
            for f in held:
                f.close()
        self.assertGreaterEqual(code, 400, (away, got))
        self.assertEqual(self.sets(), [])
        self.assertEqual(self.post("/api/halves", action="answer", still=True)[0], 200)

    def test_files_that_have_already_gone_leave_no_empty_set(self):
        self.assertEqual(self.changes.put_aside(self.inst, self.dl, ["gone.package"], "test"), 0)
        self.assertEqual(self.sets(), [])

    def test_a_set_the_recycle_bin_refuses_can_still_be_undone(self):
        """2393: its long names were shortened first, and Undo said the mod was missing and threw its only copy away."""
        for d in ("first", "second"):
            package(os.path.join(self.dl, d + " long folder name" * 3, "mod.package"), [(T["BHAV"], 0x7FD46CD0, 0x40, bhav(d), False)])
        before = {r[0]: r[2] for r in modchanges.snapshot(self.dl)}
        deep = [r for r in before if "long folder" in r]
        self.post("/api/mods", action="aside", files=[deep[0], "a.package"])
        limit = len(self.changes.status(self.inst)["folder"]) + 30
        with mock.patch.object(hoodversions, "BIN_PATH", limit), mock.patch.object(hoodversions, "recycle", side_effect=ValueError("no")):
            with self.assertRaises(ValueError):
                self.changes.confirm(self.inst)
            self.assertEqual(self.post("/api/mods", action="aside", files=[deep[1]])[0], 200)
            with self.assertRaises(ValueError):   # (shortened a second time: the first one's short name isn't used again)
                self.changes.confirm(self.inst)
            folder = os.path.dirname(self.changes.status(self.inst)["folder"])
            self.assertEqual(sorted(os.listdir(os.path.join(folder, "long names"))), ["1.package", "2.package", "where they were.txt"])
        self.assertEqual(self.changes.undo(self.inst)["differences"], [])
        self.assertEqual({r[0]: r[2] for r in modchanges.snapshot(self.dl)}, before)


if __name__ == "__main__":
    unittest.main()
