"""(Phase 6 stage 4) studio/lotthings.py: doors, windows and one-tile things copied from a bin lot into a made lot, on
made-up records laid out as the game's (research r16 Q5, r18): what a bin lot offers, the copy, and the checker's
own reading of it."""
import re
import struct
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_lots as tl
from studio import cc_check, dbpf_write, lotthings as lt, lotwalls as lw

G = 0xFFFFFFFF
DOOR, DOOR2, WINDOW, THING = 0x6C77520E, 0xEC77520D, 0x2BEC2730, 0x6C516C66


def objm(version, pairs, size=None):
    size = size if size is not None else max([p[0] for p in pairs] + [1])
    table = [0] * size
    for i, d in pairs:
        table[i - 1] = 0x10000 | d
    return (bytes(64) + struct.pack("<II", 0, version) + b"MjbO" + struct.pack("<I", len(pairs))
            + b"".join(struct.pack("<II", *p) for p in pairs) + struct.pack("<I", size) + struct.pack("<%dI" % size, *table)
            + struct.pack("<I", len(pairs)) + bytes(9 if version < 196 else 13))


def objt(entries):
    return (bytes(64) + b"tjbo" + struct.pack("<II", 78, 0)
            + b"".join(struct.pack("<I", g) + bytes(range(20)) + struct.pack("<HH", i, 0) + bytes([len(n)]) + n + struct.pack("<II", 5, g ^ 1)
                       for g, i, n in entries) + bytes(4))


def obj_record(model, x, y, z=0.0, q=(0.0, 0.0, 0.0, 1.0)):
    """An OBJT record: a cObject block with no materials, its place, no nodes, then the place again (an animated
    thing's second copy)."""
    place = struct.pack("<7f", x, y, z, *q)
    return (bytes(64) + struct.pack("<II", lt.T_OBJECT, 18) + b"\x07cObject" + bytes([len(model)]) + model
            + struct.pack("<III", 0, 0, 0) + place + struct.pack("<I", 0) + struct.pack("<10I", 0, 0, 1, 0, 0, 0, 0, 0, 0, 0) + place)


# (the Base game's cheap fridge's thread in cx_00000011, object 2: 22 shorts before its two frames; the object's id at
# 52, 60, 62, 70, 78 and 80 and its definition at 68 and 88. Copied in as object 13, it reads two ways: 17 Dec)
FRIDGE_THREAD = bytes.fromhex(
    "2f02d92c00000300000000009001900102000000040000000000000023010200ffff03000000000000000000020000000000000002000010"
    "010000000200020000000000b000020018010000000102000200010000000000b0000300000000000000")


def fridge_thread(oid, defi):
    b = bytearray(FRIDGE_THREAD)
    for at in (52, 60, 62, 70, 78, 80):
        struct.pack_into("<h", b, at, oid)
    for at in (68, 88):
        struct.pack_into("<h", b, at, defi)
    return bytes(b)


def state(oid, lead, x, y, defi, direction=2, walls=0, room=0, level=0, version=173, xmto=False, frame_lead=None, extra=(), ends=(),
          thread=None):
    """A state record: header, no attributes, temps, the data fields, a thread of one frame (the object's own code),
    then the ids after the frames (ends); or `thread` as it is (from its first short to its ends)."""
    nf = lt.fields_of(version)
    data = [0] * nf
    data[lt.F_DIRECTION], data[lt.F_ID], data[lt.F_LEAD], data[lt.F_WALLS], data[lt.F_ROOM], data[lt.F_SLOT] = direction, oid, lead, walls, room, -1
    for k, v in extra:
        data[k] = v
    head = bytes(64) + bytes(16) + struct.pack("<ffihfih", y, x, level + 1, 1, 0.0, -1, 0) + (bytes(4) if version > 214 else b"")
    fl = oid if frame_lead is None else frame_lead
    frame = struct.pack("<hhhHhh", fl, 0x2007, 6, 1, oid, oid) + struct.pack("<h", 2) + struct.pack("<hhh", 0, 0, defi)   # (an argument of 0
    # would let the thread also read as no frames at all, two ways: lotthings.read_states)
    if thread is None:
        thread = bytes(22) + struct.pack("<hhhh", 1, 0, 0, 0) + frame + struct.pack("<II", 3, len(ends)) + struct.pack("<%dI" % len(ends), *ends)
    rec = head + struct.pack("<hh", 0, 0) + bytes(16) + struct.pack("<%dh" % nf, *data) + bytes(16) + thread + struct.pack("<h", -101) + struct.pack("<hI", 0, 0)
    if xmto:
        rec += struct.pack("<6ih", 0, 1, 0, 0, 1, 0, lead)
    return rec


def with_objects(parts, version, objects, defs):
    """A made-up template's parts with real object lists: objects [(id, def index, (type, state bytes), OBJT bytes,
    (x, y))], defs [(guid, index, name)]. The template's own object 7 (at tile 0, 5) is kept."""
    out = [p for p in parts if p[0] not in (lt.T_OBJM, lt.T_OBJT, lt.T_ARRAY) or p[0] == lt.T_ARRAY and p[2] != 0xC]
    pairs = [(7, 0)] + [(o[0], o[1]) for o in objects]
    out.append((lt.T_OBJM, G, 1, 0, objm(version, pairs)))
    out.append((lt.T_OBJT, G, 0, 0, objt([(0x11111111, 0, b"Mailbox")] + defs)))
    arr = lw.read_array(next(p[4] for p in parts if p[0] == lt.T_ARRAY and p[2] == 0xC))
    for oid, _, (t, s), o, (x, y) in objects:
        out += [(t, G, oid, 0, s)] + ([(lt.T_OBJECT, G, oid, 0, o)] if o is not None else [])
        c = x * arr["h"] + y
        k, = struct.unpack_from("<I", arr["cells"][c])
        arr["cells"][c] = struct.pack("<I", k + 1) + arr["cells"][c][4:] + struct.pack("<I", oid)
    out.append((lt.T_ARRAY, G, 0xC, 0, lw.array_bytes(arr)))
    return out


def bin_lot(version=173):
    """A made-up shipped bin lot: a two-part door (20 and 21, walls 4), a two-part window (30, walls 164, and 31 across
    its wall with no object record, as the game's own: r36), a fridge (40) and
    things it mustn't offer: one whose thread names another object (41), one in a slot (42), one on two tiles (43),
    one with no model (44), one whose thread ends naming another object (45)."""
    T = lambda d: (lt.T_XOBJ, d)
    objs = [(20, 1, T(state(20, 20, 13.5, 12.5, 1, 2, 4, version=version)), obj_record(b"doorvalue", 13.5, 12.5), (13, 12)),
            (21, 2, (lt.T_XMTO, state(21, 20, 13.5, 11.5, 2, 2, 4, version=version, xmto=True)), obj_record(b"doorvalue", 13.5, 11.5), (13, 11)),
            (30, 3, T(state(30, 30, 20.5, 14.5, 3, 6, 164, version=version)), obj_record(b"windowdoublehung", 20.5, 14.5), (20, 14)),
            (31, 3, (lt.T_XMTO, state(31, 30, 20.5, 15.5, 3, 6, 160, version=version, xmto=True)), None, (20, 15)),
            (40, 4, T(state(40, 40, 22.5, 22.5, 4, 0, version=version, ends=(40,))), obj_record(b"fridgecheap", 22.5, 22.5), (22, 22)),
            (41, 4, T(state(41, 41, 23.5, 22.5, 4, 0, version=version, frame_lead=99)), obj_record(b"fridgecheap", 23.5, 22.5), (23, 22)),
            (42, 4, T(state(42, 42, 24.5, 22.5, 4, 0, version=version, extra=((lt.F_CONTAINER, 40),))), obj_record(b"fridgecheap", 24.5, 22.5), (24, 22)),
            (43, 4, T(state(43, 43, 25.5, 22.5, 4, 0, version=version)), obj_record(b"fridgecheap", 25.5, 22.5), (25, 22)),
            (44, 4, T(state(44, 44, 26.5, 22.5, 4, 0, version=version)), obj_record(b"", 26.5, 22.5), (26, 22)),
            (45, 4, T(state(45, 45, 27.5, 22.5, 4, 0, version=version, ends=(40,))), obj_record(b"fridgecheap", 27.5, 22.5), (27, 22))]
    parts = with_objects(tl.built_template(), version, objs, [(DOOR, 1, b""), (DOOR2, 2, b""), (WINDOW, 3, b""), (THING, 4, b"Fridge")])
    arr = lw.read_array(next(p[4] for p in parts if p[0] == lt.T_ARRAY and p[2] == 0xC))   # (43 on a second tile)
    c = 25 * arr["h"] + 23
    arr["cells"][c] = struct.pack("<II", 1, 43)
    return [p for p in parts if not (p[0] == lt.T_ARRAY and p[2] == 0xC)] + [(lt.T_ARRAY, G, 0xC, 0, lw.array_bytes(arr))]


def template(version=171):
    """The made lot's template: built_template with its own object 7 and a definitions list."""
    return with_objects(tl.built_template(), version, [], [])


def room_lot(version=171):
    """The template with one room (12-16 by 12-16) built on it, and that template."""
    src = template(version)
    walls = [(a, b, "2cd905d3", "2cd905d3") for a, b in lw.room_walls(12, 12, 16, 16)]
    floors = {(x, y): "8d5b8978" for x in range(12, 16) for y in range(12, 16)}
    return [tuple(r) for r in lw.built_lot(src, "Things", "", walls, floors)["resources"]], src


def place(lot, src_lot, things, multi=True):
    return lt.place_things(lot, [dict({"src": src_lot, "level": 0}, **t) for t in things], multi)


SOFA, WIN2, LONE = 0x7A0F0001, 0x7A0F0002, 0x7A0F0003


def multi_lot(version=173):
    """(r36) A made-up bin lot with whole multi-part objects as the shipped lots hold them: a three-seat sofa (lead 50
    and parts 51, 52 along x, all XMTO; 51 also has a dead object's leftover OBJT with a window model), a two-part
    window (60 inside, 61 across the wall with no OBJT), a lone part 70 whose XMTO names a lead 71 that isn't there
    (with a leftover XOBJ and OBJT of its own), and a multi-tile lead 80 none of whose parts read."""
    X = lambda d: (lt.T_XMTO, d)
    objs = [(50, 1, X(state(50, 50, 20.5, 24.5, 1, 2, version=version, xmto=True)), obj_record(b"sofamoderne", 20.5, 24.5), (20, 24)),
            (51, 1, X(state(51, 50, 21.5, 24.5, 1, 2, version=version, xmto=True)), obj_record(b"windowdoublehung", 21.5, 24.5), (21, 24)),
            (52, 1, X(state(52, 50, 22.5, 24.5, 1, 2, version=version, xmto=True)), None, (22, 24)),
            (60, 2, X(state(60, 60, 24.5, 24.5, 2, 2, 164, version=version, xmto=True)), obj_record(b"windowtall", 24.5, 24.5), (24, 24)),
            (61, 2, X(state(61, 60, 24.5, 23.5, 2, 2, 0x0300 | 160, version=version, xmto=True)), None, (24, 23)),
            (70, 3, X(state(70, 71, 26.5, 24.5, 3, 2, version=version, xmto=True)), obj_record(b"bedcheap", 26.5, 24.5), (26, 24)),
            (80, 3, X(state(80, 80, 27.5, 24.5, 3, 2, version=version, xmto=True)), obj_record(b"bedcheap", 27.5, 24.5), (27, 24))]
    parts = with_objects(tl.built_template(), version, objs, [(SOFA, 1, b"Sofa"), (WIN2, 2, b""), (LONE, 3, b"Bed")])
    return parts + [(lt.T_XOBJ, G, 70, 0, state(70, 70, 26.5, 24.5, 3, 2, version=version))]


TUB = 0x7A0F0004


def bath_lot(version=173):
    """A made-up bin lot with a two-tile bath as the game's own lie (r97): lead 90 facing 2 and part 91 one tile on
    along +y, both XMTO, a wall across the lead's low-y end as every shipped bath has one end on a wall."""
    X = lambda d: (lt.T_XMTO, d)
    objs = [(90, 1, X(state(90, 90, 20.5, 24.5, 1, 2, version=version, xmto=True)), obj_record(b"bathtubvalue", 20.5, 24.5), (20, 24)),
            (91, 1, X(state(91, 90, 20.5, 25.5, 1, 2, version=version, xmto=True)), None, (20, 25))]
    return with_objects(tl.built_template(), version, objs, [(TUB, 1, b"Bath")])


# (a door on the room's low-y wall at (13, 12) facing 2: its wall on the tile's low-y edge, the part outside at
# (13, 11); a window on the high-y wall at (14, 15) facing 6; the fridge in the room at (12, 13) facing 0)
THINGS = [{"lead": 20, "x": 13, "y": 12, "direction": 2}, {"lead": 30, "x": 14, "y": 15, "direction": 6},
          {"lead": 40, "x": 12, "y": 13, "direction": 0}]


class Offers(unittest.TestCase):
    def test_what_a_bin_lot_offers(self):
        got = lt.offers(bin_lot(), multi=True)
        self.assertEqual({k: (v["kind"], v["ids"], v["model"], v["guid"], v["version"], v["parts"]) for k, v in got.items()},
                         {20: ("door", [20, 21], "doorvalue", DOOR, 173, [(0, 0), (0, -1)]), 30: ("window", [30, 31], "windowdoublehung", WINDOW, 173, [(0, 0), (0, 1)]),
                          40: ("thing", [40], "fridgecheap", THING, 173, [(0, 0)])})
        self.assertEqual(sorted(lt.offers(bin_lot())), [40], "one-part sets only, with the switch off")

    def test_whole_multi_part_objects(self):
        """(r36) a set is every object naming its lead (an XMTO's last i16); only the lead needs an OBJT record; a lone
        part, or a multi-tile lead with no part read, isn't offered; the XMTO is read before a leftover XOBJ."""
        got = lt.offers(multi_lot(), multi=True)
        self.assertEqual({k: (v["kind"], v["ids"], v["model"], v["parts"]) for k, v in got.items()},
                         {50: ("thing", [50, 51, 52], "sofamoderne", [(0, 0), (1, 0), (2, 0)]),
                          60: ("window", [60, 61], "windowtall", [(0, 0), (0, -1)])})
        self.assertEqual(lt.offers(multi_lot()), {})

    def test_a_dead_objects_leftover_record(self):
        """(r101, 20 Dec) the game keeps a deleted object's state record and gives its id to a later object, which
        writes its own kind: where an id has both, its definition says which is live (a multi-tile tile, the XMTO;
        otherwise the XOBJ). Id 70 holds a leftover XMTO naming a lead 71 that isn't there, and a live XOBJ."""
        tiles = {SOFA: True, WIN2: True, LONE: False}
        got = lt.offers(multi_lot(), multi=True, tiles=tiles)
        self.assertEqual({k: (v["kind"], v["ids"], v["model"]) for k, v in got.items()},
                         {50: ("thing", [50, 51, 52], "sofamoderne"), 60: ("window", [60, 61], "windowtall"),
                          70: ("thing", [70], "bedcheap")})
        self.assertEqual(got[70]["records"], {70: lt.T_XOBJ})
        self.assertEqual(got[50]["records"], {50: lt.T_XMTO, 51: lt.T_XMTO, 52: lt.T_XMTO})
        # (a definition the game's objects don't have, as custom content: which record is live isn't sure)
        self.assertEqual(sorted(lt.offers(multi_lot(), multi=True, tiles={SOFA: True, WIN2: True})), [50, 60])
        # (without the game's definitions, as before: the XMTO)
        self.assertEqual(sorted(lt.offers(multi_lot(), multi=True)), [50, 60])
        lot, _ = room_lot(173)
        new = {(t, i): d for t, _, i, _, d in lt.place_things(lot, [{"src": multi_lot(), "level": 0, "lead": 70, "x": 13,
                                                                        "y": 13, "direction": 2}], True, tiles)}
        made = [k for k in new if k[0] in lt.STATES and k not in {(t, i) for t, _, i, _, _ in lot}]
        self.assertEqual([k[0] for k in made], [lt.T_XOBJ], "the live record is the one copied")

    def test_multi_tile_definitions(self):
        """(r101) an OBJD's u16 at 84 is its multi-tile group and at 86 its tile, 0xFFFF for the hidden master."""
        def objd(group, tile):
            d = bytearray(0x80)
            struct.pack_into("<HH", d, 84, group, tile)
            return bytes(d)
        self.assertEqual([lt.multi_tile(objd(*w)) for w in ((0, 0), (3, 0), (3, 0x0100), (3, 0xFFFF))], [False, True, True, False])
        self.assertIsNone(lt.multi_tile(bytes(80)))

    def test_the_games_definitions_are_read_from_every_pack(self):
        import os
        import tempfile
        from studio import studio_server as ss
        with tempfile.TemporaryDirectory() as root:
            def objd(name, guid, group, tile):
                d = bytearray(helpers.objd(name, guid))
                struct.pack_into("<HH", d, 84, group, tile)
                return bytes(d)
            for pack, rows in (("Base", [("Bed", 0x111, 2, 0x0100), ("Master", 0x222, 2, 0xFFFF)]), ("EP1", [("Chair", 0x333, 0, 0)])):
                helpers.package(os.path.join(root, pack, "TSData", "Res", "Objects", "objects.package"),
                                [(helpers.T["OBJD"], 0x7F000001, n, objd(*r), False) for n, r in enumerate(rows)])
            helpers.package(os.path.join(root, "SP5", "TSData", "Res", "StuffPack", "Objects", "SPObjects.package"),
                            [(helpers.T["OBJD"], 0x7F000002, 1, objd("Rug", 0x444, 2, 2), False)])   # (a stuff pack's own place)
            os.makedirs(os.path.join(root, "EP2", "TSData", "Res", "Objects", "objects.package"))   # (not a file)
            ss._OBJD_TILES.clear()
            try:
                self.assertEqual(ss._objd_tiles(root), {0x111: True, 0x222: False, 0x333: False, 0x444: True})
            finally:
                ss._OBJD_TILES.clear()

    def test_versions(self):
        self.assertEqual([lt.fields_of(v) for v in (171, 173, 177, 178, 190, 197, 213, 214, 216)], [88, 88, 88, 98, 103, 108, 113, 114, 114])
        self.assertTrue(lt.fits(173, 171))       # (the same 88 fields)
        self.assertTrue(lt.fits(173, 216))       # (padded up)
        self.assertFalse(lt.fits(190, 177))      # (never into fewer fields)
        self.assertFalse(lt.fits(215, 214))      # (never from above 214 to below)
        # (17 Dec, S13 crashed the game on load: the thread's head grows too, by version, measured on the played
        # Legacy lots and the shipped bin lots; a version between two measured steps isn't guessed)
        self.assertEqual([lt.thread_pad(v) for v in (148, 171, 173, 177, 187, 189, 190, 197, 202, 203, 210, 216)],
                         [0, 0, 0, 0, 4, 4, 4, 6, 6, 8, 8, 8])
        self.assertEqual([lt.thread_pad(v) for v in (178, 186, 191, 196, 217)], [None] * 5)
        self.assertTrue(lt.fits(173, 190))
        self.assertFalse(lt.fits(173, 180))      # (its head isn't known)

    def test_state_records_read_as_the_game_lays_them_out(self):
        d = state(20, 20, 13.5, 12.5, 1, 2, 4)
        st = lt.read_state(d, 173)
        self.assertEqual((lt.field(d, st, lt.F_ID), lt.field(d, st, lt.F_WALLS), len(st["frames"]), st["marker"]),
                         (20, 4, 1, len(d) - 8))
        d = state(20, 20, 13.5, 12.5, 1, version=216)
        self.assertEqual(lt.field(d, lt.read_state(d, 216), lt.F_ID), 20)
        for bad in (d[:-8], d.replace(struct.pack("<II", 3, 0), struct.pack("<II", 4, 0))):
            with self.assertRaises(lt.Bad):
                lt.read_state(bad, 216)


class Copy(unittest.TestCase):
    def test_a_door_a_window_and_a_fridge(self):
        lot, src = room_lot()
        out = place(lot, bin_lot(), THINGS)
        om = lt.read_objm(next(r[4] for r in out if r[0] == lt.T_OBJM and r[2] == 1))
        # (new ids after the template's, new definitions; r99, 20 Dec: each set's parts before its lead, as the game
        # lists them: the door 8 and 9, the window 10 and 11; until 8.25 this read 7, 8, 9, 10, 11, 12, lead first,
        # and that order hung the game on saving with a Sim on the lot)
        self.assertEqual(om["pairs"], [(7, 0), (9, 2), (8, 1), (11, 3), (10, 3), (12, 4)])
        # (28 Dec: a door's parts keep their own entries, or it never shut again; everything else has "never")
        self.assertFalse(lt.doors_open(out), "(2274)")
        never = [r if r[0] != lt.T_OBJM or r[2] != 1 else (*r[:4], lt.objm_bytes({**om, "table": [lt.NEW_SLOT] * len(om["table"])})) for r in out]
        self.assertTrue(lt.doors_open(never), "as every lot had before 9.01")
        # (2284) its lead an XMTO, as every door of the game's is: 9.02's look at XOBJ alone never found one
        moved = [(lt.T_XMTO, *r[1:4], r[4] + struct.pack("<6ih", 0, 0, 0, 0, 0, 0, 8)) if r[0] == lt.T_XOBJ and r[2] == 8 else r for r in never]
        self.assertTrue(lt.doors_open(moved))
        self.assertFalse(lt.doors_open([r if r[0] != lt.T_XMTO else (*r[:4], r[4][:-2] + struct.pack("<h", 7)) for r in moved]), "a part of another's isn't the lead")
        self.assertFalse(lt.doors_open(place(lot, bin_lot(), THINGS[1:])), "no door on it")
        # (2292) an archway has no door in it to stay open; two of the game's named so have
        named = lambda m: [(*r[:4], r[4].replace(lt._model(r[4]).encode(), m.encode())) if r[0] == lt.T_OBJECT and r[2] == 8 else r for r in never]   # noqa: E731
        was = lt._model(next(r[4] for r in never if r[0] == lt.T_OBJECT and r[2] == 8))
        self.assertTrue(was and lt.doors_open(named("x" * len(was))))
        with mock.patch.object(lt, "_model", lambda d: "doorwalnutarch"):
            self.assertFalse(lt.doors_open(never))
        self.assertEqual([bool(lt.ARCHWAY.search(m)) for m in ("doorarchdeco", "doorclub1archdiagonal", "doorcolonialtwotileemptyarch", "doortwotilewidefrenchemptyarch", "doorcolonialtwotilearch", "doortwotilewidefrencharchdiagonal", "doorwalnut", "")],
                         [True] * 4 + [False] * 4)
        kept = [lt.read_objm(next(r[4] for r in bin_lot() if r[0] == lt.T_OBJM and r[2] == 1))["table"][i - 1] for i in (20, 21)]
        self.assertTrue(lt.wakes(kept))
        self.assertEqual(om["table"][7:12], kept + [lt.NEW_SLOT] * 3)
        self.assertEqual(om["table"][6], 0x10000)
        ot = lt.read_objt(next(r[4] for r in out if r[0] == lt.T_OBJT))
        self.assertEqual([(g, i) for g, i, _ in ot["entries"]], [(0x11111111, 0), (DOOR, 1), (DOOR2, 2), (WINDOW, 3), (THING, 4)])
        self.assertEqual(ot["entries"][4][2][28:35], b"\x06Fridge")   # (the entry as the bin lot had it)
        new = {(r[0], r[2]): r[4] for r in out[len(lot):]}
        self.assertEqual(sorted(new), sorted([(lt.T_XOBJ, 8), (lt.T_XMTO, 9), (lt.T_XOBJ, 10), (lt.T_XMTO, 11), (lt.T_XOBJ, 12)] + [(lt.T_OBJECT, i) for i in (8, 10, 12)]))
        self.assertEqual(struct.unpack_from("<ii", new[(lt.T_XMTO, 9)], len(new[(lt.T_XMTO, 9)]) - 26), (-1, 0), "(r36) the part's (dy, dx)")
        want = {8: (2, 8, 8, 1, (12.5, 13.5)), 9: (2, 9, 8, 0, (11.5, 13.5)), 10: (6, 10, 10, 1, (15.5, 14.5)), 11: (6, 11, 10, 0, (16.5, 14.5)),
                12: (0, 12, 12, 1, (13.5, 12.5))}
        for i, (direction, me, lead, room, yx) in want.items():
            d = next(v for (t, k), v in new.items() if k == i and t in lt.STATES)
            st = lt.read_state(d, 171)
            with self.subTest(thing=i):
                self.assertEqual([lt.field(d, st, k) for k in (lt.F_DIRECTION, lt.F_ID, lt.F_LEAD, lt.F_ROOM)], [direction, me, lead, room])
                self.assertEqual(struct.unpack_from("<ffi", d, 80), yx + (1,))
                self.assertEqual([(f["lead"], struct.unpack_from("<hh", d, f["ids_at"]), struct.unpack_from("<h", d, f["defi_at"])[0]) for f in st["frames"]],
                                 [(i, (i, i), dict(om["pairs"])[i])])
                o = new.get((lt.T_OBJECT, i))
                for at in (lt.object_places(o) if o else ()):
                    self.assertEqual(struct.unpack_from("<7f", o, at), tuple(struct.unpack("<7f", struct.pack("<7f", yx[1], yx[0], 0.0, *lt.turn_quat(direction)))))
        self.assertEqual(struct.unpack_from("<h", new[(lt.T_XMTO, 9)], len(new[(lt.T_XMTO, 9)]) - 2)[0], 8)   # (the part's lead, at its end)
        d = new[(lt.T_XOBJ, 12)]
        st = lt.read_state(d, 171)
        self.assertEqual((st["ends"], struct.unpack_from("<I", d, st["ends_at"])[0]), (1, 12))   # (the fridge's own id after its frames, renumbered)
        cells = lw.read_array(next(r[4] for r in out if r[0] == lt.T_ARRAY and r[2] == 0xC))
        listed = {i: (i // cells["h"], i % cells["h"]) for i, c in enumerate(cells["cells"]) if c[:4] != bytes(4)}
        self.assertEqual({tuple(struct.unpack_from("<%dI" % struct.unpack_from("<I", cells["cells"][i])[0], cells["cells"][i], 4)): xy for i, xy in listed.items()},
                         {(7,): (0, 5), (8,): (13, 12), (9,): (13, 11), (10,): (14, 15), (11,): (14, 16), (12,): (12, 13)})
        self.assertEqual(place(lot, bin_lot(), []), lot)

    def test_turned(self):
        """The door turned to the room's low-x wall: its part's offset turns with it."""
        lot, _ = room_lot()
        out = place(lot, bin_lot(), [{"lead": 20, "x": 12, "y": 14, "direction": 4}])
        part = next(r[4] for r in out if r[0] == lt.T_XMTO)
        self.assertEqual(struct.unpack_from("<ff", part, 80), (14.5, 11.5))   # (y, x: one tile across the wall, at x 11)

    def test_into_a_newer_lot(self):
        """A record from a version-173 lot into a version-216 one: padded to 114 fields with the header's f32 added."""
        lot, _ = room_lot(216)
        out = place(lot, bin_lot(173), [{"lead": 40, "x": 12, "y": 13, "direction": 0}])
        d = next(r[4] for r in out if r[0] == lt.T_XOBJ)
        st = lt.read_state(d, 216)
        self.assertEqual((st["nf"], lt.field(d, st, lt.F_ID), len(d)), (114, 8, len(state(40, 40, 0, 0, 4, ends=(40,))) + 4 + 2 * 26 + 8))
        with self.assertRaises(lt.Bad):
            place(room_lot(171)[0], bin_lot(190), [{"lead": 40, "x": 12, "y": 13, "direction": 0}])

    def test_into_a_lot_whose_thread_head_is_longer(self):
        """(17 Dec: S13, on a version-190 2 x 3 template, crashed the game as it loaded) a record from a version-173
        bin lot into a version-190 lot gains the 15 fields and 4 zero bytes in its thread's head, after its first
        i32, where the game's own records have them: everything after moves on 4, as the game lays out 190."""
        lot, tmpl = room_lot(190)
        out = place(lot, bin_lot(173), [{"lead": 40, "x": 12, "y": 13, "direction": 0}])
        d = next(r[4] for r in out if r[0] == lt.T_XOBJ)
        same = next(r[4] for r in place(room_lot(171)[0], bin_lot(173), [{"lead": 40, "x": 12, "y": 13, "direction": 0}])
                    if r[0] == lt.T_XOBJ)   # (the same copy into a lot of the 173 head)
        st, s0 = lt.read_state(d, 190), lt.read_state(same, 171)
        t, t0 = st["data"] + 2 * st["nf"] + 16, s0["data"] + 2 * s0["nf"] + 16
        self.assertEqual(len(d), len(same) + 2 * 15 + 4)
        self.assertEqual((d[t:t + 4], d[t + 4:t + 8], d[t + 8:]), (same[t0:t0 + 4], bytes(4), same[t0 + 4:]))
        self.assertEqual(st["frames"][0]["at"] - t, s0["frames"][0]["at"] - t0 + 4)
        rec = {(r[0], r[1], r[2], r[3]): r[4] for r in out}
        src_lot = {(r[0], r[1], r[2], r[3]): r[4] for r in tmpl}
        lt.strip_things(rec, src_lot)                       # (the checker takes it)
        k = next(k for k in rec if k[0] == lt.T_XOBJ and k not in src_lot)
        for what, got in (("something where the added bytes go", d[:t + 5] + b"\x01" + d[t + 6:]),
                          ("a lot whose head isn't known", None)):
            with self.subTest(what):
                bad = dict(rec)
                if got is None:   # (the lot's version said to be 180)
                    bad[(lt.T_OBJM, G, 1, 0)] = rec[(lt.T_OBJM, G, 1, 0)][:68] + struct.pack("<I", 180) + rec[(lt.T_OBJM, G, 1, 0)][72:]
                    src2 = dict(src_lot)
                    src2[(lt.T_OBJM, G, 1, 0)] = src_lot[(lt.T_OBJM, G, 1, 0)][:68] + struct.pack("<I", 180) + src_lot[(lt.T_OBJM, G, 1, 0)][72:]
                else:
                    bad[k], src2 = got, src_lot
                with self.assertRaises(lt.Bad):
                    lt.strip_things(bad, src2)

    def test_every_copy_of_the_place_moves(self):
        """(17 Dec, Sitting 3: S10's fridge came back at its place in the game's bin lot) an object record that keeps
        its place under a node as well (the fridge has four copies) has every one moved; one that keeps another place
        isn't offered; and the checker refuses a copy with a copy of the place left behind."""
        node = lambda x, y: b"\x13Fridge - Cheap_objt" + struct.pack("<7f", x, y, 0.0, 0.0, 0.0, 0.0, 1.0)
        rec = obj_record(b"fridgecheap", 22.5, 22.5) + node(22.5, 22.5)
        self.assertEqual(len(lt.all_places(rec)), 3)
        moved = lt.copy_object(rec, 12.5, 13.5, 0.0, 0)
        self.assertEqual({v[:2] for _, v in lt._place_runs(moved)}, {(12.5, 13.5)})
        with self.assertRaises(lt.Bad):
            lt.all_places(obj_record(b"fridgecheap", 22.5, 22.5) + node(9.5, 9.5))
        lot, tmpl = room_lot(171)
        src = [r if not (r[0] == lt.T_OBJECT and r[2] == 40) else r[:4] + (rec,) for r in bin_lot(173)]
        self.assertIn(40, lt.offers(src))
        other = [r if not (r[0] == lt.T_OBJECT and r[2] == 40) else r[:4] + (obj_record(b"fridgecheap", 22.5, 22.5) + node(9.5, 9.5),)
                 for r in bin_lot(173)]
        self.assertNotIn(40, lt.offers(other))
        out = place(lot, src, [{"lead": 40, "x": 12, "y": 13, "direction": 0}])
        got = {(r[0], r[1], r[2], r[3]): r[4] for r in out}
        t = {(r[0], r[1], r[2], r[3]): r[4] for r in tmpl}
        lt.strip_things(got, t)
        k = next(k for k in got if k[0] == lt.T_OBJECT and k not in t)
        self.assertEqual({v[:2] for _, v in lt._place_runs(got[k])}, {(12.5, 13.5)})
        left = got[k][:-28] + struct.pack("<7f", 22.5, 22.5, 0.0, 0.0, 0.0, 0.0, 1.0)   # (the node's copy not moved)
        with self.assertRaises(lt.Bad):
            lt.strip_things({**got, k: left}, t)
        # (audit 20 Dec) the checker refuses a thing on the street, even one placed as the Lot maker places them
        with mock.patch.object(lt, "_stands", lambda *a: True, create=True):
            street = place(lot, src, [{"lead": 40, "x": 5, "y": 13, "direction": 0}])
        with self.assertRaisesRegex(lt.Bad, "stand on"):
            lt.strip_things({(r[0], r[1], r[2], r[3]): r[4] for r in street}, t)

    def test_refused(self):
        lot, _ = room_lot()
        src = bin_lot()
        for why, things in (("isn't one", [{"lead": 41, "x": 12, "y": 13, "direction": 0}]),
                            ("isn't one", [{"lead": 21, "x": 12, "y": 13, "direction": 0}]),
                            ("isn't on a wall", [{"lead": 20, "x": 14, "y": 14, "direction": 2}]),
                            ("isn't on a wall", [{"lead": 30, "x": 14, "y": 15, "direction": 2}]),
                            ("another thing takes", [THINGS[2], dict(THINGS[2])]),
                            ("can stand on", [{"lead": 40, "x": 0, "y": 5, "direction": 0}]),   # (the street, audit 20 Dec)
                            ("storey the lot doesn't have", [{"lead": 40, "x": 12, "y": 13, "direction": 0, "level": 1}]),
                            ("off the lot", [{"lead": 40, "x": 45, "y": 5, "direction": 0}]),
                            ("faces a way", [{"lead": 40, "x": 12, "y": 13, "direction": 3}])):
            with self.subTest(why=why), self.assertRaisesRegex(lt.Bad, why):
                place(lot, src, things)
        with self.assertRaisesRegex(lt.Bad, "at most"):
            place(lot, src, [THINGS[2]] * (lt.MAX_THINGS + 1))


class Checked(unittest.TestCase):
    """The lot checker reads the things on their own terms (strip_things) and checks the rest as before."""

    def lot(self):
        lot, src = room_lot()
        return place(lot, bin_lot(), THINGS), src

    def test_a_lot_with_things_passes(self):
        out, src = self.lot()
        rep = cc_check.check_lot(dbpf_write.package_bytes(out), src)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(sum(r["kind"] == "THING" for r in rep.resources), 8)
        lot, _ = room_lot()
        self.assertTrue(cc_check.check_lot(dbpf_write.package_bytes(lot), src).ok)   # (none: as before)

    def test_changed_things_are_refused(self):
        def edit(fn, t=None, i=None):
            out, src = self.lot()
            res = []
            for r in out:
                if (t is None or r[0] == t) and (i is None or r[2] == i):
                    r = r[:4] + (fn(bytearray(r[4])),)
                res.append(r)
            return cc_check.check_lot(dbpf_write.package_bytes(res), src)

        def field_to(k, v):
            def fn(b):
                st = lt.read_state(bytes(b), 171)
                struct.pack_into("<h", b, st["data"] + 2 * k, v)
                return bytes(b)
            return fn

        def frame_lead(b):
            st = lt.read_state(bytes(b), 171)
            struct.pack_into("<h", b, st["frames"][0]["at"], 7)
            return bytes(b)

        def end_id(b):
            st = lt.read_state(bytes(b), 171)
            struct.pack_into("<I", b, st["ends_at"], 7)
            return bytes(b)

        def frame_id(b):
            st = lt.read_state(bytes(b), 171)
            struct.pack_into("<h", b, st["frames"][0]["ids_at"] + 2, 7)
            return bytes(b)

        def lead_first(b):   # (r99: the door's lead 8 listed before its part 9, as 8.23 and 8.24 wrote it)
            m = lt.read_objm(bytes(b))
            p = m["pairs"]
            i, j = p.index((9, 2)), p.index((8, 1))
            p[i], p[j] = p[j], p[i]
            return lt.objm_bytes(m)

        def moved(b):
            struct.pack_into("<f", b, 84, 13.25)
            return bytes(b)

        def turned(b):
            at, _ = lt.object_places(bytes(b))
            struct.pack_into("<4f", b, at + 12, *lt.turn_quat(4))
            return bytes(b)

        def slot(b):
            m = lt.read_objm(bytes(b))
            m["table"][10] = 0
            return lt.objm_bytes(m)

        def timed(**at):   # (28 Dec: a time only for a door, whole, and only of its kind; the door is 8 and 9, the window 10 and 11)
            def fn(b):
                m = lt.read_objm(bytes(b))
                for k, v in at.items():
                    m["table"][int(k[1:]) - 1] = v
                return lt.objm_bytes(m)
            return edit(fn, lt.T_OBJM, 1)
        never = lt.NEW_SLOT
        self.assertTrue(timed(o8=never, o9=never).ok, "a door as they were copied until 9.00")
        self.assertTrue(timed(o8=0x1005B, o9=0x17527).ok, "the game's own times")
        for what, at in (("half a door", {"o8": never}), ("another kind", {"o8": 0x30005, "o9": 0x30005}), ("too late", {"o8": 0x17530}),
                         ("a window", {"o10": 0x10005, "o11": 0x10005}), ("a thing", {"o12": 0x10005})):
            with self.subTest(what):
                got = timed(**at)
                self.assertFalse(got.ok)
                self.assertIn("slot", got.problems[0])

        def unlisted(b):
            a = lw.read_array(bytes(b))
            a["cells"][12 * a["h"] + 13] = bytes(4)
            return lw.array_bytes(a)
        for why, got in (("room", edit(field_to(lt.F_ROOM, 3), lt.T_XOBJ, 12)),
                         ("name itself", edit(field_to(lt.F_ID, 9), lt.T_XOBJ, 12)),
                         ("object record", edit(field_to(lt.F_LEAD, 10), lt.T_XOBJ, 12)),
                         ("thread", edit(frame_lead, lt.T_XOBJ, 12)),
                         ("middle of a tile", edit(moved, lt.T_XOBJ, 12)),
                         ("face", edit(turned, lt.T_OBJECT, 12)),
                         ("slot", edit(slot, lt.T_OBJM, 1)),
                         ("object list", edit(unlisted, lt.T_ARRAY, 0xC)),
                         ("outside it", edit(end_id, lt.T_XOBJ, 12)),
                         ("outside it", edit(frame_id, lt.T_XOBJ, 12)),
                         ("listed after its lead", edit(lead_first, lt.T_OBJM, 1))):
            with self.subTest(why=why):
                self.assertFalse(got.ok)
                self.assertIn(why, got.problems[0])

    def test_multi_part_things_copied_and_checked(self):
        """(r36) a three-seat sofa turned a quarter and a two-part window, every part on its tile with its offset in
        its XMTO, only the leads with object records; the checker passes them, and a part moved off its offset fails;
        a sofa across a wall is refused."""
        lot, src = room_lot()
        out = place(lot, multi_lot(), [{"lead": 50, "x": 12, "y": 15, "direction": 4}, {"lead": 60, "x": 13, "y": 15, "direction": 6}])
        new = {(r[0], r[2]): r[4] for r in out[len(lot):]}
        self.assertEqual(sorted(k for k in new if k[0] == lt.T_OBJECT), [(lt.T_OBJECT, 8), (lt.T_OBJECT, 11)])
        at = {k[1]: struct.unpack_from("<ff", v, 80) for k, v in new.items() if k[0] == lt.T_XMTO}
        self.assertEqual(at, {8: (15.5, 12.5), 9: (14.5, 12.5), 10: (13.5, 12.5), 11: (15.5, 13.5), 12: (16.5, 13.5)})
        self.assertEqual(struct.unpack_from("<ii", new[(lt.T_XMTO, 10)], len(new[(lt.T_XMTO, 10)]) - 26), (-2, 0))
        self.assertEqual({struct.unpack_from("<h", v, len(v) - 2)[0] for k, v in new.items() if k[0] == lt.T_XMTO and k[1] in (8, 9, 10)}, {8})
        rep = cc_check.check_lot(dbpf_write.package_bytes(out), src)
        self.assertTrue(rep.ok, rep.problems)
        res = [r[:4] + (bytes(bytearray(r[4][:80]) + struct.pack("<f", 14.5) + r[4][84:]),) if r[0] == lt.T_XMTO and r[2] == 10 else r for r in out]
        bad = cc_check.check_lot(dbpf_write.package_bytes(res), src)
        self.assertFalse(bad.ok)
        self.assertIn("where its record says", bad.problems[0])
        with self.assertRaisesRegex(lt.Bad, "wall through it"):
            place(lot, multi_lot(), [{"lead": 50, "x": 14, "y": 13, "direction": 2}])
        with self.assertRaisesRegex(lt.Bad, "isn't one"):
            place(lot, multi_lot(), [{"lead": 50, "x": 12, "y": 13, "direction": 4}], multi=False)

    def test_a_bath_needs_a_wall_across_one_end(self):
        """(r97, 19 Dec sitting) A two-tile bath goes in only with a wall across one of its short ends: a bath standing
        free hung the game after moving in, one with its end on a wall loaded and was used. A wall along its long
        side alone isn't enough. Lot check catches a free-standing bath in a lot written before the rule."""
        lot, src = room_lot()   # (room 12-16 by 12-16: walls along x = 12, x = 16, y = 12 and y = 16)
        self.assertEqual(sorted(lt.offers(bath_lot(), multi=True)), [90])
        for at in ({"x": 13, "y": 12, "direction": 2},    # (along y from the y = 12 wall)
                   {"x": 15, "y": 14, "direction": 0},    # (along x, its lead's end on the x = 16 wall)
                   {"x": 13, "y": 15, "direction": 6}):   # (along y, its lead's end on the y = 16 wall)
            with self.subTest(at=at):
                out = place(lot, bath_lot(), [dict(lead=90, **at)])
                rep = cc_check.check_lot(dbpf_write.package_bytes(out), src)
                self.assertTrue(rep.ok, rep.problems)
        for at in ({"x": 14, "y": 13, "direction": 0},    # (in the middle of the room)
                   {"x": 14, "y": 12, "direction": 0}):   # (its long side on the y = 12 wall, both ends free)
            with self.subTest(at=at):
                with self.assertRaisesRegex(lt.Bad, "thing 1 is a bath: it needs a wall across one of its ends"):
                    place(lot, bath_lot(), [dict(lead=90, **at)])
        with mock.patch.object(lt, "END_WALL", re.compile("^$")):   # (written as before the rule)
            old = place(lot, bath_lot(), [{"lead": 90, "x": 14, "y": 13, "direction": 0}])
        got = cc_check.check_lot(dbpf_write.package_bytes(old), src)
        self.assertFalse(got.ok)
        self.assertIn("a bath has no wall across either end", got.problems[0])

    def test_a_copy_whose_thread_reads_two_ways(self):
        """(17 Dec) The game's cheap fridge's thread, copied in as object 13, also reads from an earlier start, with
        frames naming -1 and 4096: the checker takes the copy, as one reading of it is right. A source record that reads
        two ways isn't offered at all (which ids to change wouldn't be sure)."""
        T = lambda d: (lt.T_XOBJ, d)
        src = with_objects(template(173), 173, [(40, 1, T(state(40, 40, 22.5, 22.5, 1, 0, thread=fridge_thread(40, 1))),
                                                 obj_record(b"fridgecheap", 22.5, 22.5), (22, 22)),
                                                (13, 1, T(state(13, 13, 23.5, 22.5, 1, 0, thread=fridge_thread(13, 1))),
                                                 obj_record(b"fridgecheap", 23.5, 22.5), (23, 22))], [(0x22222222, 1, b"Fridge")])
        self.assertEqual([len(lt.read_states(state(i, i, 0, 0, 1, thread=fridge_thread(i, 1)), 173)) for i in (40, 13)], [1, 2])
        self.assertEqual(sorted(lt.offers(src)), [40], "the one that reads two ways isn't offered")
        lot, tsrc = room_lot()
        out = place(lot, src, [{"lead": 40, "x": x, "y": y, "direction": 0} for x, y in ((12, 12), (13, 12), (14, 12), (15, 12), (12, 13), (13, 13))])
        d = next(r[4] for r in out if r[0] == lt.T_XOBJ and r[2] == 13)
        first, second = lt.read_states(d, 171)
        self.assertEqual([lt._frame_ids(d, fr) for fr in first["frames"]], [(-1, 3), (4096, 1)], "the wrong reading comes first")
        self.assertEqual({lt._frame_ids(d, fr) for fr in second["frames"]}, {(13, 13)})
        rep = cc_check.check_lot(dbpf_write.package_bytes(out), tsrc)
        self.assertTrue(rep.ok, rep.problems)

    def test_a_window_off_its_wall_is_refused(self):
        lot, src = room_lot()
        out = place(lot, bin_lot(), [{"lead": 40, "x": 13, "y": 13, "direction": 0}])
        res = []
        for r in out:   # (the fridge made out to be a window: field 13 164, in the room's middle)
            if r[0] == lt.T_XOBJ and r[2] == 8:
                b = bytearray(r[4])
                st = lt.read_state(r[4], 171)
                struct.pack_into("<h", b, st["data"] + 2 * lt.F_WALLS, 164)
                r = r[:4] + (bytes(b),)
            res.append(r)
        got = cc_check.check_lot(dbpf_write.package_bytes(res), src)
        self.assertFalse(got.ok)
        self.assertIn("isn't on a wall", got.problems[0])


if __name__ == "__main__":
    unittest.main()
