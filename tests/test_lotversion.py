"""8.46: a made lot brought up to the game's newest lot version (studio/lotversion.py), and the spiral and sweeping stairs only its
newest lots have (studio/lotstairs.py), on made-up records laid out as the game's."""
import struct
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl
from test_lotthings import G, bin_lot, obj_record, state, with_objects

from studio import cc_check, dbpf_write, lotstairs as ls, lotversion as lv
from studio import lotthings as lt
from studio import lotwalls as lw

WALL, FLOOR = "2cd905d3", "8d5b8978"
STAIR = 0x7A0F0020


def template(version=171, leftover=False):
    """The made-up template with its own live object 7 (and a dead object's leftover state record, 9)."""
    parts = [p for p in with_objects(tl.built_template(), version, [], []) if p[0] not in lt.STATES]
    parts.append((lt.T_XOBJ, G, 7, 0, state(7, 7, 0.5, 5.5, 0, version=version)))
    if leftover:
        parts.append((lt.T_XOBJ, G, 9, 0, b"dead" * 30))
    return parts


def as_dict(parts):
    return {tuple(p[:4]): p[4] for p in parts}


def house(src, hole=(), storeys=2, extra=()):
    walls = [(a, b, WALL, WALL, lev) for lev in range(storeys) for a, b in lw.room_walls(12, 8, 26, 26)] + [(a, b, WALL, WALL, lev) for a, b, lev in extra]
    floors = {(x, y, lev): FLOOR for lev in range(storeys) for x in range(12, 26) for y in range(8, 26) if (x, y, lev) not in hole}
    return [tuple(r) for r in lw.built_lot(src, "New", "", walls, floors)["resources"]]


def stair_lot(kind, model, version=216):
    """A made-up bin lot with a whole staircase of that kind facing 2, its lead (100) on (20, 18)."""
    k = ls.KINDS[kind]
    rows = [(0, 0, 0)] + [p + (0,) for p in k["low"] if p != (0, 0)] + [p + (1,) for p in k["hole"] + k["floor"]]
    objs = []
    for n, (dx, dy, up) in enumerate(rows):
        b = bytearray(state(100 + n, 100, 20.5 + dx, 18.5 + dy, 1, 2, level=up, xmto=True, version=version))
        struct.pack_into("<iii", b, len(b) - 26, dy, dx, up)
        objs.append((100 + n, 1, (lt.T_XMTO, bytes(b)), obj_record(model, 20.5, 18.5, 0.0, lt.turn_quat(2)) if not n else None, (20 + dx, 18 + dy)))
    return with_objects(tl.built_template(), version, objs, [(STAIR, 1, b"Stairs")])


def check(out, src):
    return cc_check.check_lot(dbpf_write.package_bytes(out), src)


class Raised(unittest.TestCase):
    def test_what_changes(self):
        for version in (171, 177, 187, 190):
            with self.subTest(version=version):
                src = as_dict(template(version, leftover=True))
                up = lv.raised(src)
                k = (lt.T_XOBJ, G, 7, 0)
                self.assertEqual({x for x in src if src[x] != up[x]}, {lv.K_OBJM, k}, "only the object list and its live objects")
                om = lt.read_objm(up[lv.K_OBJM])
                self.assertEqual((om["version"], om["rest"]), (216, bytes(13)))
                a, b = lt.read_state(src[k], version), lt.read_state(up[k], 216)
                self.assertEqual([lt.field(up[k], b, n) for n in range(88) if n != 57], [lt.field(src[k], a, n) for n in range(88) if n != 57])
                self.assertEqual(lt.field(up[k], b, 57), 255 if version < 177 else 0)
                self.assertEqual({lt.field(up[k], b, n) for n in range(lt.fields_of(version), 114)}, {0})
                self.assertEqual(lv.source_for(up, src), up, "taken down again to the template's own bytes")

    def test_one_there_already_stays(self):
        src = as_dict(template(216))
        self.assertEqual(lv.raised(src), src)
        self.assertIs(lv.source_for(src, src), src)

    def test_refused(self):
        src = as_dict(template())
        for change in ({(lt.T_XMTO, G, 7, 0): state(7, 7, 0.5, 5.5, 0, xmto=True, version=171)},   # (two records for one live object)
                       {lv.K_OBJM: src[lv.K_OBJM] + bytes(4)}, {lv.K_OBJM: src[lv.K_OBJM][:-1] + b"\1"},
                       {(lt.T_XOBJ, G, 7, 0): src[(lt.T_XOBJ, G, 7, 0)][:110]}):
            with self.assertRaises(lt.Bad):
                lv.raised(dict(src, **{}) | change)
        self.assertFalse(lv.can_raise(template(192)), "a version whose layout wasn't measured")


class Things(unittest.TestCase):
    def lot(self, src):
        out = house(lv.raised_parts(src), storeys=1)
        return lt.place_things(out, [{"src": bin_lot(216), "lead": 40, "x": 15, "y": 15, "direction": 0, "level": 0}], True)

    def test_a_newer_lots_thing(self):
        src = template()
        with self.assertRaisesRegex(lt.Bad, "newer lot"):
            lt.place_things(house(src, storeys=1), [{"src": bin_lot(216), "lead": 40, "x": 15, "y": 15, "direction": 0, "level": 0}], True)
        rep = check(self.lot(src), src)
        self.assertTrue(rep.ok, rep.problems)

    def test_an_older_lots_thing_is_set_as_the_game_sets_it(self):
        out = lt.place_things(house(lv.raised_parts(template()), storeys=1), [{"src": bin_lot(173), "lead": 40, "x": 15, "y": 15, "direction": 0, "level": 0}], True)
        d = next(p[4] for p in out if p[0] in lt.STATES and p[2] > 7)
        self.assertEqual(lt.field(d, lt.read_state(d, 216), 57), 255)

    def test_the_checker_refuses(self):
        src = template()
        rep = check(house(lv.raised_parts(src), storeys=1), src)
        self.assertFalse(rep.ok)
        self.assertIn("for nothing on it", rep.problems[0])

        def changed(t, i, fn):
            return check([p[:4] + (fn(p[4]),) if p[0] == t and p[2] == i else p for p in self.lot(src)], src)
        for t, i, fn in ((lt.T_XOBJ, 7, lambda d: d[:104] + b"\1" + d[105:]), (lt.T_XOBJ, 7, lambda d: src[-1][4]),
                         (lt.T_OBJM, 1, lambda d: d[:-1] + b"\1"), (lt.T_OBJM, 1, lambda d: d[:68] + struct.pack("<I", 215) + d[72:])):
            self.assertFalse(changed(t, i, fn).ok)


class Stairs(unittest.TestCase):
    KINDS = (("spiral", b"stairradialwooden"), ("sweeping", b"sweepingstaircasedeco"))

    def lot(self, kind, model, direction, x=19, y=17, **kw):
        src = template()
        out = house(lv.raised_parts(src), [p + (1,) for p in ls.spots(kind, x, y, direction)["hole"]], **kw)
        return lt.place_things(out, [{"src": stair_lot(kind, model), "lead": 100, "x": x, "y": y, "direction": direction, "level": 0}], True), src

    def test_whole_ones_are_offered(self):
        for kind, model in self.KINDS:
            o = lt.offers(stair_lot(kind, model), True)[100]
            self.assertEqual((o["kind"], o["stairs"], len(o["ids"])), ("stairs", kind, {"spiral": 8, "sweeping": 26}[kind]))

    def test_every_way_round_passes_the_checker(self):
        for kind, model in self.KINDS:
            for direction in lt.DIRECTIONS:
                with self.subTest(kind=kind, direction=direction):
                    out, src = self.lot(kind, model, direction)
                    rep = check(out, src)
                    self.assertTrue(rep.ok, rep.problems)

    def test_the_two_readings_agree(self):
        """KINDS and the checker's own table, taken from different lots, give the same tiles and floors."""
        for kind, model in self.KINDS:
            for d in lt.DIRECTIONS:
                at = ls.spots(kind, 20, 20, d)
                parts = [(0, 20, 20)] + [(0,) + p for p in at["low"] if p != (20, 20)] + [(1,) + p for p in at["hole"] + at["floor"]]
                on = {(1,) + p for p in at["floor"]}
                go = lambda has: ls.right(model.decode(), parts, d, 0, lambda *p: p in has, set(), 10, (40, 40))
                self.assertTrue(go(on))
                self.assertFalse(go(on - {(1,) + at["floor"][0]}))

    def test_where_the_game_wouldnt_have_them(self):
        for kind, model in self.KINDS:
            at = ls.spots(kind, 19, 17, 2)
            has = lambda lv_, x, y: 12 <= x < 26 and 8 <= y < 26 and (x, y) not in at["hole"]
            why = lambda has=has, walls=(), level=0, x=19: ls.why_not(kind, x, 17, 2, level, has, walls, 10)
            self.assertEqual(why(), "")
            self.assertIn("street", why(x=9))
            self.assertIn("no floor upstairs", why(has=lambda *p: False))
            self.assertIn("off the house's floor", why(has=lambda lv_, x, y: lv_ == 2 and has(lv_, x, y), level=1))
            (a, b), (c, d) = at["low"][0], at["low"][1]
            self.assertIn("wall crosses", why(walls={(0, (max(a, c), max(b, d)), (max(a, c) + (a == c), max(b, d) + (b == d)))}))
            foot = {"spiral": {((19, 17), (19, 18)), ((19, 17), (20, 17))}, "sweeping": {((19, 16), (20, 16)), ((20, 16), (21, 16))}}[kind]
            self.assertIn("no way off them at the bottom", why(walls={(0,) + w for w in foot}))

    def test_a_floor_over_a_spirals_steps_is_refused(self):
        out, src = self.lot(*self.KINDS[0], 4)
        x, y = ls.spots("spiral", 19, 17, 4)["hole"][0]
        out = [list(p) for p in out]
        p = next(p for p in out if p[0] == lt.T_ARRAY and p[2] == 0)
        a = lw.read_array(p[4])
        a["cells"][a["w"] * a["h"] + x * a["h"] + y] = a["cells"][12 * a["h"] + 8]
        p[4] = lw.array_bytes(a)
        rep = check([tuple(p) for p in out], src)
        self.assertFalse(rep.ok)
        self.assertIn("stairs aren't whole", rep.problems[0])


if __name__ == "__main__":
    unittest.main()
