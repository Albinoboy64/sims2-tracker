"""(Phase 6 stage 7) A phone's room scan (Apple RoomPlan's JSON) on the Lot maker's grid (studio/roomscan.py). Most
scans here are made up in RoomPlan's layout: a 4 by 3 m room, turned 20 degrees, with a door, a window, an opening
and a fridge. Three real ones are in tests/data/roomplan (see SOURCES.txt there)."""
import json
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

try:
    from studio import roomscan
except ImportError:   # (a copy without Studio)
    roomscan = None

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "roomplan")
SIZES = [{"kind": "home", "width": w, "depth": d} for w in (20, 30, 40) for d in (20, 30, 40)]


def part(x, z, length, angle, height=2.5, flat=False, story=0, turn=20.0, **more):
    """A surface or object as RoomPlan writes it: its middle at (x, z) in the room before it's turned `turn` degrees
    about the scan's start, its own x axis at `angle` degrees on the floor."""
    t = math.radians(turn)
    x, z = x * math.cos(t) - z * math.sin(t), x * math.sin(t) + z * math.cos(t)
    a = math.radians(angle + turn)
    cols = [[math.cos(a), 0, math.sin(a), 0], [0, 1, 0, 0], [-math.sin(a), 0, math.cos(a), 0], [x, height / 2, z, 1]]
    d = {"dimensions": [length, height, 0.1], "transform": [v for c in cols for v in c] if flat else cols,
         "identifier": "x", "confidence": {"high": {}}, "story": story}
    d.update(more)
    return d


def room(flat=False, **over):
    scan = {"identifier": "room", "version": 2, "story": 0,
            "walls": [part(2, 0, 4, 0, flat=flat), part(2, 3, 4, 180, flat=flat), part(0, 1.5, 3, 90, flat=flat), part(4, 1.5, 3, -90, flat=flat)],
            "doors": [part(1.5, 0, 0.9, 0, 2.0, flat=flat, category={"door": {"isOpen": False}})],
            "windows": [part(4, 1.5, 1.2, 90, 1.2, flat=flat)],
            "openings": [part(0, 2.5, 1.0, 90, 2.0, flat=flat)],
            "objects": [part(3.5, 2.5, 0.7, 0, 1.8, flat=flat, category={"refrigerator": {}})]}
    scan.update(over)
    return json.dumps(scan).encode()


@unittest.skipIf(roomscan is None, "Studio isn't part of this copy")
class RoomScan(unittest.TestCase):
    def test_a_scan_nested_far_too_deep(self):
        """Readiness review: a 10 MB file of [[[[... came out as Python's own error, not a plain message."""
        with self.assertRaises(roomscan.Bad):
            roomscan.read(b"[" * 200_000 + b"]" * 200_000)

    def test_a_room_on_the_grid(self):
        for flat in (False, True):
            got = roomscan.plan(roomscan.read(room(flat)))
            self.assertAlmostEqual(abs(got["lined_up"]), 20, delta=0.1)
            want = {(x, 0, "h") for x in range(4)} | {(x, 3, "h") for x in range(4)} | {(0, y, "v") for y in (0, 1)} | {(4, y, "v") for y in range(3)}
            self.assertEqual({tuple(w) for w in got["walls"]}, want, "walls on whole tiles; the opening left out (flat=%s)" % flat)
            self.assertEqual(got["doors"], [[1, 0, "h", 1]])
            self.assertEqual(got["windows"], [[4, 1, "v", 1]])
            self.assertEqual(got["objects"], [[3, 2, "fridge"]])
            self.assertEqual((got["across"], got["storeys"]), ([4, 3], 1))

    def test_storeys_and_a_structure(self):
        upstairs = [dict(p, story=1) for p in json.loads(room())["walls"]]
        two = json.loads(room())
        two["walls"] += upstairs
        got = roomscan.plan(roomscan.read(json.dumps({"rooms": [two]})))
        self.assertEqual((got["storeys"], len(got["walls"])), (2, 13), "the lowest storey, from a structure's rooms")
        self.assertEqual({tuple(w) for w in got["up"][0]["walls"]}, {(x, y, "h") for x in range(4) for y in (0, 3)} | {(x, y, "v") for x in (0, 4) for y in range(3)},
                         "and the one above it, over the same tiles, with no opening of its own")
        self.assertEqual((got["up"][0]["doors"], got["across"]), ([], [4, 3]))
        # a smaller storey above keeps its place over the ground floor, on a lot too
        small = json.loads(room())
        small["walls"] += [part(1, 0, 2, 0, story=1), part(1, 3, 2, 0, story=1), part(0, 1.5, 3, 90, story=1), part(2, 1.5, 3, 90, story=1)]
        small["windows"].append(part(1, 0, 1, 0, 1.2, story=1))
        up = roomscan.proposal(roomscan.read(json.dumps(small)), SIZES)
        x0, y0 = up["at"]
        self.assertEqual({w[0] - x0 for w in up["up"][0]["walls"]}, {0, 1, 2})
        self.assertEqual(len(up["up"][0]["windows"]), 1)
        self.assertNotIn("up", roomscan.plan(roomscan.read(room())))

    def test_on_a_lot(self):
        got = roomscan.proposal(roomscan.read(room()), SIZES)
        self.assertEqual(got["template"], [20, 20])
        x0, y0 = got["at"]
        self.assertIn([x0 + 1, y0, "h", 1], got["doors"])
        self.assertTrue(all(2 <= w[0] <= 18 and 2 <= w[1] <= 9 for w in got["walls"]), "2 tiles from the sides and back, 11 from the street")
        moved = roomscan.proposal(roomscan.read(room()), SIZES, ground=lambda s: {(x0, y0)} if s["width"] == 20 and s["depth"] == 20 else set())
        self.assertNotEqual(moved["at"], got["at"], "off sloping ground")

    def test_room_size(self):
        """(r26) A 4 by 3 m room at 1.5 tiles a metre is 6 by 4 tiles (4.5 rounds to even); at 2, its door is 2 wide."""
        got = {s: roomscan.proposal(roomscan.read(room()), SIZES, scale=s) for s in (1.0, 1.5, 2.0)}
        self.assertEqual([got[s]["across"] for s in (1.0, 1.5, 2.0)], [[4, 3], [6, 4], [8, 6]])
        self.assertEqual(got[2.0]["doors"][0][3], 2)
        with self.assertRaisesRegex(roomscan.Bad, "room size"):
            roomscan.plan(roomscan.read(room()), 1.7)

    def test_openings(self):
        """An opening leaves out every tile edge it spans, and one under half a metre (a real scan had 3 cm) none;
        a door listed by two rooms is one door."""
        top = {(x, 3, "h") for x in range(4)}
        for width, gone in ((2.0, {(1, 3, "h"), (2, 3, "h")}), (0.03, set()), (1.0, {(2, 3, "h")})):
            got = roomscan.plan(roomscan.read(room(openings=[part(2.5 if width == 1.0 else 2, 3, width, 180, 2.0)])))
            self.assertEqual(top - {tuple(w) for w in got["walls"]}, gone, "an opening %s m wide" % width)
        door = part(1.5, 0, 0.9, 0, 2.0, category={"door": {"isOpen": False}})
        self.assertEqual(roomscan.plan(roomscan.read(room(doors=[door, door, dict(door, dimensions=[1.8, 2.0, 0.1])])))["doors"], [[1, 0, "h", 2]])

    def test_real_scans(self):
        """Real scans from phones: a living room, a scan stopped after two walls, and Apple's 11 rooms of one house
        put together (they share one frame). iOS 17's extra fields are left alone."""
        def load(name):
            with open(os.path.join(DATA, name), "rb") as f:
                return roomscan.read(f.read())
        living = roomscan.plan(load("real_openplan3d_living_room.json"))
        self.assertEqual((living["across"], len(living["doors"]), len(living["windows"]), living["storeys"]), ([4, 4], 2, 2, 1))
        self.assertEqual(sorted(o[2] for o in living["objects"]), ["chair", "sofa", "storage", "table", "table"])
        self.assertTrue(all(0 <= o[0] < 4 and 0 <= o[1] < 4 for o in living["objects"]), "things inside, the sofa by the wall too")
        self.assertEqual(roomscan.proposal(load("real_openplan3d_living_room.json"), SIZES)["template"], [20, 20])
        two = roomscan.plan(load("real_heyday_two_walls.json"))
        self.assertEqual((len(two["walls"]), len(two["doors"])), (3, 1))
        house = load("real_apple_myhome_11_rooms.json")
        with open(os.path.join(DATA, "real_apple_myhome_11_rooms.json"), encoding="utf-8") as f:
            self.assertEqual(len(house["walls"]), sum(len(r["walls"]) for r in json.load(f)["rooms"]), "every room's walls")
        self.assertIn(0.03, [round(o["size"][0], 2) for o in house["openings"]])
        got = roomscan.plan(house)
        self.assertEqual((got["across"], len(got["doors"]), len(got["windows"]), len(got["objects"])), ([17, 19], 24, 11, 82))
        self.assertEqual(len({tuple(d[:3]) for d in got["doors"]}), len(got["doors"]), "each shared door once")
        self.assertEqual(roomscan.proposal(house, SIZES)["template"], [40, 30])

    def test_refused(self):
        for data, why in ((b"{", "isn't a room scan saved as JSON"), (b"[]", "can read"), (json.dumps({"walls": []}).encode(), "no walls"),
                          (room(walls="x"), "can read"), (room(walls=[{"dimensions": [1, 2], "transform": []}]), "no size"),
                          (room(walls=[{"dimensions": [1, 2, 3], "transform": [1, 2]}]), "no position"),
                          (room(walls=[part(500, 0, 4, 0)]), "further away or bigger"), (room(walls=[part(1, 0, float("inf"), 0)]), "numbers"),
                          (b"x" * (roomscan.MAX_BYTES + 1), "too big"), (room(objects=[part(1, 1, 1, 0)] * 501), "more objects"),
                          (room(walls=[part(1, 0, 0.3, 0)]), "shorter than half a metre")):
            with self.assertRaisesRegex(roomscan.Bad, why):
                roomscan.plan(roomscan.read(data))
        with self.assertRaisesRegex(roomscan.Bad, "biggest lot"):
            roomscan.proposal(roomscan.read(room(walls=[part(2, 0, 40, 0)])), SIZES)


if __name__ == "__main__":
    unittest.main()
