"""Game stability readers (stability.py): the game's config log, its crash reports and its program's 4 GB flag.
Made-up files in the real files' layout (from the Ultimate and Legacy Collections, 12 Dec 2026), in a temporary
folder only."""
import os
import shutil
import struct
import tempfile
import unittest

import helpers  # noqa: F401 (puts the app folder on the import path)
import stability as S

UC_LOG = """Log generated on 12/2/2026, 19:38

=== Application info ===
Name:            The Sims 2 EP9
Version:         1.17.0.66
Build:           ReleaseSRT
=== Machine info ===
OS version:      Windows NT 6.2
Memory:          2048MB
=== Sound device info ===
Name:            Unknown
=== Graphics Rules Maker Configuration ===
Force texture memory: {force} Mb
Disable Texture Memory Estimate Adjustment: Yes
Enable Driver Memory Manager: No
Default Resolution:   2560x1440
=== Graphics device info ===
Number:          0
Name (driver):   Example Card 9000
Name (database): Example Card 9000
Vendor:          NVIDIA
Texture memory:  {force}MB
Pixel program:   3.0

Global properties
-----------------
uintProp   propertyRevision 6
sintProp   activeDeviceNum 0


Device 0
--------

Device properties
-----------------
boolProp   useRenderTextures false
uintProp   deviceLocalVideoMemorySizeDefault {video}
"""

LEGACY_LOG = """Log generated on 2/28/2935093, 01:13

=== Application info ===
Name:            The Sims 2 Legacy
Version:         1.18.0.187
=== Machine info ===
Memory:          0MB
=== Graphics device info ===
Number:          0
Name (driver):   Example Card 9000
Name (database): Example Card 9000 <<NOT FOUND IN DATABASE!>>
Vendor:
=== Graphics device info ===
Number:          1
Name (driver):   Second Card
Name (database): Second Card <<NOT FOUND IN DATABASE!>>

Global properties
-----------------
sintProp   activeDeviceNum 1

Device 0
--------
Device properties
-----------------
uintProp   deviceLocalVideoMemorySizeDefault 4293918720

Device 1
--------
Device properties
-----------------
uintProp   deviceLocalVideoMemorySizeDefault 2147483648
"""

DISC_LOG = """=== Application info ===
Name:            The Sims 2 Mansion and Garden Stuff
Version:         1.17.0.66
=== Graphics device info ===
Number:          0
Name (driver):   Example Card 9000
Name (database): Example Card 9000 <<NOT FOUND IN DATABASE!>>
Texture memory:  32MB <<OVERRIDE>>
"""

GAME = r"C:\Games\The Sims 2 Ultimate Collection\Fun with Pets\SP9\TSBin"
CRASH = r"""Exception time: 11/30/2026, at 14:56:18.
Exception code: 0xC0000005 (-1073741819) ACCESS_VIOLATION.
Current thread ID: 21716 (0x000054d4).
Version information:
Application/module path: {game}\Sims2EP9.exe
Application/module version name: The Sims 2 EP9
Application/module version: 1.17.0.66


Extra Exception Data:

Shutdown: 0
HostName: PC
MemoryUsage: {mem}K
Neighborhood Name: {hood}
Neighborhood Prefix: {prefix}
Lot Name: {lot}
Extra Exception Data End:

Exception module:  {module}.
Exception address: 0x006818a5. Section:Offset: 0x01:{offset}.

Loaded Modules
   Address          Size Module             Path
   ----------------------------------------------------------------------------------------------
   0x00400000   17600512 Sims2EP9.exe       {game}\Sims2EP9.exe
   0x779d0000    1835008 ntdll.dll          C:\WINDOWS\SYSTEM32\ntdll.dll
   0x6ac00000     671744 nvldumd.dll        C:\WINDOWS\System32\DriverStore\FileRepository\nv_dispi.inf_amd64_x\nvldumd.dll
   0x6b000000     100000 TS2Extender.asi    {game}\TS2Extender.asi
   0x6c000000     100000 gameoverlayrender C:\Program Files (x86)\Steam\gameoverlayrenderer.dll
   0x771d0000     499712 bcryptPrimitives.d C:\WINDOWS\System32\bcryptPrimitives.dll
Call stack:
0x0001:0x002808a5 {game}\Sims2EP9.exe GZDllGetGZCOMDirector() + 2565505
"""


def crash_text(**kw):
    v = {"game": GAME, "mem": 151948, "hood": "", "prefix": "", "lot": "", "module": GAME + r"\Sims2EP9.exe",
         "offset": "0x002808a5"}
    v.update(kw)
    return CRASH.format(**v)


def pe_header(flags, machine=0x014C):
    head = bytearray(4096)
    head[:2] = b"MZ"
    struct.pack_into("<I", head, 0x3C, 0x80)
    head[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", head, 0x84, machine)
    struct.pack_into("<H", head, 0x84 + 18, flags)
    return bytes(head)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.user = os.path.join(self.tmp, "The Sims 2 Legacy")
        os.makedirs(os.path.join(self.user, "Logs"))

    def put(self, name, text, crlf=True, mtime=None):
        p = os.path.join(self.user, "Logs", name)
        data = text.replace("\n", "\r\n") if crlf else text
        with open(p, "wb") as f:
            f.write(data.encode("utf-8") if isinstance(data, str) else data)
        if mtime:
            os.utime(p, (mtime, mtime))
        return p


class ConfigLog(Base):
    def test_ultimate_with_graphics_rules_maker_wraps_past_4095(self):
        p = self.put("PC-config-log.txt", UC_LOG.format(force=12010, video=4003463168))
        cfg = S.read_config_log(p)
        self.assertEqual((cfg["app"], cfg["version"], cfg["legacy"]), ("The Sims 2 EP9", "1.17.0.66", False))
        self.assertEqual(cfg["grm"], {"force_mb": 12010, "estimate_off": True, "driver_manager": False})
        g = S.graphics_memory(cfg)
        self.assertEqual((g["mb"], g["set_mb"], g["wrapped"], g["found"], g["grm"]), (3818, 12010, True, True, True))

    def test_wrapping_matches_the_game_sum(self):
        self.assertEqual(S.wrapped_mb(12010), 3818)   # as the real log's deviceLocalVideoMemorySizeDefault
        self.assertEqual(S.wrapped_mb(4095), 4095)
        self.assertEqual(S.wrapped_mb(4096), 0)
        self.assertEqual(S.wrapped_mb(8192), 0)
        self.assertEqual(S.wrapped_mb(2048), 2048)

    def test_a_setting_under_4096_isnt_wrapped(self):
        cfg = S.read_config_log(self.put("PC-config-log.txt", UC_LOG.format(force=4095, video=4095 << 20)))
        g = S.graphics_memory(cfg)
        self.assertEqual((g["mb"], g["wrapped"]), (4095, False))

    def test_legacy_uses_the_active_device_and_not_found_is_kept_as_a_fact(self):
        cfg = S.read_config_log(self.put("PC-config-log.txt", LEGACY_LOG))
        self.assertTrue(cfg["legacy"])
        self.assertEqual(cfg["active"], 1)
        g = S.graphics_memory(cfg)
        self.assertEqual((g["card"], g["mb"], g["found"], g["grm"], g["set_mb"]), ("Second Card", 2048, False, False, None))
        self.assertEqual(cfg["devices"][0]["video_bytes"] // S.MB, 4095)

    def test_disc_copy_with_the_32_mb_fallback(self):
        g = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", DISC_LOG)))
        self.assertEqual((g["mb"], g["override"], g["found"], g["legacy"]), (32, True, False, False))

    def test_newest_log_first(self):
        self.put("OLDPC-config-log.txt", DISC_LOG, mtime=1_700_000_000)
        self.put("NEWPC-config-log.txt", LEGACY_LOG, mtime=1_800_000_000)
        self.put("notes.txt", "x")
        self.assertEqual([os.path.basename(p) for p, _ in S.config_logs(self.user)], ["NEWPC-config-log.txt", "OLDPC-config-log.txt"])
        self.assertEqual(S.config_logs(os.path.join(self.tmp, "nowhere")), [])
        self.assertEqual(S.config_logs(None), [])

    def test_not_a_config_log(self):
        for text in ("", "hello", "=== Application info ===\n", "\x00\x00\x00 zeroed by a power cut"):
            self.assertIsNone(S.read_config_log(self.put("PC-config-log.txt", text)), repr(text))
        self.assertIsNone(S.read_config_log(os.path.join(self.tmp, "missing.txt")))
        self.assertIsNone(S.graphics_memory(None))

    def test_cut_short_gives_what_was_there(self):
        full = UC_LOG.format(force=12010, video=4003463168)
        cfg = S.read_config_log(self.put("PC-config-log.txt", full[:full.index("Pixel program")]))
        g = S.graphics_memory(cfg)
        self.assertEqual((g["mb"], g["set_mb"]), (12010, 12010), "no device line yet: the printed texture memory")

    def test_old_mac_line_endings_and_code_page(self):
        text = LEGACY_LOG.replace("Second Card", "Carte graphique \xe9").replace("\n", "\r")
        cfg = S.read_config_log(self.put("PC-config-log.txt", text.encode("cp1252"), crlf=False))
        self.assertEqual(S.graphics_memory(cfg)["card"], "Carte graphique \xe9")


class Crashes(Base):
    def test_reads_a_start_up_crash(self):
        p = self.put("Sims2Exception 2026.11.30 14.56.18.txt", crash_text())
        r = S.read_crash(p)
        self.assertEqual((r["code"], r["code_name"], r["memory_k"]), (0xC0000005, "ACCESS_VIOLATION", 151948))
        self.assertEqual((r["hood"], r["lot"], r["shutdown"], r["complete"]), (None, None, False, True))
        self.assertEqual((r["module_kind"], r["offset"], r["version"]), ("game", "0x01:0x002808a5", "1.17.0.66"))
        kinds = {os.path.basename(m["path"]): m["kind"] for m in r["modules"]}
        self.assertEqual(kinds, {"Sims2EP9.exe": "game", "ntdll.dll": "windows", "nvldumd.dll": "driver",
                                 "TS2Extender.asi": "mod", "gameoverlayrenderer.dll": "other",
                                 "bcryptPrimitives.dll": "windows"})
        self.assertEqual(S.module_name(r"C:\x\gameoverlayrenderer.dll"), "the Steam overlay")
        self.assertEqual(S.module_name(r"C:\x\Something.dll"), "Something.dll")

    def test_on_a_lot_inside_a_mod(self):
        r = S.read_crash(self.put("Sims2Exception 2026.12.11 22.40.03.txt",
                                  crash_text(mem=3912448, hood="Pleasantview", prefix="N001", lot="Goth Residence",
                                             module=GAME + r"\TS2Extender.asi")))
        self.assertEqual((r["hood"], r["prefix"], r["lot"], r["memory_k"]), ("Pleasantview", "N001", "Goth Residence", 3912448))
        self.assertEqual(r["module_kind"], "mod")

    def test_cut_off_before_the_list_of_parts(self):
        text = crash_text()
        r = S.read_crash(self.put("Sims2Exception 2026.11.30 14.56.18.txt", text[:text.index("   0x779d0000")]))
        self.assertFalse(r["complete"])
        self.assertEqual(r["memory_k"], 151948)
        self.assertIsNone(S.read_crash(self.put("Sims2Exception 2026.11.30 14.56.19.txt", text[:40])))

    def test_newest_first_by_name_and_only_reports(self):
        self.put("Sims2Exception 2026.11.30 14.56.18.txt", crash_text())
        self.put("Sims2Exception 2026.12.11 22.40.03.txt", crash_text())
        self.put("Sims2Exception 2026.12.11 22.40.03.mdmp", "")
        self.put("Sims2Exception copy.txt", crash_text())
        got = S.crash_reports(self.user)
        self.assertEqual([t for _, t in got], [(2026, 12, 11, 22, 40, 3), (2026, 11, 30, 14, 56, 18)])
        self.assertEqual(S.crash_reports(None), [])

    def test_same_place(self):
        a = S.read_crash(self.put("Sims2Exception 2026.11.30 14.56.18.txt", crash_text()))
        b = S.read_crash(self.put("Sims2Exception 2026.12.01 10.00.00.txt", crash_text(lot="Somewhere")))
        c = S.read_crash(self.put("Sims2Exception 2026.12.02 10.00.00.txt", crash_text(offset="0x00001234")))
        self.assertTrue(S.same_place(a, b))
        self.assertFalse(S.same_place(a, c))
        self.assertFalse(S.same_place(a, None))

    def test_game_folders_of_each_edition(self):
        self.assertEqual(S.game_root(GAME + r"\Sims2EP9.exe"), r"C:\Games\The Sims 2 Ultimate Collection")
        self.assertEqual(S.game_root(r"D:\Steam\steamapps\common\The Sims 2 Legacy Collection\EP9\TSBin\Sims2EP9.exe"),
                         r"D:\Steam\steamapps\common\The Sims 2 Legacy Collection")
        self.assertEqual(S.game_root(r"C:\Program Files\EA GAMES\The Sims 2 Mansion and Garden Stuff\TSBin\Sims2EP9.exe"),
                         r"C:\Program Files\EA GAMES\The Sims 2 Mansion and Garden Stuff")
        self.assertIsNone(S.game_root(r"C:\Sims2EP9.exe"))


class LargeAddress(Base):
    def test_flag(self):
        for flags, want in ((0x0122, True), (0x0102, False)):
            p = os.path.join(self.tmp, "Sims2EP9.exe")
            with open(p, "wb") as f:
                f.write(pe_header(flags))
            self.assertIs(S.large_address_aware(p), want)

    def test_not_a_program(self):
        p = os.path.join(self.tmp, "x.exe")
        for data in (b"", b"MZ", b"hello" * 100, pe_header(0x0122, machine=0x8664), pe_header(0x0122)[:0x90]):
            with open(p, "wb") as f:
                f.write(data)
            self.assertIsNone(S.large_address_aware(p), data[:8])
        self.assertIsNone(S.large_address_aware(os.path.join(self.tmp, "missing.exe")))
        self.assertIsNone(S.large_address_aware(None))


def state(files=(), version=None, extender=None, tsbin=None):
    names = list(files)
    ext = any("extender" in n.lower() for n in names) if extender is None else extender
    return {"files": [{"name": n} for n in names], "tsbin": tsbin, "extender": ext, "note": {"installed": version}}


def ids(rows):
    return {r["id"]: (r["level"], r["sure"]) for r in rows}


class PinkSoup(Base):
    def test_which_fix(self):
        self.assertEqual(S.pink_fix(state(["TS2Extender.asi", "TS2Extender.ini"], "1.0.2"))["fix"], "extender")
        self.assertEqual(S.pink_fix(state(["TS2Extender.asi"], "0.8.0"))["fix"], "extender")
        old = S.pink_fix(state(["TS2Extender.asi"], "0.40"))   # the Legacy Collection Fixer's name for 0.4.0
        self.assertEqual((old["fix"], old["extender_old"], old["extender_version"]), (None, True, "0.4.0"))
        self.assertEqual(S.pink_fix(state(["TS2Extender.asi"], "0.10"))["fix"], "extender")   # 0.10.0
        self.assertEqual(S.pink_fix(state(["TS2Extender.asi"], "1.2.0"))["fix"], "extender")   # newer than the list
        odd = S.pink_fix(state(["TS2Extender.asi"], "0.7.5"))   # no such release: not guessed
        self.assertEqual((odd["fix"], odd["extender_old"], odd["extender_unknown"]), (None, False, True))
        unknown = S.pink_fix(state(["TS2Extender.asi"], None))
        self.assertEqual((unknown["fix"], unknown["extender_old"], unknown["extender_unknown"]), (None, False, True))
        self.assertFalse(S.pink_fix(state(["Sims2EP9.exe"]))["fix"])
        self.assertTrue(S.pink_fix(state(["d3d9.dll"]))["dxvk"])
        self.assertEqual(S.pink_fix(None)["fix"], None)

    def test_memcap_in_the_mods_folder(self):
        tsbin = os.path.join(self.tmp, "TSBin")
        os.makedirs(os.path.join(tsbin, "mods"))
        open(os.path.join(tsbin, "mods", "TS2MemCapRemover.asi"), "wb").close()
        self.assertEqual(S.pink_fix(state(["Sims2EP9.exe", "dsound.dll"], tsbin=tsbin))["fix"], "memcap")

    def test_legacy_on_this_pc_is_fine(self):
        log = LEGACY_LOG.replace("activeDeviceNum 1", "activeDeviceNum 0")
        gfx = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", log)))
        rows = S.graphics_findings("legacy", gfx, True, S.pink_fix(state(["TS2Extender.asi"], "1.0.2")))
        self.assertEqual(ids(rows), {"memory_4gb": ("ok", "sure"), "pink_fix": ("ok", "likely"), "texture_ok": ("ok", "sure")})
        self.assertIn("does no harm", [r for r in rows if r["id"] == "texture_ok"][0]["detail"])

    def test_an_unknown_extender_version_is_never_called_missing(self):
        rows = S.graphics_findings("legacy", None, True, S.pink_fix(state(["TS2Extender.asi"], None)))
        self.assertEqual(ids(rows)["pink_fix"], ("note", "possible"))
        self.assertNotIn("isn't installed", " ".join(r["title"] for r in rows))

    def test_ultimate_with_graphics_rules_maker_too_high_and_no_fix(self):
        gfx = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", UC_LOG.format(force=12010, video=4003463168))))
        rows = S.graphics_findings("ultimate", gfx, True, S.pink_fix(state(["Sims2EP9.exe"])))
        self.assertEqual(ids(rows), {"memory_4gb": ("ok", "sure"), "pink_fix": ("problem", "likely"),
                                     "texture_wrap": ("note", "sure")})
        wrap = [r for r in rows if r["id"] == "texture_wrap"][0]
        self.assertIn("12,010", wrap["detail"])
        self.assertIn("3,818", wrap["detail"])
        self.assertIn("2,048", wrap["advice"])
        self.assertTrue(all(src["url"].startswith("https://") for r in rows for src in r["sources"]))

    def test_a_setting_that_wraps_to_almost_nothing_is_a_problem(self):
        gfx = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", UC_LOG.format(force=8192, video=0))))
        self.assertEqual(ids(S.graphics_findings("ultimate", gfx, None, {}))["texture_wrap"], ("problem", "sure"))

    def test_disc_copy_without_the_flag_and_the_32_mb_fallback(self):
        gfx = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", DISC_LOG)))
        rows = S.graphics_findings("disc", gfx, False, {})
        self.assertEqual(ids(rows), {"memory_2gb": ("problem", "sure"), "texture_32": ("problem", "sure")})

    def test_dxvk_hides_the_texture_memory_warnings(self):
        gfx = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", DISC_LOG)))
        rows = S.graphics_findings("disc", gfx, True, S.pink_fix(state(["d3d9.dll"])))
        self.assertIn("dxvk", ids(rows))
        self.assertNotIn("texture_32", ids(rows))

    def test_graphics_rules_maker_on_legacy_is_only_for_your_information(self):
        text = UC_LOG.format(force=2048, video=2048 << 20).replace("The Sims 2 EP9", "The Sims 2 Legacy")
        gfx = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", text)))
        self.assertEqual(ids(S.graphics_findings("legacy", gfx, True, {}))["grm_legacy"], ("info", "possible"))

    def test_every_row_follows_the_words_rules(self):
        cases = [("ultimate", UC_LOG.format(force=12010, video=4003463168), True, {}),
                 ("disc", DISC_LOG, False, {}), ("legacy", LEGACY_LOG, True, {"extender_old": True, "extender_version": "0.40"})]
        for ed, log, laa, fix in cases:
            gfx = S.graphics_memory(S.read_config_log(self.put("PC-config-log.txt", log)))
            for r in S.graphics_findings(ed, gfx, laa, fix):
                text = " ".join((r["title"], r["detail"], r["advice"]))
                self.assertNotIn("!", text, r["id"])
                self.assertNotIn("color", text.lower(), r["id"])
                self.assertEqual(r["title"][0], r["title"][0].upper(), r["id"])


class AddedBefore(Base):
    """Creation times can't be set from Python on Windows, so the files are made now and the window moves."""
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.user, "Downloads")
        for rel, size in (("Hair/a.package", 10), ("Hair/b.package", 20), ("Hair/deep/c.package", 30), ("d.package", 5)):
            p = os.path.join(self.dl, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(b"x" * size)
            os.utime(p, (1_500_000_000, 1_500_000_000))   # an old modified date, as unpacked files keep: not used

    def test_counts_what_arrived_in_the_window(self):
        import time
        got = S.added_before(self.dl, time.time() + 60)
        self.assertEqual((got["count"], got["bytes"], got["folder"], got["partial"]), (4, 65, "Hair", False))
        self.assertEqual(len(got["files"]), 4)

    def test_nothing_before_the_window(self):
        import time
        self.assertEqual(S.added_before(self.dl, time.time() - 2 * 86400)["count"], 0)
        self.assertEqual(S.added_before(None, 1)["count"], 0)
        self.assertEqual(S.added_before(self.dl, None)["count"], 0)
        self.assertEqual(S.added_before(os.path.join(self.tmp, "nowhere"), time.time())["count"], 0)

    def test_a_huge_folder_says_it_was_only_partly_looked_at(self):
        import time
        from unittest import mock
        with mock.patch.object(S, "MAX_FILES", 2):
            got = S.added_before(self.dl, time.time() + 60)
        self.assertTrue(got["partial"])
        self.assertLessEqual(got["count"], 2)

    def test_crash_time_from_its_file_name(self):
        import time
        t = S.local_time((2026, 12, 11, 22, 40, 3))
        self.assertEqual(time.localtime(t)[:6], (2026, 12, 11, 22, 40, 3))
        self.assertIsNone(S.local_time(None))


class CrashWords(Base):
    def read(self, **kw):
        return S.read_crash(self.put("Sims2Exception 2026.12.11 22.40.03.txt", crash_text(**kw)))

    def test_start_up_crash_has_no_guess(self):
        w = S.crash_words(self.read(), (2026, 11, 30, 14, 56, 18), False)
        self.assertEqual((w["where"], w["near_limit"], w["likely"], w["inside"]),
                         ("before a neighbourhood was open", False, None, None))
        self.assertEqual(w["alongside"], ["TS2Extender.asi", "the Steam overlay"])

    def test_near_the_4_gb_limit_on_a_lot(self):
        w = S.crash_words(self.read(mem=3912448, hood="Pleasantview", lot="Goth Residence"), None, True)
        self.assertEqual((w["where"], w["limit_gb"], w["near_limit"]), ("on Goth Residence (Pleasantview)", 4, True))
        self.assertEqual(w["likely"], "it most likely ran out of memory")

    def test_the_same_memory_without_the_flag_and_with_it(self):
        r = self.read(mem=1900000)
        self.assertTrue(S.crash_words(r, None, False)["near_limit"])
        self.assertFalse(S.crash_words(r, None, True)["near_limit"])

    def test_inside_a_mod_and_the_neighbourhood_from_its_code(self):
        w = S.crash_words(self.read(module=GAME + r"\TS2Extender.asi", prefix="N001", lot="Goth Residence"), None, True,
                          {"N001": "Pleasantview"})
        self.assertEqual((w["inside"], w["inside_kind"], w["where"]), ("TS2Extender.asi", "mod", "on Goth Residence (Pleasantview)"))
        self.assertEqual(w["likely"], "it stopped inside TS2Extender.asi")

    def test_inside_the_graphics_driver_is_said_but_not_blamed(self):
        w = S.crash_words(self.read(module=r"C:\WINDOWS\System32\DriverStore\FileRepository\x\nvd3dum.dll"), None, True)
        self.assertEqual((w["inside"], w["inside_kind"], w["likely"]), ("nvd3dum.dll", "driver", None))


if __name__ == "__main__":
    unittest.main()


class Route(unittest.TestCase):
    """GET and POST /api/stability on a made-up game folder and install in a temporary folder (never the real game)."""
    def setUp(self):
        import json
        from unittest import mock
        import helpers as H
        import face3d
        import server
        self.json = json
        self.case = H.TempCase("setUp")
        self.case.setUp()
        self.addCleanup(self.case.tearDown)
        game = self.case.game
        os.makedirs(os.path.join(game, "Logs"))
        os.makedirs(os.path.join(game, "Downloads", "Hair"))
        with open(os.path.join(game, "Downloads", "Hair", "new.package"), "wb") as f:
            f.write(b"x" * 100)
        self.install = os.path.join(self.case.tmp, "The Sims 2 Legacy Collection")
        tsbin = os.path.join(self.install, "EP9", "TSBin")
        os.makedirs(tsbin)
        with open(os.path.join(tsbin, "Sims2EP9.exe"), "wb") as f:
            f.write(pe_header(0x0122))
        for n in ("TS2Extender.asi", "wininet.dll"):
            open(os.path.join(tsbin, n), "wb").close()
        import time
        now = time.localtime(time.time() + 60)   # after the Downloads file below arrived
        self.crash = "Sims2Exception %04d.%02d.%02d %02d.%02d.%02d.txt" % now[:6]
        with open(os.path.join(game, "Logs", self.crash), "w", encoding="utf-8") as f:
            f.write(crash_text(mem=3912448, prefix="N001", lot="Goth Residence"))
        with open(os.path.join(game, "Logs", "PC-config-log.txt"), "w", encoding="utf-8") as f:
            f.write(LEGACY_LOG.replace("activeDeviceNum 1", "activeDeviceNum 0"))
        for target, value in ((face3d, "install_for"), (server, "game_start_time")):
            p = mock.patch.object(target, value, (lambda loc: self.install) if value == "install_for" else (lambda: None))
            p.start()
            self.addCleanup(p.stop)
        self.httpd = self.case.start_server()

    def call(self, method, path, body=None):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=30)
        c.request(method, path, None if body is None else self.json.dumps(body),
                  {"Host": f"127.0.0.1:{self.httpd.server_address[1]}", "Content-Type": "application/json"})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, self.json.loads(data or b"null")

    def test_reads_everything_and_remembers_what_was_seen(self):
        code, got = self.call("GET", f"/api/stability?instance={self.case.inst}")
        self.assertEqual(code, 200)
        self.assertEqual((got["edition"], got["laa"], got["running"], got["seen"]), ("legacy", True, False, None))
        rows = {r["id"]: r["level"] for r in got["graphics"]}
        self.assertEqual(rows.get("memory_4gb"), "ok")
        self.assertEqual(rows.get("pink_fix"), "note", "TS2 Extender without a known version: never called missing")
        self.assertEqual(got["gfx"]["mb"], 4095)
        last = got["last"]
        self.assertEqual((last["file"], last["near_limit"], last["where"]), (self.crash, True, "on Goth Residence"))
        self.assertEqual(last["added"]["count"], 1)
        self.assertEqual(last["added"]["folder"], "Hair")
        self.assertEqual(len(got["crashes"]), 1)
        self.assertEqual(self.call("POST", "/api/stability", {"instance": self.case.inst, "seen": self.crash})[0], 200)
        self.assertEqual(self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["seen"], self.crash)

    def test_while_the_game_runs_the_last_answer_is_shown_again(self):
        from unittest import mock
        import server
        self.call("GET", f"/api/stability?instance={self.case.inst}")
        os.remove(os.path.join(self.case.game, "Logs", self.crash))
        with mock.patch.object(server, "game_start_time", lambda: 1.0):
            code, got = self.call("GET", f"/api/stability?instance={self.case.inst}")
        self.assertEqual((code, got["running"], got["last"]["file"]), (200, True, self.crash))
        self.assertIsNone(self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"], "read again once closed")

    def test_refuses_what_the_page_never_sends(self):
        self.assertEqual(self.call("GET", "/api/stability?instance=x")[0], 400)
        self.assertEqual(self.call("GET", "/api/stability?instance=999")[0], 404)
        for body in ({}, {"instance": self.case.inst}, {"instance": self.case.inst, "seen": "../../x.txt"},
                     {"instance": "1", "seen": self.crash}):
            self.assertEqual(self.call("POST", "/api/stability", body)[0], 400, body)
        self.assertEqual(self.call("POST", "/api/stability", {"instance": 999, "seen": self.crash})[0], 404)
