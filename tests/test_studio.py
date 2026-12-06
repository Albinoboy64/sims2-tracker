"""Sims 2 Tracker Studio (stage 1): its server part, studio/studio_server.py. Studio is switched on only when its folder
is here and the tracker is asked for it; scenes are kept in the tracker's data folder, checked against a fixed layout;
its routes refuse other websites and anything that isn't what its page sends. Skipped where the studio folder isn't
present (Sims 2 Tracker Classic)."""
import base64
import http.client
import json
import os
import unittest

from helpers import TempCase

import server

try:
    from studio import studio_server as studio
except ImportError:
    studio = None

CROSS_SITE = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty"}


def a_scene(**over):
    pose = {"q": [[0, 0, 0, 1]] * 3, "t": [[0, 0, 0], [0, 0.1, 0], [0, 0.2, 0]]}
    sc = {"v": 1, "name": "Roselands at home", "hood": "1~N001",
          "sims": [{"guid": "0000a001", "name": "Arthur Roseland", "stance": "", "with": "", "expr": "smile", "hands": "",
                    "seat": None, "place": {"x": 0, "y": 0, "turn": 0.5}, "pose": pose, "hidden": False, "locked": False},
                   {"guid": "0000a002", "name": "Beatrice Roseland", "stance": "c-hug-b", "with": "0000a001", "expr": "",
                    "hands": "fist", "seat": {"item": 0, "slot": 1}, "place": {"x": -0.7, "y": 0, "turn": 0}, "pose": None}],
          "items": [{"key": "sofa", "label": "Sofa", "place": {"x": 0, "y": -1, "turn": 0}}],
          "camera": {"yaw": 0.2, "pitch": 10, "zoom": 1.5, "lift": 0, "pan": [0, 0]}, "backdrop": "dark", "pair": "", "couple": "hug"}
    sc.update(over)
    return sc


@unittest.skipUnless(studio, "the studio folder isn't here")
class SceneLayout(unittest.TestCase):
    def test_a_good_scene_comes_back_as_it_went_in(self):
        sc = studio.check_scene(a_scene())
        self.assertEqual(sc["sims"][1]["seat"], {"item": 0, "slot": 1})
        self.assertEqual(sc["sims"][0]["pose"]["t"][2], [0, 0.2, 0])
        self.assertEqual(sc["camera"]["pan"], [0.0, 0.0])
        self.assertEqual(sc["sims"][1]["hidden"], False)   # (missing on/off settings are off)

    def test_anything_unexpected_is_refused(self):
        bad = [a_scene(v=2), a_scene(extra=1), a_scene(sims="x"), a_scene(name="x" * 81),
               a_scene(sims=[{"guid": "<script>"}]), a_scene(sims=[{"guid": "0000a001", "evil": 1}]),
               a_scene(sims=[{"guid": "0000a001", "place": {"x": float("inf")}}]),
               a_scene(sims=[{"guid": "0000a001", "place": {"x": 1e9}}]),
               a_scene(sims=[{"guid": "0000a001", "place": {"x": True}}]),
               a_scene(sims=[{"guid": "0000a001", "seat": {"item": 5, "slot": 0}}]),   # no fifth piece
               a_scene(sims=[{"guid": "0000a001", "pose": {"q": [[0, 0, 0]], "t": [[0, 0, 0]]}}]),
               a_scene(sims=[{"guid": "0000a001", "pose": {"q": [[0, 0, 0, 1]] * 300, "t": [[0, 0, 0]] * 300}}]),
               a_scene(sims=[{"guid": "0000a001", "stance": "a b"}]), a_scene(items=[{"key": "../x"}]),
               a_scene(sims=[{"guid": "0000a001"}] * 65), a_scene(camera={"pan": [0]}), a_scene(hidden="yes"),
               a_scene(sims=[{"guid": "0000a001", "hidden": "yes"}]), a_scene(camera={"zoom": 10 ** 400}),
               a_scene(v=None), a_scene(v=True), [], "scene", None]
        for sc in bad:
            with self.subTest(sc=str(sc)[:120]):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_switched_on_only_when_asked(self):
        self.assertFalse(studio.enabled([], {}))
        self.assertTrue(studio.enabled(["--studio"], {}))
        self.assertTrue(studio.enabled([], {"S2T_STUDIO": "1"}))


@unittest.skipUnless(studio, "the studio folder isn't here")
class SceneFiles(TempCase):
    def setUp(self):
        super().setUp()
        self.sc = studio.Scenes(self.data)

    def test_save_list_open_delete_and_put_back(self):
        r = self.sc.save(a_scene())
        self.assertRegex(r["id"], r"^[0-9a-f]{16}$")
        rows = self.sc.list()
        self.assertEqual([(x["name"], x["sims"], x["items"], x["who"]) for x in rows],
                         [("Roselands at home", 2, 1, ["Arthur Roseland", "Beatrice Roseland"])])
        self.assertEqual(self.sc.get(r["id"])["scene"]["sims"][0]["expr"], "smile")
        self.sc.save(a_scene(name="Renamed"), r["id"])   # saved again under the same id
        self.assertEqual([x["name"] for x in self.sc.list()], ["Renamed"])
        self.sc.delete(r["id"])
        self.assertEqual(self.sc.list(), [])
        self.assertTrue(os.path.isfile(os.path.join(self.data, "studio", "removed", r["id"] + ".json")))   # kept for Undo
        self.sc.restore(r["id"])
        self.assertEqual(len(self.sc.list()), 1)
        with self.assertRaises(studio.Bad):
            self.sc.save(a_scene(name="  "))   # a scene needs a name
        with self.assertRaises(studio.Bad):
            self.sc.save(a_scene(), "0123456789abcdef")   # saving again: only under the id of a scene that's there

    def test_ids_that_arent_its_own_are_refused(self):
        for sid in ("../../tracker", "0000", "ZZZZZZZZZZZZZZZZ", None, 5, "0123456789abcdef/.."):
            with self.subTest(sid=sid):
                with self.assertRaises(studio.Bad):
                    self.sc.get(sid)
                with self.assertRaises(studio.Bad):
                    self.sc.delete(sid)

    def test_a_damaged_file_is_listed_as_such_and_the_rest_carry_on(self):
        self.sc.save(a_scene())
        with open(os.path.join(self.sc.dir, "0123456789abcdef.json"), "w") as f:
            f.write('{"scene": {"v": 1, "sims": [{"guid": "<b>"}]}}')
        with open(os.path.join(self.sc.dir, "fedcba9876543210.json"), "w") as f:
            f.write("not json")
        with open(os.path.join(self.sc.dir, "00000000000000aa.json"), "w") as f:
            f.write('{"scene": {"v": 1, "camera": {"zoom": 1' + "0" * 400 + '}}}')   # a number too big for a float
        rows = self.sc.list()
        self.assertEqual(sorted(bool(x.get("error")) for x in rows), [False, True, True, True])
        with self.assertRaises(studio.Bad):
            self.sc.get("fedcba9876543210")

    def test_saved_poses(self):
        pose = {"name": "Wave", "bones": ["root", "l_hand"], "pose": {"q": [[0, 0, 0, 1], [0.1, 0, 0, 0.99]], "t": [[0, 0, 0], [0, 0.3, 0]]}}
        r = self.sc.save_pose(pose)
        self.assertEqual([(p["name"], p["bones"]) for p in self.sc.poses()["poses"]], [("Wave", ["root", "l_hand"])])
        for bad in ({**pose, "name": " "}, {**pose, "bones": ["root"]}, {**pose, "bones": ["root", "<b>"]}, {**pose, "extra": 1}, None, []):
            with self.subTest(bad=str(bad)[:60]):
                with self.assertRaises(studio.Bad):
                    self.sc.save_pose(bad)
        self.assertEqual(self.sc.delete_pose(r["id"])["pose"]["name"], "Wave")
        path = os.path.join(self.sc.root, "poses.json")   # a damaged file is never written over
        with open(path, "w") as f:
            f.write("{damaged")
        with self.assertRaises(studio.Bad):
            self.sc.save_pose(pose)
        with open(path) as f:
            self.assertEqual(f.read(), "{damaged")
        os.remove(path)
        self.assertEqual(self.sc.poses()["poses"], [])
        with self.assertRaises(studio.Bad):
            self.sc.delete_pose(r["id"])

    def test_step_3_settings_in_a_scene(self):
        sc = a_scene(light="sunset", free=True)
        sc["sims"][0].update(outfit="formal", oseed=12345, face={"r_brow": 0.5, "l_brow": -0.25}, look="camera")
        sc["sims"][1].update(look="0000a001")
        got = studio.check_scene(sc)
        self.assertEqual((got["light"], got["free"], got["sims"][0]["face"], got["sims"][1]["look"]), ("sunset", True, {"r_brow": 0.5, "l_brow": -0.25}, "0000a001"))
        for bad in ({"face": {"r_brow": 2}}, {"face": {"a b": 0}}, {"face": [1]}, {"oseed": -1}, {"oseed": True}, {"look": "the camera"}):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["sims"][0].update(bad)
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)

    def test_ghosts_in_a_scene(self):
        sc = a_scene()
        sc["sims"][0]["ghost"] = "drowning"
        self.assertEqual(studio.check_scene(sc)["sims"][0]["ghost"], "drowning")
        self.assertEqual(studio.check_scene(a_scene())["sims"][0]["ghost"], "")   # (an older scene: as in life)
        for bad in ("Drowning", "drown", "a b", 1, True):
            with self.subTest(bad=bad):
                sc["sims"][0]["ghost"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_rooms_and_styles_in_a_scene(self):
        sc = a_scene(room={"floor": "floor_clubredwood", "wall": "wall_bluefloral"})
        sc["items"] = [{"key": "sofa", "model": "sofaektorp", "place": {"x": 0, "y": 0, "turn": 0}}]
        got = studio.check_scene(sc)
        self.assertEqual((got["room"], got["items"][0]["model"]), ({"floor": "floor_clubredwood", "wall": "wall_bluefloral"}, "sofaektorp"))
        self.assertIsNone(studio.check_scene(a_scene())["room"])
        for bad in ({"room": {"floor": "wall_x", "wall": "wall_y"}}, {"room": {"floor": "floor_x"}}, {"room": {"floor": "floor_x", "wall": "wall_y", "z": 1}},
                    {"room": "floor_x"}, {"items": [{"key": "sofa", "model": "../x"}]}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(**bad))

    def test_the_games_names_in_plain_words(self):
        for name, want in [("expensivecamelback", "Expensive camel back"), ("sectionalluxuryendleft", "Sectional luxury end left"),
                           ("colonial2worn", "Colonial 2 worn"), ("artnouveaubrowndk01", "Art nouveau brown dark 01"), ("", ""),
                           ("zqxv", "Zqxv")]:
            with self.subTest(name=name):
                self.assertEqual(studio._words(name), want)

    def test_furniture_uses_table(self):
        import face3d
        keys = [u[0] for u in studio.USES]
        self.assertEqual(len(keys), len(set(keys)))
        uses = {o[3] for o in face3d.OBJECTS}
        for k, label, use, pats, holds in studio.USES:
            with self.subTest(k=k):
                self.assertRegex(k, r"^u-[a-z]+$")   # (a body pose the scene layout and the face3d route tell apart)
                self.assertTrue(use == "" or use in uses, use)
                self.assertTrue(label[:1].isupper() and len(label.split()) <= 6, label)
                self.assertEqual(len(holds), 2)
                self.assertTrue(set(holds) <= {"lap", "together", "head", "belly"}, holds)
                self.assertTrue(all("{a}" in p for p in pats))
        self.assertTrue(set(studio.USE_BASE) <= uses)

    def test_possible_children_in_a_scene(self):
        kid = {"a": "0000a001", "b": "0000a002", "seed": 12345, "sex": "f", "style": "", "outfit": "", "oseed": 0, "pin": "1-2---",
               "carrier": "", "twins": True, "firstborn": "", "k": "t2"}
        sc = a_scene()
        sc["sims"][0]["kid"] = kid
        self.assertEqual(studio.check_scene(sc)["sims"][0]["kid"], kid)
        self.assertIsNone(studio.check_scene(a_scene())["sims"][0]["kid"])
        for bad in ({"k": "x1"}, {"k": ""}, {"a": "nothex!!"}, {"seed": -1}, {"sex": "x"}, {"pin": "123"}, {"twins": "yes"}, {"extra": 1}):
            with self.subTest(bad=bad):
                sc["sims"][0]["kid"] = dict(kid, **bad)
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_timeline_in_a_scene(self):
        pose = {"q": [[0, 0, 0, 1]] * 3, "t": [[0, 0, 0]] * 3}
        sc = a_scene(timeline={"len": 6, "loop": False, "alive": True})
        sc["sims"][0]["keys"] = [dict(pose, at=2.5, place={"x": 1, "y": 0, "turn": 0}), dict(pose, at=0, place={"x": 0, "y": 0, "turn": 0})]
        got = studio.check_scene(sc)
        self.assertEqual([k["at"] for k in got["sims"][0]["keys"]], [0, 2.5])   # (in time order)
        self.assertEqual(got["timeline"], {"len": 6, "loop": False, "alive": True})
        self.assertEqual(studio.check_scene(a_scene())["timeline"], {"len": 4, "loop": True, "alive": True})
        for bad in ([dict(pose, at=61, place={})], [{"at": 1, "q": [], "t": [], "place": {}}],
                    [dict(pose, at=1, place={}, extra=1)], [dict(pose, at=1, place={})] * 31, "keys"):
            with self.subTest(bad=str(bad)[:60]):
                sc2 = a_scene()
                sc2["sims"][0]["keys"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        many = a_scene()
        many["sims"] = [dict(many["sims"][0], guid="0000a%03x" % n, keys=[dict(pose, at=k, place={}) for k in range(30)]) for n in range(7)]
        with self.assertRaises(studio.Bad):   # (more than 200 poses in the whole scene)
            studio.check_scene(many)
        for bad in ({"len": 0}, {"len": 61}, {"loop": "yes"}, {"speed": 2}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(timeline=bad))

    def test_poses_dances_and_moves_named_plainly(self):
        for rest, group, want in [("goofy-01", "Photo booth", "Goofy 1"), ("crazyarms-loopbreathe", "Camera poses", "Crazy arms"),
                                  ("dif-posabodyroll", "Rave", "Hard: body roll (A)"), ("confusedloopa", "Slap dance", "Confused a"),
                                  ("03", "Create-a-Sim", "Pose 3"), ("loop2", "Fire dance", "Part 2"), ("", "Cheering", "Cheering"),
                                  ("inplace-hipshift-armsup", "On the spot", "Hip shift arms up")]:
            with self.subTest(rest=rest):
                self.assertEqual(studio._move_label(rest, group), want)
        clips = ["a-dance-shy-transatob", "a-react-cheer-start-standing", "a-camerapose-peace-stop", "a-firedance-learningsim-fail"]
        self.assertTrue(all(studio._SKIP_CLIP.search(c) for c in clips), "a start, stop or teaching clip offered")
        self.assertFalse(studio._SKIP_CLIP.search("a-dance-shy-loopstep"))
        for menu, group, rx in studio.MOVE_FAMILIES:
            with self.subTest(group=group):
                self.assertIn(menu, ("poses", "dances", "moves"))
                self.assertTrue(rx.startswith("a-"), "families are named by the adults' animations")

    def test_effects_captions_and_camera_points_in_a_scene(self):
        sc = a_scene(fx={"look": "old", "bloom": True, "vignette": False, "grain": True, "letterbox": False},
                     captions=[{"id": "ab12", "kind": "speech", "text": "Hello!\nHow are you?", "x": 0.4, "y": 0.2, "who": "0000a001"}],
                     camkeys=[{"at": 3, "camera": {"yaw": 1, "pitch": 10, "zoom": 2, "lift": 0, "pan": [0, 0]}}, {"at": 0, "camera": {}}])
        got = studio.check_scene(sc)
        self.assertEqual(got["fx"]["look"], "old")
        self.assertEqual(got["captions"][0]["text"], "Hello!\nHow are you?")
        self.assertEqual([k["at"] for k in got["camkeys"]], [0, 3])
        gone = studio.check_scene(a_scene(captions=[{"id": "1", "kind": "speech", "text": "a\tb", "who": "0000ffff"}]))["captions"][0]
        self.assertEqual((gone["who"], gone["text"]), ("", "a\tb"))   # (a Sim no longer in the scene: no one; a tab is fine)
        for bad in ({"fx": {"look": "neon"}}, {"captions": [{"id": "1", "kind": "shout"}]}, {"captions": [{"id": "1", "text": "x" * 201}]}, {"captions": [{"id": str(n)} for n in range(11)]}, {"camkeys": [{"at": 0, "camera": {}}] * 6}):
            with self.subTest(bad=str(bad)[:50]):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(**bad))

    def test_pictures_kept_with_sims(self):
        jpeg = base64.b64encode(bytes((0xFF, 0xD8, 0xFF, 0xE0)) + b"x" * 100 + bytes((0xFF, 0xD9))).decode()
        pid = self.sc.keep(jpeg, ["0000a001", "0000a002"], "N001")["id"]
        self.assertEqual([k["id"] for k in self.sc.kept("N001", "0000a001")["kept"]], [pid])
        self.assertEqual(self.sc.kept("N002", "0000a001")["kept"], [])   # (by neighbourhood)
        was = self.sc.unkeep(pid, "0000a001")["was"]
        self.assertEqual(self.sc.kept("N001", "0000a001")["kept"], [])
        self.assertEqual(len(self.sc.kept("N001", "0000a002")["kept"]), 1)   # (still on the other Sim's page)
        self.sc.rekeep(was)
        self.assertEqual(len(self.sc.kept("N001", "0000a001")["kept"]), 1)
        for bad in ((jpeg, [], "N001"), (jpeg, ["<b>"], "N001"), ("notapicture", ["0000a001"], "N001")):
            with self.subTest(bad=bad[1:]):
                with self.assertRaises(studio.Bad):
                    self.sc.keep(*bad)
        with self.assertRaises(studio.Bad):
            self.sc.unkeep("0" * 16, "0000a001")

    def test_autosave(self):
        self.assertEqual(self.sc.last_autosave(), {"scene": None})
        self.sc.autosave(a_scene())
        self.assertEqual(self.sc.last_autosave()["scene"]["name"], "Roselands at home")
        with open(os.path.join(self.sc.root, "autosave.json"), "w") as f:
            f.write("{")
        self.assertIn("Couldn't read the last autosave", self.sc.last_autosave()["error"])
        self.sc.clear_autosave()
        self.assertEqual(self.sc.last_autosave(), {"scene": None})
        self.assertGreaterEqual(self.sc.usage(), 0)


@unittest.skipUnless(studio, "the studio folder isn't here")
class StudioRoutes(TempCase):
    def setUp(self):
        super().setUp()
        self._was = server.STUDIO
        server.STUDIO = studio
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        server.STUDIO = self._was
        super().tearDown()

    def req(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if body is not None or raw is not None:
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        c.request(method, path, body=raw if raw is not None else (None if body is None else json.dumps(body)), headers=h)
        r = c.getresponse()
        got = r.read()
        c.close()
        try:
            return r.status, json.loads(got)
        except ValueError:
            return r.status, got

    def test_status_says_studio_is_here(self):
        self.assertEqual(self.req("GET", "/api/status")[1]["studio"], studio.VERSION)

    def test_its_page_files_and_nothing_else(self):
        for name in studio.FILES:
            with self.subTest(name=name):
                code, body = self.req("GET", "/studio/" + name)
                self.assertEqual(code, 200)
                self.assertGreater(len(body), 100)
        for path in ("/studio/studio_server.py", "/studio/../server.py", "/studio/web/shell.js", "/studio/", "/studio/%2e%2e/server.py"):
            with self.subTest(path=path):
                self.assertEqual(self.req("GET", path)[0], 404)

    def test_scenes_through_the_routes(self):
        code, r = self.req("POST", "/api/studio/scene", {"scene": a_scene()})
        self.assertEqual(code, 200)
        self.assertEqual(self.req("GET", "/api/studio/scenes")[1]["scenes"][0]["id"], r["id"])
        self.assertEqual(self.req("GET", f"/api/studio/scene?id={r['id']}")[1]["scene"]["name"], "Roselands at home")
        self.assertEqual(self.req("POST", "/api/studio/scene/delete", {"id": r["id"]})[0], 200)
        self.assertEqual(self.req("POST", "/api/studio/scene/restore", {"id": r["id"]})[0], 200)
        self.assertEqual(self.req("POST", "/api/studio/autosave", {"scene": a_scene()})[0], 200)
        self.assertEqual(self.req("GET", "/api/studio/autosave")[1]["scene"]["couple"], "hug")
        self.assertEqual(self.req("POST", "/api/studio/autosave", {"clear": True})[0], 200)
        # a big scene (64 posed Sims) fits, though it's bigger than the tracker's own limit for forms
        pose = {"q": [[0.1, 0.2, 0.3, 0.9]] * 120, "t": [[0.12345, 0.23456, 0.34567]] * 120}
        sims = [{"guid": f"{i:08x}", "name": f"Sim {i}", "place": {"x": i, "y": 0, "turn": 0}, "pose": pose} for i in range(64)]
        raw = json.dumps({"scene": a_scene(sims=sims, items=[])}).encode()
        self.assertGreater(len(raw), server.MAX_BODY)
        self.assertEqual(self.req("POST", "/api/studio/scene", raw=raw)[0], 200)

    def test_background_pictures(self):
        soi, eoi = bytes((0xFF, 0xD8, 0xFF, 0xE0)), bytes((0xFF, 0xD9))
        jpeg = soi + bytes(200) + eoi
        code, r = self.req('POST', '/api/studio/picture', {'data': base64.b64encode(jpeg).decode()})
        self.assertEqual(code, 200)
        self.assertRegex(r['id'], r'^[0-9a-f]{16}$')
        code, body = self.req('GET', f"/api/studio/picture?id={r['id']}")
        self.assertEqual((code, body), (200, jpeg))
        big = base64.b64encode(soi + bytes(3_000_000) + eoi).decode()
        for bad in ('not base64!', base64.b64encode(b'<svg onload=x>').decode(), base64.b64encode(b'PNG....').decode(), big[:3_900_000], 5, None):
            with self.subTest(bad=str(bad)[:30]):
                self.assertEqual(self.req('POST', '/api/studio/picture', {'data': bad})[0], 400)
        for pid in ('../tracker', '0' * 15, '0123456789abcdef'):
            with self.subTest(pid=pid):
                self.assertEqual(self.req('GET', f'/api/studio/picture?id={pid}')[0], 400)

    def test_extra_backgrounds_wait_for_the_game_files(self):
        self.assertEqual(self.req("GET", "/api/studio/extras"), (200, {"extras": None}))   # the test game has no 3D files

    def test_what_isnt_sent_by_its_page_is_refused(self):
        for path in studio.POST_ROUTES:
            for raw in (b"[1, 2]", b"not json", b'"text"', b'{"scene": {"v": 1, "sims": [{"guid": "x y"}]}}'):
                with self.subTest(path=path, raw=raw):
                    self.assertEqual(self.req("POST", path, raw=raw)[0], 400)
        self.assertEqual(self.req("GET", "/api/studio/scene?id=../../x")[0], 400)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)   # too big: refused before it's read
        c.putrequest("POST", "/api/studio/scene")
        for k, v in (("Host", f"127.0.0.1:{self.port}"), ("Content-Type", "application/json"), ("Content-Length", str(studio.MAX_BODY + 1))):
            c.putheader(k, v)
        c.endheaders()
        self.assertEqual(c.getresponse().status, 413)
        c.close()

    def test_another_website_is_refused(self):
        for path in studio.GET_ROUTES + ["/studio/shell.js"]:
            with self.subTest(path=path):
                self.assertEqual(self.req("GET", path, headers=CROSS_SITE)[0], 403)
        for path in studio.POST_ROUTES:
            with self.subTest(path=path):
                self.assertEqual(self.req("POST", path, {}, headers=CROSS_SITE)[0], 403)

    def test_switched_off_the_routes_dont_exist(self):
        server.STUDIO = None
        self.assertEqual(self.req("GET", "/api/studio/info")[0], 404)
        self.assertEqual(self.req("GET", "/studio/shell.js")[0], 404)
        self.assertIsNone(self.req("GET", "/api/status")[1]["studio"])


if __name__ == "__main__":
    unittest.main()
