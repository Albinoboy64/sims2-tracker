"""Recommended fixes and gameplay mods known by their contents (I-GF2), fixes made for the other edition (I-CC9), and
Visible Hood FX (gameplay mods by name): knownmods' versions by part hashes, ccscan's material shaders, gamemods'
program files next to the game (by SHA-256, then by name) and Body Shop Installer's folder. Made-up packages and files
in temporary folders only: the tables' real hashes are swapped for the made-up files' own, so no mod file is in the repo."""
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from helpers import T, TempCase, bhav, package

import ccscan
import gamemods
import knownmods
import server

MATSHAD, SHADER_GROUP = ccscan.T["MATSHAD"], 0x1C0532FA
SHADOW, VHFX_A, VHFX_B = 0xFF03CFFC, 0xFF439C10, 0xFF9BE488
ABD = 0x7FFEA664


def shader(text):
    return text.encode().ljust(80, b"\0")


def digests(path):
    rec = ccscan.read_package(path)
    return [b[3] for b in rec["beh"]] + [x[4] for x in rec["shader"]]


class Shaders(TempCase):
    """ccscan.read_package keeps each material shader's key and hash (a new field, cache version 4)."""

    def test_shaders_are_recorded_and_capped(self):
        p = package(os.path.join(self.tmp, "a.package"), [(MATSHAD, SHADER_GROUP, SHADOW, shader("dark"), False),
                                                         (T["BHAV"], 0x7F000001, 0x1001, bhav("Test"), False)])
        rec = ccscan.read_package(p)
        self.assertEqual([x[:4] for x in rec["shader"]], [[MATSHAD, SHADER_GROUP, SHADOW, 0]])
        self.assertEqual(rec["loose"], [[T["BHAV"], 0x1001]])   # a shader isn't counted with the scene parts
        self.assertEqual(ccscan._record(rec)[3]["shader"][0][:3], (MATSHAD, SHADER_GROUP, SHADOW))
        many = package(os.path.join(self.tmp, "many.package"),
                       [(MATSHAD, SHADER_GROUP, i, shader(str(i)), False) for i in range(ccscan.MAX_SHADERS + 5)])
        self.assertEqual(len(ccscan.read_package(many)["shader"]), ccscan.MAX_SHADERS)
        self.assertEqual(ccscan.CACHE_VERSION, 4)


class KnownFixes(TempCase):
    """knownmods: versions by their exact parts, the edition each suits, one choice only, and the program file."""

    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.tmp, "Downloads")
        os.makedirs(self.dl)
        mk = lambda name, res: package(os.path.join(self.tmp, name), res)
        self.dark = mk("dark.package", [(MATSHAD, SHADER_GROUP, SHADOW, shader("dark"), False)])
        self.light = mk("light.package", [(MATSHAD, SHADER_GROUP, SHADOW, shader("light"), False)])
        abd = lambda d: [(T["TTAB"], ABD, 0x81, b"tree table".ljust(64, b"\0"), False),
                         (T["BHAV"], ABD, 0x203A, bhav("Summon", d), False), (T["BHAV"], ABD, 0x2036, bhav("Telescope"), False)]
        self.abd_a, self.abd_b = mk("abd_a.package", abd(b"\x01")), mk("abd_b.package", abd(b"\x02"))
        self.abd_cut = mk("abd_cut.package", abd(b"\x01")[::2])    # the tree table and the telescope only
        self.vh = mk("vh.package", [(MATSHAD, SHADER_GROUP, VHFX_A, shader("vh a"), False),
                                    (MATSHAD, SHADER_GROUP, VHFX_B, shader("vh b"), False)])
        d = {n: digests(p) for n, p in (("dark", self.dark), ("light", self.light), ("a", self.abd_a), ("b", self.abd_b), ("vh", self.vh))}
        patch = {"nopke_shadow": {"dark": set(d["dark"]), "light": set(d["light"])},
                 "kestrellyn_abduction": {"everyone": set(d["a"]), "finish first": set(d["b"])},
                 "spock_vhfx_shaders": {"Maxis": set(d["vh"])}}
        for mid, variants in patch.items():
            p = mock.patch.dict(knownmods.BY_ID[mid], {"variants": variants})
            p.start()
            self.addCleanup(p.stop)

    def put(self, *paths, names=None):
        for k, p in enumerate(paths):
            shutil.copy(p, os.path.join(self.dl, (names or [os.path.basename(x) for x in paths])[k]))

    def scan(self, edition=None, programs=None):
        return ccscan.scan(self.dl, None, copy={"edition": edition, "programs": programs} if edition else None)

    @staticmethod
    def found(rep, kind):
        return [f for f in rep["findings"] if f["kind"] == kind]

    def test_one_shade_is_named_and_a_renamed_copy_still_known(self):
        self.put(self.dark, names=["zz my shadows.package"])
        rep = self.scan("ultimate")
        [e] = rep["known"]
        self.assertEqual((e["id"], e["versions"]), ("nopke_shadow", {"zz my shadows.package": ["dark"]}))
        [f] = self.found(rep, "known_mod")
        self.assertIn("Sim Shadow Fix by Nopke (dark):", f["detail"])
        self.assertEqual(self.found(rep, "other_edition") + self.found(rep, "known_choice"), [])

    def test_two_shades_only_one_works_and_the_last_read_wins(self):
        self.put(self.dark, self.light)
        [f] = self.found(self.scan("ultimate"), "known_choice")
        self.assertEqual(f["level"], "note")
        self.assertIn("2 versions of Sim Shadow Fix by Nopke", f["detail"])
        self.assertIn("you get “light”", f["detail"])          # light.package comes after dark.package
        self.assertEqual(f["items"], ["dark: dark.package", "light: light.package"])

    def test_made_for_the_other_edition(self):
        """I-CC9: Sim Shadow Fix and Visible Hood FX's shaders on the Legacy Collection; nothing on an unknown edition."""
        self.put(self.dark, self.vh)
        rep = self.scan("legacy", set())
        other = {f["files"][0]: f for f in self.found(rep, "other_edition")}
        self.assertEqual(set(other), {"dark.package", "vh.package"})
        self.assertIn("Sim Shadow Fix by Nopke is made for the Ultimate Collection and disc copies, and this copy is the Legacy Collection.",
                      other["dark.package"]["detail"])
        self.assertIn("doesn't need it", other["dark.package"]["detail"])
        self.assertIn("shaders by spockthewok are made for", other["vh.package"]["detail"])
        self.assertEqual(self.found(rep, "known_part"), [])     # the program file note isn't added on top
        self.assertEqual(self.found(self.scan("unknown", set()), "other_edition"), [])
        self.assertEqual(self.found(self.scan(), "other_edition"), [])

    def test_shaders_without_their_program_file(self):
        self.put(self.vh)
        [f] = self.found(self.scan("ultimate", set()), "known_part")
        self.assertIn("TS2VisibleHoodFX.asi", f["detail"])
        self.assertEqual(self.found(self.scan("ultimate", {"vhfx"}), "known_part"), [])
        self.assertEqual(self.found(self.scan("ultimate", None), "known_part"), [])   # program folder not found: not said

    def test_abduction_versions_and_an_edited_copy(self):
        self.put(self.abd_a, self.abd_b)
        rep = self.scan("legacy")
        [e] = rep["known"]
        self.assertEqual(e["versions"], {"abd_a.package": ["everyone"], "abd_b.package": ["finish first"]})
        self.assertEqual(self.found(rep, "other_edition"), [])   # made for every edition
        self.assertEqual(len(self.found(rep, "known_choice")), 1)
        os.remove(os.path.join(self.dl, "abd_a.package"))
        os.remove(os.path.join(self.dl, "abd_b.package"))
        self.put(self.abd_cut)
        rep = self.scan("legacy")
        [e] = rep["known"]
        self.assertEqual(e["edited"], ["abd_cut.package"])
        self.assertIn("edited copy", self.found(rep, "known_part")[0]["detail"])

    def test_a_set_split_over_two_files(self):
        """(phase 4c) Visible Hood FX's two shaders in two files, as some people keep them, are matched whole."""
        mk = lambda name, res: package(os.path.join(self.tmp, name), res)
        a = mk("vh_a.package", [(MATSHAD, SHADER_GROUP, VHFX_A, shader("vh a"), False)])
        b = mk("vh_b.package", [(MATSHAD, SHADER_GROUP, VHFX_B, shader("vh b"), False)])
        self.put(a, b)
        rep = self.scan("ultimate", {"vhfx"})
        [e] = rep["known"]
        self.assertEqual((e["id"], e["versions"], e["edited"]),
                         ("spock_vhfx_shaders", {"vh_a.package": ["Maxis"], "vh_b.package": ["Maxis"]}, []))
        self.assertEqual(self.found(rep, "known_choice"), [])   # one version, not two
        os.remove(os.path.join(self.dl, "vh_b.package"))
        self.assertEqual(self.scan("ultimate", {"vhfx"})["known"], [], "half a set alone isn't a copy")

    def test_a_single_matching_part_isnt_enough(self):
        package(os.path.join(self.dl, "other.package"), [(T["BHAV"], ABD, 0x2036, bhav("Telescope"), False),
                                                         (T["BHAV"], ABD, 0x203A, bhav("Something else"), False)])
        self.assertEqual(self.scan("legacy")["known"], [])

class RealTables(unittest.TestCase):
    """The tables as shipped (no swapped hashes)."""

    def test_the_real_tables_are_well_formed(self):
        for m in knownmods.KNOWN:
            if not m.get("variants"):
                continue
            self.assertTrue(all(len(h) == 24 and int(h, 16) >= 0 for v in m["variants"].values() for h in v), m["id"])
            self.assertTrue(set(m["editions"]) <= set(knownmods.EVERY), m["id"])
            for ed in set(knownmods.EVERY) - set(m["editions"]):
                self.assertTrue(m["not_for"][ed], (m["id"], ed))
            if m.get("recommended"):
                self.assertIn(m["recommended"], {r["id"] for r in gamemods.RECOMMENDED})
            if m.get("program"):
                self.assertIn(m["program"], gamemods.PLUGIN_BY_ID)
                self.assertIn(m["program_file"].lower(), gamemods.PLUGIN_BY_ID[m["program"]]["files"])


class ProgramFiles(unittest.TestCase):
    """gamemods.PLUGINS: known by SHA-256 (a version), then by name (another version); the edition and TS2 Extender."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(gamemods._PLUGIN_HASH.clear)
        self.addCleanup(gamemods._cache.clear)

    def install(self, name, files, mods=None, csbin=None):
        root = os.path.join(self.tmp, name)
        tsbin = os.path.join(root, "EP9", "TSBin")
        os.makedirs(os.path.join(tsbin, "mods"))
        for folder, fs in ((tsbin, {"Sims2EP9.exe": b"MZ", **files}), (os.path.join(tsbin, "mods"), mods or {}),
                           (os.path.join(root, "EP9", "CSBin"), csbin or {})):
            os.makedirs(folder, exist_ok=True)
            for f, data in fs.items():
                with open(os.path.join(folder, f), "wb") as fh:
                    fh.write(data)
        return root

    def hashes(self, pid, data, label):
        p = mock.patch.dict(gamemods.PLUGIN_BY_ID[pid], {"sha256": {hashlib.sha256(data).hexdigest(): label}})
        p.start()
        self.addCleanup(p.stop)

    def test_known_by_hash_or_name_and_where(self):
        self.hashes("objlimit", b"object limit", "1.0.0")
        uc = self.install("The Sims 2 Ultimate Collection", {"TS2ObjectLimitFix.asi": b"object limit", "renamed.asi": b"x",
                                                            "TS2VisibleHoodFX.asi": b"older build", "notes.txt": b"x"},
                          mods={"RPCLib.asi": b"y"})
        st = gamemods.scan(uc)
        got = {(p["id"], p["file"], p["where"], p["version"], p["status"]) for p in st["plugins"]}
        self.assertEqual(got, {("objlimit", "TS2ObjectLimitFix.asi", "TSBin", "1.0.0", "ok"),
                               ("vhfx", "TS2VisibleHoodFX.asi", "TSBin", None, "ok"),
                               ("rpclib", "RPCLib.asi", "TSBin\\mods", None, "ok")})
        self.assertEqual(next(r for r in st["recommended"] if r["id"] == "objlimit")["status"], "found")

    def test_a_renamed_file_is_known_by_its_hash(self):
        self.hashes("objlimit", b"object limit", "1.0.0")
        st = gamemods.scan(self.install("The Sims 2 Ultimate Collection", {"zz_objects.asi": b"object limit"}))
        self.assertEqual([(p["id"], p["version"]) for p in st["plugins"]], [("objlimit", "1.0.0")])

    def test_on_the_legacy_collection_they_are_another_editions(self):
        lc = self.install(os.path.join("steamapps", "common", "The Sims 2 Legacy Collection"),
                          {"TS2ObjectLimitFix.asi": b"a", "TS2MemCapRemover-v2.asi": b"b", "TS2Extender.ini": b"x"})
        st = gamemods.scan(lc)
        why = {p["id"]: (p["status"], p["why"]) for p in st["plugins"]}
        self.assertEqual({k: v[0] for k, v in why.items()}, {"objlimit": "other_edition", "memcap": "other_edition"})
        self.assertIn("may stop the game from starting", why["objlimit"][1])
        self.assertNotIn("TS2 Extender", why["objlimit"][1])           # never claimed for the object limit
        self.assertIn("TS2 Extender does this job here", why["memcap"][1])
        rec = next(r for r in st["recommended"] if r["id"] == "objlimit")
        self.assertEqual(rec["status"], "found_not_for")
        self.assertIn("TS2ObjectLimitFix.asi is next to the game", rec["why"])

    def test_fixes_ts2_extender_already_has(self):
        uc = self.install("The Sims 2 Ultimate Collection", {"TS2-Makeup-Lag-Fix.asi": b"a", "TS2ExtenderUC.asi": b"b"},
                          mods={"randomizer.asi": b"c"})
        st = gamemods.scan(uc)
        self.assertEqual({p["id"]: p["status"] for p in st["plugins"]}, {"makeuplag": "extender_has", "randomizer": "extender_has"})
        plain = gamemods.scan(self.install("plain UC Ultimate Collection", {"TS2-Makeup-Lag-Fix.asi": b"a"}))
        self.assertEqual([p["status"] for p in plain["plugins"]], ["ok"])

    def test_body_shop_installer(self):
        lc = self.install(os.path.join("steamapps", "common", "The Sims 2 Legacy Collection"), {},
                          csbin={"TS2BodyShop.exe": b"MZ", "BodyShopHack.dll": b"MZ"})
        st = gamemods.scan(lc)
        self.assertEqual(st["bodyshop"], {"found": True, "files": ["TS2BodyShop.exe", "BodyShopHack.dll"], "other_edition": False})
        self.assertEqual(next(r for r in st["recommended"] if r["id"] == "bodyshop")["status"], "found")
        uc = self.install("The Sims 2 Ultimate Collection", {}, csbin={"TS2BodyShop.exe": b"MZ"})
        self.assertFalse(gamemods.scan(uc)["bodyshop"]["found"])      # another edition's own Body Shop isn't its doing
        uc2 = self.install("other Ultimate Collection", {}, csbin={"BodyShopLauncher.exe": b"MZ"})
        st = gamemods.scan(uc2)
        self.assertTrue(st["bodyshop"]["other_edition"])
        self.assertEqual(next(r for r in st["recommended"] if r["id"] == "bodyshop")["status"], "found_not_for")

    def test_downloads_fixes_from_the_last_check(self):
        lc = self.install(os.path.join("steamapps", "common", "The Sims 2 Legacy Collection"), {})
        st = gamemods.scan(lc, downloads_known={"shadow": ["a.package"], "abduction": ["b.package"]})
        status = {r["id"]: r["status"] for r in st["recommended"]}
        self.assertEqual((status["shadow"], status["abduction"]), ("found_not_for", "found"))
        self.assertIn("last Downloads check", next(r for r in st["recommended"] if r["id"] == "abduction")["why"])

    def test_the_table_is_well_formed(self):
        for p in gamemods.PLUGINS:
            self.assertTrue(all(p.get(k) for k in ("id", "name", "author", "files", "sha256", "editions", "what")), p["id"])
            self.assertTrue(all(n == n.lower() and n.endswith(".asi") for n in p["files"]), p["id"])
            self.assertTrue(all(len(h) == 64 for h in p["sha256"]), p["id"])
            if p.get("recommended"):
                self.assertIn(p["recommended"], {r["id"] for r in gamemods.RECOMMENDED})


class FromTheServer(TempCase):
    """The Downloads check is told the copy's edition; Game mods learns the fixes the last Downloads check found."""

    def test_downloads_known_and_game_copy(self):
        [inst] = self.store.instances()
        saved = os.path.join(self.tmp, "saved.json")
        with open(saved, "w", encoding="utf-8") as f:
            json.dump({"report": {"known": [{"id": "nopke_shadow", "files": ["s.package"]}, {"id": "nopke_ct", "files": ["c.package"]},
                                            "junk"]}}, f)
        stub = mock.Mock(store=self.store, _cc_saved=lambda i: saved)
        stub._cc_kept = lambda i: server.Handler._cc_kept(stub, i)
        self.addCleanup(server._CC_KEPT.clear)
        self.assertEqual(server.Handler._downloads_known(stub, inst["path"]), {"shadow": ["s.package"]})
        self.assertEqual(server.Handler._downloads_known(stub, os.path.join(self.tmp, "elsewhere")), {})
        root = os.path.join(self.tmp, "steamapps", "common", "The Sims 2 Legacy Collection")
        os.makedirs(os.path.join(root, "EP9", "TSBin"))
        with open(os.path.join(root, "EP9", "TSBin", "Sims2EP9.exe"), "wb") as f:
            f.write(b"MZ")
        with mock.patch.object(server.face3d, "install_for", lambda loc: root):
            got = server.Handler._game_copy(stub, inst["path"])
        self.assertEqual(got["edition"], "legacy")
        self.assertEqual(got["programs"], set())
        with mock.patch.object(server.face3d, "install_for", lambda loc: None):
            self.assertEqual(server.Handler._game_copy(stub, inst["path"]), {})


if __name__ == "__main__":
    unittest.main()
