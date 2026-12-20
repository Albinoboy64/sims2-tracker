"""v6.28: safe writes, clearing up after a crash, picking a free port, one decompressor, and reading
a real character file (all in temporary folders)."""
import json
import os
import socket
import struct
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from helpers import TempCase, package, qfs_literal

import dbpf
import face3d
import health
import safefile
import server
import sims2data


class SafeWriteTests(TempCase):
    def test_writes_and_leaves_no_temp_file(self):
        path = os.path.join(self.data, "x.json")
        safefile.write_json(path, {"a": 1}, indent=1)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"a": 1})
        self.assertEqual([n for n in os.listdir(self.data) if n.endswith(safefile.TEMP)], [])

    def test_two_writers_at_once_dont_spoil_each_other(self):
        """Audit SV13: every writer to one file used the same temporary name."""
        p = os.path.join(self.tmp, "same.json")
        errors = []

        def go(n):
            try:
                for i in range(20):
                    safefile.write_json(p, {"n": n, "i": i})
            except OSError as e:   # Windows can refuse a replace while another is mid-way: never a torn file
                errors.append(e)
        ts = [threading.Thread(target=go, args=(n,)) for n in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        with open(p, encoding="utf-8") as f:
            self.assertEqual(set(json.load(f)), {"n", "i"})
        self.assertEqual([n for n in os.listdir(self.tmp) if n.endswith(safefile.TEMP)], [], "no temp files left")

    def test_a_file_open_for_a_moment_elsewhere_is_still_replaced(self):
        """Audit 20 Dec: Windows refuses to replace a file another thread has open (Studio tidying its pictures reads
        every list; a virus scanner), and the save failed with "access is denied". Now it's tried again for a moment."""
        p = os.path.join(self.tmp, "held.json")
        safefile.write_json(p, {"old": 1})
        held = open(p, "rb")
        threading.Timer(0.3, held.close).start()
        safefile.write_json(p, {"new": 1})
        with open(p, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"new": 1})
        self.assertEqual([n for n in os.listdir(self.tmp) if n.endswith(safefile.TEMP)], [], "no temp files left")

    def test_a_failed_write_keeps_the_old_file(self):
        path = os.path.join(self.data, "x.json")
        safefile.write_json(path, {"old": True})
        with self.assertRaises(TypeError):
            safefile.write_json(path, {"bad": object()})
        with open(path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"old": True})
        self.assertFalse(os.path.exists(path + safefile.TEMP))


class HealthCacheTests(TempCase):
    def test_the_original_neighbourhoods_follow_the_list_of_games(self):
        """Audit GH3: the game's original neighbourhoods were looked up once per run, so a game found or removed
        since kept its old answer; and a game folder change didn't clear the comparison cache."""
        seen = []
        real_roots, real_find = health._install_roots, health._find_templates
        health._install_roots = lambda: list(roots)
        health._find_templates = lambda r: seen.append(tuple(roots)) or {}
        roots = ["A"]
        try:
            health._templates.clear()
            health._template_index()
            health._template_index()
            roots = ["A", "B"]
            health._template_index()
            self.assertEqual(seen, [("A",), ("A", "B")])
            health._baseline_cache["x"] = {}
            server.forget_game_caches()
            self.assertEqual((health._templates, health._baseline_cache), ({}, {}))
        finally:
            health._install_roots, health._find_templates = real_roots, real_find
            health._templates.clear()


class LeftoverTests(TempCase):
    def touch(self, *parts):
        path = os.path.join(*parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write("x")
        return path

    def test_crash_leftovers_go_and_real_files_stay(self):
        app = os.path.join(self.tmp, "app")
        left = [self.touch(self.data, "parts_index.json" + safefile.TEMP),
                self.touch(self.data, "backups", "tracker-2026-01-02.db" + safefile.TEMP),
                self.touch(app, "careers.json" + safefile.TEMP),
                self.touch(self.data, "Neighborhood Versions", "abc123", "N001" + safefile.TEMP, "N001_Neighborhood.package")]
        keep = [self.touch(self.data, "face3d_index.json"), self.touch(self.data, "backups", "tracker-2026-01-03.db"),
                self.touch(app, "careers.json"),
                self.touch(self.data, "Neighborhood Versions", "ghi789", "N001", "N001_Neighborhood.package"),
                self.touch(self.data, "Neighborhood Versions", "_in-progress.json")]
        gone = safefile.tidy_leftovers(self.data, app)
        self.assertEqual(len(gone), 4)
        for p in left:
            self.assertFalse(os.path.exists(p), p)
        for p in keep:
            self.assertTrue(os.path.exists(p), p)
        self.assertFalse(os.path.exists(os.path.join(self.data, "Neighborhood Versions", "abc123")), "an emptied version folder goes too")

    def test_nothing_to_do(self):
        self.assertEqual(safefile.tidy_leftovers(os.path.join(self.tmp, "none"), os.path.join(self.tmp, "none2")), [])


def _free_ports(n):
    """A run of n free ports in a row on this PC."""
    for _ in range(50):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        base = s.getsockname()[1]
        s.close()
        if base + n >= 65535:
            continue
        ok = True
        for p in range(base, base + n):
            t = socket.socket()
            try:
                t.bind(("127.0.0.1", p))
            except OSError:
                ok = False
            finally:
                t.close()
        if ok:
            return base
    raise unittest.SkipTest("no run of free ports")


def _answering(port, body):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class PortTests(unittest.TestCase):
    def test_another_program_on_the_port_means_the_next_one(self):
        # The tests run in several processes at once, so another test's server can take the next port between
        # finding it free and the tracker claiming it: then try again with other ports.
        for _ in range(5):
            base = _free_ports(2)
            other = _answering(base, b"<html>some other program</html>")
            try:
                srv, url = server.claim_port(first=base, tries=2)
                if srv is None:
                    continue
                self.assertEqual(url, f"http://127.0.0.1:{base + 1}/")
                srv.server_close()
                return
            finally:
                other.shutdown()
                other.server_close()
        self.fail("the next port was never claimed")

    def test_the_tracker_already_running_is_opened(self):
        base = _free_ports(2)
        other = _answering(base, json.dumps({"app": "sims2-tracker", "version": "6.0"}).encode())
        try:
            self.assertEqual(server.claim_port(first=base, tries=2), (None, f"http://127.0.0.1:{base}/"))
        finally:
            other.shutdown()
            other.server_close()

    def test_another_copy_of_the_tracker_is_passed_over(self):
        """6.89: a test copy of the tracker (another data folder) on the port is just another program, so the
        owner's tracker never opens it by mistake; its own copy (same home) is opened; and a tracker from before
        6.89 (no home in its ping) still counts as its own."""
        mine, theirs = server.home_id(r"C:\Owner\Sims 2 Tracker\data"), server.home_id(r"C:\Temp\scratch\data")
        for _ in range(5):
            base = _free_ports(2)
            other = _answering(base, json.dumps({"app": "sims2-tracker", "version": "6.89", "home": theirs}).encode())
            try:
                srv, url = server.claim_port(first=base, tries=2, home=mine)
                if srv is None:
                    continue
                self.assertEqual(url, f"http://127.0.0.1:{base + 1}/")
                srv.server_close()
                break
            finally:
                other.shutdown()
                other.server_close()
        else:
            self.fail("the next port was never claimed")
        for body, opened in (({"home": mine}, True), ({}, True)):
            base = _free_ports(2)
            other = _answering(base, json.dumps({"app": "sims2-tracker", "version": "6.89", **body}).encode())
            try:
                self.assertEqual(server.claim_port(first=base, tries=1, home=mine)[1] == f"http://127.0.0.1:{base}/", opened)
            finally:
                other.shutdown()
                other.server_close()

    def test_another_copy_on_the_port_asked_for_isnt_a_failed_update(self):
        """Audit Part 9: main exited with 1 there, which the launcher took as "the new version didn't start" and
        rolled back a good update; now it's PORT_BUSY_EXIT, so the launcher tries again or another port."""
        import sys
        real = server.claim_port, server.setup_logging, sys.argv
        kept = {k: getattr(server, k) for k in ("HOME", "LAUNCHER", "STUDIO") if hasattr(server, k)}
        self.addCleanup(lambda: [setattr(server, k, v) for k, v in kept.items()])
        try:   # it stops before making anything in the data folder
            server.claim_port = lambda port=None, **k: (None, None)
            server.setup_logging = lambda d: None
            sys.argv = ["server.py", "--port", "8831", "--data", os.path.join(os.sep, "s2t-never-made"), "--no-browser"]
            self.assertEqual(server.main(), server.PORT_BUSY_EXIT)
        finally:
            server.claim_port, server.setup_logging, sys.argv = real

    def test_a_port_asked_for_held_by_another_copy_is_refused(self):
        base = _free_ports(1)
        other = _answering(base, json.dumps({"app": "sims2-tracker", "home": server.home_id(r"C:\Temp\x")}).encode())
        try:
            self.assertEqual(server.claim_port(base, home=server.home_id(r"C:\Owner\data")), (None, None))
        finally:
            other.shutdown()
            other.server_close()

    def test_test_copies_keep_off_the_owners_ports(self):
        """The launcher picks the owner's port from 8722 up: scratch trackers (Claude's test copies) refuse all of
        8722-8799 (was only 8722/8723), and the launcher's range in build_portable still starts at 8722."""
        import importlib.util
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        spec = importlib.util.spec_from_file_location("scratch_server_for_test", os.path.join(root, "tools", "scratch_server.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual([p for p in (8721, 8722, 8723, 8724, 8799, 8800, 8801, 8811) if mod.port_ok(p)], [8721, 8800, 8801, 8811])
        with open(os.path.join(root, "tools", "build_portable.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("int first = 8722, n;", src)
        self.assertIn("p < first + 78", src)   # 8722..8799: the range scratch trackers keep off

    def test_the_starting_page_moves_on_without_asking_the_tracker(self):
        """6.90: Edge 158 won't let the "Starting..." page (a file on disk) read the tracker's /api/ping answer
        (Cross-Origin-Resource-Policy), so the window waited for ever. The launcher now writes "ready" into
        starting-port.js once its tracker answers, and the page goes on when it sees it. Checked by hand in Edge 158:
        without "ready" the page stays put, with it the tracker page opens."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "tools", "build_portable.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("if (window.TRACKER_READY) { location.replace(url); return; }", src)
        self.assertIn('"window.TRACKER_PORT=" + port + ";window.TRACKER_READY=1;"', src)
        start = src.index('string problem = Start(py, server, ref port, data, out srv, out token, true);')
        self.assertLess(src.index("MarkReady(data, port);", start), src.index("finally { if (mine) one.ReleaseMutex(); }", start))
        self.assertIn("if (shown) MarkReady(data, port);", src)   # a second launcher's window, while the first starts it

    def test_the_launcher_logs_what_went_wrong(self):
        """Audit S8: the launcher swallowed every error, so a "won't open" left nothing to go on. Rollback and
        recovery now log each step to data\\launcher.log (kept small), and the starting page no longer guesses
        port 8722, which could be another copy's tracker."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "tools", "build_portable.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn('Path.Combine(Root, "data", "launcher.log")', src)
        self.assertIn("fi.Length > (256 << 10)", src)
        for name in ("static void RecoverApp()", "static bool RollBack(", "static void Fail(", "static void Quit("):
            body = src[src.index(name):]
            body = body[:body.index("\n    }\n")]
            self.assertIn("Log(", body, name)
            self.assertNotIn("catch { }", body, name)
        self.assertNotIn("|| 8722", src)
        self.assertIn("if (!window.TRACKER_PORT) { wait(); return; }", src)

    def test_the_starting_page_never_reads_half_a_file_and_a_crash_is_told(self):
        """Audit LN3: starting-port.js was rewritten in place while the page re-reads it. LN6: if the tracker
        stopped by itself while its window was open, the launcher left without a word."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "tools", "build_portable.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn('File.WriteAllText(Path.Combine(data, "starting-port.js")', src)
        self.assertEqual(src.count('WriteWhole(Path.Combine(data, "starting-port.js")'), 2)
        self.assertIn("File.Replace(tmp, path, null);", src)
        self.assertIn('Fail("The tracker stopped unexpectedly (exit code "', src)
        self.assertIn("if (code != 0)", src)

    def test_the_build_ships_every_module_the_server_imports(self):
        """Audit S8: a module the tracker imports but the build leaves out only shows up once it's installed."""
        import ast
        import importlib.util
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        spec = importlib.util.spec_from_file_location("bp_for_test", os.path.join(root, "tools", "build_portable.py"))
        bp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bp)
        shipped = {f[:-3].replace("/", ".").replace(".__init__", "") for f in bp.APP_FILES if f.endswith(".py")}
        own = {f[:-3] for f in os.listdir(root) if f.endswith(".py")}

        def path_of(mod):
            parts = mod.split(".")
            p = os.path.join(root, *parts)
            return os.path.join(p, "__init__.py") if os.path.isdir(p) else p + ".py"
        todo, seen = ["server"], set()
        while todo:
            mod = todo.pop()
            if mod in seen:
                continue
            seen.add(mod)
            with open(path_of(mod), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    base = node.module or ""
                    if node.level:   # "from . import x" inside ts2gen
                        base = "ts2gen" + ("." + base if base else "")
                    found = [base] + [base + "." + a.name for a in node.names]
                else:
                    continue
                for n in found:
                    if n.split(".")[0] == "ts2gen":
                        if os.path.exists(path_of(n)):
                            todo.append(n)
                    elif n.split(".")[0] in own:
                        todo.append(n.split(".")[0])
        self.assertIn("ts2gen.lxnr", seen, "follows the 3D faces' imports")
        self.assertTrue(seen <= shipped, sorted(seen - shipped))

    def test_home_id_ignores_case_slashes_and_a_trailing_slash(self):
        self.assertEqual(server.home_id("C:\\Owner\\Sims 2 Tracker\\data\\"), server.home_id("c:/owner/sims 2 tracker/DATA"))
        self.assertNotEqual(server.home_id(r"C:\Owner\data"), server.home_id(r"C:\Owner\data2"))
        self.assertRegex(server.home_id(r"C:\x"), r"^[0-9a-f]{16}$")
        # The launcher (C#, tools/build_portable.py) works this out too: SHA-256 of the full path, lower case,
        # no trailing backslash. This value is checked against the launcher's own in the hand test.
        self.assertEqual(server.home_id(r"C:\Owner\data"),
                         __import__("hashlib").sha256(b"c:\\owner\\data").hexdigest()[:16])

    def test_a_port_asked_for_is_never_swapped(self):
        base = _free_ports(1)
        other = _answering(base, b"not the tracker")
        try:
            t = time.monotonic()
            self.assertEqual(server.claim_port(base, settle=0.6), (None, server.PORT_BUSY), "audit SV1: not \"already running\"")
            self.assertGreater(time.monotonic() - t, 0.5, "waits for a port that's still settling")
        finally:
            other.shutdown()
            other.server_close()

    def test_the_launcher_never_rolls_back_for_a_busy_port(self):
        """Audit SV1: exit code 3 means another program has the port: another port or one more try, no rollback."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "tools", "build_portable.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertEqual(server.PORT_BUSY_EXIT, 3)
        self.assertIn("srv.ExitCode == 3", src)
        start = src.index("static string Start(")
        self.assertLess(src.index("if (problem != null && busy)", start), src.index("RollBack(data)", start))


class DecompressTests(unittest.TestCase):
    def runs(self):
        """'abcd' then 300 copies of the last 4 bytes, 10 at a time (the game's overlapping-copy case)."""
        body = bytes([0xE0]) + b"abcd" + bytes([0x1C, 3]) * 300 + bytes([0xFC])
        size = 4 + 3000
        return struct.pack("<I", 9 + len(body)) + b"\x10\xfb" + size.to_bytes(3, "big") + body, (b"abcd" * 751)[:size]

    def test_whole(self):
        data, want = self.runs()
        self.assertEqual(dbpf.qfs_decompress(data), want)
        self.assertEqual(dbpf.qfs_decompress(qfs_literal(b"hello world, hello Sims")), b"hello world, hello Sims")

    def test_just_the_start(self):
        data, want = self.runs()
        part = dbpf.qfs_decompress(data, limit=10)
        self.assertGreaterEqual(len(part), 10)
        self.assertLess(len(part), len(want))
        self.assertTrue(want.startswith(part))

    def test_the_3d_faces_use_the_same_one(self):
        self.assertIs(face3d._qfs, dbpf.qfs_decompress)

    def test_not_qfs(self):
        with self.assertRaises(ValueError):
            dbpf.qfs_decompress(b"\0" * 20)


def ctss(entries):
    """A text list like a Sim's name resource: [(language, text)]."""
    d = bytearray(64) + struct.pack("<HH", 0xFFFD, len(entries))
    for lang, text in entries:
        d += bytes([lang]) + text.encode() + b"\0" + b"\0"
    return bytes(d)


class CharacterFileTests(TempCase):
    def objd(self, guid):
        d = bytearray(0x80)
        struct.pack_into("<I", d, 0x5C, guid)
        return bytes(d)

    def test_a_real_character_file(self):
        jpeg = b"\xff\xd8\xff\xe0" + b"picture" * 10
        path = package(os.path.join(self.tmp, "N001_User00001.package"), [
            (sims2data.T_OBJD, 1, 1, self.objd(0x1234ABCD), False),
            (sims2data.T_CTSS, 1, 1, ctss([(1, "Rose"), (1, ""), (1, "Greenman")]), True),   # compressed, like the game's
            (sims2data.T_IMG, 1, 0x02, b"\0" * 24 + jpeg, False),     # child portrait (with the game's header in front)
            (sims2data.T_IMG, 1, 0x200, b"\0" * 24 + jpeg, False),    # a mask, not a life stage
            (sims2data.T_IMG, 1, 0x04, b"no picture here", False)])
        guid, name, stages = sims2data._read_character(path)
        self.assertEqual((guid, name), (0x1234ABCD, ("Rose", "Greenman")))
        self.assertEqual(stages, {"Child": jpeg})

    def test_another_language_only(self):
        path = package(os.path.join(self.tmp, "N001_User00002.package"), [
            (sims2data.T_OBJD, 1, 1, self.objd(7), False),
            (sims2data.T_CTSS, 1, 1, ctss([(6, "Hana"), (6, ""), (6, "Sato")]), False)])
        self.assertEqual(sims2data._read_character(path)[:2], (7, ("Hana", "Sato")))

    def test_one_damaged_resource_doesnt_hide_the_sim(self):
        path = package(os.path.join(self.tmp, "N001_User00003.package"), [
            (sims2data.T_CTSS, 1, 1, b"\x01\x02", False),                 # far too short to read
            (sims2data.T_OBJD, 1, 1, self.objd(99), False)])
        self.assertEqual(sims2data._read_character(path)[0], 99)

    def test_not_a_package(self):
        path = os.path.join(self.tmp, "junk.package")
        with open(path, "wb") as f:
            f.write(b"junk")
        self.assertEqual(sims2data._read_character(path), (None, None, None))


class StorytellingTests(TempCase):
    def test_albums_captions_and_loose_pictures(self):
        folder = os.path.join(self.tmp, "N001", "Storytelling")
        os.makedirs(folder)
        a, b, c = "snapshot_00000001_00000002.jpg", "snapshot_00000001_00000003.jpg", "snapshot_0000000a_0000000b.jpg"
        for n in (a, "thumbnail_00000001_00000002.jpg", c):
            with open(os.path.join(folder, n), "wb") as f:
                f.write(bytes([0xFF, 0xD8, 0xFF]))
        with open(os.path.join(folder, "webentry_1.xml"), "w", encoding="utf-8") as f:
            f.write(f"""<?xml version="1.0"?><Root><Album><FamilyId>12</FamilyId><Title>Rose's album</Title>
                <LotName>12 Sim Lane</LotName>
                <Entry><Snapshot>{a}</Snapshot><Title>First day</Title><Text>at school</Text>
                       <TimeStamp>03/04/2026 10:11:12</TimeStamp><ThumbnailFilename>thumbnail_00000001_00000002.jpg</ThumbnailFilename></Entry>
                <Entry><Snapshot>{b}</Snapshot><Title>Picture that was deleted</Title></Entry>
                <Entry><Snapshot>../../outside.jpg</Snapshot></Entry></Album></Root>""")
        with open(os.path.join(folder, "webentry_2.xml"), "w") as f:
            f.write("<Root><Album>not finished")
        pics = sims2data.storytelling(os.path.join(self.tmp, "N001"))
        self.assertEqual(sorted(pics), [a, c])
        self.assertEqual((pics[a]["family"], pics[a]["album"], pics[a]["lot"], pics[a]["caption"]),
                         (12, "Rose's album", "12 Sim Lane", "First day at school"))
        self.assertTrue(pics[a]["thumb"].endswith("thumbnail_00000001_00000002.jpg"))
        self.assertEqual((pics[c]["family"], pics[c]["thumb"]), (0, None))
        self.assertGreater(pics[c]["taken"], 0)

    def test_no_storytelling_folder(self):
        self.assertEqual(sims2data.storytelling(os.path.join(self.tmp, "none")), {})


class FolderCheckTests(TempCase):
    def test_empty_and_broken_neighborhood_folders(self):
        os.makedirs(os.path.join(self.hoods_dir, "N002", "Characters"))      # an empty leftover (Strangetown's folder)
        os.makedirs(os.path.join(self.hoods_dir, "Tutorial"))                 # the game's own, always empty
        os.makedirs(os.path.join(self.hoods_dir, "N003"))
        with open(os.path.join(self.hoods_dir, "N003", "N003_Neighborhood.package"), "w") as f:
            f.write("x")                                                      # no Characters folder
        found = {f["title"]: f for f in health.check_location(self.game)}
        self.assertEqual(sorted(found), ["Empty neighbourhood folder: N002", "Missing Characters folder: N003"])
        # checked in game: removing one neighborhood's folder does not make the game set it up again
        self.assertNotIn("set up the original", found["Empty neighbourhood folder: N002"]["advice"])
        # a game neighbourhood's empty folder is worth knowing, not a problem (it doesn't count on the badge)
        self.assertEqual(found["Empty neighbourhood folder: N002"]["level"], "info")
        self.assertEqual(found["Missing Characters folder: N003"]["level"], "warn")


if __name__ == "__main__":
    unittest.main()
