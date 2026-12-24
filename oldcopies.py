"""Old copies of a neighbourhood, to fill in its history from before the tracker started.

Many players keep copies of their saves: a copied neighbourhood folder, a copied Neighborhoods folder, or a
zip of either. Each copy is a snapshot of the neighbourhood on the day it was made. Read in date order and
compared one after another (the same comparison the tracker makes after each save), they give the History
tab real dates, the Stats charts earlier points and the map's time slider earlier steps.

Read-only: copies are only read. A zipped copy's neighbourhood file and character files are unpacked into a
work folder in the tracker's data folder (removed afterwards); nothing is ever written where the copy is.
"""
import os
import re
import shutil
import tempfile
import time
import zipfile

import safefile
import savebackup
import sims2data

MAX_COPIES = 200          # in one folder (more is almost certainly the wrong folder)
MAX_DEPTH = 6             # how deep inside the chosen folder to look
MAX_ENTRY = 400_000_000   # a single file inside a zip
SKIP_DIRS = {"windows", "program files", "program files (x86)", "$recycle.bin", "appdata", "node_modules", ".git"}


def _code_re(code):
    return re.compile(r"(^|/)" + re.escape(code) + r"_Neighborhood\.package$", re.I)


class Stopped(Exception):
    """The player pressed Stop while old copies were being looked for or read."""


def find_copies(root, code, stop=lambda: False, looked=None):
    """Every copy of neighbourhood `code` (e.g. "E001") in a folder or zip: [{"kind": "folder"|"zip", "path",
    "entry" (zip: the neighbourhood file's path inside it), "date", "label"}], oldest first. A whole drive can take
    minutes: `stop()` is asked before each folder and zip (then Stopped), and `looked(folders, copies)` told about
    three times a second."""
    want, out, folders, told = _code_re(code), [], 0, time.monotonic()

    def from_zip(path):
        try:
            with zipfile.ZipFile(path) as z:
                for i in z.infolist():
                    if want.search(i.filename.replace("\\", "/")) and i.file_size < MAX_ENTRY:
                        out.append({"kind": "zip", "path": path, "entry": i.filename,
                                    "date": time.mktime(i.date_time + (0, 0, -1)), "label": os.path.basename(path)})
        except (OSError, zipfile.BadZipFile, ValueError):
            pass

    if os.path.isfile(root):
        if root.lower().endswith(".zip"):
            from_zip(root)
    else:
        base = os.path.realpath(root).rstrip(os.sep).count(os.sep)
        for dp, dirs, files in os.walk(root):
            if os.path.realpath(dp).count(os.sep) - base >= MAX_DEPTH:
                dirs[:] = []
            dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
            folders += 1
            if stop():
                raise Stopped
            if looked and time.monotonic() - told > 0.3:
                told = time.monotonic()
                looked(folders, len(out))
            for f in files:
                full = os.path.join(dp, f)
                if want.search(f):
                    out.append({"kind": "folder", "path": dp, "entry": f, "date": os.path.getmtime(full),
                                "label": os.path.relpath(dp, root) if dp != root else os.path.basename(dp)})
                elif f.lower().endswith(".zip"):
                    if stop():
                        raise Stopped
                    from_zip(full)
            if len(out) > MAX_COPIES:
                break
    return sorted(out, key=lambda c: c["date"])[:MAX_COPIES]


_NAME_TIME = re.compile(r"(\d{4})(\d{2})(\d{2})[_-]?(\d{2})(\d{2})(\d{2})")


def game_backups(instances, code):
    """The game's own backup save folders that hold neighbourhood `code` (their name says "backup", e.g.
    "TS2UC_backup_20261202_075847"; the tracker keeps them hidden as copies, H2): [{"id", "label", "date",
    "copy"}], newest first. Dated by the time in the folder's name, or else by the neighbourhood file's time."""
    out = []
    for inst in instances:
        name = os.path.basename(os.path.normpath(inst["path"]))
        if "backup" not in name.lower():
            continue
        folder = os.path.join(inst["path"], "Neighborhoods", code)
        entry = code + "_Neighborhood.package"
        try:
            date = os.path.getmtime(os.path.join(folder, entry))
        except OSError:
            continue
        m = _NAME_TIME.search(name)
        if m:
            try:
                date = time.mktime(tuple(int(x) for x in m.groups()) + (0, 0, -1))
            except (OverflowError, ValueError):
                pass
        out.append({"id": inst["id"], "label": name, "date": date,
                    "copy": {"kind": "folder", "path": folder, "entry": entry, "date": date, "label": name}})
    return sorted(out, key=lambda b: -b["date"])


def _forget(prefix):
    """Drop a copy's files from the reader's small cache, so old copies don't keep memory."""
    import dbpf
    with dbpf._open_lock:
        for k in [k for k in dbpf._open if os.path.normcase(k).startswith(os.path.normcase(prefix))]:
            dbpf._open.pop(k, None)
    sims2data.CHARACTERS.forget(prefix)   # who each character file is, remembered by path


def read_copy(copy, work):
    """The neighbourhood as it was in this copy (sims2data.load_neighborhood's result)."""
    if copy["kind"] == "folder":
        try:
            return sims2data.load_neighborhood(copy["path"])
        finally:
            _forget(copy["path"])
    os.makedirs(work, exist_ok=True)
    # Its own work folder each time, so two reads at once never clear each other's files (audit SR9).
    folder = tempfile.mkdtemp(prefix="copy-", suffix=safefile.TEMP, dir=work)
    os.makedirs(os.path.join(folder, "Characters"))
    entry = copy["entry"].replace("\\", "/")
    top = entry.rsplit("/", 1)[0] + "/" if "/" in entry else ""
    try:
        with zipfile.ZipFile(copy["path"]) as z:
            mine = []   # (entry, where it goes): only the files that are read, so only their size counts (SR9)
            for i in z.infolist():
                n = i.filename.replace("\\", "/")
                if not n.startswith(top) or i.file_size > MAX_ENTRY or n.endswith("/") or ":" in n:   # "C:x": another drive
                    continue
                rest = n[len(top):]
                # the neighborhood's own files (main file, attached areas) and its Sims' character files
                if "/" not in rest and rest.lower().endswith(".package"):
                    dest = os.path.join(folder, rest)
                elif rest.lower().startswith("characters/") and rest.count("/") == 1 and rest.lower().endswith(".package"):
                    dest = os.path.join(folder, "Characters", rest.split("/", 1)[1])
                else:
                    continue
                if os.path.commonpath([os.path.realpath(folder), os.path.realpath(dest)]) != os.path.realpath(folder):
                    continue   # never anywhere but the work folder
                mine.append((i, dest))
            # when each lot was last saved, from its date in the zip (the lots themselves aren't unpacked)
            lot_dates = {}
            for i in z.infolist():
                n = i.filename.replace("\\", "/")
                m = re.fullmatch(re.escape(top) + r"Lots/[^/]+_Lot(\d+)\.package", n, re.I)
                if m:
                    try:
                        lot_dates[int(m.group(1))] = time.mktime(i.date_time + (0, 0, -1))
                    except (OverflowError, ValueError):
                        pass
            savebackup.check_space(work, sum(i.file_size for i, _ in mine), "reading an old copy")
            for i, dest in mine:
                with z.open(i) as src, open(dest, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        d = sims2data.load_neighborhood(folder)
        for f in d.get("families") or []:
            if f.get("household") and f.get("lot") in lot_dates:
                f["lot_saved"] = lot_dates[f["lot"]]
        return d
    finally:
        _forget(folder)
        shutil.rmtree(folder, ignore_errors=True)
