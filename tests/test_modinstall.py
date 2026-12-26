"""TS2 Extender install / update / undo (modinstall.py), the main-screen note (gamemods.note) and the tracker bridge
(bridge.py, TS2Tracker.lua). Fake installs and a hand-made release zip in temporary folders; the network is stubbed."""
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import time
import unittest
from unittest import mock

import helpers  # noqa: F401 (puts the app folder on the import path)
from helpers import LC_FILES, Fake, make_zip
import bridge
import gamemods
import modinstall


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(gamemods._cache.clear)
        # the elevated helper looks for the running game itself: here it's closed, whatever runs on this PC
        self.addCleanup(setattr, modinstall, "_game_running", modinstall._game_running)
        modinstall._game_running = lambda: False
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)
        # TS2 Extender only works with the Steam Legacy Collection, so the fake game is laid out like a Steam copy
        self.install = os.path.join(self.tmp, "steamapps", "common", "The Sims 2 Legacy Collection")
        self.tsbin = os.path.join(self.install, "EP9", "TSBin")
        self.root = os.path.dirname(self.tsbin)
        self.docs = os.path.join(self.tmp, "Documents", "The Sims 2 Legacy")
        os.makedirs(self.tsbin)
        os.makedirs(os.path.join(self.root, "TSData", "Res", "ObjectScripts"))
        os.makedirs(os.path.join(self.docs, "Neighborhoods"))
        self.write(os.path.join(self.tsbin, "Sims2EP9.exe"), b"MZ-game")
        self.write(os.path.join(self.root, "TSData", "Res", "ObjectScripts", "ObjectScripts.package"), b"DBPF-old")
        self.exe = os.path.join(self.tsbin, "Sims2EP9.exe")

    @staticmethod
    def write(path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    @staticmethod
    def read(path):
        with open(path, "rb") as f:
            return f.read()

    def installer(self, fake, elevate=None):
        return modinstall.Installer(self.data, fetch=fake, elevate=elevate)

    def tree(self):
        out = {}
        for base in (self.root, self.docs):
            for dp, _, fns in os.walk(base):
                for fn in fns:
                    p = os.path.join(dp, fn)
                    out[os.path.relpath(p, self.tmp)] = self.read(p)
        return out


class Download(Base):
    def test_latest_release_reads_assets_and_checksums(self):
        fake = Fake({"LC": make_zip(LC_FILES), "UC": make_zip({"TSBin/dsound.dll": b"x"})})
        rel = modinstall.latest_release(fake)
        self.assertEqual(rel["version"], "1.0.0")
        self.assertEqual(set(rel["assets"]), {"LC", "UC"})
        self.assertEqual(rel["assets"]["LC"]["sha256"], hashlib.sha256(fake.zips["LC"]).hexdigest())

    def test_only_github_hosts(self):
        self.assertTrue(modinstall._allowed("https://objects.githubusercontent.com/x"))
        self.assertFalse(modinstall._allowed("http://github.com/x"))
        self.assertFalse(modinstall._allowed("https://github.com.evil.example/x"))
        with self.assertRaises(ValueError):
            modinstall._get("https://example.com/TS2.Extender.1.0.0.LC.zip", 10)

    def test_checksum_mismatch_refused(self):
        good = make_zip(LC_FILES)
        fake = Fake({"LC": good})
        rel = modinstall.latest_release(fake)
        fake.zips["LC"] = good[:-1] + b"!"            # GitHub served something else than its checksum says
        before = self.tree()
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.installer(fake).prepare(self.install, self.exe, self.docs, rel)
        self.assertEqual(self.tree(), before)

    def test_unsafe_zips_refused(self):
        for files in ({"../evil.dll": b"x", "TSBin/a.asi": b"x"},           # outside its folder
                      {"TSBin/a.asi": b"x", "Extras/readme.txt": b"x"},      # a folder TS2 Extender doesn't have
                      {"/abs.dll": b"x"}, {"C:/x.dll": b"x"}):
            fake = Fake({"LC": make_zip(files)})
            with self.assertRaises(ValueError):
                self.installer(fake).prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil.dll")))

    def test_edition_and_where_files_go(self):
        self.assertEqual(modinstall.edition(r"C:\Program Files\EA Games\The Sims 2 Ultimate Collection"), "UC")
        self.assertEqual(modinstall.edition(self.install), "LC")
        fake = Fake({"LC": make_zip(LC_FILES)})
        plan = self.installer(fake).prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        ops = {os.path.relpath(c["path"], self.tmp): c["op"] for c in plan["changes"]}
        L = os.path.join
        self.assertEqual(ops[L("steamapps", "common", "The Sims 2 Legacy Collection", "EP9", "TSBin", "TS2Extender.asi")], "add")
        self.assertEqual(ops[L("steamapps", "common", "The Sims 2 Legacy Collection", "EP9", "TSData", "Res", "ObjectScripts", "ObjectScripts.package")], "replace")
        self.assertEqual(ops[L("Documents", "The Sims 2 Legacy", "Lua", "TS2Extender.lua")], "add")
        self.assertEqual(ops[L("Documents", "The Sims 2 Legacy", "Downloads", "ld_timingFix.package")], "add")
        self.assertEqual(plan["questions"], [])


class InstallAndUndo(Base):
    def run_install(self, answers=None, elevate=None, zip_files=LC_FILES):
        fake = Fake({"LC": make_zip(zip_files)})
        inst = self.installer(fake, elevate)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        return inst, plan, inst.apply(plan["id"], answers)

    def test_install_then_undo_puts_everything_back(self):
        before = self.tree()
        inst, plan, res = self.run_install()
        self.assertTrue(res["ok"], res)
        self.assertEqual(self.read(os.path.join(self.tsbin, "TS2Extender.asi")), b"asi-1.0")
        self.assertEqual(self.read(os.path.join(self.root, "TSData", "Res", "ObjectScripts", "ObjectScripts.package")), b"DBPF-new")
        gamemods._cache.clear()
        st = gamemods.scan(self.install)
        self.assertEqual(st["fix"], "extender")
        rec = {"version": plan["version"], "files": res["files"], "backup": res["backup"]}
        self.assertIsNone(gamemods.note(st, rec, None, {"version": "1.0.0"})["kind"])     # latest: no note
        self.assertEqual(gamemods.note(st, rec, None, {"version": "1.1.0"})["kind"], "update")
        undone = inst.undo(res["backup"], self.root, self.docs)
        self.assertTrue(undone["ok"], undone)
        self.assertEqual(self.tree(), before)
        self.assertTrue(inst.backups_list()[0]["undone"])

    def test_the_installed_file_is_checked_against_the_latest_release(self):
        """7.60 (a friend's copy): a self-installed older build's file also says 1.0, so the tracker said 1.0 and the
        Live link never ran. Checking the installed file against the latest release's own file settles it."""
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = self.installer(fake)
        latest = modinstall.latest_release(fake)
        latest["asi"] = {"LC": inst.release_asi(latest, "LC")}
        self.assertEqual(latest["asi"]["LC"], {"ts2extender.asi": hashlib.sha256(b"asi-1.0").hexdigest()})
        self.write(os.path.join(self.tsbin, "TS2Extender.asi"), b"asi-1.0")   # the release's file, put in by hand
        gamemods._cache.clear()
        st = gamemods.scan(self.install)
        n = gamemods.note(st, None, None, latest)
        self.assertEqual((n["file_check"], n["kind"], n["installed"]), ("latest", None, latest["version"]))
        self.write(os.path.join(self.tsbin, "TS2Extender.asi"), b"asi-an-older-build")   # same number, other file
        os.utime(os.path.join(self.tsbin, "TS2Extender.asi"), (time.time() + 5, time.time() + 5))
        gamemods._cache.clear()
        n = gamemods.note(gamemods.scan(self.install), None, "1.0.0", latest)
        self.assertEqual((n["file_check"], n["kind"]), ("different", "update"), "an older build is offered the update")
        self.assertNotIn("file_check", gamemods.note(gamemods.scan(self.install), None, "1.0.0", {"version": "1.0.0"}),
                         "not checked until the latest release's file is known")

    def test_sims2rpc_set_aside_and_restored(self):
        for n in ("Sims2RPC.exe", "Sims2RPCSettings.exe", "config.txt"):
            self.write(os.path.join(self.tsbin, n), n.encode())
        gamemods._cache.clear()
        self.assertEqual(gamemods.note(gamemods.scan(self.install))["kind"], "switch")
        before = self.tree()
        inst, plan, res = self.run_install()
        self.assertTrue(plan["rpc"])
        self.assertEqual(sorted(os.path.basename(c["path"]) for c in plan["changes"] if c["op"] == "aside"),
                         ["Sims2RPC.exe", "Sims2RPCSettings.exe", "config.txt"])
        self.assertTrue(res["ok"])
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "Sims2RPC.exe")))
        backup = os.path.join(self.data, modinstall.BACKUPS, res["backup"])
        self.assertTrue(any(f == "Sims2RPC.exe" for _, _, fns in os.walk(backup) for f in fns))   # kept, not deleted
        inst.undo(res["backup"], self.root, self.docs)
        self.assertEqual(self.tree(), before)

    def test_a_plan_is_carried_out_once(self):
        """Audit EX1: applying the same plan again would back up the new files over the originals."""
        inst, plan, res = self.run_install()
        self.assertTrue(res["ok"], res)
        with self.assertRaises(ValueError):
            inst.apply(plan["id"])
        inst.plans[plan["id"]] = plan   # even if it were offered again, the backup is never overwritten
        again = inst.apply(plan["id"])
        self.assertFalse(again.get("ok"), again)
        before = self.tree()
        self.assertTrue(inst.undo(res["backup"], self.root, self.docs)["ok"])
        self.assertNotEqual(self.tree(), before)
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "TS2Extender.asi")), "Undo still has the originals")

    def test_undo_says_first_which_files_it_puts_back_or_takes_out(self):
        """(8.35 review C12) Undo's confirm names the files and whether Windows will ask; reading it changes nothing."""
        inst, plan, res = self.run_install()
        self.assertTrue(res["ok"], res)
        before = self.tree()
        got = inst.undo_plan(res["backup"], self.root, self.docs)
        self.assertEqual(self.tree(), before)
        files = {f["path"]: f["added"] for f in got["files"]}
        self.assertTrue(files[os.path.join("TSBin", "TS2Extender.asi")], "added: taken out")
        self.assertFalse(files[os.path.join("TSData", "Res", "ObjectScripts", "ObjectScripts.package")], "replaced: put back")
        self.assertIn(os.path.join("Lua", "TS2Extender.lua"), files, "Documents files by their place there")
        self.assertIs(got["needs_admin"], False, "a test folder can be written")
        with self.assertRaises(ValueError):
            inst.undo_plan("..\\x", self.root, self.docs)

    def test_undo_keeps_a_file_put_back_since(self):
        """Audit EX2: Sims2RPC was set aside; the owner then put a newer one back. Undo leaves theirs."""
        self.write(os.path.join(self.tsbin, "Sims2RPC.exe"), b"old rpc")
        inst, plan, res = self.run_install()
        self.assertTrue(res["ok"], res)
        self.write(os.path.join(self.tsbin, "Sims2RPC.exe"), b"newer rpc")
        undone = inst.undo(res["backup"], self.root, self.docs)
        self.assertTrue(undone["ok"], undone)
        self.assertEqual(self.read(os.path.join(self.tsbin, "Sims2RPC.exe")), b"newer rpc")
        self.assertIn(os.path.join(self.tsbin, "Sims2RPC.exe"), undone["left"])

    def test_an_undone_install_cant_be_undone_again(self):
        """Audit EX4: after Undo and a new install, undoing the first again would remove the second's files."""
        inst, plan, res = self.run_install()
        self.assertTrue(inst.undo(res["backup"], self.root, self.docs)["ok"])
        again = inst.undo(res["backup"], self.root, self.docs)
        self.assertFalse(again.get("ok"), again)

    def test_a_manifest_pointing_outside_the_game_is_refused(self):
        """Audit EX3: the rollback checks every path in the manifest before changing anything."""
        outside = os.path.join(self.data, "outside.txt")
        self.write(outside, b"keep me")
        with self.assertRaises(ValueError):
            modinstall._restore(self.data, [{"dst": outside, "op": "put", "added": True, "sha_after": modinstall.sha256(outside)}],
                                (self.root, self.docs))
        self.assertEqual(self.read(outside), b"keep me")

    def test_a_crash_at_the_end_of_an_undo_is_cleared_at_the_next_start(self):
        """Part 9: the manifest said "undone" but the journal stayed; recovery then refused ("already been undone")
        on every start, Finish always asked for Windows' prompt, and old job files were never tidied."""
        before = self.tree()
        inst, plan, res = self.run_install()
        self.assertTrue(res["ok"], res)
        real_remove = os.remove

        def crash(path):   # the power goes just as the Undo removes its journal
            if path.endswith("-undo.journal.json"):
                raise KeyboardInterrupt("power cut")
            return real_remove(path)
        modinstall.os.remove = crash
        try:
            with self.assertRaises(KeyboardInterrupt):
                inst.undo(res["backup"], self.root, self.docs)
        finally:
            modinstall.os.remove = real_remove
        self.assertEqual(len(inst.pending()), 1)
        fresh = modinstall.Installer(self.data, elevate=lambda *a, **k: self.fail("no prompt needed"))   # the next start
        self.assertEqual(fresh.recover(), ["Put back an interrupted TS2 Extender change."])
        self.assertEqual(fresh.pending(), [])
        self.assertEqual(self.tree(), before)
        self.assertFalse(fresh.undo(res["backup"], self.root, self.docs)["ok"], "the owner's own second Undo is still refused")

    def test_finish_runs_without_a_prompt_when_the_folder_doesnt_need_one(self):
        inst, plan, res = self.run_install()
        real_replace = os.replace

        def crash(src, dst):
            if dst.startswith(self.root):
                raise KeyboardInterrupt("power cut")
            return real_replace(src, dst)
        modinstall.os.replace = crash
        try:
            with self.assertRaises(KeyboardInterrupt):
                inst.undo(res["backup"], self.root, self.docs)
        finally:
            modinstall.os.replace = real_replace
        fresh = modinstall.Installer(self.data, elevate=lambda *a, **k: self.fail("no prompt needed"))
        self.assertEqual(fresh.finish_pending(), {"ok": True})
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "TS2Extender.asi")))

    def test_undo_keeps_folders_that_were_there_before(self):
        """Part 9: an empty Downloads folder went with the file the install had put in it."""
        os.makedirs(os.path.join(self.docs, "Downloads"))
        inst, plan, res = self.run_install()
        self.assertTrue(res["ok"], res)
        with open(os.path.join(self.data, modinstall.BACKUPS, res["backup"], "manifest.json"), encoding="utf-8") as f:
            made = json.load(f)["made_dirs"]
        self.assertEqual(sorted(made), sorted([os.path.join(self.docs, "Lua"), os.path.join(self.tsbin, "Splash")]))
        self.assertTrue(inst.undo(res["backup"], self.root, self.docs)["ok"])
        self.assertTrue(os.path.isdir(os.path.join(self.docs, "Downloads")), "the player's own folder stays")
        self.assertEqual(os.listdir(os.path.join(self.docs, "Downloads")), [])
        self.assertFalse(os.path.exists(os.path.join(self.docs, "Lua")), "the folder the install made goes")
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "Splash")))

    def test_undo_of_an_older_install_takes_away_no_folders(self):
        """A manifest from before Part 9 doesn't say which folders the install made, so none are taken away."""
        inst, plan, res = self.run_install()
        mp = os.path.join(self.data, modinstall.BACKUPS, res["backup"], "manifest.json")
        with open(mp, encoding="utf-8") as f:
            m = json.load(f)
        del m["made_dirs"]
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(m, f)
        self.assertTrue(inst.undo(res["backup"], self.root, self.docs)["ok"])
        self.assertFalse(os.path.exists(os.path.join(self.docs, "Lua", "TS2Extender.lua")))
        self.assertTrue(os.path.isdir(os.path.join(self.docs, "Lua")))

    def test_the_game_started_before_the_change_stops_it(self):
        """Part 9: the game was checked only when the click came; it can be started while Windows' prompt waits."""
        before = self.tree()
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = modinstall.Installer(self.data, fetch=fake, game_open=lambda: True)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        res = inst.apply(plan["id"])
        self.assertEqual((res["ok"], res.get("game_open")), (False, True))
        self.assertEqual(self.tree(), before)
        # the elevated helper looks again after the prompt, before its first change
        orig = modinstall._writable
        modinstall._writable = lambda folder: not folder.startswith(self.install)
        self.addCleanup(setattr, modinstall, "_writable", orig)
        modinstall._game_running = lambda: True
        codes = []

        def elevate(job, sha, recover=False):   # the game starts while Windows asks
            codes.append(modinstall._main(["modinstall.py", "--job", job, "--sha", sha]))
            return codes[-1]
        inst, plan, res = self.run_install(elevate=elevate)
        self.assertEqual((codes, res["ok"], res.get("game_open"), res["interrupted"]), ([4], False, True, False))
        self.assertIn("Close the game", res["error"])
        self.assertEqual(self.tree(), before)
        self.assertEqual(inst.pending(), [])

    def test_the_helper_knows_the_game_as_the_tracker_does(self):
        import server
        for p in (r"C:\Steam\steamapps\common\The Sims 2 Legacy Collection\EP9\TSBin\Sims2EP9.exe",
                  r"C:\Games\The Sims 2\TSBin\Sims2.exe", r"C:\Games\The Sims 2\TSBin\Sims2BodyShop.exe",
                  r"C:\Games\The Sims 2 Starter Pack\TSBin\TS2.exe", r"C:\Games\Other\TSBin\TS2.exe",
                  r"C:\Games\The Sims\u2122 2\TSBin\Game.exe", r"C:\Tools\Sims2RPC.exe", r"C:\Tools\Sims2Updater.exe",
                  r"C:\Windows\notepad.exe", r"C:\Games\The Sims 2\TSBin\TS2UPD.exe"):
            self.assertEqual(modinstall._is_game_exe(p), server.is_game_exe(p), p)

    def test_a_file_in_use_is_named_and_everything_put_back(self):
        """Part 9: a raw "[WinError 32] ..." reached the page; and only a finished rollback may say so."""
        before = self.tree()
        real_replace = os.replace

        def busy(src, dst):   # antivirus holds the new .asi open
            if dst.endswith("TS2Extender.asi"):
                raise PermissionError(13, "The process cannot access the file", dst)
            return real_replace(src, dst)
        modinstall.os.replace = busy
        try:
            inst, plan, res = self.run_install()
        finally:
            modinstall.os.replace = real_replace
        self.assertEqual((res["ok"], res["rolled_back"], res["interrupted"]), (False, True, False))
        self.assertTrue(res["error"].startswith("Couldn't change TS2Extender.asi: it was in use"), res["error"])
        self.assertNotIn("WinError", res["error"])
        self.assertEqual(self.tree(), before)

    def test_a_rollback_that_fails_doesnt_claim_the_game_is_as_it_was(self):
        before = self.tree()
        real_replace, real_rollback = os.replace, modinstall._rollback

        def busy(src, dst):
            if dst.endswith("TS2Extender.ini"):
                raise PermissionError(13, "Access is denied", dst)
            return real_replace(src, dst)

        def rollback_fails(job, journal):
            raise PermissionError(13, "Access is denied", job["game_root"])
        modinstall.os.replace, modinstall._rollback = busy, rollback_fails
        try:
            inst, plan, res = self.run_install()
        finally:
            modinstall.os.replace, modinstall._rollback = real_replace, real_rollback
        self.assertEqual((res["ok"], res["rolled_back"], res["interrupted"]), (False, False, True))
        self.assertIn("TS2Extender.ini", res["error"], "the first error is kept, not the rollback's")
        self.assertEqual(len(inst.pending()), 1)
        self.assertEqual(modinstall.Installer(self.data).recover(), ["Put back an interrupted TS2 Extender change."])
        self.assertEqual(self.tree(), before)

    def damaging(self, times, crash_at=None):
        """os.replace as a failing disk would have it: the first `times` new files into the game keep their length but
        come out as zeros. crash_at: the power goes at that file instead. Returns the names damaged."""
        real, bad, n = os.replace, [], [0]
        self.addCleanup(setattr, modinstall.os, "replace", real)

        def replace(src, dst):
            real(src, dst)
            if dst.startswith((self.root, self.docs)):
                n[0] += 1
                if len(bad) < times:
                    size = os.path.getsize(dst)
                    self.write(dst, b"\0" * size)
                    bad.append(os.path.relpath(dst, self.tmp))
                if n[0] == crash_at:
                    raise KeyboardInterrupt("power cut")
        modinstall.os.replace = replace
        return bad

    def test_files_that_come_out_wrong_are_put_back(self):
        """Audit of 8.47, item 3: they match neither the old copy nor the new, so they were left in the game's folder
        while the tracker said "put back" and refused Undo."""
        self.write(os.path.join(self.tsbin, "TS2Extender.ini"), b"old settings")
        before = self.tree()
        bad = self.damaging(99)
        # (each file goes in wrong; the originals go back right, as they come after)
        real_back = modinstall._take_back

        def take_back(*a):
            bad.extend([None] * 99)   # from here on nothing is damaged
            return real_back(*a)
        with mock.patch.object(modinstall, "_take_back", take_back):
            inst, plan, res = self.run_install()
        ops = {os.path.basename(c["path"]): c["op"] for c in plan["changes"]}
        self.assertEqual((ops["TS2Extender.ini"], ops["TS2Extender.asi"]), ("replace", "add"))
        self.assertEqual((res["ok"], res["rolled_back"], res["interrupted"]), (False, True, False), res)
        self.assertIn("didn't match after copying", res["error"])
        self.assertIn("put back", res["error"])
        self.assertEqual(self.tree(), before)
        self.assertTrue(inst.backups_list()[0]["undone"])
        found = os.path.join(inst.backups, plan["id"], "found")
        self.assertTrue(any(f == "TS2Extender.ini" for _d, _s, fs in os.walk(found) for f in fs), "what was there is kept")

    def test_a_file_that_cant_be_put_back_is_named_and_the_backup_kept(self):
        self.write(os.path.join(self.tsbin, "TS2Extender.ini"), b"old settings")
        before = self.tree()
        bad = self.damaging(99)
        real_remove = os.remove

        def busy(path):   # and the new .asi can't be taken out
            if path.endswith("TS2Extender.asi"):
                raise PermissionError(13, "The process cannot access the file", path)
            return real_remove(path)
        with mock.patch.object(modinstall.os, "remove", busy):
            inst, plan, res = self.run_install()
        self.assertEqual((res["ok"], res["rolled_back"], res["interrupted"]), (False, False, True), res)
        self.assertNotIn("was put back", res["error"])
        self.assertIn("Couldn't put back", res["error"])
        self.assertIn("TS2Extender.ini (the original is kept in " + os.path.join(inst.backups, plan["id"], "files"), res["error"])
        self.assertIn("Couldn't take out TS2Extender.asi, which the install added.", res["error"])
        self.assertEqual({os.path.basename(p) for p in res["left"]} & {"TS2Extender.ini", "TS2Extender.asi"},
                         {"TS2Extender.ini", "TS2Extender.asi"})
        self.assertFalse(inst.backups_list()[0]["undone"], "the backup is still needed")
        # nothing new goes on top of it, and Undo doesn't close it either
        again = inst.undo(plan["id"], self.root, self.docs)
        self.assertEqual((again["ok"], again["interrupted"]), (False, True))
        self.assertIn("Finish putting it back", again["error"])
        # Finish while the disk still fails says which files; once it's right again, everything goes back
        res = inst.finish_pending()
        self.assertFalse(res["ok"])
        self.assertIn("TS2Extender.ini", res["error"])
        bad.extend([None] * 99)
        self.assertEqual(inst.finish_pending(), {"ok": True})
        self.assertEqual(self.tree(), before)
        self.assertTrue(inst.backups_list()[0]["undone"])

    def interrupted_at(self, name):
        """An install whose power goes right after it has got to `name`: (the installer after a restart, the plan)."""
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = self.installer(fake)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        plan["changes"].sort(key=lambda c: not c["path"].endswith(name))
        real, orig = os.remove, os.replace

        def cut(path):
            real(path)
            if path.endswith(name) and path.startswith(self.root):
                raise KeyboardInterrupt("power cut")

        def cut_after(src, dst):
            orig(src, dst)
            if dst.endswith(name) and dst.startswith(self.root):
                raise KeyboardInterrupt("power cut")
        with mock.patch.object(modinstall.os, "remove", cut), mock.patch.object(modinstall.os, "replace", cut_after), self.assertRaises(KeyboardInterrupt):
            inst.apply(plan["id"])
        return self.installer(Fake({"LC": make_zip(LC_FILES)})), plan

    def install_again(self, inst):
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(inst.fetch))
        return inst.apply(plan["id"])

    def test_a_set_aside_file_somebody_replaced_is_left_alone_and_the_change_closed(self):
        """(plan 304) It was tried, and refused, for good: no install or Undo could run again."""
        old = os.path.join(self.tsbin, "LegacyFix_TS2Extender.asi")
        self.write(old, b"asi-0.40")
        inst, plan = self.interrupted_at("LegacyFix_TS2Extender.asi")
        self.write(old, b"another mod's own")
        res = inst.finish_pending()
        self.assertTrue(res["ok"], res)
        self.assertIn("LegacyFix_TS2Extender.asi was replaced by something else since, so it was left alone", res["note"])
        self.assertEqual(self.read(old), b"another mod's own")
        self.assertEqual(inst.pending(), [])
        m = inst.backups_list()[0]
        self.assertTrue(m["undone"])
        self.assertEqual(self.read(os.path.join(inst.backups, plan["id"], "files", "0", "LegacyFix_TS2Extender.asi")), b"asi-0.40", "the original is still kept")
        self.assertTrue(self.install_again(inst)["ok"])

    def test_a_damaged_backup_can_be_left_as_it_is(self):
        """(plan 304) After Finish has failed, on the player's own click: nothing in the game changes, and it's closed."""
        ini = os.path.join(self.tsbin, "TS2Extender.ini")
        self.write(ini, b"old settings")
        inst, plan = self.interrupted_at("TS2Extender.ini")
        kept = os.path.join(inst.backups, plan["id"], "files", "0", "TS2Extender.ini")
        self.write(kept, b"damaged")
        self.assertFalse(inst.leave_pending()["ok"], "Finish comes first")
        res = inst.finish_pending()
        self.assertEqual([(f["path"], f["added"], f["kept"]) for f in res["stuck"]], [(ini, False, kept)])
        # an install made ready is refused, and still ready afterwards
        ready = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(inst.fetch))
        self.assertTrue(inst.apply(ready["id"])["interrupted"])
        before = self.tree()
        inst.game_open = lambda: True
        self.assertTrue(inst.leave_pending()["game_open"])
        self.assertEqual(len(inst.pending()), 1)
        inst.game_open = None
        self.assertEqual([f["path"] for f in inst.leave_pending()["left"]], [ini])
        self.assertEqual(self.tree(), before, "no game file touched")
        self.assertEqual(inst.pending(), [])
        with open(os.path.join(inst.backups, plan["id"], "manifest.json"), encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual((m["undone"], [f["path"] for f in m["left"]]), (True, [ini]))
        self.assertTrue(inst.apply(ready["id"])["ok"])

    def test_a_power_cut_with_a_file_half_written_is_put_back_at_the_next_start(self):
        """Through the journal: the files it had got to go back whatever they hold; one it never reached that has
        been changed since is somebody else's, and is left alone."""
        self.write(os.path.join(self.tsbin, "TS2Extender.ini"), b"old settings")
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = self.installer(fake)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        plan["changes"].sort(key=lambda c: (not c["path"].endswith("TS2Extender.ini"), not c["path"].endswith("TS2Extender.asi"),
                                            c["path"].endswith("ObjectScripts.package")))
        self.assertTrue(plan["changes"][-1]["path"].endswith("ObjectScripts.package"))
        before = self.tree()
        real = os.replace
        bad = self.damaging(2, crash_at=2)
        with self.assertRaises(KeyboardInterrupt):
            inst.apply(plan["id"])
        modinstall.os.replace = real
        self.assertEqual({os.path.basename(p) for p in bad}, {"TS2Extender.ini", "TS2Extender.asi"})
        script = os.path.join(self.root, "TSData", "Res", "ObjectScripts", "ObjectScripts.package")
        self.write(script, b"DBPF changed by the player since")
        fresh = modinstall.Installer(self.data)
        self.assertEqual(fresh.recover(), ["Put back an interrupted TS2 Extender change."])
        before[os.path.relpath(script, self.tmp)] = b"DBPF changed by the player since"
        self.assertEqual(self.tree(), before)
        self.assertEqual(fresh.pending(), [])

    def test_being_offline_is_said_in_words(self):
        """Part 9: urllib's errors are OSErrors, so the page said "Windows wouldn't allow it (<urlopen error ...>)"."""
        import urllib.error

        def offline(url, limit, accept=None):
            raise urllib.error.URLError(OSError(11001, "getaddrinfo failed"))

        def limited(url, limit, accept=None):
            raise urllib.error.HTTPError(url, 403, "rate limit exceeded", {}, io.BytesIO(b""))
        for fetch, words in ((offline, "Check you're online"), (limited, "Try again in an hour")):
            with self.assertRaises(modinstall.Unreachable) as got:
                modinstall.latest_release(fetch)
            self.assertIn(words, str(got.exception))
            self.assertIsInstance(got.exception, ValueError, "the server's ValueError branch shows it as it is")
            self.assertNotIn("urlopen", str(got.exception))
        fake = Fake({"LC": make_zip(LC_FILES)})
        release = modinstall.latest_release(fake)
        with self.assertRaises(modinstall.Unreachable):
            modinstall.Installer(self.data, fetch=offline).prepare(self.install, self.exe, self.docs, release)

    def test_foreign_loader_question(self):
        self.write(os.path.join(self.tsbin, "winmm.dll"), b"someone else's loader")
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = self.installer(fake)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        q = plan["questions"][0]
        self.assertEqual((q["id"], q["existing"], q["bundled"]), ("loader", ["winmm.dll"], "wininet.dll"))
        res = inst.apply(plan["id"], {"loader": "keep"})
        self.assertTrue(res["ok"])
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "wininet.dll")))    # the bundled loader skipped
        self.assertEqual(self.read(os.path.join(self.tsbin, "winmm.dll")), b"someone else's loader")
        inst.undo(res["backup"], self.root, self.docs)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        res = inst.apply(plan["id"], {"loader": "replace"})
        self.assertTrue(os.path.exists(os.path.join(self.tsbin, "wininet.dll")))
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "winmm.dll")))      # set aside, so it can't load twice
        inst.undo(res["backup"], self.root, self.docs)
        self.assertEqual(self.read(os.path.join(self.tsbin, "winmm.dll")), b"someone else's loader")

    def test_old_extender_update(self):
        self.write(os.path.join(self.tsbin, "TS2Extender.ini"), b"old settings")
        self.write(os.path.join(self.tsbin, "LegacyFix_TS2Extender.asi"), b"asi-0.40")
        self.write(os.path.join(self.tsbin, "Lua", "TS2Extender.lua"), b"-- old")
        inst, plan, res = self.run_install(answers={"loader": "replace"})
        why = {os.path.relpath(c["path"], self.tsbin): c["op"] for c in plan["changes"]}
        self.assertEqual(why["LegacyFix_TS2Extender.asi"], "aside")
        self.assertEqual(why[os.path.join("Lua", "TS2Extender.lua")], "aside")
        self.assertEqual(why["TS2Extender.ini"], "replace")
        self.assertTrue(res["ok"])
        self.assertFalse(os.path.exists(os.path.join(self.tsbin, "Lua")))
        inst.undo(res["backup"], self.root, self.docs)
        self.assertEqual(self.read(os.path.join(self.tsbin, "Lua", "TS2Extender.lua")), b"-- old")
        self.assertEqual(self.read(os.path.join(self.tsbin, "TS2Extender.ini")), b"old settings")

    def test_interrupted_install_is_put_back(self):
        before = self.tree()
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = self.installer(fake)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        real_replace, n = os.replace, [0]

        def crash(src, dst):   # the power goes after two files are in
            if dst.startswith(self.root) or dst.startswith(self.docs):
                n[0] += 1
                if n[0] == 3:
                    raise KeyboardInterrupt("power cut")
            return real_replace(src, dst)
        modinstall.os.replace = crash
        try:
            with self.assertRaises(KeyboardInterrupt):
                inst.apply(plan["id"])
        finally:
            modinstall.os.replace = real_replace
        self.assertNotEqual(self.tree(), before)
        self.assertEqual(len(inst.pending()), 1)
        fresh = modinstall.Installer(self.data)          # the next start
        self.assertEqual(len(fresh.recover()), 1)
        self.assertEqual(self.tree(), before)
        self.assertEqual(fresh.pending(), [])

    def test_unwritable_game_folder_takes_the_elevation_path(self):
        seen = []

        def elevate(job, sha, recover=False):   # stands in for Windows' permission prompt
            seen.append(job)
            return modinstall._main(["modinstall.py", "--job", job, "--sha", sha])
        orig = modinstall._writable
        modinstall._writable = lambda folder: not folder.startswith(self.install)
        self.addCleanup(setattr, modinstall, "_writable", orig)
        inst, plan, res = self.run_install(elevate=elevate)
        self.assertTrue(plan["needs_admin"])
        self.assertEqual(len(seen), 1)
        self.assertTrue(res["ok"], res)
        self.assertTrue(os.path.exists(os.path.join(self.tsbin, "TS2Extender.asi")))

    def test_declined_prompt_changes_nothing(self):
        orig = modinstall._writable
        modinstall._writable = lambda folder: False
        self.addCleanup(setattr, modinstall, "_writable", orig)
        before = self.tree()
        inst, plan, res = self.run_install(elevate=lambda job, sha, recover=False: "declined")
        self.assertTrue(res["declined"])
        self.assertEqual(self.tree(), before)

    def test_a_helper_still_running_after_the_wait_isnt_read_as_finished(self):
        """Audit M5: after 10 minutes the result file may not exist yet; reading it as a failure while the helper
        still changes the game folder could start a clashing recovery."""
        orig = modinstall._writable
        modinstall._writable = lambda folder: False
        self.addCleanup(setattr, modinstall, "_writable", orig)
        before = self.tree()
        inst, plan, res = self.run_install(elevate=lambda job, sha, recover=False: "running")
        self.assertFalse(res["ok"])
        self.assertTrue(res.get("still_running"))
        self.assertIn("still running", res["error"])
        self.assertEqual(self.tree(), before)

    def test_elevated_helper_runs_the_bytes_it_checked(self):
        """Audit M6: the helper used to check the job file's hash, then open the file again to run it."""
        seen = []
        real = modinstall.run_job
        def run_job(path, recover=False, job=None):
            seen.append(job)
            return {"ok": True}
        modinstall.run_job = run_job
        self.addCleanup(setattr, modinstall, "run_job", real)
        job = os.path.join(self.data, "job.json")
        with open(job, "w") as f:
            json.dump({"kind": "install", "id": "same"}, f)
        self.assertEqual(modinstall._main(["x", "--job", job, "--sha", modinstall.sha256(job)]), 0)
        self.assertEqual(seen, [{"kind": "install", "id": "same"}], "the job came from the checked read, not a second one")

    def test_elevated_helper_refuses_a_changed_job(self):
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = self.installer(fake)
        plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        job = os.path.join(self.data, "job.json")
        with open(job, "w") as f:
            json.dump({"kind": "install"}, f)
        self.assertEqual(modinstall._main(["x", "--job", job, "--sha", "0" * 64]), 3)
        # A job whose targets leave the game's folders is refused even with the right hash.
        bad = {"kind": "install", "id": "x", "game_root": self.root, "user_dir": self.docs,
               "backup": os.path.join(self.data, modinstall.BACKUPS, "x"), "sources": [os.path.join(self.data, modinstall.STAGING)],
               "ops": [{"op": "put", "src": plan["changes"][0]["src"], "dst": os.path.join(self.tmp, "Windows", "evil.dll"),
                        "sha256": "0" * 64}]}
        with open(job, "w") as f:
            json.dump(bad, f)
        self.assertEqual(modinstall._main(["x", "--job", job, "--sha", modinstall.sha256(job)]), 1)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "Windows", "evil.dll")))


class Tidy(Base):
    def test_old_downloads_unpacked_copies_and_job_files_go(self):
        """Audit EX8: every TS2 Extender download, unpacked copy and job file was kept for good."""
        inst = self.installer(None)
        root = os.path.join(self.data, "Game Mods")
        root = inst.root
        for rel in ("downloads/TS2.Extender.0.9.0.LC.zip", "downloads/TS2.Extender.1.0.0.LC.zip", "staging/0.9.0-LC/x",
                    "staging/1.0.0-LC/x", "jobs/old.json", "jobs/old.result.json", "jobs/new.json"):
            self.write(os.path.join(root, *rel.split("/")), b"x")
        past = time.time() - 40 * 86400
        for n in ("old.json", "old.result.json"):
            os.utime(os.path.join(root, "jobs", n), (past, past))
        inst.tidy(keep={("1.0.0", "LC")})
        left = sorted(os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/") for dp, _, fs in os.walk(root) for f in fs)
        self.assertEqual(left, ["downloads/TS2.Extender.1.0.0.LC.zip", "jobs/new.json", "staging/1.0.0-LC/x"])
        self.write(os.path.join(root, "jobs", "x.journal.json"), b"{}")
        self.write(os.path.join(root, "jobs", "older.json"), b"x")
        os.utime(os.path.join(root, "jobs", "older.json"), (past, past))
        inst.tidy(keep={("1.0.0", "LC")})
        self.assertTrue(os.path.exists(os.path.join(root, "jobs", "older.json")), "nothing goes while a job is unfinished")


class Note(unittest.TestCase):
    def test_variants(self):
        st = {"install": "x", "extender": False, "rpc": False, "fix": None, "tsbin": None, "mod_files": []}
        self.assertEqual(gamemods.note(st)["kind"], "install")
        self.assertEqual(gamemods.note({**st, "rpc": True, "fix": "rpc"})["kind"], "switch")
        self.assertIsNone(gamemods.note({**st, "fix": "manual"})["kind"])
        ext = {**st, "extender": True, "fix": "extender"}
        self.assertIsNone(gamemods.note(ext, None, None, {"version": "1.0.0"})["kind"])        # version unknown: never a guess
        n = gamemods.note(ext, None, "0.9.2", {"version": "1.0.0"})
        self.assertEqual((n["kind"], n["installed"], n["version_from"]), ("update", "0.9.2", "bridge"))
        self.assertIsNone(gamemods.note(ext, None, "1.0.0", {"version": "1.0.0"})["kind"])
        self.assertIsNone(gamemods.note(ext, None, "0.9.2", None)["kind"])                      # latest not looked up yet
        self.assertIn("First-Born Syndrome (the game's broken random number generator)", gamemods.FIXES["extender"]["fixes"])

    def test_offered_with_a_warning_where_it_hasnt_been_tried(self):
        """7.13 (owner, 3 Dec 2026): every copy with Sims2EP9.exe can have it. Only the Steam Legacy Collection goes
        without a warning; the main-screen note never pushes it on any other copy. Can't be installed: no
        Sims2EP9.exe, or an edition the tracker can't tell."""
        st = {"install": "x", "extender": False, "rpc": False, "fix": None, "tsbin": None, "mod_files": [],
              "blocked": None, "warn": gamemods.UNTESTED}
        self.assertIsNone(gamemods.note(st)["kind"], "not pushed on a copy it hasn't been tried with")
        self.assertEqual(gamemods.note({**st, "warn": None})["kind"], "install")
        self.assertEqual(gamemods.note({**st, "rpc": True, "fix": "rpc"})["kind"], "switch")
        cant = {**st, "warn": None, "blocked": gamemods.NEEDS_EP9}
        self.assertIsNone(gamemods.note(cant)["kind"])
        self.assertEqual(gamemods.note({**cant, "extender": True, "fix": "extender"}, None, "0.9", {"version": "1.0.0"})["kind"], "remove")
        self.assertEqual(gamemods.install_kind(r"C:\Program Files\EA Games\The Sims 2 Ultimate Collection"), "ultimate-ea")
        self.assertEqual([gamemods.extender_zip(k) for k in ("legacy-steam", "legacy-ea", "legacy-added", "ultimate-ea",
                                                              "ultimate-added", "disc", "disc-added", "unknown-added")],
                         ["LC", "LC", "LC", "UC", "UC", "UC", "UC", None])
        self.assertEqual(gamemods.extender_feasible(None, r"C:\G\TSBin\Sims2EP9.exe", "disc")["reason"], None)
        self.assertEqual(gamemods.extender_feasible(None, r"C:\G\TSBin\Sims2.exe", "disc")["reason"], gamemods.NEEDS_EP9)
        self.assertEqual(gamemods.extender_feasible(None, r"C:\G\TSBin\Sims2EP9.exe", "unknown-added")["reason"], gamemods.CANT_TELL)
        self.assertIn("2 December 2026", gamemods.TRIED["ultimate-ea"], "what happened when it was tried there is said")


class Bridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.folder = os.path.join(self.tmp, bridge.FOLDER)
        os.makedirs(self.folder)

    def write(self, name, text):
        with open(os.path.join(self.folder, name), "w", encoding="utf-8") as f:
            f.write(text)

    def test_script_is_read_only(self):
        with open(bridge.source(), encoding="utf-8") as f:
            lua = f.read()
        for word in ("Set", "Create", "Remove", "DataWriter", "ExecuteCommand", "RunTree", "io.", "os.remove", "os.execute"):
            self.assertNotIn(word, lua, f"the bridge must only read: {word!r} found")
        self.assertTrue(lua.startswith(bridge.MARK))
        # Every file it writes is in its own folder.
        # session/notes lines, live.json (three kinds: plain, on a lot, paused), and (bridge 23) last.txt
        self.assertEqual(lua.count("WriteFile"), 5)
        self.assertEqual(sorted(set(re.findall(r'dir \.\. "/([^"]+)"', lua))), ["last.txt", "live.json", "want.txt"])
        self.assertIn('local dir = GetUserDirectory() .. "/TS2Tracker"', lua)

    def test_install_and_remove(self):
        self.assertFalse(bridge.installed(self.tmp))
        bridge.install(self.tmp)
        self.assertTrue(bridge.installed(self.tmp))
        other = os.path.join(self.tmp, "Lua", "Someone.lua")
        with open(other, "w") as f:
            f.write("-- not ours")
        self.assertTrue(bridge.remove(self.tmp))
        self.assertFalse(bridge.installed(self.tmp))
        self.assertTrue(os.path.exists(other))     # only ever its own file

    def test_live_json_strict(self):
        self.write("live.json", '{"v":1,"bridge":1,"t":1764680000.000,"up":3.5,"ext":"1.0.0","where":"lot","hood":null,"lot":null,"junk":[1]}')
        live = bridge.read_live(self.tmp)
        self.assertEqual((live["ext"], live["where"], live["fresh"]), ("1.0.0", "lot", True))
        self.assertNotIn("junk", live)
        for bad in ('{"v":1,"where":"lot"', '{"v":2}', '[1]', '{"v":1,"t":NaN}', "x" * (bridge.MAX_LIVE + 1)):
            self.write("live.json", bad)
            self.assertIsNone(bridge.read_live(self.tmp), bad[:20])
        self.write("live.json", '{"v":1,"where":"somewhere"}')
        self.assertIsNone(bridge.read_live(self.tmp)["where"])
        self.assertFalse(bridge.read_live(self.tmp, now=time.time() + bridge.STALE + 5)["fresh"])

    def test_the_game_can_replace_its_files_while_the_tracker_reads_them(self):
        """Part 9: plain open() doesn't share delete or rename on Windows, so the game's next write could fail."""
        import safefile
        self.write("live.json", '{"v":1,"where":"lot"}')
        self.write("notes.jsonl", '{"t":1764680000,"text":"hello"}\n')
        bridge.install(self.tmp)
        real, moved = safefile.open_shared, []

        mine = os.path.join(os.path.abspath(self.tmp), "")

        def opened(path, *args, **kw):
            f = real(path, *args, **kw)
            if not os.path.abspath(path).startswith(mine):   # (another test's thread, still reading the real game: never rename that)
                return f
            os.replace(path, path + ".new")   # the game replaces the file mid-read
            os.replace(path + ".new", path)
            moved.append(os.path.basename(path))
            return f
        safefile.open_shared = opened
        try:
            self.assertEqual(bridge.read_live(self.tmp)["where"], "lot")
            self.assertEqual([n["text"] for n in bridge.read_notes(self.tmp)], ["hello"])
            bridge._versions.clear()
            self.assertIsNotNone(bridge.script_version(bridge.script_path(self.tmp)))
        finally:
            safefile.open_shared = real
        self.assertEqual(moved, ["live.json", "notes.jsonl", bridge.SCRIPT])

    def test_notes_and_sessions(self):
        self.write("notes.jsonl", '{"t":1764680000,"up":1,"where":"lot","text":"Ada  got promoted"}\nnot json\n'
                                  '{"t":null,"text":"no time"}\n{"t":1764680100,"text":"   "}\n{"t":1764680200,"text":"x","where":"evil"}\n')
        notes = bridge.read_notes(self.tmp)
        self.assertEqual([(n["text"], n["where"]) for n in notes], [("Ada  got promoted", "lot"), ("x", None)])
        self.write("session.jsonl", '{"t":1764680000,"event":"lot_loaded"}\n{"t":1764680000,"event":"rm -rf"}\n')
        self.assertEqual(bridge.read_sessions(self.tmp), [{"t": 1764680000.0, "event": "lot_loaded"}])

    def test_sessions_read_once_until_the_file_changes(self):
        """Review M5: every challenge request reads session.jsonl; it's read again only when it changes."""
        self.write("session.jsonl", '{"t":1764680000,"event":"lot_loaded"}\n')
        reads = []
        real = bridge._lines
        bridge._lines = lambda p: reads.append(p) or real(p)
        try:
            a, b = bridge.read_sessions(self.tmp), bridge.read_sessions(self.tmp)
            self.assertEqual((a, len(reads)), (b, 1))
            a.append("changed by a caller")
            self.assertEqual(len(bridge.read_sessions(self.tmp)), 1, "a caller's change reached the kept copy")
            self.write("session.jsonl", '{"t":1764680000,"event":"lot_loaded"}\n{"t":1764680100,"event":"hood_loaded"}\n')
            self.assertEqual([x["event"] for x in bridge.read_sessions(self.tmp)], ["lot_loaded", "hood_loaded"])
            self.assertEqual(len(reads), 2)
        finally:
            bridge._lines = real

    def test_long_logs_are_read_quickly_and_the_same_way(self):
        """Audit EX6: lot visits and events scanned the whole log once per line."""
        import time as _t
        T = 1764680000
        sess = []
        for i in range(3000):
            sess.append({"t": T + 10 * i, "event": "lot_ready", "family": 7, "lot": 11, "name": "N001_User00011 - Don"})
            sess.append({"t": T + 10 * i + 5, "event": "lot_loaded"})
        self.write("session.jsonl", "\n".join(json.dumps(x) for x in sess) + "\n")
        evs = [{"t": T + 10 * i + 2, "event": "npc", "family": 7, "lot": 11, "type": 32, "nid": 70, "name": "NPC - Shrink"} for i in range(3000)]
        self.write("events.jsonl", "\n".join(json.dumps(x) for x in evs) + "\n")
        bridge._SESSIONS.clear()
        t0 = _t.perf_counter()
        visits = bridge.lot_visits(bridge.read_sessions(self.tmp), "N001")
        got = bridge.read_events(self.tmp)
        took = _t.perf_counter() - t0
        self.assertEqual(len(visits), 3000)
        self.assertEqual((visits[0]["end"], visits[-1]["end"]), (T + 5, T + 29995))
        self.assertEqual(len(got), 3000)
        self.assertTrue(all(e["folder"] == "N001" for e in got), "each event finds the lot_ready line before it")
        self.assertLess(took, 2.0, f"took {took:.2f} s")

    def test_events_read_strictly(self):
        T = 1764680000
        lines = [
            {"t": T, "up": 5, "event": "lot_loaded"},
            {"t": T + 1, "event": "npc", "family": 7, "lot": 11, "type": 32, "nid": 70,
             "name": "NPC - Unique - Therapist - AspirationFailure", "near": "N001_User00011 - Don"},
            {"t": T + 2, "event": "aspiration", "family": 7, "lot": 11, "nid": 24, "name": "N001_User00011 - Don",
             "old": 32, "new": 4, "age": 19},
            {"t": T + 3, "event": "npc", "family": 7, "lot": 11, "type": 32, "nid": 0, "name": "NPC - Shrink", "near": ""},
            {"t": T + 4, "event": "money", "delta": 1000}, {"t": T + 5, "event": "npc", "family": "7", "type": 32},
            {"t": "soon", "event": "aspiration"}, [1, 2], {"t": T + 6, "event": "aspiration", "nid": 24, "old": 1e99,
                                                         "new": 4, "age": 19, "name": "N001_User00011 - Don"}]
        self.write("events.jsonl", "\n".join(json.dumps(x) for x in lines) + "\nnot json\n{\"t\":NaN}\n")
        self.write("session.jsonl", json.dumps({"t": T, "event": "lot_loaded"}) + "\n" + json.dumps(
            {"t": T + 0.5, "event": "lot_ready", "family": 7, "lot": 11, "name": "G002_User00001 - Other"}) + "\n")
        ev = bridge.read_events(self.tmp)
        self.assertEqual([(e["event"], e["t"]) for e in ev], [("npc", T + 1.0), ("aspiration", T + 2.0), ("npc", T + 3.0)])
        self.assertEqual((ev[0]["folder"], ev[0]["family"], ev[0]["lot"], ev[0]["type"], ev[0]["nid"]), ("N001", 7, 11, 32, 70))
        self.assertEqual((ev[1]["folder"], ev[1]["old"], ev[1]["new"], ev[1]["age"], ev[1]["nid"]), ("N001", 32, 4, 19, 24))
        self.assertEqual(ev[2]["folder"], "G002", "no name with a folder code: the lot_ready line before it")
        ready = [x for x in bridge.read_sessions(self.tmp) if x["event"] == "lot_ready"]
        self.assertEqual(ready, [{"t": T + 0.5, "event": "lot_ready", "family": 7, "lot": 11, "folder": "G002"}])
        self.write("events.jsonl", "x" * (bridge.MAX_LOG * 2))
        self.assertEqual(bridge.read_events(self.tmp), [])


class GameEventsIntoHistory(helpers.TempCase):
    """Bridge 3's events.jsonl becomes History rows (source "game", field "event") in the right neighborhood."""
    def setUp(self):
        super().setUp()
        import server
        self.w = server.Watcher(self.store, self.data, [])
        self.instd = self.store.instances()[0]
        self.hood = f"{self.instd['id']}~N001"
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT INTO hoods (id, name, stamp, ingested_at) VALUES (?,?,?,?)", (self.hood, "Pleasantview", 1.0, 1.0))
            self.store.conn.execute("INSERT INTO sims (hood, guid, data, first_seen, last_seen) VALUES (?,?,?,?,?)",
                                    (self.hood, "aaaa0001", json.dumps({"guid": "aaaa0001", "instance": 24, "first": "Don"}), 1, 1))
        self.add_family(self.hood, 7, "Lothario", ["aaaa0001"], lot=11)
        self.folder = os.path.join(self.instd["path"], bridge.FOLDER)
        os.makedirs(self.folder, exist_ok=True)

    def put(self, lines, extra=""):
        with open(os.path.join(self.folder, "events.jsonl"), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines) + extra)

    def rows(self):
        return [r for r in self.store.history(self.hood, limit=1000) if r["field"] == "event"]

    def test_events_become_history(self):
        t = time.time() - 300
        self.put([{"t": t, "event": "npc", "family": 7, "lot": 11, "type": 32, "nid": 70,
                   "name": "NPC - Unique - Therapist - AspirationFailure", "near": "N001_User00011 - Don"},
                  {"t": t + 60, "event": "aspiration", "family": 7, "lot": 11, "nid": 24,
                   "name": "N001_User00011 - Don", "old": 32, "new": 4, "age": 19}])
        self.w._bridge_events()
        got = sorted((r["subject"], r["old"], r["new"], r["source"], round(r["stamp"])) for r in self.rows())
        self.assertEqual(got, [("aaaa0001", "aspiration", "Knowledge → Fortune", "game", round(t + 60)),
                               ("family:7", "shrink", "", "game", round(t))])
        self.assertIn("event", {r["field"] for r in self.store.challenge_rows(self.hood)})

    def test_events_already_read_are_forgotten(self):
        """Audit SV8: every event read was remembered for the whole run."""
        t = time.time() - 300
        self.put([{"t": t + i, "event": "aspiration", "family": 7, "lot": 11, "nid": 24, "name": "N001_User00011 - Don",
                   "old": 32, "new": 4, "age": 19} for i in range(50)])
        self.w._bridge_events()
        self.assertEqual(len(self.rows()), 50)
        self.assertLessEqual(len(self.w._events_done), 1, "only the events at the newest time are kept")
        self.w._bridge_events()
        self.assertEqual(len(self.rows()), 50, "nothing read twice")

    def test_an_event_goes_to_the_sim_here_now(self):
        """Part 9: a Sim who left with the same number as Don isn't given Don's event."""
        with self.store.lock, self.store.conn:
            don = self.store.conn.execute("SELECT * FROM sims WHERE hood=? AND guid='aaaa0001'", (self.hood,)).fetchone()
            self.store.conn.execute("DELETE FROM sims WHERE hood=? AND guid='aaaa0001'", (self.hood,))
            self.store.conn.execute("INSERT INTO sims (hood, guid, data, first_seen, last_seen, gone) VALUES (?,?,?,?,?,1)",
                                    (self.hood, "bbbb0002", json.dumps({"guid": "bbbb0002", "instance": 24, "first": "Old"}), 1, 1))
            self.store.conn.execute("INSERT INTO sims (hood, guid, data, first_seen, last_seen) VALUES (?,?,?,?,?)",
                                    (self.hood, "aaaa0001", don["data"], 1, 1))
        self.put([{"t": time.time() - 300, "event": "aspiration", "family": 7, "lot": 11, "nid": 24,
                   "name": "N001_User00011 - Don", "old": 32, "new": 4, "age": 19}])
        real = self.store.hood

        def gone_first(*a, **k):   # (Part 9 review) the gone Sim listed first, so the old "first with the number" fails
            h = real(*a, **k)
            if h:
                h["sims"] = sorted(h["sims"], key=lambda x: not x.get("gone"))
            return h
        with mock.patch.object(self.store, "hood", gone_first):
            self.assertTrue(self.store.hood(self.hood)["sims"][0].get("gone"), "the gone Sim comes first")
            self.w._bridge_events()
        self.assertEqual([r["subject"] for r in self.rows()], ["aaaa0001"])

    def test_shrink_on_another_lot_isnt_recorded(self):
        """Review I1: only a Shrink visit to the household's own lot counts (the spec)."""
        t = time.time() - 300
        self.put([{"t": t, "event": "npc", "family": 7, "lot": 40, "type": 32, "nid": 70, "name": "N001_User00070 - Shrink"}])
        self.w._bridge_events()
        self.assertEqual(self.rows(), [])

    def test_sophomore_marked_when_seen(self):
        """Review I3: a change seen live for a Sim at college going into semester 3 is University's free one, and
        so is one a save shows for a Sim in semester 3; both are marked then, not worked out later."""
        with self.store.lock, self.store.conn:
            self.store.conn.execute("UPDATE sims SET data=? WHERE guid='aaaa0001'", (json.dumps(
                {"guid": "aaaa0001", "instance": 24, "first": "Don", "age": "Young Adult", "college": {"major": "", "semester": 2}}),))
        t = time.time() - 300
        self.put([{"t": t, "event": "aspiration", "family": 7, "lot": 11, "nid": 24, "name": "N001_User00011 - Don",
                   "old": 32, "new": 4, "age": 64}])
        self.w._bridge_events()
        self.assertEqual([r["old"] for r in self.rows()], ["aspiration_free"])
        base = {"id": self.hood, "name": "Pleasantview", "families": [{"id": 7, "name": "Lothario", "lot": 11, "funds": 0,
                                                                        "household": True, "members": ["aaaa0001"]}]}
        don = {"guid": "aaaa0001", "instance": 24, "first": "Don", "last": "", "age": "Young Adult", "aspiration": "Knowledge",
               "college": {"major": "", "semester": 2}, "skills": {}, "personality": {}, "family_id": 7, "playable": True,
               "dead": False, "household": "Lothario", "gender": "Male", "funds": 0, "family_friends": 0, "memories": [],
               "tree": {"parents": [], "children": [], "spouses": [], "siblings": []}}
        self.store.ingest(dict(base, stamp=2.0, sims=[don]))
        self.store.ingest(dict(base, stamp=3.0, sims=[dict(don, aspiration="Fortune", college={"major": "", "semester": 3})]))
        rows = [(r["field"], round(r["stamp"])) for r in self.store.challenge_rows(self.hood)
                if r["field"] in ("aspiration", "sophomore") and r["stamp"] >= 2.5]
        self.assertEqual(sorted(rows), [("aspiration", 3), ("sophomore", 3)])

    def test_events_wait_for_the_save_that_knows_them(self):
        """Review I4: an event for a Sim (or neighborhood) the tracker hasn't stored yet waits for the next save,
        and a second event in the same second as one already read still counts."""
        t = round(time.time()) - 300
        asp = {"t": t, "event": "aspiration", "family": 7, "lot": 11, "nid": 31, "name": "N001_User00031 - Dina",
               "old": 1, "new": 4, "age": 19}
        shrink = {"t": t, "event": "npc", "family": 7, "lot": 11, "type": 32, "nid": 70, "name": "N001_User00070 - Shrink"}
        self.put([shrink])
        self.w._bridge_events()
        self.put([shrink, asp])        # Dina's change, written in the same second, after the first read
        self.w._bridge_events()
        self.assertEqual([r["subject"] for r in self.rows()], ["family:7"], "Dina isn't in the stored neighborhood yet")
        with self.store.lock, self.store.conn:   # the next save has her
            self.store.conn.execute("INSERT INTO sims (hood, guid, data, first_seen, last_seen) VALUES (?,?,?,?,?)",
                                    (self.hood, "aaaa0031", json.dumps({"guid": "aaaa0031", "instance": 31, "first": "Dina"}), 2, 2))
            self.store.conn.execute("UPDATE hoods SET stamp=2.0 WHERE id=?", (self.hood,))
        self.w._bridge_events()
        self.assertEqual(sorted(r["subject"] for r in self.rows()), ["aaaa0031", "family:7"])
        self.w._bridge_events()
        self.assertEqual(len(self.rows()), 2)

    def test_events_read_once(self):
        t = time.time() - 300
        self.put([{"t": t, "event": "npc", "family": 7, "lot": 11, "type": 32, "nid": 70, "name": "N001_User00070 - Shrink"}])
        self.w._bridge_events()
        self.w._bridge_events()
        self.assertEqual(len(self.rows()), 1)
        self.store.set_setting(f"events_seen:{self.instd['id']}", 0)   # even if the bookmark is lost: no duplicate
        self.w._bridge_events()
        self.assertEqual(len(self.rows()), 1)

    def test_events_bad_lines_ignored(self):
        t = time.time() - 300
        good = {"t": t, "event": "npc", "family": 7, "lot": 11, "type": 32, "nid": 70, "name": "N001_User00070 - Shrink"}
        self.put([{"t": t + 1, "event": "npc", "family": 7, "type": 32, "nid": 9, "name": "G009_User00009 - Elsewhere"},
                  {"t": t + 2, "event": "aspiration", "family": 7, "nid": 555, "name": "N001_User00555 - Unknown",
                   "old": 1, "new": 2, "age": 19},
                  {"t": t + 3, "event": "teleport"}] + [good] * 3, extra="{broken\n" * 10_000)
        self.w._bridge_events()
        self.assertEqual([r["subject"] for r in self.rows()], ["family:7"])
        self.assertEqual(self.store.history(f"{self.instd['id']}~G009"), [])


class NotesIntoJournal(helpers.TempCase):
    def test_note_goes_to_the_household_saved_next(self):
        import server
        w = server.Watcher(self.store, self.data, [])
        inst = self.store.instances()[0]
        hood = f"{inst['id']}~N001"
        self.add_family(hood, 7, "Pleasant", [])
        t = time.time() - 600
        self.add_play(hood, 7, t + 300)
        folder = os.path.join(inst["path"], bridge.FOLDER)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "notes.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"t": t, "text": "Daniel flirted with the maid"}) + "\n"
                    + json.dumps({"t": time.time() - 5, "text": "not saved yet"}) + "\n")
        w._bridge_notes()
        w._bridge_notes()     # twice: no duplicates
        notes = self.store.journal(hood).get("family:7", [])
        self.assertEqual([n["text"] for n in notes], ["From the game: Daniel flirted with the maid"])
        self.assertAlmostEqual(notes[0]["created"], t, places=0)

    def test_two_notes_in_the_same_second_are_both_kept(self):
        """Audit S6: a second note with the same time as the last one taken was skipped for good."""
        import server
        w = server.Watcher(self.store, self.data, [])
        inst = self.store.instances()[0]
        hood = f"{inst['id']}~N001"
        self.add_family(hood, 7, "Pleasant", [])
        t = float(int(time.time() - 600))
        self.add_play(hood, 7, t + 300)
        path = os.path.join(inst["path"], bridge.FOLDER, "notes.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"t": t, "text": "First"}) + "\n")
        w._bridge_notes()
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": t, "text": "Second, same second"}) + "\n")
        w._bridge_notes()
        w._bridge_notes()
        self.assertEqual(sorted(n["text"] for n in self.store.journal(hood).get("family:7", [])),
                         ["From the game: First", "From the game: Second, same second"])


    def test_a_flood_of_notes_in_one_second_isnt_added_again_and_again(self):
        """Safety review 7.54: past 50 notes with the same time, the extra ones went in again at every check."""
        import server
        w = server.Watcher(self.store, self.data, [])
        inst = self.store.instances()[0]
        hood = f"{inst['id']}~N001"
        self.add_family(hood, 7, "Pleasant", [])
        t = float(int(time.time() - 600))
        self.add_play(hood, 7, t + 300)
        path = os.path.join(inst["path"], bridge.FOLDER, "notes.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps({"t": t, "text": f"note {i}"}) + "\n" for i in range(60)))
        for _ in range(4):
            w._bridge_notes()
        self.assertEqual(len(self.store.journal(hood).get("family:7", [])), 50)


class OddLiveLinkFiles(unittest.TestCase):
    """Safety review 7.54: files in the Live link's folder that any program could write."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.folder = os.path.join(self.tmp, bridge.FOLDER)
        os.makedirs(self.folder)

    def write(self, name, text):
        with open(os.path.join(self.folder, name), "w", encoding="utf-8") as f:
            f.write(text)

    def test_deeply_nested_files_are_skipped(self):
        self.write("live.json", "[" * 100_000 + "]" * 100_000)
        self.assertIsNone(bridge.read_live(self.tmp))
        self.write("session.jsonl", "[" * 100_000 + "]" * 100_000 + "\n"
                   + json.dumps({"t": time.time() - 60, "event": "lot_loaded"}) + "\n")
        self.assertEqual([s["event"] for s in bridge.read_sessions(self.tmp)], ["lot_loaded"])

    def test_lines_dated_ahead_are_ignored(self):
        """One line dated 2099 held back every later event."""
        now = time.time()
        self.write("events.jsonl", json.dumps({"t": 4_000_000_000, "event": "npc", "family": 1, "lot": 2, "type": 32,
                                               "nid": 5, "name": "N001_User00005 - X"}) + "\n")
        self.assertEqual(bridge.read_events(self.tmp), [])
        self.write("session.jsonl", json.dumps({"t": now + 3600, "event": "lot_loaded"}) + "\n"
                   + json.dumps({"t": now - 60, "event": "lot_loaded"}) + "\n")
        self.assertEqual(len(bridge.read_sessions(self.tmp)), 1)

    def test_install_wont_replace_someone_elses_file(self):
        lua = os.path.join(self.tmp, "Lua")
        os.makedirs(lua)
        with open(os.path.join(lua, bridge.SCRIPT), "w", encoding="utf-8") as f:
            f.write("-- someone else's script\n")
        self.assertFalse(bridge.install(self.tmp))
        with open(os.path.join(lua, bridge.SCRIPT), encoding="utf-8") as f:
            self.assertEqual(f.read(), "-- someone else's script\n")
        os.remove(os.path.join(lua, bridge.SCRIPT))
        self.assertTrue(bridge.install(self.tmp))
        self.assertTrue(bridge.installed(self.tmp))
        self.assertTrue(bridge.install(self.tmp), "our own one is updated")


if __name__ == "__main__":
    unittest.main()
