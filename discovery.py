"""Find every Sims 2 "location" on this PC.

A location is a Sims 2 user folder: the folder that holds a `Neighborhoods`
folder with at least one saved neighborhood (`<id>/<id>_Neighborhood.package`).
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
    """True if `folder` holds a Neighborhoods folder with at least one saved neighborhood."""
    nb = os.path.join(folder, "Neighborhoods")
    if not os.path.isdir(nb) or _is_template(folder):
        return False
    try:
        for entry in os.scandir(nb):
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
    """Accept a location folder, its Neighborhoods folder, or one neighborhood folder."""
    path = os.path.abspath(path)
    for cand in (path, os.path.dirname(path), os.path.dirname(os.path.dirname(path))):
        if is_location(cand):
            return cand
    return None


def quick_scan():
    found = []
    for docs in documents_folders():
        for base in (os.path.join(docs, "EA Games"), docs, os.path.join(docs, "My Games")):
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
    import re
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


def _dedupe_dirs(paths):
    seen, out = set(), []
    for p in paths:
        if not p:
            continue
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            out.append(os.path.abspath(p))
    return out


def label_for(path):
    """A friendly name, e.g. 'The Sims 2 Ultimate Collection'."""
    name = os.path.basename(os.path.normpath(path)) or path
    return name.replace("™", "").replace("  ", " ").strip()


if __name__ == "__main__":
    t = time.time()
    print("quick:", quick_scan(), f"{time.time() - t:.2f}s")
    t = time.time()
    locs, done = deep_scan(30)
    print("deep:", locs, "finished" if done else "time budget reached", f"{time.time() - t:.1f}s")
