"""Persistent store for the tracker (SQLite, one file: tracker.db).

Holds the latest known state of every Sim and household, everything you type
in, and a change log built by comparing each save with the one before it.
Sims that disappear from the save are kept and marked as gone.

Neighbourhoods are keyed "<location id>~<folder>", e.g. "1~N001", so the same
neighbourhood in two Sims 2 locations (or two copies of Pleasantview) never mix.
Stored versions of a neighbourhood (see hoodversions.py) are keyed "shelf~<version id>".
"""
import bisect
import re
import collections
import json
import logging
import math
import os
import shutil
import sqlite3
import threading
import time
import unicodedata

import notices
import rotimport
import rounds as roundsplit
import dataopen
import safefile
from pictures import PictureStore

log = logging.getLogger("tracker")

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "tracker.db")
# Bump when the decoder starts reading something new, so stored neighborhoods
# are re-read once on start-up (3 = family trees + life-stage portraits).
DECODER_VERSION = 33  # 33 = a premade townie's own number no longer read as a career; 32 = the age in Sim days as the game counts it, every member of the townie pools; 31 = the aspiration meter at the save, permanent platinum, the age in Sim days, want numbers not known to be money left out; 30 = lifetime happiness, the points each want and fear pays, wants of Sims with no lifetime want; 29 = the real age countdown (0xC2) and the stage length; 28 = voice type for Studio's voices; 27 = body flags (fat, pregnant, fit) for the 3D views; 26 = memories, inventories and wants in base-game-format neighborhoods (Pleasantview, Strangetown, Veronaville until played in a newer game); 25 = bios, household and neighborhood stories, born personality, school, inventory (illness, clubs, rewards), the game that last saved; 24 = wants and fears for every Sim (not just one), pregnancies, base-game careers; 23 = raw genes for the game-exact Baby Planner, "passes on no genes"; 22 = skin tone range genes, alien eyes, game skin names; 21 = reputation, grilled cheese; 20 = hidden skills, fitness, influence, witch magic, learned abilities; 19 = life stories (memories, births, deaths) told once per neighborhood; 18 = life states (vampire, werewolf, PlantSim, zombie, witch); 17 = lots, memories and witches; 16 = pets told apart from Sims (species); 15 = light and dark blue eyes the right way round; 14 = attraction, grades, job performance, interests, college, groups; 13 = where each household lives (University, Downtown...), 12 = Young Adults at college, 11 = turn-ons from pre-Apartment Life records, 10 = hobby enthusiasm and stored chemistry, 9 = talent badges, 8 = turn-ons and genes; 4 = neighborhood pictures, 5 = birthdays + Seasons household fix + health check,
                     # 6 = skills, personality, relationships, wants, lot save times, 7 = aspiration points

# Fields whose changes are written to the history log.
TRACKED = ["first", "last", "age", "aspiration", "asp2", "ltw", "career", "level", "job",
           "hobby", "partner", "household", "dead", "grade", "major", "attracted_to", "expecting"]
# Details read since tracker 6.7. They're only logged as a change when the old record has them too
# (so the first save after updating doesn't log a "change" for every Sim), and a grade or major only
# while the Sim still has one (growing up out of school isn't a grade change).
SOFT_TRACKED = {"grade", "major", "attracted_to", "expecting"}
# Of those, the ones whose change to or from nothing is news ("" -> "twins" is a pregnancy, back to "" a birth).
EMPTY_IS_NEWS = {"attracted_to", "expecting"}
LABELS = {"memory": "Memory", "first": "First name", "last": "Last name", "age": "Life stage", "aspiration": "Aspiration",
          "asp2": "Secondary Aspiration", "ltw": "Lifetime Want", "career": "Career", "level": "Level", "job": "Job",
          "hobby": "Hobby", "partner": "Partner", "expecting": "Expecting", "household": "Household", "dead": "Died",
          "funds": "Family Funds", "home": "Home", "gone": "Left the save", "new": "First seen",
          "rotation": "Rotation", "role": "Role", "subhobby": "Sub-Hobby",
          "generation": "Generation", "notes": "Notes", "custom_ltw": "Custom goal",
          "goal": "Achieved custom goal", "edit": "Save edited (older tracker)",
          "undo": "Save restored from backup (older tracker)",
          "note_added": "Note added", "note_edited": "Note edited", "note_deleted": "Note deleted",
          "heir": "Heir", "grade": "School grade", "major": "College major", "attracted_to": "Attracted to", "rotation_order": "Rotation order", "best": "Best friends", "crush": "Crush", "love": "In love", "enemy": "Enemies",
          "event": "In the game", "sophomore": "Sophomore year"}

# Relationship states logged in the history (bit in the game's relationship flags -> field)
REL_EVENTS = {"crush": 1 << 0, "love": 1 << 1, "best": 1 << 5, "enemy": 1 << 7}

SCHEMA = """
CREATE TABLE IF NOT EXISTS instances (
  id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE COLLATE NOCASE, label TEXT,
  enabled INTEGER DEFAULT 1, hidden INTEGER DEFAULT 0, source TEXT, found REAL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS health (hood TEXT PRIMARY KEY, stamp REAL, checked REAL, findings TEXT);
CREATE TABLE IF NOT EXISTS health_line (hood TEXT, stamp REAL, at REAL, snap TEXT, PRIMARY KEY (hood, stamp));
CREATE TABLE IF NOT EXISTS hoods (
  id TEXT PRIMARY KEY, name TEXT, stamp REAL, ingested_at REAL);
CREATE TABLE IF NOT EXISTS families (
  hood TEXT, fam_id INTEGER, name TEXT, lot INTEGER, funds INTEGER, household INTEGER,
  members TEXT, present INTEGER DEFAULT 1, PRIMARY KEY (hood, fam_id));
CREATE TABLE IF NOT EXISTS sims (
  hood TEXT, guid TEXT, data TEXT, first_seen REAL, last_seen REAL, gone INTEGER DEFAULT 0,
  PRIMARY KEY (hood, guid));
CREATE TABLE IF NOT EXISTS changes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, hood TEXT, subject TEXT, stamp REAL,
  field TEXT, old TEXT, new TEXT, source TEXT DEFAULT 'save');
CREATE INDEX IF NOT EXISTS changes_by_subject ON changes (hood, subject, stamp);
CREATE INDEX IF NOT EXISTS changes_by_time ON changes (hood, stamp);
CREATE INDEX IF NOT EXISTS changes_by_field ON changes (hood, field);
CREATE TABLE IF NOT EXISTS notes (
  hood TEXT, key TEXT, field TEXT, value TEXT, PRIMARY KEY (hood, key, field));
CREATE TABLE IF NOT EXISTS journal (
  id INTEGER PRIMARY KEY AUTOINCREMENT, hood TEXT, subject TEXT, text TEXT, created REAL, updated REAL);
CREATE INDEX IF NOT EXISTS journal_by_subject ON journal (hood, subject);
CREATE TABLE IF NOT EXISTS hood_images (
  hood TEXT PRIMARY KEY, img BLOB);
DROP TABLE IF EXISTS pending;
CREATE TABLE IF NOT EXISTS faces (
  hood TEXT, guid TEXT, img BLOB, PRIMARY KEY (hood, guid));
CREATE TABLE IF NOT EXISTS face_stages (
  hood TEXT, guid TEXT, stage TEXT, img BLOB, seen REAL, PRIMARY KEY (hood, guid, stage));
CREATE TABLE IF NOT EXISTS rels (
  hood TEXT PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS lots (
  hood TEXT PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS hood_info (
  hood TEXT PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS stats (
  hood TEXT, stamp REAL, data TEXT, PRIMARY KEY (hood, stamp));
CREATE TABLE IF NOT EXISTS pictures (
  hood TEXT, name TEXT, family INTEGER, album TEXT, lot TEXT, caption TEXT, taken REAL, seen REAL,
  img BLOB, thumb BLOB, PRIMARY KEY (hood, name));
CREATE TABLE IF NOT EXISTS plays (
  hood TEXT, fam_id INTEGER, stamp REAL, PRIMARY KEY (hood, fam_id, stamp));
CREATE TABLE IF NOT EXISTS game_runs (
  start REAL PRIMARY KEY, seen REAL);
CREATE TABLE IF NOT EXISTS goals (
  hood TEXT, guid TEXT, title TEXT, rule TEXT, created REAL, achieved_at REAL,
  PRIMARY KEY (hood, guid));
CREATE TABLE IF NOT EXISTS challenges (
  hood TEXT, id TEXT, fam_id INTEGER, created REAL, ended REAL, data TEXT, PRIMARY KEY (hood, id));
CREATE TABLE IF NOT EXISTS map_states (
  hood TEXT, stamp REAL, data TEXT, source TEXT, PRIMARY KEY (hood, stamp));
CREATE TABLE IF NOT EXISTS versions (
  id TEXT PRIMARY KEY, home TEXT, name TEXT, created REAL, made_from TEXT, state TEXT, size INTEGER);
"""

# Every table that holds one neighborhood's tracker data (column "hood"). A stored neighborhood
# version keeps its data under the key "shelf~<version id>", so notes and history go with it.
RUNNING_ALREADY = "This household has started another challenge. Finish that one first."   # (Store.resume_challenge)
SCHEMA_VERSION = 2   # PRAGMA user_version once Store._migrate has run (raise it when a migration step is added)
MIGRATED_COLUMNS = (("families", "lot_saved", "REAL"), ("journal", "pics", "TEXT"), ("families", "area", "TEXT"),
                    ("game_runs", "install", "TEXT"),   # v6.78: which install ran (None: older rows)
                    ("changes", "offscreen", "INTEGER DEFAULT 0"),   # 6.96: happened while the household wasn't played
                    ("pictures", "img_ref", "TEXT"), ("pictures", "thumb_ref", "TEXT"),   # 6.98: the image files' names
                    ("face_stages", "img_ref", "TEXT"),   # (pictures.py), the blobs emptied once moved
                    ("changes", "day", "INTEGER"))   # 7.25: the game day of a memory from before the tracker (H6)
VERSIONED_TABLES = ("families", "sims", "changes", "notes", "journal", "hood_images", "faces", "face_stages",
                    "rels", "stats", "pictures", "plays", "goals", "health", "lots", "map_states", "hood_info",
                    "challenges", "health_line")
TIMED = {"changes": "stamp", "stats": "stamp", "plays": "stamp", "journal": "created", "map_states": "stamp", "health_line": "stamp"}

# ---------- goals for one Sim: since v6.85 they're goal items in the household's challenge (see challenges.py) ----------
from challenges import AGE_ORDER, RULES, rule_met  # noqa: E402  (kept importable from here)
import challenges as _chal  # noqa: E402


def fold_text(text):
    """Text as it's searched: small letters, accents off, one space between words (page/finding.js foldText)."""
    text = "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if not unicodedata.category(c).startswith("M"))
    return re.sub(r"\s+", " ", text.lower().replace("\u2019", "'").replace("\u2018", "'")).strip()


def search_words(text):
    """The words to look for, in any order; "words in quotes" stay together."""
    return [w for w in ((a or b).strip() for a, b in re.findall(r'"([^"]+)"|([^\s"]+)', fold_text(text))) if w]


def _same_path(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _fmt(v):
    if v is None or v is False:
        return ""
    if v is True:
        return "Yes"
    return str(v)


def new_memories(old, new):
    """Memories in `new` that weren't in `old` (both in the game's order, each [kind, other Sim]). The save reader
    keeps each Sim's latest 60, so the oldest may have dropped off the front: find where the old list carries on
    in the new one; whatever follows is new. If they don't line up at all, count by kind instead."""
    old, new = [tuple(m) for m in old], [tuple(m) for m in new]
    for d in range(len(old)):
        k = len(old) - d
        if new[:k] == old[d:]:
            return [list(m) for m in new[k:]]
    if not old:
        return [list(m) for m in new]
    left = collections.Counter(old)
    out = []
    for m in new:
        if left[m]:
            left[m] -= 1
        else:
            out.append(list(m))
    return out


def _rel_changes(old, new, sims):
    """History entries for relationship states that started or ended (household Sims only)."""
    def states(rels):
        out = set()
        for a, b, _daily, _life, flags, *_ in rels:
            for field, bit in REL_EVENTS.items():
                if flags & bit:
                    out.add((a, b, field))
        return out
    name = lambda g: f"{sims[g]['first']} {sims[g]['last']}".strip() if g in sims else ""
    before, after = states(old), states(new)
    log = []
    for (a, b, field) in sorted(before ^ after):
        s = sims.get(a)
        if not s or not s.get("playable") or s.get("dead") or not name(b):
            continue
        if (a, b, field) in after:
            log.append((a, field, "", name(b)))
        else:
            log.append((a, field, name(b), ""))
    return log


AGE_KEYS = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"]


def keep_copies(names, keep="auto"):
    """Which daily copies of tracker.db to keep (names "tracker-YYYY-MM-DD.db").
    "auto": the newest 3 (damage shows at the next start, so recent days matter most) and the newest copy in
    each of the 4 weeks before those (a mistake, such as a deleted note, may only be noticed weeks later):
    at most 7 copies, covering about a month. A number: that many of the newest."""
    import datetime
    names = sorted(names)
    if keep != "auto":
        return names[-max(1, int(keep)):]
    day = lambda n: datetime.date.fromisoformat(n[8:18])
    out = set(names[-3:])
    if names:
        # by calendar week (audit 7.56): weeks counted back from the newest copy moved every day, so the copy that
        # should have become a week's one was always cleared out first, and only the newest few were ever kept
        newest, weeks = day(names[-1]), {}
        for n in reversed(names[:-3]):
            if (newest - day(n)).days <= 35:
                weeks.setdefault(day(n).toordinal() // 7, n)
        out |= set(list(weeks.values())[:4])
    return sorted(out)


def _home_change(old, new, before, after):
    """(old home, new home) by their lots' names when a household went to another lot, or into or out of the Family Bin
    ("" is the Family Bin), or None. old and new are its lot numbers (0 or None in the Bin); before and after the
    neighbourhood's lots at each reading."""
    if (old or 0) == (new or 0):
        return None
    name = lambda lot, lots: next((x.get("name") for x in lots or [] if x.get("id") == lot), "") or "a lot"
    return (name(old, before) if old else "", name(new, after) if new else "")


def diff_snapshots(a, b):
    """What changed between two readings of a neighbourhood ({"sims", "families", "rels"}), as ingest logs it:
    [(subject, field, old, new)]. Used for old copies of a neighbourhood (see oldcopies.py)."""
    log = []
    fams = {f["id"]: f for f in a.get("families") or []}
    for f in b.get("families") or []:
        p = fams.get(f["id"])
        if f.get("household") and p is not None and p.get("funds") != f.get("funds"):
            log.append(("family:%d" % f["id"], "funds", p.get("funds"), f.get("funds")))
        if f.get("household") and p is not None and p.get("household") and (home := _home_change(p.get("lot"), f.get("lot"), a.get("lots"), b.get("lots"))):
            log.append(("family:%d" % f["id"], "home", *home))
    before = {s["guid"]: s for s in a.get("sims") or []}
    after = {s["guid"]: s for s in b.get("sims") or []}
    stray = lambda s: bool(s.get("species")) and not s.get("household")
    for g, s in after.items():
        p = before.get(g)
        if p is None:
            if (s.get("first") or s.get("last")) and not stray(s):
                log.append((g, "new", "", f"{s.get('first', '')} {s.get('last', '')}".strip()))
            continue
        if stray(s):
            continue
        for field in TRACKED:
            x, y = p.get(field), s.get(field)
            if field in SOFT_TRACKED and (field not in p or field not in s or (field not in EMPTY_IS_NEWS and not (x and y))):
                continue
            if _fmt(x) != _fmt(y):
                log.append((g, field, x, y))
    for g, p in before.items():
        if g not in after and not stray(p):
            log.append((g, "gone", "", "Yes"))
    if a.get("rels") is not None and b.get("rels") is not None:
        log.extend(_rel_changes(a["rels"], b["rels"], after))
    return log


AGES_FROM = "countdown"


def _stats_row(data):
    """A small summary of the neighbourhood at this save, for the stats page."""
    sims = {s["guid"]: s for s in data["sims"] if not s.get("species")}   # pets aren't Sims in the stats
    pop = {a: 0 for a in AGE_KEYS}
    funds, households, skill_pts, members, ages, elder_bars = {}, 0, 0.0, 0, {}, {}
    for f in data["families"]:
        if not f["household"]:
            continue
        alive = [sims[g] for g in f["members"] if g in sims and not sims[g]["dead"]]
        if not alive:
            continue
        households += 1
        funds[str(f["id"])] = f["funds"]
        for s in alive:
            members += 1
            if s["age"] in pop:
                pop[s["age"]] += 1
            skill_pts += sum((s.get("skills") or {}).values())
            if s.get("age_days_left") is not None:
                ages[s["guid"]] = [s["age"], s["age_days_left"]]
                if s["age"] == "Elder" and s.get("age_bar"):   # an elder's stage has no set length: see _days_between
                    elder_bars[s["guid"]] = s["age_bar"]
    away = sorted(s["guid"] for s in sims.values() if s.get("away"))   # out with a community-time mod (audit TM4)
    people = list(sims.values())
    townies = sum(1 for s in people if not s["playable"] and not s["dead"] and (s["first"] or s["last"]))
    return {"pop": pop, "households": households, "members": members, "townies": townies,
            "dead": sum(1 for s in people if s["dead"]), "funds": funds, "skills": round(skill_pts, 1),
            # "ages_from": these are the game's real countdowns. Rows without it are from before December 2026, when
            # the tracker stored each stage's full length here (it never went down), so Rotation leaves them out.
            "ages": ages, "ages_from": AGES_FROM, "pets": sum(1 for s in data["sims"] if s.get("species") and s.get("playable") and not s["dead"]),
            **({"away": away} if away else {}), **({"elder_bars": elder_bars} if elder_bars else {})}


class AgeBars:
    """(audit of 8.47, item 23) One save's age bars, read like the {guid: [age, days left]} they're kept as. Saves of one
    neighbourhood mostly hold the same Sims and the same few hundred pairs, so both are shared between them: a year's
    saves of a big neighbourhood took 93 MB as plain dicts."""
    __slots__ = ("places", "bars")

    def __init__(self, ages, shared):
        guids = ("sims",) + tuple(ages)
        self.places = shared.get(guids)
        if self.places is None:
            self.places = shared[guids] = {g: i for i, g in enumerate(ages)}
        self.bars = tuple([shared.setdefault(b, b) for b in map(tuple, ages.values())])   # (an elder's with their stage's length)

    def get(self, guid, default=None):
        i = self.places.get(guid)
        return default if i is None else self.bars[i]

    def __len__(self):
        return len(self.bars)


def looks_like_copy(path):
    """True for a save folder whose own name says it's a backup ("TS2UC_backup_20261202_075847", "Backup of
    The Sims 2"): a copy of a game's saves rather than a game the owner plays."""
    return "backup" in os.path.basename(os.path.normpath(path)).lower()



def _offscreen(log, data, unplayed):
    """Which log rows (indexes) are about a household nobody played this time: one with a lot that it was already
    living on, whose lot the game didn't save. (A household that moved, or is new, counts as played.) Sims who changed
    household in this save are left out too, since moving is something the player does."""
    if not unplayed:
        return set()
    fam_of = {s["guid"]: s.get("family_id") for s in data["sims"]}
    moved = {subj for subj, field, _a, _b in log if field == "household"}
    out = set()
    for k, (subj, field, _a, _b) in enumerate(log):
        if subj.startswith("family:"):
            fam = int(subj.split(":", 1)[1])
        elif subj in moved:
            continue
        else:
            fam = fam_of.get(subj)
        if fam in unplayed:
            out.add(k)
    return out

def folder_label(path):
    """The name a game folder starts with: its own, as Windows shows it."""
    return os.path.basename(os.path.normpath(path)).replace("™", "").replace("  ", " ").strip() or path


class Store:
    def __init__(self, path=DB_PATH):
        self.path = path
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False, timeout=10)
        try:
            self._open()
        except BaseException:   # (audit of 8.47, item 18) let go of the file, so a damaged one can be set aside
            self.conn.close()
            raise

    def _open(self):
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA busy_timeout=10000")
        self.conn.executescript(SCHEMA)
        if self.conn.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:   # D7: once, not at every start
            self._migrate()
            self.conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            self.conn.commit()
        self._migrate_goals()
        self._goals_holders()
        self._tidy_20261204()
        self._tidy_20261204b()
        self.install_of_hood = None   # set by the server: hood -> the install that plays it (play sessions per edition)
        self._came = {}   # hood -> (its map states' count and newest, rounds.arrivals of them)
        self._ages = {}   # hood -> (fingerprint of its stats rows, [(stamp, age bars)]): see _age_rows
        self.pics = PictureStore(os.path.join(os.path.dirname(os.path.abspath(self.path)), "pictures"))
        if not self.setting("faces_from_stages"):   # v6.15: current portraits came from face_stages, so drop the copies
            with self.lock, self.conn:
                self.conn.execute("DELETE FROM faces WHERE EXISTS (SELECT 1 FROM face_stages s WHERE s.hood=faces.hood AND s.guid=faces.guid)")
            self.set_setting("faces_from_stages", True)

    def _migrate(self):
        """Columns added since the first version, and data moved to where newer versions keep it. Runs when the
        database's user_version is below SCHEMA_VERSION (a new database, or one from an older tracker); each step
        checks first, so running it again changes nothing. A new step means raising SCHEMA_VERSION."""
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(hoods)")}
        if "decoder" not in cols:
            self.conn.execute("ALTER TABLE hoods ADD COLUMN decoder INTEGER DEFAULT 0")
            self.conn.commit()
        for table, col, kind in MIGRATED_COLUMNS:
            if col not in {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})")}:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {kind}")
                self.conn.commit()
        self._migrate_notes_column()
        self._migrate_hood_flags()

    # Once (7.37, the owner asked): two wrong entries from the in-game checks of 4 Dec 2026, matched by their exact
    # neighbourhood, household and save times, so nothing else (and no one else's data) can match. The Rileys counted
    # as played when the Chos' apartment was saved (the 7.37 bug), and the Ottomas' memories from a community lot
    # marked as changes nobody played (the 7.36 bug).
    TIDY_20261204 = {"riley": ("1~E001", 9, 1796344863.2583144),
                     "ottomas": ("1~N002", 1796344368.5518568, ("54690ecd", "b4690ecd"))}

    def _tidy_20261204(self):
        if self.setting("tidy_20261204"):
            return
        hood, fam, saved = self.TIDY_20261204["riley"]
        ohood, stamp, subjects = self.TIDY_20261204["ottomas"]
        with self.lock, self.conn:
            c = self.conn
            self._unplay(c, hood, fam, saved)
            marks = ",".join("?" * len(subjects))
            c.execute(f"UPDATE changes SET offscreen=0 WHERE hood=? AND stamp=? AND offscreen=1 AND subject IN ({marks})",
                      (ohood, stamp, *subjects))
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", ("tidy_20261204", json.dumps(time.time())))

    # Once more (7.41, the owner asked): the Ottomas counted as played at 02:21 on 4 Dec 2026, when the tracker's own
    # test quit the game (quitting rewrote their lot file). Matched by its exact neighbourhood, household and save time.
    TIDY_20261204B = ("1~N002", 10, 1796350881.8991027)

    def _tidy_20261204b(self):
        if self.setting("tidy_20261204b"):
            return
        with self.lock, self.conn:
            self._unplay(self.conn, *self.TIDY_20261204B)
            self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", ("tidy_20261204b", json.dumps(time.time())))

    @staticmethod
    def _unplay(c, hood, fam, saved):
        """A household's lot save that wasn't a play: its play row goes, and plays_of skips that save of its lot."""
        if c.execute("DELETE FROM plays WHERE hood=? AND fam_id=? AND stamp=?", (hood, fam, saved)).rowcount:
            key = f"hood:{hood}:unplayed_saves"
            r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            had = json.loads(r["value"]) if r else {}
            had = had if isinstance(had, dict) else {}
            had[str(fam)] = saved
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(had)))

    def settle(self):
        """(audit of 8.47, item 20) Put everything saved so far on the disk itself. A normal save can still be lost to a
        power cut in the seconds after it (synchronous=NORMAL): the data goes back to an earlier moment, whole."""
        try:
            with self.lock:
                self.conn.execute("PRAGMA wal_checkpoint(FULL)").fetchone()
        except sqlite3.Error as e:
            log.warning("Couldn't put the tracker's data on the disk straight away: %s", e)

    def compact(self):
        """Give back the space of deleted rows and empty the write-ahead log (weekly, game closed). VACUUM writes a
        whole new copy of the database first, so it's skipped (False) when the drive hasn't room for that (D4)."""
        need = 2 * os.path.getsize(self.path) + 64 * 2 ** 20
        if shutil.disk_usage(os.path.dirname(os.path.abspath(self.path))).free < need:
            log.warning("Didn't compact the tracker's data: the drive needs %d MB free for it.", need // 2 ** 20)
            return False
        with self.lock:
            self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            self.conn.execute("VACUUM")
            self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return True

    # ---------- Sims 2 locations ----------
    def _ensure_instance(self, path, source):
        r = self.conn.execute("SELECT id, hidden FROM instances WHERE path=?", (path,)).fetchone()
        if r:
            return r["id"]
        label = folder_label(path)
        # A save folder found by itself whose name says it's a backup (e.g. "TS2UC_backup_20261202") is a copy of
        # a game's saves, not a game: kept hidden so its neighborhoods don't show twice (the owner can show it).
        copy = source != "manual" and looks_like_copy(path)
        if copy:
            label += " (a copy)"
        cur = self.conn.execute("INSERT INTO instances (path, label, enabled, hidden, source, found) VALUES (?,?,1,?,?,?)",
                                (path, label, 1 if copy else 0, source, time.time()))
        return cur.lastrowid

    def add_instance(self, path, source="auto"):
        """Returns (id, is_new). A location the user hid stays hidden when found again automatically."""
        with self.lock, self.conn:
            r = self.conn.execute("SELECT id, hidden FROM instances WHERE path=?", (path,)).fetchone()
            shown = bool(r and source == "manual" and r["hidden"])
            if shown:
                self.conn.execute("UPDATE instances SET hidden=0, enabled=1 WHERE id=?", (r["id"],))
            got = (r["id"], False) if r else (self._ensure_instance(path, source), True)
        if shown or got[1]:   # (phase 5.4; told outside the lock, so a listener may ask the store)
            notices.notify(notices.GAME_FOLDER, why="added" if got[1] else "shown", path=path)
        return got

    def instances(self):
        with self.lock:
            rows = [dict(r) for r in self.conn.execute(
                "SELECT i.*, (SELECT COUNT(*) FROM hoods h WHERE h.id LIKE i.id || '~%') AS hood_count "
                "FROM instances i ORDER BY i.id")]
        for r in rows:
            r["available"] = os.path.isdir(os.path.join(r["path"], "Neighborhoods"))
        return rows

    def update_instance(self, inst_id, **fields):
        allowed = {k: v for k, v in fields.items() if k in ("label", "enabled", "hidden")}
        if not allowed:
            return
        with self.lock, self.conn:
            sets = ", ".join(f"{k}=?" for k in allowed)
            self.conn.execute(f"UPDATE instances SET {sets} WHERE id=?", (*allowed.values(), inst_id))
        if set(allowed) - {"label"}:
            notices.notify(notices.GAME_FOLDER, why="changed", id=inst_id)   # (phase 5.4: turned on or off, hidden or shown)

    def setting(self, key, default=None):
        with self.lock:
            r = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(r["value"]) if r else default

    def set_setting(self, key, value):
        with self.lock, self.conn:
            self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))

    def backup(self, folder, keep="auto", again=False):
        """Daily copy of tracker.db (safe while running, via SQLite's backup API). `keep`: "auto" (the last 3
        days and one a week for the month before: see keep_copies) or a number of days. again: today's is made
        afresh if there's one already (807: before going back a version)."""
        os.makedirs(folder, exist_ok=True)
        name = time.strftime("tracker-%Y-%m-%d.db")
        dest = os.path.join(folder, name)
        if os.path.exists(dest) and not again:
            return None
        tmp = dest + ".tracker-part"
        import logging
        import savebackup
        log = logging.getLogger("tracker")
        try:
            savebackup.check_space(folder, os.path.getsize(self.path), "the daily data copy")
        except (ValueError, OSError) as e:
            log.warning("Daily data copy skipped: %s", e)
            return None
        try:
            # its own connection, a few pages at a time: the tracker isn't held up while a big file is copied (a
            # change made meanwhile makes SQLite start the copy again, so it's always one consistent moment)
            src, out = sqlite3.connect(self.path, timeout=10), sqlite3.connect(tmp)
            try:
                src.backup(out, pages=256, sleep=0.01)
                # SQLite copies damaged pages as they are: a damaged copy mustn't push the good ones out (I-DB1)
                ok = (out.execute("PRAGMA quick_check").fetchone() or [""])[0] == "ok"
            finally:
                out.close()
                src.close()
            if not ok:
                bad = os.path.join(folder, time.strftime("tracker-%Y-%m-%d-damaged.db"))
                for f in os.listdir(folder):   # only the newest damaged copy is kept, for a look
                    if re.fullmatch(r"tracker-\d{4}-\d{2}-\d{2}-damaged\.db", f):
                        os.remove(os.path.join(folder, f))
                os.replace(tmp, bad)
                log.warning("Daily data copy failed its check (kept as %s); the older copies were left as they are", bad)
                self.set_setting("db_copy_damaged", time.time())
                return None
            with open(tmp, "rb+") as f:   # on the disk before it takes today's name: after a power cut a half-written
                os.fsync(f.fileno())      # copy would keep that name, and today's copy is never made again (part 9)
            os.replace(tmp, dest)
            if self.setting("db_copy_damaged"):
                self.set_setting("db_copy_damaged", None)
        except (sqlite3.Error, OSError) as e:
            log.warning("Daily data copy failed: %s", e)
            try:
                os.remove(tmp)
            except OSError:
                pass
            return None
        olds = sorted(f for f in os.listdir(folder) if re.fullmatch(r"tracker-\d{4}-\d{2}-\d{2}\.db", f))
        # (305) a copy of a tracker with no neighbourhoods never pushes out copies that have some
        if not dataopen.has_hoods(dest) and any(dataopen.has_hoods(os.path.join(folder, f)) for f in olds):
            log.warning("The tracker has no neighbourhoods now, so the older daily copies were all left as they are")
            return dest
        for f in set(olds) - set(keep_copies(olds, keep)):
            try:
                os.remove(os.path.join(folder, f))
            except OSError:
                pass
        return dest

    # Typed boxes that no longer exist (Notes column; Role, Generation, Secondary Asp. and
    # Sub-Hobby are now worked out or read from the save): anything typed in them becomes a note.
    RETIRED_FIELDS = {"notes": "", "subhobby": "Sub-Hobby: ", "role": "Role: ", "generation": "Generation: ",
                      "asp2": "Secondary aspiration: "}

    def _migrate_hood_flags(self):
        """v6.48: "past_told:<hood>" and "map_read:<hood>" became "hood:<hood>:past_told" / "...:map_read", so they
        move, copy and go with the rest of a neighbourhood's settings (stored versions, Fresh Maxis Start)."""
        with self.lock, self.conn:
            for old in ("past_told", "map_read"):
                for r in self.conn.execute("SELECT key, value FROM settings WHERE substr(key, 1, ?)=?", (len(old) + 1, old + ":")).fetchall():
                    hood = r["key"][len(old) + 1:]
                    self.conn.execute("INSERT OR IGNORE INTO settings VALUES (?,?)", (f"hood:{hood}:{old}", r["value"]))
                    self.conn.execute("DELETE FROM settings WHERE key=?", (r["key"],))

    def _migrate_notes_column(self):
        with self.lock, self.conn:
            marks = ",".join("?" * len(self.RETIRED_FIELDS))
            rows = self.conn.execute(f"SELECT hood, key, field, value FROM notes WHERE field IN ({marks})",
                                     tuple(self.RETIRED_FIELDS)).fetchall()
            for r in rows:
                if (r["value"] or "").strip():
                    now = time.time()
                    self.conn.execute("INSERT INTO journal (hood, subject, text, created, updated) VALUES (?,?,?,?,?)",
                                      (r["hood"], r["key"], self.RETIRED_FIELDS[r["field"]] + r["value"].strip(), now, now))
            self.conn.execute(f"DELETE FROM notes WHERE field IN ({marks})", tuple(self.RETIRED_FIELDS))

    # ---------- free-form notes on Sims and households ----------
    def journal(self, hood):
        out = {}
        with self.lock:
            for r in self.conn.execute("SELECT * FROM journal WHERE hood=? ORDER BY created DESC, id DESC", (hood,)):
                out.setdefault(r["subject"], []).append(
                    {"id": r["id"], "text": r["text"], "created": r["created"], "updated": r["updated"],
                     "pics": json.loads(r["pics"]) if r["pics"] else []})
        return out

    def add_note(self, hood, subject, text, pics=None, created=None):
        now = time.time()
        created = created or now
        with self.lock, self.conn:
            cur = self.conn.execute("INSERT INTO journal (hood, subject, text, created, updated, pics) VALUES (?,?,?,?,?,?)",
                                    (hood, subject, text, created, created, json.dumps(pics) if pics else None))
            self._log_note(hood, subject, "note_added", "", text)
            return cur.lastrowid

    def add_notes(self, hood, items):
        """Several notes at once [(subject, text)], all or none (an import, 7.56): their ids, in order."""
        now = time.time()
        ids = []
        with self.lock, self.conn:
            for subject, text in items:
                cur = self.conn.execute("INSERT INTO journal (hood, subject, text, created, updated, pics) VALUES (?,?,?,?,?,?)",
                                        (hood, subject, text, now, now, None))
                self._log_note(hood, subject, "note_added", "", text)
                ids.append(cur.lastrowid)
        return ids

    def edit_note(self, hood, note_id, text, pics=None, since=None):
        """since (2385): when the note had last been changed as this change began. False, with nothing saved, if it has been changed since
        in another window or on the phone, unless to the very same words."""
        with self.lock, self.conn:
            r = self.conn.execute("SELECT subject, text, pics, updated FROM journal WHERE hood=? AND id=?", (hood, note_id)).fetchone()
            if not r:
                raise KeyError("note not found")
            new_pics = json.dumps(pics) if pics else None
            if r["text"] == text and (r["pics"] or None) == new_pics:
                return True
            if since is not None and abs(r["updated"] - since) > 1e-6:
                return False
            self.conn.execute("UPDATE journal SET text=?, updated=?, pics=? WHERE id=?", (text, time.time(), new_pics, note_id))
            if r["text"] != text:
                self._log_note(hood, r["subject"], "note_edited", r["text"], text)
            return True

    def delete_note(self, hood, note_id):
        with self.lock, self.conn:
            r = self.conn.execute("SELECT subject, text FROM journal WHERE hood=? AND id=?", (hood, note_id)).fetchone()
            if not r:
                raise KeyError("note not found")
            self.conn.execute("DELETE FROM journal WHERE id=?", (note_id,))
            self._log_note(hood, r["subject"], "note_deleted", r["text"], "")

    def _log_note(self, hood, subject, field, old, new):
        short = lambda t: (t[:80] + "…") if len(t) > 80 else t
        self.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)",
                          (hood, subject, time.time(), field, short(old), short(new), "you"))

    def set_health(self, hood, stamp, findings):
        with self.lock, self.conn:
            self.conn.execute("INSERT OR REPLACE INTO health VALUES (?,?,?,?)", (hood, stamp, time.time(), json.dumps(findings)))

    def add_health_line(self, hood, stamp, snap, keep=60):
        """(phase 5.7) Neighbourhood health for one save (healthline.snapshot), the oldest dropped after keep."""
        with self.lock, self.conn:
            self.conn.execute("INSERT OR REPLACE INTO health_line VALUES (?,?,?,?)", (hood, stamp, time.time(), json.dumps(snap)))
            self.conn.execute("DELETE FROM health_line WHERE hood=? AND stamp NOT IN (SELECT stamp FROM health_line WHERE hood=? "
                              "ORDER BY stamp DESC LIMIT ?)", (hood, hood, int(keep)))

    def health_lines(self, hood, n=14):
        """The last n saves' health, oldest first: [{"stamp", "at", "snap"}]."""
        with self.lock:
            rows = self.conn.execute("SELECT stamp, at, snap FROM health_line WHERE hood=? ORDER BY stamp DESC LIMIT ?",
                                     (hood, int(n))).fetchall()
        out = []
        for r in reversed(rows):
            try:
                out.append({"stamp": r["stamp"], "at": r["at"], "snap": json.loads(r["snap"])})
            except ValueError:
                continue
        return out

    def health(self, hood=None):
        with self.lock:
            rows = self.conn.execute("SELECT * FROM health" + (" WHERE hood=?" if hood else ""), (hood,) if hood else ()).fetchall()
        out = {r["hood"]: {"stamp": r["stamp"], "checked": r["checked"], "findings": json.loads(r["findings"])} for r in rows}
        return out.get(hood) if hood else out

    def hood_image(self, hood):
        with self.lock:
            r = self.conn.execute("SELECT img FROM hood_images WHERE hood=?", (hood,)).fetchone()
        return bytes(r["img"]) if r else None

    def notes(self, hood):
        out = {}
        with self.lock:
            for r in self.conn.execute("SELECT key, field, value FROM notes WHERE hood=?", (hood,)):
                out.setdefault(r["key"], {})[r["field"]] = r["value"]
        return out

    def set_note(self, hood, key, field, value, off=()):
        """off: others whose note in this field goes in the same save (1436: the heir someone takes the place of)."""
        with self.lock, self.conn:
            for k in off:
                self._set_note(hood, k, field, "")
            self._set_note(hood, key, field, value)

    def _set_note(self, hood, key, field, value):
        row = self.conn.execute("SELECT value FROM notes WHERE hood=? AND key=? AND field=?",
                                (hood, key, field)).fetchone()
        old = row["value"] if row else ""
        if old == value:
            return
        if value:
            self.conn.execute("INSERT OR REPLACE INTO notes VALUES (?,?,?,?)", (hood, key, field, value))
        else:
            self.conn.execute("DELETE FROM notes WHERE hood=? AND key=? AND field=?", (hood, key, field))
        self.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)",
                          (hood, key, time.time(), field, old, value, "you"))

    # ---------- ingesting a save ----------
    def outdated(self, hood):
        """True if this neighbourhood was stored by an older tracker that lacked newer fields
        (e.g. family trees), so it should be re-read even without a new save."""
        with self.lock:
            r = self.conn.execute("SELECT decoder FROM hoods WHERE id=?", (hood,)).fetchone()
        return bool(r) and (r["decoder"] or 0) < DECODER_VERSION

    STAGE_ORDER = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"]

    def face(self, hood, guid):
        """A Sim's current portrait: picked from their life-stage portraits by their age (the same rule
        the save reader uses), or, for Sims stored by older trackers, the separate copy."""
        with self.lock:
            stages = {r["stage"]: (r["img"], r["img_ref"]) for r in self.conn.execute(
                "SELECT stage, img, img_ref FROM face_stages WHERE hood=? AND guid=?", (hood, guid))}
            if not stages:
                r = self.conn.execute("SELECT img FROM faces WHERE hood=? AND guid=?", (hood, guid)).fetchone()
                return bytes(r["img"]) if r else None
            r = self.conn.execute("SELECT data FROM sims WHERE hood=? AND guid=?", (hood, guid)).fetchone()
        age = (json.loads(r["data"]).get("age") or "") if r else ""
        if age in stages:
            return self._img(*stages[age])
        if age == "Young Adult" and "Adult" in stages:
            return self._img(*stages["Adult"])
        return self._img(*next(stages[s] for s in reversed(self.STAGE_ORDER + sorted(set(stages) - set(self.STAGE_ORDER))) if s in stages))

    def _img(self, blob, ref):
        """An image's bytes: from its file (pictures.py) when it has one, else (not moved yet) from the database."""
        if ref:
            data = self.pics.get(ref)
            if data is not None:
                return data
            log.warning("Picture file %s is missing or damaged", ref)
        return bytes(blob) if blob is not None else None

    def face_stage(self, hood, guid, stage):
        with self.lock:
            r = self.conn.execute("SELECT img, img_ref FROM face_stages WHERE hood=? AND guid=? AND stage=?",
                                  (hood, guid, stage)).fetchone()
        return self._img(r["img"], r["img_ref"]) if r else None

    def face_stage_ids(self, hood):
        out = {}
        with self.lock:
            for r in self.conn.execute("SELECT guid, stage FROM face_stages WHERE hood=?", (hood,)):
                out.setdefault(r["guid"], []).append(r["stage"])
        return out

    def stages_before(self, hood, sims):
        """{guid: [stage]}: life-stage portraits of stages a Sim had already left when the tracker first saw them
        (H4). Their life stage then is the "from" of their first logged grow-up, or else the one they have now."""
        first = {}
        with self.lock:
            for r in self.conn.execute("SELECT subject, old FROM changes WHERE hood=? AND field='age' AND source='save' "
                                       "ORDER BY stamp, id", (hood,)):
                first.setdefault(r["subject"], r["old"])
        ages = {s["guid"]: s.get("age") for s in sims}
        order, out = self.STAGE_ORDER, {}
        for g, stages in self.face_stage_ids(hood).items():
            age = first.get(g) or ages.get(g)
            if age in order:
                early = [st for st in stages if st in order and order.index(st) < order.index(age)]
                if early:
                    out[g] = sorted(early, key=order.index)
        return out

    def face_ids(self, hood):
        with self.lock:
            return [r["guid"] for r in self.conn.execute(
                "SELECT guid FROM face_stages WHERE hood=? UNION SELECT guid FROM faces WHERE hood=?", (hood, hood))]

    def stamp(self, hood):
        with self.lock:
            r = self.conn.execute("SELECT stamp FROM hoods WHERE id=?", (hood,)).fetchone()
        return r["stamp"] if r else None

    def mark_restored(self, hood):
        """A backup was put back (or a version made from one): the next reading of `hood` is older than what's stored."""
        self.set_setting(f"hood:{hood}:restored", time.time())

    # When the save reader couldn't read the memories section, these come back empty for every Sim: keep the stored ones.
    MEMORY_FIELDS = ("asp2", "memories", "expecting", "badges", "hidden", "status", "life")

    def ingest(self, data, unread=None, skipped=0, visits=None):
        """Store a freshly decoded neighbourhood and log what changed since the last save.

        `unread` is what the save reader couldn't read ({"sims", "households", "sections"}). What it left out isn't
        logged as a change (audit DB1): with memories unread, each Sim keeps their stored memories, secondary
        aspiration and the rest of MEMORY_FIELDS; with a Sim or household record unread (or `skipped`), missing Sims
        aren't marked gone and household, partner and lifetime-want changes wait for a complete reading; a Sim whose
        wants record couldn't be read ("wants_of") keeps their stored lifetime want, wants and fears. After a
        backup was put back (mark_restored), the reading replaces the stored state without logging anything (VB2).

        `visits` are the Live link's lot visits in this neighbourhood (bridge.lot_visits: which household the game
        was playing on which lot). With them, a household whose lot was saved while another household was played
        there (a mod such as Visit Other Sims) isn't counted as played, and the household that was played away from
        its own lot is (also an apartment household when only the building's file was saved)."""
        unread = unread or {}
        mem_unread = any("memories" in s for s in unread.get("sections") or [])
        records_unread = bool(unread.get("sims") or unread.get("households") or skipped)
        wants_unread = set(unread.get("wants_of") or ())   # SR3: their wants record couldn't be read this time
        hood, stamp = data["id"], data["stamp"]
        faces = data.pop("faces", None) or {}
        image = data.pop("image", None)
        # Portrait files are written before the database is locked, several at once: a first reading of a big
        # neighbourhood has a thousand of them, and writing them one by one under the lock held up every page
        # request for seconds (7.33).
        stage_rows = [(g, st, img) for g, f in faces.items() for st, img in f.get("stages", {}).items()]
        stage_refs = self._blobs_or_refs([img for _, _, img in stage_rows])
        with self.lock, self.conn:
            c = self.conn
            known = c.execute("SELECT 1 FROM hoods WHERE id=?", (hood,)).fetchone() is not None
            restored = c.execute("SELECT 1 FROM settings WHERE key=?", (f"hood:{hood}:restored",)).fetchone() is not None
            log = []

            # Households
            old_fams = {r["fam_id"]: r for r in c.execute("SELECT * FROM families WHERE hood=?", (hood,))}
            r0 = c.execute("SELECT stamp FROM hoods WHERE id=?", (hood,)).fetchone()
            prev_stamp = r0["stamp"] if r0 else None
            seen_fams = set()
            played, settled = set(), set()   # households whose lot was saved this time; households on the same lot as before
            unplayed = {}   # household -> its lot's save time, when the Live link showed someone else being played
            # visits under way at any time since the last reading: one that began before it but went on after it still
            # counts (the game writes files mid-visit, so one visit can span two readings: owner's game, 4 Dec 2026)
            visits = [v for v in (visits or []) if prev_stamp and v.get("t")
                      and (v["t"] > prev_stamp or v.get("end") is None or v["end"] > prev_stamp)]
            # A lot file written with nothing changed isn't a play (7.53): quitting the game and answering "No" to
            # saving rewrites the played lot as it was (owner's game, 4 Dec 2026: the Ottomas' "play" at 2:21 am).
            # Any real play changes something in the household's Sims (age bars, skills, relationships, memories).
            # (audit 7.56: their relationships too, so a short visit where they only talked still counts, but only
            # when the Live link saw this household played: without it, a lot rewritten because a neighbour or a
            # visitor was played (apartments, visits) would count, as their talk moves this household's ties too.
            # The visit alone can't decide it: quitting without saving comes after a visit the Live link saw.)
            stored = {r["guid"]: r["data"] for r in c.execute("SELECT guid, data FROM sims WHERE hood=? AND gone=0", (hood,))}
            incoming = {s["guid"]: s for s in data["sims"]}
            r0 = c.execute("SELECT data FROM rels WHERE hood=?", (hood,)).fetchone()
            rels_before = json.loads(r0["data"]) if r0 else None
            rels_now = data.get("rels")

            def rels_of(rows, members):
                return sorted(json.dumps(r) for r in rows or [] if isinstance(r, list) and len(r) >= 2
                              and (r[0] in members or r[1] in members))

            def unchanged(f, prev):
                members = [g for g in f.get("members") or [] if g in incoming]
                if not members or prev["funds"] != f["funds"]:
                    return False
                if not all(g in stored and json.dumps(incoming[g]) == stored[g] for g in members):
                    return False
                seen_played = any(v["family"] == f["id"] for v in visits)
                if (seen_played and rels_before is not None and rels_now is not None
                        and rels_of(rels_before, set(members)) != rels_of(rels_now, set(members))):
                    return False
                return True
            r0 = c.execute("SELECT data FROM lots WHERE hood=?", (hood,)).fetchone()
            lots_before = json.loads(r0["data"]) if r0 else None
            for f in data["families"]:
                seen_fams.add(f["id"])
                prev = old_fams.get(f["id"])
                if known and f["household"] and prev is not None and prev["funds"] != f["funds"]:
                    log.append(("family:%d" % f["id"], "funds", prev["funds"], f["funds"]))
                if (known and f["household"] and prev is not None and prev["household"] and prev["present"]   # (8.44) they moved house
                        and (home := _home_change(prev["lot"], f["lot"], lots_before, data.get("lots") or lots_before))):
                    log.append(("family:%d" % f["id"], "home", *home))
                # The game saved this household's lot since last time: they were played.
                # (Older trackers didn't store lot times: then compare with the previous save instead.)
                since = prev["lot_saved"] if prev is not None and prev["lot_saved"] else prev_stamp
                if (f["household"] and prev is not None and since and f.get("lot_saved") and not restored
                        and f["lot_saved"] > since + (1 if prev["lot_saved"] else 120)):
                    # With the Live link's visits, only the households it saw played count: saving one apartment
                    # saves every unit in its building (owner's game, 4 Dec 2026), and a visit saves the host's lot.
                    if unchanged(f, prev):
                        unplayed[f["id"]] = f["lot_saved"]   # rewritten as it was: not played (and not a save of a visit)
                    elif not visits or any(v["family"] == f["id"] for v in visits):
                        c.execute("INSERT OR IGNORE INTO plays VALUES (?,?,?)", (hood, f["id"], f["lot_saved"]))
                        played.add(f["id"])
                    else:
                        unplayed[f["id"]] = f["lot_saved"]
                if (f["household"] and f["lot"] and prev is not None and prev["lot"] == f["lot"] and prev["present"]
                        and f.get("lot_saved") and prev["lot_saved"]):   # only when its lot file can be seen both times
                    settled.add(f["id"])
                c.execute("INSERT OR REPLACE INTO families (hood, fam_id, name, lot, funds, household, members, present, lot_saved, area) "
                          "VALUES (?,?,?,?,?,?,?,1,?,?)",
                          (hood, f["id"], f["name"], f["lot"], f["funds"], int(f["household"]),
                           json.dumps(f["members"]), f.get("lot_saved"), f.get("area") or ""))
            for fam_id in set(old_fams) - seen_fams:
                c.execute("UPDATE families SET present=0, members='[]' WHERE hood=? AND fam_id=?", (hood, fam_id))
            if unplayed:   # so plays_of doesn't count those lot saves as plays either (it adds each lot's latest save)
                key = f"hood:{hood}:unplayed_saves"
                r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
                had = json.loads(r["value"]) if r else {}
                had = had if isinstance(had, dict) else {}
                had.update({str(k): v for k, v in unplayed.items()})
                c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(had)))
            # Played away from its own lot (visiting, or an apartment whose own file wasn't saved): played all the same.
            homes = {f["id"]: f["lot"] for f in data["families"] if f["household"] and f["id"] in old_fams}
            for v in visits:
                if not restored and v["family"] in homes and v["family"] not in played and homes[v["family"]] != v["lot"] and v["t"] <= stamp:
                    c.execute("INSERT OR IGNORE INTO plays VALUES (?,?,?)", (hood, v["family"], v["t"]))
                    played.add(v["family"])

            # Sims
            old_sims = {r["guid"]: r for r in c.execute("SELECT guid, data, gone FROM sims WHERE hood=?", (hood,))}
            seen = set()
            away = {s["guid"] for s in data["sims"] if s.get("away")}   # out with a community-time mod (audit TM3)
            for s in data["sims"]:
                g = s["guid"]
                seen.add(g)
                prev = old_sims.get(g)
                stray = bool(s.get("species")) and not s.get("household")   # pets for sale, adoption, strays: no history
                if prev is None:
                    if known and (s["first"] or s["last"]) and not stray:
                        log.append((g, "new", "", f"{s['first']} {s['last']}".strip()))
                    c.execute("INSERT INTO sims VALUES (?,?,?,?,?,0)", (hood, g, json.dumps(s), stamp, stamp))
                    continue
                before = json.loads(prev["data"])
                if before.get("away"):
                    away.add(g)
                if mem_unread:   # not read this time: keep what was stored rather than log it as gone
                    for k in self.MEMORY_FIELDS:
                        if k in before:
                            s[k] = before[k]
                        else:
                            s.pop(k, None)
                if g in wants_unread:
                    for k in ("ltw", "wants", "fears", "ltw_points", "want_points", "fear_points"):
                        if k in before:
                            s[k] = before[k]
                        elif k.endswith("_points"):
                            s.pop(k, None)
                if not (s.get("first") or s.get("last")) and (before.get("first") or before.get("last")):
                    s["first"], s["last"] = before.get("first", ""), before.get("last", "")   # their character file couldn't be read this time (audit 20 Dec)
                for field in (() if stray else TRACKED):
                    if records_unread and field in ("household", "partner", "ltw"):
                        continue
                    a, b = before.get(field), s.get(field)
                    if field in SOFT_TRACKED and (field not in before or field not in s
                                                  or (field not in EMPTY_IS_NEWS and not (a and b))):
                        continue
                    if _fmt(a) != _fmt(b):
                        log.append((g, field, a, b))
                if (not stray and _fmt(before.get("aspiration")) != _fmt(s.get("aspiration"))
                        and (s.get("college") or {}).get("semester") == 3):
                    log.append((g, "sophomore", "", "Yes"))   # University's free aspiration change (challenges)
                if "memories" in before and not stray:
                    log.extend((g, "memory", kind, other) for kind, other in new_memories(before["memories"], s.get("memories") or []))
                if prev["gone"] and not stray:
                    log.append((g, "gone", "Yes", ""))
                new = json.dumps(s)
                if new != prev["data"] or prev["gone"]:   # unchanged Sims aren't rewritten (only last_seen, below)
                    c.execute("UPDATE sims SET data=?, last_seen=?, gone=0 WHERE hood=? AND guid=?", (new, stamp, hood, g))
            for g, prev in old_sims.items():
                if g not in seen and not prev["gone"] and not records_unread:   # a record that couldn't be read isn't a Sim leaving
                    c.execute("UPDATE sims SET gone=1 WHERE hood=? AND guid=?", (hood, g))
                    was = json.loads(prev["data"])
                    if not (was.get("species") and not was.get("household")):
                        log.append((g, "gone", "", "Yes"))
            c.execute("UPDATE sims SET last_seen=? WHERE hood=? AND gone=0", (stamp, hood))   # everyone in this save

            # Relationships: log new/ended crushes, love, best friends and enemies for household Sims
            rels = data.get("rels")
            if rels is not None:
                prev = c.execute("SELECT data FROM rels WHERE hood=?", (hood,)).fetchone()
                if prev and records_unread:
                    # A damaged record leaves its relationship out, which isn't it ending (Part 9): nothing is logged,
                    # and pairs missing this time are kept, so the next complete reading logs only real changes.
                    got = {(r[0], r[1]) for r in rels}
                    rels = rels + [r for r in json.loads(prev["data"]) if (r[0], r[1]) not in got]
                elif prev:
                    log.extend(_rel_changes(json.loads(prev["data"]), rels, {s["guid"]: s for s in data["sims"]}))
                c.execute("INSERT OR REPLACE INTO rels VALUES (?,?)", (hood, json.dumps(rels, separators=(",", ":"))))
            # The neighborhood's and households' stories, and which game last saved it (v6.72).
            info = {"about": data.get("about") or "", "saved_by": data.get("saved_by"),
                    "families": {str(f["id"]): f["about"] for f in data.get("families", []) if f.get("about")}}
            c.execute("INSERT OR REPLACE INTO hood_info VALUES (?,?)", (hood, json.dumps(info, separators=(",", ":"))))
            if data.get("lots") is not None:
                c.execute("INSERT OR REPLACE INTO lots VALUES (?,?)", (hood, json.dumps(data["lots"], separators=(",", ":"))))
                import hoodmap
                self._add_map_state(c, hood, stamp, hoodmap.state_from_data(data), "save")
            c.execute("INSERT OR REPLACE INTO stats VALUES (?,?,?)", (hood, stamp, json.dumps(_stats_row(data))))

            if restored:   # older than what was stored: no changes, plays or off-screen marks from this reading
                log = []
                c.execute("DELETE FROM settings WHERE key=?", (f"hood:{hood}:restored",))
            r = c.execute("SELECT value FROM settings WHERE key=?", (f"hood:{hood}:joined",)).fetchone()
            if r:   # (404) saves joined since: their Timeline already tells part of what this reading finds (movedsaves.py)
                told = [tuple(x) for x in c.execute("SELECT subject, field, old, new FROM changes WHERE hood=? AND stamp>? AND source='save'", (hood, json.loads(r["value"])))]
                now = {(s, f, b) for s, f, a, b in told if a and b and f != "memory"}   # a value that changed in steps: told already if it ended here
                log = [x for x in log if (x[0], x[1], _fmt(x[2]), _fmt(x[3])) not in told
                       and not (_fmt(x[2]) and (x[0], x[1], _fmt(x[3])) in now)]
                c.execute("DELETE FROM settings WHERE key=?", (f"hood:{hood}:joined",))
            # A household whose Sims were out with a community-time mod in this save or the one before was being
            # played, though its own lot wasn't saved: their ageing or a baby while out isn't someone else's doing.
            away_fams = {f["id"] for f in data["families"] if away & set(f["members"])}
            off = _offscreen(log, data, settled - played - away_fams) if known else set()
            c.executemany("INSERT INTO changes (hood, subject, stamp, field, old, new, offscreen) VALUES (?,?,?,?,?,?,?)",
                          [(hood, subj, stamp, field, _fmt(a), _fmt(b), int(k in off)) for k, (subj, field, a, b) in enumerate(log)])
            if any(log[k][1] in ("new", "age") for k in off):   # something the unmodded game can't do: remember it
                c.execute("INSERT OR IGNORE INTO settings VALUES (?,?)", (f"hood:{hood}:offscreen_seen", json.dumps(stamp)))
            if data.get("time_mods"):   # known time mods seen in this neighbourhood's saves, with when first seen
                key = f"hood:{hood}:time_mods"
                r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
                had = json.loads(r["value"]) if r else {}
                had = had if isinstance(had, dict) else {}
                now = {**{m: stamp for m in data["time_mods"]}, **had}
                if now != had:
                    c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(now)))
            data["_mem_unread"] = mem_unread
            data["_first_seen"] = {s["guid"] for s in data["sims"]} - set(old_sims)
            self._tell_the_past(c, hood, data)
            # The current portrait is picked from the life-stage ones when asked (see face()), so it isn't stored twice.
            # Every life-stage portrait ever seen is kept, even if the game later drops it.
            c.executemany("INSERT OR REPLACE INTO face_stages (hood, guid, stage, img, img_ref, seen) VALUES (?,?,?,?,?,?)",
                          [(hood, g, st, *ref, stamp) for (g, st, _), ref in zip(stage_rows, stage_refs)])
            if image:
                c.execute("INSERT OR REPLACE INTO hood_images VALUES (?,?)", (hood, sqlite3.Binary(image)))
            current = {s["guid"]: s for s in data["sims"]}
            self._check_goals(hood, current, stamp)
            c.execute("INSERT OR REPLACE INTO hoods (id, name, stamp, ingested_at, decoder) VALUES (?,?,?,?,?)",
                      (hood, data["name"], stamp, time.time(), DECODER_VERSION))
            return len(log)

    def _tell_the_past(self, c, hood, data):
        """Once per neighbourhood: each Sim's life before the tracker, from the save itself (the game keeps
        every Sim's memories in order, with who was involved, but no dates): born to their parents, the
        memories worth telling, and their death. Stored as undated history (source 'past', stamp 0, in
        order of id) and shown under "Before the tracker started"; What's New leaves them out.
        A Sim first seen at a later reading (moved in, a townie made playable) who already has memories gets
        theirs then (H1), stamped with that reading: "before the tracker first saw them". A newborn has none."""
        past = data.pop("past", None)
        fresh = data.pop("_first_seen", None) or set()
        if past is not None and not past and data.get("_mem_unread"):
            past = None   # the memories couldn't be read: tell the story at a later reading (audit DB2)
        key = f"hood:{hood}:past_told"   # with the neighborhood's other settings, so it travels with it
        if past is None:
            return
        self._date_the_past(c, hood, past)
        stamp, sims = 0.0, data["sims"]
        if c.execute("SELECT 1 FROM settings WHERE key=?", (key,)).fetchone():
            told = {r[0] for r in c.execute("SELECT DISTINCT subject FROM changes WHERE hood=? AND source='past'", (hood,))}
            sims = [s for s in sims if s["guid"] in fresh and s["guid"] not in told and past.get(s["guid"])]
            if not sims:
                return
            stamp = float(data["stamp"])
        rows = []
        for s in sims:
            if (s.get("species") and not s.get("household")) or not (s.get("first") or s.get("last")):
                continue
            g = s["guid"]
            parents = (s.get("tree") or {}).get("parents") or []
            if parents:
                rows.append((hood, g, stamp, "past", "Born", ",".join(parents), "past", None))
            rows += [(hood, g, stamp, "past", m[0], m[1], "past", m[2] if len(m) > 2 else None) for m in past.get(g, [])]
            if s.get("dead"):
                rows.append((hood, g, stamp, "past", "Died", "", "past", None))
        c.executemany("INSERT INTO changes (hood, subject, stamp, field, old, new, source, day) VALUES (?,?,?,?,?,?,?,?)", rows)
        if not stamp:
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(time.time())))

    def _date_the_past(self, c, hood, past):
        """Once: the game days of life stories told before the tracker read them (7.25, H6), matched to the memories
        the save holds now, in the game's order (a memory the game has since dropped stays undated)."""
        key = f"hood:{hood}:past_dated"
        if c.execute("SELECT 1 FROM settings WHERE key=?", (key,)).fetchone():
            return
        rows = {}
        for r in c.execute("SELECT id, subject, old, new FROM changes WHERE hood=? AND source='past' AND day IS NULL "
                           "AND old NOT IN ('Born', 'Died') ORDER BY id", (hood,)):
            rows.setdefault(r["subject"], []).append(r)
        fill = []
        for g, told in rows.items():
            mems, j = [m for m in past.get(g, []) if len(m) > 2], 0
            for r in told:
                k = next((i for i in range(j, len(mems)) if mems[i][0] == r["old"] and mems[i][1] == r["new"]), None)
                if k is None:
                    continue
                if mems[k][2] is not None:
                    fill.append((mems[k][2], r["id"]))
                j = k + 1
        c.executemany("UPDATE changes SET day=? WHERE id=?", fill)
        c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(time.time())))

    # stage lengths in game days on the game's default lifespans (H9)
    STAGE_DAYS = {"Baby": 3, "Toddler": 4, "Child": 8, "Teen": 15, "Adult": 29}

    def grew_before(self, hood):
        """{guid: [[stage, days]]}: about how many game days before the tracker each Sim grew up into a stage,
        counted back from their stage and days left at the tracker's first reading on default lifespans (H9).
        Toddler to teen chain back; adult only into adult (a university young adult's length isn't known);
        nothing for elders (each has their own length, 10-19 days plus an aspiration bonus, which the first
        reading's row doesn't keep) or a Sim whose days left don't fit the default length. Only as many
        grow-ups as the Sim's own "grew up" memories show beyond those in the game's original copy of a Maxis
        neighbourhood: its ready-made Sims began at their stage. Nothing until that copy has been read."""
        start = self.tracking_start(hood)
        tread = self.setting(f"hood:{hood}:template_read")
        if start is None or tread is None:
            return {}
        had = (self.setting(f"hood:{hood}:template_ups") or {}) if tread != "none" else {}
        grew = ("Grow Up - Good", "Grow Up - Bad", "Grow Up - Overachiever")
        with self.lock:
            r = self.conn.execute("SELECT data FROM stats WHERE hood=? AND stamp=?", (hood, start)).fetchone()
            ups = {x[0]: x[1] for x in self.conn.execute(
                "SELECT subject, COUNT(*) FROM changes WHERE hood=? AND source='past' AND (old IN (?,?,?) OR substr(old, 2) IN (?,?,?)) "
                "GROUP BY subject", (hood, *grew, *grew))}
        row = json.loads(r["data"]) if r else {}
        # only a first reading with the real countdowns: before December 2026 these held each stage's full length
        ages = (row.get("ages") or {}) if row.get("ages_from") == AGES_FROM else {}
        order, out = ("Baby", "Toddler", "Child", "Teen"), {}
        for g, (age, left) in ages.items():
            length = self.STAGE_DAYS.get(age)
            # a stage's countdown starts at its length less 1 (the bar) and runs to -1
            if not length or not isinstance(left, (int, float)) or not -1 <= left < length:
                continue
            ago, got = length - 1 - left, []
            if age == "Adult":
                got.append(["Adult", ago])
            elif age in order[1:]:
                k = order.index(age)
                while k >= 1:
                    got.append([order[k], ago])
                    ago += self.STAGE_DAYS[order[k - 1]]
                    k -= 1
            got = got[:max(0, ups.get(g, 0) - had.get(g, 0))]
            if got:
                out[g] = got
        return out

    # ---------- what changed since a Maxis neighbourhood was new (H10) ----------
    TEMPLATE_FIELDS = ("new", "dead", "partner", "household")

    def add_template_diff(self, hood, tpl, now):
        """Once per neighbourhood: what changed between the game's original copy of it (`tpl`) and the neighbourhood
        as the tracker knows it (`now`): Sims born or moved in, deaths, marriages and moves, stored undated as
        source 'template'. What the tracker logged itself isn't repeated. A new Sim counts only if they live in a
        household now with a parent who was in the original (a baby born since): the families expansion packs add
        when a neighbourhood is first opened, and townies the game makes, can't be told from Sims who moved in, so
        none of them is. Each Sim's "grew up" memories in the original are kept too, for grew_before (H9)."""
        tpl_sims = {s["guid"] for s in tpl.get("sims") or []}
        homes = {s["guid"] for s in now.get("sims") or [] if s.get("household")
                 and set(((s.get("tree") or {}).get("parents") or [])) & tpl_sims}
        grew = ("Grow Up - Good", "Grow Up - Bad", "Grow Up - Overachiever")
        ups = {g: sum(1 for m in mems if m[0].lstrip("*") in grew) for g, mems in (tpl.get("past") or {}).items()}
        with self.lock, self.conn:
            c = self.conn
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"hood:{hood}:template_ups", json.dumps({g: n for g, n in ups.items() if n})))
            seen = {(r["subject"], r["field"], r["new"]) for r in c.execute(
                "SELECT subject, field, new FROM changes WHERE hood=? AND source='save'", (hood,))}
            rows = [(hood, subj, 0.0, field, _fmt(x), _fmt(y), "template")
                    for subj, field, x, y in diff_snapshots(tpl, now)
                    if field in self.TEMPLATE_FIELDS and (field != "new" or subj in homes) and (subj, field, _fmt(y)) not in seen]
            c.execute("DELETE FROM changes WHERE hood=? AND source='template'", (hood,))
            c.executemany("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)", rows)
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"hood:{hood}:template_read", json.dumps(time.time())))
        return len(rows)

    # ---------- old copies of a neighborhood (see oldcopies.py) ----------
    def tracking_start(self, hood):
        """When the tracker first saw this neighbourhood (its first own reading), or None."""
        copies = {c["date"] for c in self.hood_prefs(hood).get("old_copies") or []}
        with self.lock:
            rows = self.conn.execute("SELECT stamp FROM stats WHERE hood=? ORDER BY stamp", (hood,)).fetchall()
        return next((r["stamp"] for r in rows if r["stamp"] not in copies), None)

    def forget_copies(self, hood):
        """Take out everything read from old copies (history, chart points, map steps)."""
        copies = self.hood_prefs(hood).get("old_copies") or []
        start = self.tracking_start(hood)   # copies are all dated before it: a real reading's chart point is never taken
        with self.lock, self.conn:
            c = self.conn
            c.execute("DELETE FROM changes WHERE hood=? AND source='copy'", (hood,))
            c.executemany("DELETE FROM stats WHERE hood=? AND stamp=?",
                          [(hood, x["date"]) for x in copies if start is None or x["date"] < start])
            c.execute("DELETE FROM map_states WHERE hood=? AND source LIKE 'copy:%'", (hood,))
            c.execute("DELETE FROM settings WHERE key=?", (f"hood:{hood}:old_copies",))
            c.execute("DELETE FROM settings WHERE key=?", (f"hood:{hood}:copy_plays",))
        return len(copies)

    def add_copies(self, hood, snaps, now, sources=None, going=lambda: None):
        """Store old copies ([(date, label, data)], oldest first, all before the tracker started) as history:
        each copy compared with the one before, and the last with the neighbourhood as the tracker knows it now
        (`now`, dated just before the tracker started). Anything the tracker already logged itself isn't
        repeated. Replaces copies read before. `sources` ({date: {"kind", "path", "entry"}}) is kept with each,
        so they can be read again with copies added later (H2). Returns how many changes were added. going() is called
        between copies, before anything is written: it raises to stop there (826)."""
        sources = sources or {}
        import hoodmap
        start = self.tracking_start(hood) or time.time()
        # the slow part (comparing every copy) before taking the lock, so the tracker isn't held up meanwhile
        chain = [(d, l, x) for d, l, x in snaps] + [(start - 1, "now", now)]
        diffs, states = [], []
        for (d0, _, a), (d1, _, b) in zip(chain, chain[1:]):
            going()
            diffs.append((d1, diff_snapshots(a, b)))
        for d, label, x in snaps:
            going()
            if x.get("lots") is not None:
                states.append((d, label, hoodmap.state_from_data(x)))
        going()
        with self.lock, self.conn:
            c = self.conn
            # replaces copies read before (forget_copies), in the same transaction
            before = json.loads((c.execute("SELECT value FROM settings WHERE key=?", (f"hood:{hood}:old_copies",)).fetchone()
                                 or {"value": "[]"})["value"]) or []
            c.execute("DELETE FROM changes WHERE hood=? AND source='copy'", (hood,))
            c.executemany("DELETE FROM stats WHERE hood=? AND stamp=?", [(hood, x["date"]) for x in before])
            c.execute("DELETE FROM map_states WHERE hood=? AND source LIKE 'copy:%'", (hood,))
            seen = {(r["subject"], r["field"], r["new"]) for r in c.execute(
                "SELECT subject, field, new FROM changes WHERE hood=? AND source='save'", (hood,))}
            rows = []
            for d1, found in diffs:
                for subj, field, x, y in found:
                    if field != "funds" and (subj, field, _fmt(y)) in seen:
                        continue
                    rows.append((hood, subj, d1, field, _fmt(x), _fmt(y), "copy"))
            c.executemany("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)", rows)
            for d, label, x in snaps:
                c.execute("INSERT OR IGNORE INTO stats VALUES (?,?,?)", (hood, d, json.dumps(_stats_row(x))))
            for d, label, state in states:
                self._add_map_state(c, hood, d, state, "copy:" + label)
            # when each household's lot was last saved in each copy: plays from before the tracker (rotimport.rotation_pattern)
            cp = sorted({(f["id"], f["lot_saved"]) for _d, _l, x in snaps for f in x.get("families") or []
                         if f.get("household") and f.get("lot") and f.get("lot_saved")}, key=lambda p: p[1])[-5000:]
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"hood:{hood}:copy_plays", json.dumps([list(p) for p in cp])))
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"hood:{hood}:old_copies", json.dumps(
                [{"date": d, "label": label, "sims": len(x.get("sims") or []), **({"src": sources[d]} if d in sources else {})}
                 for d, label, x in snaps])))
        return len(rows)

    # ---------- a Sim's goals: goal items ("sim_goal") in their household's challenge ----------
    def _check_goals(self, hood, sims, stamp):
        """Keep the time each Sim's goal in a running challenge first comes true, with a History entry
        (caller holds the lock). A challenge that can't be read is left alone."""
        for r in self.conn.execute("SELECT id, data FROM challenges WHERE hood=? AND ended IS NULL", (hood,)).fetchall():
            try:
                data = json.loads(r["data"])
                met, items = data.setdefault("met", {}), data.get("items") or []
            except (ValueError, TypeError, AttributeError):
                continue
            changed = False
            for it in items:
                if not isinstance(it, dict) or it.get("kind") != "sim_goal" or not it.get("on", True) or it.get("id") in met:
                    continue
                g = (it.get("opts") or {}).get("sim")
                s = sims.get(g)
                if s and rule_met((it.get("opts") or {}).get("rule") or {}, s):
                    met[it["id"]] = stamp
                    changed = True
                    self.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new) VALUES (?,?,?,?,?,?)",
                                      (hood, g, stamp, "goal", "", it.get("label") or ""))
            if changed:
                self.conn.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(data), hood, r["id"]))

    def goals(self, hood):
        """{guid: [goal]} for every Sim with a goal in one of their household's challenges (running ones first)."""
        out = {}
        with self.lock:
            rows = self.conn.execute("SELECT id, fam_id, ended, data FROM challenges WHERE hood=? ORDER BY ended IS NOT NULL, created",
                                     (hood,)).fetchall()
        for r in rows:
            try:
                data = json.loads(r["data"])
                met = data.get("met") or {}
                for it in data.get("items") or []:
                    if it.get("kind") != "sim_goal" or not it.get("on", True):
                        continue
                    o = it.get("opts") or {}
                    out.setdefault(o.get("sim"), []).append({
                        "item": it["id"], "chal": r["id"], "fam": r["fam_id"], "title": it.get("label") or "",
                        "rule": o.get("rule") or {"kind": "manual"}, "achieved_at": met.get(it["id"]), "ended": r["ended"]})
            except (ValueError, TypeError, AttributeError, KeyError):
                continue
        return out

    def _sim_household(self, hood, guid):
        """The household a Sim lives in now, or None (townies, Sims who left, the Family Bin counts as a household)."""
        row = self.conn.execute("SELECT data, gone FROM sims WHERE hood=? AND guid=?", (hood, guid)).fetchone()
        if not row or row["gone"]:
            return None
        fid = json.loads(row["data"]).get("family_id")
        fam = self.conn.execute("SELECT fam_id FROM families WHERE hood=? AND fam_id=? AND household=1 AND present=1",
                                (hood, fid)).fetchone() if fid is not None else None
        return fam["fam_id"] if fam else None

    def _goal_challenge(self, hood, fam_id):
        """(id, data) of the household's running challenge, starting a Custom one if it has none (caller holds the lock)."""
        r = self.conn.execute("SELECT id, data FROM challenges WHERE hood=? AND fam_id=? AND ended IS NULL", (hood, fam_id)).fetchone()
        if r:
            return r["id"], json.loads(r["data"])
        cid, now = os.urandom(4).hex(), time.time()
        data = _chal.validate(_chal.new_goals(fam_id, now))   # (8.37) a goals holder, never a Custom challenge
        self.conn.execute("INSERT INTO challenges VALUES (?,?,?,?,?,?)", (hood, cid, fam_id, now, None, json.dumps(data)))
        return cid, data

    def _give_back_goals(self, hood, cid):
        """(8.37) Move the Sim goals out of a challenge that's ending or going into its household's goals holder, so
        they stay with their Sims (caller holds the lock). A challenge that can't be read keeps them."""
        r = self.conn.execute("SELECT fam_id, data FROM challenges WHERE hood=? AND id=?", (hood, cid)).fetchone()
        try:
            data = json.loads(r["data"]) if r else None
            goals = [i for i in (data or {}).get("items") or [] if i.get("kind") == "sim_goal"]
            if not goals or data.get("preset") == _chal.GOALS:
                return
            hid, holder = self._goal_challenge_other(hood, r["fam_id"], cid)
            holder = _chal.take_goals(holder, data)
            ids = {i["id"] for i in goals}
            data["items"] = [i for i in data["items"] if i["id"] not in ids]
            data["met"] = {k: v for k, v in (data.get("met") or {}).items() if k not in ids}
            data = _chal.validate(data)
        except (ValueError, TypeError, KeyError, AttributeError):
            return
        self.conn.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(holder), hood, hid))
        self.conn.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(data), hood, cid))

    def _goal_challenge_other(self, hood, fam_id, not_id):
        """(id, data) of the household's running challenge or goals holder other than `not_id`, starting a holder if
        there's none (caller holds the lock)."""
        r = self.conn.execute("SELECT id, data FROM challenges WHERE hood=? AND fam_id=? AND ended IS NULL AND id<>?",
                              (hood, fam_id, not_id)).fetchone()
        if r:
            return r["id"], json.loads(r["data"])
        hid, now = os.urandom(4).hex(), time.time()
        data = _chal.validate(_chal.new_goals(fam_id, now))
        self.conn.execute("INSERT INTO challenges VALUES (?,?,?,?,?,?)", (hood, hid, fam_id, now, None, json.dumps(data)))
        return hid, data

    def end_challenge(self, hood, cid, now):
        """Finish a challenge; its Sims' goals go back to their household's goals holder (one step)."""
        with self.lock, self.conn:
            self._give_back_goals(hood, cid)
            r = self.conn.execute("SELECT data FROM challenges WHERE hood=? AND id=?", (hood, cid)).fetchone()
            if not r:
                return
            data = json.loads(r["data"])
            data["ended"] = now
            self.conn.execute("UPDATE challenges SET ended=?, data=? WHERE hood=? AND id=?", (now, json.dumps(data), hood, cid))

    def resume_challenge(self, hood, cid):
        """Carry on with a finished challenge (228): it's scored from the saves again, and takes the household's goals back
        in. Why it can't, or None."""
        with self.lock, self.conn:
            r = self.conn.execute("SELECT fam_id, ended, data FROM challenges WHERE hood=? AND id=?", (hood, cid)).fetchone()
            if not r or r["ended"] is None:
                return None
            data = dict(json.loads(r["data"]), ended=None, frozen=None)
            now = self.conn.execute("SELECT id, data FROM challenges WHERE hood=? AND fam_id=? AND ended IS NULL", (hood, r["fam_id"])).fetchone()
            if now:
                holder = json.loads(now["data"])
                if holder.get("preset") != _chal.GOALS:
                    return RUNNING_ALREADY
                data = _chal.take_goals(data, holder)
                self.conn.execute("DELETE FROM challenges WHERE hood=? AND id=?", (hood, now["id"]))
            self.conn.execute("UPDATE challenges SET ended=NULL, data=? WHERE hood=? AND id=?", (json.dumps(_chal.validate(data)), hood, cid))
        return None

    def _goals_holders(self):
        """8.37 (interface item 16): before, a Sim's first goal started a Custom challenge for their household. Each
        one that holds nothing but goals becomes a goals holder, so the household can start a real challenge (which
        takes the goals in). One that was finished gives its goals back to the household's running challenge or
        holder (finishing it had hidden them). Runs once; anything that can't be read is left as it is."""
        if self.setting("goals_holders"):
            return
        with self.lock, self.conn:
            for r in self.conn.execute("SELECT hood, id, fam_id, ended, data FROM challenges ORDER BY created").fetchall():
                try:
                    data = json.loads(r["data"])
                    if not _chal.is_goals_only(data):
                        continue
                    if r["ended"] is None:
                        other = self.conn.execute("SELECT 1 FROM challenges WHERE hood=? AND fam_id=? AND ended IS NULL AND id<>?",
                                                  (r["hood"], r["fam_id"], r["id"])).fetchone()
                        if not other:
                            data = _chal.validate(dict(data, preset=_chal.GOALS))
                            self.conn.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(data), r["hood"], r["id"]))
                        continue
                    if not data.get("items"):
                        continue
                    hid, holder = self._goal_challenge_other(r["hood"], r["fam_id"], r["id"])
                    holder = _chal.take_goals(holder, data)
                    self.conn.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(holder), r["hood"], hid))
                    self.conn.execute("DELETE FROM challenges WHERE hood=? AND id=?", (r["hood"], r["id"]))
                except (ValueError, TypeError, KeyError, AttributeError):
                    continue
            self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", ("goals_holders", json.dumps(True)))

    def set_goal(self, hood, guid, title, rule, item=None):
        """Add a goal for a Sim to their household's challenge (starting a Custom challenge if none is running), or
        change or remove one (item: its id; no title removes it). Returns an error message, or None."""
        with self.lock, self.conn:
            if item:
                # (982: not one held by a finished challenge, from before 8.37: that's locked)
                r = next((x for x in self.conn.execute("SELECT id, data FROM challenges WHERE hood=? AND ended IS NULL", (hood,)).fetchall()
                          if any(i.get("id") == item and i.get("kind") == "sim_goal" for i in json.loads(x["data"]).get("items") or [])), None)
                if not r:
                    return "That goal isn't there any more."
                cid, data = r["id"], json.loads(r["data"])
            else:
                if not title:
                    return None
                fam = self._sim_household(hood, guid)
                if fam is None:
                    return "Goals belong to a household, and this Sim doesn't live in one. Write a note instead."
                cid, data = self._goal_challenge(hood, fam)
            old = next((i for i in data["items"] if i.get("id") == item), None)
            before = old and (old["label"], (old.get("opts") or {}).get("rule"))
            if item and not title:
                data["items"] = [i for i in data["items"] if i.get("id") != item]
                data.get("met", {}).pop(item, None)
            elif old:
                was, now = (old.get("opts") or {}).get("rule"), self.conn.execute("SELECT data FROM sims WHERE hood=? AND guid=?", (hood, guid)).fetchone()
                try:   # (108) raised past where they are: to go again. One that's still met keeps the day it came true
                    if was != _chal._rule(rule, "A goal") and not (now and rule_met(rule, json.loads(now["data"]))):
                        data.get("met", {}).pop(item, None)
                except ValueError as e:
                    return str(e)
                old["label"], old["opts"] = title, {"sim": guid, "rule": rule}
                if rule.get("kind") == "manual" and not rule.get("done"):
                    data.get("met", {}).pop(item, None)
            else:
                data["items"].append(_chal.sim_goal_item(os.urandom(4).hex(), guid, title, rule))
            try:
                data = _chal.validate(data)
            except ValueError as e:
                return str(e)
            self.conn.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(data), hood, cid))
            same = lambda r: {k: v for k, v in (r or {}).items() if not (k == "done" and r.get("kind") == "manual")}   # noqa: E731   (618: a tick isn't a change; "Reached their goal" says it)
            if not (before and title and before[0] == title and same(before[1]) == same(_chal._rule(rule, "A goal"))):   # (427) saved with nothing changed: nothing to tell
                self.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)",
                                  (hood, guid, time.time(), "custom_ltw", before[0] if before else "", title, "you"))
            row = self.conn.execute("SELECT data FROM sims WHERE hood=? AND guid=?", (hood, guid)).fetchone()
            if title and row:   # it may already be met by the current save
                self._check_goals(hood, {guid: json.loads(row["data"])}, time.time())
        return None

    def _migrate_goals(self):
        """v6.85: each custom goal becomes a goal item in its Sim's household's challenge (a Custom challenge is started
        if none is running), keeping its words, rule and the time it came true. A Sim with no household gets the goal
        as a note instead. Runs once; the old goals table stays, unread, so the previous version still has it."""
        if self.setting("goals_in_challenges"):
            return
        with self.lock, self.conn:
            for r in self.conn.execute("SELECT * FROM goals ORDER BY created").fetchall():
                hood, guid, title = r["hood"], r["guid"], (r["title"] or "").strip()
                if not title:
                    continue
                try:
                    rule = _chal._rule(json.loads(r["rule"]) if r["rule"] else {"kind": "manual"}, "A goal")
                except (ValueError, TypeError):
                    rule = {"kind": "manual", "done": bool(r["achieved_at"])}
                fam = self._sim_household(hood, guid)
                done = f" ✓ came true {time.strftime('%d %b %Y', time.localtime(r['achieved_at']))}" if r["achieved_at"] else ""

                def as_note():
                    now = time.time()
                    self.conn.execute("INSERT INTO journal (hood, subject, text, created, updated) VALUES (?,?,?,?,?)",
                                      (hood, guid, f"Old goal: {title}{done}", now, now))
                if fam is None:
                    as_note()
                    continue
                try:
                    cid, data = self._goal_challenge(hood, fam)
                    iid = os.urandom(4).hex()
                    data["items"].append(_chal.sim_goal_item(iid, guid, title, rule))
                    if r["achieved_at"]:
                        data.setdefault("met", {})[iid] = r["achieved_at"]
                    data = _chal.validate(data)
                except (ValueError, TypeError, KeyError):
                    as_note()   # a challenge that can't take it (full, or unreadable): kept as a note, never lost (DB3)
                    continue
                self.conn.execute("UPDATE challenges SET data=? WHERE hood=? AND id=?", (json.dumps(data), hood, cid))
            self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", ("goals_in_challenges", json.dumps(True)))

    # ---------- challenges (challenges.py keeps the format; the data is one JSON text per challenge) ----------
    def challenges(self, hood):
        with self.lock:
            return [dict(r) for r in self.conn.execute(
                "SELECT id, fam_id, created, ended, data FROM challenges WHERE hood=? ORDER BY created, id", (hood,))]

    def save_challenge(self, hood, cid, fam_id, data, ended=None):
        with self.lock, self.conn:
            old = self.conn.execute("SELECT created FROM challenges WHERE hood=? AND id=?", (hood, cid)).fetchone()
            self.conn.execute("INSERT OR REPLACE INTO challenges VALUES (?,?,?,?,?,?)",
                              (hood, cid, fam_id, old["created"] if old else time.time(), ended, data))

    def update_challenge(self, hood, cid, change, ended=None):
        """Change a stored challenge in one step: change(data, ended) gets its data and end time as stored now and
        returns the new data (or None to leave it); `ended` also sets its end time. Read and written under the lock,
        so a goal the save reading marked met in between (_check_goals) isn't written over by older data (Part 9).
        Returns the data written, or None."""
        with self.lock, self.conn:
            r = self.conn.execute("SELECT ended, data FROM challenges WHERE hood=? AND id=?", (hood, cid)).fetchone()
            if not r:
                return None
            data = change(json.loads(r["data"]), r["ended"])
            if data is not None:
                self.conn.execute("UPDATE challenges SET data=?, ended=? WHERE hood=? AND id=?",
                                  (json.dumps(data), r["ended"] if ended is None else ended, hood, cid))
            return data

    def start_challenge(self, hood, cid, fam_id, data):
        """A new challenge, unless the household already has one running (checked and saved together, so two
        clicks at once start one). False if it has."""
        with self.lock, self.conn:
            r = self.conn.execute("SELECT id, data FROM challenges WHERE hood=? AND fam_id=? AND ended IS NULL",
                                  (hood, fam_id)).fetchone()
            if r:
                try:
                    holder = json.loads(r["data"])
                except ValueError:
                    return False
                if holder.get("preset") != _chal.GOALS:
                    return False
                data = json.dumps(_chal.take_goals(json.loads(data), holder))   # (8.37) it takes the household's goals in
                self.conn.execute("DELETE FROM challenges WHERE hood=? AND id=?", (hood, r["id"]))
            self.conn.execute("INSERT INTO challenges VALUES (?,?,?,?,?,?)", (hood, cid, fam_id, time.time(), None, data))
        return True

    def challenge_rows(self, hood):
        """The History rows challenge scoring reads (save-made ones and life stories from before the tracker).

        Once something other than the player has been seen changing this neighbourhood (a birth in a household
        nobody played: see _offscreen), births that happened that way aren't scored as the player's, unless the
        owner turned that off (hood pref offscreen_changes = "off"). Neighbourhoods without any score as before."""
        prefs = self.hood_prefs(hood)
        skip = prefs.get("offscreen_seen") is not None and prefs.get("offscreen_changes") != "off"
        with self.lock:
            return [dict(r) for r in self.conn.execute(
                "SELECT subject, stamp, field, old, new, source, day FROM changes WHERE hood=? AND field IN "
                "('household', 'new', 'dead', 'past', 'memory', 'aspiration', 'event', 'sophomore') AND source IN ('save', 'past', 'game') "
                + ("AND NOT (offscreen=1 AND field='new') " if skip else "") +
                "ORDER BY stamp, id", (hood,))]

    def add_game_events(self, hood, rows):
        """History rows seen in the game through the tracker bridge (source 'game', field 'event'): rows are
        (subject, stamp, kind, detail). One already there (same subject, time, kind and detail) isn't added again.
        Returns how many were added."""
        n = 0
        with self.lock, self.conn:
            for subject, stamp, kind, detail in rows:
                if self.conn.execute("SELECT 1 FROM changes WHERE hood=? AND subject=? AND stamp=? AND field='event' "
                                     "AND old=? AND new=? AND source='game'", (hood, subject, stamp, kind, detail)).fetchone():
                    continue
                self.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)",
                                  (hood, subject, stamp, "event", kind, detail, "game"))
                n += 1
        return n

    def plays_of(self, hood):
        """[(family id, time the game saved its lot)]: every save of a household's lot the tracker saw."""
        with self.lock:
            rows = [(r["fam_id"], r["stamp"]) for r in self.conn.execute("SELECT fam_id, stamp FROM plays WHERE hood=?", (hood,))]
            r = self.conn.execute("SELECT value FROM settings WHERE key=?", (f"hood:{hood}:unplayed_saves",)).fetchone()
            skip = json.loads(r["value"]) if r else {}
            skip = skip if isinstance(skip, dict) else {}
            rows += [(r["fam_id"], r["lot_saved"]) for r in self.conn.execute(
                "SELECT fam_id, lot_saved FROM families WHERE hood=? AND lot_saved IS NOT NULL", (hood,))
                if skip.get(str(r["fam_id"])) != r["lot_saved"]]   # a neighbour's unit or a host's lot saved, not played
        return rows

    def last_game_event(self, hood):
        """The id of the newest game event row of a neighbourhood (0 if none): challenge scores follow it."""
        with self.lock:
            r = self.conn.execute("SELECT MAX(id) AS m FROM changes WHERE hood=? AND source='game'", (hood,)).fetchone()
        return r["m"] or 0

    def delete_challenge(self, hood, cid):
        """Delete a challenge; its Sims' goals go back to their household's goals holder first."""
        with self.lock, self.conn:
            self._give_back_goals(hood, cid)
            self.conn.execute("DELETE FROM challenges WHERE hood=? AND id=?", (hood, cid))

    def log(self, hood, subject, field, old, new, source="you"):
        with self.lock, self.conn:
            self.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)",
                              (hood, subject, time.time(), field, old, new, source))

    # ---------- neighborhood versions ----------
    def versions(self, home=None):
        with self.lock:
            rows = self.conn.execute("SELECT * FROM versions" + (" WHERE home=?" if home else "") + " ORDER BY created",
                                     (home,) if home else ()).fetchall()
        return [dict(r) for r in rows]

    def version(self, vid):
        with self.lock:
            r = self.conn.execute("SELECT * FROM versions WHERE id=?", (vid,)).fetchone()
        return dict(r) if r else None

    def live_version(self, home):
        with self.lock:
            r = self.conn.execute("SELECT * FROM versions WHERE home=? AND state='live'", (home,)).fetchone()
        return dict(r) if r else None

    def add_version(self, vid, home, name, made_from, state="stored", size=None):
        with self.lock, self.conn:
            self.conn.execute("INSERT INTO versions VALUES (?,?,?,?,?,?,?)", (vid, home, name, time.time(), made_from, state, size))

    def update_version(self, vid, **fields):
        fields = {k: v for k, v in fields.items() if k in ("name", "state", "size", "made_from")}
        if fields:
            with self.lock, self.conn:
                self.conn.execute(f"UPDATE versions SET {', '.join(k + '=?' for k in fields)} WHERE id=?", (*fields.values(), vid))

    def remove_version(self, vid):
        with self.lock, self.conn:
            self.conn.execute("DELETE FROM versions WHERE id=?", (vid,))

    def _settings_move(self, old, new, copy=False):
        """Per-neighbourhood settings ("hood:<key>:..." and "backup_stamp:<key>") moved or copied to another key."""
        a, b = f"hood:{old}:", f"hood:{new}:"
        for r in self.conn.execute("SELECT key, value FROM settings WHERE substr(key, 1, ?)=?", (len(a), a)).fetchall():
            self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (b + r["key"][len(a):], r["value"]))
            if not copy:
                self.conn.execute("DELETE FROM settings WHERE key=?", (r["key"],))
        if not copy:
            self.conn.execute("UPDATE OR REPLACE settings SET key=? WHERE key=?", (f"backup_stamp:{new}", f"backup_stamp:{old}"))

    def rekey(self, old, new):
        """Move a neighbourhood's tracker data to another key (when a version goes into or out of the game)."""
        with self.lock, self.conn:
            if self.conn.execute("SELECT 1 FROM hoods WHERE id=?", (new,)).fetchone():
                raise ValueError(f"The tracker already has data for {new}.")
            for t in VERSIONED_TABLES:
                self.conn.execute(f"DELETE FROM {t} WHERE hood=?", (new,))   # leftovers with no neighborhood row
                self.conn.execute(f"UPDATE {t} SET hood=? WHERE hood=?", (new, old))
            self.conn.execute("UPDATE hoods SET id=? WHERE id=?", (new, old))
            self._settings_move(old, new)

    def copy_hood_data(self, src, dst, until=None):
        """Copy a neighbourhood's tracker data (notes, history, photos...) to a new key, for a new version.
        With `until`, history after that time is left out (a version made from an older backup)."""
        with self.lock, self.conn:
            for t in VERSIONED_TABLES:
                cols = [r["name"] for r in self.conn.execute(f"PRAGMA table_info({t})")
                        if not (r["name"] == "id" and t in ("changes", "journal"))]
                picked = ", ".join("?" if c == "hood" else c for c in cols)
                where = f" AND {TIMED[t]}<=?" if until and t in TIMED else ""
                args = (dst, src) + ((until,) if where else ())
                self.conn.execute(f"INSERT OR REPLACE INTO {t} ({', '.join(cols)}) SELECT {picked} FROM {t} WHERE hood=?{where}", args)
            h = self.conn.execute("SELECT * FROM hoods WHERE id=?", (src,)).fetchone()
            if h:   # stamp 0: read again from the files when this version goes into the game
                self.conn.execute("INSERT OR REPLACE INTO hoods (id, name, stamp, ingested_at, decoder) VALUES (?,?,?,?,?)",
                                  (dst, h["name"], 0, h["ingested_at"], 0))
            self._settings_move(src, dst, copy=True)

    # ---------- who lived where, for the neighborhood map's time slider ----------
    @staticmethod
    def _add_map_state(c, hood, stamp, state, source):
        """Keep a state only when it differs from the one before it (most saves don't move anyone)."""
        text = json.dumps(state, separators=(",", ":"), sort_keys=True)
        prev = c.execute("SELECT data FROM map_states WHERE hood=? AND stamp<=? ORDER BY stamp DESC LIMIT 1", (hood, stamp)).fetchone()
        if prev and prev["data"] == text:
            return False
        c.execute("INSERT OR REPLACE INTO map_states VALUES (?,?,?,?)", (hood, stamp, text, source))
        return True

    def add_map_state(self, hood, stamp, state, source):
        with self.lock, self.conn:
            return self._add_map_state(self.conn, hood, stamp, state, source)

    def map_states(self, hood):
        """[{stamp, source, lots, homes}] oldest first."""
        with self.lock:
            return [{"stamp": r["stamp"], "source": r["source"], **json.loads(r["data"])}
                    for r in self.conn.execute("SELECT * FROM map_states WHERE hood=? ORDER BY stamp", (hood,))]

    def map_sources(self, hood):
        with self.lock:
            return {r["source"] for r in self.conn.execute("SELECT source FROM map_states WHERE hood=?", (hood,))}

    def changes_for(self, hood, subjects, fields):
        """History rows for some Sims and fields, oldest first (for a lot's story)."""
        if not subjects:
            return []
        out = []
        subjects = list(subjects)
        with self.lock:
            for k in range(0, len(subjects), 400):
                part = subjects[k:k + 400]
                marks = ",".join("?" * len(part))
                fmarks = ",".join("?" * len(fields))
                out += [dict(r) for r in self.conn.execute(
                    f"SELECT subject, stamp, field, old, new FROM changes WHERE hood=? AND subject IN ({marks}) "
                    f"AND field IN ({fmarks}) ORDER BY stamp", (hood, *part, *fields))]
        return sorted(out, key=lambda r: r["stamp"])

    def move_owner_data(self, old, new):
        """What the owner typed or chose for one neighbourhood key (notes, journal, goals, challenges) moved to
        another (hoodversions._settle, 7.56). Where `new` has the same note field or goal, the one from `old` (typed
        later) replaces it (7.57: the older one used to stay and the newer one was then deleted)."""
        with self.lock, self.conn:
            self.conn.execute("INSERT OR REPLACE INTO notes (hood, key, field, value) SELECT ?, key, field, value FROM notes WHERE hood=?", (new, old))
            self.conn.execute("INSERT OR REPLACE INTO goals (hood, guid, title, rule, created, achieved_at) "
                              "SELECT ?, guid, title, rule, created, achieved_at FROM goals WHERE hood=?", (new, old))
            for t in ("notes", "goals"):
                self.conn.execute(f"DELETE FROM {t} WHERE hood=?", (old,))
            for t in ("journal", "challenges"):   # (journal ids and challenge ids never clash)
                self.conn.execute(f"UPDATE OR IGNORE {t} SET hood=? WHERE hood=?", (new, old))

    def delete_hood_data(self, key):
        with self.lock, self.conn:
            for t in VERSIONED_TABLES:
                self.conn.execute(f"DELETE FROM {t} WHERE hood=?", (key,))
            self.conn.execute("DELETE FROM hoods WHERE id=?", (key,))
            a = f"hood:{key}:"
            self.conn.execute("DELETE FROM settings WHERE substr(key, 1, ?)=? OR key=?", (len(a), a, f"backup_stamp:{key}"))

    def version_history(self, key, limit=12):
        """A version's timeline: made, swapped in and out, restored, renamed (newest first)."""
        with self.lock:
            return [{"at": r["stamp"], "text": r["new"]} for r in self.conn.execute(
                "SELECT stamp, new FROM changes WHERE hood=? AND subject='hood' AND field='version' ORDER BY stamp DESC LIMIT ?",
                (key, limit))]

    def hood_summary(self, key):
        """Name, last save and head counts of a neighbourhood (live or stored), from the tracker's data."""
        with self.lock:
            h = self.conn.execute("SELECT name, stamp FROM hoods WHERE id=?", (key,)).fetchone()
            st = self.conn.execute("SELECT stamp, data FROM stats WHERE hood=? ORDER BY stamp DESC LIMIT 1", (key,)).fetchone()
        out = {"name": h["name"] if h else None, "saved": (h["stamp"] if h and h["stamp"] else st["stamp"] if st else None)}
        if st:
            d = json.loads(st["data"])
            out.update(households=d.get("households"), sims=d.get("members"), townies=d.get("townies"))
        return out

    # ---------- reading ----------
    def hoods(self):
        with self.lock:
            rows = [{**dict(r), "has_image": bool(r["has_image"])} for r in self.conn.execute(
                "SELECT h.*, (SELECT COUNT(*) FROM hood_images i WHERE i.hood=h.id) AS has_image FROM hoods h ORDER BY h.id")]
        rows = [r for r in rows if re.match(r"\d+~", r["id"])]   # stored versions aren't in the game
        for r in rows:
            inst, _, folder = r["id"].partition("~")
            r["instance"], r["folder"] = int(inst), folder
        return rows

    def hood(self, hood):
        with self.lock:
            h = self.conn.execute("SELECT * FROM hoods WHERE id=?", (hood,)).fetchone()
            if not h:
                return None
            fams = []
            for r in self.conn.execute("SELECT * FROM families WHERE hood=? AND present=1", (hood,)):
                fams.append({"id": r["fam_id"], "name": r["name"], "lot": r["lot"], "funds": r["funds"],
                             "household": bool(r["household"]), "members": json.loads(r["members"]),
                             "lot_saved": r["lot_saved"], "area": r["area"] or ""})
            rr = self.conn.execute("SELECT data FROM rels WHERE hood=?", (hood,)).fetchone()
            lr = self.conn.execute("SELECT data FROM lots WHERE hood=?", (hood,)).fetchone()
            ir = self.conn.execute("SELECT data FROM hood_info WHERE hood=?", (hood,)).fetchone()
            info = json.loads(ir["data"]) if ir else {}
            for f in fams:
                f["about"] = info.get("families", {}).get(str(f["id"]), "")
            pics = [dict(r) for r in self.conn.execute(
                "SELECT name, family, album, lot, caption, taken FROM pictures WHERE hood=? ORDER BY taken DESC, name", (hood,))]
            sims = []
            for r in self.conn.execute("SELECT data, gone, first_seen, last_seen FROM sims WHERE hood=?", (hood,)):
                s = json.loads(r["data"])
                s["gone"] = bool(r["gone"])
                s["first_seen"], s["last_seen"] = r["first_seen"], r["last_seen"]
                sims.append(s)
        fams.sort(key=lambda f: (not f["household"], not f["lot"], f["name"].lower()))
        prefs = self.hood_prefs(hood)
        notes = self.notes(hood)   # read once for the reply and the rotation (audit D11)
        return {"id": hood, "name": h["name"], "stamp": h["stamp"], "families": fams, "sims": sims,
                "notes": notes, "goals": self.goals(hood), "journal": self.journal(hood),
                "faces": self.face_ids(hood), "face_stages": self.face_stage_ids(hood), "stages_before": self.stages_before(hood, sims),
                "grew_before": self.grew_before(hood),
                "rels": json.loads(rr["data"]) if rr else [], "lots": json.loads(lr["data"]) if lr else [],
                "about": info.get("about", ""), "saved_by": info.get("saved_by"),
                "pictures": pics, "prefs": {k: v for k, v in prefs.items() if k not in ("past_told", "map_read", "offscreen_seen", "restored", "time_mods", "unplayed_saves", "copy_plays", "package_time", "round_marks")},   # tracker-only flags stay here
                "offscreen_seen": prefs.get("offscreen_seen"),   # when something besides the player was first seen changing it
                "time_mods_seen": prefs.get("time_mods") or {},   # known time mods seen in its saves (knownmods.py)
                "rotation": self._safe(self.rotation, hood, [s for s in sims if not s.get("species")], notes)}

    @staticmethod
    def _safe(fn, *args):
        """Extras like Rotation must never stop the neighbourhood from loading."""
        try:
            return fn(*args)
        except Exception:  # noqa: BLE001
            import logging
            logging.getLogger("tracker").exception("%s failed", fn.__name__)
            return None

    def search(self, text, hoods, limit=30):
        """Sims (not pets) whose name has every word of `text`, in the given neighbourhoods: [{hood, guid, first, last, age, household, gone}].
        Accents, capitals and the words' order don't matter; "words in quotes" stay together, as in the page's foldText and searchWords."""
        words = search_words(text)
        marks = ",".join("?" * len(hoods))
        if not hoods or not words:
            return []
        with self.lock:
            rows = self.conn.execute(
                "SELECT hood, guid, gone, json_extract(data, '$.first') AS first, json_extract(data, '$.last') AS last, "
                "json_extract(data, '$.age') AS age, json_extract(data, '$.household') AS household, json_extract(data, '$.dead') AS dead FROM sims "
                f"WHERE hood IN ({marks}) AND coalesce(json_extract(data, '$.species'), '') = '' "
                "ORDER BY gone, first, last", tuple(hoods)).fetchall()
        found = []
        for r in rows:
            name = fold_text(f"{r['first'] or ''} {r['last'] or ''}")
            if all(w in name for w in words):
                found.append({**dict(r), "gone": bool(r["gone"])})
                if len(found) == limit:
                    break
        return found

    # the big moments of a life before the tracker, for the neighbourhood's Timeline (H3)
    LIFE_EVENTS = ("Born", "Died", "Family - Marriage - Success", "Family - Adopt Child", "Reputation - Move In",
                   "Reputation - Move Out", "Family - Break Up Spouse (Want)", "Family - Break Up Spouse (Fear)")

    def past_events(self, hood):
        """Births, deaths, marriages, adoptions, moves and break-ups from every Sim's life before the tracker, in the
        game's own order within each Sim (H3). The page groups them by household."""
        marks = ",".join("?" * len(self.LIFE_EVENTS))
        with self.lock:
            rows = [dict(r) for r in self.conn.execute(
                f"SELECT * FROM changes WHERE hood=? AND ((source='past' AND (old IN ({marks}) OR substr(old, 2) IN ({marks}))) "
                "OR source='template') ORDER BY subject, id", (hood, *self.LIFE_EVENTS, *self.LIFE_EVENTS))]
        for r in rows:
            r["label"] = LABELS.get(r["field"], r["field"])
        return rows

    def history(self, hood, subject=None, limit=200, past=False, **more):
        return self.history_page(hood, subject, limit, past, **more)[0]

    def history_page(self, hood, subject=None, limit=200, past=False, fam=None, since=None, before=None, field=None):
        """(rows, where the next older ones start: a [stamp, id] to give as `before`, or None when these are the last).
        `fam`: only a household's and its members' changes; `since`: only later than this time; `field`: only this kind.

        Newest first. Life stories from before the tracker (source 'past') only when asked for.

        Checked against Legacy saves (Part 6, 11 Dec 2026): when a Sim dies the game also empties their partner and
        household, so the same save logs "partner" and "household" cleared; those two rows are left out next to the
        death, as they aren't a break-up or a move. A "new" row is marked `baby` when the Sim was a baby (born or
        adopted: Create-a-Sim can't make babies), so the page and the phone view can say so."""
        q = "SELECT * FROM changes WHERE hood=? AND source != 'template'" + ("" if past else " AND source != 'past'")
        args = [hood]
        if subject:
            q += " AND subject=?"
            args.append(subject)
        if since is not None:
            q += " AND stamp>?"
            args.append(since)
        if field:
            q += " AND field=?"
            args.append(field)
        if before:
            q += " AND (stamp<? OR (stamp=? AND id<?))"
            args += [before[0], before[0], before[1]]
        with self.lock:
            if fam is not None:
                r = self.conn.execute("SELECT members FROM families WHERE hood=? AND fam_id=?", (hood, fam)).fetchone()
                who = ["family:%d" % fam] + (json.loads(r["members"]) if r else [])
                q += f" AND subject IN ({','.join('?' * len(who))})"
                args += who
            rows = [dict(r) for r in self.conn.execute(q + " ORDER BY stamp DESC, id DESC LIMIT ?", [*args, limit + 1])]
            older = [rows[limit - 1]["stamp"], rows[limit - 1]["id"]] if len(rows) > limit else None
            rows = rows[:limit]
            news = {r["subject"] for r in rows if r["field"] == "new"}
            babies = set()
            if news:
                marks = ",".join("?" * len(news))
                babies = {r["subject"] for r in self.conn.execute(
                    f"SELECT DISTINCT subject FROM changes WHERE hood=? AND field='age' AND old='Baby' AND subject IN ({marks})",
                    [hood, *news])}
                for r in self.conn.execute(f"SELECT guid, data FROM sims WHERE hood=? AND guid IN ({marks})", [hood, *news]):
                    try:
                        if json.loads(r["data"]).get("age") == "Baby":
                            babies.add(r["guid"])
                    except (TypeError, ValueError, AttributeError):
                        pass
        died = {(r["subject"], r["stamp"]) for r in rows if r["field"] == "dead" and r["new"] == "Yes"}
        rows = [r for r in rows if not (r["field"] in ("partner", "household") and not r["new"] and (r["subject"], r["stamp"]) in died)]
        for r in rows:
            r["label"] = LABELS.get(r["field"], r["field"])
            if r["field"] == "new" and r["subject"] in babies:
                r["baby"] = True
        return rows, older

    def set_rotation_order(self, hood, fam_ids):
        """Save the play order the player arranged (fam ids, first = 1). An empty list goes
        back to the automatic order. Logged once, not once per household."""
        with self.lock, self.conn:
            self.conn.execute("DELETE FROM notes WHERE hood=? AND field='rotation' AND key LIKE 'family:%'", (hood,))
            for pos, f in enumerate(fam_ids, 1):
                self.conn.execute("INSERT OR REPLACE INTO notes VALUES (?,?,?,?)", (hood, "family:%d" % int(f), "rotation", str(pos)))
            self.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)",
                              (hood, "hood", time.time(), "rotation_order", "", "your own order" if fam_ids else "automatic order", "you"))

    # ---------- per-neighborhood choices (legacy founder, rotation round) ----------
    HOOD_PREFS = ("legacy_founder", "round", "round_set", "rotation_out", "round_breaks", "turn_days", "turn_days_fam", "checklist", "round_skips",
                  "rotation_away", "offscreen_changes")

    def hood_prefs(self, hood):
        with self.lock:
            # substr, not LIKE: a "%" or "_" in a folder name must not match other neighborhoods
            a = f"hood:{hood}:"
            rows = self.conn.execute("SELECT key, value FROM settings WHERE substr(key, 1, ?)=?", (len(a), a)).fetchall()
        return {r["key"].rsplit(":", 1)[1]: json.loads(r["value"]) for r in rows}

    def set_hood_pref(self, hood, key, value):
        if key not in self.HOOD_PREFS:
            raise ValueError("unknown setting")
        days = lambda v: isinstance(v, int) and not isinstance(v, bool) and 0 < v <= 60
        if value is not None and (
                (key == "turn_days" and not days(value))
                or (key == "turn_days_fam" and not (isinstance(value, dict) and all(days(v) for v in value.values())))
                or (key == "checklist" and not (isinstance(value, dict) and all(isinstance(v, list) for v in value.values())))
                or (key in ("rotation_out", "round_breaks") and not isinstance(value, list))
                or (key == "rotation_away" and value not in ("together", "separate", "out"))
                or (key == "offscreen_changes" and value != "off")
                or (key == "round_set" and not (isinstance(value, dict) and set(value) == {"n", "at"} and isinstance(value["n"], int)
                                                and not isinstance(value["n"], bool) and 1 <= value["n"] <= 9999
                                                and isinstance(value["at"], (int, float)) and not isinstance(value["at"], bool)))
                or (key == "round_skips" and not (isinstance(value, list) and len(value) <= 500 and all(
                    isinstance(v, dict) and isinstance(v.get("fam"), int) and isinstance(v.get("at"), (int, float))
                    and v.get("kind") in ("skip", "keep", "played") for v in value)))):
            raise ValueError("bad value")
        with self.lock, self.conn:
            if value is None:
                self.conn.execute("DELETE FROM settings WHERE key=?", (f"hood:{hood}:{key}",))
            else:
                self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (f"hood:{hood}:{key}", json.dumps(value)))

    def rotation_add_back(self, hood, fam):
        """Add back: a household you'd left out is in the rotation again. A round their leaving had finished stays
        finished, and they join the next one (932, the owner's choice). Undo of Leave out puts the setting back as it
        was instead, which opens that round again (407)."""
        with self.lock:
            prefs = self.hood_prefs(hood)
            self.set_hood_pref(hood, "rotation_out", [f for f in prefs.get("rotation_out") or [] if f != fam])
            marks = prefs.get("round_marks")
            if isinstance(marks, dict):
                self.set_setting(f"hood:{hood}:round_marks", roundsplit.came_back(marks, fam))

    # ---------- Storytelling pictures ----------
    def add_pictures(self, hood, pics, max_bytes=8_000_000):
        """Copy new Storytelling pictures into the tracker (so they survive if the game
        later drops them) and refresh album details for ones it already has."""
        with self.lock:
            known = {r["name"]: (r["family"], r["album"], r["lot"], r["caption"], r["taken"]) for r in self.conn.execute(
                "SELECT name, family, album, lot, caption, taken FROM pictures WHERE hood=?", (hood,))}
        added = 0
        changed = []
        for name, p in pics.items():
            meta = (p["family"], p["album"], p["lot"], p["caption"], p["taken"])
            if name in known:
                if known[name] != meta:
                    changed.append((*meta, hood, name))
                continue
            try:
                if os.path.getsize(p["path"]) > max_bytes:
                    continue
                img = safefile.read_shared(p["path"])   # the game may rename it while we read (R7)
                thumb = None
                if p.get("thumb") and os.path.getsize(p["thumb"]) < max_bytes:
                    thumb = safefile.read_shared(p["thumb"])
            except OSError:
                continue
            if img[:3] != b"\xff\xd8\xff":
                continue
            thumb = thumb if thumb and thumb[:3] == b"\xff\xd8\xff" else None
            img_blob, img_ref = self._blob_or_ref(img)
            thumb_blob, thumb_ref = self._blob_or_ref(thumb) if thumb else (None, None)
            with self.lock, self.conn:
                self.conn.execute("INSERT OR REPLACE INTO pictures (hood, name, family, album, lot, caption, taken, seen, img, thumb, img_ref, thumb_ref) "
                                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (hood, name, *meta, time.time(), img_blob, thumb_blob, img_ref, thumb_ref))
            added += 1
        if changed:   # album details that changed, in one go (not one write per picture per save)
            with self.lock, self.conn:
                self.conn.executemany("UPDATE pictures SET family=?, album=?, lot=?, caption=?, taken=? WHERE hood=? AND name=?", changed)
        return added

    def pictures(self, hood):
        """Album pictures: [{name, family, album, lot, caption, taken}] (no images)."""
        with self.lock:
            return [dict(r) for r in self.conn.execute(
                "SELECT name, family, album, lot, caption, taken FROM pictures WHERE hood=? ORDER BY taken DESC", (hood,))]

    def _blobs_or_refs(self, images, workers=8):
        """_blob_or_ref for many images, in order. Writing a file is mostly waiting for the disk (and on Windows for
        the virus scanner), so a few threads at once cut a first reading's thousand portraits from ~4.5 s to ~1 s."""
        unique = list(dict.fromkeys(bytes(d) for d in images))   # Sims often share a picture: write it once
        if len(unique) < 8:
            done = {d: self._blob_or_ref(d) for d in unique}
        else:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="pictures") as pool:
                done = dict(zip(unique, pool.map(self._blob_or_ref, unique)))
        return [done[bytes(d)] for d in images]

    def _blob_or_ref(self, data):
        """(blob, file name) for a new image: its file name, or (if the file can't be written) the bytes as before."""
        try:
            return (None, self.pics.put(data))
        except OSError:
            log.warning("Couldn't write a picture file; keeping it in the database", exc_info=True)
            return (sqlite3.Binary(data), None)

    def pictures_left(self):
        """How many photos and portraits are still inside the database (moved out by move_pictures_out)."""
        with self.lock:
            return sum(self.conn.execute(q).fetchone()[0] for q in (
                "SELECT COUNT(*) FROM pictures WHERE img IS NOT NULL AND img_ref IS NULL",
                "SELECT COUNT(*) FROM face_stages WHERE img IS NOT NULL AND img_ref IS NULL"))

    def move_pictures_out(self, limit=100):
        """Move up to `limit` photos and portraits from the database to files (6.98, audit D1). Each file is written
        and read back before its database copy is emptied, so stopping at any moment loses nothing. Returns how many
        were moved; 0 means none are left (or none could be written)."""
        moved = 0
        for table, key, cols in (("pictures", "name", ("img", "thumb")), ("face_stages", "stage", ("img",))):
            if moved >= limit:
                break
            with self.lock:
                rows = self.conn.execute(f"SELECT rowid, {', '.join(cols)} FROM {table} WHERE img IS NOT NULL AND img_ref IS NULL LIMIT ?",
                                         (limit - moved,)).fetchall()
            for r in rows:
                try:
                    refs = [self.pics.put(r[c]) if r[c] is not None else None for c in cols]
                except OSError:
                    log.warning("Couldn't move a picture out of the database (kept there)", exc_info=True)
                    return moved
                sets = ", ".join(f"{c}_ref=?, {c}=NULL" for c in cols)
                with self.lock, self.conn:
                    self.conn.execute(f"UPDATE {table} SET {sets} WHERE rowid=? AND img_ref IS NULL",
                                      (*refs, r["rowid"]))
                moved += 1
        return moved

    def picture(self, hood, name, thumb=False):
        with self.lock:
            r = self.conn.execute("SELECT img, thumb, img_ref, thumb_ref FROM pictures WHERE hood=? AND name=?", (hood, name)).fetchone()
        if not r:
            return None
        if thumb and (r["thumb"] is not None or r["thumb_ref"]):
            got = self._img(r["thumb"], r["thumb_ref"])
            if got is not None:
                return got
        return self._img(r["img"], r["img_ref"])

    # ---------- stats over time ----------
    def stats(self, hood):
        with self.lock:
            stamps = [r["stamp"] for r in self.conn.execute("SELECT stamp FROM stats WHERE hood=? ORDER BY stamp", (hood,))]
            if len(stamps) > 400:            # plenty of points for a chart, chosen before any is read (audit of 8.47, item 23)
                step = len(stamps) / 400
                stamps = [stamps[int(i * step)] for i in range(400)] + [stamps[-1]]
            rows = []
            for t in stamps:
                r = self.conn.execute("SELECT data FROM stats WHERE hood=? AND stamp=?", (hood, t)).fetchone()
                rows.append({"stamp": t, **json.loads(r["data"])})
                rows[-1].pop("ages", None)   # only used by Rotation, with the next; keeps this reply small
                rows[-1].pop("elder_bars", None)
            events = [dict(r) for r in self.conn.execute(
                "SELECT subject, stamp, field, old, new FROM changes WHERE hood=? AND source='save' "
                "AND field IN ('new','dead','age','level','partner','funds','gone','best','enemy','love','crush','job','career') "
                "ORDER BY stamp", (hood,))]
        return {"rows": rows, "events": events}

    # ---------- play sessions (real time) and Sim days played ----------
    def game_seen(self, start, install=None):
        """The game (started at `start`, from the install folder `install` if known) is running right now."""
        start, now = round(start), time.time()
        with self.lock, self.conn:
            self.conn.execute("INSERT OR IGNORE INTO game_runs (start, seen, install) VALUES (?,?,?)", (start, now, install))
            self.conn.execute("UPDATE game_runs SET seen=?, install=COALESCE(install, ?) WHERE start=?", (now, install, start))

    def game_last_seen(self, install):
        """When the game was last seen running from this install (the latest run's last check), or None."""
        with self.lock:
            rows = self.conn.execute("SELECT seen, install FROM game_runs WHERE install IS NOT NULL").fetchall()
        times = [r["seen"] for r in rows if _same_path(r["install"], install)]
        return max(times) if times else None

    def last_runs(self):
        """Installs that ran, the latest first (runs from before v6.78 don't say)."""
        with self.lock:
            return [r["install"] for r in self.conn.execute(
                "SELECT install FROM game_runs WHERE install IS NOT NULL ORDER BY start DESC LIMIT 50")]

    def play_near(self, prefix, t, wait=2 * 86400):
        """(hood, family id) being played at time t in one game folder (hood keys starting with `prefix`): the first
        household saved after t. If none was saved within `wait`, the last one saved before t. None to wait longer."""
        like = prefix.replace("%", "").replace("_", "") + "%"
        with self.lock:
            r = self.conn.execute("SELECT hood, fam_id FROM plays WHERE hood LIKE ? AND stamp >= ? AND stamp <= ? ORDER BY stamp LIMIT 1",
                                  (like, t, t + wait)).fetchone()
            if r is None and time.time() - t > wait:
                r = self.conn.execute("SELECT hood, fam_id FROM plays WHERE hood LIKE ? AND stamp < ? ORDER BY stamp DESC LIMIT 1",
                                      (like, t)).fetchone()
        return (r["hood"], r["fam_id"]) if r else None

    def game_runs_since(self, t, install=None):
        """Start times of the game runs that began after `t` (oldest first). With `install`: only runs of that
        install, and older runs that don't say which one ran."""
        with self.lock:
            rows = self.conn.execute("SELECT start, install FROM game_runs WHERE start > ? ORDER BY start", (t,)).fetchall()
        return [r["start"] for r in rows if install is None or r["install"] is None or _same_path(r["install"], install)]

    def sessions(self):
        """Play sessions worked out from lot saves: [{hood, fam, start, end}].

        The game doesn't record play time, so: a household's session runs from when the
        game started, or from the previous *other* household's lot save in the same game
        run (whichever is later), to its own last save before switching. Start is None
        when the tracker didn't see the game running then (length unknown)."""
        with self.lock:
            # (416) not the copies kept for Undo after a game folder moved (movedsaves.py): each turn would count twice
            events = self.conn.execute("SELECT hood, fam_id, stamp FROM plays WHERE hood NOT LIKE 'was~%' AND hood NOT LIKE 'moved~%' ORDER BY stamp").fetchall()
            runs = self.conn.execute("SELECT start, seen, install FROM game_runs ORDER BY start").fetchall()
        installs = {}

        def install_of(hood):   # a run counts for a neighborhood only if its own edition ran (or the run doesn't say)
            if hood not in installs:
                try:
                    installs[hood] = self.install_of_hood(hood) if self.install_of_hood else None
                except Exception:  # noqa: BLE001
                    installs[hood] = None
            return installs[hood]

        # The first run (by start) that covers a time, found without walking every run for every save (audit D11:
        # 3.4 s for four years of play). Runs are in start order; `reach` is the latest end seen so far, which
        # only grows, so the first run that could still cover a time is found by bisect.
        starts = [r["start"] for r in runs]
        reach, top = [], float("-inf")
        for r in runs:
            top = max(top, r["seen"])
            reach.append(top)
        found = {}

        def run_of(t, hood):
            key = (t, hood)
            if key not in found:
                own, hit = install_of(hood), None
                for k in range(bisect.bisect_left(reach, t - 180), bisect.bisect_right(starts, t + 5)):
                    r = runs[k]
                    if r["start"] - 5 <= t <= r["seen"] + 180 and (own is None or r["install"] is None or _same_path(r["install"], own)):
                        hit = r["start"]
                        break
                found[key] = hit
            return found[key]
        out, prev = [], None
        for e in events:
            run = run_of(e["stamp"], e["hood"])
            if prev and out and (prev["hood"], prev["fam_id"]) == (e["hood"], e["fam_id"]) and run is not None \
                    and run == run_of(prev["stamp"], prev["hood"]):
                out[-1]["end"] = e["stamp"]          # saved again while still playing the same household
            else:
                start = None
                if run is not None:
                    start = run
                    if prev and run_of(prev["stamp"], prev["hood"]) == run:
                        start = max(start, prev["stamp"])
                out.append({"hood": e["hood"], "fam": e["fam_id"], "start": start, "first": e["stamp"], "end": e["stamp"]})
            prev = e
        return out

    # where a new stage's countdown starts (its length, on the game's default lifespans)
    STAGE_START = {"Toddler": 3, "Child": 7, "Teen": 14, "Adult": 28}
    NEXT_AGE = {"Baby": "Toddler", "Toddler": "Child", "Child": "Teen", "Teen": "Adult"}

    @classmethod
    def _days_between(cls, before, after, members):
        """Sim days a household played between two age-countdown snapshots ({guid: [age, days left]}).
        A household only ages while it's being played, so the drop in its Sims' countdowns is
        the number of days played. Median of the members, so one odd Sim doesn't skew it.
        A Sim who grew up in between ran their old countdown down to -1 (one more 6 pm tick than the days that were
        left), then started the new stage's at its length. An elder's length is their own (kept with the age bar since
        8.54); from a save without it, the days up to their birthday are counted, which is the least it can have been
        (107: a household whose only Sim became an elder had no days, so its turn never finished)."""
        days = []
        for g in members:
            b, a = before.get(g), after.get(g)
            if not b or not a:
                continue
            (age0, left0), (age1, left1) = b[:2], a[:2]
            if age1 == age0 and left0 >= left1:
                days.append(left0 - left1)
            elif cls.NEXT_AGE.get(age0) == age1 and age1 in cls.STAGE_START and left1 <= cls.STAGE_START[age1]:
                days.append(left0 + 1 + cls.STAGE_START[age1] - left1)   # grew up during the session
            elif (age0, age1) == ("Adult", "Elder"):
                days.append(left0 + 1 + (max(a[2] - left1, 0) if len(a) > 2 else 0))
        if not days:
            return None
        days.sort()
        return days[len(days) // 2]

    def rotation(self, hood, sims, notes):
        """The rotation, with households living away from home (University, Downtown and other areas)
        handled as the player chose: in the same rotation (the default), in a rotation of their own
        ("separate", returned under "away"), or left out ("out")."""
        mode = self.hood_prefs(hood).get("rotation_away") or "together"
        with self.lock:
            away = {r["fam_id"] for r in self.conn.execute(
                "SELECT fam_id FROM families WHERE hood=? AND household=1 AND present=1 AND lot!=0 AND COALESCE(area,'')!=''", (hood,))}
        if mode == "together" or not away:
            r = self._rotation(hood, sims, notes, numbered=True)
        else:
            r = self._rotation(hood, sims, notes, skip=away, numbered=True)
            if mode == "separate":
                r["away"] = self._rotation(hood, sims, notes, only=away)
        r["away_mode"], r["away_fams"] = mode, sorted(away)
        # How you've been playing, from every lot save known (this save, old copies, what the tracker saw)
        copy_plays = self.hood_prefs(hood).get("copy_plays") or []
        events = [(t, f) for f, t in self.plays_of(hood) if t] + [(t, f) for f, t in copy_plays]
        start = self.tracking_start(hood)
        r["pattern"] = rotimport.rotation_pattern(events, r["order"], start)
        r["before"] = self._days_before(hood, start)
        return r

    def _days_before(self, hood, start):
        """Sim days each household played before the tracker started, from old copies (and the game's backups read
        as copies): the drop in its Sims' age bars from one copy to the next, and from the last to the tracker's
        first reading, as for a turn (_days_between). A household only ages while it's played, so any drop is
        play; two turns between the same two copies count as one. {"fams": {id: {"days", "turns"}}, "from",
        "to", "copies"}, or None without at least one copy before the first reading."""
        if start is None:
            return None
        rows = [(t, a) for t, a, _w in self._age_rows(hood) if t <= start + 1]
        if len(rows) < 2:
            return None
        with self.lock:
            fams = {r["fam_id"]: json.loads(r["members"]) for r in self.conn.execute(
                "SELECT fam_id, members FROM families WHERE hood=? AND household=1 AND present=1", (hood,))}
        out = {}
        for (_t0, a), (_t1, b) in zip(rows, rows[1:]):
            for f, members in fams.items():
                d = self._days_between(a, b, members)
                if d:
                    x = out.setdefault(str(f), {"days": 0, "turns": 0})
                    x["days"] += d
                    x["turns"] += 1
        return {"fams": out, "from": rows[0][0], "to": rows[-1][0], "copies": len(rows) - 1}

    def _age_rows(self, hood):
        """[(stamp, age bars, Sims away from home)] of every save, oldest first, for the rotation. Read again only when the stats
        rows change (checked by a cheap fingerprint), not on every refresh: a keen player saves thousands of
        times a year, and re-reading every row each time added up. After a save only its own row is read (audit of
        8.47, item 23), as long as the rows before it are the ones already read."""
        with self.lock:
            sig = tuple(self.conn.execute("SELECT COUNT(*), MAX(stamp), TOTAL(LENGTH(data)) FROM stats WHERE hood=?", (hood,)).fetchone())
            hit = self._ages.get(hood)
            if hit and hit[0] == sig:
                return hit[1]
            old, new = [], None
            shared = hit[2] if hit else {}
            if hit and hit[0][0] and sig[0] > hit[0][0]:
                new = self.conn.execute("SELECT stamp, data, LENGTH(data) AS n FROM stats WHERE hood=? AND stamp>? ORDER BY stamp",
                                        (hood, hit[0][1])).fetchall()
                if len(new) == sig[0] - hit[0][0] and sum(r["n"] for r in new) == sig[2] - hit[0][2]:
                    old = hit[1]
                else:
                    new = None
            if new is None:
                new, shared = self.conn.execute("SELECT stamp, data FROM stats WHERE hood=? ORDER BY stamp", (hood,)), {}
            rows = list(old)
            for r in new:
                d = json.loads(r["data"])
                if d.get("ages_from") == AGES_FROM and d.get("ages") is not None:
                    bars = d.get("elder_bars") or {}
                    ages = {g: [*a, bars[g]] if g in bars else a for g, a in d["ages"].items()} if bars else d["ages"]
                    rows.append((r["stamp"], AgeBars(ages, shared), frozenset(d.get("away") or ())))
            self._ages[hood] = (sig, rows, shared)
            return rows

    def away_saves(self, hood):
        """[(save time, frozenset of Sims away from home)] for every save, if a community-time mod had Sims out in
        any of them; else [] (audit TM5: the reload rule only changes in a game with such a mod)."""
        rows = self._age_rows(hood)
        return [(t, w) for t, _a, w in rows] if any(w for *_x, w in rows) else []

    def _arrivals(self, hood):
        """rounds.arrivals of the map's states, read again only when one is added."""
        with self.lock:
            sig = tuple(self.conn.execute("SELECT COUNT(*), MAX(stamp) FROM map_states WHERE hood=?", (hood,)).fetchone())
            if self._came.get(hood, (None,))[0] != sig:
                self._came[hood] = (sig, roundsplit.arrivals(self.map_states(hood)))
            return self._came[hood][1]

    def note_rounds(self, hood):
        """Mark the rounds finished so far (the Watcher asks before and after each save it reads), so a household that
        moves out or is left out before the page next looks changes none of them."""
        with self.lock:
            sims = [{"guid": r["guid"], "gone": r["gone"], "dead": r["dead"]} for r in self.conn.execute(
                "SELECT guid, gone, json_extract(data, '$.dead') AS dead FROM sims WHERE hood=?", (hood,))]
        if sims:
            self._safe(self.rotation, hood, sims, {})

    def _rotation(self, hood, sims, notes, only=None, skip=(), numbered=False):
        """Everything the Rotation view needs, worked out automatically from play sessions:

        - rounds: a round ends once every household in the rotation has been played; the next
          play starts a new round (the player can also force a new round, "round_breaks"). A finished
          round stays finished whoever moves in or out later (rounds.py, "round_marks").
        - each session's real time and Sim days (from age bars before and after it).
        - order: your Rotation numbers if you typed any, else the order you played last round,
          else whoever has waited longest. "Up next" is the first not yet played this round.
        - keeping in step: Sim days played since tracking began, and how far behind the leader.
        - numbering: rounds count from 1 at the first play the tracker saw, unless the player said which round
          was under way at some moment ("round_set" {n, at}, typed or found by rotimport.py): then every round is
          numbered from that one (`numbered`: the main rotation only, not households living away)."""
        prefs = self.hood_prefs(hood)
        out_of = set(prefs.get("rotation_out") or [])
        breaks = sorted(prefs.get("round_breaks") or [])
        # Your choices about a household this round: "skip" (sit this round out), "keep" (it was
        # passed over, but leave it as it is) or "played" (counted as played, E20). Each applies to the round it was made in.
        choices = [c for c in (prefs.get("round_skips") or []) if isinstance(c, dict)]

        def skipped_between(t0, t1, kinds=("skip", "played")):   # (E20: "played", marked by hand, finishes a turn as well)
            return {c["fam"] for c in choices if c.get("kind") in kinds and (t0 is None or c["at"] >= t0) and (t1 is None or c["at"] <= t1)}
        alive = {x["guid"] for x in sims if not x.get("dead") and not x.get("gone")}
        with self.lock:
            fam_rows = self.conn.execute("SELECT fam_id, name, lot, members, lot_saved FROM families WHERE hood=? AND household=1 AND present=1",
                                         (hood,)).fetchall()
        rows = self._age_rows(hood)
        fams = {}
        for r in fam_rows:
            members = [g for g in json.loads(r["members"]) if g in alive]
            if members:
                fams[r["fam_id"]] = {"id": r["fam_id"], "name": r["name"], "lot": r["lot"], "members": members}
        active = [f for f in fams if fams[f]["lot"] and f not in out_of and f not in skip and (only is None or f in only)]
        if only is not None or skip:   # a rotation of part of the neighborhood: only those households' plays count
            fams = {f: v for f, v in fams.items() if f not in skip and (only is None or f in only)}

        stamps = [st for st, *_ in rows]

        def row_after(t):
            i = bisect.bisect_left(stamps, t - 2)
            return rows[i][1] if i < len(rows) else None

        def from_row(ses, last_end):
            """The age bars a session's days count from: the save before it, or with a community-time mod, the save
            before the household went out (audit TM4): Sims age while they're out, and the game doesn't save their
            own lot then, so that time belongs to the household's next session at home. Never back past the end of
            its last session, so no day is counted twice."""
            i = bisect.bisect_left(stamps, ses["first"] - 2)
            members = set(fams[ses["fam"]]["members"])
            while (i > 1 and rows[i - 1][2] & members
                   and (last_end is None or rows[i - 2][0] >= last_end - 2)):
                i -= 1
            return rows[i - 1][1] if i > 0 else None

        every = [x for x in self.sessions() if x["hood"] == hood]
        sessions = [x for x in every if x["fam"] in fams]
        ended = {}
        for ses in sessions:
            ses["secs"] = ses["end"] - ses["start"] if ses["start"] is not None else None
            b, a = from_row(ses, ended.get(ses["fam"])), row_after(ses["end"])
            ended[ses["fam"]] = ses["end"]
            ses["days"] = self._days_between(b, a, fams[ses["fam"]]["members"]) if b and a else None

        # rounds (rounds.py: a finished one stays finished)
        kept_marks, which = prefs.get("round_marks") if isinstance(prefs.get("round_marks"), dict) else {}, "away" if only is not None else "main"
        marks = roundsplit.clean(kept_marks.get(which))
        opened = kept_marks.get(which + "_open")
        rounds, now_marks, complete, joining, now_open = roundsplit.split(every if only is None and not skip else sessions, active, breaks, skipped_between,
                                                                          self._arrivals(hood), marks, opened)
        for rnd in rounds:   # (the turns of a household that's gone count for the round they were in, and nothing else)
            rnd["fams"] = {f: x for f, x in rnd["fams"].items() if f in fams}
        if now_marks != marks or now_open != opened:
            self.set_setting(f"hood:{hood}:round_marks", {**kept_marks, which: now_marks, which + "_open": now_open})
        cur = rounds[-1] if rounds else {"n": 1, "start": None, "fams": {}}
        # Your own numbering: the round under way when you gave its number (the first round, if none had started)
        shift, rs = 0, prefs.get("round_set") if numbered else None
        if isinstance(rs, dict) and isinstance(rs.get("n"), int) and isinstance(rs.get("at"), (int, float)):
            shift = rs["n"] - max([r["n"] for r in rounds if r["start"] is not None and r["start"] <= rs["at"]] or [1])
        by_hand = {f for f in skipped_between(cur["start"], None, ("played",)) if f in active}
        skipped = {f for f in skipped_between(cur["start"], None, ("skip",)) if f in active and f not in cur["fams"]}
        kept = {c["fam"] for c in choices if c.get("kind") == "keep" and (cur["start"] is None or c["at"] >= cur["start"])}

        # order
        def num(f):
            try:
                n = float(str((notes.get("family:%d" % f) or {}).get("rotation", "")).strip())
            except ValueError:
                return None
            return n if math.isfinite(n) else None   # ("inf" or "nan" typed as a place: audit 20 Dec)
        last_end = {}
        for ses in sessions:
            last_end[ses["fam"]] = ses["end"]
        # Not played while the tracker watched: when the game last saved its lot (a save it has never seen, or a
        # household not played since), so whoever has waited longest comes first. Lots saved together (the game
        # saving the whole neighbourhood) don't count: those households wait longest of all.
        saved = [(r["lot_saved"], r["fam_id"]) for r in fam_rows if r["lot_saved"] and r["fam_id"] in fams]
        whole = rotimport.whole_saves(saved)
        unplayed = prefs.get("unplayed_saves") if isinstance(prefs.get("unplayed_saves"), dict) else {}
        for t, f in saved:
            if t not in whole and unplayed.get(str(f)) != t:
                last_end.setdefault(f, t)
        prev_round = rounds[-2] if len(rounds) > 1 else cur

        def places(rnd):
            firsts = sorted(rnd["fams"], key=lambda f: min(x["end"] for x in rnd["fams"][f]))
            return {f: i for i, f in enumerate(firsts)}
        place, older = places(prev_round), {}
        # A household that sat last round out (or was left out for a while) goes back to its place
        # from the last round it was played in, rather than to the end.
        for rnd in (rounds[-7:-2] if len(rounds) > 1 else [])[::-1]:
            for f, i in places(rnd).items():
                if f not in place and f not in older:
                    older[f] = i

        # Automatic order: as you played them last round (this round, in round 1), then whoever
        # has waited longest. A number typed in a household's Rotation box moves it to that place.
        def key(f):
            p = place.get(f, older.get(f))
            return (p is None, p or 0, f in older, last_end.get(f, 0), fams[f]["name"].lower())
        order = sorted((f for f in active if num(f) is None), key=key)
        for f in sorted((f for f in active if num(f) is not None), key=lambda f: (num(f), fams[f]["name"].lower())):
            order.insert(max(0, min(len(order), int(num(f)) - 1)), f)
        fixed = [f for f in active if num(f) is not None]

        # Passed over: not played yet this round although a household after it in the order has
        # been (you played someone else while it was up next). Only once there's an order to go
        # by: your own, or last round's. Households skipped this round wait at the bottom.
        passed = []
        if len(rounds) > 1 or fixed:
            for i, f in enumerate(order):
                if f not in cur["fams"] and f not in skipped and f not in by_hand and f not in kept and f not in joining and any(g in cur["fams"] for g in order[i + 1:]):
                    passed.append(f)
        order = [f for f in order if f not in skipped] + [f for f in order if f in skipped]

        # Turn length in Sim days: one for everyone, or a household's own. A household whose
        # turn this round is still short of it stays "up next" until it's reached.
        def target(f):
            fam_t = prefs.get("turn_days_fam")
            own = fam_t.get(str(f)) if isinstance(fam_t, dict) else None
            t = own if own else prefs.get("turn_days")
            return int(t) if isinstance(t, (int, float)) and t > 0 else None

        def round_days(f):
            return sum(x["days"] or 0 for x in cur["fams"].get(f, []))

        def finished(f):
            return f in skipped or f in by_hand or f in joining or (f in cur["fams"] and (target(f) is None or round_days(f) >= target(f)))
        if complete and all(finished(f) for f in active):
            up_next = next((f for f in order if f not in skipped), order[0] if order else None)
        else:
            up_next = next((f for f in order if not finished(f)), None)

        # keeping in step
        ended_before = {x["end"]: prev["end"] for prev, x in zip(sessions, sessions[1:])}
        info = {}
        for f in fams:
            ss = [x for x in sessions if x["fam"] == f]
            mine = cur["fams"].get(f, [])
            known_days = [x["days"] for x in ss if x["days"] is not None]
            info[str(f)] = {
                "in": f in active,
                "last": ss[-1]["end"] if ss else None,
                "last_secs": ss[-1]["secs"] if ss else None,
                "last_days": ss[-1]["days"] if ss else None,
                "round_days": sum(x["days"] or 0 for x in mine) if mine else 0,
                "round_secs": sum(x["secs"] or 0 for x in mine),
                "round_played": bool(mine),
                "total_days": sum(known_days),
                "total_secs": sum(x["secs"] or 0 for x in ss),
                "sessions": len(ss),
                # its last turn, and when the turn before it (anyone's) ended: the log below holds only the newest 60
                "turn": {"start": ss[-1]["start"], "end": ss[-1]["end"], "secs": ss[-1]["secs"], "days": ss[-1]["days"],
                         "after": ended_before.get(ss[-1]["end"])} if ss else None,
                "target": target(f),
                "turn_done": f in by_hand or bool(f in cur["fams"] and target(f) and round_days(f) >= target(f)),
            }
        # Drift: compare Sim days over finished rounds only (a household waiting for its turn
        # this round isn't behind), against the typical household. + is ahead, - is behind.
        done_days = {f: sum(x["days"] or 0 for x in sessions if x["fam"] == f and x.get("round", 0) < cur["n"]) for f in active}
        if len(rounds) > 1 and done_days:
            vals = sorted(done_days.values())
            typical = vals[len(vals) // 2]
            for f in active:
                info[str(f)]["drift"] = done_days[f] - typical
        played_days = sorted(info[str(f)]["round_days"] for f in cur["fams"] if f in active)
        log = [{"fam": x["fam"], "start": x["start"], "end": x["end"], "secs": x["secs"], "days": x["days"],
                "round": x["round"] + shift if x.get("round") and x["round"] + shift > 0 else None}
               for x in sessions[-60:]][::-1]
        return {"skipped": sorted(skipped), "marked": sorted(f for f in by_hand if f not in cur["fams"] or (target(f) and round_days(f) < target(f))), "passed": passed, "joining": sorted(joining),
                "round": {"n": max(1, cur["n"] + shift), "first": max(1, 1 + shift), "tracked": cur["n"],
                          "start": cur["start"], "complete": complete, "played": sorted(set(cur["fams"]) | by_hand),
                          "typical_days": played_days[len(played_days) // 2] if played_days else None},
                "order": order, "fixed": fixed, "up_next": up_next, "fams": info, "log": log, "tracked": bool(sessions)}
