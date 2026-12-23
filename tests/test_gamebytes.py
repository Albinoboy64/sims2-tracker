"""The writers' own readings held against the game's files (audit of 8.47, item 31). For lots, made tables and hairstyles
the checker reads a record with the same functions the writer builds it with, so a fault there would pass both checks.
Here every such record in the game's own shipped lots is read and written back, and must come out as the game wrote it:
the one judge that isn't the tracker's own code. Read only; skipped without the Legacy copy."""
import os
import struct
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import dbpf

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection"
LOTS = os.path.join(GAME, "Base", "TSData", "Res", "UserData", "LotCatalog")

try:
    from studio import cc_check, lotmodel, lots, lotsteps, lotthings, lotwalls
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


if __name__ == "__main__":
    unittest.main()
