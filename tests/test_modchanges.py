"""v6.39: changes to Downloads (custom content), only on a click, with the game closed, always reversible:
a record of Downloads first, files put aside (never deleted), Undo back to exactly the record, a crash
halfway finished at the next start, and files the neighborhoods use only moved after a clear yes."""
import http.client
import json
import os
import time
import unittest

from helpers import TempCase, T, bhav, gzps, idr, package

import loadorder
import modchanges
import safefile
import server


class ChangeSetTests(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        for name in ("a.package", os.path.join("Hair", "b.package"), os.path.join("Hair", "c.package")):
            package(os.path.join(self.dl, name), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav(name), False)])
        self.changes = modchanges.Changes(self.data)

    def files(self):
        return sorted(r[0] for r in modchanges.snapshot(self.dl))

    def test_put_aside_then_undo_is_exactly_as_before(self):
        before = modchanges.snapshot(self.dl)
        self.assertEqual(self.changes.put_aside(self.inst, self.dl, ["a.package", os.path.join("Hair", "c.package")], "test"), 2)
        self.assertEqual(self.files(), [os.path.join("Hair", "b.package")])
        st = self.changes.status(self.inst)
        self.assertEqual(len(st["actions"]), 2)
        self.assertTrue(os.path.isfile(os.path.join(st["folder"], "1", "a.package")), "kept in the change set, not deleted")
        r = self.changes.undo(self.inst)
        self.assertEqual((r["restored"], r["differences"]), (2, []))
        self.assertEqual(modchanges.snapshot(self.dl), before)
        self.assertIsNone(self.changes.status(self.inst), "the set is closed")

    def test_undo_stops_between_files_once_the_game_is_opened(self):
        """(Phase 7 item 9) Undo asked about the game only when the button was pressed, and an Undo of many files on
        another drive takes minutes. It stops between files once the game starts; Undo again finishes."""
        before = modchanges.snapshot(self.dl)
        opened = {"now": False}
        ch = modchanges.Changes(self.data, game_open=lambda: opened["now"])
        ch.put_aside(self.inst, self.dl, ["a.package", os.path.join("Hair", "b.package"), os.path.join("Hair", "c.package")], "test")
        real, moved = modchanges._move_checked, []

        def move(src, dst):   # the player starts the game as the first file goes back
            real(src, dst)
            moved.append(src)
            opened["now"] = True
            ch._game_checked = 0.0   # (as if a second had passed)
        modchanges._move_checked = move
        try:
            with self.assertRaises(InterruptedError) as e:
                ch.undo(self.inst)
        finally:
            modchanges._move_checked = real
        self.assertEqual(len(moved), 1)
        self.assertIn("1 file had been put back", str(e.exception))
        opened["now"] = False
        ch._game_checked = 0.0
        self.assertEqual(ch.undo(self.inst)["differences"], [])
        self.assertEqual(modchanges.snapshot(self.dl), before)

    def test_the_game_opened_while_downloads_was_recorded_moves_nothing(self):
        """Audit 7.56: the game check ran only when the button was pressed; recording Downloads can take minutes,
        and the game may be started meanwhile. Checked again before anything moves, and between files."""
        opened = {"now": False}
        ch = modchanges.Changes(self.data, game_open=lambda: opened["now"])
        real = modchanges.snapshot

        def slow(*a, **k):   # the player starts the game while Downloads is recorded
            opened["now"] = True
            return real(*a, **k)
        modchanges.snapshot = slow
        try:
            with self.assertRaises(InterruptedError) as e:
                ch.put_aside(self.inst, self.dl, ["a.package"], "test")
        finally:
            modchanges.snapshot = real
        self.assertIn("Nothing was moved", str(e.exception))
        self.assertIn("a.package", self.files())
        with self.assertRaises(InterruptedError):
            ch.rename(self.inst, self.dl, "a.package", "z_a.package")
        self.assertIn("a.package", self.files())

    def test_a_copy_to_another_drive_leaves_room_for_the_game_to_save(self):
        """Audit 7.56: copies across drives (Downloads as a junction) didn't keep the 1 GB the game needs."""
        import savebackup
        real_free, real_same = savebackup.free_space, modchanges.safefile.same_volume
        savebackup.free_space = lambda p: 10 ** 6
        modchanges.safefile.same_volume = lambda a, b: False
        try:
            with self.assertRaises(ValueError):
                self.changes.put_aside(self.inst, self.dl, ["a.package"], "test")
        finally:
            savebackup.free_space, modchanges.safefile.same_volume = real_free, real_same
        self.assertIn("a.package", self.files())

    def test_the_same_file_twice_keeps_the_original(self):
        """v6.48: updating a mod twice (or updating it, then putting it aside) in one set used to overwrite
        the original's kept copy, so Undo couldn't bring it back."""
        orig = os.path.join(self.dl, "a.package")
        before = modchanges.sha256(orig)
        v2 = package(os.path.join(self.tmp, "v2", "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("v2"), False)])
        v3 = package(os.path.join(self.tmp, "v3", "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("v3"), False)])
        self.changes.install(self.inst, self.dl, v2, "a.package", "update")
        self.changes.install(self.inst, self.dl, v3, "a.package", "update again")
        self.changes.put_aside(self.inst, self.dl, ["a.package"], "and then put aside")
        self.assertFalse(os.path.exists(orig))
        self.changes.undo(self.inst)
        self.assertEqual(modchanges.sha256(orig), before, "Undo brings back the original, not an update")

    def test_load_last_renames_and_undo_puts_the_name_back(self):
        """7.40: the gentlest fix for a clash: the file the player wants is renamed so the game reads it last."""
        before = modchanges.snapshot(self.dl)
        new = modchanges.load_last_name(self.dl, "a.package", [os.path.join("Hair", "b.package")])
        self.assertEqual(new, "z_a.package")
        self.assertEqual(self.changes.rename(self.inst, self.dl, "a.package", new), "z_a.package")
        self.assertEqual(self.files(), [os.path.join("Hair", "b.package"), os.path.join("Hair", "c.package"), "z_a.package"])
        self.assertEqual(self.changes.status(self.inst)["actions"][0]["kind"], "rename")
        r = self.changes.undo(self.inst)
        self.assertEqual((r["restored"], r["differences"]), (1, []))
        self.assertEqual(modchanges.snapshot(self.dl), before)

    def test_load_last_names_sort_after_the_others(self):
        hb, hc = os.path.join("Hair", "b.package"), os.path.join("Hair", "c.package")
        self.assertEqual(modchanges.load_last_name(self.dl, hb, [hc]), os.path.join("Hair", "z_b.package"))
        # a file in a folder that comes before the other's: its own folder can't do it, so Downloads itself
        os.makedirs(os.path.join(self.dl, "zzz Mods"))
        self.assertEqual(modchanges.load_last_name(self.dl, hb, [os.path.join("zzz Mods", "x.package")]), "z_b.package")   # (_ comes after the letters: "z_" sorts after "zzz ")
        # a name that's taken is skipped
        open(os.path.join(self.dl, "z_a.package"), "wb").close()
        self.assertEqual(modchanges.load_last_name(self.dl, "a.package", [hb]), "z_z_a.package")
        for new in ("z_a.package", "z_z_a.package"):
            self.assertGreater(loadorder.key(new), loadorder.key(hb))

    def test_a_rename_cut_short_is_finished_at_the_next_start(self):
        st_folder, state = self.changes._start(self.inst, self.dl)
        src = os.path.join(self.dl, "a.package")
        state["pending"] = {"kind": "rename", "rel": "a.package", "new": "z_a.package", "sha256": modchanges.sha256(src), "at": 0}
        self.changes._save(st_folder, state)
        os.replace(src, os.path.join(self.dl, "z_a.package"))   # the rename happened, the record didn't
        self.assertEqual(self.changes.recover(self.inst), "a.package")
        self.assertEqual(len(self.changes.status(self.inst)["actions"]), 1)
        self.changes.undo(self.inst)
        self.assertTrue(os.path.exists(src), "Undo still knows about it")

    def test_a_set_opened_by_an_older_version_still_undoes(self):
        self.changes.put_aside(self.inst, self.dl, ["a.package"])
        folder = os.path.dirname(self.changes.status(self.inst)["folder"])
        st = self.changes._state(folder)
        old = os.path.join(folder, "files", "a.package")
        os.replace(os.path.join(folder, st["actions"][0].pop("kept")), old)   # where versions before v6.48 kept it
        safefile.write_json(os.path.join(folder, "state.json"), st)
        self.changes.undo(self.inst)
        self.assertTrue(os.path.exists(os.path.join(self.dl, "a.package")))

    def test_undo_leaves_files_added_since_and_says_so(self):
        self.changes.put_aside(self.inst, self.dl, ["a.package"])
        package(os.path.join(self.dl, "new.package"), [(T["BHAV"], 0x7FD46CD0, 0x11, bhav("New"), False)])
        r = self.changes.undo(self.inst)
        self.assertEqual(r["differences"], ["new.package is new (added since; left as it is)"])
        self.assertIn("new.package", self.files())

    def test_it_works_clears_the_backups(self):
        self.changes.put_aside(self.inst, self.dl, ["a.package"])
        folder = self.changes.status(self.inst)["folder"]
        self.assertEqual(self.changes.confirm(self.inst), 0)
        self.assertFalse(os.path.exists(folder))
        self.assertNotIn("a.package", self.files())

    def test_only_files_inside_downloads(self):
        outside = package(os.path.join(self.data, "x.package"), [(T["BHAV"], 1, 1, bhav("X"), False)])
        self.assertEqual(self.changes.put_aside(self.inst, self.dl, ["..\\..\\data\\x.package", outside, "missing.package"]), 0)
        self.assertTrue(os.path.exists(outside))

    def test_a_crash_halfway_is_finished_at_the_next_start(self):
        self.changes.put_aside(self.inst, self.dl, ["a.package"])     # opens the set
        folder = os.path.dirname(self.changes.status(self.inst)["folder"])
        st = self.changes._state(folder)
        src = os.path.join(self.dl, os.path.join("Hair", "b.package"))
        st["pending"] = {"kind": "aside", "rel": os.path.join("Hair", "b.package"), "sha256": modchanges.sha256(src), "size": 1, "reason": "", "at": 0}
        safefile.write_json(os.path.join(folder, "state.json"), st)
        kept = os.path.join(folder, "files", "Hair", "b.package")
        os.makedirs(os.path.dirname(kept))
        with open(src, "rb") as a, open(kept, "wb") as b:
            b.write(a.read())                                          # copied, then the power went
        self.assertEqual(self.changes.recover(self.inst), os.path.join("Hair", "b.package"))
        self.assertFalse(os.path.exists(src))
        self.assertEqual(len(self.changes.status(self.inst)["actions"]), 2)
        self.changes.undo(self.inst)
        self.assertEqual(len(self.files()), 3)

    def test_crash_recovery_leaves_a_different_file_alone(self):
        """Audit CC3: recovery deleted the Downloads file without checking it was the one that was being moved."""
        self.changes.put_aside(self.inst, self.dl, ["a.package"])
        folder = os.path.dirname(self.changes.status(self.inst)["folder"])
        st = self.changes._state(folder)
        rel = os.path.join("Hair", "b.package")
        src = os.path.join(self.dl, rel)
        st["pending"] = {"kind": "aside", "rel": rel, "sha256": modchanges.sha256(src), "size": 1, "reason": "", "at": 0}
        safefile.write_json(os.path.join(folder, "state.json"), st)
        kept = os.path.join(folder, "files", "Hair", "b.package")
        os.makedirs(os.path.dirname(kept))
        with open(src, "rb") as a, open(kept, "wb") as b:
            b.write(a.read())
        package(src, [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("a newer one"), False)])   # put there after the crash
        newer = modchanges.sha256(src)
        self.changes.recover(self.inst)
        self.assertTrue(os.path.exists(src) and modchanges.sha256(src) == newer, "the player's newer file is kept")

    def test_one_file_installed_twice_keeps_both_copies_on_undo(self):
        """Audit CC4: undo moved both installed copies to the same name, so the newer one was overwritten."""
        v2 = package(os.path.join(self.tmp, "v2", "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("v2"), False)])
        v3 = package(os.path.join(self.tmp, "v3", "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("v3"), False)])
        h2, h3 = modchanges.sha256(v2), modchanges.sha256(v3)
        self.changes.install(self.inst, self.dl, v2, "a.package", "update")
        self.changes.install(self.inst, self.dl, v3, "a.package", "update again")
        folder = os.path.dirname(self.changes.status(self.inst)["folder"])
        moved = []
        import hoodversions
        recycle, hoodversions.recycle = hoodversions.recycle, lambda path: moved.append(path)
        try:
            self.changes.undo(self.inst)
        finally:
            hoodversions.recycle = recycle
        undone = os.path.join(folder, "installed, then undone")
        got = {modchanges.sha256(os.path.join(dp, f)) for dp, _, fs in os.walk(undone) for f in fs}
        self.assertEqual(got, {h2, h3}, "both installed copies are kept")

    def test_a_move_across_drives_through_a_junction_is_copied(self):
        """Audit CC2: Downloads as a junction to another drive: Windows refused the rename and Undo stopped."""
        src = os.path.join(self.dl, "a.package")
        dst = os.path.join(self.tmp, "elsewhere", "a.package")
        want = modchanges.sha256(src)
        real = os.replace
        calls = []

        def replace(a, b):
            calls.append(a)
            if a == src:
                raise OSError(18, "Invalid cross-device link")
            return real(a, b)
        modchanges.os.replace = replace
        try:
            modchanges._move_checked(src, dst)
        finally:
            modchanges.os.replace = real
        self.assertFalse(os.path.exists(src))
        self.assertEqual(modchanges.sha256(dst), want)

    def test_undo_closes_the_set_when_the_recycle_bin_refuses(self):
        """Audit P9: every file was back, then the Bin said no, and the set stayed open with its "undoing" mark."""
        import hoodversions
        self.changes.put_aside(self.inst, self.dl, ["a.package"], "test")
        folder = os.path.dirname(self.changes.status(self.inst)["folder"])

        def refuse(path, warn=True):
            raise ValueError("Windows couldn't move it to the Recycle Bin, so it was kept.")
        real, hoodversions.recycle = hoodversions.recycle, refuse
        try:
            r = self.changes.undo(self.inst)
        finally:
            hoodversions.recycle = real
        self.assertEqual(r["restored"], 1)
        self.assertIn("a.package", self.files())
        self.assertIsNone(self.changes.status(self.inst), "the set is closed")
        self.assertTrue(os.path.isdir(folder + " (undone)"), "kept, not deleted")
        self.assertTrue(any("couldn't go to the Recycle Bin" in d and folder + " (undone)" in d for d in r["differences"]), r)

    def test_putting_a_file_into_downloads_leaves_room_for_the_game_to_save(self):
        """Audit P9: install copied into Downloads with no space check (rule SV3)."""
        import savebackup
        old = modchanges.sha256(os.path.join(self.dl, "a.package"))
        v2 = package(os.path.join(self.tmp, "v2", "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("v2"), False)])
        real = savebackup.free_space
        savebackup.free_space = lambda p: 10 ** 7
        try:
            with self.assertRaises(ValueError) as e:
                self.changes.install(self.inst, self.dl, v2, "a.package", "update")
        finally:
            savebackup.free_space = real
        self.assertIn("free disk space", str(e.exception))
        self.assertEqual(modchanges.sha256(os.path.join(self.dl, "a.package")), old, "the old file wasn't touched")
        self.assertIsNone(self.changes.status(self.inst), "nothing changed, so no change is left open (2375)")

    def test_an_install_that_fails_leaves_the_old_file_in_place(self):
        """Audit P9: the old file was set aside before the new one was copied, so a failed copy left neither."""
        old = modchanges.sha256(os.path.join(self.dl, "a.package"))
        v2 = package(os.path.join(self.tmp, "v2", "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("v2"), False)])
        real = modchanges.shutil.copy2

        mine = os.path.join(os.path.abspath(self.tmp), "")

        def half(src, dst, *a, **k):
            if not os.path.abspath(dst).startswith(mine):   # (another test's thread: only this test's own files are cut short)
                return real(src, dst, *a, **k)
            with open(dst, "wb") as f:
                f.write(b"half")
            raise OSError(28, "No space left on device")
        modchanges.shutil.copy2 = half
        try:
            with self.assertRaises(OSError):
                self.changes.install(self.inst, self.dl, v2, "a.package", "update")
        finally:
            modchanges.shutil.copy2 = real
        self.assertEqual(modchanges.sha256(os.path.join(self.dl, "a.package")), old)
        self.assertFalse(os.path.exists(os.path.join(self.dl, "a.package" + safefile.TEMP)), "its half copy went")
        self.assertIsNone(self.changes.status(self.inst), "nothing changed, so no change is left open (2375)")
        # and when it works, the old one is set aside and Undo brings it back
        self.changes.install(self.inst, self.dl, v2, "a.package", "update")
        self.assertEqual(modchanges.sha256(os.path.join(self.dl, "a.package")), modchanges.sha256(v2))
        self.changes.undo(self.inst)
        self.assertEqual(modchanges.sha256(os.path.join(self.dl, "a.package")), old)

    def test_an_update_cut_short_while_the_old_file_is_set_aside_is_tidied(self):
        """Audit P9: the update's checked copy waits in Downloads while the old file is set aside; a crash then
        leaves it, and the next start removes it (the tracker's own half file)."""
        folder, state = self.changes._start(self.inst, self.dl)
        # the state file at the crash: the old file's move pending, the update's copy next to it
        state["pending"] = {"kind": "aside", "rel": "a.package", "kept": os.path.join("files", "1", "a.package"),
                            "sha256": modchanges.sha256(os.path.join(self.dl, "a.package")), "size": 1,
                            "reason": "replaced by an update", "at": 0}
        self.changes._save(folder, state)
        with open(os.path.join(self.dl, "a.package" + safefile.TEMP), "wb") as f:
            f.write(b"the update's copy")
        self.changes.recover(self.inst)
        self.assertFalse(os.path.exists(os.path.join(self.dl, "a.package" + safefile.TEMP)))
        self.assertIn("a.package", self.files())
        self.assertIsNone(self.changes.status(self.inst), "nothing had moved, so no set is left open (2375)")

    def test_a_half_made_set_is_tidied_at_start(self):
        work = os.path.join(self.data, modchanges.ROOT_NAME, f"game-{self.inst}", "2026-12-01 10.00.00" + safefile.TEMP)
        os.makedirs(work)
        safefile.tidy_leftovers(self.data, self.tmp)
        self.assertFalse(os.path.exists(work))
        self.assertIsNone(self.changes.status(self.inst))


class ModsRouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        package(os.path.join(self.dl, "hack.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Hack"), False)])
        package(os.path.join(self.dl, "worn hair.package"), [(T["GZPS"], 0x5F8BA5E6, 7, gzps(outfit=1), False)])
        hood = os.path.join(self.hoods_dir, self.CODE)
        package(os.path.join(hood, "Characters", f"{self.CODE}_User00001.package"), [(T["3IDR"], 1, 1, idr([(0x5F8BA5E6, 7)]), False)])
        self._game = server.game_start_time
        server.game_start_time = lambda: None          # the game is closed
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        server.game_start_time = self._game
        super().tearDown()

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"}
        c.request(method, path, body=None if body is None else json.dumps(body), headers=h)
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_put_aside_undo_and_status(self):
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["hack.package"]})
        self.assertEqual((code, r["moved"]), (200, 1))
        self.assertFalse(os.path.exists(os.path.join(self.dl, "hack.package")))
        code, st = self.req("GET", f"/api/mods?instance={self.inst}")
        self.assertEqual(len(st["open"]["actions"]), 1)
        self.assertFalse(st["ask"], "not played since")
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        self.assertEqual(r["restored"], 1)
        self.assertTrue(os.path.exists(os.path.join(self.dl, "hack.package")))

    def test_a_messages_undo_takes_back_only_its_step(self):
        """(8.37, item 20) take_back: only the newest steps, only while they're the newest; a rename goes back too."""
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["hack.package"]})
        first = len(r["open"]["actions"])
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_last", "file": "worn hair.package", "others": ["hack.package"]})
        upto = len(r["open"]["actions"])
        self.assertEqual((first, upto), (1, 2))
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "take_back", "since": 1, "upto": 2})
        self.assertEqual((code, r["taken"], len(r["open"]["actions"])), (200, 1, 1))
        self.assertTrue(os.path.exists(os.path.join(self.dl, "worn hair.package")), "the rename went back")
        self.assertFalse(os.path.exists(os.path.join(self.dl, "hack.package")), "the earlier step stays")
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "take_back", "since": 0, "upto": 5})
        self.assertEqual((code, r.get("later")), (409, True), "another step since: refused, Undo at the top instead")
        self.assertFalse(os.path.exists(os.path.join(self.dl, "hack.package")))
        for bad in ({"since": 1, "upto": 1}, {"since": -1, "upto": 1}, {"since": True, "upto": 1}, {"since": "0", "upto": 1}, {}):
            self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "take_back", **bad})[0], 400, bad)
        server.game_start_time = lambda: time.time() - 60
        self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "take_back", "since": 0, "upto": 1})[0], 409, "game open")
        server.game_start_time = lambda: None
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "take_back", "since": 0, "upto": 1})
        self.assertEqual((code, r["taken"]), (200, 1))
        self.assertTrue(os.path.exists(os.path.join(self.dl, "hack.package")))
        self.assertIsNone(r["open"], "(241) with every step taken back the set closes")

    def test_undone_work_stays_in_the_list_of_changes(self):
        """(243) The Recycle Bin takes an undone set, so Tracker's changes said nothing had happened."""
        def listed():
            code, r = self.req("GET", f"/api/gamechanges?instance={self.inst}")
            self.assertEqual(code, 200)
            return [(e["what"], e["detail"]) for e in r["changes"] if e["source"] == "downloads" and e["undone"]]
        self.assertEqual(listed(), [])
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["hack.package"]})
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        self.assertEqual(listed(), [("Downloads: set aside hack.package", "A group of changes, undone")])
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_last", "file": "worn hair.package", "others": ["hack.package"]})
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "take_back", "since": 0, "upto": 1})
        self.assertEqual(sorted(listed()), [("Downloads: renamed worn hair.package", "Undone from its message"),
                                            ("Downloads: set aside hack.package", "A group of changes, undone")])

    def test_load_last_through_the_server(self):
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_last", "file": "hack.package", "others": ["worn hair.package"]})
        self.assertEqual((code, r["to"]), (200, "z_hack.package"))
        self.assertTrue(os.path.exists(os.path.join(self.dl, "z_hack.package")))
        self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_last", "file": "gone.package", "others": ["x.package"]})[0], 400)
        self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_last", "file": "z_hack.package", "others": "x"})[0], 400)
        server.game_start_time = lambda: time.time() - 60
        self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_last", "file": "z_hack.package", "others": ["worn hair.package"]})[0], 409)
        server.game_start_time = lambda: None
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        self.assertTrue(os.path.exists(os.path.join(self.dl, "hack.package")))

    def test_suggested_load_order_through_the_server(self):
        clash = {"files": ["hack.package", "worn hair.package"], "win": "hack.package", "chosen": True}
        before = sorted(os.listdir(self.dl))
        code, r = self.req("POST", "/api/mods/order", {"instance": self.inst, "clashes": [clash]})
        self.assertEqual((code, r["renames"], r["clashes"][0]["state"]), (200, [["hack.package", "z_hack.package"]], "fixed"))
        self.assertEqual(sorted(os.listdir(self.dl)), before, "working out the order changed a file")
        code, r = self.req("POST", "/api/mods/order", {"instance": self.inst, "clashes": [{**clash, "files": ["hack.package", "gone.package"]}]})
        self.assertEqual(r["gone"], ["gone.package"])
        for bad in ([], [{"files": ["a.package"]}], [{"files": ["a", "b"], "win": "c"}], "x"):
            self.assertEqual(self.req("POST", "/api/mods/order", {"instance": self.inst, "clashes": bad})[0], 400, bad)
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_order", "clashes": [clash]})
        self.assertEqual((code, r["renamed"]), (200, [["hack.package", "z_hack.package"]]))
        self.assertTrue(os.path.exists(os.path.join(self.dl, "z_hack.package")))
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        self.assertEqual(sorted(os.listdir(self.dl)), before, "Undo didn't put the names back")

    def test_nothing_changes_while_the_game_runs(self):
        server.game_start_time = lambda: time.time() - 60
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["hack.package"]})
        self.assertEqual(code, 409)
        self.assertTrue(os.path.exists(os.path.join(self.dl, "hack.package")))

    def test_a_file_a_sim_wears_needs_a_clear_yes(self):
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["worn hair.package"]})
        self.assertEqual(code, 409)
        self.assertEqual(list(r["used"]), ["worn hair.package"])
        self.assertTrue(os.path.exists(os.path.join(self.dl, "worn hair.package")))
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["worn hair.package"], "confirm_used": True})
        self.assertEqual((code, r["moved"]), (200, 1))

    def test_after_play_it_asks_once_per_game_run(self):
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["hack.package"]})
        self.store.game_seen(time.time() + 5)           # the game ran (and has closed) since
        pending = self.req("GET", "/api/mods/pending")[1]["pending"]
        self.assertEqual([p["instance"] for p in pending], [self.inst])
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "later"})
        self.assertEqual(self.req("GET", "/api/mods/pending")[1]["pending"], [], "asked again only after the next game run")
        self.store.game_seen(time.time() + 30)
        self.assertEqual(len(self.req("GET", "/api/mods/pending")[1]["pending"]), 1)
        code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "confirm"})
        self.assertEqual(self.req("GET", "/api/mods/pending")[1]["pending"], [])

    def test_undo_and_it_works_explain_a_refusal(self):
        """Audit P9: a ValueError from the Bin or the space check became "bad request"."""
        import hoodversions
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["hack.package"]})

        def refuse(path, warn=True):
            raise ValueError("Windows couldn't move it to the Recycle Bin, so it was kept. Close anything that might be using its files and try again.")
        real = hoodversions.recycle
        hoodversions.recycle = refuse
        try:
            code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "confirm"})
            self.assertEqual(code, 409)
            self.assertIn("Recycle Bin", r["error"])
            self.assertIsNotNone(r["open"], "the set stays open, to try again")
            hoodversions.recycle = lambda path, warn=True: real(path, warn=False)   # no Windows question in a test
            self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "confirm"})[0], 200)
            self.assertIsNone(self.req("GET", f"/api/mods?instance={self.inst}")[1]["open"])
            hoodversions.recycle = refuse
            self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["worn hair.package"], "confirm_used": True})
            code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
            self.assertEqual((code, r["restored"]), (200, 1))
            self.assertIsNone(self.req("GET", f"/api/mods?instance={self.inst}")[1]["open"], "closed once every file is back")
        finally:
            hoodversions.recycle = real
        self.req("POST", "/api/mods", {"instance": self.inst, "action": "aside", "files": ["worn hair.package"], "confirm_used": True})
        real_move = modchanges._move_checked

        def no_space(src, dst):
            raise ValueError("There isn't enough free disk space for moving that file: it needs about 1 MB.")
        modchanges._move_checked = no_space
        try:
            code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})
        finally:
            modchanges._move_checked = real_move
        self.assertEqual(code, 409)
        self.assertIn("free disk space", r["error"])
        self.assertIn("press Undo again", r["error"])
        self.assertTrue(r["open"]["actions"])
        self.assertEqual(self.req("POST", "/api/mods", {"instance": self.inst, "action": "undo"})[1]["restored"], 1)

    def test_load_order_stopped_by_the_game_opening(self):
        """Audit P9: InterruptedError in Load order gave a muddled 500."""
        clash = {"files": ["hack.package", "worn hair.package"], "win": "hack.package", "chosen": True}
        self.httpd.app.changes.game_open = lambda: True
        try:
            code, r = self.req("POST", "/api/mods", {"instance": self.inst, "action": "load_order", "clashes": [clash]})
        finally:
            self.httpd.app.changes.game_open = None
        self.assertEqual(code, 409)
        self.assertEqual(r["error"], "Couldn't rename the files: The Sims 2 was opened. Nothing was changed. Try again once the game is closed.")
        self.assertTrue(os.path.exists(os.path.join(self.dl, "hack.package")))

    def test_bad_requests(self):
        for body in ({"instance": "1", "action": "aside", "files": ["hack.package"]}, {"instance": self.inst, "action": "zap"},
                     {"instance": self.inst, "action": "aside", "files": "hack.package"}, {"instance": self.inst, "action": "aside", "files": []},
                     {"instance": self.inst, "action": "aside", "files": ["..\\..\\data\\tracker.db"]}):
            self.assertEqual(self.req("POST", "/api/mods", body)[0], 400, body)
        self.assertEqual(self.req("POST", "/api/mods", {"instance": 99, "action": "undo"})[0], 404)


if __name__ == "__main__":
    unittest.main()
