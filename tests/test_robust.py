"""v6.18: damaged data, other languages and editions, and background errors."""
import logging
import os
import shutil
import tempfile
import threading
import unittest

from helpers import TempCase

import discovery
import server
import sims2data


class LanguageTests(unittest.TestCase):
    def test_english_is_used_when_there(self):
        self.assertEqual(sims2data.english([(1, "Bob"), (4, "Bernd")]), ["Bob"])

    def test_a_game_in_another_language_still_has_names(self):
        self.assertEqual(sims2data.english([(4, "Bernd"), (4, ""), (4, "Meier"), (3, "Bob")]), ["Bernd", "", "Meier"])

    def test_nothing_at_all(self):
        self.assertEqual(sims2data.english([]), [])


class LotTests(unittest.TestCase):
    def test_lot_records_as_the_game_writes_them(self):
        import struct
        def rec(kind, name, desc=b""):
            head = bytearray(19)
            struct.pack_into("<HH", head, 0, 0x12, 0x0B)
            head[12] = kind
            return bytes(head) + struct.pack("<I", len(name)) + name + struct.pack("<I", len(desc)) + desc
        self.assertEqual(sims2data._lot(rec(0, b"120 Siena Street")), {"type": 0, "kind": "House", "name": "120 Siena Street", "desc": ""})
        park = sims2data._lot(rec(1, b"Central Park", b"Great for a barbeque"))
        self.assertEqual((park["kind"], park["desc"]), ("Community lot", "Great for a barbeque"))
        self.assertEqual(sims2data._lot(rec(10, b"Palace"))["kind"], "Magic realm lot")
        self.assertEqual(sims2data._lot(bytes(8))["name"], "", "a short record is safe")


class LegacyFolderTests(unittest.TestCase):
    def test_saves_under_electronic_arts_are_found(self):
        docs = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, docs, True)   # audit T1: it used to be left behind
        hood = os.path.join(docs, "Electronic Arts", "The Sims 2 Legacy", "Neighborhoods", "N001")
        os.makedirs(hood)
        open(os.path.join(hood, "N001_Neighborhood.package"), "w").close()
        real = discovery.documents_folders
        discovery.documents_folders = lambda: [docs]
        try:
            found = discovery.quick_scan()
        finally:
            discovery.documents_folders = real
        self.assertEqual([os.path.basename(f) for f in found], ["The Sims 2 Legacy"])


class FaceStatusTests(TempCase):
    def test_a_failed_3d_setup_waits_for_the_button(self):
        import face3d
        planner = face3d.Planner(self.data)
        planner.install.error = "no install"
        started = []
        real = threading.Thread
        server.threading.Thread = lambda *a, **k: started.append(1) or real(target=lambda: None)
        try:
            h = server.Handler.__new__(server.Handler)
            h.server = type("S", (), {"app": server.App(self.store, server.Watcher(self.store, self.data, []))})()
            h.app.planner = planner
            sent = []
            h._send = lambda code, body, *a, **k: sent.append(body)
            h._face3d("/api/face3d/status", {})
            self.assertEqual((sent[-1]["state"], sent[-1]["error"], started), ("cold", "no install", []))
            h._face3d("/api/face3d/status", {"retry": ["1"]})
            self.assertEqual((sent[-1]["error"], len(started)), (None, 1))
        finally:
            server.threading.Thread = real

    def test_a_failed_3d_setup_says_why_in_plain_words(self):
        """8.35 review: Faces showed "Couldn't make the face: " and Python's own message, and a missing game was only
        "couldn't find ... install folder" with Try again. The game not found keeps its words (the page adds a button to
        Settings), anything unexpected is said plainly."""
        import face3d
        planner = face3d.Planner(self.data)
        planner.install._packages = lambda: []
        server.Handler._face3d_warm(planner)
        self.assertEqual(planner.install.error, "The tracker can't find where The Sims 2 is installed. Check Settings \u2192 Game folders & packs.")

        def broken(*a, **k):
            raise OSError(22, "Invalid argument", "C:\\x\\objects.package")
        planner.install.ready = broken
        server.Handler._face3d_warm(planner)
        self.assertEqual(planner.install.error, "Part of the game's 3D files couldn't be read.")


class ThreadErrorTests(TempCase):
    def test_errors_in_background_threads_reach_the_log(self):
        server.setup_logging(self.data)
        seen = []
        handler = logging.Handler()
        handler.emit = lambda r: seen.append(r.getMessage())
        server.log.addHandler(handler)
        try:
            t = threading.Thread(target=lambda: 1 / 0, name="testthread")
            t.start()
            t.join()
        finally:
            server.log.removeHandler(handler)
            for h in list(server.log.handlers):
                if isinstance(h, logging.handlers.RotatingFileHandler):
                    server.log.removeHandler(h)
                    h.close()
        self.assertIn("Error in testthread", seen)


if __name__ == "__main__":
    unittest.main()
