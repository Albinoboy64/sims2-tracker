"""The page's own settings kept with the tracker's data (audit of 8.47, item 39).

The theme, text size, columns, saved views and the rest lived only in the window's own storage, which belongs to the
address including its port: on a day the tracker couldn't have port 8722 they were gone, and the welcome tour started
again. The page still reads its own storage (it needs the theme before anything is drawn) and page/prefs.js keeps
this copy the same. It's one row in tracker.db's settings, so the daily data copies carry it too.

Each change raises `rev`. A page whose own storage has another rev takes what's here."""
import json
import re

KEY = "page_prefs"
NAME = re.compile(r"[ -~]{1,120}\Z")
MOST_KEYS, MOST_BYTES = 1000, 1_000_000


def read(store):
    got = store.setting(KEY)
    if not isinstance(got, dict) or not isinstance(got.get("prefs"), dict) or type(got.get("rev")) is not int:
        return {"rev": 0, "prefs": {}}
    return {"rev": got["rev"], "prefs": got["prefs"]}


def change(store, body):
    """Put a page's changes in: `set` {name: value} and, from a page sending everything it has, `whole`.
    Returns the new rev, or None for something that isn't right (nothing is changed then)."""
    new = body.get("set")
    if not isinstance(new, dict) or not all(NAME.match(k) for k in new):
        return None
    with store.lock:   # two windows at once: neither loses the other's change
        now = read(store)
        if body.get("whole") and now["rev"]:
            return 0   # another window was first; this one still has no rev, so it takes what's here at its next start
        prefs = {**now["prefs"], **new}
        if len(prefs) > MOST_KEYS or len(json.dumps(prefs)) > MOST_BYTES:
            return None
        if prefs == now["prefs"] and now["rev"]:
            return now["rev"]
        store.set_setting(KEY, {"rev": now["rev"] + 1, "prefs": prefs})
        return now["rev"] + 1
