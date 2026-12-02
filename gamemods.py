"""Game mods in the game's own program folder (TSBin), and the First-Born Syndrome fix check.

Without a fix, The Sims 2 restarts its genetics dice from the same point every time it loads, so the first baby
born in each play session repeats the couple's first child. Two mods fix it: TS2 Extender and Sims2RPC (both by
LazyDuchess). They aren't .package files in Downloads, so the custom content scan doesn't see them: this module
lists the file names in the TSBin folder next to the game's Sims2EP9.exe.

Read-only: it lists folder contents and reads TS2Extender.ini's text for a version. It never opens, loads or runs
the mod files themselves, and never changes anything.
"""
import os
import re
import struct
import time

from ts2gen import rig as _rig

# Install kind -> the first game version (a, b, c, d) whose own code fixes First-Born Syndrome. Empty: no official
# version fixes it (checked 2026-12-02: none of the Legacy Collection's 8 patches mentions it, and EA's own forum
# still lists the bug). If EA ever ships a fix, one line here makes the note say so for those installs.
OFFICIAL_FBS_FIX = {}

LINKS = {"extender": "https://github.com/LazyDuchess/TS2-Extender",
         "rpc": "https://db.modthesims.info/d/648220"}


def install_kind(install):
    """'legacy-steam', 'legacy-ea', 'ultimate-ea' or 'disc', from the install folder's path."""
    p = (install or "").replace("\\", "/").lower()
    if "legacy" in p:
        return "legacy-steam" if "/steamapps/" in p else "legacy-ea"
    if "ultimate" in p:
        return "ultimate-ea"
    return "disc"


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
    exe = exe or _rig.game_exe(install)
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
    out["links"] = LINKS
    return out


def setting_key(install):
    return "fbs_fix_confirmed:" + os.path.normcase(os.path.abspath(install))
