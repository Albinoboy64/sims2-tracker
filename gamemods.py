"""Game mods in the game's own program folder (TSBin), and the First-Born Syndrome fix check.

Without a fix, The Sims 2 restarts its genetics dice from the same point every time it loads, so the first baby
born in each play session repeats the couple's first child. Two mods fix it: TS2 Extender and Sims2RPC (both by
LazyDuchess). They aren't .package files in Downloads, so the custom content scan doesn't see them: this module
lists the file names in the TSBin folder next to the game's Sims2EP9.exe.

Read-only: it lists folder contents and reads TS2Extender.ini's text for a version. It never opens, loads or runs
the mod files themselves, and never changes anything. Installing, updating and undoing TS2 Extender (only on the
owner's click) is modinstall.py; the tracker bridge for TS2 Extender is bridge.py.
"""
import os
import re
import struct
import time

import discovery
from ts2gen import rig as _rig

# Install kind -> the first game version (a, b, c, d) whose own code fixes First-Born Syndrome. Empty: no official
# version fixes it (checked 2026-12-02: none of the Legacy Collection's 8 patches mentions it, and EA's own forum
# still lists the bug). If EA ever ships a fix, one line here makes the note say so for those installs.
OFFICIAL_FBS_FIX = {}

# Install kind -> why TS2 Extender isn't offered there. Checked in the owner's game on 2 Dec 2026: with TS2 Extender
# 1.0.0 (TS2ExtenderUC.asi + dsound.dll) the EA app's Ultimate Collection quit at start, before its window opened, and
# started again once the tracker's Undo had put the files back. The Legacy Collection runs it fine.
NO_EXTENDER = {"ultimate-ea": "TS2 Extender stops the EA app's Ultimate Collection from starting (tried in the game on "
                              "2 December 2026), so the tracker doesn't offer it for this edition."}

LINKS = {"extender": "https://github.com/LazyDuchess/TS2-Extender",
         "rpc": "https://db.modthesims.info/d/648220"}


def added(install):
    """Whether the owner added this copy of the game by hand (not found through Steam, the EA app or the registry)."""
    try:
        return bool(install) and any(discovery.same_path(discovery.normalise_root(p) or p, install)
                                     for p in (discovery.added_folders() if discovery.added_folders else []))
    except Exception:  # noqa: BLE001
        return False


def install_kind(install):
    """'legacy-steam', 'legacy-ea', 'ultimate-ea' or 'disc', from the install folder's path; for a copy the owner
    added by hand, '<edition>-added' from its contents ('legacy-added', 'ultimate-added', 'disc-added',
    'unknown-added')."""
    p = (install or "").replace("\\", "/").lower()
    if added(install):
        ed = discovery.edition_of(install)
        if ed == "legacy" and "/steamapps/common/" in p:   # a Steam copy, added by hand (say, a library Steam didn't list)
            return "legacy-steam"
        return ed + "-added"
    if "legacy" in p:
        return "legacy-steam" if "/steamapps/" in p else "legacy-ea"
    if "ultimate" in p:
        return "ultimate-ea"
    return "disc"


EDITION_NAMES = {"ultimate-ea": "Ultimate Collection · EA app", "legacy-steam": "Legacy Collection · Steam",
                 "legacy-ea": "Legacy Collection · EA app", "disc": "Original game (discs)",
                 "legacy-added": "Legacy Collection · added by you", "ultimate-added": "Ultimate Collection · added by you",
                 "disc-added": "Original game (discs) · added by you", "unknown-added": "The Sims 2 · added by you"}


def edition_name(install):
    """Which edition and store an install is, in words ("Legacy Collection · Steam")."""
    return EDITION_NAMES[install_kind(install)]


def exe_version(exe):
    """The exe's file version (a, b, c, d) from its version resource, or None. Reads bytes only."""
    try:
        with open(exe, "rb") as f:
            data = f.read(64 * 2**20)
    except OSError:
        return None
    i = data.rfind(b"\xbd\x04\xef\xfe")          # VS_FIXEDFILEINFO signature
    if i < 0 or i + 16 > len(data):
        return None
    ms, ls = struct.unpack_from("<II", data, i + 8)
    return (ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF)


def _listing(folder):
    try:
        out = []
        for e in os.scandir(folder):
            if e.is_file():
                st = e.stat()
                out.append({"name": e.name, "size": st.st_size, "modified": int(st.st_mtime)})
        return sorted(out, key=lambda r: r["name"].lower())
    except OSError:
        return []


def _ini_version(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read(65536)
    except OSError:
        return None
    m = re.search(r"^\s*version\s*[=:]\s*([0-9][0-9A-Za-z.\-]{0,20})\s*$", text, re.I | re.M)
    return m.group(1) if m else None


# Files in TSBin that never come with the game: mod plugins (.asi), their settings, Sims2RPC, and the loader or
# graphics DLLs mods put next to the exe (dsound/wininet/winmm for ASI loaders, d3d9/dxgi for DXVK). A loader DLL
# alone doesn't mean a First-Born fix is installed.
_MOD_RE = re.compile(r"(?:.*\.asi|ts2extender.*|sims2rpc.*|dsound\.dll|wininet\.dll|winmm\.dll|d3d9\.dll|dxgi\.dll|dxvk.*)$", re.I)


def is_mod_file(name):
    return bool(_MOD_RE.fullmatch(name))


_cache = {}


def scan(install, confirmed=False, exe=None):
    """The First-Born fix state for one install:
    {install, kind, tsbin, files, fix: 'official' | 'extender' | 'rpc' | 'manual' | None, extender, rpc,
     extender_version, version, checked}.
    `confirmed` is the owner's own "I've fixed this another way" tick. Cached on TSBin's modified time."""
    exe = exe or _rig.game_exe(install) or discovery.game_exe(install)   # any other layout: its newest pack's program
    tsbin = os.path.dirname(exe) if exe else None
    try:
        stamp = (os.stat(tsbin).st_mtime_ns, os.stat(exe).st_mtime_ns) if tsbin else None
    except OSError:
        stamp = None
    key = (install, tsbin)
    hit = _cache.get(key)
    if hit and stamp and hit[0] == stamp:
        base = hit[1]
    else:
        files = _listing(tsbin) if tsbin else []
        low = {f["name"].lower(): f["name"] for f in files}
        extender = "ts2extender.ini" in low or any(n.endswith(".asi") and "extender" in n for n in low)
        rpc = "sims2rpc.exe" in low
        ver = exe_version(exe) if exe else None
        base = {"install": install, "kind": install_kind(install), "tsbin": tsbin,
                "files": files, "mod_files": [f for f in files if is_mod_file(f["name"])], "extender": extender, "rpc": rpc,
                "extender_version": _ini_version(os.path.join(tsbin, low["ts2extender.ini"])) if "ts2extender.ini" in low else None,
                "version": ".".join(map(str, ver)) if ver else None, "_ver": ver, "checked": int(time.time())}
        if stamp:
            _cache[key] = (stamp, base)
    out = {k: v for k, v in base.items() if k != "_ver"}
    fixed_in = OFFICIAL_FBS_FIX.get(base["kind"])
    if fixed_in and base["_ver"] and tuple(base["_ver"]) >= tuple(fixed_in):
        out["fix"] = "official"
    elif base["extender"]:
        out["fix"] = "extender"
    elif base["rpc"]:
        out["fix"] = "rpc"
    elif confirmed:
        out["fix"] = "manual"
    else:
        out["fix"] = None
    out["confirmed"] = bool(confirmed)
    # TS2 Extender works only with the Steam Legacy Collection (confirmed by the owner, 3 Dec 2026)
    out["blocked"] = NO_EXTENDER.get(base["kind"]) or (None if base["kind"] == "legacy-steam" else STEAM_ONLY)
    out["links"] = LINKS
    if base["kind"].endswith("-added"):   # a copy added by hand: only if a feasibility check says it can work
        feas = extender_feasible(install, exe)
        out["added"], out["feasible"] = True, feas
        if not feas["ok"]:
            out["blocked"] = feas["reason"]
    return out


STEAM_ONLY = ("TS2 Extender only works with the Steam version of the Legacy Collection (the owner confirmed it doesn't "
              "work with any other copy), so the tracker doesn't offer it here.")


def extender_feasible(install, exe=None):
    """Whether TS2 Extender could be installed on a copy the owner added by hand. Read-only. It never can: TS2
    Extender only works with the Steam Legacy Collection (owner, 3 Dec 2026), and a copy added by hand wasn't found
    through Steam. {"ok": False, "reason", "edition"} (edition: what the copy looks like, for the Health Check)."""
    return {"ok": False, "reason": STEAM_ONLY, "edition": discovery.edition_of(install) if install else None}


def setting_key(install):
    return "fbs_fix_confirmed:" + os.path.normcase(os.path.abspath(install))


# What the two First-Born fixes do, from their authors' pages (checked 2026-12-02), shown under "What it fixes".
FIXES = {
    "extender": {
        "name": "TS2 Extender", "author": "LazyDuchess", "url": LINKS["extender"],
        "fixes": ["First-Born Syndrome (the game's broken random number generator)",
                  "aging and other timed events breaking for good in old saves",
                  "pink flashing on 64-bit PCs",
                  "the slow make-up and accessories section in Create-a-Sim",
                  "Open For Business uniforms messing up employees' faces",
                  "the broken \"stood up\" date timer",
                  "broken wall cutaway textures",
                  "broken shadows and lighting"],
        "features": ["skip the intro videos", "a borderless window", "bigger menus (UI scaling, Legacy Collection)",
                     "separate tops and bottoms for every outfit type (with suitable custom content)",
                     "change personality in Create-a-Sim without the star sign changing",
                     "a Sims 3-style camera (optional)", "ocean reflections",
                     "Lua scripts for modders (the tracker's own bridge uses this)"],
    },
    "rpc": {
        "name": "Sims2RPC", "author": "LazyDuchess", "url": LINKS["rpc"],
        "note": "Its author now recommends TS2 Extender instead. Its fixes only work when the game is started with Sims2RPC.exe.",
        "fixes": ["First-Born Syndrome", "no more \"Too many iterations\" errors", "sharper shadows and lot imposters"],
        "features": ["a better live-mode camera", "Discord Rich Presence", "a borderless window",
                     "custom prices in the Design Tool", "choosing packs (experimental)"],
    },
}


def asi_version(state):
    """TS2 Extender's version from its .asi file's version resource (read-only), as "a.b.c", or None."""
    for f in state.get("mod_files") or []:
        n = f["name"].lower()
        if n.endswith(".asi") and "extender" in n and state.get("tsbin"):
            v = exe_version(os.path.join(state["tsbin"], f["name"]))
            if v and any(v):
                parts = list(v)
                while len(parts) > 3 and parts[-1] == 0:
                    parts.pop()
                return ".".join(map(str, parts))
    return None


def _vt(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:4]) or (0,)


def note(state, record=None, bridge_version=None, latest=None):
    """The main-screen note for one install (B6.2): {"kind": "install" | "switch" | "update" | None,
    "installed": version or None, "version_from": "tracker" | "file" | "bridge" | None, "latest": version or None}.
    An update is only suggested when both versions are known for sure."""
    out = {"kind": None, "installed": None, "version_from": None, "latest": (latest or {}).get("version")}
    if not state.get("install"):
        return out
    if state.get("blocked"):   # TS2 Extender stops this edition starting: never suggested; if it's there, say to undo it
        if state.get("extender"):
            out["kind"] = "remove"
        return out
    if state.get("extender"):
        rec = record if record and record.get("version") and state.get("tsbin") else None
        for ver, src in ((rec and rec["version"], "tracker"), (asi_version(state), "file"), (bridge_version, "bridge")):
            if ver:
                out["installed"], out["version_from"] = ver, src
                break
        if out["installed"] and out["latest"] and _vt(out["latest"]) > _vt(out["installed"]):
            out["kind"] = "update"
    elif state.get("fix") in ("official", "manual"):
        pass
    elif state.get("rpc"):
        out["kind"] = "switch"
    else:
        out["kind"] = "install"
    return out


def record_key(install):
    return "game_mods:" + os.path.normcase(os.path.abspath(install))
