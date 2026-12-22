"""8.45: sheds, sheds with sloping ends and mansards in the Lot maker, against the game's own (research r16, r57 and the roofs measured on
the Legacy copy's lots, 22 Dec 2026)."""
import struct
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl

from studio import cc_check, dbpf_write, lotmodel, lots
from studio import lotwalls as lw

WALL, FLOOR = "2cd905d3", "8d5b8978"
NEW = ("shed", "shed2", "hipshed", "hipshed2", "mansard")


def house(shape, box=(14, 10, 24, 18), up=False):
    src = tl.built_template()
    x0, y0, x1, y1 = box
    walls = [(a, b, WALL, WALL, lev) for lev in range(1 + up) for a, b in lw.room_walls(x0, y0, x1, y1)]
    floors = {(x, y, lev): FLOOR for lev in range(1 + up) for x in range(x0, x1) for y in range(y0, y1)}
    return lw.built_lot(src, "Roofed", "", walls, floors, [((x0, y0), (x1, y1), shape, int(up))], 0x2CDCC1F8), src


class Record(unittest.TestCase):
    def test_every_shape_passes_the_checker(self):
        for shape in NEW:
            for box in ((14, 10, 24, 18), (14, 10, 22, 20), (14, 10, 22, 18)):
                for up in (False, True):
                    with self.subTest(shape=shape, box=box, up=up):
                        lot, src = house(shape, box, up)
                        rep = cc_check.check_lot(dbpf_write.package_bytes(lot["resources"]), src)
                        self.assertTrue(rep.ok, rep.problems)

    def test_corner_b_is_on_the_high_side(self):
        """(r16 Q2, exact: "the high edge is on B's side")"""
        rows = {s: struct.unpack("<iffiffiiIfi", lw.read_roofs(lw.roofs_bytes(bytes(64) + struct.pack("<I", lw.T_ROOF), [((4, 6), (14, 9), s, 0)], 1))["rows"][0]) for s in NEW}
        self.assertEqual({s: (r[1:3], r[4:6], r[7], r[10]) for s, r in rows.items()},
                         {"shed": ((4.0, 6.0), (14.0, 9.0), 1, 0), "shed2": ((14.0, 9.0), (4.0, 6.0), 1, 0), "hipshed": ((4.0, 6.0), (14.0, 9.0), 2, 1),
                          "hipshed2": ((14.0, 9.0), (4.0, 6.0), 2, 1), "mansard": ((4.0, 6.0), (14.0, 9.0), 6, 5)})

    def test_attic_walls_as_the_games_own(self):
        """(E001 lot 28's 14 by 4 shed, F001 lot 11's 6 by 4 hipped shed and every mansard there)"""
        ends = lambda s, a, b: {(p, q) for p, q, _ in lw.gable_ends([(a, b, s, 0)])}
        self.assertEqual(ends("shed", (0, 0), (14, 4)), {((x, 4), (x + 1, 4)) for x in range(14)} | {((x, y), (x, y + 1)) for x in (0, 14) for y in range(4)})
        self.assertEqual(ends("shed2", (0, 0), (4, 7)), {((0, y), (0, y + 1)) for y in range(7)} | {((x, y), (x + 1, y)) for y in (0, 7) for x in range(4)})
        self.assertEqual(ends("hipshed", (8, 30), (14, 34)), {((x, 34), (x + 1, 34)) for x in range(8, 14)})
        self.assertEqual(ends("mansard", (0, 0), (9, 9)), set())

    def test_refused(self):
        with self.assertRaisesRegex(lots.LotError, "at least 7 tiles each way"):
            house("mansard", (14, 10, 24, 16))
        lot, src = house("shed")
        for change in ({"lb": 2}, {"swap": True}, {"cat": 1}, {"pitch": 0.6}):
            with self.subTest(change=change):
                res = [list(r) for r in lot["resources"]]
                p = next(p for p in res if p[0] == lw.T_ROOF)
                r = list(struct.unpack("<iffiffiiIfi", p[4][76:]))
                if "swap" in change:
                    r[1], r[4] = r[4], r[1]
                r[6], r[10], r[9] = change.get("lb", r[6]), change.get("cat", r[10]), change.get("pitch", r[9])
                p[4] = p[4][:76] + struct.pack("<iffiffiiIfi", *r)
                self.assertFalse(cc_check.check_lot(dbpf_write.package_bytes([tuple(p) for p in res]), src).ok)


class Shape(unittest.TestCase):
    """The corners of the roofs the game drew for its own lots."""

    def corners(self, box, base, shape):
        return {tuple(round(v, 3) for v in p) for c, f in lotmodel.roof_faces(*box, base, shape) if c for p in f}

    def test_against_the_games_own(self):
        for box, base, shape, want in (
                ((37, 41, 12, 15), 6.0, "shed", {(36.5, 11.5, 5.775), (36.5, 15, 9.275), (41.5, 11.5, 5.775), (41.5, 15, 9.275)}),
                ((8, 11, 34, 44), 3.75, "shed", {(7.5, 33.5, 3.525), (7.5, 44.5, 3.525), (11, 33.5, 7.025), (11, 44.5, 7.025)}),
                ((8, 14, 30, 34), 3.75, "hipshed", {(7.5, 29.5, 3.525), (7.5, 34, 3.525), (11, 33, 7.025), (11, 34, 7.025), (14.5, 29.5, 3.525), (14.5, 34, 3.525)}),
                ((12, 22, 33, 34), 3.75, "hipshed", {(11.5, 32.5, 3.525), (11.5, 34, 3.525), (13, 34, 5.025), (21, 34, 5.025), (22.5, 32.5, 3.525), (22.5, 34, 3.525)}),
                ((10, 21, 31, 34), 3.938, "hipshed2", {(9.5, 31, 3.713), (9.5, 34.5, 3.713), (13, 31, 7.213), (18, 31, 7.213), (21.5, 31, 3.713), (21.5, 34.5, 3.713)}),
                ((19, 37, 3, 17), 3.75, "mansard", {(18.5, 2.5, 3.525), (18.5, 17.5, 3.525), (22, 6, 7.025), (22, 14, 7.025), (34, 6, 7.025), (34, 14, 7.025),
                                                    (37.5, 2.5, 3.525), (37.5, 17.5, 3.525)})):
            with self.subTest(shape=shape, box=box):
                self.assertEqual(self.corners(box, base, shape), want)

    def test_every_face_looks_out(self):
        for shape in tuple(lw.ROOF_SHAPES):
            for box in ((4, 14, 4, 12), (4, 12, 4, 14), (4, 12, 4, 12), (4, 18, 4, 7 + 4)):
                mid = ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, 3.0)
                for covered, f in lotmodel.roof_faces(*box, 3.0, shape):
                    n = lotmodel._normal(*f[:3])
                    out = sum(a * (p - m) for a, p, m in zip(n, f[0], mid))
                    with self.subTest(shape=shape, box=box, face=f):
                        self.assertTrue(n[2] > 0.1 if covered else abs(n[2]) < 1e-6 and out > 0)


if __name__ == "__main__":
    unittest.main()
