"""Audit M8: the release tool's zip check (the rest talks to GitHub, so it's checked by hand at each release)."""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import zipfile

from helpers import TempCase, remove_repo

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
            for n in ("Sims 2 Tracker.exe", "Read me.txt", "Licence.txt", "runtime/python.exe", "runtime/pythonw.exe", *extra):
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
        once = release.take_ready(self.PARKED.replace("Everything waiting here went out in 7.84 to 7.94 (15 Dec 2026).\n", ""), "7.95", "16 Dec 2026")[1]
        self.assertIn("Everything waiting here went out in 7.95 (16 Dec 2026).", once)   # (1043: it said "7.95 to 7.95")
        self.assertIn("went out in 7.95 to 7.96 (x).", release.take_ready(once, "7.96", "x")[1])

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
        """(8.32) --bump adds the new version's lines to page/whats_new.js, which the page fetches when it's opened."""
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

    def test_only_a_release_at_fault_is_taken_back(self):
        """(plan 306) Any failure of the after-check took the release back, a lost connection or a busy PC included."""
        import contextlib
        from unittest import mock
        import release_check as rc

        def outcome(*tries):
            calls, left = [], list(tries)

            def check(tag, *a, **k):
                got = left.pop(0) if len(left) > 1 else left[0]
                if got:
                    raise got
            out = io.StringIO()
            with mock.patch.object(rc, "check", check), contextlib.redirect_stdout(out), \
                    mock.patch.object(release, "run", lambda *c, **k: calls.append(c) or mock.Mock(returncode=0, stderr="")):
                try:
                    release.after_check("v8.51")
                    said = ""
                except SystemExit as e:
                    said = str(e)
            return any("--draft=true" in c for c in calls), said
        offline = SystemExit("gh api failed: error connecting to api.github.com")
        self.assertEqual(outcome(offline, None), (False, ""), "right the second time")
        back, said = outcome(offline)
        self.assertFalse(back)
        self.assertIn("wasn't taken back", said)
        self.assertFalse(outcome(OSError("timed out"))[0])
        self.assertFalse(outcome(rc.DidntStart("Gave up waiting for the tracker to answer."), offline)[0])
        self.assertTrue(outcome(rc.DidntStart("Gave up waiting for the tracker to answer."))[0], "it never started")
        back, said = outcome(rc.AtFault("The copy answered as 8.50, not 8.51."))
        self.assertTrue(back)
        self.assertIn("not 8.51", said)

    def test_a_trial_version_goes_to_everyone_only_when_told(self):
        """(item 56) released as a pre-release; --everyone makes it GitHub's latest, and nothing else does."""
        from unittest import mock
        import release_check as rc
        with open(release.__file__, encoding="utf-8") as f:
            self.assertIn('"draft=false", "-F", "prerelease=true"', f.read())
        for state, changed in (({"isDraft": False, "isPrerelease": True}, True), ({"isDraft": False, "isPrerelease": False}, False), ({"isDraft": True, "isPrerelease": True}, False)):
            calls = []
            with mock.patch.object(release, "run", lambda *c, **k: calls.append(c) or mock.Mock(stdout=json.dumps(state))):
                if changed:
                    release.everyone("v8.51")
                else:
                    self.assertRaises(SystemExit, release.everyone, "v8.51")
            self.assertEqual(("gh", "release", "edit", "v8.51", "--prerelease=false", "--latest") in calls, changed)
        self.assertRaises(SystemExit, release.everyone, "")
        zips = [{"name": "Sims.2.Tracker.zip", "digest": "sha256:ab"}]
        rels = [{"tag_name": "v8.52", "prerelease": True, "assets": zips}, {"tag_name": "v8.51", "prerelease": True, "assets": zips},
                {"tag_name": "models-1", "prerelease": True, "assets": zips}, {"tag_name": "v8.50", "assets": zips}]
        with mock.patch.object(rc, "_gh", lambda *a: json.dumps(rels)):
            self.assertEqual([r["tag"] for r in rc.releases()], ["v8.50"])
            self.assertEqual(rc.previous_of("v8.52", rc.releases("v8.52")), "v8.50", "updated from what players have")
        many = [{"tag_name": f"v8.{200 - k}", "prerelease": True, "assets": zips} for k in range(120)] + rels[-1:]   # (30 trials hid 8.52 from the check of 8.82)

        def gh(*a):
            page = int(re.search(r"&page=(\d+)", a[1]).group(1))
            return json.dumps(many[(page - 1) * 100:page * 100])
        with mock.patch.object(rc, "_gh", gh):
            self.assertEqual(rc.previous_of("v8.200", rc.releases("v8.200")), "v8.50")
            many.pop()
            with self.assertRaises(SystemExit) as said:
                rc.check("v8.200")
            self.assertIn("couldn't be tried", str(said.exception))

    def test_what_the_after_check_blames(self):
        """(plan 306) The updater's own words, and a copy that stops: the new one's fault or not."""
        from unittest import mock
        import release_check as rc
        old = os.path.join(self.tmp, "old")
        os.makedirs(os.path.join(old, "app", "tools"))
        for said, wrong in (("Couldn't reach GitHub to check for updates. Are you online?", False),
                            ("Couldn't install the update: Windows wouldn't let the tracker write or replace its files, so nothing was changed.", False),
                            ("8.50's updater didn't offer v8.51 as an update.", True),
                            ("This update isn't signed by the tracker's maker, so it wasn't installed.", True)):
            out = json.dumps({"ok": False, "message": said})
            with mock.patch.object(rc.subprocess, "run", lambda *a, **k: mock.Mock(stdout=out, returncode=0)), self.assertRaises(SystemExit) as got:
                rc.update_with_old(old, self.tmp, "v8.51", "v8.50")
            self.assertEqual(isinstance(got.exception, rc.AtFault), wrong, said)
        proc = mock.Mock(returncode=1, poll=lambda: 1)
        for want, kind in ((None, False), ("8.51", True)):
            with mock.patch.object(rc.subprocess, "Popen", lambda *a, **k: proc), mock.patch.object(rc, "_get", mock.Mock(side_effect=OSError)), \
                    self.assertRaises(SystemExit) as got:
                rc.run_copy(old, self.tmp, 8853, want=want)
            self.assertEqual(isinstance(got.exception, rc.DidntStart), kind)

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
        here = os.path.join(self.tmp, "group")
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

    def test_nothing_can_change_a_real_game_folder(self):
        """(audit item 1117) Refused before it happens, whichever way and whichever thread, also for a test that reads the
        real game on purpose and also when the code carries on past the error; the group fails and says what it was."""
        real = os.path.join(self.tmp, "Steam", "The Sims 2 Legacy Collection")
        pkg = os.path.join(real, "TSData", "Objects07.package")
        os.makedirs(os.path.dirname(pkg))
        with open(pkg, "wb") as f:
            f.write(b"DBPF")
        shown = lambda: sorted((d, sorted(n), sorted(f), [os.stat(os.path.join(d, x)).st_mtime_ns for x in f]) for d, n, f in os.walk(real))  # noqa: E731
        before = shown()
        body = f"""        import shutil, sqlite3, subprocess, sys, threading
        sys.path.insert(0, {build_portable.ROOT!r})
        import hoodversions
        os.startfile = lambda p: sys.audit("os.startfile", p, None)   # (a stand-in that opens nothing, even with a broken guard)
        real, pkg, out = {real!r}, {pkg!r}, {os.path.join(self.tmp, 'out')!r}
        new = os.path.join(real, "new")
        ways = [lambda: open(pkg, "wb"), lambda: open(pkg.upper(), "r+b"), lambda: open("\\\\\\\\?\\\\" + new, "x"), lambda: os.replace(pkg, out),
                lambda: os.rename(pkg, pkg + ".old"), lambda: os.replace(__file__, pkg), lambda: shutil.copy2(__file__, pkg),
                lambda: shutil.copyfile(__file__, new), lambda: os.remove(pkg), lambda: shutil.rmtree(real), lambda: os.mkdir(new),
                lambda: os.rmdir(real), lambda: os.chmod(pkg, 0o444), lambda: os.utime(pkg), lambda: os.truncate(pkg, 0),
                lambda: os.link(pkg, out), lambda: sqlite3.connect(new + ".db"), lambda: hoodversions.recycle(real, warn=False),
                lambda: subprocess.run([pkg]), lambda: subprocess.run(["cmd", "/c", "echo", pkg]), lambda: os.startfile(pkg),
                lambda: os.startfile("steam://rungameid/0")]
        for k, way in enumerate(ways):
            with self.assertRaises(PermissionError, msg=k):
                way()
        os.makedirs(real, exist_ok=True)   # (there already: nothing would change)
        def left_over():
            try:
                os.replace(pkg, out)
            except OSError:
                pass
        t = threading.Thread(target=left_over, name="left-over")
        t.start()
        t.join()
        print("tried", len(ways) + 1)
    REAL_GAME = "on purpose"
"""
        code, out = self.run_group(body, real)
        self.assertEqual(shown(), before, "the made-up real game is as it was")
        self.assertIn("\nOK", out, out)
        self.assertEqual(code, 1, out)
        kept = [ln for ln in out.splitlines() if ln.startswith("Tried to change the PC's real game, refused: ")]
        self.assertEqual(len(kept), 2 * int(re.search(r"tried (\d+)", out).group(1)), out)   # (as it happens, and again at the end)
        self.assertIn(f"os.rename {pkg} (thread left-over)", out)
        near = real + " copy"   # (a folder whose name only starts the same)
        os.makedirs(near)
        code, out = self.run_group(f"        open({os.path.join(near, 'a')!r}, 'w').close()", real)
        self.assertEqual(code, 0, out)

    def test_every_test_file_has_the_guard(self):
        """helpers switches it on, so a test file run by hand has it too, not only one in a build."""
        here = os.path.dirname(os.path.abspath(__file__))
        for n in sorted(os.listdir(here)):
            if n.startswith("test_") and n.endswith(".py"):
                with open(os.path.join(here, n), encoding="utf-8") as f:
                    self.assertRegex(f.read(), r"(?m)^(import|from) helpers\b", n)
        import realgame
        self.assertTrue(realgame._on[0])
        named = realgame.folder_keys(os.environ.get("S2T_REAL_FOLDERS", "").split(os.pathsep))   # (a build's; by hand it looks them up itself)
        self.assertEqual(set(named) - set(realgame._folders), set())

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
        import realgame
        import stability
        with unittest.mock.patch.object(discovery, "quick_scan", lambda: ["C:\\Docs\\EA Games\\The Sims 2"]), \
                unittest.mock.patch.object(discovery, "game_installs", lambda: ["C:\\Games\\The Sims 2"]), \
                unittest.mock.patch.object(tempfile, "gettempdir", lambda: self.tmp):
            self.assertEqual(realgame.real_game_folders(), ["C:\\Docs\\EA Games\\The Sims 2", "C:\\Games\\The Sims 2"])
            dumps = os.path.join(self.tmp, *stability.DUMP_FOLDER)   # (the game's crash dumps, once it has some)
            os.makedirs(dumps)
            self.assertEqual(realgame.real_game_folders()[-1], dumps)


class BuildGuards(TempCase):
    """Audit of 8.47, items 54, 55, 58 and 61."""
    def test_skipped_tests_are_counted_with_why(self):
        with open(os.path.join(self.tmp, "test_made_up.py"), "w", encoding="utf-8") as f:
            f.write("import unittest\n@unittest.skip('no  such\\nthing')\nclass A(unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): pass\n")
        r = subprocess.run([sys.executable, "-B", os.path.join(os.path.dirname(build_portable.__file__), "testgroup.py"), "60",
                            os.path.join(self.tmp, "t.json"), "test_made_up"], cwd=self.tmp, capture_output=True, text=True, timeout=60)
        self.assertIn("Skipped 2: no such thing", r.stdout)
        self.assertFalse(build_portable.skip_allowed("Microsoft Edge isn't installed"))
        self.assertTrue(build_portable.skip_allowed("set S2T_SIMS2PACK_SAMPLES to a folder of real packs"))

    def test_the_download_and_the_updater_name_the_same_python(self):
        import updater
        self.assertEqual(build_portable.PYTHON, updater.NEW_PYTHON)

    def test_a_push_to_main_needs_a_build_of_that_commit(self):
        def writable():   # (Git keeps its files read-only, which stops a folder being deleted)
            for d, _, files in os.walk(self.tmp):
                for n in files:
                    os.chmod(os.path.join(d, n), 0o600)
        self.addCleanup(writable)
        repo, far = os.path.join(self.tmp, "repo"), os.path.join(self.tmp, "far.git")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "S2T_PUSH_ANYWAY"}

        def git(*a, **more):
            return subprocess.run(["git", "-C", repo, "-c", "user.name=T", "-c", "user.email=t@example.invalid", *a],
                                  capture_output=True, text=True, env={**env, **more}, timeout=60)
        subprocess.run(["git", "init", "-q", "--bare", far], check=True, env=env)
        subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True, env=env)
        shutil.copytree(os.path.join(os.path.dirname(build_portable.__file__), "hooks"), os.path.join(repo, "tools", "hooks"))
        with open(os.path.join(repo, ".gitignore"), "w") as f:
            f.write("dist/\n")
        git("config", "core.hooksPath", "tools/hooks")
        git("add", ".")
        git("commit", "-q", "-m", "one")
        r = git("push", far, "main")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("the full build hasn't passed", r.stderr)
        self.assertEqual(git("push", far, "main:other").returncode, 0)   # another branch is free to go
        with unittest.mock.patch.object(build_portable, "ROOT", repo):
            self.assertIsNone(build_portable.tree_built(skip=True))
            self.assertTrue(build_portable.tree_built())
        self.assertEqual(git("push", far, "main").returncode, 0)
        git("commit", "-q", "--allow-empty", "-m", "same files")
        self.assertEqual(git("push", far, "main").returncode, 0)
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("x")
        with unittest.mock.patch.object(build_portable, "ROOT", repo):
            self.assertIsNone(build_portable.tree_built())   # something uncommitted
        git("add", ".")
        git("commit", "-q", "-m", "two")
        self.assertNotEqual(git("push", far, "main").returncode, 0)
        self.assertEqual(git("push", far, "main", S2T_PUSH_ANYWAY="1").returncode, 0)

        # (317) only .md files since the build that passed: their two test files are run instead
        def commit(name, text):
            os.makedirs(os.path.dirname(os.path.join(repo, name)), exist_ok=True)
            with open(os.path.join(repo, name), "w") as f:
                f.write(text)
            git("add", ".")
            git("commit", "-q", "-m", name)
        for n in ("test_docs", "test_words"):
            commit(f"tests/{n}.py", "import unittest, os\nclass T(unittest.TestCase):\n    def test_it(self):\n"
                                    "        self.assertNotIn('bad', open(os.path.join('..', 'notes.md')).read())\n")
        commit("notes.md", "one")
        with unittest.mock.patch.object(build_portable, "ROOT", repo):
            self.assertTrue(build_portable.tree_built())
        commit("notes.md", "two")
        r = git("push", far, "main")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("only their tests are run", r.stderr)
        commit("notes.md", "bad")
        self.assertNotEqual(git("push", far, "main").returncode, 0, "their tests fail")
        commit("notes.md", "good again")
        with open(os.path.join(repo, "notes.md"), "w") as f:
            f.write("not committed")
        self.assertNotEqual(git("push", far, "main").returncode, 0, "what's tested isn't what's pushed")
        git("checkout", "-q", "notes.md")
        commit("code.py", "x = 1")
        self.assertNotEqual(git("push", far, "main").returncode, 0, "code needs the full build")

    def test_a_build_that_skipped_tests_isnt_noted_as_passed(self):
        """(318) An area skipped for a missing tool leaves the app for trying, but no push or release can follow."""
        repo = tempfile.mkdtemp()
        self.addCleanup(remove_repo, repo)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        for a in (["init", "-q"], ["-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "one"]):
            subprocess.run(["git", "-C", repo, *a], check=True, env=env)
        noted = os.path.join(repo, "dist", "last-good.json")
        with unittest.mock.patch.object(build_portable, "ROOT", repo), unittest.mock.patch.dict(build_portable.SKIPPED, {"lupa isn't installed": 9}, clear=True):
            self.assertEqual(build_portable.skipped_wrongly(), ["9 - lupa isn't installed"])
            self.assertIsNone(build_portable.tree_built())
            self.assertFalse(os.path.exists(noted))
            build_portable.SKIPPED.clear()
            build_portable.SKIPPED[build_portable.SKIPS_ALLOWED[0] + " to a folder"] = 2   # (tried by hand)
            self.assertTrue(build_portable.tree_built())
            self.assertTrue(os.path.exists(noted))
            build_portable.use_hooks()   # (317) every build switches the block on in its clone
        self.assertEqual(subprocess.run(["git", "-C", repo, "config", "--local", "core.hooksPath"], capture_output=True, text=True).stdout.strip(), "tools/hooks")

    def test_the_built_copy_is_started_before_anything_is_published(self):
        with open(release.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertLess(src.index("release_check.check_built(ZIP, ver)"), src.index('run("git", "push", "-q", "origin", "main")'))


if __name__ == "__main__":
    unittest.main()
