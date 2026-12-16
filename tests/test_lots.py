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
                           {"kind": "made", "route": "/api/studio/lots/undo", "file": "cx_00000001.package"})])


@unittest.skipUnless(lots and os.path.isdir(os.path.join(GAME, "Base", "TSData", "Res", "LotTemplates")), "the Legacy copy isn't installed here")
class GameTemplates(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
