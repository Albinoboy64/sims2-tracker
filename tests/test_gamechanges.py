"""Tracker's changes (phase 3.1): one list read from each part's own record. Records are made up in temporary
folders; nothing here changes a game."""
import http.client
import json
import os
import time
import unittest

import helpers
from helpers import TempCase
import bridge
import gamechanges
import madefiles


class FakeChanges:
    def __init__(self, actions, undone=()):
        self.actions, self.undone = actions, list(undone)

    def status(self, inst):
        return {"made": 1, "actions": self.actions} if self.actions else None

    def undone_sets(self, inst, since=0):
        return [s for s in self.undone if s["undone_at"] >= since]


class FakeInstaller:
    def __init__(self, rows):
        self.rows = rows

    def backups_list(self):
        return self.rows


class GameChanges(TempCase):
    NOW = 1_800_000_000

    def made(self, rows):
        path = madefiles.record_path(self.data, self.game)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"made": rows}, f)

    def live_script(self):
        os.makedirs(os.path.dirname(bridge.script_path(self.game)), exist_ok=True)
        with open(bridge.script_path(self.game), "w", encoding="utf-8") as f:
            f.write(bridge.MARK + "\n")

    def test_every_part_in_one_list_newest_first(self):
        n = self.NOW
        changes = FakeChanges([{"kind": "aside", "rel": "Hair/better hair.package", "reason": "before you played", "at": n - 50},
                               {"kind": "install", "rel": "Poses/pose box.package", "reason": "update: Pose box 3", "at": n - 40},
                               {"kind": "rename", "rel": "a.package", "new": "zzz_a.package", "reason": "load last", "at": n - 30},
                               {"kind": "odd", "at": n}, "not a dict"],
                              undone=[{"made": n - 99_000, "actions": [{}, {}], "undone_at": n - 98_000},
                                      {"made": n - 40 * 86400, "actions": [{}], "undone_at": n - 40 * 86400}])
        install = os.path.join(self.tmp, "install")
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(n - 200))
        installer = FakeInstaller([{"name": stamp, "version": "0.9.1", "game_root": install, "undone": False, "files": 4},
                                   {"name": stamp, "version": "0.9", "game_root": os.path.join(self.tmp, "other"), "files": 2},
                                   {"name": "junk", "game_root": install}])
        self.made([{"file": "s2t_blush.package", "what": "Rosy blush", "kind": "makeup", "made": n - 300, "state": "saved"},
                   {"file": "Sims 2 Tracker Grace.sim", "what": "Sims 2 Tracker Grace", "place": "savedsims", "made": n - 310, "state": "saved"},
                   {"file": "s2t_x.package", "what": "x", "kind": "makeup", "made": n - 5, "state": "pending"},
                   {"file": "Night drive.mp3", "place": "music", "station": "Pop", "made": n - 400, "state": "saved",
                    "undone": {"when": n - 350, "kept": "k"}},
                   {"file": "s2t_old.package", "kind": "makeup", "made": n - 90 * 86400, "undone": {"when": n - 80 * 86400}},
                   {"file": "../escape", "made": n}])
        self.live_script()
        gamechanges.note_live_link(self.store, self.game, True, now=n - 500)
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT OR REPLACE INTO hoods (id, name, stamp, ingested_at, decoder) VALUES (?,?,?,?,?)",
                                    (self.home, "Pleasantview", 1, 1, 1))
        self.store.log(self.home, "hood", "version", "", "Put in your game")
        self.store.log(self.home, "hood", "version", "", "Renamed from “a” to “b”")
        got = gamechanges.gather(self.store, self.data, self.inst, self.game, install, changes, installer, studio_on=True, now=n)
        whats = [e["what"] for e in got]
        self.assertEqual(whats[:7], ["Renamed a.package to zzz_a.package", "Installed pose box.package from Mod The Sims (Pose box 3)",
                                     "Set aside better hair.package", "TS2 Extender 0.9.1 installed", "Make-up: Rosy blush put in the game",
                                     "Photo Sim: Grace, saved for Create-a-Sim", "Song Night drive added to the radio"])
        self.assertIn("Live link put in", whats)
        self.assertIn("Downloads: 2 changes", whats)
        self.assertEqual(len([w for w in whats if w.startswith("Downloads:")]), 1, "a set undone over 30 days ago isn't listed")
        self.assertNotIn("x put in the game", " ".join(whats), "a pending record isn't a change yet")
        self.assertTrue(any(w.endswith(": Put in your game") for w in whats))
        self.assertFalse(any("Renamed from" in w for w in whats), "a renamed version didn't change the game")
        by = {e["what"]: e for e in got}
        self.assertEqual(by["Set aside better hair.package"]["group"], "open")
        self.assertIsNone(by["Set aside better hair.package"]["undo"], "the open set is undone as a whole")
        self.assertEqual(by["TS2 Extender 0.9.1 installed"]["undo"], {"kind": "extender", "backup": stamp})
        self.assertEqual(by["Make-up: Rosy blush put in the game"]["undo"]["route"], "/api/studio/recolour/undo")
        self.assertEqual(by["Photo Sim: Grace, saved for Create-a-Sim"]["undo"]["route"], "/api/studio/photosim/ingame/undo")
        self.assertIsNone(by["Song Night drive added to the radio"]["undo"])
        self.assertEqual(by["Song Night drive added to the radio"]["undone"], n - 350)
        self.assertEqual(by["Live link put in"]["undo"], {"kind": "livelink"})
        off = gamechanges.gather(self.store, self.data, self.inst, self.game, install, changes, installer, studio_on=False, now=n)
        self.assertEqual({e["what"]: e for e in off}["Make-up: Rosy blush put in the game"]["undo"], {"kind": "made", "needs_studio": True})

    def test_a_made_item_a_saved_sim_uses(self):
        """(957) Undoing made hair said nothing of the saved Sim in the Sim Bin who wears it."""
        n, hair = self.NOW, [0xEBCF3E27, 0x1C050000, 1, 0]
        sim = lambda k, **more: {"file": f"{k}.package", "what": f"the saved Sim “{k}” as a teen", "place": "savedsims", "made": n - 10, "state": "saved",
                                 "resources": [[1, 2, 3, 0]], "needs_downloads": [[*hair[:3], "the saved Sim's parts"]], **more}
        self.made([{"file": "h.package", "what": "Red hair", "kind": "recolour", "made": n - 20, "state": "saved", "resources": [hair]},
                   {"file": "o.package", "what": "Other", "kind": "recolour", "made": n - 21, "state": "saved", "resources": [[0xEBCF3E27, 0x1C050000, 2, 0]]},
                   sim("Bea"), sim("Al", undone={"when": n - 5, "kept": "k"}), sim("Cy", needs_downloads=[])])
        got = {e["what"]: e for e in gamechanges.gather(self.store, self.data, self.inst, self.game, None, now=n)}
        rows = [e for k, e in got.items() if "Red hair" in k or "Other" in k]
        self.assertEqual(sorted(str(e.get("worn_by")) for e in rows), ["None", "['“Bea” as a teen']"])
        self.assertIn("Photo Sim: “Bea” as a teen, saved for Create-a-Sim", got)

    def test_the_live_link_before_its_record_began(self):
        self.live_script()
        got = gamechanges.gather(self.store, self.data, self.inst, self.game, None, now=time.time())
        self.assertEqual([(e["what"], e["undo"]) for e in got], [("Live link put in", {"kind": "livelink"})], "from the file's own date")
        os.remove(bridge.script_path(self.game))
        gamechanges.note_live_link(self.store, self.game, False)
        got = gamechanges.gather(self.store, self.data, self.inst, self.game, None, now=time.time())
        self.assertEqual([(e["what"], e["undo"]) for e in got], [("Live link taken out", None)])

    def test_file_names_keep_their_case_and_an_undone_set_names_its_files(self):
        """(8.35 review C6, C27) capitalize() lowercased the rest of a reason ("Kept mymod_abc.package"), and an
        undone set said only "Downloads: 3 changes"."""
        n = self.NOW
        aside = lambda rel: {"kind": "aside", "rel": "Hair/" + rel, "at": n - 9_000}
        changes = FakeChanges([{"kind": "aside", "rel": "b.package", "reason": "kept MyMod_ABC.package", "at": n - 5},
                               {"kind": "rename", "rel": "c.package", "new": "z_c.package", "reason": "for MyMod_ABC", "at": n - 4}],
                              undone=[{"made": n - 9_000, "actions": [aside("Foo.package"), aside("bar.package"), aside("baz.package")], "undone_at": n - 8_000},
                                      {"made": n - 7_000, "actions": [aside("One.package"), {"kind": "rename", "rel": "two.package"}], "undone_at": n - 6_000}])
        got = {e["what"]: e for e in gamechanges.gather(self.store, self.data, self.inst, self.game, None, changes, now=n)}
        self.assertEqual(got["Set aside b.package"]["detail"], "Kept MyMod_ABC.package")
        self.assertEqual(got["Renamed c.package to z_c.package"]["detail"], "For MyMod_ABC")
        self.assertIn("Downloads: set aside Foo.package, bar.package and 1 more", got)
        self.assertIn("Downloads: changed One.package and two.package", got)

    def test_a_damaged_record_gives_nothing_but_the_rest_still_reads(self):
        path = madefiles.record_path(self.data, self.game)
        os.makedirs(os.path.dirname(path))
        with open(path, "w", encoding="utf-8") as f:
            f.write("{not json")
        self.store.set_setting(gamechanges._live_key(self.game), "junk")
        broken = FakeInstaller(None)
        got = gamechanges.gather(self.store, self.data, self.inst, self.game, "x", FakeChanges([{"kind": "aside", "rel": "a", "at": 5}]), broken)
        self.assertEqual([e["what"] for e in got], ["Set aside a"])

    def test_one_made_by_a_later_version_somewhere_new(self):
        """(1585) After going back a version: it's listed, without an Undo this version hasn't got, and the rest keeps theirs."""
        self.made([{"file": "Sims 2 Tracker cat.later", "what": "the thing “cat”", "made": self.NOW - 9, "state": "saved", "place": "elsewhere", "station": "Somewhere"},
                   {"file": "b.later", "made": self.NOW - 8, "state": "pending", "place": "elsewhere"}, {"file": "c", "made": self.NOW - 7, "state": "saved", "place": ["elsewhere"]},
                   {"file": "Sims 2 Tracker x.package", "what": "x", "made": self.NOW - 10, "state": "saved", "kind": "recolour"}])
        later, x = gamechanges._made(self.data, self.game, True, self.NOW)
        self.assertEqual([later["what"], later["detail"], later["undo"]], ["the thing “cat” put in the game", "Made with a later version of the tracker", None])
        self.assertEqual(x["undo"]["file"], "Sims 2 Tracker x.package")

    def test_the_route_and_the_live_link_note(self):
        from unittest import mock
        import server
        httpd = self.start_server()

        def call(method, path, body=None):
            c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=30)
            c.request(method, path, json.dumps(body) if body is not None else None,
                      {"Host": f"127.0.0.1:{httpd.server_address[1]}", "Content-Type": "application/json"})
            try:
                r = c.getresponse()
                return r.status, json.loads(r.read() or b"{}")
            finally:
                c.close()
        self.assertEqual(call("GET", "/api/gamechanges?instance=x")[0], 400)
        self.assertEqual(call("GET", "/api/gamechanges?instance=999")[0], 404)
        code, got = call("GET", f"/api/gamechanges?instance={self.inst}")
        self.assertEqual((code, got["changes"]), (200, []))
        h = server.Handler.__new__(server.Handler)
        h.server = httpd
        with mock.patch.object(bridge, "source", lambda: os.path.join(helpers.ROOT, "TS2Tracker.lua")):
            self.assertTrue(server.Handler._live_link(h, self.game, True))
            server.Handler._live_link(h, self.game, True)   # (an update of the script already there: not a change)
            server.Handler._live_link(h, self.game, False)
        log = self.store.setting(gamechanges._live_key(self.game))
        self.assertEqual([x["added"] for x in log], [True, False])


if __name__ == "__main__":
    unittest.main()
