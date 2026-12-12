"""Game stability check, readers (read only): what the game's own log files and program file say about crashes and
graphics memory ("pink soup").

The Sims 2 writes these in its user folder's Logs folder (checked on the Ultimate Collection 1.17.0.66 and the Steam
Legacy Collection 1.18.0.187, 12 Dec 2026; both programs hold the same file names and report lines):
- `<PC name>-config-log.txt`, rewritten each time the game starts: the graphics card, the graphics memory the game's
  Graphics Rules worked out, and Graphics Rules Maker's settings when it's installed;
- `Sims2Exception <yyyy.mm.dd hh.mm.ss>.txt` (with a `.mdmp` beside it) when the game closes with an error: the time,
  error code, memory in use, neighbourhood and lot, every program part loaded and where it stopped.

The game's program file is read only for its header (4 KB), for the "large address aware" flag that lets a 32-bit
program use 4 GB instead of 2 GB (Microsoft's PE format: COFF Characteristics bit 0x0020).

Nothing here writes anything, runs anything or touches the game while it runs. Every reader gives what it could read
or None: a damaged or half-written file is never guessed at, and nothing is raised for a bad file.
"""
import os
import re
import struct

TEXT_LIMIT = 1 << 20          # bytes read from one log: the real ones are about 16 KB
HEADER = 4096                 # bytes read from the program file
MB = 1 << 20
WRAP = 1 << 32                # the Graphics Rules keep graphics memory as bytes in a 32-bit number
LAA = 0x0020                  # IMAGE_FILE_LARGE_ADDRESS_AWARE

CRASH_RE = re.compile(r"Sims2Exception (\d{4})\.(\d\d)\.(\d\d) (\d\d)\.(\d\d)\.(\d\d)\.txt", re.I)
CONFIG_RE = re.compile(r".+-config-log\.txt", re.I)


def _text(path, limit=TEXT_LIMIT):
    """A log's text with Windows line endings removed, or None. The game writes in the PC's own code page, so text
    that isn't UTF-8 is read as Windows-1252 (only paths and names can hold such letters)."""
    try:
        with open(path, "rb") as f:
            raw = f.read(limit)
    except OSError:
        return None
    if b"\x00" in raw[:4096]:   # not a text log (or zeroed by a crash before it was written)
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def logs_folder(user_dir):
    return os.path.join(user_dir, "Logs") if user_dir else None


# ---------------------------------------------------------------- the config log

def config_logs(user_dir):
    """The config logs in a user folder, newest first: [(path, modified time)]. One per PC the folder was used on."""
    folder = logs_folder(user_dir)
    out = []
    try:
        for e in os.scandir(folder):
            if e.is_file() and CONFIG_RE.fullmatch(e.name):
                out.append((e.path, e.stat().st_mtime))
    except (OSError, TypeError):
        return []
    return sorted(out, key=lambda x: -x[1])


def _num(s):
    m = re.match(r"\s*(\d+)", s or "")
    return int(m.group(1)) if m else None


def read_config_log(path):
    """What one config log says, or None when it isn't one:
    {"app", "version", "legacy", "devices": [{"number", "card", "found", "texture_mb", "override", "video_bytes"}],
     "active": device number in use, "grm": {"force_mb", "estimate_off", "driver_manager", ...} or None}.
    `texture_mb` is the "Texture memory:" line (the Ultimate Collection and discs print it; the Legacy Collection
    doesn't); `video_bytes` is the `deviceLocalVideoMemorySizeDefault` the game ended up with (every edition)."""
    text = _text(path)
    if not text or "=== Application info ===" not in text:
        return None
    out = {"app": None, "version": None, "devices": [], "active": 0, "grm": None}
    section, dev, video, prop_dev = None, None, [], None
    for line in text.split("\n"):
        m = re.fullmatch(r"=== (.+?) ===\s*", line)
        if m:
            section = m.group(1)
            if section == "Graphics device info":
                dev = {"number": None, "card": None, "found": None, "texture_mb": None, "override": False, "video_bytes": None}
                out["devices"].append(dev)
            elif section == "Graphics Rules Maker Configuration":
                out["grm"] = {}
            continue
        m = re.fullmatch(r"Device (\d+)\s*", line)
        if m:
            prop_dev = int(m.group(1))
            continue
        m = re.fullmatch(r"\s*(?:uint|int|sint)Prop\s+(\w+)\s+(-?\d+)\s*", line)
        if m:
            if m.group(1) == "deviceLocalVideoMemorySizeDefault" and prop_dev is not None:
                video.append((prop_dev, int(m.group(2))))
            elif m.group(1) == "activeDeviceNum" and prop_dev is None:
                out["active"] = int(m.group(2))
            continue
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if section == "Application info":
            if key == "Name":
                out["app"] = val
            elif key == "Version":
                out["version"] = val
        elif section == "Graphics Rules Maker Configuration" and out["grm"] is not None:
            if key == "Force texture memory":
                out["grm"]["force_mb"] = _num(val)
            elif key == "Disable Texture Memory Estimate Adjustment":
                out["grm"]["estimate_off"] = val.lower().startswith("y")
            elif key == "Enable Driver Memory Manager":
                out["grm"]["driver_manager"] = val.lower().startswith("y")
        elif section == "Graphics device info" and dev is not None:
            if key == "Number":
                dev["number"] = _num(val)
            elif key == "Name (database)":
                dev["found"] = "NOT FOUND IN DATABASE" not in val
                dev["card"] = val.split("<<")[0].strip() or None
            elif key == "Name (driver)" and not dev["card"]:
                dev["card"] = val or None
            elif key == "Texture memory":
                dev["texture_mb"] = _num(val)
                dev["override"] = "OVERRIDE" in val
    for number, value in video:
        for d in out["devices"]:
            if d["number"] == number and d["video_bytes"] is None:
                d["video_bytes"] = value
                break
    if not out["app"] and not out["devices"]:
        return None
    out["legacy"] = bool(out["app"] and "legacy" in out["app"].lower())
    return out


def wrapped_mb(set_mb):
    """The graphics memory the game ends up with for a setting of `set_mb` MB: its Graphics Rules work out
    `textureMemory * 1024 * 1024` into a 32-bit number, so anything from 4,096 MB goes round past zero
    (12,010 MB became 3,818 MB in a real log)."""
    return (set_mb * MB) % WRAP // MB


def graphics_memory(cfg):
    """The graphics memory facts for the device the game uses, from read_config_log(): {"card", "found", "mb" (what
    the game uses, or None), "set_mb" (Graphics Rules Maker's setting, or None), "wrapped" (True when that setting
    went round past zero), "override" (the 32 MB fallback), "legacy"} or None."""
    if not cfg or not cfg["devices"]:
        return None
    dev = next((d for d in cfg["devices"] if d["number"] == cfg["active"]), cfg["devices"][0])
    mb = dev["video_bytes"] // MB if dev["video_bytes"] is not None else dev["texture_mb"]
    set_mb = (cfg["grm"] or {}).get("force_mb")
    return {"card": dev["card"], "found": dev["found"], "mb": mb, "set_mb": set_mb,
            "wrapped": bool(set_mb and set_mb >= WRAP // MB), "override": dev["override"], "legacy": cfg["legacy"],
            "grm": cfg["grm"] is not None}


# ---------------------------------------------------------------- crash reports

def crash_reports(user_dir):
    """The game's crash reports in a user folder, newest first: [(path, (y, m, d, h, mi, s))], by their file names
    (the game names each by the time it was written; the time inside is in the PC's own date format)."""
    folder = logs_folder(user_dir)
    out = []
    try:
        for e in os.scandir(folder):
            m = CRASH_RE.fullmatch(e.name)
            if m and e.is_file():
                out.append((e.path, tuple(int(x) for x in m.groups())))
    except (OSError, TypeError):
        return []
    return sorted(out, key=lambda x: x[1], reverse=True)


# Program parts that aren't the game's or Windows', by file name: what to call them.
KNOWN_MODULES = {"gameoverlayrenderer.dll": "the Steam overlay", "igo32.dll": "the EA app overlay",
                 "discordhook.dll": "the Discord overlay", "rtsshooks.dll": "RivaTuner Statistics Server",
                 "nvspcap.dll": "the NVIDIA overlay", "reshade32.dll": "ReShade", "dxgi.dll": None, "d3d9.dll": None}
GRAPHICS_DRIVER_RE = re.compile(r"^(?:nvd3dum|nvwgf2um|nvldumd|nvgpucomp32|aticfx32|atidxx32|amdxc32|atiumdag|"
                                r"igd\w*32|igdumd\w*)\.dll$", re.I)


def game_root(program):
    """The game's own folder from its program's path: `<root>\\EP9\\TSBin` (Legacy), `<root>\\Fun with Pets\\SP9\\TSBin`
    (Ultimate), `<pack folder>\\TSBin` (discs). None when the path has no TSBin."""
    parts = program.replace("/", "\\").split("\\")
    low = [x.lower() for x in parts]
    if "tsbin" not in low or low.index("tsbin") < 2:
        return None
    end = low.index("tsbin")                     # parts[:end] is the folder above TSBin
    if re.fullmatch(r"(?:ep|sp)\d+|base", low[end - 1]):
        end -= 1
        if end >= 2 and "sims" not in low[end - 1]:   # the Ultimate Collection's "Fun with Pets" and the like
            end -= 1
    return "\\".join(parts[:end])


def _module_kind(path, game_dir):
    """'game', 'mod', 'driver', 'windows' or 'other' for one loaded program part."""
    low = path.replace("/", "\\").lower()
    name = os.path.basename(low)
    windir = (os.environ.get("SystemRoot") or r"C:\Windows").lower().rstrip("\\") + "\\"
    if GRAPHICS_DRIVER_RE.match(name) or "\\driverstore\\" in low:
        return "driver"
    if game_dir and low.startswith(game_dir.lower().rstrip("\\") + "\\"):
        import gamemods   # (here, so this module loads without the rest of the tracker)
        return "mod" if gamemods.is_mod_file(name) else "game"
    if low.startswith(windir) or "\\windows defender\\" in low:
        return "windows"
    return "other"


def read_crash(path):
    """One crash report, or None when it isn't one (or is cut off before its first lines):
    {"code", "code_name", "memory_k", "hood", "prefix", "lot", "shutdown", "module", "module_kind", "offset",
     "program", "version", "modules": [{"path", "kind"}], "complete"}.
    `complete` is False when the report stops before its list of loaded parts (the game died while writing it)."""
    text = _text(path)
    if not text:
        return None
    m = re.search(r"^Exception code: 0x([0-9A-Fa-f]{8}) \((-?\d+)\) ?([A-Z_]*)", text, re.M)
    if not m:
        return None
    out = {"code": int(m.group(1), 16), "code_name": m.group(3) or None, "memory_k": None, "hood": None,
           "prefix": None, "lot": None, "shutdown": None, "module": None, "module_kind": None, "offset": None,
           "program": None, "version": None, "modules": [], "complete": False}

    def field(label):
        f = re.search(r"^" + re.escape(label) + r":[ \t]*(.*)$", text, re.M)
        return f.group(1).strip() if f else None
    out["program"] = field("Application/module path")
    out["version"] = field("Application/module version")
    out["memory_k"] = _num(field("MemoryUsage") or "")
    out["hood"] = field("Neighborhood Name") or None
    out["prefix"] = field("Neighborhood Prefix") or None
    out["lot"] = field("Lot Name") or None
    sd = field("Shutdown")
    out["shutdown"] = sd == "1" if sd in ("0", "1") else None
    mod = field("Exception module")
    if mod:
        out["module"] = mod.rstrip(".").strip() or None
    a = re.search(r"^Exception address: 0x[0-9A-Fa-f]+\. Section:Offset: (0x[0-9A-Fa-f]+:0x[0-9A-Fa-f]+)", text, re.M)
    if a:
        out["offset"] = a.group(1).lower()
    game_dir = None
    if out["program"]:
        game_dir = game_root(out["program"])
    block = text.split("Loaded Modules", 1)
    if len(block) == 2:
        for line in block[1].split("\n"):
            if line.startswith("Call stack") or line.startswith("Stack data"):
                out["complete"] = True
                break
            lm = re.match(r"\s+0x[0-9A-Fa-f]{8}\s+\d+\s+.*?\s([A-Za-z]:[\\/].*?)\s*$", line)
            if lm:
                out["modules"].append({"path": lm.group(1), "kind": _module_kind(lm.group(1), game_dir)})
    if out["module"]:
        out["module_kind"] = _module_kind(out["module"], game_dir)
    return out


def module_name(path):
    """What to call a loaded program part in words: "the Steam overlay", or its file name."""
    name = os.path.basename((path or "").replace("\\", "/"))
    return KNOWN_MODULES.get(name.lower()) or name


def same_place(a, b):
    """Whether two crash reports stopped at the same place in the same program part."""
    return bool(a and b and a.get("offset") and a.get("offset") == b.get("offset")
                and (a.get("module") or "").lower() == (b.get("module") or "").lower())


# ---------------------------------------------------------------- the program file

def large_address_aware(exe):
    """True when the game's program may use 4 GB of memory (on 64-bit Windows), False when only 2 GB, None when it
    can't be read. Reads the first 4 KB only."""
    try:
        with open(exe, "rb") as f:
            head = f.read(HEADER)
    except (OSError, TypeError):
        return None
    if len(head) < 0x40 or head[:2] != b"MZ":
        return None
    pe = struct.unpack_from("<I", head, 0x3C)[0]
    if pe + 24 > len(head) or head[pe:pe + 4] != b"PE\0\0":
        return None
    machine, = struct.unpack_from("<H", head, pe + 4)
    if machine != 0x014C:   # not a 32-bit x86 program: the flag means something else
        return None
    chars, = struct.unpack_from("<H", head, pe + 4 + 18)
    return bool(chars & LAA)


# ---------------------------------------------------------------- the pink soup fix

PINK_FIX_FROM = (0, 8, 0)   # TS2 Extender 0.8.0 (21 Apr 2026): "Fixes pink flashing, thanks to @spockthewok"


# TS2 Extender's releases (GitHub, checked 12 Dec 2026). Other tools write versions loosely: the Legacy Collection
# Fixer calls 0.4.0 "0.40", which read as a number would look newer than 0.8.0.
EXTENDER_RELEASES = {(0, 2, 0), (0, 2, 1), (0, 3, 0), (0, 3, 1), (0, 4, 0), (0, 5, 0), (0, 6, 0), (0, 7, 0), (0, 8, 0),
                     (0, 8, 1), (0, 9, 0), (0, 10, 0), (1, 0, 0)}


def _version(v):
    """A TS2 Extender version as (major, minor, patch), placed among its real releases, or None when it can't be
    placed for sure. A version newer than every known release is taken as it is (a release after this list)."""
    text = str(v or "").strip()
    parts = re.findall(r"\d+", text)[:3]
    if not parts:
        return None
    t = tuple(int(x) for x in parts) + (0,) * (3 - len(parts))
    if t in EXTENDER_RELEASES or t > max(EXTENDER_RELEASES):
        return t
    if len(parts) == 2 and len(parts[1]) == 2:   # "0.40" for 0.4.0
        alt = (int(parts[0]), int(parts[1][0]), int(parts[1][1]))
        if alt in EXTENDER_RELEASES:
            return alt
    return None


def pink_fix(state):
    """Which pink soup fix sits next to the game, from the Game mods state (gamemods.scan, with its "note"):
    {"fix": "extender" | "memcap" | None, "extender_old": True when TS2 Extender is there but older than 0.8.0,
     "extender_unknown": True when it's there but its version isn't known, "extender_version", "dxvk": True when
     DXVK's d3d9.dll is there}. TS2MemCapRemover is looked for by name in
    TSBin and TSBin\\mods (lists two folders, opens nothing)."""
    state = state or {}
    names = [f["name"].lower() for f in state.get("files") or []]
    tsbin = state.get("tsbin")
    if tsbin:
        try:
            names += [n.lower() for n in os.listdir(os.path.join(tsbin, "mods"))]
        except OSError:
            pass
    ver = ((state.get("note") or {}).get("installed")) if state.get("extender") else None
    vt = _version(ver)
    out = {"fix": None, "extender_old": False, "extender_unknown": False, "extender_version": ver,
           "dxvk": "d3d9.dll" in names}
    if state.get("extender") and vt and vt >= PINK_FIX_FROM:
        out["fix"] = "extender"
    elif any("memcap" in n for n in names):
        out["fix"] = "memcap"
    elif state.get("extender") and vt:
        out["extender_old"] = True
        out["extender_version"] = ".".join(map(str, vt))
    elif state.get("extender"):   # there, but which version isn't known: never called missing
        out["extender_unknown"] = True
    return out


# ---------------------------------------------------------------- findings, in words

SOURCES = {
    "memcap": ("TS2MemCapRemover", "https://github.com/spockthewok/TS2MemCapRemover"),
    "extender": ("TS2 Extender", "https://github.com/LazyDuchess/TS2-Extender"),
    "pf": ("PF's Sims 2 guide", "https://pforestsims.tumblr.com/post/811355004087697408/poll-ts2-dxvk"),
    "simswiki": ("SimsWiki: Graphics Rules", "https://simswiki.info/wiki.php?title=Graphics_Rules_%28for_The_Sims_2%29"),
    "dxvk": ("DXVK's settings for The Sims 2", "https://github.com/doitsujin/dxvk/blob/master/src/util/config/config.cpp"),
}
SAFE_TEXTURE_MB = 2048     # the steadiest setting per PF's Sims 2 (2026), Leefish (2022) and DXVK's own cap
LOW_TEXTURE_MB = 512       # PF's Sims 2: a log showing 0, 32 or 512 MB needs Graphics Rules fixed
GB = 1 << 30
NEAR_LIMIT = 0.9           # memory in use from 90% of the limit: "most likely ran out of memory"


def _row(id_, level, sure, title, detail, advice="", sources=()):
    return {"id": id_, "level": level, "sure": sure, "title": title, "detail": detail, "advice": advice,
            "sources": [{"name": SOURCES[s][0], "url": SOURCES[s][1]} for s in sources]}


def graphics_findings(edition, gfx, laa, fix):
    """Rows about pink soup, graphics memory and the memory limit. `edition`: "legacy", "ultimate", "disc" or
    other; `gfx`: graphics_memory() or None; `laa`: large_address_aware() of the program; `fix`: pink_fix().
    Levels: "problem" (stops things working), "note" (worth a look), "info" (for your information), "ok"."""
    rows = []
    fix = fix or {}
    legacy = edition == "legacy" or bool(gfx and gfx["legacy"])
    if laa is False:
        rows.append(_row("memory_2gb", "problem", "sure", "The game can only use 2 GB of memory",
                         "Its program isn't marked to use 4 GB, so it crashes once it needs more than about 2 GB. "
                         "Big neighbourhoods and lots of custom content get there quickly.",
                         "Apply the 4GB Patch to Sims2EP9.exe, or use Sims2RPC's 4 GB option, then add a pink soup fix. "
                         "A Repair in the EA app undoes the patch."))
    elif laa:
        rows.append(_row("memory_4gb", "ok", "sure", "The game can use 4 GB of memory", "Its program is marked to use 4 GB."))
        if fix.get("fix"):
            name = f"TS2 Extender {fix['extender_version']}" if fix["fix"] == "extender" else "TS2MemCapRemover"
            rows.append(_row("pink_fix", "ok", "likely", "The pink soup fix is installed",
                             f"{name} has the fix for pink flashing on 64-bit Windows.", "", (fix["fix"],)))
        elif fix.get("extender_old"):
            rows.append(_row("pink_fix", "problem", "likely", "TS2 Extender is too old for the pink soup fix",
                             f"Version {fix['extender_version']} is installed. The fix for pink flashing came in 0.8.0.",
                             "Update TS2 Extender: Live can do it for you.", ("extender",)))
        elif fix.get("extender_unknown"):
            rows.append(_row("pink_fix", "note", "possible", "TS2 Extender is installed, version not known",
                             "Versions from 0.8.0 fix pink flashing on 64-bit Windows. The tracker can't tell which "
                             "version this is.", "Check for the latest version in Live.", ("extender",)))
        else:
            rows.append(_row("pink_fix", "problem", "likely", "The pink soup fix isn't installed",
                             "On 64-bit Windows, once the game can use 4 GB it stops drawing some textures when it's "
                             "using more than 2 GB. That's the pink soup most players see.",
                             "Install TS2 Extender (Live can do it for you), or TS2MemCapRemover if you use Sims2RPC.",
                             ("memcap", "extender")))
    if fix.get("dxvk"):
        rows.append(_row("dxvk", "info", "sure", "DXVK is in use",
                         "DXVK (d3d9.dll next to the game) shows the game 2,048 MB of graphics memory, whatever Graphics "
                         "Rules Maker says.", "", ("dxvk",)))
    if not gfx:
        return rows
    mb = gfx["mb"]
    if gfx["override"] and not fix.get("dxvk"):
        rows.append(_row("texture_32", "problem", "sure", f"The game thinks your graphics card has {mb or 32} MB",
                         "The game couldn't read your card's memory, so it fell back to 32 MB. Textures turn pink or "
                         "flash once a lot gets busy.",
                         f"Install Graphics Rules Maker and set Texture memory to {SAFE_TEXTURE_MB:,}.", ("simswiki",)))
    elif gfx["set_mb"] and gfx["set_mb"] > WRAP // MB - 1:
        low = mb is not None and mb < LOW_TEXTURE_MB
        rows.append(_row("texture_wrap", "problem" if low else "note", "sure",
                         "Graphics Rules Maker's texture memory is set too high",
                         f"It's set to {gfx['set_mb']:,} MB. The game can't use more than 4,095, and its sums go back "
                         f"round past zero, so it actually uses {mb:,} MB." if mb is not None else
                         f"It's set to {gfx['set_mb']:,} MB, more than the 4,095 the game can use.",
                         f"Open Graphics Rules Maker, set Texture memory to {SAFE_TEXTURE_MB:,} and save. The tracker "
                         "doesn't change it for you.", ("pf",)))
    elif mb is not None and mb < LOW_TEXTURE_MB and not fix.get("dxvk"):
        rows.append(_row("texture_low", "note", "likely", f"The game uses only {mb:,} MB of graphics memory",
                         "With so little, textures can turn pink or flash on busy lots.",
                         "Legacy Collection: update the game." if legacy else
                         f"Install Graphics Rules Maker and set Texture memory to {SAFE_TEXTURE_MB:,} (512 to 1,024 on "
                         "built-in graphics).", ("pf",)))
    elif mb is not None:
        rows.append(_row("texture_ok", "ok", "sure", f"The game sees {mb:,} MB of graphics memory",
                         (f"Your card isn't in the game's old list of cards, but the Legacy Collection no longer uses "
                          "that list, so that does no harm.") if legacy and gfx["found"] is False else ""))
    if legacy and gfx["grm"]:
        rows.append(_row("grm_legacy", "info", "possible", "Graphics Rules Maker is set up on the Legacy Collection",
                         "It was made for the older editions. The Legacy Collection works out graphics memory itself.",
                         "If you see pink soup or crashes, try putting back the game's own Graphics Rules files "
                         "(a Repair in Steam or the EA app does it)."))
    return rows


def crash_words(report, when, laa, hood_names=None):
    """One crash report in words: {"when" (y, m, d, h, mi, s), "where", "memory", "limit_gb", "near_limit",
    "inside", "inside_kind", "alongside": [names], "likely": short reason or None, "complete"}."""
    r = report
    hood = r.get("hood") or (hood_names or {}).get(r.get("prefix") or "")
    if r.get("shutdown"):
        where = "while the game was closing"
    elif r.get("lot") and hood:
        where = f"on {r['lot']} ({hood})"
    elif r.get("lot"):
        where = f"on {r['lot']}"
    elif hood:
        where = f"in {hood}, outside a lot"
    else:
        where = "before a neighbourhood was open"
    limit = 4 if laa or laa is None and (r.get("version") or "").startswith("1.18") else 2
    used = (r.get("memory_k") or 0) * 1024
    near = bool(r.get("memory_k")) and used >= NEAR_LIMIT * limit * GB
    kind = r.get("module_kind")
    inside = None if kind in (None, "game") else module_name(r.get("module"))
    alongside = sorted({module_name(m["path"]) for m in r.get("modules") or [] if m["kind"] in ("mod", "other")})
    likely = ("it most likely ran out of memory" if near else
              f"it stopped inside {inside}" if inside and kind in ("mod", "other") else None)
    return {"when": when, "where": where, "memory": used or None, "limit_gb": limit, "near_limit": near,
            "inside": inside, "inside_kind": kind, "alongside": alongside, "likely": likely,
            "complete": r.get("complete", False)}


# ---------------------------------------------------------------- what changed before a crash

MAX_FILES = 200_000   # a Downloads folder bigger than this is only partly looked at (and says so)


def local_time(when):
    """A crash report's time from its file name (local time) as seconds since 1970, or None."""
    import time
    try:
        return time.mktime(tuple(when) + (0, 0, -1))
    except (TypeError, ValueError, OverflowError):
        return None


def added_before(downloads, until, hours=24):
    """Files that arrived in Downloads (copied, downloaded or unpacked there) in the `hours` before `until` (seconds
    since 1970): {"count", "bytes", "folder" (the subfolder most of them are in, or ""), "files": up to 500 relative
    paths, newest first, "partial": True when the folder was too big to look at all of}. Arrival is the file's
    creation time on this PC, which a copy or download sets and an edit doesn't. Lists folders and reads file dates
    only."""
    out = {"count": 0, "bytes": 0, "folder": "", "files": [], "partial": False}
    if not downloads or until is None:
        return out
    start, seen, hits = until - hours * 3600, 0, []
    for dp, dirs, files in os.walk(downloads):
        dirs.sort()
        for n in files:
            seen += 1
            if seen > MAX_FILES:
                out["partial"] = True
                break
            p = os.path.join(dp, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            born = getattr(st, "st_birthtime", None) or st.st_ctime
            if start <= born <= until:
                hits.append((born, os.path.relpath(p, downloads), st.st_size))
        if out["partial"]:
            break
    if not hits:
        return out
    hits.sort(reverse=True)
    out["count"], out["bytes"] = len(hits), sum(h[2] for h in hits)
    out["files"] = [h[1] for h in hits[:500]]   # (what Set aside takes at once)
    tops = {}
    for _, rel, _ in hits:
        top = rel.replace("\\", "/").split("/")[0] if ("/" in rel.replace("\\", "/")) else ""
        tops[top] = tops.get(top, 0) + 1
    best = max(tops, key=lambda k: tops[k])
    out["folder"] = best if best and tops[best] * 2 > len(hits) else ""
    return out
