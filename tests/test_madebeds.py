"""(29 Dec 2026) A single and a double bed from their sizes (studio/madebeds.py): the game's own bed with only its still frame changed. Everything here
is made up: test_measured's small game with a bed in place of its table, laid out as the base game's are."""
import os
import struct
import unittest
from unittest import mock

import helpers
import test_measured as tm

try:
    from studio import cc_check, madebeds, measured
    from studio import dbpf_write as w
    from studio import studio_server as studio
except ImportError:   # (a copy without the Studio)
    madebeds = None

T = cc_check.T if madebeds else {}
BED = "bedfake"
GUIDS = [0x22220000 + n for n in range(7)]
STILL = [((0, 0, 0, 1), (0, 0, 0)), ((0, 0, 0, 1), (0, -0.5, 0)), ((0, 0, 0, 1), (-0.5, -0.5, 0))]


def group(name, box, bone, opacity=0xFFFFFFFF):
    P, N, U, F = measured._box(*box)
    return {"name": name, "pos": P, "norm": N, "uv": U, "faces": F, "bones": [bone], "assign": [(0, 255, 255, 255)] * len(P),
            "weights": [(1.0, 0.0, 0.0)] * len(P), "opacity": opacity}


def shape(name, gmnd, parts):
    s7 = tm.s7
    return (tm._links(tm._gkey(gmnd, T["GMND"])) + struct.pack("<2I", 1, T["SHPE"]) + s7("cShape") + struct.pack("<2I", T["SHPE"], 8)
            + s7("cSGResource") + struct.pack("<2I", 0, 2) + s7(name) + s7("cReferentNode") + struct.pack("<2I", 0, 1) + s7("cObjectGraphNode")
            + struct.pack("<3I", 0, 4, 0) + s7("") + struct.pack("<2I", 1, 0) + struct.pack("<I", 1) + bytes([0, 0, 0, 0, 1]) + s7(gmnd)
            + struct.pack("<I", len(parts)) + b"".join(s7(g) + s7(m) + bytes(9) for g, m in parts))


def node(name, gmdc):
    s7 = tm.s7
    return (tm._links(tm._gkey(gmdc, T["GMDC"])) + struct.pack("<2I", 1, T["GMND"]) + s7("cGeometryNode") + struct.pack("<2I", T["GMND"], 12)
            + s7("cSGResource") + struct.pack("<2I", 0, 2) + s7(name) + bytes(30))


def game_mesh(name, groups, joints=()):
    """A mesh as the game names its own, without the tracker's group in front."""
    d = w.mesh("s2t_x", groups, joints, click=bool(joints))[4]
    return d.replace(tm.s7(w.PREFIX + "s2t_x_gmdc"), tm.s7(name), 1)


def files():
    cres = tm.scene_files()["cres", tm.MODEL + "_cres"].replace(tm.s7(tm.MODEL + "_cres"), tm.s7(BED + "_cres"))
    n = struct.unpack_from("<I", cres, 4)[0]
    cres = tm._links(tm._gkey(BED + "_untagged0_shpe", T["SHPE"]), tm._gkey(BED + "_root_rot_shpe", T["SHPE"])) + cres[8 + 16 * n:]
    body = [group("bedding", (-0.44, -0.27, 0.4, 0.44, 2.0, 0.7), 1), group("frame", (-0.44, -0.3, 0.0, 0.44, 2.05, 0.4), 2),
            group("bed_opacityplane", (-0.44, 0.1, 0.4, 0.44, 0.4, 0.71), 1, 5)]
    wall = [{**group("southwallshadow", (-0.5, -0.41, 0.0, 0.5, -0.4, 0.95), 0, 7)}, {**group("groundshadow", (-0.5, -0.4, 0.01, 0.5, 2.1, 0.011), 0, 7)}]
    for g in wall:
        for k in ("bones", "assign", "weights"):
            del g[k]
    old = tm.scene_files()
    out = {("cres", BED + "_cres"): cres,
           ("shpe", BED + "_untagged0_shpe"): shape(BED + "_untagged0_shpe", BED + "_tslocator_gmnd", [("frame", BED + "_frame_wood"), ("bedding", madebeds.BEDDING_NAME % "blue"), ("bed_opacityplane", "bed_opacityplane")]),
           ("shpe", BED + "_root_rot_shpe"): shape(BED + "_root_rot_shpe", BED + "_root_rot_gmnd", [("southwallshadow", BED + "_shadows_alpha"), ("groundshadow", BED + "_shadows_alpha")]),
           ("gmnd", BED + "_tslocator_gmnd"): node(BED + "_tslocator_gmnd", BED + "_tslocator_gmdc"), ("gmnd", BED + "_root_rot_gmnd"): node(BED + "_root_rot_gmnd", BED + "_root_rot_gmdc"),
           ("gmdc", BED + "_tslocator_gmdc"): game_mesh(BED + "_tslocator_gmdc", body, STILL), ("gmdc", BED + "_root_rot_gmdc"): game_mesh(BED + "_root_rot_gmdc", wall),
           ("txmt", BED + "_frame_wood_txmt"): old["txmt", tm.MODEL + "_wood_txmt"]}
    for b in ("blue", "leopard"):
        out["txmt", madebeds.BEDDING_NAME % b + "_txmt"] = old["txmt", tm.MODEL + "_wood_txmt"]
    return out


def objects(n):
    out = [(t, g, i, i2, d.replace(tm.MODEL.encode(), BED.encode()) if t == measured.T_STR else d) for t, g, i, i2, d in tm.objects()]
    return out + [(measured.T_OBJD, tm.GROUP, 0x41B0 + k, 0, tm.objd("%s - %d" % (tm.SOURCE, k), GUIDS[k], k)) for k in range(n - 1)]


def kinds():
    return {k: dict(v, source=tm.SOURCE, model=BED) for k, v in madebeds.KINDS.items()}


def ask(kind="singlebed", **more):
    return {**{f: v[3] for f, v in madebeds.SIZES.items()}, "base": "plain", "legs": "four", "bedding": "blue", "price": 400, "top_finish": tm.FINISH,
            "frame_finish": tm.FRAME_FINISH, **more}


def make(kind="singlebed", scene=None, **more):
    with mock.patch.dict(measured.KINDS, kinds()):
        return measured.make(objects(madebeds.KINDS[kind]["objds"]), scene or tm.scene_of(files()), kind, ask(**more), "Oak bed", "", {tm.GUID, *GUIDS}, {tm.GROUP})


def check(res, kind="singlebed"):
    wld = tm.world(guids=(tm.GUID, *GUIDS))
    wld.allow_objects(objects(madebeds.KINDS[kind]["objds"]), tm.scene_of(files()))
    with mock.patch.dict(measured.KINDS, kinds()):
        return cc_check.check(w.package_bytes([tuple(r) for r in res]), wld)


def mesh_of(res):
    return next(k for k, r in enumerate(res) if r[0] == T["GMDC"] and b"_tslocator_gmdc" in r[4][:200])


@unittest.skipIf(madebeds is None, "Studio isn't part of this copy")
class Beds(unittest.TestCase):
    def test_every_style_and_size_passes_the_checker(self):
        for kind, k in madebeds.KINDS.items():
            for base in k["bases"]:
                for legs in madebeds.LEGS:
                    for pick in (1, 2, 3):
                        rep = check(make(kind, base=base, legs=legs, **{f: v[pick] for f, v in madebeds.SIZES.items()})["resources"], kind)
                        self.assertEqual(rep.problems, [], (kind, base, legs, pick))
            rep = check(make(kind, width=60, depth=110)["resources"], kind)
            self.assertEqual(rep.problems, [], "a footboard higher than the headboard")

    def test_a_photo_sits_in_the_middle(self):
        """(2322) of the boards and base together, in the mesh and in the page's drawing."""
        import face3d
        for kind in madebeds.KINDS:
            res = make(kind, top_finish=tm.picture(), frame_finish=tm.FRAME_FINISH)["resources"]
            self.assertEqual(check(res, kind).problems, [], kind)
            mesh, at, corners = face3d.Mesh(res[mesh_of(res)][4]), 0, {}
            for g, n in zip(mesh.groups, mesh.group_sizes):
                corners[g] = sorted({j for tri in mesh.t[at:at + n] for j in tri})
                at += n
            mid = measured.middle_of([mesh.v[j] for g in ("top", "frame") for j in corners[g]])
            for g, own in (("top", True), ("frame", False)):
                for j in corners[g]:
                    (a, b), (ua, vb) = measured.FACE_WAYS[tuple(round(c) for c in mesh.n[j])]
                    want = [0.5 + ua * (mesh.v[j][a] - mid[a]), 0.5 + vb * (mesh.v[j][b] - mid[b])] if own else [ua * mesh.v[j][a], vb * mesh.v[j][b]]
                    for x, y in zip(mesh.uv[j], want):
                        self.assertAlmostEqual(x, y, places=4, msg=(kind, g))
            with mock.patch.object(studio, "_table_asked"):
                page = studio.tables_shape(dict(ask(kind), kind=kind, top_finish="photo"))["middle"]
            for p, m in zip(page, mid):
                self.assertAlmostEqual(p, m, places=4)

    def test_only_the_frame_changes(self):
        d = files()["gmdc", BED + "_tslocator_gmdc"]
        self.assertEqual(madebeds.put_together(madebeds._spans(d)), d)
        k = madebeds.KINDS["singlebed"]
        solids = madebeds.solid_groups(k, (1.1, 0.65, 0.05, 0.07), "slats", "four")
        was, now = madebeds._spans(d), madebeds._spans(madebeds.reframed(d, solids))
        self.assertEqual([g[2] for g in now["groups"]], ["bedding", "top", "frame", "bed_opacityplane"])
        for g in was["groups"]:
            if g[2] != "frame":
                mine = next(x for x in now["groups"] if x[2] == g[2])
                self.assertEqual((mine[0], *mine[2:]), (g[0], *g[2:]))
                self.assertEqual([now["els"][n] for n in now["links"][mine[1]][0]], [was["els"][n] for n in was["links"][g[1]][0]], "its points too")
        self.assertEqual([g[1] for g in now["groups"]], [0, 1, 2, 3], "each group's points in the groups' own order, as in the game's beds: the last stay last")
        self.assertEqual([e for idx, _, _ in now["links"] for e in idx], list(range(len(now["els"]))), "and nothing added after them")
        self.assertEqual((now["joints"], now["middle"]), (was["joints"], was["middle"]))
        self.assertEqual([n for n, (a, b) in enumerate(zip(was["shapes"], now["shapes"])) if a != b], [2], "and only the frame's own bone's clickable shape")
        # (in the bone's own space, which is half a metre along from the bed's)
        x = [p[0] for t in cc_check.hull(cc_check.R(now["shapes"][2], "shape"), "shape") for p in t]
        self.assertAlmostEqual(min(x), -0.455 - 0.5, 5)

    def test_shadows_follow_the_headboard(self):
        z = lambda d: sorted({round(v, 3) for i, _, data, _ in madebeds._spans(d)["els"] if i == madebeds.POS for v in struct.unpack("<%df" % (len(data) // 4), data)[2::3]})
        d = files()["gmdc", BED + "_root_rot_gmdc"]
        self.assertEqual(z(madebeds.shadows(d, 1.854, 0.927)), [0.0, 0.01, 0.011, 1.9])
        self.assertEqual(madebeds.shadows(d, 0.927, 0.927), d)

    def test_the_bedding_is_the_games(self):
        res = make(bedding="leopard")["resources"]
        body = next(r[4] for r in res if r[0] == T["SHPE"] and b"_untagged0_shpe" in r[4][:200])
        parts = measured.shape_parts(body)
        self.assertEqual([g for g, _ in parts], ["top", "frame", "bedding", "bed_opacityplane"])
        self.assertEqual(parts[2][1], "beddoublecolonial_bedding_leopard")
        self.assertEqual(check(res).problems, [])
        for bad in ({"bedding": "silk"}, {"bedding": None}, {"legs": "wheels"}):
            with self.assertRaisesRegex(measured.MeasuredError, "from those listed"):
                make(**bad)
        with self.assertRaisesRegex(measured.MeasuredError, "aren't in the game's 3D files"):
            make(bedding="gray")
        with self.assertRaisesRegex(measured.MeasuredError, "headboard height must be from 60 to 180 cm"):
            make(width=300)

    def test_the_checker_reads_it_on_its_own_terms(self):
        res = make()["resources"]
        at = mesh_of(res)
        t, g, i, i2, d = res[at]

        def said(new):
            return " ".join(check([(t, g, i, i2, new) if n == at else r for n, r in enumerate(res)]).problems)
        spans = madebeds._spans(d)
        bed = next(x for x in spans["groups"] if x[2] == "bedding")
        n = spans["links"][bed[1]][0][0]
        moved = bytearray(spans["els"][n][2])
        moved[0] ^= 1
        spans["els"][n] = spans["els"][n][:2] + (bytes(moved),) + spans["els"][n][3:]
        self.assertIn("mesh isn't the game bed's, renamed", said(madebeds.put_together(spans)), "one point of the bedding moved")
        k = madebeds.KINDS["singlebed"]
        game = files()["gmdc", BED + "_tslocator_gmdc"]

        def framed(tops, frame):
            from studio import madeshapes
            new = madebeds.reframed(game, [("top", madeshapes._boxes(tops)), ("frame", madeshapes._boxes(frame))])
            return said(madebeds._named(new, BED + "_tslocator_gmdc", w.PREFIX + next(r["name"] for r in [make()]) + "_tslocator_gmdc"))
        tops, frame = madebeds.boxes(k, (1.1, 0.65, 0.05, 0.07), "plain", "four")
        self.assertEqual(framed(tops, frame), "")
        self.assertIn("gets in the way of the bedding", framed(tops, frame + [(-0.1, 0.5, 0.45, 0.1, 0.7, 0.9)]))
        self.assertIn("gets in the way of the bedding", framed(tops, frame + [(0.44, 0.5, 0.3, 0.46, 0.7, 0.8)]), "nothing to climb over")
        self.assertIn("outside its tiles", framed(tops, frame + [(0.4, -0.3, 0, 0.8, -0.28, 0.2)]))
        self.assertIn("nothing for the mattress to lie on", framed(tops, frame[1:]))
        self.assertIn("no headboard", framed(tops[1:], frame))

    def test_a_bed_the_tracker_cant_read_is_refused(self):
        got = files()
        game = madebeds._spans(got["gmdc", BED + "_tslocator_gmdc"])
        at, li, _ = madebeds._frame_of(game)
        n = game["links"][li][0][3]
        i, header, data, rest = game["els"][n]
        game["els"][n] = (i, header, b"\1" + data[1:], rest)   # (a frame with a corner on another bone: one that moves)
        got["gmdc", BED + "_tslocator_gmdc"] = madebeds.put_together(game)
        with self.assertRaisesRegex(measured.MeasuredError, "isn't laid out"):
            make(scene=tm.scene_of(got))
        del got["gmnd", BED + "_root_rot_gmnd"]
        with self.assertRaisesRegex(measured.MeasuredError, "isn't in the game's 3D files"):
            make(scene=tm.scene_of(got))

    def test_a_second_try_has_names_of_its_own(self):
        a, b, c = make(), make(again=1), make(again=2)
        self.assertEqual(a["name"], b["name"])
        self.assertNotEqual(a["name"], c["name"])
        self.assertEqual(check(c["resources"]).problems, [])


@unittest.skipIf(madebeds is None, "Studio isn't part of this copy")
class CheckOf43237d01(unittest.TestCase):
    """The faults the check of the merged beds found (29 Dec 2026)."""

    def test_a_made_bed_can_be_clicked_on(self):
        """(2298) its second mesh is only its shadows, so You've made said it couldn't be."""
        import dbpf
        from studio import lotmade
        for kind in madebeds.KINDS:
            self.assertTrue(lotmade.clickable(dbpf.Package("", w.package_bytes(make(kind)["resources"]))), kind)

    def test_no_layout_pictures_for_bedding(self):
        """(2299)"""
        self.assertFalse({"stripes", "template"} & set(madebeds.BEDDING))
        self.assertIsNone(madebeds.named("stripes"))

    def test_posts_as_wide_as_the_box_says(self):
        """(2302) they stopped at 10 cm while the box went on to 14."""
        k = madebeds.KINDS["singlebed"]
        for cm in madebeds.SIZES["leg"][1:3]:
            tops, frame = madebeds.boxes(k, (1.1, 0.65, 0.05, cm / 100), "posts", "four")
            self.assertAlmostEqual(tops[0][3] - tops[0][0], cm / 100)
            self.assertAlmostEqual(frame[-1][3] - frame[-1][0], cm / 100)

    def test_a_photo_goes_in_foot_first(self):
        """(2303) the first row of a finish is at the foot of a made side, so a photo laid in as it is stood on its head."""
        import base64
        px = bytes((255, 0, 0, 255)) * (256 * 128) + bytes((0, 0, 255, 255)) * (256 * 128)   # (red over blue)
        url = "data:image/png;base64," + base64.b64encode(studio.face3d_png(256, 256, px)).decode()
        body = dict(tm.BODY, kind="endtable", top_finish="photo", top_picture=url, frame_finish="photo", frame_picture=url)
        with mock.patch.object(studio, "room_materials", lambda planner: {"floors": []}):
            got = studio._table_body(None, body)
        for part in ("top_finish", "frame_finish"):
            self.assertEqual((got[part][0], got[part][1], bytes(got[part][2][:4]), bytes(got[part][2][-4:])), (256, 256, bytes((0, 0, 255, 255)), bytes((255, 0, 0, 255))))

    def test_with_no_name_its_called_what_it_is(self):
        """(2304)"""
        self.assertEqual([studio._make_title({"kind": k, "name": n}, "tables") for k, n in (("doublebed", ""), ("sofa", None), ("endtable", "Oak"), ("x", ""), (3, ""))],
                         ["Double bed", measured.KINDS["sofa"]["label"], "Oak", "Table", "Table"])


@unittest.skipIf(madebeds is None, "Studio isn't part of this copy")
class PutTwice(helpers.TempCase):
    """(2294) Put in the game for a bed and a table, with Downloads read again each time as the tracker reads it."""

    def setUp(self):
        super().setUp()
        self.downloads = os.path.join(self.tmp, "The Sims 2", "Downloads")
        os.makedirs(self.downloads)
        self.made = w.MadeFolder(self.downloads, os.path.join(self.data, "made"), lambda: False)
        self.game_has = []   # (more of the game's own parts: (type, group, instance, second instance))

    def world(self, install, downloads):
        wld = tm.world(guids=(tm.GUID, *GUIDS))
        for t, g, i, i2 in self.game_has:
            wld._game.add(cc_check._k4(t, g, i, i2))
            wld._game_ti.add(cc_check._k2(t, i))
        self.assertTrue(wld.add_files([os.path.join(d, f) for d, _, names in os.walk(self.downloads) for f in names if f.endswith(".package")], self.downloads))
        return wld

    def asked(self, kind, do, **more):
        bed = kind in madebeds.KINDS

        class Src:
            def objects(self):
                return objects(madebeds.KINDS[kind]["objds"]) if bed else tm.objects()
            scene = staticmethod(tm.scene_of(files() if bed else tm.scene_files()))
        body = dict(ask() if bed else tm.BODY, kind=kind, hood="x", name="Oak thing", description="", top_finish="floor_a", frame_finish="floor_b")
        body.update(more)
        with mock.patch.dict(measured.KINDS, {**kinds(), "endtable": tm.KIND}, clear=True), \
                mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: (object(), "install", self.made)), \
                mock.patch.object(studio, "_table_source", lambda planner, install: Src()), \
                mock.patch.object(studio, "room_materials", lambda planner: {"floors": [["floor_a", "A"], ["floor_b", "B"]], "walls": []}), \
                mock.patch.object(studio, "_cover_texture", lambda planner, name: {"floor_a": tm.FINISH, "floor_b": tm.FRAME_FINISH}[name]), \
                mock.patch.object(studio, "_saved_sim_world", self.world), mock.patch.object(studio, "_game_running", lambda: False):
            return do(None, None, body)

    def parts(self, kind):
        return self.asked(kind, lambda h, sc, body: studio._table_made(h, sc, body, "check it"))[-1]["resources"]

    def saved(self):
        return sorted(f for f in os.listdir(self.made.folder) if f.endswith(".package"))

    def test_the_same_thing_twice_is_refused(self):
        for n, kind in enumerate(("singlebed", "endtable"), 1):
            with self.subTest(kind):
                self.assertNotIn("error", self.asked(kind, studio.tables_put))
                self.assertEqual(self.asked(kind, studio.tables_put), {"error": studio.SAME_THERE})
                self.assertEqual([self.asked(kind, studio.tables_put, **x) for x in ({"price": 77}, {"description": "Another"})], [{"error": studio.SAME_BUT_WORDS}] * 2, "(2296)")
                self.assertEqual(len(self.saved()), n)

    def test_a_name_of_the_games_takes_the_next_once(self):
        for n, kind in enumerate(("singlebed", "endtable"), 1):
            with self.subTest(kind):
                first = next(tuple(r[:4]) for r in self.parts(kind) if r[0] == T["TXMT"])
                self.game_has.append((first[0], 0x1C0532FA, first[2], 0))
                self.assertNotIn(first, [tuple(r[:4]) for r in self.parts(kind)])
                self.assertNotIn("error", self.asked(kind, studio.tables_put))
                self.assertEqual(self.asked(kind, studio.tables_put), {"error": studio.SAME_THERE}, "the second name's own second try")
                self.assertEqual(len(self.saved()), n)

    def test_a_name_of_something_else_in_downloads_takes_the_next(self):
        first = next(tuple(r[:4]) for r in self.parts("singlebed") if r[0] == T["TXMT"])
        with mock.patch.object(cc_check.World, "add_files", lambda wld, paths, folder: wld.add_download((first[0], 0x1C0532FA, first[2], 5), "Other.package") or True):
            self.assertNotIn(first, [tuple(r[:4]) for r in self.parts("singlebed")])


if __name__ == "__main__":
    unittest.main()
