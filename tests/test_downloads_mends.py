"""The last full check of 9.10: small faults in the Downloads check, the Mod archive, backups and the Save check (2361, 2364,
2369, 2370, 2372, 2374, 2375, 2376). Temporary folders only; nothing goes to the real Recycle Bin."""
import json
import os
import shutil
import stat
import time
import unittest
import zipfile
from unittest import mock

from helpers import TempCase, T, bhav, make_hood, package

import health
import hoodversions
import modarchive
import modchanges
import savebackup
import server
from studio import dbpf_write

OLD = 200_000_000   # (a date in 1976)


def settle(folder):
    for root, dirs, files in os.walk(folder):
        for name in files + dirs:
            os.utime(os.path.join(root, name), (time.time() - 600,) * 2)


class Sets(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        for name in ("a.package", "b.package"):
            package(os.path.join(self.dl, name), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav(name), False)])
        self.changes = modchanges.Changes(self.data)
        p = mock.patch.object(hoodversions, "recycle", lambda path, warn=True: shutil.rmtree(path))
        p.start()
        self.addCleanup(p.stop)

    def test_a_change_that_fails_before_anything_moves_leaves_no_open_set(self):
        with mock.patch.object(modchanges, "_move_checked", side_effect=PermissionError(13, "in use")), self.assertRaises(OSError):
            self.changes.put_aside(self.inst, self.dl, ["a.package"], "test")
        self.assertIsNone(self.changes.status(self.inst))
        real, n = modchanges._move_checked, []

        def second(src, dst):
            n.append(src)
            if len(n) == 2:
                raise PermissionError(13, "in use")
            real(src, dst)
        with mock.patch.object(modchanges, "_move_checked", second), self.assertRaises(OSError):
            self.changes.put_aside(self.inst, self.dl, ["a.package", "b.package"], "test")
        self.assertEqual(len(self.changes.status(self.inst)["actions"]), 1, "what did move stays in the set, for Undo")
        self.assertEqual(self.changes.undo(self.inst)["differences"], [])

    def test_everything_works_takes_a_read_only_file_the_archive_already_has(self):
        archive = modarchive.Archive(self.data)
        copy = os.path.join(self.tmp, "a copy.package")
        shutil.copy2(os.path.join(self.dl, "a.package"), copy)
        archive.add(self.inst, copy, "a.package")
        self.changes.put_aside(self.inst, self.dl, ["b.package", "a.package"], "test")
        st = self.changes.status(self.inst)
        folder = st["folder"]
        held = next(os.path.join(at, "a.package") for at, _, fs in os.walk(folder) if "a.package" in fs)
        os.chmod(held, stat.S_IREAD)

        def keep(entry, path):
            archive.add(self.inst, path, entry["rel"])
            if entry["rel"] == "b.package":   # (noted at once, so it's right if the next one fails)
                return True
            with open(os.path.join(os.path.dirname(folder) if not os.path.isfile(os.path.join(folder, "state.json")) else folder, "state.json"), encoding="utf-8") as f:
                self.assertTrue(json.load(f)["actions"][0].get("archived"))
            return True
        self.assertEqual(self.changes.confirm(self.inst, keep=keep), 2)
        self.assertEqual(len(archive.list(self.inst)), 2)

    def test_a_zip_the_archive_kept_goes_back_as_it_was(self):
        z = os.path.join(self.tmp, "readme.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("x.txt", "x")
        with self.assertRaises(ValueError):
            self.changes.install(self.inst, self.dl, z, "readme.zip")
        self.assertEqual(self.changes.install(self.inst, self.dl, z, "readme.zip", kinds=(".zip",)), "readme.zip")
        self.assertTrue(os.path.isfile(os.path.join(self.dl, "readme.zip")))
        self.changes.undo(self.inst)
        self.assertFalse(os.path.exists(os.path.join(self.dl, "readme.zip")))

    def test_a_made_item_set_aside_isnt_recorded_as_gone(self):
        made = dbpf_write.MadeFolder(self.dl, self.data, lambda: False)
        rel = os.path.join(dbpf_write.FOLDER, "s2t_x.package")
        path = package(os.path.join(self.dl, rel), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("m"), False)])
        rec = {"file": "s2t_x.package", "sha256": dbpf_write.sha256(path), "kind": "recolour", "state": "saved"}
        with mock.patch.object(made, "manifest", lambda: {"made": [rec]}), mock.patch.object(made, "_write_manifest", lambda *a: None):
            self.changes.put_aside(self.inst, self.dl, [rel], "test")
            with self.assertRaisesRegex(dbpf_write.Refused, "set aside in the Downloads check"):
                made.undo("s2t_x.package")
            self.assertNotIn("undone", rec)
            self.changes.undo(self.inst)
            self.assertIn("undone", made.undo("s2t_x.package"))
            self.assertFalse(os.path.exists(path))

    def test_a_mod_backup_takes_a_file_dated_before_1980(self):
        os.utime(os.path.join(self.dl, "a.package"), (OLD, OLD))
        backups = modarchive.Backups(self.data)
        backups.make(self.inst, self.dl, {}, True)
        self.assertEqual(len(backups.list(self.inst)), 1)


class LongNames(TempCase):
    @unittest.skipUnless(os.name == "nt", "Windows paths")
    def test_a_kept_file_too_deep_for_the_recycle_bin_gets_a_short_name(self):
        """2370: Windows asked whether to delete it for good, in a box behind everything, and Undo waited for ever."""
        folder = os.path.join(self.tmp, "set")
        deep = os.path.join(folder, "files", "1", *["a long folder name of forty characters.."[:38]] * 6)
        os.makedirs("\\\\?\\" + deep)
        with open("\\\\?\\" + os.path.join(deep, "mod.package"), "wb") as f:
            f.write(b"kept")
        with open(os.path.join(folder, "state.json"), "w") as f:
            f.write("{}")
        self.assertTrue(hoodversions.too_long(folder))
        with self.assertRaisesRegex(ValueError, "too long"):
            self._recycle(folder)   # (Windows' own: it stops before asking Windows)
        self.assertTrue(os.path.isfile(os.path.join(folder, "state.json")))
        hoodversions.shorten(folder)
        self.assertEqual(hoodversions.too_long(folder), [])
        with open(os.path.join(folder, "long names", "1.package"), "rb") as f:
            self.assertEqual(f.read(), b"kept")
        with open(os.path.join(folder, "long names", "where they were.txt"), encoding="utf-8") as f:
            self.assertIn("mod.package", f.read())
        hoodversions.shorten(folder)   # (nothing left to do)


class Saves(TempCase):
    def test_a_backup_takes_a_file_dated_before_1980(self):
        folder = make_hood(self.hoods_dir, "N001")
        old = os.path.join(folder, "note.txt")
        with open(old, "w") as f:
            f.write("x")
        os.utime(old, (OLD, OLD))
        name = savebackup.make_backup(folder, self.data, f"{self.inst}~N001", "Hood")
        self.assertTrue(name.endswith(".zip"))

    def test_a_save_that_cant_be_read_is_said_by_the_save_check(self):
        folder = make_hood(self.hoods_dir, "N001")
        key = f"{self.inst}~N001"
        self.store.ingest({"id": key, "stamp": 1.0, "name": "Test Valley", "families": [], "sims": [], "rels": []})   # (read before)
        w = server.Watcher(self.store, self.data, [])
        main = os.path.join(folder, "N001_Neighborhood.package")
        with open(main, "wb") as f:
            f.write(b"DBPF cut short")
        new = make_hood(self.hoods_dir, "N002")
        with open(os.path.join(new, "N002_Neighborhood.package"), "wb") as f:
            f.write(b"DBPF cut short")
        settle(self.hoods_dir)
        os.utime(main, (time.time() - 300,) * 2)
        with self.assertLogs(server.log, "WARNING"):
            w._scan()
        found = self.store.health(key)["findings"]
        self.assertEqual((found[0]["title"], found[0]["level"]), ("The latest save can't be read", "warn"))
        self.assertEqual(w.unreadable, {f"{self.inst}~N002": "N002"}, "one never read is named by its folder")
        self.assertIn("N002", health.unreadable_finding(["N002"])["detail"])
        shutil.rmtree(new)
        w._scan()
        self.assertEqual(w.unreadable, {})


class Plans(TempCase):
    def test_one_name_in_two_folders_isnt_chosen_for_the_player(self):
        dl, x = os.path.join(self.game, "Downloads"), os.path.join(self.tmp, "x")
        one, two = (package(os.path.join(x, d, "sofa.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav(d), False)]) for d in ("Red", "Blue"))
        plan = lambda pkgs: server.Handler._update_plan("Sofa", None, None, [os.path.join("Hacks", "sofa.package")], pkgs, dl, every=True)   # noqa: E731
        with self.assertRaisesRegex(ValueError, "more than one sofa.package, in “Red” and “Blue”"):
            plan([one, two])
        same = os.path.join(x, "Copy", "sofa.package")
        os.makedirs(os.path.dirname(same))
        shutil.copy2(one, same)
        extra = package(os.path.join(x, "extra.package"), [(T["BHAV"], 0x7FD46CD0, 0x11, bhav("e"), False)])
        self.assertEqual(len(plan([one, same, extra])["add"]), 1, "the same file twice is one file")
        package(os.path.join(dl, "Hacks", "extra.package"), [(T["BHAV"], 0x7FD46CD0, 0x11, bhav("old"), False)])
        self.assertEqual([len(plan([one, extra])[k]) for k in ("replace", "add")], [2, 0], "one that's there already is replaced, not new")


if __name__ == "__main__":
    unittest.main()
