"""Audit M8: the release tool's zip check (the rest talks to GitHub, so it's checked by hand at each release)."""
import os
import re
import sys
import unittest
import unittest.mock
import zipfile

from helpers import TempCase

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build_portable  # noqa: E402
import release  # noqa: E402


class VirusScanTests(TempCase):
    """Phase 7 item 8: Windows Defender scans the release zip before anything is pushed, and stops it on a threat or
    an answer it can't read."""
    def scan(self, out, code=0):
        exe = os.path.join(self.tmp, "MpCmdRun.exe")
        open(exe, "w").close()
        seen = []
        def runner(cmd, **k):
            seen.append(cmd)
            return unittest.mock.Mock(stdout=out, returncode=code)
        return lambda: release.virus_scan(os.path.join(self.tmp, "rel.zip"), exe=exe, runner=runner), seen

    def test_clean_zip_passes(self):
        go, seen = self.scan("Scan starting...\r\nScan finished.\r\nScanning C:\\x\\rel.zip found no threats.\r\n")
        self.assertEqual(go(), "Defender scan: no threats")
        self.assertIn("-DisableRemediation", seen[0])

    def test_threat_stops_the_release(self):
        go, _ = self.scan("Scan starting...\r\nScan finished.\r\nScanning C:\\x\\rel.zip found 1 threats.\r\n", code=2)
        with self.assertRaises(SystemExit) as e:
            go()
        self.assertIn("found 1 threat", str(e.exception))

    def test_an_answer_it_cant_read_stops_it(self):
        for out, code in (("", 0), ("Scan starting...\r\nCmdTool: Failed with hr = 0x80508023\r\n", 2), ("found no threats.", 0)):
            go, _ = self.scan(out, code)
            with self.assertRaises(SystemExit, msg=out):
                go()

    def test_no_defender_stops_it_unless_told(self):
        missing = os.path.join(self.tmp, "none", "MpCmdRun.exe")
        with unittest.mock.patch.dict(os.environ, {"S2T_NO_AV_SCAN": ""}), self.assertRaises(SystemExit):
            release.virus_scan("x.zip", exe=missing)
        with unittest.mock.patch.dict(os.environ, {"S2T_NO_AV_SCAN": "1"}):
            self.assertIn("skipped", release.virus_scan("x.zip", exe=missing))


class ZipCheckTests(TempCase):
    def make(self, ver="9.9", drop=None, extra=(), name="rel.zip"):
        path = os.path.join(self.tmp, name)
        top = "Sims 2 Tracker/"
        with zipfile.ZipFile(path, "w") as z:
            for f in build_portable.APP_FILES + build_portable.studio_files() + [build_portable.STUDIO_ON]:   # (7.83: Studio too)
                if f != drop:
                    z.writestr(top + "app/" + f, f'VERSION = "{ver}"\n' if f == "server.py" else "x")
            for n in ("Sims 2 Tracker.exe", "Read me.txt", *extra):
                z.writestr(top + n, "x")
        return path

    def check(self, path, ver="9.9"):
        real = release.ZIP
        release.ZIP = path
        try:
            release.check_zip(ver)
        finally:
            release.ZIP = real

    def test_a_good_zip_passes(self):
        self.check(self.make())

    def test_a_missing_file_a_stray_file_or_the_wrong_version_stops_it(self):
        for path, ver in ((self.make(drop="db.py", name="a.zip"), "9.9"), (self.make(drop=build_portable.STUDIO_ON, name="d.zip"), "9.9"), (self.make(extra=("data/tracker.db",), name="b.zip"), "9.9"), (self.make(name="c.zip"), "9.8")):
            with self.assertRaises(SystemExit):
                self.check(path, ver)

    def test_files_git_ignores_stay_out(self):
        """Audit Part 9: every file in studio\\ went in the zip, even ones git ignores (a measuring-only model, a stray
        log), so the zip didn't match the commit. They're left out, and the zip check refuses them."""
        real = build_portable.ignored_files
        files = build_portable.studio_files()
        self.assertTrue(files)
        build_portable.ignored_files = lambda where="studio": {files[0], "studio/web/face_points_model.json"}
        try:
            self.assertNotIn(files[0], build_portable.studio_files())
            path = self.make(extra=("app/studio/web/face_points_model.json",))
            with self.assertRaises(SystemExit):
                self.check(path)
        finally:
            build_portable.ignored_files = real
        self.assertIsInstance(real(), set)


class ReleaseToolingTests(TempCase):
    """Release tooling (15 Dec 2026): the version bump from PARKED, the limit warning, the per-file times and the
    previous release picked for the after-release check."""

    PARKED = ("# Parked\n\n## What's new, ready for the next release\n\n"
              "Lines for `WHATS_NEW` in `index.html` at the next release. Take each off when it's used.\n"
              "Everything waiting here went out in 7.84 to 7.94 (15 Dec 2026).\n\n- Group:\n"
              '  - "Find online lists the closest."\n  - "A line with \\"quotes\\" in it."\n'
              "- A plain line, Alt+\u2191 too. (Phase 5 step 7)\n- Ends (in brackets) as it is.\n"
              "- A wrapped line goes on\n  to the next one. (Phase 6 extra; off until its sitting)\n\n## Next section\nkept\n")

    def test_next_version(self):
        self.assertEqual([release.next_version(v) for v in ("7.94", "7.99", "8.00", "10.9")], ["7.95", "8.00", "8.01", "11.0"])

    def test_a_catch_up_that_changes_the_tools_is_noticed(self):
        # 7.96 went out without its file list: the run had loaded the old tools before catching up
        from unittest import mock
        seen = []
        for out, want in (("tools/release.py\n", True), ("", False)):
            with mock.patch.object(release, "run", lambda *c, **k: seen.append(c) or mock.Mock(stdout=out)):
                self.assertEqual(release.tools_changed("abc"), want)
        self.assertEqual(seen[0], ("git", "diff", "--name-only", "abc", "HEAD", "--", "tools"))

    def test_lines_taken_from_parked_and_the_list_emptied(self):
        lines, after = release.take_ready(self.PARKED, "7.95", "16 Dec 2026")
        self.assertEqual(lines, ["Find online lists the closest.", 'A line with "quotes" in it.',
                                 "A plain line, Alt+\u2191 too.", "Ends (in brackets) as it is.",
                                 "A wrapped line goes on to the next one."])
        self.assertIn("Everything waiting here went out in 7.84 to 7.95 (16 Dec 2026).", after)
        self.assertIn("Lines for `WHATS_NEW`", after)
        self.assertNotIn("Find online", after)
        self.assertTrue(after.endswith("## Next section\nkept\n"))
        self.assertEqual(release.take_ready(after, "7.96", "x")[0], [])

    def test_whats_new_entry_goes_on_top_and_parses(self):
        html = "x\nconst WHATS_NEW = [\n  [\"7.94\", [\"old\"],\n    []],\n];\n"
        out = release.add_whats_new(html, "7.95", ['Say "hi"', "back\\slash"])
        body = out[out.index("[", out.index("WHATS_NEW")):out.index("];") + 1]
        import json
        got = json.loads(body.replace("\n", "").replace("],]", "]]"))   # the list's last comma, fine in JS
        self.assertEqual(got[0], ["7.95", ['Say "hi"', "back\\slash"], []])
        self.assertEqual(got[1][0], "7.94")

    def test_bump_notes_come_from_the_top_whats_new_entry(self):
        """(8.35 review C14) --bump without --notes published only "See What's new in the tracker..."."""
        html = release.add_whats_new("x\nconst WHATS_NEW = [\n  [\"7.94\", [\"old\"],\n    []],\n];\n", "7.95", ['Say "hi"', "Two"])
        self.assertEqual(release.whats_new_notes(html, "7.95"), '- Say "hi"\n- Two')
        self.assertEqual(release.whats_new_notes(html, "7.96"), "", "not this version's entry")
        with open(os.path.join(release.ROOT, release.whats_new_file()), encoding="utf-8") as f:
            page = f.read()
        top = re.search(r'const WHATS_NEW = \[\s*\["([^"]+)"', page).group(1)
        self.assertTrue(release.whats_new_notes(page, top).startswith("- "), "the real list reads")

    def test_whats_new_lives_in_its_own_page_part(self):
        """(8.32) --bump adds the new version's lines to page/whats_new.js, which index.html includes."""
        self.assertEqual(release.whats_new_file(), "page/whats_new.js")

    def test_a_zip_near_the_updater_limit_is_warned_about(self):
        import updater
        self.assertEqual(release.near_limits(updater.MAX_DOWNLOAD // 2), [])
        self.assertTrue(release.near_limits(int(updater.MAX_DOWNLOAD * 0.95)))

    def test_a_much_slower_test_file_is_named_and_times_kept(self):
        path = os.path.join(self.tmp, "times.json")
        self.assertEqual(build_portable.compare_times({"test_a": 10.0, "test_b": 50.0}, path), [])   # first build: nothing
        out = build_portable.compare_times({"test_a": 40.0, "test_b": 60.0, "test_c": 99.0}, path)
        self.assertEqual(len(out), 1)
        self.assertIn("test_a took 40 s (was 10 s)", out[0])
        self.assertEqual(build_portable.compare_times({"test_a": 45.0}, path), [])   # 40 s is now the last build's

    def test_previous_release_is_the_next_older_published_one(self):
        import release_check
        rels = [{"tag": "v7.95"}, {"tag": "v7.94"}, {"tag": "v7.93"}]
        self.assertEqual(release_check.previous_of("v7.95", rels), "v7.94")
        self.assertIsNone(release_check.previous_of("v7.93", rels))
        with self.assertRaises(SystemExit):
            release_check.previous_of("v9.99", rels)

    def test_an_update_by_the_previous_updater_is_checked_file_by_file(self):
        """(Phase 5 step 8 follow-up) step 5 compares what an update replaces (app\\ and the launcher) in the new zip
        with the updated copy, leaving out what each PC makes, and tells the changed-files way from the whole zip."""
        import io
        import zipfile
        import release_check as rc
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("Sims 2 Tracker/app/server.py", b'VERSION = "7.97"')
            z.writestr("Sims 2 Tracker/app/web/index.html", b"<html>")
            z.writestr("Sims 2 Tracker/Sims 2 Tracker.exe", b"MZ1")
            z.writestr("Sims 2 Tracker/runtime/python.exe", b"MZpy")   # never replaced by an update
            z.writestr("Sims 2 Tracker/app/", b"")
        with zipfile.ZipFile(buf) as z:
            want = rc.zip_manifest(z)
        self.assertEqual(sorted(want), ["Sims 2 Tracker.exe", "app/server.py", "app/web/index.html"])
        top = os.path.join(self.tmp, "copy")
        for rel, data in (("app/server.py", b'VERSION = "7.97"'), ("app/web/index.html", b"<html>"), ("Sims 2 Tracker.exe", b"MZ1"),
                          ("app/careers.json", b"{}"), ("app/__pycache__/server.cpython-315.pyc", b"x"), ("runtime/python.exe", b"old")):
            os.makedirs(os.path.dirname(os.path.join(top, rel)), exist_ok=True)
            with open(os.path.join(top, rel), "wb") as f:
                f.write(data)
        self.assertEqual(rc.differences(want, rc.copy_manifest(top)), [])
        with open(os.path.join(top, "app", "web", "index.html"), "wb") as f:
            f.write(b"<old>")
        with open(os.path.join(top, "app", "stray.py"), "wb") as f:
            f.write(b"")
        os.remove(os.path.join(top, "Sims 2 Tracker.exe"))
        self.assertEqual(rc.differences(want, rc.copy_manifest(top)),
                         ["missing: Sims 2 Tracker.exe", "extra: app/stray.py", "different: app/web/index.html"])
        self.assertEqual(rc.way_taken(["Finding what changed", "Downloading 3 changed files: 0.2 MB of 0.3 MB"], []), "changed")
        self.assertEqual(rc.way_taken(["Finding what changed", "Downloading: 4.0 MB of 110.0 MB"],
                                      ["Update: the whole zip instead of only the changed files (6 pieces)"]), "whole")
        self.assertIsNone(rc.way_taken([], []))
        self.assertTrue(rc.version_of("v7.96") >= rc.LISTS_FROM > rc.version_of("v7.95"))


class RealFolderGuardTests(TempCase):
    """(faster builds, 16 Dec 2026) tools/testgroup.py fails a group whose tests open or list a real game folder."""
    def run_group(self, body, real):
        import json
        import subprocess
        here = os.path.join(self.tmp, "group")
        import shutil
        shutil.rmtree(here, ignore_errors=True)
        os.makedirs(here)
        with open(os.path.join(here, "test_made_up.py"), "w", encoding="utf-8") as f:
            f.write("import os\nimport unittest\n\nclass T(unittest.TestCase):\n    def test_it(self):\n" + body + "\n")
        runner = os.path.join(os.path.dirname(build_portable.__file__), "testgroup.py")
        times = os.path.join(self.tmp, "times.json")
        env = dict(os.environ, S2T_REAL_FOLDERS=real, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, "-B", runner, "60", times, "test_made_up"], cwd=here, env=env,
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        with open(times, encoding="utf-8") as f:
            self.assertIn("test_made_up", json.load(f))
        return r.returncode, r.stdout + r.stderr

    def test_a_test_reading_a_real_game_folder_fails_its_group(self):
        real = os.path.join(self.tmp, "EA Games", "The Sims 2 Legacy")
        os.makedirs(os.path.join(real, "Downloads"))
        with open(os.path.join(real, "Downloads", "a.package"), "wb") as f:
            f.write(b"DBPF")
        code, out = self.run_group(f"        os.listdir({os.path.join(real, 'Downloads')!r})", real)
        self.assertEqual(code, 1, out)
        self.assertIn("Read the PC's real game folders: test_made_up.T.test_it: ", out)
        code, out = self.run_group(f"        open({os.path.join(real, 'Downloads', 'a.package')!r}, 'rb').close()", real)
        self.assertEqual(code, 1, out)

    def test_made_up_folders_and_no_list_pass(self):
        real = os.path.join(self.tmp, "EA Games", "The Sims 2 Legacy")
        near = os.path.join(self.tmp, "EA Games", "The Sims 2 Legacy copy")   # (a folder whose name only starts the same)
        os.makedirs(real)
        os.makedirs(near)
        self.assertEqual(self.run_group(f"        os.listdir({near!r})", real)[0], 0)
        self.assertEqual(self.run_group(f"        os.listdir({real!r})", "")[0], 0)   # (run by hand: nothing watched)

    def test_groups_are_dealt_from_the_last_builds_times(self):
        took = {"test_a": 1.0, "test_slow": 2.0}
        g = build_portable.deal_tests(["test_a", "test_b", "test_slow"], took, {"test_slow": 300.0, "test_page": 40.0})
        self.assertEqual([x[0] for x in g[:4]], [f"test_page.PageTests.test_part_{k}" for k in (1, 2, 3, 4)])
        self.assertEqual(sorted(sum(g, [])), sorted(["test_a", "test_b", "test_slow"] + [x[0] for x in g[:4]]))
        self.assertEqual(g[4], ["test_slow"], "measured as the slowest, it starts an empty group on its own")
        self.assertEqual(len(g), 8)
        path = os.path.join(self.tmp, "times.json")
        self.assertEqual(build_portable.last_times(path), {})
        with open(path, "w", encoding="utf-8") as f:
            f.write('{"test_a": 3.5, "bad": "x", "neg": -1}')
        self.assertEqual(build_portable.last_times(path), {"test_a": 3.5})

    def test_the_build_names_this_pcs_folders(self):
        import discovery
        import stability
        import tempfile
        with unittest.mock.patch.object(discovery, "quick_scan", lambda: ["C:\\Docs\\EA Games\\The Sims 2"]), \
                unittest.mock.patch.object(discovery, "game_installs", lambda: ["C:\\Games\\The Sims 2"]), \
                unittest.mock.patch.object(tempfile, "gettempdir", lambda: self.tmp):
            self.assertEqual(build_portable.real_game_folders(), ["C:\\Docs\\EA Games\\The Sims 2", "C:\\Games\\The Sims 2"])
            dumps = os.path.join(self.tmp, *stability.DUMP_FOLDER)   # (the game's crash dumps, once it has some)
            os.makedirs(dumps)
            self.assertEqual(build_portable.real_game_folders()[-1], dumps)


if __name__ == "__main__":
    unittest.main()
