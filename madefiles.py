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
MAX_BYTES = 64 * 1024 * 1024        # a record bigger than this isn't one the tracker wrote
KINDS = {"recolour": "a colour", "furniture": "furniture", "makeup": "make-up", "eyes": "an eye colour",
         "covering": "a wall or floor", "skin": "a skin tone", "hairstyle": "a hairstyle", "table": "a piece of furniture",
         "decor": "decor", "accessories": "glasses or jewellery", "clothes": "clothes", "petcoat": "a pet coat"}   # (every kind studio_server.MADE_KINDS puts in Downloads; a test keeps them in step)


def kind_of(r):
    """A record row's kind when it's one of KINDS, else None (a damaged record can hold a list or dict there)."""
    k = r.get("kind")
    return k if isinstance(k, str) and k in KINDS else None


def game_id(game):
    """The id Studio files a game folder's record under (studio_server._ingame_place)."""
    return hashlib.sha1(os.path.normcase(os.path.abspath(game)).encode("utf-8")).hexdigest()[:12]


def record_path(data_dir, game):
    return os.path.join(data_dir, "studio", "games", game_id(game), "made", "manifest.json")


def _rows(path):
    """The rows of one record with a usable "file" name (no folders in it), any place and undone ones too; [] when
    it isn't a record of rows, None when it can't be read (missing, damaged or oversized). The one loose reader:
    MadeFolder.manifest reads the same file strictly, on purpose, as saving over a damaged record would lose it."""
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError, UnicodeError):
        return None
    rows = m.get("made") if isinstance(m, dict) else None
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("file"), str) and r["file"]
            and "/" not in r["file"] and "\\" not in r["file"] and r["file"] not in (".", "..")] \
        if isinstance(rows, list) else []


def back_in_the_game(rows, folder):
    """(2374) An item taken out of the game whose very file is in `folder` (Downloads' made items) again counts as in the
    game, so it has its Undo: the Mod archive and a saved mod list can put one back. Changes the rows; the newest of a
    name only, and none when another of that name is in the game. A file that isn't the one made is left alone."""
    seen = {r["file"].lower() for r in rows if r.get("place", "downloads") == "downloads" and not r.get("undone") and isinstance(r.get("file"), str)}
    for r in reversed(rows):
        if r.get("place", "downloads") != "downloads" or not r.get("undone") or not isinstance(r.get("file"), str) or r["file"].lower() in seen:
            continue
        path = os.path.join(folder, r["file"])
        if os.path.isfile(path) and changed_since_made(folder, r["file"], r) is False:
            seen.add(r["file"].lower())
            r.pop("undone")
    return rows


def _made_folder(game):
    return os.path.join(game, "Downloads", FOLDER)


def all_made(data_dir, game):
    """(Phase 3.1) Every record Studio kept for this game folder, any place (Downloads, SavedSims, Music) and undone
    ones too, as dicts with a usable "file" name; [] when there's no record or it can't be read."""
    if not data_dir or not game:
        return []
    return back_in_the_game(_rows(record_path(data_dir, game)) or [], _made_folder(game))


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
        rows = _rows(os.path.join(games, gid, "made", "manifest.json"))
        if rows is not None:
            out[gid] = rows
    return out


def made_in_downloads(data_dir, game):
    """{path relative to Downloads, with "/" between folders: {"what", "kind", "made", "sha256"}} for the packages
    Studio made for this game that are still in its Downloads folder by the record (not undone). {} when there's no
    record or it can't be read."""
    if not data_dir or not game:
        return {}
    out = {}
    for r in all_made(data_dir, game):
        if r.get("undone") or r.get("place", "downloads") != "downloads":
            continue
        out[f"{FOLDER}/{r['file']}"] = {"what": r.get("what") if isinstance(r.get("what"), str) else "",
                                        "kind": kind_of(r),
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
