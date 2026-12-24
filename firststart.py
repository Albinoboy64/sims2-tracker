"""The first ten minutes with a new copy (master plan, stage 6): which neighbourhoods are backed up without being asked,
a tracker folder inside OneDrive, a game learnt from the one being played, and whether the tracker's window can come
back by itself after an update. Beside server.py, which only calls it."""
import logging
import os

import discovery
import savebackup
import sims2data

log = logging.getLogger("tracker")


def reading_text(folder, path, known, n, total):
    """"Reading Pleasantview (2 of 10)…": the neighbourhood's own name (118: it said "Reading E001")."""
    name = known
    if not name:
        f = sims2data.hood_file(path)
        name = sims2data.neighborhood_name(f) if f else None
    return f"Reading {name or folder}" + (f" ({n} of {total})…" if total > 1 else "…")


# ---------- the first backups (114) ----------
def due(watcher):
    """[(key, path, stamp)] to back up now. A neighbourhood saved since its last backup always is. One that has never
    had a backup is only once it has been saved while the tracker watched, except the most recently played one on a
    new copy; the rest wait (watcher.first_waiting) and are offered with their size, since copying every
    neighbourhood found took gigabytes nobody had been told about."""
    store, rows = watcher.store, []
    for key, _, path in watcher._hood_dirs():
        stamp = store.stamp(key)
        if stamp is not None:
            rows.append((key, path, stamp, store.setting("backup_stamp:" + key)))
    fresh = all(done is None for *_, done in rows)
    newest = max(rows, key=lambda r: r[2])[0] if rows else None
    now, waiting = [], []
    for key, path, stamp, done in rows:
        if done == stamp:
            continue
        if done is None and not savebackup.list_backups(watcher.data_dir, key):
            seen = store.setting("backup_seen:" + key)
            if seen is None:
                store.set_setting("backup_seen:" + key, stamp)
                seen = stamp
            if seen == stamp and not store.setting("backup_ok:" + key) and not (fresh and key == newest):
                waiting.append((key, path, stamp))
                continue
        now.append((key, path, stamp))
    watcher.first_waiting = [_sized(watcher, *w) for w in waiting]
    return now


def _sized(watcher, key, path, stamp):
    from hoodversions import folder_size
    had = next((w for w in watcher.first_waiting if w["id"] == key and w["stamp"] == stamp), None)
    return had or {"id": key, "stamp": stamp, "size": folder_size(path)[0]}


def state(watcher):
    """What the page's first-start notices need, sent with the list of neighbourhoods."""
    store, waiting = watcher.store, watcher.first_waiting
    later = set(store.setting("backup_later", []) or [])
    return {"backup": {"count": len(waiting), "bytes": sum(w["size"] for w in waiting),
                       "later": all(w["id"] in later for w in waiting)}
            if waiting and store.setting("backup_auto", True) else None,
            "synced": synced_folder(watcher.data_dir)}


def answer(watcher, what):
    """The player's answer to the offer: back up the waiting ones ("all"), or leave them until they're played ("later")."""
    waiting = [w["id"] for w in watcher.first_waiting]
    if what == "all":
        for key in waiting:
            watcher.store.set_setting("backup_ok:" + key, True)
        watcher.first_waiting = []
        watcher._last_save_backup = 0   # at the next look, not a minute later
    else:
        watcher.store.set_setting("backup_later", sorted(set(watcher.store.setting("backup_later", []) or []) | set(waiting)))
    return {"ok": True, "game": bool(watcher.game_running)}


# ---------- the tracker's own folder (116) ----------
def synced_folder(path):
    """"OneDrive" when a folder is inside OneDrive (its Desktop and Documents often are), else None."""
    p = os.path.normcase(os.path.realpath(path))
    for env in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        root = os.environ.get(env)
        if root and (p + os.sep).startswith(os.path.normcase(os.path.realpath(root)).rstrip(os.sep) + os.sep):
            return "OneDrive"
    return None


# ---------- a game in an unusual place (118) ----------
def learn_game(store, program):
    """The game being played, added to the installed games when the tracker hadn't found it. Returns its folder, or
    None (already known, not a whole game, or one the player took off the list)."""
    if not program or discovery.install_of(program, discovery.game_installs()):
        return None
    root, why = discovery.game_from_folder(os.path.dirname(os.path.dirname(program)))
    if not root:
        log.info("The game being played wasn't added to the installed games: %s", why)
        return None
    if any(discovery.same_path(root, p) for p in store.setting("game_folders_off", []) or []):
        return None
    store.set_setting("game_folders", list(store.setting("game_folders", []) or []) + [root])
    store.set_setting("game_folders_learnt", list(store.setting("game_folders_learnt", []) or []) + [root])
    log.info("Game folder learnt from the game being played: %s", root)
    return root


def note_removed(store, root):
    """The player took a game off the list: it isn't learnt again the next time it runs."""
    off = list(store.setting("game_folders_off", []) or [])
    if not any(discovery.same_path(root, p) for p in off):
        store.set_setting("game_folders_off", off + [root])


def note_added(store, root):
    """Added by hand after all."""
    store.set_setting("game_folders_off", [p for p in store.setting("game_folders_off", []) or [] if not discovery.same_path(p, root)])
    store.set_setting("game_folders_learnt", [p for p in store.setting("game_folders_learnt", []) or [] if not discovery.same_path(p, root)])


def learnt(store, root):
    return any(discovery.same_path(root, p) for p in store.setting("game_folders_learnt", []) or [])


# ---------- after an update (118) ----------
def has_window_browser():
    """Whether the launcher can open the tracker's own window: Edge or Chrome, looked for where the launcher looks
    (FindBrowser in tools/build_portable.py). Without either it opens the default browser and ends, so nothing is left
    to start the new version after an update."""
    try:
        import winreg
        for exe in ("msedge.exe", "chrome.exe"):
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + exe) as k:
                        if os.path.isfile(str(winreg.QueryValueEx(k, None)[0]).strip('"')):
                            return True
                except OSError:
                    pass
    except ImportError:
        return False
    return any(os.path.isfile(os.path.expandvars(p)) for p in (
        r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
        r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%LocalAppData%\Google\Chrome\Application\chrome.exe"))
