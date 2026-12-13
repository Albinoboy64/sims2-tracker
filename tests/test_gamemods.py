"""The First-Born Syndrome fix check (gamemods.py): which mods are found in a game's program folder, the owner's
own tick, and EA's own fix if it ever comes. Fake install folders in a temporary folder only."""
import os
import shutil
import tempfile
import unittest

import helpers  # noqa: F401 (puts the app folder on the import path)
import gamemods


class FixCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(gamemods._cache.clear)
        self.addCleanup(gamemods.OFFICIAL_FBS_FIX.clear)

    def install(self, name, files, pack=("EP9",)):
        root = os.path.join(self.tmp, name)
        tsbin = os.path.join(root, *pack, "TSBin")
        os.makedirs(tsbin)
        for f, text in {"Sims2EP9.exe": "MZ", **files}.items():
            with open(os.path.join(tsbin, f), "w") as fh:
                fh.write(text)
        return root

    def test_what_counts_as_a_fix(self):
        cases = {"ext_ini": ({"TS2Extender.ini": "[General]\nVersion=1.0.0\n"}, "extender"),
                 "ext_asi": ({"foo_TS2Extender.asi": "x", "wininet.dll": "x"}, "extender"),
                 "rpc": ({"Sims2RPC.exe": "x", "config.txt": "x"}, "rpc"),
                 "nothing": ({}, None),
                 "loader_only": ({"dsound.dll": "x"}, None)}       # an ASI loader alone isn't a fix
        for name, (files, want) in cases.items():
            st = gamemods.scan(self.install(name, files))
            self.assertEqual(st["fix"], want, name)
        st = gamemods.scan(os.path.join(self.tmp, "ext_ini"))
        self.assertEqual(st["extender_version"], "1.0.0")
        self.assertEqual([f["name"] for f in st["mod_files"]], ["TS2Extender.ini"])
        loader = gamemods.scan(os.path.join(self.tmp, "loader_only"))
        self.assertEqual([f["name"] for f in loader["mod_files"]], ["dsound.dll"])
        self.assertIsNone(gamemods.scan(os.path.join(self.tmp, "ext_asi"))["extender_version"])   # never guessed

    def test_recommended_fixes_suit_the_edition(self):
        """I-GF1/3/6: every entry is complete and linked; each edition sees its own; Body Shop Installer never outside
        the Legacy Collection; only TS2 Extender can show as found; Sim Shadow Fix isn't needed with DXVK."""
        for r in gamemods.RECOMMENDED:
            self.assertTrue(all(r.get(k) for k in ("id", "name", "author", "url", "what", "note", "editions")), r["id"])
            self.assertTrue(r["url"].startswith("https://"), r["id"])
            self.assertTrue(set(r["editions"]) <= set(gamemods.EVERY), r["id"])
            if set(r["editions"]) != set(gamemods.EVERY):
                self.assertTrue(r.get("not_for"), r["id"])
        self.assertEqual(len({r["id"] for r in gamemods.RECOMMENDED}), len(gamemods.RECOMMENDED))

        def status(st):
            return {r["id"]: r["status"] for r in st["recommended"]}
        lc = self.install(os.path.join("steamapps", "common", "The Sims 2 Legacy Collection"), {"TS2Extender.ini": "x", "d3d9.dll": "x"})
        uc = self.install("The Sims 2 Ultimate Collection", {})
        disc = self.install("The Sims 2", {"d3d9.dll": "MZ dxvk-d3d9 2.4"})
        self.assertEqual(status(gamemods.scan(lc)), {"extender": "found", "objlimit": "not_for", "shadow": "not_for",
                                                    "abduction": "for", "s2pci": "for", "bodyshop": "for"})
        self.assertEqual(status(gamemods.scan(uc)), {"extender": "for", "objlimit": "for", "shadow": "for",
                                                    "abduction": "for", "s2pci": "for", "bodyshop": "not_for"})
        self.assertEqual(status(gamemods.scan(disc)), {"extender": "for", "objlimit": "for", "shadow": "not_needed",
                                                      "abduction": "for", "s2pci": "for", "bodyshop": "not_for"})
        # (end plan 1.4) ReShade's Direct3D 9 install puts a d3d9.dll there too: not DXVK, so the shadow fix still suits
        reshade = self.install("The Sims 2 Disc", {"d3d9.dll": "MZ ReShade 6.1"})
        self.assertEqual(status(gamemods.scan(reshade))["shadow"], "for")
        self.assertFalse(gamemods.scan(reshade)["dxvk"])
        unknown = gamemods.recommended({"kind": "unknown-added", "files": [], "extender": False})
        self.assertEqual({r["id"] for r in unknown if r["status"] == "for"}, {"extender", "abduction", "s2pci"})
        self.assertIn("can't tell", next(r for r in unknown if r["id"] == "bodyshop")["why"])
        bs = next(r for r in gamemods.scan(uc)["recommended"] if r["id"] == "bodyshop")
        self.assertIn("stops any other edition", bs["why"])

    def test_steam_legacy_without_a_mod_still_warns(self):
        root = self.install(os.path.join("steamapps", "common", "The Sims 2 Legacy Collection"), {})
        st = gamemods.scan(root)
        self.assertEqual(st["kind"], "legacy-steam")
        self.assertIsNone(st["fix"])

    def test_install_kinds(self):
        self.assertEqual(gamemods.install_kind(r"C:\Program Files\EA Games\The Sims 2 Ultimate Collection"), "ultimate-ea")
        self.assertEqual(gamemods.install_kind(r"C:\Program Files\EA Games\The Sims 2 Legacy Collection"), "legacy-ea")
        self.assertEqual(gamemods.install_kind(r"D:\SteamLibrary\steamapps\common\The Sims 2 Legacy Collection"), "legacy-steam")
        self.assertEqual(gamemods.install_kind(r"C:\Games\The Sims 2"), "disc")

    def test_an_ultimate_copy_under_a_legacy_folder_is_told_by_its_contents(self):
        """Part 9: "legacy" anywhere in the path gave TS2 Extender's Legacy download to an Ultimate Collection copy."""
        root = os.path.join(self.tmp, "Legacy", "The Sims 2 Ultimate Collection")
        for pack in (("Double Deluxe", "Base"), ("Fun with Pets", "SP9")):
            os.makedirs(os.path.join(root, *pack, "TSData"))
        self.assertEqual(gamemods.install_kind(root), "ultimate-ea")
        self.assertEqual(gamemods.extender_zip(gamemods.install_kind(root)), "UC")
        legacy = os.path.join(self.tmp, "Ultimate games", "steamapps", "common", "The Sims 2 Legacy Collection")
        for pack in ("Base", "EP1", "EP9", "SP1"):
            os.makedirs(os.path.join(legacy, pack, "TSData"))
        self.assertEqual(gamemods.install_kind(legacy), "legacy-steam")

    def test_manual_tick(self):
        root = self.install("UC", {}, pack=("Fun with Pets", "SP9"))
        self.assertIsNone(gamemods.scan(root)["fix"])
        st = gamemods.scan(root, confirmed=True)
        self.assertEqual(st["fix"], "manual")
        self.assertTrue(st["confirmed"])
        self.assertTrue(gamemods.setting_key(root).startswith("fbs_fix_confirmed:"))

    def test_official_fix_table(self):
        root = self.install("The Sims 2 Legacy Collection", {})
        self.assertEqual(gamemods.OFFICIAL_FBS_FIX, {}, "no official version fixes it today")
        gamemods.OFFICIAL_FBS_FIX["legacy-ea"] = (0, 0, 0, 0)   # a test entry: any readable version
        exe = os.path.join(root, "EP9", "TSBin", "Sims2EP9.exe")
        orig = gamemods.exe_version
        gamemods.exe_version = lambda p: (1, 2, 0, 0)
        self.addCleanup(setattr, gamemods, "exe_version", orig)
        gamemods._cache.clear()
        st = gamemods.scan(root, exe=exe)
        self.assertEqual(st["fix"], "official")
        self.assertEqual(st["version"], "1.2.0.0")
        gamemods.OFFICIAL_FBS_FIX["legacy-ea"] = (9, 0, 0, 0)    # a newer version than this one
        self.assertIsNone(gamemods.scan(root, exe=exe)["fix"])

    def test_new_files_noticed(self):
        root = self.install("later", {})
        self.assertIsNone(gamemods.scan(root)["fix"])
        tsbin = os.path.join(root, "EP9", "TSBin")
        with open(os.path.join(tsbin, "TS2Extender.ini"), "w") as f:
            f.write("x")
        os.utime(tsbin, (1, 1))   # the folder's own time changes when a file is added
        self.assertEqual(gamemods.scan(root)["fix"], "extender")

    def test_no_install(self):
        st = gamemods.scan(os.path.join(self.tmp, "missing"))
        self.assertIsNone(st["fix"])
        self.assertEqual(st["files"], [])


if __name__ == "__main__":
    unittest.main()
