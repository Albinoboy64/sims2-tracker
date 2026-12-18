"""The tracker bridge: a small read-only Lua script for TS2 Extender (TS2Tracker.lua, next to this file).

TS2 Extender runs every .lua file in the game's Documents folder's Lua folder (Documents\\EA Games\\<game>\\Lua).
The bridge writes only into its own folder there, TS2Tracker\\ (see the script's header):
- live.json: where the game is now ("hood" or "lot"), the TS2 Extender version, and the time; on a lot also the
  clock and the Sims there (bridge 2: read by live.py);
- session.jsonl: a line each time a neighbourhood or lot is loaded (exact play times), and since bridge 3 a
  "lot_ready" line with the household and lot once the Sims on a lot are found; since bridge 23 a "last_held" line
  (from last.txt) with the game's state in its last held second before the game was last closed (for research on
  the quit crash; the tracker doesn't read it);
- events.jsonl (bridge 3): a Sim Shrink arriving, a Sim's aspiration changing on the lot (for challenges);
- notes.jsonl: notes typed in the game's cheat console as "trackernote <text>".
The tracker treats these files as untrusted: size limits, strict JSON, only the known keys with checked types.
"""
import bisect
import json
import re
import os
import time

import safefile

SCRIPT = "TS2Tracker.lua"
FOLDER = "TS2Tracker"
MARK = "-- TS2Tracker.lua: the Sims 2 Tracker's bridge"
HERE = os.path.dirname(os.path.abspath(__file__))
MAX_LIVE, MAX_LOG = 262_144, 512_000   # live.json has the Sims on the lot since bridge 2 (live.py)
STALE = 30 * 60   # live.json is rewritten every minute while the game runs; older than this, the game isn't running it


def source():
    return os.path.join(HERE, SCRIPT)


_VERSION = re.compile(rb"^local BRIDGE = (\d{1,4})\b", re.M)
_versions = {}   # path -> ((size, modified), version)


def script_version(path):
    """The bridge version in a script file ("local BRIDGE = N"), or None."""
    try:
        st = os.stat(path)
        key = (st.st_size, st.st_mtime_ns)
        got = _versions.get(path)
        if got and got[0] == key:
            return got[1]
        m = _VERSION.search(safefile.read_shared(path, 200_000))
        v = int(m.group(1)) if m else None
        _versions[path] = (key, v)
        return v
    except OSError:
        return None


def needs_restart(user_dir, running):
    """True if the game is running an older bridge than the one now in its Lua folder: the game reads its Lua files
    only when it starts, so an update made while it runs waits for the next start (owner, 5 Dec 2026)."""
    have = script_version(script_path(user_dir)) if user_dir else None
    return bool(have and running and running < have)


def script_path(user_dir):
    return os.path.join(user_dir, "Lua", SCRIPT)


def tidy(user_dir):
    """Half-written copies of the tracker's own files a crash left beside the Live link (TS2Tracker.lua.<n>.<n>.
    tracker-part in the game's Lua folder, want.txt.<n>.<n>.tracker-part in TS2Tracker): removed, nothing else.
    Returns what was removed, for the log (audit 7.56: tidy_leftovers only looks in the tracker's own folders).
    Only run when the owner adds, updates or removes the Live link: it's the game's Documents folder."""
    gone = []
    for folder, prefix in ((os.path.dirname(script_path(user_dir)), SCRIPT + "."), (os.path.join(user_dir, FOLDER), "want.txt.")):
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for n in names:
            p = os.path.join(folder, n)
            if n.startswith(prefix) and n.endswith(safefile.TEMP) and os.path.isfile(p):
                try:
                    os.remove(p)
                    gone.append(p)
                except OSError:
                    pass
    return gone


def installed(user_dir):
    """True if the tracker's bridge script is in this game's Lua folder."""
    try:
        with open(script_path(user_dir), "rb") as f:
            return f.read(len(MARK)).decode("utf-8", "replace") == MARK
    except OSError:
        return False


def install(user_dir):
    """Add (or refresh) the bridge script. The Lua folder is the game's Documents folder, which is the owner's own.
    False, and nothing written, if a file of that name is there that isn't the tracker's (safety review 7.54)."""
    if os.path.exists(script_path(user_dir)) and not installed(user_dir):
        return False
    with open(source(), "rb") as f:
        data = f.read()
    os.makedirs(os.path.dirname(script_path(user_dir)), exist_ok=True)
    tidy(user_dir)
    safefile.write_bytes(script_path(user_dir), data)
    return True


def remove(user_dir):
    """Take the bridge script away (only ever the tracker's own: it checks the first line). Its TS2Tracker folder
    of notes and times stays."""
    if installed(user_dir):
        os.remove(script_path(user_dir))
        tidy(user_dir)
        return True
    return False


def _strict(text):
    def bad_constant(c):
        raise ValueError("not JSON: " + c)
    return json.loads(text, parse_constant=bad_constant)


def _num(x, lo=None, hi=None):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    if (lo is not None and x < lo) or (hi is not None and x > hi):
        return None
    return float(x)


def _str(x, n=100):
    return x[:n] if isinstance(x, str) else None


def _time(x):
    """A real date (2004..2100) or None: os.time may be missing in the game's Lua."""
    return _num(x, 1_072_915_200, 4_102_444_800)


def read_live_file(user_dir, cache=None, keep=0, size=MAX_LIVE):
    """(os.stat result, JSON object) of live.json, or None if there's none or it can't be trusted (over MAX_LIVE, not
    strict JSON, not version 1). The one reader of the file for both its uses, which each decide "fresh" for
    themselves: read_live (is the game running the bridge? 30 minutes) and live.read (is a lot loaded now? 30-60 s).
    live.read also gives `cache` (path -> (bytes, JSON, when read)), so an unchanged file isn't parsed again and,
    for `keep` seconds, the last good reading stands in for a file caught half written; `size` is how much is read."""
    p = os.path.join(user_dir, FOLDER, "live.json")
    try:
        st = os.stat(p)
        if st.st_size > MAX_LIVE:
            return None
    except OSError:
        return None
    last = cache.get(p) if cache is not None else None
    try:
        # read sharing delete and rename too, so the game can always write its next copy meanwhile (Part 9)
        raw = safefile.read_shared(p, size)
        if last and last[0] == raw:   # unchanged since the last ask (the page asks every 3 s, the bridge writes every 5)
            d = last[1]
        else:
            d = _strict(raw.decode("utf-8", "replace"))   # one odd byte in a name: not the whole file (EX5)
            if cache is not None:
                cache[p] = (raw, d, time.monotonic())
    except (OSError, ValueError, UnicodeDecodeError, RecursionError):   # (deeply nested: skipped, safety review 7.54)
        # caught while the game was writing it (a full lot's file is ~40 KB): live.read keeps the last good one for a
        # moment, so the Live view doesn't blank between two writes (7.33)
        if not last or time.monotonic() - last[2] > keep:
            return None
        d = last[1]
    if not isinstance(d, dict) or d.get("v") != 1:
        return None
    return st, d


def read_live(user_dir, now=None):
    """{"ext", "where", "t", "fresh", "seen"} from live.json, or None if there's none or it can't be trusted."""
    got = read_live_file(user_dir)
    if got is None:
        return None
    st, d = got
    where = d.get("where") if d.get("where") in ("start", "hood", "lot") else None
    seen = st.st_mtime
    return {"ext": _str(d.get("ext"), 30), "where": where, "t": _time(d.get("t")), "seen": seen,
            "fresh": (now or time.time()) - seen < STALE, "bridge": _num(d.get("bridge"), 0, 1000)}


def _lines(path):
    try:
        size = os.path.getsize(path)
        with safefile.open_shared(path) as f:   # the game may replace the file meanwhile (Part 9)
            if size > MAX_LOG:
                f.seek(size - MAX_LOG)
                f.readline()   # a part line
            raw = f.read(MAX_LOG)
    except OSError:
        return []
    out = []
    ahead = time.time() + 600   # a line dated more than 10 minutes ahead is ignored: it would hold back every later one
    for line in raw.decode("utf-8", "replace").splitlines():
        try:
            d = _strict(line)
        except (ValueError, RecursionError):   # (deeply nested: skipped, safety review 7.54)
            continue
        if isinstance(d, dict) and not (isinstance(d.get("t"), (int, float)) and d["t"] > ahead):
            out.append(d)
    return out


# "N001_User00011 - Don" -> N001. Any prefix, not only the game's own N001-style codes (audit WC6): a neighbourhood
# made or renamed by another tool has its own. It's only ever matched against folders the tracker lists, never
# used to build a path.
FOLDER_CODE = re.compile(r"^([^\x00-\x1f/\\:]{1,40}?)_[A-Za-z]+\d+ - ")


def folder_of(name):
    """The neighbourhood's file prefix in a Sim's object name (upper case), or None (NPCs' names have none)."""
    m = FOLDER_CODE.match(name) if isinstance(name, str) else None
    return m.group(1).upper() if m else None


def _id(x):
    """A family, lot or neighbour id: a whole number 0..65535, else None."""
    n = _num(x, 0, 65535)
    return int(n) if n is not None and n == int(n) else None


_SESSIONS = {}   # session.jsonl path -> (size, modified, lines read): read again only when the file changes


def read_sessions(user_dir):
    """[{"t", "event"}] with real times, from session.jsonl. Bridge 3's "lot_ready" lines also carry
    "family", "lot" and "folder" (the neighbourhood folder code from a household Sim's name). Every challenge
    request asks for these, so the lines are kept until the file's size or modified time changes."""
    path = os.path.join(user_dir, FOLDER, "session.jsonl")
    try:
        st = os.stat(path)
        key = (st.st_size, st.st_mtime_ns)
    except OSError:
        key = None
    got = _SESSIONS.get(path)
    if key is not None and got and got[0] == key:
        return list(got[1])
    out = []
    for d in _lines(path):
        ev = d.get("event")
        t = _time(d.get("t"))
        if ev in ("game_started", "hood_loaded", "lot_loaded") and t:
            out.append({"t": t, "event": ev})
        elif ev == "lot_ready" and t:
            out.append({"t": t, "event": ev, "family": _id(d.get("family")), "lot": _id(d.get("lot")),
                        "folder": folder_of(d.get("name"))})
    if key is not None:
        if len(_SESSIONS) > 8:
            _SESSIONS.clear()
        _SESSIONS[path] = (key, out)
    return list(out)


def lot_visits(sessions, folder):
    """[{"t", "family", "lot", "end"}]: each lot visit in one neighbourhood (its folder code), from its lot_ready line to the
    next lot, neighbourhood or game start (end None: no such line yet, the game may still be on that lot)."""
    out, end = [], None
    for s in reversed(sessions):   # one pass from the end, remembering the next ending line (audit EX6: was one scan per visit)
        if s["event"] in ("lot_loaded", "hood_loaded", "game_started"):
            end = s["t"]
        elif s["event"] == "lot_ready" and s["folder"] == folder and s["family"] is not None:
            out.append({"t": s["t"], "family": s["family"], "lot": s["lot"], "end": end})
    out.reverse()
    return out


def read_events(user_dir):
    """Bridge 3's events.jsonl, checked line by line (a bad line is skipped): a Sim Shrink arriving
    {"t", "event": "npc", "type", "nid", "name", "family", "lot", "folder"} and an aspiration change on the lot
    {"t", "event": "aspiration", "nid", "name", "old", "new", "age", "family", "lot", "folder"}. "folder" is the
    neighbourhood's folder code: from the Sim's name, else from the household Sim named with it ("near"), else from
    the lot_ready line of that lot visit. Oldest first."""
    ready = [s for s in read_sessions(user_dir) if s["event"] in ("lot_loaded", "lot_ready", "hood_loaded", "game_started")]
    # The last line (in file order) at or before a time, found with bisect instead of a scan per event (audit EX6):
    # times sorted, and for each the latest file position among the lines up to it.
    order = sorted(range(len(ready)), key=lambda i: ready[i]["t"])
    times, latest, top = [ready[i]["t"] for i in order], [], -1
    for i in order:
        top = max(top, i)
        latest.append(top)
    out = []
    for d in _lines(os.path.join(user_dir, FOLDER, "events.jsonl")):
        t, ev = _time(d.get("t")), d.get("event")
        if not t or ev not in ("npc", "aspiration"):
            continue
        e = {"t": t, "event": ev, "family": _id(d.get("family")), "lot": _id(d.get("lot")), "nid": _id(d.get("nid")),
             "name": _str(d.get("name"), 80) or ""}
        if e["nid"] is None:
            continue
        if ev == "npc":
            e["type"] = _id(d.get("type"))
            if e["type"] is None or e["family"] is None:
                continue
        else:
            e.update(old=_id(d.get("old")), new=_id(d.get("new")), age=_id(d.get("age")))
            if None in (e["old"], e["new"], e["age"]):
                continue
        # Every place the neighbourhood can come from, best first: the server takes the first it knows (audit WC6:
        # any prefix reads now, so an NPC's own name may give one that isn't a neighbourhood).
        folders = [folder_of(e["name"]), folder_of(d.get("near"))]
        k = bisect.bisect_right(times, t)
        if k and ready[latest[k - 1]]["event"] == "lot_ready":
            folders.append(ready[latest[k - 1]]["folder"])
        folders = list(dict.fromkeys(f for f in folders if f))
        if not folders:
            continue
        e["folder"], e["folders"] = folders[0], folders
        out.append(e)
    out.sort(key=lambda e: e["t"])
    return out


def read_notes(user_dir):
    """[{"t", "text", "where"}] from notes.jsonl (only notes with a real time and some text)."""
    out = []
    for d in _lines(os.path.join(user_dir, FOLDER, "notes.jsonl")):
        t, text = _time(d.get("t")), _str(d.get("text"), 500)
        if t and text and text.strip():
            out.append({"t": t, "text": text.strip(), "where": d.get("where") if d.get("where") in ("start", "hood", "lot") else None})
    return out


def status(user_dir):
    """What the page shows: is the bridge in, and what did it last say."""
    if not user_dir:
        return {"installed": False}
    live = read_live(user_dir)
    on = installed(user_dir)
    return {"installed": on, "live": live, "current": on and is_current(user_dir),
            "restart": bool(on and live and live.get("fresh") and needs_restart(user_dir, live.get("bridge")))}


def is_current(user_dir):
    """True if the bridge in the game is this tracker's version (an older one is updated only on the owner's click)."""
    try:
        with open(script_path(user_dir), "rb") as a, open(source(), "rb") as b:
            return a.read() == b.read()
    except OSError:
        return False
