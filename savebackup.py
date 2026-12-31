"""Neighbourhood backups: zip copies of a neighbourhood folder, kept in the tracker's own
data folder. Read-only towards the game: files are only ever read from the game's folder.

To restore one, close the game and unzip it into the game's Neighborhoods folder
(the zip holds the neighbourhood's own folder, e.g. "N001")."""
import errno
import filecmp
import hashlib
import json
import os
import re
import shutil
import time
import zipfile

import safefile
from winwords import why

ROOT_NAME = "Neighborhood Backups"


def _newest_change(folder):
    """(latest modification time, file count, total bytes) of everything in the folder."""
    latest, count, size = 0.0, 0, 0
    for dirpath, _, files in os.walk(folder):
        for f in files:
            try:
                st = os.stat(os.path.join(dirpath, f))
            except OSError:
                continue
            latest, count, size = max(latest, st.st_mtime), count + 1, size + st.st_size
    return latest, count, size


_PLAIN = re.compile(r"[A-Za-z0-9_-]*")
SHARED_MARK = "Shared by more than one neighbourhood.txt"


def _old_name(key):
    """The folder name every version before 7.15 used: anything but letters, digits, _ and - became "-", so "1~Ä001"
    and "1~Ö001" (or "1~N 001" and "1~N-001") shared one folder (audit WC1)."""
    return re.sub(r"[^A-Za-z0-9_-]", "-", key)


def folder_name(key):
    """The backup folder's name for a key ("<game folder id>~<neighbourhood folder>", or "shelf~<id>"). A plain
    folder name keeps its old name exactly; any other gets 8 characters of the key's SHA-256 added, so two
    neighbourhoods can never share a folder."""
    if _PLAIN.fullmatch(key.partition("~")[2]):
        return _old_name(key)
    return _old_name(key) + "-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]


def folder_for(data_dir, key):
    """Each neighbourhood (in each game folder) gets its own backup folder."""
    return os.path.join(data_dir, ROOT_NAME, folder_name(key))


def _shared(root, key):
    """The folder this key shared with another neighbourhood before 7.15, if it's still there: read, never cleared out."""
    if folder_name(key) == _old_name(key):
        return None
    old = os.path.join(root, _old_name(key))
    return old if os.path.isfile(os.path.join(old, SHARED_MARK)) else None


def is_shared(folder):
    return os.path.isfile(os.path.join(folder, SHARED_MARK))


def migrate_names(root, keys, log=None):
    """Once, at start: move each pre-7.15 backup folder to its key's new name. A folder more than one known key used
    stays where it is, marked, so every neighbourhood that used it still reads its backups and none of them clears it
    out. Renames inside one folder only (one step each, so nothing is half-moved); never overwrites. Returns the
    number of folders moved."""
    groups = {}
    for k in set(keys):
        groups.setdefault(_old_name(k), set()).add(k)
    moved = 0
    for old, ks in groups.items():
        renamed = [k for k in ks if folder_name(k) != old]
        src = os.path.join(root, old)
        if not renamed or not os.path.isdir(src) or is_shared(src):
            continue
        if len(ks) == 1 and not os.path.exists(os.path.join(root, folder_name(renamed[0]))):
            try:
                os.rename(src, os.path.join(root, folder_name(renamed[0])))
                moved += 1
                if log:
                    log("Backup folder %s renamed to %s (audit WC1)", old, folder_name(renamed[0]))
                continue
            except OSError as e:
                if log:
                    log("Couldn't rename backup folder %s (%s); kept it as a shared folder", old, e)
        try:   # used by more than one neighbourhood (or couldn't be moved): keep it, read by all, cleared by none
            with open(os.path.join(src, SHARED_MARK), "w", encoding="utf-8") as f:
                f.write("Before Sims 2 Tracker 7.15, more than one neighbourhood kept its backups in this folder:\n"
                        + "".join(f"  {k}\n" for k in sorted(ks))
                        + "The tracker still shows them, and never clears this folder out. Delete backups here yourself "
                          "from Versions & backups if you don't need them.\n")
        except OSError as e:
            if log:
                log("Couldn't mark shared backup folder %s: %s", old, e)
    return moved


def backup_path(data_dir, key, name):
    """Where a listed backup is: the neighbourhood's own folder, or a folder it shared before 7.15."""
    own = os.path.join(folder_for(data_dir, key), name)
    if os.path.isfile(own):
        return own
    old = _shared(os.path.join(data_dir, ROOT_NAME), key)
    return os.path.join(old, name) if old and os.path.isfile(os.path.join(old, name)) else own


KEPT_MARK = " (kept)"


# The tracker never fills a drive: anything it writes must leave at least this much free, so
# The Sims 2 can always save (a save that runs out of room can be damaged) and Windows keeps working.
RESERVE = 1_000_000_000


def free_space(path):
    """Free bytes on the drive holding `path` (or its nearest existing parent); None if unknown."""
    p = os.path.abspath(path)
    while p and not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return None


def check_space(path, size, what="that", reserve=RESERVE):
    """Raise ValueError (a friendly message) unless writing `size` bytes at `path` still leaves `reserve` free."""
    free = free_space(path)
    if free is not None and free < size * 1.1 + reserve:
        gb = lambda n: f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{max(1, round(n / 1e6))} MB"
        raise ValueError(f"There isn't enough free disk space for {what}: it needs about {gb(size)} and the drive has "
                         f"{gb(free)} free. The tracker also leaves {gb(reserve)} so The Sims 2 can save. "
                         "Empty the Recycle Bin, or delete backups or versions you "
                         "don't need.")


def is_safety(name):
    """A backup the usual clearing out leaves alone: one made just before another was put back, or one kept because
    something was missing from the backup after it. (Of each of those, the newest SAFETY_KEEP stay: _trim_safety.)"""
    return "(before restoring)" in name or name.endswith(KEPT_MARK + ".zip")


def is_kept(name):
    return name.endswith(KEPT_MARK + ".zip")


NAME_TIME_RE = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}\.\d{2})(?: \((\d+)\))?")


def _made(name, mtime):
    """When a backup was made: the time in its name (a copied-in file keeps it), else the file time."""
    m = NAME_TIME_RE.search(name)
    if m:
        try:
            return time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H.%M")) + int(m.group(2) or 1) - 1
        except (ValueError, OverflowError):
            pass
    return mtime


def list_backups(data_dir, key, own_only=False):
    """Newest first. With own_only, just the neighbourhood's own folder (what clearing out may touch); otherwise also
    a folder it shared with another neighbourhood before 7.15 (those entries have "shared": True)."""
    folders = [folder_for(data_dir, key)]
    shared = None if own_only else _shared(os.path.join(data_dir, ROOT_NAME), key)
    if shared:
        folders.append(shared)
    out, seen = [], set()
    for folder in folders:
        try:
            for e in os.scandir(folder):
                if e.is_file() and e.name.endswith(".zip") and e.name not in seen:
                    seen.add(e.name)
                    st = e.stat()
                    b = {"name": e.name, "size": st.st_size, "made": st.st_mtime, "order": _made(e.name, st.st_mtime)}
                    if folder == shared:
                        b["shared"] = True
                    out.append(b)
        except OSError:
            pass
    return sorted(out, key=lambda b: b["order"], reverse=True)


def _fsync(path):
    """Make sure a file is really on the disk before it replaces anything (power cuts)."""
    with open(path, "rb+") as f:
        os.fsync(f.fileno())


SAFETY_KEEP = 3   # "kept" and "before restoring" backups: the newest 3 of each stay, older ones go to the Recycle Bin
KEEP_DEFAULT = "auto"   # (7.56: was 1, so a problem noticed after the next play had no good backup left)


def keep_backups(backups, keep=KEEP_DEFAULT):
    """Which of a neighbourhood's usual backups to keep (newest first, each with "made").
    "auto": the newest 3, and the newest one in each of the 4 weeks before those, like the tracker's own data copies
    (damage often shows straight away, but a lost lot or a broken family may only be noticed weeks later): at most 7.
    A number: that many of the newest."""
    if keep != "auto":
        try:
            n = max(1, int(keep))
        except (TypeError, ValueError):
            n = 3
        return list(backups[:n])
    out, weeks = list(backups[:3]), {}
    if backups:
        newest = backups[0]["made"]
        for b in backups[3:]:   # by calendar week, so a week's backup stays once that week is over (not counted
            if newest - b["made"] <= 35 * 86400:   # back from the newest, which moved every time)
                weeks.setdefault(int(b["made"] // (7 * 86400)), b)
    return out + list(weeks.values())[:4]


def _trim_safety(data_dir, key, spare=()):
    from hoodversions import recycle
    dest = folder_for(data_dir, key)
    if is_shared(dest):   # another neighbourhood's backups are in here too (before 7.15): never cleared out
        return
    for kind in (is_kept, lambda n: "(before restoring)" in n):
        extra = [b for b in list_backups(data_dir, key, own_only=True) if kind(b["name"])][SAFETY_KEEP:]
        for b in extra:
            if b["name"] in spare:
                continue
            try:
                recycle(os.path.join(dest, b["name"]))
            except Exception:  # noqa: BLE001 - tidying never stops a backup
                pass


def percent(done, total):
    """How far a backup has got, 0-99 while it's being made (100 only once it's done and checked): the total was
    measured first, so a file the game grows meanwhile mustn't take it past the end. Part 8, P12."""
    if not total:
        return 0
    return max(0, min(99, int(done * 100 / total)))


def make_backup(hood_path, data_dir, key, hood_name, keep=KEEP_DEFAULT, check=None, progress=None, should_stop=None, spare=()):
    """Zip the neighbourhood folder. Returns the backup's file name. Raises ValueError with a
    friendly message if it can't be done (e.g. the game saved while copying).

    check(previous_zip_path) -> a reason, or None: asked before older backups are cleared out.
    If the new backup has lost something the one before it had (Sims, households), that one is
    kept, renamed with "(kept)", so a save that went wrong can't push out the last good copy.

    spare: names of backups that aren't cleared out, whatever `keep` says.

    progress(bytes done, bytes in all) is called after each file is read into the zip (only read: the save's files
    are opened shared and never written)."""
    before, count, size = _newest_change(hood_path)
    if not count:
        raise ValueError("That neighbourhood folder is empty.")
    dest = folder_for(data_dir, key)
    os.makedirs(dest, exist_ok=True)
    for e in os.scandir(dest):   # half-made copies left by a crash or power cut
        if e.name.endswith(".zip.part"):
            try:
                os.remove(e.path)
            except OSError:
                pass
    check_space(dest, size, "a backup")
    safe = re.sub(r'[<>:"/\\|?*]', "", hood_name).strip() or "Neighborhood"
    stem = f"{safe} {time.strftime('%Y-%m-%d %H.%M')}"
    # Two backups in the same minute: number them so each new one sorts after every earlier one,
    # including any renamed "(kept)" or "(before restoring)".
    same = [f[len(stem):] for f in os.listdir(dest) if f.startswith(stem) and f.endswith(".zip")]
    if same:
        n = 1 + max(int(m.group(1)) if (m := re.match(r" \((\d+)\)", x)) else 1 for x in same)
        name = f"{stem} ({n}).zip"
    else:
        name = stem + ".zip"
    final, tmp = os.path.join(dest, name), os.path.join(dest, name + ".part")
    top = os.path.basename(os.path.normpath(hood_path))
    try:
        done = 0
        # Level 1: about 2.5x quicker than level 6 for ~12% more space (game files are partly compressed already).
        with open(tmp, "wb") as fh:
            with zipfile.ZipFile(fh, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
                for dirpath, _, files in os.walk(hood_path):
                    for f in files:
                        full = os.path.join(dirpath, f)
                        try:
                            # read shared, so the game can still delete or rename the file meanwhile (audit 7.56:
                            # zipfile's own open didn't allow that, with "Back up anyway" while the game runs)
                            info = zipfile.ZipInfo.from_file(full, os.path.join(top, os.path.relpath(full, hood_path)), strict_timestamps=False)   # (2361: a date from before 1980 becomes 1980)
                            info.compress_type = zipfile.ZIP_DEFLATED
                            info.compress_level = 1
                            with safefile.open_shared(full) as src, z.open(info, "w", force_zip64=info.file_size > 1 << 30) as dst:
                                shutil.copyfileobj(src, dst, 1 << 20)
                            done += info.file_size
                        except OSError as e:
                            if isinstance(e, FileNotFoundError) or getattr(e, "winerror", None) in (2, 3):
                                raise ValueError("The game changed its files while the backup was being made. It will try again.") from None
                            raise
                        if progress:
                            progress(done, size)
                        if should_stop and should_stop():
                            raise ValueError("The Sims 2 started, so the backup stopped. It will be made after you play.")
            fh.flush()
            os.fsync(fh.fileno())   # on the disk before it replaces or clears out anything
        after, _, _ = _newest_change(hood_path)
        if after != before:
            raise ValueError("The game saved while the backup was being made. It will try again.")
        with zipfile.ZipFile(tmp) as z:   # make sure the copy reads back
            bad = z.testzip()
        if bad:
            raise ValueError("The backup didn't check out, so it wasn't kept.")
        os.replace(tmp, final)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    # Only the usual backups are cleared out; one made just before a restore stays until you delete it.
    usual = [b for b in list_backups(data_dir, key, own_only=True) if not is_safety(b["name"])]
    kept_names = {b["name"] for b in keep_backups(usual, keep)}
    doomed = [b for b in usual if b["name"] not in kept_names and b["name"] != name and b["name"] not in spare]   # never the one just made
    if is_shared(dest):   # another neighbourhood's backups are in here too (before 7.15): never cleared out
        doomed = []
    if doomed and check and len(usual) > 1 and usual[0]["name"] == name and usual[1] in doomed:
        prev = usual[1]   # the previous backup, about to go (keeping only the newest): kept if something has gone
        reason = None
        try:
            reason = check(os.path.join(dest, prev["name"]))
        except Exception as e:  # noqa: BLE001 - a check that can't run never stops the backup...
            reason = "a comparison that couldn't be made"   # ...but then the older backup is kept, just in case
            import logging
            logging.getLogger("tracker").warning("Backup check for %s couldn't run (%s); kept the older backup", key, e)
        if reason:
            stem = prev["name"][:-4]
            try:
                os.replace(os.path.join(dest, prev["name"]), os.path.join(dest, stem + KEPT_MARK + ".zip"))
                doomed = [b for b in doomed if b["name"] != prev["name"]]
            except OSError:
                doomed = []   # couldn't mark it: clear nothing this time
    from hoodversions import recycle
    for old in doomed:
        p = os.path.join(dest, old["name"])
        try:
            recycle(p, warn=False)   # (7.56: to the Recycle Bin, not deleted for good; never a Windows question)
        except Exception:  # noqa: BLE001 - it couldn't go to the Bin: deleted, as before, so backups don't pile up
            try:
                os.remove(p)
            except OSError:
                pass
    _trim_safety(data_dir, key, spare)
    return name


# ---------- a second copy somewhere else (another drive, OneDrive, a USB stick) ----------
COPY_NAME = "Sims 2 Tracker Backups"


def copy_folder_for(copy_root, key):
    return os.path.join(copy_root, COPY_NAME, folder_name(key))


COPIED = "second copies.json"   # in a neighbourhood's own backup folder: {name: bytes} of the copies this tracker made


class NoRoom(OSError):
    """The second folder's drive is too full for a copy (2392: it was said to be unplugged)."""


def no_room(e):
    return isinstance(e, NoRoom) or e.errno == errno.ENOSPC or getattr(e, "winerror", None) in (39, 112)


def _copied(own):
    try:
        got = json.loads(safefile.read_shared(os.path.join(own, COPIED)).decode("utf-8"))
        return {str(k): v for k, v in got.items() if isinstance(v, int)} if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def own_copies(dest, own):
    """(2359) The backups in a second folder that this tracker put there, by name. Two PCs can share that folder, and
    one kept clearing out the other's: only a copy noted as it was made counts, or one with the name and the bytes of a
    backup still kept here (made before copies were noted; read once, then noted). Any other may be the only copy another PC has."""
    noted, out = _copied(own), {}
    for e in os.scandir(dest):
        if e.is_file() and e.name.endswith(".zip"):
            st = e.stat()
            try:
                mine = noted.get(e.name) == st.st_size or filecmp.cmp(e.path, os.path.join(own, e.name), shallow=False)
            except OSError:
                mine = False
            if mine:
                out[e.name] = {"name": e.name, "path": e.path, "made": st.st_mtime, "size": st.st_size}
    return out


def note_copies(copy_root, key, own):
    """(2359) Before a backup is made: copies from before they were noted are matched with the backups here while those
    are still here. Clearing out the older ones first left one copy in the second folder for good."""
    dest = copy_folder_for(copy_root, key)
    if os.path.isdir(dest) and os.path.isdir(own) and not os.path.exists(os.path.join(own, COPIED)):
        safefile.write_json(os.path.join(own, COPIED), {n: b["size"] for n, b in own_copies(dest, own).items()})


def _copies_of_kept(mine, own):
    """(2394) The copies of backups kept here because something went missing after them ("(kept)" here, the old name in the
    second folder). They stay as long as the one here does."""
    kept = {}
    for e in os.scandir(own):
        if e.is_file() and is_kept(e.name):
            kept[e.name[:-len(KEPT_MARK + ".zip")]] = e.stat().st_size
    return {n for n, b in mine.items() if kept.get(n[:-4], kept.get(re.sub(r" \(\d+\)$", "", n[:-4]))) == b["size"]}


def move_copies(copy_root, old, new, own):
    """A neighbourhood's second copies follow it to its new name; another PC's stay where that PC looks for them.
    `own`: its own backup folder, already moved."""
    a, b = copy_folder_for(copy_root, old), copy_folder_for(copy_root, new)
    if not os.path.isdir(a):
        return
    mine = own_copies(a, own)
    if not os.path.exists(b) and all(e.name in mine for e in os.scandir(a) if e.name.endswith(".zip")):
        os.rename(a, b)
        return
    for name in mine:
        os.makedirs(b, exist_ok=True)
        if not os.path.exists(os.path.join(b, name)):
            os.rename(os.path.join(a, name), os.path.join(b, name))


def copy_out(zip_path, copy_root, key, keep=KEEP_DEFAULT):
    """Copy a finished backup into the second folder and keep only the newest `keep` of this tracker's own there."""
    dest = copy_folder_for(copy_root, key)
    os.makedirs(dest, exist_ok=True)
    # Their other drive (USB stick, OneDrive...) gets a smaller margin, but is never filled up.
    free = free_space(dest)
    if free is not None and free < os.path.getsize(zip_path) + 300_000_000:
        raise NoRoom("not enough free space on that drive")
    for e in os.scandir(dest):   # half-made copies left by a crash or a drive pulled out (audit S7)
        if e.name.endswith(".zip.part"):
            try:
                os.remove(e.path)
            except OSError:
                pass
    own, name, n = os.path.dirname(zip_path), os.path.basename(zip_path), 1
    # (2359) one of that name is another PC's, made in the same minute, unless its bytes are the same: never written over
    while os.path.exists(final := os.path.join(dest, name)) and not filecmp.cmp(final, zip_path, shallow=False):
        n += 1
        name = f"{os.path.basename(zip_path)[:-4]} ({n}).zip"
    tmp = final + ".part"
    try:
        if not os.path.exists(final):
            shutil.copyfile(zip_path, tmp)
            _fsync(tmp)
            os.replace(tmp, final)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    mine = own_copies(dest, own)
    noted = {k: v for k, v in {**_copied(own), **{k: b["size"] for k, b in mine.items()}}.items() if k != name}
    safefile.write_json(os.path.join(own, COPIED), dict([*noted.items(), (name, os.path.getsize(final))][-500:]))
    mine = own_copies(dest, own)
    spared = _copies_of_kept(mine, own)
    zips = sorted((b for b in mine.values() if not is_safety(b["name"]) and b["name"] not in spared), key=lambda b: b["made"], reverse=True)
    kept_names = {b["name"] for b in keep_backups(zips, keep)}
    # (deleted, not recycled: a USB stick has no Recycle Bin, and Windows would ask; the main copies are recycled)
    for old in ([] if is_shared(dest) else [b for b in zips if b["name"] not in kept_names]):
        try:
            os.remove(old["path"])
        except OSError:
            pass


# ---------- compare a backup with the neighborhood as it is now ----------
def read_backup(zip_path, work_dir):
    """Read the Sims and households in a backup (only the tracker's own copy is unpacked,
    into its own folder, and removed again). Returns sims2data.load_neighborhood's result."""
    import sims2data
    tmp = os.path.join(work_dir, "_checking-backup")
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = z.namelist()
            # the neighbourhood's own folder, from its _Neighborhood.package (not just the first entry, which may be
            # a readme or a folder another tool added)
            hood = next((n for n in names if n.count("/") == 1 and n.lower().endswith("_neighborhood.package")), "")
            top = hood.split("/")[0]
            want = [n for n in names if n.count("/") == 1 and n.lower().endswith("_neighborhood.package")
                    or n.startswith(top + "/Characters/") and n.endswith(".package") and n.count("/") == 2]
            if not any(n.lower().endswith("_neighborhood.package") for n in want):
                raise ValueError("That backup doesn't look like a neighbourhood.")
            for n in want:
                if ".." in n.split("/") or ":" in n or n.startswith("/"):
                    raise ValueError("That backup doesn't look right.")
                z.extract(n, tmp)
        folder = os.path.join(tmp, top)
    except Exception as e:  # noqa: BLE001 - the callers catch ValueError and zipfile.BadZipFile only
        import hoodversions
        sims2data.CHARACTERS.forget(tmp)
        shutil.rmtree(tmp, ignore_errors=True)
        if hoodversions.zip_damage(e):
            raise ValueError("That backup file is damaged.") from None
        raise
    try:
        return sims2data.load_neighborhood(folder, with_faces=False)
    finally:
        sims2data.CHARACTERS.forget(tmp)
        shutil.rmtree(tmp, ignore_errors=True)


CHECK_EVERY = 7 * 86400   # (Phase 7) each neighbourhood's newest backup is opened to prove it restores, about weekly


def restore_check(zip_path, work_root):
    """(Phase 7) Proves a backup restores: it's unpacked the way Restore unpacks one, into a scratch folder of the
    tracker's own, and its neighbourhood is read. Nothing of the game's is touched, and the folder goes afterwards.

    Returns (True, ""), (False, what's wrong in plain words) or (None, why it couldn't be checked now), as when
    there isn't room on the drive: that says nothing about the backup, so it's tried again later."""
    import hoodversions
    import sims2data
    try:
        with zipfile.ZipFile(zip_path) as z:
            tops = {n.replace("\\", "/").split("/")[0] for n in z.namelist()}
            size = sum(i.file_size for i in z.infolist())
    except FileNotFoundError:
        return None, "the backup isn't there any more"
    except Exception as e:  # noqa: BLE001 - only damage counts against the backup
        if isinstance(e, zipfile.BadZipFile) or hoodversions.zip_damage(e):
            return False, "the file is damaged"
        return None, "it couldn't be opened just now"
    if len(tops) != 1:
        return False, "it doesn't hold one neighbourhood folder"
    work = os.path.join(work_root, "_restore-check")
    try:
        check_space(work_root, size, "checking a backup")
    except ValueError as e:
        return None, str(e)
    shutil.rmtree(work, ignore_errors=True)
    try:
        os.makedirs(work)
        dst = os.path.join(work, tops.pop())
        try:
            hoodversions.extract_backup(zip_path, dst)
        except ValueError as e:   # damaged, or not a neighbourhood: Restore would refuse it the same way
            said = str(e)
            if "free disk space" in said:
                return None, said
            if said == hoodversions.DAMAGED_BACKUP:
                return False, "the file is damaged"
            return False, "Restore would refuse it (" + said.rstrip(".") + ")"
        except zipfile.BadZipFile:
            return False, "the file is damaged"
        try:
            got = sims2data.load_neighborhood(dst, with_faces=False)
        except Exception:  # noqa: BLE001 - a neighbourhood the reader can't read wouldn't restore well either
            import logging
            logging.getLogger("tracker").warning("Backup check: %s couldn't be read", zip_path, exc_info=True)
            return False, "its neighbourhood couldn't be read"
        if not got.get("sims"):
            return False, "no Sims could be read from it"
        return True, ""
    except OSError as e:
        return None, f"Windows couldn't unpack it just now ({why(e)})"
    finally:
        sims2data.CHARACTERS.forget(work)
        shutil.rmtree(work, ignore_errors=True)


def with_files(hood_path):
    """The Sims (as ids) who have a character file in a neighbourhood folder; None when that can't be told."""
    import sims2data
    out = set()
    if not hood_path or not os.path.isdir(hood_path):
        return None
    try:
        files = [e.path for e in os.scandir(os.path.join(hood_path, "Characters")) if e.name.lower().endswith(".package")]
    except OSError:
        return out
    for f in files:
        try:
            guid = sims2data.CHARACTERS.who(f)[0]
        except Exception:  # noqa: BLE001 - one that can't be read isn't one that has gone
            return None
        if guid is not None:
            out.add("%08x" % guid)
    return out


def compare(old, now_sims, now_fams, files=None):
    """What's different between a backup (`old`) and the neighbourhood now. Looks for signs of
    damage: Sims or households that disappeared and family links that broke.
    files (2371): the Sims who have a character file now (with_files), or None when that can't be told: one who had a
    name in the backup, which is read from that file, and has none now can't be loaded by the game."""
    name = lambda s: f"{s['first']} {s['last']}".strip()
    now = {s["guid"]: s for s in now_sims}
    then = {s["guid"]: s for s in old["sims"] if name(s)}
    alive_now = lambda g: g in now and not now[g].get("gone")
    missing, died, no_file = [], [], []
    for g, s in then.items():
        if s["dead"]:
            continue
        if not alive_now(g):
            missing.append({"name": name(s), "household": s["household"], "age": s["age"]})
        elif now[g]["dead"]:
            died.append({"name": name(s), "guid": g})
        elif files is not None and g not in files:
            no_file.append({"name": name(s), "household": s["household"], "age": s["age"]})
    fams_now = {f["id"] for f in now_fams}
    lost_fams = [f["name"] or "A household" for f in old["families"]
                 if f["household"] and f["members"] and f["id"] not in fams_now
                 and any(alive_now(m) for m in f["members"] if m in then and not then[m]["dead"])]
    links = []
    kinds = {"parents": "parent", "spouses": "spouse", "children": "child"}
    for g, s in then.items():
        if not alive_now(g):
            continue
        for k, word in kinds.items():
            for o in s["tree"].get(k, []):
                if o in then and alive_now(o) and o not in (now[g].get("tree") or {}).get(k, []):
                    links.append({"a": g, "b": o, "kind": word})
    new = sum(1 for g, s in now.items() if g not in then and not s.get("gone") and (s.get("first") or s.get("last")))
    return {"missing": missing, "no_file": no_file, "died": died, "lost_households": lost_fams, "links": links[:200], "new": new,
            "then": {"sims": sum(1 for s in then.values() if not s["dead"]),
                     "households": sum(1 for f in old["families"] if f["household"] and f["members"])},
            "now": {"sims": sum(1 for s in now.values() if not s.get("gone") and not s["dead"] and (s.get("first") or s.get("last"))),
                    "households": sum(1 for f in now_fams if f["household"] and f["members"])}}
