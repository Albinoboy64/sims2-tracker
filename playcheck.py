"""A check before you play (end-of-work plan, phase 4c item 5), and the record of good sessions it goes by.

When a play session ends without a crash (no crash report in the game's Logs folder, and on the Legacy Collection no
crash dump, written after it started), that session is kept as the game folder's last good one. When the tracker
sees the game start, it looks only at what's new in Downloads since the last good session started, through the one
gate's checks (gamegate.check): packages the game won't open or would refuse part of, and the breaking-point line.
If something looks risky, the page says so while the game is still loading.

Read only: Downloads is listed and its new packages read with delete sharing; nothing is moved or changed."""
import os
import time

import dbpf
import gamegate
import stability

KEY = "good_session:"
MAX_NEW = 300          # new packages looked inside at most (the rest are counted)
EMPTIED = ("When the game starts it can empty a package it can't read, so get that file again from where you "
           "downloaded it.")


def _key(install):
    return KEY + os.path.normcase(os.path.realpath(install))


def last_good(store, install):
    """The last session that ended without a crash, for a game folder: {"start", "end"} or None."""
    rec = store.setting(_key(install)) if install else None
    return rec if isinstance(rec, dict) and isinstance(rec.get("start"), (int, float)) else None


def crashed_since(user_dir, start, legacy=False, temp_dir=None):
    """Whether the game left a crash report (or, on the Legacy Collection, a crash dump) after `start`."""
    for _path, when in stability.crash_reports(user_dir)[:5]:
        try:
            if time.mktime(when + (0, 0, -1)) >= start:
                return True
        except (OverflowError, ValueError):
            continue
    if legacy:
        for _path, mtime in stability.dump_reports(temp_dir)[:5]:
            if mtime >= start:
                return True
    return False


def note_session_end(store, install, user_dirs, start, end, legacy=False, temp_dir=None):
    """A session of this game folder's game ended: kept as the last good one when none of its user folders shows a
    crash since it started. Returns True when it was good."""
    if not install or not start:
        return False
    if any(crashed_since(u, start, legacy, temp_dir) for u in user_dirs):
        return False
    store.set_setting(_key(install), {"start": round(start), "end": round(end)})
    return True


def new_since(downloads, since, limit=MAX_NEW):
    """([(rel, path)] of packages in Downloads written or changed since `since`, newest first, at most `limit`;
    how many there were in all)."""
    found = []
    root = os.path.realpath(downloads)
    for dp, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.endswith(".tracker-part")]
        for n in files:
            if not n.lower().endswith(".package"):
                continue
            p = os.path.join(dp, n)
            try:
                m = os.stat(p).st_mtime
            except OSError:
                continue
            if m >= since:
                found.append((m, os.path.relpath(p, root), p))
    found.sort(reverse=True)
    return [(r, p) for _m, r, p in found[:limit]], len(found)


def check(downloads, since, peak=None, reduction=None):
    """The check before play: {"since", "count" (new packages), "files": [rel], "gate": gamegate.check's report or
    None when nothing is new, "risky": something would be refused, can't be read, or the gauge is near the limit,
    "advice": a line for packages that can't be read, else ""}."""
    pairs, count = new_since(downloads, since) if os.path.isdir(downloads) else ([], 0)
    out = {"since": since, "count": count, "files": [r for r, _ in pairs], "gate": None, "risky": False, "advice": ""}
    if not pairs:
        return out
    facts = []
    for _rel, path in pairs:
        try:
            facts.append(gamegate.inspect_file(path))
        except (OSError, dbpf.Damaged):
            facts.append(None)
    gate = gamegate.check("install", facts, peak=peak, reduction=reduction, names=[r for r, _ in pairs])
    out["gate"] = gate
    if any(f is None for f in facts):   # (Sitting A, 16 Dec: the Legacy game rewrote a cut-short package as an empty one)
        out["advice"] = EMPTIED
    out["risky"] = bool(gate["problems"]) or bool(gate["gauge"].get("near"))
    return out
