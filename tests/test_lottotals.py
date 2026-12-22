"""8.45: what a made lot is worth (studio/lottotals.py), on made-up records laid out as the game's own (research r17, r39, r47, r56), and the
names and prices of things from the game's object catalogue (studio/server_parts/object_catalogue.py)."""
import os
import struct
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import test_lotfoundation as tf
import test_lots as tl
from test_lotthings import G, bin_lot, place, room_lot, template

from studio import cc_check, dbpf_write, lots
from studio import lottotals as lt
from studio import lotthings, lotwalls

WALL, FLOOR = "2cd905d3", "8d5b8978"


def simi(version=171, land=2900, a=0, b=0, arch=0):
    """A value record laid out as the game writes that version's."""
    lead, groups, size = {171: (10, 1, 8), 190: (12, 1, 8), 216: (22, 2, 10)}[version]
    g = [0] * 60
    g[46], g[47], g[48], g[49] = land // 1000, land % 1000, (a + b) // 1000, (a + b) % 1000
    totals = [land, a] + ([b] if version >= 173 else []) + [arch]
    return (bytes(64) + struct.pack("<III", lt.T_SIMI, version, 0) + struct.pack("<60h", *g) + bytes(lead) + struct.pack("<%di" % len(totals), *totals)
            + struct.pack("<i%di" % size, groups, *[0] * size) * 6)


class Record(unittest.TestCase):
    def test_every_version_read_and_written(self):
        for version in (171, 190, 216):
            with self.subTest(version=version):
                raw = simi(version, 4800, 550)
                self.assertEqual({k: v for k, v in lt.read(raw).items() if k not in ("at", "version")},
                                 {"land": 4800, "furnishings": 550, "fixtures": 0 if version > 171 else None, "building": 0})
                new = lt.written(raw, 1200, 430, 5528)
                self.assertEqual(lt.worth(new), 4800 + 550 + 1200 + 430 + 4422)   # (80% of the building, whole: r39)
                self.assertEqual(struct.unpack_from("<2h", new, lt.G_THINGS), (2, 180))
                got = lt.read(new)
                self.assertEqual((got["furnishings"], got["fixtures"]), (1750, 430) if version > 171 else (2180, None))
                self.assertEqual(len(new), len(raw))

    def test_one_it_doesnt_know(self):
        for raw in (b"", simi()[:-4], simi()[:64] + bytes(4) + simi()[68:]):
            with self.assertRaises(lots.LotError):
                lt.read(raw)

    def test_the_building(self):
        """(r17's sum: §70 a wall piece, each side's covering, a floor's cost a tile, §4 a foundation tile)"""
        cost = {"a": 7, "b": 3, "f": 5}
        self.assertEqual(lt.building([("a", "b"), ("a", "zz")], ["f"] * 3, cost), 2 * 70 + 7 + 3 + 7 + 15)
        self.assertEqual(lt.building([], [], cost, raised=45, sides=28, side_cost=0), 180)


class Checked(unittest.TestCase):
    def made(self, values=(600,)):
        src = template() + [lt.KEY + (simi(),)]
        lot, _ = room_lot()
        lot = [p for p in lot if p[0] != lt.T_SIMI]
        out = place(lot + [lt.KEY + (simi(),)], bin_lot(), [{"lead": 40, "x": 12, "y": 13, "direction": 0, "value": values[0]}])
        walls = 16
        new = lt.written(simi(), values[0], 0, 70 * walls)
        return [p[:4] + (new,) if p[:4] == lt.KEY else p for p in out], src

    def test_a_priced_thing(self):
        out, src = self.made()
        rep = cc_check.check_lot(dbpf_write.package_bytes(out), src)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual([r["kind"] for r in rep.resources if r["type"] == lt.T_SIMI], ["VALUE"])

    def test_refused_when_it_doesnt_add_up(self):
        out, src = self.made()
        for change in (lambda b: lt.written(simi(), 700, 0, 1120), lambda b: lt.written(simi(), 600, 0, 100), lambda b: b[:80] + b"\1" + b[81:],
                       lambda b: lt.written(simi(land=100), 600, 0, 1120)):
            bad = [p[:4] + (change(p[4]),) if p[:4] == lt.KEY else p for p in out]
            rep = cc_check.check_lot(dbpf_write.package_bytes(bad), src)
            self.assertFalse(rep.ok)
            self.assertIn("The lot's value isn't", rep.problems[0])

    def test_steps_keep_their_price(self):
        lot, _ = tf.house((20, 14, 22, 18), [p for f in tf.ls.set_tiles(22, 15, 4) for p in f[1:]])
        sets = [dict({k: (tf.steps_lot(), v) for k, v in tf.ls.find(tf.steps_lot(), {}).items()}, x=22, y=15, direction=4)]
        res = tf.ls.place_steps([tuple(r) for r in lot["resources"]], sets, lot["raised"], lt.STEP)
        by = lotthings._lot_records(res)
        version = lotthings.read_objm(by[(lotthings.T_OBJM, 1)])["version"]
        values = [lotthings.field(d, lotthings.read_state(d, version), lotthings.F_VALUE) for (t, i), d in by.items() if t in lotthings.STATES]
        self.assertEqual(sorted(values), [0] * 6 + [40] * 8)


def objd(guid, price, build=0, function=0, master=0, tile=0, text=1):
    w = [0] * 0x60
    w[0x0E], w[0x0F], w[0x0A], w[0x0B], w[0x12], w[0x28], w[0x29], w[0x45] = guid & 0xFFFF, guid >> 16, master, tile, price, function, text, build
    return bytes(64) + struct.pack("<%dH" % len(w), *w)


class Catalogue(helpers.TempCase):
    def test_names_prices_and_groups(self):
        from studio import studio_server as studio
        folder = os.path.join(self.tmp, "Base", "TSData", "Res", "Objects")
        os.makedirs(folder)
        words = lambda *t: bytes(64) + struct.pack("<HH", 0xFFFD, len(t)) + b"".join(bytes([lang]) + s.encode() + b"\0\0" for lang, s in t)
        O, C = 0x4F424A44, 0x43545353
        parts = [(O, 0x7F000001, 1, 0, objd(0x111, 400, 0, 4)), (C, 0x7F000001, 1, 0, words((1, "Dialectric  Range"), (1, "It cooks"))),
                 (O, 0x7F000002, 1, 0, objd(0x220, 1450, 0, 1, 9, 0xFFFF, 3)), (O, 0x7F000002, 2, 0, objd(0x221, 0, 0, 0, 9, 0, 7)), (C, 0x7F000002, 3, 0, words((1, "Club Sofa"))),
                 (O, 0x7F000003, 1, 0, objd(0x333, 80, 8)), (O, 0x7F000004, 1, 0, objd(0x444, 240, 4))]
        with open(os.path.join(folder, "objects.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(parts))
        studio._OBJD_TILES.clear()
        self.addCleanup(studio._OBJD_TILES.clear)
        self.assertEqual(studio._object_catalogue(self.tmp, {0x111, 0x221, 0x333, 0x444, 0x999}), {
            0x111: {"name": "Dialectric Range", "cost": 400, "fixture": False, "group": "Appliances"},
            0x221: {"name": "Club Sofa", "cost": 1450, "fixture": False, "group": "Comfort"},   # (a tile of it: the sofa's own)
            0x333: {"name": None, "cost": 80, "fixture": True, "group": ""},
            0x444: {"name": None, "cost": 240, "fixture": True, "group": "Garden"}})


if __name__ == "__main__":
    unittest.main()
