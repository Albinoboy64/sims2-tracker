"""The small tidy-ups kept in docs/PARKED.md, mended together (26 Dec 2026): each mend with the case it was about.
Temporary folders only."""
import ctypes
import os
import re
import stat
import struct
import subprocess
import threading
import types
import unittest
from unittest import mock

from helpers import TempCase, T, bhav, package

import dbpf
import gamechanges
import hoodversions
import loadorder
import madefiles
import modarchive
import modchanges
import notices
import safefile
import server
import test_texshrink as tt
import texshrink as ts

try:
    from studio import building, cc_check, coverings, dbpf_write, fences, helper, outdoors, sound, studio_server
except ImportError:   # (a copy without Studio)
    building = None

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def write(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return path


def another_drive(test):
    """Every move is taken for one to another drive, so it's copied."""
    real = os.replace

    def replace(a, b):
        if not a.endswith(safefile.TEMP):
            raise OSError(18, "Invalid cross-device link")
        return real(a, b)
    p = mock.patch.object(modchanges.os, "replace", replace)
    p.start()
    test.addCleanup(p.stop)


class Files(TempCase):
    def test_a_read_only_file_moves_to_another_drive(self):
        another_drive(self)
        src, dst = write(os.path.join(self.tmp, "a", "m.package")), os.path.join(self.tmp, "b", "m.package")
        os.chmod(src, stat.S_IREAD)
        modchanges._move_checked(src, dst)
        self.assertEqual((os.path.exists(src), os.path.exists(dst)), (False, True))
        os.chmod(dst, stat.S_IREAD | stat.S_IWRITE)

    def test_a_file_that_cant_be_removed_isnt_left_in_both_places(self):
        another_drive(self)
        src, dst = write(os.path.join(self.tmp, "a", "m.package")), os.path.join(self.tmp, "b", "m.package")
        real = os.remove

        def remove(p):
            if p == src:
                raise PermissionError(13, "in use")
            real(p)
        with mock.patch.object(os, "remove", remove), self.assertRaises(PermissionError):
            modchanges._move_checked(src, dst)
        self.assertEqual((os.path.exists(src), os.path.exists(dst)), (True, False))

    def test_a_folder_with_read_only_files_goes(self):
        d = os.path.join(self.tmp, "gone")
        os.chmod(write(os.path.join(d, "in", "a.txt")), stat.S_IREAD)
        safefile.remove_tree(d)
        self.assertFalse(os.path.exists(d))
        safefile.remove_tree(d)   # (not there: nothing to do)

    def test_a_version_moved_across_drives_is_compared_before_the_original_goes(self):
        src, dst = os.path.join(self.tmp, "N009"), os.path.join(self.tmp, "kept", "N009")
        write(os.path.join(src, "N009_Neighborhood.package"), b"the save")
        real = safefile.copy_shared

        mine = os.path.join(os.path.abspath(self.tmp), "")

        def wrong(s, d):   # (the same size, other bytes; only this test's own files, never another test's thread's)
            real(s, d)
            if os.path.abspath(d).startswith(mine):
                write(d, b"THE SAVE")
        os.makedirs(os.path.dirname(dst))
        with mock.patch.object(safefile, "copy_shared", wrong), self.assertRaisesRegex(ValueError, "didn't check out"):
            hoodversions.copy_tree(src, dst, exact=True)
        self.assertFalse(os.path.exists(dst))
        hoodversions.copy_tree(src, dst, exact=True)
        self.assertTrue(safefile.same_bytes(os.path.join(src, "N009_Neighborhood.package"), os.path.join(dst, "N009_Neighborhood.package")))

    def test_the_watch_leaves_its_handles_while_its_thread_still_runs(self):
        w = notices.DownloadsWatch.__new__(notices.DownloadsWatch)
        w._stop, w._wake, w._lock, w._drop = threading.Event(), None, threading.Lock(), []
        w._handles, closed = {"x": "handle"}, []
        w._close = closed.append
        w._thread = types.SimpleNamespace(join=lambda t: None, is_alive=lambda: True)
        w.stop()
        self.assertEqual(closed, [])
        w._thread.is_alive = lambda: False
        w.stop()
        self.assertEqual(closed, ["handle"])

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_the_game_counts_as_open_when_windows_cant_list_the_programs(self):
        dll = mock.MagicMock()
        dll.EnumProcesses.return_value = 0
        game = (1.0, "C:\\Sims2EP9.exe", 7)
        with mock.patch.object(ctypes, "WinDLL", lambda *a, **k: dll), mock.patch.object(server, "_last_game", [game]):
            self.assertEqual(server.running_game_process(), game)


class Mods(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        self.mod = package(os.path.join(self.dl, "a.package"), [(T["BHAV"], 1, 1, bhav("A"), False)])
        self.changes = modchanges.Changes(self.data)

    def test_the_record_is_in_the_order_the_game_reads(self):
        for n in ("Z_last.package", "[top].package", "b.package", "ß.package"):
            write(os.path.join(self.dl, n))
        rels = [r[0] for r in modchanges.snapshot(self.dl)]
        self.assertEqual(rels, sorted(rels, key=loadorder.key))
        self.assertLess(rels.index("Z_last.package"), rels.index("[top].package"), "_ and [ come after the letters")

    def test_undo_says_where_a_kept_mod_went_when_the_set_couldnt_close(self):
        self.changes.put_aside(self.inst, self.dl, ["a.package"], "test")
        arch = modarchive.Archive(self.data)

        def refuse(path, warn=True):
            raise ValueError("Windows couldn't move it to the Recycle Bin, so it was kept.")
        with mock.patch.object(hoodversions, "recycle", refuse):
            with self.assertRaises(ValueError):
                self.changes.confirm(self.inst, keep=lambda e, path: arch.add(self.inst, path, e["rel"]))
            got = self.changes.undo(self.inst)
        self.assertIn("a.package is in the Mod Archive", got["differences"])
        self.assertFalse([d for d in got["differences"] if "missing" in d])

    def test_a_damaged_kept_copy_never_costs_the_good_one(self):
        arch = modarchive.Archive(self.data)
        with open(self.mod, "rb") as f:
            good = f.read()
        first = arch.add(self.inst, self.mod, "a.package")
        write(arch.get(first["id"])["path"], b"damaged")
        again = write(os.path.join(self.tmp, "again.package"), good)
        kept = arch.get(arch.add(self.inst, again, "a.package")["id"])["path"]
        with open(kept, "rb") as f:
            self.assertEqual(f.read(), good)

    def test_a_large_size_an_older_texture_names_stays(self):
        side, top = 2048, "##0x1c050000!Both_lifo"
        lv = tt.levels_for(4, side)
        old = bytearray(tt.txtr_bytes("b_txtr", side, side, 4, lv[:-1] + [top]))
        at = old.index(struct.pack("<2I", ts.T_TXTR, 9))
        old[at + 4:at + 8] = struct.pack("<I", 7)   # (layout 7: the tracker doesn't rewrite it)
        src, dst = os.path.join(self.tmp, "in.package"), os.path.join(self.tmp, "out.package")
        import pkgwrite
        write(src, pkgwrite.package_bytes([(ts.T_TXTR, 0x1C050000, 1, 0, tt.txtr_bytes("a_txtr", side, side, 4, lv[:-1] + [top])), (ts.T_TXTR, 0x1C050000, 2, 0, bytes(old)),
                                           (ts.T_LIFO, 0x1C050000, 3, 0, tt.lifo_bytes(top, side, side, lv[-1]))]))
        self.assertTrue(ts.shrink(src, dst)["textures"])
        self.assertIn(3, {e[2] for e in dbpf.Package(dst).entries})


@unittest.skipIf(building is None, "Studio isn't part of this copy")
class Studio(TempCase):
    def test_something_cut_short_can_be_undone_once_its_file_is_there(self):
        rows = [{"file": "cx_00000001.package", "place": "lotcatalog", "what": "Elm", "made": 5, "state": "pending"},
                {"file": "cx_00000002.package", "place": "lotcatalog", "what": "Oak", "made": 6, "state": "pending"}]
        write(os.path.join(self.game, "LotCatalog", "cx_00000001.package"))
        made = types.SimpleNamespace(manifest=lambda: {"made": rows}, lot_bin=os.path.join(self.game, "LotCatalog"))
        self.assertEqual([r["what"] for r in studio_server._lot_made(made, "")], ["Elm"])
        with mock.patch.object(madefiles, "all_made", lambda *a: rows):
            got = gamechanges._made(self.data, self.game, True, 100)
        self.assertEqual([(r["what"], r["undo"]["file"]) for r in got], [("Lot Elm put in the lot bin", "cx_00000001.package")])

    def test_what_one_check_allows_isnt_there_for_the_next(self):
        kept = cc_check.World(game={(1, 2, 3, 0)}, downloads={})
        one = kept.for_one_check()
        one.add_copied([b"a mesh"])
        one.allow_objects("o", "s")
        one.add_worn([1])
        one.made_fences = "fences"
        two = kept.for_one_check()
        self.assertEqual((two.copied, two.made_objects, two.worn, two.made_fences), (set(), None, [], None))
        before = kept.added
        one.add_download((9, 9, 9, 0), "new.package")   # (a save's own file is seen by every later check, and counted)
        self.assertEqual((kept.added, two.clash(9, 9)), (before + 1, "new.package"))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_one_lock_for_a_folder_and_a_link_to_it(self):
        link = os.path.join(self.tmp, "link")
        subprocess.run(["cmd", "/c", "mklink", "/J", link, self.game], check=True, capture_output=True)
        self.addCleanup(os.rmdir, link)
        said = []

        def other():
            try:
                with dbpf_write._game_lock(link, "save it", 0.1):
                    said.append("in")
            except dbpf_write.Refused as e:
                said.append(str(e))
        with dbpf_write._game_lock(self.game, "save it", 1):
            t = threading.Thread(target=other)
            t.start()
            t.join(10)
        self.assertIn("another copy of the tracker is busy", said[0])

    def test_a_name_whose_catalogue_number_is_taken_steps_on(self):
        for kind, free in ((coverings.COVER, lambda clash: coverings.free_name("s2t_a", clash)), (fences.FENCE, lambda clash: fences._free("s2t_a", [], clash)),
                           (outdoors.ROOF, lambda clash: outdoors._free_name("s2t_a", [], clash, outdoors.ROOF))):
            for t in (kind, coverings.STRINGSET):
                taken = {(t, coverings.entry_instance("s2t_a"))}
                self.assertEqual(free(lambda *k, taken=taken: k in taken), "s2t_a_2")

    def test_a_shopping_centre_is_refused_at_once(self):
        sizes = [{"kind": "community", "width": 60, "depth": 60}]
        with mock.patch.object(building, "tiles_of", side_effect=AssertionError("its tiles were worked out")), \
                self.assertRaisesRegex(building.Bad, "it's 400 by 300 tiles"):
            building.proposal({"outline": [(0, 0), (0, 300), (400, 300), (400, 0)], "kind": "retail"}, sizes, kind="community", turn=0)

    def test_a_helper_stopped_before_it_started_is_stopped(self):
        job, killed = "0" * 16, []
        p = types.SimpleNamespace(stdout=iter(()), wait=lambda: None, returncode=0, poll=lambda: None, pid=0)
        with mock.patch.dict(helper._job, {"job": job, "state": "running", "error": ""}, clear=True), mock.patch.object(helper, "_kill_tree", killed.append):
            helper.cancel(job)   # (nothing started yet to stop)
            with mock.patch.object(helper.subprocess, "Popen", lambda *a, **k: p):
                helper._run(job, ["x"], self.tmp)
            self.assertEqual((killed[-1], helper._job["state"], helper._job["error"]), (p, "error", "it was stopped"))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_the_speex_library_is_let_go_and_loads_again(self):
        self.assertIsNotNone(sound._lib())
        loaded = ctypes.WinDLL("kernel32").GetModuleHandleW
        loaded.restype, loaded.argtypes = ctypes.c_void_p, (ctypes.c_wchar_p,)
        name = os.path.basename(sound.SPEEX_DLL)
        while loaded(name):   # (once for each time it was loaded: here only once)
            sound.let_go()
            self.assertIsNone(sound._speex["lib"])
            break
        self.assertFalse(loaded(name), "still holding its folder")
        self.assertIsNotNone(sound._lib())

    def test_clothes_added_while_its_open_can_be_started_from(self):
        """Hair and clothes put in Downloads later weren't in Make for the game's list until the tracker started again."""
        def idx(*names):
            return {"outfits": {n: (n, 0, 8, 1, 0, 4, 0) for n in names}, "gzps": {}, "pkgs": ["x.package"]}
        planner = types.SimpleNamespace(install=types.SimpleNamespace(idx=idx("afbodydress_red")))
        ready = (planner, None, types.SimpleNamespace(downloads="d"))
        with mock.patch.object(studio_server, "_make_ready", return_value=ready), mock.patch.object(studio_server, "_cc_file", return_value=""):
            def listed(kind="clothes"):
                return [x["key"] for x in studio_server.make_items(None, None, {"kind": [kind], "hood": ["x"]})["items"]]
            self.assertEqual(listed(), ["afbodydress_red"])
            planner._studio_lists["make_items"]["furniture"] = kept = []
            planner.install.idx = idx("afbodydress_red", "afbodydress_blue")
            self.assertEqual(sorted(listed()), ["afbodydress_blue", "afbodydress_red"])
            self.assertIs(planner._studio_lists["make_items"]["furniture"], kept, "what Downloads has no part in isn't read again")

    def test_downloads_have_a_list_of_their_own(self):
        """1071: the game's own were listed first and the list cut at 400, so From Downloads showed none; and a file just added wasn't read."""
        outfits = {"g%04d" % n: ("afbodydress_red", 0, 8, 1, 0, 4, 0) for n in range(studio_server.MAKE_LIST_MAX + 5)}
        outfits.update({"1c050000:00000001": ("s2t_bea_bodydress_2a5adc_0", 1, 8, 1, 0, 4, 0), "1c050000:00000002": ("casie_afbodygown_red", 1, 8, 1, 0, 4, 0)})
        fam = "1f81d7fd-60f4-4f94-bd34-66d4b6c67ff7"
        hair = lambda name, ages, pkg, tone=2: (name, pkg, fam, ages, [["hair", 2]], 0, 895, 1, "0000000%d-0000-0000-0000-000000000000" % tone)   # noqa: E731
        gzps = {"2c17b74a:00000001": hair("afhairbob_brown", 8, 0), "1c050000:00000011": hair("s2t_bea_hairbob_2a5adc_s_0", 8, 1), "1c050000:00000012": hair("s2t_bea_hairbob_2a5adc_s_1", 4, 1),
                "1c050000:00000021": ("s2t_fay_hathatbaker_2a5adc_s_0", 2, fam, 8, [["hat", 2]], 10, 895, 1, "00000002-0000-0000-0000-000000000000")}
        now, read = {"pkgs": ["game", "cc"], "cc_from": 1, "outfits": {}, "gzps": {}}, []

        class Install:
            idx = dict(now)

            def ready(self, downloads):
                read.append((downloads, planner._work.locked()))
                self.idx = dict(now, outfits=outfits, gzps=gzps)
        planner = types.SimpleNamespace(install=Install(), _hair_db=lambda: {"parts": [
            {"key": k, "name": v[0], "sex": "f", "stem": "bob", "colour": "brown", "clone": False, "ages": v[3]} for k, v in planner.install.idx["gzps"].items() if v[0].startswith("af")]})
        with mock.patch.object(studio_server, "_make_ready", return_value=(planner, None, types.SimpleNamespace(downloads="d"))), \
                mock.patch.object(studio_server, "_recolour_source", return_value=types.SimpleNamespace(catalogue=lambda k: ({}, []) if k.startswith("2c") else None)), \
                mock.patch.object(studio_server, "_cc_file", lambda _p, pi, _d=None: "Sims 2 Tracker made\\Sims 2 Tracker %s.package" % ("Bea", "Fay's hat")[pi - 1] if pi else ""):
            def listed(kind, frm):
                got = studio_server.make_items(None, None, {"kind": [kind], "hood": ["x"], "from": [frm]})
                return got["total"], [(x["label"], x["key"]) for x in got["items"]]
            self.assertEqual(listed("clothes", "downloads"), (2, [("Bea", "1c050000:00000001"), ("Gown, red", "1c050000:00000002")]))
            self.assertEqual(read, [("d", True)], "Downloads read, while nothing else reads the game's files")
            self.assertEqual(listed("clothes", "game")[0], studio_server.MAKE_LIST_MAX + 5)
            self.assertEqual(listed("clothes", "")[0], studio_server.MAKE_LIST_MAX + 7)
            self.assertEqual(listed("hair", "downloads"), (2, [("Bea, brown", "1c050000:00000011"), ("Fay's hat, brown", "1c050000:00000021")]), "(1089) hair made in Studio, once for all its ages; 1133: hats too")
            self.assertEqual(listed("hair", "game")[1], [("Bob, brown", "2c17b74a:00000001")])

    def test_colours_the_games_names_shorten_are_said_whole(self):
        said = studio_server._clothes_label
        self.assertEqual((said("efbodysuit_dkblue"), said("ambottomshorts_ltgray")), ("Suit, dark blue", "Shorts, light grey"))

    def test_the_games_names_are_split_where_the_words_are(self):
        """(1133) The longest word at each point left the wrong letters over."""
        self.assertEqual([studio_server._clothes_label(n) for n in ("ambodybandcollarsuit_black", "afbodymandarinjacketcapri_red", "afbottomflairedpantssandals_bluejeans", "amtopshortsleevecollar_red",
                                                                    "cfbodydressshortbell_bandwstripegoth", "aftopvnecklongsleeve_orange", "afbodyzzq_red")],
                         ["Band collar suit, black", "Mandarin jacket capri, red", "Flaired pants sandals, blue jeans", "Short sleeve collar, red",
                          "Dress short bell, black and white stripe goth", "Vneck long sleeve, orange", "Zzq, red"])
        split = lambda *names: [studio_server._split_words(n) for n in names]   # noqa: E731
        self.assertEqual(split("panda", "momtailored", "tuxedo", "bandana", "handkerchief", "pantsuit"), ["panda", "mom tailored", "tuxedo", "bandana", "handkerchief", "pantsuit"], "1146")
        self.assertEqual(split("shirtqzisvk", "qzisvk"), ["shirt qzisvk", "qzisvk"], "a word that isn't known stays whole, whatever short words are in it")

    def test_hair_and_things_are_split_as_clothes_are(self):
        """(1171, 1176, 1180) Hair, hats and the things on a lot went by the longest word at each point ("Rose ttes", "bear d", "Arm oire moroccan"),
        and Scene's lists of clothes split nothing."""
        self.assertEqual([studio_server._hair_words(x) for x in ("rosettes", "beard", "artsy", "dreadsbandmaroon", "messysideknot", "ponypuff__black", "ballcapup")],
                         ["Rosettes", "Beard", "Artsy", "Dreads band maroon", "Messy side knot", "Pony puff black", "Ball cap up"])
        self.assertEqual([studio_server._words(x) for x in ("armoiremoroccan", "tableendoctagonal", "sculpturecanister", "cardboardbox", "tiled2wide", "zqxvware", "deco70s")],
                         ["Armoire moroccan", "Table end octagonal", "Sculpture canister", "Cardboard box", "Tiled 2 wide", "Zqxvware", "Deco 70s"])
        self.assertEqual(studio_server.wear_labels(["afbodyblousedwaist_blackunderthings", "CASIE_aftopgranitelady_teal", "amhairhatbeardgenie_beard_black", "efhairpagepunk_pink_clone",
                                                    "afhairhat_ep6_pirate_black", "amber dress", "My new skirt", None]),
                         {"afbodyblousedwaist_blackunderthings": "Bloused waist, black underthings", "CASIE_aftopgranitelady_teal": "Granite lady, teal",
                          "amhairhatbeardgenie_beard_black": "Beard genie hat, beard, black", "efhairpagepunk_pink_clone": "Page punk, pink", "afhairhat_ep6_pirate_black": "Pirate hat, black"},
                         "a creator's own name is left as it is")
        self.assertEqual(studio_server.wear_labels(["s2t_annasred_afbody_s_0", "s2t_b"], {"s2t_annasred_afbody_s_0": "Sims 2 Tracker made/Sims 2 Tracker Anna's red outfit.package", "s2t_b": ""}),
                         {"s2t_annasred_afbody_s_0": "Anna's red"}, "(2341) one made here is named as the player named it")

    def test_a_word_that_isnt_listed_keeps_its_end(self):
        """(1157) 8.83's longer list broke names that were whole: "gra night", "lad y", "zip per", "sun glass es"."""
        split = lambda words, *names: [studio_server._split_words(n, words) for n in names]   # noqa: E731
        few = "long top dress shirt black sun glass zip lad sleeve pearl hip mod no is un and nite tan mid blue dk vneck n v".split()
        self.assertEqual(split(few, "granite", "lady", "zipper", "sunglasses", "pearls", "hipster", "nose", "hand", "tartan", "middle"),
                         ["granite", "lady", "zipper", "sunglasses", "pearls", "hipster", "nose", "hand", "tartan", "middle"])
        self.assertEqual(split(few, "longladydress", "blackzippertop", "longanorak", "zoeshirt", "blacknblue", "blackvshirt", "dkblue", "nite", "dress2top"),
                         ["long lady dress", "black zipper top", "long anorak", "zoe shirt", "black n blue", "black v shirt", "dark blue", "night", "dress 2 top"],
                         "everyday words stay by themselves, and so does a letter that isn't an ending")
        whole = "granite lady ladies nose model fitted linen stars pearls zipper joggers hipster sunglasses hand strand brand island android standard".split()
        self.assertEqual(split(None, *whole), whole)
        self.assertEqual([studio_server._split_words(n, w, loose=True) for n, w in (("eyeshadowngreen", studio_server.MAKEUP_WORDS), ("eyeglassesthickrims", studio_server.ACCESSORY_WORDS), ("drenchedp", studio_server.MAKEUP_WORDS))],
                         ["eyeshadow n green", "eyeglasses thick rims", "drenched p"], "a short piece means something in these names")

    def test_names_that_are_right_stay_right(self):
        """(1201) Three releases running, mending some names broke others: every name the checks have found wrong, and right ones like them. A mend
        that changes one of these isn't one."""
        for say, names in ((studio_server._words, """Pool table european/Poster movies/Door sliding 2 tile fusuma/Fence deck aged wood gate one tile/Painting sunset/Painting wedding signatures
                Sculpture ceiling utensils/Sculpture kitchen utensils/Rug welcomemat seasons/Rug logo retail/Rug molecule tech/Rug tatami 2 tile/Rug persian/Table end triangular tile
                Trash can community/Hot spring/Accessory toy material/Accessory hoe/Accessory fishing rod/Accessory simolean/Food breakfast drink/Food juice drink/Food cookies bag/Food chip bag
                Food eat toddler and bowl/Food cook spaghetti/Food display freezer bin empty/Toy xylophone/Window gothic stain glass/Career surgical dummy/Memory exchanger/Shrub creeping phlox
                Armoire moroccan/Chair recliner value/Chimney two tile smooth/Lighting street light wooden/Fence tropical x dark post/Fountain tiered garden/Water wiggler evil/Loveseat atomic age
                Bathtub clawfoot/Painting treasure map/Plumbob ufo/Counter industrial no door no drawer/Fence partition atomic age aqua post/Bookcase goth/Column connecting storybook"""),
                (lambda n: studio_server._clothes_label("aftop" + n), """Pool boxers/Dice boxers/Olive kaz/Pastel dreams/Lacy lingerie/Lots pockets/Asha/Wanda/Amanda/Sophia/Granite/Lady/Zipper/Panther/Bandana
                Velma silk/Saree silk/Kurta silk/Boho lace/Dressing gown/Understated/Vneck long sleeve/Smart shirt/Mandarin/Sweater vest collar shirt/Jogger pants/Cardigan/Anorak"""),
                (studio_server._hair_words, """Layered long/Mohawk tall/Crown king/Updo elegant/Wavy medium/Buzz cut/Afro big/Bob curly/Pirate bandana/Beard/Artsy/Rosettes/Cornrows long/Dreads band maroon""")):
            for want in re.split(r"/|\n\s*", names):
                with self.subTest(want):
                    self.assertEqual(say(want.lower().replace(" ", "")), want)
        self.assertEqual([studio_server._clothes_label(n) for n in ("asha_nighttop_red", "ammechanic_dkblue", "afbodypajamas_ltblue", "amsuit_red", "aftee_red")],
                         ["Asha, night top red", "Mechanic, dark blue", "Pyjamas, light blue", "Suit, red", "Tee, red"])   # (1331)
        # (1233: two letters like the game's age and sex, at the start of a creator's own name, stay; 1232, 1280: the game's that no rule gets right)
        self.assertEqual([studio_server._clothes_label(n) for n in ("cuteskirt_pink", "emma_top_01", "amanda_dress_01", "puffsleeve_white", "dudalmatian", "fubodycat", "lubodydogsmall",
                                                                    "afbodyhipbootiscool", "aftopshirt_bloodred")],
                         ["Cute skirt, pink", "Emma, top 01", "Amanda, dress 01", "Puff sleeve, white", "Dalmatian", "Cat", "Dog small", "Hip boot is cool", "Shirt, blood red"])
        self.assertEqual([studio_server._hair_words(n) for n in ("pinkonblack", "blendblond", "updoo", "dreadlocklong", "tophat")], ["Pink on black", "Blended blond", "Updo", "Dreadlocks long", "Top hat"])
        self.assertEqual(studio_server.wear_labels(["asha_nighttop_red", "aftopshirt_red", "myhair_red", "s2t_x"]), {"asha_nighttop_red": "Asha, night top red", "aftopshirt_red": "Shirt, red"},
                         "the wardrobe says a creator's clothes as Make for the game does")
        # (28 Dec) the names of things, all read through: joined, shortened and misspelt in the files, and with their pack's number
        self.assertEqual([studio_server._words(n) for n in ("fountainmonekyruins", "sculpturecdrack", "awningroundbluestripesqcross", "fencemodulareuroep2darkredpost", "paintingmrbadger", "tablechabudai1x1", "sheep2",
                                                            "platterchipsandplate", "paintingstilllife", "signoutofstockwall", "chairlivingumwineglass", "neighborhoodtreeep1walnut", "teensocialrouter", "djboothnew")],
                         ["Fountain monkey ruins", "Sculpture CD rack", "Awning round blue stripe quarter cross", "Fence modular euro dark red post", "Painting Mr Badger", "Table chabudai 1 x 1", "Sheep 2",
                          "Platter chips and plate", "Painting still life", "Sign out of stock wall", "Chair living wineglass", "Neighbourhood tree walnut", "Teen social router", "DJ booth new"])
        self.assertEqual([studio_server._words(n) for n in ("relationships", "sometimes", "throwaway", "impressions")], ["Relationships", "Sometimes", "Throwaway", "Impressions"])
        self.assertEqual([studio_server._makeup_label({"name": n, "type": "overlay"}) for n in ("uuface_lipdrenchedp", "uuface_mustache_black", "uuface_lip_dullred")], ["Drenched", "Moustache, black", "Dull red"])
        self.assertEqual(studio_server._accessory_label({"name": "cfacclbraceletcuffcpiece_gem"}), "Left bracelet cuff, gem")

    def test_the_new_names_rule_breaks_no_whole_word(self):
        """2101: the words and shorthand added for the game's names were found inside other words: "Controller emporary chair"."""
        right = ("Contemporary chair", "Continental bed", "Lighting controller", "North corner", "Porch cross", "Couch corner", "Church cross", "Cloth corner", "Earth corner",
                 "Garland tinsel", "Bookthick", "Passage door", "Electricity meter", "Constructionsite", "Mechanical clock", "Temperature gauge", "Chinoise cabinet", "Nineteen sofa",
                 "Agricultural lamp", "Feedback table", "Toolshed", "Biosignature")
        self.assertEqual([studio_server._words(n.lower().replace(" ", "")) for n in right], list(right))
        # (2102: the awning's Midas, not "mid ash"; 2103: "ep2" by itself had no name)
        self.assertEqual([studio_server._words(n) for n in ("awningstorybookmidasht", "awningstorybookmidasqt", "midashcorner", "midashcross", "midasqcross", "ep2", "ashpilesim", "cinematiccrane", "bossscenariosuccess")],
                         ["Awning storybook Midas half T", "Awning storybook Midas quarter T", "Midas half corner", "Midas half cross", "Midas quarter cross", "Ep2", "Ash pile Sim", "Cinematic crane", "Boss scenario success"])
        self.assertEqual([studio_server._makeup_label({"name": n, "type": "overlay"}) for n in ("uuface_lipdrenchedpink", "uuface_lipdrenchedp")], ["Drenched pink", "Drenched"])
        self.assertEqual([k for k, v in studio_server.SAID.items() if not re.fullmatch("[a-z]+", k) or not re.fullmatch("[a-z ]+", v)], [])

    def test_a_missing_part_of_the_games_is_said_plainly(self):
        """1148: "a list of parts needs a material (ID FF6DFBDC) that isn't in the package, the game or Downloads"."""
        was = "a list of parts needs a material (ID FF6DFBDC) that isn't in the package, the game or Downloads."
        now = "needs a material (ID FF6DFBDC) that's missing from the game's own files and Downloads, so it can't be coloured."
        said = studio_server._missing_said
        self.assertEqual((said("Couldn't save the item: " + was, "recolour"), said("A" + was[1:], "recolour")), ("Couldn't save the item: it " + now, "It " + now))
        self.assertEqual((said(was, "furniture"), said("The Sims 2 is open.", "recolour")), (was, "The Sims 2 is open."))

    def test_a_move_that_didnt_match_says_so(self):
        """1083: the copy of a read-only file is read-only, so clearing it away failed and hid what was wrong."""
        src, dst = os.path.join(self.tmp, "a.package"), os.path.join(self.tmp, "there", "a.package")
        with open(src, "wb") as f:
            f.write(b"x" * 50)
        os.chmod(src, 0o444)
        try:
            with mock.patch.object(modchanges.safefile, "same_volume", return_value=False), mock.patch.object(modchanges, "sha256", side_effect=["1", "2"]), \
                    self.assertRaisesRegex(OSError, "The copy didn't match the original"):
                modchanges._move_checked(src, dst)
            self.assertEqual((os.listdir(os.path.dirname(dst)), os.path.isfile(src)), ([], True))
        finally:
            os.chmod(src, 0o666)

    def test_a_neighbourhood_that_isnt_text_is_an_unknown_one(self):
        """A request whose neighbourhood was a number or a list answered with a fault of the tracker's own."""
        h = types.SimpleNamespace(store=types.SimpleNamespace(stamp=lambda k: 1))
        self.assertEqual([server.Handler._hood(h, x) for x in (5, ["1~N001"], {}, None, True, "1~N001")], [None] * 5 + ["1~N001"])

    def test_a_shared_video_has_to_be_one(self):
        """A shared .webm's first bytes weren't looked at, as an .mp4's were."""
        from studio import sharing
        from studio import share

        class Shared:
            def __init__(self, **files):
                self.files = {k + ".webm": v for k, v in files.items()}
            names = staticmethod(lambda _start: [])
            json = staticmethod(lambda _name, other=None: other)

            def _stream(self, n):
                return iter([self.files[n]])
        real = bytes((0x1A, 0x45, 0xDF, 0xA3)) + bytes(40)
        with mock.patch.multiple(sharing, _read_photo_sims=mock.DEFAULT, _read_recipes=mock.DEFAULT):
            self.assertTrue(sharing.check_contents(Shared(clip=real)))
            with self.assertRaisesRegex(share.ShareError, "isn't a video"):
                sharing.check_contents(Shared(clip=b"MZ" + bytes(40)))

    def test_every_view_of_the_scene_knows_its_lot(self):
        """328: Walls (cut away, down) reached the stage and videos from Scene, but not a saved picture or a music video."""
        seen = 0
        for folder, _, names in os.walk(os.path.join(ROOT, "studio", "web")):
            for n in names:
                if n.endswith(".js"):
                    with open(os.path.join(folder, n), encoding="utf-8") as f:
                        for m in re.finditer(r"S3View\([^;]*?backdrop: ?[^;]*?\}\);", f.read()):
                            seen += 1
                            self.assertRegex(m.group(0), r"\blot: ", n)
                            self.assertRegex(m.group(0), r"\bwide: ", n)
        self.assertEqual(seen, 4)


if __name__ == "__main__":
    unittest.main()
