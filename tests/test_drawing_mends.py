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
        # (9.13) from the front only, unless the game's material asks for both sides
        self.assertEqual((face3d.cut_at(127)["front"], "front" in face3d.cut_at(127, True), "front" in face3d.cut_at(0)), (1, False, False))

    def test_which_way_a_material_is_drawn_and_how_many_pictures_are_remembered(self):
        txmt = lambda v: b"x" if v is None else b"".join(bytes([len(w)]) + w for w in (b"stdMatCullMode", v.encode()))
        self.assertEqual([face3d._txmt_both(txmt(v)) for v in ("none", "cullClockwise", None)], [True, False, False])
        pl = types.SimpleNamespace(pngs={})
        with mock.patch.object(face3d, "OB_MAKERS", 3):   # (1656: they were kept for as long as the tracker ran)
            for k in ("ob-a", "ob-b", "ob-c", "ob-a", "ob-d"):
                face3d.Planner._png(pl, k, lambda: (1, 1, 0, b"abcd"))
        self.assertEqual(list(pl._ob_makers), ["ob-c", "ob-a", "ob-d"], "the newest used are the ones kept")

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

    def beside(self, shape, own, n=4):
        """How much of the upstairs wall beside a lower roof is drawn (1: all of it), and the roofs' triangles: two rooms of n by n side by
        side, an upstairs over the first and a roof over the second, and with own one over the upstairs too."""
        a, m, b, top = 12, 12 + n, 12 + 2 * n, 12 + n
        side = [w for w in lotwalls.room_walls(m, a, b, top) if not (w[0][0] == m and w[1][0] == m)]
        walls = [(*w, "ace48517", "2cc64250", s) for s in (0, 1) for w in lotwalls.room_walls(a, a, m, top)] + [(*w, "ace48517", "2cc64250") for w in side]
        floors = {(x, y, s): "acc12d01" for s in (0, 1) for x in range(a, m if s else b) for y in range(a, top)}
        roofs = [((m, a), (b, top), shape)] + ([((a, a), (m, top), shape, 1)] if own else [])
        lot = lotwalls.built_lot(tl.built_template(), "Beside", "", walls, floors, roofs, 0x0CDCC049)
        p = Package("beside", dbpf_write.package_bytes(lot["resources"]))

        class Planner:
            def _png(self, key, maker):
                return True
        planner, at, tris = Planner(), lambda X, Y, Z: (X, Y, Z), []

        def area(roofs=()):   # (of the wall between the two rooms, from the upstairs floor to its ceiling)
            seen, total, gable, tops = [], 0.0, 0.0, []
            with mock.patch.object(face3d, "mesh_json", side_effect=lambda V, uv, T, N: seen.append((V, T, N)) or {}):
                studio.lot_wall_parts(planner, p, studio.lot_levels(p), at, lambda *n: n, roofs=roofs)
            for V, T, N in seen:
                for t in T:
                    c = [V[k] for k in t]
                    if all(abs(v[0] - m) < 0.2 and v[2] > 2.9 for v in c) and abs(N[t[0]][0]) > 0.9:
                        (_, y0, z0), (_, y1, z1), (_, y2, z2) = c
                        size = abs((y1 - y0) * (z2 - z0) - (y2 - y0) * (z1 - z0)) / 2
                        if min(z0, z1, z2) > 5.9:
                            gable += size
                            tops.append(max(z0, z1, z2))
                        elif max(z0, z1, z2) < 6.1:
                            total += size
            self.gable = (gable, max(tops, default=0))   # (the attic wall over it, both sides, and its highest point)
            return total
        with mock.patch.object(studio, "roof_patterns", return_value={0x0CDCC049: "slate"}), mock.patch.object(studio, "_roof_tex", return_value="t"), \
                mock.patch.object(studio, "floor_materials", return_value={}), mock.patch.object(studio, "_cc_cat", return_value={"floormats": {}}), \
                mock.patch.object(studio, "_catalog_scripts", return_value={"walls": {}, "roofs": {}}), mock.patch.object(studio, "_material_tex", return_value="t"):
            studio.lot_view_roofs(planner, p, studio.lot_levels(p), at, tris)
            bare, drawn = area(), area(tris)
        self.assertAlmostEqual(bare, 2 * n * 3, places=3)
        return drawn / bare, tris

    def test_an_upstairs_wall_beside_a_lower_roof_is_drawn_whole(self):
        for shape, n in (("gable", 4), ("hipped", 4), ("mansard", 7)):
            for own in (False, True):   # (the upstairs with a roof of its own, as Roof over the whole house gives it: the wall was still left out)
                with self.subTest(shape, own=own):
                    share, tris = self.beside(shape, own, n)
                    self.assertGreater(share, 0.95)
                    if shape == "gable" and not own:
                        self.assertEqual((min(v[0] for t in tris for v in t), max(v[0] for t in tris for v in t)), (16, 20), "the roof without its eaves")
        # (a lower roof as high as the upstairs walls, or higher: the upper gable's end wall is whole too, and stops at its own roof)
        for n in (6, 8):
            with self.subTest("gable end", n=n):
                _, tris = self.beside("gable", True, n)
                lo, hi = self.gable
                self.assertAlmostEqual(hi, max(v[2] for t in tris for v in t) - studio.LOT_ROOF_GAP, places=3)
                self.assertGreater(lo, 0.93 * n * n / 4 * 2)


if __name__ == "__main__":
    unittest.main()
