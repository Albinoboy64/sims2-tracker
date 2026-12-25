"""Messages and wording the server sends (master plan, stage 5). The page's own are in page_checks_messages.js."""
import ast
import http.client
import json
import os
import re
from unittest import mock

from helpers import TempCase

import dbpf
import hoodversions
import server
import texshrink
import winwords

HERE = server.HERE


class Messages(TempCase):
    def call(self, body):
        c = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=20)
        c.request("POST", "/api/mods", json.dumps(body), {"Content-Type": "application/json"})
        r = c.getresponse()
        out = (r.status, json.loads(r.read()))
        c.close()
        return out

    def test_a_reason_written_for_players_is_kept(self):
        """120: Make smaller's plain reasons became "something unexpected went wrong"."""
        got = server.friendly(texshrink.CantShrink("a large texture's biggest size doesn't match the texture"), "make it smaller")
        self.assertEqual(got, "Couldn't make it smaller: a large texture's biggest size doesn't match the texture.")
        got = server.friendly(dbpf.Damaged("not QFS", "part"), "make it smaller")
        self.assertIn("the file is damaged", got)
        self.assertNotIn("QFS", got)

    def test_undo_stopped_by_the_game_opening_says_it_once(self):
        """123: the sentence was wrapped inside "Couldn't move a file back: Windows wouldn't allow it (...)"."""
        self.httpd = self.start_server()
        os.makedirs(os.path.join(self.game, "Downloads"), exist_ok=True)
        why = "Couldn't finish Undo: The Sims 2 was opened. 1 file had been put back. Close the game, then press Undo again to finish."
        with mock.patch.object(server, "running_game", lambda: None), \
                mock.patch.object(self.httpd.app.changes, "undo", side_effect=InterruptedError(why)):
            code, r = self.call({"instance": self.inst, "action": "undo"})
        self.assertEqual((code, r["error"], r.get("final")), (409, why, True))

    def test_windows_reasons_are_in_words(self):
        """122: Windows' own text and a file's path reached the page."""
        self.assertEqual(server.win_reason(PermissionError(13, "Permission denied", "C:\\x\\y.package")), "Windows refused access to a file")
        self.assertEqual(server.win_reason(OSError(28, "No space left on device")), "the drive is full")

    def test_studio_s_errors_go_through_one_wording(self):
        """121: about 150 of Studio's messages put a raw reason before ". Try again." by hand."""
        bad = []
        for d, _, files in os.walk(os.path.join(HERE, "studio", "web")):
            for f in files:
                if f.endswith(".js") and "vendor" not in d:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        for n, line in enumerate(fh, 1):
                            if re.search(r"Couldn't [^`:]*: \$\{[^`]*(?:e|er|err)\.message[^`]*\}\. Try again\.", line):
                                bad.append(f"{f}:{n}")
        self.assertEqual(bad, [])

    def test_the_log_is_named_in_words(self):
        """126, 412: "tracker.log" in messages, a string split over two lines too; it's named only where its folder is."""
        for f in self.sources() + ["phone.html"]:
            with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                self.assertNotRegex(re.sub(r'"\s*\n\s*f?"', "", fh.read()), r"etails are in tracker\.log", f)

    @staticmethod
    def sources():
        return [os.path.relpath(os.path.join(d, f), HERE) for top in ("", "studio", os.path.join("studio", "server_parts"))
                for d in [os.path.join(HERE, top)] for f in sorted(os.listdir(d)) if f.endswith(".py")]

    def test_a_helper_s_name_isnt_a_variable_where_its_called(self):
        """8.58: a variable called why in the same function made why(e) an error of its own. (626) Every Python file, and every
        function it has of its own or takes from another."""
        def own(fn):   # (this function's own lines, not those of one inside it)
            todo = list(ast.iter_child_nodes(fn))
            while todo:
                x = todo.pop()
                yield x
                if not isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                    todo += ast.iter_child_nodes(x)
        bad, files = [], 0
        for d, dirs, names in os.walk(HERE):
            dirs[:] = [x for x in dirs if x not in ("dist", ".git", "__pycache__")]
            for f in names:
                if not f.endswith(".py"):
                    continue
                files += 1
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                helpers = {a.asname or a.name for x in ast.walk(tree) if isinstance(x, ast.ImportFrom) for a in x.names} | {x.name for x in tree.body if isinstance(x, ast.FunctionDef)}
                for fn in ast.walk(tree):
                    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        xs = list(own(fn))
                        called = {x.func.id for x in xs if isinstance(x, ast.Call) and isinstance(x.func, ast.Name)} & helpers
                        if called:
                            made = {t.id for x in xs if isinstance(x, ast.Assign) and isinstance(x.value, ast.Lambda) for t in x.targets if isinstance(t, ast.Name)}   # (a small function of its own by that name)
                            put = {x.id for x in xs if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)} | {x.arg for x in xs if isinstance(x, ast.arg)}
                            bad += [f"{os.path.relpath(os.path.join(d, f), HERE)}: {fn.name}: {n}" for n in sorted((called & put) - made)]
        self.assertGreater(files, 100)
        self.assertEqual(bad, [])

    def test_windows_own_text_never_goes_in_a_message(self):
        """411: "{e.strerror or e}" printed Windows' sentence, or the whole error with its path. A plain {e} or str(e) does too
        when what's caught can be Windows' or Python's own."""
        own = {"OSError", "PermissionError", "FileNotFoundError", "KeyError", "UnicodeDecodeError", "UnicodeError", "zipfile.BadZipFile", "struct.error"}

        def raw(node, name):
            """str(e), "%s" % e or {e}, in a message (not a log line)."""
            for x in ast.iter_child_nodes(node):
                if isinstance(x, ast.Call) and ast.unparse(x.func).startswith(("log.", "logging.", "log_once", "print")):
                    continue
                if isinstance(x, ast.FormattedValue) and isinstance(x.value, ast.Name) and x.value.id == name \
                        or isinstance(x, ast.Call) and ast.unparse(x) == f"str({name})":
                    yield x.lineno
                yield from raw(x, name)
        found = []
        for f in ("server.py", *(x for x in self.sources() if x.startswith("studio"))):
            with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for h in ast.walk(tree):
                if isinstance(h, ast.ExceptHandler) and h.name and h.type is not None:
                    kinds = {ast.unparse(t) for t in (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type])}
                    if kinds & own:
                        found += [f"{f}:{n} {sorted(kinds & own)}" for b in h.body for n in raw(ast.Module([b], []), h.name)]
        self.assertEqual(found, [])
        bad = []
        for f in self.sources():
            with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                bad += [f"{f}:{n}" for n, line in enumerate(fh, 1) if re.search(r"strerror\b.{0,12} or \(?(?:e|ex|raw_rec)\b|didn't answer \(\{e", line)]
        self.assertEqual(bad, [])
        self.assertEqual(winwords.why(OSError(22, "Invalid argument", "C:\\Users\\me\\x.package")), "Windows couldn't do it")
        self.assertEqual(winwords.why(PermissionError(13, "Permission denied", "C:\\x")), "Windows refused access to a file")
        long = OSError(2, "No such file or directory", "C:\\" + "a" * 300)   # (623)
        with mock.patch.object(winwords, "_long_paths_on", lambda: False):   # (712: only where the length is what stopped it)
            deep = OSError(2, "No such file or directory", os.path.join(self.game, "a" * 250))
            self.assertEqual([winwords.why(deep), winwords.why(long)], ["the file's path is too long for Windows", "the file's path is too long for Windows"])
            self.assertEqual(winwords.why(OSError(2, "No such file or directory", os.path.join(self.game, "gone", "a" * 250))), "a file it needed has gone")
        with mock.patch.object(winwords, "_long_paths_on", lambda: True):
            self.assertEqual(winwords.why(deep), "a file it needed has gone")
        kept = os.path.join(self.game, "read only.txt")
        with open(kept, "w") as f:
            f.write("x")
        os.chmod(kept, 0o444)
        with self.assertLogs("tracker", "WARNING") as said:
            try:
                open(kept, "w")
            except OSError as e:
                self.assertEqual(winwords.why(e), "a file is read-only")
        self.assertIn("read only.txt", said.output[0])   # (622)
        busy = PermissionError(13, "Sharing violation", kept, 32)   # (712: open in another program, whatever else it is)
        self.assertNotEqual(winwords.why(busy), "a file is read-only")
        os.chmod(kept, 0o666)
        self.assertEqual(winwords.why(ValueError("it has no walls.")), "it has no walls")
        self.assertEqual(winwords.why(KeyError("0x1c")), "the file is damaged")

    def test_the_phone_writes_a_loss_as_the_pc_does(self):
        """413: §-509."""
        with open(os.path.join(HERE, "phone.html"), encoding="utf-8") as f:
            self.assertIn('(Number(n) < 0 ? "−" : "") + "§" + Math.abs(', f.read())

    def test_phone_page_keeps_a_day_s_capital(self):
        """126: "Last save tuesday 22 december"."""
        with open(os.path.join(HERE, "phone.html"), encoding="utf-8") as f:
            self.assertNotRegex(f.read(), r"dayName\([^)]*\)\.toLowerCase")

    def test_deleting_a_version_names_backups_only_if_it_had_any(self):
        """246."""
        for had, room in ((False, 1 << 40), (True, 1 << 40), (True, 0)):
            with self.subTest(had=had, room=room):
                vm = mock.Mock()
                vm.store.version.return_value = {"state": "stored", "name": "Old"}
                vm.data_dir = self.root if hasattr(self, "root") else self.game
                folder = os.path.join(vm.data_dir, "bk")
                if had:
                    os.makedirs(folder, exist_ok=True)
                cls = next(c for c in vars(hoodversions).values() if isinstance(c, type) and hasattr(c, "backup_stored"))
                vm.shelf.return_value = os.path.join(vm.data_dir, "shelf")
                with mock.patch.object(hoodversions, "recycle"), mock.patch.object(hoodversions, "bin_room", lambda p: room - 1), mock.patch.object(hoodversions.savebackup, "folder_for", return_value=folder):
                    msg = cls.delete(vm, "1")
                both = "“Old”" + " and its backups" * had
                self.assertEqual(msg, f"Moved {both} to the Recycle Bin." if room else f"Deleted {both} for good.", "(920) as Windows does where the Bin can't take it")
