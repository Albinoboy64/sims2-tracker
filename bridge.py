"""The tracker bridge: a small read-only Lua script for TS2 Extender (TS2Tracker.lua, next to this file).

TS2 Extender runs every .lua file in the game's Documents folder's Lua folder (Documents\\EA Games\\<game>\\Lua).
The bridge writes only into its own folder there, TS2Tracker\\ (see the script's header):
- live.json: where the game is now ("hood" or "lot"), the TS2 Extender version, and the time; on a lot also the
  clock and the Sims there (bridge 2: read by live.py);
- session.jsonl: a line each time a neighbourhood or lot is loaded (exact play times), and since bridge 3 a
  "lot_ready" line with the household and lot once the Sims on a lot are found;
- events.jsonl (bridge 3): a Sim Shrink arriving, a Sim's aspiration changing on the lot (for challenges);
- notes.jsonl: notes typed in the game's cheat console as "trackernote <text>".
The tracker treats these files as untrusted: size limits, strict JSON, only the known keys with checked types.
"""
import json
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


def script_path(user_dir):
    return os.path.join(user_dir, "Lua", SCRIPT)


def installed(user_dir):
    """True if the tracker's bridge script is in this game's Lua folder."""
    try:
        with open(script_path(user_dir), "rb") as f:
            return f.read(len(MARK)).decode("utf-8", "replace") == MARK
    except OSError:
        return False


def install(user_dir):
    """Add (or refresh) the bridge script. The Lua folder is the game's Documents folder, which is the owner's own."""
    with open(source(), "rb") as f:
        data = f.read()
    os.makedirs(os.path.dirname(script_path(user_dir)), exist_ok=True)
    safefile.write_bytes(script_path(user_dir), data)


def remove(user_dir):
    """Take the bridge script away (only ever the tracker's own: it checks the first line). Its TS2Tracker folder
    of notes and times stays."""
    if installed(user_dir):
        os.remove(script_path(user_dir))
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


def read_live(user_dir, now=None):
    """{"ext", "where", "t", "fresh", "seen"} from live.json, or None if there's none or it can't be trusted."""
    p = os.path.join(user_dir, FOLDER, "live.json")
    try:
        st = os.stat(p)
        if st.st_size > MAX_LIVE:
            return None
        with open(p, "rb") as f:
            d = _strict(f.read(MAX_LIVE).decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(d, dict) or d.get("v") != 1:
        return None
    where = d.get("where") if d.get("where") in ("start", "hood", "lot") else None
    seen = st.st_mtime
    return {"ext": _str(d.get("ext"), 30), "where": where, "t": _time(d.get("t")), "seen": seen,
            "fresh": (now or time.time()) - seen < STALE, "bridge": _num(d.get("bridge"), 0, 1000)}


def _lines(path):
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            if size > MAX_LOG:
                f.seek(size - MAX_LOG)
                f.readline()   # a part line
            raw = f.read(MAX_LOG)
    except OSError:
        return []
    out = []
    for line in raw.decode("utf-8", "replace").splitlines():
        try:
            d = _strict(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def read_sessions(user_dir):
    """[{"t", "event"}] with real times, from session.jsonl."""
    out = []
    for d in _lines(os.path.join(user_dir, FOLDER, "session.jsonl")):
        ev = d.get("event")
        t = _time(d.get("t"))
        if ev in ("game_started", "hood_loaded", "lot_loaded") and t:
            out.append({"t": t, "event": ev})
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
    return {"installed": on, "live": live, "current": on and is_current(user_dir)}


def is_current(user_dir):
    """True if the bridge in the game is this tracker's version (an older one is updated only on the owner's click)."""
    try:
        with open(script_path(user_dir), "rb") as a, open(source(), "rb") as b:
            return a.read() == b.read()
    except OSError:
        return False
