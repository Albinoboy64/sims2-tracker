"""The page's own settings kept with the tracker's data (audit of 8.47, item 39).

The theme, text size, columns, saved views and the rest lived only in the window's own storage, which belongs to the
address including its port: on a day the tracker couldn't have port 8722 they were gone, and the welcome tour started
again. The page still reads its own storage (it needs the theme before anything is drawn) and page/prefs.js keeps
this copy the same. It's one row in tracker.db's settings, so the daily data copies carry it too.

Each change raises `rev`. A page whose own storage has another rev takes what's here.

`used` says whether the window that first sent everything had been used before (plan 303). A window that opened on
another port for the first time has only the page's starting values; kept as if they were the player's, they took the
place of the real ones at the next ordinary start. A used window's settings now take the place of those, and what was
kept before goes under KEY_BEFORE."""
import json
import re

KEY, KEY_BEFORE = "page_prefs", "page_prefs_before"
NAME = re.compile(r"[ -~]{1,120}\Z")
MOST_KEYS, MOST_BYTES = 1000, 1_000_000


def read(store):
    try:
        got = store.setting(KEY)
    except ValueError:   # (a damaged row reads as none)
        got = None
    if not isinstance(got, dict) or not isinstance(got.get("prefs"), dict) or type(got.get("rev")) is not int:
        return {"rev": 0, "prefs": {}}
    return {"rev": got["rev"], "prefs": got["prefs"], **({"used": got["used"]} if type(got.get("used")) is bool else {})}


def change(store, body):
    """Put a page's changes in: `set` {name: value} and, from a page sending everything it has, `whole`
    and `used`; with `over`, the rev it read, a whole set takes the place of what's kept (put under KEY_BEFORE first).
    Returns the new rev, or None for something that isn't right (nothing is changed then)."""
    new = body.get("set")
    if not isinstance(new, dict) or not all(NAME.match(k) for k in new):
        return None
    with store.lock:   # two windows at once: neither loses the other's change
        now = read(store)
        over = body.get("whole") is True and now["rev"] > 0 and type(body.get("over")) is int and body["over"] == now["rev"]
        if body.get("whole") and now["rev"] and not over:
            return 0   # another window was first; this one still has no rev, so it takes what's here at its next start
        prefs = new if over else {**now["prefs"], **new}
        used = body["used"] if body.get("whole") and type(body.get("used")) is bool else now.get("used")
        if len(prefs) > MOST_KEYS or len(json.dumps(prefs)) > MOST_BYTES:
            return None
        if prefs == now["prefs"] and now["rev"] and used == now.get("used"):
            return now["rev"]
        if over:
            store.set_setting(KEY_BEFORE, now)
        store.set_setting(KEY, {"rev": now["rev"] + 1, "prefs": prefs, **({} if used is None else {"used": used})})
        return now["rev"] + 1
