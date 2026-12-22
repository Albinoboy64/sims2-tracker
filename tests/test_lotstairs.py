"""8.44: straight stairs in the Lot maker (studio/lotthings.py, STAIR_LINE): nine parts copied from a made-up bin lot
laid out as the game's own staircases are, the floor above left open over the steps, and the checker's own reading."""
import struct
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl
from test_lotthings import G, obj_record, state, template, with_objects

from studio import cc_check, dbpf_write
from studio import lotthings as lt
from studio import lotwalls as lw

STAIR = 0x7A0F0010
WALL, FLOOR = "2cd905d3", "8d5b8978"


def stair_part(oid, x, y, k, up, **kw):
    """One part's XMTO record as the game writes it: its offset from the lead and its storey at the end."""
    b = bytearray(state(oid, 100, x + k + 0.5, y + 0.5, 1, 4, level=up, xmto=True, **kw))
    struct.pack_into("<iii", b, len(b) - 26, 0, k, up)
    return bytes(b)


def stair_lot(version=173, leave_out=()):
    """A made-up bin lot with a staircase climbing +x, its lead (100) on (20, 22), or with parts missing."""
    objs = []
    line = [(0, 0)] + [p for p in lt.STAIR_LINE if p != (0, 0)]
    for n, (k, up) in enumerate(line):
        if n not in leave_out:
            objs.append((100 + n, 1, (lt.T_XMTO, stair_part(100 + n, 20, 22, k, up, version=version)),
                         obj_record(b"staircasestraightquaint", 20.5, 22.5, 0.0, lt.turn_quat(4)) if n == 0 else None, (20 + k, 22)))
    parts = with_objects(tl.built_template(), version, objs, [(STAIR, 1, b"Stairs")])
    at = next(n for n, p in enumerate(parts) if p[0] == lt.T_ARRAY and p[2] == 0xC)
    a = lw.read_array(parts[at][4])
    for level in range(1, 3 - a["levels"] + 1):   # (the made-up template has one storey: the upper parts' tiles)
        a["cells"] += [bytes(4)] * (a["w"] * a["h"])
        a["levels"] += 1
    for n, (k, up) in enumerate(line):
        if n not in leave_out and up:
            low, high = (20 + k) * a["h"] + 22, a["w"] * a["h"] + (20 + k) * a["h"] + 22
            have = struct.unpack_from("<%dI" % struct.unpack_from("<I", a["cells"][low])[0], a["cells"][low], 4)
            keep = [o for o in have if o != 100 + n]
            a["cells"][low] = struct.pack("<%dI" % (len(keep) + 1), len(keep), *keep)
            a["cells"][high] = struct.pack("<II", 1, 100 + n)
    parts[at] = parts[at][:4] + (lw.array_bytes(a),)
    return parts


def house(hole=(), extra=(), upstairs=True):
    """(a two-storey room 12-20 by 12-20, its floor upstairs left out over `hole`, more walls; its template)"""
    src = template()
    room = lw.room_walls(12, 12, 20, 20)
    storeys = (0, 1) if upstairs else (0,)
    walls = [(a, b, WALL, WALL, lev) for lev in storeys for a, b in room] + [(a, b, WALL, WALL, lev) for a, b, lev in extra]
    floors = {(x, y, lev): FLOOR for lev in storeys for x in range(12, 20) for y in range(12, 20) if not lev or (x, y) not in hole}
    return [tuple(r) for r in lw.built_lot(src, "Stairs", "", walls, floors)["resources"]], src


def stairs(x, y, direction, extra=(), hole=None):
    hole = lt.stair_spots(x, y, direction)["hole"] if hole is None else hole
    lot, src = house(hole, extra)
    return lt.place_things(lot, [{"src": stair_lot(), "lead": 100, "x": x, "y": y, "direction": direction, "level": 0}], True), src


def check(out, src):
    return cc_check.check_lot(dbpf_write.package_bytes(out), src)


class Offers(unittest.TestCase):
    def test_a_whole_staircase_is_offered(self):
        o = lt.offers(stair_lot(), True)[100]
        self.assertEqual((o["kind"], o["model"], o["direction"], len(o["ids"])), ("stairs", "staircasestraightquaint", 4, 9))
        self.assertEqual(sorted((dx, up) for (dx, _), up in zip(o["parts"], o["storeys"])), sorted(lt.STAIR_LINE))
        self.assertEqual(lt.offers(stair_lot(), False), {}, "only while whole sets are offered")

    def test_one_with_a_part_missing_isnt(self):
        for n in (3, 8):
            self.assertNotIn(100, lt.offers(stair_lot(leave_out=(n,)), True))


class Placed(unittest.TestCase):
    AT = ((14, 15, 4), (15, 14, 2), (18, 15, 0), (15, 18, 6))

    def test_every_way_round_passes_the_checker(self):
        for x, y, direction in self.AT:
            with self.subTest(direction=direction):
                out, src = stairs(x, y, direction)
                rep = check(out, src)
                self.assertTrue(rep.ok, rep.problems)
                self.assertEqual(sum(r["kind"] == "THING" for r in rep.resources), 10)   # (nine states, one object)

    def test_the_parts_are_laid_out_as_the_games(self):
        out, _ = stairs(15, 14, 2)
        by = lt._lot_records(out)
        om = lt.read_objm(by[(lt.T_OBJM, 1)])
        ids = [i for i, _ in om["pairs"] if (lt.T_XMTO, i) in by]
        self.assertEqual(ids, sorted(ids, reverse=True), "the lead last (r99)")
        got = set()
        for i in ids:
            d = by[(lt.T_XMTO, i)]
            y, x, level = struct.unpack_from("<ffi", d, 80)
            st = lt.read_state(d, om["version"])
            got.add((x, y, level))
            self.assertEqual(struct.unpack_from("<iii", d, len(d) - 26), (y - 14.5, x - 15.5, level - 1))
            self.assertEqual(lt.field(d, st, lt.F_ROOM), level, "the room of its own storey")
        self.assertEqual(got, {(15.5, 14.5 + k, 1 + up) for k, up in lt.STAIR_LINE})

    def test_refused_where_the_game_wouldnt_have_them(self):
        for why, kw in (("a floor over their steps", {"hole": ()}),
                        ("no floor upstairs at the top", {"hole": [(x, 15) for x in range(15, 19)]}),
                        ("a wall crosses them", {"extra": [((16, 15), (16, 16), 0)]}),
                        ("a wall crosses them", {"extra": [((18, 15), (18, 16), 1)]}),
                        ("no way off them at the top", {"extra": [((18, 15), (19, 15), 1), ((18, 16), (19, 16), 1), ((19, 15), (19, 16), 1)]}),
                        ("no way off them at the bottom", {"extra": [((13, 15), (14, 15), 0), ((13, 16), (14, 16), 0), ((13, 15), (13, 16), 0)]})):
            with self.subTest(why=why):
                with self.assertRaisesRegex(lt.Bad, why):
                    stairs(14, 15, 4, **kw)
        lot, _ = house(upstairs=False)
        with self.assertRaisesRegex(lt.Bad, "need a storey above"):
            lt.place_things(lot, [{"src": stair_lot(), "lead": 100, "x": 14, "y": 15, "direction": 4, "level": 0}], True)
        lot, _ = house([(15, 15), (16, 15), (17, 15)])
        twice = [{"src": stair_lot(), "lead": 100, "x": 14, "y": 15, "direction": 4, "level": 0}] * 2
        with self.assertRaisesRegex(lt.Bad, "another thing takes"):
            lt.place_things(lot, twice, True)


class Higher(unittest.TestCase):
    """(22 Dec 2026) up to three storeys above the ground, stairs from each to the next."""

    def test_four_storeys_with_stairs_between(self):
        for foundation in (None, "foundationbrick"):
            src = template()
            room, at = lw.room_walls(12, 12, 20, 20), ((14, 14, 4), (14, 17, 4), (14, 14, 4))
            holes = {(p, lev + 1) for lev, (x, y, d) in enumerate(at) for p in lt.stair_spots(x, y, d)["hole"]}
            walls = [(a, b, WALL, WALL, lev) for lev in range(4) for a, b in room]
            floors = {(x, y, lev): FLOOR for lev in range(4) for x in range(12, 20) for y in range(12, 20) if ((x, y), lev) not in holes}
            lot = lw.built_lot(src, "Tall", "", walls, floors, foundation=foundation)
            up = 1 if foundation else 0
            out = lt.place_things([tuple(r) for r in lot["resources"]],
                                  [{"src": stair_lot(), "lead": 100, "x": x, "y": y, "direction": d, "level": lev + up} for lev, (x, y, d) in enumerate(at)], True)
            rep = check(out, src)
            with self.subTest(foundation=foundation):
                self.assertTrue(rep.ok, rep.problems)
                self.assertEqual(sum(r["kind"] == "THING" for r in rep.resources), 30)
                self.assertEqual(lw.read_array(next(p[4] for p in out if p[0] == lt.T_ARRAY and p[2] == 0))["levels"], 5 + up)
                with self.assertRaisesRegex(lt.Bad, "need a storey above"):
                    lt.place_things([tuple(r) for r in lot["resources"]], [{"src": stair_lot(), "lead": 100, "x": 14, "y": 14, "direction": 4, "level": 3 + up}], True)


class Checked(unittest.TestCase):
    """The checker reads stairs itself, so a lot changed after it was built is refused."""

    def refused(self, change, says):
        out, src = stairs(14, 15, 4)
        out = [list(p) for p in out]
        change(out)
        rep = check([tuple(p) for p in out], src)
        self.assertFalse(rep.ok)
        self.assertRegex(rep.problems[0], says)

    def test_a_part_on_the_wrong_storey(self):
        def change(out):
            p = max((p for p in out if p[0] == lt.T_XMTO), key=lambda p: p[2])
            b = bytearray(p[4])
            struct.pack_into("<i", b, 88, 1)
            p[4] = bytes(b)
        self.refused(change, "isn't where its record says")

    def test_a_floor_put_back_over_the_steps(self):
        def change(out):
            p = next(p for p in out if p[0] == lt.T_ARRAY and p[2] == 0)
            a = lw.read_array(p[4])
            n = a["w"] * a["h"]
            a["cells"][n + 16 * a["h"] + 15] = a["cells"][n + 13 * a["h"] + 13]
            p[4] = lw.array_bytes(a)
        self.refused(change, "stairs aren't whole, clear of floors and walls")

    def test_a_wall_across_them(self):
        lot, src = house([(15, 15), (16, 15), (17, 15)], [((16, 15), (16, 16), 0)])
        real, lt.lotstairs.why_not = lt.lotstairs.why_not, lambda *a: ""
        try:
            out = lt.place_things(lot, [{"src": stair_lot(), "lead": 100, "x": 14, "y": 15, "direction": 4, "level": 0}], True)
        finally:
            lt.lotstairs.why_not = real
        rep = check(out, src)
        self.assertFalse(rep.ok)
        self.assertIn("stairs aren't whole", rep.problems[0])

    def test_group_stays_the_games(self):
        out, _ = stairs(14, 15, 4)
        self.assertEqual({p[1] for p in out if p[0] in lt.STATES}, {G})


if __name__ == "__main__":
    unittest.main()
