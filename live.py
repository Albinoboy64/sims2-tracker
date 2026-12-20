"""Live data from the game, through the tracker bridge (TS2Tracker.lua, bridge version 2 or later, needs TS2 Extender).

While a lot is loaded, the bridge rewrites Documents\\EA Games\\<game>\\TS2Tracker\\live.json every few seconds with
the game clock and, for each Sim on the lot, a few of the game's own "person data" values (the same numbers the save
keeps at offset 0x0C + 2 x index of the Sim's SDSC record) and their needs (relationships too, up to Live link 15;
since 16 they come from the save). This module reads
that file as untrusted input (size limit, strict JSON, every value type- and range-checked, unknown keys dropped)
and turns it into the same fields the save reader makes (sims2data), so the page shows them the same way.

Nothing here is ever written into the history: when the game saves, the save's values take over again.
The only file written is want.txt in the same folder (how often to read, and the household being played).
"""
import os
import re
import time

import bridge
import safefile
import sims2data as sd

FOLDER = "TS2Tracker"
MAX_BYTES = bridge.MAX_LIVE   # the file is read by bridge.read_live_file, which keeps to this
STALE = 30            # seconds: older than this, the game has left the lot (Live links before 18)
STALE_18 = 60         # the same for Live link 18 and later (readings up to every 15 s, 7.56)
HALF_WRITTEN = 15     # seconds the last good live.json stands in for one that can't be read (being written)
_LAST = {}            # live.json path -> (its bytes, its JSON, when read): bridge.read_live_file's cache for read
MAX_SIMS, MAX_VALUES, MAX_RELS = 40, 64, 400


def index(offset):
    """Person data index of an SDSC offset (entry N lives at 0x0C + 2 x N)."""
    return (offset - 0x0C) // 2


SKILL_IDX = {k: index(o) for k, o in sd.SKILLS}
PERSONALITY_IDX = {k: index(o) for k, o in sd.PERSONALITY}
I_JOB_PERF, I_FATNESS, I_AGE_DAYS = index(sd.O_JOB_PERF), index(sd.O_FATNESS), index(sd.O_AGE_DAYS_LEFT)
# The age countdown is person data 91 (sims2data.O_AGE_DAYS_LEFT). Live links 16 to 18 asked for 156 instead, the
# stage's full length, which never counts down: their age reading isn't used, and Live asks for the update (19).
AGE_BRIDGE = 19
I_ASP_POINTS, I_INFLUENCE, I_REPUTATION = index(sd.O_ASP_POINTS), index(sd.O_INFLUENCE), index(sd.O_REPUTATION)
I_HOBBY, I_INTERESTS, I_NID = index(sd.O_HOBBY_ENTHUSIASM), index(sd.O_INTERESTS), 31
# The aspiration meter: the game's "Aspiration Score" (its PersonData table, read in game 2026-12-02: -17 and 31 for
# two teens), from -100 to 100. Its levels come from the game's "Aspiration - Get Level" (research note G2, Part 6):
# platinum from 75, gold from 50, then 25, 0 and -50; failure at -99 or lower. The page names them (aspWord).
I_ASP_SCORE = 160
# The game's own motive numbers (its MotiveIndex table, read in game 2026-12-02); -100 to 100.
NEEDS = [("hunger", 7), ("comfort", 6), ("bladder", 9), ("energy", 5), ("fun", 15), ("social", 14),
         ("hygiene", 8), ("room", 13)]
MOOD = 3
# The game's simulator globals (its SimulatorGlobal table).
G_HOUR, G_DAY, G_MINUTE, G_MONTH, G_YEAR, G_FAMILY, G_HOUSE = 0, 1, 5, 7, 8, 9, 10
G_SPEED, G_PAUSED, G_WEEKDAY, G_HOOD = 16, 17, 34, 40
G_SELECTED = 3        # "Selected Person ID": the object id of the Sim the player has selected (bridge 12)
I_AGE = 58            # the life stage code (sims2data.AGES), to leave out a Sim who grew up since the save
# bridge 15: free will, utility bills (energy, water), whether Sims age, lot value and objects' value (x 1000 + rest)
G_FREE_WILL, G_BILL_POWER, G_BILL_WATER, G_AGEING = 30, 38, 39, 42
G_LOT_DIV, G_LOT_MOD, G_OBJ_DIV, G_OBJ_MOD = 46, 47, 48, 49
G_BUDGET_MOD, G_BUDGET_DIV = 13, 14   # the played household's money: div x 10,000 + mod (bridge 13; the Grunts' 7,225)
# Seasons' weather by the game's own names (bridge 13); anything else is dropped. Fall is shown as Autumn.
WEATHER = {"season": {"Spring": "Spring", "Summer": "Summer", "Fall": "Autumn", "Winter": "Winter"},
           "precip": {"None": None, "Rain": "rain", "Snow": "snow", "Hail": "hail"},
           "intensity": {"None": None, "Light": "light", "Heavy": "heavy", "Torrential": "torrential"}}
I_AUTONOMOUS = 166    # "Interaction Autonomous": the Sim chose what they're doing themselves (bridge 12)
NAME = re.compile(r"^([^\x00-\x1f/\\:]{1,40}?)_[A-Za-z]+\d+ - (.{1,40})$")   # "N001_User00011 - Don"; any prefix (audit WC6)


def _int(x, lo=-1_000_000, hi=1_000_000_000):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x or not lo <= x <= hi:
        return None
    return int(x)


def _values(d, limit=MAX_VALUES):
    """{index: int} from {"<index>": number}, at most `limit` of them."""
    out = {}
    if not isinstance(d, dict):
        return out
    for k, v in list(d.items())[:limit]:
        if isinstance(k, str) and k.isascii() and k.isdigit() and len(k) <= 3:   # ("²" is a digit to isdigit, not to int)
            n = _int(v)
            if n is not None:
                out[int(k)] = n
    return out


def _s16(v):
    return v - 65536 if 32767 < v < 65536 else v


def read(user_dir, now=None):
    """The latest live.json of one game, checked: {"seen", "age", "fresh", "where", "clock", "sims", "rels", "ms"},
    or None if there is none or it can't be trusted. "sims" is a list of {"nid", "name", "hood", "person", "motives"}."""
    # the same reader as bridge.read_live, with "fresh" worked out here: an unchanged file isn't parsed again, and the
    # last good one stands in for HALF_WRITTEN seconds for one caught while the game was writing it
    got = bridge.read_live_file(user_dir, _LAST, HALF_WRITTEN, MAX_BYTES + 1)
    if got is None:
        return None
    st, d = got
    age = (now if now is not None else time.time()) - st.st_mtime
    if age < -120:   # dated in the future (a clock change, a copied folder): not a reading of now (audit 7.56)
        return None
    sims = []
    raw = d.get("sims")
    for s in (raw if isinstance(raw, list) else [])[:MAX_SIMS]:
        if not isinstance(s, dict):
            continue
        nid = _int(s.get("nid"), 1, 65535)
        if nid is None:
            continue
        name = s.get("name") if isinstance(s.get("name"), str) else ""
        m = NAME.match(name[:80])
        act = s.get("act") if isinstance(s.get("act"), dict) else {}
        act = {"obj": _int(act.get("obj"), 1, 1_000_000_000), "name": act["name"][:80]} if isinstance(act.get("name"), str) and act["name"].strip() else None
        sims.append({"nid": nid, "hood": m.group(1).upper() if m else None, "first": m.group(2) if m else None,
                     "obj": _int(s.get("obj"), 1, 1_000_000_000), "act": act,
                     "person": _values(s.get("p")), "motives": {k: v for k, v in _values(s.get("m"), 16).items() if k < 16}})
    rels = []
    raw = d.get("rels")
    for r in (raw if isinstance(raw, list) else [])[:MAX_RELS]:
        if isinstance(r, list) and len(r) == 6:
            a, b = _int(r[0], 1, 65535), _int(r[1], 1, 65535)
            vals = [_int(x, -1_000_000, 1_000_000) for x in r[2:]]
            if a and b and a != b and vals[0] is not None and vals[2] is not None:
                rels.append([a, b] + vals)
    ms = d.get("ms")
    every = d.get("every")
    w = d.get("weather") if isinstance(d.get("weather"), dict) else {}
    weather = {k: names[w[k]] for k, names in WEATHER.items() if isinstance(w.get(k), str) and names.get(w[k])}
    # (bridge 20, phase 3.3) snow lying on the ground (0 none, 1 light, 2 heavy) and a cloudy sky, as numbers
    if _int(w.get("ground"), 0, 2) is not None:
        weather["ground"] = _int(w.get("ground"), 0, 2)
    if _int(w.get("sky"), 0, 1) is not None:
        weather["cloudy"] = w["sky"] == 1
    # (bridge 21, r64) an Open for Business lot's takings: all periods' profit, income, expenses and hours open, the
    # rank, and the period now running; and each pet's learned commands by name (about -1000 to 1000, 1000 learned)
    biz = None
    b = d.get("biz") if isinstance(d.get("biz"), dict) else {}
    t = b.get("t") if isinstance(b.get("t"), list) and len(b["t"]) == 4 else None
    if t and all(_int(x, -10**9, 10**9) is not None for x in t) and t[3] >= 0:
        biz = dict(zip(("profit", "income", "expenses", "hours"), (int(x) for x in t)))
        if _int(b.get("rank"), 0, 10) is not None:
            biz["rank"] = int(b["rank"])
        n = b.get("now")
        if isinstance(n, list) and len(n) == 3 and all(_int(x, -10**9, 10**9) is not None for x in n):
            biz["now"] = dict(zip(("income", "expenses", "hours"), (int(x) for x in n)))
    pets = {}
    for nid, cmds in (d.get("pets") if isinstance(d.get("pets"), dict) else {}).items():
        nid = _int(int(nid) if isinstance(nid, str) and nid.isascii() and nid.isdigit() else None, 1, 65535)
        if nid and isinstance(cmds, dict):
            got = {PET_COMMANDS[k]: max(-1000, min(1000, int(v))) for k, v in cmds.items()
                   if k in PET_COMMANDS and _int(v, -100_000, 100_000) is not None}
            if got:
                pets[nid] = got
        if len(pets) >= 40:
            break
    # Live link 18 and later read at most every 15 s, and a pass over a busy lot at a low frame rate can add as much
    # again: a minute before the lot counts as left (final review before 7.56; leaving writes "hood" straight away)
    fresh_for = STALE_18 if (_int(d.get("bridge"), 0, 1000) or 0) >= 18 else STALE
    return {"seen": st.st_mtime, "age": age, "fresh": age < fresh_for,
            "where": d.get("where") if d.get("where") in ("start", "hood", "lot") else None,
            "bridge": _int(d.get("bridge"), 0, 1000), "clock": _values(d.get("clock"), 64),
            "sims": sims, "rels": rels, "ms": round(ms, 2) if _int(ms, 0, 100_000) is not None else None,
            "every": _int(every, 2, 60), "weather": weather, "biz": biz, "pets": pets}


def doing(act, autonomous, guid_of_obj):
    """What a Sim is busy with, from the object of their current interaction (bridge 12): {"with": guid} for another
    Sim on the lot, otherwise {"what": the object's name, shortened ("Bed - Double - Cheap" -> "Bed"), "full"};
    "auto" if the Sim chose it themselves. None when they aren't busy or the name can't be used."""
    if not act:
        return None
    out = {"auto": autonomous == 1}
    g = guid_of_obj.get(act.get("obj"))
    name = re.sub(r"[\x00-\x1f]", "", act["name"]).strip()
    if g:
        out["with"] = g
    elif NAME.match(name):   # a Sim not on this lot's list (still arriving): their first name
        out["what"] = NAME.match(name).group(2)
    else:
        parts = [p.strip() for p in name.split(" - ") if p.strip()]
        if not parts:
            return None
        out["what"] = parts[-1] if parts[0] == "NPC" and len(parts) > 1 else parts[0]   # "NPC - Mail Carrier"
        out["full"] = name
    return out


def sim_fields(person, motives, saved=None):
    """The save reader's fields from live person data (only those the game answered), plus "needs" and "mood".
    `saved` is the Sim as the tracker has them from the save, to keep fields that only make sense for some Sims."""
    saved = saved or {}
    out = {}
    if all(i in person for i in SKILL_IDX.values()):
        out["skills"] = {k: round(min(max(person[i], 0), 1000) / 100, 2) for k, i in SKILL_IDX.items()}
    if all(i in person for i in PERSONALITY_IDX.values()):
        out["personality"] = {k: min(max(person[i], 0), 1000) // 100 for k, i in PERSONALITY_IDX.items()}
    if I_JOB_PERF in person and saved.get("performance") is not None:
        out["performance"] = max(-100, min(100, _s16(person[I_JOB_PERF])))
    if I_FATNESS in person and saved.get("fitness") is not None:
        out["fitness"] = round(100 - min(max(person[I_FATNESS], 0), 1000) / 10)
    if I_AGE_DAYS in person and saved.get("age_days_left") is not None:
        out["age_days_left"] = _s16(person[I_AGE_DAYS])   # 0 and below are real values (the last day, overdue)
    if I_ASP_POINTS in person:
        out["asp_points"] = max(person[I_ASP_POINTS], 0) * 10
    if I_ASP_SCORE in person:
        out["asp_meter"] = max(-100, min(100, _s16(person[I_ASP_SCORE])))
    if I_INFLUENCE in person and saved.get("influence") is not None:
        out["influence"] = person[I_INFLUENCE]
    if I_REPUTATION in person and saved.get("reputation") is not None:
        out["reputation"] = max(-100, min(100, _s16(person[I_REPUTATION])))
    if all(I_HOBBY + i in person for i in range(len(sd.HOBBIES))) and "hobbies" in saved:
        out["hobbies"] = {name: round(person[I_HOBBY + i] / 100, 1) for i, name in enumerate(sd.HOBBIES)
                          if 0 < person[I_HOBBY + i] <= 1000}
    if all(I_INTERESTS + i in person for i in range(len(sd.INTERESTS))):
        out["interests"] = [round(min(max(person[I_INTERESTS + i], 0), 1000) / 100, 1) for i in range(len(sd.INTERESTS))]
    role = sd.NPC_ROLES.get(person.get(155)) if person.get(155) else None
    if role:
        out["role"] = role   # a service Sim's job (the maid, the mail carrier...), as the save reader names it
    if motives:
        out["needs"] = {k: max(-100, min(100, _s16(motives[i]))) for k, i in NEEDS if i in motives}
        if MOOD in motives:
            out["mood"] = max(-100, min(100, _s16(motives[MOOD])))
    return out


def clock_text(c):
    """{"hour", "minute", "text"} for the page ("5:02 pm"), or None."""
    h, m = c.get(G_HOUR), c.get(G_MINUTE)
    if h is None or m is None or not (0 <= h < 24 and 0 <= m < 60):
        return None
    return {"hour": h, "minute": m, "text": f"{(h % 12) or 12}:{m:02d} {'am' if h < 12 else 'pm'}",
            "paused": bool(c.get(G_PAUSED)), "speed": c.get(G_SPEED)}


def for_hood(snap, inst_id, hood_of, key_of=None):
    """The page's view of a snapshot: which neighbourhood (by the Sims' character names), and their live fields by
    GUID. `hood_of(key)` gives the stored neighbourhood ({"sims", "families", "lots"}) or None; `key_of(prefix)` the
    neighbourhood key a name's file prefix belongs to, or None if the tracker doesn't know it."""
    key_of = key_of or (lambda code: f"{inst_id}~{code}")
    keys = [k for k in (key_of(s["hood"]) for s in snap["sims"] if s["hood"]) if k]
    key = max(set(keys), key=keys.count) if keys else None
    h = hood_of(key) if key else None
    out = {"hood": key if h else None, "where": snap["where"], "age": round(snap["age"], 1), "ms": snap["ms"],
           "clock": clock_text(snap["clock"]), "sims": {}, "rels": [], "new": [], "household": None, "lot": None,
           "lot_id": None, "area": None, "unseen": [], "changes": {}, "days_since_save": None,
           "selected": None, "funds": None, "weather": snap.get("weather") or {}, "home": home(snap["clock"]),
           "old_ages": bool(snap.get("bridge")) and snap["bridge"] < AGE_BRIDGE, "biz": snap.get("biz")}
    if not h:
        return out
    by_nid = {s.get("instance"): s for s in h["sims"]}
    guid_of_obj = {s["obj"]: by_nid[s["nid"]]["guid"] for s in snap["sims"]
                   if s.get("obj") and s["nid"] in by_nid and s["hood"] and key_of(s["hood"]) == key}
    raw = {}   # guid -> (age bar, life stage) as the game gives them now
    for s in snap["sims"]:
        saved = by_nid.get(s["nid"])
        if not s["hood"] or key_of(s["hood"]) != key:
            continue
        if not saved:
            out["new"].append(s["first"] or "A Sim")   # born or moved in since the last save
            continue
        out["sims"][saved["guid"]] = fields = sim_fields(s["person"], s["motives"], saved)
        if saved.get("dead"):   # (17 Dec sitting, r62) a ghost on the lot: dead in the save, kept their old job's role
            fields["ghost"] = True
            fields.pop("role", None)
        raw[saved["guid"]] = (s["person"].get(I_AGE_DAYS), s["person"].get(I_AGE))
        if s["nid"] in (snap.get("pets") or {}):
            fields["commands"] = snap["pets"][s["nid"]]   # (bridge 21) a pet's learned commands
        d = doing(s.get("act"), s["person"].get(I_AUTONOMOUS), guid_of_obj)
        if d:
            fields["doing"] = d
        if s.get("obj") and s["obj"] == snap["clock"].get(G_SELECTED):
            out["selected"] = saved["guid"]   # the Sim the player has selected (bridge 12)
    for a, b, daily, flags, life, _ in snap["rels"]:
        ga, gb = by_nid.get(a), by_nid.get(b)
        if ga and gb:
            # the flags (friend, crush, engaged...) aren't always given; then the page keeps the save's
            out["rels"].append([ga["guid"], gb["guid"], daily, life, flags & 0xFF if flags is not None else None])
    fam = snap["clock"].get(G_FAMILY)
    f = next((f for f in h["families"] if f["id"] == fam and f.get("household")), None)
    if f:
        out["household"] = {"id": f["id"], "name": f["name"]}
        fam_of = {x["guid"]: x.get("family_id") for x in h["sims"]}
        members = set(f.get("members") or [])
        for g, fields in out["sims"].items():   # on another household's lot: visiting (or living there through a mod)
            # not in the household being played: a visitor, townies too (7.43: one with no family in the save wasn't)
            if (g not in members) if members else fam_of.get(g) not in (None, f["id"]):
                fields["visitor"] = True
    by_guid = {x["guid"]: x for x in h["sims"]}
    mod, div = snap["clock"].get(G_BUDGET_MOD), snap["clock"].get(G_BUDGET_DIV)
    if f and mod is not None and div is not None and 0 <= mod < 10000 and 0 <= div < 100_000:
        # the household's money now, and the change since its last save (bridge 13)
        out["funds"] = {"now": div * 10000 + mod, "saved": f.get("funds") if isinstance(f.get("funds"), int) else None}
    if f:
        # Sim days played since the household's last save: how far its Sims' age bars have dropped, the way Rotation
        # counts a turn (the median, so one odd Sim doesn't skew it; a Sim who grew up meanwhile doesn't count) (7.49)
        # (audit after 7.51: a baby who became a toddler has a new, shorter bar, so the "drop" was too small)
        # Part 6 of the 3D plan (December 2026): from the real countdown (person data 91, Live link 19); before that
        # both numbers were the stage's full length, so this was always 0.
        drops = []
        adult = {"Young Adult": "Adult"}
        for g in set(f.get("members") or []):
            sv, (bar, stage) = by_guid.get(g), raw.get(g, (None, None))
            if not sv or sv.get("age_days_left") is None or bar is None:
                continue
            bar = _s16(bar)
            now = sd.AGES.get(stage)
            if now is None or adult.get(now, now) != adult.get(sv.get("age"), sv.get("age")):
                continue   # grew up since the save (or the stage isn't known): their bar started again
            d = sv["age_days_left"] - bar
            if 0 <= d <= 60:
                drops.append(d)
        if drops:
            drops.sort()
            out["days_since_save"] = drops[len(drops) // 2]
    out["changes"] = changes(out, by_guid, h.get("rels") or [])
    house = snap["clock"].get(G_HOUSE)
    if f and house is not None and f.get("lot") == house:
        # at home: household Sims the Live link hasn't found (at work or school, or not found yet), so the household
        # doesn't look like only the Sims found (7.43)
        members = set(f.get("members") or [])
        out["unseen"] = [x["guid"] for x in h["sims"] if x["guid"] in members and x["guid"] not in out["sims"]
                         and not x.get("gone") and not x.get("dead")]
    # lot numbers are shared by a neighbourhood and its areas (one Lots folder), so the lot says where the game is:
    # the home neighbourhood ("") or an area's kind (University, Downtown...); the page names it from its lot list
    lot = next((l for l in h.get("lots") or [] if l.get("id") == house), None)
    if lot:
        out["lot"] = lot.get("name") or None
        out["lot_id"], out["area"] = house, lot.get("area") or ""
        # (17 Dec sitting) a community lot's value isn't the household's: the page words it apart
        out["community"] = lot.get("type", 0) not in HOME_LOTS
    return out


# the eight commands a pet learns (r64: "Learned Behavior - ..." token GUIDs, as bridge 21 sends them, in decimal)
PET_COMMANDS = {str(g): n for g, n in ((0xD13821E5, "Come here"), (0x51359064, "Play dead"), (0xB1A6F168, "Roll over"),
                                       (0xF12C5FAC, "Shake"), (0x31343E41, "Speak"), (0x71A6F11E, "Stand up"),
                                       (0xB1466F75, "Stay"), (0x71AF087E, "Use the toilet"))}
HOME_LOTS = {0, 2, 3, 8, 9}   # lot types a household lives on (sims2data.LOT_TYPES): house, dorm, Greek house, apartments


def changes(view, by_guid, saved_rels, most=3):
    """What changed for each Sim on the lot since the save: {guid: {"performance": change in job performance,
    "skills": {skill: whole points gained (or lost)}, "rels": [[other guid, change in daily relationship], ...]}},
    only Sims with something to show. Job performance and relationships move by at least 5 points to count, the
    biggest `most` relationships first; a pair the save doesn't have counts from 0 (they met since) (7.49). Since
    Live link 16 only job performance is read live (skills and relationships come from older Live links)."""
    out = {}
    for g, fields in view["sims"].items():
        sv = by_guid.get(g) or {}
        p_now, p_then = fields.get("performance"), sv.get("performance")
        if isinstance(p_now, (int, float)) and isinstance(p_then, (int, float)) and abs(int(p_now) - int(p_then)) >= 5:
            out.setdefault(g, {})["performance"] = int(p_now) - int(p_then)
        now, then = fields.get("skills") or {}, sv.get("skills") or {}
        sk = {k: int(v) - int(then[k]) for k, v in now.items()
              if isinstance(then.get(k), (int, float)) and int(v) != int(then[k])}   # (only skills the save has)
        if sk:
            out.setdefault(g, {})["skills"] = sk
    before = {(r[0], r[1]): r[2] for r in saved_rels if len(r) >= 4 and isinstance(r[2], (int, float))}
    moved = {}
    for a, b, daily, *_ in view["rels"]:
        if daily is None or a not in view["sims"]:
            continue
        d = int(daily) - int(before.get((a, b), 0))
        if abs(d) >= 5:
            moved.setdefault(a, []).append([b, d])
    for a, rows in moved.items():
        rows.sort(key=lambda r: -abs(r[1]))
        out.setdefault(a, {})["rels"] = rows[:most]
    return out


def home(clock):
    """The lot and game settings from bridge 15's clock: {"bills": [energy, water], "lot_value", "objects_value",
    "free_will", "ageing"}, each only if the game gave it (and it makes sense)."""
    out = {}
    pw, wa = clock.get(G_BILL_POWER), clock.get(G_BILL_WATER)
    if pw is not None and wa is not None and 0 <= pw < 1_000_000 and 0 <= wa < 1_000_000:
        out["bills"] = [pw, wa]
    for key, div, mod in (("lot_value", G_LOT_DIV, G_LOT_MOD), ("objects_value", G_OBJ_DIV, G_OBJ_MOD)):
        d, m = clock.get(div), clock.get(mod)
        if d is not None and m is not None and 0 <= d < 1_000_000 and 0 <= m < 1000:
            out[key] = d * 1000 + m
    if clock.get(G_FREE_WILL) is not None:
        out["free_will"] = clock[G_FREE_WILL]
    if clock.get(G_AGEING) in (0, 1):
        out["ageing"] = bool(clock[G_AGEING])
    return out


def want_pairs(view, h, limit=200):
    """Relationships the bridge should follow besides those between Sims on the lot: each lot Sim's ties in the
    save (both ways), strongest first, as neighbour-id pairs."""
    guids = set(view["sims"])
    if not guids or not h:
        return []
    inst = {s["guid"]: s.get("instance") for s in h["sims"]}
    rows = [r for r in h.get("rels") or [] if (r[0] in guids) != (r[1] in guids)]
    rows.sort(key=lambda r: -(abs(r[2]) + abs(r[3])))
    out = []
    for r in rows:
        a, b = inst.get(r[0]), inst.get(r[1])
        if a and b and (a, b) not in out:
            out.append((a, b))
        if len(out) >= limit:
            break
    return out


def want_keep(view, h, limit=40):
    """Neighbour ids of the household being played, which the bridge keeps first on a lot with more than 40 Sims
    (a whole neighbourhood on one lot, such as Perfectwood or Tinywood)."""
    fam = (view.get("household") or {}).get("id")
    if fam is None or not h:
        return []
    members = set(next((f.get("members") or [] for f in h.get("families") or [] if f.get("id") == fam), []))
    return sorted(s["instance"] for s in h["sims"]
                  if s["guid"] in members and s.get("instance") and not s.get("gone"))[:limit]


# (Live link 21) the bridge's business and pet reads, asked for in want.txt (an Open for Business lot's takings, a
# pet's commands, and that reading a pet's table adds nothing to the save); on in 8.11 after the Legacy copy sitting of
# 18 Dec 2026: a pet's learned commands matched the game, and a new business's zeros matched (no sales tried yet)
EXTRA_READS_IN_GAME = True


def write_want(user_dir, pairs, every=5, keep=(), family=None):
    """want.txt for the bridge (only if its folder is there and the content changed). Returns True if written.
    `family`: the household `keep` is for; Live link 18 uses the list only while that household is played."""
    folder = os.path.join(user_dir, FOLDER)
    if not os.path.isdir(folder):
        return False
    text = f"every {int(every)}\npairs " + " ".join(f"{int(a)} {int(b)}" for a, b in pairs[:200]) + "\n"
    if keep:
        text += "keep " + " ".join(str(int(n)) for n in list(keep)[:40]) + "\n"
        if family is not None:
            text += f"family {int(family)}\n"
    if EXTRA_READS_IN_GAME:
        text += "extra 1\n"
    p = os.path.join(folder, "want.txt")
    try:
        with open(p, encoding="ascii") as f:
            if f.read() == text:
                return False
    except (OSError, UnicodeDecodeError):
        pass
    safefile.write_bytes(p, text.encode("ascii"))
    return True
