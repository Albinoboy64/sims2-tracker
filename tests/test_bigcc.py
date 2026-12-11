"""Big custom content collections (7.18, audit CS1-CS5): the check reads each package by seeking and keeps a per-file
cache, a file too big to hold is listed instead of ending the check, put aside and Undo show progress (put aside can
be stopped before anything moves), file hashes are reused, and mod-list backups can be stopped. Made-up files only."""
import http.client
import json
import os
import time

from helpers import T, TempCase, bhav, gzps, objd, package, wait_for

import cc
import ccscan
import modarchive
import modchanges
import server


def downloads(root, n=6):
    dl = os.path.join(root, "Downloads")
    for k in range(n):
        package(os.path.join(dl, f"set{k % 2}", f"obj{k}.package"),
                [(T["OBJD"], 0x7F000000 + k, 0x41A7, objd(f"Chair {k}", 0x0A000000 + k), k % 2 == 0),
                 (T["BHAV"], 0x7FD46CD0, 0x1000 + k, bhav(f"Hack {k}"), False)])
    return dl


def report(rep):
    rep = dict(rep)
    rep.pop("folder", None)
    return json.dumps(rep, sort_keys=True, default=str)


class Reading(TempCase):
    """CS2: seek-based reads, a size cap per part, and plain words for whatever can't be read."""

    def test_odd_files_are_listed_not_fatal(self):
        dl = downloads(self.tmp, 2)
        with open(os.path.join(dl, "tiny.package"), "wb") as f:
            f.write(b"DBPF\x01")                    # 7.17 stopped the whole check on this
        with open(os.path.join(dl, "empty.package"), "wb"):
            pass
        rep = ccscan.scan(dl, None)
        why = {f["files"][0]: f["detail"] for f in rep["findings"] if f["kind"] == "broken"}
        self.assertEqual(why["tiny.package"], "The file is cut short.")
        self.assertEqual(why["empty.package"], "The file is empty.")

    def test_a_part_over_the_cap_is_hashed_not_read_whole(self):
        path = package(os.path.join(self.tmp, "big.package"), [(T["TXMT"], 0x1C0532FA, 5, b"m" * 5000, False),
                                                                (T["BHAV"], 0x7FD46CD0, 9, bhav("Big", b"\x00" * 4000), False)])
        old = ccscan.MAX_PART
        ccscan.MAX_PART = 1000
        try:
            rec = ccscan.read_package(path)
        finally:
            ccscan.MAX_PART = old
        self.assertEqual(rec["state"], "ok")
        self.assertEqual(rec["bad"], 0, "not looked inside, so not counted as damaged")
        self.assertEqual([r[4] for r in rec["beh"]], ["Big"], "the name still comes from the start of the part")
        self.assertEqual(len(rec["scene"]), 1)
        self.assertEqual(ccscan.read_package(path)["scene"], rec["scene"], "the same hash read whole or in pieces")

    def test_a_file_too_big_to_hold_is_listed(self):
        dl = downloads(self.tmp, 3)
        real = ccscan.read_package

        def read(path):
            if path.endswith("obj1.package"):
                raise MemoryError
            return real(path)
        ccscan.read_package = read
        try:
            rep = ccscan.scan(dl, None)
        finally:
            ccscan.read_package = real
        big = [f for f in rep["findings"] if f["kind"] == "too_big"]
        self.assertEqual([f["files"] for f in big], [[os.path.join("set1", "obj1.package")]])
        self.assertEqual(rep["packages"], 3, "the rest were still checked")


class Cache(TempCase):
    """CS1: a file whose size and modified time haven't changed isn't read again; the report is the same."""

    def setUp(self):
        super().setUp()
        self.dl = downloads(self.tmp)
        self.saved = []
        self.real = ccscan.read_package
        self.reads = []

        def counting(path):
            self.reads.append(os.path.basename(path))
            return self.real(path)
        ccscan.read_package = counting

    def tearDown(self):
        ccscan.read_package = self.real
        super().tearDown()

    def scan(self, cache, **kw):
        return ccscan.scan(self.dl, None, cache=cache, save=self.saved.append, **kw)

    def test_unchanged_files_come_from_the_cache(self):
        first = self.scan({})
        self.assertEqual(len(self.reads), 6)
        cache = json.loads(json.dumps(self.saved[-1]))   # as it comes back from the file
        self.reads.clear()
        self.assertEqual(report(self.scan(cache)), report(first))
        self.assertEqual(self.reads, [])
        path = os.path.join(self.dl, "set0", "obj2.package")
        package(path, [(T["OBJD"], 0x7F000002, 0x41A7, objd("Chair 2 bigger", 0x0A000002), False)])
        self.scan(cache)
        self.assertEqual(self.reads, ["obj2.package"], "only the changed file is read again")

    def test_a_damaged_entry_is_read_again(self):
        self.scan({})
        cache = json.loads(json.dumps(self.saved[-1]))
        rel = os.path.join("set0", "obj0.package")
        cache[rel]["rec"]["beh"] = [["not", "a", "row"]]
        cache[os.path.join("set1", "obj1.package")]["rec"] = {"state": "made up"}
        self.reads.clear()
        self.scan(cache)
        self.assertEqual(sorted(self.reads), ["obj0.package", "obj1.package"])

    def test_the_cache_holds_only_files_still_there(self):
        self.scan({})
        cache = dict(self.saved[-1], **{"gone.package": {"size": 1, "mtime": 1, "rec": {}}})
        self.scan(cache)
        self.assertNotIn("gone.package", self.saved[-1])
        self.assertEqual(len(self.saved[-1]), 6)

    def test_stop_keeps_what_was_read(self):
        calls = []
        with self.assertRaises(InterruptedError):
            self.scan({}, stop=lambda: calls.append(1) or len(calls) > 4)
        self.assertEqual(len(self.saved[-1]), 4, "the four files read before Stop are kept")

    def test_a_preview_never_saves(self):
        other = package(os.path.join(self.tmp, "elsewhere", "new.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("New"), False)])
        self.scan({}, overlay={"new.package": other})
        self.scan({}, without=["set0/obj0.package"])
        self.assertEqual(self.saved, [])


class Server(TempCase):
    """The server keeps one cache per copy of the game, for its own Downloads folder only."""

    def test_cache_file(self):
        stub = type("H", (server.Handler,), {"watcher": type("W", (), {"data_dir": self.data})()})
        handler = stub.__new__(stub)
        dl = downloads(self.tmp, 2)
        handler._cc_cache_saver(self.inst, dl)({"a.package": {"size": 1, "mtime": 2, "rec": {}}})
        self.assertEqual(list(handler._cc_cache(self.inst, dl)), ["a.package"])
        self.assertEqual(handler._cc_cache(self.inst, os.path.join(self.tmp, "Other")), {}, "another folder's cache is ignored")
        with open(handler._cc_cache_file(self.inst), "w") as f:
            f.write("{damaged")
        self.assertEqual(handler._cc_cache(self.inst, dl), {})


class Hashes(TempCase):
    """CS3/CS5: the record of Downloads reuses each unchanged file's hash, shows progress and can be stopped."""

    def setUp(self):
        super().setUp()
        self.dl = downloads(self.tmp)
        self.cache = modchanges.hash_cache(self.data, self.inst)
        self.real = modchanges.sha256
        self.hashed = []

        def counting(path):
            self.hashed.append(path)
            return self.real(path)
        modchanges.sha256 = counting

    def tearDown(self):
        modchanges.sha256 = self.real
        super().tearDown()

    def test_unchanged_files_are_not_hashed_again(self):
        steps = []
        first = modchanges.snapshot(self.dl, steps.append, cache=self.cache)
        self.assertEqual((len(self.hashed), steps[-1]), (6, 1.0))
        self.hashed.clear()
        self.assertEqual(modchanges.snapshot(self.dl, cache=self.cache), first)
        self.assertEqual(self.hashed, [])
        self.assertEqual(modchanges.snapshot(self.dl), first, "without the cache: the same record")

    def test_put_aside_stops_before_anything_moves(self):
        changes = modchanges.Changes(self.data)
        with self.assertRaises(InterruptedError):
            changes.put_aside(self.inst, self.dl, [os.path.join("set0", "obj0.package")], stop=lambda: True)
        self.assertTrue(os.path.exists(os.path.join(self.dl, "set0", "obj0.package")))
        self.assertIsNone(changes.status(self.inst))
        self.assertFalse(os.path.exists(os.path.join(self.data, modchanges.ROOT_NAME, f"game-{self.inst}"))
                         and os.listdir(os.path.join(self.data, modchanges.ROOT_NAME, f"game-{self.inst}")), "no half-made set")

    def test_put_aside_and_undo_report_progress(self):
        changes = modchanges.Changes(self.data)
        steps = []
        self.assertEqual(changes.put_aside(self.inst, self.dl, [os.path.join("set0", "obj0.package")],
                                           progress=lambda f, text: steps.append((f, text))), 1)
        self.assertEqual(steps[-1][1], "Moving the files")
        self.assertTrue(all(0 <= f <= 1 for f, _ in steps))
        steps.clear()
        self.assertEqual(changes.undo(self.inst, lambda f, text: steps.append((f, text)))["differences"], [])
        self.assertEqual({t for _, t in steps}, {"Putting the files back", "Comparing Downloads with how it was"})

    def test_a_backup_can_be_stopped(self):
        backups = modarchive.Backups(self.data)
        with self.assertRaises(InterruptedError):
            backups.make(self.inst, self.dl, with_files=True, stop=lambda: True)
        self.assertEqual(backups.list(self.inst), [])
        steps = []
        made = backups.make(self.inst, self.dl, with_files=True, progress=steps.append)
        self.assertEqual(made["count"], 6)
        self.assertEqual(steps, sorted(steps), "the bar only moves forward")


class DownloadsIndex(TempCase):
    """CS4: the per-neighbourhood check reads only Downloads files that changed since its last look."""

    def test_unchanged_files_are_not_read_again(self):
        dl = os.path.join(self.tmp, "Downloads")
        package(os.path.join(dl, "hair.package"), [(T["GZPS"], 0x5F8BA5E6, 7, gzps(outfit=1), False)])
        with open(os.path.join(dl, "broken.package"), "wb") as f:
            f.write(b"nope")
        first = cc.scan_downloads(dl)
        real, reads = cc.safefile.open_shared, []   # (every package read starts here)
        cc.safefile.open_shared = lambda p: reads.append(p) or real(p)
        try:
            steps = []
            self.assertEqual(cc.scan_downloads(dl, steps.append), first)
            self.assertEqual((reads, steps), ([], [0.0]))
            package(os.path.join(dl, "hair2.package"), [(T["GZPS"], 0x5F8BA5E6, 8, gzps(outfit=1), False)])
            again = cc.scan_downloads(dl)
        finally:
            cc.safefile.open_shared = real
        self.assertEqual([os.path.basename(p) for p in reads], ["hair2.package"])
        self.assertEqual(again["unreadable"], 1)
        self.assertIn((0x5F8BA5E6, 8), again["parts"])


class Routes(TempCase):
    """Put aside and Undo still refuse while the game runs; Stop before a file moves leaves Downloads alone."""

    def setUp(self):
        super().setUp()
        self.dl = downloads(self.game, 2)
        self._game = server.game_start_time
        server.game_start_time = lambda: None
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        server.game_start_time = self._game
        super().tearDown()

    def req(self, body, path="/api/mods"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", path, body=json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
        r = c.getresponse()
        out = r.status, json.loads(r.read())
        c.close()
        return out

    def test_game_running_still_refuses(self):
        server.game_start_time = lambda: time.time() - 60
        rel = os.path.join("set0", "obj0.package")
        for action in ("aside", "undo"):
            self.assertEqual(self.req({"instance": self.inst, "action": action, "files": [rel]})[0], 409)
        self.assertTrue(os.path.exists(os.path.join(self.dl, rel)))
        wait_for(lambda: self.httpd.app.mods_jobs == {}, "a refusal leaving no job behind")
        self.assertEqual(self.req({"instance": self.inst, "action": "stop"}), (200, {"ok": True}), "Stop is always fine")

    def test_stopped_before_anything_moved(self):
        real = modchanges.Changes.put_aside

        def stopped(changes, *a, **kw):
            raise InterruptedError("stopped")
        modchanges.Changes.put_aside = stopped
        try:
            code, r = self.req({"instance": self.inst, "action": "aside", "files": [os.path.join("set0", "obj0.package")], "confirm_used": True})
        finally:
            modchanges.Changes.put_aside = real
        self.assertEqual((code, r["moved"], r["stopped"]), (200, 0, True))
        wait_for(lambda: self.httpd.app.mods_jobs == {}, "the job let go (just after the reply)")

    def test_backup_stop(self):
        self.assertEqual(self.req({"instance": self.inst, "action": "backup_stop"}, "/api/ccarchive"), (200, {"ok": True}))
