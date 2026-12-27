"""(Phase 6, Lot maker stage 2) Empty lots for the game's lot bin (studio/lots.py): the game's lot templates found, the
lot definition read and written back byte for byte, the empty lot made from a template, its plan picture (a JPEG read
back here), the checker's rules (cc_check.check_lot) and the lot bin as a place MadeFolder saves to (the lowest free
cx_ number, the record, Undo). Made-up templates only, in temporary folders; the game's own are read where the
Legacy copy is installed (S2T_TEST_GAME)."""
import os
import shutil
import struct
import tempfile
import unittest

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check, jpegflat, lots
    from studio import dbpf_write as w
except ImportError:   # (a copy without the Studio)
    lots = None

GAME = os.environ.get("S2T_TEST_GAME", r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection")
G = 0xFFFFFFFF


def lot_def(width=3, depth=3, flags=1, name=b"30x30", desc=b"", version=6, kind=0, tail=b""):
    return (bytes(64) + struct.pack("<HII", version, width, depth) + bytes([kind, 1, 0]) + struct.pack("<I", flags)
            + lots._w7(name) + lots._w7(desc) + struct.pack("<I", (width + 1) * (depth + 1))
            + struct.pack("<%df" % ((width + 1) * (depth + 1)), *([0.0] * ((width + 1) * (depth + 1)))) + tail)


def template(width=3, depth=3):
    """A made-up plain template's parts: its lot definition and a few parts of the game's kinds."""
    return [(lots.T_LOTDEF, G, 0, 0, lot_def(width, depth)), (0x4F626A4D, G, 1, 0, b"objm one" * 9),
            (0x2A51171B, G, 0, 0, b"floors" * 20), (0x0A284D0B, G, 5, 0, b"walls" * 30), (0xFC6EB1F7, G, 7, 0x1234, b"shape" * 4)]


def rec(t, cls, body, version=1):
    """A world record as the game writes them: a 64-byte name, its type, version and class name, then its fields."""
    return bytes(64) + struct.pack("<II", t, version) + bytes([len(cls)]) + cls + body


def built_template(w=40, h=30, bumps=()):
    """A made-up template with the records stage 2b builds on (studio/lotwalls.py), at one level as the game's are:
    tile arrays with the street's pavement on x 0-9, empty wall graphs, layers and wall patterns, the floors map with
    the pavement. bumps: corners raised 0.25 m, or {corner: height}."""
    from studio import lotwalls as lw
    n = w * h
    arr = lambda i, cells, levels=1, ww=w, hh=h: (lw.T_ARRAY, G, i, 0, rec(lw.T_ARRAY, b"c3DArray", struct.pack("<3i", ww, hh, levels) + b"".join(cells)))
    floors = [struct.pack("<4H", 1, 1, 1, 1) if x in (0, 9) else bytes(8) for x in range(w) for y in range(h)]
    up = bumps if isinstance(bumps, dict) else dict.fromkeys(bumps, 0.25)
    heights = [struct.pack("<f", up.get((x, y), 0.0)) for x in range(w + 1) for y in range(h + 1)]
    objects = [struct.pack("<II", 1, 7) if k == 5 else bytes(4) for k in range(n)]
    graph = lambda i: (lw.T_GRAPH, G, i, 0, rec(lw.T_GRAPH, b"cWallGraph", struct.pack("<6i", 0, 0, 0, 32, 32, 1) + struct.pack("<5i", 0, 0, 0, 1, 0) + struct.pack("<i", 0), 2))
    smap = lambda i, rows: (lw.T_SMAP, G, i, 0, rec(lw.T_SMAP, b"cStringMap", struct.pack("<I", len(rows)) + b"".join(bytes([len(nm)]) + nm + struct.pack("<HI", k, c) for nm, k, c in rows)))
    return [(lots.T_LOTDEF, G, 0, 0, lot_def(w // 10, h // 10)), (0x4F626A4D, G, 1, 0, b"objm one" * 9),
            arr(0, floors), arr(1, heights, ww=w + 1, hh=h + 1), arr(3, [b"\x01" if x < 10 else b"\x00" for x in range(w) for y in range(h)]),
            arr(9, [bytes(8)] * n), arr(0xA, [bytes(8)] * n), arr(0xB, [bytes(8)] * n), arr(0xC, objects), arr(0x14, [], 0),
            arr(0x15, [b"\x01" * 4] * n)] + [graph(i) for i in (5, 6, 7, 8, 0x13, 0x16, 0x17, 0x18)] + [
            (lw.T_LAYER, G, i, 0, rec(lw.T_LAYER, b"cWallLayer", struct.pack("<i", 0))) for i in (4, 0x12)] + [
            smap(0xD, []), smap(0xE, [(b"sidewalk", 1, 8 * h)]),
            (lw.T_WORLD, G, 0, 0, rec(lw.T_WORLD, b"cWorldDB", struct.pack("<7i", 0, 0, 0, w - 1, h - 1, 0, 0), 4)),
            (lw.T_ROOF, G, 0, 0, bytes(64) + struct.pack("<3I", lw.T_ROOF, 1, 0))]   # (no roofs, at version 1, as every template)


def lw_room(x0, y0, x1, y1):
    """lotwalls.room_walls, for tests that have no lotwalls of their own."""
    from studio import lotwalls
    return lotwalls.room_walls(x0, y0, x1, y1)


def two_rooms():
    """(walls, floors) for stage 3's builder: two rooms side by side sharing a wall, painted differently inside and
    out, two floors, and a patio of floor with no walls."""
    from studio import lotwalls as lw
    out_, in1, in2 = "2cc64250", "ace48517", "2cd905d3"
    walls = []
    for (a, b) in lw.room_walls(12, 12, 16, 16):     # (clockwise: the room on each wall's right)
        walls.append((a, b, in1, out_ if a[0] != 16 or b[0] != 16 else in2))
    for (a, b) in lw.room_walls(16, 12, 19, 16):
        if a[0] == 16 and b[0] == 16:
            continue
        walls.append((a, b, in2, out_))
    floors = {(x, y): "8d5b8978" for x in range(12, 16) for y in range(12, 16)}
    floors.update({(x, y): "acc12d01" for x in range(16, 19) for y in range(12, 16)})
    floors.update({(x, y): "1f0a2b3c" for x in range(12, 19) for y in range(16, 18)})
    return walls, floors


def made(parts=None, name="Maple Corner", desc="A quiet corner."):
    return lots.empty_lot(parts or template(), name, desc)


def dc_values(jpg):
    """Each block's three DC values (Y, Cb, Cr less 128), read back from a jpegflat picture by the standard tables."""
    o = jpg.index(b"\xff\xda")
    o += 2 + struct.unpack_from(">H", jpg, o + 2)[0]
    data = jpg[o:-2].replace(b"\xff\x00", b"\xff")
    bits = "".join(format(b, "08b") for b in data)
    dc = [{v: k for k, v in jpegflat._codes(t).items()} for t in (jpegflat.DC_L, jpegflat.DC_C, jpegflat.DC_C)]
    eob = [jpegflat._codes(t)[0] for t in (jpegflat.AC_L, jpegflat.AC_C, jpegflat.AC_C)]
    at, last, out = 0, [0, 0, 0], []

    def take(table):
        nonlocal at
        for n in range(1, 17):
            k = (int(bits[at:at + n], 2), n)
            if k in table:
                at += n
                return table[k]
        raise AssertionError("not a code")
    w_, h_ = struct.unpack_from(">HH", jpg, jpg.index(b"\xff\xc0") + 5)[::-1]
    for _ in range(((w_ + 7) // 8) * ((h_ + 7) // 8)):
        block = []
        for c in range(3):
            size = take(dc[c])
            v = 0
            if size:
                raw = int(bits[at:at + size], 2)
                at += size
                v = raw if raw >> (size - 1) else raw - (1 << size) + 1
            last[c] += v
            block.append(last[c])
            code, n = eob[c]
            assert int(bits[at:at + n], 2) == code
            at += n
        out.append(tuple(block))
    return out


@unittest.skipIf(lots is None, "Studio isn't part of this copy")
class LotParts(unittest.TestCase):
    def test_the_definition_reads_and_writes_back(self):
        for raw in (lot_def(), lot_def(6, 6, 0x21, b"60x60resi"), lot_def(2, 3, 0x1103, b"Tiny", b"A home", 11, tail=b"\x00\xff\xff\xff\xff\x00\x7d")):
            d = lots.read_def(raw)
            self.assertEqual(lots.def_bytes(d), raw)
        d = lots.read_def(lot_def(4, 5, name=b"x" * 200))
        self.assertEqual((d["width"], d["depth"], d["name"]), (4, 5, b"x" * 200))
        self.assertEqual(lots.def_bytes(d), lot_def(4, 5, name=b"x" * 200))   # (a two-byte length)
        for bad in (lot_def()[:70], lot_def(version=5), lot_def(version=12), lot_def()[:-8]):
            with self.assertRaises(lots.LotError):
                lots.read_def(bad)

    def test_templates_are_found_by_name_the_last_pack_winning(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        for pack, names in (("Base", ["LotTemplate30x30.package", "CommunityLotTemplate40x30.package", "Dorm_05_Permanent.package"]),
                            ("EP2", ["LotTemplate30x30.package", "LotTemplate20x30.package", "BeachLotTemplate60x30.package", "LotTemplate70x30.package"])):
            folder = os.path.join(tmp, pack, "TSData", "Res", "LotTemplates")
            os.makedirs(folder)
            for n in names:
                open(os.path.join(folder, n), "wb").close()
        got = lots.templates(tmp)
        self.assertEqual(sorted(got), [("community", 40, 30), ("home", 20, 30), ("home", 30, 30)])
        self.assertIn(os.path.join("EP2", "TSData"), got[("home", 30, 30)])
        self.assertEqual(lots.templates(os.path.join(tmp, "none")), {})

    def test_an_empty_lot_is_the_template_and_what_bin_lots_add(self):
        lot = made()
        res = {r[:4]: r[4] for r in lot["resources"]}
        for t, g, i, i2, data in template():
            if t != lots.T_LOTDEF:
                self.assertEqual(res[(t, g, i, i2)], data)       # (every part of the game's, byte for byte)
        d = lots.read_def(res[(lots.T_LOTDEF, G, 0, 0)])
        self.assertEqual((d["flags"], d["name"], d["description"], d["width"]), (1, b"Maple Corner", b"A quiet corner.", 3))   # (no "has a house")
        names = res[(lots.T_STRINGS, G, lots.NAME_LIST, 0)]
        self.assertEqual(names[64:70], b"\xfd\xff\x2c\x00\x01M")
        self.assertEqual(names.count(b"Maple Corner\0\0"), 44)
        self.assertEqual(len(names), 64 + 4 + 44 * (1 + 12 + 2))
        self.assertEqual(res[(lots.T_TOKENS, G, 1, 0)], struct.pack("<3I", 0x6F, 0, 0))
        self.assertEqual(res[(lots.T_BINMARK, G, 0, 0)], bytes([1, 0, 1, 0, 0, 0]))
        self.assertEqual(sorted(k[2] for k in res if k[0] == lots.T_PICTURE), list(lots.PICTURES))
        self.assertEqual(len(res), len(template()) + 3 + 5)
        self.assertEqual((lot["width"], lot["depth"]), (30, 30))
        self.assertEqual(w.package_bytes(made()["resources"]), w.package_bytes(lot["resources"]))   # (the same bytes each time)

    def test_names_and_templates_refused(self):
        for name, desc in (("", ""), (" Lot", ""), ("Lot ", ""), ("Café", ""), ("x" * 41, ""), ("Lot", "x" * 301), ("Lot", "naïve"), (3, "")):
            with self.assertRaises(lots.LotError, msg=repr(name)):
                made(name=name, desc=desc)
        made(name="Dee's place (old) & co.", desc="Two lines\nof it.")
        played = template() + [(lots.T_PICTURE, G, lots.PICTURES[0], 0, b"x")]
        named = template() + [(lots.T_STRINGS, G, lots.NAME_LIST, 0, lots.name_list(b"Lot"))]
        binned = [(lots.T_LOTDEF, G, 0, 0, lot_def(flags=3))] + template()[1:]
        for parts in (played, named, binned, template()[1:], template() + [template()[0]], [(t, 0x1C050000, i, i2, d) for t, g, i, i2, d in template()]):
            with self.assertRaises(lots.LotError):
                lots.empty_lot(parts, "Lot")

    def test_the_bin_picture_is_the_plan_it_says(self):
        pic = lots.plan_picture(30, 30)
        self.assertTrue(cc_check._jpeg_ok(pic, 300, 300))
        blocks = dc_values(pic)
        self.assertEqual(len(blocks), 38 * 38)
        at = lambda rgb: tuple(v - 128 for v in jpegflat.ycc(rgb))
        self.assertEqual(blocks[38 * 15 + 19], at((104, 150, 76)))      # (the middle of the lot: grass)
        self.assertEqual(blocks[38 * 33 + 4], at((72, 74, 78)))         # (the street: the front 10 tiles of the lot)
        self.assertEqual(blocks[38 * 36 + 4], at((196, 190, 176)))      # (the pavement on the lot's front edge)
        self.assertEqual(blocks[0], at((152, 146, 134)))                # (around the lot)
        self.assertEqual(blocks[38 * 24 + 4], at((104, 150, 76)))       # (the last grass before the street)
        self.assertEqual(blocks[38 * 25 + 4], at((196, 190, 176)))      # (its pavement)
        flat = jpegflat.blocks_jpeg(16, 8, lambda bx, by: (255, 255, 255) if bx else (0, 0, 0))
        self.assertEqual(dc_values(flat), [tuple(v - 128 for v in jpegflat.ycc((0, 0, 0))), tuple(v - 128 for v in jpegflat.ycc((255, 255, 255)))])
        self.assertNotEqual(lots.plan_picture(60, 20), lots.plan_picture(20, 60))
        # (a lot runs back from the street along its first axis: a 40 x 20 template is 20 along the street and 40
        # back, so the picture is taller than wide, and a floor at the back of the lot (x 35) is near its top; seen
        # from the street, the lot's y runs right to left)
        tall = dc_values(lots.plan_picture(40, 20, floors={(35, 2)}))
        self.assertEqual(tall[38 * 19 + 4], at((152, 146, 134)))       # (beside the lot: not on it)
        self.assertEqual(tall[38 * 33 + 19], at((72, 74, 78)))         # (the street along the foot)
        self.assertEqual(tall[38 * 5 + 26], at((226, 220, 205)))       # (the floor, near the top right)
        with self.assertRaises(ValueError):
            jpegflat.blocks_jpeg(0, 8, lambda bx, by: (0, 0, 0))


@unittest.skipIf(lots is None, "Studio isn't part of this copy")
class LotCheck(unittest.TestCase):
    def raw(self, resources=None):
        return w.package_bytes(resources or made()["resources"])

    def test_a_made_lot_passes(self):
        rep = cc_check.check_lot(self.raw(), template())
        self.assertTrue(rep.ok, rep)
        kinds = sorted(r["kind"] for r in rep.resources)
        self.assertEqual(kinds, ["BIN"] * 3 + ["LOT"] + ["PART"] * 4 + ["PICTURE"] * 5)

    def test_anything_else_is_refused(self):
        res = made()["resources"]
        k = {r[:4]: n for n, r in enumerate(res)}

        def swap(key, data):
            out = list(res)
            out[k[key]] = key + (data,)
            return out
        d = lots.read_def(res[k[(lots.T_LOTDEF, G, 0, 0)]][4])
        cases = {
            "a game part changed": swap((0x4F626A4D, G, 1, 0), b"objm two" * 9),
            "a part left out": [r for r in res if r[0] != 0x2A51171B],
            "a part added": res + [(0x53494D49, G, 1, 0, b"simi")],
            "a picture that isn't a JPEG": swap((lots.T_PICTURE, G, lots.PICTURES[1], 0), b"\x89PNG" + bytes(40)),
            "a picture the wrong size": swap((lots.T_PICTURE, G, lots.PICTURES[2], 0), jpegflat.blocks_jpeg(256, 256, lambda bx, by: (9, 9, 9))),
            "a picture left out": [r for r in res if r[:4] != (lots.T_PICTURE, G, lots.PICTURES[4], 0)],
            "tokens": swap((lots.T_TOKENS, G, 1, 0), struct.pack("<3I", 0x6F, 0, 1)),
            "the bin mark": swap((lots.T_BINMARK, G, 0, 0), bytes(6)),
            "the size changed": swap((lots.T_LOTDEF, G, 0, 0), lots.def_bytes({**d, "width": 4, "corners": [0.0] * 20})),
            "has a house": swap((lots.T_LOTDEF, G, 0, 0), lots.def_bytes({**d, "flags": 3})),
            "the name list another name": swap((lots.T_STRINGS, G, lots.NAME_LIST, 0), lots.name_list(b"Elm Corner")),
            "the name list left out": [r for r in res if r[0] != lots.T_STRINGS],
            "a name it never writes": swap((lots.T_LOTDEF, G, 0, 0), lots.def_bytes({**d, "name": b"Caf\xe9"})),
            "bytes after its fields": swap((lots.T_LOTDEF, G, 0, 0), lots.def_bytes(d) + b"\0"),
            "another group": [(t, 0x1C050000 if t == lots.T_TOKENS else g, i, i2, x) for t, g, i, i2, x in res],
        }
        for what, resources in cases.items():
            with self.subTest(what):
                self.assertFalse(cc_check.check_lot(self.raw(resources), template()).ok)
        self.assertFalse(cc_check.check_lot(self.raw(), template(4, 4)).ok)   # (another template)
        self.assertFalse(cc_check.check_lot(self.raw(), []).ok)
        self.assertFalse(cc_check.check_lot(b"DBPF" + bytes(200), template()).ok)
        self.assertFalse(cc_check.check_lot("not bytes", template()).ok)


@unittest.skipIf(lots is None, "Studio isn't part of this copy")
class LotBin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = os.path.join(self.tmp, "game")
        self.bin = os.path.join(self.game, "LotCatalog")
        os.makedirs(os.path.join(self.game, "Downloads"))
        os.makedirs(self.bin)
        self.open = False
        self.folder = w.MadeFolder(os.path.join(self.game, "Downloads"), os.path.join(self.tmp, "data"), lambda: self.open)

    def put(self, name="Maple Corner"):
        return self.folder.save(None, w.package_bytes(made(name=name)["resources"]), template(), what=name, place="lotcatalog", kind="lot")

    def test_the_lowest_free_number_recorded_and_undone(self):
        for n in ("cx_00000001.package", "cx_00000003.package", "cx_Character_cx_00000002_11f1177b.package", "CX_00000004.package"):
            open(os.path.join(self.bin, n), "wb").close()
        self.assertEqual(self.folder.next_lot(), "cx_00000002.package")
        rec = self.put()
        self.assertEqual((rec["file"], rec["place"], rec["kind"], rec["state"], rec["what"]), ("cx_00000002.package", "lotcatalog", "lot", "saved", "Maple Corner"))
        self.assertTrue(cc_check.check_lot_file(os.path.join(self.bin, "cx_00000002.package"), template()).ok)
        self.assertEqual(self.put("Second")["file"], "cx_00000005.package")
        self.folder.undo("cx_00000002.package", "lotcatalog")
        self.assertFalse(os.path.exists(os.path.join(self.bin, "cx_00000002.package")))
        self.assertTrue(os.path.exists(os.path.join(self.bin, "cx_00000005.package")))
        self.assertEqual(self.folder.next_lot(), "cx_00000002.package")
        self.assertEqual(os.listdir(os.path.join(self.game, "Downloads")), [])   # (nothing in Downloads)

    def test_refused_while_open_without_a_bin_or_named_or_bad(self):
        self.open = True
        with self.assertRaisesRegex(w.Refused, "The Sims 2 is open, and it reads its lot bin"):
            self.put()
        self.open = False
        with self.assertRaisesRegex(w.Refused, "numbers the lots"):
            self.folder.save("cx_00000009", w.package_bytes(made()["resources"]), template(), place="lotcatalog", kind="lot")
        res = made()["resources"] + [(0x53494D49, G, 1, 0, b"simi")]
        with self.assertRaisesRegex(w.Refused, "lot template doesn't"):
            self.folder.save(None, w.package_bytes(res), template(), place="lotcatalog", kind="lot")
        shutil.rmtree(self.bin)
        with self.assertRaisesRegex(w.Refused, "LotCatalog"):
            self.put()
        self.assertEqual(self.folder.next_lot(), "cx_00000001.package")
        self.assertEqual(self.folder.manifest()["made"], [])

    def test_changes_to_your_game_lists_it_with_undo(self):
        import gamechanges
        import madefiles
        data = os.path.join(self.tmp, "tracker data")
        self.folder = w.MadeFolder(os.path.join(self.game, "Downloads"), os.path.dirname(os.path.dirname(madefiles.record_path(data, self.game))), lambda: False)
        self.put()
        rows = gamechanges._made(data, self.game, True, 2e9)
        self.assertEqual([(r["what"], r["detail"], r["undo"]) for r in rows],
                         [("Lot Maple Corner put in the lot bin", "Lot maker · LotCatalog\\cx_00000001.package",
                           {"kind": "made", "route": "/api/studio/lots/undo", "file": "cx_00000001.package", "place": "lotcatalog"})])


@unittest.skipIf(lots is None, "Studio isn't part of this copy")
class LotRoom(unittest.TestCase):
    """(stage 2b) One room of ordinary walls with a floor, studio/lotwalls.py, and its check."""
    def setUp(self):
        from studio import lotwalls
        self.lw = lotwalls
        self.parts = built_template()
        self.lot = lotwalls.walled_lot(self.parts, "Room test", "", (16, 12, 22, 16), "2cd905d3", "8d5b8978")
        self.res = {(r[0], r[2]): r[4] for r in self.lot["resources"]}

    def test_rooms_are_filled_from_the_walls(self):
        lw = self.lw
        walls = lw.room_walls(2, 2, 5, 4) + lw.room_walls(5, 2, 7, 4)
        room = lw.rooms_of(10, 8, walls)
        self.assertEqual((room[0][0], room[3][3], room[6][2], room[7][3], room[9][7]), (0, 1, 2, 0, 0))
        self.assertEqual({room[x][y] for x in range(2, 5) for y in range(2, 4)}, {1})
        stub = lw.rooms_of(10, 8, [((3, 2), (3, 3))])     # (a wall on its own makes no room)
        self.assertEqual({v for col in stub for v in col}, {0})
        self.assertEqual(lw.side_room(room, 10, 8, (2, 2), (2, 3), True), 1)    # (going +y: +x on the right)
        self.assertEqual(lw.side_room(room, 10, 8, (2, 2), (2, 3), False), 0)
        self.assertEqual(lw.side_room(room, 10, 8, (3, 2), (2, 2), True), 1)    # (going -x: +y on the right)
        self.assertEqual(lw.side_room(room, 10, 8, (5, 3), (5, 2), True), 1)    # (between the two rooms)
        self.assertEqual(lw.side_room(room, 10, 8, (5, 3), (5, 2), False), 2)
        for a, b in walls[:4]:
            self.assertNotEqual(lw.side_room(room, 10, 8, a, b, True), 0)       # (room_walls goes round with it on the right)

    def test_the_room_is_written_as_the_games_lots_have_it(self):
        lw, res = self.lw, self.res
        g5, g7, g18, g16 = (lw.read_graph(res[(lw.T_GRAPH, i)]) for i in (5, 7, 0x18, 0x16))
        self.assertEqual((len(g5["nodes"]), len(g5["walls"]), g5["rooms"], g5["next"]), (20, 20, [0, 1], (21, 21)))
        self.assertEqual({(w[2], w[4]) for w in g5["walls"]}, {(1, 0)})
        self.assertEqual({(w[2], w[4]) for w in g18["walls"] + g16["walls"]}, {(0, 0)})
        self.assertEqual((g18["rooms"], g7["walls"]), ([0], g5["walls"]))
        self.assertEqual(lw.read_graph(res[(lw.T_GRAPH, 8)])["walls"], [])       # (the graphs it doesn't use stay empty)
        for i in lw.ARRAYS:
            self.assertEqual(lw.read_array(res[(lw.T_ARRAY, i)])["levels"], 1 if i == 0x14 else 2)
        m = lw.read_array(res[(lw.T_ARRAY, 0xA)])
        self.assertEqual(m["cells"][16 * 30 + 12], struct.pack("<4H", 1, 1, 1, 1))
        self.assertEqual((m["cells"][15 * 30 + 12], m["cells"][16 * 30 + 16]), (bytes(8), bytes(8)))
        heights = lw.read_array(res[(lw.T_ARRAY, 1)])["cells"]
        self.assertEqual(struct.unpack("<f", heights[41 * 31 + 5])[0], 3.0)
        self.assertEqual(lw.read_array(res[(lw.T_ARRAY, 3)])["cells"][1200 + 5], b"\x01")   # (the street strip, up a level)
        self.assertEqual(lw.read_array(res[(lw.T_ARRAY, 0x14)])["cells"][0], b"\xff" * 16)
        world = lw.read_world(res[(lw.T_WORLD, 0)])                     # (r15: the levels the game loads)
        self.assertEqual((world["fields"], world["rest"]), ([0, 0, 0, 39, 29, 1], bytes(4)))
        self.assertEqual({struct.unpack("<6i", lw.read_graph(res[(lw.T_GRAPH, i)])["head"])[5] for i in (5, 6, 7, 8, 0x13, 0x16, 0x17, 0x18)}, {2})   # (all of them, r52)
        lay = lw.read_layer(res[(lw.T_LAYER, 4)])["rows"]
        self.assertEqual(sorted(lay), [(k, 1, 0, 0) for k in range(1, 21)])
        self.assertEqual(lw.read_smap(res[(lw.T_SMAP, 0xD)])["rows"], [("2cd905d3", 0, 40)])
        self.assertEqual(lw.read_smap(res[(lw.T_SMAP, 0xE)])["rows"], [("sidewalk", 1, 240), ("8d5b8978", 2, 96)])
        floor = lw.read_array(res[(lw.T_ARRAY, 0)])["cells"]
        self.assertEqual((floor[16 * 30 + 12], floor[22 * 30 + 12], floor[0]), (struct.pack("<4H", 2, 2, 2, 2), bytes(8), struct.pack("<4H", 1, 1, 1, 1)))
        self.assertEqual(lots.read_def(res[(lots.T_LOTDEF, 0)])["flags"], 3)   # ("has a house")
        self.assertEqual(self.lot["room"], (16, 12, 22, 16))
        rep = cc_check.check_lot(w.package_bytes(self.lot["resources"]), self.parts)
        self.assertTrue(rep.ok, rep)
        self.assertEqual(sum(1 for r in rep.resources if r["kind"] == "BUILT"), 21)   # (with the three empty graphs, r52)

    def test_only_flat_ground_well_inside_the_lot(self):
        lw = self.lw
        flat = [0.0] * (41 * 31)
        self.assertEqual(lw.flat_spot(flat, 40, 30, 4, 4), (18, 13, 22, 17))
        self.assertEqual(lw.flat_spot(flat, 40, 30, 20, 10), (11, 10, 31, 20))
        # (r25: 11 tiles clear of the street edge, x 0, and 2 of the others: 27 x 26 on a 4 x 3 lot)
        self.assertEqual(lw.flat_spot(flat, 40, 30, 27, 26), (11, 2, 38, 28))
        self.assertIsNone(lw.flat_spot(flat, 40, 30, 28, 4))
        self.assertIsNone(lw.flat_spot(flat, 40, 30, 4, 27))
        self.assertEqual(lw.flat_spot([0.0] * (21 * 31), 20, 30, 7, 2), (11, 14, 18, 16))   # (2 x 3: 7 back from the street)
        self.assertIsNone(lw.flat_spot([0.0] * (21 * 31), 20, 30, 8, 2))
        self.assertEqual((lw.EDGE, lw.FRONT), (2, 11))
        bumpy = list(flat)
        bumpy[20 * 31 + 15] = 0.25
        self.assertEqual(lw.flat_spot(bumpy, 40, 30, 4, 4), (15, 13, 19, 17))  # (the nearest flat spot to the middle, the first of two)
        for room in ((9, 12, 14, 16), (10, 12, 14, 16), (16, 12, 39, 16), (16, 12, 17, 16), (16, 25, 20, 29), (16, 1, 20, 5)):
            with self.assertRaises(lots.LotError):
                lw.walled_lot(self.parts, "Room test", "", room, "2cd905d3", "8d5b8978")
        extra = self.parts + [(lw.T_ARRAY, G, 0x1B, 0, self.parts[[p[:3] for p in self.parts].index((lw.T_ARRAY, G, 9))][4])]
        with self.assertRaises(lots.LotError):                           # (an array it wouldn't grow)
            lw.walled_lot(extra, "Room test", "", (16, 12, 22, 16), "2cd905d3", "8d5b8978")
        for wall, floor in (("2CD905D3", "8d5b8978"), ("2cd905d", "8d5b8978"), ("2cd905d3", "00000000"), ("2cd905d3", 5)):
            with self.assertRaises(lots.LotError):
                lw.walled_lot(self.parts, "Room test", "", (16, 12, 22, 16), wall, floor)

    def test_a_room_right_at_the_new_edges(self):
        lot = self.lw.walled_lot(self.parts, "Room test", "", (11, 2, 38, 28), "2cd905d3", "8d5b8978")
        rep = cc_check.check_lot(w.package_bytes(lot["resources"]), self.parts)
        self.assertTrue(rep.ok, rep)

    def test_a_played_lots_leftovers_come_out(self):
        lw, plain = self.lw, self.parts
        name = lambda t, i, s: (t, G, i, 0, b"\x01\x00cResource" + bytes(20) + s + bytes(30))
        left = [(lots.T_BINMARK, G, 0, 0, lots.BINMARK)] + [(lots.T_PICTURE, G, k, 0, b"jpeg") for k in (0x35CA0000, 0x35CA0001, 0x35CA0002)] \
            + [name(lots.T_CRES, 0xFFFB4CD4, b"N004_Lot4!imposter_cres"), name(lots.T_TXMT, 0xFFA2AFC7, b"n004_lot4!terrainmaterial_txmt"),
               name(lots.T_TXTR, 0xFF885F70, b"N004_Lot4!terrain_txtr")]
        with self.assertRaises(lots.LotError):
            lots.plain_def(plain + left)
        self.assertEqual(lots.without_leftovers(plain + left), plain)
        self.assertIs(lots.without_leftovers(plain), plain)
        lots.plain_def(lots.without_leftovers(plain + left))
        other = name(lots.T_TXTR, 0x12, b"wood_floor_txtr")          # (a texture of its own stays)
        self.assertIn(other, lots.without_leftovers(plain + left + [other]))
        i3 = [p[:3] for p in plain].index((lw.T_ARRAY, G, 3))
        a = lw.read_array(plain[i3][4])
        wrong = dict(a, w=a["h"], h=a["w"]) if a["w"] != a["h"] else dict(a, w=a["w"] - 1, cells=a["cells"][a["h"]:])
        bad = plain[:i3] + [plain[i3][:4] + (lw.array_bytes(wrong),)] + plain[i3 + 1:]
        self.assertEqual(lots.without_leftovers(bad + left), bad + left)      # (the base game's copies: the street strip the wrong size)
        with self.assertRaises(lots.LotError):
            lots.plain_def(lots.without_leftovers(bad + left))

    def test_the_check_refuses_rooms_that_dont_add_up(self):
        lw, res = self.lw, self.res
        keys = {(r[0], r[2]): r[:4] for r in self.lot["resources"]}

        def changed(key, how):
            got = dict(res)
            got[key] = how(got[key])
            return w.package_bytes([keys[k] + (v,) for k, v in got.items()])

        def edit(reader, writer, fn):
            def go(raw):
                x = reader(raw)
                fn(x)
                return writer(x)
            return go
        cell = lambda a, k, v: a["cells"].__setitem__(k, v)
        cases = {
            "a hole in the room": ((lw.T_ARRAY, 9), edit(lw.read_array, lw.array_bytes, lambda a: cell(a, 18 * 30 + 13, bytes(8)))),
            "a room field wrong": ((lw.T_GRAPH, 6), edit(lw.read_graph, lw.graph_bytes, lambda g: g["walls"].__setitem__(0, g["walls"][0][:2] + (0,) + g["walls"][0][3:]))),
            "a corner no wall uses": ((lw.T_GRAPH, 5), edit(lw.read_graph, lw.graph_bytes, lambda g: g["nodes"].append((max(n[0] for n in g["nodes"]) + 1, 20.0, 15.0, 0)))),
            "a wall left out of 5": ((lw.T_GRAPH, 5), edit(lw.read_graph, lw.graph_bytes, lambda g: g["walls"].pop())),
            "rooms in 0x18": ((lw.T_GRAPH, 0x18), edit(lw.read_graph, lw.graph_bytes, lambda g: g.update(rooms=[0, 1]))),
            "the floor count": ((lw.T_SMAP, 0xE), edit(lw.read_smap, lw.smap_bytes, lambda m: m["rows"].__setitem__(-1, ("8d5b8978", 2, 4)))),
            "a floor outside": ((lw.T_ARRAY, 0), edit(lw.read_array, lw.array_bytes, lambda a: cell(a, 3 * 30 + 3, struct.pack("<4H", 2, 2, 2, 2)))),
            "a height changed": ((lw.T_ARRAY, 1), edit(lw.read_array, lw.array_bytes, lambda a: cell(a, 40 * 31, struct.pack("<f", 9.0)))),
            "an object moved": ((lw.T_ARRAY, 0xC), edit(lw.read_array, lw.array_bytes, lambda a: (cell(a, 5, bytes(4)), cell(a, 6, struct.pack("<II", 1, 7))))),
            "a pattern not named by GUID": ((lw.T_SMAP, 0xD), edit(lw.read_smap, lw.smap_bytes, lambda m: m["rows"].__setitem__(0, ("Paste", 0, 40)))),
            "a fence in the layer": ((lw.T_LAYER, 4), edit(lw.read_layer, lw.layer_bytes, lambda l: l["rows"].__setitem__(0, (l["rows"][0][0], 0x12345678, 0, 0)))),
            "no house flag": ((lots.T_LOTDEF, 0), lambda raw: lots.def_bytes({**lots.read_def(raw), "flags": 1})),
            "the world still one level": ((lw.T_WORLD, 0), edit(lw.read_world, lw.world_bytes, lambda x: x["fields"].__setitem__(5, 0))),
            "a graph still one level": ((lw.T_GRAPH, 7), edit(lw.read_graph, lw.graph_bytes, lambda g: g.update(head=struct.pack("<6i", 0, 0, 0, 32, 32, 1)))),
            "a wall near the edge": ((lw.T_GRAPH, 5), edit(lw.read_graph, lw.graph_bytes, lambda g: g["nodes"].__setitem__(0, (g["nodes"][0][0], 3.0, 12.0, 0)))),
        }
        for what, (key, how) in cases.items():
            with self.subTest(what):
                self.assertFalse(cc_check.check_lot(changed(key, how), self.parts).ok)
        self.assertIn("a wall corner has no wall", str(cc_check.check_lot(changed(*cases["a corner no wall uses"]), self.parts).problems))
        house = changed((lots.T_LOTDEF, 0), lambda raw: raw)       # (the empty lot with only the house flag)
        self.assertTrue(cc_check.check_lot(house, self.parts).ok)
        empty = made(self.parts)
        d = {(r[0], r[2]): r for r in empty["resources"]}
        with_flag = [r if r[0] != lots.T_LOTDEF else r[:4] + (lots.def_bytes({**lots.read_def(r[4]), "flags": 3}),) for r in empty["resources"]]
        self.assertFalse(cc_check.check_lot(w.package_bytes(with_flag), self.parts).ok)    # (a house flag with nothing built)
        del d



class LotLevelled(unittest.TestCase):
    """(18 Dec 2026) The game's home templates have gently uneven ground; the writer levels it under building as Build
    mode does (r33: walls and floors always stand on level corners; r68: up to 5 steps of 0.1875 m)."""
    def setUp(self):
        from studio import lotwalls
        self.lw = lotwalls

    def test_each_group_goes_to_its_highest_corner(self):
        lw = self.lw
        w, h = 4, 3
        z = [0.0] * ((w + 1) * (h + 1))
        z[1 * 4 + 1], z[2 * 4 + 1] = 0.375, -0.1875
        cells = [struct.pack("<f", v) for v in z]
        out = [struct.unpack("<f", c)[0] for c in lw.level_ground(cells, w, h, {(1, 1), (2, 1), (1, 2), (2, 2), (4, 3)})]
        self.assertEqual([out[x * 4 + y] for x, y in ((1, 1), (2, 1), (1, 2), (2, 2))], [0.375] * 4)
        self.assertEqual(out[4 * 4 + 3], 0.0)                           # (a group of its own keeps its height)
        self.assertEqual(out[0], 0.0)                                   # (ground not built on is left alone)
        z[2 * 4 + 2] = 0.375 - 1.125                                    # (6 steps: too steep, as the game says past 5)
        with self.assertRaises(lots.LotError) as e:
            lw.level_ground([struct.pack("<f", v) for v in z], w, h, {(1, 1), (2, 1), (1, 2), (2, 2)})
        self.assertEqual(e.exception.steep, [(1, 1)])                   # (1007: the tile that's out of step, for the plan to show)
        self.assertEqual(lw.STEEP, 5 * 0.1875)
        # (1034) two buildings on ground too steep are both said, and walls with no floor by their corners, having no whole tile
        w, h = 8, 3
        z = [0.0] * ((w + 1) * (h + 1))
        z[2 * 4 + 2] = z[7 * 4 + 1] = 1.125
        room = {(1, 1), (2, 1), (3, 1), (1, 2), (2, 2), (3, 2)}
        with self.assertRaises(lots.LotError) as e:
            lw.level_ground([struct.pack("<f", v) for v in z], w, h, room | {(5, 1), (6, 1), (7, 1)})
        self.assertEqual((e.exception.steep, e.exception.steep_corners), ([(1, 1), (2, 1)], [(2, 2), (7, 1)]))

    def test_a_room_on_bumpy_ground_is_levelled_and_the_storey_follows(self):
        lw = self.lw
        parts = built_template(bumps={(20, 15)})
        walls, floors = two_rooms()
        bumpy = walls + [((19, 15), (20, 15), "2cd905d3", "2cd905d3")]
        lot = lw.built_lot(parts, "Levelled", "", bumpy, floors, level=True)
        res = {(r[0], r[2]): r[4] for r in lot["resources"]}
        a = lw.read_array(res[(lw.T_ARRAY, 1)])
        z = [struct.unpack("<f", c)[0] for c in a["cells"]]
        self.assertEqual((z[19 * 31 + 15], z[20 * 31 + 15]), (0.25, 0.25))   # (the wall's two ends level, at the bump)
        n = 41 * 31
        self.assertEqual(z[12 * 31 + 12], 0.25)                         # (joined to it by the rooms' walls: one height)
        self.assertEqual((z[n + 19 * 31 + 15], z[n + 30 * 31 + 25]), (3.25, 3.0))   # (the level above: + 3 m over each)
        self.assertEqual(z[30 * 31 + 25], 0.0)
        src = {(r[0], r[1], r[2], r[3]): r[4] for r in parts}
        t = lw.read_array(src[[k for k in src if k[0] == lw.T_ARRAY and k[2] == 1][0]])
        lw.grow(t, 1)
        lw._check_levelled(a, t)                                        # (as written: passes)
        for k, v in ((19 * 31 + 15, 0.0), (19 * 31 + 15, 0.25 - 0.5), (1 * 31 + 1, 0.25)):   # (lowered; outside the area)
            bad = dict(a, cells=list(a["cells"]))
            bad["cells"][k] = struct.pack("<f", v)
            if k == 19 * 31 + 15 and v == 0.0:
                bad["cells"][n + k] = struct.pack("<f", 3.0)
                bad["cells"][20 * 31 + 15] = struct.pack("<f", -0.5)
            with self.assertRaises(lw.Bad):
                lw._check_levelled(bad, t)
        flat = lw.built_lot(parts, "Levelled", "", walls, floors, level=True)   # (nothing over the bump: as without)
        self.assertEqual(sorted(flat["resources"]), sorted(lw.built_lot(parts, "Levelled", "", walls, floors)["resources"]))


class LotBuilt(unittest.TestCase):
    """(stage 3) The builder's plan: any whole-tile walls with a covering each side, several rooms, floors of their own
    (lotwalls.built_lot), and its check."""
    def setUp(self):
        from studio import lotwalls
        self.lw = lotwalls
        self.parts = built_template()
        self.walls, self.floors = two_rooms()
        self.lot = lotwalls.built_lot(self.parts, "Two rooms", "", self.walls, self.floors)
        self.res = {(r[0], r[2]): r[4] for r in self.lot["resources"]}

    def test_two_rooms_and_a_patio(self):
        lw, res = self.lw, self.res
        self.assertEqual(self.lot["rooms"], 2)
        g5 = lw.read_graph(res[(lw.T_GRAPH, 5)])
        self.assertEqual((len(g5["walls"]), g5["rooms"]), (26, [0, 1, 2]))
        nodes = {n[0]: n[1:3] for n in g5["nodes"]}
        shared = [w_ for w_ in g5["walls"] if nodes[w_[1]][0] == 16 and nodes[w_[3]][0] == 16]
        self.assertEqual({(w_[2], w_[4]) for w_ in shared}, {(1, 2)})        # (room 1 on its right going down, 2 on its left)
        names = {i: n for n, i, _ in lw.read_smap(res[(lw.T_SMAP, 0xD)])["rows"]}
        lay = {r[0]: (names[r[2]], names[r[3]]) for r in lw.read_layer(res[(lw.T_LAYER, 4)])["rows"]}
        self.assertEqual({lay[w_[0]] for w_ in shared}, {("ace48517", "2cd905d3")})
        self.assertEqual(sorted((n, c) for n, _, c in lw.read_smap(res[(lw.T_SMAP, 0xD)])["rows"]),
                         [("2cc64250", 22), ("2cd905d3", 14), ("ace48517", 16)])
        self.assertEqual([(n, c) for n, _, c in lw.read_smap(res[(lw.T_SMAP, 0xE)])["rows"]],
                         [("sidewalk", 240), ("8d5b8978", 64), ("acc12d01", 48), ("1f0a2b3c", 56)])
        rooms = lw.read_array(res[(lw.T_ARRAY, 0xB)])["cells"]
        self.assertEqual([struct.unpack("<4H", rooms[x * 30 + 14])[0] for x in (11, 13, 17, 19)], [0, 1, 2, 0])
        self.assertEqual(struct.unpack("<4H", rooms[13 * 30 + 16])[0], 0)       # (the patio is outside)
        self.assertEqual(lw.read_world(res[(lw.T_WORLD, 0)])["fields"][5], 1)
        rep = cc_check.check_lot(w.package_bytes(self.lot["resources"]), self.parts)
        self.assertTrue(rep.ok, rep)

    def test_a_house_made_by_an_older_version_still_passes(self):
        """(1114) the check has grown since 8.50, and Put it back runs it again on lots made then: this one was made by 8.50's own code."""
        import base64
        import zlib
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "old_files", "8.50", "two_rooms.txt"), encoding="ascii") as f:
            raw = zlib.decompress(base64.b85decode("".join(f.read().split())))
        rep = cc_check.check_lot(raw, self.parts)
        self.assertTrue(rep.ok, rep)

    def test_floors_on_their_own(self):
        lw = self.lw
        lot = lw.built_lot(self.parts, "Patio", "", [], {(x, 19): "1f0a2b3c" for x in range(12, 20)})
        res = {(r[0], r[2]): r[4] for r in lot["resources"]}
        self.assertEqual((lw.read_graph(res[(lw.T_GRAPH, 5)])["walls"], lot["rooms"]), ([], 0))
        self.assertEqual(struct.unpack("<6i", lw.read_graph(res[(lw.T_GRAPH, 5)])["head"])[5], 2)
        self.assertTrue(cc_check.check_lot(w.package_bytes(lot["resources"]), self.parts).ok)
        # (a level added and the house flag, but nothing on it: refused)
        bare = dict(res)
        a = lw.read_array(bare[(lw.T_ARRAY, 0)])
        a["cells"] = [bytes(8) if c == struct.pack("<4H", 2, 2, 2, 2) else c for c in a["cells"]]
        bare[(lw.T_ARRAY, 0)] = lw.array_bytes(a)
        fm = lw.read_smap(bare[(lw.T_SMAP, 0xE)])
        fm["rows"] = fm["rows"][:1]
        bare[(lw.T_SMAP, 0xE)] = lw.smap_bytes(fm)
        keys = {(r[0], r[2]): r[:4] for r in lot["resources"]}
        rep = cc_check.check_lot(w.package_bytes([keys[k] + (v,) for k, v in bare.items()]), self.parts)
        self.assertFalse(rep.ok)
        self.assertIn("nothing built on it", " ".join(rep.problems))

    def test_plans_it_refuses(self):
        lw, walls, floors = self.lw, self.walls, self.floors
        bad = {
            "nothing": ([], {}),
            "a wall two tiles long": ([((12, 12), (14, 12), "2cc64250", "2cc64250")], {}),
            "a slanted wall": ([((12, 12), (13, 13), "2cc64250", "2cc64250")], {}),
            "a wall near the edge": ([((9, 12), (10, 12), "2cc64250", "2cc64250")], {}),
            "two walls in one place": (walls + [(walls[0][1], walls[0][0], "2cc64250", "2cc64250")], floors),
            "a wall at half a tile": ([((12.5, 12), (13.5, 12), "2cc64250", "2cc64250")], {}),
            "a covering not by GUID": ([((12, 12), (13, 12), "Paste", "2cc64250")], {}),
            "a floor near the edge": ([], {(38, 12): "8d5b8978"}),
            "a floor near the side": ([], {(20, 28): "8d5b8978"}),
            "a floor on the street's back row": ([], {(10, 12): "8d5b8978"}),
            "a wall on the street's back line": ([((10, 12), (10, 13), "2cc64250", "2cc64250")], {}),
            "a floor by name": ([], {(12, 12): "Carpet"}),
        }
        for what, (wl, fl) in bad.items():
            with self.subTest(what), self.assertRaises(lots.LotError):
                lw.built_lot(self.parts, "Bad", "", wl, fl)

    def test_roofs(self):
        """(stage 3b) Roofs over the two rooms and the patio, in one covering, as the game's roof tool writes them
        (research r16 Q3): version 3, a 44-byte row each at the ceiling level, the shape's style and catalogue id."""
        lw = self.lw
        roofs = [((12, 11), (16, 17), "gable"), ((16, 11), (20, 17), "hipped"), ((12, 17), (19, 19), "tall")]
        lot = lw.built_lot(self.parts, "Roofed", "", self.walls, self.floors, roofs, 0x0CDCC049)
        res = {(r[0], r[2]): r[4] for r in lot["resources"]}
        rf = lw.read_roofs(res[(lw.T_ROOF, 0)])
        self.assertEqual((rf["version"], len(res[(lw.T_ROOF, 0)])), (3, 76 + 3 * 44))
        self.assertEqual([struct.unpack("<iffiffiiIfi", r) for r in rf["rows"]], [
            (1, 12.0, 11.0, 1, 16.0, 17.0, 1, 4, 0x0CDCC049, 0.5, 3),
            (2, 16.0, 11.0, 1, 20.0, 17.0, 1, 5, 0x0CDCC049, 0.5, 4),
            (3, 12.0, 17.0, 1, 19.0, 19.0, 1, 3, 0x0CDCC049, 0.5, 2)])
        self.assertTrue(cc_check.check_lot(w.package_bytes(lot["resources"]), self.parts).ok)
        # (drawn from either corner, it's the same roof; with none, the template's record is kept as it is)
        flipped = lw.built_lot(self.parts, "Roofed", "", self.walls, self.floors, [(b, a, s) for a, b, s in roofs], 0x0CDCC049)
        self.assertEqual({(r[0], r[2]): r[4] for r in flipped["resources"]}[(lw.T_ROOF, 0)], res[(lw.T_ROOF, 0)])
        # (17 Dec: the 2 x 3 and 3 x 2 templates of every pack after the base game have an empty record at version 2;
        # the roofs written over it are the same)
        v2 = [r[:4] + (bytes(64) + struct.pack("<3I", lw.T_ROOF, 2, 0),) if r[0] == lw.T_ROOF else r for r in self.parts]
        on_v2 = lw.built_lot(v2, "Roofed", "", self.walls, self.floors, roofs, 0x0CDCC049)
        self.assertEqual({(r[0], r[2]): r[4] for r in on_v2["resources"]}[(lw.T_ROOF, 0)], res[(lw.T_ROOF, 0)])
        self.assertTrue(cc_check.check_lot(w.package_bytes(on_v2["resources"]), v2).ok, "and the checker takes them")
        full = [r[:4] + (bytes(64) + struct.pack("<3I", lw.T_ROOF, 2, 1) + bytes(40),) if r[0] == lw.T_ROOF else r for r in self.parts]
        with self.assertRaises(lots.LotError):   # (one with roofs of its own isn't written over)
            lw.built_lot(full, "Roofed", "", self.walls, self.floors, roofs, 0x0CDCC049)
        tmpl = {(r[0], r[2]): r[4] for r in self.parts}[(lw.T_ROOF, 0)]
        self.assertEqual(self.res[(lw.T_ROOF, 0)], tmpl)
        only = lw.built_lot(self.parts, "Just a roof", "", [], {}, roofs[:1])
        self.assertTrue(cc_check.check_lot(w.package_bytes(only["resources"]), self.parts).ok)
        # (refused: a roof the tracker doesn't write, two coverings, one past the edge, a level up)
        keys = {(r[0], r[2]): r[:4] for r in lot["resources"]}
        def tampered(fix):
            rows = [list(struct.unpack("<iffiffiiIfi", r)) for r in rf["rows"]]
            fix(rows)
            raw = res[(lw.T_ROOF, 0)][:76] + b"".join(struct.pack("<iffiffiiIfi", *r) for r in rows)
            got = {**res, (lw.T_ROOF, 0): raw}
            return cc_check.check_lot(w.package_bytes([keys[k] + (v,) for k, v in got.items()]), self.parts)
        for what, fix in {"two coverings": lambda r: r[1].__setitem__(8, 7),
                          "a shape's id that isn't its style's": lambda r: r[0].__setitem__(10, 4),
                          "past the edge": lambda r: r[2].__setitem__(4, 39.0),
                          "a level up": lambda r: r[0].__setitem__(3, 2),
                          "half a tile": lambda r: r[0].__setitem__(1, 12.5)}.items():
            with self.subTest(what):
                self.assertFalse(tampered(fix).ok)
        bad = {"a roof with no width": [((12, 12), (12, 16), "gable")], "a roof near the edge": [((5, 12), (14, 16), "gable")],
               "a roof the tracker doesn't know": [((12, 12), (14, 16), "mansard")],
               "a roof at half a tile": [((12.5, 12), (14, 16), "gable")], "too many roofs": [((12, 12), (13, 13), "gable")] * 65}
        for what, rl in bad.items():
            with self.subTest(what), self.assertRaises(lots.LotError):
                lw.built_lot(self.parts, "Bad", "", self.walls, self.floors, rl)
        with self.assertRaises(lots.LotError):
            lw.built_lot(self.parts, "Bad", "", self.walls, self.floors, roofs, "0cdcc049")

    def test_every_wall_graph_has_the_levels(self):
        """(17 Dec, roofs not drawn in Sitting 3, heavy research r52) every wall graph says the lot's levels, the empty
        ones too (8, 0x13, 0x17 here), as in every game lot and template: the world record's top + 1. Before, only the
        five the walls go in were raised, so a roofed lot's graphs disagreed with each other."""
        lw = self.lw
        up_walls = [(a, b, "ace48517", "2cc64250", 1) for a, b in lw.room_walls(12, 12, 16, 16)]
        for walls, roofs in ((self.walls, [((12, 11), (16, 17), "gable")]), (self.walls + up_walls, [((12, 12), (16, 16), "hipped", 1)])):
            floors = self.floors if walls is self.walls else {**self.floors, **{(x, y, 1): "acc12d01" for x in range(12, 16) for y in range(12, 16)}}
            lot = lw.built_lot(self.parts, "Levels", "", walls, floors, roofs, 0x0CDCC049)
            res = {(r[0], r[2]): r[4] for r in lot["resources"]}
            top = lw.read_world(res[(lw.T_WORLD, 0)])["fields"][5]
            graphs = {i: struct.unpack("<6i", lw.read_graph(b)["head"])[5] for (t, i), b in res.items() if t == lw.T_GRAPH}
            self.assertEqual(sorted(graphs), [5, 6, 7, 8, 0x13, 0x16, 0x17, 0x18])
            self.assertEqual(set(graphs.values()), {top + 1})
            for i in (8, 0x13) + ((0x17,) if roofs[0][2] == "hipped" else ()):   # (still empty: only the head changes)
                g = lw.read_graph(res[(lw.T_GRAPH, i)])
                self.assertEqual((g["nodes"], g["walls"], g["rooms"]), ([], [], [0]))
            self.assertTrue(cc_check.check_lot(w.package_bytes(lot["resources"]), self.parts).ok)

    def test_a_gables_ends_are_walled(self):
        """(17 Dec, Sitting 3: the gables' ends were open) each gable's two ends get roof walls as the game's own roof
        tool writes them: type 3, "blank" both sides, on the roof's level, in graphs 5, 7 and 0x18 after the ordinary
        walls and on their own in 0x17 numbered from 0, not in 6 or 0x16. Which sides, from 115 gables in the played
        Legacy neighbourhoods: a gable wider in x (or square) has its ends on the x sides, one deeper in y on the y
        sides; a tall gable the other way round. A hipped roof has none, and nor does an end where a wall stands."""
        lw = self.lw
        self.assertEqual(lw.gable_ends([((12, 11), (16, 13), "gable", 0)]),
                         [((12, 11), (12, 12), 1), ((12, 12), (12, 13), 1), ((16, 11), (16, 12), 1), ((16, 12), (16, 13), 1)])
        self.assertEqual(lw.gable_ends([((12, 11), (14, 15), "gable", 0)]),
                         [((12, 11), (13, 11), 1), ((13, 11), (14, 11), 1), ((12, 15), (13, 15), 1), ((13, 15), (14, 15), 1)])
        self.assertEqual(lw.gable_ends([((12, 11), (14, 13), "gable", 1)])[0], ((12, 11), (12, 12), 2))       # (square: x sides)
        self.assertEqual(lw.gable_ends([((12, 11), (16, 13), "tall", 0)])[0], ((12, 11), (13, 11), 1))       # (tall: y sides)
        self.assertEqual(lw.gable_ends([((12, 11), (14, 15), "tall", 0)])[0], ((12, 11), (12, 12), 1))
        self.assertEqual(lw.gable_ends([((12, 11), (14, 13), "tall", 0)])[0], ((12, 11), (13, 11), 1))       # (square: y sides)
        self.assertEqual(lw.gable_ends([((12, 11), (16, 13), "hipped", 0)]), [])
        roofs = [((12, 12), (16, 16), "gable"), ((16, 12), (20, 16), "hipped")]   # (over two_rooms' two rooms)
        lot = lw.built_lot(self.parts, "Gables", "", self.walls, self.floors, roofs, 0x0CDCC049)
        res = {(r[0], r[2]): r[4] for r in lot["resources"]}
        n_plain = len(self.walls)
        lay = lw.read_layer(res[(lw.T_LAYER, 4)])["rows"]
        ends = [r for r in lay if r[1] == 3]
        wm = {i: nm for nm, i, _ in lw.read_smap(res[(lw.T_SMAP, 13)])["rows"]}
        self.assertEqual(len(ends), 8)                                  # (4 a side, on x 12 and 16, level 1)
        self.assertEqual({(wm[r[2]], wm[r[3]]) for r in ends}, {("blank", "blank")})
        self.assertEqual([r[0] for r in ends], list(range(n_plain + 1, n_plain + 9)))
        g5 = lw.read_graph(res[(lw.T_GRAPH, 5)])
        nodes = {x[0]: x for x in g5["nodes"]}
        got = sorted(((nodes[x[1]][1], nodes[x[1]][2]), (nodes[x[3]][1], nodes[x[3]][2]), nodes[x[1]][3], x[2], x[4])
                     for x in g5["walls"] if x[0] > n_plain)
        self.assertEqual(got, sorted(((float(x), float(y)), (float(x), float(y + 1)), 1, 0, 0) for x in (12, 16) for y in range(12, 16)))
        for i in (7, 0x18):
            self.assertEqual(len(lw.read_graph(res[(lw.T_GRAPH, i)])["walls"]), n_plain + 8)
        for i in (6, 0x16):
            g = lw.read_graph(res[(lw.T_GRAPH, i)])
            self.assertEqual((len(g["walls"]), max(x[0] for x in g["nodes"]) < min(x[0] for x in g5["nodes"] if x[3] == 1)), (n_plain, True))
        g17 = lw.read_graph(res[(lw.T_GRAPH, 0x17)])
        self.assertEqual(([x[0] for x in g17["walls"]], g17["next"], g17["rooms"]), (list(range(8)), (10, 8), [0]))
        self.assertTrue(cc_check.check_lot(w.package_bytes(lot["resources"]), self.parts).ok)
        # (the checker: a gable with its ends left open, and a roof wall where no gable ends, are both refused)
        bad = dict(res)
        ly = lw.read_layer(res[(lw.T_LAYER, 4)])
        bad[(lw.T_LAYER, 4)] = lw.layer_bytes({**ly, "rows": [(r[0], 1, r[2], r[3]) if r[1] == 3 else r for r in ly["rows"]]})
        hipped = lw.built_lot(self.parts, "Hipped", "", self.walls, self.floors, [((12, 12), (16, 16), "hipped"), ((16, 12), (20, 16), "hipped")], 0x0CDCC049)
        hres = {(r[0], r[2]): r[4] for r in hipped["resources"]}
        mixed = {**res, (lw.T_ROOF, 0): hres[(lw.T_ROOF, 0)]}
        for what, got_, why in (("ends as ordinary walls", bad, "a wall isn't one whole tile long on one of the lot's storeys"),
                                ("ends under a hipped roof", mixed, "roof walls aren't the ends of the gables")):
            with self.subTest(what):
                rep = cc_check.check_lot(w.package_bytes([r[:4] + (got_[(r[0], r[2])],) for r in lot["resources"]]), self.parts)
                self.assertFalse(rep.ok)
                self.assertIn(why, " ".join(str(x) for x in rep.problems))

    def test_an_upper_storey(self):
        """(stage 3, r16 Q4) a storey above: level 1's walls in the same graphs, its rooms numbered on from the ground
        floor's in the same maps at level index 1, its floors in array 0 at level 1, and the arrays, world record and
        graphs grown to the ceiling over it (level 2, 6 m up); a roof on top of it at level 2."""
        lw = self.lw
        up_walls = [(a, b, "ace48517", "2cc64250", 1) for a, b in lw.room_walls(12, 12, 16, 16)]
        up_floors = {(x, y, 1): "acc12d01" for x in range(12, 16) for y in range(12, 16)}
        lot = lw.built_lot(self.parts, "Two storeys", "", self.walls + up_walls, {**self.floors, **up_floors},
                           [((12, 12), (16, 16), "hipped", 1)])
        res = {(r[0], r[2]): r[4] for r in lot["resources"]}
        n = 40 * 30
        self.assertEqual(lot["rooms"], 3)
        self.assertEqual(lw.read_world(res[(lw.T_WORLD, 0)])["fields"][5], 2)
        heights = lw.read_array(res[(lw.T_ARRAY, 1)])
        self.assertEqual((heights["levels"], struct.unpack("<f", heights["cells"][2 * 41 * 31])[0]), (3, 6.0))
        self.assertEqual(lw.read_array(res[(lw.T_ARRAY, 0x14)])["levels"], 2)
        g5 = lw.read_graph(res[(lw.T_GRAPH, 5)])
        self.assertEqual((struct.unpack("<6i", g5["head"])[5], g5["rooms"]), (3, [0, 1, 2, 3]))
        self.assertEqual(sorted({nd[3] for nd in g5["nodes"]}), [0, 1])
        self.assertEqual(len(g5["walls"]), 26 + 16)
        rooms = lw.read_array(res[(lw.T_ARRAY, 9)])["cells"]
        self.assertEqual([struct.unpack("<4H", rooms[lev * n + 13 * 30 + 13])[0] for lev in (0, 1, 2)], [1, 3, 0])
        floors = lw.read_array(res[(lw.T_ARRAY, 0)])["cells"]
        self.assertNotEqual(floors[n + 13 * 30 + 13], bytes(8))
        self.assertEqual(floors[n + 17 * 30 + 13], bytes(8))                     # (nothing upstairs over room 2)
        row = struct.unpack("<iffiffiiIfi", lw.read_roofs(res[(lw.T_ROOF, 0)])["rows"][0])
        self.assertEqual((row[3], row[6]), (2, 2))
        rep = cc_check.check_lot(w.package_bytes(lot["resources"]), self.parts)
        self.assertTrue(rep.ok, rep)
        # (a ground-floor lot is written as before; more than three storeys above the ground are refused)
        self.assertEqual(lw.built_lot(self.parts, "Two rooms", "", [x + (0,) for x in self.walls],
                                      {k + (0,): g for k, g in self.floors.items()})["resources"], self.lot["resources"])
        with self.assertRaises(lots.LotError):
            lw.built_lot(self.parts, "Bad", "", [x[:4] + (4,) for x in up_walls], {})
        # (refused by the check: an upper room with a ground room's id)
        keys = {(r[0], r[2]): r[:4] for r in lot["resources"]}
        for i in (9, 0xA, 0xB):
            a = lw.read_array(res[(lw.T_ARRAY, i)])
            a["cells"] = [struct.pack("<4H", 1, 1, 1, 1) if k >= n and c == struct.pack("<4H", 3, 3, 3, 3) else c for k, c in enumerate(a["cells"])]
            res[(lw.T_ARRAY, i)] = lw.array_bytes(a)
        rep = cc_check.check_lot(w.package_bytes([keys[k] + (v,) for k, v in res.items()]), self.parts)
        self.assertFalse(rep.ok)
        self.assertIn("two storeys share a room", " ".join(rep.problems))

    def test_the_bin_picture_shows_walls_and_floors(self):
        plain, built = (lots.plan_picture(40, 30, floors=f, walls=w_) for f, w_ in (((), ()), (set(self.floors), [(a, b) for a, b, _, _ in self.walls])))
        dark = lambda pic: sum(1 for y, cb, cr in dc_values(pic) if y < -60)
        light = lambda pic: sum(1 for y, cb, cr in dc_values(pic) if y > 80)
        self.assertGreater(dark(built), dark(plain))
        self.assertGreater(light(built), light(plain))
        self.assertEqual(lots.plan_picture(40, 30), plain)


@unittest.skipUnless(lots and os.path.isdir(os.path.join(GAME, "Base", "TSData", "Res", "LotTemplates")), "the Legacy copy isn't installed here")
class GameTemplates(unittest.TestCase):
    REAL_GAME = "the game's own lot templates; skipped without the Legacy copy"   # (tools/testgroup.py: reads the real game on purpose)
    def test_every_plain_template_makes_a_lot_that_passes(self):
        temps = lots.templates(GAME)
        plain = 0
        for key, path in sorted(temps.items()):
            parts = lots.template_parts(path)
            try:
                lots.plain_def(parts)
            except lots.LotError:
                continue
            plain += 1
            lot = lots.empty_lot(parts, "Test lot")
            self.assertEqual((lot["width"], lot["depth"]), key[1:])
            rep = cc_check.check_lot(w.package_bytes(lot["resources"]), parts)
            self.assertTrue(rep.ok, (key, rep))
        self.assertGreaterEqual(plain, 28)
        self.assertEqual(sum(1 for k in temps if k[0] == "home"), 16)

    def test_the_four_community_sizes_without_their_leftovers(self):
        temps = lots.templates(GAME)
        for key in (("community", 40, 50), ("community", 50, 40), ("community", 50, 50), ("community", 60, 30)):
            with self.subTest(key):
                parts = lots.template_parts(temps[key])
                with self.assertRaises(lots.LotError):
                    lots.plain_def(parts)
                plain = lots.without_leftovers(parts)
                self.assertEqual(len(parts) - len(plain), 9)
                lot = lots.empty_lot(plain, "Test lot")
                self.assertEqual((lot["width"], lot["depth"]), key[1:])
                rep = cc_check.check_lot(w.package_bytes(lot["resources"]), plain)
                self.assertTrue(rep.ok, (key, rep))
        base = os.path.join(GAME, "Base", "TSData", "Res", "LotTemplates", "CommunityLotTemplate50x50.package")
        if os.path.isfile(base):       # (the base game's own copy: a played lot, its street strip the wrong size)
            with self.assertRaises(lots.LotError):
                lots.plain_def(lots.without_leftovers(lots.template_parts(base)))

    def test_a_room_at_the_edges_of_a_3_by_3_home_lot(self):
        from studio import lotwalls
        parts = lots.template_parts(lots.templates(GAME)[("home", 30, 30)])
        heights = next(lotwalls.read_array(p[4]) for p in parts if p[0] == lotwalls.T_ARRAY and p[2] == 1)
        z = [struct.unpack("<f", c)[0] for c in heights["cells"]]
        self.assertEqual(lotwalls.safe_area(30, 30), (11, 2, 28, 28))      # (26 across by 17 back, r25; its ground isn't all flat)
        self.assertEqual({z[x * 31 + y] for x in range(11, 15) for y in range(2, 6)}, {0.0})
        lot = lotwalls.walled_lot(parts, "Room test", "", (11, 2, 14, 5), "2cd905d3", "8d5b8978")   # (in the corner of the edges)
        rep = cc_check.check_lot(w.package_bytes(lot["resources"]), parts)
        self.assertTrue(rep.ok, rep)

    def test_a_room_on_the_games_own_template(self):
        from studio import lotwalls
        parts = lots.template_parts(lots.templates(GAME)[("community", 40, 30)])
        heights = next(lotwalls.read_array(p[4]) for p in parts if p[0] == lotwalls.T_ARRAY and p[2] == 1)
        spot = lotwalls.flat_spot([struct.unpack("<f", c)[0] for c in heights["cells"]], 40, 30, 6, 4)
        lot = lotwalls.walled_lot(parts, "Room test", "", spot, "2cd905d3", "8d5b8978")
        rep = cc_check.check_lot(w.package_bytes(lot["resources"]), parts)
        self.assertTrue(rep.ok, rep)
        for (t, g, i, i2, data) in parts:      # (every record the writer reads comes back byte for byte)
            reader = {lotwalls.T_GRAPH: (lotwalls.read_graph, lotwalls.graph_bytes), lotwalls.T_ARRAY: (lotwalls.read_array, lotwalls.array_bytes),
                      lotwalls.T_SMAP: (lotwalls.read_smap, lotwalls.smap_bytes), lotwalls.T_LAYER: (lotwalls.read_layer, lotwalls.layer_bytes)}.get(t)
            if reader:
                self.assertEqual(reader[1](reader[0](data)), data)


if __name__ == "__main__":
    unittest.main()
