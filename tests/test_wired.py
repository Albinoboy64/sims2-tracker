"""Each of these fixes is joined up: through the real button or the real reading, not the fix's own helper. (316) Every one of
them could be disconnected with no test noticing (25 Dec 2026), which is how Share came to refuse everything in 8.50. The two in
Pieces, at the end, are the exception (1017): they look at a piece by itself. Temporary folders only."""
import ast
import glob
import hashlib
import http.client
import json
import os
import re
import shutil
import tempfile
import types
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_putback
import test_recolour
from helpers import TempCase
from test_versions import VersionBase

import gamemods
import health
import hoodversions
import modinstall
import server
import upkeep
from studio import measured, musicvideo, recolour, sharing, studio_server as ss, videoedit


class Tracker(TempCase):
    def post(self, path, body):
        port = self.start_server().server_address[1]
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request("POST", path, body=json.dumps(body), headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", "X-Sims-Tracker": "1"})
        r = c.getresponse()
        got = json.loads(r.read())
        c.close()
        return r.status, got

    def test_a_reading_notes_the_finished_rounds(self):
        """102: before the save's own changes go in (who moved out), and again after."""
        import sims2data
        folder = helpers.make_hood(self.hoods_dir, "N001")
        for d in (folder, *glob.glob(os.path.join(folder, "**", "*"), recursive=True)):
            os.utime(d, (1_700_000_000, 1_700_000_000))
        w, seen = server.Watcher(self.store, self.data, []), []
        data = {"name": "Test", "families": [], "sims": [], "rels": []}
        with mock.patch.object(server.Watcher, "_hood_dirs", lambda s: [(self.home, "N001", folder)]), \
                mock.patch.object(sims2data, "load_neighborhood", lambda *a, **k: dict(data)), \
                mock.patch.object(self.store, "note_rounds", lambda k: seen.append(("rounds", k))), \
                mock.patch.object(self.store, "ingest", side_effect=lambda *a, **k: seen.append(("saved", self.home)) or []):
            w.scan_once()
        self.assertEqual(seen, [("rounds", self.home), ("saved", self.home), ("rounds", self.home)])

    def test_add_back_from_the_page(self):
        """932: its own way of putting a household back, not a plain change of the setting."""
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test", "families": [], "sims": [], "rels": []})
        with mock.patch.object(self.store, "rotation_add_back") as back:
            self.assertEqual(self.post(f"/api/rotation/{self.home}", {"back": 3}), (200, {"ok": True}))
            back.assert_called_once_with(self.home, 3)
            self.assertEqual(self.post(f"/api/rotation/{self.home}", {"back": True})[0], 400)

    def test_leave_it_as_it_is_from_the_page(self):
        """304: Finish and Leave are two buttons on one route."""
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test", "families": [], "sims": [], "rels": []})
        os.makedirs(os.path.join(self.hoods_dir, "N001"))
        open(os.path.join(self.hoods_dir, "N001", "N001_Neighborhood.package"), "wb").close()
        self.addCleanup(gamemods._cache.clear)
        with mock.patch.object(modinstall.Installer, "leave_pending", lambda s: {"ok": True, "did": "leave"}), \
                mock.patch.object(modinstall.Installer, "finish_pending", lambda s: {"ok": True, "did": "finish"}), \
                mock.patch.object(server.Handler, "_first_born", lambda s, hood: {"location": self.game, "install": "x"}), \
                mock.patch.object(server.App, "game_open", lambda s, fresh=False: False), mock.patch.object(server.App, "modinstall", modinstall.Installer.__new__(modinstall.Installer), create=True):
            for action in ("finish", "leave"):
                self.assertEqual(self.post("/api/gamemods", {"hood": self.home, "action": action})[1].get("did"), action)

    def test_a_folder_added_chosen_or_removed_looks_at_everything_again(self):
        """Settings' Add, "Game used for this folder" and Remove: everything that remembers the list of games looks again (1017, 1046,
        1063: each by its button, not by calling what does it)."""
        import discovery
        root = os.path.join(self.tmp, "A game")
        self.store.set_setting("game_folders", [])
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test", "families": [], "sims": [], "rels": []})
        saves = self.store.instances()[0]["path"]
        kept = (discovery._added_roots, health._templates, health._baseline_cache, gamemods._cache)
        for d in kept:
            self.addCleanup(d.pop, "x", None)
        with mock.patch.object(server.Handler, "_games_state", lambda s: {}), mock.patch.object(server, "pick_folder", lambda *a, **k: root), \
                mock.patch.object(discovery, "game_from_folder", lambda p: (p, None)):
            for installs, body, listed in (([], {"action": "add", "dialog": True}, [root]), ([root], {"action": "for", "location": saves, "root": root}, [root]),
                                           ([root], {"action": "remove", "root": root}, [])):
                for d in kept:
                    d["x"] = 1
                with mock.patch.object(discovery, "cached_installs", lambda: installs):
                    code, got = self.post("/api/games", body)
                self.assertEqual((code, got.get("ok")), (200, True), got)
                self.assertEqual([("x" in d) for d in kept], [False] * len(kept), body["action"])
                self.assertEqual(self.store.setting("game_folders"), listed)
        self.assertEqual(self.store.setting(server.game_for_key(saves)), root)


class DeletedVersion(VersionBase):
    def test_it_says_when_the_bin_couldnt_take_it(self):
        """920: Windows deletes for good what its Recycle Bin can't hold."""
        for room, said in ((10 ** 9, "to the Recycle Bin."), (1, "for good.")):
            with self.subTest(room=room), mock.patch.object(hoodversions, "bin_room", lambda p, room=room: room):
                self.vm.copy_live(self.home, "Copy")
                [v] = self.stored()
                self.assertTrue(self.vm.delete(v["id"]).endswith(said))


class PutBackInStudio(TempCase):
    def test_each_kind_starts_its_month_afresh(self):
        """823: scenes had a test; videos, music videos, lots and drafts go the same way."""
        root, i = os.path.join(self.data, "studio"), "0123456789abcdef"
        kinds = {"studio/removed/edits/" + i: (videoedit.Edits, "restore"), "studio/removed/musicvideos/" + i: (musicvideo.MusicVideos, "restore"),
                 f"studio/removed/lot_{i}.json": (ss.LotPlans, "unforget"), f"studio/removed/draft_{i}.json": (ss.MakerDrafts, "unforget")}
        for rel in kinds:
            p = os.path.join(self.data, *rel.split("/"))
            os.makedirs(os.path.dirname(p) if rel.endswith(".json") else p, exist_ok=True)
            if rel.endswith(".json"):
                with open(p, "w", encoding="utf-8") as f:
                    f.write("{}")
        upkeep.weekly(self.store, self.data, 1_800_000_000, lambda p: None)

        def noted():
            with open(os.path.join(self.data, upkeep.LEDGER), encoding="utf-8") as f:
                return set(json.load(f)["seen"])
        self.assertEqual(noted(), set(kinds))
        for rel, (cls, back) in kinds.items():
            with self.subTest(rel=rel):
                store = cls.__new__(cls)   # (only where its things are matters here)
                store.studio = store.root = root
                store.dir = os.path.join(root, cls.__name__)
                if cls is videoedit.Edits:
                    store.root = os.path.join(root, "edits")
                elif cls is musicvideo.MusicVideos:
                    store.root = os.path.join(root, "musicvideos")
                getattr(store, back)(i)
                self.assertNotIn(rel, noted())


class Studio(unittest.TestCase):
    def test_finishes_are_listed_by_the_catalogues_names(self):
        """726, through the list the Lot maker and Scene ask for."""
        planner, cache = mock.Mock(status=lambda: "ready"), {}
        planner._objects.return_value = {"txmt": {"floor_deckredwood2b_txmt": 1, "floor_whitemarble_txmt": 1, "wall_paint_txmt": 1}}   # (2236: whitemarble is the game's own placeholder, the word TEMP)
        with mock.patch.object(ss, "_cache", lambda p: cache), mock.patch.object(ss, "_cover_texture", lambda p, m: True), \
                mock.patch.object(ss, "_cover_names", lambda p: {"floor_deckredwood2b": "KwikGro"}):
            self.assertEqual(ss.room_materials(planner)["floors"], [["floor_deckredwood2b", "KwikGro"]])

    def test_the_photo_window_is_told_a_made_hairstyles_ages(self):
        """942, through what the window asks when it opens."""
        made = mock.Mock(manifest=lambda: {"made": []})
        with mock.patch.object(ss, "_ingame_place", lambda h, sc, hood: ("game", "install", made)), mock.patch.object(ss, "_hair_kind", lambda made, style: "made"), \
                mock.patch.object(ss, "_hair_ages", lambda h, made, style, own=False: ["Child"] if own else ["Teen"]), mock.patch.object(ss, "_hair_grey", lambda h, made, style, sex: False):
            got = ss.photo_sims_in_game(None, None, "x", "m:1")
            self.assertEqual((got.get("hair_ages"), got.get("hair_own")), (["Teen"], ["Child"]), "(2216) the made one's own ages too")
            self.assertNotIn("hair_ages", ss.photo_sims_in_game(None, None, "x"))
            for kind, grey, want in (("hair", True, True), ("hair", False, None), ("shape", True, True), ("", True, None)):   # (935)
                with mock.patch.object(ss, "_hair_kind", lambda made, style: kind), mock.patch.object(ss, "_hair_grey", lambda h, made, style, sex: grey):
                    self.assertEqual(ss.photo_sims_in_game(None, None, "x", "m:1").get("hair_grey"), want)

    def test_a_later_packs_hairstyle_is_read_as_one(self):
        """941: Make for the game's own reader, not the tests' stand-in for it."""
        source = recolour.InstallSource.__new__(recolour.InstallSource)
        pk = mock.Mock(entries=[(recolour.T["GZPS"], 1, 2)])
        with mock.patch.object(recolour.InstallSource, "_pkg", lambda s, key: (pk, (1, 2))), \
                mock.patch.object(recolour, "cpf_items", lambda d: [(typ, "parts" if k == "outfit" else k, v) for typ, k, v in test_recolour.game_part("a", 72)]):
            props = recolour.props_of(source.part("00000001:00000002"))
        self.assertEqual((props["parts"], props["outfit"]), (1, 1))

    def test_a_shared_files_kept_pictures_are_checked_on_the_way_in(self):
        """13: the check itself had a test, the way in didn't."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        sc = ss.Scenes(tmp)
        good = {"id": "0" * 16, "guids": ["0000a001"], "hood": "1~N001", "made": 5}
        rows = [dict(good, scene='"><b>x'), dict(good, id="1" * 16, guids=['"><b>'])]
        shared = types.SimpleNamespace(files={"kept.json": 1}, names=lambda start: [], json=lambda n, d=None: rows if n == "kept.json" else d)
        with mock.patch.object(sharing, "_room_for", lambda *a: None):
            sharing.add_to_studio(shared, sc, tmp)
        self.assertEqual(sc._list_file(sc._kept_path(), "the kept pictures", True), [good])


class PutBackTable(test_putback.PutBack):
    def test_an_older_description_is_brought_up_to_date_on_the_way(self):
        """945: through Put it back itself."""
        self.record("Sims 2 Tracker Oak.package", kind="table", raw=b"as 8.60 wrote it")
        calls = self.saved()
        old, new = (hashlib.sha256(b).hexdigest() for b in (b"as 8.60 wrote it", b"as 8.60 wrote it, mended"))
        kept = os.path.join(self.sc.root, "drafts", "made")   # (E14: what Change it again opens goes along with the new bytes)
        os.makedirs(kept)
        with open(os.path.join(kept, old + ".json"), "wb") as f:
            f.write(b"{}")
        with mock.patch.object(ss, "_put_back_world", lambda *a: self.world), mock.patch.object(measured, "text_now", lambda raw: raw + b", mended"):
            self.assertTrue(self.back("Sims 2 Tracker Oak.package")["ok"])
        self.assertEqual([c[1] for c in calls], [b"as 8.60 wrote it, mended"])
        self.assertTrue(os.path.isfile(os.path.join(kept, new + ".json")))


def load_tests(loader, tests, pattern):
    """Only this file's own tests: PutBackTable is a PutBack for its folders, not to run its tests twice."""
    out = unittest.TestSuite()
    for c in (Tracker, DeletedVersion, PutBackInStudio, Studio, PutBackTable, Pieces):
        out.addTests(c(n) for n in vars(c) if n.startswith("test"))
    return out


class Pieces(unittest.TestCase):
    """A piece by itself, not through a button."""
    def test_a_made_items_inside_name_keeps_its_letters(self):
        self.assertEqual(recolour.slug("Nan\u2019s Caf\u00e9"), "nanscafe")

    def test_every_pool_of_helpers_can_be_ended(self):
        """22: closing the tracker ends the helper programs it knows of, so each place that starts some says so."""
        found = said = 0
        for path in glob.glob(os.path.join(server.HERE, "*.py")) + glob.glob(os.path.join(server.HERE, "studio", "**", "*.py"), recursive=True):
            with open(path, encoding="utf-8") as f:
                source = f.read()
            said += source.count("ProcessPoolExecutor(")
            if "ProcessPoolExecutor(" not in source:
                continue
            for body in (getattr(n, k) for n in ast.walk(ast.parse(source)) for k in ("body", "orelse") if isinstance(getattr(n, k, None), list)):
                for i, line in enumerate(body):
                    if isinstance(line, ast.Assign) and "ProcessPoolExecutor(" in ast.unparse(line):
                        found += 1
                        self.assertIn("_POOLS.add(%s)" % ast.unparse(line.targets[0]), " ".join(ast.unparse(x) for x in body[i + 1:i + 2]),
                                      f"{os.path.basename(path)}:{line.lineno}")
        self.assertEqual(found, said, "each is started on a line of its own, as x = ...ProcessPoolExecutor(...)")

    def test_every_model_a_page_asks_for_is_served(self):
        """(28 Dec 2026) Two changes merged without a clash left the Simlish tool asking for its model where nothing is served any more."""
        asked = set()
        for path in glob.glob(os.path.join(ss.WEB, "**", "*.js"), recursive=True):
            with open(path, encoding="utf-8") as f:
                asked.update((os.path.basename(path), *m) for m in re.findall(r"/studio/([a-z]+)/([\w.-]+\.(?:onnx|task|tflite|mjs|wasm|js))\b", f.read()))
        self.assertGreater(len(asked), 10)
        self.assertEqual([a for a in sorted(asked) if a[1] != "lib" or a[2] not in ss.MP_FILES], [])


if __name__ == "__main__":
    unittest.main()
