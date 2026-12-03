"""Safe writes, and tidying up after a crash. For the tracker's own files only, never game files."""
import json
import os
import shutil
import threading

# Half-written files and folders end in this while they're being made, so a crash or power cut never
# leaves something that looks finished, and leftovers are easy to recognise as the tracker's own.
TEMP = ".tracker-part"


def write_json(path, obj, **dump_args):
    """Write a JSON file so a crash or power cut leaves the old file or the new one, never half of one."""
    write_bytes(path, json.dumps(obj, **dump_args).encode("utf-8"))


def write_bytes(path, data):
    """Write a file so a crash or power cut leaves the old file or the new one, never half of one."""
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}{TEMP}"   # one per writer (audit SV13); still ends in TEMP
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _drop(path, gone):
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
        gone.append(path)
    except OSError:
        pass


def drive_of(path):
    """The drive a path is really on: junctions and links followed (a Documents or Downloads folder moved to
    another drive with a junction is on that drive), from the nearest folder that exists. "" if unknown."""
    p = os.path.abspath(path)
    while p and not os.path.exists(p):
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    try:
        p = os.path.realpath(p)
    except (OSError, ValueError):
        pass
    if p.startswith("\\\\?\\"):
        p = p[4:]
    return os.path.splitdrive(p)[0].upper()


def same_volume(a, b):
    """Whether two paths are on one drive, so a rename moves between them (audit I-CC2)."""
    return drive_of(a) == drive_of(b)


def tidy_leftovers(data_dir, app_dir):
    """Remove half-written files and work folders a crash or power cut left in the tracker's own folders
    (call at start, before anything else runs). Returns what was removed, for the log."""
    gone = []
    # the data folder, daily copies of tracker.db, old copies being read (SR9), the app
    for folder in (data_dir, os.path.join(data_dir, "backups"), os.path.join(data_dir, "_old copies"), app_dir):
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for n in names:
            if n.endswith(TEMP):
                _drop(os.path.join(folder, n), gone)
    # Updates being got ready (downloaded and unpacked) are only ever needed while the tracker runs.
    _drop(os.path.join(data_dir, "Custom Content Changes", "_incoming"), gone)
    # Mod-list backups being made, and mods being moved into the Mod Archive, end in TEMP too.
    for sub in ("Custom Content Backups", "Custom Content Archive"):
        for dp, dirs, files in os.walk(os.path.join(data_dir, sub)):
            for n in dirs + files:
                if n.endswith(TEMP):
                    _drop(os.path.join(dp, n), gone)
            dirs[:] = [d for d in dirs if not d.endswith(TEMP)]
    # Custom content change sets: a set being made, or a file being copied in, ends in TEMP.
    for dp, dirs, files in os.walk(os.path.join(data_dir, "Custom Content Changes"), topdown=True):
        for n in dirs + files:
            if n.endswith(TEMP):
                _drop(os.path.join(dp, n), gone)
        dirs[:] = [d for d in dirs if not d.endswith(TEMP)]
    # Stored neighborhood versions: a copy cut short is a "<folder>.tracker-part"
    # in the version's own folder, which then has nothing else in it.
    shelves = os.path.join(data_dir, "Neighborhood Versions")
    try:
        vids = [e for e in os.scandir(shelves) if e.is_dir() and not e.name.startswith("_")]
    except OSError:
        vids = []
    for v in vids:
        try:
            inside = os.listdir(v.path)
        except OSError:
            continue
        for n in inside:
            if n.endswith(TEMP):
                _drop(os.path.join(v.path, n), gone)
        try:
            if not os.listdir(v.path):
                os.rmdir(v.path)
        except OSError:
            pass
    return gone
