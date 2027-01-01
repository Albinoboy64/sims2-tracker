"""Studio 0.66: the safe package writer (studio/dbpf_write.py) and the checker for what it makes (studio/cc_check.py).
Everything here happens in memory or in a temporary folder: nothing touches the game, a real Downloads folder or the
network. Skipped where the studio folder isn't present (Sims 2 Tracker Classic)."""
import math
import os
import random
import shutil
import struct
import tempfile
import unittest

from helpers import objd, package as reference_package

import ccscan
import dbpf
import face3d

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
except ImportError:
    cc = w = None

GMND_KEY = (0x7BA3838C, 0x1C0532FA, 0xFF123456, 0)     # a mesh node "in the game" that a part list points at
BONES = {"root_trans", "root_rot", "spine0", "spine1", "neck", "head", "l_thigh", "r_thigh"}
INTERNAL = "couldn't be read ("                     # the checker's words for a reader fault: must never appear


def world(**over):
    args = {"game": {GMND_KEY, (cc.T["TXTR"], 0x1C0532FA, 0xFF000001, 0)}, "game_groups": {0x1C0532FA, 0xFFFFFFFF},
            "downloads": {}, "skeletons": {"auskel": BONES}, "object_guids": {0x12345678}}
    args.update(over)
    return cc.World(**args)


def dxt1_levels(side, seed=1):
    rnd = random.Random(seed)
    out, s = [], 1
    while s <= side:
        out.append(bytes(rnd.randrange(256) for _ in range(((s + 3) // 4) ** 2 * 8)))
        s *= 2
    return out


def recolour():
    """A Create-a-Sim recolour as Studio will make it: texture, material, part with its list, name text."""
    tex = w.texture("s2t_test_top_blue", 8, 8, 4, dxt1_levels(8))
    mat = w.material("s2t_test_top_blue", "SimStandardMaterial",
                     [("stdMatBaseTextureName", w.PREFIX + "s2t_test_top_blue"), ("stdMatAlphaBlendMode", "none")],
                     [w.PREFIX + "s2t_test_top_blue"])
    inst = 0x5172A001
    gz = (cc.T["GZPS"], w.GROUP, inst, 0, w.property_set({"age": 8, "gender": 2, "outfit": 4, "name": "s2t top blue",
                                                        "creator": "00000000-0000-0000-0000-000000000000", "flags": 0}))
    idr = (cc.T["3IDR"], w.GROUP, inst, 0, w.part_list([GMND_KEY, mat[:4], (cc.T["STR#"], w.GROUP, inst, 0)]))
    name = (cc.T["STR#"], w.GROUP, inst, 0, w.text_list([(1, "Blue top", "made by Studio")]))
    return [tex, mat, gz, idr, name]


def a_mesh():
    pos = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)]
    g = {"name": "body", "pos": pos, "norm": [(0, 0, 1)] * 4, "uv": [(0, 0), (1, 0), (0, 1), (1, 1)],
         "faces": [0, 1, 2, 1, 3, 2], "bones": [0, 1], "assign": [(0, 1, 0xFF, 0xFF)] * 4,
         "weights": [(0.75, 0.25, 0.0)] * 4}
    joints = [((0, 0, 0, 1), (0, 0, 0)), ((0, 0, 0.6, 0.8), (0, 1, 0))]
    return w.mesh("s2t_test_mesh", [g], joints)


def an_anim(**over):
    args = dict(name="s2t_test_dance", skeleton="auskel", ticks=1000,
                channels=[("spine0", 3, [[(0, 0.0), (500, 0.3), (1000, 0.0)]] * 3),
                          ("root_trans", 4, [[(0, 0.0), (1000, 0.5)], [(0, 1.0), (1000, 1.0)], [(0, 0.0)]])])
    args.update(over)
    return w.animation(**args)


@unittest.skipIf(cc is None, "Studio isn't part of this copy")
class WriterTests(unittest.TestCase):
    def test_layout_header_and_index(self):
        raw = w.package_bytes(recolour())
        self.assertEqual(raw[:4], b"DBPF")
        self.assertEqual(struct.unpack_from("<2I", raw, 4), (1, 1))
        self.assertEqual(struct.unpack_from("<I", raw, 0x20)[0], 7)
        count, off, size = struct.unpack_from("<3I", raw, 0x24)
        self.assertEqual((count, size, off + size), (5, 120, len(raw)))
        self.assertEqual(struct.unpack_from("<I", raw, 0x3C)[0], 2)
        self.assertEqual(raw[0x40:96], bytes(32))
        entries, comp, has2 = dbpf.read_index(lambda o, n: raw[o:o + n], len(raw))
        self.assertTrue(has2)
        self.assertEqual(comp, {})
        self.assertEqual([e[:4] for e in entries], sorted(e[:4] for e in entries))

    def test_same_resources_same_bytes_whatever_the_order(self):
        res = recolour()
        a = w.package_bytes(res)
        for seed in range(5):
            random.Random(seed).shuffle(res)
            self.assertEqual(w.package_bytes(res), a)

    def test_tracker_reader_reads_every_resource_back(self):
        res = recolour()
        raw = w.package_bytes(res)
        pkg = dbpf.Package("made", raw=raw)
        got = {e[:4]: pkg.data(e) for e in pkg.entries}
        self.assertEqual(got, {r[:4]: r[4] for r in res})

    def test_matches_the_reference_writer(self):
        """tests/helpers.package writes the same resources the same way apart from the index type (it writes
        20-byte entries): the tracker's reader gives the same contents from both."""
        res = [(t, g, i, d) for t, g, i, i2, d in recolour() if i2 == 0]
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        try:
            ref = dbpf.Package(reference_package(os.path.join(tmp, "ref.package"), [r + (False,) for r in res]))
            ours = dbpf.Package("ours", raw=w.package_bytes([(t, g, i, 0, d) for t, g, i, d in res]))
            self.assertEqual({e[:3]: ref.data(e) for e in ref.entries}, {e[:3]: ours.data(e) for e in ours.entries})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_writer_refuses_what_it_cant_lay_out(self):
        good = recolour()
        for bad in ([], good + [good[0]], [(1, 2, 3, 4, b"")], [(1, 2, 3, 2 ** 32, b"x")], [(1, 2, 3, b"x")]):
            with self.assertRaises(ValueError):
                w.package_bytes(bad)
        with self.assertRaises(ValueError):
            w.texture("Capitals Not Allowed", 1, 1, 4, [bytes(8)])

    def test_names_give_the_ids_the_tracker_reads(self):
        tex = recolour()[0]
        self.assertEqual(tex[:4], (cc.T["TXTR"],) + ccscan.name_key(w.PREFIX + "s2t_test_top_blue", cc.T["TXTR"]))
        self.assertEqual(face3d._sgname(tex[4]), "s2t_test_top_blue_txtr")

    def test_texture_round_trip(self):
        tex = recolour()[0][4]
        self.assertEqual(ccscan.texture_size(tex), (8, 8))
        png = ccscan.texture_picture(tex)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")

    def test_material_and_parts_round_trip(self):
        res = recolour()
        self.assertEqual(ccscan.material_textures(res[1][4]), [w.PREFIX + "s2t_test_top_blue"])
        props = ccscan.property_set(res[2][4])
        self.assertEqual((props["age"], props["gender"], props["name"]), (8, 2, "s2t top blue"))
        self.assertEqual(ccscan.idr_refs(res[3][4])[0], GMND_KEY)

    def test_mesh_round_trip(self):
        m = face3d.Mesh(a_mesh()[4])
        self.assertEqual(m.v, [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)])
        self.assertEqual(m.t, [(0, 1, 2), (1, 3, 2)])
        self.assertEqual(m.groups, ["body"])
        self.assertEqual(len(m._g["joints"]), 2)

    def test_animation_round_trip(self):
        a = face3d.read_anim(an_anim()[4])
        self.assertEqual(a["skeleton"], "auskel")
        self.assertEqual(a["ticks"], 1000)
        self.assertEqual([round(v, 4) for _, v in a["bones"]["spine0"]["rot"][0]], [0.0, 0.3, 0.0])
        self.assertEqual(a["bones"]["root_trans"]["pos"][1], [(0, 1.0), (1000, 1.0)])

    def test_animation_curves_and_size_round_trip(self):
        """(1.04, plan 1g) Keys go out with real curve slopes and come back as face3d draws them; the made-at size is
        1.0; a part with its own in and out slopes is written with both (0x12)."""
        raw = an_anim()[4]
        a = face3d.read_anim(raw)
        self.assertEqual(a["ref"], 1.0)
        rot = a["bones"]["spine0"]["rot"][0]
        want = w.curve_slopes([(0, 0.0), (500, 0.3), (1000, 0.0)])
        for (gi, go), (wi, wo) in zip(rot.slopes, want):
            self.assertAlmostEqual(gi, wi, delta=abs(wi) / 500 + 1e-12)
            self.assertAlmostEqual(go, wo, delta=abs(wo) / 500 + 1e-12)
        self.assertAlmostEqual(face3d._key_at(rot, 250), 0.3 * 0.5 + 0.125 * (0.0006 * 500), places=3)   # Hermite midpoint
        for v in (0.0, 1e-7, -0.00123, 0.5, -3.75, 900.0):
            self.assertAlmostEqual(face3d._slope(w.slope_u16(v)), v, delta=abs(v) / 1000 + 5e-10)   # (its smallest step)
        keys = face3d.Keys([(0, 0.0), (1000, 1.0)])
        keys.slopes = [(0.0, 0.0005), (0.002, 0.0)]
        b = face3d.read_anim(an_anim(channels=[("spine0", 3, [keys] * 3)])[4])
        got = b["bones"]["spine0"]["rot"][0].slopes
        self.assertAlmostEqual(got[0][1], 0.0005, delta=1e-6)
        self.assertAlmostEqual(got[1][0], 0.002, delta=1e-5)

    def test_scan_sees_a_healthy_package(self):
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        try:
            path = os.path.join(tmp, "made.package")
            with open(path, "wb") as f:
                f.write(w.package_bytes(recolour() + [a_mesh(), an_anim()]))
            rec = ccscan.read_package(path)
            self.assertEqual((rec["state"], rec["bad"]), ("ok", 0))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipIf(cc is None, "Studio isn't part of this copy")
class CheckerTests(unittest.TestCase):
    def assertRefused(self, res_or_raw, words, wld=None):
        raw = res_or_raw if isinstance(res_or_raw, bytes) else w.package_bytes(res_or_raw)
        rep = cc.check(raw, wld or world())
        self.assertFalse(rep.ok, "should have been refused")
        self.assertTrue(any(words in p for p in rep.problems), rep.problems)
        self.assertFalse(any(INTERNAL in p for p in rep.problems), rep.problems)

    def test_good_packages_pass(self):
        for res in (recolour(), [a_mesh()], [an_anim()], recolour() + [a_mesh(), an_anim()]):
            rep = cc.check(w.package_bytes(res), world())
            self.assertTrue(rep.ok, rep.problems)
            self.assertEqual(len(rep.resources), len(res))

    def test_never_a_default_replacement(self):
        tex = recolour()[0]
        wld = world(game={tex[:3], GMND_KEY[:3]})
        self.assertRefused(recolour(), "uses the tracker's group", wld)   # (the game having anything in the group comes first)
        wld.game_groups = {0x1C0532FA}
        self.assertRefused(recolour(), "would replace it", wld)

    def test_never_a_clash_with_downloads(self):
        tex = recolour()[0]
        self.assertRefused(recolour(), "Their Stuff.package", world(downloads={tex[:3]: "Their Stuff.package"}))

    def test_refused_if_the_game_ever_uses_the_group(self):
        self.assertRefused(recolour(), "uses the tracker's group", world(game_groups={w.GROUP}))

    def test_every_link_must_resolve(self):
        self.assertRefused(recolour(), "isn't in the package, the game or Downloads", world(game=set()))
        res = recolour()
        res[1] = w.material("s2t_test_top_blue", "SimStandardMaterial", [("stdMatBaseTextureName", w.PREFIX + "s2t_missing")])
        self.assertRefused(res, "needs a texture")

    def test_a_link_to_downloads_is_noted(self):
        rep = cc.check(w.package_bytes(recolour()), world(game=set(), downloads={GMND_KEY[:3]: "mesh.package"}))
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(rep.needs_downloads[0][3], "mesh.package")

    def test_part_needs_its_list(self):
        res = [r for r in recolour() if r[0] != cc.T["3IDR"]]
        self.assertRefused(res, "no list of parts")

    def test_behaviour_and_unknown_kinds_refused(self):
        bhav = (ccscan.T["BHAV"], w.GROUP, 0x1001, 0, b"x" * 70)
        self.assertRefused(recolour() + [bhav], "game behaviour")
        self.assertRefused(recolour() + [(0x12345678, w.GROUP, 1, 0, b"x")], "doesn't make")
        self.assertRefused(recolour() + [(cc.T["LIFO"], w.GROUP, 1, 0, b"x")], "can't check yet")
        self.assertRefused(recolour() + [(cc.T["CRES"], w.GROUP, 1, 0, b"x")], "model is cut short")
        self.assertRefused(recolour() + [(cc.T["DIR"], w.GROUP, 1, 0, b"x" * 20)], "uncompressed")

    def test_own_group_only(self):
        res = recolour()
        t, g, i, i2, d = res[4]
        res[4] = (t, 0x1C0532FA, i, i2, d)
        self.assertRefused(res, "own group")

    def test_id_must_match_name(self):
        res = recolour()
        t, g, i, i2, d = res[0]
        res[0] = (t, g, i ^ 1, i2, d)
        self.assertRefused(res, "doesn't match its name")

    def test_texture_rules(self):
        self.assertRefused([w.texture("s2t_odd", 6, 8, 4, [bytes(16)])], "power of two")
        big = w.texture("s2t_big", 2048, 2048, 4, [bytes(8)])
        self.assertRefused([big], "power of two from 1 to 1024")
        self.assertRefused([w.texture("s2t_short", 8, 8, 4, [bytes(8), bytes(8), bytes(8), bytes(8)])], "not 32")
        self.assertRefused([w.texture("s2t_fmt", 4, 4, 6, [bytes(16)])], "picture format 6")
        self.assertRefused([w.texture("s2t_many", 4, 4, 4, [bytes(8)] * 4)], "at most 3")

    def test_mesh_rules(self):
        def broken(**g_over):
            pos = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
            g = {"name": "body", "pos": pos, "norm": [(0, 0, 1)] * 3, "uv": [(0, 0)] * 3, "faces": [0, 1, 2],
                 "bones": [0], "assign": [(0, 0xFF, 0xFF, 0xFF)] * 3, "weights": [(1.0, 0, 0)] * 3}
            g.update(g_over)
            return [w.mesh("s2t_bad_mesh", [g], [((0, 0, 0, 1), (0, 0, 0))])]
        self.assertTrue(cc.check(w.package_bytes(broken()), world()).ok)
        self.assertRefused(broken(faces=[0, 1, 3]), "uses a vertex the group hasn't got")
        self.assertRefused(broken(faces=[0, 1]), "corner missing")
        self.assertRefused(broken(bones=[4]), "uses a bone the mesh hasn't got")
        self.assertRefused(broken(assign=[(2, 0xFF, 0xFF, 0xFF)] * 3), "moved by a bone the group hasn't got")
        self.assertRefused(broken(weights=[(0.8, 0.5, 0)] * 3), "adding up to more than 1")
        self.assertRefused(broken(weights=[(1.5, 0, 0)] * 3), "outside 0 to 1")
        self.assertRefused(broken(faces=[0, 1, 2] * 20001), "corners")
        g = {"name": "a", "pos": [(0, 0, 0)] * 3, "norm": [(0, 0, 1)] * 3, "uv": [(0, 0)] * 3, "faces": [0, 1, 2] * 10001}
        self.assertRefused([w.mesh("s2t_heavy", [g, dict(g, name="b")])], "20,002 triangles")

    def test_animation_rules(self):
        self.assertRefused([an_anim(skeleton="zzskel")], "which the game hasn't got")
        self.assertRefused([an_anim(channels=[("tail_wag", 0, [[(0, 1.0)]])])], "a bone the skeleton hasn't got")
        self.assertRefused([an_anim(channels=[("spine0", 0, [[(0, 1e9)]])])], "far outside")
        self.assertRefused([an_anim(channels=[("spine0", 0, [[(500, 1.0), (100, 1.0)]])])], "out of order")
        self.assertRefused([an_anim(channels=[("spine0", 0, [[(0, 1.0), (2000, 1.0)]])])], "after its end")
        self.assertRefused([an_anim(data_version=5)], "version 5")
        self.assertRefused([an_anim(channels=[("spine0", 3, [[(0, 1.0)]] * 2)])], "kind of channel")
        # (1.06) the checker, per segment: ten times the slope between the keys, and a quick move's slope carried
        # into a long hold (the curve would bulge to 1.59 over a hold at 0.3), are refused...
        for keys in ([(0, 0.0, (0.0, 0.01)), (1000, 1.0, (0.01, 0.0))],
                     [(0, 0.0, (0.0, 0.009)), (33, 0.3, (0.009, 0.009)), (1000, 0.3, (0.0, 0.0))]):
            with self.assertRaisesRegex(cc.Bad, "steeper than its keys"):
                cc.curve_ok(keys, "spine0")
        # ...and the writer holds slopes it's given to that rule, so what it writes always passes
        steep = face3d.Keys([(0, 0.0), (33, 0.3), (1000, 0.3)])
        steep.slopes = [(0.0, 0.009), (0.009, 0.009), (0.0, 0.0)]
        rep = cc.check(w.package_bytes([an_anim(channels=[("spine0", 3, [steep] * 3)])]), world())
        self.assertTrue(rep.ok, rep.problems)
        b = w.bounded_slopes(steep, steep.slopes)
        self.assertEqual(b[1][1], 0.0)                     # nothing carried into the hold
        # values a few float32 steps apart (a near-still idle) pass: slopes come from the values as stored
        still = [(t, 1.5 + 3e-5 * math.sin(t / 97.0)) for t in range(0, 1000, 33)]
        rep = cc.check(w.package_bytes([an_anim(channels=[("spine0", 3, [still] * 3)])]), world())
        self.assertTrue(rep.ok, rep.problems)
        k, d = an_anim()[:4], bytearray(an_anim()[4])
        at = d.index(struct.pack("<9f", *([0.0] * 7 + [1.0, 0.0])))
        struct.pack_into("<f", d, at + 28, 0.0)            # the made-at size the writer used to leave at 0
        self.assertRefused([k + (bytes(d),)], "size it was made at")

    def test_object_recolour_needs_an_installed_object(self):
        mm = (cc.T["MMAT"], w.GROUP, 0x5172A002, 0, w.property_set({"modelName": "chairdining_cres", "name": "##0x1c050000!s2t_test_top_blue",
                                                                     "objectGUID": 0x99999999, "family": "x"}))
        self.assertRefused(recolour() + [mm], "isn't installed")

    def test_layout_rules(self):
        raw = bytearray(w.package_bytes(recolour()))
        for off, val, words in ((4, 2, "version 2.1"), (0x3C, 1, "index"), (0x18, 5, "never writes"), (0x30, 1, "holes"),
                                (0x2C, 1, "index isn't where"), (0x24, 0, "no resources")):
            bad = bytearray(raw)
            struct.pack_into("<I", bad, off, val)
            self.assertRefused(bytes(bad), words)
        self.assertRefused(bytes(raw) + b"\0", "index isn't where")
        self.assertRefused(b"DBPF" + bytes(200), "version 0.0")
        self.assertRefused(b"", "too short")

    def test_check_file_reads_the_disk(self):
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        try:
            path = os.path.join(tmp, "x.package")
            with open(path, "wb") as f:
                f.write(w.package_bytes(recolour()))
            self.assertTrue(cc.check_file(path, world()).ok)
            self.assertFalse(cc.check_file(os.path.join(tmp, "missing.package"), world()).ok)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_no_downloads_folder_is_an_empty_one_only_when_said(self):
        """(0.73b) "" stands for a game with no Downloads folder (read, empty); None or a missing folder stays unread."""
        self.assertTrue(cc.World.from_install([], "").downloads_read)
        self.assertFalse(cc.World.from_install([], None).downloads_read)
        self.assertFalse(cc.World.from_install([], os.path.join(tempfile.gettempdir(), "s2t-no-such-folder")).downloads_read)

    def test_world_from_install(self):
        """The world is built from package indexes alone (here made-up "game" and "Downloads" folders)."""
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        try:
            game = os.path.join(tmp, "game.package")
            reference_package(game, [(GMND_KEY[0], GMND_KEY[1], GMND_KEY[2], b"node", False)])
            dl = os.path.join(tmp, "Downloads")
            reference_package(os.path.join(dl, "sub", "other.package"), [(cc.T["TXTR"], w.GROUP, 0xFF000002, b"t", False)])
            wld = cc.World.from_install([game], dl)
            self.assertEqual(wld.has(*GMND_KEY[:3]), "game")
            self.assertEqual(wld.has(cc.T["TXTR"], w.GROUP, 0xFF000002), os.path.join("sub", "other.package"))
            self.assertIn(0x1C0532FA, wld.game_groups)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipIf(cc is None, "Studio isn't part of this copy")
class MadeFolderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.downloads = os.path.join(self.tmp, "Downloads")
        os.makedirs(self.downloads)
        self.open = False
        self.made = w.MadeFolder(self.downloads, os.path.join(self.tmp, "data"), lambda: self.open)
        self.raw = w.package_bytes(recolour())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.downloads) for d, _, fs in os.walk(self.downloads) for f in fs)

    def test_save_writes_checks_and_records(self):
        wld = world()
        rec = self.made.save("Blue top", self.raw, wld)
        path = os.path.join(self.made.folder, rec["file"])
        self.assertEqual(wld.wrote, [(os.path.normcase(path), len(self.raw), os.stat(path).st_mtime_ns)], "noted, so the kept world needn't be built again (34)")
        self.assertEqual(self.files(), [os.path.join(w.FOLDER, "Blue top.package")])
        with open(os.path.join(self.made.folder, "Blue top.package"), "rb") as f:
            self.assertEqual(f.read(), self.raw)
        self.assertEqual(rec["size"], len(self.raw))
        self.assertEqual(self.made.manifest()["made"][0]["file"], "Blue top.package")

    def test_face_templates_not_saved_before_their_in_game_test(self):
        raw = w.package_bytes(a_template())
        self.assertTrue(cc.check(raw, world()).ok)
        with self.assertRaisesRegex(w.Refused, "tested in it"):
            self.made.save("Face", raw, world())
        self.assertEqual(self.files(), [])

    def test_nothing_written_while_the_game_is_open(self):
        self.open = True
        with self.assertRaisesRegex(w.Refused, "The Sims 2 is open"):
            self.made.save("Blue top", self.raw, world())
        self.assertEqual(self.files(), [])

    def test_game_opened_during_the_save_leaves_nothing(self):
        calls = []

        def opens_second_time():
            calls.append(1)
            return len(calls) > 1
        self.made.game_open = opens_second_time
        with self.assertRaisesRegex(w.Refused, "open"):
            self.made.save("Blue top", self.raw, world())
        self.assertEqual(self.files(), [])

    def test_never_overwrites(self):
        os.makedirs(self.made.folder)
        with open(os.path.join(self.made.folder, "Blue top.package"), "wb") as f:
            f.write(b"theirs")
        with self.assertRaisesRegex(w.Refused, "never replaces"):
            self.made.save("Blue top", self.raw, world())
        with open(os.path.join(self.made.folder, "Blue top.package"), "rb") as f:
            self.assertEqual(f.read(), b"theirs")

    def test_a_package_that_fails_the_check_is_never_written(self):
        with self.assertRaisesRegex(w.Refused, "isn't in the package, the game or Downloads"):
            self.made.save("Blue top", self.raw, world(game=set()))
        self.assertEqual(self.files(), [])

    def test_bad_file_names_refused(self):
        for name in ("", "..\\up", "a/b", "con:", "CON", "lpt1", "trailing ", "x" * 90, "dots.package"):
            with self.assertRaisesRegex(w.Refused, "file name"):
                self.made.save(name, self.raw, world())
        self.assertEqual(self.files(), [])

    def test_undo_moves_it_out_of_downloads(self):
        self.made.save("Blue top", self.raw, world())
        rec = self.made.undo("Blue top.package")
        self.assertEqual(self.files(), [])
        kept = os.path.join(self.made.home, rec["undone"]["kept"])
        with open(kept, "rb") as f:
            self.assertEqual(f.read(), self.raw)
        with self.assertRaisesRegex(w.Refused, "no record"):
            self.made.undo("Blue top.package")

    def test_undo_leaves_a_changed_file_alone(self):
        self.made.save("Blue top", self.raw, world())
        path = os.path.join(self.made.folder, "Blue top.package")
        with open(path, "ab") as f:
            f.write(b"x")
        with self.assertRaisesRegex(w.Refused, "has changed"):
            self.made.undo("Blue top.package")
        self.assertTrue(os.path.exists(path))

    def test_undo_waits_for_the_game_to_close(self):
        self.made.save("Blue top", self.raw, world())
        self.open = True
        with self.assertRaisesRegex(w.Refused, "open"):
            self.made.undo("Blue top.package")
        self.assertEqual(len(self.files()), 1)


@unittest.skipIf(cc is None, "Studio isn't part of this copy")
class FuzzTests(unittest.TestCase):
    """Thousands of broken packages: each must be refused with a plain reason, and the checker must never raise."""

    @classmethod
    def setUpClass(cls):
        # (stage 1 of Make for the game: a furniture colour too, its object recolours checked against the stand-in
        # game's own, test_furniture's)
        # (stage 2: a lipstick colour with its catalogue entry, which names the stand-in game's text, collection and picture,
        # and an eye colour, with the alien eyes' entry without a picture)
        import test_furniture as tf
        import test_makeup as tm
        fw = tf.world()
        sofa = (cc.T["CRES"], 0x1C0532FA) + cc.ccscan.name_key("sofatest_cres", cc.T["CRES"])[1:]
        cls.world = world(game={GMND_KEY, (cc.T["TXTR"], 0x1C0532FA, 0xFF000001, 0), sofa} | tm.GAME_KEYS,
                          object_guids={0x12345678, tf.SOFA, tf.ARMCHAIR}, object_materials=fw.object_materials,
                          material_families=fw.material_families)
        cls.furniture = tf.make(small=True)["resources"]
        cls.makeup = tm.make(small=True)["resources"]
        cls.eyes = tm.make(tm.EYE_G, small=True)["resources"]
        cls.goods = [w.package_bytes(r) for r in (recolour(), [a_mesh()], [an_anim()], recolour() + [a_mesh(), an_anim()],
                                                  a_template(), cls.furniture, cls.makeup, cls.eyes)]
        assert all(cc.check(g, cls.world).ok for g in cls.goods), "a good package doesn't pass"

    def refused(self, raw, case):
        rep = cc.check(raw, self.world)        # (must not raise)
        self.assertFalse(rep.ok, case)
        self.assertTrue(rep.problems[0].endswith("."), (case, rep.problems))
        self.assertFalse(any(INTERNAL in p for p in rep.problems), (case, rep.problems))

    def test_every_cut_and_every_addition(self):
        n = 0
        for raw in self.goods:
            for cut in range(0, len(raw), max(1, len(raw) // 400)):
                self.refused(raw[:cut], "cut at %d" % cut)
                n += 1
            for extra in (b"\0", b"\0" * 24, b"DBPF", os.urandom(7)):
                self.refused(raw + extra, "added")
                n += 1
        self.assertGreater(n, 1500)

    def test_header_fields(self):
        rnd = random.Random(7)
        for raw in self.goods:
            for off in range(4, 96, 4):
                cur = struct.unpack_from("<I", raw, off)[0]
                for val in {0, 1, 2, 3, 0xFFFFFFFF, cur + 1, cur - 1 & 0xFFFFFFFF, rnd.getrandbits(32)} - {cur}:
                    bad = bytearray(raw)
                    struct.pack_into("<I", bad, off, val)
                    self.refused(bytes(bad), "header %#x = %#x" % (off, val))

    def test_index_entries(self):
        rnd = random.Random(8)
        for raw in self.goods:
            count, off = struct.unpack_from("<2I", raw, 0x24)
            for k in range(count):
                for field in range(6):
                    at = off + 24 * k + 4 * field
                    cur = struct.unpack_from("<I", raw, at)[0]
                    for val in {cur ^ 1, cur + 4 & 0xFFFFFFFF, cur - 1 & 0xFFFFFFFF, 0, 0xFFFFFFFF, rnd.getrandbits(32)} - {cur}:
                        bad = bytearray(raw)
                        struct.pack_into("<I", bad, at, val)
                        self.refused(bytes(bad), "entry %d field %d = %#x" % (k, field, val))
            if count > 1:   # two entries swapped, one entry twice
                e = [raw[off + 24 * k:off + 24 * k + 24] for k in range(count)]
                self.refused(raw[:off] + e[1] + e[0] + b"".join(e[2:]), "swapped")
                self.refused(raw[:off] + e[0] + e[0] + b"".join(e[2:]), "twice")

    def test_resources_cut_or_padded_inside(self):
        """Each resource one byte shorter or longer (the package re-laid out round it, so only the resource is wrong)."""
        for res in (recolour(), [a_mesh()], [an_anim()], a_template(), self.furniture, self.makeup, self.eyes):
            for k, r in enumerate(res):
                for d in (r[4][:-1], r[4] + b"\0", r[4][:len(r[4]) // 2], r[4][:12]):
                    bad = list(res)
                    bad[k] = r[:4] + (d,)
                    self.refused(w.package_bytes(bad), "resource %d changed size" % k)

    def test_random_damage(self):
        """Random bytes changed anywhere. A changed value inside a resource can still be a good package (a pixel, a
        vertex, a key): those must still read with every one of the tracker's own readers, and the header and
        index can never be changed without a refusal."""
        rnd = random.Random(2026)
        passed = refused = 0
        for n in range(3000):
            raw = self.goods[n % len(self.goods)]
            bad = bytearray(raw)
            spots = sorted({rnd.randrange(len(raw)) for _ in range(rnd.choice((1, 1, 2, 4, 8)))})
            for s in spots:
                bad[s] ^= rnd.randrange(1, 256)
            rep = cc.check(bytes(bad), self.world)
            self.assertFalse(any(INTERNAL in p for p in rep.problems), rep.problems)
            if not rep.ok:
                refused += 1
                continue
            passed += 1
            off = struct.unpack_from("<I", raw, 0x28)[0]
            self.assertTrue(all(96 <= s < off for s in spots), "a changed header or index passed")
            pkg = dbpf.Package("fuzz", raw=bytes(bad))
            for e in pkg.entries:
                d = pkg.data(e)
                if e[0] == cc.T["ANIM"]:
                    face3d.read_anim(d)
                elif e[0] == cc.T["GMDC"]:
                    face3d.parse_gmdc(d)
                elif e[0] == cc.T["TXTR"]:
                    self.assertIsNotNone(ccscan.texture_size(d))
                elif e[0] == cc.T["TXMT"]:
                    ccscan.material_textures(d)
                elif e[0] in (cc.T["GZPS"], cc.T["MMAT"], cc.T["FACE"], cc.T["XTOL"]):
                    ccscan.property_set(d)
                elif e[0] == cc.T["3IDR"]:
                    ccscan.idr_refs(d)
                elif e[0] in (cc.T["GMND"], cc.T["CRES"]):
                    cc.read_rcol(d, e[0])
        self.assertGreater(refused, 1500)

    def test_junk(self):
        rnd = random.Random(9)
        for n in range(500):
            size = rnd.choice((0, 1, 95, 96, 97, 120, 200, 1000))
            raw = (b"DBPF" + bytes(rnd.getrandbits(8) for _ in range(size)))[:size] if n % 2 else bytes(rnd.getrandbits(8) for _ in range(size))
            self.refused(raw, "junk %d" % n)
        self.refused(None, "not bytes")
        self.refused("DBPF", "text")


def gmdc(links, groups, els, joints=(), shapes=None):
    """A GMDC put together by hand, to build broken ones: els [(ident, fmt, count, data)], links [(element numbers,
    vertex count)], groups [(link, faces, bones)]."""
    body = struct.pack("<I", len(els))
    for ident, fmt, n, data in els:
        body += struct.pack("<6I", n, ident, 0, fmt, 0, len(data)) + data + struct.pack("<I", 0)
    body += struct.pack("<I", len(links))
    for idx, verts in links:
        body += struct.pack("<I", len(idx)) + b"".join(struct.pack("<H", k) for k in idx) + struct.pack("<2I", verts, len(idx)) + bytes(12)
    body += struct.pack("<I", len(groups))
    for li, faces, bones in groups:
        body += struct.pack("<2I", 2, li) + w.s7("body") + struct.pack("<I", len(faces)) + struct.pack("<%dH" % len(faces), *faces)
        body += struct.pack("<II", 0xFFFFFFFF, len(bones)) + struct.pack("<%dH" % len(bones), *bones)
    body += struct.pack("<I", len(joints)) + b"".join(struct.pack("<7f", 0, 0, 0, 1, 0, 0, 0) for _ in joints)
    body += struct.pack("<2I", 0, 0)
    n = len(joints) if shapes is None else shapes
    body += struct.pack("<I", n) + bytes(4 * n)
    k, data = w.rcol(cc.T["GMDC"], "s2t_hand_mesh", 4, body)
    return [k + (data,)]


def full_els(verts):
    return [(0x5B830781, 2, verts, bytes(12 * verts)), (0x3B83078B, 2, verts, bytes(12 * verts)), (0xBB8307AB, 1, verts, bytes(8 * verts))]


@unittest.skipIf(cc is None, "Studio isn't part of this copy")
class ReviewFixTests(unittest.TestCase):
    """The gaps an independent review of b6194a1 found, each with the case that showed it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.downloads = os.path.join(self.tmp, "Downloads")
        os.makedirs(self.downloads)
        self.made = w.MadeFolder(self.downloads, os.path.join(self.tmp, "data"), lambda: False)
        self.raw = w.package_bytes(recolour())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def refused(self, res, words, wld=None):
        rep = cc.check(w.package_bytes(res), wld or world())
        self.assertFalse(rep.ok)
        self.assertTrue(any(words in p for p in rep.problems), rep.problems)

    # 1
    def test_a_mesh_needs_its_vertex_data(self):
        self.assertTrue(cc.check(w.package_bytes(gmdc([([0, 1, 2], 3)], [(0, [0, 1, 2], [])], full_els(3))), world()).ok)
        empty = [(i, f, 100, b"") for i, f, _, _ in full_els(100)]
        self.refused(gmdc([([0, 1, 2], 100)], [(0, [0, 50, 99], [])], empty), "no positions")
        self.refused(gmdc([([], 3)], [(0, [0, 1, 2], [])], full_els(3)), "no positions")
        no_uv = full_els(3)[:2]
        self.refused(gmdc([([0, 1], 3)], [(0, [0, 1, 2], [])], no_uv), "no texture places")
        nan = [(0x5B830781, 2, 3, struct.pack("<9f", *[float("nan")] * 9))] + full_els(3)[1:]
        self.refused(gmdc([([0, 1, 2], 3)], [(0, [0, 1, 2], [])], nan), "isn't a real number")

    # 2
    def test_world_has_the_games_object_guids(self):
        game = os.path.join(self.tmp, "Objects.package")
        reference_package(game, [(cc.T["OBJD"], 0x7FD46CD0, 0x41A7, objd("Maxis chair", 0x1234ABCD), False)])
        wld = cc.World.from_install([game], self.downloads)
        self.assertIn(0x1234ABCD, wld.object_guids)

    # 3
    def test_a_file_whose_hash_differs_still_has_a_record_for_undo(self):
        real = w.sha256
        w.sha256 = lambda path: "0" * 64
        try:
            with self.assertRaisesRegex(w.Refused, "Undo moves it out"):
                self.made.save("Blue top", self.raw, world())
        finally:
            w.sha256 = real
        rec = self.made.manifest()["made"][0]
        self.assertEqual(rec["state"], "damaged")
        self.made.undo("Blue top.package")
        self.assertFalse(os.path.exists(os.path.join(self.made.folder, "Blue top.package")))

    def test_record_written_before_the_file_gets_its_name(self):
        import safefile
        real, calls = safefile.write_json, []

        def fails_second(path, obj, **k):
            calls.append(1)
            if len(calls) == 2:
                raise OSError(28, "No space left")
            return real(path, obj, **k)
        safefile.write_json = fails_second
        try:
            with self.assertRaisesRegex(w.Refused, "record of made files couldn't be written"):
                self.made.save("Blue top", self.raw, world())
        finally:
            safefile.write_json = real
        rec = self.made.manifest()["made"][0]
        self.assertEqual(rec["state"], "pending")
        self.made.undo("Blue top.package")          # the pending record is enough to undo it

    def test_nothing_placed_if_the_record_cant_be_written(self):
        import safefile
        real = safefile.write_json
        safefile.write_json = lambda *a, **k: (_ for _ in ()).throw(OSError(13, "Access is denied"))
        try:
            with self.assertRaisesRegex(w.Refused, "couldn't be written"):
                self.made.save("Blue top", self.raw, world())
        finally:
            safefile.write_json = real
        self.assertEqual(os.listdir(self.made.folder), [])

    # 4
    def test_a_damaged_record_stops_saving_and_is_kept(self):
        os.makedirs(self.made.home)
        path = os.path.join(self.made.home, w.MANIFEST)
        for bad in (b"{not json", b'{"made": [1]}', b'{"made": [{"file": "..\\..", "state": "saved", "sha256": "' + b"0" * 64 + b'"}]}'):
            with open(path, "wb") as f:
                f.write(bad)
            with self.assertRaisesRegex(w.Refused, "damaged"):
                self.made.save("Blue top", self.raw, world())
            with self.assertRaisesRegex(w.Refused, "damaged"):
                self.made.undo("Blue top.package")
            with open(path, "rb") as f:
                self.assertEqual(f.read(), bad)
        self.assertFalse(os.path.exists(os.path.join(self.made.folder, "Blue top.package")))

    def test_the_record_keeps_a_backup_and_undo_stays_in_the_folder(self):
        self.made.save("Blue top", self.raw, world())
        self.made.save("Other", w.package_bytes([an_anim()]), world())
        with open(os.path.join(self.made.home, w.MANIFEST + ".bak"), encoding="utf-8") as f:
            self.assertIn("Blue top.package", f.read())
        for name in ("..\\..", "../x.package", "Blue top.package\\..", None, 7):
            with self.assertRaisesRegex(w.Refused, "no record"):
                self.made.undo(name)

    def test_the_repair_a_damaged_record_suggests_works(self):
        """(2416) Delete manifest.json, rename manifest.json.bak: everything made, the last one too, can still be undone."""
        self.made.save("Blue top", self.raw, world())
        self.made.save("Other", w.package_bytes([an_anim()]), world())
        path = os.path.join(self.made.home, w.MANIFEST)
        with open(path, "wb") as f:
            f.write(b"{not json")
        with self.assertRaisesRegex(w.Refused, "rename manifest.json.bak to manifest.json"):
            self.made.undo("Other.package")
        os.remove(path)
        os.rename(path + ".bak", path)
        for name in ("Other.package", "Blue top.package"):
            self.made.undo(name)
        self.assertEqual(os.listdir(self.made.folder), [])

    # 5
    def test_animations_with_ik_or_events_refused(self):
        k, d = an_anim()[:4], an_anim()[4]
        head = d.index(b"auskel\0") - 64                    # the 64-byte header comes just before the skeleton name
        ev = bytearray(d)
        struct.pack_into("<H", ev, head + 4, 1)
        self.refused([k + (bytes(ev),)], "events")
        ik = bytearray(d)
        tgt = d.index(b"auskel\0", head + 70) - 28          # the 28-byte target record comes just before its name
        ik[tgt + 12] = 1                                     # its IK chain count
        self.refused([k + (bytes(ik),)], "IK chains")

    def test_timed_fixed_point_keys_are_range_checked(self):
        top = struct.pack("<HH", 0x8000 | 10, 0x7FFF) + bytes(2)   # 3.13 value just under 8.0, past the 7.0 limit
        with self.assertRaisesRegex(cc.Bad, "past what the game's own writer allows"):
            cc.anim_keys(cc.R(top, "animation"), 1, 1, 3, 1000, "spine0")
        ok = struct.pack("<HH", 10, 0x1000) + bytes(2)            # 1.0
        cc.anim_keys(cc.R(ok, "animation"), 1, 1, 3, 1000, "spine0")

    # 6
    def test_clash_in_another_group_refused(self):
        tex = recolour()[0]
        self.refused(recolour(), "would replace it", world(game={GMND_KEY, (tex[0], 0x1C0532FA, tex[2], 0)}))
        self.refused(recolour(), "in Downloads", world(downloads={(tex[0], 0x7F000001, tex[2], 99): "theirs.package"}))

    def test_second_save_with_the_same_ids_refused(self):
        wld = world()
        self.made.save("Blue top", self.raw, wld)
        with self.assertRaisesRegex(w.Refused, "same ID as one in"):
            self.made.save("Blue top again", self.raw, wld)

    def test_unread_game_or_downloads_refused(self):
        rep = cc.check(self.raw, cc.World())
        self.assertIn("game's own files couldn't be read", rep.problems[0])
        rep = cc.check(self.raw, world(downloads=None))
        self.assertIn("Downloads folder couldn't be read", rep.problems[0])
        wld = cc.World.from_install([os.path.join(self.tmp, "missing.package")], self.downloads)
        self.assertFalse(cc.check(self.raw, wld).ok)

    def test_a_package_that_cant_be_opened_refuses(self):
        """(Part 9) a Downloads or game package that can't be opened (online-only in OneDrive, open in another
        program) means a clash with it can't be ruled out: nothing passes, and the file is named. One that opens but
        is damaged is left out, as the game leaves it out."""
        from unittest import mock
        game = os.path.join(self.tmp, "game.package")
        reference_package(game, [(GMND_KEY[0], GMND_KEY[1], GMND_KEY[2], b"node", False)])
        reference_package(os.path.join(self.downloads, "sub", "held.package"), [(cc.T["TXTR"], w.GROUP, 0xFF000009, b"t", False)])
        with open(os.path.join(self.downloads, "damaged.package"), "wb") as f:
            f.write(b"DBPF" + bytes(20))
        real = face3d._package_index

        def index(path, bad="held.package"):
            if os.path.basename(path) == bad:
                raise PermissionError(13, "Permission denied")
            return real(path)
        with mock.patch.object(face3d, "_package_index", index):
            wld = cc.World.from_install([game], self.downloads)
        self.assertTrue(wld.downloads_read and wld.game_read)
        self.assertEqual(wld.downloads_unreadable, [os.path.join("sub", "held.package")])
        rep = cc.check(self.raw, wld)
        self.assertIn("“held.package” in Downloads couldn't be read", rep.problems[0])
        with self.assertRaisesRegex(w.Refused, r"^Couldn't save the item: “held\.package” in Downloads couldn't be read .* Try again\.$"):
            self.made.save("Blue top", self.raw, wld)
        self.assertFalse(os.path.exists(self.made.folder), "nothing written")
        with mock.patch.object(face3d, "_package_index", lambda p: index(p, "pack.package")):
            wld = cc.World.from_install([game, os.path.join(self.tmp, "pack.package")], self.downloads)
        self.assertTrue(wld.game_read)
        self.assertIn("“pack.package” in the game's own files couldn't be read", cc.check(self.raw, wld).problems[0])
        # a folder of Downloads that can't be listed refuses too
        with mock.patch.object(os, "walk", lambda top, onerror=None, **k: (onerror(PermissionError(13, "denied", os.path.join(top, "locked"))), iter(()))[1]):
            wld = cc.World.from_install([game], self.downloads)
        self.assertIn("“locked” in Downloads", cc.check(self.raw, wld).problems[0])
        with mock.patch.object(face3d, "_package_index", index):
            self.assertIn("“held.package” in Downloads couldn't be read (it may be online-only in OneDrive, or open in another "
                          "program), so the tracker can't check what this Sim wears.",
                          cc.check_saved_sim(self.raw, cc.World.from_install([game], self.downloads)).problems)
        # and the damaged one alone is left out
        wld = cc.World.from_install([game], self.downloads)
        self.assertEqual((wld.downloads_unreadable, wld.game_unreadable), ([], []))

    def test_refusals_read_couldnt_reason(self):
        """(Part 9) a checker's refusal reads "Couldn't X: reason." with a small first letter, and "Try again." where
        that can help."""
        with self.assertRaisesRegex(w.Refused, r"^Couldn't save the item: the Downloads folder couldn't be read, .*\. Try again\.$"):
            self.made.save("Blue top", self.raw, world(downloads=None))
        self.made.save("Blue top", self.raw, world())
        with self.assertRaisesRegex(w.Refused, r"^Couldn't save the item: a texture has the same ID as one in .*\.$"):
            self.made.save("Blue top again", self.raw, self._world_with_mine())

    def _world_with_mine(self):
        wld = world()
        for k in self.made.manifest()["made"][0]["resources"]:
            wld.add_download(tuple(k), "Someone's top.package")
        return wld

    def test_undo_says_plainly_when_the_file_cant_be_read_or_moved(self):
        """(Part 9) an Undo that can't read the file, or can't move it (not enough free space for a copy to another
        drive), says so in the player's words and leaves no empty folder behind."""
        from unittest import mock
        import modchanges
        self.made.save("Blue top", self.raw, world())
        with mock.patch.object(w, "sha256", side_effect=PermissionError(13, "Permission denied")):
            with self.assertRaisesRegex(w.Refused, r"^Couldn't undo it: “Blue top\.package” couldn't be read \(Windows refused access to a file\)\. Try again\.$"):
                self.made.undo("Blue top.package")
        with mock.patch.object(modchanges, "_move_checked", side_effect=ValueError("There isn't enough free disk space for moving that file.")):
            with self.assertRaisesRegex(w.Refused, r"^Couldn't undo it: there isn't enough free disk space for moving that file\.$"):
                self.made.undo("Blue top.package")
        undone = os.path.join(self.tmp, "data", "made", "undone")
        self.assertEqual(os.listdir(undone) if os.path.isdir(undone) else [], [], "no empty folder left")
        self.made.undo("Blue top.package")
        self.assertFalse(os.path.exists(os.path.join(self.made.folder, "Blue top.package")))

    def test_a_name_taken_at_the_last_moment_leaves_no_record(self):
        """(Part 9) another file taking the name between the check and the rename: no pending record is kept for it,
        so the lists never show it as the tracker's."""
        from unittest import mock
        final = os.path.join(self.made.folder, "Blue top.package")

        def taken(tmp, dest):
            with open(dest, "wb") as f:
                f.write(b"someone else's")
            raise FileExistsError(17, "File exists")
        with mock.patch.object(w, "_place", taken):
            with self.assertRaisesRegex(w.Refused, "appeared meanwhile"):
                self.made.save("Blue top", self.raw, world())
        self.assertEqual(self.made.manifest()["made"], [])
        with open(final, "rb") as f:
            self.assertEqual(f.read(), b"someone else's")
        self.assertEqual(os.listdir(self.made.folder), ["Blue top.package"], "its own temporary file gone too")

    def test_a_temporary_file_a_crash_left_is_tidied(self):
        """(Part 9) a save's temporary file left by a copy that stopped mid-way goes at the next save there; one of a
        copy still running, and anything not named as the tracker names them, stays."""
        import subprocess
        import sys
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        os.makedirs(self.made.folder)
        names = {f"Old.package.{p.pid}.0123abcd.tracker-part": False, f"Mine.package.{os.getpid()}.89abcdef.tracker-part": False,
                 f"Busy.package.{os.getppid()}.00000000.tracker-part": True, "Notes.txt": True,
                 "Old.package.12.xyz.tracker-part": True, "Other.package": True}
        for n in names:
            open(os.path.join(self.made.folder, n), "wb").close()
        self.made.save("Blue top", self.raw, world())
        left = set(os.listdir(self.made.folder))
        for n, kept in names.items():
            self.assertEqual(n in left, kept, n)

    @unittest.skipUnless(os.name == "nt", "Windows' own lock")
    def test_copies_with_their_own_data_folders_still_take_turns(self):
        """(Part 9) two copies of the tracker with different data folders (so different lock files) working on the
        same game: the game folder's own lock keeps them apart."""
        import threading
        from unittest import mock
        other = w.MadeFolder(self.downloads, os.path.join(self.tmp, "data2"), lambda: False)
        inside, done = threading.Event(), threading.Event()

        def hold():
            with self.made._locked("save it"):
                inside.set()
                done.wait(10)
        t = threading.Thread(target=hold)
        t.start()
        try:
            self.assertTrue(inside.wait(10))
            with mock.patch.object(w, "LOCK_WAIT", 0.2):
                with self.assertRaisesRegex(w.Refused, "another copy of the tracker is busy with the same folder"):
                    other.save("Blue top", self.raw, world())
        finally:
            done.set()
            t.join(10)
        self.assertEqual(other.save("Blue top", self.raw, world())["state"], "saved")

    # 7
    def test_links_must_match_the_second_instance(self):
        t, g, i, _ = GMND_KEY
        self.refused(recolour(), "isn't in the package, the game or Downloads", world(game={(t, g, i, 5)}))

    # 8
    def test_xml_values_must_be_their_kind(self):
        xml = b'<?xml version="1.0"?><cGZPropertySetString><AnyUint32 key="age">%s</AnyUint32></cGZPropertySetString>'
        self.assertEqual(cc.read_cpf(xml % b"0x10", "part")["age"], 16)
        for bad in (b"abc", b"-1", b"4294967296", b""):
            with self.assertRaisesRegex(cc.Bad, "isn't the kind"):
                cc.read_cpf(xml % bad, "part")
        with self.assertRaisesRegex(cc.Bad, "isn't the kind"):
            cc.read_cpf(b'<?xml version="1.0"?><cGZPropertySetString><AnyBoolean key="x">maybe</AnyBoolean></cGZPropertySetString>', "part")

    def test_one_shape_for_each_bone(self):
        self.refused(gmdc([([0, 1, 2], 3)], [(0, [0, 1, 2], [])], full_els(3), joints=[0, 1], shapes=1), "one shape for each")

    def test_a_crashed_saves_part_file_is_left_alone(self):
        os.makedirs(self.made.folder)
        stale = os.path.join(self.made.folder, "Blue top.package" + w.safefile.TEMP)
        with open(stale, "wb") as f:
            f.write(b"left by a crash")
        self.made.save("Blue top", self.raw, world())
        with open(stale, "rb") as f:
            self.assertEqual(f.read(), b"left by a crash")

    def test_another_process_holding_the_lock_is_waited_for(self):
        os.makedirs(self.made.home)
        with open(os.path.join(self.made.home, "made.lock"), "a+b") as other:
            w._lock_file(other, True)
            real = w.LOCK_WAIT
            w.LOCK_WAIT = 0.2
            try:
                with self.assertRaisesRegex(w.Refused, "busy"):
                    self.made.save("Blue top", self.raw, world())
            finally:
                w.LOCK_WAIT = real
                w._lock_file(other, False)
        self.made.save("Blue top", self.raw, world())


# (0.73) Three of the game's own face template pieces (CASFace.package), byte for byte: the tracker's builders make
# exactly these layouts, so these must read back and rebuild unchanged.
GAME_NODE = bytes.fromhex(
    "0100ffff01000000fa32051c68354bff6d75388687864fac010000008c83a37b0d6347656f6d657472794e6f64658c83a37b0c000000"
    "10634f626a65637447726170684e6f646500000000040000000000000019616d4172636843706c615f74736c6f6361746f725f676d6e64"
    "0b6353475265736f75726365000000000200000019616d4172636843706c615f74736c6f6361746f725f676d6e6400010100000000")
GAME_MODEL = bytes.fromhex(
    "0100ffff01000000fa32051c046dd2ff330310daf7b16efc0300000033c919e5566d836a175524650d635265736f757263654e6f6465"
    "33c919e507000000010b6353475265736f7572636500000000020000000f656d41726368456166725f637265731463436f6d706f7369"
    "74696f6e547265654e6f6465000000000b00000010634f626a65637447726170684e6f6465000000000400000001000000010001000000"
    "0f656d41726368456166725f637265730100000001000200000000090000001263446174614c697374457874656e73696f6e566d836a01"
    "0000000a63457874656e73696f6e000000000300000007127468756d626e61696c457874656e73696f6e000000000d6353686170655265"
    "664e6f646517552465140000000f6352656e64657261626c654e6f646500000000050000000c63426f756e6465644e6f64650000000005"
    "0000000e635472616e73666f726d4e6f646562642465070000001463436f6d706f736974696f6e547265654e6f6465000000000b000000"
    "10634f626a65637447726170684e6f646500000000040000000000000004656166720000000000000000000000000000000000000000"
    "00000000000000000000803fffffff7f0100010000000950726163746963616c00000000010100000001010000000000000000000000"
    "0000000000ffffffff")
GAME_SHAPE = bytes.fromhex(
    "0100ffff0000000001000000f7b16efc06635368617065f7b16efc080000000b6353475265736f7572636500000000020000001461"
    "6d4172636843706c615f63706c615f736870650d635265666572656e744e6f6465000000000100000010634f626a656374477261706"
    "84e6f6465000000000400000000000000000000000001000000000000000119616d4172636843706c615f74736c6f6361746f725f676d"
    "6e6400000000")
FAMILY = "0b5c7f3e-1a2b-4c3d-8e9f-a0b1c2d3e4f5"


def a_template(**over):
    pos = [(0, 0, 1.6), (0.1, 0, 1.6), (0, 0.1, 1.7), (0.1, 0.1, 1.7)]
    g = {"name": "face", "pos": pos, "norm": [(0, -1, 0)] * 4, "uv": [(0, 0), (1, 0), (0, 1), (1, 1)],
         "faces": [0, 1, 2, 1, 3, 2]}
    args = dict(name="s2t_test_face", age=8, gender=1, family=FAMILY, mesh_groups=[g])
    args.update(over)
    return w.face_template(**args)


@unittest.skipIf(cc is None, "Studio isn't part of this copy")
class FaceTemplateTests(unittest.TestCase):
    def test_the_games_own_pieces_rebuild_exactly(self):
        node = cc.read_rcol(GAME_NODE, cc.T["GMND"])
        self.assertEqual(cc.node_bytes(node["name"], node["links"][0][1:]), GAME_NODE)
        model = cc.read_rcol(GAME_MODEL, cc.T["CRES"])
        self.assertEqual((model["name"], model["block"]["short"]), ("emArchEafr_cres", "eafr"))
        self.assertEqual(cc.model_bytes(model["name"], "eafr", model["links"][0][1:]), GAME_MODEL)
        shape = cc.read_rcol(GAME_SHAPE, cc.T["SHPE"])
        self.assertEqual((shape["block"]["items"], shape["block"]["parts"]), (["amArchCpla_tslocator_gmnd"], []))

    def test_any_other_layout_refused(self):
        for raw, t in ((GAME_NODE, cc.T["GMND"]), (GAME_MODEL, cc.T["CRES"])):
            for k in range(24, len(raw)):
                bad = bytearray(raw)
                bad[k] ^= 0x20
                try:
                    cc.read_rcol(bytes(bad), t)
                except cc.Bad:
                    continue
                # (only a changed letter in a name can still read: the names are what the reader takes out)
                self.assertNotEqual(bytes(bad), raw)
                self.assertTrue(chr(raw[k]).isalpha(), (t, k))
            with self.assertRaises(cc.Bad):
                cc.read_rcol(raw + b"\0", t)
            with self.assertRaises(cc.Bad):
                cc.read_rcol(raw[:-1], t)

    def test_a_template_passes(self):
        res = a_template()
        rep = cc.check(w.package_bytes(res), world())
        self.assertTrue(rep.ok, rep.problems)
        kinds = sorted(r["kind"] for r in rep.resources)
        self.assertEqual(kinds, ["3IDR", "CRES", "FACE", "GMDC", "GMND", "SHPE"])
        face = next(r for r in res if r[0] == cc.T["FACE"])
        props = ccscan.property_set(face[4])
        self.assertEqual((props["type"], props["age"], props["gender"], props["family"]), ("facearchetype", 8, 1, FAMILY))

    def test_template_chain_must_resolve(self):
        res = a_template()
        for gone in ("GMND", "GMDC", "SHPE"):
            rest = [r for r in res if r[0] != cc.T[gone]]
            rep = cc.check(w.package_bytes(rest), world())
            self.assertFalse(rep.ok, gone)
        self.assertRefusedFace([r for r in res if r[0] != cc.T["3IDR"]], "no list of parts")

    def test_template_fields(self):
        for over, words in ((dict(age=32), "age or sex"), (dict(gender=3), "age or sex"), (dict(family="nope"), "family ID")):
            self.assertRefusedFace(a_template(**over), words)
        res = a_template()
        face = next(r for r in res if r[0] == cc.T["FACE"])
        for change in ({"flags": 1}, {"species": 2}, {"shapekeyidx": 1}, {"creator": "x"}, {"extra": 1}, {"name": "my face"},
                       {"age": 8.0}, {"flags": False}, {"species": True}, {"genetic": 0}, {"gender": True}):
            props = dict(ccscan.property_set(face[4]), **change)
            bad = [r for r in res if r[0] != cc.T["FACE"]] + [face[:4] + (w.property_set(props),)]
            rep = cc.check(w.package_bytes(bad), world())
            self.assertFalse(rep.ok, change)

    def test_template_list_must_start_with_its_shape(self):
        res = a_template()
        idr = next(r for r in res if r[0] == cc.T["3IDR"])
        mesh_key = next(r for r in res if r[0] == cc.T["GMDC"])[:4]
        shape_key = next(r for r in res if r[0] == cc.T["SHPE"])[:4]
        game_shape = (cc.T["SHPE"],) + GMND_KEY[1:]
        for refs in ([mesh_key], [shape_key, mesh_key], [shape_key, shape_key], [game_shape]):
            bad = [r for r in res if r[0] != cc.T["3IDR"]] + [idr[:4] + (w.part_list(refs),)]
            self.assertRefusedFace(bad, "isn't just its own shape")

    def test_template_clashing_with_the_games_refused(self):
        res = a_template()
        face = next(r for r in res if r[0] == cc.T["FACE"])
        rep = cc.check(w.package_bytes(res), world(game={GMND_KEY, face[:3] + (0,)}))
        self.assertFalse(rep.ok)

    def assertRefusedFace(self, res, words):
        rep = cc.check(w.package_bytes(res), world())
        self.assertFalse(rep.ok, "should have been refused")
        self.assertTrue(any(words in p for p in rep.problems), rep.problems)


if __name__ == "__main__":
    unittest.main()
