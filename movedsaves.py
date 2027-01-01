"""A game folder that has moved (101, 8.53): a new PC, Documents on another drive, a renamed folder. The tracker keeps a
neighbourhood's notes, history, backups and versions under its game folder's number, so the same saves found somewhere
else used to come up as new and empty. Here the old entry follows its saves to the new place.

By itself only when it's sure (the owner's choice, 23 Dec 2026): the old folder is gone from a drive that's still there,
exactly one other game folder has every one of its neighbourhoods with the same save times, and nothing was typed or
made for that one. Anything less is a question, and a No is remembered. Nothing in the game's folders is touched.

Either way it can be undone for KEEP_DAYS: the old entry's data is kept as it was under "was~<join>~<folder>", and what
the new entry had under "moved~<join>~<folder>" (keys no list of neighbourhoods shows), and Undo puts both back."""
import hashlib
import json
import logging
import os
import re
import threading
import time

import ccsources
import challenges
import discovery
import modchanges
import notices
import safefile
import savebackup
from db import Store, VERSIONED_TABLES, folder_label

log = logging.getLogger("tracker")

SETTING = "moved_saves"
PHOTOS_BACK = 2   # _photos_back's rules a join's notes have been put right by
KEEP_DAYS = 14
LOOK_EVERY = 30          # seconds between looks when nothing has changed
SEEN_EVERY = 3600
SIDE_BY_SIDE = 86400     # found this long before the old one was last there: two games side by side, not a move
HALF_DONE = (".moving", ".tracker-part")   # the tracker's own half-done folders, never read (607: so never waited for)
TIME_SLACK = 2.0         # a USB stick's file system (FAT) keeps times to 2 seconds
OWNER_TABLES = ("notes", "goals", "journal", "challenges")
SAME_SIMS = 0.9          # of the Sims in a neighbourhood's households: played on, a few may have gone
GAME_NOTES = ("bridge_notes", "events_seen")   # how far the notes typed in the game have been taken, a setting for each game folder
SINCE_TABLES = ("plays", "stats", "map_states", "health_line")   # one row a save: these join without doubling anything


def _package_times(folder):
    return [e.stat().st_mtime for e in os.scandir(folder) if e.name.endswith(".package")]


def same_save(folder, stamp, newest=None):
    """True when the save in `folder` is the one read at `stamp` (server.hood_stamp then). `newest` is the newest time
    its packages had then (kept since 8.53); without it, one of the times here has to be `stamp` itself, and no package
    newer. Copying to another drive keeps the files' times but gives the folders new ones, so a newer folder says
    nothing, and a `stamp` that was a folder's time can't be found again."""
    if not stamp:
        return False
    try:
        packages = _package_times(folder)
        folders = [os.path.getmtime(p) for p in (os.path.join(folder, s) for s in ("Characters", "Storytelling")) if os.path.isdir(p)]
    except OSError:
        return False
    if packages and newest:
        return abs(max(packages) - newest) <= TIME_SLACK
    return bool(packages) and max(packages) <= stamp + TIME_SLACK and any(abs(t - stamp) <= TIME_SLACK for t in packages + folders)


def _hoods_in(path):
    """{folder name in capitals: its path} of the neighbourhoods in a game folder."""
    try:
        return {e.name.upper(): e.path for e in os.scandir(os.path.join(path, "Neighborhoods"))
                if e.is_dir() and not e.name.lower().endswith(HALF_DONE) and discovery.has_hood_file(e.path)}
    except OSError:
        return {}


def _drive_there(path):
    drive = os.path.splitdrive(path)[0]
    return bool(drive) and os.path.exists(drive + os.sep)


class MovedSaves:
    """Watches for moved game folders. look() runs inside the watcher's scan; join(), undo() and the rest take the
    scan's lock themselves."""

    def __init__(self, watcher):
        self.w, self.store, self.data_dir = watcher, watcher.store, watcher.data_dir
        self.asking = None       # the question on the page: {"old", "new", "label", "from", "to"}
        self.apart = []          # answered No, and still so: Settings can join them after all
        self._sig, self._looked, self._pruned = None, 0, 0

    # ---------- what's kept
    def _kept(self):
        got = self.store.setting(SETTING) or {}
        return {"seen": got.get("seen") or {}, "no": got.get("no") or [], "joined": got.get("joined") or [],
                "searched": got.get("searched") or []}

    def _keep(self, kept):
        self.store.set_setting(SETTING, kept)

    def _rows(self, sql, *args):
        with self.store.lock:
            return self.store.conn.execute(sql, args).fetchall()

    def _hoods(self, inst):
        a = f"{inst}~"
        return {r["id"][len(a):]: dict(r) for r in self._rows("SELECT id, name, stamp, ingested_at FROM hoods WHERE substr(id,1,?)=?", len(a), a)}

    def _any(self, tables, inst):
        a = f"{inst}~"
        return any(self._rows(f"SELECT 1 FROM {t} WHERE substr(hood,1,?)=? LIMIT 1", len(a), a) for t in tables)

    def _set_there(self, inst):
        """(709) Anything the player sets for a neighbourhood there: who's left out, the founder, turn days."""
        a = f"hood:{inst}~"
        return any(r["key"].rsplit(":", 1)[1] in Store.HOOD_PREFS for r in self._rows("SELECT key FROM settings WHERE substr(key,1,?)=?", len(a), a))

    def _made(self, inst):
        """Versions made and custom content put aside for a game folder: work that belongs to that entry."""
        a = f"{inst}~"
        rows = self._rows("SELECT id, state FROM versions WHERE substr(home,1,?)=? ORDER BY id", len(a), a)
        aside = modchanges.Changes(self.data_dir).status(inst)
        return [[r["id"], r["state"]] for r in rows] + ([["aside", aside["made"], len(aside["actions"])]] if aside else [])

    def note_read(self, key, path):
        """A save was just read: the newest time of its packages, which a copy to another drive keeps."""
        try:
            times = _package_times(path)
            if times:
                self.store.set_setting(f"hood:{key}:package_time", max(times))
        except OSError:
            pass

    def _newest(self, key):
        return self.store.setting(f"hood:{key}:package_time")

    def _note_all(self, insts, hood_stamp):
        """The same for saves read before 8.53, once each, while they're still the save that was read."""
        for i in insts:
            if i["available"] and i["enabled"] and not i["hidden"]:
                found = _hoods_in(i["path"])
                for f, h in self._hoods(i["id"]).items():
                    key, path = f"{i['id']}~{f}", found.get(f.upper())
                    if path and self._newest(key) is None and h["stamp"] == hood_stamp(path):
                        self.note_read(key, path)

    @staticmethod
    def _typed(data):
        """(701) A challenge without what the tracker works out itself as it's looked at or a save is read (the most family
        friends, the goals met, a finished one's kept result): written after a join, those were taken for something typed since."""
        try:
            c = challenges.validate(challenges.upgrade(challenges.validate(json.loads(data))))
        except (ValueError, KeyError, TypeError, AttributeError):
            return data
        return json.dumps({k: v for k, v in c.items() if k not in ("friends_max", "met", "frozen")}, sort_keys=True)

    def _untouched(self, was, key):
        """Whether what was typed for it is as it was then (`was`: from _print, which before 8.64 took a challenge whole)."""
        return was[1] in (self._print(key)[1], self._print(key, whole=True)[1])

    def _print(self, key, whole=False):
        """What a neighbourhood's data is like now: its save, and everything typed for it."""
        h = hashlib.sha256()
        with self.store.lock:
            row = self.store.conn.execute("SELECT stamp FROM hoods WHERE id=?", (key,)).fetchone()
            for t in OWNER_TABLES:
                rows = [tuple(self._typed(v) if (t, k) == ("challenges", "data") and not whole else v for k, v in dict(r).items() if not (k == "hood" or k == "id" and t == "journal"))
                        for r in self.store.conn.execute(f"SELECT * FROM {t} WHERE hood=?", (key,))]
                h.update(repr((t, sorted(rows, key=repr))).encode("utf-8", "replace"))
        return [row["stamp"] if row else None, h.hexdigest()]

    # ---------- looking
    def look(self):
        """One look, in the watcher's scan before it reads anything. Never raises: a scan goes on without it."""
        try:
            self._look()
        except Exception:  # noqa: BLE001
            log.exception("Couldn't check whether a game folder has moved")

    def _look(self):
        now, insts = time.time(), self.store.instances()
        if now - self._pruned > SEEN_EVERY:
            self._pruned = now
            self._photos_back()
            self._prune(now)
            self._note_all(insts, self.w.stamp_of)
            kept = self._kept()
            kept["seen"].update({str(i["id"]): now for i in insts if i["available"]})
            self._keep(kept)
        gone = [i for i in insts if not i["available"] and i["enabled"] and not i["hidden"] and i["hood_count"]]
        there = [i for i in insts if i["available"] and i["enabled"] and not i["hidden"]]
        if threading.current_thread() is self.w:   # (not in tests, which would search the real PC)
            self._search(gone, there)
        if not gone or not there:
            self._say(None, [])
            self._sig = None
            return
        sig = [(i["id"], i["path"], i["available"], i["hood_count"]) for i in gone + there]
        if sig == self._sig and now - self._looked < LOOK_EVERY:
            return
        self._sig, self._looked = sig, now
        kept = self._kept()
        no = {(a, b) for a, b in kept["no"]}
        pairs = [(old, new, sure, found) for old in gone for new, sure, found in self._matches(old, there, kept)]
        ask, apart, waiting, spare = None, [], set(), None
        likely = [p for p in pairs if p[2] is not None]
        for old, new, sure, found in pairs:
            q = {"old": old["id"], "new": new["id"], "label": old["label"], "from": old["path"], "to": new["path"],
                 **found, "of": len(self._hoods(old["id"])),
                 "typed": self._any(OWNER_TABLES, new["id"]) or self._set_there(new["id"])}
            if (old["id"], os.path.normcase(new["path"])) in no:
                apart.append(q)
                continue
            if sure is None:   # (706: too different to ask about, but the player may know better: offered in Settings)
                if self._read(new):
                    apart.append({**q, "maybe": True})
                continue
            alone = sum(p[0] is old for p in likely) == 1 and sum(p[1] is new for p in likely) == 1
            if sure and alone and self._quiet():
                self._join(old, new, by_itself=True)
                self._sig = None
                self._say(None, [])
                return
            if ask is None and old["id"] not in waiting:
                if self._read(new):
                    ask = q
                elif not self._unreadable(new):   # (503) the likeliest place is still being read: no asking about another meanwhile
                    waiting.add(old["id"])
                elif spare is None and self._some_same(old, new):   # (627) what can't be read there never will be: asked by the rest,
                    spare = q                                       # if nowhere that can all be read is as good
        if ask is None and spare and spare["old"] not in waiting:
            ask = spare
        self._say(ask, apart)

    def _search(self, gone, there):
        """A folder that has just gone missing is looked for once each time: the usual places at once, then every drive,
        unless its own drive is gone too (418: an unplugged USB drive, not a move)."""
        kept = self._kept()
        back = {i["id"] for i in there}
        searched = [i for i in kept["searched"] if i not in back]
        fresh = {i["id"]: i["path"] for i in gone if i["id"] not in searched}
        if fresh:
            self.w.find_locations()
            if any(_drive_there(p) for p in fresh.values()):
                self.w.start_deep_scan()
        if fresh or searched != kept["searched"]:
            kept["searched"] = searched + list(fresh)
            self._keep(kept)

    def _say(self, ask, apart):
        if (ask, apart) != (self.asking, self.apart):
            self.asking, self.apart = ask, apart
            notices.notify(notices.GAME_FOLDER, why="moved saves")   # the page asks for its lists again

    def _quiet(self):
        """Nothing else is changing versions or backups (a backup's folder may have to move)."""
        return not self.w.backing_up and not (self.w.versions.job or {}).get("running") and not self.w.versions.journal.unsettled()

    def _read(self, new):
        """Every neighbourhood in the new place has been read, so the question can go by their names."""
        return set(_hoods_in(new["path"])) <= {f.upper() for f in self._hoods(new["id"])}

    def _unreadable(self, new):
        """What hasn't been read there can't be for now (damaged, or stored online only)."""
        left = set(_hoods_in(new["path"])) - {f.upper() for f in self._hoods(new["id"])}
        return left <= {k.split("~", 1)[1].upper() for k in (*self.w._read_failed, *self.w.online_only) if k.startswith(f"{new['id']}~")}

    def _some_same(self, old, new):
        """Whether at least one neighbourhood there is known to be the old one's: read, and with most of its Sims, or a save
        with the same time. (What hasn't been read is only taken as the same by _matches.)"""
        found, mine = _hoods_in(new["path"]), {f.upper(): f for f in self._hoods(new["id"])}
        for f, had in self._hoods(old["id"]).items():
            if f.upper() in mine:
                homes = self._housed(f"{old['id']}~{f}")
                if homes and len(homes & self._sims(f"{new['id']}~{mine[f.upper()]}")) >= len(homes) / 2:
                    return True
            elif f.upper() in found and same_save(found[f.upper()], had["stamp"], self._newest(f"{old['id']}~{f}")) \
                    and self._tells(old["id"], f, found[f.upper()]):
                return True
        return False

    def _matches(self, old, there, kept):
        """[(game folder, sure, {"here", "sims"})] that may be where `old` is now, the best first: sure ones, then by how many of
        the neighbourhoods are there with the same save or played on from it, then by their Sims (604: a new game folder has
        the same folder names, and with all of them beat the real place), then by how many are there at all (503)."""
        had = self._hoods(old["id"])
        homes = {f: self._housed(f"{old['id']}~{f}") for f in had}
        last = max([kept["seen"].get(str(old["id"]), 0)] + [h["ingested_at"] or 0 for h in had.values()])
        beside = lambda new: (new["found"] or 0) < last - SIDE_BY_SIDE   # noqa: E731   (both were there for a while)
        out = []
        for new in there:
            found, mine = _hoods_in(new["path"]), self._hoods(new["id"])
            both = [f for f in had if f.upper() in found]
            if not both:
                continue
            same = [f for f in both if same_save(found[f.upper()], had[f]["stamp"], self._newest(f"{old['id']}~{f}"))]
            told = [f for f in same if self._tells(old["id"], f, found[f.upper()])]
            names = {f.upper(): h["name"] for f, h in mine.items()}
            share, there_now, on = {}, 0, []
            for f in both:
                if f.upper() in names and f not in same:
                    left = homes[f] & self._sims(f"{new['id']}~{next(m for m in mine if m.upper() == f.upper())}")
                    share[f] = len(left) / len(homes[f]) if homes[f] else float(names[f.upper()] == had[f]["name"])
                    there_now += len(left)
                else:   # (the same save, or not read yet: taken as the same until it is, and nothing is asked before then)
                    share[f] = 1.0
                    there_now += len(homes[f])
                if f not in told and share[f] >= SAME_SIMS and self._played_on(old["id"], f, had[f], found[f.upper()]):
                    on.append(f)
            is_it = [f for f in both if share[f] >= 0.5]
            count = {"here": len(is_it), "sims": [there_now, sum(len(homes[f]) for f in both)]}
            rank = (len(told) + len(on), len(told), sum(share[f] for f in both if f in told or self._played(old["id"], f, had[f])), len(both))
            if told and len(same) == len(had):
                bare = not self._any(OWNER_TABLES, new["id"]) and not self._made(new["id"])
                out.append((new, bare and _drive_there(old["path"]) and not beside(new), count, *rank))   # (405) two copies kept side by side: asked
                continue
            if beside(new) and not told:
                continue   # two games, not a move
            if not is_it:   # other neighbourhoods that only share a folder name; with some of the same Sims, perhaps the same ones much changed
                if there_now:
                    out.append((new, None, {"here": len(both), "sims": count["sims"]}, *rank))
                continue
            out.append((new, False, count, *rank))
        return [m[:3] for m in sorted(out, key=lambda m: (m[1] is not None, bool(m[1]), *m[3:]), reverse=True)]

    def _sims(self, key):
        return {r["guid"] for r in self._rows("SELECT guid FROM sims WHERE hood=? AND gone=0", key)}

    def _housed(self, key):
        """The Sims in its households. The rest may be in every neighbourhood: the game puts the same strangers in them all."""
        rows = self._rows("SELECT members FROM families WHERE hood=? AND household=1 AND present=1", key)
        return {g for r in rows for g in json.loads(r["members"] or "[]")} & self._sims(key)

    def _played(self, inst, folder, had):
        """Whether the old entry's save was one the game had written, not its own untouched copy."""
        key = f"{inst}~{folder}"
        if self._rows("SELECT 1 FROM plays WHERE hood=? LIMIT 1", key):
            return True
        original = self.w.versions.maxis_originals(inst).get(folder.upper())
        if original:
            try:
                return abs((self._newest(key) or had["stamp"] or 0) - max(_package_times(original))) > TIME_SLACK
            except (OSError, ValueError):
                return False
        return not re.fullmatch(r"[A-Z]00\d", folder.upper())

    def _played_on(self, inst, folder, had, path):
        """A save here that can have come from the old entry's: that one was played, and this isn't older."""
        try:
            return self._played(inst, folder, had) and max(_package_times(path)) >= (self._newest(f"{inst}~{folder}") or had["stamp"] or 0) - TIME_SLACK
        except (OSError, ValueError):
            return False

    def _tells(self, inst, folder, path):
        """A save time says something only when the game wrote it: an untouched Pleasantview has the time of the
        game's own copy, the same in every game folder."""
        if self._rows("SELECT 1 FROM plays WHERE hood=? LIMIT 1", f"{inst}~{folder}"):
            return True
        original = self.w.versions.maxis_originals(inst).get(folder.upper())
        if original:
            try:
                return abs(max(_package_times(path)) - max(_package_times(original))) > TIME_SLACK
            except (OSError, ValueError):
                return False
        return not re.fullmatch(r"[A-Z]00\d", folder.upper())

    # ---------- the data, in one step with the store's lock held and a transaction open
    def _drop(self, c, key):
        for t in VERSIONED_TABLES:
            c.execute(f"DELETE FROM {t} WHERE hood=?", (key,))
        c.execute("DELETE FROM hoods WHERE id=?", (key,))
        a = f"hood:{key}:"
        c.execute("DELETE FROM settings WHERE substr(key,1,?)=? OR key=?", (len(a), a, f"backup_stamp:{key}"))

    def _move(self, c, old, new):
        self._drop(c, new)
        for t in VERSIONED_TABLES:
            c.execute(f"UPDATE {t} SET hood=? WHERE hood=?", (new, old))
        c.execute("UPDATE hoods SET id=? WHERE id=?", (new, old))
        self.store._settings_move(old, new)

    def _called(self, c, inst, was, now):
        """A neighbourhood's folder name with other capitals (Windows takes them as one)."""
        if was != now:
            self._move(c, f"{inst}~{was}", f"{inst}~{now}")
            c.execute("UPDATE versions SET home=? WHERE home=?", (f"{inst}~{now}", f"{inst}~{was}"))

    def _add(self, c, src, dst, tables=VERSIONED_TABLES, how="REPLACE", since=None):
        for t in tables:
            cols = [r["name"] for r in c.execute(f"PRAGMA table_info({t})") if not (r["name"] == "id" and t in ("changes", "journal"))]
            if t == "journal":
                self._add_notes(c, src, dst, cols)
                continue
            c.execute(f"INSERT OR {how} INTO {t} ({', '.join(cols)}) SELECT {', '.join('?' if n == 'hood' else n for n in cols)} "
                      f"FROM {t} WHERE hood=?" + (" AND stamp>?" if since is not None else ""), (dst, src) + ((since,) if since is not None else ()))

    @staticmethod
    def _add_notes(c, src, dst, cols):
        """(509) A note both places have, from a join undone since, comes once (530: with its photos, a column added since). One
        edited in either place is still that note, and the later wording stays (606)."""
        have = {}
        for b in c.execute("SELECT * FROM journal WHERE hood=? ORDER BY id", (dst,)).fetchall():
            have.setdefault((b["subject"], b["created"]), []).append(b)
        edited = lambda n: (n["updated"] or 0) != (n["created"] or 0)   # noqa: E731
        for a in c.execute("SELECT * FROM journal WHERE hood=? ORDER BY id", (src,)).fetchall():
            twins = have.get((a["subject"], a["created"]), [])
            b = next((b for b in twins if b["text"] == a["text"]), None) or next((b for b in twins if edited(a) or edited(b)), None)
            if b is None:
                c.execute(f"INSERT INTO journal ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [dst if n == "hood" else a[n] for n in cols])
            else:
                twins.remove(b)   # (two notes written at the same moment, one edited: one each)
                if (a["updated"] or 0) > (b["updated"] or 0):
                    c.execute("UPDATE journal SET text=?, updated=?, pics=? WHERE id=?", (a["text"], a["updated"], a["pics"], b["id"]))

    def _photos_back(self):
        """(530) 8.60 left the photos off written notes as it joined two folders, and off the copies kept for Undo. Both still
        have what the other lost, so each such join is put right once. The player's own notes only if they haven't been changed
        since; the kept copy of one that has (710) by who it's on and when it was written. Notes alike in every way go in order (711)."""
        kept = self._kept()
        todo = [r for r in kept["joined"] if r.get("photos") != PHOTOS_BACK]   # (981: 8.61 to 8.67 marked theirs True, and missed 710 and 711)
        if not todo:
            return

        def lined_up(c, hood, fields, before=None):
            """before: when they were joined, for the player's own notes (1009): a photo taken since wasn't on the note then, so the
            kept copy doesn't get it. (An old photo put on an edited note since can't be told apart, and is.)"""
            since = {r["name"] for r in c.execute("SELECT name FROM pictures WHERE hood=? AND taken>?", (hood, before))} if before else ()
            out = {}
            for r in map(dict, c.execute("SELECT id, subject, text, created, updated, pics FROM journal WHERE hood=? ORDER BY id", (hood,)).fetchall()):
                if since and r["pics"]:
                    was = [p for p in json.loads(r["pics"]) if p not in since]
                    r["pics"] = json.dumps(was) if was else None
                out.setdefault(tuple(r[f] for f in fields), []).append(r)
            return out
        alike = ("subject", "text", "created", "updated")
        with self.store.lock, self.store.conn as c:
            for rec in todo:
                for f in self._hoods(rec["old"]):
                    live = f"{rec['old']}~{f}"
                    untouched = f in rec["hoods"] and rec["hoods"][f][0] == self._print(live)[0] and self._untouched(rec["hoods"][f], live)
                    at = {kind: [r["id"] for r in self._rows("SELECT id FROM hoods WHERE id=? COLLATE NOCASE", f"{kind}~{rec['id']}~{f}")] for kind in ("was", "moved")}
                    for src, dst, fields in [(m, live, alike) for m in at["moved"]] + [(live, w, by) for w in at["was"] for by in (alike, ("subject", "created"))]:
                        had, want = lined_up(c, src, fields, rec["at"] if src == live else None), lined_up(c, dst, fields)
                        for k, rows in want.items():
                            from_ = had.get(k, [])
                            if len(from_) != len(rows) and len({a["pics"] for a in from_}) == 1:   # (not one for one, but all with the same photos)
                                from_ = from_[:1] * len(rows)
                            if len(from_) == len(rows):
                                for a, b in zip(from_, rows):
                                    if a["pics"] is not None and b["pics"] is None:
                                        c.execute("UPDATE journal SET pics=? WHERE id=?", (a["pics"], b["id"]))
                    if untouched:
                        rec["hoods"][f] = self._print(live)   # (Undo goes by it: this isn't something typed since)
                rec["photos"] = PHOTOS_BACK
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (SETTING, json.dumps(kept)))

    @staticmethod
    def _order(c, key):
        """The rotation order the player arranged, first to last (Store.set_rotation_order), or []."""
        rows = c.execute("SELECT key, value FROM notes WHERE hood=? AND field='rotation' AND key LIKE 'family:%'", (key,)).fetchall()
        return [r["key"] for r in sorted(rows, key=lambda r: (int(r["value"]) if str(r["value"]).isdigit() else 10 ** 6, r["key"]))]

    def _one_order(self, c, key, was, new):
        """(508) Two arranged orders made one: the new place's, then the households only the old one had. Adding the numbers
        household by household gave two the same."""
        if new:
            for n, k in enumerate(new + [k for k in was if k not in new], 1):
                c.execute("INSERT OR REPLACE INTO notes VALUES (?,?,'rotation',?)", (key, k, str(n)))

    # ---------- (603) both places with an answer: the new one's is kept (the owner's choice, 24 Dec 2026)
    @staticmethod
    def _heirs(c, key):
        return {r["key"] for r in c.execute("SELECT key FROM notes WHERE hood=? AND field='heir' AND value='Yes'", (key,))}

    def _one_heir(self, c, key, parked, was, new):
        """A generation the new place has an heir in loses the one marked in the old. Sims of one generation: the same step
        from the founder, or, with no founder, a parent in common. Returns whether any went."""
        if not new or not was - new:
            return False
        sims = {r["guid"]: {"tree": json.loads(r["data"]).get("tree") or {}} for r in c.execute("SELECT guid, data FROM sims WHERE hood IN (?,?) ORDER BY hood=?", (key, parked, parked))}
        founder = c.execute("SELECT value FROM settings WHERE key=?", (f"hood:{key}:legacy_founder",)).fetchone()
        step = {g: n for g, (_, n) in challenges.legacy_roles(sims, json.loads(founder["value"]), {}).items()} if founder else {}
        parents = lambda g: set((sims.get(g) or {"tree": {}})["tree"].get("parents") or [])   # noqa: E731
        gone = [g for g in was - new if any(step[g] == step[n] if g in step and n in step else parents(g) & parents(n) for n in new)]
        c.executemany("DELETE FROM notes WHERE hood=? AND key=? AND field='heir'", [(key, g) for g in gone])
        return bool(gone)

    def _join_prefs(self, c, src, dst):
        """Who's left out, the founder, turn days and the rest the player sets for a neighbourhood. Kept item by item where a setting
        has several (a household's turn days, a round's start), so nothing only the old place had is lost."""
        clash = False
        for name in Store.HOOD_PREFS:
            rows = [c.execute("SELECT value FROM settings WHERE key=?", (f"hood:{k}:{name}",)).fetchone() for k in (dst, src)]
            if not rows[1]:
                continue
            new = json.loads(rows[1]["value"])
            if rows[0]:
                old = json.loads(rows[0]["value"])
                if name == "round_breaks":
                    new = sorted({*old, *new})
                elif name == "round_skips":
                    new = sorted({(v["fam"], v["at"]): v for v in old + new}.values(), key=lambda v: v["at"])[-500:]
                elif name in ("turn_days_fam", "checklist"):
                    clash |= any(old[k] != new[k] for k in old if k in new)
                    new = {**old, **new}
                else:
                    clash |= old != new
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"hood:{dst}:{name}", json.dumps(new)))
        return clash

    def _join_goals(self, c, src, dst, rec):
        """Challenges and goals. A Sim's goal with the same name in both is the new place's, and a household has one set of goals, not
        two. Its running challenge is the new place's too; the old one's is finished, not lost, and counted in `rec` so the player is told (707)."""
        clash, now = False, time.time()
        same = lambda i: ((i.get("opts") or {}).get("sim"), (i.get("label") or "").strip().casefold())   # noqa: E731
        for r in c.execute("SELECT * FROM challenges WHERE hood=? ORDER BY created", (src,)).fetchall():
            c.execute("INSERT OR REPLACE INTO challenges VALUES (?,?,?,?,?,?)", (dst, r["id"], r["fam_id"], r["created"], r["ended"], r["data"]))   # (the same one in both, after an Undo: the later copy)
            if r["ended"] is not None:
                continue
            for o in c.execute("SELECT id, data FROM challenges WHERE hood=? AND fam_id=? AND ended IS NULL AND id<>?", (dst, r["fam_id"], r["id"])).fetchall():
                try:
                    mine, was = json.loads(c.execute("SELECT data FROM challenges WHERE hood=? AND id=?", (dst, r["id"])).fetchone()["data"]), json.loads(o["data"])
                    named = {same(i): i for i in mine["items"] if i.get("kind") == "sim_goal"}
                    twice = [i for i in was["items"] if i.get("kind") == "sim_goal" and same(i) in named]
                    for i in twice:
                        n, met = named[same(i)], (was.get("met") or {}).pop(i["id"], None)
                        if n["opts"].get("rule") != i["opts"].get("rule"):
                            clash = True
                        elif met is not None:   # (the same goal: the day it came true first)
                            mine.setdefault("met", {})[n["id"]] = min(met, (mine.get("met") or {}).get(n["id"]) or met)
                    was["items"] = [i for i in was["items"] if i not in twice]
                    holds = [x.get("preset") == challenges.GOALS for x in (was, mine)]
                    if holds[1] and not holds[0]:   # a real challenge there, only goals here: they go into it
                        stay, go, data = o["id"], r["id"], challenges.take_goals(was, mine)
                    else:
                        stay, go, data = r["id"], o["id"], challenges.take_goals(mine, was)
                    left = None
                    if not any(holds):
                        clash = True
                        moved = {i["id"] for i in was["items"] if i.get("kind") == "sim_goal"}
                        left = challenges.validate({**was, "ended": now, "items": [i for i in was["items"] if i["id"] not in moved],
                                                    "met": {k: v for k, v in (was.get("met") or {}).items() if k not in moved}})
                except (ValueError, TypeError, KeyError, AttributeError) as e:   # (too many for one, or one that can't be read: both stay)
                    log.warning("Two sets of goals for a household couldn't be made one: %r", e)
                    continue
                c.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(data), dst, stay))
                if left:
                    rec["ended"] = rec.get("ended", 0) + 1
                    c.execute("UPDATE challenges SET ended=?, data=? WHERE hood=? AND id=?", (now, json.dumps(left), dst, go))
                else:
                    c.execute("DELETE FROM challenges WHERE hood=? AND id=?", (dst, go))
                if stay != r["id"]:
                    break
        return clash

    def spared(self, key):
        """(602) Backups of a neighbourhood that Undo of a join would give back: none is cleared out while it can be undone."""
        inst, _, f = key.partition("~")
        return {b for r in self._kept()["joined"] if str(r["old"]) == inst for had in (r["backups"], r.get("theirs") or {}) for x, names in had.items()
                if x.upper() == f.upper() for b in names}

    def _add_timeline(self, c, src, dst, since):
        """(404) The new place's Timeline since the save the old one stopped at. The next reading compares that same old
        save with today's, so it's told (`joined`) to leave out what these lines already say."""
        cols = [r["name"] for r in c.execute("PRAGMA table_info(changes)") if r["name"] not in ("id", "hood")]
        n = c.execute(f"INSERT INTO changes (hood, {', '.join(cols)}) SELECT ?, {', '.join(cols)} FROM changes a WHERE hood=? AND stamp>? "
                      "AND source NOT IN ('past', 'template', 'copy') AND NOT EXISTS (SELECT 1 FROM changes b WHERE b.hood=? AND b.stamp=a.stamp AND b.subject IS a.subject "
                      "AND b.field IS a.field AND b.old IS a.old AND b.new IS a.new) ORDER BY id", (dst, src, since, dst)).rowcount   # (509)
        if n > 0:
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"hood:{dst}:joined", json.dumps(since)))

    def _copy(self, c, src, dst):
        self._drop(c, dst)
        self._add(c, src, dst)
        cols = [r["name"] for r in c.execute("PRAGMA table_info(hoods)")]
        c.execute(f"INSERT INTO hoods ({', '.join(cols)}) SELECT {', '.join('?' if n == 'id' else n for n in cols)} FROM hoods WHERE id=?", (dst, src))
        self.store._settings_move(src, dst, copy=True)

    # ---------- joining
    def _join(self, old, new, by_itself):
        rec = {"id": int(time.time() * 1000), "at": time.time(), "old": old["id"], "label": old["label"], "from": old["path"], "to": new["path"],
               "by_itself": by_itself, "photos": PHOTOS_BACK, "told": not by_itself}   # (the player who said yes knows: Undo is in Settings)
        o, n = old["id"], new["id"]
        had, mine = self._hoods(o), self._hoods(n)
        names = {f.upper(): f for f in had}
        here = {k: os.path.basename(p) for k, p in _hoods_in(new["path"]).items()}
        kept = self._kept()
        rec["backups"] = {f: self._backup_names(f"{o}~{f}") for f in had}
        rec["theirs"], rec["clash"] = {f: self._backup_names(f"{n}~{f}") for f in mine}, False
        links = [self._links_of(o), self._links_of(n)]   # (611) in a setting of their own: a long list, and only Undo wants it
        if old["label"] in (folder_label(old["path"]), folder_label(old["path"]) + " (a copy)"):   # (420) the old folder's name, not one the player gave it
            rec["called"] = folder_label(new["path"])
        store = self.store
        with store.lock, store.conn as c:
            for r in [r for r in kept["joined"] if r["old"] in (o, n)]:   # only the last move of a game folder can be undone
                self._forget(c, r)
                kept["joined"].remove(r)
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"moved_links:{rec['id']}", json.dumps(links)))
            rec["new"] = dict(c.execute("SELECT * FROM instances WHERE id=?", (n,)).fetchone())
            for f in had:
                self._copy(c, f"{o}~{f}", f"was~{rec['id']}~{f}")
                c.execute("INSERT OR REPLACE INTO settings SELECT ?, value FROM settings WHERE key=?", (f"backup_stamp:was~{rec['id']}~{f}", f"backup_stamp:{o}~{f}"))
            for f in mine:
                parked, key = f"moved~{rec['id']}~{f}", f"{o}~{names.get(f.upper(), f)}"
                self._move(c, f"{n}~{f}", parked)
                if f.upper() in names:   # what was typed and played in the new place since joins what was there
                    since = had[names[f.upper()]]["stamp"] or 0
                    was, heirs = self._order(c, key), self._heirs(c, key)
                    rec["clash"] |= bool(c.execute("SELECT 1 FROM notes a JOIN notes b ON b.hood=? AND b.key=a.key AND b.field=a.field AND b.value<>a.value "
                                                   "WHERE a.hood=? AND a.field<>'rotation' LIMIT 1", (parked, key)).fetchone())
                    self._add(c, parked, key, ("notes", "goals"))   # (ratings: the new place's, as nothing says when they were given; written notes are the journal's, all kept)
                    self._one_order(c, key, was, self._order(c, parked))
                    for clash in (self._join_prefs(c, parked, key), self._one_heir(c, key, parked, heirs, self._heirs(c, parked)), self._join_goals(c, parked, key, rec)):   # (603)
                        rec["clash"] |= clash
                    self._add(c, parked, key, ("journal", "pictures", "face_stages"), "IGNORE")
                    self._add(c, parked, key, SINCE_TABLES, "IGNORE", since=since)
                    self._add_timeline(c, parked, key, since)
                else:
                    self._copy(c, parked, key)
                c.execute("INSERT OR REPLACE INTO settings SELECT ?, value FROM settings WHERE key=?", (f"backup_stamp:{key}", f"backup_stamp:{parked}"))   # (602) that save has its backup already
            said = {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM settings WHERE key IN (?,?,?,?)", [f"{k}:{i}" for k in GAME_NOTES for i in (o, n)])}
            rec["said"] = {k: [said.get(f"{k}:{o}"), said.get(f"{k}:{n}")] for k in GAME_NOTES}
            for f in had:   # (419) a folder whose name has other capitals now: one entry, under the name it has there
                self._called(c, o, f, here.get(f.upper(), f))
            for k in GAME_NOTES:   # notes typed in the game are taken once
                c.execute("UPDATE OR REPLACE settings SET key=? WHERE key=?", (f"{k}:{o}", f"{k}:{n}"))
            c.execute("DELETE FROM instances WHERE id=?", (n,))
            c.execute("UPDATE instances SET path=?, label=? WHERE id=?", (new["path"], rec.get("called", old["label"]), o))
            rec["hoods"] = {f: self._print(f"{o}~{f}") for f in self._hoods(o)}
            rec["made"] = self._made(o)
            kept["joined"].append(rec)
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (SETTING, json.dumps(kept)))
        self._downloads(o, old["path"], new["path"])
        for f in mine:
            self._bring_backups(f"{n}~{f}", f"{o}~{names.get(f.upper(), f)}")
        self._links(n, o)
        self._changed()
        log.info("The saves of %s moved from %s to %s: %s", old["label"], old["path"], new["path"],
                 "followed by itself (same save times)" if by_itself else "joined on the player's answer")

    def _backup_names(self, key):
        try:
            return sorted(os.listdir(savebackup.folder_for(self.data_dir, key)))
        except OSError:
            return []

    def _bring_backups(self, src, dst, but=()):
        """Backups follow their neighbourhood, one rename each; never over another."""
        a, b = (savebackup.folder_for(self.data_dir, k) for k in (src, dst))
        for name in self._backup_names(src):
            if name in but or os.path.exists(os.path.join(b, name)):
                continue
            try:
                os.makedirs(b, exist_ok=True)
                os.rename(os.path.join(a, name), os.path.join(b, name))
            except OSError as e:
                log.warning("Couldn't move the backup %s: %s", name, e)

    def _downloads(self, inst, was, now):
        """Custom content put aside remembers the Downloads folder it came from: that moved too."""
        ch = modchanges.Changes(self.data_dir)
        folder = ch._open_dir(inst)
        try:
            state = ch._state(folder) if folder else None
            if state and os.path.normcase(state["downloads"]).startswith(os.path.normcase(was) + os.sep):
                state["downloads"] = now + state["downloads"][len(was):]
                ch._save(folder, state)
        except (OSError, ValueError, KeyError) as e:
            log.warning("Couldn't note the new Downloads folder for the files put aside: %s", e)

    def _links_of(self, inst):
        try:
            return safefile.read_list(os.path.join(self.data_dir, ccsources.FILE_NAME), {}, "the list of where custom content came from").get(f"game-{inst}")
        except (OSError, ValueError):
            return None

    def _links_apart(self, o, n, was):
        """(419) Undo: each entry's links as they were, and those made since with the new place."""
        path = os.path.join(self.data_dir, ccsources.FILE_NAME)
        try:
            data = safefile.read_list(path, {}, "the list of where custom content came from")
            before = dict(data)
            both = {**(was[0] or {}), **(was[1] or {})}
            since = {k: v for k, v in (data.get(f"game-{o}") or {}).items() if both.get(k) != v}
            for i, links in ((o, was[0]), (n, {**(was[1] or {}), **since} or None)):
                if links is None:
                    data.pop(f"game-{i}", None)
                else:
                    data[f"game-{i}"] = links
            if data != before:
                safefile.write_json(path, data, indent=1)
        except (OSError, ValueError) as e:
            log.warning("Couldn't put back the list of where custom content came from: %s", e)

    def _links(self, src, dst):
        """Where custom content came from: the new entry's links join the old one's."""
        path = os.path.join(self.data_dir, ccsources.FILE_NAME)
        try:
            data = safefile.read_list(path, {}, "the list of where custom content came from")
            extra = data.get(f"game-{src}")
            if extra:
                data[f"game-{dst}"] = {**data.get(f"game-{dst}", {}), **extra}
                safefile.write_json(path, data, indent=1)
        except (OSError, ValueError) as e:
            log.warning("Couldn't join the list of where custom content came from: %s", e)

    def _changed(self):
        for name in ("_paths_seen", "_codes", "_events_hoods"):
            self.w.__dict__.pop(name, None)
        self._sig = None
        notices.notify(notices.GAME_FOLDER, why="moved saves")

    # ---------- the page's side
    def state(self):
        """For the page: the question, the moves that can still be undone, and the pairs kept apart."""
        return {"ask": self.asking, "apart": self.apart,
                "joined": [{**{k: r[k] for k in ("id", "at", "old", "label", "from", "to", "by_itself", "told")}, "clash": r.get("clash", False), "backups": any(names for had in (r["backups"], r.get("theirs") or {}) for names in had.values()), "ended": r.get("ended", 0), "until": r["at"] + KEEP_DAYS * 86400}
                           for r in self._kept()["joined"]]}

    def answer(self, action, body):
        """What the player pressed. Raises ValueError with the reason when it can't be done."""
        if action == "seen":
            with self.w.scan_lock:
                kept = self._kept()
                for r in kept["joined"]:
                    r["told"] = r["told"] or r["id"] == body.get("id")
                self._keep(kept)
            return
        doing = "undo it" if action == "undo" else "join them" if action == "yes" else "save that"
        if not self.w.scan_lock.acquire(timeout=60):
            raise ValueError(f"Couldn't {doing}: the tracker is still reading your saves. Try again in a minute.")
        try:
            if action == "undo":
                self._busy(doing)
                self._undo(next((r for r in self._kept()["joined"] if r["id"] == body.get("id")), None))
                return
            q = next((q for q in [self.asking, *self.apart] if q and q["old"] == body.get("old") and q["new"] == body.get("new")), None)
            insts = {i["id"]: i for i in self.store.instances()}
            old, new = insts.get(body.get("old")), insts.get(body.get("new"))
            if not q or not old or not new or old["available"] or not new["available"]:
                raise ValueError(f"Couldn't {doing}: the folders have changed since. Look again in Settings, under Game folders & packs.")
            if action == "no":
                kept = self._kept()
                kept["no"].append([old["id"], os.path.normcase(new["path"])])
                self._keep(kept)
            else:
                self._busy(doing)
                if self._made(new["id"]):
                    raise ValueError("Couldn't join them: versions have been made or custom content set aside in the new folder, and those can't be joined. "
                                     "Undo or delete them first, then try again.")
                self._join(old, new, by_itself=False)
            self._sig = None
            self.asking = None
            self._look()
        finally:
            self.w.scan_lock.release()

    def _busy(self, doing):
        if not self._quiet():
            raise ValueError(f"Couldn't {doing}: the tracker is busy with a backup or a version. Try again in a minute.")

    def _undo(self, rec):
        """Both entries as they were. Whatever was read or typed since goes with the new place."""
        if not rec:
            raise ValueError("Couldn't undo it: that move is no longer kept.")
        o, n = rec["old"], rec["new"]["id"]
        if self._made(o) != rec["made"]:
            raise ValueError("Couldn't undo it: versions or custom content have been changed since. Undo those first, then try again.")
        back = next((i for i in self.store.instances() if os.path.normcase(i["path"]) == os.path.normcase(rec["from"])), None)
        if back and (self._any(OWNER_TABLES, back["id"]) or self._made(back["id"])):
            raise ValueError("Couldn't undo it: the old folder is back, with notes of its own since.")
        kept = self._kept()
        kept["joined"] = [r for r in kept["joined"] if r["id"] != rec["id"]]
        kept["no"].append([o, os.path.normcase(rec["to"])])
        links = rec.get("links") or self.store.setting(f"moved_links:{rec['id']}")
        now, files = self._hoods(o), _hoods_in(rec["to"])
        returned = self._hoods(back["id"]) if back else {}
        parked = {r["id"].split("~", 2)[2].upper(): r["id"] for r in self._rows("SELECT id FROM hoods WHERE id LIKE ?", f"moved~{rec['id']}~%")}   # (419) the folder's name may differ in its capitals
        theirs = {f: parked[f.upper()].split("~", 2)[2] if f.upper() in parked else os.path.basename(files.get(f.upper(), f)) for f in now}
        store = self.store
        with store.lock, store.conn as c:
            if back:
                for f in self._hoods(back["id"]):
                    self._drop(c, f"{back['id']}~{f}")
                c.execute("DELETE FROM instances WHERE id=?", (back["id"],))
            for f in now:
                if not self._as_joined(rec, f, files.get(f.upper())):   # played or typed in since
                    self._drop(c, f"moved~{rec['id']}~{theirs[f]}")
                    self._move(c, f"{o}~{f}", f"{n}~{theirs[f]}")
                else:
                    self._drop(c, f"{o}~{f}")
            for kind, inst in (("was", o), ("moved", n)):
                a = f"{kind}~{rec['id']}~"
                for r in c.execute("SELECT id FROM hoods WHERE substr(id,1,?)=?", (len(a), a)).fetchall():
                    self._move(c, r["id"], f"{inst}~{r['id'][len(a):]}")
            for f in now:
                before = next((x for x in rec["backups"] if x.upper() == f.upper()), f)
                c.execute("UPDATE versions SET home=? WHERE home=?", (f"{o}~{before}", f"{o}~{f}"))
            c.execute("UPDATE instances SET path=?, label=CASE WHEN label=? THEN ? ELSE label END WHERE id=?", (rec["from"], rec.get("called"), rec["label"], o))   # (420) a name given since stays
            row = rec["new"]
            c.execute("DELETE FROM settings WHERE key=?", (f"moved_links:{rec['id']}",))
            for k, (mine, _) in rec.get("said", {}).items():   # (419) the new place has read this far; the old one stops where it had got to
                c.execute("UPDATE OR REPLACE settings SET key=? WHERE key=?", (f"{k}:{n}", f"{k}:{o}"))
                if mine is not None:
                    c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"{k}:{o}", mine))
            c.execute(f"INSERT INTO instances ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (SETTING, json.dumps(kept)))
        self._downloads(o, rec["to"], rec["from"])
        for f in now:
            self._bring_backups(f"{o}~{f}", f"{n}~{theirs[f]}", but=next((b for x, b in rec["backups"].items() if x.upper() == f.upper()), ()))
        for f in returned:   # (419) made while the old folder was back, under a number that's gone now
            self._bring_backups(f"{back['id']}~{f}", f"{o}~{next((x for x in rec['backups'] if x.upper() == f.upper()), f)}")
        if links:
            self._links_apart(o, n, links)
        self._changed()
        log.info("Undone: %s is kept apart from %s again", rec["from"], rec["to"])

    def _as_joined(self, rec, f, path):
        """Nothing played or typed since the join. By the files: a copied folder's new date is read as a save."""
        was, now = rec["hoods"].get(f), self._print(f"{rec['old']}~{f}")
        if not was or not self._untouched(was, f"{rec['old']}~{f}"):
            return False
        if was[0] == now[0]:
            return True
        keys = [r["id"] for kind in ("was", "moved") for r in self._rows("SELECT id FROM hoods WHERE id=? COLLATE NOCASE", f"{kind}~{rec['id']}~{f}")]
        return bool(path) and any(same_save(path, h["stamp"], self._newest(k)) for k in keys for h in self._rows("SELECT stamp FROM hoods WHERE id=?", k))

    def _forget(self, c, rec):
        c.execute("DELETE FROM settings WHERE key=?", (f"moved_links:{rec['id']}",))
        for kind in ("was", "moved"):
            a = f"{kind}~{rec['id']}~"
            for h in c.execute("SELECT id FROM hoods WHERE substr(id,1,?)=?", (len(a), a)).fetchall():
                self._drop(c, h["id"])

    def _prune(self, now):
        """After KEEP_DAYS the kept copies go, and with them the Undo."""
        kept = self._kept()
        gone = [r for r in kept["joined"] if now - r["at"] > KEEP_DAYS * 86400]
        if not gone:
            return
        kept["joined"] = [r for r in kept["joined"] if r not in gone]
        with self.store.lock, self.store.conn as c:
            for r in gone:
                self._forget(c, r)
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (SETTING, json.dumps(kept)))
