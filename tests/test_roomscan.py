"""(Phase 6 stage 7) A phone's room scan (Apple RoomPlan's JSON) on the Lot maker's grid (studio/roomscan.py). The
scans here are made up in RoomPlan's layout: a 4 by 3 m room, turned 20 degrees, with a door, a window, an opening
and a fridge; no real scan from a phone yet."""
import json
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

try:
    from studio import roomscan
except ImportError:   # (a copy without Studio)
    roomscan = None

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
        self.assertEqual((got["storeys"], len(got["walls"])), (2, 13), "the lowest storey only, from a structure's rooms")

    def test_on_a_lot(self):
        got = roomscan.proposal(roomscan.read(room()), SIZES)
        self.assertEqual(got["template"], [30, 30])
        x0, y0 = got["at"]
        self.assertIn([x0 + 1, y0, "h", 1], got["doors"])
        self.assertTrue(all(10 <= w[0] <= 20 and 10 <= w[1] <= 20 for w in got["walls"]))
        moved = roomscan.proposal(roomscan.read(room()), SIZES, ground=lambda s: {(x0, y0)} if s["width"] == 30 and s["depth"] == 30 else set())
        self.assertNotEqual(moved["at"], got["at"], "off sloping ground")

    def test_refused(self):
        for data, why in ((b"{", "isn't a room scan saved as JSON"), (b"[]", "knows"), (json.dumps({"walls": []}).encode(), "no walls"),
                          (room(walls="x"), "knows"), (room(walls=[{"dimensions": [1, 2], "transform": []}]), "no size"),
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
