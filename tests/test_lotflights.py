"""8.47: stairs built step by step (studio/lotflights.py), copied from a made-up bin lot laid out as the game's own flights are, and the checker's
own reading of them."""
import struct
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl
from test_lotfoundation import groups, plain, with_steps
from test_lotthings import G, obj_record, state, with_objects

from studio import cc_check, dbpf_write, lotstairs
from studio import lotflights as lf
from studio import lotsteps as ls
from studio import lotthings as lt
from studio import lotwalls as lw

WALL, FLOOR, STYLE = "2cd905d3", "8d5b8978", "staircasemodularloftglassrailing"


def flight_lot(version=171, first=100, wake=1000, drop=None, swap=None):
    """A made-up bin lot with one full flight, going down from (20, 20) along the game's direction 4. drop, swap: a piece with no model, or out of its place."""
    _, *guids = lf.STYLES[STYLE]
    pieces, ids, objs = lf._pieces(STYLE), list(range(first, first + lf.COUNT)), []
    for k, p in enumerate(pieces):
        px, py, pz = lf._place((20, 20.5), 4, p, 0.0)
        facing, nxt = (4 + p[4]) % 8, lf._chain(k, ids)
        n = 1 + guids.index(p[0])
        s = state(ids[k], ids[k], px, py + (k == swap), n, facing, level=p[3], version=version, xmto=k == 0, extra=((lt.F_NEXT, nxt[0]), (lt.F_BACK, nxt[1])))
        objs.append((ids[k], n, (lt.T_XMTO if k == 0 else lt.T_XOBJ, s), obj_record(b"other" if k == drop else p[5].encode(), px, py, pz, lt.turn_quat(facing)),
                     ls._tile((px, py))))
    parts = with_objects(tl.built_template(), version, objs, [(g, i + 1, b"Steps") for i, g in enumerate(guids)]) + [(lt.T_OBJM, G, 2, 0, groups([(0, ids)]))]
    at = next(n for n, p in enumerate(parts) if p[0] == lt.T_OBJM and p[2] == 1)
    om = lt.read_objm(parts[at][4])
    for k, i in enumerate(ids):
        om["table"][i - 1] = 0x30000 | wake + (4 if k in (0, 15) else 0)
    parts[at] = parts[at][:4] + (lt.objm_bytes(om),)
    return parts


def upstairs(x, y, up, storeys=2, floor_over=False, walls=()):
    src, hole = plain(), set(lotstairs.spots("built", x, y, up)["hole"])
    w = [(a, b, WALL, WALL, lev) for lev in range(storeys) for a, b in lw.room_walls(14, 10, 24, 20)] + [(a, b, WALL, WALL, lev) for a, b, lev in walls]
    f = {(a, b, lev): FLOOR for lev in range(storeys) for a in range(14, 24) for b in range(10, 20) if lev != 1 or floor_over or (a, b) not in hole}
    return lw.built_lot(src, "Tall", "", w, f), src


def ask(x, y, up, level=0, src=None):
    src = src or flight_lot()
    return {"src": src, "row": next(iter(lf.find(src, {}).values())), "x": x, "y": y, "direction": up, "level": level}


def check(res, src):
    return cc_check.check_lot(dbpf_write.package_bytes(res), src)


class Flights(unittest.TestCase):
    def test_a_whole_flight_is_found_and_offered(self):
        got = lf.offers(flight_lot(), {})
        self.assertEqual([(k, o["stairs"], o["direction"], o["parts"][0], len(o["parts"])) for k, o in got.items()], [(100, "built", 0, (0, 0), 10)])
        for why, kw in (("another model", {"drop": 5}), ("a piece out of place", {"swap": 7})):
            with self.subTest(why=why):
                self.assertEqual(lf.find(flight_lot(**kw), {}), {})
        self.assertIsNone(lotstairs.kind_of(STYLE), "never a one-piece staircase")

    def test_climbs_every_way_and_the_checker_takes_it_off_again(self):
        for up, x, y in ((2, 18, 13), (6, 18, 16), (4, 17, 14), (0, 20, 14)):
            with self.subTest(up=up):
                lot, src = upstairs(x, y, up)
                before = [tuple(r) for r in lot["resources"]]
                after = lf.place(before, [ask(x, y, up)], 40)
                rep = check(after, src)
                self.assertTrue(rep.ok, rep.problems)
                got, keys = lf.strip({p[:4]: p[4] for p in after}, {p[:4]: p[4] for p in src})
                self.assertEqual(got, {p[:4]: p[4] for p in before}, "without them, the lot to the byte")
                self.assertEqual(len(keys), 2 * lf.COUNT)

    def test_porch_steps_are_left_alone(self):
        lot, src = upstairs(18, 13, 2)
        res = lf.place([tuple(r) for r in lot["resources"]], [ask(18, 13, 2)], None)
        self.assertTrue(check(res, src).ok)
        porch, psrc = with_steps(23, 15, 4, (20, 14, 23, 18), upstairs=False)
        got, keys = lf.strip({p[:4]: p[4] for p in porch}, {p[:4]: p[4] for p in psrc})
        self.assertEqual((keys, len(got)), ([], len(porch)), "porch steps are left for lotsteps")

    def test_refused_where_no_sim_could_use_them(self):
        cases = (("over their steps", dict(floor_over=True), ask(18, 13, 2)), ("no floor upstairs", {}, ask(18, 17, 2)),
                 ("a wall crosses", dict(walls=[((18, 15), (19, 15), 0)]), ask(18, 13, 2)), ("a storey above", dict(storeys=1), ask(18, 13, 2, level=1)))
        for why, kw, a in cases:
            with self.subTest(why=why):
                lot, _ = upstairs(18, a["y"], 2, **kw)
                with self.assertRaisesRegex(lt.Bad, why):
                    lf.place([tuple(r) for r in lot["resources"]], [a])
        lot, _ = upstairs(18, 13, 2)
        with self.assertRaisesRegex(lt.Bad, "something else is there"):
            lf.place([tuple(r) for r in lot["resources"]], [ask(18, 13, 2), ask(18, 13, 2)])

    def test_the_checker_refuses_a_changed_flight(self):
        lot, src = upstairs(18, 13, 2)
        res = lf.place([tuple(r) for r in lot["resources"]], [ask(18, 13, 2)])
        ids = ls.read_groups(next(p[4] for p in res if p[:3] == (lt.T_OBJM, G, 2)))["groups"][-1][1]

        def changed(t, i, fn):
            return [p[:4] + (fn(p[4]),) if p[0] == t and p[2] == i else p for p in res]

        def poke(at, fmt, v):
            return lambda d: d[:at] + struct.pack(fmt, v) + d[at + struct.calcsize(fmt):]
        for why, bad in (("moved", changed(lt.T_XOBJ, ids[4], poke(80, "<f", 3.5))), ("another height", changed(lt.T_XOBJ, ids[4], poke(ls.HEIGHT_AT, "<f", 9.0))),
                         ("another flight's", changed(lt.T_XOBJ, ids[4], poke(ls.GROUP_AT, "<i", 7))),
                         ("a piece gone", [p for p in res if not (p[0] == lt.T_XOBJ and p[2] == ids[9])]),
                         ("another model", changed(lt.T_OBJECT, ids[3], lambda d: d.replace(b"loftglass", b"loftgrass")))):
            with self.subTest(why=why):
                self.assertFalse(check(bad, src).ok)


if __name__ == "__main__":
    unittest.main()
