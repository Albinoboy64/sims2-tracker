"""8.47: a table or decor the player made, on one of the Lot maker's lots (studio/lotmade.py and server_parts/lot_made_things.py)."""
import hashlib
import json
import os
import struct
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_lotthings as tt
import test_lotversion as tv
import test_measured as tm

import dbpf
from studio import cc_check, dbpf_write, lotmade, lotthings as lt, lotversion as lv, lotwalls as lw, measured

s7 = lambda t: bytes([len(t)]) + t.encode()


def placed(model="tableFake", version=206):
    """A made-up shipped bin lot with the game's table (100) on it, its record as the game writes one."""
    place = struct.pack("<7f", 20.5, 18.5, 0.75, *lt.turn_quat(2))
    pairs = [("tablefake_wood_dark", "wood"), ("tablefake_shadow_alpha", "groundshadow")]
    rec = bytes(64) + struct.pack("<II", lt.T_OBJECT, 17) + b"\x07cObject" + s7(model) + struct.pack("<I", 1) + s7(model) + struct.pack("<2I", 12, len(pairs)) \
        + b"".join(s7(m) + s7(p) for m, p in pairs) + place + struct.pack("<I", 1) + s7("tableend") + struct.pack("<7f", 0, 0, 0, 0, 0, 0, 1) \
        + struct.pack("<10I", 0, 0, 1, 0, 0, 0, 0, 0, 0, 0) + place
    parts = tt.with_objects(tv.template(version), version, [(100, 1, (lt.T_XOBJ, tt.state(100, 100, 20.5, 18.5, 1, 2, version=version)), rec, (20, 18))], [(tm.GUID, 1, b"A Fake Table")])
    return [p[:4] + (_guid_last(p[4]),) if p[0] == lt.T_OBJT else p for p in parts]


def _guid_last(d):   # (test_lotthings' entries end with another number; the game's with the GUID again)
    ot = lt.read_objt(d)
    return lt.objt_bytes(dict(ot, entries=[(g, i, raw[:-4] + raw[:4]) for g, i, raw in ot["entries"]]))


class MadeThings(helpers.TempCase):
    def setUp(self):
        super().setUp()
        with mock.patch.dict(measured.KINDS, {"endtable": tm.KIND}, clear=True):
            self.res = tm.made()
        self.raw = dbpf_write.package_bytes(self.res["resources"])
        self.made = dict(lotmade.read(dbpf.Package("", self.raw)), swaps={tm.GUID: self.res["guid"]})

    def test_reading_a_made_table(self):
        self.assertEqual((self.made["guid"], self.made["name"], self.made["cost"]), (self.res["guid"], "Oak side table", 120))
        self.assertEqual(self.made["model"], dbpf_write.PREFIX + self.res["name"])
        self.assertEqual({p for _, p in self.made["materials"]}, {"top", "frame", "groundshadow"})
        with mock.patch.dict(measured.KINDS, {"endtable": tm.KIND}, clear=True):
            found = lotmade.sources([(1, tm.objd()), (2, tm.objd("Chair - Fake", 5))])
        self.assertEqual(lotmade.swaps(self.made, found), {tm.GUID: self.made["guid"]}, "the game's own that it's a copy of")
        self.assertEqual(lotmade.swaps(self.made, [{b"x": 1}]), {})

    def test_only_the_names_change(self):
        src = placed()
        out = lotmade.as_made(src, 100, self.made)
        changed = [a[0] for a, b in zip(src, out) if a != b]
        self.assertEqual(sorted(changed), sorted([lt.T_OBJT, lt.T_OBJECT]))
        o = lt.offers(out, True)[100]
        self.assertEqual((o["guid"], o["model"], o["kind"]), (self.made["guid"], self.made["model"].lower(), "thing"))
        a, b = (next(p[4] for p in parts if p[0] == lt.T_OBJECT and p[2] == 100) for parts in (src, out))
        self.assertEqual(a[lt.object_places(a)[0]:], b[lt.object_places(b)[0]:], "its place and nodes as they were")
        for m, part in self.made["materials"]:
            self.assertIn(s7(m) + s7(part), b)
        raw = next(r for g, i, r in lt.read_objt(next(p[4] for p in out if p[0] == lt.T_OBJT))["entries"] if i == 1)
        self.assertEqual((raw[:4], raw[-4:]), (struct.pack("<I", self.made["guid"]),) * 2)

    def test_it_goes_on_a_lot_and_passes_the_checker(self):
        src = tv.template()
        lot = tv.house(lv.raised_parts(src), storeys=1)
        out = lt.place_things(lot, [{"src": lotmade.as_made(placed(), 100, self.made), "lead": 100, "x": 15, "y": 15, "direction": 4, "level": 0, "value": 120}], True)
        rep = cc_check.check_lot(dbpf_write.package_bytes(out), src)
        self.assertTrue(rep.ok, rep.problems)

    def test_the_routes_offer_build_hold_and_pack_it(self):
        import sims2pack
        from studio import studio_server as studio
        game, install, out = (os.path.join(self.tmp, n) for n in ("g", "i", "out"))
        temps, shipped, objects = (os.path.join(install, "Base", "TSData", "Res", *p) for p in (("LotTemplates",), ("UserData", "LotCatalog"), ("Objects",)))
        for d in (temps, shipped, objects, out, os.path.join(game, "Downloads"), os.path.join(game, "LotCatalog")):
            os.makedirs(d)
        for path, parts in ((os.path.join(temps, "CommunityLotTemplate40x30.package"), tv.template()), (os.path.join(shipped, "cx_00000001.package"), placed()),
                            (os.path.join(objects, "objects.package"), tm.objects())):
            with open(path, "wb") as f:
                f.write(dbpf_write.package_bytes(parts))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.tmp, "m"), lambda: False)
        os.makedirs(made.folder)
        os.makedirs(made.home)
        with open(os.path.join(made.folder, "Oak.package"), "wb") as f:
            f.write(self.raw)
        with open(os.path.join(made.home, dbpf_write.MANIFEST), "w", encoding="utf-8") as f:
            json.dump({"made": [{"file": "Oak.package", "sha256": hashlib.sha256(self.raw).hexdigest(), "size": len(self.raw), "state": "saved", "undone": None, "resources": [],
                                 "needs_downloads": [], "kind": "table", "what": "the table “Oak”"}]}, f)
        cov = {"walls": [{"guid": tv.WALL, "name": "Paint", "cost": 1}], "floors": [{"guid": tv.FLOOR, "name": "Carpet", "cost": 1}], "roofs": []}
        key = "made/%08x" % self.made["guid"]
        plan = {"walls": [list(a) + list(b) + [tv.WALL, tv.WALL] for a, b in lw.room_walls(14, 12, 18, 16)],
                "floors": [[x, y, tv.FLOOR] for x in range(14, 18) for y in range(12, 16)], "things": [[key, 15, 13, 2, 0]]}
        ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Oak house", "description": "", "plan": plan}
        h, sc = mock.Mock(), mock.Mock()
        h._planner_ready = lambda planner: False
        with mock.patch.dict(measured.KINDS, {"endtable": tm.KIND}, clear=True), mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "_lot_coverings", lambda install: cov), \
                mock.patch.object(studio, "_share_dirs", lambda sc: (out, out)), mock.patch.object(studio, "NEWEST_THINGS_IN_GAME", True):
            rows = studio.lots_things(h, sc, {"hood": ["x"], "kind": ["community"], "width": ["40"], "depth": ["30"]})["things"]
            self.assertEqual([(r["name"], r["cost"], r["group"]) for r in rows if r["key"] == key], [("Oak side table", 120, "Made by you")])
            self.assertTrue(studio.lots_check(h, sc, ask).get("ok"))
            with mock.patch.object(studio, "MADE_THINGS_ON_LOTS", False):
                self.assertIn("only after they've been tested", studio.lots_put(h, sc, ask)["error"])
            with mock.patch.object(studio, "MADE_THINGS_ON_LOTS", True):
                r = studio.lots_sims2pack(h, sc, ask)
                pack = sims2pack.read(os.path.join(out, r["token"], r["name"]))
                self.assertEqual([(p.name, p.type) for p in pack.files], [("lotSegmentForUpload.sims", "Lot"), ("Oak.package", "Object")])
                with open(os.path.join(made.folder, "Oak.package"), "ab") as f:
                    f.write(b"!")
                self.assertIn("isn't in your game's own lots", studio.lots_check(h, sc, ask)["error"], "changed since: not offered any more")


class Clickable(unittest.TestCase):
    def test_one_made_before_the_click_shape_is_told_apart(self):
        """(8.47) the game finds a thing under the pointer by its mesh's own shape: without one it's never clicked, moved or sold."""
        from studio import dbpf_write as w
        g = {"name": "top", "pos": [(0, 0, 0), (1, 0, 0), (0, 1, 0)], "norm": [(0, 0, 1)] * 3, "uv": [(0, 0)] * 3, "faces": [0, 1, 2]}
        for click in (True, False):
            pk = dbpf.Package("", w.package_bytes([w.mesh("s2t_test_tslocator", [g], click=click)]))
            self.assertEqual(lotmade.clickable(pk), click)


if __name__ == "__main__":
    unittest.main()
