r"""What the tracker keeps on the disk, and the weekly clear-out of what nothing needs any more (stage 10).

- sizes(): every file and folder in the data folder (and the tracker's own program folders beside it) under one heading
  each, for Versions & backups' list of what's using space. Anything unknown is counted under "other", so the list
  always adds up to the whole folder.
- weekly(): things the player deleted in Studio, the kept copies of undone made items, and pictures no database names
  any more go to the Recycle Bin once they've been seen like that for KEEP_DAYS. <data>\upkeep.json remembers when each
  was first seen, so nothing goes sooner whatever its file's own date says. Where the drive has no Recycle Bin they
  stay until the player clears them (802).
- thin_stats(): age bars no turn is worked out from come out of old statistics rows (the charts' figures stay)."""
import bisect
import json
import logging
import os
import re
import shutil
import sqlite3
import time

import safefile

log = logging.getLogger("tracker")

KEEP_DAYS = 30
MOST_BETWEEN = 14        # days counted between two clear-outs at most: a PC clock set wrong for a while doesn't make things old (822)
STATS_DAYS = 60          # statistics rows newer than this are left whole (a join of moved saves can be undone for 14 days)
LEDGER = "upkeep.json"
CLEARING = "_clearing"   # what's on its way to the Recycle Bin, moved here first so it goes as one folder

# The heading each part of the data folder goes under: the first pattern that fits its name.
HEADINGS = (("backups", r"Neighborhood Backups"), ("versions", r"Neighborhood Versions"), ("daily", r"backups"),
            ("db", r"tracker\.db(-wal|-shm)?"), ("damaged", r"tracker-damaged-.*\.db"), ("pictures", r"pictures"),
            ("aside", r"Custom Content Changes"), ("archive", r"Custom Content (Archive|Backups)"),
            ("mods", r"Game Mods|Game Mod Backups"), ("window", r"window"), ("logs", r"(tracker|launcher)\.log(\.\d+)?"),
            ("working", r"face3d_.*|face_(rig|shapes)\.json|game_index\.bin|parts_index\.json|genetics_catalog\.json|studio_lot_tables\.json"
                        r"|cc-checks|ccdeps_parts\.json|(ccscan|ccdeep|sha256)_cache-\d+\.json|_old copies|" + CLEARING))
_HEADINGS = tuple((k, re.compile(p, re.I)) for k, p in HEADINGS)
UNDONE = re.compile(r"studio/games/[^/]+/made/undone")
ID = re.compile(r"[0-9a-f]{16}")


def size_of(path):
    """Bytes in a file or a whole folder (what can't be read counts as nothing)."""
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
    except OSError:
        return 0
    total = 0
    for folder, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(folder, f))
            except OSError:
                pass
    return total


def _entries(folder):
    try:
        return sorted(os.listdir(folder))
    except OSError:
        return []


def sizes(data_dir, app_dir=None):
    """{heading: bytes} for the whole data folder. Studio's folder is split into "removed" (deleted there), "undone"
    (made items taken out of the game), "models" and "studio" (everything else). With app_dir (a downloaded copy's app
    folder): "previous" (the version before) and "program" too."""
    out = {k: 0 for k in [k for k, _ in HEADINGS] + ["studio", "models", "removed", "undone", "other"]}

    def add(key, path):
        out[key] = out.get(key, 0) + size_of(path)
    for name in _entries(data_dir):
        path = os.path.join(data_dir, name)
        if name.lower() == "studio":
            for sub in _entries(path):
                add({"models": "models", "removed": "removed"}.get(sub, "studio"), os.path.join(path, sub))
            gone = sum(size_of(os.path.join(data_dir, *rel.split("/"))) for rel in undone_folders(data_dir))
            out["undone"], out["studio"] = gone, max(0, out.get("studio", 0) - gone)
            continue
        add(next((k for k, p in _HEADINGS if p.fullmatch(name)), "other"), path)
    if app_dir:
        root = os.path.dirname(app_dir)
        out["previous"] = size_of(os.path.join(root, "app.previous"))
        out["program"] = size_of(app_dir) + size_of(os.path.join(root, "runtime"))
    return out


# ---------------------------------------------------------------- what can go
def undone_folders(data_dir):
    """The folders holding the kept copies of undone made items, one a game folder (relative, with /)."""
    return [f"studio/games/{g}/made/undone" for g in _entries(os.path.join(data_dir, "studio", "games"))
            if os.path.isdir(os.path.join(data_dir, "studio", "games", g, "made", "undone"))]


def undone(data_dir):
    """Each undone item's kept copy (its own folder, named by when it was undone)."""
    return [f"{rel}/{n}" for rel in undone_folders(data_dir) for n in _entries(os.path.join(data_dir, *rel.split("/")))]


def removed(data_dir):
    """Each thing deleted in Studio: scenes, lots and drafts as files, videos and music videos as folders."""
    out = []
    for n in _entries(os.path.join(data_dir, "studio", "removed")):
        if n in ("musicvideos", "edits"):
            out += [f"studio/removed/{n}/{v}" for v in _entries(os.path.join(data_dir, "studio", "removed", n)) if ID.fullmatch(v)]
        else:
            out.append(f"studio/removed/{n}")
    return out


def _names_in(conn):
    """Every picture a database names ({"<sha>.jpg"})."""
    out = set()
    for table, cols in (("pictures", ("img_ref", "thumb_ref")), ("face_stages", ("img_ref",))):
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        for c in cols:
            if c in have:
                out.update(r[0] for r in conn.execute(f"SELECT {c} FROM {table} WHERE {c} IS NOT NULL"))
    return out


def loose_pictures(store, data_dir):
    """The pictures neither the tracker's database nor any copy of it kept here names, or None when that can't be told
    (a copy that can't be read may be the one a picture is still wanted for)."""
    with store.lock:
        used = _names_in(store.conn)
    for folder in (data_dir, os.path.join(data_dir, "backups")):
        for n in _entries(folder):
            path = os.path.join(folder, n)
            if not n.lower().endswith(".db") or os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(store.path)):
                continue
            try:
                conn = sqlite3.connect("file:" + os.path.abspath(path).replace("\\", "/").replace("%", "%25").replace("#", "%23").replace("?", "%3f")
                                       + "?mode=ro&immutable=1", uri=True)
                try:
                    used |= _names_in(conn)
                finally:
                    conn.close()
            except sqlite3.Error as e:
                if "damaged" in n:   # (kept only for a look; the good copies are what's gone back to)
                    continue
                log.warning("Pictures nothing uses were left this week: %s couldn't be read (%s)", n, e)
                return None
    out = []
    for sub in _entries(store.pics.folder):
        if re.fullmatch(r"[0-9a-f]{2}", sub):
            out += [n for n in _entries(os.path.join(store.pics.folder, sub)) if re.fullmatch(r"[0-9a-f]{64}\.jpg", n) and n not in used]
    return out


# ---------------------------------------------------------------- clearing
def _bin(path):
    """To the Recycle Bin, or a ValueError: never deleted for good instead (802)."""
    import hoodversions
    if size_of(path) > hoodversions.bin_room(path):
        raise ValueError("it's more than this drive's Recycle Bin takes")
    hoodversions.recycle(path, warn=False)


def delete(path):
    """For good: only for the Clear buttons, where the player was told so first."""
    if os.path.isdir(path):
        shutil.rmtree(path)
    else:
        os.remove(path)


def clear(data_dir, rels, recycle=_bin, pics=None):
    """Send these (relative to the data folder, with /) to the Recycle Bin as one folder. (how many went, how many
    couldn't: open in another program, or refused by the Bin; those are back where they were)."""
    if not rels:
        return 0, 0
    top = os.path.join(data_dir, CLEARING)
    folder = os.path.join(top, time.strftime("Cleared %Y-%m-%d %H.%M.%S"))
    moved, failed = [], 0
    for rel in rels:
        src, dest = os.path.join(data_dir, *rel.split("/")), os.path.join(folder, *rel.split("/"))
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if rel.startswith("pictures/") and pics is not None:
                if not pics.take(rel.rsplit("/", 1)[1], dest):
                    continue   # (stored again since it was found: wanted after all)
            else:
                os.rename(src, dest)
            moved.append(rel)
        except FileNotFoundError:
            continue
        except OSError as e:
            failed += 1
            log.info("Couldn't clear %s: %s", rel, e)
    _empty(top, recycle)
    back = sum(1 for rel in moved if os.path.exists(os.path.join(data_dir, *rel.split("/"))))
    return len(moved) - back, failed + back


def back_in_studio(studio, name):
    """(823) Something deleted in Studio was put back (its name in the "removed" folder): deleted again, its month starts afresh."""
    path = os.path.join(os.path.dirname(studio), LEDGER)
    try:
        with open(path, encoding="utf-8") as f:
            kept = json.load(f)
        if kept["seen"].pop("studio/removed/" + name, None) is not None:
            safefile.write_json(path, kept)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass   # (nothing noted yet, or it can't be read: the next clear-out starts its own)


def _put_back(folder, data_dir):
    """What the Recycle Bin wouldn't take goes back where it was, so Undo and Put it back still find it. Something new in its
    place stays, and the old one waits here for the next time."""
    for here, dirs, files in os.walk(folder):
        there = os.path.join(data_dir, os.path.relpath(here, folder))
        os.makedirs(there, exist_ok=True)
        for n in list(dirs):   # (a whole folder at once where nothing has taken its place)
            if not os.path.exists(os.path.join(there, n)):
                os.rename(os.path.join(here, n), os.path.join(there, n))
                dirs.remove(n)
        for n in files:
            if not os.path.exists(os.path.join(there, n)):
                os.rename(os.path.join(here, n), os.path.join(there, n))
    if not any(files for _, _, files in os.walk(folder)):
        shutil.rmtree(folder, ignore_errors=True)


def _empty(top, recycle):
    """What's in the clearing folder goes to the Recycle Bin, or back where it was if that can't be."""
    for n in _entries(top):
        path = os.path.join(top, n)
        try:
            if any(files for _, _, files in os.walk(path)):
                recycle(path)
            else:
                shutil.rmtree(path, ignore_errors=True)
        except (OSError, ValueError) as e:
            log.warning("Couldn't move %s to the Recycle Bin, so it's put back: %s", path, e)
            try:
                _put_back(path, os.path.dirname(top))
            except OSError as e2:
                log.warning("Couldn't put all of %s back: %s", path, e2)
    try:
        os.rmdir(top)
    except OSError:
        pass


def weekly(store, data_dir, now=None, recycle=_bin):
    """The weekly clear-out. {"deleted", "undone", "pictures": how many of each went}."""
    now = time.time() if now is None else now
    if recycle is _bin:
        import hoodversions
        if not hoodversions.bin_room(data_dir):   # (no Recycle Bin here: everything stays until the player clears it)
            return {"deleted": 0, "undone": 0, "pictures": 0}
    path = os.path.join(data_dir, LEDGER)
    try:
        with open(path, encoding="utf-8") as f:
            kept = json.load(f)
        ran, seen = kept.get("ran"), {k: float(v) for k, v in kept["seen"].items()}
        gap = now - ran if isinstance(ran, (int, float)) else 0
        skew = min(gap, 0) + max(gap - MOST_BETWEEN * 86400, 0)
        aged = {k: v + skew for k, v in seen.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        seen, aged = {}, {}
    loose = loose_pictures(store, data_dir)
    kinds = {"deleted": removed(data_dir), "undone": undone(data_dir), "pictures": [f"pictures/{n[:2]}/{n}" for n in loose or []]}
    if loose is None:   # (not known this week: those seen before keep their dates)
        kinds["pictures"] = [k for k in seen if k.startswith("pictures/")]
    first = {rel: min(aged.get(rel, now), now) for rels in kinds.values() for rel in rels}
    old_of, due = {}, []
    for kind, rels in kinds.items():
        old = [r for r in rels if now - first[r] >= KEEP_DAYS * 86400 and not (kind == "pictures" and loose is None)]
        old_of[kind] = old
        due += old
    _empty(os.path.join(data_dir, CLEARING), recycle)
    if due:
        moved, failed = clear(data_dir, due, recycle, store.pics)
    out = {kind: sum(1 for r in old if not os.path.exists(os.path.join(data_dir, *r.split("/")))) for kind, old in old_of.items()}
    if due:
        log.info("Cleared out to the Recycle Bin: %d things deleted in Studio, %d undone made items and %d pictures nothing uses (%d moved, %d left)",
                 out["deleted"], out["undone"], out["pictures"], moved, failed)
        first = {r: t for r, t in first.items() if os.path.exists(os.path.join(data_dir, *r.split("/")))}
    if first or seen:
        try:
            safefile.write_json(path, {"seen": first, "ran": now})
        except OSError as e:
            log.warning("Couldn't note what's waiting to be cleared: %s", e)
    return out


# ---------------------------------------------------------------- statistics
AGE_KEYS = ("ages", "elder_bars")


def thin_stats(store, now=None):
    """(audit item 23) The age bars in each save's statistics row are about three quarters of it, and only the rows next
    to a household's lot save are ever used (db.Store._rotation takes the last save before a turn and the first at its end).
    The others' come out once they're STATS_DAYS old; every figure the charts draw stays. Kept whole: everything up to the
    tracker's first reading and the one after (days played before it, and who had grown up), and a neighbourhood where a
    community-time mod had Sims out, whose turns look further back. How many rows were made smaller."""
    now = time.time() if now is None else now
    done = 0
    with store.lock:
        hoods = [r["hood"] for r in store.conn.execute("SELECT DISTINCT hood FROM stats") if not r["hood"].startswith(("was~", "moved~"))]
    for hood in hoods:
        start = store.tracking_start(hood)
        with store.lock:
            rows = store.conn.execute("SELECT stamp, instr(data, '\"away\": ') AS away FROM stats WHERE hood=? AND instr(data, '\"ages\": ') > 0 ORDER BY stamp",
                                      (hood,)).fetchall()
            plays = [r["stamp"] for r in store.conn.execute("SELECT stamp FROM plays WHERE hood=?", (hood,))]
        if start is None or any(r["away"] for r in rows):
            continue
        stamps = [r["stamp"] for r in rows]
        first = bisect.bisect_right(stamps, start + 1)
        keep = set(range(first + 1)) | {len(stamps) - 1}
        for t in plays:
            i = bisect.bisect_left(stamps, t - 2)
            keep |= {i - 1, i, i + 1}
        old = [t for i, t in enumerate(stamps) if i not in keep and t < now - STATS_DAYS * 86400]
        for k in range(0, len(old), 200):   # (a few at a time, so nothing waits long for the database)
            with store.lock, store.conn:
                for t in old[k:k + 200]:
                    r = store.conn.execute("SELECT data FROM stats WHERE hood=? AND stamp=?", (hood, t)).fetchone()
                    if r:
                        d = json.loads(r["data"])
                        for key in AGE_KEYS:
                            d.pop(key, None)
                        store.conn.execute("UPDATE stats SET data=? WHERE hood=? AND stamp=?", (json.dumps(d), hood, t))
                        done += 1
    if done:
        log.info("Took the age bars out of %d old statistics rows no turn uses", done)
    return done
