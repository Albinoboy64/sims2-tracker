"""(9.11, the last full check of 9.10) What the 3D view drew wrongly: 2380 solid leaves, 2381 a wall beside a lower roof, 2382 a bed's covers."""
import types
import unittest
from unittest import mock

import helpers
import face3d
import test_lots as tl
from dbpf import Package
from studio import dbpf_write, lotwalls
from studio import studio_server as studio


class DrawingMends(helpers.TempCase):
    def test_a_solid_parts_holes_are_left_out(self):
        self.assertEqual(face3d.cut_at(0), {})
        self.assertAlmostEqual(face3d.cut_at(127)["cut"], 127 / 255)

    def test_a_face_held_twice_is_drawn_apart(self):
        sheet = [(0.0, 0.0, 1.0), (1.0, 0.0, 1.0), (0.0, 1.0, 1.0)]
        mesh = types.SimpleNamespace(t=[(0, 1, 2), (3, 5, 4), (6, 7, 8)])
        V = sheet + sheet + [(5.0, 0.0, 0.0), (6.0, 0.0, 0.0), (5.0, 1.0, 0.0)]
        N = [(0.0, 0.0, 1.0)] * 3 + [(0.0, 0.0, -1.0)] * 3 + [(0.0, 0.0, 1.0)] * 3
        got = face3d.drawn_apart(mesh, V, N)
        self.assertEqual([round(v[2], 4) for v in got], [1.002] * 3 + [0.998] * 3 + [0.0] * 3)
        single = types.SimpleNamespace(t=[(0, 1, 2), (6, 7, 8)])
        self.assertIs(face3d.drawn_apart(single, V, N), V, "a mesh with none of these is left as it is")
        self.assertIs(face3d.drawn_apart(mesh, V, [(0.0, 0.0, 1.0)] * 9), V, "and one whose two faces are lit the same way")

    def test_an_upstairs_wall_beside_a_lower_roof_is_drawn_whole(self):
        walls, floors = tl.two_rooms()
        up = [(a, b, "ace48517", "2cc64250", 1) for a, b in lotwalls.room_walls(12, 12, 16, 16)]
        floors = {**floors, **{(x, y, 1): "acc12d01" for x in range(12, 16) for y in range(12, 16)}}
        lot = lotwalls.built_lot(tl.built_template(), "Beside", "", walls + up, floors, [((16, 12), (19, 16), "gable")], 0x0CDCC049)
        p = Package("beside", dbpf_write.package_bytes(lot["resources"]))

        class Planner:
            def _png(self, key, maker):
                return True
        planner, at, tris = Planner(), lambda X, Y, Z: (X, Y, Z), []
        with mock.patch.object(studio, "roof_patterns", return_value={0x0CDCC049: "slate"}), mock.patch.object(studio, "_roof_tex", return_value="t"), \
                mock.patch.object(studio, "floor_materials", return_value={}), mock.patch.object(studio, "_cc_cat", return_value={"floormats": {}}), \
                mock.patch.object(studio, "_catalog_scripts", return_value={"walls": {}, "roofs": {}}), mock.patch.object(studio, "_material_tex", return_value="t"):
            studio.lot_view_roofs(planner, p, studio.lot_levels(p), at, tris)
            self.assertEqual((min(v[0] for t in tris for v in t), max(v[0] for t in tris for v in t)), (16, 19), "the roof without its eaves")
            _, bare = studio.lot_wall_parts(planner, p, studio.lot_levels(p), at, lambda *n: n)
            _, drawn = studio.lot_wall_parts(planner, p, studio.lot_levels(p), at, lambda *n: n, roofs=tris)
        above = lambda ws: sorted(w for w in ws if w[4] > 2.9 and max(w[0], w[2]) <= 16)
        self.assertEqual(len(above(bare)), 16)
        self.assertEqual(above(drawn), above(bare))


if __name__ == "__main__":
    unittest.main()
