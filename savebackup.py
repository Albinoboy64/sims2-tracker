"""Neighborhood backups: zip copies of a neighborhood folder, kept in the tracker's own
data folder. Read-only towards the game: files are only ever read from the game's folder.

To restore one, close the game and unzip it into the game's Neighborhoods folder
(the zip holds the neighborhood's own folder, e.g. "N001")."""
import os
import re
import shutil
import time
import zipfile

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


def folder_for(data_dir, key):
    """Each neighborhood (in each game folder) gets its own backup folder."""
    return os.path.join(data_dir, ROOT_NAME, re.sub(r"[^A-Za-z0-9_-]", "-", key))


def list_backups(data_dir, key):
    folder = folder_for(data_dir, key)
    out = []
    try:
        for e in os.scandir(folder):
            if e.is_file() and e.name.endswith(".zip"):
                st = e.stat()
                out.append({"name": e.name, "size": st.st_size, "made": st.st_mtime})
    except OSError:
        pass
    return sorted(out, key=lambda b: b["made"], reverse=True)


def make_backup(hood_path, data_dir, key, hood_name, keep=3):
    """Zip the neighborhood folder. Returns the backup's file name. Raises ValueError with a
    friendly message if it can't be done (e.g. the game saved while copying)."""
    before, count, size = _newest_change(hood_path)
    if not count:
        raise ValueError("That neighborhood folder is empty.")
    dest = folder_for(data_dir, key)
    os.makedirs(dest, exist_ok=True)
    for e in os.scandir(dest):   # half-made copies left by a crash or power cut
        if e.name.endswith(".zip.part"):
            try:
                os.remove(e.path)
            except OSError:
                pass
    if shutil.disk_usage(dest).free < size * 1.2 + 200_000_000:
        raise ValueError("There isn't enough free disk space for a backup.")
    safe = re.sub(r'[<>:"/\\|?*]', "", hood_name).strip() or "Neighborhood"
    name = f"{safe} {time.strftime('%Y-%m-%d %H.%M')}.zip"
    n = 2
    while os.path.exists(os.path.join(dest, name)):   # two backups in the same minute
        name = f"{safe} {time.strftime('%Y-%m-%d %H.%M')} ({n}).zip"
        n += 1
    final, tmp = os.path.join(dest, name), os.path.join(dest, name + ".part")
    top = os.path.basename(os.path.normpath(hood_path))
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for dirpath, _, files in os.walk(hood_path):
                for f in files:
                    full = os.path.join(dirpath, f)
                    try:
                        z.write(full, os.path.join(top, os.path.relpath(full, hood_path)))
                    except FileNotFoundError:
                        raise ValueError("The game changed its files while the backup was being made. It will try again.") from None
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
    for old in list_backups(data_dir, key)[max(1, keep):]:
        try:
            os.remove(os.path.join(dest, old["name"]))
        except OSError:
            pass
    return name
