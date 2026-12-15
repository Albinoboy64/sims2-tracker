"""What Studio's Make for the game put in a game, read straight from its record, so the tracker's own checks (the
crash explanation, the Downloads check) can name those files even when Studio is switched off.

The record is studio/dbpf_write.py's MadeFolder manifest, kept per game folder in
<data>/studio/games/<id>/made/manifest.json (studio_server._ingame_place gives the id). This module only reads it: a
missing, damaged or oversized record just means no file is named, and nothing here imports Studio."""
import hashlib
import json
import os

import safefile

FOLDER = "Sims 2 Tracker made"     # (dbpf_write.FOLDER: where made packages go in Downloads)
MAX_BYTES = 8 * 1024 * 1024         # a record bigger than this isn't one the tracker wrote
KINDS = {"recolour": "a colour", "furniture": "furniture", "makeup": "make-up", "eyes": "an eye colour"}


def game_id(game):
    """The id Studio files a game folder's record under (studio_server._ingame_place)."""
    return hashlib.sha1(os.path.normcase(os.path.abspath(game)).encode("utf-8")).hexdigest()[:12]


def record_path(data_dir, game):
    return os.path.join(data_dir, "studio", "games", game_id(game), "made", "manifest.json")


def all_made(data_dir, game):
    """(Phase 3.1) Every record Studio kept for this game folder, any place (Downloads, SavedSims, Music) and undone
    ones too, as dicts with a usable "file" name; [] when there's no record or it can't be read."""
    if not data_dir or not game:
        return []
    path = record_path(data_dir, game)
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return []
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError, UnicodeError):
        return []
    rows = m.get("made") if isinstance(m, dict) else None
    out = []
    for r in rows if isinstance(rows, list) else []:
        name = r.get("file") if isinstance(r, dict) else None
        if isinstance(name, str) and name and "/" not in name and "\\" not in name and name not in (".", ".."):
            out.append(r)
    return out


def every_record(data_dir):
    """{game id: that game's record rows (as all_made)} for every game folder Studio has a record for. For sharing,
    which names items by file and doesn't know the game; a record that can't be read is left out."""
    out = {}
    games = os.path.join(data_dir or "", "studio", "games")
    try:
        ids = sorted(os.listdir(games))
    except OSError:
        return out
    for gid in ids:
        path = os.path.join(games, gid, "made", "manifest.json")
        try:
            if os.path.getsize(path) > MAX_BYTES:
                continue
            with open(path, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError, UnicodeError):
            continue
        rows = m.get("made") if isinstance(m, dict) else None
        out[gid] = [r for r in rows if isinstance(r, dict) and isinstance(r.get("file"), str) and r["file"]
                    and "/" not in r["file"] and "\\" not in r["file"] and r["file"] not in (".", "..")] \
            if isinstance(rows, list) else []
    return out


def made_in_downloads(data_dir, game):
    """{path relative to Downloads, with "/" between folders: {"what", "kind", "made", "sha256"}} for the packages
    Studio made for this game that are still in its Downloads folder by the record (not undone). {} when there's no
    record or it can't be read."""
    if not data_dir or not game:
        return {}
    path = record_path(data_dir, game)
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return {}
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError, UnicodeError):
        return {}
    out = {}
    rows = m.get("made") if isinstance(m, dict) else None
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or r.get("undone") or r.get("place", "downloads") != "downloads":
            continue
        name = r.get("file")
        if not isinstance(name, str) or not name or "/" in name or "\\" in name or name in (".", ".."):
            continue
        out[f"{FOLDER}/{name}"] = {"what": r.get("what") if isinstance(r.get("what"), str) else "",
                                   "kind": r.get("kind") if r.get("kind") in KINDS else None,
                                   "made": r.get("made") if isinstance(r.get("made"), (int, float)) else None,
                                   "sha256": r.get("sha256") if isinstance(r.get("sha256"), str) else None}
    return out


def made_of(rel, made):
    """The record for a Downloads-relative path (either slash), or None."""
    return made.get((rel or "").replace("\\", "/")) if made else None


def changed_since_made(downloads, rel, rec):
    """True when the file is there but isn't the one Studio wrote (its SHA-256 differs); False when it matches; None
    when it can't be read or the record has no hash."""
    if not rec or not rec.get("sha256"):
        return None
    h = hashlib.sha256()
    try:
        with safefile.open_shared(os.path.join(downloads, *rel.replace("\\", "/").split("/"))) as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return None
    return h.hexdigest() != rec["sha256"]
