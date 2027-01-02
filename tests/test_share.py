"""Sharing from Studio (end-of-work plan, phase 4.3) and Studio's work kept safe (4.4): the shared file's format and
reader (studio/share.py) and what goes in and comes out (studio/sharing.py). The reader refuses damaged and hostile
files plainly; kept photos and clips of real people go only when ticked; a friend's file adds only what isn't there,
with new IDs where needed; made items travel as recipes; Export all and the daily copy carry Studio's work."""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)
from test_studio import a_scene, paint_png  # noqa: E402
import madefiles  # noqa: E402

try:
    from studio import share, sharing, studio_server, videoedit
except ImportError:   # (a copy without Studio)
    share = None

JPEG = b"\xff\xd8\xff\xe0" + b"picture" * 40 + b"\xff\xd9"
MP4 = b"\0\0\0\x18ftypisom" + b"\0" * 12 + b"\0\0\0\x10moov" + b"\0" * 8
SIM = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}


def zip_of(entries, manifest=None, **kw):
    """A zip in memory: entries [(name, bytes)], then manifest.json (a made-up one matching the entries by default)."""
    if manifest is None:
        manifest = {"format": share.FORMAT, "version": 1, "kind": kw.get("kind", "scene"), "title": "T",
                    "files": {n: [len(b), hashlib.sha256(b).hexdigest()] for n, b in entries}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in entries:
            z.writestr(n, b)
        if manifest is not False:
            z.writestr("manifest.json", manifest if isinstance(manifest, bytes) else json.dumps(manifest))
    return buf.getvalue()


@unittest.skipUnless(share, "the studio folder isn't here")
class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def put(self, raw, name="x.s2tshare"):
        p = os.path.join(self.tmp, name)
        with open(p, "wb") as f:
            f.write(raw)
        return p

    def refused(self, raw, why):
        with self.assertRaisesRegex(share.ShareError, why):
            share.open_shared(self.put(raw)).close()

    def test_round_trip(self):
        p = os.path.join(self.tmp, "a.s2tshare")
        got = share.write(p, "scene", "Beach day", "7.92", [("scenes/0123456789abcdef.json", b'{"a":1}'),
                                                             ("pictures/1111111111111111.jpg", JPEG)],
                          needs=[{"what": "custom skin", "name": "abc"}], left_out=["x"], counts={"scenes": 1})
        self.assertEqual(got["files"], 2)
        with share.open_shared(p) as s:
            self.assertEqual(s.kind, "scene")
            self.assertEqual(s.manifest["title"], "Beach day")
            self.assertEqual(s.manifest["made_with"], "7.92")
            self.assertEqual(s.json("scenes/0123456789abcdef.json"), {"a": 1})
            self.assertEqual(s.data("pictures/1111111111111111.jpg"), JPEG)
            self.assertEqual(s.manifest["needs"], [{"what": "custom skin", "name": "abc"}])
            dest = os.path.join(self.tmp, "copy.jpg")
            s.copy_to("pictures/1111111111111111.jpg", dest)
            with open(dest, "rb") as f:
                self.assertEqual(f.read(), JPEG)
        self.assertEqual([n for n in os.listdir(self.tmp) if n.endswith(".part")], [])

    def test_only_a_chosen_bottom_needs_the_newer_version(self):
        """806: 8.63 and older called a scene with a chosen bottom damaged; now they say it's from a newer tracker."""
        for scene, want in ((b'{"sims":[{"wear":{"outfit":"a","bottom":"1c050000:0001"}}]}', 2), (b'{"sims":[{"wear":{"outfit":"a","bottom":""}}]}', 1), (b'{"a":1}', 1)):
            p = os.path.join(self.tmp, "w%d.s2tshare" % len(scene))
            share.write(p, "scene", "x", "8.68", [("scenes/0123456789abcdef.json", scene)])
            with share.open_shared(p) as s:
                self.assertEqual(s.manifest["version"], want)

    def test_only_a_face_past_the_old_ends_needs_the_newest_version(self):
        """N4: 9.14 and older refuse a slider past 1.5, and a scene's face past 1, as damage: such a file says it's from a newer tracker."""
        for name, body, want in (("photosims.json", {"a": {"fit": {"uumodnoselongshort": 1.5}}}, 1), ("photosims.json", {"a": {"fit": {"uumodnoselongshort": -1.6}}}, 3),
                                 ("scenes/0123456789abcdef.json", {"sims": [{"face": {"jaw": 1}}]}, 1), ("scenes/0123456789abcdef.json", {"sims": [{"face": {"jaw": 1.4}}]}, 3)):
            with self.subTest(name=name, want=want):
                self.assertEqual(share.needs_version(json.dumps(body).encode()), want)
        self.assertEqual(share.needs_version(b"[" * 200000), 1)   # (never a crash; what reads it refuses it)

    def test_writer_refuses_what_a_kind_doesnt_hold(self):
        p = os.path.join(self.tmp, "b.s2tshare")
        for name in ("../x.json", "scenes/x.json", "kept.json", "manifest.json", "edits/0123456789abcdef/project.json"):
            with self.assertRaises(share.ShareError, msg=name):
                share.write(p, "photo", "t", "v", [(name, b"{}")])
        self.assertFalse(os.path.exists(p))
        self.assertEqual(os.listdir(self.tmp), [])

    def test_a_share_named_like_a_device(self):
        self.assertEqual(share.file_name("Con"), "Studio share Con.s2tshare")
        self.assertEqual(share.file_name("Beach day!"), "Beach day.s2tshare")

    def test_a_device_name_inside(self):
        """Readiness review: edits/<id>/made/LPT1.mp4 was accepted, and Windows takes that name for a printer."""
        vid = "d" * 16
        for name in ("LPT1", "con", "AUX "):
            self.refused(zip_of([("edits/%s/made/%s.mp4" % (vid, name), MP4)], kind="video"), "isn't Studio's")

    def test_not_a_share(self):
        self.refused(b"hello there, this isn't a zip file at all", "isn't a file shared")
        self.refused(b"", "isn't a file shared")
        self.refused(zip_of([("photosims.json", b"[]")], manifest=False), "no list")
        self.refused(zip_of([], manifest={"format": "something else", "version": 1}), "isn't a file shared")

    def test_newer_version(self):
        self.refused(zip_of([], manifest={"format": share.FORMAT, "version": share.VERSION + 1, "kind": "scene", "files": {}}), "newer Sims 2 Tracker")

    def test_hostile_names(self):
        for name in ("../evil.txt", "C:/evil.txt", "scenes/../../evil.json", "/etc/passwd", "scenes\\0123456789abcdef.json",
                     "pictures/x.jpg", "scenes/0123456789abcdef.json/", "evil.exe"):
            self.refused(zip_of([(name, b"{}")]), "isn't Studio's|damaged")

    def test_list_must_match(self):
        entries = [("photosims.json", b"[]")]
        man = {"format": share.FORMAT, "version": 1, "kind": "photo", "files": {}}
        self.refused(zip_of(entries, man), "doesn't match")
        man["files"] = {"photosims.json": [2, hashlib.sha256(b"[]").hexdigest()], "pictures/1111111111111111.jpg": [1, "0" * 64]}
        self.refused(zip_of(entries, man), "doesn't match")

    def test_kind_limits_contents(self):
        self.refused(zip_of([("scenes/0123456789abcdef.json", b"{}")], kind="photo"), "holds something")

    def test_changed_contents(self):
        man = {"format": share.FORMAT, "version": 1, "kind": "photo", "files": {"photosims.json": [2, hashlib.sha256(b"{}").hexdigest()]}}
        self.refused(zip_of([("photosims.json", b"[]")], man), "isn't what it says")
        man["files"]["photosims.json"] = [3, hashlib.sha256(b"[]").hexdigest()]
        self.refused(zip_of([("photosims.json", b"[]")], man), "size its list says")

    def test_twice_and_locked(self):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # (the zip library warns about the name twice: that's the damage)
            raw = zip_of([("photosims.json", b"[]"), ("photosims.json", b"[]")], kind="photo")
        self.refused(raw, "there twice|doesn't match")
        b = bytearray(zip_of([("photosims.json", b"[]")], kind="photo"))
        i = b.find(b"PK\x01\x02")   # (the central record's flag: "encrypted")
        b[i + 8] |= 1
        self.refused(bytes(b), "password")

    def test_size_limits(self):
        big = b"\0" * (share.limit_of("sounds.json") + 1)
        self.refused(zip_of([("sounds.json", big)]), "bigger than a shared file allows")
        with mock.patch.object(share, "MAX_ENTRIES", 3):
            self.refused(zip_of([("scenes/%016x.json" % i, b"{}") for i in range(4)]), "more parts")
        with mock.patch.object(share, "MAX_FILE", 100):
            self.refused(zip_of([("photosims.json", b"[" + b" " * 500 + b"]")], kind="photo"), "bigger than a shared file can be")

    def test_bomb(self):
        self.refused(zip_of([("photosims.json", b" " * 3_000_000 + b"[]")], kind="photo"), "unpacks far too big")

    def test_packed_media_that_unpacks_far_bigger(self):
        """Readiness review: a "video" of zeros packed 1000 to 1 was let in, and an 8 MB file could fill a disk with 8 GB.
        The tracker stores pictures, sounds and video as they are, so these can't unpack much bigger than they are."""
        import random
        r = random.Random(1)
        filler = (bytes(r.getrandbits(8) for _ in range(1000)) + b"\0" * 49_000) * 60   # (packs about 45 to 1)
        pic = b"\xff\xd8\xff\xe0" + filler
        self.refused(zip_of([("pictures/%s.jpg" % ("a" * 16), pic)], kind="photo"), "unpacks far too big")
        mp4 = b"\0\0\0\x18ftypisom" + filler
        self.refused(zip_of([("videos/%s.mp4" % ("b" * 16), mp4)]), "unpacks far too big")

    def test_cut_short(self):
        raw = zip_of([("photosims.json", b"[]")], kind="photo")
        for n in (30, len(raw) // 2, len(raw) - 10):
            self.refused(raw[:n], "damaged|isn't a file shared")

    def test_bad_manifest(self):
        self.refused(zip_of([], manifest=b"{not json"), "can't be read")
        self.refused(zip_of([], manifest=b"NaN"), "can't be read|isn't a file")
        self.refused(zip_of([], manifest={"format": share.FORMAT, "version": 1, "kind": "rocket", "files": {}}), "doesn't know")
        self.refused(zip_of([], manifest={"format": share.FORMAT, "version": True, "kind": "scene", "files": {}}), "no version")

    def test_incoming_pieces(self):
        inc = share.Incoming(self.tmp)
        t = inc.start(10)
        self.assertEqual(inc.add(t, 0, b"12345"), 5)
        with self.assertRaisesRegex(share.ShareError, "out of order"):
            inc.add(t, 2, b"x")
        with self.assertRaisesRegex(share.ShareError, "isn't one being opened"):
            inc.add("../../x", 0, b"x")
        with self.assertRaisesRegex(share.ShareError, "bigger"):
            inc.start(share.MAX_FILE + 1)
        with mock.patch.object(share, "MAX_FILE", 8):
            with self.assertRaisesRegex(share.ShareError, "bigger"):
                inc.add(t, 5, b"6789")
        inc.drop(t)
        with self.assertRaises(share.ShareError):
            inc.path(t)


@unittest.skipUnless(share, "the studio folder isn't here")
class SharingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.data = os.path.join(self.tmp, "mine")
        self.sc = studio_server.Scenes(self.data)
        self.pic = self.sc.save_picture(__import__("base64").b64encode(JPEG).decode())["id"]
        self.pid = self.sc.save_photo_sim(dict(SIM, photo=self.pic))["id"]
        sims = a_scene()["sims"] + [{"guid": self.pid, "name": "Dolma", "photo": self.pid, "place": {"x": 1, "y": 1, "turn": 0}}]
        self.sid = self.sc.save(a_scene(sims=sims, lot={"id": 12, "name": "Sim Lane"}))["id"]

    def make(self, kind, ids, include=(), made=()):
        plan = sharing.plan_for(self.sc, self.data, kind, ids, list(made))
        got = sharing.make_file(plan, include, os.path.join(self.tmp, "out", kind + str(len(include))), "7.92")
        return plan, got

    def friend(self, name="friend"):
        d = os.path.join(self.tmp, name)
        return d, studio_server.Scenes(d)

    def open_into(self, path, sc, data, hood="2~N002"):
        with share.open_shared(path) as s:
            sharing.check_contents(s)
            prev = sharing.preview(s)
            return prev, sharing.add_to_studio(s, sc, data, hood)

    def test_photo_without_its_photo(self):
        plan, got = self.make("photo", [self.pid])
        self.assertEqual([p["key"] for p in plan.summary()["private"]], ["photo:" + self.pid])
        with share.open_shared(got["path"]) as s:
            self.assertNotIn("pictures/%s.jpg" % self.pic, s.files)
            rows = s.json("photosims.json")
            self.assertNotIn("photo", rows[0])
            self.assertNotIn("photos", rows[0])
            self.assertEqual(rows[0]["name"], "Dolma")
        self.assertIn("Dolma's kept photo", got["left_out"][0])

    def test_a_photo_sims_made_hair_and_clothes_are_listed_as_needed(self):
        """(917) A made hairstyle is worn by its own key, which nothing listed; one of the game's isn't anything a friend lacks."""
        made, top = "1c050000:8000abcd", "1c050000:80001234"
        pid = self.sc.save_photo_sim(dict(SIM, style=made, sname="Dolma's hair", outfit=top, bottom="2c17b74a:00000005"))["id"]
        _, got = self.make("photo", [pid])
        with share.open_shared(got["path"]) as s:
            self.assertEqual(s.manifest["needs"], [{"what": "custom hairstyle", "name": made}, {"what": "custom outfit", "name": top}])
            lacks = sharing.preview(s, lambda k: k == top)["missing"]
            self.assertEqual(len(lacks), 1, lacks)
            self.assertIn("custom hairstyle", lacks[0])
            self.assertEqual(sharing.preview(s, lambda k: True)["missing"], [])

    def test_photo_with_its_photo_when_ticked(self):
        _, got = self.make("photo", [self.pid], include=["photo:" + self.pid])
        with share.open_shared(got["path"]) as s:
            self.assertIn("pictures/%s.jpg" % self.pic, s.files)
            self.assertEqual(s.json("photosims.json")[0]["photo"], self.pic)

    def test_nothing_personal_in_a_scene(self):
        _, got = self.make("scene", [self.sid])
        with share.open_shared(got["path"]) as s:
            doc = s.json("scenes/%s.json" % self.sid)["scene"]
            raw = json.dumps(s.manifest) + json.dumps(doc)
        self.assertEqual(doc["hood"], "")
        self.assertIsNone(doc["lot"])
        self.assertTrue(all(r["hood"] == "" for r in doc["sims"]))
        for bad in (self.data, os.path.basename(self.tmp), "1~N001", os.environ.get("USERNAME", "\0")):
            self.assertNotIn(bad, raw)
        self.assertTrue(any("Sim Lane" in x for x in got["left_out"]))
        self.assertTrue(any("Arthur Roseland" in x for x in got["left_out"]))

    def test_a_scene_on_a_lot_being_made(self):
        """(Phase 6) a lot from the Lot maker is the player's own work: it goes with the scene, and isn't listed as left out."""
        made = {"kind": "home", "width": 30, "depth": 30, "name": "Mine", "description": "", "key": "m1abc",
                "plan": {"walls": [[12, 12, 13, 12, "2cd905d3", "2cd905d3"]], "floors": [], "roofs": [], "roof": ""}}
        sid = self.sc.save(a_scene(lot={"made": made, "name": "Mine", "where": "front", "turn": 0}))["id"]
        _, got = self.make("scene", [sid])
        with share.open_shared(got["path"]) as s:
            doc = s.json("scenes/%s.json" % sid)["scene"]
        self.assertEqual(doc["lot"]["made"], made)
        self.assertFalse(any("Mine" in x for x in got["left_out"]))

    def test_scene_opened_by_a_friend(self):
        _, got = self.make("scene", [self.sid], include=["photo:" + self.pid])
        data, sc = self.friend()
        prev, added = self.open_into(got["path"], sc, data)
        self.assertEqual(prev["kind"], "scene")
        self.assertTrue(any("Arthur Roseland" in x for x in prev["missing"]))
        self.assertIn("1 made Sim", added["added"])
        self.assertIn("1 scene", added["added"])
        listed = sc.list()
        self.assertEqual(listed[0]["hood"], "2~N002")
        self.assertEqual(sc.photo_sims()["sims"][0]["photo"], self.pic)
        self.assertTrue(os.path.isfile(os.path.join(sc.root, "pictures", self.pic + ".jpg")))
        # opened again: nothing new
        _, again = self.open_into(got["path"], sc, data)
        self.assertEqual(again["added"], [])
        self.assertEqual(len(sc.list()), 1)

    def test_a_copied_sims_own_face_and_outfits(self):
        """N2, N3: the face kept beyond the sliders goes with them as a file of its own, 9.14 and older are told to update, and a friend's copy reads the same."""
        import zlib
        from ts2gen import lxnr
        raw = lxnr.build(5, [3], {3: [(0.01, 0.0, 0.0), (0.1, 0.2, 0.0), (0.0, 0.002, 0.0), (0.3, 0.4, 0.0)]})
        sid = studio_server.save_shape(self.sc, raw)
        wears = {"formal": ["0000000a:0000000b", ""], "athletic": ["1c050000:ff000001", "1c050000:ff000002"]}
        pid = self.sc.save_photo_sim(dict(SIM, name="Mortimer", v=2, shape=sid, wears=wears))["id"]
        plan, got = self.make("photo", [pid])
        self.assertEqual([(x["what"], x["name"]) for x in plan.needs], [("custom outfit", "1c050000:ff000001"), ("custom bottom", "1c050000:ff000002")])
        with share.open_shared(got["path"]) as s:
            self.assertEqual((s.manifest["version"], s.names("shapes/")), (3, ["shapes/%s.face" % sid]))
        data, sc = self.friend()
        prev, _ = self.open_into(got["path"], sc, data)
        self.assertEqual([x for x in prev["missing"] if "face" in x], [])
        theirs = sc.photo_sims()["sims"][0]
        self.assertEqual((theirs["shape"], theirs["wears"]), (sid, wears))
        with open(os.path.join(sc.root, "shapes", sid + ".face"), "rb") as f:
            self.assertEqual(zlib.decompress(f.read()), raw)
        row = json.dumps([dict(SIM, id="1" * 16, v=2, shape=sid)]).encode()
        with share.open_shared(self.write("bad.s2tshare", zip_of([("photosims.json", row), ("shapes/%s.face" % sid, zlib.compress(raw[:-8]))], kind="photo"))) as s, \
                self.assertRaisesRegex(share.ShareError, "damaged"):
            sharing.check_contents(s)
        with share.open_shared(self.write("none.s2tshare", zip_of([("photosims.json", row)], kind="photo"))) as s:   # (left out by hand: the sliders' nearest, and it's said)
            sharing.check_contents(s)
            self.assertTrue([x for x in sharing.preview(s)["missing"] if "own face shape" in x])
        # its file gone here: said before sending, and they go with the sliders' nearest
        os.remove(os.path.join(self.sc.root, "shapes", sid + ".face"))
        os.remove(os.path.join(sc.root, "shapes", sid + ".face"))
        studio_server._SHAPES_READ.clear()
        plan, got = self.make("photo", [pid], include=())
        self.assertTrue([x for x in plan.left_out if "own face shape" in x])
        with share.open_shared(got["path"]) as s:
            self.assertEqual(s.names("shapes/"), [])
            self.assertNotIn("shape", s.json("photosims.json")[0])

    def write(self, name, raw):
        p = os.path.join(self.tmp, name)
        with open(p, "wb") as f:
            f.write(raw)
        return p

    def test_taken_ids_get_new_ones(self):
        _, got = self.make("scene", [self.sid])
        data, sc = self.friend()
        other = sc.save_photo_sim(dict(SIM, name="Someone else"), None)["id"]
        rows = sc._photo_file()
        rows[0]["id"] = self.pid   # (the friend has a different photo Sim under the same ID)
        studio_server.safefile.write_json(os.path.join(sc.root, "photosims.json"), rows)
        self.assertNotEqual(other, self.pid)
        _, added = self.open_into(got["path"], sc, data)
        sims = sc.photo_sims()["sims"]
        self.assertEqual(len(sims), 2)
        mine = next(x for x in sims if x["name"] == "Someone else")
        theirs = next(x for x in sims if x["name"] == "Dolma")
        self.assertEqual(mine["id"], self.pid)
        self.assertNotEqual(theirs["id"], self.pid)
        doc = sc.get(sc.list()[0]["id"])["scene"]
        photo = [r for r in doc["sims"] if r.get("photo")]
        self.assertEqual(photo[0]["photo"], theirs["id"])
        self.assertEqual(photo[0]["guid"], theirs["id"])

    def test_video_without_own_files(self):
        eds = videoedit.Edits(self.sc.root)
        vid = eds.save(None, videoedit.blank("The week"))["id"]
        media = os.path.join(eds.root, vid, "media")
        for m, raw in (("aaaaaaaaaaaaaaaa.mp4", MP4), ("bbbbbbbbbbbbbbbb.mp4", MP4), ("cccccccccccccccc.jpg", JPEG)):
            with open(os.path.join(media, m), "wb") as f:
                f.write(raw)
        clip = lambda i, kind, m: {"id": "c000000%d" % i, "kind": kind, "m": m, "name": "", "len": 4, "in": 0, "out": 4}
        p = dict(videoedit.blank("The week"), clips=[clip(1, "scene", "aaaaaaaaaaaaaaaa.mp4"), clip(2, "vid", "bbbbbbbbbbbbbbbb.mp4"),
                                                     clip(3, "pic", "cccccccccccccccc.jpg")])
        eds.save(vid, p)
        plan, got = self.make("video", [vid])
        self.assertEqual(sorted(x["key"] for x in plan.summary()["private"]), ["pic", "vid"])
        with share.open_shared(got["path"]) as s:
            proj = s.json("edits/%s/project.json" % vid)
            self.assertEqual([c["kind"] for c in proj["clips"]], ["scene"])
            self.assertNotIn("edits/%s/media/bbbbbbbbbbbbbbbb.mp4" % vid, s.files)
        _, got = self.make("video", [vid], include=["vid", "pic"])
        data, sc = self.friend()
        _, added = self.open_into(got["path"], sc, data)
        self.assertIn("1 video", added["added"])
        theirs = videoedit.Edits(sc.root).list()
        self.assertEqual(theirs[0]["clips"], 3)

    def test_made_items_go_as_recipes(self):
        sha = "ab" * 32
        made = [{"file": "Sims 2 Tracker Red hair.package", "sha256": sha, "what": "the hair recolour “Red”", "kind": "recolour", "state": "saved"},
                {"file": "Old.package", "sha256": "cd" * 32, "what": "an old one", "kind": "recolour", "state": "saved"}]
        sharing.keep_recipe(self.data, sha, {"kind": "hair", "key": "0000000a:0000000b", "recipe": "#aa3300", "name": "Red", "small": True})
        plan, got = self.make("made", [], made=made)
        self.assertTrue(any("before 7.92" in x for x in got["left_out"]))
        with share.open_shared(got["path"]) as s:
            self.assertEqual(sorted(s.files), ["made/recipes.json"])
            r = s.json("made/recipes.json")
        self.assertEqual(r[0]["recipe"], "#aa3300")
        data, sc = self.friend()
        prev, added = self.open_into(got["path"], sc, data)
        self.assertEqual(prev["made_items"], 1)
        self.assertEqual(added["made"], 1)
        waiting = sharing.shared_made(sc)
        self.assertEqual(waiting[0]["recipe"]["key"], "0000000a:0000000b")
        self.assertEqual(sharing.add_shared_made(sc, [waiting[0]["recipe"]], "again"), 0)   # (the same recipe isn't listed twice)

    def test_share_request_finds_made_items_in_each_games_record(self):
        for game, rows in (("A", [{"file": "Red.package", "sha256": "ab" * 32, "kind": "recolour"},
                                  {"file": "Gone.package", "sha256": "cd" * 32, "kind": "recolour", "undone": True}]),
                           ("B", [{"file": "Blue.package", "sha256": "ef" * 32, "kind": "recolour"}])):
            rec = madefiles.record_path(self.data, os.path.join(self.tmp, game))   # where MadeFolder keeps each game's record
            os.makedirs(os.path.dirname(rec), exist_ok=True)
            with open(rec, "w") as f:
                json.dump({"made": rows}, f)
        got = studio_server._share_made_rows(None, self.sc, {"made": ["Red.package", "Blue.package", "Gone.package"]})
        self.assertEqual(sorted(r["file"] for r in got), ["Blue.package", "Red.package"])
        h = mock.Mock()   # from Make for the game: only the record of that neighbourhood's game
        h.watcher.hood_path.return_value = os.path.join(self.tmp, "B", "Neighborhoods", "N001")
        got = studio_server._share_made_rows(h, self.sc, {"made": ["Red.package", "Blue.package"], "hood": "1~N001"})
        self.assertEqual([r["file"] for r in got], ["Blue.package"])
        self.assertEqual(studio_server._share_made_rows(None, self.sc, {"made": []}), [])

    def test_made_item_with_a_picture_needs_a_tick(self):
        import base64
        layer = "data:image/png;base64," + base64.b64encode(paint_png(8, 8)).decode()
        sha = "ef" * 32
        sharing.keep_recipe(self.data, sha, {"kind": "clothes", "key": "0000000a:0000000c", "small": True, "name": "Me",
                                             "recipe": {"textures": [{"style": "even", "colour": "#112233", "layer": layer}]}})
        made = [{"file": "x.package", "sha256": sha, "what": "a top", "kind": "recolour", "state": "saved"}]
        plan, got = self.make("made", [], made=made)
        with share.open_shared(got["path"]) as s:
            self.assertEqual(s.json("made/recipes.json"), [])
        _, got = self.make("made", [], made=made, include=["made_pictures"])
        with share.open_shared(got["path"]) as s:
            self.assertEqual(len(s.json("made/recipes.json")), 1)

    def test_no_room_adds_nothing(self):
        """Readiness review: a shared file was written in without a check of the disk space, so it could take the last
        1 GB The Sims 2 needs to save."""
        _, got = self.make("scene", [self.sid], include=["photo:" + self.pid])
        data, sc = self.friend()
        with mock.patch("savebackup.free_space", return_value=500_000_000):
            with self.assertRaisesRegex(sharing.NoRoom, "enough free disk space"):
                self.open_into(got["path"], sc, data)
        self.assertEqual(sc._photo_file(strict=True), [])
        self.assertFalse(os.path.exists(os.path.join(sc.root, "pictures")))
        with mock.patch("savebackup.free_space", return_value=500_000_000):
            with self.assertRaisesRegex(share.ShareError, "enough free disk space"):
                share.Incoming(sc.root).start(1000)

    def test_a_file_that_cant_all_go_in_adds_none_of_it(self):
        """Readiness review: the photo Sims and pictures were written before the scene count was checked, so a file
        refused for "too many scenes" had already added half of itself."""
        _, got = self.make("scene", [self.sid], include=["photo:" + self.pid])
        data, sc = self.friend()
        sc.save(a_scene())
        with mock.patch.object(studio_server, "MAX_SCENES", 1):
            with self.assertRaisesRegex(share.ShareError, "more than 1 saved scenes"):
                self.open_into(got["path"], sc, data)
        self.assertEqual(sc._photo_file(strict=True), [])
        self.assertFalse(os.path.exists(os.path.join(sc.root, "pictures", self.pic + ".jpg")))

    def test_a_full_list_of_sounds_or_friends_items_refuses_rather_than_drops(self):
        """(audit 20 Dec) opening a file with sounds or made items cut the list at its most, dropping the player's own
        oldest sounds (and items from friends) without a word."""
        import base64
        data, sc = self.friend()
        mine = sc.save_sound(base64.b64encode(b"RIFF\0\0\0\0WAVEmine" + bytes(8)).decode(), "Mine")["id"]

        class Shared:
            def __init__(self, docs):
                self.docs = docs
                self.files = {n: (10, None) for n in docs}

            def json(self, name, default=None):
                return self.docs.get(name, default)

            def names(self, prefix):
                return [n for n in self.files if n.startswith(prefix)]
        theirs = Shared({"sounds.json": [{"id": "e" * 16, "name": "Theirs", "ext": "wav"}], "sounds/%s.wav" % ("e" * 16): b""})
        with mock.patch.object(studio_server.Scenes, "MAX_SOUNDS", 1):
            with self.assertRaisesRegex(share.ShareError, "more than 1 of your own sounds"):
                sharing._room_for(theirs, sc, data)
        self.assertEqual([x["id"] for x in sc.sounds()["sounds"]], [mine])
        sharing._room_for(theirs, sc, data)   # (room for it)
        recipe = {"kind": "hair", "key": "0000000a:0000000b", "recipe": "#aa3300", "name": "Red", "small": True}
        sharing.add_shared_made(sc, [dict(recipe, name="Blue", recipe="#0033aa")], "a friend")
        theirs = Shared({"made/recipes.json": [recipe]})
        with mock.patch.object(sharing, "MAX_SHARED_MADE", 1):
            with self.assertRaisesRegex(share.ShareError, "more than 1 made items from friends"):
                sharing._room_for(theirs, sc, data)
        self.assertEqual([x["recipe"]["name"] for x in sharing.shared_made(sc)], ["Blue"])

    def test_a_music_video_part_is_read_before_it_goes_in(self):
        """Readiness review: a music video's parts were copied in unread, past the checks the editor's own saves have."""
        mid = "c" * 16
        for part, ok in ((b'{"pose":[1,2,3]}', True), (b"not json at all", False), (b'{"x":' * 20 + b"1" + b"}" * 20, False),
                         (b'{"bad key!":1}', False)):
            entries = [("musicvideos/%s/project.json" % mid, b'{"song":"x"}'), ("musicvideos/%s/parts/0-0.json" % mid, part)]
            path = os.path.join(self.tmp, "mv.s2tshare")
            with open(path, "wb") as f:
                f.write(zip_of(entries, kind="all"))
            with share.open_shared(path) as s:
                if ok:
                    self.assertTrue(sharing.check_contents(s))
                else:
                    with self.assertRaises(share.ShareError, msg=part[:20]):
                        sharing.check_contents(s)

    def test_a_planted_picture_is_replaced_by_the_real_one(self):
        """Readiness review: pictures are named by their content, and one already there was reused without a look, so
        other bytes put under a name (from a shared file) stood in for the real picture added later."""
        data, sc = self.friend()
        os.makedirs(os.path.join(sc.root, "pictures"))
        planted = os.path.join(sc.root, "pictures", self.pic + ".jpg")
        with open(planted, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0 something else \xff\xd9")
        self.assertEqual(sc.save_picture(__import__("base64").b64encode(JPEG).decode())["id"], self.pic)
        with open(planted, "rb") as f:
            self.assertEqual(f.read(), JPEG)

    def test_a_lot_shared(self):
        """(Phase 6 extra) a lot from the Lot maker as a shared file: only the lot, with its words; opened by a friend it
        joins their Lots you're making, under a new ID where theirs is taken by a different lot, and not twice; a lot
        that isn't what the Lot maker writes is refused; Export all carries the lots too."""
        lot = {"kind": "home", "width": 30, "depth": 40, "name": "Maple Corner", "description": "Quiet.",
               "plan": {"walls": [[12, 12, 13, 12, "2cd905d3", "2cd905d3"], [13, 12, 14, 12, "2cd905d3", "2cd905d3"]], "floors": [],
                        "roofs": [], "roof": "", "things": [["Base/00000001/31", 12, 11, 4, 0]]}}
        store = studio_server.LotPlans(self.data)
        pid = store.keep(lot)["id"]
        plan, got = self.make("lot", [pid])
        self.assertEqual((plan.title, plan.summary()["lines"]), ("Maple Corner", ["The lot “Maple Corner”: a home lot of 40 by 30 tiles, 2 walls, 1 door, window and thing"]))
        with share.open_shared(got["path"]) as s:
            self.assertEqual((s.kind, sorted(s.files)), ("lot", ["lotplans/%s.json" % pid]))
        data, sc = self.friend()
        theirs = studio_server.LotPlans(data)
        os.makedirs(theirs.dir)
        other = dict(lot, name="Theirs")
        studio_server.safefile.write_json(theirs._path(pid), {"saved": 1, "lot": other})   # (the same ID, a different lot)
        prev, added = self.open_into(got["path"], sc, data)
        self.assertEqual((prev["kind"], prev["adds"]), ("lot", ["The lot “Maple Corner”: a home lot of 40 by 30 tiles, 2 walls, 1 door, window and thing, for the Lot maker"]))
        self.assertIn("uses your chosen walls and floors instead", prev["missing"][0])
        self.assertEqual(added["added"], ["1 lot, in the Lot maker's Lots you're making"])
        self.assertEqual(sorted(r["name"] for r in theirs.list()), ["Maple Corner", "Theirs"])
        self.assertEqual(theirs.get(pid)["lot"]["name"], "Theirs", "theirs kept as it was")
        _, again = self.open_into(got["path"], sc, data)
        self.assertEqual((again["added"], len(theirs.list())), ([], 2), "not added twice")
        # (a lot the Lot maker wouldn't write is refused before anything is added)
        bad = json.dumps({"saved": 1, "lot": dict(lot, width=99)}).encode()
        path = os.path.join(self.tmp, "bad.s2tshare")
        with open(path, "wb") as f:
            f.write(zip_of([("lotplans/%s.json" % ("0" * 16), bad)], kind="lot"))
        with share.open_shared(path) as s, self.assertRaisesRegex(share.ShareError, "isn't one the Lot maker can open"):
            sharing.check_contents(s)
        with self.assertRaisesRegex(share.ShareError, "choose one lot"):
            self.make("lot", [])
        with self.assertRaisesRegex(share.ShareError, "isn't there any more"):
            self.make("lot", ["1" * 16])
        # (Export all: the lots go too)
        plan = sharing.plan_all(self.sc, self.data)
        self.assertIn("lotplans/%s.json" % pid, plan.entries)
        self.assertIn("1 lot from the Lot maker", plan.lines)

    def test_export_all_and_back(self):
        sharing.keep_recipe(self.data, "ab" * 32, {"kind": "hair", "key": "0000000a:0000000b", "recipe": "#aa3300", "name": "Red", "small": True})
        rec = madefiles.record_path(self.data, os.path.join(self.tmp, "game"))   # where MadeFolder keeps it
        os.makedirs(os.path.dirname(rec), exist_ok=True)
        with open(rec, "w") as f:
            json.dump({"made": [{"file": "x.package", "kind": "recolour"}]}, f)
        self.sc.save_pose({"name": "Wave", "bones": ["a", "b"], "pose": {"q": [[0, 0, 0, 1]] * 2, "t": [[0, 0, 0]] * 2}}) if hasattr(self.sc, "save_pose") else None
        plan = sharing.plan_all(self.sc, self.data)
        got = sharing.make_file(plan, ["media"], os.path.join(self.tmp, "out"), "7.92")
        with share.open_shared(got["path"]) as s:
            names = set(s.files)
        self.assertIn("photosims.json", names)
        self.assertIn("scenes/%s.json" % self.sid, names)
        self.assertIn("pictures/%s.jpg" % self.pic, names)
        self.assertIn("made/manifest.json", names)
        self.assertIn("made/recipes.json", names)
        with share.open_shared(got["path"]) as s:
            self.assertEqual([r["file"] for r in s.json("made/manifest.json")["made"]], ["x.package"])
        # a move to another PC: everything back, the scene in its own neighbourhood as it was
        data, sc = self.friend("newpc")
        _, added = self.open_into(got["path"], sc, data)
        self.assertEqual(sc.list()[0]["hood"], "1~N001")
        self.assertEqual(sc.photo_sims()["sims"][0]["photo"], self.pic)
        self.assertTrue(os.path.isfile(os.path.join(sc.root, "pictures", self.pic + ".jpg")))
        self.assertEqual(len(sharing.shared_made(sc)), 1)
        self.assertTrue(os.listdir(os.path.join(sc.root, "imported")))

    def test_export_all_without_media(self):
        plan = sharing.plan_all(self.sc, self.data)
        got = sharing.make_file(plan, [], os.path.join(self.tmp, "out"), "7.92")
        with share.open_shared(got["path"]) as s:
            self.assertFalse(any(n.startswith("pictures/") for n in s.files))

    def test_daily_copy(self):
        folder = os.path.join(self.data, "backups")
        first = sharing.daily_copy(self.sc, self.data, folder, "auto", "7.92")
        self.assertTrue(first and os.path.isfile(first))
        self.assertIsNone(sharing.daily_copy(self.sc, self.data, folder, "auto", "7.92"))   # (once a day)
        for d in ("2026-01-01", "2026-01-02", "2026-11-30"):   # (older copies thinned as the data copies are)
            shutil.copy(first, os.path.join(folder, "studio-%s.s2tshare" % d))
        os.remove(first)
        sharing.daily_copy(self.sc, self.data, folder, 3, "7.92")
        left = sorted(f for f in os.listdir(folder) if f.startswith("studio-"))
        self.assertEqual(len(left), 3)
        with share.open_shared(os.path.join(folder, left[-1])) as s:
            self.assertEqual(s.kind, "all")
            self.assertIn("pictures/%s.jpg" % self.pic, s.files)   # (a photo is small: kept; video files aren't)

    def test_a_scene_survives_an_update(self):
        """What a newer tracker reads: the same Studio folder, through the same lists (nothing moves on an update)."""
        before = self.sc.list()
        again = studio_server.Scenes(self.data)
        self.assertEqual(again.list(), before)
        self.assertEqual(again.photo_sims(), self.sc.photo_sims())


if __name__ == "__main__":
    unittest.main()
