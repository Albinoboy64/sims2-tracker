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


# Made up: no object error log has been seen on this PC (the game writes them only with testingcheats on).
OBJECT_ERROR = """
Object Error Log
Object id: 152
name: <b>Ottoman</b> - Chair by Example
Error: Undefined transition
"""


def make_dump(code=0xC0000005, address=0x400000 + 0x56798E, stamp=1_800_000_000, started=1_799_999_700,
              modules=((0x400000, 0x1000000, GAME + r"\Sims2EP9.exe"),
                       (0x6c000000, 0x100000, r"C:\Program Files (x86)\Steam\gameoverlayrenderer.dll")),
              regions=((0x10000, 600 << 20, 0x1000), (0x30000000, 400 << 20, 0x2000), (0x60000000, 100 << 20, 0x10000),
                       (0x1_0000_0000, 1 << 30, 0x1000))):
    """A small Crashpad minidump in the layout the Legacy Collection writes (minidumpapiset.h): the exception,
    the loaded program parts, the process times and the memory map."""
    names = b""
    name_at = {}
    body = {}
    # streams after the header (32 bytes) and a directory of 4 entries (48 bytes)
    at = 80
    exc = struct.pack("<IIIIQQ", 1, 0, code, 0, 0, address) + bytes(152 - 32)
    body[6] = exc
    misc = struct.pack("<IIII", 24, 0x2, 4242, started) + bytes(8)
    body[15] = misc
    mem = struct.pack("<IIQ", 16, 48, len(regions)) + b"".join(
        struct.pack("<QQIIQIIII", b, b, 4, 0, n, st, 4, 0x20000, 0) for b, n, st in regions)
    body[16] = mem
    order = (6, 15, 16, 4)
    mod_size = 4 + 108 * len(modules)
    offs = {}
    for k in order[:-1]:
        offs[k] = at
        at += len(body[k])
    offs[4] = at
    at += mod_size
    for _b, _s, path in modules:
        raw = path.encode("utf-16-le")
        name_at[path] = at + len(names)
        names += struct.pack("<I", len(raw)) + raw + b"\0\0"
    mods = struct.pack("<I", len(modules)) + b"".join(
        struct.pack("<QIIII", b, n, 0, 0, name_at[path]) + bytes(108 - 24) for b, n, path in modules)
    body[4] = mods
    head = struct.pack("<IIIIIIQ", 0x504D444D, 0xA793, len(order), 32, 0, stamp, 0)
    dirs = b"".join(struct.pack("<III", k, len(body[k]), offs[k]) for k in order)
    return head + dirs + b"".join(body[k] for k in order) + names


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

    def test_this_pcs_log_first_on_a_synced_folder(self):
        """(phase 4c) A user folder synced between PCs holds each PC's log: this PC's comes first, however old."""
        self.put("THISPC-config-log.txt", DISC_LOG, mtime=1_700_000_000)
        self.put("LAPTOP-config-log.txt", LEGACY_LOG, mtime=1_800_000_000)
        got = [os.path.basename(p) for p, _ in S.config_logs(self.user, pc="ThisPC")]
        self.assertEqual(got, ["THISPC-config-log.txt", "LAPTOP-config-log.txt"])
        got = [os.path.basename(p) for p, _ in S.config_logs(self.user, pc="Other")]
        self.assertEqual(got, ["LAPTOP-config-log.txt", "THISPC-config-log.txt"], "no log of its own: the newest")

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
        # (end plan 1.4) only the .asi itself counts as the memory fix: not its zip, a readme or a switched-off copy
        for name in ("TS2MemCapRemover.zip", "memcap readme.txt", "TS2MemCapRemover.asi.off"):
            self.assertIsNone(S.pink_fix(state([name]))["fix"], name)
        self.assertEqual(S.pink_fix(state(["TS2MemCapRemover.asi"]))["fix"], "memcap")
        self.assertFalse(S.pink_fix({**state(["d3d9.dll"]), "dxvk": False})["dxvk"], "gamemods looked inside: not DXVK")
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

    def test_the_newest_arrival_is_kept_with_its_time(self):
        """(17 Dec sitting) suspect() needs the newest file and when it came."""
        import time
        got = S.added_before(self.dl, time.time() + 60)
        self.assertIn(got["newest"]["file"], got["files"])
        self.assertEqual(got["newest"]["file"], got["files"][0])
        self.assertLessEqual(abs(got["newest"]["at"] - time.time()), 120)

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

    def _made_long_ago(self, path):
        """Give a file a creation time ten days back (Windows only), as a file made elsewhere and moved in keeps."""
        import ctypes
        import time
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
        k32.SetFileTime.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        h = k32.CreateFileW(path, 0x100, 7, None, 3, 0x02000000, None)   # (FILE_WRITE_ATTRIBUTES)
        when = ctypes.c_longlong(int((time.time() - 10 * 86400 + 11644473600) * 1e7))
        self.assertTrue(k32.SetFileTime(h, ctypes.byref(when), None, None))
        k32.CloseHandle(h)

    @unittest.skipUnless(os.name == "nt", "Windows creation times")
    def test_a_file_moved_in_counts_from_its_move(self):
        """(audit 20 Dec) st_ctime on Windows is the creation time, which a move keeps: a file made days ago
        elsewhere and moved in was missed."""
        import time
        src = os.path.join(self.tmp, "Desktop", "e.package")
        os.makedirs(os.path.dirname(src))
        with open(src, "wb") as f:
            f.write(b"y" * 7)
        self._made_long_ago(src)
        self.assertLess(os.stat(src).st_birthtime, time.time() - 9 * 86400)
        os.replace(src, os.path.join(self.dl, "e.package"))
        got = S.added_before(self.dl, time.time() + 60)
        self.assertIn("e.package", got["files"])
        self.assertEqual(got["count"], 5)
        self.assertNotIn("e.package", S.added_before(self.dl, time.time() - 2 * 86400)["files"])

    @unittest.skipUnless(os.name == "nt", "Windows creation times")
    def test_a_folder_moved_in_counts_its_files(self):
        """(audit 20 Dec) files in a folder moved in keep every time of their own; only the folder's record changes."""
        import time
        from unittest import mock
        src = os.path.join(self.tmp, "Desktop", "Hats")
        os.makedirs(src)
        with open(os.path.join(src, "f.package"), "wb") as f:
            f.write(b"z" * 3)
        self._made_long_ago(os.path.join(src, "f.package"))
        os.utime(src, (1_500_000_000, 1_500_000_000))
        dest = os.path.join(self.dl, "Hats")
        os.replace(src, dest)
        real, old = S.change_time, time.time() - 10 * 86400
        with mock.patch.object(S, "change_time", lambda p: real(p) if os.path.normcase(p) == os.path.normcase(dest) else old):
            got = S.added_before(self.dl, time.time() + 60)
        self.assertIn(os.path.join("Hats", "f.package"), got["files"])

    def test_crash_time_from_its_file_name(self):
        import time
        t = S.local_time((2026, 12, 11, 22, 40, 3))
        self.assertEqual(time.localtime(t)[:6], (2026, 12, 11, 22, 40, 3))
        self.assertIsNone(S.local_time(None))


class Suspect(unittest.TestCase):
    """(17 Dec sitting) A new kind of crash 2 minutes after one file arrived named nothing; now it names that file."""
    T = 1_800_000_000
    ADDED = {"count": 9, "files": ["zz crash/faces.package", "a.package"], "newest": {"file": "zz crash/faces.package", "at": T - 120}}

    def crash(self, **k):
        return dict({"t": self.T, "offset": "0xa412af", "same_count": 1, "likely": None, "ran": 148}, **k)

    def test_names_the_newest_file_for_a_new_crash(self):
        self.assertEqual(S.suspect(self.crash(), self.ADDED), {"file": "zz crash/faces.package", "minutes": 2})
        self.assertEqual(S.suspect(self.crash(ran=None), self.ADDED)["minutes"], 2)

    def test_a_broken_mesh_still_names_the_newest_file(self):
        """(r73) a broken mesh is in a file, so the newest arrival is named even though the crash place is known."""
        self.assertEqual(S.suspect(self.crash(likely="a broken 3D mesh", known="broken_mesh"), self.ADDED)["file"],
                         "zz crash/faces.package")
        self.assertIsNone(S.suspect(self.crash(likely="the Live link", known="live_link_quit"), self.ADDED))

    def test_names_nothing_when_something_else_explains_it(self):
        for c in (self.crash(same_count=9), self.crash(likely="it most likely ran out of memory"), self.crash(offset=None),
                  self.crash(t=self.T + 3 * 3600), self.crash(t=self.T - 3600), self.crash(ran=600)):
            self.assertIsNone(S.suspect(c, self.ADDED), c)   # (ran=600: it arrived after the game had loaded)
        self.assertIsNone(S.suspect(self.crash(), dict(self.ADDED, newest=None)))
        self.assertIsNone(S.suspect(self.crash(), None))
        self.assertIsNone(S.suspect(None, self.ADDED))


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

    def test_judged_against_the_limit_it_had_then(self):
        """(phase 4c) A crash is judged against the 4 GB flag the program had when it crashed, not today's."""
        r = self.read(mem=1900000)
        hist = [[1000, False], [5000, True]]   # patched with the 4 GB fix at 5000
        before = S.crash_words(r, None, True, t=4000, history=hist)
        self.assertEqual((before["limit_gb"], before["near_limit"]), (2, True))
        after = S.crash_words(r, None, True, t=6000, history=hist)
        self.assertEqual((after["limit_gb"], after["near_limit"]), (4, False))
        # before the program file the tracker first saw: the fix may have come after it
        unsure = S.crash_words(r, None, True, t=500, history=hist)
        self.assertEqual((unsure["near_limit"], unsure["maybe_near"]), (False, True))
        self.assertTrue(unsure["likely"].startswith("it may have run out of memory"))
        past_2 = S.crash_words(self.read(mem=2500000), None, False, t=500, history=[[1000, False]])
        self.assertEqual(past_2["limit_gb"], 4, "past 2 GB the flag was on, whatever the record says")
        self.assertEqual(S.limit_then(None, None, version="1.18.0.1"), (4, True))
        self.assertEqual(S.limit_then(7, False, [[9, False]]), (2, True))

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


class Dumps(unittest.TestCase):
    """The Legacy Collection's crash dumps (Crashpad minidumps in TS2Legacy/reports in the temporary folder)."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def put(self, data, name="0b5fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp"):
        folder = os.path.join(self.tmp, "TS2Legacy", "reports")
        os.makedirs(folder, exist_ok=True)
        p = os.path.join(folder, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_reads_where_when_and_how_much_memory(self):
        r = S.read_dump(self.put(make_dump()))
        self.assertEqual((r["kind"], r["code"], r["code_name"]), ("dump", 0xC0000005, "ACCESS_VIOLATION"))
        self.assertEqual((S.module_name(r["module"]), r["offset"], r["module_kind"]), ("Sims2EP9.exe", "0x56798e", "game"))
        self.assertEqual((r["time"], r["ran"]), (1_800_000_000, 300))
        self.assertEqual(r["memory_k"], (600 + 400) * 1024, "not-free regions below 4 GB only")
        self.assertTrue(r["complete"])
        self.assertEqual(len(r["modules"]), 2)
        self.assertIsNone(r["hood"])
        words = S.crash_words(r, (2027, 1, 15, 8, 0, 0), True)
        self.assertIsNone(words["where"], "a dump doesn't say where in the game it was")

    def test_known_places_in_the_game_are_named(self):
        """(research r73, 18 Dec 2026) +0x56798E is the Live link asking for a reading while the game closes; +0xA412AF
        a broken mesh. Named only for a Legacy dump inside the game's own program at exactly that place."""
        r = S.read_dump(self.put(make_dump()))
        w = S.crash_words(r, None, True)
        self.assertEqual(w["known"], "live_link_quit")
        self.assertIn("Live link was still asking the game for readings while it closed", w["likely"])
        mesh = S.crash_words(S.read_dump(self.put(make_dump(address=0x400000 + 0xA412AF))), None, True)
        self.assertEqual(mesh["known"], "broken_mesh")
        self.assertIn("a triangle uses a point the mesh hasn't got", mesh["likely"])
        for other in (make_dump(address=0x400000 + 0x56798F), make_dump(address=0x6c000000 + 0x56798E)):
            w = S.crash_words(S.read_dump(self.put(other)), None, True)
            self.assertIsNone(w["known"])
            self.assertNotIn("Live link", w["likely"] or "")
        report = dict(r, kind="report")   # (the Ultimate Collection's text reports are another program: not matched)
        self.assertIsNone(S.known_place(report))
        near = S.crash_words(r, None, False)   # (memory explains it first, where it does)
        self.assertEqual(near["known"], "live_link_quit")

    def test_a_crash_inside_the_steam_overlay(self):
        r = S.read_dump(self.put(make_dump(address=0x6c000000 + 0x1234)))
        self.assertEqual((S.module_name(r["module"]), r["offset"]), ("the Steam overlay", "0x1234"))

    def test_an_address_outside_every_part(self):
        r = S.read_dump(self.put(make_dump(address=0x12345)))
        self.assertEqual((r["module"], r["offset"]), (None, "0x12345"))

    def test_without_process_times_it_doesnt_guess_how_long_it_ran(self):
        r = S.read_dump(self.put(make_dump(started=0)))
        self.assertIsNone(r["ran"])

    def test_what_isnt_a_dump(self):
        good = make_dump()
        for bad in (b"", b"MDMP", b"x" * 400, good[:40], good[:90], b"PMDM" + good[4:],
                    good[:4] + struct.pack("<I", 0xA792) + good[8:]):
            self.assertIsNone(S.read_dump(self.put(bad)), bad[:12])
        self.assertIsNone(S.read_dump(os.path.join(self.tmp, "missing.dmp")))

    def test_damaged_parts_are_left_out(self):
        good = bytearray(make_dump())
        struct.pack_into("<I", good, 80 + 152 + 24 + 16 + 48 * 4, 50_000)   # the module count
        r = S.read_dump(self.put(bytes(good)))
        self.assertIsNotNone(r)

    def test_lists_only_crashpad_dumps_newest_first(self):
        a = self.put(make_dump(), "0b5fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp")
        b = self.put(make_dump(), "1c6fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp")
        self.put(b"", "notes.dmp")
        self.put(b"", "1c6fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.txt")
        os.utime(a, (1_800_000_000, 1_800_000_000))
        os.utime(b, (1_800_000_100, 1_800_000_100))
        self.assertEqual([os.path.basename(p) for p, _ in S.dump_reports(self.tmp)],
                         [os.path.basename(b), os.path.basename(a)])
        self.assertEqual(S.dump_reports(os.path.join(self.tmp, "none")), [])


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
        # (Phase 7) its own clean-ups too: its server, Store, folder and the PC's game hidden (helpers) were left
        # behind, and the Studio page test after it in the same group failed 19 checks
        self.addCleanup(self.case.doCleanups)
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
        for target, value in ((face3d, "install_for"), (server, "game_start_time"), (server, "running_game"),
                              (server, "running_game_process")):
            p = mock.patch.object(target, value, (lambda loc: self.install) if value == "install_for" else (lambda: None))
            p.start()
            self.addCleanup(p.stop)
        self.temp = os.path.join(self.case.tmp, "temp")
        os.makedirs(os.path.join(self.temp, "TS2Legacy", "reports"))
        real = S.dump_reports
        p = mock.patch.object(S, "dump_reports", lambda temp_dir=None: real(self.temp))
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
        self.assertEqual(got["object_errors"], [])
        self.assertEqual(self.call("POST", "/api/stability", {"instance": self.case.inst, "seen": self.crash})[0], 200)
        # (end plan 1.4) a file set aside since isn't listed (or offered again), though the answer is kept
        aside = os.path.join(self.case.tmp, "aside.package")
        os.replace(os.path.join(self.case.game, "Downloads", "Hair", "new.package"), aside)
        again = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"]["added"]
        self.assertEqual((again["count"], again["files"], again["bytes"]), (0, [], 0))
        os.replace(aside, os.path.join(self.case.game, "Downloads", "Hair", "new.package"))
        self.assertEqual(self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["seen"], self.crash)

    def test_every_route_is_listed_before_a_crash(self):
        """(phase 4c) The crash explanation lists what the tracker changed by any route in the day before (here the
        Live link, which leaves nothing in Downloads), from Changes to your game's records; older changes aren't."""
        import time
        import gamechanges
        now = time.time()
        gamechanges.note_live_link(self.case.store, self.case.game, True, now=now - 3600)
        gamechanges.note_live_link(self.case.store, self.case.game, False, now=now - 3 * 86400)
        last = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"]
        self.assertEqual([c["what"] for c in last["changes"]], ["Live link put in"])
        self.assertEqual(gamechanges.before([{"at": 5}, {"at": 1}, {"at": 100000}], 10), [{"at": 1}, {"at": 5}])

    def test_a_crash_without_a_place_is_placed_from_the_live_link(self):
        """(Phase 5, P15) A crash dump, which doesn't say where the game was, is placed on the lot visit the Live link
        saw going on, named from the tracker's own neighbourhood data; a visit a later lot or game start ended, or one
        far older than the crash, isn't used. (A game crash report says where itself.)"""
        import time
        import bridge
        from unittest import mock
        os.remove(os.path.join(self.case.game, "Logs", self.crash))
        self.put_dump("0b5fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp", os.path.join(self.install, "EP9", "TSBin", "Sims2EP9.exe"),
                      0x400000 + 0x56798E, int(time.time()) - 60)
        folder = os.path.join(self.case.game, bridge.FOLDER)
        os.makedirs(folder)
        now = time.time()

        def lines(*rows):
            with open(os.path.join(folder, "session.jsonl"), "w", encoding="utf-8") as f:
                f.write("".join(self.json.dumps(r) + "\n" for r in rows))
            self.httpd.app.stab_visit.clear()

        ready = {"t": now - 600, "event": "lot_ready", "family": 7, "lot": 12, "name": "N001_Bella1 - Bella Goth"}
        hood = {"sims": [], "rels": [], "families": [{"id": 7, "name": "Goth"}], "lots": [{"id": 12, "name": "Pleasant Lane 1"}]}
        with mock.patch.object(self.httpd.app.watcher, "hood_key_for", lambda inst, code: f"{inst}~N001" if code == "N001" else None), \
                mock.patch.object(self.httpd.app, "live_hood", lambda key: hood if key.endswith("~N001") else None):
            lines({"t": now - 900, "event": "game_started"}, ready)
            last = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"]
            self.assertEqual((last["kind"], last["where"], last["visit"]), ("dump", None, {"household": "Goth", "lot": "Pleasant Lane 1", "hood": None, "home": f"{self.case.inst}~N001"}), last)
            lines(ready, {"t": now - 300, "event": "lot_loaded"})
            self.assertNotIn("visit", self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"], "a later lot ended it")
            lines(dict(ready, t=now - 13 * 3600))
            self.assertNotIn("visit", self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"], "too long before")

    def test_files_made_in_studio_are_named(self):
        """(end plan 1.3) A package Studio's Make for the game put in Downloads is named as made in Studio, from its
        record, and the Downloads check's own copy of the tracker needn't have Studio on."""
        import hashlib
        import madefiles
        made_dir = os.path.join(self.case.game, "Downloads", madefiles.FOLDER)
        os.makedirs(made_dir)
        raw = b"DBPF" + b"y" * 60
        with open(os.path.join(made_dir, "s2t_blush_rose.package"), "wb") as f:
            f.write(raw)
        rec = madefiles.record_path(self.case.data, self.case.game)
        os.makedirs(os.path.dirname(rec))
        with open(rec, "w", encoding="utf-8") as f:
            self.json.dump({"made": [{"file": "s2t_blush_rose.package", "sha256": hashlib.sha256(raw).hexdigest(),
                                      "state": "saved", "what": "the blush", "kind": "makeup", "made": 1}]}, f)
        last = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"]
        self.assertEqual(last["added"]["count"], 2)
        self.assertEqual(last["added"]["made"], [os.path.join(madefiles.FOLDER, "s2t_blush_rose.package")])

    def test_while_the_game_runs_the_last_answer_is_shown_again(self):
        from unittest import mock
        import server
        self.call("GET", f"/api/stability?instance={self.case.inst}")
        os.remove(os.path.join(self.case.game, "Logs", self.crash))
        with mock.patch.object(server, "game_start_time", lambda: 1.0):
            code, got = self.call("GET", f"/api/stability?instance={self.case.inst}")
        self.assertEqual((code, got["running"], got["last"]["file"]), (200, True, self.crash))
        self.assertIsNone(got["memory_now"], "no game program found: nothing guessed")
        self.assertIsNone(self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"], "read again once closed")

    def test_a_crash_before_the_program_changed(self):
        """(phase 4c) The program's 4 GB flag is recorded from its file's date; a crash from before that date, with
        the flag on today, isn't said to be under the 4 GB limit for sure."""
        exe = os.path.join(self.install, "EP9", "TSBin", "Sims2EP9.exe")
        later = __import__("time").time() + 3600
        os.utime(exe, (later, later))   # the program file changed after the crash (a 4 GB fix put in, say)
        with open(os.path.join(self.case.game, "Logs", self.crash), "w", encoding="utf-8") as f:
            f.write(crash_text(mem=1900000, prefix="N001", lot="Goth Residence"))   # 1.8 GB: near 2 GB, far from 4
        last = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"]
        self.assertEqual(self.case.store.setting(f"stability_laa:{os.path.normcase(os.path.realpath(exe))}"),
                         [[later, True]])
        self.assertEqual((last["near_limit"], last["maybe_near"]), (False, True))

    def test_started_while_the_game_runs_shows_the_kept_answer(self):
        """(phase 4c) A tracker started while the game runs shows the answer the last one kept, reading nothing."""
        from unittest import mock
        import server
        self.call("GET", f"/api/stability?instance={self.case.inst}")
        self.httpd.app.stab_last.clear()   # as a tracker that has just started
        os.remove(os.path.join(self.case.game, "Logs", self.crash))
        with mock.patch.object(server, "game_start_time", lambda: 1.0), \
                mock.patch.object(server.stability, "crash_reports", side_effect=AssertionError("read while running")):
            code, got = self.call("GET", f"/api/stability?instance={self.case.inst}")
        self.assertEqual((code, got["running"], got["last"]["file"]), (200, True, self.crash))

    def test_the_downloads_walk_is_outside_the_lock(self):
        """(phase 4c) Walking Downloads for what arrived before a crash doesn't hold the stability lock."""
        from unittest import mock
        import server
        held = []
        real = server.stability.added_before

        def walk(*a, **k):
            held.append(self.httpd.app.stab_lock.locked())
            return real(*a, **k)
        os.makedirs(os.path.join(self.case.game, "Downloads"), exist_ok=True)
        with mock.patch.object(server.stability, "added_before", walk):
            self.call("GET", f"/api/stability?instance={self.case.inst}")
        self.assertEqual(held, [False])

    def test_send_this_crash_puts_the_explanation_in_the_report(self):
        """(phase 4c item 7) Send this crash: the report carries the crash explanation and the stability line."""
        code, got = self.call("POST", "/api/report", {"action": "preview", "summary": "The game crashed",
                                                      "instance": self.case.inst, "crash": self.crash})
        self.assertEqual(code, 200)
        r = got["report"]
        self.assertIn("The game stopped", r["crash"])
        self.assertIn("Likely: it most likely ran out of memory.", r["crash"])
        self.assertTrue(r["checks"]["stability"].startswith("1 crash in 30 days, the last "), r["checks"])
        self.assertIn("The crash:", got["text"])
        none = self.call("POST", "/api/report", {"action": "preview", "summary": "x", "instance": self.case.inst,
                                                 "crash": "not a crash.txt"})[1]["report"]
        self.assertEqual(none["crash"], "")

    def test_refuses_what_the_page_never_sends(self):
        self.assertEqual(self.call("GET", "/api/stability?instance=x")[0], 400)
        self.assertEqual(self.call("GET", "/api/stability?instance=999")[0], 404)
        for body in ({}, {"instance": self.case.inst}, {"instance": self.case.inst, "seen": "../../x.txt"},
                     {"instance": "1", "seen": self.crash}):
            self.assertEqual(self.call("POST", "/api/stability", body)[0], 400, body)
        self.assertEqual(self.call("POST", "/api/stability", {"instance": 999, "seen": self.crash})[0], 404)

    def put_dump(self, name, program, address, stamp):
        p = os.path.join(self.temp, "TS2Legacy", "reports", name)
        with open(p, "wb") as f:
            f.write(make_dump(address=address, stamp=stamp, started=stamp - 600,
                              modules=((0x400000, 0x1000000, program),)))

    def test_legacy_crash_dumps_are_listed_with_the_reports(self):
        import time
        prog = os.path.join(self.install, "EP9", "TSBin", "Sims2EP9.exe")
        now = int(time.time())
        self.put_dump("0b5fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp", prog, 0x400000 + 0x56798E, now - 7200)
        self.put_dump("1c6fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp", prog, 0x400000 + 0x56798E, now - 3600)
        self.put_dump("2d6fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp", r"D:\Other\EP9\TSBin\Sims2EP9.exe", 0x400000 + 0x10, now - 60)
        code, got = self.call("GET", f"/api/stability?instance={self.case.inst}")
        self.assertEqual(code, 200)
        kinds = [(c["kind"], c["file"][:2]) for c in got["crashes"]]
        # (phase 4c) the other copy of the Legacy Collection (the EA app's or Steam's) shares this user folder: kept
        self.assertEqual(kinds, [("report", "Si"), ("dump", "2d"), ("dump", "1c"), ("dump", "0b")], "newest first")
        d = got["crashes"][2]
        self.assertEqual((d["offset"], d["module"], d["ran"], d["where"], d["same_count"], d["same_before"]),
                         ("0x56798e", "Sims2EP9.exe", 600, None, 2, True))
        self.assertEqual(self.call("POST", "/api/stability", {"instance": self.case.inst, "seen": d["file"]})[0], 200)

    def test_a_new_crash_soon_after_a_file_arrived_names_it(self):
        """(17 Dec sitting) The file that arrived just before a new kind of crash is named on the page; Send this crash
        says only that a file arrived, keeping its name on this PC."""
        import time
        prog = os.path.join(self.install, "EP9", "TSBin", "Sims2EP9.exe")
        dl = os.path.join(self.case.game, "Downloads", "zz test")
        os.makedirs(dl, exist_ok=True)
        with open(os.path.join(dl, "Broken hair.package"), "wb") as f:
            f.write(b"x" * 10)
        stamp = int(time.time()) + 150
        p = os.path.join(self.temp, "TS2Legacy", "reports", "3e6fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp")
        with open(p, "wb") as f:
            f.write(make_dump(address=0x400000 + 0xA412AF, stamp=stamp, started=stamp - 160,
                              modules=((0x400000, 0x1000000, prog),)))
        last = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["last"]
        self.assertEqual(last["suspect"]["file"].replace("\\", "/"), "zz test/Broken hair.package")
        # (r73, 8.11: this place is a known broken-mesh crash, so it says what kind of damage to look for)
        self.assertIn("a broken 3D mesh, most likely in Broken hair.package, which arrived in Downloads", last["likely"])
        self.assertEqual(last["known"], "broken_mesh")
        r = self.call("POST", "/api/report", {"action": "preview", "summary": "x", "instance": self.case.inst,
                                              "crash": last["file"]})[1]["report"]
        self.assertIn("Likely: it may have come from a file that arrived in Downloads", r["crash"])
        self.assertNotIn("Broken hair", r["crash"])

    def test_memory_in_use_while_the_game_runs(self):
        from unittest import mock
        import server
        prog = os.path.join(self.install, "EP9", "TSBin", "Sims2EP9.exe")
        other = r"D:\Games\The Sims 2 Ultimate Collection\Fun with Pets\SP9\TSBin\Sims2EP9.exe"
        asked = []

        def memory(pid):
            asked.append(pid)
            return 3800
        with mock.patch.object(server, "game_start_time", lambda: 1.0), \
                mock.patch.object(server, "running_game_process", lambda: (1.0, prog, 4242)), \
                mock.patch.object(S, "process_memory", memory):
            got = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]
            self.assertEqual(got["memory_now"], {"mb": 3800, "limit_mb": 4096, "near": True})
            self.call("GET", f"/api/stability?instance={self.case.inst}")
            self.assertEqual(asked, [4242], "asked of Windows at most every 30 seconds")
            self.httpd.app.stab_mem = None
            with mock.patch.object(server, "running_game_process", lambda: (1.0, other, 77)):
                got = self.call("GET", f"/api/stability?instance={self.case.inst}")[1]
            self.assertIsNone(got["memory_now"], "another edition's game is the one running")

    def test_the_last_sessions_memory_peak_is_kept(self):
        """(Phase 3.2) The watcher keeps the highest memory of each play session per game folder; a new session
        replaces it; the stability answer and /api/memorypeak give it, near within 10% of the limit."""
        from unittest import mock
        import server
        prog = os.path.join(self.install, "EP9", "TSBin", "Sims2EP9.exe")
        w = self.httpd.app.watcher
        self.assertIsNone(self.call("GET", f"/api/memorypeak?instance={self.case.inst}")[1]["peak"], "no session: no warning")
        mem = [3000]
        with mock.patch.object(server, "running_game_process", lambda: (1000.4, prog, 4242)), \
                mock.patch.object(S, "process_memory", lambda pid: mem[0]):
            for t, mb in ((100, 3000), (110, 3800), (140, 3800), (170, 3500)):
                mem[0] = mb
                w._note_memory(t)
            peak = self.call("GET", f"/api/memorypeak?instance={self.case.inst}")[1]["peak"]
            self.assertEqual((peak["mb"], peak["limit_mb"], peak["near"], peak["start"]), (3800, 4096, True, 1000))
            self.assertTrue(peak["warn"].startswith("Last time you played, the game reached 3.7 of its 4 GB."), peak["warn"])
            self.assertIn("Material Detail to Medium", peak["warn"])
            self.assertEqual(self.call("GET", f"/api/stability?instance={self.case.inst}")[1]["memory_peak"]["mb"], 3800)
        with mock.patch.object(server, "running_game_process", lambda: (2000.0, prog, 4343)), \
                mock.patch.object(S, "process_memory", lambda pid: 1200):
            w._note_memory(400)
        peak = self.call("GET", f"/api/memorypeak?instance={self.case.inst}")[1]["peak"]
        self.assertEqual((peak["mb"], peak["near"], peak["warn"]), (1200, False, None), "the next session replaces the last one's figure")
        # (Sitting A, 16 Dec) while that session runs, the check before play still means the one before it
        root = S.game_root(prog)
        self.assertEqual(server.memory_peak(w.store, root, running=2000.0)["mb"], 3800)
        self.assertEqual(server.memory_peak(w.store, root, running=2000.0)["start"], 1000)
        self.assertEqual(server.memory_peak(w.store, root, running=5000.0)["mb"], 1200, "another start: the record as it is")
        with mock.patch.object(server, "running_game_process", lambda: (3000.0, prog, 4444)), \
                mock.patch.object(S, "process_memory", lambda pid: 900):
            w._note_memory(800)
        self.assertEqual(server.memory_peak(w.store, root, running=3000.0)["mb"], 1200, "only the one before is kept")
        self.assertEqual(self.call("GET", "/api/memorypeak?instance=x")[0], 400)
        self.assertIsNone(self.call("GET", "/api/memorypeak?instance=999")[1]["peak"])


class ObjectErrors(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.makedirs(os.path.join(self.tmp, "Logs"))

    def put(self, name, data, t):
        p = os.path.join(self.tmp, "Logs", name)
        with open(p, "wb") as f:
            f.write(data)
        os.utime(p, (t, t))

    def test_newest_first_with_their_first_lines(self):
        self.put("ObjectError_N001_t3.txt", OBJECT_ERROR.replace("\n", "\r\n").encode(), 1_800_000_100)
        self.put("ObjectError_N001_t1.txt", b"one line" + b" x" * 300, 1_800_000_000)
        self.put("ObjectError_old_t1.txt", b"old", 1_700_000_000)
        self.put("Sims2Exception 2026.12.11 22.40.03.txt", b"not this", 1_800_000_200)
        got = S.object_errors(self.tmp, since=1_799_000_000)
        self.assertEqual([o["file"] for o in got], ["ObjectError_N001_t3.txt", "ObjectError_N001_t1.txt"])
        self.assertEqual(got[0]["lines"], ["Object Error Log", "Object id: 152", "name: <b>Ottoman</b> - Chair by Example",
                                           "Error: Undefined transition"])
        self.assertEqual(len(got[1]["lines"][0]), 200, "long lines are cut")
        self.assertEqual(len(S.object_errors(self.tmp)), 3)
        self.assertEqual(len(S.object_errors(self.tmp, limit=1)), 1)

    def test_unreadable_ones_are_listed_without_lines(self):
        self.put("ObjectError_N001_t3.txt", b"\0" * 64, 1_800_000_000)
        self.assertEqual(S.object_errors(self.tmp), [{"file": "ObjectError_N001_t3.txt", "t": 1_800_000_000, "lines": []}])
        self.assertEqual(S.object_errors(os.path.join(self.tmp, "none")), [])
        self.assertEqual(S.object_errors(None), [])


class Memory(unittest.TestCase):
    def test_what_counts_as_in_use(self):
        self.assertEqual(S._in_use(0x10000, 1 << 20, 0x1000), 1 << 20)
        self.assertEqual(S._in_use(0x10000, 1 << 20, 0x2000), 1 << 20, "reserved counts: it can't be used again")
        self.assertEqual(S._in_use(0x10000, 1 << 20, S.MEM_FREE), 0)
        self.assertEqual(S._in_use(0x7FFF0000, 2 << 30, S.MEM_RESERVE), 0, "Windows' block above 2 GB")
        self.assertEqual(S._in_use(0xFFFF0000, 1 << 20, 0x1000), 0x10000, "cut at 4 GB")
        self.assertEqual(S._in_use(1 << 32, 1 << 20, 0x1000), 0)

    def test_only_32_bit_programs(self):
        if struct.calcsize("P") == 8:
            self.assertIsNone(S.process_memory(os.getpid()), "a 64-bit program has no 2 or 4 GB limit")
        for pid in (0, -1, None, "4"):
            self.assertIsNone(S.process_memory(pid))
