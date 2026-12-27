"""(Phase 6 stage 7) A real building on the Lot maker's grid (studio/building.py): lined up, laid on whole tiles,
on the smallest lot that takes it, with storeys and roofs proposed; the real OpenStreetMap samples from
tests/data/osm and made-up outlines. Nothing here touches the network."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

try:
    from studio import building, osm_outline
except ImportError:   # (a copy without Studio)
    building = None

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "osm")
SIZES = [{"kind": k, "width": w, "depth": d} for k in ("home", "community") for w in (20, 30, 40, 50, 60) for d in (20, 30, 40, 50, 60)]


def box(w, d, turn=0.0, at=(0.0, 0.0)):
    """A w by d m rectangle, turned `turn` degrees anticlockwise (as on a map), clockwise as OpenStreetMap's are."""
    a = math.radians(turn)
    pts = [(-w / 2, -d / 2), (-w / 2, d / 2), (w / 2, d / 2), (w / 2, -d / 2)]
    return [(at[0] + x * math.cos(a) - y * math.sin(a), at[1] + x * math.sin(a) + y * math.cos(a)) for x, y in pts]


def ell():
    """An L: 10 m along, 4 m deep, with a 4 by 4 m wing at the west end going north."""
    return [(0, 0), (0, 8), (4, 8), (4, 4), (10, 4), (10, 0)]


@unittest.skipIf(building is None, "Studio isn't part of this copy")
class OnTheGrid(unittest.TestCase):
    def test_a_square_house_lined_up(self):
        for turn in (0, 17, -30, 44):
            p = building.proposal({"outline": box(8, 6, turn), "kind": "house"}, SIZES, turn=0)
            self.assertEqual(sorted(p["across"]), [6, 8], turn)
            self.assertEqual(len(p["tiles"]), 48, turn)
            self.assertAlmostEqual(abs(p["lined_up"]) % 90, abs(turn) % 90, delta=0.2)
            self.assertGreater(p["match"], 0.99)

    def test_offgrid_outline_takes_the_best_offset(self):
        p = building.proposal({"outline": box(8, 6, 0, at=(0.37, 0.71)), "kind": "house"}, SIZES, turn=0)
        self.assertEqual((p["across"], len(p["tiles"])), ([8, 6], 48))

    def test_ell_and_its_turns(self):
        p0 = building.proposal({"outline": ell(), "kind": "house"}, SIZES, turn=0)
        self.assertEqual((p0["across"], len(p0["tiles"])), ([10, 8], 56))
        x0, y0 = p0["at"]
        tiles = {tuple(t) for t in p0["tiles"]}
        self.assertIn((x0, y0), tiles, "north is up: the wing at the top left")
        self.assertNotIn((x0 + 9, y0), tiles)
        self.assertIn((x0 + 9, y0 + 7), tiles)
        p1 = building.proposal({"outline": ell(), "kind": "house"}, SIZES, turn=1)
        self.assertEqual(p1["across"], [8, 10])
        x0, y0 = p1["at"]
        tiles = {tuple(t) for t in p1["tiles"]}
        self.assertIn((x0 + 7, y0), tiles, "a quarter turn clockwise: the wing at the top right")
        self.assertIn((x0, y0 + 9), tiles, "and the long side down the left")
        self.assertNotIn((x0 + 7, y0 + 9), tiles)

    def test_courtyard_left_open(self):
        hole = [(3, 3), (7, 3), (7, 7), (3, 7)]
        p = building.proposal({"outline": [(0, 0), (0, 10), (10, 10), (10, 0)], "holes": [hole], "kind": "yes"}, SIZES, turn=0)
        x0, y0 = p["at"]
        self.assertEqual(len(p["tiles"]), 100 - 16)
        self.assertNotIn([x0 + 5, y0 + 5], p["tiles"])

    def test_on_the_smallest_lot_back_from_the_street(self):
        p = building.proposal({"outline": box(8, 6), "kind": "house"}, SIZES, turn=0)
        self.assertEqual(p["template"], [20, 20], "2 tiles kept clear at the sides and back and 11 at the street: 16 by 7 (r25)")
        pw, pd = p["template"][1], p["template"][0]
        x0, y0 = p["at"]
        self.assertEqual(x0, 2 + (pw - 4 - 8) // 2, "centred along the street")
        self.assertEqual(y0 + 6, pd - 11 - 1, "as much front garden as there's room for, here 1 tile")
        self.assertTrue(all(2 <= x < pw - 2 and 2 <= y < pd - 11 for x, y in p["tiles"]))
        deep = building.proposal({"outline": box(8, 6), "kind": "house"}, [s for s in SIZES if s["width"] == 30], turn=0)
        self.assertEqual(deep["at"][1] + 6, 30 - 11 - 2, "2 tiles of front garden where there's room")
        wide = building.proposal({"outline": box(30, 6), "kind": "house"}, SIZES, turn=0)
        self.assertEqual(wide["template"], [20, 40], "on the plan the template's depth runs along the street")
        long_ = building.proposal({"outline": box(6, 30), "kind": "house"}, [{"kind": "home", "width": 30, "depth": 50}])
        self.assertEqual((long_["turn"], long_["across"]), (1, [30, 6]), "the turn that fits")
        long_ = building.proposal({"outline": box(6, 30), "kind": "house"}, SIZES + [{"kind": "home", "width": 44, "depth": 12}])
        self.assertEqual((long_["turn"], long_["template"]), (0, [44, 12]), "the turn that takes the smaller lot")
        self.assertEqual(building.proposal({"outline": box(6, 30), "kind": "house"}, SIZES)["turn"], 1)
        self.assertEqual(building.proposal({"outline": box(8, 8), "kind": "house"}, SIZES)["turn"], 0, "no turn on a tie")
        community = building.proposal({"outline": box(8, 6), "kind": "house"}, SIZES[:1] + [dict(s, kind="community") for s in SIZES], "community")
        self.assertEqual(community["template"], [20, 20])

    def test_on_flat_ground(self):
        b = {"outline": box(8, 6), "kind": "house"}
        free = building.proposal(b, SIZES, turn=0)
        x0, y0 = free["at"]
        sloped = {(x0, y0)}   # (its back left corner)
        moved = building.proposal(b, SIZES, turn=0, ground=lambda s: sloped if s["width"] == 20 and s["depth"] == 20 else set())
        self.assertEqual(moved["template"], [20, 20])
        self.assertFalse(sloped & {tuple(t) for t in moved["tiles"]}, "moved off the sloping tile")
        self.assertEqual(abs(moved["at"][0] - x0) + abs(moved["at"][1] - y0), 1, "to the nearest flat place")
        middle = building.proposal(b, SIZES, turn=0, ground=lambda s: {(x, 4) for x in range(20)} if s["width"] * s["depth"] == 400 else set())
        self.assertEqual(middle["template"], [30, 20], "no 8 by 6 place on 20 by 20 misses row 4")
        self.assertEqual(moved["sloping"], 0)
        everywhere = lambda s: {(x, y) for x in range(20) for y in range(20)} if s["width"] * s["depth"] == 400 else set()
        bigger = building.proposal(b, SIZES, turn=0, ground=everywhere)
        self.assertEqual((bigger["template"], bigger["sloping"]), ([30, 20], 0), "the next size up when there's no flat place")
        stuck = building.proposal(b, SIZES, turn=0, ground=lambda s: {(x, y) for x in range(60) for y in range(60)})
        self.assertEqual((stuck["template"], stuck["at"], stuck["sloping"]), ([20, 20], [x0, y0], 48), "said, where it would go")

    def test_storeys_and_roofs(self):
        one = building.proposal({"outline": box(8, 6), "kind": "house"}, SIZES)
        self.assertEqual((one["storeys"], one["roof"], one["roofs"]), (1, "gable", [[one["at"][0], one["at"][1], one["at"][0] + 7, one["at"][1] + 5]]))
        for tags, want in (({"levels": 3}, (2, "gable")), ({"height": 6.0}, (2, "gable")), ({"levels": 1, "height": 9.0}, (1, "gable")),
                           ({"roof": "hipped"}, (1, "hipped")), ({"roof": "pyramidal"}, (1, "hipped")), ({"roof": "flat"}, (1, "")),
                           ({"roof": "dome"}, (1, "gable")), ({"kind": "office"}, (1, "")), ({"kind": "office", "roof": "gabled"}, (1, "gable"))):
            p = building.proposal(dict({"outline": box(8, 6), "kind": "house"}, **tags), SIZES)
            self.assertEqual((p["storeys"], p["roof"]), want, tags)
            self.assertEqual(bool(p["roofs"]), bool(want[1]))
        ell_ = building.proposal({"outline": ell(), "kind": "house"}, SIZES, turn=0)
        covered = {(x, y) for r in ell_["roofs"] for x in range(r[0], r[2] + 1) for y in range(r[1], r[3] + 1)}
        self.assertEqual(covered, {tuple(t) for t in ell_["tiles"]}, "the L's two rectangles cover it")
        self.assertEqual(len(ell_["roofs"]), 2)

    def test_rectangles_only_where_they_fit(self):
        self.assertEqual(building.rectangles({(0, 0), (1, 0), (0, 1)}), [], "nothing 2 by 2")
        many = {(bx + i, j) for bx in range(0, 60, 3) for i in (0, 1) for j in (0, 1)}
        self.assertEqual(len(building.rectangles(many)), building.ROOFS_MOST)

    def test_room_size(self):
        """(r26) The game's rooms are about 1.5 times real ones: the outline is laid at the room size chosen."""
        got = {s: building.proposal({"outline": box(8, 6), "kind": "house"}, SIZES, turn=0, scale=s) for s in building.SCALES}
        self.assertEqual({s: (p["across"], p["template"]) for s, p in got.items()},
                         {1.0: ([8, 6], [20, 20]), 1.2: ([10, 7], [20, 20]), 1.5: ([12, 9], [30, 20]), 2.0: ([16, 12], [30, 20])})
        for bad in (1.3, 0, 3.0):
            with self.assertRaisesRegex(building.Bad, "room size"):
                building.proposal({"outline": box(8, 6), "kind": "house"}, SIZES, scale=bad)

    def test_refused(self):
        for b, why in (({"outline": box(1, 1)}, "too small"), ({"outline": box(60, 8)}, "biggest home lot in your game takes 56 by 47\\."),
                       ({"outline": [(0, 0), (1, 1)]}, "isn't one"), ({"outline": [(0, 0), (0, 1), (float("nan"), 1)]}, "isn't one"),
                       ({"outline": [(0, 0), (0, 9e9), (5, 5)]}, "isn't one"), ({"outline": box(8, 6), "holes": "x"}, "courtyards"),
                       ({"outline": box(8, 6), "holes": [[(0, 0)]]}, "courtyard"), ("x", "isn't one"),
                       ({"outline": [(True, 0), (0, 1), (1, 1)]}, "isn't one")):
            with self.assertRaisesRegex(building.Bad, why):
                building.proposal(b, SIZES)
        with self.assertRaisesRegex(building.Bad, "turn"):
            building.proposal({"outline": box(8, 6)}, SIZES, turn=4)
        with self.assertRaisesRegex(building.Bad, "biggest community lot in your game takes 0 by 0\\."):
            building.proposal({"outline": box(8, 6)}, [s for s in SIZES if s["kind"] == "home"], "community")

    def test_place_from_what_was_typed(self):
        for text, want in (("52.2022, 0.1334", (52.2022, 0.1334)), ("https://www.openstreetmap.org/#map=19/52.20218/0.13344", (52.20218, 0.13344)),
                           ("?mlat=-33.8568&mlon=151.2153#map=18", (-33.8568, 151.2153)), ("52.2 N", None), ("", None), (5, None),
                           ("99.5, 0.1", None), ("1.5, 200.5, 2.5", (1.5, 200.5) and None) or None):
            self.assertEqual(building.place_of(text), want, text)
        self.assertEqual(building.place_of("x" * 3000), None)


@unittest.skipIf(building is None, "Studio isn't part of this copy")
class RealBuildings(unittest.TestCase):
    def read(self, name, centre):
        with open(os.path.join(DATA, name), "rb") as f:
            return {b["id"]: b for b in osm_outline.outlines(f.read(), centre)}

    def test_houses_off_mill_road(self):
        found = self.read("real_cambridge_terraced.json", (52.20218, 0.13344))
        for bid, across in (("way/134557070", [10, 7]), ("way/134558493", [9, 8])):
            p = building.proposal(found[bid], SIZES)
            self.assertEqual(sorted(p["across"]), sorted(across), bid)
            self.assertGreater(p["match"], 0.9)
            self.assertEqual((p["storeys"], p["roof"]), (1, "gable"))
        flats = found["way/134555065"]   # Petersfield Mansions, 4 levels, too long for any lot
        with self.assertRaisesRegex(building.Bad, "biggest home lot"):
            building.proposal(flats, SIZES)

    def test_lodge_and_courtyard(self):
        found = self.read("real_cambridge_lodge_and_garage.json", (52.19950, 0.10967))
        pightle = building.proposal(found["way/121517487"], SIZES)
        self.assertEqual((pightle["storeys"], pightle["roof"]), (2, ""), "2 levels; a university building, no roof given")
        garage = building.proposal(found["way/160958920"], SIZES)
        self.assertEqual((garage["roof"], garage["template"]), ("gable", [20, 20]))
        court = self.read("real_cambridge_courtyard.json", (52.20755, 0.11904))["relation/2214089"]
        self.assertEqual((building.proposal(court, SIZES)["template"], building.proposal(court, SIZES)["across"]), ([60, 60], [53, 38]),
                         "53 by 38 m: on the biggest lot now its edges keep 2 tiles (r25)")
        with self.assertRaisesRegex(building.Bad, "biggest"):
            building.proposal(court, [s for s in SIZES if s["width"] < 60])


if __name__ == "__main__":
    unittest.main()
