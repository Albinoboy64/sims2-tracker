"""Find every Sims 2 "location" on this PC.

A location is a Sims 2 user folder: the folder that holds a `Neighborhoods`
folder with at least one saved neighbourhood (`<id>/<id>_Neighborhood.package`).
People can have several: the Ultimate Collection, the original game, the Legacy
Collection, OneDrive copies, backups on another drive, or folders made with the
game's -userdir switch.

Two passes:
  * quick  - the usual places (your real Documents folder, OneDrive, Public
             Documents), checked in well under a second;
  * deep   - a time-limited, read-only walk of every fixed drive that skips
             Windows, program folders and other places saves never live.
The game's own install templates (inside ...\\TSData\\Res\\) are ignored: they
are the starting copies, not your saves.
"""
import ctypes
import os
import re
import string
import time
from collections import deque
from dataclasses import dataclass, field

# Windows' own programs by their full path, so a file of the same name in another folder is never run instead
WINDOWS = os.environ.get("SystemRoot") or r"C:\Windows"
POWERSHELL = os.path.join(WINDOWS, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")

SKIP_NAMES = {
    "windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "$windows.~bt",
    "$windows.~ws", "$getcurrent", "$sysreset", "system volume information", "recovery", "perflogs",
    "appdata", "windowsapps", "xboxgames", "node_modules", ".git", "__pycache__", "msocache",
    "config.msi", "boot", "intel", "amd", "nvidia", "drivers", "inetpub", "tsdata", "characters", "lots",
    "storytelling", "thumbnails", "downloads cache", "cache", "temp", "tmp", "steamapps",
}
MAX_DEPTH = 7


def _known_folder(guid_str):
    """Real path of a Windows known folder (handles moved/redirected Documents)."""
    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(guid_str), ctypes.byref(g))
        p = ctypes.c_wchar_p()
        ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p))
        path = p.value
        ctypes.windll.ole32.CoTaskMemFree(p)
        return path
    except Exception:  # noqa: BLE001
        return None


def documents_folders():
    out = []
    for guid in ("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",   # Documents
                 "{ED4824AF-DCE4-45A8-81E2-FC7965083634}"):  # Public Documents
        p = _known_folder(guid)
        if p:
            out.append(p)
    home = os.path.expanduser("~")
    out.append(os.path.join(home, "Documents"))
    for env in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if os.environ.get(env):
            out.append(os.path.join(os.environ[env], "Documents"))
    seen, uniq = set(), []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen and os.path.isdir(p):
            seen.add(k)
            uniq.append(p)
    return uniq


DOWNLOADS_GUID = "{374DE290-123F-4565-9164-39C4925E467B}"   # FOLDERID_Downloads


def windows_downloads():
    """Windows' own Downloads folder, where the browser saves (it may have been moved to another drive or OneDrive);
    <home>\\Downloads if Windows can't say."""
    return _known_folder(DOWNLOADS_GUID) or os.path.join(os.path.expanduser("~"), "Downloads")


def is_hood_file(name):
    """True for a neighbourhood's main file name, in any letter case (audit WC2: Mac and zip copies can have
    "n001_neighborhood.package")."""
    return name.lower().endswith("_neighborhood.package")


def has_hood_file(folder):
    """True if `folder` holds a neighbourhood file: the one test of "is this a neighbourhood folder?" (D10). False
    when it can't be read."""
    try:
        return any(is_hood_file(f) for f in os.listdir(folder))
    except OSError:
        return False


def user_dir_of(hood_dir):
    """The user folder (location) a neighbourhood folder is in: <user folder>\\Neighborhoods\\<id>."""
    return os.path.dirname(os.path.dirname(hood_dir))


def downloads_of(user_dir):
    """A user folder's Downloads folder, where the game reads custom content."""
    return os.path.join(user_dir, "Downloads")


def is_location(folder):
    """True if `folder` holds a Neighborhoods folder with at least one saved neighbourhood."""
    nb = os.path.join(folder, "Neighborhoods")
    if not os.path.isdir(nb) or _is_template(folder):
        return False
    try:
        with os.scandir(nb) as entries:
            for entry in entries:
                if not entry.is_dir():
                    continue
                # (the usual name first, then any letter case; one folder that can't be read (locked, or a OneDrive
                # placeholder) mustn't hide the rest (GH2), and has_hood_file says False for it)
                if os.path.isfile(os.path.join(entry.path, entry.name + "_Neighborhood.package")) or has_hood_file(entry.path):
                    return True
    except OSError:
        return False
    return False


def _is_template(path):
    p = os.path.normcase(path)
    return os.sep + "tsdata" + os.sep in p + os.sep or os.sep + "res" + os.sep + "userdata" in p


def location_for(path):
    """Accept a location folder, its Neighborhoods folder, or one neighbourhood folder."""
    path = os.path.abspath(path)
    for cand in (path, os.path.dirname(path), os.path.dirname(os.path.dirname(path))):
        if is_location(cand):
            return cand
    return None


def quick_scan():
    found = []
    for docs in documents_folders():
        # "Electronic Arts" is where some Legacy Collection installs keep their saves.
        for base in (os.path.join(docs, "EA Games"), os.path.join(docs, "Electronic Arts"), docs, os.path.join(docs, "My Games")):
            try:
                entries = list(os.scandir(base))
            except OSError:
                continue
            for e in entries:
                if e.is_dir() and is_location(e.path):
                    found.append(e.path)
    return _dedupe(found)


def fixed_drives():
    drives = []
    for letter in string.ascii_uppercase:
        root = f"{letter}:\\"
        try:
            if os.path.exists(root) and ctypes.windll.kernel32.GetDriveTypeW(root) == 3:  # DRIVE_FIXED
                drives.append(root)
        except Exception:  # noqa: BLE001
            pass
    return drives


def deep_scan(budget_seconds=40.0, on_found=None, roots=None):
    """Breadth-first, read-only search for Neighborhoods folders. Stops after the time budget."""
    deadline = time.monotonic() + budget_seconds
    found = []
    queue = deque((r, 0) for r in (roots or ([os.path.expanduser("~")] + fixed_drives())))
    seen = set()
    while queue and time.monotonic() < deadline:
        folder, depth = queue.popleft()
        key = os.path.normcase(folder)
        if key in seen:
            continue
        seen.add(key)
        try:
            with os.scandir(folder) as it:
                subdirs = [e for e in it if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        for e in subdirs:
            name = e.name.lower()
            if name == "neighborhoods":
                if is_location(folder) and folder not in found:
                    found.append(folder)
                    if on_found:
                        on_found(folder)
                continue
            if depth + 1 <= MAX_DEPTH and name not in SKIP_NAMES and not name.startswith("."):
                queue.append((e.path, depth + 1))
    return _dedupe(found), (not queue)  # (locations, finished)


def _dedupe(paths):
    seen, out = set(), []
    for p in paths:
        k = os.path.normcase(os.path.realpath(p))
        if k not in seen:
            seen.add(k)
            out.append(os.path.realpath(p))
    return out


# ---------------------------------------------------------------- game installs
# Where the GAME itself is installed (not the saves). Used for the game's original
# neighborhoods (health-check comparison) and career / LTW names. Covers the
# Ultimate Collection (Origin / EA app), the Legacy Collection (Steam / EA app)
# and older disc installs.
# Folder names of the game in other languages, and with dots or underscores for spaces ("The.Sims.2.Legacy").
GAME_NAMES = ("the sims 2", "the sims™ 2", "the sims2", "die sims 2", "les sims 2", "los sims 2", "de sims 2",
              "i sims 2", "the sims 2™")


def _words(name):
    """A folder name as plain lower-case words: dots and underscores read as spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[._]+", " ", str(name or ""))).strip().lower()


def _game_name(name):
    """Whether a folder's name looks like The Sims 2 in any of the ways people and installers write it."""
    return _words(name).startswith(GAME_NAMES)


def _steam_libraries():
    """Every Steam library folder on this PC (Steam can keep games on several drives)."""
    roots = []
    try:
        import winreg
        for hive, key, value in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    roots.append(os.path.normpath(winreg.QueryValueEx(k, value)[0]))
            except OSError:
                pass
    except ImportError:
        pass
    roots += [os.path.expandvars(r"%ProgramFiles(x86)%\Steam"), os.path.expandvars(r"%ProgramFiles%\Steam")]
    libs = []
    for steam in roots:
        vdf = os.path.join(steam, "steamapps", "libraryfolders.vdf")
        libs.append(steam)
        libs += parse_library_folders(vdf)
    for drive in fixed_drives():  # common hand-made library folders
        for name in ("SteamLibrary", "Steam", "Games\\SteamLibrary", "Games\\Steam"):
            libs.append(os.path.join(drive, name))
    return [p for p in _dedupe_dirs(libs) if os.path.isdir(os.path.join(p, "steamapps"))]


def parse_library_folders(vdf_path):
    """Read the "path" entries from Steam's libraryfolders.vdf."""
    try:
        with open(vdf_path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return []
    return [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', text)]


def _registry_installs():
    """Install folders the EA app / Origin / disc installers record in the registry."""
    found = []
    try:
        import winreg
    except ImportError:
        return found
    for base in (r"SOFTWARE\WOW6432Node\EA Games", r"SOFTWARE\EA Games", r"SOFTWARE\WOW6432Node\Electronic Arts",
                 r"SOFTWARE\Electronic Arts"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    sub = winreg.EnumKey(k, i)
                    if "sims 2" not in sub.lower() and "sims™ 2" not in sub.lower():
                        continue
                    try:
                        with winreg.OpenKey(k, sub) as s:
                            for value in ("Install Dir", "InstallDir", "Install Location"):
                                try:
                                    found.append(os.path.normpath(winreg.QueryValueEx(s, value)[0]))
                                except OSError:
                                    pass
                    except OSError:
                        pass
        except OSError:
            pass
    return found


FOUND_FOR = 30
_found_cache = (None, 0.0, [])   # (key, when, the installs found by themselves)
_found_lock = __import__("threading").Lock()
_added_roots = {}   # {a folder added by hand: (when, its game folder)}: working it out looks through the folders beside it (436)


def game_installs(extra_steam_libraries=()):
    """Folders where The Sims 2 is installed (any edition): the ones found by themselves, then the ones the owner
    added by hand (Health Check > Add a game folder). The search of the registry and the drives is remembered for
    FOUND_FOR seconds (it took ~70 ms, and a 3D face asked twice), and so is each added folder's game folder while it's there; the list
    of added folders is always current."""
    global _found_cache
    key = (_found_installs, tuple(extra_steam_libraries))
    with _found_lock:
        k, t, got = _found_cache
        fresh = k == key and 0 <= time.time() - t < FOUND_FOR
    if not fresh:
        got = _found_installs(extra_steam_libraries)
        with _found_lock:
            _found_cache = (key, time.time(), got)
    out = list(got)
    for p in (added_folders() if added_folders else []):
        root = added_root(p)
        if root and not any(same_path(root, o) for o in out):
            out.append(root)
    return out


def added_root(p):
    """normalise_root of a folder added by hand, kept for a while (436; 619: naming each game folder asked afresh too)."""
    t, root = _added_roots.get(p, (0.0, None))
    if not root or not 0 <= time.time() - t < FOUND_FOR or not os.path.isdir(root) or not os.path.isdir(p):
        root = normalise_root(p)
        _added_roots[p] = (time.time(), root)
    return root


def _found_installs(extra_steam_libraries=()):
    """The installs found by themselves: the registry, Program Files and every Steam library."""
    cands = _registry_installs()
    for pf in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), r"C:\Program Files (x86)", r"C:\Program Files"):
        if not pf:
            continue
        for vendor in ("EA Games", "Origin Games", "EA GAMES", "Electronic Arts"):
            base = os.path.join(pf, vendor)
            try:
                cands += [e.path for e in os.scandir(base) if e.is_dir() and _game_name(e.name)]
            except OSError:
                pass
    for lib in list(_steam_libraries()) + list(extra_steam_libraries):
        common = os.path.join(lib, "steamapps", "common")
        try:
            cands += [e.path for e in os.scandir(common) if e.is_dir() and _game_name(e.name)]
        except OSError:
            pass
    cands += _epic_installs() + _by_contents(_plain_game_places())
    # Keep only real installs: they contain the game's TSData folders somewhere inside.
    out = []
    for c in _dedupe_dirs(cands):
        try:
            if any(os.path.isdir(os.path.join(c, sub, "TSData")) or sub == "TSData" for sub in os.listdir(c)):
                out.append(c)
        except OSError:
            pass
    out = _dedupe_dirs([whole_game(p) or p for p in out])   # (117) one registry entry a pack: still one game
    # Drop folders inside another install (the registry sometimes points at a sub-folder).
    keys = [os.path.normcase(p) + os.sep for p in out]
    out = [p for p, k in zip(out, keys) if not any(k != o and k.startswith(o) for o in keys)]
    return _group_disc_folders(out)


EPIC_MANIFESTS = os.path.join(os.environ.get("ProgramData") or r"C:\ProgramData", "Epic", "EpicGamesLauncher", "Data", "Manifests")


def _epic_installs(folder=None):
    """Install folders the Epic Games launcher lists for The Sims 2 (EA sells the Legacy Collection there too;
    audit GH7). Each installed game has a small JSON .item file; only its name and folder are read."""
    import json
    folder = folder or EPIC_MANIFESTS
    out = []
    for e in _safe_scandir(folder):
        if not e.name.lower().endswith(".item"):
            continue
        try:
            if e.stat().st_size > 1_000_000:
                continue
            with open(e.path, encoding="utf-8-sig", errors="replace") as f:
                item = json.load(f)
        except (OSError, ValueError):
            continue
        loc = item.get("InstallLocation") if isinstance(item, dict) else None
        if isinstance(loc, str) and loc and (_game_name(item.get("DisplayName")) or _game_name(os.path.basename(os.path.normpath(loc)))
                                             or "sims 2" in _words(item.get("DisplayName"))):
            out.append(os.path.normpath(loc))
    return out


def _plain_game_places():
    """Folders people install games into by hand: a Games folder on every fixed drive, and Program Files."""
    places = [os.path.join(d, "Games") for d in fixed_drives()]
    places += [p for p in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")) if p]
    return places


def _by_contents(places):
    """Game folders straight inside these folders, told by their contents whatever they're called: the base game's
    TSData and a game program (Sims2*.exe), as for a copy the owner adds (audit GH7). Read-only, a few levels deep."""
    out = []
    for place in _dedupe_dirs(places):
        for e in _safe_scandir(place):
            try:
                if not e.is_dir() or e.name.startswith((".", "$")):
                    continue
            except OSError:
                continue
            # cheap first look: the folder or one inside it has its own TSData, or (for a small wrapper folder such as
            # a download's "game") one a level further down
            kids = [k.path for k in _safe_scandir(e.path) if k.is_dir()]
            if not (_own_tsdata(e.path) or any(_own_tsdata(k) for k in kids)
                    or (len(kids) <= 3 and any(_own_tsdata(g.path) for k in kids for g in _safe_scandir(k) if g.is_dir()))):
                continue
            root, _ = game_from_folder(e.path)
            if not root:
                continue
            kids = [k.path for k in _safe_scandir(root) if k.is_dir() and _own_tsdata(k.path) and _game_name(k.name)]
            if not _own_tsdata(root) and kids and game_from_root(root).edition not in ("legacy", "ultimate"):
                root = _group_disc_folders(kids)[0]   # CD/DVD packs side by side: keyed by the base game, as always
            out.append(root)
    return out


# Set by the server: function() -> the game folders the owner added by hand (setting "game_folders"), or None.
added_folders = None


def _own_tsdata(folder):
    return os.path.isdir(os.path.join(folder, "TSData"))


# (1237) what the game reads or writes in a save folder, beside Neighborhoods
_SAVE_PARTS = frozenset("cameras collections config downloads logs lotcatalog movies music packagedlots paintings projects savedsims storytelling teleport thumbnails".split())
_PACK_FOLDER = re.compile(r"(base|ep\d|sp\d|double deluxe)$", re.I)


def game_folder_over(path):
    """(1188) The game's own folder that `path` is, or is anywhere inside, or None: a program folder (one with TSData, or with the packs' folders
    that have it, as Steam's and EA's are), a save folder itself, or anything in its Neighborhoods, Downloads or another of the game's folders in it. Told by what's there, so it needs no list of
    installs. A folder of its own beside the saves is fine: some keep the tracker there. Read only."""
    at = os.path.realpath(path)
    if is_location(at):
        return at
    while True:
        if os.path.basename(at).lower() in _SAVE_PARTS and is_location(os.path.dirname(at)):
            return at
        if _own_tsdata(at) or os.path.basename(at).lower() in ("tsdata", "neighborhoods") and os.path.isdir(at):
            return at
        if any(_PACK_FOLDER.match(e.name) and e.is_dir() and (_own_tsdata(e.path) or _own_tsdata(os.path.join(e.path, "Base"))) for e in _safe_scandir(at)):
            return at
        up = os.path.dirname(at)
        if up == at:
            return None
        at = up


def tracker_there(data_dir):
    """(1330) Whether a tracker is set up with its data in this folder already: up to 8.88 it could be inside a game folder, and stopping one there left
    its player with an old version for good, never told why."""
    return os.path.isfile(os.path.join(data_dir, "tracker.db"))


def _group_disc_folders(paths):
    """A CD/DVD install puts each pack in its own folder side by side ("The Sims 2", "The Sims 2 University"...),
    each with its own TSData: one game, kept under its base game's folder (or the first, without one). Double Deluxe
    keeps its three packs in one folder, and later discs go beside that (414): then the bundle's folder is the game's."""
    out, groups, order = [], {}, {os.path.normcase(p): i for i, p in enumerate(paths)}
    for p in paths:
        if _own_tsdata(p):
            groups.setdefault(os.path.normcase(os.path.dirname(os.path.normpath(p))), []).append(p)
        else:
            out.append(p)
    for members in groups.values():
        base = next((m for m in members if folder_pack(m) == "BASE"), None) or _disc_bundle(members) or members[0]
        if not any(same_path(base, o) for o in out):
            out.append(base)
        order.setdefault(os.path.normcase(base), order[os.path.normcase(members[0])])
    return sorted(out, key=lambda p: order.get(os.path.normcase(p), 0))


def _bundled(folder):
    """{pack: its folder} straight inside a folder without TSData of its own."""
    return {} if _own_tsdata(folder) else {pid: e.path for e in _safe_scandir(folder) if e.is_dir() and _own_tsdata(e.path) and (pid := folder_pack(e.path))}


def _disc_bundle(members):
    """The one bundle with the base game ("The Sims 2 Double Deluxe") beside these disc packs, if none of them is in it
    too (a whole collection beside old disc folders is another game)."""
    packs = {folder_pack(m) for m in members}
    found = [e.path for e in _safe_scandir(os.path.dirname(os.path.normpath(members[0])))
             if e.is_dir() and _game_name(e.name) and "BASE" in (inside := _bundled(e.path)) and not packs & set(inside)]
    return found[0] if len(found) == 1 else None


# Expansion and Stuff packs. Every edition keeps each pack in a folder with its own TSData:
# the Ultimate Collection uses names ("Seasons", "Free Time") and EPn/SPn folders inside bundles
# (Mansion & Garden is SP9 there); the Legacy Collection uses EP1-EP9 and SP1-SP8 (Mansion & Garden
# is EP9 there); disc installs have one folder per pack ("The Sims 2 Nightlife").
PACKS = [("EP1", "University", "Expansion"), ("EP2", "Nightlife", "Expansion"), ("EP3", "Open for Business", "Expansion"),
         ("EP4", "Pets", "Expansion"), ("EP5", "Seasons", "Expansion"), ("EP6", "Bon Voyage", "Expansion"),
         ("EP7", "FreeTime", "Expansion"), ("EP8", "Apartment Life", "Expansion"),
         ("SP1", "Family Fun Stuff", "Stuff"), ("SP2", "Glamour Life Stuff", "Stuff"), ("SP3", "Happy Holiday Stuff", "Stuff"),
         ("SP4", "Celebration! Stuff", "Stuff"), ("SP5", "H&M Fashion Stuff", "Stuff"), ("SP6", "Teen Style Stuff", "Stuff"),
         ("SP7", "Kitchen & Bath Interior Design Stuff", "Stuff"), ("SP8", "IKEA Home Stuff", "Stuff"),
         ("SP9", "Mansion & Garden Stuff", "Stuff"), ("STORE", "Store Edition", "Store")]
_PACK_WORDS = [("university", "EP1"), ("nightlife", "EP2"), ("open for business", "EP3"), ("pets", "EP4"), ("seasons", "EP5"),
               ("bon voyage", "EP6"), ("freetime", "EP7"), ("free time", "EP7"), ("apartment life", "EP8"),
               ("family fun", "SP1"), ("glamour life", "SP2"), ("happy holiday", "SP3"), ("christmas", "SP3"),
               ("celebration", "SP4"), ("h&m", "SP5"), ("h m fashion", "SP5"), ("teen style", "SP6"),
               ("kitchen", "SP7"), ("ikea", "SP8"), ("mansion", "SP9"), ("store edition", "STORE")]


def pack_id(folder_name):
    """The pack a folder with its own TSData holds: "EP1".."EP8", "SP1".."SP9", "BASE", "STORE", or None."""
    n = _words(folder_name)
    m = re.fullmatch(r"(ep|sp)(\d)", n)
    if m:
        return "SP9" if n == "ep9" else n.upper()   # Legacy Collection: EP9 is Mansion & Garden Stuff
    if n == "base":
        return "BASE"
    for name in GAME_NAMES:
        n = n.replace(name, "")
    n = n.strip(" -_")
    if not n:
        return "BASE"
    return next((pid for word, pid in _PACK_WORDS if word in n), None)


def _exe_pack(folder):
    """The pack a folder holds, told by the game program in its TSBin (works whatever language the folder is
    named in): Sims2.exe is the base game, Sims2EP1-8.exe the expansions, Sims2EP9.exe Mansion & Garden,
    Sims2SC.exe the Store Edition (audit GH5)."""
    try:
        names = [n.lower() for n in os.listdir(os.path.join(folder, "TSBin"))]
    except OSError:
        return None
    for n in names:
        m = re.fullmatch(r"sims2(ep|sp)(\d)\.exe", n)
        if m:
            return "SP9" if (m.group(1), m.group(2)) == ("ep", "9") else (m.group(1) + m.group(2)).upper()
    if "sims2.exe" in names:
        return "BASE"
    return "STORE" if "sims2sc.exe" in names else None


def folder_pack(folder):
    """The pack in a folder that has its own TSData: by its name first (as before), else by its game program."""
    return pack_id(os.path.basename(os.path.normpath(folder))) or _exe_pack(folder)


@dataclass
class Game:
    """One copy of the game: `root` is the string everything is keyed by (an install path, as game_installs()
    gives it); `folders` the folder holding each pack; `edition` "legacy", "ultimate", "disc" or "unknown"."""
    root: str
    folders: dict = field(default_factory=dict)
    edition: str = "unknown"


_roots_cache = {}


def _root_stamp(root):
    """What would change if a pack were added or taken away: the times of the folder, the one it's in (a disc
    game's packs sit side by side) and each folder inside it (a bundle's packs are one level down)."""
    try:
        parent = os.path.dirname(os.path.normpath(root))
        return (os.stat(root).st_mtime_ns, os.stat(parent).st_mtime_ns,
                tuple(sorted((e.name, e.stat().st_mtime_ns) for e in os.scandir(root) if e.is_dir())))
    except OSError:
        return None


def game_from_root(root):
    """What's in a game folder, read from its contents (folder names, TSData, the game programs). Read-only.
    Remembered until a folder in it changes: reading it looks into every pack folder, and the neighbourhood list
    asks several times a refresh."""
    key, stamp = os.path.normcase(os.path.abspath(root)), _root_stamp(root)
    hit = _roots_cache.get(key)
    if stamp is not None and hit and hit[0] == stamp:
        g = hit[1]
        return Game(root=root, folders=dict(g.folders), edition=g.edition)
    g = _read_root(root)
    if stamp is not None:
        if len(_roots_cache) > 64:
            _roots_cache.clear()
        _roots_cache[key] = (stamp, Game(root=root, folders=dict(g.folders), edition=g.edition))
    return g


def _read_root(root):
    g = Game(root=root)
    if _own_tsdata(root):   # a CD/DVD pack folder: its packs are the folders beside it with their own TSData
        parent = os.path.dirname(os.path.normpath(root))
        g.folders[folder_pack(root) or "BASE"] = root
        try:
            for e in os.scandir(parent):
                if e.is_dir() and not same_path(e.path, root) and _own_tsdata(e.path) and _game_name(e.name):
                    pid = folder_pack(e.path)
                    if pid:
                        g.folders.setdefault(pid, e.path)
        except OSError:
            pass
        g.edition = "disc"
        return g
    kids, grandkids = {}, {}
    try:
        for e in os.scandir(root):
            if not e.is_dir():
                continue
            if _own_tsdata(e.path):
                pid = folder_pack(e.path)
                if pid:
                    kids.setdefault(pid, e.path)
            try:
                for e2 in os.scandir(e.path):
                    if e2.is_dir() and _own_tsdata(e2.path):
                        pid = folder_pack(e2.path)
                        if pid:
                            grandkids.setdefault(pid, e2.path)
            except OSError:
                pass
    except OSError:
        return g
    g.folders = {**grandkids, **kids}
    if "BASE" in kids and not grandkids and _game_name(os.path.basename(os.path.normpath(root))):   # (414) Double Deluxe: later discs are beside it
        beside = [e.path for e in _safe_scandir(os.path.dirname(os.path.normpath(root)))
                  if e.is_dir() and not same_path(e.path, root) and _game_name(e.name) and _own_tsdata(e.path) and folder_pack(e.path)]
        if beside and same_path(_disc_bundle(beside) or "", root):
            g.folders.update({folder_pack(p): p for p in beside})
            g.edition = "disc"
            return g
    names = [_words(os.path.basename(p)) for p in kids.values()]
    if grandkids:
        g.edition = "ultimate"   # bundles ("Double Deluxe\\Base", "Fun with Pets\\SP9")
    elif names and all(re.fullmatch(r"base|ep\d|sp\d", n) for n in names) and {"base", "ep9"} <= set(names):
        # Base, EP1..EP9, SP1..SP8 straight under the game folder, with EP9 (Mansion & Garden and the game program).
        # Pack folders alone could be another layout, e.g. a collection disc's (audit GH4).
        g.edition = "legacy"
    return g


def edition_of(root):
    """A game folder's edition: from its contents, else (when they can't tell) from the words in its path."""
    ed = game_from_root(root).edition
    if ed in ("legacy", "ultimate"):
        return ed
    low = str(root).lower()
    for word in ("legacy", "ultimate"):
        if word in low:
            return word
    return ed


def game_folders(roots):
    """Every folder that holds part of these games. A CD/DVD game is several folders side by side; every other
    edition keeps all its packs inside its own folder, so that is the one folder (exactly as before)."""
    out = []
    for r in roots:
        g = game_from_root(r)
        for p in (g.folders.values() if g.edition == "disc" else [r]):
            if not any(same_path(p, o) for o in out):
                out.append(p)
    return out


IKEA_FILE = os.path.join("TSData", "Res", "UserData", "Collections", "IKEA_Stuff.package")


def has_ikea(root):
    """Whether a copy has IKEA Home Stuff, told by the pack's own collection file wherever it is (EA's Legacy
    Collection doesn't include it; some copies have it put back under another folder number; audit GH6)."""
    g = game_from_root(root)
    folders = set(g.folders.values())
    if g.edition != "disc":
        for e in _safe_scandir(root):
            if e.is_dir():
                folders.add(e.path)
                folders.update(k.path for k in _safe_scandir(e.path) if k.is_dir())
    return any(os.path.isfile(os.path.join(f, IKEA_FILE)) for f in folders)


PACK_NAMES = {pid: name for pid, name, _ in PACKS}


def _registry_pack_lists():
    """[(install folder or None, display name, {pack ids})] from the game's own registry keys: the installers keep
    the packs they installed in "EPsInstalled" (Sims2EP1.exe,Sims2SP8.exe,...). Read-only (audit GH10)."""
    out = []
    try:
        import winreg
    except ImportError:
        return out
    bases = [(winreg.HKEY_LOCAL_MACHINE, b) for b in (r"SOFTWARE\WOW6432Node\EA Games", r"SOFTWARE\EA Games",
                                                       r"SOFTWARE\WOW6432Node\Electronic Arts", r"SOFTWARE\Electronic Arts")]
    bases.append((winreg.HKEY_CURRENT_USER, r"Software\Electronic Arts"))
    for hive, base in bases:
        try:
            with winreg.OpenKey(hive, base) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    sub = winreg.EnumKey(k, i)
                    if "sims 2" not in sub.lower() and "sims™ 2" not in sub.lower():
                        continue
                    vals = {}
                    try:
                        with winreg.OpenKey(k, sub) as s:
                            for j in range(winreg.QueryInfoKey(s)[1]):
                                n, v, _ = winreg.EnumValue(s, j)
                                vals[n.lower()] = v
                    except OSError:
                        continue
                    listed = vals.get("epsinstalled")
                    if not isinstance(listed, str):
                        continue
                    folder = vals.get("install dir") or vals.get("folder")
                    out.append((os.path.normpath(folder) if isinstance(folder, str) and folder else None,
                                str(vals.get("displayname") or sub), packs_from_list(listed)))
        except OSError:
            pass
    return out


def packs_from_list(listed):
    """The packs in an EPsInstalled value: Sims2EPn.exe is expansion n (Sims2EP9.exe is Mansion & Garden)."""
    out = set()
    for name in str(listed).split(","):
        m = re.fullmatch(r"sims2(ep|sp)(\d)\.exe", name.strip().lower())
        if m:
            out.add("SP9" if (m.group(1), m.group(2)) == ("ep", "9") else (m.group(1) + m.group(2)).upper())
    return out


def registry_packs(root, edition, found_by_itself, lists=None):
    """The registry's pack list for one copy, or None: a key whose install folder is in the copy, else (for an
    automatically found Legacy Collection) the Legacy key, which records no folder."""
    lists = _registry_pack_lists() if lists is None else lists
    k = os.path.normcase(os.path.normpath(root))
    for folder, _, packs in lists:
        if folder and (os.path.normcase(folder) == k or os.path.normcase(folder).startswith(k + os.sep)):
            return packs
    if edition == "legacy" and found_by_itself:
        for folder, name, packs in lists:
            if not folder and "legacy" in _words(name):
                return packs
    return None


EXE_ORDER = ["SP9", "EP8", "EP7", "EP6", "EP5", "EP4", "EP3", "EP2", "EP1", "SP8", "SP7", "SP6", "SP5", "SP4", "SP3",
             "SP2", "SP1", "BASE", "STORE"]


def game_program(install):
    """The program that plays this copy (Phase 5, D3: written out three times before): its real Sims2EP9.exe, never a
    launcher beside it, else the newest pack's program in any other layout."""
    from ts2gen import rig
    return rig.game_exe(install) or game_exe(install)


def game_exe(root):
    """The program that plays a game: the newest pack's (Sims2EP9.exe first, the base game's Sims2.exe last)."""
    g = game_from_root(root)
    for pid in EXE_ORDER:
        folder = g.folders.get(pid)
        tsbin = os.path.join(folder, "TSBin") if folder else None
        try:
            names = os.listdir(tsbin) if tsbin else []
        except OSError:
            continue
        for n in sorted(names):
            if re.fullmatch(r"sims2(ep\d|sp\d|sc)?\.exe", n.lower()):
                return os.path.join(tsbin, n)
    return None


def _is_collection(root, holding):
    """Whether a folder is one game kept as several bundles (the Ultimate Collection's "Double Deluxe\\Base", "Seasons"),
    with `holding` among them: the base game once, no pack twice, from two folders or more, none of them a disc pack's
    own folder ("The Sims 2 University"), so games that only happen to be side by side never count."""
    if os.path.dirname(root) == root:
        return False
    packs, kids = [], set()
    for k in _safe_scandir(root):
        for f in ([k.path] if _own_tsdata(k.path) else [e.path for e in _safe_scandir(k.path) if e.is_dir() and _own_tsdata(e.path)]):
            pid = folder_pack(f)
            if _game_name(os.path.basename(f)):
                return False
            if pid:
                packs.append(pid)
                kids.add(os.path.normcase(k.path))
    return len(kids) > 1 and packs.count("BASE") == 1 and len(set(packs)) == len(packs) and os.path.normcase(holding) in kids


def whole_game(path):
    """The game a pack's folder, or a bundle of packs, is part of, or None when it isn't a part of one (117, 118)."""
    path = os.path.normpath(path)
    up = os.path.dirname(path)
    if _own_tsdata(path):
        if _game_name(os.path.basename(path)):
            return None   # a disc pack: its packs are beside it (_group_disc_folders)
        if _is_collection(os.path.dirname(up), up):
            return os.path.dirname(up)
        if _is_collection(up, path):
            return up
    return up if _is_collection(up, path) else None


def normalise_root(picked):
    """The game folder for a folder the owner picked: the folder itself, the one folder inside it that holds the
    game ("The.Sims.2.Legacy.Collection\\game"), or, for one pack folder of the Legacy layout ("...\\EP9"), the
    folder above it. None if it doesn't hold the game."""
    if not picked or not os.path.isdir(picked):
        return None
    picked = real_case(os.path.normpath(picked))

    def holds(p):
        g = game_from_root(p)
        return bool(g.folders)
    whole = whole_game(picked)
    if whole:
        return whole
    if _own_tsdata(picked):
        parent = os.path.dirname(picked)
        if re.fullmatch(r"ep\d|sp\d", _words(os.path.basename(picked))) and os.path.isdir(os.path.join(parent, "Base", "TSData")):
            return parent
        return _group_disc_folders([picked] + [e.path for e in _safe_scandir(parent)
                                               if e.is_dir() and _own_tsdata(e.path) and _game_name(e.name)])[0] \
            if not folder_pack(picked) == "BASE" else picked
    def direct(p):   # packs straight inside (Legacy, CD/DVD-style children, and most of the Ultimate Collection)
        return any(e.is_dir() and _own_tsdata(e.path) for e in _safe_scandir(p))
    if direct(picked):
        return picked
    inner = [e.path for e in _safe_scandir(picked) if e.is_dir() and holds(e.path)]
    if len(inner) == 1 and direct(inner[0]):
        return inner[0]   # a wrapper folder around the game, as some downloads and repacks have
    return None


def _safe_scandir(folder):
    try:
        return list(os.scandir(folder))
    except OSError:
        return []


def game_from_folder(picked):
    """A copy of the game the owner picked by hand: (root, None), or (None, why not). It must have the base game's
    data and a game program (Sims2*.exe); the tracker never checks anything else about the copy."""
    root = normalise_root(picked)
    if not root:   # (926: what's wrong with it, not one message for them all)
        try:
            empty = not os.listdir(picked)
        except FileNotFoundError:
            return None, "it isn't there any more"
        except OSError:
            return None, "Windows wouldn't let the tracker look in it"
        return None, "it's empty" if empty else "The Sims 2 isn't in it"
    g = game_from_root(root)
    if "BASE" not in g.folders:
        return None, "the base game's files aren't in it"
    if not game_exe(root):
        return None, "there's no game program (Sims2.exe or Sims2EP9.exe) in it"
    return root, None



def installed_packs(installs=None):
    """[{path, packs}] for each Sims 2 install: the packs found in it (read-only: folder names, TSData and game
    programs). A CD/DVD game counts the packs in the folders beside its base game too."""
    out = []
    for root in (installs if installs is not None else game_installs()):
        if not os.path.isdir(root):
            continue
        out.append({"path": root, "packs": sorted(game_from_root(root).folders)})
    return out


def real_case(p):
    """A folder's path with its real capital letters (Steam's registry gives it all in lower case)."""
    try:
        return os.path.realpath(p)
    except (OSError, ValueError):
        return os.path.abspath(p)


def _dedupe_dirs(paths):
    seen, out = set(), []
    for p in paths:
        if not p:
            continue
        p = real_case(p)
        k = os.path.normcase(p)
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def same_path(a, b):
    return bool(a) and bool(b) and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def tsdata_folders(root, depth=4):
    """The TSData folders in a game folder, up to `depth` folders down (packs: <root>\\TSData, <root>\\EP5\\TSData,
    <root>\\Double Deluxe\\Base\\TSData), without looking inside them."""
    try:
        entries = [e for e in os.scandir(root) if e.is_dir()]
    except OSError:
        return []
    out = []
    for e in entries:
        if e.name.lower() == "tsdata":
            out.append(e.path)
        elif depth > 1:
            out += tsdata_folders(e.path, depth - 1)
    return out


_installs_cache = (None, 0.0, [])


def cached_installs(max_age=300):
    """game_installs(), looked up again at most every few minutes (it reads the registry and every drive). Unlike
    game_installs, a folder the owner adds by hand shows here only after the next look."""
    global _installs_cache
    fn, t, got = _installs_cache
    if fn is not game_installs or time.time() - t > max_age:
        got = game_installs()
        _installs_cache = (game_installs, time.time(), got)
    return list(got)


def own_installs(location, installs=None):
    """The installs whose original neighbourhoods belong with a save location: its own edition's install
    (install_for), or every install when its edition isn't installed."""
    installs = cached_installs() if installs is None else installs
    own = install_for(location, installs)
    return [own] if own and own in same_edition(location, installs) else list(installs)


def install_of(path, installs=None):
    """The install a file (a running program) is in, or None."""
    if not path:
        return None
    k = os.path.normcase(os.path.abspath(path))
    for inst in (game_installs() if installs is None else installs):
        for folder in game_folders([inst]):   # a CD/DVD game's program sits in one of its pack folders
            if k.startswith(os.path.normcase(os.path.abspath(folder)) + os.sep):
                return inst
    return None


# When two installs of one edition share a save folder (the Legacy Collection from both the EA app and Steam):
# set by the server to a function(installs) -> the one played (the last one that ran, or the owner's answer), or None.
choose_copy = None
# Set by the server: function(location, installs) -> the install the owner said plays that save folder, or None.
choose_for = None


def same_edition(location, installs=None):
    """The installs that play a save location's games: the Legacy Collection for its "The Sims 2 Legacy" folder,
    the Ultimate Collection for its own, the disc game for plain "The Sims 2". [] if none of them is installed."""
    installs = game_installs() if installs is None else installs
    name = os.path.basename(os.path.normpath(location or "")).lower()
    eds = {p: edition_of(p) for p in installs}   # from the folders' contents; path words only when they can't tell
    for word in ("legacy", "ultimate"):
        if word in name:
            return [p for p in installs if eds[p] == word]
    return [p for p in installs if eds[p] not in ("legacy", "ultimate")]


def install_for(location, installs=None, cached=False):
    """The game install that plays a save location's games (same_edition; of two copies, the one played, see
    choose_copy). Any install when the save folder's own edition isn't installed; None if there's none.
    The one way to find it: from `installs` when given, else game_installs() (its search remembered FOUND_FOR
    seconds), or with cached=True cached_installs() (a few minutes). face3d.install_for and
    server.install_of_location are thin names over this one, kept because the tests stand in for them."""
    if installs is None:
        installs = cached_installs() if cached else game_installs()
    if choose_for and location:   # "Game used for this folder", when the owner picked one
        try:
            said = choose_for(location, installs)
        except Exception:  # noqa: BLE001
            said = None
        if said in installs:
            return said
    hit = same_edition(location, installs)
    if len(hit) > 1 and choose_copy:
        try:
            picked = choose_copy(hit)
        except Exception:  # noqa: BLE001
            picked = None
        if picked in hit:
            return picked
    return hit[0] if hit else (installs[0] if installs else None)
