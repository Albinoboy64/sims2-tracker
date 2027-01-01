"""Baby Planner 3D faces: the parts that don't need the game installed (decoders, the birth rules,
mesh reading) and the server's input checks."""
import base64
import math
import json
import os
import re
import struct
import unittest
from unittest import mock
import zlib

import helpers  # noqa: F401 (puts the app folder on the import path)
import face3d


def gmdc_bytes(verts, uvs, faces, name="face"):
    """A tiny GMDC like the game's: one linkage with positions and UVs, one group."""
    def s7(t):
        return bytes([len(t)]) + t
    out = struct.pack("<HHII", 1, 0xFFFF, 0, 1) + struct.pack("<I", face3d.T_GMDC) + s7(b"cGeometryDataContainer")
    out += struct.pack("<II", face3d.T_GMDC, 4) + s7(b"cSGResource") + struct.pack("<II", 0, 2) + s7(b"test_tslocator_gmdc")
    pos = b"".join(struct.pack("<3f", *v) for v in verts)
    uv = b"".join(struct.pack("<2f", *t) for t in uvs)
    out += struct.pack("<I", 2)
    for ident, fmt, data in ((face3d.E_POS, 2, pos), (face3d.E_UV, 1, uv)):
        out += struct.pack("<6I", len(verts), ident, 0, fmt, 0, len(data)) + data + struct.pack("<I", 0)
    out += struct.pack("<I", 1) + struct.pack("<I", 2) + struct.pack("<2H", 0, 1) + struct.pack("<II", len(verts), 2)
    out += struct.pack("<3I", 0, 0, 0)
    out += struct.pack("<I", 1) + struct.pack("<II", 2, 0) + s7(name.encode()) + struct.pack("<I", len(faces))
    out += struct.pack("<%dH" % len(faces), *faces) + struct.pack("<II", 0xFFFFFFFF, 0)
    return out



# Builders for made-up custom content as CC tools make it (group 0x1C050000, "##0x1c050000!" names).
CC = 0x1C050000


def s7(t):
    return bytes([len(t)]) + t


def cc_prop(kind, name, value):
    head = {"s": b"\x18\xea\x8b\x0b", "u": b"\xf7\xe4\x61\xeb"}[kind]
    body = struct.pack("<I", len(value)) + value if kind == "s" else struct.pack("<I", value)
    return head + struct.pack("<I", len(name)) + name + body


def cc_part(name, overrides, outfit=1):
    """A catalog part (outfit 1 hair, 4 top, 8 whole outfit) with "override<N>subset" -> reference list entry."""
    d = b"\xe0\x50\xe7\xcb\x02\x00" + cc_prop("u", b"age", 8) + cc_prop("u", b"gender", 1) + cc_prop("s", b"name", name)
    d += cc_prop("s", b"type", b"skin") + cc_prop("s", b"family", b"1f81d7fd-60f4-4f94-bd34-66d4b6c67ff7")
    d += cc_prop("u", b"outfit", outfit) + cc_prop("u", b"category", 1) + cc_prop("u", b"resourcekeyidx", 0)
    d += cc_prop("u", b"shapekeyidx", 1) + cc_prop("u", b"numoverrides", len(overrides))
    for k, (sub, at) in enumerate(overrides):
        d += cc_prop("u", b"override%dshape" % k, 0) + cc_prop("s", b"override%dsubset" % k, sub)
        d += cc_prop("u", b"override%dresourcekeyidx" % k, at)
    return d


def cc_sg(name, kind=b""):
    return b"cSGResource" + bytes(8) + s7(name) + (s7(b"desc") + s7(kind) if kind else b"")


def cc_material(name, tex, blend, kind=b"SimStandardMaterial"):
    return (struct.pack("<I", 1) + cc_sg(b"##0x1c050000!" + name + b"_txmt", kind) + s7(b"stdMatAlphaBlendMode")
            + s7(blend) + s7(b"stdMatBaseTextureName") + s7(b"##0x1c050000!" + tex))


def cc_texture(name):
    """A 4 x 4 RGBA picture, one level."""
    return (cc_sg(b"##0x1c050000!" + name + b"_txtr") + struct.pack("<4I", 4, 4, 1, 0) + bytes(12) + s7(b"")
            + struct.pack("<I", 1) + b"\x00" + struct.pack("<I", 64) + bytes(range(64)))


def cc_shape(mesh, parts):
    """A shape: its geometry node's name, then (mesh group, material name) for each group."""
    d = struct.pack("<2I", 0xFFFF0001, 0) + cc_sg(b"##0x1c050000!" + mesh + b"_shpe") + bytes(4)
    d += s7(b"##0x1c050000!" + mesh + b"_tslocator_gmnd") + struct.pack("<I", len(parts))
    return d + b"".join(s7(sub) + s7(b"##0x1c050000!" + mat) + bytes(9) for sub, mat in parts)


def cc_refs(lst):
    return struct.pack("<3I", 0xDEADBEEF, 2, len(lst)) + b"".join(struct.pack("<4I", t, CC, i, 0) for t, i in lst)


def cc_mesh(path, mesh, groups, parts):
    """A mesh package: shape 0x10, geometry node 0x11 and a mesh 0x12 with one triangle in each group."""
    import helpers
    one = gmdc_bytes([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2], name=groups[0].decode())
    if len(groups) > 1:   # more groups, each with the same triangle (the mesh's last part: its groups)
        tail = struct.pack("<II", 0xFFFFFFFF, 0)
        k = one.rindex(struct.pack("<I", 1) + struct.pack("<II", 2, 0) + s7(groups[0]))
        grp = lambda name: struct.pack("<II", 2, 0) + s7(name) + struct.pack("<I", 3) + struct.pack("<3H", 0, 1, 2) + tail
        one = one[:k] + struct.pack("<I", len(groups)) + b"".join(grp(n) for n in groups)
    one = one.replace(s7(b"test_tslocator_gmdc"), s7(b"##0x1c050000!" + mesh + b"_tslocator_gmdc"))
    return helpers.package(path, [
        (face3d.T_SHPE, CC, 0x10, cc_shape(mesh, parts), False),
        (face3d.T_GMND, CC, 0x11, struct.pack("<2I", 0xFFFF0001, 1) + struct.pack("<4I", CC, 0x12, 0, face3d.T_GMDC)
         + cc_sg(b"##0x1c050000!" + mesh + b"_tslocator_gmnd"), False),
        (face3d.T_GMDC, CC, 0x12, one, True)])


class Face3dTests(unittest.TestCase):
    def test_a_pets_blend_shapes_piece_by_piece(self):
        # (Studio 0.82) a pet's head in two pieces: only the second carries blend shapes; the first moves nothing
        class M:
            pass
        m = M()
        m.v = [(0, 0, 0)] * 3
        S, D = face3d.E_MORPH_SLOTS, face3d.E_MORPH_DELTAS
        els = [(face3d.E_POS, 0, struct.pack("<6f", *[0] * 6)), (face3d.E_POS, 0, struct.pack("<3f", 0, 0, 0)),
               (S, 0, bytes([0, 0, 0, 0])), (D, 0, struct.pack("<3f", 1, 2, 3))]
        m._g = {"morphs": [("dufaceblends", "smile")], "groups": [(0, "eyel", []), (1, "face", [])],
                "links": [([0], 2), ([1, 2, 3], 1)], "els": els}
        got = face3d.pet_morphs(m)
        self.assertEqual(got["names"], ["smile"])
        self.assertEqual(got["groups"], ["dufaceblends"])
        d = struct.unpack("<36f", base64.b64decode(got["d"]))
        self.assertEqual(d[:24], (0.0,) * 24)
        self.assertEqual(d[24:27], (1.0, 2.0, 3.0))
        self.assertEqual(d[27:], (0.0,) * 9)   # (the other three slots move nothing)
        cut = face3d._morph_points(got, [2, 0])
        self.assertEqual(struct.unpack("<24f", base64.b64decode(cut["d"]))[:3], (1.0, 2.0, 3.0))
        self.assertEqual(len(base64.b64decode(cut["idx"])), 8)
        m._g["morphs"] = []
        self.assertIsNone(face3d.pet_morphs(m))

    def test_reads_a_mesh(self):
        m = face3d.Mesh(gmdc_bytes([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]))
        self.assertEqual(m.v, [(0, 0, 0), (1, 0, 0), (0, 0, 1)])
        self.assertEqual(m.uv, [(0, 0), (1, 0), (0, 1)])
        self.assertEqual(m.t, [(0, 1, 2)])
        self.assertEqual(m.groups, ["face"])

    def test_dxt1_block(self):
        # colour 0 = pure red, colour 1 = pure blue, every pixel uses colour 1
        block = struct.pack("<HHI", 0xF800, 0x001F, 0x55555555)
        rgba = face3d.dxt_decode(block, 4, 4, 4)
        self.assertEqual(rgba[:4], bytes((0, 0, 255, 255)))
        self.assertEqual(len(rgba), 64)

    def test_dxt3_alpha(self):
        alpha = (0xF0F0F0F0F0F0F0F0).to_bytes(8, "little")   # alternating 0 and 15 (-> 0 and 255)
        block = alpha + struct.pack("<HHI", 0xFFFF, 0, 0)
        rgba = face3d.dxt_decode(block, 4, 4, 5)
        self.assertEqual([rgba[4 * k + 3] for k in range(4)], [0, 255, 0, 255])

    def test_png_is_valid(self):
        data = face3d.png(2, 1, bytes((255, 0, 0, 255, 0, 255, 0, 128)))
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        w, h = struct.unpack(">II", data[16:24])
        self.assertEqual((w, h), (2, 1))
        idat = data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8]
        self.assertEqual(zlib.decompress(idat), b"\x00" + bytes((255, 0, 0, 255, 0, 255, 0, 128)))

    def test_qfs_literals(self):
        # header (compressed size, magic, 24-bit size) then one literal run of 4 bytes and a stop code
        stream = struct.pack("<I", 0) + b"\x10\xfb" + (4).to_bytes(3, "big") + bytes([0xE0]) + b"abcd" + bytes([0xFC])
        self.assertEqual(face3d._qfs(stream), b"abcd")

    def test_server_rejects_bad_input(self):
        import server
        self.assertTrue(server.Handler._face3d)
        for bad in ("/api/face3d/1~E001/zz/00000000.json", "/api/face3d/tex/../../x.bin"):
            import re
            self.assertIsNone(re.fullmatch(r"/api/face3d/([^/]+)/([0-9a-f]{8})/([0-9a-f]{8})\.json", bad) if "tex" not in bad
                              else re.fullmatch(r"/api/face3d/tex/([a-z0-9_\-]{1,160})\.bin", bad))

    def test_blue_eyes_named_right(self):
        # matched to the eye texture the game draws for ~1,100 Sims (2026-12-01)
        import sims2data
        self.assertEqual(sims2data.EYE_GENES["e43f3360"], "Light Blue")
        self.assertEqual(sims2data.EYE_GENES["2d6839c5"], "Dark Blue")

    def test_genes_read_skin_range(self):
        import sims2data
        xml = "".join('<AnyString key="%d" type="0x0b8bea18">%s-0000-0000-0000-000000000000</AnyString>' % kv for kv in (
            (6, "00000002"), (0x10000006, "00000002"), (2, "00000001"), (0x10000002, "00000003"),
            (1, "00000003"), (0x10000001, "00000004"), (3, "12d4f3e1"), (0x10000003, "e43f3360")))
        g = sims2data._genes(xml)
        self.assertEqual(g["skin"], ["Medium", "Medium"])
        self.assertEqual(g["skin_range"], ["Light", "Medium-Dark"])
        self.assertEqual(g["eyes"], ["Alien", "Light Blue"])

    def test_face_normals_are_the_games(self):
        # the game's rule for a face it builds: each point's normal is the average of its triangles' UNIT normals
        # (not weighted by size), except the rig's "normals" mask points, which keep the plain head's normal
        class Head:
            v = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 2), (5, 5, 5)]
            t = [(0, 1, 2), (0, 3, 1), (4, 4, 4)]   # a small triangle in the floor, a big one in a wall, one of no size
            n = [(9, 9, 9), (0.6, 0.8, 0), (9, 9, 9), (9, 9, 9), (9, 9, 9)]
        h = Head()
        N = face3d.face_normals(h, h.v)
        r = round(math.sqrt(0.5), 9)
        self.assertEqual([[round(c, 9) for c in p] for p in N[:4]],
                         [[0, r, r], [0, r, r], [0, 0, 1], [0, 1, 0]], "each triangle counts the same, whatever its size")
        self.assertEqual(N[4], [0.0, 0.0, 0.0], "only in a triangle of no size: no normal, as in the game")
        kept = face3d.face_normals(h, h.v, {1})
        self.assertEqual(kept[1], [0.6, 0.8, 0], "a point of the normals mask keeps the plain head's own")
        self.assertEqual(kept[0], N[0])
        self.assertEqual(face3d.face_normals(type("H", (), {"v": h.v, "t": h.t, "n": []})(), h.v, {1})[1], N[1],
                         "a head without normals: worked out everywhere")
        self.assertIsNone(face3d.face_normals(h, h.v[:3]))
        rig = {"masks": {"3|1|0|0": {"normals": [0, 1, 0, 0, 1, 0]}}, "corners": {"3|1|0|0": [0, 1, 2, 0, 3, 1]}}
        self.assertEqual(face3d.Planner._keep_normals(rig, 3, 1), {1, 3}, "the mask is per triangle corner")
        self.assertIsNone(face3d.Planner._keep_normals(rig, 0, 1))

    def test_property_sets_read(self):
        def prop(kind, name, value):
            head = {"s": b"\x18\xea\x8b\x0b", "f": b"\x08\x87\xc7\xab", "u": b"\xf7\xe4\x61\xeb"}[kind]
            body = struct.pack("<I", len(value)) + value if kind == "s" else struct.pack("<f" if kind == "f" else "<I", value)
            return head + struct.pack("<I", len(name)) + name + body
        d = b"\xe0\x50\xe7\xcb" + prop("u", b"age", 8) + prop("s", b"name", b"ambodycordjacket_brown") + prop("f", b"stretch", 1.0) + prop("u", b"lk2", 65544)
        self.assertEqual(face3d.gz_props(d), {"age": 8, "name": "ambodycordjacket_brown", "stretch": 1.0, "lk2": 65544})
        self.assertEqual(face3d._aged_sex(d), None)
        g = b"\xe0\x50\xe7\xcb" + prop("u", b"gender", 1)
        self.assertEqual(face3d._aged_sex(g), "f")

    def test_xml_property_sets_read(self):
        # Maxis's own Sims the game hasn't saved again keep their life-stage records as XML (Legacy Collection)
        d = (b'<?xml version="1.0" encoding="UTF-8"?>\n<cGZPropertySetString>\n'
             b'  <AnyUint32 key="age" type="0xeb61e4f7">16</AnyUint32>\n'
             b'  <AnyUint32 key="gender" type="0xeb61e4f7">1</AnyUint32>\n'
             b'  <AnyString key="skincolor" type="0x0b8bea18">00000003-0000-0000-0000-000000000000</AnyString>\n'
             b'  <AnyFloat32 key="stretch" type="0xabc78708">0.5</AnyFloat32>\n</cGZPropertySetString>')
        self.assertEqual(face3d.gz_props(d), {"age": 16, "gender": 1, "skincolor": "00000003-0000-0000-0000-000000000000", "stretch": 0.5})
        self.assertEqual(face3d._aged_sex(d), "f")
        self.assertEqual(face3d._aged_sex(d.replace(b">1</AnyUint32>", b">2</AnyUint32>")), "m")

    def test_points_saved_at_zero_are_mended(self):
        rig = {"vertexBase": {"3|1|0|0": [[0.1, 0.2, 1.6], [0.0, 0.1, 1.7]]}}
        shapes = {(3, 1): [[0.0, 0.0, 0.0], [0.01, 0.11, 1.71]]}
        face3d._mend_shapes(shapes, rig)
        self.assertEqual(shapes[(3, 1)], [[0.1, 0.2, 1.6], [0.01, 0.11, 1.71]])

    def test_outfit_choices_follow_create_a_sim(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            # [name, package, ages, gender, category, 4 top / 8 body, flags, shape, material]
            p.install.idx = {"outfits": {
                "a:1": ["cfbodydressbelt_blue", 0, 2, 1, 7, 8, 0, 1, 2],
                "a:2": ["cfbodywitch_good", 0, 2, 1, 7, 8, 0, 1, 2],       # a costume: left out
                "a:3": ["cfbodynpcthing_red", 0, 2, 1, 7, 8, 1, 1, 2],     # hidden from Create-a-Sim
                "a:4": ["cmbodyshorts_red", 0, 2, 2, 7, 8, 0, 1, 2],       # boys only
                "a:5": ["cfbodytutu_pink", 0, 2, 1, 32, 8, 0, 1, 2],       # formal
                "a:6": ["ymbodygeek_white", 0, 64, 2, 7, 8, 0, 1, 2],      # university only
                "a:7": ["casie_cfbodydressbelt_blue", 0, 2, 1, 7, 8, 4, 1, 2]}}
            self.assertEqual(p.outfit_choices(1, "f", "everyday"), ["a:1"])
            self.assertEqual(p.outfit_choices(1, "f", "formal"), ["a:5"])
            self.assertEqual(p.outfit_choices(1, "m", "everyday"), ["a:4"])
            self.assertEqual(p.outfit_choices(3, "m", "everyday"), [], "adults don't get young-adult-only clothes")

    # 7.70: the game's body poses (skeleton, animations, inverse kinematics) for Whole body
    @staticmethod
    def _skeleton(bones):
        """A skeleton resource like the game's: bones = [(name, parent index or None, (x, y, z), (x, y, z, w), number)]."""
        s7 = lambda t: bytes([len(t)]) + t
        out = struct.pack("<2I", 0xFFFF0001, 0) + struct.pack("<I", len(bones)) + struct.pack("<%dI" % len(bones), *[0x65246462] * len(bones))
        for k, (name, parent, t, q, num) in enumerate(bones):
            kids = [j for j, b in enumerate(bones) if b[1] == k]
            out += s7(b"cTransformNode") + struct.pack("<2I", 0x65246462, 7)
            out += s7(b"cCompositionTreeNode") + struct.pack("<2I", 0, 11) + s7(b"cObjectGraphNode") + struct.pack("<2I", 0, 4)
            out += struct.pack("<I", 0) + s7(name.encode()) + struct.pack("<I", len(kids))
            out += b"".join(b"\x01\x00" + struct.pack("<I", j) for j in kids)
            out += struct.pack("<3f", *t) + struct.pack("<4f", *q) + struct.pack("<I", 0x7FFFFFFF if num is None else num)
        return out

    @staticmethod
    def _anim(skeleton, channels, ticks=0, ik=(), chains=()):
        """An animation resource like the game's (cAnimResourceConst, version 6): channels = [(bone, kind 3 rotation
        or 4 position, [(packed, [(tick, value), ...]) for x, y, z])], all on the skeleton's target; ik = [(name,
        [(tick, weight)])] weight channels; chains = [(upper, end, pole, [(kind, bone, channel, rot, offset)])]
        reach chains, named by CRC-32/MPEG-2 as the game's are."""
        s7 = lambda t: bytes([len(t)]) + t

        def names(items):
            b = b"".join(n.encode() + b"\x00" for n in items)
            return b + bytes(range(len(b) % 4))
        chans = [(n, k, comps) for n, k, comps in channels] + [(n, 0, [(0x10, keys)]) for n, keys in ik]
        body = struct.pack("<3H", ticks, 1, 0) + bytes([0, 6, 1, 0, 0, len(skeleton)]) + bytes(16) + bytes(36)
        body += names([skeleton, ""])[:len(skeleton) + 2] + bytes(range((len(skeleton) + 2) % 4))
        body += struct.pack("<2I2H2BH3I", 0, 0, 1, len(chans), len(chains), 0, 0, 0, 0, 0) + names([skeleton])
        for n, kind, comps in chans:
            body += struct.pack("<6I", 0, 0, 0, 0, (len(comps) << 29) | (kind << 22) | (ticks & 0x7FFF), 0)
        body += names([n for n, _, _ in chans])
        for n, kind, comps in chans:
            for packed, keys in comps:
                body += struct.pack("<HBBI", len(keys), packed, 0, 0)
        for n, kind, comps in chans:
            for packed, keys in comps:
                for t, v in keys:
                    if packed == 0x10:
                        body += struct.pack("<f", v)
                    elif packed == 0x11:
                        body += struct.pack("<HfH", t, v, 0)
                    elif packed == 0x0D:   # timed, /8192: the value's lowest bit rides on the time's top bit
                        raw = round(v * 8192) & 0x1FFFF
                        body += struct.pack("<HHH", t | ((raw & 1) << 15), raw >> 1, 0)
                    elif packed == 0x00:
                        body += struct.pack("<h", round(v * 128))
        h = lambda n: struct.pack("<I", face3d.crc_name(n) if n else 0)   # noqa: E731
        for k, (upper, end, pole, tgs) in enumerate(chains):
            rec = bytearray(0x46)
            rec[0:8] = struct.pack("<2I", 0xF005BA11, 0xF005BA11)
            rec[8:12] = struct.pack("<2H", k, len(tgs))
            for off, n in ((26, upper), (36, end), (46, pole)):
                rec[off:off + 4] = h(n)
            body += bytes(rec)
        for _, _, _, tgs in chains:
            for kind, bone, ch, rot, offset in tgs:
                tr = bytearray(0x2B)
                tr[12] = kind
                for off, n in ((13, bone), (23, ch), (28, rot), (33, offset)):
                    tr[off:off + 4] = h(n)
                body += bytes(tr)
        head = s7(b"cAnimResourceConst") + struct.pack("<2I", face3d.T_ANIM, 6) + s7(b"cSGResource") + struct.pack("<2I", 0, 2) + s7(b"test_anim")
        return b"\x01\xff\xff\x00" + head + struct.pack("<I", len(body)) + body

    LEG = [("auskel", None, (0, 0, 0), (0, 0, 0, 1), 0),
           ("root_trans", 0, (0, 0, 1.0), (0, 0, 0, 1), 1),
           ("l_thigh", 1, (0.1, 0, 0), (-math.sqrt(0.5), 0, 0, math.sqrt(0.5)), 2),   # pointing down (-90 degrees about x)
           ("l_calf", 2, (0, 0.5, 0), (0, 0, 0, 1), 3),
           ("l_foot", 3, (0, 0.45, 0), (0, 0, 0, 1), 4),
           ("l_foot_ikctr", 0, (0.1, 0, 0.05), (-math.sqrt(0.5), 0, 0, math.sqrt(0.5)), None),
           ("l_foot_ikpole", 0, (0.1, 0.5, 0.5), (0, 0, 0, 1), None)]

    s2 = math.sqrt(0.5)
    ARM = [("auskel", None, (0, 0, 0), (0, 0, 0, 1), 0),
           ("root_trans", 0, (0, 0, 1.0), (0, 0, 0, 1), 1),
           ("l_upperarm", 1, (0.2, 0, 0.4), (-s2, 0, 0, s2), 2),   # pointing down, as LEG's thigh
           ("l_forearm", 2, (0, 0.3, 0), (0, 0, 0, 1), 3),
           ("l_wrist", 3, (0, 0.15, 0), (0, 0, 0, 1), 4),   # (the forearm's twist bone)
           ("l_hand", 4, (0, 0.12, 0), (0, 0, 0, 1), 5),
           ("bellytarget_surface", 1, (0, 0.15, 0.1), (0, 0, 0, 1), None),
           ("l_handcontrol0", 0, (0, 0, 0), (0, 0, 0, 1), None),
           ("l_handcontrol0rot", 7, (0, 0, 0), (-s2, 0, 0, s2), None),
           ("l_handcontrol1", 0, (0, 0, 0), (0, 0, 0, 1), None),
           ("l_handcontrol1rot", 9, (0, 0, 0), (-s2, 0, 0, s2), None),
           ("l_hand_ikpole", 0, (0.2, -0.5, 1.1), (0, 0, 0, 1), None)]
    ARM_CHAIN = ("l_upperarm", "l_hand", "l_hand_ikpole", [(0, None, "l_handcontrol0", "l_handcontrol0rot", "l_handcontrol0"),
                                                           (1, "bellytarget_surface", "l_handcontrol1", "l_handcontrol1rot", "l_handcontrol1")])

    def _arm_clip(self, w0, w1, plain=None, arm_keyed=False, turn=0.0):
        k = lambda *v: [(0x10, [(0, x)]) for x in v]   # noqa: E731
        chans = [("l_handcontrol0", 4, k(0.2, 0.3, 1.1)), ("l_handcontrol0", 3, k(0.0, turn, 0.0)), ("l_handcontrol1", 4, k(0.05, 0.1, 0.0))]
        if arm_keyed:
            chans.append(("l_upperarm", 3, k(-90.0, 0.0, 0.0)))
        ik = [("l_handcontrol0_a", [(0, w0)]), ("l_handcontrol1_a", [(0, w1)])] + ([("l_handcontrol0", [(0, plain)])] if plain is not None else [])
        return face3d.read_anim(self._anim("auskel", chans, ticks=1000, ik=ik, chains=[self.ARM_CHAIN]))

    def test_reach_chains_read_with_their_bones(self):
        # Studio 1.04 (R4, R13): each hand's reach chain, its targets' kinds and bones read back as names; the plain
        # weight (no "_a") kept apart from the targets' weights
        sk = face3d.read_skeleton(self._skeleton(self.ARM))
        an = self._arm_clip(0.5, 0.5, plain=1.0)
        ch = an["chains"]["l_hand"]
        self.assertEqual((ch["upper"], ch["end"], ch["pole"]), ("l_upperarm", "l_hand", "l_hand_ikpole"))
        self.assertEqual([(t["type"], t["bone"], t["channel"], t["offset"]) for t in ch["targets"]],
                         [(0, None, "l_handcontrol0", "l_handcontrol0"), (1, "bellytarget_surface", "l_handcontrol1", "l_handcontrol1")])
        self.assertEqual(list(an["reach"]), ["l_handcontrol0"])
        self.assertIn("l_handcontrol0_a", an["ik"])
        self.assertEqual(face3d.hand_weights(an, "l", 0), [("l_handcontrol0", 0.5), ("l_handcontrol1", 0.5)])
        self.assertTrue(sk)
        # a clip whose chains are cut short still plays, with none
        d = self._anim("auskel", [("l_handcontrol1", 4, [(0x10, [(0, 0.1)])] * 3)], ticks=100, chains=[self.ARM_CHAIN])
        self.assertIn("l_hand", face3d.read_anim(d)["chains"])
        self.assertEqual(face3d.read_anim(d[:-10])["chains"], {})

    def test_hand_targets_blended_by_their_weights(self):
        # Studio 1.04 (R7, R13): a hand goes to its targets blended by their weights (0.25 free, 0.75 on the Sim's own
        # belly point, its keyed offset in the point's frame), where before it switched to whichever was 0.5 or more
        sk = face3d.read_skeleton(self._skeleton(self.ARM))
        W, aims = {}, {}
        face3d.pose_skeleton(sk, self._arm_clip(0.25, 0.75), 0, world_out=W, aims_out=aims)
        free, belly = [0.2, 0.3, 1.1], [0.05, 0.25, 1.1]
        want = [0.25 * a + 0.75 * b for a, b in zip(free, belly)]
        self.assertLess(math.dist(W["l_hand"][1], want), 1e-4)
        self.assertLess(math.dist(aims["l_hand"][0], want), 1e-6)
        self.assertEqual(aims["l_hand"][1], 1.0)
        # weights past 1 or below 0 (a curve's overshoot) are held at the ends
        W2 = {}
        face3d.pose_skeleton(sk, self._arm_clip(-0.1, 1.08), 0, world_out=W2)
        self.assertLess(math.dist(W2["l_hand"][1], belly), 1e-4)

    def test_plain_reach_weight_lets_the_arm_go(self):
        # Studio 1.04 (R13): the plain weight brings the whole arm in and out; at 0 the arm is on its own keys
        sk = face3d.read_skeleton(self._skeleton(self.ARM))
        Wk, Wo, Wh = {}, {}, {}
        face3d.pose_skeleton(sk, self._arm_clip(1.0, 0.0, plain=0.0, arm_keyed=True), 0, world_out=Wk)
        face3d.pose_skeleton(sk, dict(self._arm_clip(1.0, 0.0, arm_keyed=True), ik={}, bones={"l_upperarm": {"rot": [[(0, -90.0)], [(0, 0.0)], [(0, 0.0)]]}}), 0, world_out=Wo)
        self.assertLess(math.dist(Wk["l_hand"][1], Wo["l_hand"][1]), 1e-6)
        face3d.pose_skeleton(sk, self._arm_clip(1.0, 0.0, plain=0.5, arm_keyed=True), 0, world_out=Wh)
        reached = [0.2, 0.3, 1.1]
        self.assertGreater(math.dist(Wh["l_hand"][1], reached), 0.01)
        self.assertGreater(math.dist(Wh["l_hand"][1], Wo["l_hand"][1]), 0.01)

    def test_forearm_twist_takes_three_quarters(self):
        # Studio 1.04 (R7): the forearm's twist bone takes 0.75 of the hand's turn about the forearm, only about its
        # length; the hand still ends turned as its target says
        sk = face3d.read_skeleton(self._skeleton(self.ARM))
        L, W = {}, {}
        face3d.pose_skeleton(sk, self._arm_clip(1.0, 0.0, turn=40.0), 0, locals_out=L, world_out=W)
        qx, qy, qz, qw = L["l_wrist"][0]
        self.assertAlmostEqual(qx, 0.0, places=9)
        self.assertAlmostEqual(qz, 0.0, places=9)
        rel = face3d._qmul(face3d._qconj(W["l_forearm"][0]), W["l_hand"][0])
        whole = 2 * math.atan2(rel[1], rel[3])
        self.assertGreater(abs(whole), 0.1)
        self.assertAlmostEqual(2 * math.atan2(qy, qw), 0.75 * whole, places=6)

    def test_skeleton_and_animation_read(self):
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        self.assertEqual(sk["l_calf"]["parent"], "l_thigh")
        self.assertEqual((sk["l_foot"]["bone"], sk["l_foot_ikctr"]["bone"]), (4, None), "helper nodes have no bone number")
        self.assertEqual(sk["root_trans"]["t"], (0.0, 0.0, 1.0))
        with self.assertRaises(ValueError):
            face3d.read_skeleton(b"\x01\xff\xff\x00not a skeleton")
        d = self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x11, [(0, 0.9), (1000, 0.8)])]),
                                  ("l_calf", 3, [(0x0D, [(0, 3.5), (500, -3.25)]), (0x00, [(0, 1.5)]), (0x10, [(0, 0.0)])])],
                       ticks=1000, ik=[("l_handcontrol0_a", [(0, 1.0)])])
        an = face3d.read_anim(d)
        self.assertEqual((an["ticks"], an["skeleton"]), (1000, "auskel"))
        self.assertEqual(an["bones"]["l_calf"]["rot"][0], [(0, 3.5), (500, -3.25)], "timed /8192 keys (17 bits: up to 8)")
        self.assertEqual(an["bones"]["l_calf"]["rot"][1], [(0.0, 1.5)], "an evenly spaced /128 key")
        self.assertAlmostEqual(face3d._key_at(an["bones"]["root_trans"]["pos"][2], 500), 0.85, places=5)
        self.assertEqual(face3d._key_at(an["ik"]["l_handcontrol0_a"], 0), 1.0)
        with self.assertRaises(ValueError):
            face3d.read_anim(d[:-3])   # cut short
        with self.assertRaises(ValueError):
            face3d.read_anim(b"no animation here")

    def test_evenly_spaced_keys_at_the_games_times(self):
        # Studio 1.04 (R16, the game's key decoder): key i at ROUND(i * 33.333332f + 0.16666667f) in more than float32
        # precision. Key 1 is at 33 (a plain round(i * 33.333 + 0.167) gives 34), and the channel's own length is
        # ignored: before 1.04 the keys were spread over it, so most clips ran up to a frame early
        self.assertEqual([face3d._baked_tick(i) for i in range(10)], [0, 33, 67, 100, 133, 167, 200, 233, 267, 300])
        self.assertEqual([face3d._baked_tick(i) for i in (30, 49, 50, 97, 98, 100)], [1000, 1633, 1667, 3233, 3267, 3333])

    def test_one_off_ends_on_its_last_pose(self):
        # (1.06) a clip played once shows its end (the pose the game holds) as its last frame; a loop doesn't, and
        # the count stays the same either way
        self.assertEqual(face3d.frame_times(1049, 31, loop=False)[-1], 1049.0)
        self.assertAlmostEqual(face3d.frame_times(1049, 31, loop=True)[-1], 1000.0)
        self.assertEqual(len(face3d.frame_times(1049, 31, loop=False)), 31)
        self.assertEqual(face3d.frame_times(0, 1, loop=False), [0.0])

    def test_only_what_moved_is_placed_again(self):
        """(258) A bone's turn moves it and what hangs from it, and gives what placing the whole skeleton again gives."""
        sk = {n: {"parent": p, "t": [0.1, 0.2, 0.3], "q": (0.0, 0.0, 0.0, 1.0), "bone": i}
              for i, (n, p) in enumerate([("hand", "arm"), ("root", None), ("arm", "back"), ("back", "root"), ("leg", "root")])}
        local = {n: (b["q"], list(b["t"])) for n, b in sk.items()}
        W = face3d._skeleton_world(sk, local)
        self.assertEqual(face3d._tree(sk)[1]["back"], ["back", "arm", "hand"], "parents before children")
        leg = W["leg"]
        local["arm"] = ((0.0, 0.6, 0.0, 0.8), local["arm"][1])
        local["back"] = ((0.6, 0.0, 0.0, 0.8), local["back"][1])
        face3d._place_again(sk, local, W, ("back", "arm"))
        self.assertEqual(W, face3d._skeleton_world(sk, local))
        self.assertIs(W["leg"], leg, "the rest left where it was")
        sk["leg"]["parent"] = "arm"   # (a skeleton changed since is looked at afresh)
        self.assertEqual(face3d._tree(sk)[1]["arm"], ["arm", "hand", "leg"])
        many = [{"a": {"parent": None}} for _ in range(40)]
        for s in many:
            face3d._tree(s)
        self.assertLessEqual(len(face3d._TREES), 16, "only the last few kept")

    def test_object_graph_loop_is_cut(self):
        # (1.06) names that make a loop (a damaged scene graph) can't recurse for ever
        nodes = {"a": {"parent": "b", "t": [0, 0, 0], "q": (0, 0, 0, 1)}, "b": {"parent": "a", "t": [0, 0, 1], "q": (0, 0, 0, 1)},
                 "c": {"parent": "zz", "t": [0, 0, 0], "q": (0, 0, 0, 1)}}
        sk = face3d.node_skeleton(nodes)
        self.assertEqual(sum(sk[n]["parent"] is None for n in "ab"), 1)
        self.assertIsNone(sk["c"]["parent"])
        face3d._skeleton_world(sk, {n: (v["q"], v["t"]) for n, v in sk.items()})
        d = self._anim("auskel", [("l_calf", 3, [(0x00, [(0, 0.0), (0, 1.0), (0, 2.0), (0, 3.0)]), (0x00, [(0, 0.0)]), (0x00, [(0, 0.0)])])],
                       ticks=200)   # (the channel's length field says 200: four keys spread over it were 0, 50, 100, 150)
        keys = face3d.read_anim(d)["bones"]["l_calf"]["rot"][0]
        self.assertEqual([t for t, _ in keys], [0, 33, 67, 100])
        self.assertAlmostEqual(face3d._key_at(keys, 50), 1.5, places=6, msg="straight between evenly spaced keys")

    # (Studio 1.04) segments of real clips as R16 reads them (TS2Anthropometry data/playback_check_values.json): the keys
    # either side, with their stored slopes (in, out as u16), and the game's value between; tools/playback_check.py
    # checks the same rows in the game's own files
    R16 = [  # (t0, v0, in0, out0, t1, v1, in1, out1, t, value)
        (1733, -53.9296875, 0xAF01, 0xAF01, 2066, -49.09375, 0xBAB2, 0xBAB2, 1800, -53.3958268591842),   # kind 1: one slope both ways
        (2433, -57.625, 0xBB4F, 0xBB4F, 2733, -53.40625, 0x4242, 0x4242, 2672, -54.60534428800795),
        (500, -22.0, 0xD3C2, 0xD6DC, 600, 0.5625, 0x53FD, 0x5706, 556, -23.326909499999996),   # kind 2: in, then out
        (800, -54.3984375, 0x4FA1, 0x5B23, 900, -5.703125, 0x5721, 0x5247, 834, -24.07879034375),
        (3800, -146.875, 0x4F13, 0x4EA2, 3900, -132.2421875, 0x46D1, 0xBF6F, 3850, -138.05178833007812),   # a-dance-hula
        (0, 100.0, 0xC667, 0xC667, 4405, 6.58681583404541, 0xBB88, 0xBB88, 3905, 10.74570932185162),   # 0x11 float
        (1743, 0.6568926572799683, 0xAA6C, 0xAA6C, 2062, 0.319072961807251, 0x1FBC, 0x1FC0, 1961, 0.3900743294385148),   # 0x12
        (2873, 0.8987926840782166, 0, 0, 3134, 0.8836472630500793, 0x9B30, 0x9B30, 2942, 0.8965031358841552)]

    def test_timed_keys_drawn_as_the_games_curve(self):
        # Studio 1.04 (R11, R16): a timed key's slopes as the game stores them, and the Hermite curve between keys
        # (m0 = the out slope x the span, m1 = the next key's in slope x the span); within 0.00001 of the game's values
        self.assertEqual(face3d._slope(0x5265), 0.29931640625)
        self.assertEqual(face3d._slope(0xD6DC), -0.71484375)
        self.assertEqual(face3d._slope(0), 0.0)
        for t0, v0, i0, o0, t1, v1, i1, o1, t, want in self.R16:
            keys = face3d.Keys([(t0, v0), (t1, v1)], [(face3d._slope(i0), face3d._slope(o0)), (face3d._slope(i1), face3d._slope(o1))])
            self.assertAlmostEqual(face3d._key_at(keys, t), want, delta=1e-5, msg="at %d" % t)
            self.assertEqual(face3d._key_at(keys, t0 - 50), v0, "before the first key: its value")
            self.assertEqual(face3d._key_at(keys, t1 + 50), v1, "after the last key: its value")
            self.assertEqual(face3d._key_at(keys, t1), v1, "on a key: its value")
        # swapping a key's in and out slopes changes the curve (kind 2's slots matter)
        t0, v0, i0, o0, t1, v1, i1, o1, t, want = self.R16[2]
        swapped = face3d.Keys([(t0, v0), (t1, v1)], [(face3d._slope(o0), face3d._slope(i0)), (face3d._slope(o1), face3d._slope(i1))])
        self.assertGreater(abs(face3d._key_at(swapped, t) - want), 0.01)
        self.assertAlmostEqual(face3d._key_at([(t0, v0), (t1, v1)], t), v0 + (v1 - v0) * (t - t0) / (t1 - t0), msg="a plain list is drawn straight")

    def test_slopes_read_from_their_slots(self):
        # R11: kind 1 one slope at +4; kind 2 in at +4, out at +6; the float kinds 0x11 one at +6, 0x12 in at +6, out at +8
        def read(packed, raw):
            return face3d._anim_keys(face3d._Reader(raw, 0), 1, packed)
        k1 = read(0x01, struct.pack("<HhH", 100, -6903, 0xAF01))   # (/128, the 17-bit value's low bit 0)
        self.assertEqual(list(k1), [(100, -6903 * 2 / 128)])
        self.assertEqual(k1.slopes, [(face3d._slope(0xAF01),) * 2])
        k2 = read(0x02, struct.pack("<HhHH", 500 | 0x8000, -5632, 0xD3C2, 0xD6DC))   # (the time's top bit: the value's lowest)
        self.assertEqual(list(k2), [(500, (-5632 * 2 + 1) / 128)])
        self.assertEqual(k2.slopes, [(face3d._slope(0xD3C2), face3d._slope(0xD6DC))])
        f1 = read(0x11, struct.pack("<HfH", 4405, 6.5, 0xBB88))
        self.assertEqual((list(f1), f1.slopes), ([(4405, 6.5)], [(face3d._slope(0xBB88),) * 2]))
        f2 = read(0x12, struct.pack("<HfHH", 2062, 0.25, 0x1FBC, 0x1FC0))
        self.assertEqual((list(f2), f2.slopes), ([(2062, 0.25)], [(face3d._slope(0x1FBC), face3d._slope(0x1FC0))]))

    def test_a_clips_clock_stops_at_its_header_length(self):
        # R6/R16: a one-off's time stops at the header's length; a channel keyed past it (5,318 of the game's clips)
        # is held at the header's moment, never its last key (a2o-sloppy-trashsalvage-start: 181.50, not 156.54)
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        an = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.9), (0, 0.92), (0, 0.94), (0, 0.98)])])],
                                         ticks=80))   # (the hips' height keyed at 0, 33, 67 and 100: the last past the end)
        at = lambda tick: face3d.pose_skeleton(sk, an, tick)[1]   # noqa: E731 (the hips)
        self.assertEqual(at(500), at(80))
        self.assertAlmostEqual(at(500)[1][2], 0.94 + 0.04 * (80 - 67) / 33, places=5, msg="held at 80 ms, between its keys")

    def test_second_half_stretched_to_the_first(self):
        # Studio 1.04 (R12): the following half of a two-Sim animation plays over the leading half's length, every key
        # time scaled and its curve slopes (per ms) scaled back, so the curve keeps its shape
        curve = face3d.Keys([(0, 0.0), (500, 1.0)], [(0.004, 0.004), (0.002, 0.002)])
        an = {"ticks": 500, "bones": {"pelvis": {"rot": [curve, [(0, 1.0)], [(0, 2.0), (500, 3.0)]]}},
              "ik": {"l_handcontrol0_a": [(0, 1.0), (500, 0.0)]}, "morphs": {}, "reach": {}}
        out = face3d.stretched_anim(an, 1000)
        self.assertEqual(out["ticks"], 1000)
        got = out["bones"]["pelvis"]["rot"][0]
        self.assertEqual(list(got), [(0, 0.0), (1000, 1.0)])
        self.assertEqual(got.slopes, [(0.002, 0.002), (0.001, 0.001)])
        for t in (0, 130, 250, 370, 500):
            self.assertAlmostEqual(face3d._key_at(got, 2 * t), face3d._key_at(curve, t), places=9)
        self.assertEqual(out["ik"]["l_handcontrol0_a"], [(0, 1.0), (1000, 0.0)])
        self.assertIs(face3d.stretched_anim(an, 500), an)   # (already that long)
        self.assertEqual(an["bones"]["pelvis"]["rot"][2], [(0, 2.0), (500, 3.0)])   # (the clip itself untouched)

    def test_helpers_keep_the_curve(self):
        # Studio 1.04: a helper that sizes or moves a clip by one amount keeps each key's slopes (scaled with it); one
        # that changes values another way samples the curve at the game's evenly spaced times, drawn straight
        curve = face3d.Keys([(0, 1.0), (300, 2.0)], [(0.0, 0.01), (0.002, 0.0)])
        m = face3d.keys_mapped(curve, 2.0, 0.5)
        self.assertEqual(m.slopes, [(0.0, 0.01 * 2.0), (0.002 * 2.0, 0.0)])
        for t in (0, 77, 150, 299):
            self.assertAlmostEqual(face3d._key_at(m, t), face3d._key_at(curve, t) * 2 + 0.5, places=9)
        r = face3d.keys_resampled(curve, lambda v: -v)
        self.assertFalse(getattr(r, "slopes", None))
        self.assertEqual([t for t, _ in r][:4], [0, 33, 67, 100])
        self.assertEqual(r[-1], (300, -2.0))
        self.assertAlmostEqual(face3d._key_at(r, 133), -face3d._key_at(curve, 133), places=9)
        self.assertEqual(face3d.keys_resampled([(0, 1.0), (40, 3.0)], lambda v: v * 2), [(0, 2.0), (40, 6.0)], "straight keys keep their times")
        an = {"ticks": 300, "ik": {}, "bones": {"root_trans": {"pos": [curve, curve, curve]}, "l_handcontrol0": {"pos": [curve, curve, curve]}}}
        sc = face3d.scaled_anim(an, 0.9)
        self.assertEqual(sc["bones"]["root_trans"]["pos"][2].slopes, [(0.0, 0.01 * 0.9), (0.002 * 0.9, 0.0)])
        self.assertIs(sc["bones"]["root_trans"]["pos"][0], curve, "across the floor: untouched")
        self.assertTrue(sc["bones"]["l_handcontrol0"]["pos"][1].slopes, "a hand's reach forward: scaled, curve kept")
        self.assertFalse(getattr(sc["bones"]["l_handcontrol0"]["pos"][2], "slopes", None), "its height (only above the floor): sampled")
        pa = face3d.scaled_pair_anim(an, 0.9, 0.95)
        self.assertEqual([c.slopes[0][1] for c in pa["bones"]["root_trans"]["pos"]], [0.01 * 0.9, 0.01 * 0.9, 0.01 * 0.95])

    def test_joint_orientations_come_before_the_keyed_turn(self):
        # 7.72: a bone's cBoneDataExtension holds a joint orientation (the collarbones -14 degrees about x): an
        # animation's turn comes after it, so the game's standing pose leaves the collarbones at rest (no hunch)
        s7 = lambda t: bytes([len(t)]) + t
        q = (-math.sin(math.radians(7)), 0.0, 0.0, math.cos(math.radians(7)))
        ext = (s7(b"cBoneDataExtension") + struct.pack("<2I", 0xE9075BC5, 4) + s7(b"cExtension") + struct.pack("<2I", 0, 3)
               + struct.pack("<3I", 3, 0, 1) + struct.pack("<f", 0.7) + struct.pack("<4f", *q))
        self.assertEqual(tuple(round(c, 6) for c in face3d._bone_orient(ext, 0)), tuple(round(c, 6) for c in q))
        plain = ext[:-16] + struct.pack("<4f", 0, 0, 0, 1)
        self.assertIsNone(face3d._bone_orient(plain, 0), "an unturned one counts as none")
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        self.assertIsNone(sk["l_calf"]["orient"])
        sk["l_calf"]["orient"] = q
        an = face3d.read_anim(self._anim("auskel", [("l_calf", 3, [(0x10, [(0, 10.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.0)])])]))
        num = {n: b["bone"] for n, b in sk.items()}
        P = face3d.pose_skeleton(sk, an)
        want = face3d._qmul(face3d._qmul(face3d._qmul(sk["root_trans"]["q"], sk["l_thigh"]["q"]), q), face3d._euler_q(10, 0, 0))
        self.assertTrue(all(abs(abs(a) - abs(b)) < 1e-6 for a, b in zip(P[num["l_calf"]][0], want)), "orientation, then the 10 degrees")

    def test_a_leg_bends_to_reach_its_target(self):
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        # the hip lowered 10 cm: the foot stays on its target on the floor, the knee bends forwards (to the pole)
        an = face3d.read_anim(self._anim("auskel", [
            ("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.9)])]),
            ("l_foot_ikctr", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.05)]), (0x10, [(0, 0.05)])]),
            ("l_foot_ikpole", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.6)]), (0x10, [(0, 0.5)])])]))
        P = face3d.pose_skeleton(sk, an)
        foot, knee, hip = P[4][1], P[3][1], P[2][1]
        self.assertLess(math.dist(foot, (0.1, 0.05, 0.05)), 1e-6, "the foot on its target")
        self.assertAlmostEqual(math.dist(hip, knee), 0.5, places=6)
        self.assertAlmostEqual(math.dist(knee, foot), 0.45, places=6)
        self.assertGreater(knee[1], 0.05, "the knee towards its pole (forwards)")
        self.assertTrue(face3d.stance_reaches(sk, an, P))
        # out of reach (the hip lifted 30 cm): the leg straightens and the pose isn't offered
        far = face3d.read_anim(self._anim("auskel", [
            ("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 1.3)])]),
            ("l_foot_ikctr", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.05)])]),
            ("l_foot_ikpole", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.5)]), (0x10, [(0, 0.5)])])]))
        self.assertFalse(face3d.stance_reaches(sk, far, face3d.pose_skeleton(sk, far)))
        # a limb the animation gives no target keeps its own keys (here its rest): the leg hangs straight down
        free = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 1.0)])])]))
        self.assertLess(math.dist(face3d.pose_skeleton(sk, free)[4][1], (0.1, 0.0, 0.05)), 1e-6)

    def test_a_mesh_follows_the_pose_and_nothing_changes_without_one(self):
        class M:
            v = [(0.1, 0.0, 0.5), (0.1, 0.0, 1.0)]
            n = [(0.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
            # bind pose: the mesh into each bone's space, (q, t) per bone number (here bones 0 and 3)
            _g = {"joints": [((0, 0, 0, 1), (0, 0, 0))] * 3 + [((1, 0, 0, 0), (-0.1, 0.0, 0.5))]}
        from unittest import mock
        weights = [[(3, 1.0)], [(0, 1.0)]]
        with mock.patch.object(face3d, "skin", lambda m: (weights, None)):
            same = {0: ((0, 0, 0, 1), [0, 0, 0]), 3: ((1, 0, 0, 0), [0.1, 0.0, 0.5])}   # bones where the bind pose has them
            V, N = face3d.pose_mesh(M, M.v, M.n, same)
            self.assertTrue(all(math.dist(a, b) < 1e-9 for a, b in zip(V, M.v)), "the rest pose moves nothing")
            moved = dict(same); moved[3] = ((1, 0, 0, 0), [0.1, 0.2, 0.5])   # the knee 20 cm forwards
            V, _ = face3d.pose_mesh(M, M.v, M.n, moved)
            self.assertLess(math.dist(V[0], (0.1, 0.2, 0.5)), 1e-9)
            self.assertEqual(V[1], [0.1, 0.0, 1.0], "a point on another bone stays")
            # a body pose goes where a head pose goes: turn_head hands it on
            self.assertEqual(face3d.turn_head(M, M.v, M.n, face3d.BodyPose(moved, "k"))[0], V)
        self.assertEqual(repr(face3d.BodyPose({}, "a-pose/3/None")), "BodyPose(a-pose/3/None)")

    def test_body_poses_only_in_whole_body(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            p._turns = p._head_turns = {6: (5.0, 0.0, 0.0)}
            p._whole = False
            self.assertIs(p._pose_turns(3, "f", {}), p._turns, "without Whole body: exactly as always")
            sk = face3d.read_skeleton(self._skeleton(self.LEG))
            stand = self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.95)])]),
                                          ("l_foot_ikctr", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.05)])]),
                                          ("l_foot_ikpole", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.5)]), (0x10, [(0, 0.5)])])])
            res = {"auskel_cres": sk, "a-pose-neutral-stand-cas_anim": face3d.read_anim(stand)}
            p._body_res = lambda name, reader: res.get(name)
            p._whole, p._stance_key = True, "photo4"   # not to be had here: Standing instead, and said so
            info = {}
            pose = p._pose_turns(3, "f", info)
            self.assertIsInstance(pose, face3d.BodyPose)
            self.assertEqual(info, {"stance": "stand", "stances": ["stand"], "anims": [], "_who": (3, "f")})
            self.assertIn("a-pose-neutral-stand-cas_anim", repr(pose))
            self.assertIsNone(p._stance(0, "f", "stand"), "no toddler skeleton here: no body pose")
            self.assertEqual(p.stances(0, "f"), [])

    def test_animations_checked_and_sent_frame_by_frame(self):
        # 7.71: the game's animations, played in the bigger view: offered only if the feet stay on their targets all
        # the way through, the Sim stays in place and neither hand uses its second target; sent as every bone's
        # place for every frame (30 a second)
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        hip = lambda keys: ("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x11, keys)])
        foot = ("l_foot_ikctr", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.05)])])
        pole = ("l_foot_ikpole", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.5)]), (0x10, [(0, 0.5)])])
        bob = face3d.read_anim(self._anim("auskel", [hip([(0, 0.95), (500, 0.85), (1000, 0.95)]), foot, pole], ticks=1000))
        self.assertTrue(face3d.anim_plays(sk, bob), "bobbing at the knees: the foot stays put")
        fr = face3d.anim_frames(sk, bob)
        self.assertEqual((fr["fps"], fr["frames"], fr["bones"]), (30, 30, [0, 1, 2, 3, 4]))
        data = struct.unpack("<%df" % (30 * 5 * 7), base64.b64decode(fr["data"]))
        hips = [data[7 * (f * 5 + 1) + 6] for f in (0, 15)]
        self.assertAlmostEqual(hips[0], 0.95, places=5)
        self.assertAlmostEqual(hips[1], 0.85, places=5)
        feet = [data[7 * (f * 5 + 4) + 4:7 * (f * 5 + 4) + 7] for f in (0, 15)]
        self.assertTrue(all(math.dist(f, (0.1, 0.0, 0.05)) < 1e-5 for f in feet), "the foot on its target in every frame")
        jump = face3d.read_anim(self._anim("auskel", [hip([(0, 0.95), (500, 1.4), (1000, 0.95)]), foot, pole], ticks=1000))
        self.assertFalse(face3d.anim_plays(sk, jump), "a foot leaving its target isn't played")
        held = face3d.read_anim(self._anim("auskel", [hip([(0, 0.95), (1000, 0.95)]), foot, pole], ticks=1000,
                                           ik=[("l_handcontrol1_a", [(0, 1.0)])]))
        self.assertFalse(face3d.anim_plays(sk, held), "a hand on its second target isn't played")
        # an adult animation on a teen: its hip's height scaled to the teen's (0.72: heights only, as the game does)
        teen = dict(sk, root_trans=dict(sk["root_trans"], t=(0.0, 0.0, 0.9)))
        adult = {"auskel": sk}
        self.assertEqual(face3d.anim_scale(bob, teen, adult.get, "auskel"), 1.0, "its own skeleton")
        self.assertAlmostEqual(face3d.anim_scale(bob, teen, adult.get, "tuskel"), 0.9, places=6)
        self.assertIsNone(face3d.anim_scale(bob, teen, {}.get, "tuskel"), "the animation's skeleton isn't to be had")
        # (Studio 1.01) divided by the stretch the clip was made at, as the game's f = stretch / ref: a teen-made
        # clip (ref 0.94, on the adults' skeleton) plays at its own size on a teen, and 1/0.94 on an adult
        self.assertEqual(bob["ref"], 1.0, "a header without a usable stretch counts as 1")
        made_teen = dict(bob, ref=0.94)
        teen94 = dict(sk, root_trans=dict(sk["root_trans"], t=(0.0, 0.0, sk["root_trans"]["t"][2] * 0.94)))
        self.assertAlmostEqual(face3d.anim_scale(made_teen, teen94, adult.get, "tuskel"), 1.0, places=6)
        self.assertAlmostEqual(face3d.anim_scale(made_teen, sk, adult.get, "auskel"), 1 / 0.94, places=6)
        small = face3d.scaled_anim(bob, 0.5)
        self.assertAlmostEqual(small["bones"]["root_trans"]["pos"][2][0][1], 0.475, places=6)
        self.assertAlmostEqual(small["bones"]["l_foot_ikctr"]["pos"][0][0][1], 0.1, places=6, msg="(0.72) feet land where the game puts them")
        self.assertIs(face3d.scaled_anim(bob, 1.0), bob)
        self.assertEqual(face3d.anim_names(["{a}-cheer-{s}"], 2, "f"), ["t-cheer-f_anim", "a-cheer-f_anim"], "teens: theirs, then the adults'")
        self.assertEqual(face3d.anim_names(["{a}-cheer-{s}"], 1, "m"), ["c-cheer-m_anim"])

    def test_meshes_sent_with_their_bone_data_for_one_face(self):
        from unittest import mock

        class M:
            _g = {"joints": [((0, 0, 0, 1), (0.0, 0.0, 0.0)), ((0, 0, 0, 1), (1.0, 2.0, 3.0))]}
        weights = [[(1, 0.2), (0, 0.6)], [(1, 1.0)], []]
        with mock.patch.object(face3d, "skin", lambda m: (weights, None)):
            got = face3d.skin_json(M)
            self.assertEqual(list(base64.b64decode(got["idx"])), [0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0], "heaviest first, 4 a point")
            w = struct.unpack("<12f", base64.b64decode(got["w"]))
            self.assertAlmostEqual(w[0], 0.75, places=6)
            self.assertAlmostEqual(w[1], 0.25, places=6)
            self.assertEqual(w[4:8], (1.0, 0.0, 0.0, 0.0))
            self.assertEqual(struct.unpack("<14f", base64.b64decode(got["joints"]))[7:], (0, 0, 0, 1, 1.0, 2.0, 3.0))
            self.assertEqual(list(base64.b64decode(face3d.skin_json(M, [1])["idx"])), [1, 0, 0, 0], "only the points kept")
        with mock.patch.object(face3d, "skin", lambda m: None):
            self.assertIsNone(face3d.skin_json(M))
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            p._anim_key = "cheer"
            p.anim_for = lambda e: {"anim": {"frames": 2}} if e.get("_who") else {}
            out = {"parents": [{"_who": (3, "f")}, {"_who": (3, "m")}], "stages": [{"_who": (0, "f")}, {"_who": (1, "f")}],
                   "twin": {"stages": [{"_who": (0, "m")}]}}
            got = p.with_anim(out, "k1")
            self.assertEqual(got["parents"], [None, None])
            self.assertEqual(got["stages"], [None, {"anim": {"frames": 2}}], "that face only, with its frames, without notes")
            self.assertEqual(got["twin"]["stages"], [None])
            with self.assertRaises(ValueError):
                p.with_anim({"stages": []}, "x9")

    def test_the_photo_studio_gets_a_skeleton_in_its_start_pose(self):
        # 7.73: the photo studio poses a Sim itself: its skeleton in the body pose's start (each bone's turn and place
        # to its parent), parents first
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        an = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 0.9)])]),
                                                    ("l_foot_ikctr", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.05)]), (0x10, [(0, 0.05)])]),
                                                    ("l_foot_ikpole", 4, [(0x10, [(0, 0.1)]), (0x10, [(0, 0.6)]), (0x10, [(0, 0.5)])])]))
        local = {}
        P = face3d.pose_skeleton(sk, an, 0, None, local)
        rows = face3d.studio_json(sk, local)
        names = [r[0] for r in rows]
        self.assertTrue(all(r[1] < i for i, r in enumerate(rows)), "parents before their children")
        self.assertEqual(rows[names.index("l_calf")][1], names.index("l_thigh"))
        self.assertEqual(rows[names.index("l_foot_ikpole")][2], -1, "a helper node has no bone number")
        self.assertEqual(rows[names.index("root_trans")][7:], [0.0, 0.0, 0.9])
        # the page's own walk down the skeleton puts the foot where the pose did
        W = {}
        for r in rows:
            q, t = tuple(r[3:7]), r[7:10]
            if r[1] < 0:
                W[r[0]] = (q, t)
            else:
                pq, pt = W[rows[r[1]][0]]
                W[r[0]] = (face3d._qmul(pq, q), [a + b for a, b in zip(pt, face3d._qrot(pq, t))])
        self.assertLess(math.dist(W["l_foot"][1], P[4][1]), 1e-5)
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            pose = face3d.BodyPose(P, "k")
            pose.made = (sk, an, 0.0)
            p._stance = lambda age, sex, key, partner=None: pose if key == "stand" else None
            self.assertEqual(p.studio_for({"_who": (3, "f")})["studio"], rows, "Standing when the pose asked for isn't to be had")
            self.assertEqual(p.studio_for({}), {})
            # (Studio 1.04, part D) a child or toddler gets the furniture poses the game has for their age, not pairs
            p._stance = lambda age, sex, key, partner=None: pose if key in ("stand", "o-sit", "o-relax") else None
            got = p.studio_for({"_who": (1, "m")})
            self.assertEqual([k for k, *_ in got["object_poses"]], ["o-sit", "o-relax"])
            self.assertNotIn("pairs", got)
            self.assertEqual([k for k, *_ in p.studio_for({"_who": (0, "f")})["object_poses"]], ["o-sit", "o-relax"])
            # 8.38: kept on disk, so the next start doesn't play every animation through again; made again when the
            # game's package changes; and left out for a Sim only looked at
            pkg = os.path.join(d, "Sims03.package")
            with open(pkg, "wb") as f:
                f.write(b"x")

            def fresh():
                p = face3d.Planner(d)
                p.install.idx, p._bfiles, asked, seen = {"pkgs": [pkg]}, {"x_anim": (pkg, 0, 1, 0)}, [], []
                p.job = {"pct": 60, "text": "Making the face"}

                def stance(age, sex, key, partner=None):
                    asked.append(key)
                    seen.append(p.job["pct"])
                    return pose if key in ("stand", "o-sit") else None
                p._stance, p._anim = stance, lambda *a: None
                return p, asked, seen
            p, asked, seen = fresh()
            first = p.studio_for({"_who": (3, "f")})
            self.assertEqual([k for k, *_ in first["object_poses"]], ["o-sit"])
            self.assertTrue(seen == sorted(seen) and seen[0] == 60 and 90 < seen[-1] < 100, "how far it has got: %s" % seen)
            self.assertEqual(p.job, {"pct": 99, "text": "Making the face"}, "the work it's part of goes on from there")
            p, asked, _ = fresh()
            self.assertEqual(json.loads(json.dumps(p.studio_for({"_who": (3, "f")}))), json.loads(json.dumps(first)))
            self.assertEqual(asked, ["stand"], "read back, not worked out again")
            with open(pkg, "ab") as f:
                f.write(b"y")
            p, asked, _ = fresh()
            p.studio_for({"_who": (3, "f")})
            self.assertGreater(len(asked), 1, "the game's file changed: worked out again")
            p, asked, _ = fresh()
            p._no_lists = True
            self.assertEqual((list(p.studio_for({"_who": (3, "f")})), asked), (["studio"], ["stand"]))

    def test_whole_body_adds_a_bottom_and_keeps_everything_else(self):
        # 7.68: the bigger view's Whole body. Bottoms (catalog outfit 16) are in the index but never picked as an
        # outfit; a top gets its own saved bottom, or one picked by the top itself (no dice, so the children and
        # outfits picked don't change); nothing is cut off; without Whole body, nothing changes at all.
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            p.install.idx = {"outfits": {
                "a:1": ["aftopshirt_blue", 0, 8, 1, 7, 4, 0, 1, 2],
                "a:2": ["afbottomjeans_blue", 0, 8, 1, 7, 16, 0, 1, 2],
                "a:3": ["afbottomskirt_red", 0, 8, 1, 7, 16, 0, 1, 2],
                "a:4": ["afbottomgown_black", 0, 8, 1, 32, 16, 0, 1, 2],      # formal only
                "a:5": ["afbottomnpcthing_red", 0, 8, 1, 7, 16, 1, 1, 2],     # hidden from Create-a-Sim
                "a:6": ["afbodydress_green", 0, 8, 1, 7, 8, 0, 1, 2]}}
            self.assertEqual(p.outfit_choices(3, "f", "everyday"), ["a:6", "a:1"], "bottoms are never an outfit of their own")
            self.assertEqual(p.bottom_for("a:1", 3, "f"), "a:2", "one in the top's colour (blue), everyday like the top")
            self.assertEqual(p.bottom_for("a:1", 3, "f"), p.bottom_for("a:1", 3, "f"), "the same every time")
            self.assertIsNone(p.bottom_for("a:1", 3, "m"), "no men's bottoms here")
            asked = []

            def made(v, key, cut, turns=None, head=None, shape=None):   # (0.72: shape, a fat or pregnant body)
                asked.append((key, cut))
                return [({"pos": key}, "tex-" + key, False)]
            p._body_mesh = made
            p._layers = lambda names, size=0: list(names)

            class Head:
                v = [(0, 0, 1.5), (0, 0, 1.75)]
            plain = p.body("a:1", 3, "f", 2, Head())
            self.assertEqual(([x["tex"] for x in plain["parts"]], asked[-1][1] > 1), ([["tex-a:1"]], True),
                             "without Whole body: the top alone, from the chest up, as before")
            self.assertNotIn("whole", plain)
            p._whole = True
            full = p.body("a:1", 3, "f", 2, Head(), bottom="a:3")
            self.assertEqual([x["tex"] for x in full["parts"]], [["tex-a:1"], ["tex-a:3"]], "their own bottom")
            self.assertEqual((full["whole"], full["bottom"], full["own_bottom"]), (True, "afbottomskirt_red", True))
            self.assertTrue(all(cut < -1e8 for k, cut in asked[1:]), "nothing cut off")
            picked = p.body("a:1", 3, "f", 2, Head())
            self.assertEqual(picked["bottom"], p.install.idx["outfits"][p.bottom_for("a:1", 3, "f")][0])
            self.assertFalse(picked["own_bottom"])
            self.assertNotIn("bottom", p.body("a:6", 3, "f", 2, Head()), "a whole outfit needs no bottom")
            self.assertNotIn("keys", full, "which parts they are: for the Studio only")
            p._studio = True
            both = p.body("a:1", 3, "f", 2, Head(), bottom="a:3")
            self.assertEqual((both["keys"], both["part"]), (["a:1", "a:3"], 4))
            self.assertEqual(p.body("a:6", 3, "f", 2, Head())["keys"], ["a:6", ""])
            p._studio = False

    def test_neck_ring_stays_put(self):
        class Head:   # a tube: an open ring at the bottom (z 0) and one at the top (z 1)
            v = [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (1, 0, 1), (0, 1, 1), (-1, 0, 1)]
            t = [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)]   # closed all round
        h = Head()
        V = face3d.place(h, [(0.5, 0, 0)] * 6)
        self.assertEqual(V[:3], [[1, 0, 0], [0, 1, 0], [-1, 0, 0]], "the ring at the bottom of the neck doesn't move")
        self.assertEqual(V[3], [1.5, 0, 1])

    def test_hair_solid_base_first(self):
        self.assertTrue(face3d.solid_group("hair") and face3d.solid_group("noblend"))
        self.assertFalse(any(face3d.solid_group(n) for n in ("alpha5", "hair_alpha3", "hairalpha11", "bangs_l1")))
        m = face3d.Mesh(gmdc_bytes([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]))
        m.groups, m.group_sizes, m.t, m.n = ["alpha5", "hair"], [1, 1], [(0, 1, 2), (2, 1, 0)], []
        j = face3d.hair_json(m)
        self.assertEqual(j["solid"], 3)
        import base64
        self.assertEqual(struct.unpack("<6H", base64.b64decode(j["tri"])), (2, 1, 0, 0, 1, 2), "the solid base comes first")
        self.assertEqual(j["more"], [], "one texture: no other pieces")

    def test_hair_groups_follow_their_own_materials(self):
        # the game's materials say how a group is drawn, whatever its name: a hat has its own texture and is solid
        m = face3d.Mesh(gmdc_bytes([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]))
        m.groups, m.group_sizes, m.n = ["hair", "hat", "hair_alpha3", "odd"], [1, 1, 1, 1], []
        m.t = [(0, 1, 2), (1, 2, 0), (2, 0, 1), (0, 2, 1)]
        mats = {"hair": ("afhair-red", False), "hat": ("afhair-hat", False), "hair_alpha3": ("afhair-red", True),
                "odd": ("afhair-red", True)}
        import base64
        j = face3d.hair_json(m, None, mats, "afhair-red")
        self.assertEqual(j["solid"], 3)
        self.assertEqual(len(j["layers"]), 2, "a group named like a base but with a blending material is a layer")
        self.assertEqual(struct.unpack("<3H", base64.b64decode(j["tri"])[:6]), (0, 1, 2))
        self.assertEqual([t for t, _ in j["more"]], ["afhair-hat"])
        hat = j["more"][0][1]
        self.assertEqual((hat["solid"], hat["layers"]), (3, []))
        self.assertEqual(struct.unpack("<3H", base64.b64decode(hat["tri"])), (1, 2, 0))
        self.assertTrue(face3d._txmt_blended(b"..stdMatAlphaBlendMode\x05blend.."))
        self.assertFalse(face3d._txmt_blended(b"..stdMatAlphaBlendMode\x04none.."))
        self.assertFalse(face3d._txmt_blended(b"no such property"))

    def test_hair_materials_drawn_the_games_way(self):
        # Materials.package: a "SimSkin" base has the bare scalp painted under it; a plain "StandardMaterial"
        # isn't dimmed like the Sim materials (0.5 of the light, not 0.4) and is culled unless it says "none"
        def mat(kind, cull=b""):
            return (b"cSGResource" + bytes(8) + b"\x04name\x04desc" + bytes([len(kind)]) + kind
                    + (b"stdMatCullMode" + bytes([len(cull)]) + cull if cull else b""))
        self.assertEqual([face3d._txmt_kind(mat(k)) for k in (b"SimSkin", b"SimStandardMaterial", b"StandardMaterial")],
                         ["skin", "", "plain"])
        self.assertEqual(face3d._txmt_kind(mat(b"StandardMaterial", b"none")), "plain-both")
        self.assertEqual(face3d._txmt_kind(b"no header"), "")
        m = face3d.Mesh(gmdc_bytes([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]))
        m.groups, m.group_sizes, m.n = ["hair", "hair_alpha3", "flower", "band"], [1, 1, 1, 1], []
        m.t = [(0, 1, 2), (1, 2, 0), (2, 0, 1), (0, 2, 1)]
        mats = {"hair": ("h", False, 0, False, "skin"), "hair_alpha3": ("h", True, 0, False, ""),
                "flower": ("h", False, 0, False, "plain"), "band": ("h", True, 0, False, "plain-both")}
        j = face3d.hair_json(m, None, mats, "h")
        self.assertEqual((j["solid"], j["layers"]), (0, [[0, 3]]), "the hair's own: its strands")
        self.assertNotIn("light", j)
        self.assertTrue(j["oneside"], "8.38: strands show only their side facing the camera, as in the game")
        more = {tuple(sorted(k for k in p if k in ("skin", "light", "oneside"))): (t, p) for t, p in j["more"]}
        self.assertEqual(sorted(more), [("light",), ("light", "oneside"), ("skin",)])
        t, base = more[("skin",)]
        self.assertEqual((t, base["solid"], base["layers"]), ("h", 3, []), "the base: solid, with the scalp under it")
        self.assertEqual(more[("light", "oneside")][1]["light"], 0.5)
        self.assertEqual(more[("light",)][1]["layers"], [[0, 3]], "drawn both sides, blended")
        self.assertEqual([p.get("skin", bool(p["layers"])) for _, p in j["more"]], [False, True, True], "the base is drawn last of the solid ones, just before all that's see-through")
        self.assertEqual([face3d.scalp_texture(a, s, 2) for a, s in ((0, "f"), (1, "f"), (2, "f"), (2, "m"), (3, "f"), (4, "m"))],
                         ["umhairbald-skin-s2", "umhairbald-skin-s2", "ufhairbald-skin-s2", "umhairbald-skin-s2",
                          "ufhairbald-skin-s2", "emhairbald-skin-s2"], "as the game's own bald hairstyles")

        # the page gets the scalp and the hair's texture for the base, to paint one over the other
        class P:
            _tid = staticmethod(face3d.Planner._tid)
            tex = type("T", (), {"raw": staticmethod(lambda name, size: None if "s9" in name else (4, 4, 4, bytes(8)))})()
            _hair_materials = staticmethod(lambda key: ("x_tslocator_gmdc", "h", mats))
            _mesh = staticmethod(lambda name: m)
            _png = staticmethod(lambda key, maker: maker())
        e = face3d.Planner._hair_entry(P(), "k", "style", scalp="umhairbald-skin-s2")
        self.assertIn(["h-umhairbald-skin-s2", "h-h"], [x["tex"] for x in e["more"]])
        self.assertFalse(any("skin" in x["mesh"] for x in e["more"]), "the mark isn't sent")
        e = face3d.Planner._hair_entry(P(), "k", "style", scalp="umhairbald-skin-s9")
        self.assertEqual(sorted(x["tex"] for x in e["more"]), ["h-h"] * 3, "no scalp to be had: the hair's own texture")

    def test_strands_with_a_texture_of_their_own_go_over_the_base(self):
        """(2402) They were drawn before the hair's base, which then painted bare scalp over them."""
        m = face3d.Mesh(gmdc_bytes([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]))

        def order(**groups):
            m.groups, m.group_sizes, m.n, m.t = list(groups), [1] * len(groups), [], [(0, 1, 2)] * len(groups)
            j = face3d.hair_json(m, None, {g: (t, blend, 0, False, kind) for g, (t, blend, kind) in groups.items()}, "h")
            say = lambda t, p: (t, "base" if p.get("skin") else "solid" if p["solid"] else len(p["layers"]))   # noqa: E731
            return ([say(*x) for x in j["more"] if not x[1].get("after")], j["solid"] // 3, len(j["layers"]), [say(*x) for x in j["more"] if x[1].get("after")])
        base, S, B = ("h", False, "skin"), False, True
        self.assertEqual(order(hair_alpha5=("x", B, ""), hair=base), ([("h", "base"), ("x", 1)], 0, 0, []), "a pale base from Downloads, its strands another picture")
        self.assertEqual(order(hair_alpha5=("x", B, ""), hair_alpha3=("h", B, ""), hair=base), ([("h", "base")], 0, 1, [("x", 1)]), "outer strands after the hair's own")
        self.assertEqual(order(hair=base, a17=("h", B, ""), a5=("h", B, ""), a3=("x", B, "")), ([("h", "base"), ("x", 1)], 0, 2, []), "inner ones before them")
        self.assertEqual(order(hair=base, a11=("h", B, ""), a7=("h", B, ""), a9=("x", B, ""), a5=("x", B, "")), ([("h", "base"), ("x", 1)], 0, 1, [("x", 1), ("h", 1)]), "turn and turn about")
        self.assertEqual(order(hair=("h", S, ""), a3=("x", B, ""), hat=("y", S, "")), ([("y", "solid")], 1, 0, [("x", 1)]), "never before a solid base of the hair's own")
        self.assertEqual(order(hair=("h", S, ""), a3=("h", B, ""), hat=("y", S, "")), ([("y", "solid")], 1, 1, []), "one texture: as it was")

    def test_hair_alpha_tests_follow_their_materials(self):
        # a solid group with an alpha test is cut out at its own value; a blended one keeps its test too
        m = face3d.Mesh(gmdc_bytes([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]))
        m.groups, m.group_sizes, m.n = ["hair", "ribbon", "alpha2", "alpha1"], [1, 1, 1, 1], []
        m.t = [(0, 1, 2), (1, 2, 0), (2, 0, 1), (0, 2, 1)]
        mats = {"hair": ("h", False, 0), "ribbon": ("h", False, 110), "alpha2": ("h", True, 0), "alpha1": ("h", True, 60)}
        j = face3d.hair_json(m, None, mats, "h")
        self.assertEqual(j["solid"], 3)
        self.assertEqual(j["tested"], [[3, 3, 110]])
        self.assertEqual(j["layers"], [[6, 3, 60], [9, 3]], "inner layer first, its test kept")
        self.assertNotIn("tested", face3d.hair_json(m, None, {"hair": ("h", False)}, "h"), "old two-part materials still work")
        # a beard's "sim hair" layers write depth; a group its shape doesn't draw is left out
        beard = face3d.hair_json(m, None, {"alpha2": ("h", True, 61, True), "alpha1": ("h", True, 61, True)}, "h",
                                 skip={"hair", "ribbon"})
        self.assertEqual((beard["solid"], beard["layers"]), (0, [[0, 3, 61, 1], [3, 3, 61, 1]]))
        self.assertEqual([face3d._txmt_clamped(b"..stdMatBaseTextureAddressingU" + bytes([len(t)]) + t) for t in (b"clamp", b"tile", b"")], [True, False, False])   # (2312)
        self.assertEqual([face3d._run_on(c, [(0, 0), (x, 1)]) for c, x in ((False, 1), (False, 1.2), (True, 1.2), (False, -0.5))], [{}, {"repeat": 1}, {}, {"repeat": 1}])
        txmt = lambda on, ref: b"..stdMatAlphaTestEnabled" + bytes([len(on)]) + on + b"..stdMatAlphaRefValue" + bytes([len(ref)]) + ref
        self.assertEqual(face3d._txmt_alpha_test(txmt(b"1", b"110")), 110)
        self.assertEqual(face3d._txmt_alpha_test(txmt(b"0", b"127")), 0, "the game's usual hair: no test")
        self.assertEqual(face3d._txmt_alpha_test(b"nothing"), 0)

    def test_custom_hair_found_and_drawn(self):
        # Custom hair as CC tools make it: a mesh package (shape, geometry node, mesh) and a recolour package
        # (catalog part, its reference list, materials, texture) in their own Downloads subfolders, group
        # 0x1C050000 and "##0x1c050000!" names. Before 7.65 a part was taken for hair only if it had a mesh group
        # called "hair" and a name under 32 letters (the name's length byte is then not a letter), so most custom
        # hair wasn't found and the game's own hairstyle was drawn in its place.
        import tempfile
        import helpers
        long_name = b"casie_afhair_nouk_longwavy_layered_black"   # 40 letters: its length byte is "("
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "Downloads")
            cc_mesh(os.path.join(dl, "Hair", "Mesh", "mine_MESH.package"), b"mine", [b"Base_Mesh"],
                    [(b"Base_Mesh", b"mine_black"), (b"Strands", b"mine_strands_black")])
            ref_list = [(0xE519C933, 0x9), (face3d.T_SHPE, 0x10), (face3d.T_TXMT, 0x31), (face3d.T_TXMT, 0x32)]
            helpers.package(os.path.join(dl, "Hair", "Recolours", "mine_black.package"), [
                # a long name, groups not called "hair", and overrides naming them
                (face3d.T_GZPS, CC, 0x20, cc_part(long_name, [(b"Base_Mesh", 2), (b"Strands", 3)]), False),
                (face3d.T_3IDR, CC, 0x20, cc_refs(ref_list), False),
                # no overrides at all: the shape's own materials say what each group uses
                (face3d.T_GZPS, CC, 0x21, cc_part(b"mine_nooverrides_black", []), False),
                (face3d.T_3IDR, CC, 0x21, cc_refs(ref_list), False),
                # not hair: a top whose mesh happens to have a group called "hair"
                (face3d.T_GZPS, CC, 0x22, cc_part(b"mine_top", [(b"hair", 2)], outfit=4), False),
                (face3d.T_3IDR, CC, 0x22, cc_refs(ref_list), False),
                (face3d.T_TXMT, CC, 0x31, cc_material(b"mine_black", b"mine-black", b"none", b"SimSkin"), False),
                (face3d.T_TXMT, CC, 0x32, cc_material(b"mine_strands_black", b"mine-black", b"blend"), False),
                (face3d.T_TXTR, CC, 0x33, cc_texture(b"mine-black"), True)])
            # another recolour without overrides, loaded later, whose materials have the same names as the first's
            # (as recolours of one mesh often do): each part keeps the materials its own list holds
            helpers.package(os.path.join(dl, "Hair", "Recolours", "mine_pink.package"), [
                (face3d.T_GZPS, CC, 0x40, cc_part(b"mine_nooverrides_pink", []), False),
                (face3d.T_3IDR, CC, 0x40, cc_refs([(0xE519C933, 0x9), (face3d.T_SHPE, 0x10), (face3d.T_TXMT, 0x41), (face3d.T_TXMT, 0x42)]), False),
                (face3d.T_TXMT, CC, 0x41, cc_material(b"mine_black", b"mine-pink", b"none", b"SimSkin"), False),
                (face3d.T_TXMT, CC, 0x42, cc_material(b"mine_strands_black", b"mine-pink", b"blend"), False),
                (face3d.T_TXTR, CC, 0x43, cc_texture(b"mine-pink"), True)])
            # one of the game's own packages: found as always, by a group called "hair" (its hats aren't added)
            game = helpers.package(os.path.join(tmp, "Skins.package"), [
                (face3d.T_GZPS, 0x2C17B74A, 1, cc_part(b"afhairlong_black", [(b"hair", 2)]), False),
                (face3d.T_GZPS, 0x2C17B74A, 2, cc_part(b"afhairhatpirate_black", [(b"hat", 2)]), False)])
            cc = face3d.Install._cc_packages(dl)
            self.assertEqual([os.path.basename(p) for p in cc], ["mine_MESH.package", "mine_black.package", "mine_pink.package"],
                             "subfolders read")
            jobs = [(game, False)] + [(p, True) for p in cc]
            idx = face3d._merge_index(face3d._scan_packages(jobs), [game] + cc, 1, "sig")
            gz = idx["gzps"]
            self.assertEqual(gz["1c050000:00000020"][0], long_name.decode(), "a long name, read by its own length")
            self.assertEqual(gz["1c050000:00000020"][4], [["base_mesh", 2], ["strands", 3]])
            self.assertEqual(gz["1c050000:00000021"][4], [], "no overrides: still hair")
            self.assertNotIn("1c050000:00000022", gz, "a top isn't hair because of a group's name")
            self.assertIn("2c17b74a:00000001", gz)
            self.assertNotIn("2c17b74a:00000002", gz, "the game's own parts are found as before")
            self.assertIn("mine_strands_black_txmt", idx["txmt"], "materials by name, for the shapes")
            self.assertEqual(face3d._shape_parts(cc_shape(b"mine", [(b"Base_Mesh", b"mine_black")])), [("base_mesh", "mine_black")])
            self.assertEqual(face3d._shape_parts(b"no shape here"), [])

            p = face3d.Planner(tmp)
            p.install.idx = idx
            for key, colour in (("1c050000:00000020", "black"), ("1c050000:00000021", "black"), ("1c050000:00000040", "pink")):
                mesh, tex, m = p._hair_materials(key)
                self.assertEqual((mesh, tex), ("mine_tslocator_gmdc", "1c050000:mine-" + colour), key)
                self.assertEqual(m, {"base_mesh": (tex, False, 0, False, "skin"), "strands": (tex, True, 0, False, "")},
                                 "its own texture, the base solid with the scalp under it, the strands blended")
                e = p._hair_entry(key, gz[key][0], own=True)
                self.assertTrue(e and e["own"], key)
                self.assertEqual(len(e["more"]), 1, "the base is drawn (it's the only group in this mesh)")
                self.assertTrue(p.pngs[e["tex"]].startswith(b"S2TX"), "with its texture")

    def test_custom_clothes_use_their_shapes_materials(self):
        # a custom top with no overrides and two materials (a shirt with a jacket over it): each mesh group gets
        # the material its shape names (from the part's own list first), not the first material for all
        import tempfile
        import helpers
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "Downloads")
            cc_mesh(os.path.join(dl, "jacket_MESH.package"), b"jacket", [b"top", b"top2"],
                    [(b"top", b"jacket_shirt"), (b"top2", b"jacket_coat")])
            helpers.package(os.path.join(dl, "jacket_red.package"), [
                (face3d.T_GZPS, CC, 0x20, cc_part(b"afbodyjacket_red", [], outfit=8), False),
                (face3d.T_3IDR, CC, 0x20, cc_refs([(0xE519C933, 0x9), (face3d.T_SHPE, 0x10), (face3d.T_TXMT, 0x31), (face3d.T_TXMT, 0x32)]), False),
                (face3d.T_TXMT, CC, 0x31, cc_material(b"jacket_shirt", b"jacket-shirt-red", b"none", b"SimSkin"), False),
                (face3d.T_TXMT, CC, 0x32, cc_material(b"jacket_coat", b"jacket-coat-red", b"none"), False),
                (face3d.T_TXTR, CC, 0x33, cc_texture(b"jacket-shirt-red"), True),
                (face3d.T_TXTR, CC, 0x34, cc_texture(b"jacket-coat-red"), True)])
            cc = face3d.Install._cc_packages(dl)
            idx = face3d._merge_index(face3d._scan_packages([(x, True) for x in cc]), cc, 0, "sig")
            p = face3d.Planner(tmp)
            p.install.idx = idx
            key = "1c050000:00000020"
            parts = p._body_mesh(idx["outfits"][key], key, -1e9)
            self.assertEqual(sorted((t, skin) for _, t, skin in parts),
                             [("1c050000:jacket-coat-red", False), ("1c050000:jacket-shirt-red", True)])

    def test_odd_custom_parts_dont_stop_the_index_or_the_lists(self):
        """(audit 20 Dec) an outfit part whose numbers are text (numoverrides "abc", age "8") stopped the whole 3D index
        (int() raised) or the clothes lists (a string where a number was looked for); a part list whose count says
        0xFFFFFFFF was walked for minutes on every request."""
        import tempfile
        import helpers
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "Downloads")
            odd = (b"\xe0\x50\xe7\xcb\x02\x00" + cc_prop("s", b"age", b"8") + cc_prop("u", b"gender", 1)
                   + cc_prop("s", b"name", b"afbodyodd_red") + cc_prop("s", b"type", b"skin") + cc_prop("u", b"outfit", 8)
                   + cc_prop("s", b"category", b"x") + cc_prop("s", b"numoverrides", b"abc"))
            helpers.package(os.path.join(dl, "odd.package"), [(face3d.T_GZPS, CC, 0x20, odd, False)])
            cc = face3d.Install._cc_packages(dl)
            idx = face3d._merge_index(face3d._scan_packages([(x, True) for x in cc]), cc, 0, "sig")
            entry = idx["outfits"]["1c050000:00000020"]
            self.assertEqual(entry[2:5], [8, 1, 0], "every number a number")
            p = face3d.Planner(tmp)
            p.install.idx = idx
            self.assertEqual(p.outfit_choices(3, "f", "everyday"), [])
        refs = face3d._idr_refs(struct.pack("<3I", 0, 0, 0xFFFFFFFF) + struct.pack("<4I", 1, 2, 3, 4))
        self.assertEqual(refs, [(1, 2, 3, 4)])

    def test_a_bottom_gone_from_the_index_isnt_picked(self):
        """(audit 20 Dec) the bottoms picked for a top were kept past a new index, so one set aside since was still
        given to the whole body and to a saved Sim."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            first = {"outfits": {"a:1": ["aftopshirt_blue", 0, 8, 1, 7, 4, 0, 1, 2], "a:2": ["afbottomjeans_blue", 0, 8, 1, 7, 16, 0, 1, 2],
                                 "a:3": ["afbottomskirt_red", 0, 8, 1, 7, 16, 0, 1, 2]}}
            p.install.idx = first
            p._index_changed(first)
            self.assertEqual(p.bottom_for("a:1", 3, "f"), "a:2")
            later = {"outfits": {k: v for k, v in first["outfits"].items() if k != "a:2"}}
            p.install.idx = later
            p._index_changed(later)
            self.assertEqual(p.bottom_for("a:1", 3, "f"), "a:3")

    def test_custom_make_up_found_by_its_group(self):
        # make-up recolours often share one texture name and differ by the group code in front of it: the face
        # layer keeps the code, and the texture is looked up by group first (the game's names are as before)
        def layer(k, name):
            return b"\x0bbaseTexture%d" % k + bytes([len(name)]) + name
        d = layer(0, b"afface-s2") + layer(1, b"uuface-eye-dkblue") + layer(2, b"##0x5fec75bf!Blush~stdMatBaseTextureName")
        names = face3d.face_layers(d)
        self.assertEqual(names, ["afface-s2", "uuface-eye-dkblue", "##0x5fec75bf!blush~stdmatbasetexturename"])
        self.assertEqual(face3d.face_layers(layer(0, b"##0x1c050000!afface-s2") + layer(1, b"uuface-eye-green"))[0],
                         "##0x1c050000!afface-s2", "a skin in place of the game's: still a face")
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = face3d.Planner(tmp)
            p.install.idx = {"tex": {"blush~stdmatbasetexturename_txtr": [0, 0, 0, 0], "5fec75bf:blush~stdmatbasetexturename_txtr": [0, 0, 0, 0],
                                     "afface-s2_txtr": [0, 0, 0, 0], "uuface-eye-dkblue_txtr": [0, 0, 0, 0]}}
            asked = []
            p.tex = type("T", (), {"raw": staticmethod(lambda name, size: asked.append(name) or (4, 4, 4, bytes(8)))})()
            self.assertEqual(len(p._layers(names)), 3)
            self.assertEqual(asked, ["afface-s2", "uuface-eye-dkblue", "5fec75bf:blush~stdmatbasetexturename"])

    def test_own_hair_that_cant_be_drawn_is_said(self):
        # a Sim's saved hair that can't be drawn (custom hair missing from Downloads, or unreadable): the game's
        # hairstyle shown instead, and the page told, so it can say so beside the face
        from unittest import mock

        class Head:
            v, uv, t = [(0, 0, 0)], [(0, 0)], []

        class Fake(face3d.Planner):
            def __init__(self, drawable):
                self.install = type("I", (), {"idx": {"gzps": {"cc:1": ["mine_black"], "game:1": ["afhairlong_black"]}}})()
                self.model = type("M", (), {"head": staticmethod(lambda age, sex: Head())})()
                self.drawable, self.tried = drawable, []

            def _layers(self, names, size=0):
                return []

            def _keep_normals(self, rig, age, sex):
                return None

            def hair_plan(self, *a):
                return {3: ["afhairlong_black"]}

            def hair_names(self):
                return {"afhairlong_black": "game:1"}

            def _hair_entry(self, key, style, scalp=None, **extra):
                self.tried.append(key)
                return dict({"mesh": {}, "tex": "t", "more": []}, **extra) if key in self.drawable else None

            def outfit_choices(self, *a):
                return []
        P = {"sex": "f", "tex": None, "style": None, "file": None, "own": None, "fit": None,
             "outfits": {1: {1: "cc:1"}}, "outfits_by_age": {}}
        with mock.patch.object(face3d, "face_normals", lambda *a: [(0, 0, 1)]), \
                mock.patch.object(face3d, "turn_head", lambda h, V, N, t: (V, N)), \
                mock.patch.object(face3d, "face_morphs", lambda *a: None):
            f = Fake({"game:1"})
            e = f._parent_face(P, {"hair": ["Black"]}, 1)
            self.assertEqual(f.tried, ["cc:1", "game:1"], "their own first, then one of the game's")
            self.assertFalse(e["hair"]["own"])
            self.assertTrue(e["own_hair_missing"])
            e = Fake({"cc:1", "game:1"})._parent_face(P, {"hair": ["Black"]}, 1)
            self.assertTrue(e["hair"]["own"])
            self.assertNotIn("own_hair_missing", e)
            gone = dict(P, outfits={1: {1: "cc:2"}})   # a part no longer in Downloads
            self.assertTrue(Fake({"game:1"})._parent_face(gone, {"hair": ["Black"]}, 1)["own_hair_missing"])
            # (Phase 5, P16) only a part the game and Downloads don't have is "missing" (the page says so under the
            # face); one that's there but couldn't be drawn isn't. Their own outfit the same way.
            self.assertNotIn("missing_cc", e)
            self.assertNotIn("missing_cc", f._parent_face(P, {"hair": ["Black"]}, 1), "cc:1 is in Downloads, only not drawable")
            self.assertEqual(Fake({"game:1"})._parent_face(gone, {"hair": ["Black"]}, 1)["missing_cc"], ["hair"])
            dressed = dict(P, outfits={1: {1: "cc:2", 4: "cc:top"}})   # their own top, also gone from Downloads
            self.assertEqual(Fake({"game:1"})._parent_face(dressed, {"hair": ["Black"]}, 1)["missing_cc"], ["hair", "clothes"])

    def test_a_piece_is_drawn_with_the_shapes_its_graph_links(self):
        """(2424) The racing car bed's files hold two whole beds, and its graph links one: both were drawn, the other sticking
        out behind the headboard."""
        import ccscan
        own, left = "bedrace_bedsingle_shpe", "bedrace_root_rot_shpe"

        def graph(*names):
            links = [(0x1C0532FA,) + ccscan.name_key(n, face3d.T_SHPE)[1:] + (face3d.T_SHPE,) for n in names] + [(0x1C0532FA, 1, 2, face3d.T_TXMT)]
            return struct.pack("<2I", 0xFFFF0001, len(links)) + b"".join(struct.pack("<4I", *k) for k in links)

        def drawn(cres, shapes=(own, left, "bedrace_thumbnail_shpe", "bedracer_untagged0_shpe")):
            class Planner:
                _objects = lambda self: {"shpe": dict.fromkeys(shapes), "cres": dict.fromkeys(cres)}   # noqa: E731
                _obj_res = lambda self, kind, name: cres.get(name)   # noqa: E731
            return face3d.shapes_drawn(Planner(), "bedrace")
        self.assertEqual(drawn({"bedrace_cres": graph(own)}), [own])
        self.assertEqual(drawn({"bedrace_cres": graph(own), "bedrace_2_cres": graph(left)}), [own, left], "one from each of its graphs")
        self.assertEqual(drawn({"bedrace_cres": graph(own), "bedracer_cres": graph(left), "bedrace_thumbnail_cres": graph(left)}), [own],
                         "another piece's graph, or its picture's, doesn't count")
        both = [own, left]
        self.assertEqual(drawn({}), both, "no graph")
        self.assertEqual(drawn({"bedrace_cres": graph()}), both, "one that links no shape")
        self.assertEqual(drawn({"bedrace_cres": graph(own, "bedrace_renamed_shpe")}), both, "a linked shape its name doesn't give: nothing is left out")
        self.assertEqual(drawn({"bedrace_cres": graph(own)[:-5]}), both, "a cut-off graph")

    def test_other_outfits_shows_another_one_each_time(self):
        """(plan 254) The Sim's saved outfit always came first, so Other outfits changed nothing."""
        from unittest import mock

        class Head:
            v, uv, t = [(0, 0, 0)], [(0, 0)], []

        class Fake(face3d.Planner):
            CHOICES = {"everyday": ["day1", "day2", "mine"], "formal": ["ball1"], "outerwear": []}

            def __init__(self):
                self.install = type("I", (), {"idx": {"gzps": {}, "outfits": {}}, "ready": lambda self, d: None})()
                self.model = type("M", (), {"head": staticmethod(lambda age, sex: Head())})()

            def rig(self, game):
                return {}, ""

            def parent(self, *a, **k):
                return {"sex": "f", "tex": None, "style": None, "file": None, "own": None, "fit": None,
                        "outfits": {1: {8: "mine"}, 8: {8: "swim"}, 16: {8: "mine"}}, "outfits_by_age": {}}

            def body(self, okey, *a, **k):
                return {"key": okey} if okey else None

            def outfit_choices(self, age, sex, cat):
                return self.CHOICES.get(cat, [])

            def hair_plan(self, *a):
                return {}

            def portrait(self, game):
                return None

            _layers = lambda self, names, size=0: []   # noqa: E731
            _keep_normals = lambda self, rig, age, sex: None   # noqa: E731
            head_poses = expressions = lambda self: {}   # noqa: E731
        first = 1_000_000_000   # (faces.js nextOutfit: the first press, then one more each time)
        with mock.patch.object(face3d, "face_normals", lambda *a: [(0, 0, 1)]), \
                mock.patch.object(face3d, "turn_head", lambda h, V, N, t: (V, N)), \
                mock.patch.object(face3d, "face_morphs", lambda *a: None), \
                mock.patch.object(face3d.discovery, "downloads_of", lambda g: None):
            def wears(kind, oseed):
                f = Fake().sim_face(os.path.join("g", "n", "h", "c", "x.package"), {}, kind, oseed)["face"]
                return f["body"]["key"], f["body"]["own"], f.get("outfit_note")
            self.assertEqual(wears("everyday", 0), ("mine", True, None))
            got = [wears("everyday", first + n) for n in range(4)]
            self.assertEqual(sorted(g[0] for g in got[:2]), ["day1", "day2"], "each of the game's in turn")
            self.assertEqual(got[2:], [("mine", True, None), got[0]], "then their own, then round again")
            self.assertEqual(wears("everyday", 1234), ("mine", True, None), "a scene kept by an older version stays as it was")
            self.assertEqual(wears("formal", 0), ("mine", True, "everyday"), "nothing formal saved is said")
            self.assertEqual(wears("formal", first), ("ball1", False, None))
            self.assertEqual(wears("swimwear", 0), ("swim", True, None))
            self.assertEqual(wears("pyjamas", 0), ("mine", True, "same"), "nor does it look as if nothing happened")
            self.assertEqual(wears("outerwear", first), ("mine", True, "no others"), "and so is a kind the game has none of")

    def test_index_joined_in_the_games_load_order(self):
        def found(mesh_off, hair, idr=None):
            return {"gmdc": {"head": [0, mesh_off, 5, 0]}, "tex": {}, "gzps": {"g:1": [hair, 0, "", 1]}, "tgi": {},
                    "idr": idr or {}, "outfits": {}, "ti": {}}
        pkgs = ["ep1.package", "ep2.package", "Downloads/a.package", "Downloads/b.package"]
        f = {"ep1.package": found(10, "hair_ep1", {"g:1": [0, 1, 2, 0]}), "ep2.package": found(20, "hair_ep2"),
             "Downloads/a.package": found(30, "hair_cc_a"), "Downloads/b.package": {}}
        idx = face3d._merge_index(f, pkgs, 2, "sig")
        self.assertEqual(idx["gmdc"]["head"], [2, 30, 5, 0], "custom content replaces the game's own (as the game loads it last)")
        self.assertEqual(idx["gzps"]["g:1"], ["hair_cc_a", 2, "", 1], "and the package number is filled in")
        self.assertEqual(idx["idr"], {"0:g:1": [0, 1, 2, 0]}, "part lists are kept per package")
        game_only = face3d._merge_index(f, pkgs[:2], 2, "sig")
        self.assertEqual(game_only["gmdc"]["head"], [0, 10, 5, 0], "among the game's packages, the first wins for meshes")
        self.assertEqual(game_only["gzps"]["g:1"][0], "hair_ep2", "and the last for catalog parts")

    def test_only_new_or_changed_packages_are_read_again(self):
        import tempfile, time
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            files = []
            for name in ("game1.package", "game2.package", os.path.join("Downloads", "cc1.package")):
                p = os.path.join(d, name); os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "wb").write(b"DBPF"); files.append(p)
            read = []
            def scan(jobs, owner=None, total=None):
                read.extend(p for p, _ in jobs)
                return {p: {"gmdc": {}, "tex": {}, "gzps": {}, "tgi": {}, "idr": {}, "outfits": {}, "ti": {}} for p, _ in jobs}
            with mock.patch.object(face3d.Install, "_packages", lambda self: files[:2]), mock.patch.object(face3d, "_scan_packages", scan):
                face3d.Install(d).ready(os.path.join(d, "Downloads"))
                same = lambda ps: sorted(os.path.normcase(x) for x in ps)
                self.assertEqual(same(read), same(files), "the first time, everything")
                read.clear()
                face3d.Install(d).ready(os.path.join(d, "Downloads"))
                self.assertEqual(read, [], "nothing changed: nothing read")
                os.utime(files[2], (time.time() + 10, time.time() + 10))
                face3d.Install(d).ready(os.path.join(d, "Downloads"))
                self.assertEqual(same(read), same(files[2:]), "one custom content file changed: only it is read")

    def test_start_up_reading_uses_the_kept_downloads_folder(self):
        """7.88: the tracker's warm-up at start names no Downloads folder. The kept index (made with the game's
        Downloads) must still match, or every start read the game's 3D files again, and Studio said they weren't
        ready while it did."""
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            files = []
            for name in ("game1.package", os.path.join("Downloads", "cc1.package")):
                p = os.path.join(d, name); os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "wb").write(b"DBPF"); files.append(p)
            built = []
            def scan(jobs, owner=None, total=None):
                built.append(len(jobs))
                return {p: {"gmdc": {}, "tex": {}, "gzps": {}, "tgi": {}, "idr": {}, "outfits": {}, "ti": {}} for p, _ in jobs}
            with mock.patch.object(face3d.Install, "_packages", lambda self: files[:1]), mock.patch.object(face3d, "_scan_packages", scan):
                face3d.Install(d).ready(os.path.join(d, "Downloads"))
                was = os.path.getmtime(os.path.join(d, "face3d_index.json"))
                built.clear()
                warm = face3d.Install(d)
                idx = warm.ready()   # (the start-up warm-up: no folder named)
                self.assertEqual(built, [], "nothing read again")
                self.assertEqual(os.path.getmtime(os.path.join(d, "face3d_index.json")), was, "the kept index isn't rewritten")
                self.assertEqual(warm.downloads, os.path.normcase(os.path.abspath(os.path.join(d, "Downloads"))))
                self.assertIs(warm.ready(os.path.join(d, "Downloads")), idx, "and asking with the folder needs no new reading")
                import shutil
                shutil.rmtree(os.path.join(d, "Downloads"))
                self.assertIsNone(face3d.Install(d)._kept_folder(), "a Downloads folder that's gone isn't used")

    def test_studio_waits_for_the_3d_files(self):
        """7.88: a request made while the game's 3D files are read waits for them, instead of saying they aren't
        ready (a photo Sim made just after the tracker started)."""
        from unittest import mock
        import server
        states = iter([{"state": "building", "error": None}] * 3 + [{"state": "ready", "error": None}])
        fake = mock.Mock()
        fake._planner_start = lambda planner: next(states)
        with mock.patch.object(server.time, "sleep"):
            self.assertTrue(server.Handler._planner_ready(fake, object()))
        fake._planner_start = lambda planner: {"state": "cold", "error": "no game"}
        with mock.patch.object(server.time, "sleep"):
            self.assertFalse(server.Handler._planner_ready(fake, object()), "a failed reading doesn't wait for ever")

    def test_custom_content_names(self):
        self.assertEqual(face3d.bare("##0x1C050000!AfHairMine_TXTR"), "afhairmine_txtr")
        self.assertEqual(face3d.bare("afhairlong-black"), "afhairlong-black")
        self.assertEqual(face3d.Planner._tid("t", "afface-s1"), "t-afface-s1")
        tid = face3d.Planner._tid("h", "my hair! (pink)")
        import re
        self.assertTrue(re.fullmatch(r"[a-z0-9_\-]{1,160}", tid), tid)
        self.assertNotEqual(tid, face3d.Planner._tid("h", "my hair! (blue)"), "different names, different ids")

    def test_real_custom_content_quirks(self):
        # a shape's node names, read by their length byte: dots and a group prefix allowed, and a length byte
        # that looks like a letter ("y" = 121) or a letter inside that looks like a length are not taken in
        name = b"##0x1c050000!mesh.nouk.hair.longwavy.femallages-basehair-afhairfuzzylongcp_tslocator_gmnd"
        d = b"\x00\x01\x00\x00" + bytes([len(name)]) + name + b"\x00\x00"
        self.assertEqual(face3d._gmnd_names(d), ["mesh.nouk.hair.longwavy.femallages-basehair-afhairfuzzylongcp"])
        # (2402) a name of 128 letters or more: its length takes two bytes, and it was read from the last letters that looked like a length
        long = b"##0x1C050000![MartiniMYB]MESH.LunararcMoonlightHair3to2-AM-trapping3t2ep4gensoftspike-am-xms.flora.meshhair071-amhairrocker_tslocator_gmnd"
        size = bytes([len(long) & 127 | 128, len(long) >> 7])
        d = b"\x00\x01\x00\x00" + size + long + struct.pack("<I", 1) + b"\x04hair" + size + b"x" * len(long) + bytes(9)
        name = long.decode().lower()[13:]
        self.assertGreater(len(long), 127)
        self.assertEqual(face3d._gmnd_names(d), [name[:-len("_tslocator_gmnd")]])
        self.assertEqual(face3d._shape_parts(d), [("hair", "x" * len(long))])
        self.assertEqual(face3d._sgname(b"cSGResource" + bytes(8) + size + long), name)
        self.assertEqual(face3d._sgname(b"cSGResource" + bytes(8) + size + long[:50]), name[:50 - 13], "cut short: what there is of it")
        self.assertEqual(face3d._txmt_value(b"stdMatBaseTextureName" + size + long, "stdMatBaseTextureName"), long.decode())
        self.assertEqual(face3d._txmt_texture(b"stdMatBaseTextureName" + size + long), long.decode().lower())
        self.assertEqual(face3d._txmt_type(b"cSGResource" + bytes(8) + size + long + b"\x00\x07SimSkin"), "SimSkin")
        self.assertEqual(face3d._sgname(b"cSGResource" + bytes(8)), None)
        # a property whose value is a 36-character ID: its length byte is "$", not part of the name
        prop = b"\x18\xea\x8b\x0b" + struct.pack("<I", 9) + b"skincolor" + struct.pack("<I", 36) + b"3c745a49-47ce-1448-90ea-caa8e864e9bd"
        self.assertEqual(face3d.gz_props(prop), {"skincolor": "3c745a49-47ce-1448-90ea-caa8e864e9bd"})
        # a geometry node's link to its mesh, in both header layouts
        new = struct.pack("<2I", 0xFFFF0001, 1) + struct.pack("<4I", 0x1C050000, 0xFFC50C22, 0, face3d.T_GMDC)
        old = struct.pack("<I", 1) + struct.pack("<3I", 0x1C050000, 0xFFC50C22, face3d.T_GMDC)
        self.assertEqual(face3d._rcol_link(new, face3d.T_GMDC), (0x1C050000, 0xFFC50C22))
        self.assertEqual(face3d._rcol_link(old, face3d.T_GMDC), (0x1C050000, 0xFFC50C22))
        # recolours that all call their texture the same, told apart by group
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = face3d.Planner(tmp)
            p.install.idx = {"tex": {"top~stdmatbasetexturename_txtr": [0, 0, 0, 0], "5fec75bf:top~stdmatbasetexturename_txtr": [0, 0, 0, 0]}}
            self.assertEqual(p._texname("##0x5fec75bf!top~stdMatBaseTextureName"), "5fec75bf:top~stdmatbasetexturename")
            self.assertEqual(p._texname("##0x5f0abae9!top~stdMatBaseTextureName"), "top~stdmatbasetexturename", "no texture in that group: by name")
            self.assertEqual(p._texname("afhairlong-black"), "afhairlong-black")

    def test_damaged_packages_cant_claim_more_than_they_hold(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            def pkg(name, count, entries=b""):
                h = bytearray(96); h[:4] = b"DBPF"
                struct.pack_into("<2I", h, 4, 1, 1)   # version 1.1 (0.x and 1.0 always have 20-byte entries)
                struct.pack_into("<3I", h, 0x20, 7, count, 96); struct.pack_into("<I", h, 0x3C, 2)
                p = os.path.join(d, name); open(p, "wb").write(bytes(h) + entries); return p
            self.assertEqual(face3d._package_index(pkg("huge.package", 0xFFFFFFF0)), [], "an index bigger than the file")
            ents = struct.pack("<6I", face3d.T_GMDC, 0, 1, 0, 96, 48) + struct.pack("<6I", face3d.T_TXTR, 0, 2, 0, 10**9, 50)
            got = face3d._package_index(pkg("past_end.package", 2, ents))
            self.assertEqual([e[2] for e in got], [1], "an entry pointing past the end is left out")
            with self.assertRaises(ValueError):
                face3d.read_res(os.path.join(d, "past_end.package"), 10**6, 50, False)

    def test_scan_progress_counts_packages_not_bytes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for k in range(3):
                h = bytearray(96); h[:4] = b"DBPF"
                struct.pack_into("<3I", h, 0x20, 7, 0, 96); struct.pack_into("<I", h, 0x3C, 2)
                p = os.path.join(d, "p%d.package" % k); open(p, "wb").write(bytes(h)); paths.append(p)
            seen = []

            class Owner:
                def __setattr__(self, name, value):
                    seen.append(value)
            face3d._scan_packages([(p, False) for p in paths], Owner(), len(paths))
            self.assertEqual([round(x, 3) for x in seen], [0, 0.333, 0.667], "the bar follows packages read, not file sizes")

    def test_textures_kept_safely_across_threads(self):
        import threading
        tex = face3d.Textures(None)
        tex._load = lambda name, want: (1, 1, name.encode())
        errors = []

        def ask(start):
            try:
                for k in range(2000):
                    tex.rgba("t%d" % ((start + k) % 400))
            except Exception as e:  # noqa: BLE001
                errors.append(e)
        threads = [threading.Thread(target=ask, args=(k * 50,)) for k in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertLessEqual(len(tex.cache), 201)

    def test_an_animations_face_read_and_sent_frame_by_frame(self):
        # 7.74: an animation's "faceblends" channels move the face's blend shapes (a Sim cheers with its face too),
        # and the game's face animations are only these: read without any bones
        an = face3d.read_anim(self._anim("faceblends", [], ticks=1000,
                                         ik=[("l_ycorner", [(0, 0.0), (1000, 1.0)]), ("pinch", [(0, 0.0)])]))
        self.assertEqual(an["bones"], {})
        self.assertEqual(set(an["morphs"]), {"l_ycorner", "pinch"})
        m = face3d.morph_frames(an)
        self.assertEqual(m["names"], ["l_ycorner"], "a channel that never moves is left out")
        data = struct.unpack("<%df" % face3d.ANIM_FPS, base64.b64decode(m["data"]))
        # (Studio 1.04: evenly spaced keys come at the game's own times, 0 and 33 ms here, whatever the clip's length;
        # before, they were spread over it, at 0 and 500 ms)
        self.assertEqual((data[0], data[1], data[round(0.2 * face3d.ANIM_FPS)]), (0.0, 1.0, 1.0))
        self.assertIsNone(face3d.morph_frames({"ticks": 1000, "morphs": {}}))
        keys = [k for k, _, _ in face3d.FACE_ANIMS]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(re.fullmatch(r"[a-z\-]{1,30}", k) for k in keys), "keys fit the server's address")

    def test_two_sims_worked_out_together(self):
        # 7.78: a furniture pair is laid over its base pose (its own bones win), and pair_frames gives both halves
        base = {"bones": {"l_thigh": {"rot": "base"}, "l_calf": {"rot": "base"}}, "ik": {"x_a": 1}}
        mine = {"bones": {"l_calf": {"rot": "mine"}}, "ik": {}, "ticks": 1000}
        got = face3d.over_base(mine, base)
        self.assertEqual((got["bones"]["l_thigh"]["rot"], got["bones"]["l_calf"]["rot"], got["ik"]), ("base", "mine", {"x_a": 1}))
        self.assertIs(face3d.over_base(mine, None), mine)
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        an = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 1.0)])])], ticks=1000))
        out = face3d.pair_frames(sk, an, sk, an, 0.5)
        self.assertEqual(sorted(out), ["a", "b", "dist"])
        self.assertEqual((out["a"]["frames"], out["b"]["held"]), (30, {}), "30 frames a second; no held hands here")
        self.assertTrue(set(face3d.PAIR_BASES) <= set(face3d.PAIR_KEYS))
        # 7.80: where a held hand may go, for pairs the first reachable bone got wrong (a headlock round the head, a
        # pillow fight's left hand on the pillow in the Sim's own right hand)
        self.assertTrue(set(face3d.PAIR_ATTACH) <= set(face3d.PAIR_KEYS))
        for key, who in face3d.PAIR_ATTACH.items():
            self.assertTrue(set(who) <= {"a", "b"}, key)
            for bones in who.values():
                for hand in (bones.values() if isinstance(bones, dict) else [bones]):   # (each hand's, or both)
                    self.assertTrue(hand and all(b in face3d._ATTACH_TO or b.startswith("own:") for b in hand), key)
        self.assertEqual(face3d.PAIR_ATTACH["pillow"]["a"], ("own:r_hand",))
        # (Studio 1.04, part D) the pillow hangs from the Sim's hand grip in its own clip, named after the Sim's
        self.assertTrue(set(face3d.PAIR_OBJECTS) <= set(face3d.PAIR_KEYS))
        self.assertEqual(face3d.PAIR_OBJECTS["pillow"], ("r_hand_grip", "accessorypillow"))
        self.assertEqual([face3d.held_clip(n) for n in ("a2a-pillowfight-fighter-loop1", "c2c-pillowfight-fightee-loop1")],
                         ["o2a-pillowfight-fighter-loop1", "o2c-pillowfight-fightee-loop1"])
        osk = face3d.node_skeleton({"pillow": {"parent": None, "t": [0, 0, 0], "q": [0, 0, 0, 1]},
                                    "corner": {"parent": "pillow", "t": [-0.2, 0.03, 0], "q": [0, 0, 0, 1]}})
        W = {}
        face3d.pose_skeleton(osk, {"ticks": 1000, "bones": {}, "ik": {}}, 0.0, world_out=W)
        self.assertEqual([round(x, 6) for x in W["corner"][1]], [-0.2, 0.03, 0.0])
        self.assertEqual(face3d.pair_frames(sk, an, sk, an, 0.5, objects={"a": ("nothing", osk, an)})["a"]["held"], {},
                         "a held thing on a bone the Sim hasn't got is left out")

    def test_a_chair_clip_facing_backwards_is_turned_round(self):
        """(Studio 1.04, part D) the children's chair idles key a half turn on root_rot that the game doesn't draw (it
        seats a Sim along the slot): the pose is turned half round about the vertical through the root, its foot
        targets with it; a clip facing forwards is left as it is."""
        h = math.sqrt(0.5)
        sk = {"top": {"parent": None, "bone": None, "q": (0.0, 0.0, 0.0, 1.0), "t": [0.0, 0.0, 0.0], "orient": None},
              "root_trans": {"parent": "top", "bone": 0, "q": (0.0, h, h, 0.0), "t": [0.0, 0.0, 0.5], "orient": None},
              "root_rot": {"parent": "root_trans", "bone": 1, "q": (0.0, 0.0, 0.0, 1.0), "t": [0.0, 0.0, 0.0], "orient": None},
              "l_foot_ikctr": {"parent": "top", "bone": None, "q": (0.0, 0.0, 0.0, 1.0), "t": [0.0, 0.0, 0.0], "orient": None}}
        k = lambda *v: [[(0, x)] for x in v]   # noqa: E731
        back = {"ticks": 1000, "ik": {}, "bones": {"root_trans": {"pos": k(0.0, -0.1, 0.5)}, "root_rot": {"rot": k(-20.0, 180.0, 0.0)},
                                                   "l_foot_ikctr": {"pos": k(0.07, -0.4, 0.1)}}}
        got = face3d.faced_forward(sk, back, 0.0)
        W = {}
        face3d.pose_skeleton(sk, got, 0.0, world_out=W)
        front = face3d._qrot(W["root_rot"][0], face3d._qrot(face3d._qconj(sk["root_trans"]["q"]), (0.0, 1.0, 0.0)))
        self.assertGreater(front[1], 0.9, "facing the Sim's front, as the game seats them")
        self.assertEqual([round(x, 6) for x in W["root_trans"][1]], [0.0, -0.1, 0.5], "turned about the root, not moved")
        self.assertEqual([round(F[0][1], 6) for F in got["bones"]["l_foot_ikctr"]["pos"]], [-0.07, 0.2, 0.1], "the foot's target turned with it")
        ahead = dict(back, bones=dict(back["bones"], root_rot={"rot": k(-20.0, 0.0, 0.0)}))
        self.assertIs(face3d.faced_forward(sk, ahead, 0.0), ahead)
        # (1.05 review) a free hand target's turn node is local to the target: the target is turned, its turn node
        # isn't (turning both left the hands half round in the game's chair idles)
        rotted = dict(back, bones=dict(back["bones"], l_handcontrol0={"pos": k(0.1, 0.2, 0.6)}, l_handcontrol0rot={"rot": k(10.0, 20.0, 30.0)}))
        got = face3d.faced_forward(sk, rotted, 0.0)
        self.assertIs(got["bones"]["l_handcontrol0rot"], rotted["bones"]["l_handcontrol0rot"])
        self.assertIsNot(got["bones"]["l_handcontrol0"], rotted["bones"]["l_handcontrol0"])

    def test_legs_posed_before_the_arms(self):
        """(Studio 1.04, part D) A hand resting on a thigh reaches for it where the leg ends up, so the legs are bent
        first; an arm holding the other arm still goes after it."""
        names = [limb[2] for limb in face3d._limb_order({}, {"chains": {}})]
        self.assertEqual(names, ["l_foot", "r_foot", "l_hand", "r_hand"])
        held = {"chains": {"l_hand": {"targets": [{"type": 1, "bone": "r_hand"}]}}}
        sk = {"r_hand": {"parent": "r_forearm"}, "r_forearm": {"parent": "r_upperarm"}, "r_upperarm": {"parent": None}}
        self.assertEqual([limb[2] for limb in face3d._limb_order(sk, held)], ["l_foot", "r_foot", "r_hand", "l_hand"])

    def test_loops_parents_and_couple_marks(self):
        """(Studio 1.04, plan 2) A clip loops only when the game names it so; frames say each bone's drawn parent;
        a couple pose's contacts are found with the partner on the game's mark."""
        self.assertTrue(all(face3d.clip_loops(n) for n in ("a-react-cheer-loopclap-standing", "a-cas-idle-breathe-f",
                                                            "a-dance-inplace-shoulderpump", "a2a-closedance-sima-loop1")))
        self.assertFalse(any(face3d.clip_loops(n) for n in ("a-react-shrug-standing", "a2a-soc-hugfriendly-hugger-accept",
                                                             "a-idle-elder-armships-wtr-massageelbow")))
        sk = face3d.read_skeleton(self._skeleton(self.ARM))
        an = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)])] * 3)], ticks=500))
        got = face3d.anim_frames(sk, an, loop=False)
        self.assertFalse(got["loop"])
        self.assertTrue(face3d.anim_frames(sk, an)["loop"])
        names = {b["bone"]: n for n, b in sk.items() if b["bone"] is not None}
        for k, p in zip(got["bones"], got["parents"]):
            up = sk[names[k]]["parent"]
            while up is not None and sk[up]["bone"] is None:
                up = sk[up]["parent"]
            self.assertEqual(p, got["bones"].index(sk[up]["bone"]) if up is not None else -1)
        self.assertEqual(face3d.COUPLE_GAP, 0.7)

        def posed(sk, an, tick, world_out=None, **k):
            world_out["spine2"] = ((0.0, 0.0, 0.0, 1.0), [0.0, 0.0, 1.2])
        raw = {"bones": {"l_handcontrol0": {"pos": [[(0, -0.65)], [(0, 0.0)], [(0, 1.25)]]}}, "ik": {}}
        from unittest import mock
        with mock.patch.object(face3d, "pose_skeleton", posed):
            self.assertEqual(face3d.couple_contacts(raw, raw, None, {}, None, {}, 0.0)[1], {}, "one spot: too far")
            self.assertEqual(face3d.couple_contacts(raw, raw, None, {}, None, {}, 0.0, shift=-0.7)[1], {"l": "spine2"},
                             "the partner on the first Sim's left: the hand on them")

    def test_two_sims_line_up(self):
        # 7.79: the hand-kiss partner's half follows their sex; one scale for both halves; touching pairs fine-tuned
        self.assertEqual(face3d.PAIR_SEXED["a2a-soc-kisshand-kissee-accept-female"]["m"], "a2a-soc-kisshand-kissee-accept-male")
        self.assertTrue(set(face3d.PAIR_TOUCH) <= set(face3d.PAIR_KEYS))
        from unittest import mock
        p = face3d.Planner(os.path.join(os.path.dirname(__file__), "no-such-folder"))
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        an = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 1.0)])])], ticks=1000))
        seen = {}

        def frames(skA, anA, skB, anB, dist, attach_to=None, loop=True, objects=None):
            seen["dist"], seen["z"] = dist, [anA["bones"]["root_trans"]["pos"][2][0][1], anB["bones"]["root_trans"]["pos"][2][0][1]]
            return {"dist": dist}
        with mock.patch.object(p, "_anim", lambda age, sex, key: (sk, an)), \
                mock.patch.object(p, "_body_res", lambda name, reader: sk if name.endswith("_cres") else an), \
                mock.patch.object(face3d, "anim_scale", lambda a, s, f, own: 0.9 if own == "tuskel" else 1.0), \
                mock.patch.object(face3d, "pair_frames", frames):
            p.pair(3, "m", 2, "f", "chat")
        # one scale across the floor for both, (1.0 + 0.9) / 2, the distance with it; each keeps their own height
        self.assertEqual([round(z, 6) for z in seen["z"]], [1.0, 0.9])
        self.assertAlmostEqual(seen["dist"], 0.7 * 0.95, places=6)
        # 7.80: the talking pairs stand as far apart as the game routes Sims for a social (Route - Social Distance)
        self.assertEqual({k for k, _, d, *_ in face3d.PAIRS if d == face3d.SOCIAL_DISTANCE}, {"chat", "joke", "cheerup", "apologise", "yell"})

    def test_furniture_index_saved_and_pairs_kept(self):
        # 7.80: the furniture index is saved in the data folder and read back while the Objects packages are
        # unchanged (made again when one changes); a two-Sim animation is worked out once, then kept
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            pkg = os.path.join(d, "Objects00.package")
            with open(pkg, "wb") as f:
                f.write(b"x" * 64)
            p = face3d.Planner(d)
            p.install.idx = {"pkgs": [pkg], "cc_from": 1}
            reads = []

            def index(path):
                reads.append(path)
                return [(face3d.T_CRES, 0, 0, 0, 0, 10, 0)]
            with mock.patch.object(face3d, "_package_index", index), mock.patch.object(face3d, "_read_from", lambda *a, **k: b""),                     mock.patch.object(face3d, "_sgname", lambda b: "#0x1!sofaclub_cres"):
                self.assertEqual(p._objects()["cres"], {"sofaclub_cres": (pkg, 0, 10, 0)})
                self.assertTrue(os.path.exists(p.objects_file))
                q = face3d.Planner(d)
                q.install.idx = p.install.idx
                self.assertEqual(q._objects()["cres"], {"sofaclub_cres": (pkg, 0, 10, 0)})
                self.assertEqual(len(reads), 1, "read back from the data folder, not the packages")
                with open(pkg, "ab") as f:
                    f.write(b"y")   # (the package changed: its size with it)
                r = face3d.Planner(d)
                r.install.idx = p.install.idx
                r._objects()
                self.assertEqual(len(reads), 2, "a changed package: the index made again")
                # a damaged file (an entry pointing at no package) is read again, not followed to the wrong package
                with open(r.objects_file, encoding="utf-8") as f:
                    saved = json.load(f)
                saved["index"]["cres"]["sofaclub_cres"][0] = -1
                with open(r.objects_file, "w", encoding="utf-8") as f:
                    json.dump(saved, f)
                q2 = face3d.Planner(d)
                q2.install.idx = p.install.idx
                self.assertEqual(q2._objects()["cres"], {"sofaclub_cres": (pkg, 0, 10, 0)})
                self.assertEqual(len(reads), 3, "a damaged index: made again")
            # a texture's bigger sizes (its LIFOs) are kept with the TXTRs, so pieces are drawn at their full size
            d2 = os.path.join(d, "data2")
            os.makedirs(d2)
            s = face3d.Planner(d2)
            s.install.idx = p.install.idx
            names = iter(["#0x1!wall-x_txtr", "#0x1!wall-x0_lifo"])
            with mock.patch.object(face3d, "_package_index", lambda path: [(face3d.T_TXTR, 0, 0, 0, 0, 10, 0), (face3d.T_LIFO, 0, 0, 0, 20, 30, 0)]),                     mock.patch.object(face3d, "_read_from", lambda *a, **k: b""), mock.patch.object(face3d, "_sgname", lambda b: next(names)):
                self.assertEqual(s._objects()["txtr"], {"wall-x_txtr": (pkg, 0, 10, 0), "wall-x0_lifo": (pkg, 20, 30, 0)})
            calls = []
            with mock.patch.object(p, "_pair", lambda *a: calls.append(a) or {"dist": 0.7}):
                p.pair(3, "m", 3, "f", "chat"); p.pair(3, "m", 3, "f", "chat"); p.pair(3, "m", 2, "f", "chat")
            self.assertEqual(len(calls), 2, "the same two and pair again: kept")

    def test_couple_poses_share_one_scale(self):
        # 7.80: a couple pose's halves were each scaled to their own Sim, so a teen and an adult missed each other;
        # with the other Sim's age both share one scale across the floor (as interactions do), each its own height
        from unittest import mock
        p = face3d.Planner(os.path.join(os.path.dirname(__file__), "no-such-folder"))
        sk = face3d.read_skeleton(self._skeleton(self.LEG))
        an = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x10, [(0, 1.0)])])], ticks=1000))
        seen = []

        def pair_scale(a, k, k_up):
            seen.append((round(k, 6), round(k_up, 6)))
            return a
        with mock.patch.object(p, "_body_res", lambda name, reader: sk if name.endswith("_cres") else an),                 mock.patch.object(face3d, "anim_scale", lambda a, s, f, own: 0.9 if own == "tuskel" else 1.0),                 mock.patch.object(face3d, "scaled_pair_anim", pair_scale),                 mock.patch.object(face3d, "stance_reaches", lambda *a, **k: True):
            self.assertIsNotNone(p._stance(2, "f", "c-armonshoulder-b", partner=3))
            self.assertIsNotNone(p._stance(3, "m", "c-armonshoulder-a", partner=2))
            # (each Sim's half, then the other's as drawn, for the hands that touch them: couple_contacts)
            self.assertEqual(seen, [(0.95, 0.9), (0.95, 1.0), (0.95, 1.0), (0.95, 0.9)], "one amount across for both, each Sim's own up and down")
            seen.clear()
            p._stance(2, "f", "c-armonshoulder-a", partner=2)
            p._stance(2, "f", "stand", partner=3)
            self.assertEqual(seen, [], "the same age, or not a couple pose: scaled as before")
        # a hand the game's pose puts on the other Sim (5 cm from their chest) stays there when they're drawn shorter;
        # one nowhere near them keeps its target
        def posed(sk, an, tick, world_out=None, **k):
            world_out["spine2"] = ((0.0, 0.0, 0.0, 1.0), [0.0, 0.0, an["chest"]])
        raw = {"bones": {"l_handcontrol0": {"pos": [[(0, 0.05)], [(0, 0.0)], [(0, 1.25)]]}, "r_handcontrol0": {"pos": [[(0, 0.6)], [(0, 0.0)], [(0, 1.0)]]}},
               "ik": {}}
        with mock.patch.object(face3d, "pose_skeleton", posed):
            got, where = face3d.couple_contacts(raw, raw, None, {"chest": 1.2}, None, {"chest": 1.0}, 0.0)
        self.assertEqual(where, {"l": "spine2"})
        self.assertEqual([round(c[0][1], 6) for c in got["bones"]["l_handcontrol0"]["pos"]], [0.05, 0.0, 1.05])
        self.assertIs(got["bones"]["r_handcontrol0"], raw["bones"]["r_handcontrol0"])

    def test_furniture_read_from_the_games_files(self):
        # 7.77: a piece's seats are its "slot_<n>" transform nodes; its shape names its mesh, then (group, material)
        s7 = lambda t: bytes([len(t)]) + t
        def node(name, t):
            return (s7(b"cTransformNode") + struct.pack("<2I", 0x65246462, 7) + s7(b"cCompositionTreeNode") + struct.pack("<2I", 0, 11)
                    + s7(b"cObjectGraphNode") + struct.pack("<2I", 0, 4) + struct.pack("<I", 0) + s7(name) + struct.pack("<I", 0)
                    + struct.pack("<3f", *t) + struct.pack("<4f", 0, 0, 0, 1) + struct.pack("<I", 0xFFFFFFFF))
        d = b"cres head" + node(b"slot_1", (1.0, 0.05, 0.0)) + node(b"slot_0", (0.2, 0.05, 0.0)) + node(b"chairliving", (0, 0, 0))
        slots = face3d.object_slots(d)
        self.assertEqual(sorted(slots), ["slot_0", "slot_1"], "only the seats")
        self.assertAlmostEqual(slots["slot_1"][0][0], 1.0, places=5)
        shape = b"\x01\x02" + s7(b"#0x1!sofaclub_tslocator_gmnd") + s7(b"fabric") + s7(b"sofaclub_fabric_red") + b"\x00\t" + s7(b"groundshadow")
        self.assertEqual(face3d._sg_texts(shape), ["#0x1!sofaclub_tslocator_gmnd", "fabric", "sofaclub_fabric_red", "groundshadow"])
        self.assertEqual(len(face3d.OBJECT_KEYS), len(set(face3d.OBJECT_KEYS)))
        self.assertTrue(all(use in ("", "sit", "dine", "bed", "crib", "tub") for *_, use in face3d.OBJECTS))
        self.assertTrue(all(use in ("sit", "dine", "bed") for _, _, use, _ in face3d.OBJECT_POSES))

    def test_furniture_nodes_joints_and_places(self):
        # Studio 1.05 (C): every node of a piece's scene graph placed through its parents; a mesh with no joint list
        # hangs on the node it's named for (a dining chair's seat 0.30 m up); a bed's lying places by side
        s7 = lambda t: bytes([len(t)]) + t
        T_TR, T_LIGHT, T_RES = 0x65246462, 0x253D2018, 0xE519C933

        def node(name, t, kids=(), q=(0, 0, 0, 1)):
            return (s7(b"cTransformNode") + struct.pack("<2I", T_TR, 7) + s7(b"cCompositionTreeNode") + struct.pack("<2I", 0, 11)
                    + s7(b"cObjectGraphNode") + struct.pack("<2I", 0, 4) + struct.pack("<I", 0) + s7(name)
                    + struct.pack("<I", len(kids)) + b"".join(struct.pack("<BBI", 1, 0, k) for k in kids)
                    + struct.pack("<3f", *t) + struct.pack("<4f", *q) + struct.pack("<I", 0xFFFFFFFF))

        def cres(blocks):
            head = struct.pack("<II", 0xFFFF0001, 0) + struct.pack("<I", len(blocks)) + struct.pack("<%dI" % len(blocks), *[t for t, _ in blocks])
            return head + b"".join(b for _, b in blocks)
        light = s7(b"cLightRefNode") + struct.pack("<2I", T_LIGHT, 10) + b"\x00" * 30
        blocks = [(T_RES, s7(b"cResourceNode") + struct.pack("<2I", T_RES, 7) + s7(b"cSGResource") + b"\x00" * 8 + s7(b"chair_cres")),
                  (T_TR, node(b"chairdining", (0, 0, 0), kids=(2, 3, 5))),
                  (T_TR, node(b"slot_chairdining_0", (0, 0, 0))),
                  (T_TR, node(b"chairdining_trans", (0, 0, 0.15), kids=(4,))),
                  (T_TR, node(b"chairdining_rot", (0, 0, 0.15))),
                  (T_LIGHT, light),   # (a kind of block the reader doesn't know: stepped over)
                  (T_TR, node(b"route_chairdining_0_e", (0.7, 0.05, 0), q=(0, 0, math.sin(math.pi / 4), math.cos(math.pi / 4))))]
        nodes = face3d.object_nodes(cres(blocks))
        self.assertAlmostEqual(nodes["chairdining_rot"]["at"][2], 0.30, places=5, msg="the seat's node, through its parent")
        self.assertEqual(nodes["chairdining_rot"]["parent"], "chairdining_trans")
        self.assertIn("route_chairdining_0_e", nodes, "a block after one of an unknown kind is still read")
        self.assertAlmostEqual(face3d.node_yaw(nodes["route_chairdining_0_e"]["turn"]), math.pi / 2, places=5)
        self.assertEqual(face3d.object_nodes(b"\x00" * 12), {}, "an unreadable graph: nothing")
        self.assertEqual(face3d.mesh_joint("chairclub", "chairclub_chairdining_rot_gmdc"), "chairdining_rot")
        self.assertIsNone(face3d.mesh_joint("chairclub", "chairclub_tslocator_gmdc"), "a mesh in the piece's own space")
        self.assertIsNone(face3d.mesh_joint("chairclub", "other_root_rot_gmdc"))

        class M:
            v, n, _g = [(0.0, 0.0, -0.3), (0.0, 0.0, 0.2)], [(0.0, 0.0, 1.0)] * 2, {"joints": []}
            t = []
        moved, _ = face3d.on_joint(M, nodes, "chairdining_rot")
        self.assertEqual([round(p[2], 5) for p in moved], [0.0, 0.5], "drawn on its node: its foot on the floor")

        class J(M):
            _g = {"joints": [((0, 0, 0, 1), (0, 0, 0))]}
        self.assertIs(face3d.on_joint(J, nodes, "chairdining_rot")[0], J.v, "a mesh with its own joints is left as it is")
        self.assertIs(face3d.on_joint(M, nodes, None)[0], M.v)
        # a double bed: slots 0 and 1 at the pillow end lie (slot 0 from the east route, slot 1 mirrored from the
        # west); slots 2 and 3 at the foot don't
        turn = lambda deg: (0, 0, math.sin(math.radians(deg) / 2), math.cos(math.radians(deg) / 2))
        bed = {n: {"at": at, "turn": turn(yaw), "shape": False} for n, at, yaw in [
            ("slot_0", (0.891, 0.5, 0), 0), ("slot_1", (0.109, 0.5, 0), 0), ("slot_2", (0.891, 1.5, 0), 0), ("slot_3", (0.109, 1.5, 0), 0),
            ("route_0_e", (1.81, 0.51, 0), 90), ("route_1_w", (-0.81, 0.51, 0), -90), ("route_2_e", (1.81, 1.5, 0), 90),
            ("l_pillow_trans", (0.891, -0.063, 0.697), 0), ("slot_beddouble_firegrow0_fx", (0.4, 0.5, 0.7), 0),
            ("beddouble", (0, 0, 0), 0)]}
        got = face3d.object_places(bed, "bed")
        self.assertEqual([(e["slot"], e["side"], e["mirror"]) for e in got["lie"]], [("slot_0", "e", False), ("slot_1", "w", True)])
        self.assertAlmostEqual(got["lie"][0]["at"][3], math.pi / 2, places=3, msg="lying with the route's heading")
        self.assertNotIn("slot_beddouble_firegrow0_fx", got["points"], "the fire effects' spots aren't places")
        self.assertNotIn("beddouble", got["points"])
        self.assertNotIn("lie", face3d.object_places(bed, "sit"), "only a bed lies")

    def test_hair_follows_the_head_in_whole_body(self):
        # 7.76: long hair weighted to the skeleton's hair bones (60-64) flicked out at the shoulders in Whole body:
        # their weight goes to the head (7), for Sims; a pet's bone numbers mean other bones and are left alone
        class M:
            _g = {"joints": [None] * 65}
        w = [[(62, 0.6), (7, 0.4)], [(6, 1.0)], [(60, 0.5), (64, 0.5)]]
        self.assertEqual(face3d.held_hair(M, w), [[(7, 1.0)], [(6, 1.0)], [(7, 1.0)]])
        class Pet(M):
            pet = True
        self.assertEqual(face3d.held_hair(Pet, w), w)

    def test_two_sims_animations_listed_and_trimmed(self):
        # 7.76: each pair is two halves played as animations, standing face to face or (made in one space) on one spot
        self.assertEqual(len(face3d.PAIR_ANIM_KEYS), 2 * len(face3d.PAIRS))
        for key, label, dist, a, b, *window in face3d.PAIRS:
            self.assertTrue(dist in ("shared", "sofa", "bed") or 0.3 <= dist <= 1.0 or (key == "makeout" and dist == 0.0), key)
            self.assertTrue(a.startswith("a2a-") and b.startswith("a2a-"), key)
        self.assertEqual(face3d.COUPLE_STANCE_KEYS[:2], ["c-armonshoulder-a", "c-armonshoulder-b"])
        an = face3d.read_anim(self._anim("auskel", [("root_trans", 4, [(0x10, [(0, 0.0)]), (0x10, [(0, 0.0)]), (0x11, [(0, 0.0), (1000, 1.0)])])],
                                         ticks=1000))
        cut = face3d.trimmed_anim(an, 0.5, 1.0)
        self.assertLess(abs(cut["ticks"] - 467), 40, "the second half, sampled 30 times a second")
        self.assertAlmostEqual(face3d._key_at(cut["bones"]["root_trans"]["pos"][2], 0), 0.5, places=5)

    def test_a_pets_coat_read_from_its_material(self):
        # 7.75: a pet's material (SimSkin) names its coat's colours, masks and amounts; values are scene-graph strings,
        # so the long composite name has a 2-byte length
        def sg(t):
            t = t.encode()
            n = len(t)
            return (bytes([n & 0x7F | 0x80, n >> 7]) if n > 127 else bytes([n])) + t
        props = [("baseMask0", "dubodyaccfurcards-mflowing"), ("baseMask1", "dubodyfl-mallbody"), ("baseMask2", "dubodyfl-mwolf"),
                 ("baseMaskAmount1", "35"), ("baseTexture0", "dubodyfl-cblack"), ("baseTexture1", "dubodyfl-cwhite"),
                 ("baseTexture2", "dubodyfl-cmedbrown"), ("compositeBaseTextureName", "x" * 200), ("numTexturesToComposite", "3"),
                 ("stdMatAlphaBlendMode", "blend")]
        d = (b"\x0bcSGResource" + struct.pack("<2I", 0, 2) + sg("#0x6f000677!ss_custompart_1_cmpm_txmt") + sg("ss_custompart_1_cmpm")
             + sg("SimSkin") + struct.pack("<I", len(props)) + b"".join(sg(k) + sg(v) for k, v in props))
        got = face3d._txmt_props(d)
        self.assertEqual(got["compositeBaseTextureName"], "x" * 200)
        self.assertEqual(face3d.coat_layers(got), ([("dubodyfl-cblack", None, 255), ("dubodyfl-cwhite", "dubodyfl-mallbody", 35),
                                                    ("dubodyfl-cmedbrown", "dubodyfl-mwolf", 255)], "dubodyaccfurcards-mflowing"))
        self.assertEqual(face3d._txmt_props(d[:40]), {}, "cut short: nothing")
        self.assertEqual(face3d.coat_layers({}), ([], None))
        # each pet's skeleton and animations by its letter; puppies of both sizes share one
        self.assertEqual([face3d.pet_letter(sp, age) for sp, age in ((2, 8), (4, 16), (8, 8), (2, 32), (4, 32), (8, 32))],
                         ["d", "l", "f", "w", "w", "k"])
        self.assertFalse(set(face3d.PET_STANCE_KEYS) - {"stand"} & set(face3d.STANCE_KEYS), "a pet's pose keys don't clash with a Sim's")

    def test_the_neck_seam_is_welded_to_the_heads_ring(self):
        # 7.74: an outfit's points on the head's neck ring take the head's bone weights, so the two can't part
        class Part:
            def __init__(self, v):
                self.v = v
        Head = Part([(0.0, 0.0, 1.50), (0.01, 0.0, 1.50), (0.0, 0.0, 1.60)])
        Mesh = Part([(0.0005, 0.0, 1.50), (0.2, 0.0, 1.50), (0.0, 0.0, 1.30)])
        from unittest import mock
        weights = {id(Head): [[(5, 1.0)], [(5, 1.0)], [(6, 1.0)]], id(Mesh): [[(4, 0.5), (5, 0.5)], [(4, 1.0)], [(3, 1.0)]]}
        with mock.patch.object(face3d, "skin", lambda m: (weights[id(m)], None)), \
                mock.patch.object(face3d, "neck_weights", lambda h: [0.0, 0.0, 1.0]):
            self.assertEqual(face3d.seam_weld(Mesh, Head), {0: [(5, 1.0)]}, "only the point on the ring, given the head's weights")
        with mock.patch.object(face3d, "skin", lambda m: None):
            self.assertEqual(face3d.seam_weld(Mesh, Head), {0: [(5, 1.0)]}, "kept on the mesh for that head")
            self.assertEqual(face3d.seam_weld(Part(Mesh.v), Head), {}, "nothing without bone data")

    def test_a_neck_weld_belongs_to_its_own_pair(self):
        # Part 9: welds were kept by id() of the two meshes, so a new pair at a freed pair's addresses got the old
        # weld; now each outfit mesh keeps its own, with the head it was made for, and only a few
        from unittest import mock
        class Part:
            def __init__(self, v):
                self.v = v
        mesh, head, other = Part([(0.0, 0.0, 1.5)]), Part([(0.0, 0.0, 1.5)]), Part([(0.0, 0.0, 1.5)])
        mesh.__dict__["_welds"] = {id(other): (head, {0: [(9, 1.0)]})}   # (as if another head had had other's id)
        with mock.patch.object(face3d, "skin", lambda m: None):
            self.assertEqual(face3d.seam_weld(mesh, other), {}, "a weld made for another head isn't handed out")
            for _ in range(face3d.WELDS_KEPT + 5):
                face3d.seam_weld(mesh, Part([(0.0, 0.0, 1.5)]))
        self.assertLessEqual(len(mesh._welds), face3d.WELDS_KEPT)
        self.assertFalse(hasattr(face3d, "_WELDS"), "no weld kept apart from its meshes")

    def test_a_kept_answer_with_a_dropped_texture_is_made_again(self):
        # Part 9: past the texture budget the oldest pictures go; a kept answer pointing at one is made again
        planner = type("P", (), {})()
        planner.pngs = {"ob-a": b"x"}
        self.assertTrue(face3d.textures_kept(planner, {"body": {"parts": [{"mesh": {}, "tex": "ob-a"}]}, "hair": None}))
        self.assertFalse(face3d.textures_kept(planner, {"body": {"parts": [{"tex": "ob-a"}]}, "hair": {"parts": [{"tex": "ob-b"}]}}))
        self.assertTrue(face3d.textures_kept(planner, None))

    def test_a_things_dropped_picture_is_read_again(self):
        # (1641) things held in the hand vanished in a long session: their pictures had been dropped, and answers kept from before
        # still pointed to them. A Sim's own pictures aren't kept this way (their answers are made afresh)
        planner = object.__new__(face3d.Planner)
        planner.pngs, reads = {}, []

        def picture(name, big=16):
            return lambda: reads.append(name) or (4, 4, 0, bytes(big))
        first = planner._png("ob-guitar", picture("guitar"))
        planner._png("t-shirt", picture("shirt"))
        with mock.patch.object(face3d, "TEXTURE_BUDGET", 100):
            planner._png("ob-piano", picture("piano", 64))
            self.assertNotIn("ob-guitar", planner.pngs, "dropped for the budget")
            self.assertEqual(planner.texture("ob-guitar"), first)
        self.assertEqual(reads, ["guitar", "shirt", "piano", "guitar"])
        planner.pngs, planner._png_bytes = {}, 0   # (as a change to Downloads does)
        self.assertEqual(planner.texture("ob-guitar"), first)
        self.assertIsNone(planner.texture("t-shirt"))
        self.assertIsNone(planner.texture("ob-never"))
        planner._png("ob-mug", lambda: None)
        planner.pngs = {}
        self.assertIsNone(planner.texture("ob-mug"))
        self.assertNotIn("ob-mug", planner.pngs, "one that couldn't be read is tried again next time")

    def test_a_held_face_keeps_still(self):
        # (1623) "Surprised, held" crept: one eye's channel moves a little in the game's own clip
        an = face3d.read_anim(self._anim("faceblends", [], ticks=400, ik=[("l_ycorner", [(0, 0.0), (400, 1.0)]), ("pinch", [(0, 0.5)])]))
        p = type("P", (), {"_body_res": lambda self, name, read: an})()
        for key, moves in (("pose-surprise", False), ("surprisenu", True)):
            got = face3d.Planner.face_anim(p, key)
            data = struct.unpack("<%df" % (len(got["names"]) * got["frames"]), base64.b64decode(got["data"]))
            eye = data[got["names"].index("l_ycorner")::len(got["names"])]
            self.assertEqual(len(set(eye)) > 1, moves, key)
        self.assertGreater(eye[-1], 0)

    def test_face_pose_animations_read(self):
        # the shape of the game's facepose animations: names, a record per channel, then the keys at the end
        names = b"l_ycorner\x00r_ycorner\x00l_brow\x00pinch\x00"
        recs = (b"\x01\x00\x0c\x00" + b"\xf0\x05\xba\x11") + (b"\x02\x00\x0d\x00" + b"\xf0\x05\xba\x11") \
            + (b"\x01\x00\x0c\x00" + b"\xf0\x05\xba\x11") + (b"\x01\x00\x0c\x00" + b"\xf0\x05\xba\x11")
        keys = struct.pack("<h", 4096) + struct.pack("<3H", 0x194, 2048, 0) + struct.pack("<3H", 0x8198, 2048, 0x9f20) \
            + struct.pack("<h", -4096) + struct.pack("<h", 0)
        d = b"cAnimResourceConst....faceblends\x00\xf0\x05\xba\x11" + names + recs + keys
        self.assertEqual(face3d.facepose(d), {"l_ycorner": 1.0, "r_ycorner": 0.5, "l_brow": -1.0})
        self.assertIsNone(face3d.facepose(d + b"\x00"), "a byte left over: not a pose this reader understands")
        self.assertIsNone(face3d.facepose(d.replace(b"\x0d\x00", b"\x0e\x00")), "an unknown key format")

    def test_face_pose_takes_the_held_middle_frame(self):
        # 0.64 (STUDIO_DATA.md section 11): a "-loop" pose holds still, but some channels ease in from a first key
        # (the laugh's growl and nose); the game shows the held pose, the value at the clip's middle tick
        names = b"l_growl\x00y_nose\x00pinch\x00zb_mouth\x00"
        tag = b"\xf0\x05\xba\x11"
        recs = struct.pack("<2H", 2, 0x0D) + tag + struct.pack("<2H", 2, 0x0D) + tag \
            + struct.pack("<2H", 1, 0x0C) + tag + struct.pack("<2H", 1, 0x0D) + tag
        keys = struct.pack("<3H", 0, 0, 0) + struct.pack("<3h", 400, 4096, 0) \
            + struct.pack("<3H", 0x8000, 1024, 0) + struct.pack("<3H", 0x8000 | 400, 3072, 0) \
            + struct.pack("<h", 0) + struct.pack("<3H", 0, 2048, 0)
        d = b"cAnimResourceConst....faceblends\x00\xf0\x05\xba\x11" + names + recs + keys
        # (Studio 1.04: a time's top bit is the value's lowest bit, as read_anim reads it, so y_nose's keys are 2049
        # and 6145 of 8192, and its middle 0.5001)
        self.assertEqual(face3d.facepose(d), {"l_growl": 0.5, "y_nose": 0.5001, "zb_mouth": 0.5},
                         "halfway between the first key and the held one at tick 200 of 400, not the first key")

    def test_young_adult_shows_their_young_adult_face(self):
        # 0.64: a young adult whose saved faces are young-adult and elder ones (a custom skin names its age 7) is
        # drawn with the young-adult face at their own age, never the elder one
        import tempfile
        real = face3d.character_info
        with tempfile.TemporaryDirectory() as d:
            f = helpers.package(os.path.join(d, "Characters", "ya.package"), [])
            face3d.character_info = lambda path: {"sex": "f", "hair": [], "outfits": {}, "outfits_by_age": {}, "faces": {
                4: ["myskin_elder", "uuface-eye-green", "uuface-browcombed-grey"],
                7: ["myskin_young", "uuface-eye-green", "uuface-browcombed-brown"]}}
            try:
                p = face3d.Planner(d)
                p._hair_db = lambda: {"by_key": {}}
                P = p.parent(f, None, need_adult=False)
            finally:
                face3d.character_info = real
        self.assertEqual(P["tex"][0], "myskin_young")

    def test_game_faces_follow_the_games_formula(self):
        # 0.64 (STUDIO_DATA.md section 7): templates are whole-face terms with the hairneck points left alone; a
        # slider's delta (adult female head minus its mesh) is laid on every stage head by texture place, scaled by
        # that age's scale on the value's side, and babies get no sliders
        class M:
            def __init__(self, v, uv):
                self.v, self.uv = v, uv
        uv = [(0.1, 0.1), (0.2, 0.2), (0.3, 0.3)]
        head = [[0.0, 0.0, 1.0], [0.0, 0.1, 1.0], [0.0, 0.2, 1.0]]
        meshes = {"afFace": M(head, uv), "uumodnose": M([[0.0, 0.0, 1.0], [0.0, 0.1, 0.99], [0.0, 0.2, 1.0]], uv),
                  "cuArchBase": M([[0.01, 0.0, 1.0], [0.01, 0.1, 1.0], [0.01, 0.2, 1.0]], uv),
                  "buArchBase": M([[0.0, 0.0, 1.0], [0.0, 0.1, 1.0], [0.0, 0.2, 1.0]], uv)}
        model = type("Model", (), {"mesh": lambda self, n: meshes.get(n)})()
        stage = lambda: {"v": [list(p) for p in head], "uv": [list(t) for t in uv], "alpha": {"hairneck": [0, 0, 255]}}
        stages = {"%d|%d|0|0" % (a, s): stage() for a in (5, 0, 1, 2, 3, 4) for s in (0, 1)}
        sliders = {"uumodnose": {"name": "Nose", "scale": {1: (0.5, 0.25), 3: (1.0, 1.0)}, "limits": (-1.5, 1.5)}}
        gf = face3d.GameFaces(model, sliders, stages)
        child = gf.project({"Base": 1.0, "uumodnose": 1.0}, 1, "f")
        self.assertEqual([[round(c, 6) for c in p] for p in child], [[0.01, 0.0, 0.0], [0.01, 0.0, 0.005], [0.0, 0.0, 0.0]],
                         "the template skips the hairneck point; the slider is the female head minus its mesh, at half")
        self.assertAlmostEqual(gf.project({"uumodnose": -1.0}, 1, "f")[1][2], -0.0025, 6, msg="the negative side's own scale")
        self.assertEqual(gf.project({"uumodnose": 1.0}, 5, "m"), [[0.0, 0.0, 0.0]] * 3, "babies take no sliders")
        w = gf.fit(gf.project({"uumodnose": 0.8}, 3, "f"), 3, "f")
        self.assertAlmostEqual(w["uumodnose"], 0.8, 4)
        self.assertEqual(gf.project({"uumodnose": 1.0}, 7, "m"), gf.project({"uumodnose": 1.0}, 3, "m"), "young adults use the adult stage")

    def test_head_pose_animations_read(self):
        # the game's portrait head poses: bone names, a record per component, signed 16-bit keys (degrees x 128)
        names = b"neck\x00head\x00"
        recs = b"\x01\x00\x0c\x00\xf0\x05\xba\x11" * 6
        keys = struct.pack("<6h", 1536, 0, 128, -3199, 64, 0)
        d = b"cAnimResourceConst....\xf0\x05\xba\x11" + names + recs + keys
        self.assertEqual(face3d.headpose(d), {"neck": (12.0, 0.0, 1.0), "head": (-24.9921875, 0.5, 0.0)})
        self.assertIsNone(face3d.headpose(d + b"\x00"), "a byte left over: not a pose this reader understands")
        self.assertIsNone(face3d.headpose(d[:-2]), "a key missing")

    def test_head_pose_turns_only_the_head_and_neck(self):
        J = [(0.0, 0.0, 0.0)] * 65
        J[6], J[7] = (0.0, 0.0, 1.5), (0.0, 0.0, 1.6)
        joints = [((0.0, 0.0, 0.0, 1.0), tuple(-c for c in p)) for p in J]   # bind pose: no turn, moved to the bone

        class M:
            v = [(0.0, 0.1, 1.7), (0.0, 0.1, 1.55), (0.0, 0.1, 1.2), (0.0, 0.1, 1.7)]
            n = [(0.0, 1.0, 0.0)] * 4
        m = M()
        bones = struct.pack("<16B", 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 0, 2, 0, 0)
        weights = struct.pack("<12f", 1, 0, 0, 1, 0, 0, 1, 0, 0, 0.5, 0.5, 0)
        m._g = {"els": [(face3d.E_BONES, 0, bones), (face3d.E_WEIGHTS, 0, weights)], "links": [([0, 1], 4)],
                "groups": [(0, "body", [], [7, 6, 5])], "joints": joints}
        self.assertEqual(face3d.turn_head(m, m.v, m.n, None), (m.v, m.n), "no pose: unchanged")
        V, N = face3d.turn_head(m, m.v, m.n, {7: (30.0, 0.0, 0.0)})
        head, neck, chest, half = V
        self.assertAlmostEqual(math.dist(head, J[7]), math.dist(m.v[0], J[7]), places=9, msg="turned about the head joint")
        self.assertNotAlmostEqual(head[1], 0.1, places=3, msg="the head moved")
        self.assertEqual([round(c, 9) for c in neck], [0.0, 0.1, 1.55], "the neck stays without a neck turn")
        self.assertEqual([round(c, 9) for c in chest], [0.0, 0.1, 1.2], "the body stays put")
        self.assertAlmostEqual(half[1], (head[1] + 0.1) / 2, places=9, msg="half on the head: half the move")
        self.assertAlmostEqual(math.hypot(*N[0]), 1.0, places=9)
        V2, _ = face3d.turn_head(m, m.v, m.n, {6: (10.0, 0.0, 0.0), 7: (0.0, 0.0, 0.0)})
        self.assertNotAlmostEqual(V2[0][1], 0.1, places=3, msg="a neck turn carries the head with it")
        self.assertEqual([round(c, 9) for c in V2[2]], [0.0, 0.1, 1.2])
        # an expression on a turned head: its moves turn with the face, so turned face + turned moves is the
        # expressed face turned (the order the game's bones work in), not the straight moves added to it
        m.groups = ["face"]
        m._g["morphs"] = [("faceblends", "smile")]
        slots = struct.pack("<16B", *([0, 0, 0, 0] * 4))
        moves = struct.pack("<12f", 0.0, 0.0, 0.02, 0.0, 0.03, 0.0, 0.01, 0.0, 0.0, 0.0, 0.02, 0.01)
        m._g["els"] += [(face3d.E_MORPH_SLOTS, 0, slots), (face3d.E_MORPH_DELTAS, 0, moves)]
        m._g["links"] = [([0, 1, 2, 3], 4)]
        turns = {6: (8.0, 0.0, 3.0), 7: (25.0, -10.0, 0.0)}
        V = [list(p) for p in m.v]
        plain = face3d.face_morphs(m)
        turned = face3d.face_morphs(m, V, turns)
        d = lambda j: struct.unpack("<%df" % (12 * len(V)), base64.b64decode(j["d"]))
        import base64
        start, _ = face3d.turn_head(m, V, None, turns)
        raw = struct.unpack("<12f", moves)
        expressed, _ = face3d.turn_head(m, [[p[c] + raw[3 * i + c] for c in range(3)] for i, p in enumerate(V)], None, turns)
        got = d(turned)
        for i in range(len(V)):
            for c in range(3):
                self.assertAlmostEqual(start[i][c] + got[12 * i + c], expressed[i][c], places=6)
        self.assertEqual(d(plain)[:3], raw[:3], "no pose: the game's own moves")

    def test_big_meshes_use_32_bit_indices(self):
        V = [(0.0, 0.0, 0.0)] * 70000
        j = face3d.mesh_json(V, [(0.0, 0.0)] * 70000, [(0, 1, 69999)])
        self.assertTrue(j["tri32"])
        import base64
        self.assertEqual(struct.unpack("<3I", base64.b64decode(j["tri"])), (0, 1, 69999))
        self.assertNotIn("tri32", face3d.mesh_json(V[:10], [(0.0, 0.0)] * 10, [(0, 1, 2)]))

    def test_face_fit_solves_the_ridge_system(self):
        model = face3d.FaceModel(None)
        cols = [[1.0, 0.0, 0.0, 1.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0, 1.0, 1.0]]
        G = [[sum(x * y for x, y in zip(a, b)) for b in cols] for a in cols]
        model.bases[(3, "f")] = (["x", "y"], cols, G)
        w = model.settings("f", [(2.0, 3.0, 0.0), (2.0, 3.0, 3.0)])
        t = (G[0][0] + G[1][1]) / 2 * 1e-3   # the ridge: fit x = (col.y) / (col.col + ridge)
        self.assertAlmostEqual(w["x"], 4.0 / (2.0 + t), places=12)
        self.assertAlmostEqual(w["y"], 9.0 / (3.0 + t), places=12)

    def test_helpers_scale_with_cores_memory_and_the_game(self):
        from unittest import mock
        def count(cores, free, game=False, job="index"):
            with mock.patch("os.cpu_count", return_value=cores), mock.patch.object(face3d, "free_memory_mb", return_value=free):
                return face3d.helper_count(lambda: game, job)
        self.assertEqual(count(16, 16000), 8)
        self.assertEqual(count(4, 16000), 2, "two cores always left free")
        self.assertEqual(count(2, 16000), 1, "a two-core PC: no helpers, as before")
        self.assertEqual(count(16, 16000, game=True), 2, "at most 2 while the game runs")
        self.assertEqual(count(16, 1500), 7, "only what fits in free memory: (1500 - 1024) MB is seven 60 MB helpers")
        self.assertEqual(count(16, 2100, game=True), 1, "the game's 2 GB comes first")
        self.assertEqual(count(16, None), 2, "free memory unknown: 2 at most")
        self.assertEqual(count(8, 1300, job="shapes"), 3, "(1300 - 1024) MB fits three 90 MB helpers")

    def test_character_files_remembered_and_checked(self):
        from unittest import mock
        looks = []
        # (Part 9) an earlier test may have remembered hoodX's files already: start from nothing remembered
        with mock.patch.dict(face3d._CHAR_FILES, clear=True), mock.patch.object(face3d, "hood_characters", side_effect=lambda d: (looks.append(d), face3d._CHAR_FILES.__setitem__(
                os.path.normcase(os.path.abspath(d)), {"0000000a": "a.package"}))[1] or {"0000000a": "a.package"}), \
                mock.patch.object(face3d, "_file_guid", side_effect=lambda f: "0000000a" if f == "a.package" else None):
            self.assertEqual(face3d.character_file("hoodX", "0000000A"), "a.package")
            self.assertEqual(face3d.character_file("hoodX", "0000000a"), "a.package")
            self.assertEqual(len(looks), 1, "the second time it's remembered (and checked), not searched")
            self.assertIsNone(face3d.character_file("hoodX", "0000000b"))
            self.assertEqual(len(looks), 2, "someone new: it looks again")

    def test_arms_lowered_from_the_t_pose(self):
        J = [(0.0, 0.0, 1.0)] * 65
        J[10], J[12], J[25], J[27] = (0.16, 0.0, 1.5), (0.48, 0.0, 1.5), (-0.16, 0.0, 1.5), (-0.48, 0.0, 1.5)
        joints = [((0.0, 0.0, 0.0, 1.0), tuple(-c for c in p)) for p in J]   # bind pose: no turn, moved to the bone

        class M:
            v = [(0.8, 0.0, 1.5), (-0.8, 0.0, 1.5), (0.0, 0.0, 1.6), (0.3, 0.0, 1.5)]
            n = [(0.0, 0.0, 1.0)] * 4
        m = M()
        bones = struct.pack("<16B", 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 3, 0, 0, 0)
        weights = struct.pack("<12f", 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0)
        m._g = {"els": [(face3d.E_BONES, 0, bones), (face3d.E_WEIGHTS, 0, weights)], "links": [([0, 1], 4)],
                "groups": [(0, "body", [], [14, 29, 6, 10])], "joints": joints}
        V, N = face3d.posed(m)
        left_hand, right_hand, neck, upper = V
        self.assertLess(left_hand[2], 1.2, "the left hand hangs down")
        self.assertLess(right_hand[2], 1.2, "and so does the right")
        self.assertAlmostEqual(left_hand[0], -right_hand[0], places=6)
        self.assertGreater(left_hand[1], 0.0, "elbows bend forward")
        self.assertEqual(neck, [0.0, 0.0, 1.6], "the rest of the body stays put")
        self.assertAlmostEqual(math.dist(upper, J[10]), 0.14, places=6, msg="the arm keeps its length")

    def _light_rig_install(self, root):
        """A tiny install: a light rig "TestRig" (as the game stores them: a scene graph whose light nodes point
        at light records), and a tuning file that changes its key light."""
        def s7(t):
            return bytes([len(t)]) + t

        def hdr(name, tid=0, ver=0):
            return s7(name) + struct.pack("<II", tid, ver)

        def graph(label, kids):
            return hdr(b"cCompositionTreeNode", 0, 11) + hdr(b"cObjectGraphNode", 0, 4) + struct.pack("<I", 0) + s7(label) \
                + struct.pack("<I", len(kids)) + b"".join(struct.pack("<BBI", 1, 0, k) for k in kids)

        def place(t, q):
            return struct.pack("<3f", *t) + struct.pack("<4f", *q) + struct.pack("<I", 0x7FFFFFFF)

        T_TR, T_LR, T_EXT = 0x65246462, 0x253D2018, 0x6A836D56
        h = math.sqrt(0.5)
        blocks = [
            (face3d.T_CRES, hdr(b"cResourceNode", face3d.T_CRES, 7) + b"\x01" + hdr(b"cSGResource", 0, 2) + s7(b"TestRig_cres")
             + graph(b"", [2]) + b"\x00" * 12),
            (T_EXT, hdr(b"cDataListExtension", T_EXT, 1) + hdr(b"cExtension", 0, 3) + b"\x07" + s7(b"tags") + b"\x00" * 8),
            (T_TR, hdr(b"cTransformNode", T_TR, 7) + graph(b"testrig", [3, 4, 5, 6]) + place((0, 0, 0), (0, 0, 1, 0))),  # turned 180 degrees
        ]
        for label, link in ((b"key_testrig", 0), (b"off_testrig", 1)):   # each shines along its own -z, turned to +y
            blocks.append((T_LR, hdr(b"cLightRefNode", T_LR, 10) + hdr(b"cRenderableNode", 0, 5) + hdr(b"cBoundedNode", 0, 5)
                           + hdr(b"cTransformNode", T_TR, 7) + graph(label, []) + place((1, 2, 3), (h, 0, 0, h))
                           + struct.pack("<HI", 1, 1) + s7(b"Practical") + struct.pack("<I", 0) + b"\x01\x01\x01"
                           + struct.pack("<I", link) + b"\x00\x01"))
        blocks.append((T_TR, hdr(b"cTransformNode", T_TR, 7) + graph(b"coi_trans", []) + place((0, 0, 1.5), (0, 0, 0, 1))))
        blocks.append((T_TR, hdr(b"cTransformNode", T_TR, 7) + graph(b"camtestrig", []) + place((0, -3, 1.5), (0, 0, 0, 1))))
        links = [(0x1C0532FA, 0xFF000001, 0, face3d.T_DIR_LIGHT), (0x1C0532FA, 0xFF000002, 0, face3d.T_DIR_LIGHT)]
        cres = struct.pack("<II", 0xFFFF0001, len(links)) + b"".join(struct.pack("<4I", *l) for l in links) \
            + struct.pack("<I", len(blocks)) + b"".join(struct.pack("<I", t) for t, _ in blocks) + b"".join(d for _, d in blocks)
        light = lambda name, s, rgb: s7(b"cDirectionalLight") + s7(name) + b"\x00" * 16 + struct.pack("<5f", s, 1.0, *rgb)
        res = os.path.join(root, "Res")
        helpers.package(os.path.join(res, "Sims3D", "LightRigs.package"), [
            (face3d.T_CRES, 0x1C0532FA, 0xFF0000AA, cres, False),
            (face3d.T_DIR_LIGHT, 0x1C0532FA, 0xFF000001, light(b"testrig_key_testrig_lght", 1.0, (1.0, 0.9, 0.8)), True),
            (face3d.T_DIR_LIGHT, 0x1C0532FA, 0xFF000002, light(b"testrig_off_testrig_lght", 0.0, (1.0, 1.0, 1.0)), False)])
        os.makedirs(os.path.join(res, "Lights", "LightRigs"))
        with open(os.path.join(res, "Lights", "LightRigs", "Test.txt"), "w") as f:
            f.write("# tuning\r\nlightAttribOverride key_TestRig intensity 2  # brighter\r\n"
                    "lightAttribOverride key_TestRig color (0.5, 0.5, 1.0)\r\n#lightAttribOverride key_TestRig intensity 9\r\n"
                    "lightAttribOverride key_TestRig intensity\r\n")
        return res

    def test_light_rigs_read_from_the_games_files(self):
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            res = self._light_rig_install(root)
            rig = face3d.light_rig(res, "TestRig")
            self.assertEqual(len(rig["lights"]), 1, "a light switched off is left out")
            key = rig["lights"][0]
            self.assertEqual(key["node"], "key_testrig")
            # its own turn sends -z to +y, its parent's half turn to -y: it shines along -y, so L (towards it) is +y
            self.assertEqual([round(c, 4) + 0.0 for c in key["L"]], [0.0, 1.0, 0.0])
            self.assertEqual(key["colour"], (1.0, 1.0, 2.0), "the tuning file's strength and colour win")
            self.assertEqual(rig["camera"]["centre"], (0.0, 0.0, 1.5))
            self.assertEqual(rig["camera"]["pos"][2], 1.5)
            self.assertRaises(ValueError, face3d.light_rig, res, "NoSuchRig")

    def test_light_tuning_files_read(self):
        got = face3d.light_overrides("lightAttribOverride Key_A intensity 1.7\nlightAttribOverride key_a color (0.9,.8, 1)\n"
                                     "#lightAttribOverride key_a intensity 5\nlightAttribOverride x intensity high\nnonsense\n")
        self.assertEqual(got, {"key_a": {"intensity": 1.7, "color": (0.9, 0.8, 1.0)}})

    def test_portrait_lights_and_camera_for_the_page(self):
        import tempfile
        from ts2gen import rig as R
        p = face3d.Planner.__new__(face3d.Planner)
        real = face3d.install_for, R.res_folder, face3d.PORTRAIT_RIG
        try:
            with tempfile.TemporaryDirectory() as root:
                res = self._light_rig_install(root)
                face3d.install_for, R.res_folder, face3d.PORTRAIT_RIG = (lambda loc: root), (lambda inst: res), "TestRig"
                got = p.portrait("somewhere")
                self.assertEqual(got["dist"], 3.0)
                self.assertEqual(len(got["lights"]), 1)
                self.assertEqual((got["fov"], got["lift"]), (face3d.PORTRAIT_FOV, face3d.PORTRAIT_LIFT))
                face3d.install_for = lambda loc: None   # no install: the values read from the game before
                got = p.portrait("elsewhere")
                self.assertEqual(got["lights"], face3d.DEFAULT_LIGHTS)
                self.assertEqual(got["dist"], face3d.DEFAULT_CAMERA)
        finally:
            face3d.install_for, R.res_folder, face3d.PORTRAIT_RIG = real

    def test_beards_kept_in_the_character_file_read(self):
        # as the game saves a full beard: a mesh "!age4_1_gmdc" (group "beard"), a shape naming the group's material,
        # and that material (a "custompart" one in the same file, naming a game texture and blending like hair)
        import tempfile

        def s7(t):
            return bytes([len(t)]) + t
        tri = [(0, 0, 1.6), (0.05, 0, 1.6), (0, 0, 1.65)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]
        beard = gmdc_bytes(*tri, name="beard").replace(s7(b"test_tslocator_gmdc"), s7(b"#0x6f0012ad!age4_1_gmdc"))
        face = gmdc_bytes(*tri).replace(s7(b"test_tslocator_gmdc"), s7(b"#0x6f0012ad!age4_0_gmdc"))
        stray = gmdc_bytes(*tri, name="glasses").replace(s7(b"test_tslocator_gmdc"), s7(b"#0x6f0012ad!age3_2_gmdc"))
        shape = s7(b"cShape") + s7(b"#0x6f0012ad!age4_10_shpe") + s7(b"#0x6f0012ad!age4_1_gmnd") \
            + s7(b"beard!ss_custompart_0x54448538_4_0_cmpm")
        mat = s7(b"cMaterialDefinition") + s7(b"#0x6f0012ad!ss_customPart_0x54448538_4_0_cmpm_txmt!x") \
            + b"stdMatAlphaBlendMode" + s7(b"blend") + b"stdMatBaseTextureName" + s7(b"amfacebeardfull-grey")
        with tempfile.TemporaryDirectory() as d:
            f = helpers.package(os.path.join(d, "N001_User00001.package"), [
                (face3d.T_GMDC, 1, 1, beard, True), (face3d.T_GMDC, 1, 2, face, False), (face3d.T_GMDC, 1, 3, stray, False),
                (face3d.T_SHPE, 1, 4, shape, False), (face3d.T_MATD, 1, 5, mat, False)])
            got = face3d.stored_pieces(f)
            self.assertEqual(list(got), [4], "the face itself and a piece no shape draws any more aren't pieces")
            (mesh, by_group), = got[4]
            self.assertEqual(mesh.groups, ["beard"])
            m = by_group["beard"]
            self.assertEqual(face3d._txmt_texture(m), "amfacebeardfull-grey")
            self.assertTrue(face3d._txmt_blended(m))
            self.assertEqual(face3d.stored_pieces(os.path.join(d, "missing.package")), {})

    def test_beards_drawn_by_the_games_rules_and_glasses_left_out(self):
        # each group with its own material; the game's "sim hair" beard materials write depth and cut at 60;
        # only facial hair is drawn: glasses (a lens with no texture) and a bracelet aren't drawn at all
        import tempfile

        def s7(t):
            return bytes([len(t)]) + t
        tri = [(0, 0, 1.6), (0.05, 0, 1.6), (0, 0, 1.65)], [(0, 0), (1, 0), (0, 1)], [0, 1, 2]

        def piece(k, group, part, texture, extra=b""):
            g = gmdc_bytes(*tri, name=group).replace(s7(b"test_tslocator_gmdc"), s7(b"#0x6f0012ad!age4_%d_gmdc" % k))
            shape = s7(b"cShape") + s7(b"#0x6f0012ad!age4_1%d_shpe" % k) + s7(b"#0x6f0012ad!age4_%d_gmnd" % k)                 + s7(b"%s!ss_custompart_0x%s_4_0_cmpm" % (group.encode(), part))
            mat = s7(b"cMaterialDefinition") + s7(b"#0x6f0012ad!ss_customPart_0x%s_4_0_cmpm_txmt!x" % part)                 + b"simHairFlag" + s7(b"true") + b"stdMatAlphaBlendMode" + s7(b"blend") + extra                 + (b"stdMatBaseTextureName" + s7(texture) if texture else b"")
            return g, shape, mat
        beard, lens = piece(1, "beard", b"11", b"amfacebeardfull-grey"), piece(2, "lens", b"22", None)
        null = piece(3, "beard_null", b"33", None)   # a group with the game's "Null" material: not drawn
        bracelet = piece(4, "blacelet", b"44", b"ufaccbraceletcbeads-turquoise")   # an accessory: not drawn
        null = null[:2] + (null[2].replace(s7(b"cMaterialDefinition"), s7(b"cMaterialDefinition") + s7(b"cSGResource")
                                           + bytes(8) + s7(b"name") + s7(b"desc") + s7(b"Null")),)
        self.assertEqual(face3d._txmt_type(null[2]), "Null")
        self.assertEqual(face3d._txmt_type(b"no header"), "")
        made = []

        class P:
            _texname = staticmethod(lambda raw: raw)
            _tid = staticmethod(face3d.Planner._tid)
            tex = type("T", (), {"raw": staticmethod(lambda name, size: (4, 4, 4, bytes(8)))})()

            def _png(self, key, maker):
                made.append(key)
                return maker()
        with tempfile.TemporaryDirectory() as d:
            res = []
            for k, (g, shape, mat) in enumerate((beard, lens, null, bracelet)):
                res += [(face3d.T_GMDC, 1, 10 + k, g, False), (face3d.T_SHPE, 1, 20 + k, shape, False), (face3d.T_MATD, 1, 30 + k, mat, False)]
            f = helpers.package(os.path.join(d, "N001_User00002.package"), res)
            self.assertEqual(len(face3d.stored_pieces(f)[4]), 4, "all are stored pieces")
            got = face3d.Planner._face_pieces(P(), f, 4)
        self.assertEqual(len(got), 1, "the glasses and the bracelet are left out, and a Null group draws nothing")
        self.assertEqual((got[0]["tex"], got[0]["beard"]), ("h-amfacebeardfull-grey", True))
        self.assertEqual(made, ["h-amfacebeardfull-grey"])
        self.assertEqual((got[0]["mesh"]["solid"], got[0]["mesh"]["layers"]), (0, [[0, 3, 61, 1]]),
                         "blended, cut at the game's 60 and writing depth")
        self.assertNotIn("light", got[0]["mesh"], "a Sim material: the usual 0.4 of the light")
        # a full beard's material is a plain "StandardMaterial": simHairFlag doesn't count there (no depth, no
        # cut), it takes 0.5 of the light and shows its side facing the camera only
        plain = beard[:2] + (beard[2].replace(s7(b"cMaterialDefinition"), s7(b"cMaterialDefinition") + s7(b"cSGResource")
                                             + bytes(8) + s7(b"name") + s7(b"desc") + s7(b"StandardMaterial")),)
        with tempfile.TemporaryDirectory() as d:
            f = helpers.package(os.path.join(d, "N001_User00003.package"),
                                [(face3d.T_GMDC, 1, 10, plain[0], False), (face3d.T_SHPE, 1, 20, plain[1], False),
                                 (face3d.T_MATD, 1, 30, plain[2], False)])
            got = face3d.Planner._face_pieces(P(), f, 4)
        self.assertEqual(len(got), 1)
        m = got[0]["mesh"]
        self.assertEqual((m["solid"], m["layers"], m["light"], m["oneside"]), (0, [[0, 3]], 0.5, True))

    def test_only_the_neck_ring_is_held(self):
        class Head:   # a short tube: the neck ring at the bottom, and a "mouth" opening only 4 cm above it
            v = [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (1, 0, 0.04), (0, 1, 0.04), (-1, 0, 0.04)]
            t = [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)]   # closed all round
        w = face3d.neck_weights(Head())
        self.assertEqual(w[:3], [0.0, 0.0, 0.0], "the neck ring stays where the game has it")
        self.assertEqual(w[3:], [1.0, 1.0, 1.0], "the mouth keeps its shape, however close to the chin")

    def test_face_layers_in_the_games_order(self):
        def prop(name, value):
            return bytes([len(name)]) + name + bytes([len(value)]) + value
        d = (b"SimSkin" + prop(b"baseTexture1", b"uuface-eye-dkbrown") + prop(b"baseTexture0", b"amface-s1")
             + prop(b"baseTexture2", b"uuface-goatee-brown") + prop(b"baseTexture3", b"uuface-browcombed-brown")
             + prop(b"numTexturesToComposite", b"3"))
        self.assertEqual(face3d.face_layers(d), ["amface-s1", "uuface-eye-dkbrown", "uuface-goatee-brown"])
        self.assertEqual(face3d.face_layers(prop(b"baseTexture0", b"amtop-shirt")), [], "not a face")

    def test_progress_idle(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            self.assertIsNone(p.progress())
            p.install.building, p.install.progress = True, 0.5
            self.assertEqual(p.progress()["pct"], 48)

    def test_hair_keeps_one_style_across_ages(self):
        """Like the game: one style family kept across ages, different names allowed (toddler
        "simple" -> child "meg"); ages it doesn't cover get one other style, not a mix."""
        import random
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            gz = {}
            def part(name, fam, ages):
                gz["%08x:%08x" % (1, len(gz))] = [name, 0, fam, ages]
            part("cfhairmeg_black", "fam-a", 2); part("tfhairmeg_black", "fam-a", 4); part("afhairmeg_black", "fam-a", 72)
            part("pfhairsimple_black", "fam-b", 1); part("cfhairbun_black", "fam-b", 2); part("efhairbun_grey", "fam-b", 16)
            part("pfhairmob_black", "fam-c", 1); part("efhairperm_grey", "fam-d", 16)
            part("afhairbraidsup_black", "fam-e", 72); part("tfhairbraidsup_black", "fam-f", 4)   # one name, new family per age
            p.install.idx = {"gzps": gz}
            db = p._hair_db()
            plan = p.hair_plan("f", "black", db["by_key"][next(k for k, v in gz.items() if v[0] == "cfhairmeg_black")]["group"], random.Random(1))
            first = {a: names[0] for a, names in plan.items()}
            self.assertEqual([first[1], first[2], first[3]], ["cfhairmeg_black", "tfhairmeg_black", "afhairmeg_black"])
            self.assertEqual([first[0], first[4]], ["pfhairsimple_black", "efhairbun_grey"], "one other style covers the rest")
            self.assertEqual(db["by_key"][next(k for k, v in gz.items() if v[0] == "afhairbraidsup_black")]["group"],
                             db["by_key"][next(k for k, v in gz.items() if v[0] == "tfhairbraidsup_black")]["group"])



class BodyShapeTests(unittest.TestCase):
    """(Studio 0.72) fat, pregnancy and fitness (C1, C2), the teen skeleton (C3), clips scaled the game's way (C4)
    and the elder stoop (C8)."""

    def test_body_flags_to_shape(self):
        self.assertEqual(face3d.body_shape(0), (0.0, 0.0, ""))
        self.assertEqual(face3d.body_shape(0x1), (1.0, 0.0, "soft"))
        self.assertEqual(face3d.body_shape(0x10 | 0x1), (1.0, 0.0, "cut"), "fit wins over fat for the skin")
        self.assertEqual(face3d.body_shape(0x2)[1], 1.0)
        self.assertEqual(face3d.body_shape(0x4)[1], 0.5)
        self.assertEqual(face3d.body_shape(0x8)[1], 0.0, "not showing yet")
        self.assertEqual(face3d.body_shape(None), (0.0, 0.0, ""))
        self.assertEqual(face3d.body_shape(True), (0.0, 0.0, ""))
        self.assertEqual(face3d.body_flags({"age": "Adult", "body": 0x10}), 0x10)
        self.assertEqual(face3d.body_flags({"age": "Young Adult", "body": 0x1}), 0x1)
        self.assertEqual(face3d.body_flags({"age": "Child", "body": 0x10}), 0, "children are drawn as they always were")
        self.assertEqual(face3d.body_flags({"age": "Teen"}), 0)

    def _mesh(self, morphs):
        m = face3d.Mesh.__new__(face3d.Mesh)
        m.v = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
        slots = struct.pack("<4B", 0, 1, 255, 255) * 2   # (morph 0 then morph 1, through delta lists 0 and 1)
        d0, d1 = struct.pack("<3f", 0, 0.1, 0) * 2, struct.pack("<3f", 0, 0, 0.2) * 2
        m._g = {"groups": [(0,)], "links": [([0, 1, 2],)], "morphs": morphs,
                "els": [(face3d.E_MORPH_SLOTS, 0, slots), (face3d.E_MORPH_DELTAS, 0, d0), (face3d.E_MORPH_DELTAS, 1, d1)]}
        return m

    def test_shaped_applies_the_morphs_by_name(self):
        m = self._mesh([("", "fattop"), ("", "pregtop")])
        self.assertIs(face3d.shaped(m), m, "nothing to apply")
        f = face3d.shaped(m, fat=1.0)
        self.assertEqual([list(map(lambda x: round(x, 6), p)) for p in f.v], [[0, 0.1, 0], [1, 0.1, 0]])
        self.assertIs(face3d.shaped(m, fat=1.0), f, "kept, so the same mesh comes back")
        both = face3d.shaped(m, fat=1.0, preg=0.5)
        self.assertAlmostEqual(both.v[0][2], 0.1, places=6)
        self.assertEqual(m.v[0], (0.0, 0.0, 0.0), "the mesh itself is untouched")
        other = self._mesh([("", "other"), ("", "another")])
        self.assertIs(face3d.shaped(other, fat=1.0), other, "a mesh without those shapes keeps its shape")
        # (0.72c) the shading directions turn with the shape, as the game's own normal changes say
        lit = self._mesh([("", "fattop"), ("", "pregtop")])
        lit.n = [(0.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
        lit._g["els"].append((face3d.E_MORPH_NORMS, 0, struct.pack("<3f", 1.0, -1.0, 0) * 2))
        lit._g["links"] = [([0, 1, 2, 3],)]
        g = face3d.shaped(lit, fat=1.0)
        self.assertEqual([round(x, 6) for x in g.n[0]], [1.0, 0.0, 0.0], "turned and kept one long")
        self.assertEqual(lit.n[0], (0.0, 1.0, 0.0), "the mesh's own are untouched")

    def test_teen_skeleton_is_the_adult_stretched(self):
        sk = {"root": {"parent": None, "t": (0.0, 0.0, 1.0)}, "spine2": {"parent": "root", "t": (0.0, 0.2, 0.0)},
              "neck": {"parent": "spine2", "t": (0.0, 0.1, 0.0)}, "l_thigh": {"parent": "root", "t": (0.1, 0.0, 0.0)},
              "l_hand_ikctr": {"parent": "root", "t": (0.3, 0.4, 0.5)}, "l_foot": {"parent": "l_thigh", "t": (0.0, 0.4, 0.0)}}
        t = face3d.stretched_skeleton(sk, 0.94)
        self.assertEqual(t["root"]["t"], (0.0, 0.0, 1.0), "the top of the tree isn't moved")
        self.assertAlmostEqual(t["spine2"]["t"][1], 0.2 * (1 - 0.06 * 0.9))
        self.assertAlmostEqual(t["neck"]["t"][1], 0.1 * (1 - 0.06 * 0.25))
        self.assertAlmostEqual(t["l_thigh"]["t"][0], 0.1 * 0.94, msg="the thighs along their own axis")
        self.assertAlmostEqual(t["l_foot"]["t"][1], 0.4 * 0.94, msg="the rest: y, all of it")
        self.assertEqual(t["l_hand_ikctr"]["t"], (0.3, 0.4, 0.5), "IK controls aren't stretched")
        self.assertEqual(sk["neck"]["t"], (0.0, 0.1, 0.0), "the adult's is untouched")

    def test_clips_scale_heights_only(self):
        an = {"ticks": 1000, "bones": {"root_trans": {"pos": [[(0, 1.0)], [(0, 2.0)], [(0, 1.0)]]},
                                       "l_hand_ikctr": {"pos": [[(0, 0.3)], [(0, 0.4)], [(0, 1.2)]]},
                                       "l_foot_ikctr": {"pos": [[(0, 0.1)], [(0, 0.2)], [(0, 0.05)]]}}}
        out = face3d.scaled_anim(an, 0.94)
        self.assertEqual(out["bones"]["root_trans"]["pos"][:2], an["bones"]["root_trans"]["pos"][:2], "travel across the floor kept")
        self.assertAlmostEqual(out["bones"]["root_trans"]["pos"][2][0][1], 0.94)
        self.assertAlmostEqual(out["bones"]["l_hand_ikctr"]["pos"][2][0][1], 1.2 * 0.94)
        self.assertAlmostEqual(out["bones"]["l_hand_ikctr"]["pos"][1][0][1], 0.4 * 0.94, msg="(0.72c) the hand's forward reach too")
        self.assertEqual(out["bones"]["l_hand_ikctr"]["pos"][0], an["bones"]["l_hand_ikctr"]["pos"][0], "its sideways place kept")
        low = face3d.scaled_anim({"ticks": 1000, "bones": {"r_handcontrol0": {"pos": [[(0, 0.1)], [(0, 0.2)], [(0, -0.05)]]}}}, 0.94)
        self.assertEqual(low["bones"]["r_handcontrol0"]["pos"][2], [(0, -0.05)], "a hand target below the floor stays put")
        self.assertEqual(out["bones"]["l_foot_ikctr"], an["bones"]["l_foot_ikctr"], "feet land on the same spots")
        self.assertIs(face3d.scaled_anim(an, 1.0), an)

    def test_regress_tool_passes_ages_as_the_tracker(self):
        """(0.72c) tools/face_regress.py draws each Sim at the age the tracker does (server's FACE3D_STAGE)."""
        import importlib.util
        import server
        spec = importlib.util.spec_from_file_location("face_regress", os.path.join(os.path.dirname(face3d.__file__), "tools", "face_regress.py"))
        fr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fr)
        self.assertEqual(fr.STAGE, server.Handler.FACE3D_STAGE)

    def test_hands_reach_within_25_mm(self):
        """(0.72c) stance_reaches: hands 25 mm (an adult's stretch on a teen ends 21 mm short, as in the game), feet 20."""
        sk = {"l_hand": {"bone": 1}, "l_foot": {"bone": 2}}
        an = {"bones": {"l_handcontrol0": {"pos": [[(0, 0.0)], [(0, 0.0)], [(0, 1.0)]]}, "l_foot_ikctr": {"pos": [[(0, 0.0)], [(0, 0.0)], [(0, 0.0)]]}}, "ik": {}}
        pose = lambda hand, foot: {1: ((0, 0, 0, 1), (0.0, 0.0, 1.0 - hand)), 2: ((0, 0, 0, 1), (0.0, 0.0, foot))}
        self.assertTrue(face3d.stance_reaches(sk, an, pose(0.024, 0.019)))
        self.assertFalse(face3d.stance_reaches(sk, an, pose(0.026, 0.0)))
        self.assertFalse(face3d.stance_reaches(sk, an, pose(0.0, 0.021)))

    def test_elders_as_the_game_has_them(self):
        # Studio 1.04 (R3, checked in game 11 Dec): no stoop added to an adult's clip; an elder's Standing is their own
        # stooped stand; the game's elder idles are offered to elders only
        self.assertFalse(hasattr(face3d, "stooped_anim"))
        stand = dict((k, pats) for k, _, pats in face3d.STANCES)["stand"]
        self.assertEqual(face3d.anim_names(stand, 4, "f")[:2], ["e-pose-neutral-stand-cas_anim", "e-pose-neutral-stand_anim"])
        self.assertTrue(face3d.ELDER_ANIMS <= set(face3d.ANIM_KEYS))

        class P:
            def _anim(self, age, sex, key):
                return True
        self.assertTrue(face3d.ELDER_ANIMS <= set(face3d.Planner.animations(P(), 4, "m")))
        self.assertFalse(face3d.ELDER_ANIMS & set(face3d.Planner.animations(P(), 3, "m")))

    def test_shapes_measure_the_face_itself(self):
        import math
        cols = [[1.0, 0.0, 0.0, 2.0], [0.5, 1.0, 0.0, 0.0], [0.0, 0.0, 3.0, 1.0]]
        gram = [[math.sumprod(a, b) for b in cols] for a in cols]

        class Model:
            ins = type("I", (), {"idx": {"sig": "x"}})()

            def basis(self, age, sex):
                return ["Ccel", "Cmed", "uumodnose"], cols, gram
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            L = face3d.Lookalikes(Model(), d)
            wa, wb = {"Ccel": 1.0, "uumodnose": 0.2}, {"Cmed": 0.7}
            face = lambda w: [sum(w.get(n, 0) * c[r] for n, c in zip(["Ccel", "Cmed", "uumodnose"], cols)) for r in range(4)]
            self.assertAlmostEqual(math.dist(L.shape(wa), L.shape(wb)) / 1000, math.dist(face(wa), face(wb)), places=4)

    def test_nearest_first_and_levels(self):
        shapes = {"a": [0.0, 0.0], "b": [0.0, 0.0], "c": [3.0, 4.0], "d": [30.0, 40.0]}
        near, levels = face3d.nearest(shapes, "a")
        self.assertEqual([g for g, _ in near], ["b", "c", "d"])
        self.assertEqual(near[1][1], 5.0)
        self.assertLessEqual(levels["very"], levels["alike"])
        self.assertEqual(face3d.nearest(shapes, "zz"), (None, None))


class SavedBasesTests(unittest.TestCase):
    """v6.37: the face bases are kept in a file and made again only when the game's 3D files change."""
    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp(prefix="s2t-bases-")
        self.path = self.tmp + "/face3d_bases.bin"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def model(self, sig):
        install = type("Install", (), {"idx": {"sig": sig}})()
        return face3d.FaceModel(install, self.path)

    def test_kept_and_read_back_exactly(self):
        m = self.model([["a.package", 1, 2]])
        m.bases[(3, "f")] = (["Nose", "Chin"], [[0.1, -2.5, 1e-9], [3.0, 0.0, 7.25]], [[1.0, 0.5], [0.5, 2.0]])
        m.bases[(0, "m")] = (["Nose"], [[1.5, 2.5]], [[4.0]])
        m._store_saved()
        again = self.model([["a.package", 1, 2]])
        again._load_saved()
        plain = {k: (names, [list(c) for c in cols], gram) for k, (names, cols, gram) in again._saved.items()}
        self.assertEqual(plain, m.bases)

    def test_made_again_when_the_game_changes_or_the_file_is_damaged(self):
        m = self.model([["a.package", 1, 2]])
        m.bases[(3, "f")] = (["Nose"], [[1.0]], [[1.0]])
        m._store_saved()
        patched = self.model([["a.package", 1, 3]])   # a pack was patched: its date changed
        patched._load_saved()
        self.assertEqual(patched._saved, {})
        with open(self.path, "r+b") as f:
            f.write(b"junk")
        damaged = self.model([["a.package", 1, 2]])
        damaged._load_saved()
        self.assertEqual(damaged._saved, {})



class BirthTests(unittest.TestCase):
    """The Planner's child, with the drawing parts left out (no heads in the fake rig, so no stages are drawn):
    which genes, colours, face parts and sex the game's rules give."""
    from ts2gen import genetics as G
    H = {it["name"]: it["id"] for it in G.GAME_CATALOG["hair"]}
    E = {it["name"]: it["id"] for it in G.GAME_CATALOG["eye"]}
    S = {it["name"]: it["id"] for it in G.GAME_CATALOG["skin"]}

    def setUp(self):
        class Model:
            head = staticmethod(lambda age, sex: None)
        self.p = face3d.Planner.__new__(face3d.Planner)
        self.p.model = Model()
        self.p.hair_plan = lambda *a: {}
        self.rig = {"heads": {}, "vertexBase": {}, "corners": {}}
        self.cat = {k: [dict(it) for it in v] for k, v in self.G.GAME_CATALOG.items()}
        self.db = {"by_stem": {}, "label": {}}

    def sim(self, sex, hair, eyes, skin, dom=""):
        P = {"sex": sex, "shapes": None, "fit": None, "own": None, "tex": None, "style": None, "skin_guid": ""}
        genes = {"raw": {"1": [self.H[hair[0]], self.H[hair[1]]], "3": [self.E[eyes[0]], self.E[eyes[1]]],
                         "2": [self.S[skin], self.S[skin]], "6": [self.S[skin], self.S[skin]], "5": [dom, ""]}}
        return P, genes

    def child(self, seed, a, b, sex=None, opposite=None, copy=None, pin=""):
        slots = {1: (a[0], a[1], "A"), 2: (b[0], b[1], "A" if b is a else "B")}   # one Sim twice: both slots are them
        return self.p._one_child(seed, slots, opposite, sex, self.rig, self.cat, None, "everyday", 0, pin, self.db,
                                 a[0], b[0], 0, 10, copy)

    def test_choosing_the_sex_keeps_the_colours_and_face(self):
        mum = self.sim("f", ["Black", "Blond"], ["Green", "Dark Blue"], "Light", "nose,")
        dad = self.sim("m", ["Red", "Blond"], ["Grey", "Light Blue"], "Dark", "jaw,")
        for seed in range(1, 40):
            boy, girl = self.child(seed, mum, dad, "m"), self.child(seed, mum, dad, "f")
            self.assertEqual((boy["sex"], girl["sex"]), ("m", "f"))
            for k in ("hair", "eyes", "skin", "regions", "dna", "dominant"):
                self.assertEqual(boy[k], girl[k], (seed, k))

    def test_pins_fix_a_face_part(self):
        mum = self.sim("f", ["Black", "Black"], ["Green", "Green"], "Light")
        dad = self.sim("m", ["Red", "Red"], ["Grey", "Grey"], "Dark")
        for seed in range(1, 20):
            kid = self.child(seed, mum, dad, pin="21----")
            self.assertEqual((kid["regions"]["nose"], kid["regions"]["brow"]), ("B", "A"))

    def test_charlatan_makes_the_opposite_sex(self):
        mum = self.sim("f", ["Black", "Black"], ["Green", "Green"], "Light")
        for seed in range(1, 20):
            kid = self.child(seed, mum, mum, opposite=1)
            self.assertEqual(kid["sex"], "m")
            self.assertEqual(set(kid["regions"].values()), {"A"})

    def test_first_born_mode_copies_the_first_child(self):
        mum = self.sim("f", ["Black", "Blond"], ["Green", "Dark Blue"], "Light")
        dad = self.sim("m", ["Red", "Blond"], ["Grey", "Light Blue"], "Dark")
        first = self.sim("f", ["Blond", "Red"], ["Dark Blue", "Grey"], "Medium", "eyes,")
        faces = {(a, s): [[float(a), float(s), 0.0]] for a in (5, 0, 1, 2, 3, 4) for s in (0, 1)}
        copy = (dict(first[0], shapes=faces), first[1])
        for sex in ("m", "f"):
            kid = self.child(7, mum, dad, sex, copy=copy)
            self.assertEqual(kid["sex"], sex)
            self.assertEqual(kid["hair"], "Blond")
            self.assertEqual(kid["eye_name"], "Dark Blue")
            self.assertEqual(kid["skin_name"], "Medium")
            self.assertEqual(kid["dna"]["hair"], ["Blond", "Red"])
            self.assertEqual(kid["dominant"], ["eyes"])
            self.assertEqual(kid["regions"], {})

    def test_stored_faces_used_for_every_age_and_sex(self):
        elder_woman = {"shapes": {(4, 1): [[1.0, 2.0, 3.0]]}, "fit": None}
        self.assertEqual(self.p._shape(elder_woman, 4, 1, self.rig), [[1.0, 2.0, 3.0]])
        self.assertIsNone(self.p._shape(elder_woman, 3, 1, self.rig))     # no stored face and nothing to fit
        plain = {"vertexBase": {"5|0|0|0": [[0.5, 0.5, 0.5]]}}
        self.assertEqual(self.p._shape({"shapes": None, "fit": None}, 5, 0, plain), [[0.5, 0.5, 0.5]])

    def test_baby_stage(self):
        self.assertEqual(face3d.STAGES[0], (5, "Baby"))
        self.assertEqual(face3d.HEAD_PFX[5], "bu")
        # every newborn has the game's plain baby head: no 3D baby, its colours instead
        self.assertEqual(face3d.DRAWN_STAGES[0], (0, "Toddler"))
        self.assertNotIn(5, [a for a, _ in face3d.DRAWN_STAGES])
        mum = self.sim("f", ["Black", "Black"], ["Green", "Green"], "Light")
        dad = self.sim("m", ["Red", "Red"], ["Green", "Green"], "Light")
        self.p._swatches = {("buface-s1", False): "#c79378", ("uuface-eye-green", True): "#355b4e"}
        kid = self.child(3, mum, dad)
        self.assertEqual(kid["baby"], {"skin": ["Light", "#c79378"], "eyes": ["Green", "#355b4e"]})

    def test_swatch_of_an_eye_is_its_iris(self):
        # the eyelid and white are the same in every eye colour's texture: only what differs counts
        lid, white = (200, 150, 140, 255), (230, 230, 230, 255)
        green, brown, blue = (40, 120, 80, 255), (90, 60, 40, 255), (40, 60, 120, 255)
        tex = {"uuface-eye-green": [lid, white, green, green], "uuface-eye-dkbrown": [lid, white, brown, brown],
               "uuface-eye-dkblue": [lid, white, blue, blue], "buface-s1": [(200, 150, 120, 255), (0, 0, 0, 0)]}

        class T:
            def rgba(self, name, want):
                px = tex.get(name)
                return (len(px), 1, bytes(c for p in px for c in p)) if px else None
        self.p.tex = T()
        self.p._swatches = {}
        self.assertEqual(self.p._swatch("uuface-eye-green", eye=True), "#287850")
        self.assertEqual(self.p._swatch("uuface-eye-dkbrown", eye=True), "#5a3c28", "dark brown: told apart from dark blue")
        self.assertEqual(self.p._swatch("buface-s1"), "#c89678", "skin: its solid texels only")
        self.assertIsNone(self.p._swatch("uuface-eye-missing", eye=True))


if __name__ == "__main__":
    unittest.main()
