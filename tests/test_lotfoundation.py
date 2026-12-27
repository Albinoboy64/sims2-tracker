"""8.45: a made house on a foundation (studio/lotfoundation.py) and its porch steps (studio/lotsteps.py), copied from a made-up
bin lot laid out as the game's own flights are, and the checker's own reading of both."""
import os
import struct
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl
from test_lotthings import G, bin_lot, obj_record, state, template, with_objects

from studio import cc_check, dbpf_write, lots
from studio import lotfoundation as lf
from studio import lotsteps as ls
from studio import lotthings as lt
from studio import lotwalls as lw

WALL, SIDES, FLOOR = "2cd905d3", "ace48517", "8d5b8978"
RAIL_IDS = {"left": 100, "right": 110}


def groups(rows):
    return bytes(64) + struct.pack("<II", 2, len(rows)) + b"".join(struct.pack("<II%dH" % len(g), i, len(g), *g) for i, g in rows)


def flight(rail, x, y, direction, version, first):
    """A flight's seven objects as with_objects takes them, its step tile at (x, y)."""
    m, out = ls.RAILS[rail].encode(), []
    ids = list(range(first, first + 7))
    chain = {0: (ids[1], -1), 1: (ids[2], ids[0]), 2: (ids[3], ids[1]), 3: (-1, ids[2])}
    for k, (guid, _, _, level, turned) in enumerate(ls.PIECES):
        px, py, pz = ls._place(x, y, direction, k, 0.0)
        nxt, back = chain.get(k, (0, 0))
        facing = (direction + turned) % 8
        s = state(ids[k], ids[k], px, py, 1 + [ls.GUID_TOP, ls.GUID_STEP, ls.GUID_END, ls.GUID_LANDING, ls.GUID_OPENING].index(guid), facing,
                  level=level, version=version, xmto=k == 0, extra=((lt.F_NEXT, nxt), (lt.F_BACK, back)))
        model = (m + b"top", m, m, m + b"end", b"", b"", b"")[k]
        out.append((ids[k], 1 + [ls.GUID_TOP, ls.GUID_STEP, ls.GUID_END, ls.GUID_LANDING, ls.GUID_OPENING].index(guid),
                    (lt.T_XMTO if k == 0 else lt.T_XOBJ, s), obj_record(model, px, py, pz, lt.turn_quat(facing)), ls._tile((px, py))))
    return out, ids


def steps_lot(version=171, rails=("left", "right"), wake=(4, 0, 0, 4, 0, 0, 0)):
    """A made-up bin lot with a flight of deck steps for each rail. wake: when each piece's script next runs, after 1,000."""
    objs, rows = [], []
    for n, rail in enumerate(rails):
        o, ids = flight(rail, 20, 20 + 3 * n, 4, version, RAIL_IDS[rail])
        objs += o
        rows.append((n, ids))
    defs = [(g, i + 1, b"Steps") for i, g in enumerate((ls.GUID_TOP, ls.GUID_STEP, ls.GUID_END, ls.GUID_LANDING, ls.GUID_OPENING))]
    parts = with_objects(tl.built_template(), version, objs, defs) + [(lt.T_OBJM, G, 2, 0, groups(rows))]
    at = next(n for n, p in enumerate(parts) if p[0] == lt.T_OBJM and p[2] == 1)
    om = lt.read_objm(parts[at][4])
    for _, ids in rows:
        for i, more in zip(ids, wake):
            om["table"][i - 1] = 0x30000 | 1000 + more
    parts[at] = parts[at][:4] + (lt.objm_bytes(om),)
    return parts


GROUND = 0.1875


def plain(version=171):
    """The made lot's template on ground a step above 0, with a dead flight's group left in it as the game's own have."""
    parts = template(version)
    at = next(n for n, p in enumerate(parts) if p[0] == lt.T_ARRAY and p[2] == 1)
    a = lw.read_array(parts[at][4])
    a["cells"] = [struct.pack("<f", struct.unpack("<f", c)[0] + GROUND) for c in a["cells"]]
    parts[at] = parts[at][:4] + (lw.array_bytes(a),)
    return parts + [(lt.T_OBJM, G, 2, 0, groups([(0, [137, 138, 139, 140, 141, 142, 143])]))]


def house(porch=(20, 14, 22, 18), flat=(), upstairs=False, foundation=lf.BRICK, bare=(), over=(), path=()):
    """(a raised room 14-20 by 12-20 with a porch, as built_lot's lot; its template)"""
    src = plain()
    walls = [(a, b, WALL, WALL, lev) for lev in range(1 + upstairs) for a, b in lw.room_walls(14, 12, 20, 20)]
    floors = {(x, y, lev): FLOOR for lev in range(1 + upstairs) for x in range(14, 20) for y in range(12, 20) if (x, y) not in bare}
    floors.update({(x, y, 0): FLOOR for x in range(porch[0], porch[2]) for y in range(porch[1], porch[3])})
    floors.update({(x, y, 1): FLOOR for x, y in over})
    floors.update({(x, y, 0): FLOOR for x, y in path})
    return lw.built_lot(src, "Raised", "", walls, floors, flat=flat, foundation=foundation), src


def with_steps(x, y, direction, porch, **kw):
    lot, src = house(porch, [p for f in ls.set_tiles(x, y, direction) for p in f[1:]], **kw)
    rows = ls.find(steps_lot(), {})
    sets = [dict({k: (steps_lot(), v) for k, v in rows.items()}, x=x, y=y, direction=direction)]
    return ls.place_steps([tuple(r) for r in lot["resources"]], sets, lot["raised"]), src


def check(res, src):
    return cc_check.check_lot(dbpf_write.package_bytes(res), src)


def array(res, inst):
    return lw.read_array(next(p[4] for p in res if p[0] == lt.T_ARRAY and p[2] == inst))


class Raised(unittest.TestCase):
    def test_what_is_raised(self):
        rooms = [[1 if 2 <= x < 5 and 2 <= y < 5 else 0 for y in range(10)] for x in range(10)]
        got = lf.raised_tiles(rooms, {(5, 3), (6, 3), (8, 3), (5, 5)})   # (a porch; one beyond a gap; one only corner to corner)
        self.assertEqual(got, {(x, y) for x in range(2, 5) for y in range(2, 5)} | {(5, 3), (6, 3)})

    def test_the_house_stands_a_level_up(self):
        for upstairs in (False, True):
            for sides in (lf.BRICK, SIDES):
                with self.subTest(upstairs=upstairs, sides=sides):
                    lot, src = house(upstairs=upstairs, foundation=sides)
                    res = [tuple(r) for r in lot["resources"]]
                    rep = check(res, src)
                    self.assertTrue(rep.ok, rep.problems)
                    self.assertEqual(len(lot["raised"]), 6 * 8 + 2 * 4)
                    floors, heights = array(res, 0), array(res, 1)
                    n = floors["w"] * floors["h"]
                    at = lambda x, y: x * floors["h"] + y
                    self.assertEqual(floors["cells"][at(15, 14)], bytes(8), "nothing on the ground under it")
                    self.assertNotEqual(floors["cells"][n + at(15, 14)], bytes(8))
                    z = lambda lev, x, y: struct.unpack("<f", heights["cells"][lt._cell(heights, lev, x, y)])[0]
                    self.assertAlmostEqual(z(1, 15, 14) - z(0, 15, 14), lf.RISE)
                    self.assertAlmostEqual(z(1, 35, 25) - z(0, 35, 25), lw.STOREY)

    def test_a_path_stays_on_the_ground(self):
        lot, src = house(path=[(24, 15), (25, 15)])
        self.assertNotIn((24, 15), lot["raised"])
        self.assertTrue(check([tuple(r) for r in lot["resources"]], src).ok)

    def test_a_lot_without_one_is_as_before(self):
        lot, _ = house(foundation=None)
        self.assertFalse(lot.get("raised"))

    def test_refused(self):
        for why, kw in (("needs a floor \\(2 tiles", {"bare": [(15, 15), (15, 16)]}), ("over the house", {"over": [(30, 20)]})):
            with self.subTest(why=why), self.assertRaisesRegex(lots.LotError, why):
                house(**kw)
        with self.assertRaisesRegex(lots.LotError, "needs a room"):
            lw.built_lot(plain(), "Bare", "", [], {(15, 15, 0): FLOOR}, foundation=lf.BRICK)


class Steps(unittest.TestCase):
    # (the way down, the left flight's step tile, the porch; 0 is down to the street)
    AT = ((4, 22, 15, (20, 14, 22, 18)), (0, 12, 15, (13, 13, 14, 18)), (2, 16, 22, (14, 20, 20, 22)), (6, 17, 9, (14, 10, 20, 12)))

    def test_a_whole_flight_of_each_rail_is_found(self):
        got = ls.find(steps_lot(), {})
        self.assertEqual({k: (v["ids"][0], v["direction"]) for k, v in got.items()}, {"left": (100, 4), "right": (110, 4)})
        self.assertEqual(set(ls.find(steps_lot(rails=("right",)), {})), {"right"})
        self.assertEqual(ls.find(steps_lot(wake=(0,) * 7), {}), {}, "the top and end wake later")
        self.assertEqual(ls.find(bin_lot(), {}), {}, "a lot without steps")

    def test_every_way_down_passes_the_checker(self):
        for direction, x, y, porch in self.AT:
            for upstairs in (False, True):
                with self.subTest(direction=direction, upstairs=upstairs):
                    res, src = with_steps(x, y, direction, porch, upstairs=upstairs)
                    rep = check(res, src)
                    self.assertTrue(rep.ok, rep.problems)
                    self.assertEqual(sum(r["kind"] == "THING" for r in rep.resources), 28)   # (two flights of seven, two records each)

    def test_each_piece_says_its_height_and_its_flight(self):
        """(22 Dec sitting: with the shipped lot's own figures the steps looked right and no Sim would climb them)"""
        res, _ = with_steps(22, 15, 4, (20, 14, 22, 18))
        by = lt._lot_records(res)
        om = lt.read_objm(by[(lt.T_OBJM, 1)])
        for number, ids in ls.read_groups(by[(lt.T_OBJM, 2)])["groups"][1:]:
            got = [struct.unpack_from("<fi", by[(lt.T_XMTO if k == 0 else lt.T_XOBJ, i)], 94) for k, i in enumerate(ids)]
            self.assertEqual(got, [(z + GROUND, number) for z in (0.5625, 0.375, 0.1875, 0.0)] + [(0.0, number)] * 3)
            self.assertEqual([om["table"][i - 1] - 0x30000 for i in ids], [1004, 1000, 1000, 1004, 1000, 1000, 1000])

    def test_past_the_templates_dead_groups(self):
        res, _ = with_steps(22, 15, 4, (20, 14, 22, 18))
        got = ls.read_groups(next(p[4] for p in res if p[0] == lt.T_OBJM and p[2] == 2))["groups"]
        self.assertEqual(got[0], (0, [137, 138, 139, 140, 141, 142, 143]))
        self.assertEqual([i for i, _ in got], [0, 1, 2])
        self.assertGreater(min(got[1][1] + got[2][1]), 143)

    def test_refused_where_they_cant_go(self):
        for why, args in (("need the edge", (24, 15, 4, (20, 14, 22, 18))), ("a wall stands across", (20, 14, 4, (14, 20, 16, 22)))):
            with self.subTest(why=why), self.assertRaisesRegex(lt.Bad, why):
                with_steps(*args)
        lot, _ = house(flat=[p for f in ls.set_tiles(22, 15, 4) for p in f[1:]])
        rows = {k: (steps_lot(), v) for k, v in ls.find(steps_lot(), {}).items()}
        one = dict(rows, x=22, y=15, direction=4)
        with self.assertRaisesRegex(lt.Bad, "something else is there"):
            ls.place_steps([tuple(r) for r in lot["resources"]], [one, one], lot["raised"])

    def refused(self, change, says):
        res, src = with_steps(22, 15, 4, (20, 14, 22, 18))
        res = [list(p) for p in res]
        change(res)
        rep = check([tuple(p) for p in res], src)
        self.assertFalse(rep.ok)
        self.assertRegex(rep.problems[0], says)

    def test_changed_after_they_were_placed(self):
        def moved(res):
            p = max((p for p in res if p[0] == lt.T_XOBJ), key=lambda p: p[2])
            p[4] = p[4][:80] + struct.pack("<f", struct.unpack_from("<f", p[4], 80)[0] + 1) + p[4][84:]

        def lost(res):
            res.remove(max((p for p in res if p[0] == lt.T_OBJECT), key=lambda p: p[2]))

        def floored(res):
            p = next(p for p in res if p[0] == lt.T_ARRAY and p[2] == 0)
            a = lw.read_array(p[4])
            a["cells"][22 * a["h"] + 15] = a["cells"][a["w"] * a["h"] + 15 * a["h"] + 14]
            p[4] = lw.array_bytes(a)

        def model(res):
            p = next(p for p in res if p[0] == lt.T_OBJECT and b"railingend" in p[4])
            p[4] = p[4].replace(b"railingend", b"railingtop")
        def record(at, kind, value):
            def change(res):
                p = max((p for p in res if p[0] == lt.T_XMTO), key=lambda p: p[2])
                p[4] = p[4][:at] + struct.pack(kind, value) + p[4][at + 4:]
            change.__name__ = "record at %d" % at
            return change

        def asleep(res):
            p = next(p for p in res if p[0] == lt.T_OBJM and p[2] == 1)
            om = lt.read_objm(p[4])
            om["table"][max(i for i, _ in om["pairs"]) - 1] = lt.NEW_SLOT
            p[4] = lt.objm_bytes(om)
        for change in (moved, lost, floored, model, record(94, "<f", 0.5625), record(98, "<i", 0), asleep):
            with self.subTest(change=change.__name__):
                self.refused(change, "porch steps")

    def test_a_foundation_changed_after_it_was_built(self):
        lot, src = house()

        def sunk(a):
            a["cells"][a["w"] * a["h"] + 15 * a["h"] + 14] = struct.pack("<f", 99.0)

        def dug(a):
            a["cells"][15 * a["h"] + 14] = lf.OPEN
        for inst, change in ((1, sunk), (lf.T_BETWEEN, dug)):
            with self.subTest(array=inst):
                res = [list(r) for r in lot["resources"]]
                p = next(p for p in res if p[0] == lt.T_ARRAY and p[2] == inst)
                a = lw.read_array(p[4])
                change(a)
                p[4] = lw.array_bytes(a)
                self.assertFalse(check([tuple(p) for p in res], src).ok)


class Routes(helpers.TempCase):
    """The Lot maker's own request: Check, the 3D view's level, and Put, held while its switch is off."""

    def test_the_plan(self):
        from studio import studio_server as studio
        game, install = os.path.join(self.tmp, "g"), os.path.join(self.tmp, "i")
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        shipped = os.path.join(install, "Base", "TSData", "Res", "UserData", "LotCatalog")
        for d in (folder, shipped, os.path.join(game, "Downloads"), os.path.join(game, "LotCatalog")):
            os.makedirs(d)
        for path, parts in ((os.path.join(folder, "CommunityLotTemplate40x30.package"), plain()), (os.path.join(shipped, "cx_00000001.package"), steps_lot()),
                            (os.path.join(shipped, "cx_00000002.package"), bin_lot(171))):
            with open(path, "wb") as f:
                f.write(dbpf_write.package_bytes(parts))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.tmp, "m"), lambda: False)
        cov = {"walls": [{"guid": WALL, "name": "Paint"}, {"guid": SIDES, "name": "Brick"}], "floors": [{"guid": FLOOR, "name": "Carpet"}], "roofs": []}
        plan = {"walls": [list(a) + list(b) + [WALL, WALL] for a, b in lw.room_walls(14, 12, 20, 20)],
                "floors": [[x, y, FLOOR] for x in range(14, 22) for y in range(12, 20) if x < 20 or 14 <= y < 18],
                "things": [["Base/00000002/40", 15, 14, 0, 0]], "foundation": "brick", "steps": [[22, 15, 4]]}
        ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Raised", "description": ""}
        h = mock.Mock()
        h._planner_ready = lambda planner: False
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), mock.patch.object(studio, "_game_running", lambda: False), \
                mock.patch.object(studio, "_lot_coverings", lambda install: cov), mock.patch.object(studio, "_objd_tiles", lambda install: {}):
            q = {"hood": ["x"], "kind": ["community"], "width": ["40"], "depth": ["30"]}
            self.assertIn({"key": "steps", "kind": "steps", "name": "Porch steps"}, studio.lots_things(h, None, q)["things"])
            for sides in ("brick", SIDES):
                got = studio.lots_check(h, None, dict(ask, plan=dict(plan, foundation=sides)))
                self.assertTrue(got.get("ok"), got)
            lot = studio._lot_build(h, None, dict(ask, plan=plan), "check it")[0]
            fridge = [p[4] for p in lot["resources"] if p[0] == lt.T_XOBJ and struct.unpack_from("<ff", p[4], 80) == (14.5, 15.5)]
            self.assertEqual([struct.unpack_from("<i", d, 88)[0] for d in fridge], [2], "a thing in the house is on its floor")
            with mock.patch.object(studio, "FOUNDATIONS_IN_GAME", False):
                for route in (studio.lots_put, studio.lots_sims2pack):
                    self.assertIn("on a foundation go", route(h, None, dict(ask, plan=plan))["error"])
                self.assertIn("on a foundation go", studio._lot_build(h, None, dict(ask, plan=plan), "put it in", for_game=True)["error"])
            with mock.patch.object(studio, "FOUNDATIONS_IN_GAME", True):
                self.assertTrue(studio.lots_put(h, None, dict(ask, plan=plan)).get("ok"))
            self.assertIn("catalogue", studio.lots_check(h, None, dict(ask, plan=dict(plan, foundation="0badc0de")))["error"])
            self.assertIn("porch steps can't go there", studio.lots_check(h, None, dict(ask, plan=dict(plan, steps=[[25, 15, 4]])))["error"])
            for bad in ({"foundation": "Brick"}, {"foundation": None}, {"steps": [[22, 15, 1]]}, {"steps": [[22, 15]]}, {"steps": [[22, 15, 4]] * 401}, {"steps": "x"}):
                with self.subTest(bad=bad), self.assertRaises(studio.Bad):
                    studio.lots_check(h, None, dict(ask, plan=dict(plan, **bad)))
            kept = studio.LotPlans(os.path.join(self.tmp, "d"))
            self.assertEqual(kept.check(dict({k: ask[k] for k in ("kind", "width", "depth", "name", "description")}, plan=plan))["plan"], plan)
            os.remove(os.path.join(shipped, "cx_00000001.package"))
            self.assertNotIn("steps", [r["key"] for r in studio.lots_things(h, None, q)["things"]])
            self.assertIn("have no porch steps", studio.lots_check(h, None, dict(ask, plan=plan))["error"])


if __name__ == "__main__":
    unittest.main()
