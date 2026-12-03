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


def is_location(folder):
    """True if `folder` holds a Neighborhoods folder with at least one saved neighbourhood."""
    nb = os.path.join(folder, "Neighborhoods")
    if not os.path.isdir(nb) or _is_template(folder):
        return False
    try:
        with os.scandir(nb) as entries:
            for entry in entries:
                if entry.is_dir() and os.path.isfile(os.path.join(entry.path, entry.name + "_Neighborhood.package")):
                    return True
                if entry.is_dir() and any(f.endswith("_Neighborhood.package") for f in os.listdir(entry.path)):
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
SIMS2_INSTALL_NAMES = ("the sims 2", "the sims™ 2")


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


def game_installs(extra_steam_libraries=()):
    """Folders where The Sims 2 is installed (any edition)."""
    cands = _registry_installs()
    for pf in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), r"C:\Program Files (x86)", r"C:\Program Files"):
        if not pf:
            continue
        for vendor in ("EA Games", "Origin Games", "EA GAMES", "Electronic Arts"):
            base = os.path.join(pf, vendor)
            try:
                cands += [e.path for e in os.scandir(base) if e.is_dir() and e.name.lower().startswith(SIMS2_INSTALL_NAMES)]
            except OSError:
                pass
    for lib in list(_steam_libraries()) + list(extra_steam_libraries):
        common = os.path.join(lib, "steamapps", "common")
        try:
            cands += [e.path for e in os.scandir(common) if e.is_dir() and e.name.lower().startswith(SIMS2_INSTALL_NAMES)]
        except OSError:
            pass
    # Keep only real installs: they contain the game's TSData folders somewhere inside.
    out = []
    for c in _dedupe_dirs(cands):
        try:
            if any(os.path.isdir(os.path.join(c, sub, "TSData")) or sub == "TSData" for sub in os.listdir(c)):
                out.append(c)
        except OSError:
            pass
    # Drop folders inside another install (the registry sometimes points at a sub-folder).
    keys = [os.path.normcase(p) + os.sep for p in out]
    return [p for p, k in zip(out, keys) if not any(k != o and k.startswith(o) for o in keys)]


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
         ("SP9", "Mansion & Garden Stuff", "Stuff")]
_PACK_WORDS = [("university", "EP1"), ("nightlife", "EP2"), ("open for business", "EP3"), ("pets", "EP4"), ("seasons", "EP5"),
               ("bon voyage", "EP6"), ("freetime", "EP7"), ("free time", "EP7"), ("apartment life", "EP8"),
               ("family fun", "SP1"), ("glamour life", "SP2"), ("happy holiday", "SP3"), ("christmas", "SP3"),
               ("celebration", "SP4"), ("h&m", "SP5"), ("h m fashion", "SP5"), ("teen style", "SP6"),
               ("kitchen", "SP7"), ("ikea", "SP8"), ("mansion", "SP9")]


def pack_id(folder_name):
    """The pack a folder with its own TSData holds: "EP1".."EP8", "SP1".."SP9", "BASE", or None."""
    n = folder_name.strip().lower()
    m = re.fullmatch(r"(ep|sp)(\d)", n)
    if m:
        return "SP9" if n == "ep9" else n.upper()   # Legacy Collection: EP9 is Mansion & Garden Stuff
    if n == "base":
        return "BASE"
    n = n.replace("the sims 2", "").replace("the sims\u2122 2", "").strip(" -_")
    if not n:
        return "BASE"
    return next((pid for word, pid in _PACK_WORDS if word in n), None)


def installed_packs(installs=None):
    """[{path, packs}] for each Sims 2 install: the packs found in it (read-only, folder names only)."""
    out = []
    for root in (installs if installs is not None else game_installs()):
        found = set()
        try:
            if os.path.isdir(os.path.join(root, "TSData")):
                found.add(pack_id(os.path.basename(os.path.normpath(root))))
            for e in os.scandir(root):
                if not e.is_dir():
                    continue
                if os.path.isdir(os.path.join(e.path, "TSData")):
                    found.add(pack_id(e.name))
                try:
                    for e2 in os.scandir(e.path):
                        if e2.is_dir() and os.path.isdir(os.path.join(e2.path, "TSData")):
                            found.add(pack_id(e2.name))
                except OSError:
                    pass
        except OSError:
            continue
        out.append({"path": root, "packs": sorted(p for p in found if p)})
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


_installs_cache = (None, 0.0, [])


def cached_installs(max_age=300):
    """game_installs(), looked up again at most every few minutes (it reads the registry and every drive)."""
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
        if k.startswith(os.path.normcase(os.path.abspath(inst)) + os.sep):
            return inst
    return None


# When two installs of one edition share a save folder (the Legacy Collection from both the EA app and Steam):
# set by the server to a function(installs) -> the one played (the last one that ran, or the owner's answer), or None.
choose_copy = None


def same_edition(location, installs=None):
    """The installs that play a save location's games: the Legacy Collection for its "The Sims 2 Legacy" folder,
    the Ultimate Collection for its own, the disc game for plain "The Sims 2". [] if none of them is installed."""
    installs = game_installs() if installs is None else installs
    name = os.path.basename(os.path.normpath(location or "")).lower()
    for word in ("legacy", "ultimate"):
        if word in name:
            return [p for p in installs if word in p.lower()]
    return [p for p in installs if "legacy" not in p.lower() and "ultimate" not in p.lower()]


def install_for(location, installs=None):
    """The game install that plays a save location's games (same_edition; of two copies, the one played, see
    choose_copy). Any install when the save folder's own edition isn't installed; None if there's none."""
    installs = game_installs() if installs is None else installs
    hit = same_edition(location, installs)
    if len(hit) > 1 and choose_copy:
        try:
            picked = choose_copy(hit)
        except Exception:  # noqa: BLE001
            picked = None
        if picked in hit:
            return picked
    return hit[0] if hit else (installs[0] if installs else None)
