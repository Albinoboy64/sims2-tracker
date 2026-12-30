"""The writers' own readings held against the game's files (audit of 8.47, item 31). For lots, made tables and hairstyles
the checker reads a record with the same functions the writer builds it with, so a fault there would pass both checks.
Here every such record in the game's own shipped lots, and a good many in its object and 3D files (8.61, plan 309), is
read and written back, and must come out as the game wrote it: the one judge that isn't the tracker's own code. Read
only; skipped without the Legacy copy."""
import os
import re
import struct
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import dbpf

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection"
LOTS = os.path.join(GAME, "Base", "TSData", "Res", "UserData", "LotCatalog")

try:
    from studio import cc_check, hairstyles, lotmodel, lots, lotsteps, lotthings, lotwalls, measured
except ImportError:   # (a copy without the Studio)
    lots = None


@unittest.skipUnless(lots and os.path.isdir(LOTS), "the Legacy copy isn't installed here")
class ReadAndWrittenBack(unittest.TestCase):
    REAL_GAME = "the game's own shipped lots, read only; skipped without the Legacy copy"   # (tools/testgroup.py)

    @classmethod
    def setUpClass(cls):
        cls.parts = []   # [(lot, type, instance, bytes)]
        for pack in ("Base", "EP5", "EP9"):
            folder = os.path.join(GAME, pack, "TSData", "Res", "UserData", "LotCatalog")
            names = sorted(f for f in (os.listdir(folder) if os.path.isdir(folder) else []) if f.startswith("cx_") and f.endswith(".package"))
            for n in names[:8]:
                p = dbpf.Package(os.path.join(folder, n))
                cls.parts += [(pack + "/" + n, e[0], e[2], bytes(p.data(e))) for e in p.entries]

    def same(self, what, kind, read, write, least=10):
        n = 0
        for lot, t, i, raw in self.parts:
            if (t, i) == kind or kind[1] is None and t == kind[0]:
                try:
                    got = read(raw)
                except ValueError:   # (a form the tracker doesn't read, and so refuses: never one it would write)
                    continue
                if write(got) != raw:
                    self.fail("%s %x in %s doesn't come back as the game wrote it" % (what, i, lot))
                n += 1
        self.assertGreaterEqual(n, least, what)

    def test_lot_records(self):
        self.same("lot definition", (lots.T_LOTDEF, None), lots.read_def, lots.def_bytes)
        self.same("tile array", (lotwalls.T_ARRAY, None), lotwalls.read_array, lotwalls.array_bytes)
        self.same("wall graph", (lotwalls.T_GRAPH, None), lotwalls.read_graph, lotwalls.graph_bytes)
        self.same("wall layer", (lotwalls.T_LAYER, None), lotwalls.read_layer, lotwalls.layer_bytes)
        self.same("string map", (lotwalls.T_SMAP, None), lotwalls.read_smap, lotwalls.smap_bytes)
        self.same("world record", (lotwalls.T_WORLD, None), lotwalls.read_world, lotwalls.world_bytes)

    def test_object_records(self):
        self.same("object list", (lotthings.T_OBJM, 1), lotthings.read_objm, lotthings.objm_bytes)
        self.same("object types", (lotthings.T_OBJT, None), lotthings.read_objt, lotthings.objt_bytes)
        self.same("groups", (lotthings.T_OBJM, 2), lotsteps.read_groups, lotsteps.groups_bytes)

    def test_the_distance_models_mesh_node(self):
        n = 0
        for lot, t, _, raw in self.parts:
            if t != cc_check.T["GMND"]:
                continue
            g, i, i2, _ = struct.unpack_from("<4I", raw, 8)
            name = cc_check._after(raw, cc_check.s7_bytes("cSGResource") + struct.pack("<2I", 0, 2), "mesh node")
            self.assertEqual(lotmodel.node_bytes(name, (g, i, i2)), raw, lot)
            n += 1
        self.assertGreaterEqual(n, 5)


@unittest.skipUnless(lots and os.path.isdir(os.path.join(GAME, "Base", "TSData", "Res", "Sims3D")), "the Legacy copy isn't installed here")
class MadeItemsFiles(unittest.TestCase):
    """(plan 309) What made tables, hairstyles and face models share between their writer and the checker."""
    REAL_GAME = "the game's own object and 3D files, read only; skipped without the Legacy copy"   # (tools/testgroup.py)

    def read(self, *path, kinds, step=1):
        """[(type, bytes)] of every step-th resource of the kinds asked for in one of the base game's packages."""
        p = dbpf.Package(os.path.join(GAME, "Base", "TSData", "Res", *path))
        return [(e[0], bytes(p.data(e))) for e in [e for e in p.entries if e[0] in kinds][::step]]

    def test_a_made_tables_records(self):
        n = 0
        for _, d in self.read("Objects", "objects.package", kinds=(measured.T_OBJD,)):
            name, price = d[:64].split(b"\0")[0].decode("latin1"), struct.unpack_from("<H", d, 64 + 2 * measured.W_PRICE)[0]
            self.assertEqual(measured.new_objd(d, name, measured.guid_of(d), price), d, name)   # (given its own name, GUID and price)
            n += 1
        self.assertGreater(n, 3000)
        n = 0
        for _, d in self.read("Objects", "objects.package", kinds=(measured.T_STR, measured.T_CTSS), step=10):
            try:
                got = measured.text_list(d)
            except measured.MeasuredError:   # (a form the tracker refuses, never one it would write)
                continue
            self.assertEqual(measured.text_bytes(*got), d, got[0])
            n += 1
        self.assertGreater(n, 800)

    def test_a_made_tables_price_is_where_the_game_reads_it(self):
        """(703) By place, not by the tracker's own reader: byte 0x5C is the GUID and 0x64 the price, as Buy mode shows it for
        three of the game's tables; a made one has its own there, and nothing else is changed but the name and proxy GUID."""
        known = {"Table - Coffee - Moroccan": 225, "Table - Coffee - Pine": 90, "Table - End - Club": 250}
        found = {}
        for _, d in self.read("Objects", "objects.package", kinds=(measured.T_OBJD,)):
            name = d[:64].split(b"\0")[0].decode("latin1")
            if name in known:
                found[name] = struct.unpack_from("<H", d, 0x64)[0]
                new = measured.new_objd(d, "My table", 0x12345678, 321)
                self.assertEqual((new[:9], struct.unpack_from("<I", new, 0x5C)[0], struct.unpack_from("<H", new, 0x64)[0]), (b"My table\0", 0x12345678, 321))
                self.assertEqual(len(new), len(d))
                self.assertLessEqual({i for i in range(64, len(d)) if new[i] != d[i]}, {*range(0x5C, 0x60), 0x64, 0x65, *range(0x7A, 0x7E)}, name)
        self.assertEqual(found, known)

    def test_shapes(self):
        n = 0
        for _, d in self.read("Sims3D", "Objects06.package", kinds=(cc_check.T["SHPE"],), step=3):
            parts = measured.shape_parts(d)
            if not parts:   # (nothing drawn: refused as a table to copy)
                continue
            self.assertEqual(measured.shape_with_parts(d, parts), d)
            n += 1
        self.assertGreater(n, 800)

    def test_furniture_that_opens(self):
        """(28 Dec 2026) The game's wardrobes and dressers keep the shape they're clicked by on each bone that moves, in that bone's space, and none
        for the whole: worked out from their own corners as the tracker writes a made one's, each comes out where the game has it."""
        import face3d
        n = 0
        for _, d in self.read("Sims3D", "Objects03.package", kinds=(cc_check.T["GMDC"],)):
            if not any(x in d.lower() for x in (b"armoireartnouveau_tslocator", b"dressercolonial_tslocator")):
                continue
            b, m = cc_check.read_rcol(d, cc_check.T["GMDC"])["block"], face3d.Mesh(d)
            self.assertFalse(b["shape"])
            at, seen = 0, {}
            which = face3d.element(m._g, cc_check.E_BONES, "<4B")
            for g, size in zip(b["groups"], m.group_sizes):
                tris, at = m.t[at:at + size], at + size
                if g["bones"] and g["opacity"] == 0xFFFFFFFF:
                    start = len(m.v) - len(which)   # (the still parts' corners come first and have no bones)
                    for tri in tris:
                        bones = {g["bones"][which[j - start][0]] for j in tri}
                        self.assertEqual(len(bones), 1)
                        seen.setdefault(bones.pop(), []).extend(m.v[j] for j in tri)
            for bone, pts in seen.items():
                back = b["bones_at"][bone][4:]
                want = [(min(p[c] for p in pts) + back[c], max(p[c] for p in pts) + back[c]) for c in range(3)]
                shape = [p for tri in b["bone_shapes"][bone] for p in tri]
                for c in range(3):
                    self.assertAlmostEqual(min(p[c] for p in shape), want[c][0], places=3)
                    self.assertAlmostEqual(max(p[c] for p in shape), want[c][1], places=3)
            n += 1
        self.assertEqual(n, 2)

    def test_beds(self):
        """(29 Dec 2026) Every base game bed's meshes come apart and go back together to the byte, and its still frame's clickable shape is its own
        triangles in that bone's space, as the tracker makes one for a frame of its own."""
        from studio import madebeds
        n = 0
        for _, d in self.beds("Objects03.package"):
            m = madebeds._spans(d)
            self.assertEqual(madebeds.put_together(m), d)
            blends = [k for k, (idx, _, _) in enumerate(m["links"]) if any(m["els"][e][0] == madebeds.BLENDS and m["els"][e][2] for e in idx)]
            self.assertTrue(all(k == len(m["links"]) - 1 for k in blends), "the points with blend shapes come last (29 Dec 2026: a base after them flew off in use)")
            if not any(g[2].lower() == "frame" for g in m["groups"]):
                continue
            at, li, bones = madebeds._frame_of(m)
            e = {m["els"][k][0]: m["els"][k][2] for k in m["links"][li][0]}
            rows = lambda ident, k: [struct.unpack_from("<%df" % k, e[ident], o) for o in range(0, len(e[ident]), 4 * k)]
            own = {"pos": rows(madebeds.POS, 3), "norm": rows(madebeds.NORM, 3), "uv": rows(madebeds.UV, 2), "faces": m["groups"][at][3]}
            made = madebeds._spans(madebeds.reframed(d, [("frame", own)]))
            box = lambda s: [(min(c), max(c)) for c in zip(*[p for tri in cc_check.hull(cc_check.R(s["shapes"][bones[0]], "shape"), "shape") for p in tri])]
            for (a, b), (c, e_) in zip(box(m), box(made)):
                self.assertAlmostEqual(a, c, places=3)
                self.assertAlmostEqual(b, e_, places=3)
            made["shapes"], made["groups"][at] = m["shapes"], m["groups"][at]
            self.assertEqual(madebeds.put_together(made), d, "everything but that shape and its list of bones is the game's")
            n += 1
        self.assertGreaterEqual(n, 10)

    def beds(self, package):
        path = os.path.join(GAME, "Base", "TSData", "Res", "Sims3D", package)
        return [x for x in (self.read("Sims3D", package, kinds=(cc_check.T["GMDC"],)) if os.path.isfile(path) else []) if re.search(rb"bed(single|double)[a-z]+_(tslocator|root_rot)_gmdc", x[1][:200].lower())]

    def test_face_models_and_mesh_nodes(self):
        """The plain models and mesh nodes the tracker writes itself are the game's own for its faces, byte for byte."""
        n = {"CRES": 0, "GMND": 0}
        for t, d in self.read("Sims3D", "CASFace.package", kinds=(cc_check.T["CRES"], cc_check.T["GMND"])):
            try:
                cc_check.NODE_READERS[t](d)   # (it reads the names and links, writes the whole again and wants the same bytes)
            except cc_check.Bad:   # (a fuller one, which the tracker doesn't write)
                continue
            n[cc_check.NAMES[t]] += 1
        self.assertTrue(n["CRES"] > 400 and n["GMND"] > 600, n)

    def test_a_hairstyles_copied_models(self):
        """Renamed for a copy and named back, a Sim's models and mesh nodes are the game's again, with the same digest throughout."""
        for kind, package in (("CRES", "Sims06.package"), ("GMND", "Sims04.package")):
            n = 0
            for _, d in self.read("Sims3D", package, kinds=(cc_check.T[kind],), step=4):
                names = list(dict.fromkeys(x[2] for x in cc_check.scene_names(d)))
                if not names or len({x.lower() for x in names}) < len(names):   # (one name in two cases can't be put back)
                    continue
                new = {x.lower(): "s2t_test%d%s" % (k, cc_check.SG_NAME_END.search(x.encode("latin1")).group(0).decode("latin1")) for k, x in enumerate(names)}
                links = [(t, g, i, i2) for g, i, i2, t in hairstyles._links(d)]
                keys = {x: (x[0], 0x1C050000, 0xFF000000 + k, k) for k, x in enumerate(dict.fromkeys(links))}
                copy = hairstyles._renamed(d, new, keys)
                self.assertNotEqual(copy, d, names[0])
                self.assertEqual(cc_check.copied_digest(copy), cc_check.copied_digest(d), names[0])
                back = hairstyles._renamed(copy, {v.lower(): next(x for x in names if x.lower() == k) for k, v in new.items()}, {v: k for k, v in keys.items()})
                self.assertEqual(back, d, names[0])
                n += 1
            self.assertGreater(n, 200, kind)


@unittest.skipUnless(lots and os.path.isdir(LOTS), "the Legacy copy isn't installed here")
class HairFromAPhoto(helpers.TempCase):
    """(29 Dec 2026) A hair made from a photo is copies of the game's own styles with a mesh of its own: put together from the game's real files, checked, and
    each copied part held against the one it came from."""
    REAL_GAME = "the game's own hairstyles and heads, read only; skipped without the Legacy copy"   # (tools/testgroup.py)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import tempfile
        from unittest import mock

        import face3d
        from studio import madehair, savedsim
        cls.mh = madehair
        d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        real = face3d.Install._packages
        only = mock.patch.object(face3d.Install, "_packages", lambda self: [p for p in real(self) if p.lower().startswith(GAME.lower())])
        only.start()
        cls.addClassCleanup(only.stop)
        cls.planner = face3d.Planner(d.name)
        cls.planner.install.ready()
        cls.db = cls.planner._hair_db()
        cls.src = hairstyles.GameSource(cls.planner.install, cls.planner.tex, savedsim.bins_files(GAME), hairstyles.scene_files(GAME))
        os.makedirs(os.path.join(d.name, "Downloads"))
        cls.world = cc_check.World.from_install(savedsim.game_packages(GAME), os.path.join(d.name, "Downloads"))
        cls.faces = madehair.game_files(cls.src, cls.db)

    def made(self, sex):
        """Three shells of the top of the game's own head, as the hair maker would leave them."""
        import math
        heads = self.faces["heads"]
        f, v = (heads["af" if sex == 1 else "am"][k] for k in "fv")
        top = [k for k in range(0, len(f), 3) if min(v[c][2] for c in f[k:k + 3]) > 1.70]
        used = [k + c for k in top for c in range(3)]   # (corners: every age's head has the same triangles, not the same points)
        self.assertGreater(len(top), 40)
        groups = [{"name": n, "tex": 0, "solid": not k, "uv": [[(i % 7) / 7, (i % 5) / 5] for i in used], "f": list(range(len(used))), "bones": [[[7, .75], [6, .25]]] * len(used)}
                  for k, n in enumerate(("hair", "hairalpha3", "hairalpha5"))]
        ages = {a: [{"v": [[p + q * .01 * (k + 1) for p, q in zip(heads[a]["v"][i], heads[a]["n"][i])] for i in (heads[a]["f"][c] for c in used)], "n": [heads[a]["n"][heads[a]["f"][c]] for c in used]} for k in range(3)] for a in self.mh.AGES[sex]}
        self.assertTrue(all(math.isfinite(x) for held in ages.values() for h in held for p in h["v"] for x in p))
        return {"v": 1, "groups": groups, "ages": ages, "pictures": [(128, 128, bytes((120, 80, 40, 255)) * (128 * 128))]}

    def test_a_name_the_game_has_the_number_of(self):
        """The game's numbers are 24 bits, so one hair in a few hundred had one of its own, and was refused or lost an age: the next name is taken."""
        made, first = self.made(1), self.mh.base_name("A test", "0123456789abcdef")
        plain = self.mh.build(self.src, self.db, made, 1, "A test", "0123456789abcdef", None, lambda *k: False)
        self.assertEqual(plain["name"], first)
        named = [r[:4] for r in plain["resources"] if r[0] in (cc_check.T[k] for k in ("TXTR", "TXMT", "GMDC", "GMND", "SHPE", "CRES"))]
        asked = set()
        self.mh.free_name(self.src, self.db, 1, plain["tone"], made["groups"], made["pictures"], self.mh.AGES[1].values(), "A test", "0123456789abcdef", lambda *k: asked.add(k))
        self.assertEqual(set(named), asked)                                    # (every one of them is asked about)
        for taken in (named[0], named[-1], next(k for k in named if k[0] == cc_check.T["TXTR"])):
            got = self.mh.build(self.src, self.db, made, 1, "A test", "0123456789abcdef", None, lambda *k: k == taken)
            self.assertEqual((got["name"], got["ages"]), (first + "x2", plain["ages"]))
            self.assertNotIn(taken, [r[:4] for r in got["resources"]])

    def test_put_together_and_checked(self):
        from studio import dbpf_write, recolour
        for sex in (1, 2):
            got = self.mh.build(self.src, self.db, self.made(sex), sex, "A test", "0123456789abcdef")
            self.assertEqual(got["ages"], [72, 16, 4, 2, 1])
            self.assertEqual(len(got["from"]), 5)
            world = self.world.for_one_check()
            world.add_copied(got["copied"])
            rep = cc_check.check(dbpf_write.package_bytes(got["resources"]), world)
            self.assertTrue(rep.ok, rep.problems[:5])
            self.assertFalse(cc_check.check(dbpf_write.package_bytes(got["resources"]), self.world.for_one_check()).ok)   # (never without the game's own to hold it against)
            digests = {cc_check.copied_digest(d) for d in got["copied"]}
            for t, _g, _i, _i2, d in got["resources"]:
                if t in (cc_check.T["CRES"], cc_check.T["GMND"]):
                    self.assertIn(cc_check.copied_digest(d), digests)
            # each Create-a-Sim entry is the game's but for what names it, and what it wears
            entries = [dict((k, v) for _, k, v in recolour.cpf_items(d)) for t, _g, _i, _i2, d in got["resources"] if t == cc_check.T["GZPS"]]
            for mine, key in zip(entries, got["from"]):
                game = {k: v for _, k, v in hairstyles.chain(self.src, key)["part"][0]}
                self.assertEqual({k for k in game if not k.startswith("override") and k != "product" and mine.get(k) != game[k]} - {"name", "family", "creator", "flags", "resourcekeyidx", "shapekeyidx", "numoverrides"}, set())

    def test_put_in_the_game_undone_and_put_back(self):
        """(30 Dec 2026, as it was switched on) The button's whole way, into a made-up Downloads: checked, saved, asked for twice, taken out and put back."""
        import json
        from types import SimpleNamespace as NS
        from unittest import mock

        from studio import dbpf_write, studio_server as ss
        job, data, downloads = "0123456789abcdef", os.path.join(self.tmp, "data"), os.path.join(self.tmp, "game", "Downloads")
        folder = os.path.join(data, "studio", "hair", job)
        os.makedirs(folder)
        os.makedirs(downloads)
        left = self.made(1)
        for n, (w, h, raw) in enumerate(left["pictures"]):
            with open(os.path.join(folder, "picture%d.rgba" % n), "wb") as f:
                f.write(raw)
        left["pictures"] = [{"file": "picture%d.rgba" % n, "w": w, "h": h} for n, (w, h, _) in enumerate(left["pictures"])]
        for name, what in (("hair.json", left), ("job.json", {"sex": 1})):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                json.dump(what, f)
        made = dbpf_write.MadeFolder(downloads, data, lambda: False)
        h, sc = NS(_get_planner=lambda: self.planner, _planner_ready=lambda p: True), NS(root=os.path.join(data, "studio"))
        ask = {"job": job, "name": "A test"}
        self.assertTrue(ss.PHOTO_HAIR_IN_GAME)
        with mock.patch.object(ss, "_make_ready", lambda *a: (self.planner, GAME, made)), mock.patch.object(ss, "_ingame_place", lambda *a: (None, GAME, made)), \
                mock.patch.object(ss, "_hair_kit", lambda sc: NS(folder=lambda j: folder)), mock.patch.object(ss, "_game_running", lambda: False):
            looked = ss.photo_hair_check(h, sc, ask)
            self.assertTrue(looked.get("ok"), looked)
            self.assertEqual(os.listdir(downloads), [])                        # (Check only writes nothing)
            put = ss.photo_hair_put(h, sc, ask)
            self.assertNotIn("error", put)
            self.assertEqual(put["ages"], [72, 16, 4, 2, 1])
            path = os.path.join(made.folder, put["file"])
            with open(path, "rb") as f:
                raw = f.read()
            self.assertEqual(ss.photo_hair_put(h, sc, ask), {"error": ss.SAME_THERE})
            made.undo(put["file"])
            self.assertFalse(os.path.exists(path))
            back = ss.made_put_back(h, sc, {"file": put["file"]})
            self.assertTrue(back.get("ok"), back)
            with open(path, "rb") as f:
                self.assertEqual(f.read(), raw)


if __name__ == "__main__":
    unittest.main()
