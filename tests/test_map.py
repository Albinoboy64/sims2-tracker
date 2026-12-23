"""v6.29: the neighborhood map, read from fake neighborhood files built like the game's (layouts worked
out on three saves and the game's 13 neighborhood templates; see hoodmap.py)."""
import base64
import http.client
import json
import os
import struct
import time
import zipfile

from helpers import TempCase, make_hood, package, wait_for

import hoodmap
import sims2data


def terrain_bytes(water=312.5, kind=b"Temperate"):
    """129 x 129 heights, 300 + x, so reversing x is easy to see."""
    head = struct.pack("<IIIIf", hoodmap.T_TERRAIN, 4, 128, 128, water) + struct.pack("<I", len(kind)) + kind
    block = struct.pack("<III", 0x6B943B43, 1, 8) + b"c2DArray" + struct.pack("<II", 129, 129)
    heights = struct.pack("<16641f", *[300.0 + (i % 129) for i in range(129 * 129)])
    return head + block + heights + struct.pack("<III", 0x6B943B43, 1, 8) + b"c2DArray" + struct.pack("<II", 129, 129) + bytes(16641)


def box(cx, cy, x0, y0, x1, y1, z=316.0):
    return b"\x02" + struct.pack("<7f", cx, cy, z, x0, y0, x1, y1)


def decor_bytes(extra=b""):
    trees = [box(100, 200, 97, 197, 103, 203) + b"\x08" + struct.pack("<fI", 0, 0x46),
             box(400, 400, 370, 370, 430, 430) + b"\x08" + struct.pack("<fI", 90, 0x47)]     # a clump of trees
    road = box(65, 725, 60, 720, 70, 730) + b"\x03" + bytes(80) + bytes(14)
    bridge = box(785, 570, 780, 560, 790, 580) + b"\x03" + bytes(80) + bytes(55)
    thing = box(500, 500, 480, 490, 520, 510) + b"\x08" + struct.pack("<fI", 0, 0)
    return (struct.pack("<I", 203) + struct.pack("<HI", 8, 2) + b"".join(trees) + struct.pack("<HI", 3, 1) + road
            + struct.pack("<HI", 3, 1) + bridge + struct.pack("<HI", 8, 1) + thing + extra)


def lot_bytes(name, x, y, w, d, rot, orient, typ=0, base=0, flags=0):
    """A lot record the way Apartment Life writes it (versions 0x12 and 0x0B)."""
    n, desc, tex = name.encode(), b"", b"Lot texture"
    return (struct.pack("<HHii", 0x12, 0x0B, w, d) + bytes([typ, 1 << rot, rot]) + struct.pack("<I", flags)
            + struct.pack("<I", len(n)) + n + struct.pack("<I", len(desc)) + desc + struct.pack("<i", 0)
            + struct.pack("<fI", 0.0, 0) + bytes(14) + struct.pack("<iifI", x, y, 316.0, 7) + bytes([orient])
            + struct.pack("<I", len(tex)) + tex + b"\x00" + struct.pack("<II", 0, base) + bytes(9) + struct.pack("<II", 0, 0))


def fami(lot, members, ver=0x4E):
    d = bytearray(0x10 + 20 + 4 * len(members))
    d[:4] = b"IMAF"
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<I", d, 0x0C, lot)
    o = 0x10   # before Open for Business (0x4F) there's no business lot
    struct.pack_into("<I", d, o + 16, len(members))
    for k, m in enumerate(members):
        struct.pack_into("<I", d, o + 20 + 4 * k, m)
    return bytes(d)


def sdsc(guid, ver=0x36):
    d = bytearray(sims2data.GUID_OFFSET[ver] + 8)
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<I", d, sims2data.GUID_OFFSET[ver], guid)
    return bytes(d)


def strings(*texts):
    d = bytearray(64) + struct.pack("<HH", 0xFFFD, len(texts))
    for t in texts:
        d += b"\x01" + t.encode() + b"\x00\x00"
    return bytes(d)


def hood_package(path, lots, fams=(), sims=()):
    res = [(hoodmap.T_TERRAIN, 1, 1, terrain_bytes(), False), (hoodmap.T_DECOR, 1, 1, decor_bytes(), True)]
    res += [(hoodmap.T_LOT_INFO, 1, inst, rec, False) for inst, rec in lots]
    res += [(hoodmap.T_FAMI, 1, fid, fami(lot, members), False) for fid, lot, members in fams]
    res += [(hoodmap.T_STR, 1, fid, strings(name), False) for fid, name in [(1, "Roth"), (2, "Wan")]]
    res += [(hoodmap.T_SDSC, 1, 100 + k, sdsc(g), False) for k, g in enumerate(sims)]
    return package(path, res)


class MapReadingTests(TempCase):
    def test_terrain_is_reversed_left_to_right(self):
        t = hoodmap.terrain(terrain_bytes())
        self.assertEqual((t["water"], t["kind"], t["size"]), (312.5, "Temperate", [129, 129]))
        raw = base64.b64decode(t["h"])
        first = t["lo"] + struct.unpack_from("<H", raw, 0)[0] * t["step"]
        self.assertAlmostEqual(first, 428.0, places=1)   # the file's last column comes first on the map

    def test_trees_roads_bridges_and_decorations(self):
        d = hoodmap.decorations(decor_bytes())
        self.assertEqual({k: len(v) for k, v in d.items()}, {"trees": 2, "things": 1, "roads": 1, "bridges": 1})
        self.assertEqual(d["trees"][0], [1180.0, 200.0, 6.0])        # x reversed: 1280 - 100
        self.assertEqual(d["trees"][1][2], 60.0)                      # a clump: drawn as several crowns
        self.assertEqual(d["roads"][0], [1210.0, 720.0, 1220.0, 730.0])
        self.assertEqual(d["bridges"][0], [490.0, 560.0, 500.0, 580.0])

    def test_an_unknown_section_keeps_what_was_read(self):
        d = hoodmap.decorations(decor_bytes(extra=struct.pack("<HI", 77, 5) + bytes(40)))
        self.assertEqual(len(d["roads"]), 1)

    def test_where_lots_sit(self):
        # road below the lot (side 1); the lot's road edge is its 3-wide front
        a = hoodmap._lot(lot_bytes("12 Sim Lane", 10, 20, 3, 2, rot=1, orient=1), 5)
        self.assertEqual((a["x"], a["y"], a["w"], a["h"], a["road"]), (128 - 13, 19, 3, 2, "bottom"))
        # road on the file's left (side 0), so on the map's right; front is the lot's 2-deep side
        b = hoodmap._lot(lot_bytes("Park", 40, 50, 4, 2, rot=0, orient=0, typ=1), 6)
        self.assertEqual((b["x"], b["y"], b["w"], b["h"], b["road"], b["kind"]), (128 - 45, 50, 4, 2, "right", "Community lot"))
        c = hoodmap._lot(lot_bytes("Flat 2", 40, 50, 3, 3, rot=0, orient=2, typ=9, base=6, flags=0x10), 9)
        self.assertEqual((c["base"], c["hidden"], c["kind"]), (6, True, "Apartment"))

    def test_read_map_is_cached_until_the_file_changes(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        path = hood_package(os.path.join(folder, f"{self.CODE}_Neighborhood.package"), [(5, lot_bytes("12 Sim Lane", 10, 20, 3, 2, 1, 1))])
        a = hoodmap.read_map(path)
        self.assertIs(hoodmap.read_map(path), a)
        os.utime(path, (time.time() + 5, time.time() + 5))
        b = hoodmap.read_map(path)
        self.assertIsNot(b, a)
        self.assertEqual([l["name"] for l in b["lots"]], ["12 Sim Lane"])

    def test_a_lot_picture(self):
        jpeg = b"\xff\xd8\xff\xe0" + b"lot" * 20
        p = sims2data.Package(package(os.path.join(self.tmp, "N001_Lot5.package"), [
            (hoodmap.T_IMG, 0xFFFFFFFF, 0x35CA0000, b"\0" * 8 + b"\xff\xd8\xff\xe0empty lot", False),
            (hoodmap.T_IMG, 0xFFFFFFFF, 0x35CA000D, b"\0" * 8 + jpeg, False)]))
        self.assertEqual(hoodmap.lot_picture(p), jpeg)   # the one with the roof on


class HistoryTests(TempCase):
    def states(self):
        return [{"stamp": 100, "lots": {"5": ["12 Sim Lane", 0]}, "homes": {"5": [1, "Roth", ["a", "b"]]}},
                {"stamp": 200, "lots": {"5": ["12 Sim Lane", 0]}, "homes": {}},
                {"stamp": 300, "lots": {"5": ["Rose Cottage", 0]}, "homes": {"5": [2, "Wan", ["c"]]}},
                {"stamp": 400, "lots": {"5": ["Rose Cottage", 0]}, "homes": {"5": [2, "Wan", ["c", "d"]]}}]

    def test_state_from_a_save(self):
        st = hoodmap.state_from_data({"lots": [{"id": 5, "name": "12 Sim Lane", "type": 0}],
                                      "families": [{"id": 1, "name": "Roth", "lot": 5, "household": True, "members": ["b", "a"]},
                                                   {"id": 0x7FF0, "name": "Townies", "lot": 0, "household": False, "members": ["z"]}]})
        self.assertEqual(st, {"lots": {"5": ["12 Sim Lane", 0]}, "homes": {"5": [1, "Roth", ["a", "b"]]}})

    def test_who_lived_there_and_when(self):
        p = hoodmap.periods(self.states(), 5)
        self.assertEqual([(x["name"], x["from"], x["to"], x["members"]) for x in p],
                         [("Roth", 100, 200, ["a", "b"]), ("Wan", 300, None, ["c", "d"])])
        self.assertEqual([(n["at"], n["name"]) for n in hoodmap.names_over_time(self.states(), 5)], [(100, "12 Sim Lane"), (300, "Rose Cottage")])

    def test_what_happened_while_they_lived_there(self):
        rows = [{"subject": "d", "stamp": 350, "field": "new", "old": "", "new": "Dee Wan"},
                {"subject": "d", "stamp": 360, "field": "age", "old": "Baby", "new": "Toddler"},
                {"subject": "a", "stamp": 150, "field": "partner", "old": "", "new": "Bea Roth"},
                {"subject": "a", "stamp": 250, "field": "dead", "old": "", "new": "Yes"}]   # after the Roths moved out
        sims = {"a": {"first": "Al", "last": "Roth"}, "d": {"first": "Dee", "last": "Wan", "age": "Toddler"}}
        story = hoodmap.lot_story(self.states(), 5, rows, sims)
        self.assertEqual([e["text"] for e in story["events"]], ["Al Roth: partner Bea Roth", "Dee Wan was born", "Dee Wan became a toddler"])
        self.assertEqual(hoodmap.age_at(rows[:2], 355, "Toddler"), "Baby")

    def test_not_what_happened_before_they_moved_in(self):
        """(112) Cy joined the Wans at 400 and Al left the Roths at 200: their other days aren't this lot's."""
        states = [{"stamp": 100, "lots": {}, "homes": {"5": [1, "Roth", ["a", "b"]]}},
                  {"stamp": 200, "lots": {}, "homes": {"5": [1, "Roth", ["b"]]}},
                  {"stamp": 400, "lots": {}, "homes": {"5": [1, "Roth", ["b", "c"]]}},
                  {"stamp": 500, "lots": {}, "homes": {"5": [1, "Roth", ["c"]]}}]
        rows = [{"subject": g, "stamp": t, "field": f, "old": "", "new": v} for g, t, f, v in
                (("a", 150, "career", "Law"), ("a", 250, "career", "Music"), ("c", 150, "career", "Science"),
                 ("c", 450, "level", "3"), ("b", 500, "dead", "Yes"))]
        sims = {g: {"first": g.upper(), "last": "Roth"} for g in "abc"}
        self.assertEqual([e["text"] for e in hoodmap.lot_story(states, 5, rows, sims)["events"]],
                         ["A Roth joined the Law career", "C Roth reached level 3", "B Roth died"])

    def test_state_from_a_backup(self):
        folder = os.path.join(self.tmp, "N001")
        os.makedirs(folder)
        hood_package(os.path.join(folder, "N001_Neighborhood.package"), [(5, lot_bytes("12 Sim Lane", 10, 20, 3, 2, 1, 1))],
                     fams=[(1, 5, [0xA1, 0xB2, 0xDEAD])], sims=[0xA1, 0xB2])
        zp = os.path.join(self.tmp, "backup.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.write(os.path.join(folder, "N001_Neighborhood.package"), "N001/N001_Neighborhood.package")
        st = hoodmap.state_from_backup(zp)
        self.assertEqual(st["homes"], {"5": [1, "Roth", ["000000a1", "000000b2"]]})   # a member with no Sim record is left out
        self.assertEqual(st["lots"], {"5": ["12 Sim Lane", 0]})

    def test_only_changes_are_kept(self):
        a = {"lots": {"5": ["x", 0]}, "homes": {}}
        b = {"lots": {"5": ["x", 0]}, "homes": {"5": [1, "Roth", ["a"]]}}
        self.assertTrue(self.store.add_map_state(self.home, 100, a, "save"))
        self.assertFalse(self.store.add_map_state(self.home, 200, a, "save"))
        self.assertTrue(self.store.add_map_state(self.home, 300, b, "save"))
        self.assertEqual([s["stamp"] for s in self.store.map_states(self.home)], [100, 300])
        self.store.copy_hood_data(self.home, "shelf~v1", until=150)   # a version made from an older backup
        self.assertEqual([s["stamp"] for s in self.store.map_states("shelf~v1")], [100])


class MapRouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()   # stopped when the test ends
        self.port = self.httpd.server_address[1]
        folder = make_hood(self.hoods_dir, self.CODE)
        hood_package(os.path.join(folder, f"{self.CODE}_Neighborhood.package"), [(5, lot_bytes("12 Sim Lane", 10, 20, 3, 2, 1, 1))])
        os.makedirs(os.path.join(folder, "Lots"), exist_ok=True)
        package(os.path.join(folder, "Lots", f"{self.CODE}_Lot5.package"),
                [(hoodmap.T_IMG, 0xFFFFFFFF, 0x35CA000D, b"\xff\xd8\xff\xe0picture", False)])
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test Valley", "sims": [], "rels": [],
                           "families": [{"id": 1, "name": "Roth", "lot": 5, "funds": 0, "household": True, "members": [], "area": "", "lot_saved": None}],
                           "lots": [{"id": 5, "name": "12 Sim Lane", "type": 0, "kind": "House", "desc": "", "area": ""}]})

    def req(self, method, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        data = r.read()
        c.close()
        try:
            return r.status, json.loads(data)
        except ValueError:
            return r.status, data

    def test_an_attached_area_always_gets_its_tab(self):
        """An area whose lots couldn't be read (an empty Downtown here) used to be left off the map altogether."""
        folder = os.path.join(self.hoods_dir, self.CODE)
        hood_package(os.path.join(folder, f"{self.CODE}_Downtown.package"), [])
        hood_package(os.path.join(folder, f"{self.CODE}_University001.package"), [(7, lot_bytes("Dorm One", 10, 20, 3, 2, 2, 1))])
        code, body = self.req("GET", f"/api/hood/{self.home}/map")
        self.assertEqual(code, 200, body)
        self.assertEqual([(a["key"], a["kind"]) for a in body["areas"]], [("main", "main"), ("Downtown", "downtown"), ("University001", "university")])
        code, area = self.req("GET", f"/api/hood/{self.home}/map/Downtown.json")
        self.assertEqual((code, area["lots"]), (200, []), "its land and roads are drawn, with no lots")
        code, area = self.req("GET", f"/api/hood/{self.home}/map/University001.json")
        self.assertEqual([l["name"] for l in area["lots"]], ["Dorm One"])

    def test_the_map_and_its_history(self):
        code, body = self.req("GET", f"/api/hood/{self.home}/map")
        self.assertEqual(code, 200, body)
        self.assertEqual([a["key"] for a in body["areas"]], ["main"])
        self.assertEqual(body["states"][-1]["homes"], {"5": [1, "Roth", []]})
        code, area = self.req("GET", f"/api/hood/{self.home}/map/main.json")
        self.assertEqual((code, [l["name"] for l in area["lots"]], len(area["roads"])), (200, ["12 Sim Lane"], 1))

    def test_a_backup_where_nobody_moved_is_read_only_once(self):
        """v6.46: a backup that adds no step to the time slider used to be read again on every refresh."""
        import savebackup
        folder = savebackup.folder_for(self.data, self.home)
        os.makedirs(folder, exist_ok=True)
        with zipfile.ZipFile(os.path.join(folder, "Test Valley 2026-01-01 10.00.zip"), "w") as z:
            z.write(os.path.join(self.hoods_dir, self.CODE, f"{self.CODE}_Neighborhood.package"), f"{self.CODE}/{self.CODE}_Neighborhood.package")
        same = hoodmap.state_from_backup(os.path.join(folder, "Test Valley 2026-01-01 10.00.zip"))
        self.store.add_map_state(self.home, time.mktime((2025, 6, 1, 0, 0, 0, 0, 0, -1)), same, "save")   # nobody moved since
        before = len(self.store.map_states(self.home))
        self.assertTrue(self.req("GET", f"/api/hood/{self.home}/map")[1]["importing"])
        wait_for(lambda: not self.httpd.app.map_jobs, "the import")
        body = self.req("GET", f"/api/hood/{self.home}/map")[1]
        self.assertFalse(body["importing"], "the same backup was read again")
        self.assertEqual(len(self.store.map_states(self.home)), before, "nobody moved, so no new step: the case that used to loop")

    def test_bad_map_requests(self):
        self.assertEqual(self.req("GET", f"/api/hood/{self.home}/map/nope.json")[0], 404)
        self.assertEqual(self.req("GET", f"/api/hood/{self.home}/map/..%2Fx.json")[0], 404)
        self.assertEqual(self.req("GET", "/api/hood/9~X001/map")[0], 404)
        self.assertEqual(self.req("GET", f"/api/hood/{self.home}/lot/5.jpg?from=..%2F..%2Fsecret.zip")[0], 404)

    def test_a_lot_picture_and_story(self):
        code, img = self.req("GET", f"/api/hood/{self.home}/lot/5.jpg")
        self.assertEqual((code, img[:3]), (200, b"\xff\xd8\xff"))
        self.assertEqual(self.req("GET", f"/api/hood/{self.home}/lot/6.jpg")[0], 404)
        code, pics = self.req("GET", f"/api/hood/{self.home}/lot/5/pictures")
        self.assertEqual([p["from"] for p in pics["pictures"]], ["now"])
        code, story = self.req("GET", f"/api/hood/{self.home}/lot/5/story")
        self.assertEqual((code, [p["name"] for p in story["periods"]]), (200, ["Roth"]))

    def test_a_lot_of_a_neighbourhood_whose_folder_has_gone(self):
        """(audit 20 Dec) with the folder gone and a backup kept, the pictures list failed with an error and
        the picture was looked for relative to wherever the tracker started."""
        import savebackup
        folder = savebackup.folder_for(self.data, self.home)
        os.makedirs(folder, exist_ok=True)
        with zipfile.ZipFile(os.path.join(folder, "Test Valley 2026-01-01 10.00.zip"), "w") as z:
            z.write(os.path.join(self.hoods_dir, self.CODE, f"{self.CODE}_Neighborhood.package"), f"{self.CODE}/{self.CODE}_Neighborhood.package")
        real = self.httpd.app.watcher.hood_path
        self.httpd.app.watcher.hood_path = lambda hood: None
        try:
            self.assertEqual(self.req("GET", f"/api/hood/{self.home}/lot/5/pictures"), (200, {"pictures": []}))
            self.assertEqual(self.req("GET", f"/api/hood/{self.home}/lot/5.jpg")[0], 404)
        finally:
            self.httpd.app.watcher.hood_path = real


if __name__ == "__main__":
    import unittest
    unittest.main()
