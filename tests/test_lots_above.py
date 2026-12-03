"""v6.35: lots seen from above (the lot's own imposter, as the game draws it from far away) and map history
rebuilt from the change log. The fake lot is laid out like the game's (checked on 69 lots of three saves)."""
import os
import struct
import unittest
import zlib

from helpers import TempCase, package

import hoodmap


def s7(text):
    b = text.encode("latin1")
    return bytes([len(b)]) + b


def gmdc(parts):
    """A GMDC with one shared list of corners, and per part (name, [((x, y, z), (u, v) or None) x 3 per tri]).
    Every part has its own link whose index list points into the shared lists, like the game's imposters."""
    pos, uv, links, groups = [], [], [], []
    for name, tris in parts:
        start = len(pos)
        has_uv = all(v[1] for t in tris for v in t)
        for t in tris:
            for p, u in t:
                pos.append(p)
                uv.append(u or (0.0, 0.0))
        n = len(pos) - start
        alias = list(range(start, start + n))
        links.append(([0, 1] if has_uv else [0], n, [alias, alias if has_uv else [], []]))
        groups.append((len(links) - 1, name, list(range(n))))
    d = struct.pack("<III", 0xFFFF0001, 0, 1) + struct.pack("<I", 0xAC4F8687) + s7("cGeometryDataContainer")
    d += struct.pack("<II", 0, 4) + s7("cSGResource") + struct.pack("<II", 0, 2) + s7("lot!imposter_gmdc")
    els = [(0x5B830781, b"".join(struct.pack("<3f", *p) for p in pos)), (0xBB8307AB, b"".join(struct.pack("<2f", *u) for u in uv))]
    d += struct.pack("<I", len(els))
    for ident, data in els:
        d += struct.pack("<6I", 1, ident, 0, 1, 1, len(data)) + data + struct.pack("<I", 0)
    d += struct.pack("<I", len(links))
    for idx, n, aliases in links:
        d += struct.pack("<I", len(idx)) + struct.pack("<%dH" % len(idx), *idx) + struct.pack("<II", n, len(idx))
        for a in aliases:
            d += struct.pack("<I", len(a)) + struct.pack("<%dH" % len(a), *a)
    d += struct.pack("<I", len(groups))
    for li, name, faces in groups:
        d += struct.pack("<II", 2, li) + s7(name) + struct.pack("<I", len(faces)) + struct.pack("<%dH" % len(faces), *faces)
        d += struct.pack("<II", 0, 0)
    return d + bytes(16)


def txtr(name, w, h, bgra):
    """A 32-bit texture kept in the lot file (format 1, one level), every pixel `bgra`."""
    data = bytes(bgra) * (w * h)
    return (struct.pack("<I", 0) + struct.pack("<II", 1, 0x1C4A276C) + s7("cImageData") + struct.pack("<II", 0x1C4A276C, 9)
            + s7("cSGResource") + struct.pack("<II", 0, 2) + s7(name) + struct.pack("<4I", w, h, 1, 1) + bytes(12) + s7("")
            + struct.pack("<I", 1) + b"\x00" + struct.pack("<I", len(data)) + data)


def pixels(png):
    w, h = struct.unpack(">II", png[16:24])
    i, idat = 33, b""
    while i < len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        if png[i + 4:i + 8] == b"IDAT":
            idat += png[i + 8:i + 8 + n]
        i += 12 + n
    raw = zlib.decompress(idat)
    return w, h, lambda x, y: tuple(raw[y * (w * 4 + 1) + 1 + 4 * x:y * (w * 4 + 1) + 5 + 4 * x])


def quad(x0, y0, x1, y1, z, uv):
    (u0, v0), (u1, v1) = uv(x0, y0), uv(x1, y1)
    a, b, c, d = ((x0, y0, z), (u0, v0)), ((x1, y0, z), (u1, v0)), ((x1, y1, z), (u1, v1)), ((x0, y1, z), (u0, v1))
    return [[a, b, c], [a, c, d]]


class LotFromAboveTests(TempCase):
    def lot_file(self, roof=True):
        ground = lambda x, y: (x / 64, 1 - y / 64)
        parts = [("terrain", quad(10, 0, 20, 20, 0, ground))]   # lot 2 x 2 (20 x 20 tiles), street strip x 0-10
        if roof:   # a roof sloping up to the right, with no texture coordinates (it uses the ground's)
            parts.append(("rooves_0", [[((12, 5, 3), None), ((18, 5, 6), None), ((18, 15, 6), None)],
                                       [((12, 5, 3), None), ((18, 15, 6), None), ((12, 15, 3), None)]]))
        return package(os.path.join(self.tmp, "Lots", "N001_Lot7.package"), [
            (hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc(parts), True),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 64, 64, (0, 0, 200, 255)), False),   # red ground
            (hoodmap.T_TXTR, 0xFFFFFFFF, 3, txtr("n001_lot7!roofs_txtr", 64, 64, (200, 0, 0, 255)), False)])    # blue roofs

    def test_a_lot_from_above_sits_with_its_street_side_on_the_road(self):
        lot = {"id": 7, "lw": 2, "ld": 2, "rot": 0, "road": "right", "x": 3, "y": 4, "w": 2, "h": 2}   # street at x = 0 -> road on the right
        w, h, px = pixels(hoodmap.lot_from_above(self.lot_file(), lot, px=2))
        self.assertEqual((w, h), (40, 40))
        self.assertEqual(px(35, 20)[3], 0, "the street strip is see-through (the road is drawn by the map)")
        self.assertGreater(px(2, 2)[0], 150, "the ground is on the far side from the road")
        roof = px(10, 20)
        self.assertGreater(roof[2], roof[0], "the roof is drawn over the ground")
        lot["road"] = "left"   # the same lot the other way round: mirrored across
        w, h, px = pixels(hoodmap.lot_from_above(self.lot_file(), lot, px=2))
        self.assertEqual(px(5, 20)[3], 0)
        self.assertGreater(px(37, 2)[0], 150)

    def test_roofs_are_shaded_by_their_slope(self):
        lot = {"id": 7, "lw": 2, "ld": 2, "rot": 0, "road": "right", "x": 3, "y": 4, "w": 2, "h": 2}
        flat = self.lot_file(roof=True)
        w, h, px = pixels(hoodmap.lot_from_above(flat, lot, px=2))
        self.assertNotIn(px(10, 20)[2], (0, 200), "a sloping roof isn't drawn at the texture's own brightness")

    def test_lots_that_dont_fit_or_have_no_imposter(self):
        lot = {"id": 7, "lw": 2, "ld": 2, "rot": 0, "road": "right", "x": 3, "y": 4, "w": 3, "h": 2}   # wrong size
        self.assertIsNone(hoodmap.lot_from_above(self.lot_file(), lot))
        empty = package(os.path.join(self.tmp, "Lots", "N001_Lot8.package"), [(hoodmap.T_TXTR, 1, 1, b"x", False)])
        self.assertIsNone(hoodmap.lot_from_above(empty, dict(lot, w=2)))

    def test_drawn_once_per_change_of_the_lot_file(self):
        lot = {"id": 7, "lw": 2, "ld": 2, "rot": 0, "road": "right", "x": 3, "y": 4, "w": 2, "h": 2}
        path = self.lot_file()
        calls = []
        real = hoodmap.lot_from_above
        hoodmap.lot_from_above = lambda p, l, px=2: calls.append(p) or b"png"
        try:
            hoodmap.cached_lot_from_above(path, lot)
            hoodmap.cached_lot_from_above(path, lot)
            self.assertEqual(len(calls), 1)
            hoodmap.cached_lot_from_above(path, dict(lot, road="left"))
            self.assertEqual(len(calls), 2)
        finally:
            hoodmap.lot_from_above = real


class HistoryFromLogTests(unittest.TestCase):
    def test_earlier_steps_are_worked_back_from_the_log(self):
        first = {"stamp": 1000, "source": "save", "lots": {"11": ["1 Rose Lane", 0]},
                 "homes": {"11": [1, "Roseland", ["a", "b", "c"]]}}
        changes = [{"subject": "c", "stamp": 900, "field": "new", "old": "", "new": "Baby Roseland"},     # born
                   {"subject": "b", "stamp": 800, "field": "household", "old": "", "new": "Roseland"},   # moved in
                   {"subject": "d", "stamp": 700, "field": "gone", "old": "", "new": "Yes", "household": "Roseland"},   # left the save
                   {"subject": "a", "stamp": 650, "field": "career", "old": "", "new": "Science"},       # not about homes
                   {"subject": "e", "stamp": 1100, "field": "new", "old": "", "new": "Later"}]          # after the first state
        got = hoodmap.rebuilt_from_log(first, changes)
        self.assertEqual([(s["stamp"], s["homes"]["11"][2]) for s in got],
                         [(650, ["a", "d"]), (700, ["a"]), (800, ["a", "b"])])   # 650: the save before (any change marks one)
        self.assertEqual({s["source"] for s in got}, {"log"})

    def test_shared_lots_and_same_names_are_kept_apart(self):
        """Audit FE4: households sharing a lot vanished from earlier states, and two households with the same name
        put Sims on the wrong lot."""
        first = {"stamp": 1000, "source": "save", "lots": {"11": ["Flats", 0], "12": ["2 Oak Road", 0]},
                 "homes": {"11": [1, "Roseland", ["a", "b"]], "12": [3, "Oakes", ["o"]]},
                 "homes_more": {"11": [[2, "Roseland", ["s"]]]}}   # a spare who moved out kept the family name
        changes = [{"subject": "b", "stamp": 900, "field": "new", "old": "", "new": "Baby Roseland"},
                   {"subject": "s", "stamp": 800, "field": "household", "old": "Oakes", "new": "Roseland"},
                   {"subject": "x", "stamp": 700, "field": "household", "old": "Roseland", "new": "Oakes"}]
        got = hoodmap.rebuilt_from_log(first, changes)
        before_baby = next(s for s in got if s["stamp"] == 800)
        self.assertEqual(before_baby["homes"]["11"], [1, "Roseland", ["a"]])
        self.assertEqual(before_baby["homes_more"]["11"], [[2, "Roseland", ["s"]]], "the shared-lot household is still there")
        before_move = next(s for s in got if s["stamp"] == 700)
        self.assertEqual(before_move["homes"]["12"], [3, "Oakes", ["o", "s"]], "s goes back to the Oakes")
        self.assertNotIn("11", before_move.get("homes_more", {}), "and the spare's household was empty then")
        self.assertEqual(before_move["homes"]["11"], [1, "Roseland", ["a"]], "x isn't put in a Roseland: two have that name")

    def test_nothing_to_rebuild(self):
        first = {"stamp": 1000, "source": "save", "lots": {}, "homes": {}}
        self.assertEqual(hoodmap.rebuilt_from_log(first, []), [])


if __name__ == "__main__":
    unittest.main()
