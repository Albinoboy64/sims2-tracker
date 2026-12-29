"""Neighbourhood health on Today (end-of-work plan, phase 5 step 7; owner, 13 and 15 Dec 2026).

Four checks summed up in one line ("3 of 4 clear"), each part linking to its own check, with a strip showing how it
went over the last saves. What each check already records is read here; nothing new is read from the game:

- the Save check: the findings recorded for the save (db.health);
- the Downloads check: its last kept result (cc-checks\\<game folder>.json), and whether Downloads has changed since;
- game stability: the newest crash report against the last session that ended without one (playcheck);
- game memory: the last session's peak against the game's limit (server.memory_peak).

snapshot() keeps the raw facts, recorded once for each save (and worked out afresh for "now"). The page turns them
into "clear", "something to look at" or "a problem" (its healthStates), because only the page knows which Save check
findings the player has hidden. Read only: nothing here writes anything but the tracker's own database.
"""
import json
import logging
import os
import threading
import time

import notices
import playcheck
import stability

log = logging.getLogger("tracker")

KEEP = 60          # saves kept for each neighbourhood's strip (the page shows the last 14)
SHOWN = 14
_changed = {}      # normcase(Downloads folder) or "*" -> when a Downloads notice last said it changed
_lock = threading.Lock()


def _downloads_changed(info):
    if info.get("why") == "watching":   # (the watch beginning, as the tracker starts: nothing changed in the folder)
        return
    f = info.get("folder")
    with _lock:
        _changed[os.path.normcase(os.path.realpath(f)) if f else "*"] = info.get("at") or time.time()


def listen():
    """Hear about Downloads changes (the server calls this as it starts)."""
    notices.listen(notices.DOWNLOADS, _downloads_changed, "Health line: Downloads changed")


def downloads_changed_at(folder):
    """When the tracker last heard that this Downloads folder changed (since it started), or None."""
    with _lock:
        return max((_changed.get(os.path.normcase(os.path.realpath(folder))) or 0, _changed.get("*") or 0)) or None


def cc_saved_path(data_dir, inst_id):
    """Where the Downloads check keeps its last result for a game folder (also server.Handler._cc_saved)."""
    return os.path.join(data_dir, "cc-checks", f"{int(inst_id)}.json")


def _cc_kept(data_dir, inst_id):
    try:
        with open(cc_saved_path(data_dir, inst_id), encoding="utf-8") as f:
            kept = json.load(f)
        return kept if isinstance(kept, dict) and isinstance(kept.get("report"), dict) else None
    except (OSError, ValueError, TypeError):
        return None


def _newest_crash(user_dir, install=None):
    """The newest crash's time: the game's own reports in the user folder and, on the Legacy Collection, its crash
    dumps (as the stability check reads them; a second Legacy install's dumps count too, which only errs towards
    showing a crash)."""
    newest = None
    for _path, when in stability.crash_reports(user_dir)[:1]:
        try:
            newest = time.mktime(tuple(when) + (0, 0, -1))
        except (OverflowError, ValueError, TypeError):
            newest = None
    if install:
        try:
            import gamemods
            legacy = gamemods.install_kind(install).split("-")[0] == "legacy"
        except Exception:  # noqa: BLE001 (the kind can't be told: dumps left out)
            legacy = False
        for _path, mtime in (stability.dump_reports() if legacy else [])[:1]:
            newest = max(newest or 0, mtime)
    return newest


def snapshot(save_findings, cc_kept, changed_at, crash_at, good, peak):
    """The four checks' raw facts for one moment: {"save", "downloads", "crash", "memory"}; a part is None when that
    check has nothing yet (never run, no session recorded)."""
    save = None
    if save_findings is not None:
        save = {"warn": [str(f.get("title", "")) for f in save_findings if f.get("level") == "warn"],
                "info": sum(f.get("level") == "info" for f in save_findings)}
    dl = None
    if cc_kept:
        rep, at = cc_kept["report"], cc_kept.get("finished")
        read = cc_kept.get("started") or at   # (2234: a check lists the folder as it starts, so a change since then isn't in it)
        found = [f for f in rep.get("findings") or [] if f.get("level") == "problem"]
        dl = {"at": at, "exists": bool(rep.get("exists", True)),
              "damaged": sum(f.get("kind") == "damaged_inside" for f in found),
              "problems": sum(f.get("kind") != "damaged_inside" for f in found),
              "changed": bool(changed_at and read and changed_at > read)}
    crash = {"last": crash_at, "good_end": (good or {}).get("end")} if crash_at or good else None
    memory = {"mb": peak["mb"], "limit_mb": peak["limit_mb"]} if peak else None
    return {"save": save, "downloads": dl, "crash": crash, "memory": memory}


def gather(store, data_dir, hood_key, peak_for=None, findings=None):
    """The snapshot for a neighbourhood now. peak_for(install) gives the memory peak (server.memory_peak);
    findings, when given, are the Save check's just worked out (else the recorded ones)."""
    try:
        inst_id = int(str(hood_key).split("~", 1)[0])
    except ValueError:
        return snapshot(None, None, None, None, None, None)
    inst = next((i for i in store.instances() if i["id"] == inst_id), None)
    if findings is None:
        rec = store.health(hood_key)
        findings = rec["findings"] if rec else None
    if not inst:
        return snapshot(findings, None, None, None, None, None)
    user_dir = inst["path"]
    install = None
    import discovery
    try:
        install = discovery.install_for(user_dir)
    except Exception:  # noqa: BLE001 (no game install found: crash and memory stay empty)
        install = None
    crash_at = None
    try:
        crash_at = _newest_crash(user_dir, install)
    except OSError:
        pass
    good = playcheck.last_good(store, install) if install else None
    peak = peak_for(install) if (peak_for and install) else None
    return snapshot(findings, _cc_kept(data_dir, inst_id), downloads_changed_at(discovery.downloads_of(user_dir)),
                    crash_at, good, peak)


def record(store, hood_key, stamp, snap):
    """Keep a save's snapshot (one row for each save; the oldest go after KEEP)."""
    store.add_health_line(hood_key, stamp, snap, KEEP)


def answer(store, data_dir, hood_key, peak_for=None):
    """For the page: {"now": snapshot, "saves": [{"stamp", "at", "snap"}], oldest first, the last SHOWN}."""
    return {"now": gather(store, data_dir, hood_key, peak_for), "saves": store.health_lines(hood_key, SHOWN)}
