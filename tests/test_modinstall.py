"""TS2 Extender install / update / undo (modinstall.py), the main-screen note (gamemods.note) and the tracker bridge
(bridge.py, TS2Tracker.lua). Fake installs and a hand-made release zip in temporary folders; the network is stubbed."""
import hashlib
import io
import json
import os
import shutil
import tempfile
import time
import unittest
import zipfile

import helpers  # noqa: F401 (puts the app folder on the import path)
import bridge
import gamemods
import modinstall


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


LC_FILES = {"TSBin/TS2Extender.asi": b"asi-1.0", "TSBin/TS2Extender.ini": b"[General]\n", "TSBin/wininet.dll": b"loader",
            "TSBin/Splash/Legacy.png": b"png", "TSData/Res/ObjectScripts/ObjectScripts.package": b"DBPF-new",
            "Documents/Lua/TS2Extender.lua": b"-- lua", "Documents/Downloads/ld_timingFix.package": b"DBPF-fix"}


class Fake:
    """GitHub, as far as the installer sees it."""

    def __init__(self, zips, digest_ok=True):
        self.zips, self.calls = zips, []
        self.digest_ok = digest_ok

    def release(self):
        assets = []
        for ed, data in self.zips.items():
            sha = hashlib.sha256(data).hexdigest() if self.digest_ok else "0" * 64
            assets.append({"name": f"TS2.Extender.1.0.0.{ed}.zip", "size": len(data), "digest": "sha256:" + sha,
                           "browser_download_url": f"https://github.com/LazyDuchess/TS2-Extender/releases/download/1.0.0/TS2.Extender.1.0.0.{ed}.zip"})
        return {"tag_name": "1.0.0", "html_url": "https://github.com/LazyDuchess/TS2-Extender/releases/tag/1.0.0",
                "published_at": "2026-10-04T11:09:24Z", "assets": assets}

    def __call__(self, url, limit, accept=None):
        self.calls.append(url)
        if url == modinstall.API_LATEST:
            return json.dumps(self.release()).encode()
        for ed, data in self.zips.items():
            if url.endswith(f".{ed}.zip"):
                return data
        raise AssertionError("unexpected fetch " + url)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(gamemods._cache.clear)
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)
        self.install = os.path.join(self.tmp, "The Sims 2 Legacy Collection")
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
        self.assertEqual(ops[L("The Sims 2 Legacy Collection", "EP9", "TSBin", "TS2Extender.asi")], "add")
        self.assertEqual(ops[L("The Sims 2 Legacy Collection", "EP9", "TSData", "Res", "ObjectScripts", "ObjectScripts.package")], "replace")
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
        self.assertEqual(lua.count("WriteFile"), 3)   # session/notes lines, and live.json (two kinds)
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

    def test_notes_and_sessions(self):
        self.write("notes.jsonl", '{"t":1764680000,"up":1,"where":"lot","text":"Ada  got promoted"}\nnot json\n'
                                  '{"t":null,"text":"no time"}\n{"t":1764680100,"text":"   "}\n{"t":1764680200,"text":"x","where":"evil"}\n')
        notes = bridge.read_notes(self.tmp)
        self.assertEqual([(n["text"], n["where"]) for n in notes], [("Ada  got promoted", "lot"), ("x", None)])
        self.write("session.jsonl", '{"t":1764680000,"event":"lot_loaded"}\n{"t":1764680000,"event":"rm -rf"}\n')
        self.assertEqual(bridge.read_sessions(self.tmp), [{"t": 1764680000.0, "event": "lot_loaded"}])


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
        self.assertEqual([n["text"] for n in notes], ["🎮 Daniel flirted with the maid"])
        self.assertAlmostEqual(notes[0]["created"], t, places=0)


if __name__ == "__main__":
    unittest.main()
