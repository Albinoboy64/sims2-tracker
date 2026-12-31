"""Neighbourhood versions: other copies of a neighbourhood, kept in the tracker's data folder
("Neighborhood Versions", next to "Neighborhood Backups"), that you can swap into the game.

This is the only part of the tracker that changes the game's Neighborhoods folder. It only does so
when you ask, with the game closed, and never deletes anything on its own:
- the version that leaves the game is always stored first (a folder move, so nothing is lost),
- putting a backup back first makes a fresh backup of what it replaces,
- a stored version is only deleted when you type its name, and it goes to the Recycle Bin.

Each version keeps its own tracker data (notes, history, photos) under the key "shelf~<id>"
while it's stored, and its own backups, so versions never mix."""
import glob
import json
import logging
import errno
import os
import re
import secrets
import shutil
import stat
import sys
import threading
import time
import zipfile
import zlib

import safefile
import savebackup

ROOT_NAME = "Neighborhood Versions"
NAME_MAX = 80
log = logging.getLogger("tracker")


def shelf_key(vid):
    return "shelf~" + vid


def new_id():
    return time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)


def clean_name(name):
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:NAME_MAX]
    if not name:
        raise ValueError("Give it a name first.")
    return name


_SIZES, _SIZES_LOCK = {}, threading.Lock()


def live_size(path, stamp):
    """folder_size(path)[0], worked out again only when the save changes (audit SC4): by the tracker's stamp of
    the last save it read and the neighbourhood file's own time, so a save the tracker hasn't read yet counts too."""
    try:
        import sims2data
        hood_file = sims2data.hood_file(path)
        mark = (stamp, os.stat(hood_file).st_mtime_ns if hood_file else None, os.stat(path).st_mtime_ns)
    except OSError:
        return folder_size(path)[0]
    key = os.path.normcase(path)
    with _SIZES_LOCK:
        got = _SIZES.get(key)
    if got and got[0] == mark:
        return got[1]
    size = folder_size(path)[0]
    with _SIZES_LOCK:
        if len(_SIZES) > 500:
            _SIZES.clear()
        _SIZES[key] = (mark, size)
    return size


def _linked(path):
    """A folder that is a link or junction to somewhere else: never copied or counted (it could lead out of the
    neighbourhood, or back into it for ever; readiness review)."""
    return os.path.islink(path) or os.path.isjunction(path)


def _skip_links(folder, names):
    return [n for n in names if _linked(os.path.join(folder, n))]


def folder_size(path):
    total = count = 0
    for dirpath, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not _linked(os.path.join(dirpath, d))]
        for f in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
                count += 1
            except OSError:
                pass
    return total, count


def is_hood_folder(path):
    import discovery
    return os.path.isdir(path) and discovery.has_hood_file(path)


def fingerprint(path):
    """[size, time] of a neighbourhood folder's main file, or None: which neighbourhood a folder is, so a change cut
    short is only finished on the folder it moved (audit Part 9)."""
    try:
        for f in os.listdir(path):
            if f.lower().endswith("_neighborhood.package"):
                st = os.stat(os.path.join(path, f))
                return [st.st_size, st.st_mtime]
    except OSError:
        pass
    return None


def same_folder(item, path):
    """True if `path` holds the neighbourhood the step `item` moved: its main file as it was then (within 2 s, as
    some drives keep times only that closely), or saved after the step began (played in the game since: recovery
    waits for the game to close). A step written before 7.84 has no fingerprint, so it can't tell: True."""
    was = item.get("fp")
    if not was:
        return True
    now = fingerprint(path)
    if not now:
        return False
    return (now[0] == was[0] and abs(now[1] - was[1]) <= 2) or now[1] > item.get("at", float("inf"))


# (D5: health._find_templates finds these too, on purpose differently: it also takes NeighborhoodTemplate sub-
# neighbourhoods and keys by name for its compare, where a Fresh Maxis Start wants whole neighbourhoods, newest copy)
def find_maxis_originals(installs=None):
    """{folder: path} of the game's own original copy of each neighbourhood that came with it (in each
    pack's TSData/Res/UserData/Neighborhoods, e.g. N001 Pleasantview). The game only copies these into
    your saves when the whole Neighborhoods folder is new, so a Fresh Maxis Start copies one itself.
    `installs`: the ones to search (a save folder's own edition), default every install.
    Searches the game's install folders every time it's called: Manager.maxis_originals() keeps the answer."""
    import discovery
    found = {}
    for root in discovery.game_folders(discovery.game_installs() if installs is None else installs):
        # Only UserData/Neighborhoods: "NeighborhoodTemplate" folders hold sub-neighborhoods
        # (downtowns, vacation spots), which are never whole neighborhoods of their own.
        # Each pack's TSData\Res holds them: found without looking through the ~3,700 folders inside TSData (the
        # search took ~0.7 s, on every start). A layout where that finds none is searched in full, as before.
        pkgs = [p for ts in discovery.tsdata_folders(root) for p in
                glob.glob(os.path.join(ts, "Res", "UserData", "Neighborhoods", "*", "*_Neighborhood.package"))]
        if not pkgs:
            pkgs = glob.glob(os.path.join(root, "**", "UserData", "Neighborhoods", "*", "*_Neighborhood.package"), recursive=True)
        for pkg in pkgs:
            folder = os.path.dirname(pkg)
            code = os.path.basename(folder)
            if os.path.basename(pkg).upper() != f"{code}_NEIGHBORHOOD.PACKAGE".upper():
                continue
            # Some editions keep a copy in more than one pack folder: use the newest.
            try:
                newer = code.upper() not in found or os.path.getmtime(pkg) > found[code.upper()][1]
            except OSError:
                continue
            if newer:
                found[code.upper()] = (folder, os.path.getmtime(pkg))
    return {k: v[0] for k, v in found.items()}


def _same_drive(a, b):
    return safefile.same_volume(a, os.path.dirname(b))


def _need_space(where, size):
    os.makedirs(where, exist_ok=True)
    savebackup.check_space(where, size)


def copy_tree(src, dst, progress=None, exact=False):
    """Copy a folder, check the copy is complete, then give it its name (so a half copy never counts).
    progress(done_bytes, total_bytes) is called as it goes. `exact`: each file's contents are compared too, for a move
    (the original goes next)."""
    size, count = folder_size(src)
    _need_space(os.path.dirname(dst), size)
    tmp = dst + safefile.TEMP   # a name the game never uses, so a half copy is never taken for a neighborhood
    safefile.remove_tree(tmp)
    done = [0]

    def copy_one(s, d):
        safefile.copy_shared(s, d)
        try:   # on disk before the original can be removed (a move across drives deletes it next)
            with open(d, "rb+") as f:
                os.fsync(f.fileno())
        except OSError:
            pass
        if exact and not safefile.same_bytes(s, d):
            raise ValueError("The copy didn't check out, so it wasn't kept. Nothing was changed.")
        if progress:
            try:
                done[0] += os.path.getsize(s)
            except OSError:
                pass
            progress(done[0], size)
    try:
        shutil.copytree(src, tmp, copy_function=copy_one, ignore=_skip_links)
        if folder_size(tmp) != (size, count):
            raise ValueError("The copy didn't check out, so it wasn't kept. Nothing was changed.")
        os.rename(tmp, dst)
    finally:
        safefile.remove_tree(tmp)


def _make_writable(path):
    """Files copied from the game's install folder can be read-only; the game needs to save over them."""
    for dirpath, _, files in os.walk(path):
        for f in files:
            p = os.path.join(dirpath, f)
            try:
                if not os.access(p, os.W_OK):
                    os.chmod(p, stat.S_IREAD | stat.S_IWRITE)
            except OSError:
                pass


# A small list of folder moves in progress, so a crash or power cut halfway never strands a
# neighborhood: the next start (with the game closed) finishes or undoes each one.
class Journal:
    """The list of folder moves in progress, kept in a file (each Manager has its own:
    <data>/Neighborhood Versions/_in-progress.json)."""

    def __init__(self, path, settle=None):
        self.path = path
        self.settle = settle   # called before a step is taken off the list
        self._lock = threading.Lock()

    def __call__(self, add=None, remove=None):
        """The moves in progress, after adding or removing one."""
        # (311) and before a step is noted: the version it names is on the disk first, or the power cut takes that back
        # and leaves a moved folder no version lists
        if (remove is not None or (add or {}).get("vid")) and self.settle:
            # (audit of 8.47, item 20) what the step did to the tracker's data is on the disk first: a power cut just
            # after a change could take the data back to before it, with nothing left to say the folders had moved
            self.settle()
        with self._lock:
            try:
                with open(self.path, encoding="utf-8") as f:
                    items = json.load(f)
                if not isinstance(items, list):
                    raise ValueError("not a list")
            except OSError:
                items = []
            except ValueError:   # damaged: kept aside for a look, never written over (audit D5)
                aside = f"{os.path.splitext(self.path)[0]}.damaged-{int(time.time())}.json"
                try:
                    os.replace(self.path, aside)
                    log.error("The list of folder moves in progress was damaged; it's kept as %s. Check the neighbourhoods "
                              "in Versions & backups.", aside)
                except OSError:
                    log.exception("The list of folder moves in progress is damaged and couldn't be set aside")
                items = []
            if add is not None:
                items.append(add)
            if remove is not None:
                items = [i for i in items if i != remove]
            if add is not None or remove is not None:
                if items:
                    os.makedirs(os.path.dirname(self.path), exist_ok=True)
                    safefile.write_json(self.path, items)
                else:
                    try:
                        os.remove(self.path)
                    except OSError:
                        pass
            return items

    def pending(self):
        return os.path.exists(self.path)

    def unsettled(self):
        """The steps still to finish: all but those held for a look (hold)."""
        return [i for i in self() if not i.get("held")] if self.pending() else []

    def hold(self, item, why):
        """Keep a step that can't safely be finished on its own (the folders aren't where it left them), for a look in
        tracker.log, and never act on it again (audit Part 9). Added before it's removed, so a crash keeps one of them."""
        self(add={**item, "held": why})
        self(remove=item)
        log.error("Versions: an unfinished change was left alone, because %s. Nothing was deleted; check the "
                  "neighbourhoods in Versions & backups. The step: %s", why, item)


def _no_journal(add=None, remove=None):
    return []


def move_tree(src, dst, progress=None, journal=_no_journal):
    """Move a neighbourhood folder. On the same drive it's a rename, which either works completely or not
    at all. To another drive: rename it aside first (which fails if anything still has a file open),
    copy, check, then remove the original."""
    if os.path.exists(dst):
        raise ValueError("There's already a folder where that should go. Nothing was changed.")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.rename(src, dst)
        return
    except OSError as e:
        # another drive after all (a junction, or a folder-mounted drive): copy instead (I-CC2)
        other = e.errno == errno.EXDEV or getattr(e, "winerror", None) == 17
        if not other and _same_drive(src, dst):
            raise ValueError("Windows wouldn't let the tracker move the neighbourhood's folder. Close The Sims 2 and "
                             "anything else that might be using it (SimPE, File Explorer windows), then try again.") from e
    aside = src.rstrip("\\/") + ".moving"
    entry = {"kind": "move", "src": src, "aside": aside, "dst": dst}
    journal(add=entry)
    try:
        os.rename(src, aside)
    except OSError as e:
        journal(remove=entry)
        raise ValueError("Windows wouldn't let the tracker move the neighbourhood's folder. Close The Sims 2 and "
                         "anything else that might be using it, then try again.") from e
    try:
        copy_tree(aside, dst, progress, exact=True)
    except BaseException:
        try:
            os.rename(aside, src)
        except OSError:   # left in the journal: put back at the next start; the copy's own error is the one raised
            log.exception("Couldn't put %s back after a failed copy; it will be put back at the next start", src)
        else:
            journal(remove=entry)
        raise
    # The copy checked out, so the old copy is spare whatever happens to the new one later (audit Part 9: a restore
    # deletes its work folder, or a version is switched back, before the next start could tidy it). Added first, so a
    # crash keeps at least one of the two.
    copied = {**entry, "copied": True}
    journal(add=copied)
    journal(remove=entry)
    safefile.remove_tree(aside)
    if os.path.isdir(aside):   # a file was held open: the journal keeps it, so the next start removes it (VB5)
        log.warning("Couldn't remove all of %s yet; it will be tidied at the next start", aside)
        return
    journal(remove=copied)


def recover(journal, keep=None):
    """Finish or undo folder moves a crash or power cut left halfway (call only with the game closed).
    `keep(item, folder)`: keeps the neighbourhood a cut-short restore replaced when another one is in its place now
    (Manager._keep_replaced); returns what it did, or None if it couldn't. Returns what was done, for the log."""
    done = []
    # folder moves before the restores around them (audit 7.56: a cross-drive restore cut short just after a copy
    # finished put the old folder back first, and the move then never tidied its spare copy, NAME.moving, beside your
    # neighbourhoods)
    for item in sorted(journal(), key=lambda i: 0 if i.get("kind") == "move" else 1):
        if item.get("held"):
            continue
        try:
            settled = None   # None: not this function's kind (a version step: Manager.recover)
            if item.get("kind") == "move":
                src, aside, dst = item["src"], item["aside"], item["dst"]
                if os.path.isdir(aside) and (item.get("copied") or is_hood_folder(dst)):
                    # the copy finished; only the old copy's removal was cut short. No Windows question at start
                    # (audit Part 9): the copy was checked, as when the move removes it itself.
                    recycle(aside, warn=False)
                    done.append(f"tidied {aside}")
                elif os.path.isdir(aside) and not os.path.exists(src):
                    safefile.remove_tree(dst + safefile.TEMP)
                    os.rename(aside, src)
                    done.append(f"put back {src}")
                settled = not os.path.isdir(aside)
            elif item.get("kind") == "copy-in":   # a copy into the game cut short: its half-copy goes (VB5)
                safefile.remove_tree(item["tmp"])
                settled = not os.path.exists(item["tmp"])
            elif item.get("kind") == "restore":
                path, work = item["path"], item["work"]
                replaced = os.path.join(work, "_replaced", os.path.basename(path))
                if item.get("gone") and not os.path.isdir(replaced):   # (2366) nothing was there before: only the unpacked copy goes
                    safefile.remove_tree(work)
                    settled = not os.path.isdir(work)
                    if settled:
                        journal(remove=item)
                    continue
                if not os.path.isdir(path) and os.path.isdir(replaced):
                    move_tree(replaced, path, journal=journal)
                    done.append(f"put back {path} (a restore was cut short)")
                elif os.path.isdir(path) and os.path.isdir(replaced) and item.get("swapped") and same_folder(item, path):
                    # the restore had finished and the backup is the folder in the game: only the tidying was cut
                    # short. What it replaced is in its "(before restoring)" backup; to the Recycle Bin all the same.
                    recycle(work, warn=False)
                    done.append(f"tidied {work} (a restore had finished)")
                elif os.path.isdir(path) and os.path.isdir(replaced):
                    # Both are there, and it can't tell the folder in the game is the backup's (another change may
                    # have put a folder there before this could run), so neither is deleted (audit Part 9): the one
                    # it replaced is kept as a stored version.
                    what = keep(item, replaced) if keep else None
                    if not what:
                        journal.hold(item, f"a restore was cut short and {path} is in the game as well as the "
                                           f"neighbourhood it replaced; both are kept (the replaced one in {work})")
                        continue
                    done.append(what)
                if os.path.isdir(path) and not os.path.isdir(replaced):   # only the backup's unpacked copy is left
                    safefile.remove_tree(work)
                settled = os.path.isdir(path) and not os.path.isdir(replaced)
            if settled:
                journal(remove=item)
            elif settled is False:   # kept, so nothing is lost; tried again later (audit D5)
                log.warning("An interrupted folder move couldn't be finished yet, so it's kept for later: %s", item)
        except Exception:  # noqa: BLE001 - keep it for next time, and tell the log
            log.exception("Couldn't finish an interrupted folder move: %s", item)
    return done


def _safe_names(z):
    names = z.namelist()
    for n in names:
        parts = n.replace("\\", "/").split("/")
        if n.startswith(("/", "\\")) or ":" in n or ".." in parts:
            raise ValueError("That backup doesn't look right, so it wasn't used.")
    return names


DAMAGED_BACKUP = "That backup file is damaged, so it wasn't used. Nothing was changed."


def zip_damage(e):
    """True if `e`, raised while reading a zip, means the zip itself is damaged (found by fuzzing, 3D plan Part 6):
    packed data that doesn't unpack, a header from a later zip format, or a place Windows can't seek to. A full
    disk or a file in use is not damage."""
    return isinstance(e, (zlib.error, EOFError, NotImplementedError, zipfile.LargeZipFile)) or         (isinstance(e, OSError) and e.errno == errno.EINVAL)


def extract_backup(zip_path, dst, progress=None):
    """Unpack a neighbourhood backup into the folder `dst` (which mustn't exist yet). The backup has to be
    of the same neighbourhood folder (e.g. both N001)."""
    want = os.path.basename(dst)
    try:
        z = zipfile.ZipFile(zip_path)
    except Exception as e:  # noqa: BLE001 - only damage is said as damage
        if zip_damage(e):
            raise ValueError(DAMAGED_BACKUP) from None
        raise
    with z:
        names = _safe_names(z)
        tops = {n.replace("\\", "/").split("/")[0] for n in names}
        if len(tops) != 1:
            raise ValueError("That backup doesn't look like a neighbourhood.")
        top = tops.pop()
        if top.upper() != want.upper():
            raise ValueError(f"That backup is of the {top} folder, not {want}.")
        if not any(n.lower() == f"{top}/{top}_neighborhood.package".lower() for n in names):
            raise ValueError("That backup doesn't look like a neighbourhood.")
        try:
            bad = z.testzip()
        except Exception as e:  # noqa: BLE001 - only damage is said as damage
            if zip_damage(e):
                raise ValueError(DAMAGED_BACKUP) from None
            raise
        if bad:
            raise ValueError(DAMAGED_BACKUP)
        total = sum(i.file_size for i in z.infolist())
        _need_space(os.path.dirname(dst), total)
        tmp = dst + safefile.TEMP
        safefile.remove_tree(tmp)
        try:
            done = 0
            for info in z.infolist():
                try:
                    got = z.extract(info, tmp)
                except Exception as e:  # noqa: BLE001 - only damage is said as damage
                    if zip_damage(e):
                        raise ValueError(DAMAGED_BACKUP) from None
                    raise
                if not info.is_dir():   # keep the game's file times: a lot file's time is when its household was last played
                    try:
                        t = time.mktime(info.date_time + (0, 0, -1))
                        os.utime(got, (t, t))
                    except (OSError, OverflowError, ValueError):
                        pass
                done += info.file_size
                if progress:
                    progress(done, total)
            os.rename(os.path.join(tmp, top), dst)
        finally:
            safefile.remove_tree(tmp)


def bin_room(path):
    """How many bytes the Recycle Bin of this path's drive takes at once: 0 where Windows would delete for good instead
    (a network or removable drive, the Bin switched off in its Properties, or a drive that can't be told)."""
    if os.name != "nt":
        return 0
    try:
        import ctypes
        import winreg
        k32, buf = ctypes.windll.kernel32, ctypes.create_unicode_buffer(1024)
        if not k32.GetVolumePathNameW(os.path.abspath(path), buf, 1024):
            return 0
        top = buf.value
        if k32.GetDriveTypeW(top) != 3 or not k32.GetVolumeNameForVolumeMountPointW(top, buf, 1024):   # (3: a fixed drive)
            return 0
        guid = re.search(r"\{[0-9a-fA-F-]+\}", buf.value).group(0)

        def value(hive, key, name):
            try:
                with winreg.OpenKey(hive, key) as k:
                    return int(winreg.QueryValueEx(k, name)[0])
            except (OSError, TypeError, ValueError):
                return None
        explorer = r"Software\Microsoft\Windows\CurrentVersion\%sExplorer"
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):   # (switched off for the whole PC, by a policy)
            if value(hive, explorer % "Policies\\", "NoRecycleFiles"):
                return 0
        own = explorer % "" + r"\BitBucket\Volume" + "\\" + guid
        if value(winreg.HKEY_CURRENT_USER, own, "NukeOnDelete"):
            return 0
        most = value(winreg.HKEY_CURRENT_USER, own, "MaxCapacity")   # (in MB)
        return most * 1_000_000 if most is not None else shutil.disk_usage(top).total // 25   # (no size kept yet: Windows starts at about 5%)
    except Exception:  # noqa: BLE001 - can't be told: as if there were none, so nothing is deleted for good unasked
        log.exception("Couldn't tell whether this drive has a Recycle Bin")
        return 0


BIN_PATH = 259   # the longest path Windows' Recycle Bin takes


def too_long(path):
    """[every file and folder in `path` whose own path is too long for the Recycle Bin], the deepest last."""
    path = os.path.abspath(path)
    long = "\\\\?\\" + path if os.name == "nt" and not path.startswith("\\\\") else path
    extra = len(long) - len(path)
    out = [path] if len(path) > BIN_PATH else []
    for at, dirs, files in os.walk(long):
        out += [os.path.join(at, n)[extra:] for n in dirs + files if len(os.path.join(at, n)) - extra > BIN_PATH]
    return out


def shorten(folder):
    """(2370) A change set about to go to the Recycle Bin: files whose path is too long for it move to a short name in the
    folder's own "long names", with a list of where each was. Only for the tracker's own folders of kept files. Returns
    {where each was, in lower case: where it is now}, both inside the folder."""
    folder = os.path.abspath(folder)
    long, moved = too_long(folder), {}
    if not long:
        return moved
    pre = "\\\\?\\" if os.name == "nt" and not folder.startswith("\\\\") else ""
    into, names = os.path.join(folder, "long names"), []
    taken = {os.path.splitext(n)[0] for n in os.listdir(into)} if os.path.isdir(into) else set()   # (2393: shortened before, and the bin said no)
    number = 0
    try:
        os.makedirs(pre + into, exist_ok=True)
        for p in long:
            if os.path.isfile(pre + p):
                number += 1
                while str(number) in taken:
                    number += 1
                short, was = f"{number}{os.path.splitext(p)[1][:12]}", os.path.relpath(p, folder)
                os.replace(pre + p, pre + os.path.join(into, short))
                names.append(f"{short}\t{was}")
                moved[os.path.normcase(was)] = os.path.join("long names", short)
        for p in sorted(long, key=len, reverse=True):
            if os.path.isdir(pre + p):
                os.rmdir(pre + p)
        with open(pre + os.path.join(into, "where they were.txt"), "a", encoding="utf-8") as f:
            f.write("\n".join(names) + "\n")
    except OSError:
        log.warning("Couldn't shorten the names in %s for the Recycle Bin", folder, exc_info=True)
    return moved


def recycle(path, warn=True):
    """Send a folder to the Recycle Bin (Windows), so even a deleted version can be got back. `warn=False` (old
    backups cleared out in the background, 7.56): no Windows question if it can't go to the Bin (too big for it, or a
    drive without one); then it's deleted, as before 7.56."""
    if not os.path.exists(path):
        return
    if warn and os.name == "nt" and too_long(path):   # (2370: Windows would ask whether to delete it for good, in a box nobody may see)
        raise ValueError("A file's path in it is too long for the Recycle Bin, so it was kept.")
    sys.audit("sims2tracker.recycle", path)   # (Windows does this itself, so Python says nothing: the tests' guard listens, tools/realgame.py)
    if os.name != "nt":
        shutil.rmtree(path)
        return
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI, FOF_WANTNUKEWARNING = 3, 4, 0x10, 0x40, 0x400, 0x4000
    op = SHFILEOPSTRUCTW(None, FO_DELETE, os.path.abspath(path) + "\0", None,
                         FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO | FOF_NOERRORUI | (FOF_WANTNUKEWARNING if warn else 0),
                         False, None, None)
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if res or op.fAnyOperationsAborted or os.path.exists(path):
        raise ValueError("Windows couldn't move it to the Recycle Bin, so it was kept. Close anything that might be "
                         "using its files and try again.")


STUCK_TRIES = 3   # starts of a change that try to finish a cut-short step before it's held (Part 9 review)


class Manager:
    """Lists and changes neighbourhood versions. One change at a time, run in the background; the page
    follows `job`. While a change runs, the save watcher and backups wait."""

    def __init__(self, store, data_dir, watcher, game_open, find_originals=find_maxis_originals):
        self.store, self.data_dir, self.w, self.game_open = store, data_dir, watcher, game_open
        self.job = {"running": False}
        self.recovering = False
        self._lock = threading.Lock()
        self.journal = Journal(os.path.join(data_dir, ROOT_NAME, "_in-progress.json"), getattr(store, "settle", None))
        self._find_originals, self._originals = find_originals, {}
        self._originals_lock = threading.Lock()

    def _installs_of(self, inst_id):
        """The installs a game folder's originals come from: its own edition's (discovery.own_installs)."""
        inst = next((i for i in self.store.instances() if i["id"] == inst_id), None) if inst_id is not None else None
        if not inst:
            return None
        import discovery
        return tuple(discovery.own_installs(inst["path"]))

    def maxis_originals(self, inst_id=None):
        """The game's original neighbourhoods (find_maxis_originals) for a game folder's own edition (or from
        every install), searched for once."""
        installs = self._installs_of(inst_id)
        with self._originals_lock:   # several requests can ask at once on the first neighborhood-list refresh
            if installs not in self._originals:
                self._originals[installs] = self._find_originals(installs=list(installs) if installs is not None else None)
            return self._originals[installs]

    def is_maxis(self, inst_id, folder, name=None):
        """True if a neighbourhood is the game's own one with this folder code (audit WC7): a custom neighbourhood
        another tool saved as N001 isn't Pleasantview, so a Fresh Maxis start would replace it with a different one.
        Compared by the neighbourhood's name when it has one (the same rule as the Health check's baseline)."""
        original = self.maxis_originals(inst_id).get(str(folder).upper())
        if not original:
            return False
        if not name:
            return True
        names = self.__dict__.setdefault("_original_names", {})
        if original not in names:
            try:
                import sims2data
                names[original] = sims2data.neighborhood_name(sims2data.hood_file(original)) or ""
            except Exception:  # noqa: BLE001 - can't tell: by folder code, as before
                names[original] = ""
        return not names[original] or names[original].strip().lower() == str(name).strip().lower()

    RETRY = 600   # seconds between tries at something recovery couldn't finish

    def needs_recovery(self):
        return self.journal.pending() and time.time() >= getattr(self, "_next_try", 0) and bool(self.journal.unsettled())

    def recover(self):
        """At start (with the game closed): finish anything a crash left halfway: folder moves first, then the
        version steps around them (VB3)."""
        if self.game_open() or not self._lock.acquire(blocking=False):
            return
        self.recovering = True   # counted as busy, so closing or an update waits for it (audit Part 9)
        try:
            self._recover()
        finally:
            self.recovering = False
            self._lock.release()

    def _recover(self):
        """recover's work, with the lock held (by recover, or by start before any change: audit Part 9)."""
        for what in recover(self.journal, keep=self._keep_replaced):
            log.warning("Versions: %s", what)
        for item in self.journal():
            if item.get("kind") in ("store", "put") and not item.get("held"):
                try:
                    what = self._settle(item)
                except Exception:  # noqa: BLE001 - kept for next time
                    log.exception("Couldn't finish an interrupted version change: %s", item)
                    continue
                if what:
                    log.warning("Versions: %s", what)
                    self.journal(remove=item)
        for item in self.journal():
            if item.get("kind") == "swap" and not item.get("held"):
                try:
                    what = self._finish_swap(item)
                except Exception:  # noqa: BLE001 - kept for next time
                    log.exception("Couldn't finish an interrupted change of version: %s", item)
                    continue
                if what:
                    log.warning("Versions: %s", what)
                self.journal(remove=item)
        self._next_try = time.time() + self.RETRY if self.journal.unsettled() else 0

    def _swap_start(self, home, want):
        """The swap step: `want` goes in, and "old" is the id the version in the game is stored under (chosen now)."""
        row = self.store.live_version(home)
        swap = {"kind": "swap", "home": home, "want": want, "old": row["id"] if row else new_id(), "at": time.time()}
        self.journal(add=swap)
        return swap

    def _finish_swap(self, item):
        """(Phase 7 item 9) A change of version cut short: if no neighbourhood is in the game now, the one asked for
        goes in, or else the one taken out goes back. Returns what was done."""
        home = item["home"]
        if self.live_path(home) or os.path.exists(self.game_folder(home)):
            return None
        for vid in (item.get("want"), item.get("old")):
            v = self.store.version(vid) if vid else None
            if v and v["state"] == "stored" and is_hood_folder(self.stored_path(v)):
                self._put_live(vid)
                return f"“{v['name']}” is in your game (a change of version was cut short)"
        return None

    def _home_of(self, path):
        """The neighbourhood key ("3~N001") of a folder in a game's Neighborhoods folder, or None."""
        parent = os.path.normcase(os.path.normpath(os.path.dirname(path)))
        for inst in self.store.instances():
            if os.path.normcase(os.path.normpath(os.path.join(inst["path"], "Neighborhoods"))) == parent:
                return f"{inst['id']}~{os.path.basename(path)}"
        return None

    def _keep_replaced(self, item, replaced):
        """A restore cut short with the neighbourhood it replaced still in its work folder and another one in its
        place: keep the replaced one as a stored version, so the player sees it in Versions & Backups and nothing is
        deleted (audit Part 9). Named after the work folder, so a crash halfway through this is picked up again.
        Returns what was done, or None if it can't tell which neighbourhood it was."""
        home = item.get("home") or self._home_of(item["path"])
        vid = os.path.basename(item["work"]).replace("_restoring-", "", 1)
        if not home or not re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{4}", vid):
            return None
        v = self.store.version(vid)
        if v and (v["home"] != home or v["state"] != "stored"):
            return None
        label = self.store.hood_summary(home)["name"] or home.split("~", 1)[1]
        name = clean_name(f"{label} (kept when a restore was cut short)")
        if not v:
            self.store.add_version(vid, home, name, "Was in your game before a restore that was cut short")
            self._history(shelf_key(vid), "Kept here when a restore was cut short: this is what was there before it")
        dst = self.stored_path(self.store.version(vid))
        move_tree(replaced, dst, journal=self.journal)
        self.store.update_version(vid, size=folder_size(dst)[0])
        self._write_about(vid)
        return f"kept {replaced} as the version “{name}” (a restore was cut short and {item['path']} was there too)"

    def _has_data(self, key):
        with self.store.lock:
            return self.store.conn.execute("SELECT 1 FROM hoods WHERE id=? UNION ALL SELECT 1 FROM families WHERE hood=? "
                                           "UNION ALL SELECT 1 FROM sims WHERE hood=? LIMIT 1", (key, key, key)).fetchone() is not None

    def _owner_data(self, key):
        """Anything the owner typed or chose for this neighbourhood (notes, journal, goals, challenges)."""
        with self.store.lock:
            return self.store.conn.execute(
                "SELECT 1 FROM notes WHERE hood=? UNION ALL SELECT 1 FROM journal WHERE hood=? UNION ALL "
                "SELECT 1 FROM goals WHERE hood=? UNION ALL SELECT 1 FROM challenges WHERE hood=? LIMIT 1",
                (key, key, key, key)).fetchone() is not None

    def _settle(self, item):
        """Make the tracker's records match where a version's folder really is, after a crash in the middle of
        storing it or putting it in the game. Returns what was done, or None if the folder is in neither place."""
        vid, home = item["vid"], item["home"]
        v = self.store.version(vid)
        if not v and is_hood_folder(item["stored"]) and not is_hood_folder(item["live"]) and same_folder(item, item["stored"]):
            # (311) the power cut also took back the version's own record (before 8.53): it's listed again, never forgotten
            self.store.add_version(vid, home, clean_name(self.store.hood_summary(home)["name"] or home.split("~", 1)[1]),
                                   "Found again after a change was cut short", state="live")
            v = self.store.version(vid)
        if not v:
            return f"forgot an unfinished change of a version that's gone ({vid})"
        shelf = shelf_key(vid)
        in_game, stored = is_hood_folder(item["live"]), is_hood_folder(item["stored"])
        # Only the folder this step moved counts (audit Part 9: a change cut short, then another one before this ran,
        # moved one version's history onto another and deleted that one's): its main file must be as the step found it
        # (or saved since, in the game), and no other version may be the one in the game.
        if stored and not in_game and not same_folder(item, item["stored"]):
            self.journal.hold(item, f"the folder stored for “{v['name']}” isn't the one the change moved")
            return None
        if in_game and not stored:
            other = self.store.live_version(home)
            if (other and other["id"] != vid) or not same_folder(item, item["live"]):
                self.journal.hold(item, f"the neighbourhood in the game isn't “{v['name']}”, the one the change moved")
                return None
        if stored and not in_game:
            if self._has_data(home) and not self._has_data(shelf):
                self.store.rekey(home, shelf)
                self._move_backups(home, shelf)
            self.store.update_version(vid, state="stored", size=folder_size(item["stored"])[0])
            self._write_about(vid)
            return f"“{v['name']}” is stored (a change was cut short)"
        if in_game and not stored:
            if self._has_data(shelf):
                if self._has_data(home):   # read afresh before this ran: that reading goes, the version's history
                    # comes back. (Audit 7.56: played before this could run, which waits for the game to close, with
                    # notes or goals typed meanwhile: those move to the version's history first, so none are lost.)
                    if self._owner_data(home):
                        self.store.move_owner_data(home, shelf)
                        log.warning("Versions: notes or goals typed after a cut-short change were kept (%s)", home)
                    self.store.delete_hood_data(home)
                self.store.rekey(shelf, home)
                self._move_backups(shelf, home)
            self.store.update_version(vid, state="live", size=None)
            return f"“{v['name']}” is in your game (a change was cut short)"
        return None

    # ---------- where things are ----------
    def _instance(self, home):
        inst_id = int(home.split("~", 1)[0])
        return next((i for i in self.store.instances() if i["id"] == inst_id), None)

    def game_folder(self, home):
        inst = self._instance(home)
        if not inst or not inst["available"]:
            raise ValueError("That game's save folder can't be found right now.")
        base = os.path.normpath(os.path.join(inst["path"], "Neighborhoods"))
        path = os.path.normpath(os.path.join(base, home.split("~", 1)[1]))
        if os.path.dirname(path) != base:
            raise ValueError("That isn't a neighbourhood folder.")
        return path

    def live_path(self, home):
        try:
            path = self.game_folder(home)
        except ValueError:
            return None
        return path if is_hood_folder(path) else None

    def shelf(self, vid):
        return os.path.join(self.data_dir, ROOT_NAME, vid)

    def stored_path(self, v):
        return os.path.join(self.shelf(v["id"]), v["home"].split("~", 1)[1])

    def owner(self, key):
        """(path, version row or None, home) of a live neighbourhood ("3~N001") or a stored version ("shelf~id")."""
        if key.startswith("shelf~"):
            v = self.store.version(key[6:])
            if not v or v["state"] != "stored":
                raise ValueError("That version isn't there any more.")
            path = self.stored_path(v)
            if not is_hood_folder(path):
                raise ValueError("That version's folder is missing from the tracker's Neighborhood Versions folder.")
            return path, v, v["home"]
        path = self.live_path(key)
        if not path:
            raise ValueError("That neighbourhood isn't in your game's save folder right now.")
        return path, self.store.live_version(key), key

    def _write_about(self, vid):
        v = self.store.version(vid)
        if v and v["state"] == "stored" and os.path.isdir(self.shelf(vid)):
            try:
                safefile.write_json(os.path.join(self.shelf(vid), "version.json"),
                                    {"name": v["name"], "neighborhood": v["home"], "made": v["created"], "from": v["made_from"],
                                     "note": "A stored neighbourhood version, kept by Sims 2 Tracker. Use the tracker's "
                                             "Versions & backups screen to put it back in the game."}, indent=1)
            except OSError:
                pass

    def _move_backups(self, old, new):
        src, dst = savebackup.folder_for(self.data_dir, old), savebackup.folder_for(self.data_dir, new)
        if os.path.isdir(src) and not os.path.exists(dst):
            os.rename(src, dst)
        copy_root = self.store.setting("backup_copy_dir")
        if copy_root:   # the second copies follow too, when that drive is there
            try:
                savebackup.move_copies(copy_root, old, new, dst)   # (2359: this tracker's own only)
            except OSError:
                pass

    # ---------- listing ----------
    def listing(self, inst_id):
        prefix = f"{inst_id}~"
        names = {h["id"]: h["name"] for h in self.store.hoods() if h["id"].startswith(prefix)}
        homes = set(names)
        allv = [v for v in self.store.versions() if v["home"].startswith(prefix)]
        homes |= {v["home"] for v in allv}
        out = []
        for home in homes:
            folder = home.split("~", 1)[1]
            live_path = self.live_path(home)
            row = self.store.live_version(home)
            summary = self.store.hood_summary(home)
            stored = []
            for v in allv:
                if v["home"] != home or v["state"] != "stored":
                    continue
                key = shelf_key(v["id"])
                stored.append({"id": v["id"], "key": key, "name": v["name"], "created": v["created"],
                               "made_from": v["made_from"], "size": v["size"], "summary": self.store.hood_summary(key),
                               "present": is_hood_folder(self.stored_path(v)), "path": self.stored_path(v),
                               "history": self.store.version_history(key),
                               "backups": savebackup.list_backups(self.data_dir, key)})
            hood_name = summary["name"] or next((s["summary"]["name"] for s in stored if s["summary"]["name"]), None) or folder
            live = None
            if live_path:
                live = {"key": home, "id": row["id"] if row else None, "name": row["name"] if row else hood_name,
                        "summary": summary, "backups": savebackup.list_backups(self.data_dir, home),
                        "busy": self.w.backing_up == home, "path": live_path, "size": live_size(live_path, self.store.stamp(home)),
                        "history": self.store.version_history(home)}
            # (605) a neighbourhood that isn't in the game now may still have backups here
            kept = None if live else savebackup.list_backups(self.data_dir, home)
            out.append({"home": home, "folder": folder, "hood": hood_name, "maxis": self.is_maxis(inst_id, folder, hood_name if hood_name != folder else None),
                        "live": live, "kept": {"key": home, "name": hood_name, "backups": kept} if kept else None, "stored": sorted(stored, key=lambda s: -s["created"])})
        out.sort(key=lambda h: (h["live"] is None and not h["stored"], h["hood"].lower()))
        return out

    # ---------- running a change ----------
    def start(self, title, fn, *args):
        if self.game_open():
            raise ValueError("Close The Sims 2 first. Neighbourhoods can only be swapped or put back while the game is closed.")
        if not self._lock.acquire(blocking=False):
            raise ValueError("The tracker is still busy with the last change. Wait a moment, then try again.")
        self.job = {"running": True, "title": title, "started": time.time()}

        def run():
            got_scan = got_backup = False
            try:
                got_scan = self.w.scan_lock.acquire(timeout=300)
                got_backup = self.w._backup_lock.acquire(timeout=600)
                if not (got_scan and got_backup):
                    raise ValueError("The tracker was busy reading or backing up. Try again in a minute.")
                if self.game_open():
                    raise ValueError("The Sims 2 was opened, so nothing was changed. Close it and try again.")
                if self.journal.unsettled():   # a change cut short is finished first, or nothing is done (audit Part 9)
                    self._step("Finishing a change that was cut short…")
                    self.recovering = True
                    try:
                        self._recover()
                    finally:
                        self.recovering = False
                    for item in self.journal.unsettled():   # (Part 9 review) a step that can't be finished doesn't block for
                        tries = item.get("tries", 0) + 1   # good: after its third try it's held, kept and left alone
                        if tries >= STUCK_TRIES:
                            self.journal.hold(item, f"it couldn't be finished after {tries} tries")
                        else:
                            self.journal(add={**item, "tries": tries})
                            self.journal(remove=item)
                    if self.journal.unsettled():
                        raise ValueError("Couldn't start: an earlier change that was cut short isn't finished yet, so "
                                         "nothing was changed. Close anything that might be using the neighbourhood "
                                         "folders, then try again in a minute.")
                msg = fn(*args)
                self.job = {"running": False, "ok": True, "title": title, "message": msg, "at": time.time()}
                log.info("Versions: %s: %s", title, msg)
            except ValueError as e:
                self.job = {"running": False, "ok": False, "title": title, "message": str(e), "at": time.time()}
                log.warning("Versions: %s failed: %s", title, e)
            except Exception:  # noqa: BLE001
                log.exception("Versions: %s failed", title)
                self.job = {"running": False, "ok": False, "title": title, "at": time.time(),
                            "message": "Couldn't finish the change: something unexpected went wrong (the details are in "
                                       "the tracker's log). Your neighbourhoods weren't lost, and anything left in the "
                                       "Neighborhood Versions folder is kept. Try again."}
            finally:
                if got_backup:
                    self.w._backup_lock.release()
                if got_scan:
                    self.w.scan_lock.release()
                self._lock.release()
                threading.Thread(target=self.w.scan_once, daemon=True).start()
        threading.Thread(target=run, daemon=True, name="versions").start()

    def _step(self, message):
        self.job = {**self.job, "message": message, "pct": None}

    def _progress(self, done, total):
        """Percentage of the current step, for the progress bar."""
        if total:
            self.job = {**self.job, "pct": min(100, int(done * 100 / total))}

    def _history(self, key, text):
        """A line in this version's timeline (kept with its history, so it follows the version around)."""
        try:
            self.store.log(key, "hood", "version", "", text)
        except Exception:  # noqa: BLE001 - the timeline never stops a change
            log.exception("Couldn't note %r for %s", text, key)

    # ---------- the changes (called inside start) ----------
    def _store_live(self, home, name=None, vid=None):
        """Move the neighbourhood out of the game into the tracker's Versions folder. Returns its version id (`vid`
        for a new one, if given)."""
        path = self.live_path(home)
        if not path:
            raise ValueError("That neighbourhood isn't in your game's save folder right now.")
        row = self.store.live_version(home)
        vid = row["id"] if row else (vid or new_id())
        if not row:
            summary = self.store.hood_summary(home)
            self.store.add_version(vid, home, clean_name(name or summary["name"] or home.split("~", 1)[1]),
                                   "Was in your game", state="live")
        elif name:
            self.store.update_version(vid, name=clean_name(name))
        v = self.store.version(vid)
        size, _ = folder_size(path)
        self._still_closed()
        self._step(f"Storing “{v['name']}”…")
        step = {"kind": "store", "vid": vid, "home": home, "live": path, "stored": self.stored_path(v),
                "fp": fingerprint(path), "at": time.time()}
        self.journal(add=step)   # a crash before the end is put right at the next start (VB3)
        try:
            move_tree(path, self.stored_path(v), self._progress, journal=self.journal)
        except BaseException:
            self.journal(remove=step)
            raise
        rekeyed = False
        try:
            self.store.rekey(home, shelf_key(vid))
            rekeyed = True
            self._move_backups(home, shelf_key(vid))
        except BaseException:   # put everything back as it was: the tracker's data, then the folder
            try:
                if rekeyed:
                    self.store.rekey(shelf_key(vid), home)
                move_tree(self.stored_path(v), path, journal=self.journal)
            except Exception:  # noqa: BLE001 - the journal keeps the step; the first error is the one raised
                log.exception("Couldn't undo storing %s; it will be put right at the next start", home)
            else:
                self.journal(remove=step)
            raise
        self.store.update_version(vid, state="stored", size=size,
                                  made_from=f"Taken out of your game on {time.strftime('%d %b %Y, %H:%M')}")
        self.journal(remove=step)
        self._history(shelf_key(vid), "Taken out of your game and stored in the tracker")
        self._write_about(vid)
        return vid

    def _shelve_deleted(self, home):
        """(audit of 8.47, item 17) The neighbourhood's folder was deleted outside the tracker (by hand, or in the
        game), but the tracker still has its history, notes and backups under the game's key, which a stored version
        needs. They're kept as a stored version without a folder: its backups can still be made into a version."""
        if self.live_path(home) or not self._has_data(home):
            return
        row = self.store.live_version(home)
        vid = row["id"] if row else new_id()
        if not row:
            self.store.add_version(vid, home, clean_name(self.store.hood_summary(home)["name"] or home.split("~", 1)[1]),
                                   "Was in your game", state="live")
        self.store.rekey(home, shelf_key(vid))
        self._move_backups(home, shelf_key(vid))
        self.store.update_version(vid, state="stored", size=0,
                                  made_from="Its folder was deleted outside the tracker; its history and backups are kept here")
        log.info("Versions: %s was deleted outside the tracker; its history is kept as version %s", home, vid)

    def _still_closed(self):
        """(audit of 8.47, item 19) Asked again right before folders are swapped: copying and unpacking take minutes,
        long enough for the game to have been started meanwhile."""
        if self.game_open():
            raise ValueError("The Sims 2 was opened, so nothing was changed. Close it and try again.")

    def _put_live(self, vid):
        v = self.store.version(vid)
        target = self.game_folder(v["home"])
        if os.path.exists(target):
            raise ValueError(f"There's already a {os.path.basename(target)} folder in your game. Nothing was changed.")
        self._shelve_deleted(v["home"])
        self._step(f"Putting “{v['name']}” in your game…")
        step = {"kind": "put", "vid": vid, "home": v["home"], "live": target, "stored": self.stored_path(v),
                "fp": fingerprint(self.stored_path(v)), "at": time.time()}
        self.journal(add=step)   # a crash before the end is put right at the next start (VB3)
        try:
            move_tree(self.stored_path(v), target, self._progress, journal=self.journal)
        except BaseException:
            self.journal(remove=step)
            raise
        rekeyed = False
        try:
            self.store.rekey(shelf_key(vid), v["home"])
            rekeyed = True
            self._move_backups(shelf_key(vid), v["home"])
        except BaseException:   # put everything back as it was: the tracker's data, then the folder
            try:
                if rekeyed:
                    self.store.rekey(v["home"], shelf_key(vid))
                move_tree(target, self.stored_path(v), journal=self.journal)
            except Exception:  # noqa: BLE001 - the journal keeps the step; the first error is the one raised
                log.exception("Couldn't undo putting %s in the game; it will be put right at the next start", v["home"])
            else:
                self.journal(remove=step)
            raise
        self.store.update_version(vid, state="live", size=None)
        self.journal(remove=step)
        self._history(v["home"], "Put in your game")
        try:
            os.remove(os.path.join(self.shelf(vid), "version.json"))
            os.rmdir(self.shelf(vid))
        except OSError:
            pass

    def switch(self, vid, store_as=None):
        v = self.store.version(vid)
        if not v or v["state"] != "stored":
            raise ValueError("That version isn't there any more.")
        if not is_hood_folder(self.stored_path(v)):
            raise ValueError("That version's folder is missing from the tracker's Neighborhood Versions folder.")
        # (Phase 7 item 9) noted first, so a power cut between taking one out and putting the other in leaves a
        # neighbourhood in the game after the next start, never none (the game would make a brand-new one there)
        swap, old, had = self._swap_start(v["home"], vid), None, bool(self.live_path(v["home"]))
        try:
            old = self._store_live(v["home"], store_as, vid=swap["old"]) if had else None
            try:
                self._put_live(vid)
            except BaseException:
                if old:
                    self._put_live(old)
                raise
        finally:
            if self.live_path(v["home"]) or not had:   # (one in the game, or none was: nothing to finish)
                self.journal(remove=swap)
        return f"“{v['name']}” is now in your game." + (" The version that was there is stored safely." if old else "")

    def maxis(self, home, store_as=None):
        """Store the version in the game (if there is one), then copy in the game's own original."""
        folder = home.split("~", 1)[1]
        original = self.maxis_originals(int(home.split("~", 1)[0])).get(folder.upper())
        if not original or not is_hood_folder(original):
            raise ValueError("The game's original copy of this neighbourhood can't be found, so nothing was changed.")
        target = self.game_folder(home)
        if os.path.isdir(target) and not is_hood_folder(target):
            if os.listdir(target):
                raise ValueError(f"There's a {folder} folder in your game that isn't a neighbourhood. Nothing was changed.")
            os.rmdir(target)   # an empty leftover folder (from removing a neighborhood by hand)
        swap, vid, had = self._swap_start(home, None), None, bool(self.live_path(home))   # (item 9, as switch)
        try:
            vid = self._store_live(home, store_as, vid=swap["old"]) if had else None
            return self._fresh_copy(home, folder, original, target, vid)
        finally:
            if self.live_path(home) or not had:
                self.journal(remove=swap)

    def _fresh_copy(self, home, folder, original, target, vid):
        self._step("Copying a brand-new neighbourhood from the game's original…")
        step = {"kind": "copy-in", "tmp": target + safefile.TEMP}
        self.journal(add=step)   # a crash mid-copy leaves a half-copy in the game folder: removed at the next start (VB5)
        try:
            copy_tree(original, target, self._progress)
            self.journal(remove=step)
            _make_writable(target)
            self._history(home, "Brand-new copy put in your game, from the game's own original files")
        except BaseException:
            if not os.path.exists(step["tmp"]):
                self.journal(remove=step)
            if vid and not os.path.exists(target):
                self._put_live(vid)   # couldn't copy the fresh one: put theirs straight back
            raise
        stored = f"“{self.store.version(vid)['name']}” is stored safely as a version, and y" if vid else "Y"
        return f"{stored}our game now has a brand-new copy of the neighbourhood, as it came with the game."

    def copy_live(self, home, name):
        path = self.live_path(home)
        if not path:
            raise ValueError("That neighbourhood isn't in your game's save folder right now.")
        vid, name = new_id(), clean_name(name)
        self._step(f"Copying to “{name}”…")
        dst = os.path.join(self.shelf(vid), os.path.basename(path))
        copy_tree(path, dst, self._progress)
        self._listed(vid, lambda: (
            self.store.add_version(vid, home, name, f"Copy of the version in your game, {time.strftime('%d %b %Y, %H:%M')}",
                                   size=folder_size(dst)[0]),
            self.store.copy_hood_data(home, shelf_key(vid))))
        self._history(shelf_key(vid), "Made as a new version, a copy of the version in your game")
        self._write_about(vid)
        return f"Made a new version, “{name}”. Your game wasn't changed."

    def _listed(self, vid, records):
        """Run `records()`, the database steps that list a new version whose folder is made; if they fail, the
        folder goes to the Recycle Bin with any records made, so no full-size copy is left that nothing lists or
        tidies (audit Part 9). The new version is only a copy, so nothing of the player's is lost."""
        try:
            records()
        except BaseException:
            try:
                self.store.delete_hood_data(shelf_key(vid))
                self.store.remove_version(vid)
            except Exception:  # noqa: BLE001 - the first error is the one raised
                log.exception("Couldn't remove the records of the unfinished version %s", vid)
            try:
                recycle(self.shelf(vid), warn=False)
            except Exception:  # noqa: BLE001
                log.exception("Couldn't remove the unfinished version's folder %s", self.shelf(vid))
            raise

    def _home_for(self, key):
        """(2366) (home, version row or None) of a neighbourhood whose folder may have gone: its backups are still here."""
        if key.startswith("shelf~"):
            v = self.store.version(key[6:])
            if not v or v["state"] != "stored":
                raise ValueError("That version isn't there any more.")
            return v["home"], v
        return key, self.store.live_version(key)

    def from_backup(self, key, backup, name):
        home, _ = self._home_for(key)
        zip_path = self._backup_file(key, backup)
        made = os.path.getmtime(zip_path)
        vid, name = new_id(), clean_name(name)
        self._step(f"Unpacking the backup into “{name}”…")
        dst = os.path.join(self.shelf(vid), home.split("~", 1)[1])
        os.makedirs(self.shelf(vid), exist_ok=True)
        try:
            extract_backup(zip_path, dst, self._progress)
        except BaseException:
            safefile.remove_tree(self.shelf(vid))
            raise
        self._listed(vid, lambda: (
            self.store.add_version(vid, home, name, f"Made from the backup of {time.strftime('%d %b %Y, %H:%M', time.localtime(made))}",
                                   size=folder_size(dst)[0]),
            self.store.copy_hood_data(key, shelf_key(vid), until=made),
            self.store.mark_restored(shelf_key(vid))))
        self._history(shelf_key(vid), f"Made as a new version, from the backup of {time.strftime('%d %b %Y, %H:%M', time.localtime(made))}")
        self._write_about(vid)
        return f"Made a new version, “{name}”, from the backup. Your game wasn't changed."

    def _restore_gone(self, key, backup):
        """(2366) Put a backup back where its neighbourhood's folder has gone: into the game, or into the stored version
        it belongs to. There's nothing there to back up first, and never a folder written over."""
        home, v = self._home_for(key)
        path = self.stored_path(v) if key.startswith("shelf~") else self.game_folder(home)
        zip_path = self._backup_file(key, backup)
        made = time.strftime("%d %b %Y, %H:%M", time.localtime(os.path.getmtime(zip_path)))

        def clear():
            if os.path.isdir(path) and not os.listdir(path):
                os.rmdir(path)   # an empty leftover folder (as maxis does)
            if os.path.exists(path):
                raise ValueError(f"There's a {os.path.basename(path)} folder there that isn't a neighbourhood the tracker can read. "
                                 "Nothing was changed. Move that folder somewhere else, then try again.")
        clear()
        self._step(f"Putting back the backup from {made}…")
        work = os.path.join(self.data_dir, ROOT_NAME, "_restoring-" + new_id())
        os.makedirs(work)
        entry = {"kind": "restore", "path": path, "work": work, "home": home, "gone": True}
        self.journal(add=entry)
        try:
            fresh = os.path.join(work, os.path.basename(path))
            extract_backup(zip_path, fresh, self._progress)
            self._still_closed()
            clear()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            move_tree(fresh, path, journal=self.journal)
        finally:
            safefile.remove_tree(work)
            self.journal(remove=entry)
        if key.startswith("shelf~"):
            self.store.update_version(v["id"], size=folder_size(path)[0])
            self._write_about(v["id"])
        self.store.mark_restored(key)
        self.store.log(key, "hood", "version", "", f"Put back the backup from {made}")
        return (f"Put back the backup from {made}. " + (f"“{v['name']}” is stored here again, ready to switch to."
                if key.startswith("shelf~") else "The neighbourhood is in your game again."))

    def restore(self, key, backup):
        home, v = self._home_for(key)
        if not (is_hood_folder(self.stored_path(v)) if key.startswith("shelf~") else self.live_path(key)):
            return self._restore_gone(key, backup)
        path, v, home = self.owner(key)
        zip_path = self._backup_file(key, backup)
        made = time.strftime("%d %b %Y, %H:%M", time.localtime(os.path.getmtime(zip_path)))
        label = (v["name"] if v else self.store.hood_summary(home)["name"]) or home.split("~", 1)[1]
        self._step("Backing up what's there now…")
        safety = savebackup.make_backup(path, self.data_dir, key, f"{label} (before restoring)", keep=10 ** 6, progress=self._progress,
                                        spare=(backup,))   # (2360: the one being put back could be the oldest of these, and was cleared out first)
        self._step(f"Putting back the backup from {made}…")
        # Each restore has its own work folder, listed in the journal until it's finished, so a crash
        # halfway is put right at the next start and never touched by another restore.
        work = os.path.join(self.data_dir, ROOT_NAME, "_restoring-" + new_id())
        os.makedirs(work)
        entry = {"kind": "restore", "path": path, "work": work, "home": home}
        self.journal(add=entry)
        old = os.path.join(work, "_replaced", os.path.basename(path))
        finished = False   # the backup is in place, or the old folder is back: only then can `old` go
        try:
            fresh = os.path.join(work, os.path.basename(path))
            extract_backup(zip_path, fresh, self._progress)
            os.makedirs(os.path.dirname(old))
            self._still_closed()
            move_tree(path, old, journal=self.journal)
            try:
                move_tree(fresh, path, journal=self.journal)
            except BaseException:
                move_tree(old, path, journal=self.journal)
                finished = True
                raise
            finished = True
            # noted, so a crash from here on only tidies up: the folder in the game is the backup's (audit Part 9)
            swapped = {**entry, "swapped": True, "fp": fingerprint(path), "at": time.time()}
            self.journal(add=swapped)
            self.journal(remove=entry)
            entry = swapped
        finally:
            # never delete the work folder while it may hold your neighbourhood (audit Part 9: nor when something
            # else was put in the game meanwhile, so the folder there isn't the one this restore put in)
            if os.path.isdir(path) and (finished or not os.path.isdir(old)):
                safefile.remove_tree(work)
                self.journal(remove=entry)
            else:
                log.error("Restore of %s stopped halfway; your neighbourhood is safe in %s", path, work)
        if v and v["state"] == "stored":
            self.store.update_version(v["id"], size=folder_size(path)[0])
        self.store.mark_restored(key)   # its next reading replaces the stored state without logging it as changes
        self.store.log(key, "hood", "version", "", f"Put back the backup from {made}")
        return f"Put back the backup from {made}. What was there before is kept as a backup too ({safety[:-4]})."

    def backup_stored(self, key):
        path, v, _ = self.owner(key)
        self._step(f"Backing up “{v['name']}”…")
        made = savebackup.make_backup(path, self.data_dir, key, v["name"], keep=self.store.setting("backup_keep", savebackup.KEEP_DEFAULT), progress=self._progress)
        return f"Backed up “{v['name']}” ({made[:-4]})."

    def delete(self, vid):
        v = self.store.version(vid)
        if not v or v["state"] != "stored":
            raise ValueError("That version isn't there any more.")
        import upkeep
        self._step(f"Deleting “{v['name']}”…")
        backups = savebackup.folder_for(self.data_dir, shelf_key(vid))
        had = os.path.isdir(backups)
        gone = any(upkeep.size_of(p) > bin_room(p) for p in [self.shelf(vid)] + [backups] * had)   # (920: Windows asks, and deletes for good)
        recycle(self.shelf(vid))
        if had:
            recycle(backups)
        self.store.delete_hood_data(shelf_key(vid))
        self.store.remove_version(vid)
        both = f"“{v['name']}”{' and its backups' if had else ''}"
        return f"Deleted {both} for good." if gone else f"Moved {both} to the Recycle Bin."

    def _backup_file(self, key, name):
        if name not in {b["name"] for b in savebackup.list_backups(self.data_dir, key)}:
            raise ValueError("That backup isn't there any more.")
        return savebackup.backup_path(self.data_dir, key, name)

    # ---------- quick changes (no files moved) ----------
    def rename(self, key, name):
        name = clean_name(name)
        if key.startswith("shelf~"):
            v = self.store.version(key[6:])
            if not v:
                raise ValueError("That version isn't there any more.")
            if name != v["name"]:
                self.store.update_version(v["id"], name=name)
                self._history(key, f"Renamed from “{v['name']}” to “{name}”")
            self._write_about(v["id"])
            return
        if not self.live_path(key):
            raise ValueError("That neighbourhood isn't in your game's save folder right now.")
        row = self.store.live_version(key)
        old = row["name"] if row else (self.store.hood_summary(key)["name"] or key.split("~", 1)[1])
        if row:
            self.store.update_version(row["id"], name=name)
        else:
            self.store.add_version(new_id(), key, name, "Was in your game", state="live")
        if name != old:
            self._history(key, f"Renamed from “{old}” to “{name}”")
