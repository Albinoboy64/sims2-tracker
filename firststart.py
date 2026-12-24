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
TOLD = "first_backups_told"   # neighbourhoods still without one when OK was pressed

def due(watcher):
    """[(key, path, stamp)] to back up now, the one saved last first: every neighbourhood saved since its last backup, and
    every one that has none, however it came to be without (the owner's rule, 24 Dec 2026: all of them straight away)."""
    store, rows = watcher.store, []
    _first_backups(watcher)   # (noted before they're made, so the page can say how many there were)
    for key, _, path in watcher._hood_dirs():
        stamp = store.stamp(key)
        if stamp is not None and store.setting("backup_stamp:" + key) != stamp:
            rows.append((key, path, stamp))
    return sorted(rows, key=lambda r: -r[2])


def _first_backups(watcher):
    """What the page says while several neighbourhoods get their first backup, and once they have it, until the player
    presses OK: how many, how many are done, and the space they take (before: their folders, the most it can be)."""
    from hoodversions import folder_size
    store, first = watcher.store, watcher.first_backups
    if not store.setting("backup_auto", True):
        first.clear()
        return None
    seen_now, unread = set(), False
    for key, _, path in watcher._hood_dirs():
        stamp = store.stamp(key)
        if stamp is None:
            unread = unread or not (key in watcher._read_failed or key in watcher.online_only)
            continue
        seen_now.add(key)
        made = store.setting("backup_stamp:" + key) is not None
        if key not in first and not made and not savebackup.list_backups(watcher.data_dir, key):
            first[key] = {"size": folder_size(path)[0], "done": False, "told": key in (store.setting(TOLD) or [])}
        if key in first:
            if made and not first[key]["done"]:
                first[key] = {**first[key], "size": sum(b["size"] for b in savebackup.list_backups(watcher.data_dir, key)), "done": True}
    for key in [k for k, f in list(first.items()) if not f["done"] and k not in seen_now]:
        first.pop(key, None)   # (506) deleted, hidden or unplugged meanwhile: nothing to wait for
    first = {k: f for k, f in list(first.items()) if not f.get("told")}
    failed = sum(not f["done"] and watcher._auto_failed.get(k, (None,))[0] == store.stamp(k) for k, f in first.items())
    if len(first) < 2:   # one new neighbourhood is backed up within a minute: nothing to say
        return None
    done = sum(f["done"] for f in first.values())
    return {"count": len(first), "more": unread, "done": done, "failed": failed, "bytes": sum(f["size"] for f in first.values()),
            "wait": bool(watcher.game_running) and done < len(first)}


def state(watcher):
    """What the page's first-start notices need, sent with the list of neighbourhoods."""
    return {"backup": _first_backups(watcher), "synced": synced_folder(watcher.data_dir)}


def seen(watcher):
    """OK pressed on the notice: those aren't mentioned again, nor the ones that couldn't be backed up yet, which are
    tried again by themselves (507)."""
    for key, f in list(watcher.first_backups.items()):
        if f["done"]:
            watcher.first_backups.pop(key, None)
        else:
            f["told"] = True
    left = [k for k, f in watcher.first_backups.items() if f.get("told") and not f["done"]]
    if left != (watcher.store.setting(TOLD) or []):   # (612) after a restart too
        watcher.store.set_setting(TOLD, left)
    return {"ok": True}


# ---------- the tracker's own folder (116) ----------
def synced_folder(path):
    """The online folder a folder is inside: OneDrive by where Windows says it is (its Desktop and Documents often are),
    the others by their folders' usual names (438). None if it's in none of them."""
    p = os.path.normcase(os.path.realpath(path))
    for env in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        root = os.environ.get(env)
        if root and (p + os.sep).startswith(os.path.normcase(os.path.realpath(root)).rstrip(os.sep) + os.sep):
            return "OneDrive"
    return next((name for part in p.split(os.sep) for name in ("Dropbox", "Google Drive", "iCloudDrive", "Nextcloud")
                 if part == name.lower() or part.startswith(name.lower() + " (")), None)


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
    real = discovery.real_case(root)   # (437) the same folder by another path, such as a drive letter given to it or a link
    if any(discovery.same_path(real, discovery.real_case(p)) for p in [*(store.setting("game_folders_off", []) or []), *(store.setting("game_folders", []) or []), *discovery.game_installs()]):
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
