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


def scan(install, confirmed=False, exe=None):
    """The First-Born fix state for one install:
    {install, kind, tsbin, files, fix: 'official' | 'extender' | 'rpc' | 'manual' | None, extender, rpc,
     extender_version, version, checked}.
    `confirmed` is the owner's own "I've fixed this another way" tick. TSBin is listed every time (one folder: a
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
            "version": ".".join(map(str, ver)) if ver else None, "_ver": ver, "checked": int(time.time())}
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


def recommended(state):
    """The recommended fixes for one install's edition: [{id, name, author, url, what, note, status, why}], where
    status is "found" (TS2 Extender seen next to the game), "for" (suits this copy), "not_needed" (Sim Shadow Fix with
    DXVK's d3d9.dll next to the game) or "not_for" (another edition's, or the edition is unknown). Never "found" for a
    fix the tracker can't see."""
    ed = (state.get("kind") or "unknown").split("-")[0]
    names = {f["name"].lower() for f in state.get("files") or []}
    out = []
    for r in RECOMMENDED:
        item = {k: r[k] for k in ("id", "name", "author", "url", "what", "note")}
        if ed not in r["editions"] and set(r["editions"]) != set(EVERY):   # an unknown edition: only those for every one
            item["status"], item["why"] = "not_for", (r.get("not_for") if ed in EVERY
                                                      else "the tracker can't tell which edition this copy is")
        elif r["id"] == "extender" and state.get("extender"):
            item["status"], item["why"] = "found", "found next to the game"
        elif r["id"] == "shadow" and "d3d9.dll" in names:
            item["status"], item["why"] = "not_needed", "DXVK (d3d9.dll) is next to the game, and the fix isn't needed with it"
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
