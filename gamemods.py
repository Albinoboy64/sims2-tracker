"""Game mods in the game's own program folder (TSBin), and the First-Born Syndrome fix check.

Without a fix, The Sims 2 restarts its genetics dice from the same point every time it loads, so the first baby
born in each play session repeats the couple's first child. Two mods fix it: TS2 Extender and Sims2RPC (both by
LazyDuchess). They aren't .package files in Downloads, so the custom content scan doesn't see them: this module
lists the file names in the TSBin folder next to the game's Sims2EP9.exe.

Read-only: it lists folder contents and reads TS2Extender.ini's text for a version. It never opens, loads or runs
the mod files themselves, and never changes anything. Installing, updating and undoing TS2 Extender (only on the
owner's click) is modinstall.py; the tracker bridge for TS2 Extender is bridge.py.
"""
import hashlib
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

# TS2 Extender ships two builds (1.0.0, 4 Oct 2026): "LC" for the Legacy Collection and "UC" for the Ultimate Collection
# and fully patched disc copies; both need Mansion & Garden's Sims2EP9.exe. Its readme says it's tested with the Steam
# Legacy Collection and the Ultimate Collection. The owner's choice (3 Dec 2026): offer it on every copy, and on any copy
# but the Steam Legacy Collection (the one known to run it here) say first that it may stop the game from starting and
# that Undo takes it out. The server asks for that confirmation (risk_ok) before it changes anything.
TESTED = {"legacy-steam"}
UNTESTED = ("TS2 Extender hasn't been tried with this copy of the game, so it may stop the game from starting. "
            "If it does, open Live in the tracker's side bar and use Undo to take it out. "
            "Undo puts back every file it changed.")
# Kind -> what happened when it was tried. In the owner's game on 2 Dec 2026, TS2 Extender 1.0.0 (TS2ExtenderUC.asi +
# dsound.dll), most likely with the tracker's Live link script (the install adds it unless unticked), made the EA app's
# Ultimate Collection quit at start, before its window opened; it started again once the tracker's Undo had put the
# files back. Which of them did it isn't known (no game log that early; the tracker's log has rotated since), so the
# page offers it there without the Live link first.
# The page shows the first two sentences of a warning and folds the rest behind "More about this" (Part 8, P1), so the
# first two say what happened and what to do.
TRIED = {"ultimate-ea": ("When TS2 Extender 1.0.0 was tried on this Ultimate Collection on 2 December 2026, the game "
                         "quit as it started, until Undo put the files back. If that happens again, use Undo in Live to "
                         "take it out. The tracker's Live link script was most likely added at the same time, so it isn't "
                         "known which of the two caused it. This time TS2 Extender goes in on its own: add the Live link "
                         "later from Live once the game starts.")}
NEEDS_EP9 = ("TS2 Extender needs Mansion & Garden Stuff's program (Sims2EP9.exe), and this copy doesn't have it, so the "
             "tracker can't install it here.")
CANT_TELL = ("The tracker can't tell which edition this copy is, so it doesn't know which TS2 Extender download suits it.")

LINKS = {"extender": "https://github.com/LazyDuchess/TS2-Extender",
         "rpc": "https://db.modthesims.info/d/648220",
         "fixer": "https://github.com/Secondhand-Feraligatr/The-Sims-2-Legacy-Collection-Fixer"}

# The Sims 2 Legacy Collection Fixer (a community installer, v1.5.0 checked 3 Dec 2026) puts back IKEA Home Stuff and
# the radio songs EA cut from the Legacy Collection. The tracker only links to it (owner's choice, 3 Dec 2026): it's a
# program with EA's own content inside, keeps no backups and can't be undone. Its installer also puts TS2 Extender 0.40
# (TS2Extender.asi) and a second ASI loader (winmm.dll) next to the game, beside the tracker's wininet.dll if TS2
# Extender was installed first; Game mods then offers to put TS2 Extender right with the usual backup and Undo.
# It's spotted by its extra store items in the base game's catalogue (Extra-Items*.package), which nothing else adds.
FIXER_BINS = os.path.join("Base", "TSData", "Res", "Catalog", "Bins")
LOADERS = ("dsound.dll", "winmm.dll", "wininet.dll", "version.dll")   # as modinstall.LOADERS


def fixer_found(install):
    """Whether the Legacy Collection Fixer has been run on this copy. Read-only: lists one folder."""
    try:
        return any(n.lower().startswith("extra-items") and n.lower().endswith(".package")
                   for n in os.listdir(os.path.join(install, FIXER_BINS)))
    except (OSError, TypeError):
        return False


def added(install):
    """Whether the owner added this copy of the game by hand (not found through Steam, the EA app or the registry)."""
    try:
        return bool(install) and any(discovery.same_path(discovery.normalise_root(p) or p, install)
                                     for p in (discovery.added_folders() if discovery.added_folders else []))
    except Exception:  # noqa: BLE001
        return False


def install_kind(install):
    """'legacy-steam', 'legacy-ea', 'ultimate-ea' or 'disc', from the copy's contents (else its path); for a copy the owner
    added by hand, '<edition>-added' from its contents ('legacy-added', 'ultimate-added', 'disc-added',
    'unknown-added')."""
    p = (install or "").replace("\\", "/").lower()
    if added(install):
        ed = discovery.edition_of(install)
        if ed == "legacy" and "/steamapps/common/" in p:   # a Steam copy, added by hand (say, a library Steam didn't list)
            return "legacy-steam"
        return ed + "-added"
    # The edition from the copy's contents too, and only from the words in its path when they can't tell (Part 9: an
    # Ultimate Collection under a folder named "Legacy" was given TS2 Extender's Legacy download)
    ed = discovery.edition_of(install) if install else ""
    if ed == "legacy":
        return "legacy-steam" if "/steamapps/" in p else "legacy-ea"
    if ed == "ultimate":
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


_cache = {}   # the game program's version, by (path, size, modified time): reading it means reading the whole file


def _program_version(exe):
    try:
        st = os.stat(exe)
    except OSError:
        return None
    key = (exe, st.st_size, st.st_mtime_ns)
    if key not in _cache:
        if len(_cache) > 64:
            _cache.clear()
        _cache[key] = exe_version(exe)
    return _cache[key]


_DXVK = {}   # (path, size, mtime) -> is it DXVK's d3d9.dll


def is_dxvk(path):
    """(end plan 1.4) Is this d3d9.dll DXVK's? Other programs put a d3d9.dll next to the game too (ReShade's Direct3D 9
    install, for one), so the name alone isn't enough: DXVK's own file names itself inside. Read once per file version
    (up to 32 MB); a file that can't be read isn't called DXVK."""
    try:
        st = os.stat(path)
        key = (os.path.normcase(path), st.st_size, st.st_mtime_ns)
        if key not in _DXVK:
            with open(path, "rb") as f:
                raw = f.read(32 << 20)
            low = raw.lower()
            _DXVK[key] = b"dxvk" in low and b"reshade" not in low
        return _DXVK[key]
    except OSError:
        return False


def scan(install, confirmed=False, exe=None, downloads_known=None):
    """The First-Born fix state for one install:
    {install, kind, tsbin, files, fix: 'official' | 'extender' | 'rpc' | 'manual' | None, extender, rpc,
     extender_version, version, checked}.
    `confirmed` is the owner's own "I've fixed this another way" tick; `downloads_known` {recommended fix id: [files]}
    the recommended fixes the last Downloads check found (knownmods' "recommended"). TSBin is listed every time (one folder: a
    mod updated in place doesn't change the folder's time, I-GH1); only the program's version is cached."""
    exe = exe or _rig.game_exe(install) or discovery.game_exe(install)   # any other layout: its newest pack's program
    tsbin = os.path.dirname(exe) if exe else None
    files = _listing(tsbin) if tsbin else []
    low = {f["name"].lower(): f["name"] for f in files}
    extender = "ts2extender.ini" in low or any(n.endswith(".asi") and "extender" in n for n in low)
    rpc = "sims2rpc.exe" in low
    ver = _program_version(exe) if exe else None
    base = {"install": install, "kind": install_kind(install), "tsbin": tsbin,
            "files": files, "mod_files": [f for f in files if is_mod_file(f["name"])], "extender": extender, "rpc": rpc,
            "extender_version": _ini_version(os.path.join(tsbin, low["ts2extender.ini"])) if "ts2extender.ini" in low else None,
            "version": ".".join(map(str, ver)) if ver else None, "_ver": ver, "checked": int(time.time()),
            "dxvk": is_dxvk(os.path.join(tsbin, low["d3d9.dll"])) if "d3d9.dll" in low else False}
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
    feas = extender_feasible(install, exe, base["kind"])
    out["blocked"], out["zip"] = feas["reason"], feas["zip"]
    out["warn"] = None if feas["reason"] or base["kind"] in TESTED else TRIED.get(base["kind"], UNTESTED)
    out["links"] = LINKS
    if base["kind"].endswith("-added"):
        out["added"], out["feasible"] = True, feas
    out["loaders"] = [f["name"] for f in base["files"] if f["name"].lower() in LOADERS]
    out["legacy"] = base["kind"].startswith("legacy")
    out["fixer"] = out["legacy"] and fixer_found(install)
    out["ikea"] = discovery.has_ikea(install) if out["legacy"] else None
    out["plugins"] = plugins(tsbin, base["kind"], extender)
    out["bodyshop"] = bodyshop(install, base["kind"])
    out["downloads_known"] = dict(downloads_known or {})
    out["recommended"] = recommended(out)
    return out


def extender_zip(kind):
    """Which of TS2 Extender's downloads suits an install kind: "LC", "UC" or None (can't tell)."""
    ed = kind.split("-")[0]
    return {"legacy": "LC", "ultimate": "UC", "disc": "UC"}.get(ed)


def extender_feasible(install, exe=None, kind=None):
    """Whether TS2 Extender can be installed on this copy, read-only: {"ok", "reason" (None when it can), "zip"
    ("LC" | "UC" | None), "edition" (what the copy looks like, for Health check)}. It can when the edition is known
    and Mansion & Garden's Sims2EP9.exe is the program found; whether it has been tried there is `warn` in scan()."""
    kind = kind or install_kind(install)
    z = extender_zip(kind)
    reason = CANT_TELL if not z else None if exe and os.path.basename(exe).lower() == "sims2ep9.exe" else NEEDS_EP9
    return {"ok": not reason, "reason": reason, "zip": z, "edition": discovery.edition_of(install) if install else None}


# Recommended fixes (owner's list, 3 Dec 2026): from the Mod The Sims "Essential Mods Masterlist" (edited 12 May
# 2026) and each fix's own page, read but never downloaded. Links only: the tracker installs none of them (TS2
# Extender has its own Install above). "editions" are the ones each page says it suits; Body Shop Installer is never
# offered outside the Legacy Collection, because its page says it stops any other edition from starting. The tracker
# can only see a fix that sits next to the game's program; mods in Downloads are never marked found.
EVERY = ("legacy", "ultimate", "disc")
RECOMMENDED = [
    {"id": "extender", "name": "TS2 Extender", "author": "LazyDuchess", "url": LINKS["extender"], "editions": EVERY,
     "what": "First-Born Syndrome, pink flashing, slow make-up in Create-a-Sim and \"too many iterations\" errors, and more.",
     "note": "Install, update and Undo are in Live."},   # (Part 8, P7: its one home)
    {"id": "objlimit", "name": "Object Limit Fix", "author": "spockthewok", "url": "https://github.com/spockthewok/TS2ObjectLimitFix",
     "editions": ("ultimate", "disc"), "what": "Build and Buy crashes once a game has a lot of custom content.",
     "note": "Its page was archived on 24 November 2026: it still downloads, but won't be updated.",
     "not_for": "it's made for the Ultimate Collection and disc copies"},
    {"id": "shadow", "name": "Sim Shadow Fix", "author": "Nopke", "url": "https://modthesims.info/d/569585/sim-shadow-fix-updated-2-jan-16.html",
     "editions": ("ultimate", "disc"), "what": "Sims' and pets' shadows indoors showing as black boxes on newer graphics cards.",
     "note": "It comes in four shades: use only one.", "not_for": "the Legacy Collection doesn't need it"},
    {"id": "abduction", "name": "Abduction Reaction Fix", "author": "kestrellyn", "url": "https://modthesims.info/d/634378/abduction-reaction-fix.html",
     "editions": EVERY, "what": "After an alien abduction, the household being woken and left standing about.",
     "note": "EA's February 2025 patch for the Legacy Collection eased this, but the fix still helps."},
    {"id": "s2pci", "name": "Sims2Pack Clean Installer", "author": "Mootilda",
     "url": "https://modthesims.info/d/409950/sims2pack-clean-installer-v1-6-22-updated-aug-2-2014.html", "editions": EVERY,
     "what": "Installing .sims2pack files, and choosing what goes in. The Legacy Collection has no installer of its own.",
     "note": "A program rather than a fix. It needs .NET Framework 2.0."},
    {"id": "bodyshop", "name": "Body Shop Installer", "author": "CroconawSims", "url": "https://modthesims.info/d/690428/",
     "editions": ("legacy",), "what": "Puts Body Shop back into the Legacy Collection (copying it in by hand makes it crash).",
     "note": "It changes Windows registry settings and comes with an uninstaller. Its author says the installer's code was written with AI.",
     "not_for": "its page warns it stops any other edition from starting"},
]


# Mod program files people put next to the game (TSBin, or TSBin\mods for Sims2RPC), known by their SHA-256 and, failing
# that, by their file name (I-GF2, I-CC9, gameplay mods by name). Hashes from each author's own release (12 Dec 2026):
# GitHub's published SHA-256 for spockthewok's files (no download needed), and LazyDuchess' and Visible Hood FX's files
# read once with the owner's yes (never kept). All of these are made for the Ultimate Collection and disc copies' Mansion
# & Garden program. On the Legacy Collection TS2 Extender's own build does the job of the four marked legacy_extender
# (masterlist "Legacy Version" links and TS2 Extender's notes); its Object Limit link also points to TS2 Extender, whose
# notes never mention an object limit, so that isn't claimed. Nothing here is ever loaded, run or moved: the tracker only reads names and hashes.
PLUGINS = [
    {"id": "objlimit", "name": "Object Limit Fix", "author": "spockthewok", "recommended": "objlimit",
     "files": ("ts2objectlimitfix.asi",), "sha256": {"8e7b963fc75ad8a479567480496608474bcad01f68bfab9e0ee2cebe43df7163": "1.0.0"},
     "editions": ("ultimate", "disc"), "what": "stops Build and Buy crashes with a lot of custom content"},
    {"id": "memcap", "legacy_extender": True, "name": "Pink flashing fix (TS2MemCapRemover)", "author": "spockthewok",
     "files": ("ts2memcapremover-v1.asi", "ts2memcapremover-v2.asi"),
     "sha256": {"189c455d289be92c40eea1401a4b63d21b82047d0c402884a2768401b910155c": "1.0.0, first file",
                "af96e0eaeea13b500fae1d80976626a8b1ef305ab1fc8b1509c1957cd31bf618": "1.0.0, second file"},
     "editions": ("ultimate", "disc"), "extender_has": True, "what": "stops pink flashing on 64-bit Windows"},
    {"id": "randomizer", "legacy_extender": True, "name": "Randomizer Fixes (First-Born fix)", "author": "LazyDuchess",
     "files": ("randomizer.asi",), "sha256": {"c2dcd08eb81d06024be4b5e05ae273dd02097ebc6bc7cef56a6ce7e6d0989a90": "May 2021"},
     "editions": ("ultimate", "disc"), "extender_has": True, "what": "fixes First-Born Syndrome"},
    {"id": "makeuplag", "legacy_extender": True, "name": "CAS Makeup Lag Fix", "author": "LazyDuchess",
     "files": ("ts2-makeup-lag-fix.asi",), "sha256": {"7d48c1e04ab2497147e7112da4e78cbb4889d6a43e3bc2198bb170e440d229b6": "June 2024"},
     "editions": ("ultimate", "disc"), "extender_has": True, "what": "stops make-up and accessories being slow in Create-a-Sim"},
    {"id": "rpclib", "legacy_extender": True, "name": "RPCLib", "author": "LazyDuchess",
     "files": ("rpclib.asi",), "sha256": {"8d2f41b79cc7d058a99281eef2eed874d773e0e18a6147bc643bc0694003a1f9": "February 2022"},
     "editions": ("ultimate", "disc"), "what": "stops \"too many iterations\" errors, with sharper lot imposters"},
    {"id": "vhfx", "name": "Visible Hood FX", "author": "spockthewok",
     "files": ("ts2visiblehoodfx.asi",), "sha256": {"a5a9f6a21fcdf04b78000c6d7b38d08450ea50a2db70ac74ddecb9e008931760": "2.1.0"},
     "editions": ("ultimate", "disc"), "what": "shows the neighbourhood's bridges, effects and decals around a lot"},
]
PLUGIN_BY_ID = {p["id"]: p for p in PLUGINS}
EDITION_WORDS = {"legacy": "the Legacy Collection", "ultimate": "the Ultimate Collection", "disc": "disc copies"}
# Body Shop Installer for the Legacy Collection (CroconawSims, Update 6, 7 Dec 2026; read from its own source code with
# the owner's yes): Inno Setup puts TS2BodyShop.exe in <game>\EP9\CSBin, with its optional BodyShopHack.dll and
# BodyShopLauncher.exe beside it, and unins000.exe in the game folder. The Legacy Collection has no CSBin of its own.
BODYSHOP_DIR = os.path.join("EP9", "CSBin")
BODYSHOP_FILES = ("ts2bodyshop.exe", "bodyshophack.dll", "bodyshoplauncher.exe")
_PLUGIN_HASH = {}   # path -> ((mtime_ns, size), SHA-256)
PLUGIN_MAX = 64 << 20   # an add-on file bigger than this isn't hashed (the real ones are under 100 KB)


def _sha256(path):
    try:
        st = os.stat(path)
        key = (st.st_mtime_ns, st.st_size)
        got = _PLUGIN_HASH.get(path)
        if got and got[0] == key:
            return got[1]
        if st.st_size > PLUGIN_MAX:
            return None
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        if len(_PLUGIN_HASH) > 256:
            _PLUGIN_HASH.clear()
        _PLUGIN_HASH[path] = (key, h.hexdigest())
        return h.hexdigest()
    except OSError:
        return None


def plugins(tsbin, kind, extender=False):
    """The known mod program files next to the game (TSBin and its mods folder), read-only: [{id, name, author, file, where
    ("TSBin" or "TSBin\\mods"), version (from its hash, or None for another build), status ("ok", "other_edition"
    or "extender_has"), why}]. By hash first, then by name; a file of any other name is never claimed."""
    if not tsbin:
        return []
    ed = (kind or "").split("-")[0]
    by_hash = {h: (p, v) for p in PLUGINS for h, v in p["sha256"].items()}
    by_name = {n: p for p in PLUGINS for n in p["files"]}
    out = []
    for where, folder in (("TSBin", tsbin), ("TSBin\\mods", os.path.join(tsbin, "mods"))):
        for f in _listing(folder):
            low = f["name"].lower()
            if not low.endswith(".asi"):
                continue
            digest = _sha256(os.path.join(folder, f["name"]))
            p, version = by_hash.get(digest, (None, None))
            if p is None:
                p = by_name.get(low)
            if p is None:
                continue
            item = {"id": p["id"], "name": p["name"], "author": p["author"], "file": f["name"], "where": where,
                    "version": version, "status": "ok", "why": None}
            if ed in EDITION_WORDS and ed not in p["editions"]:
                item["status"] = "other_edition"
                item["why"] = (f"made for {' and '.join(EDITION_WORDS[e] for e in p['editions'])}, not {EDITION_WORDS[ed]}'s program, "
                               "so it may stop the game from starting or simply do nothing."
                               + (" TS2 Extender does this job here." if ed == "legacy" and p.get("legacy_extender") else ""))
            elif p.get("extender_has") and extender:
                item["status"] = "extender_has"
                item["why"] = "TS2 Extender already includes this fix, so this file isn't needed alongside it."
            out.append(item)
    return out


def bodyshop(install, kind):
    """Body Shop Installer's files in this copy (read-only): {"found": bool, "files": [names], "other_edition": bool}.
    On the Legacy Collection TS2BodyShop.exe in EP9\\CSBin is its doing; on another edition only its own add-on
    files (BodyShopHack.dll, BodyShopLauncher.exe) are, since that edition's own Body Shop may sit in a CSBin too."""
    out = {"found": False, "files": [], "other_edition": False}
    if not install:
        return out
    names = {f["name"].lower(): f["name"] for f in _listing(os.path.join(install, BODYSHOP_DIR))}
    ed = (kind or "").split("-")[0]
    if ed == "legacy":
        out["files"] = [names[n] for n in BODYSHOP_FILES if n in names]
        out["found"] = "ts2bodyshop.exe" in names
    else:
        out["files"] = [names[n] for n in BODYSHOP_FILES[1:] if n in names]
        out["found"] = out["other_edition"] = bool(out["files"])
    return out


def recommended(state):
    """The recommended fixes for one install's edition: [{id, name, author, url, what, note, status, why}], where
    status is "found" (seen next to the game, or in Downloads at its last check: `state["downloads_known"]`
    {recommended id: [files]}), "for" (suits this copy), "not_needed" (Sim Shadow Fix with DXVK's d3d9.dll next to the
    game), "not_for" (another edition's, or the edition is unknown) or "found_not_for" (another edition's, and found
    here). Never "found" for a fix the tracker can't see."""
    ed = (state.get("kind") or "unknown").split("-")[0]
    names = {f["name"].lower() for f in state.get("files") or []}
    seen = {}   # recommended id -> where it was found, in words
    for p in state.get("plugins") or []:
        rid = PLUGIN_BY_ID.get(p["id"], {}).get("recommended")
        if rid:
            seen.setdefault(rid, f"{p['file']} is next to the game" + (f" (version {p['version']})" if p.get("version") else ""))
    if (state.get("bodyshop") or {}).get("found"):
        seen["bodyshop"] = "its files are in the game's EP9\\CSBin folder"
    for rid, files in (state.get("downloads_known") or {}).items():
        seen.setdefault(rid, "it was in Downloads at the last Downloads check")
    out = []
    for r in RECOMMENDED:
        item = {k: r[k] for k in ("id", "name", "author", "url", "what", "note")}
        where = seen.get(r["id"])
        if ed not in r["editions"] and set(r["editions"]) != set(EVERY):   # an unknown edition: only those for every one
            why = r.get("not_for") if ed in EVERY else "the tracker can't tell which edition this copy is"
            if where and ed in EVERY:
                item["status"], item["why"] = "found_not_for", f"{where}, but {why}"
            else:
                item["status"], item["why"] = "not_for", why
        elif r["id"] == "extender" and state.get("extender"):
            item["status"], item["why"] = "found", "found next to the game"
        elif r["id"] == "shadow" and state.get("dxvk", "d3d9.dll" in names):
            item["status"], item["why"] = "not_needed", "DXVK (d3d9.dll) is next to the game, and the fix isn't needed with it"
        elif where:
            item["status"], item["why"] = "found", where
        else:
            item["status"], item["why"] = "for", None
        out.append(item)
    return out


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


_ASI_HASH = {}   # path -> ((mtime_ns, size), SHA-256): the installed TS2 Extender file, hashed once per change


def installed_asi(state):
    """{file name (lower case): SHA-256} of the TS2 Extender program files (.asi) in the game's TSBin (read-only)."""
    out = {}
    for f in state.get("mod_files") or []:
        n = f["name"].lower()
        if n.endswith(".asi") and "extender" in n and state.get("tsbin"):
            p = os.path.join(state["tsbin"], f["name"])
            try:
                st = os.stat(p)
                key = (st.st_mtime_ns, st.st_size)
                got = _ASI_HASH.get(p)
                if not got or got[0] != key:
                    h = hashlib.sha256()
                    with open(p, "rb") as fh:
                        for chunk in iter(lambda: fh.read(1 << 20), b""):
                            h.update(chunk)
                    got = _ASI_HASH[p] = (key, h.hexdigest())
                out[n] = got[1]
            except OSError:
                continue
    return out


def _vt(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:4]) or (0,)


def note(state, record=None, bridge_version=None, latest=None):
    """The main-screen note for one install (B6.2): {"kind": "install" | "switch" | "update" | None,
    "installed": version or None, "version_from": "tracker" | "file" | "bridge" | None, "latest": version or None}.
    An update is only suggested when both versions are known for sure."""
    out = {"kind": None, "installed": None, "version_from": None, "latest": (latest or {}).get("version")}
    if not state.get("install"):
        return out
    if state.get("blocked"):   # the tracker can't install it here: never suggested; if it's there, say so
        if state.get("extender"):
            out["kind"] = "remove"
        return out
    if state.get("extender"):
        rec = record if record and record.get("version") and state.get("tsbin") else None
        if rec and state.get("fixer") and not _record_holds(rec):   # the Fixer wrote its own TS2 Extender over the tracker's
            rec = None
        for ver, src in ((rec and rec["version"], "tracker"), (asi_version(state), "file"),
                         (state.get("extender_version"), "ini"), (bridge_version, "bridge")):
            if ver:
                out["installed"], out["version_from"] = ver, src
                break
        if out["installed"] and out["latest"] and _vt(out["latest"]) > _vt(out["installed"]):
            out["kind"] = "update"
        # 7.60: is the installed file the latest release's? (Its version number alone can't tell builds apart.)
        want = ((latest or {}).get("asi") or {}).get(extender_zip(state.get("kind") or "") or "")
        have = installed_asi(state) if want else {}
        if want and have:
            same = any(want.get(n) == h for n, h in have.items())
            out["file_check"] = "latest" if same else "different"
            if same:
                out["installed"] = out["latest"] or out["installed"]
                if out["kind"] == "update":
                    out["kind"] = None
            elif out["latest"]:
                out["kind"] = "update"   # an older (or other) build, whatever its file says
        loaders = state.get("loaders") or []
        if state.get("fixer") and (len(loaders) > 1 or out["kind"] == "update" or not out["installed"]):
            out["kind"], out["loaders"] = "fixer", loaders   # its older TS2 Extender, and maybe two loaders: put it right
    elif state.get("fix") in ("official", "manual"):
        pass
    elif state.get("rpc"):
        out["kind"] = "switch"
    elif not state.get("warn"):   # not tried with this copy: offered in Game mods with a warning, never pushed
        out["kind"] = "install"
    return out


def _record_holds(rec):
    """Whether the TS2 Extender files the tracker installed are still the ones there (same SHA-256)."""
    import hashlib
    for f in rec.get("files") or []:
        if str(f.get("path", "")).lower().endswith(".asi"):
            try:
                with open(f["path"], "rb") as fh:
                    if hashlib.sha256(fh.read()).hexdigest() != f.get("sha256"):
                        return False
            except OSError:
                return False
    return True


def record_key(install):
    return "game_mods:" + os.path.normcase(os.path.abspath(install))
