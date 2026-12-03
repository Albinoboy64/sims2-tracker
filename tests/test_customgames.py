"""Custom neighbourhoods, lots and Sims (7.17, audit WC2-WC8): names in any letter case, a prefix that isn't the
folder's, bigger maps, a Sim carrying thousands of things, the Live link with any folder name, Fresh Maxis start
only for the real thing, and careers from custom content. Made-up files only."""
import os
import struct

from helpers import T, TempCase, objd, package

import bridge
import ccscan
import health
import hoodmap
import hoodversions
import live
import sims2data
from test_build_tables import strings
from test_map import terrain_bytes
from test_moredata import ngbh


def write(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


class FileNames(TempCase):
    """WC2 and WC3."""

    def test_a_lower_case_neighbourhood_file_is_found(self):
        folder = os.path.join(self.hoods_dir, "N900")
        write(os.path.join(folder, "n900_neighborhood.package"))
        self.assertTrue(hoodversions.is_hood_folder(folder))
        self.assertEqual(os.path.basename(sims2data.hood_file(folder)), "n900_neighborhood.package")
        self.assertEqual(sims2data.file_prefix(folder), "n900")
        self.assertNotIn("Empty neighbourhood folder: N900", [f["title"] for f in health.check_location(os.path.dirname(self.hoods_dir))])

    def test_the_prefix_comes_from_the_file_not_the_folder(self):
        folder = os.path.join(self.hoods_dir, "My Hood")
        write(os.path.join(folder, "N001_Neighborhood.package"))
        self.assertEqual(sims2data.file_prefix(folder), "N001")
        self.assertEqual(sims2data.file_prefix(os.path.join(self.hoods_dir, "Empty")), "Empty", "no file yet: the folder's name")


def big_terrain(points):
    head = struct.pack("<IIIIf", hoodmap.T_TERRAIN, 4, 128, 128, 312.5) + struct.pack("<I", 9) + b"Temperate"
    block = struct.pack("<III", 0x6B943B43, 1, 8) + b"c2DArray" + struct.pack("<II", points, points)
    return head + block + struct.pack("<%df" % (points * points), *([300.0] * (points * points)))


class MapSize(TempCase):
    """WC4: the map's size comes from the terrain record; the game's own 129 points read as before."""

    def test_sizes(self):
        self.assertEqual(hoodmap.terrain(terrain_bytes())["size"], [129, 129])
        self.assertEqual(hoodmap.terrain(big_terrain(257))["size"], [257, 257])
        with self.assertRaises(ValueError):
            hoodmap.terrain(big_terrain(257)[:-4])   # the record must hold every point
        too_big = big_terrain(2)[:-8 - 16] + struct.pack("<II", 1100, 1100) + bytes(16)
        with self.assertRaises(ValueError):
            hoodmap.terrain(too_big)

    def test_read_map_gives_tiles_and_places_lots_by_them(self):
        def lots(path, data):
            package(path, [(hoodmap.T_TERRAIN, 0, 1, data, False)])
            hoodmap._CACHE.clear()
            return hoodmap.read_map(path)
        self.assertEqual(lots(os.path.join(self.tmp, "a.package"), terrain_bytes())["tiles"], 128)
        self.assertEqual(lots(os.path.join(self.tmp, "b.package"), big_terrain(257))["tiles"], 256)
        self.assertEqual(hoodmap._box(b"\x02" + struct.pack("<7f", 100, 0, 0, 90, 0, 110, 0), 0, 2560.0)[0], 2460.0)


class BigInventory(TempCase):
    """WC5: a Sim carrying thousands of things no longer makes every Sim's memories unreadable."""

    def test_six_thousand_things(self):
        sims = {0x1D: [(0x1000 + k, [k % 7]) for k in range(6000)], 0x21: [(0xED4CB1A4, [9, 0x1D, 2, 2])]}
        for new in (True, False):
            self.assertEqual(sims2data._sim_tokens(ngbh(new, sims)), sims)
        with self.assertRaises(ValueError):
            sims2data._sim_tokens(ngbh(False, sims)[:-60])


class LiveLinkNames(TempCase):
    """WC6: any folder name, matched only against neighbourhoods the tracker knows."""

    def test_any_prefix_reads(self):
        self.assertEqual(bridge.folder_of("N001_User00011 - Don"), "N001")
        self.assertEqual(bridge.folder_of("My_Hood_User00011 - Don"), "MY_HOOD")
        self.assertIsNone(bridge.folder_of("Social Worker"))
        self.assertIsNone(bridge.folder_of("a/b_User1 - X"), "never anything like a path")

    def test_for_hood_uses_known_neighbourhoods_only(self):
        snap = {"where": "lot", "age": 1.0, "ms": None, "clock": {}, "rels": [],
                "sims": [{"nid": 1, "hood": "MYHOOD", "first": "Don", "person": {}, "motives": {}},
                         {"nid": 2, "hood": "NPC", "first": "Maid", "person": {}, "motives": {}},
                         {"nid": 3, "hood": "NPC", "first": "Cop", "person": {}, "motives": {}}]}
        stored = {"sims": [{"guid": "00000001", "instance": 1}], "families": [], "lots": [], "rels": []}
        known = {"MYHOOD": "1~MyHood"}
        view = live.for_hood(snap, 1, lambda k: stored if k == "1~MyHood" else None, known.get)
        self.assertEqual(view["hood"], "1~MyHood", "the NPCs' prefix isn't a neighbourhood, however many")
        self.assertIn("00000001", view["sims"])


class FreshMaxis(TempCase):
    """WC7: offered only for the game's own neighbourhood, by name when there is one."""

    def test_by_name(self):
        original = os.path.join(self.tmp, "Game", "N001")
        package(os.path.join(original, "N001_Neighborhood.package"), [(sims2data.T_CTSS, 1, 1, strings("Pleasantview"), False)])
        vm = self.manager(originals={"N001": original})
        self.assertTrue(vm.is_maxis(1, "N001", "Pleasantview"))
        self.assertTrue(vm.is_maxis(1, "n001", "pleasantview "))
        self.assertTrue(vm.is_maxis(1, "N001"), "no name: by folder code, as before")
        self.assertFalse(vm.is_maxis(1, "N001", "My Own Town"), "a custom neighbourhood saved as N001")
        self.assertFalse(vm.is_maxis(1, "N009", "Pleasantview"))


class CustomCareers(TempCase):
    """WC8: careers and majors in Downloads are named by the custom content check."""

    def test_names(self):
        package(os.path.join(self.tmp, "Downloads", "career.package"), [
            (T["OBJD"], 0x7F000001, 0x41A7, objd("JobData - Fashion Designer", 0x0ABCDEF1), False),
            (T["OBJD"], 0x7F000002, 0x41A7, objd("Major - Marine Biology", 0x0ABCDEF2), False),
            (T["OBJD"], 0x7F000003, 0x41A7, objd("Chair - Nice", 0x0ABCDEF3), False)])
        rep = ccscan.scan(os.path.join(self.tmp, "Downloads"), None)
        self.assertEqual(rep["custom_names"], {"0abcdef1": "Fashion Designer", "0abcdef2": "Marine Biology"})
