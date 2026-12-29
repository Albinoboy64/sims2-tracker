"""Tracker's changes (end-of-work plan, phase 3.1): one list of everything the tracker changed in a game, read
from each part's own record. Nothing here changes anything, and each part keeps its own Undo:

- Downloads (modchanges.Changes): the open change set (set aside, Load last, installs and updates) as one group,
  undone as a whole; sets undone in the last 30 days, greyed (243: from the notes modchanges keeps of each Undo).
- TS2 Extender (modinstall.Installer): each backup's manifest is one install, with its own Undo.
- The Live link (bridge.py): it had no record, so its adds and removes are noted here (note_live_link), in the
  tracker's settings. Before the first note, an installed script is listed from the file's own date.
- Studio's Make for the game, photo Sims and songs: the made-items record (madefiles.all_made, read without Studio).
  Their Undo is Studio's, so the line says when Studio is off. (8.37) An undone one Studio can save again has
  "put_back": Put it back.
- Versions & backups (hoodversions.Manager): the lines its timeline keeps for a neighbourhood in the game. There's no
  Undo: switching back is how a version is reversed, so the line points there.

Each entry: {"at": epoch, "source", "what", "detail", "undo": what the page sends, or None, "undone": epoch or None,
"group": "open" for the open Downloads set's changes}. Newest first."""
import os
import time

import bridge
import discovery
import madefiles

KEPT_UNDONE = 30 * 86400   # undone lines stay listed, greyed, this long
LIVE_KEY = "live_link_log:"
LIVE_MAX = 50              # notes kept per game folder
FOLDER_KEY = "made_downloads:"
MADE_UNDO = {"downloads": "/api/studio/recolour/undo", "savedsims": "/api/studio/photosim/ingame/undo",
             "music": "/api/studio/gamesong/undo", "lotcatalog": "/api/studio/lots/undo"}
MADE_WORDS = {"recolour": "Colour", "furniture": "Furniture colour", "makeup": "Make-up", "eyes": "Eye colour",
              "covering": "Wall or floor", "skin": "Skin tone", "hairstyle": "Hairstyle", "table": "Furniture",
              "decor": "Decor", "accessories": "Glasses or jewellery", "clothes": "Clothes", "petcoat": "Pet coat"}
VERSION_LINES = ("Put in your game", "Brand-new copy put in your game", "Put back the backup")


def _live_key(user_dir):
    return LIVE_KEY + os.path.normcase(os.path.realpath(user_dir))


def note_live_link(store, user_dir, added, now=None):
    """Note that the Live link was put in (added True) or taken out of this game folder."""
    if not user_dir:
        return
    log = store.setting(_live_key(user_dir)) or []
    log = [x for x in log if isinstance(x, dict)][-(LIVE_MAX - 1):]
    log.append({"at": round(now if now is not None else time.time()), "added": bool(added)})
    store.set_setting(_live_key(user_dir), log)


def note_downloads(store, user_dir, now=None, undone=False):
    """(1365) Note that the tracker made this game's Downloads folder, at the player's yes, or took it away again."""
    now = round(now if now is not None else time.time())
    store.set_setting(FOLDER_KEY + os.path.normcase(os.path.realpath(user_dir)), {"at": made_downloads(store, user_dir)[0] or now, "undone": now} if undone else now)


def made_downloads(store, user_dir):
    """(when the tracker made this game's Downloads folder, when that was undone): None for either that isn't so."""
    got = store.setting(FOLDER_KEY + os.path.normcase(os.path.realpath(user_dir)))
    good = lambda x: x if isinstance(x, (int, float)) and not isinstance(x, bool) else None   # noqa: E731
    return (good(got.get("at")), good(got.get("undone"))) if isinstance(got, dict) else (good(got), None)


def _downloads_folder(store, user_dir, studio_on=True, now=None):
    at, undone = made_downloads(store, user_dir)
    if at is None or undone is not None and (now if now is not None else time.time()) - undone > KEPT_UNDONE \
            or undone is None and not os.path.isdir(discovery.downloads_of(user_dir)):   # (taken away by hand)
        return []
    undo = {"kind": "downloads", "route": "/api/studio/made/downloads/undo"} if studio_on else {"kind": "downloads", "needs_studio": True}
    return [{"at": at, "source": "studio", "what": "Downloads folder made", "detail": "The game hadn't got one. Things made for the game go in it",
             "undo": None if undone else undo, "undone": undone}]


def _live_link(store, user_dir, now):
    log = [x for x in store.setting(_live_key(user_dir)) or [] if isinstance(x, dict) and isinstance(x.get("at"), (int, float))]
    on = bridge.installed(user_dir)
    if on and not any(x.get("added") for x in log):
        try:   # (installed before the record began: from the file's own date)
            log.append({"at": round(os.path.getmtime(bridge.script_path(user_dir))), "added": True, "file_date": True})
        except OSError:
            pass
    log.sort(key=lambda x: x["at"])
    out = []
    last_add = max((i for i, x in enumerate(log) if x.get("added")), default=None)
    for i, x in enumerate(log):
        if x.get("added"):
            current = on and i == last_add
            out.append({"at": x["at"], "source": "livelink", "what": "Live link put in",
                        "detail": r"Documents\...\Lua\TS2Tracker.lua · reads the game while you play",
                        "undo": {"kind": "livelink"} if current else None, "undone": None})
        elif now - x["at"] <= KEPT_UNDONE:
            out.append({"at": x["at"], "source": "livelink", "what": "Live link taken out", "detail": "", "undo": None,
                        "undone": None})
    return out


def _downloads(changes, inst_id, now):
    out = []
    if not changes:
        return out
    st = changes.status(inst_id)
    if st:
        for a in st.get("actions") or []:
            e = _mod_action(a)
            if e:
                out.append(dict(e, group="open"))
    for state in changes.undone_sets(inst_id, since=now - KEPT_UNDONE) if hasattr(changes, "undone_sets") else []:
        n = len(state.get("actions") or [])
        if n:
            out.append({"at": state.get("made") or 0, "source": "downloads", "what": _undone_what(state["actions"]),
                        "detail": "Undone from its message" if state.get("part") else "A group of changes, undone", "undo": None, "undone": state.get("undone_at") or state.get("made")})
    return out


def _undone_what(actions):
    """(8.35) An undone set named by its first two files: "Downloads: set aside a.package, b.package and 1 more"."""
    acts = [a for a in actions if isinstance(a, dict)]
    names = [x for x in (os.path.basename(str(a.get("rel") or "")) for a in acts) if x]
    n = len(actions)
    if not names:
        return f"Downloads: {n} change{'s' if n != 1 else ''}"
    kinds = {a.get("kind") for a in acts}
    verb = {"aside": "set aside", "install": "installed", "rename": "renamed"}.get(kinds.pop(), "changed") if len(kinds) == 1 else "changed"
    more = n - min(2, len(names))
    listed = (", ".join(names[:2]) + f" and {more} more") if more else " and ".join(names[:2])
    return f"Downloads: {verb} {listed}"


def _first_up(text):
    """(8.35) A capital first letter, the rest as it was (capitalize() lowercased file names in the reason)."""
    return text[:1].upper() + text[1:]


def _mod_action(a):
    if not isinstance(a, dict) or not isinstance(a.get("at"), (int, float)):
        return None
    name = os.path.basename(str(a.get("rel") or ""))
    reason = str(a.get("reason") or "")
    kind = a.get("kind")
    if kind == "aside":
        what = f"Set aside {name}"
        detail = "Replaced by an update (kept)" if reason == "replaced by an update" else _first_up(reason)
    elif kind == "install":
        src = reason.split(": ", 1)[1] if reason.startswith("update: ") else ""
        what = f"Installed {name}" + (f" from Mod The Sims ({src})" if src else "")
        detail = "" if src else _first_up(reason)
    elif kind == "rename":
        what = f"Renamed {name} to {os.path.basename(str(a.get('new') or ''))}"
        detail = {"load last": "Load last", "load order": "Load order"}.get(reason, _first_up(reason))
    else:
        return None
    return {"at": a["at"], "source": "downloads", "what": what, "detail": detail, "undo": None, "undone": None}


def _extender(installer, install, now):
    out = []
    if not installer or not install:
        return out
    for b in installer.backups_list():
        root = b.get("game_root")
        if not root or os.path.normcase(os.path.realpath(root)) != os.path.normcase(os.path.realpath(install)):
            continue
        try:
            at = time.mktime(time.strptime(b["name"][:15], "%Y%m%d-%H%M%S"))
        except (ValueError, TypeError):
            continue
        if b.get("undone") and now - at > KEPT_UNDONE:
            continue
        n = b.get("files") or 0
        out.append({"at": at, "source": "extender", "what": f"TS2 Extender {b.get('version') or ''}".rstrip() + " installed",
                    "detail": f"{n} file{'s' if n != 1 else ''} in the game's program folder, the old ones backed up",
                    "undo": None if b.get("undone") else {"kind": "extender", "backup": b["name"]},
                    "undone": at if b.get("undone") else None})
    return out


def _made_at(user_dir, r):
    """Where a made item's file goes in the game's folder."""
    place = r.get("place", "downloads")
    station = r.get("station") if isinstance(r.get("station"), str) else ""
    return os.path.join(user_dir or "", *{"savedsims": ("SavedSims",), "lotcatalog": ("LotCatalog",), "music": ("Music", station)}.get(
        place, ("Downloads", madefiles.FOLDER)), r["file"])


def _worn_by(r, made):
    """(957) The names of the saved Sims in the Sim Bin that use something in made item `r` (hair, clothes, a skin tone): undone, it's missing on them."""
    try:
        mine = {tuple(x[:3]) for x in r.get("resources") or ()}
        return sorted({str(s.get("what") or s["file"]).removeprefix("the saved Sim ") for s in made if mine and s.get("place") == "savedsims"
                       and s.get("state") == "saved" and not s.get("undone") and any(tuple(n[:3]) in mine for n in s.get("needs_downloads") or ())})
    except (KeyError, TypeError):
        return []


def _made(data_dir, user_dir, studio_on, now):
    out, made = [], list(madefiles.all_made(data_dir, user_dir))
    for r in made:
        if not isinstance(r.get("made"), (int, float)) or not isinstance(r.get("place", ""), str) or r.get("state") == "pending" and not os.path.isfile(_made_at(user_dir, r)):
            continue   # (cut short before the file was there; one that's there can be undone)
        undone = r.get("undone") if isinstance(r.get("undone"), dict) else None
        when = undone.get("when") if undone and isinstance(undone.get("when"), (int, float)) else None
        if undone and (when is None or now - when > KEPT_UNDONE):
            continue
        place = r.get("place", "downloads")
        name = r.get("what") or r.get("file")
        if place not in MADE_UNDO:   # (1585: a later version's, in a place this one doesn't know: listed, and undone with that one)
            if r.get("state") != "pending":
                out.append({"at": r["made"], "source": "studio", "what": f"{name} put in the game", "detail": "Made with a later version of the tracker",
                            "undo": None, "undone": when})
            continue
        if place == "savedsims":
            what, detail = f"Photo Sim: {name.replace('Sims 2 Tracker ', '').removeprefix('the saved Sim ')}, saved for Create-a-Sim", "Create-a-Sim's saved Sims"
        elif place == "lotcatalog":   # (Phase 6: a lot from the Lot maker)
            what, detail = f"Lot {name} put in the lot bin", "Lot maker · LotCatalog\\" + r["file"]
        elif place == "music":
            what = f"Song {r['file'].rsplit('.', 1)[0].replace('Sims 2 Tracker ', '')} added to the radio"
            detail = (r.get("station") or "Music") + " station"
        else:
            words = MADE_WORDS.get(madefiles.kind_of(r))
            what = f"{words}: {name}" if words else f"{name}"
            what += " put in the game"
            detail = "Make for the game · Downloads\\" + madefiles.FOLDER + "\\" + r["file"]   # (1406: two of one name are told apart)
        route = MADE_UNDO.get(place) if (place != "downloads" or madefiles.kind_of(r)) else None
        undo = None
        if not undone and route:
            undo = {"kind": "made", "route": route, "file": r["file"]} if studio_on else {"kind": "made", "needs_studio": True}
            if studio_on and place != "downloads":
                undo["place"] = place   # (8.44: Put it back after Undo needs it)
            if studio_on and place == "music" and r.get("station"):
                undo["station"] = r["station"]
        row = {"at": r["made"], "source": "studio", "what": what, "detail": detail, "undo": undo, "undone": when}
        if undo and place == "downloads" and (worn := _worn_by(r, made)):
            row["worn_by"] = worn
        if undone and studio_on and route and isinstance(undone.get("kept"), str) and not undone.get("back"):
            row["put_back"] = {"route": "/api/studio/made/putback", "file": r["file"], "sha": r.get("sha256"),   # (8.37, item 27; 8.44: every place)
                               **({"place": place} if place != "downloads" else {}), **({"station": r["station"]} if r.get("station") else {})}
        out.append(row)
    return out


def _versions(store, inst_id):
    out = []
    for h in store.hoods():
        if h.get("instance") != inst_id:
            continue
        for line in store.version_history(h["id"], limit=20):
            if str(line.get("text", "")).startswith(VERSION_LINES):
                out.append({"at": line["at"], "source": "versions", "what": f"{h.get('name') or h['folder']}: {line['text']}",
                            "detail": "Versions & backups", "undo": {"kind": "versions", "hood": h["id"]}, "undone": None})
    return out


def gather(store, data_dir, inst_id, user_dir, install, changes=None, installer=None, studio_on=False, now=None):
    """Every change the tracker made to one game folder, newest first (see the module's notes). A part whose record
    can't be read gives nothing rather than stopping the rest."""
    now = now if now is not None else time.time()
    out = []
    for part in (lambda: _downloads(changes, inst_id, now), lambda: _extender(installer, install, now),
                 lambda: _live_link(store, user_dir, now) if user_dir else [],
                 lambda: _downloads_folder(store, user_dir, studio_on, now) if user_dir else [],
                 lambda: _made(data_dir, user_dir, studio_on, now), lambda: _versions(store, inst_id)):
        try:
            out += part()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    out.sort(key=lambda e: -(e.get("at") or 0))
    return out


def before(entries, until, hours=24):
    """(phase 4c) The changes made in the hours before a moment (a crash), oldest first: what the crash explanation
    lists as "changed by the tracker in the day before", from every route into the game."""
    got = [e for e in entries if isinstance(e.get("at"), (int, float)) and until - hours * 3600 <= e["at"] <= until]
    return sorted(got, key=lambda e: e["at"])
