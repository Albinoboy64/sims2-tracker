"""Challenges: a household's challenge (Custom, Legacy Core or Advanced Legacy), scored from what the tracker stores.

A challenge is a list of items. Each item is one rule *kind* (a counter over the stored saves, or one the player
keeps) with its points. Scoring never changes anything: it reads the Sims, History and households the tracker
already has, and gives each item a list of awards that say where every point came from. The player can switch any
award off, confirm the ones that need checking, and keep the counts the saves can't show.
The original design (a record, not kept up to date) is docs/superpowers/specs/2026-12-02-challenges-design.md, and for what the game shows through the tracker bridge
(Sim Shrink visits, reloads, Re-Nu-You) docs/superpowers/specs/2026-12-02-challenges-bridge-design.md.
"""
import bisect
import collections
import copy
import dataclasses
import math
import re
import threading
import zlib

import graves

# ---------- the format ----------
PRESET_KEYS = ("custom", "core", "advanced")
# (8.37, interface item 16) A household's Sim goals with no challenge running are kept in a "goals" holder: stored
# like a challenge so goals keep one format, but never shown, scored or ended as one. Starting a challenge takes
# its goals in; ending or deleting a challenge gives them back to a holder, so goals stay with their Sims.
GOALS = "goals"
HEX8 = re.compile(r"[0-9a-f]{8}")
MAX_ITEMS, MAX_IDS, MAX_MINI = 120, 2000, 20
OVERFLOW, NO_OVERFLOW, CATEGORY_MAX = "Overflow", {"Ghosts"}, 10

# ---------- a goal for one Sim (until v6.84 these were the separate "custom goals") ----------
AGE_ORDER = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"]
RULES = {
    "career_level": "Reach a career level",
    "funds": "Family Funds of at least",
    "married": "Get married",
    "age": "Reach a life stage",
    "aspiration": "Have an aspiration",
    "manual": "Tick it off yourself",
}


def rule_met(rule, sim):
    kind = rule.get("kind")
    if kind == "career_level":
        return (bool(sim.get("career")) and sim.get("career") == rule.get("career")
                and sim.get("job") != "Retired" and int(sim.get("level") or 0) >= int(rule.get("level") or 0))
    if kind == "funds":
        return sim.get("funds") is not None and int(sim["funds"]) >= int(rule.get("amount") or 0)
    if kind == "married":
        p = sim.get("partner") or ""
        return bool(p) and "(" not in p
    if kind == "age":
        a, target = sim.get("age"), rule.get("age")
        return a in AGE_ORDER and target in AGE_ORDER and AGE_ORDER.index(a) >= AGE_ORDER.index(target)
    if kind == "aspiration":
        return sim.get("aspiration") == rule.get("aspiration")
    if kind == "manual":
        return bool(rule.get("done"))
    return False


def _rule(v, what):
    """A goal's rule, checked: its kind and only the fields that kind uses."""
    if not isinstance(v, dict) or v.get("kind") not in RULES:
        raise ValueError(f"{what} isn't a goal the tracker understands.")
    k, out = v["kind"], {"kind": v["kind"]}
    if k == "career_level":
        out["career"] = _text(v.get("career") or "", 100, "The career")
        lv = v.get("level")
        if isinstance(lv, bool) or not isinstance(lv, int):
            raise ValueError("The career level must be a whole number.")
        out["level"] = _num(lv, 1, 10, "The career level")
    elif k == "funds":
        am = v.get("amount")
        if isinstance(am, bool) or not isinstance(am, (int, float)):
            raise ValueError("The amount must be a number.")
        out["amount"] = int(_num(am, 0, 10**9, "The amount"))
    elif k == "age":
        if v.get("age") not in AGE_ORDER:
            raise ValueError("That isn't a life stage.")
        out["age"] = v["age"]
    elif k == "aspiration":
        out["aspiration"] = _text(v.get("aspiration") or "", 100, "The aspiration")
    elif k == "manual":
        out["done"] = bool(v.get("done"))
    return out


def sim_goal_item(item_id, sim, title, rule):
    """A goal item about one Sim: 0 points, so adding it never changes a challenge's score."""
    return {"id": item_id, "kind": "sim_goal", "label": title, "mode": "goal", "points": 0, "cap": None, "round": None,
            "category": None, "on": True, "opts": {"sim": sim, "rule": rule}}


GAME_EVENTS = ("shrink", "reload", "aspiration")   # what the tracker bridge can see (Kaching can't be: no live money)
# Each kind: what the player sees, whether the tracker counts it itself, and its options (name -> type).
KINDS = {
    "generations": {"label": "Generations", "auto": True, "opts": {"first": "int", "last": "int"}},
    "funds_per": {"label": "Money (household funds)", "auto": True, "opts": {"step": "int", "per_pack": "int", "max_step": "int"}},
    "family_friends": {"label": "Family friends", "auto": True, "opts": {"highest": "bool"}},
    "memory": {"label": "A memory", "auto": True, "opts": {"kinds": "strs", "once_per_sim": "bool"}},
    "lifetime_want": {"label": "Lifetime Wants come true", "auto": True, "opts": {"match_aspiration": "bool", "max_per_sim": "int"}},
    "inbred_birth": {"label": "Babies of close relatives", "auto": True, "opts": {}},
    "npc_partner_types": {"label": "Kinds of NPC the family had children with", "auto": True, "opts": {}},
    "life_state": {"label": "Family Sims with a life state", "auto": True, "opts": {"states": "strs", "alien": "bool"}},
    "twins_final_gen": {"label": "The last generation came as twins", "auto": True, "opts": {}},
    "hobby_max": {"label": "Family Sims who maxed a hobby", "auto": True, "opts": {"hobby": "str"}},
    "family_hobby_born": {"label": "The family hobby is the founder's born-to-love hobby", "auto": True, "opts": {"hobby": "str"}},
    "badges": {"label": "Sims with gold talent badges", "auto": True, "opts": {"gold": "int", "died": "bool"}},
    "career_top": {"label": "Top of a career", "auto": True, "opts": {"distinct": "bool"}},
    "death": {"label": "Deaths in the family", "auto": True, "opts": {"platinum": "bool", "old_age": "bool"}},
    "aspiration_change": {"label": "Aspiration changed (Re-Nu-You?)", "auto": True, "opts": {}},
    "game_event": {"label": "Seen in the game (needs the Live link)", "auto": True, "opts": {"event": "str"}},
    "manual_count": {"label": "You keep count", "auto": False, "opts": {}},
    "manual_check": {"label": "You tick it", "auto": False, "opts": {}},
    "sim_goal": {"label": "A goal for one Sim", "auto": True, "opts": {"sim": "str", "rule": "rule"}},
}


def _num(x, lo, hi, what):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x or not lo <= x <= hi:
        raise ValueError(f"{what} must be a number from {lo:,.15g} to {hi:,.15g}.")
    return x


def _text(x, n, what):
    if not isinstance(x, str) or len(x) > n:
        raise ValueError(f"{what} must be text of at most {n} characters.")
    return x


def _ids(x, what, n=MAX_IDS):
    if not isinstance(x, list) or len(x) > n or not all(isinstance(i, str) and len(i) <= 120 for i in x):
        raise ValueError(f"{what} isn't a list the tracker understands.")
    return list(x)


def _opt(kind, name, v, t):
    what = f"The {name} option of {KINDS[kind]['label']}"
    if t == "int":
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError(f"{what} must be a whole number.")
        return _num(v, -10**9, 10**9, what)
    if t == "bool":
        if not isinstance(v, bool):
            raise ValueError(f"{what} must be yes or no.")
        return v
    if t == "str":
        return _text(v, 100, what)
    if t == "strs":
        if not isinstance(v, list) or len(v) > 50:
            raise ValueError(f"{what} must be a list.")
        return [_text(s, 100, what) for s in v]
    if t == "rule":
        return _rule(v, what)
    raise ValueError(f"{what} isn't known.")


def _item(it):
    if not isinstance(it, dict):
        raise ValueError("An item isn't one the tracker understands.")
    kind = it.get("kind")
    if kind not in KINDS:
        raise ValueError("The tracker doesn't know that kind of item.")
    if not isinstance(it.get("id"), str) or not HEX8.fullmatch(it["id"]):
        raise ValueError("An item has a bad id.")
    if it.get("mode") not in ("points", "goal"):
        raise ValueError("An item must be points or a goal.")
    if it.get("round") not in (None, "down", "up"):
        raise ValueError("Rounding must be down, up or none.")
    opts = it.get("opts") if it.get("opts") is not None else {}
    if not isinstance(opts, dict):
        raise ValueError("An item's options aren't ones the tracker understands.")
    spec = KINDS[kind]["opts"]
    for k in opts:
        if k not in spec:
            raise ValueError(f"{KINDS[kind]['label']} has no option called {k}.")
    out = {"id": it["id"], "kind": kind, "label": _text(it.get("label"), 80, "An item's name"), "mode": it["mode"],
           "points": _num(it.get("points"), -100, 100, "Points"),
           "cap": None if it.get("cap") is None else _num(it["cap"], -1000, 1000, "A cap"),
           "round": it.get("round"),
           "category": None if it.get("category") is None else _text(it["category"], 30, "A category"),
           "on": bool(it.get("on", True)),
           "opts": {k: _opt(kind, k, v, spec[k]) for k, v in opts.items()}}
    if kind == "game_event" and out["opts"].get("event") not in GAME_EVENTS:
        raise ValueError("The tracker doesn't know that kind of thing seen in the game.")
    if kind == "sim_goal" and (not HEX8.fullmatch(out["opts"].get("sim") or "") or "rule" not in out["opts"]):
        raise ValueError("A Sim's goal needs its Sim and what counts as done.")
    return out


def validate(data):
    """The challenge, checked and cleaned; ValueError with a plain-English message if anything is wrong."""
    if not isinstance(data, dict) or data.get("v") != 1:
        raise ValueError("That isn't a challenge the tracker understands.")
    if data.get("preset") not in PRESET_KEYS + (GOALS,):
        raise ValueError("Unknown kind of challenge.")
    if data["preset"] == GOALS and (data.get("founder") is not None or data.get("mini") or data.get("ended") is not None
                                    or any(not isinstance(i, dict) or i.get("kind") != "sim_goal" for i in data.get("items") or [])):
        raise ValueError("A household's goals hold only goals.")
    fam = data.get("fam")
    if isinstance(fam, bool) or not isinstance(fam, int) or not 0 <= fam < 1_000_000:
        raise ValueError("The challenge needs its household.")
    founder = data.get("founder")
    if founder is not None and (not isinstance(founder, str) or not HEX8.fullmatch(founder)):
        raise ValueError("The founder isn't a Sim the tracker knows.")
    items = data.get("items")
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise ValueError(f"A challenge can have at most {MAX_ITEMS} items.")
    items = [_item(it) for it in items]
    if len({it["id"] for it in items}) != len(items):
        raise ValueError("Two items have the same id.")
    manual = data.get("manual") or {}
    checks = data.get("checks") or {}
    if not isinstance(manual, dict) or not isinstance(checks, dict) or len(manual) > MAX_ITEMS or len(checks) > MAX_ITEMS:
        raise ValueError("The counts you keep aren't ones the tracker understands.")
    fm = data.get("friends_max")
    if fm is not None and (not isinstance(fm, dict) or set(fm) != {"n", "since"}):
        raise ValueError("The family friends record isn't one the tracker understands.")
    mini = data.get("mini") or []
    if not isinstance(mini, list) or len(mini) > MAX_MINI or not all(isinstance(m, dict) for m in mini):
        raise ValueError(f"At most {MAX_MINI} mini-challenges.")
    packs = data.get("packs")
    frozen = data.get("frozen")
    if frozen is not None:
        if (not isinstance(frozen, dict) or len(frozen) > MAX_ITEMS or not all(isinstance(v, list) for v in frozen.values())
                or sum(len(v) for v in frozen.values()) > MAX_FROZEN):
            raise ValueError("The finished score isn't one the tracker understands.")
        frozen = {_text(k, 8, "A finished item"): [_frozen_award(a) for a in v] for k, v in frozen.items()}
    met = data.get("met") or {}
    if not isinstance(met, dict) or len(met) > MAX_ITEMS:
        raise ValueError("The goals that came true aren't ones the tracker understands.")
    out = {
        "v": 1, "preset": data["preset"], "fam": fam, "founder": founder,
        "started": _num(data.get("started"), 0, 10**11, "The start time"),
        "ended": None if data.get("ended") is None else _num(data["ended"], 0, 10**11, "The end time"),
        "items": items,
        "manual": {_text(k, 8, "A count's item"): max(0, _num(v, -10_000, 10_000, "A count")) for k, v in manual.items()},  # (8.35) never below 0
        "checks": {_text(k, 8, "A tick's item"): bool(v) for k, v in checks.items()},
        "off": _ids(data.get("off") or [], "The points you switched off"),
        "confirm": _ids(data.get("confirm") or [], "The points you confirmed"),
        "friends_max": None if fm is None else {"n": _num(fm["n"], 0, 10_000, "Family friends"),
                                                "since": _num(fm["since"], 0, 10**11, "A time")},
        "mini": _mini_ids([{"name": _text((m or {}).get("name"), 80, "A mini-challenge's name"),
                            "points": _num((m or {}).get("points"), 0, 10, "A mini-challenge's points"),
                            "kept": bool((m or {}).get("kept")), "id": (m or {}).get("id")} for m in mini]),
        "packs": None if packs is None else _num(packs, 0, 50, "Packs"),
        # when each Sim's goal first came true (kept, so a goal stays done if a Sim later retires or moves)
        "met": {_text(k, 8, "A goal's item"): _num(v, 0, 10**11, "A time") for k, v in met.items() if k in {i["id"] for i in items}},
        "frozen": frozen,
    }
    return out


MAX_FROZEN = 50_000


def _frozen_award(a):
    if not isinstance(a, dict) or not isinstance(a.get("check"), (bool, str)) or (a.get("sim") is not None and not isinstance(a.get("sim"), str)):
        raise ValueError("The finished score isn't one the tracker understands.")
    return {"id": _text(a.get("id"), 300, "An award"), "sim": a["sim"] if a.get("sim") is None else _text(a["sim"], 40, "An award's Sim"),
            "text": str(a.get("text") or "")[:400],
            "when": None if a.get("when") is None else _num(a["when"], 0, 10**11, "An award's time"),
            "units": _num(a.get("units"), -10**6, 10**6, "An award's count"),
            "check": a["check"] if isinstance(a["check"], bool) else _text(a["check"], 20, "An award's check")}


PRESET_NAMES = {"custom": "Custom challenge", "core": "Legacy Challenge (Core)", "advanced": "Advanced Legacy Challenge"}
RULES_URL = {"core": "https://simslegacychallenge.com/legacy-challenge-rules/sims-2-legacy-challenge-rules-core/",
             "advanced": "https://simslegacychallenge.com/legacy-challenge-rules/sims-2-legacy-challenge-rules-advanced/"}
ADVANCED_EXTRA = ("Mini-challenges",)    # an Advanced category from the challenge's own list, not from items


def _preset(rows, cat=None):
    """Items from (kind, label, points, extra...) rows; ids numbered in order so they stay the same."""
    out = []
    for row in rows:
        kind, label, points = row[:3]
        extra = row[3] if len(row) > 3 else {}
        it = {"id": "", "kind": kind, "label": label, "mode": "points", "points": points, "cap": None, "round": None,
              "category": cat, "on": True, "opts": {}}
        it.update(extra)
        out.append(it)
    return out


def _numbered(items):
    for n, it in enumerate(items):
        it["id"] = "%08x" % (n + 1)
    return items


GOAL = {"mode": "goal"}
# Legacy Challenge (Core), as the official page has it (paraphrased in the design's appendix).
_CORE = _numbered(_preset([
    ("generations", "Generations (max 10)", 1, {"cap": 10, "opts": {"first": 1, "last": 10}}),
    ("funds_per", "Money: a point per §100,000, rounded up", 1, {"opts": {"step": 100_000}}),
    ("death", "Platinum graves on the lot", 1, {"opts": {"platinum": True}}),
    ("family_friends", "Family friends (a third each)", 1 / 3, {"round": "down"}),
    ("lifetime_want", "Impossible wants come true", 1),
    ("game_event", "Sim Shrink visits", -1, {"opts": {"event": "shrink"}}),
    ("inbred_birth", "Babies of close relatives", -2),
    ("manual_check", "Bonus: all 10 career rewards on the lot", 2, GOAL),
    ("npc_partner_types", "Bonus: NPC types the family had children with", 1),
    ("manual_count", "Bonus: ghost colours on the lot", 1),
    ("manual_count", "Bonus: visitor deaths on the lot", -2),
    ("life_state", "Bonus: aliens born on the lot", 1, {"opts": {"states": ["Alien"], "alien": True}}),
    ("twins_final_gen", "Bonus: the last generation came as twins", 2),
    ("manual_check", "Bonus: social bunnies romancing on the lot", 2, GOAL),
    ("manual_check", "Bonus: the lot's ghosts can reach your Sims", 2, GOAL),
    ("manual_check", "Bonus: every ghost type", 2, GOAL),
    ("manual_check", "Bonus: eXtreme start (6x5 lot)", 1, GOAL),
]))

# Advanced Legacy Challenge: 13 categories of items, plus Mini-challenges and Overflow.
_ADV = _numbered(
    _preset([
        ("generations", "The founder", 0.5, {"opts": {"first": 1, "last": 1}}),
        ("generations", "Each generation born (2nd to 9th)", 0.5, {"opts": {"first": 2, "last": 9}}),
        ("generations", "The 10th generation", 1, {"opts": {"first": 10, "last": 10}}),
        ("manual_check", "Painted portrait of the founder or an heir", 0.5, GOAL),
    ], "Legacy")
    + _preset([
        ("funds_per", "Money: §100,000 + §50,000 per expansion (max §300,000) a point", 1,
         {"opts": {"step": 100_000, "per_pack": 50_000, "max_step": 300_000}}),
        ("manual_count", "Points from community lots owned", 1),
    ], "Money")
    + _preset([("family_friends", "Family friends, most at once (a quarter each)", 0.25, {"opts": {"highest": True}})],
              "Family Friends")
    + _preset([("lifetime_want", "Impossible wants matching the Sim's aspiration", 1,
                {"opts": {"match_aspiration": True, "max_per_sim": 2}})], "Impossible Wants")
    + _preset([("death", "Platinum graves (died of old age while platinum)", 0.5,
                {"opts": {"platinum": True, "old_age": True}})], "Platinum Graves")
    + _preset([("manual_count", "Ghost colours on the lot", 0.5)], "Ghosts")
    + _preset([
        ("manual_count", "Generations whose family business reached level 10", 1),
        ("badges", "Died platinum with all 7 gold badges", 1, {"opts": {"gold": 7, "died": True}}),
    ], "Business")
    + _preset([
        ("manual_check", "Started with a pet from Create-a-Pet", 0.5, GOAL),
        ("manual_count", "Generations whose mate was an adopted stray", 0.5),
        ("manual_count", "Generations with another mate", 0.25),
        ("manual_count", "Heirs who learned every pet skill and topped a pet career", 0.25),
    ], "Family Breed")
    + _preset([
        ("manual_count", "Generations after the first with the legacy tree", 1),
        ("manual_check", "Every fish mounted and a wishing well", 1, GOAL),
        ("manual_check", "Every juice", 1, GOAL),
    ], "Seasons")
    + _preset([
        ("manual_count", "Sets of 9 vacation memories (founder or an heir)", 1, {"cap": 5}),
        ("manual_check", "Vacation home visited by every generation", 2, GOAL),
        ("manual_check", "The founder visited the vacation home first", 1, GOAL),
        ("manual_check", "Every souvenir displayed", 2, GOAL),
    ], "Bon Voyage")
    + _preset([
        ("hobby_max", "Family Sims who maxed the family hobby (choose it)", 0.5, {"opts": {"hobby": ""}}),
        ("family_hobby_born", "The family hobby is the founder's born-to-love one (choose it)", 1, {"opts": {"hobby": ""}}),
    ], "Free Time")
    + _preset([
        ("manual_count", "Alien pregnancies", 1),
        ("manual_count", "Full sets of platinum graves (one per aspiration)", 1),
        ("manual_check", "All 25 career rewards", 1, GOAL),
        ("manual_count", "Sets of 25 unused elixirs", 1),
        ("manual_check", "Every impossible want, each by a matching Sim", 2, GOAL),
        ("manual_check", "Full bug collection", 1, GOAL),
        ("manual_check", "Full set of hobby plaques", 1, GOAL),
    ], "Collections")
    + _preset([("manual_check", name, 1, GOAL) for name in (
        "Black Sheep", "Social bunnies", "Spotless Record (no penalty ever)", "Finish what you started", "Child Prodigy",
        "Happy Birthday", "No Regrets", "Capitalist Master", "Ivy League", "Hobby Horse (one Sim maxes every hobby)")]
        + [("generations", "Finish Line (the 10th generation)", 1, {"mode": "goal", "opts": {"first": 10, "last": 10}})],
        "Master")
    + _preset([
        ("manual_count", "Kaching or Motherlode", -1),
        ("game_event", "Sim Shrink visits", -1, {"opts": {"event": "shrink"}}),
        ("memory", "Social worker took a child", -1, {"opts": {"kinds": ["Family - Social Worker"]}}),
        ("memory", "Repo man", -1, {"opts": {"kinds": ["Wealth - Repoman"]}}),
        ("memory", "Expelled from college", -1, {"opts": {"kinds": ["College - Got Expelled"]}}),
        ("memory", "Dropped out of college", -1, {"opts": {"kinds": ["College - Sim Dropped Out"]}}),
        ("manual_count", "Visitor deaths on the lot", -1),
        ("manual_count", "Diva or Mr. Big joined the family", -1),
        ("game_event", "Reloads (not for a glitch)", -1, {"opts": {"event": "reload"}}),
        ("aspiration_change", "Re-Nu-You aspiration changes", -1),
        ("manual_count", "Pets taken by the police", -1),
        ("manual_count", "Pets that ran away", -1),
        ("manual_count", "Runaway pets that came back", 0.5),
        ("manual_count", "Bad vacations", -1),
    ], OVERFLOW))

PRESETS = {"core": _CORE, "advanced": _ADV}
# Items v6.76 made "You keep count" that the game now shows: upgraded on read (same id, so the count is kept).
UPGRADES = {"Sim Shrink visits": "shrink", "Reloads (not for a glitch)": "reload"}


def upgrade(c):
    """A challenge with its v6.76 hand-kept Shrink and reload items turned into game_event items, keeping each id,
    so the counts typed by hand still count beside what the game shows. Items the player renamed stay as they are."""
    for it in c["items"]:
        if it["kind"] == "manual_count" and it["label"] in UPGRADES:
            it["kind"], it["opts"] = "game_event", {"event": UPGRADES[it["label"]]}
    return c


def _mini_ids(mini):
    """Each mini-challenge gets an id, so ✕ and "kept" act on that one even after the list changes (v6.78; one
    made before has an id worked out from its place and name, kept from its first save on)."""
    seen = set()
    for n, m in enumerate(mini):
        mid = m["id"] if isinstance(m["id"], str) and re.fullmatch(r"[0-9a-f]{8}", m["id"]) else None
        if mid is None or mid in seen:
            mid = "%08x" % zlib.crc32(f"{n}:{m['name']}".encode())
            while mid in seen:
                mid = "%08x" % ((int(mid, 16) + 1) & 0xFFFFFFFF)
        seen.add(mid)
        m["id"] = mid
    return mini


def new_goals(fam_id, now):
    """An empty goals holder for a household (see GOALS)."""
    return dict(new_challenge(fam_id, "custom", None, now), preset=GOALS)


def is_goals_only(data):
    """A Custom challenge holding nothing but Sim goals and none of the player's own counts: one a first goal started
    before 8.37, now a goals holder."""
    return (data.get("preset") == "custom" and data.get("founder") is None and not data.get("mini")
            and not data.get("manual") and not data.get("checks") and not data.get("off") and not data.get("confirm")
            and all(i.get("kind") == "sim_goal" for i in data.get("items") or []))


def take_goals(into, holder):
    """`into` with `holder`'s goals added (their times met kept). ValueError if it can't take them."""
    out = copy.deepcopy(into)
    ids = {i["id"] for i in out["items"]}
    for it in holder.get("items") or []:
        if it.get("kind") != "sim_goal":
            continue
        it = copy.deepcopy(it)
        while it["id"] in ids:
            it["id"] = "%08x" % ((int(it["id"], 16) + 1) & 0xFFFFFFFF)
        ids.add(it["id"])
        out["items"].append(it)
    for old, new in zip([i["id"] for i in holder.get("items") or [] if i.get("kind") == "sim_goal"],
                        [i["id"] for i in out["items"][len(into["items"]):]]):
        if old in (holder.get("met") or {}):
            out.setdefault("met", {})[new] = holder["met"][old]
    return validate(out)


def new_challenge(fam_id, preset, founder, now):
    """A new challenge for a household: empty (Custom), or a copy of a preset's items."""
    if preset not in PRESET_KEYS:
        raise ValueError("Unknown kind of challenge.")
    return {"v": 1, "preset": preset, "fam": fam_id, "founder": founder, "started": now, "ended": None,
            "items": copy.deepcopy(PRESETS.get(preset, [])), "manual": {}, "checks": {}, "off": [], "confirm": [],
            "friends_max": None, "mini": [], "packs": None, "met": {}, "frozen": None}


# ---------- scoring ----------
_INDEXES = {}     # id(History list) -> (list, length, by field, by subject, save times)
_INDEXES_LOCK = threading.Lock()   # page requests, the phone view and the Watcher score at once (Part 9)


@dataclasses.dataclass
class Ctx:
    """What scoring reads: the neighbourhood's Sims {guid: sim}, its History rows (past rows included), households,
    the player's notes {guid: {field: value}}, installed packs and the time now."""
    sims: dict
    changes: list
    families: list
    notes: dict
    packs: int
    now: float
    plays: list = dataclasses.field(default_factory=list)   # [(family id, time the game saved its lot)]
    loads: list = dataclasses.field(default_factory=list)   # lot visits [{"t", "family", "end"}] (end None: still there)
    # [(save time, Sims away from home)] when a community-time mod had Sims out in any save, else empty (audit TM5)
    away: list = dataclasses.field(default_factory=list)

    def _index(self):
        """History rows grouped by field and by subject, built once per list (scoring asks per Sim many times: a
        pass over every row each time took about 0.6 s a score with 90,000 rows). Rebuilt if rows are added. The
        server keeps one History list per save and makes a new Ctx per request, so the index is kept by list."""
        with _INDEXES_LOCK:
            idx = _INDEXES.get(id(self.changes))
        if idx is None or idx[0] is not self.changes or idx[1] != len(self.changes):
            by_field, by_subject = collections.defaultdict(list), collections.defaultdict(list)
            for r in self.changes:
                by_field[r["field"]].append(r)
                by_subject[r["subject"]].append(r)
            saves = sorted({r["stamp"] for r in self.changes if r.get("source", "save") == "save"})
            idx = (self.changes, len(self.changes), by_field, by_subject, saves)
            with _INDEXES_LOCK:
                _INDEXES.pop(id(self.changes), None)
                while len(_INDEXES) >= 4:               # a few neighborhoods' worth
                    _INDEXES.pop(next(iter(_INDEXES)))
                _INDEXES[id(self.changes)] = idx
        return idx

    def of_field(self, field):
        return self._index()[2].get(field, [])

    def of_subject(self, subject):
        return self._index()[3].get(subject, [])

    def save_stamps(self):
        return self._index()[4]


# The lifetime-want memories (the save's memory names) and the aspiration each belongs to.
LIFETIME_MEMORIES = {
    "Lifetime - Earn Lots of Money": "Fortune", "Lifetime - Max X Skills": "Knowledge",
    "Lifetime - Have X Simultaneous Lovers": "Romance", "Lifetime - Graduate X Children": "Family",
    "Lifetime - Have WooHoo With X Diff Sims": "Romance", "Lifetime - EP2 - Eat X Grilled Cheese": "Grilled Cheese",
    "Lifetime - EP2 - Have X First Dates": "Romance", "Lifetime - EP3 - Built X Top Ranked Businesses": "Fortune",
    "Lifetime - Have X Simultaneous Best Friends": "Popularity", "Lifetime - Have X Grandchildren": "Family",
    "Lifetime - Marry off X Children": "Family", "Lifetime - EP2 - Have X Dream Dates": "Romance",
    "EP4 - Lifetime - Have X Simultaneous Pet Best Friends": "Popularity",
}
CAREER_TOP = "Career - Top - "
# A career lifetime want names the top job, not the career; the save has no link between them, so this table does.
# A "Become ..." want that isn't here gives an award to check instead.
LTW_CAREER = {
    "Become Hospital COS": "Medical", "Become Mad Scientist": "Science", "Become Mayor": "Politics",
    "Become Tycoon": "Business", "Become a Celebrity Chef": "Culinary", "Become a General": "Military",
    "Become a Hall of Famer": "Athlete", "Become a Superhero": "Law Enforcement", "Become a Supervillian": "Criminal",
    "Become Celebrity Party Guest": "Slacker", "Become The Law": "Law", "Become a Game Designer": "Gamer",
    "Become a Media Magnate": "Journalism", "Become a Rock God": "Music", "Become a Space Pirate": "Adventurer",
    "Become the Education Minister": "Education", "Become a City Planner": "Architecture",
    "Become a World Class Ballet Dancer": "Dance", "Become the Hand of Poseidon": "Oceanography",
    "Become the Head of SCIA": "Intelligence", "Become a Prestidigitator": "Entertainment",
}


def legacy_roles(sims, founder, notes):
    """{guid: (role, generation)} for a legacy family, the same way the tracker's page works
    it out: the founder's descendants generation by generation, plus spouses who married in."""
    out = {}
    if founder not in sims:
        return out
    gens, seen = [[founder]], {founder}
    while len(gens) < 12:
        nxt = []
        for g in gens[-1]:
            for c in (sims[g].get("tree") or {}).get("children", []):
                if c in sims and c not in seen:
                    seen.add(c)
                    nxt.append(c)
        if not nxt:
            break
        gens.append(nxt)
    for i, gen in enumerate(gens):
        for g in gen:
            heir = (notes.get(g) or {}).get("heir") == "Yes"
            out[g] = ("Founder" if i == 0 else "Heir" if heir else "Spare", i + 1)
            for sp in (sims[g].get("tree") or {}).get("spouses", []):
                if sp in sims and sp not in seen and sp not in out:
                    out[sp] = ("Spouse", i + 1)
    return out


def _when(t):
    return None if not t else t


def _family(ctx, fam_id):
    return next((f for f in ctx.families if f.get("id") == fam_id), None)


def _names(ctx, fam):
    """Every name the household has had: a rename is the whole household changing name at one save."""
    names = {fam["name"]}
    rows = ctx.of_field("household")
    while True:
        added = False
        by_key, at = collections.defaultdict(set), collections.defaultdict(list)
        for r in rows:
            if r["new"] in names and r["old"] not in names and r["old"]:
                by_key[(r["stamp"], r["old"])].add(r["subject"])
                at[r["stamp"]].append(r)
        for (t, old), who in by_key.items():
            if old in names:
                continue
            # the members who were already there then (no move-in after this save), less anyone who came from
            # another household at this same save (a spouse moving in as the household is renamed)
            others = {r["subject"] for r in at[t] if r["old"] != old}
            need = {m for m in fam.get("members", [])
                    if not any(r["subject"] == m and r["new"] in names and r["stamp"] > t for r in rows)} - others
            if need and need <= who:
                names.add(old)
                added = True
        if not added:
            return names


def members_over_time(ctx, fam_id, founder=None):
    """{guid: [(start, end or None)]}: when each Sim lived in the household. Start 0 = before the tracker; (0, 0)
    = a founder's descendant who lived elsewhere before the tracker began (their undated things need checking).
    History keeps household *names*, so the Sim's family id now decides where names can't: a Sim whose family id
    is another household's isn't living here now, even in a household of the same name (a spare moving out gets
    a new household named after the family)."""
    fam = _family(ctx, fam_id)
    if not fam:
        return {}
    names = _names(ctx, fam)
    rows = collections.defaultdict(list)
    for r in ctx.of_field("household"):
        if (r["old"] in names) != (r["new"] in names):
            rows[r["subject"]].append(r)
    blood = {g for g, (role, _) in legacy_roles(ctx.sims, founder, ctx.notes).items() if role != "Spouse"}
    out = {}
    for g, s in ctx.sims.items():
        rs = sorted(rows.get(g, []), key=lambda r: r["stamp"])
        fid = s.get("family_id")
        elsewhere = fid is not None and fid != fam_id
        if not rs:
            if fid == fam_id or (fid is None and s.get("household") in names):
                out[g] = [(0, None)]
            elif g in blood:
                out[g] = [(0, 0)]
            continue
        spans, start = [], (0 if rs[0]["old"] in names else None)
        for r in rs:
            if r["new"] in names:
                start = r["stamp"]
            elif start is not None:
                spans.append((start, r["stamp"]))
                start = None
        if start is not None and not elsewhere:     # in another household now: when they left isn't known
            spans.append((start, None))
        if spans:
            out[g] = spans
        elif g in blood:
            out[g] = [(0, 0)]
    return out


def _lived(spans, g, when, saved=False):
    """Was the Sim in the household then? when None = before the tracker. saved: a change a save showed, at that
    save's time: one shown by the save that moved the Sim out happened before they left, so it counts (as one
    shown by the save that moved them in counts there)."""
    for a, b in spans.get(g, ()):
        if when is None:
            if a == 0:
                return True
        elif a <= when and (b is None or when < b or (saved and when == b)):
            return True
    return False


def _stamps(ctx, field):
    """{guid: first stamp} of a History field ("new" = born, "dead" = died)."""
    out = {}
    for r in ctx.of_field(field):
        if r["subject"] not in out:
            out[r["subject"]] = r["stamp"]
    return out


def memories_of(ctx, g, where=False):
    """[(kind, when)] for a Sim: past rows (undated), History memory rows (dated), and any of the Sim's memories
    those don't explain (undated: from before v6.76 recorded memories, or a Sim first stored without them).
    where: [(kind, when, src)], src "past", "save" or "left" (the unexplained ones); where="day" adds the game day of
    a memory from before the tracker, if the save had one (H8). The past of a Sim first
    seen at a later reading (stamped with it, H1) counts as "left", as their memories did before it was told."""
    out, late = [], []
    for r in ctx.of_subject(g):
        if r["field"] == "past":
            (late if r["stamp"] else out).append((r["old"].lstrip("*"), None, "left" if r["stamp"] else "past", r.get("day")))
        elif r["field"] == "memory":
            out.append((r["old"].lstrip("*"), _when(r["stamp"]), "save", None))
    out.sort(key=lambda x: (x[1] is not None, x[1] or 0))
    out += late   # after the dated ones, where the leftovers they used to be went
    extra = collections.Counter(m[0] for m in (ctx.sims.get(g) or {}).get("memories") or [])
    extra.subtract(collections.Counter(x[0] for x in out))
    out += [(k, None, "left", None) for k, n in extra.items() for _ in range(max(n, 0))]
    if where == "day":
        return out                       # [(kind, when, src, game day or None)]
    return [x[:3] for x in out] if where else [x[:2] for x in out]


RELOAD = "reload"   # a History event row (subject "family:<id>", stamp = visit start, detail "<n> min")


def _seen_reloads(ctx, fam_id):
    """[(t, end)]: the household's visits of a minute or more to its own lot that ended without the game saving
    that lot (a save up to two minutes after leaving counts: the file is written as the lot closes). A visit still
    going isn't one; a game that closed unexpectedly looks like one (the player unticks it). Visits to other lots
    (community, downtown, vacation) aren't: their saves don't show in the home lot's file."""
    home = (_family(ctx, fam_id) or {}).get("lot")
    saves = [t for f, t in ctx.plays if f == fam_id]
    return [(v["t"], v["end"]) for v in ctx.loads
            if v["family"] == fam_id and home is not None and v.get("lot") == home
            and v["end"] is not None and v["end"] - v["t"] >= 60
            and not any(v["t"] < t <= v["end"] + 120 for t in saves)
            and not _was_away(ctx, fam_id, v["t"])]


def _was_away(ctx, fam_id, t):
    """True if the last save before `t` had the household's Sims out with a community-time mod (audit TM5): its own
    lot loaded then is the mod keeping it while they're out, not a reload. Only in a game with such a mod."""
    if not ctx.away:
        return False
    k = bisect.bisect_right([s for s, _ in ctx.away], t) - 1
    members = set((_family(ctx, fam_id) or {}).get("members") or ())
    return k >= 0 and bool(ctx.away[k][1] & members)


def _reload_minutes(detail):
    try:
        return max(int(str(detail).split()[0]), 1)
    except (ValueError, IndexError):
        return 1


def _kept_reloads(ctx, fam_id):
    return {r["stamp"]: r["stamp"] + _reload_minutes(r["new"]) * 60 for r in ctx.of_subject(f"family:{fam_id}")
            if r["field"] == "event" and r["old"] == RELOAD}


def reloads(ctx, fam_id):
    """[(t, end)]: the household's reloads. Ones the tracker has recorded (History rows: see reload_rows) stay, even
    after the bridge trims its session file or the household moves house; ones seen since are added."""
    kept = _kept_reloads(ctx, fam_id)
    for t, end in _seen_reloads(ctx, fam_id):
        kept.setdefault(t, end)
    return sorted(kept.items())


def reload_rows(ctx, read_until):
    """History rows (subject, stamp, kind, detail) for reloads seen but not recorded yet. Only visits that ended
    more than two minutes before the newest save the tracker has read: by then a save of that lot would have shown."""
    out = []
    for fam in sorted({v["family"] for v in ctx.loads}):
        kept = _kept_reloads(ctx, fam)
        out += [(f"family:{fam}", t, RELOAD, f"{math.ceil((end - t) / 60)} min")
                for t, end in _seen_reloads(ctx, fam) if t not in kept and read_until is not None and end + 120 < read_until]
    return out


GROWN = ("Teen", "Young Adult", "Adult", "Elder")


BEFORE = "before"   # a check flag: a memory from before the tracker saw it arrive, of a Sim who moved in later


def _check_note(check, usual):
    return " (from before the tracker: check)" if check == BEFORE else usual if check else ""


def _award(item, key, sim, text, when=None, units=1, check=False):
    return {"id": f"{item['id']}:{key}", "sim": sim, "text": text, "when": when, "units": units, "check": check, "off": False}


def _name(ctx, g):
    s = ctx.sims.get(g) or {}
    return (s.get("first", "") + " " + s.get("last", "")).strip() or g


def _parents(ctx, g):
    return [p for p in ((ctx.sims.get(g) or {}).get("tree") or {}).get("parents", []) if p]


def friends_now(ctx, fam_id):
    """The household's family friends now (the most any living member has: the game keeps it per Sim)."""
    fam = _family(ctx, fam_id) or {}
    return max([(ctx.sims[g].get("family_friends") or 0) for g in fam.get("members", [])
                if g in ctx.sims and not ctx.sims[g].get("dead")] or [0])


def wants_friends_max(c):
    return c.get("ended") is None and any(i["kind"] == "family_friends" and i["opts"].get("highest") for i in c["items"])


def last_generation(c):
    """The generation a challenge counts to, by its Generations items (10 in the Legacy rules)."""
    return max((i["opts"].get("last") or 10 for i in c["items"] if i["kind"] == "generations" and i["on"]), default=10)


class _Run:
    """One scoring pass: the challenge, who lived there when, and the family tree."""
    def __init__(self, ctx, c):
        self.ctx, self.c = ctx, c
        self.spans = members_over_time(ctx, c["fam"], c["founder"])
        self.roles = legacy_roles(ctx.sims, c["founder"], ctx.notes) if c["founder"] else {}
        self.born, self.died = _stamps(ctx, "new"), _stamps(ctx, "dead")
        self.fam = _family(ctx, c["fam"]) or {}
        self.days = {}   # (sim, memory, key): game day of a memory from before the tracker (H8)

    def _day(self, award, g, k, key):
        d = self.days.get((g, k, key))
        return {**award, "day": d} if d else award

    def lived(self, g, when=None, ever=False):
        return bool(self.spans.get(g)) if ever else _lived(self.spans, g, when)

    def unsure(self, g):
        """Only known to have lived here before the tracker (a descendant living elsewhere): check their points."""
        return bool(self.spans.get(g)) and all(sp == (0, 0) for sp in self.spans[g])

    def family_memories(self, kinds):
        """[(guid, kind, when, n, key, check)] for memories of these kinds earned while living in the household.
        n counts each kind per Sim (past first, then by date, then leftovers); key stays the same for the same
        memory as more arrive (undated ones counted apart, dated ones by their save), so a point the player
        switched off or confirmed stays that one."""
        out = []
        for g in sorted(self.spans):
            seen, undated, dated = collections.Counter(), collections.Counter(), collections.Counter()
            moved_in = min((a for a, _ in self.spans[g] if a), default=None)
            for k, when, src, day in memories_of(self.ctx, g, where="day"):
                if when is None:
                    key, undated[k] = f"u{undated[k]}", undated[k] + 1
                    if day:
                        self.days[(g, k, key)] = day   # the game day it happened on, for the page (H8)
                else:
                    key, dated[(k, when)] = f"t{when:g}" + (f".{dated[(k, when)]}" if dated[(k, when)] else ""), dated[(k, when)] + 1
                if not kinds(k):
                    continue
                if _lived(self.spans, g, when, saved=src == "save"):
                    out.append((g, k, when, seen[k], key, self.unsure(g)))
                    seen[k] += 1
                elif src == "left" and moved_in is not None:
                    # a memory the tracker never saw arrive, of a Sim who moved in later: it may be from before
                    # they moved in, so it counts from the move-in, to check
                    out.append((g, k, moved_in, seen[k], key, BEFORE))
                    seen[k] += 1
        return out

    # --- the kinds ---
    def generations(self, it):
        o = it["opts"]
        first, last = o.get("first", 1), o.get("last", 10)
        gens = {}
        for g, (role, n) in self.roles.items():
            if role != "Spouse" and first <= n <= last:
                gens.setdefault(n, []).append(g)
        return [_award(it, f"g{n}", gs[0], f"Generation {n}: {_name(self.ctx, gs[0])}",
                       _when(min((self.born.get(g, 0) for g in gs)))) for n, gs in sorted(gens.items())]

    def funds_per(self, it):
        o = it["opts"]
        step = o.get("step", 100_000) + o.get("per_pack", 0) * (self.ctx.packs or 0)
        if o.get("max_step"):
            step = min(step, o["max_step"])
        funds = self.fam.get("funds") or 0
        # Advanced Legacy (the per-pack rule) rounds up "so you always start with at least 1 legacy point for money"
        least = 1 if o.get("per_pack") else 0
        if step <= 0 or (funds <= 0 and not least):
            return []
        n = max(math.ceil(max(funds, 0) / step), least)
        return [_award(it, "funds", None, f"${funds:,} household funds, ${step:,} a point, rounded up "
                       "(money only: lot value isn't in the save)", self.ctx.now, n)]

    def family_friends(self, it):
        now = friends_now(self.ctx, self.c["fam"])
        n, text = now, f"{now} family friend{'' if now == 1 else 's'} now"
        fm = self.c.get("friends_max")
        if it["opts"].get("highest") and fm and fm["n"] > now:
            n, text = fm["n"], f"{fm['n']} family friends at the most"
        return [_award(it, "friends", None, text, self.ctx.now, n)] if n else []

    def memory(self, it):
        kinds = set(it["opts"].get("kinds") or [])
        once = it["opts"].get("once_per_sim")
        return [self._day(_award(it, f"{g}:{k}:{key}", g, f"{_name(self.ctx, g)}: {k}" + _check_note(chk, " (lived elsewhere: check)"),
                                 when, check=bool(chk)), g, k, key)
                for g, k, when, i, key, chk in self.family_memories(lambda k: k in kinds) if not (once and i)]

    def lifetime_want(self, it):
        o = it["opts"]
        out, per = [], collections.Counter()
        for g, k, when, i, key, check in self.family_memories(lambda k: k in LIFETIME_MEMORIES or k.startswith(CAREER_TOP)):
            if i:
                continue      # the same want counts once per Sim
            s = self.ctx.sims.get(g) or {}
            if k.startswith(CAREER_TOP):
                ltw = s.get("ltw") or ""
                career = LTW_CAREER.get(ltw)
                if career is None and ltw.startswith("Become"):
                    check = True          # a career want the tracker can't match: check it
                elif career != k[len(CAREER_TOP):]:
                    continue
            elif o.get("match_aspiration") and LIFETIME_MEMORIES[k] not in (s.get("aspiration"), s.get("asp2")):
                continue
            if o.get("max_per_sim") and per[g] >= o["max_per_sim"]:
                continue
            per[g] += 1
            out.append(self._day(_award(it, f"{g}:{k}", g, f"{_name(self.ctx, g)}: {k}"
                                        + _check_note(check, " (check it was the lifetime want)"), when, check=bool(check)), g, k, key))
        return out

    def _related(self, a, b):
        def up(g):
            ps = set(_parents(self.ctx, g))
            return ps | {gp for p in ps for gp in _parents(self.ctx, p)}
        ua, ub = up(a), up(b)
        return a in ub or b in ua or bool(ua & ub)

    def inbred_birth(self, it):
        out = []
        for g in sorted(self.ctx.sims):
            ps = _parents(self.ctx, g)
            when = _when(self.born.get(g, 0))
            if len(ps) == 2 and self.lived(g, ever=True) and self._related(*ps):
                out.append(_award(it, g, g, f"{_name(self.ctx, g)}: parents are close relatives", when, check=self.unsure(g)))
        return out

    def npc_partner_types(self, it):
        firsts = {}
        for g in sorted(self.ctx.sims):
            if not self.lived(g, ever=True):
                continue
            for child in (self.ctx.sims[g].get("tree") or {}).get("children", []):
                for p in _parents(self.ctx, child):
                    grp = (self.ctx.sims.get(p) or {}).get("group")
                    if p != g and grp:
                        when = _when(self.born.get(child, 0))
                        sure = not self.unsure(g)
                        old = firsts.get(grp)
                        if old is None or (sure, -(when or 0)) > (old[3], -(old[2] or 0)):
                            firsts[grp] = (p, child, when, sure)
        return [_award(it, grp, p, f"{grp}: {_name(self.ctx, p)}, parent of {_name(self.ctx, child)}", when, check=not sure)
                for grp, (p, child, when, sure) in sorted(firsts.items())]

    def life_state(self, it):
        o = it["opts"]
        states = set(o.get("states") or [])
        out = []
        for g in sorted(self.ctx.sims):
            if not self.lived(g, ever=True):
                continue
            s = self.ctx.sims[g]
            have = [x for x in (s.get("life") or "").split(" and ") if x and (not states or x in states)]
            if have:
                out.append(_award(it, g, g, f"{_name(self.ctx, g)}: {' and '.join(have)}" + (" (lived elsewhere: check)" if self.unsure(g) else ""),
                                  check=self.unsure(g)))
            elif o.get("alien") and "Alien" in ((s.get("genes") or {}).get("skin") or []):
                out.append(_award(it, g, g, f"{_name(self.ctx, g)}: alien (from skin genes, check)", check=True))
        return out

    def twins_final_gen(self, it):
        kids = [(n, g) for g, (role, n) in self.roles.items() if role != "Spouse"]
        if len(kids) < 2:
            return []
        # (111) only once there is a last one: the generation the challenge counts to (10), or the youngest when it's
        # finished. Until then the youngest so far earned it, and lost it at the next birth.
        last = min(max(n for n, _ in kids), last_generation(self.c))
        if last < last_generation(self.c) and self.c["ended"] is None:
            return []
        gen = sorted(g for n, g in kids if n == last)
        for i, a in enumerate(gen):
            for b in gen[i + 1:]:
                if sorted(_parents(self.ctx, a)) != sorted(_parents(self.ctx, b)) or not _parents(self.ctx, a):
                    continue
                ta, tb = self.born.get(a), self.born.get(b)
                if ta and ta == tb:
                    return [_award(it, "twins", a, f"{_name(self.ctx, a)} and {_name(self.ctx, b)}: twins", ta)]
                if not ta and not tb and self.ctx.sims[a].get("age") == self.ctx.sims[b].get("age"):
                    return [_award(it, "twins", a, f"{_name(self.ctx, a)} and {_name(self.ctx, b)}: possible twins, check",
                                   check=True)]
        return []

    def hobby_max(self, it):
        hobby = it["opts"].get("hobby")
        if not hobby:
            return []        # no family hobby chosen yet
        blood = lambda g: not self.roles or self.roles.get(g, ("",))[0] not in ("", "Spouse")   # blood Sims, with a founder
        return [_award(it, g, g, f"{_name(self.ctx, g)}: {h} enthusiasm 10", check=self.unsure(g))
                for g in sorted(self.ctx.sims) if self.lived(g, ever=True) and blood(g)
                for h, v in sorted(((self.ctx.sims[g].get("hobbies") or {}).items())) if v >= 10 and h == hobby]

    def family_hobby_born(self, it):
        f = self.ctx.sims.get(self.c["founder"] or "")
        hobby = it["opts"].get("hobby")
        if f and hobby and f.get("hobby") == hobby:
            return [_award(it, "hobby", f["guid"], f"{_name(self.ctx, f['guid'])} was born to love {hobby}")]
        return []

    def badges(self, it):
        o = it["opts"]
        need = max(o.get("gold", 1), 1)
        out = []
        for g in sorted(self.ctx.sims):
            s = self.ctx.sims[g]
            gold = sum(1 for v in (s.get("badges") or {}).values() if v == "Gold")
            if gold >= need and self.lived(g, ever=True) and (not o.get("died") or s.get("dead")):
                out.append(_award(it, g, g, f"{_name(self.ctx, g)}: {gold} gold badges",
                                  _when(self.died.get(g, 0)) if o.get("died") else None, check=self.unsure(g)))
        return out

    def sim_goal(self, it):
        """A goal for one Sim: done once its rule has been met (the time is kept in "met" at each save)."""
        g, rule = it["opts"].get("sim"), it["opts"].get("rule") or {"kind": "manual"}
        when = self.c.get("met", {}).get(it["id"])
        s = self.ctx.sims.get(g)
        if when is None and not (s and rule_met(rule, s)):
            return []
        return [_award(it, g, g, f"{_name(self.ctx, g)}: {it['label']}", when)]

    def career_top(self, it):
        seen, out = set(), []
        for g, k, when, i, key, chk in self.family_memories(lambda k: k.startswith(CAREER_TOP)):
            career = k[len(CAREER_TOP):]
            if i or (it["opts"].get("distinct") and career in seen):
                continue
            seen.add(career)
            out.append(self._day(_award(it, f"{g}:{career}", g, f"{_name(self.ctx, g)}: top of {career}" + _check_note(chk, ""),
                                        when, check=bool(chk)), g, k, key))
        return out

    def death(self, it):
        o = it["opts"]
        out = []
        for g in sorted(self.ctx.sims):
            s = self.ctx.sims[g]
            when = _when(self.died.get(g, 0))
            if not s.get("dead") or not _lived(self.spans, g, when, saved=True):   # the save may move them out too (FE3)
                continue
            code = s.get("death_code")   # (17 Dec sitting, r62) from their urn, when it's on a lot
            if o.get("old_age") and code is not None and code != graves.OLD_AGE:
                continue
            what = " and ".join(x for x, on in (("platinum", o.get("platinum")),
                                                 ("old age", o.get("old_age") and code is None)) if on)
            out.append(_award(it, g, g, f"{_name(self.ctx, g)} died" + (f" {s['death']}" if s.get("death") else "")
                              + (f" (check: {what}?)" if what else ""),
                              when, check=bool(what)))
        return out

    def _in_time(self, t):
        return self.c["ended"] is None or t <= self.c["ended"]

    def _live_asp(self):
        """Aspiration changes the bridge saw in the game (Re-Nu-You), of Sims living here then. A change made during a
        lot visit the game didn't save (a reload) was undone with it, so it doesn't count."""
        fams = {v["family"] for v in self.ctx.loads} | {int(r["subject"].split(":", 1)[1]) for r in self.ctx.of_field("event")
                                                          if r["old"] == RELOAD and r["subject"].startswith("family:")}
        undone = [w for f in fams for w in reloads(self.ctx, f)]
        return [r for r in self.ctx.of_field("event")
                if r["old"] == "aspiration" and self._in_time(r["stamp"])
                and _lived(self.spans, r["subject"], _when(r["stamp"]))   # "aspiration_free": University's, not counted
                and not any(t <= r["stamp"] <= end for t, end in undone)]

    def _asp_award(self, it, r, check):
        detail = r["new"] if r["field"] == "event" else f"{r['old']} to {r['new']}"
        return _award(it, f"{r['subject']}:{r['stamp']}", r["subject"],
                      f"{_name(self.ctx, r['subject'])}: {detail} (Re-Nu-You?{' check' if check else ''})",
                      _when(r["stamp"]), check=check)

    def aspiration_change(self, it):
        """Seen in the game: counted. Only seen between two saves: counted after a check. A save's change the game
        was seen making (a live event of that Sim since the save before) is the same one, counted once."""
        live = self._live_asp()
        saves = self.ctx.save_stamps()
        # University's free sophomore change, marked by the save that showed it (db.ingest): not counted
        free = {(r["subject"], r["stamp"]) for r in self.ctx.of_field("sophomore")}
        out = [self._asp_award(it, r, False) for r in live]
        for r in self.ctx.of_field("aspiration"):
            if (r.get("source", "save") != "save" or not r["old"] or r["old"] == "Grow Up"
                    or not self._in_time(r["stamp"]) or not _lived(self.spans, r["subject"], _when(r["stamp"]), saved=True)):
                continue
            sim = self.ctx.sims.get(r["subject"]) or {}
            if sim.get("age") not in GROWN or (r["subject"], r["stamp"]) in free:
                continue
            n = bisect.bisect_left(saves, r["stamp"])
            before = saves[n - 1] if n else None
            if any(x["subject"] == r["subject"] and (before is None or x["stamp"] > before) and x["stamp"] <= r["stamp"]
                   for x in live):
                continue
            out.append(self._asp_award(it, r, True))
        out.sort(key=lambda a: a["when"] or 0)
        return out

    def game_event(self, it):
        """What the tracker bridge saw: Sim Shrink visits to the household, its reloads, Re-Nu-You. A count kept by
        hand on the same item (from before the bridge) adds to them."""
        ev = it["opts"].get("event")
        out = []
        if ev == "shrink":
            subj = f"family:{self.c['fam']}"
            out = [_award(it, f"t{r['stamp']!r}", None, "Sim Shrink visit" + (f" at {r['new']}" if r["new"] else ""),
                          _when(r["stamp"]))
                   for r in self.ctx.of_subject(subj)
                   if r["field"] == "event" and r["old"] == "shrink" and self._in_time(r["stamp"])]
        elif ev == "reload":
            out = [_award(it, f"t{t!r}", None, "Lot left without saving (untick if you quit for a glitch)", _when(t))
                   for t, _ in reloads(self.ctx, self.c["fam"]) if self._in_time(t)]
        elif ev == "aspiration":
            out = [self._asp_award(it, r, False) for r in self._live_asp()]
        n = self.c["manual"].get(it["id"], 0)
        if n:
            out.append(_award(it, "count", None, f"You counted {n:g}", None, n))
        return out

    def manual_count(self, it):
        n = self.c["manual"].get(it["id"], 0)
        return [_award(it, "count", None, "You keep this count", None, n)] if n else []

    def manual_check(self, it):
        return [_award(it, "tick", None, "You ticked it")] if self.c["checks"].get(it["id"]) else []


def _whole(x, how):
    x = round(x, 9)     # 3 x 1/3 is 1, not 0.999...
    return math.floor(x) if how == "down" else math.ceil(x) if how == "up" else x


HAND = (":count", ":tick")   # awards from what the player keeps by hand: never frozen


def freeze(ctx, c):
    """{item id: [award]}: what a finished challenge keeps. Awards dated after it ended are left out (ones about how
    things stand now, such as money and family friends, are dated now and kept); the counts and
    ticks the player keeps by hand aren't kept here (they stay editable)."""
    sc = score(ctx, dict(c, frozen=None))
    return {i["id"]: [{k: a[k] for k in ("id", "sim", "text", "when", "units", "check")} for a in i["awards"]
                      if not a["id"].endswith(HAND) and (a["when"] in (None, ctx.now) or a["when"] <= c["ended"])]
            for i in sc["items"] if i["auto"]}


def score(ctx, c):
    """The challenge's score, every item with its awards (see the module docstring). A finished challenge scores
    from the awards kept when it ended (freeze), so later play doesn't change it; switching points off or
    confirming them still works."""
    run = _Run(ctx, c)
    off, confirm = set(c["off"]), set(c["confirm"])
    frozen = c.get("frozen")
    items = []
    for it in c["items"]:
        awards = getattr(run, it["kind"])(it)
        if frozen is not None and KINDS[it["kind"]]["auto"]:
            awards = [dict(a, off=False) for a in frozen.get(it["id"], [])] + [a for a in awards if a["id"].endswith(HAND)]
        for a in awards:
            a["off"] = a["id"] in off
        counted = sum(a["units"] for a in awards if not a["off"] and (not a["check"] or a["id"] in confirm))
        done = None
        if not it["on"]:
            sc = 0
        elif it["mode"] == "goal":
            done = counted > 0
            sc = it["points"] if done else 0
        else:
            sc = _whole(counted * it["points"], it["round"])
            if it["cap"] is not None:
                sc = min(sc, it["cap"]) if sc >= 0 else max(sc, -abs(it["cap"]))
        items.append({"id": it["id"], "label": it["label"], "kind": it["kind"], "auto": KINDS[it["kind"]]["auto"],
                      "score": sc, "done": done, "awards": awards, "category": it["category"]})
    mini = sum(m["points"] for m in c["mini"] if m["kept"])
    if c["preset"] != "advanced":
        return {"total": sum(i["score"] for i in items) + mini, "max": None, "percent": None, "items": items,
                "categories": None, "overflow": None}
    cats, order, overflow = {}, [], 0
    if c["mini"]:
        cats["Mini-challenges"], _ = {"name": "Mini-challenges", "score": mini, "overflow": 0, "on": True}, order.append("Mini-challenges")
    for it, i in zip(c["items"], items):
        if it["mode"] == "goal" and not it["points"]:
            continue   # a 0-point goal (a Sim's goal) doesn't open a category, so it never changes the score
        name = it["category"] or "Other"
        if i["score"] < 0 or name == OVERFLOW:
            overflow += i["score"]          # Overflow takes every penalty
        if name == OVERFLOW:
            continue
        if name not in cats:
            cats[name], _ = {"name": name, "score": 0, "overflow": 0, "on": False}, order.append(name)
        cats[name]["on"] |= it["on"]
        cats[name]["score"] += max(i["score"], 0)
    for x in cats.values():
        if x["score"] > CATEGORY_MAX:
            x["overflow"] = 0 if x["name"] in NO_OVERFLOW else x["score"] - CATEGORY_MAX
            x["score"] = CATEGORY_MAX
            overflow += x["overflow"]
    overflow = min(overflow, CATEGORY_MAX)
    categories = [{k: cats[n][k] for k in ("name", "score", "overflow")} for n in order]
    total = sum(x["score"] for x in categories) + overflow
    top = CATEGORY_MAX * (sum(1 for n in order if cats[n]["on"]) + 1)
    return {"total": total, "max": top, "percent": 100 * total / top, "items": items, "categories": categories,
            "overflow": overflow}
