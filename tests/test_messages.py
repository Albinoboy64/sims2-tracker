"""Messages and wording the server sends (master plan, stage 5). The page's own are in page_checks_messages.js."""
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
        """126: "tracker.log" in messages; it's named only where its folder is."""
        with open(os.path.join(HERE, "server.py"), encoding="utf-8") as f:
            self.assertNotRegex(f.read(), r'etails are in tracker\.log')

    def test_phone_page_keeps_a_day_s_capital(self):
        """126: "Last save tuesday 22 december"."""
        with open(os.path.join(HERE, "phone.html"), encoding="utf-8") as f:
            self.assertNotRegex(f.read(), r"dayName\([^)]*\)\.toLowerCase")

    def test_deleting_a_version_names_backups_only_if_it_had_any(self):
        """246."""
        for had in (False, True):
            with self.subTest(had):
                vm = mock.Mock()
                vm.store.version.return_value = {"state": "stored", "name": "Old"}
                vm.data_dir = self.root if hasattr(self, "root") else self.game
                folder = os.path.join(vm.data_dir, "bk")
                if had:
                    os.makedirs(folder, exist_ok=True)
                cls = next(c for c in vars(hoodversions).values() if isinstance(c, type) and hasattr(c, "backup_stored"))
                with mock.patch.object(hoodversions, "recycle"), mock.patch.object(hoodversions.savebackup, "folder_for", return_value=folder):
                    msg = cls.delete(vm, "1")
                self.assertEqual(msg, "Moved “Old”%s to the Recycle Bin." % (" and its backups" if had else ""))
