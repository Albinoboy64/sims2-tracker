"""Challenges: a household's challenge (Custom, Legacy Core or Advanced Legacy), scored from what the tracker stores.

A challenge is a list of items. Each item is one rule *kind* (a counter over the stored saves, or one the player
keeps) with its points. Scoring never changes anything: it reads the Sims, History and households the tracker
already has, and gives each item a list of awards that say where every point came from. The player can switch any
award off, confirm the ones that need checking, and keep the counts the saves can't show.
See docs/superpowers/specs/2026-12-02-challenges-design.md.
"""
import copy
import math
import re

# ---------- the format ----------
PRESET_KEYS = ("custom", "core", "advanced")
HEX8 = re.compile(r"[0-9a-f]{8}")
MAX_ITEMS, MAX_IDS, MAX_MINI = 120, 2000, 20

# Each kind: what the player sees, whether the tracker counts it itself, and its options (name -> type).
KINDS = {
    "generations": {"label": "Generations", "auto": True, "opts": {"first": "int", "last": "int"}},
    "funds_per": {"label": "Money (household funds)", "auto": True, "opts": {"step": "int", "per_pack": "int", "max_step": "int"}},
    "family_friends": {"label": "Family friends", "auto": True, "opts": {"highest": "bool"}},
    "memory": {"label": "A memory", "auto": True, "opts": {"kinds": "strs", "once_per_sim": "bool"}},
    "lifetime_want": {"label": "Lifetime wants come true", "auto": True, "opts": {"match_aspiration": "bool", "max_per_sim": "int"}},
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
    "manual_count": {"label": "You keep count", "auto": False, "opts": {}},
    "manual_check": {"label": "You tick it", "auto": False, "opts": {}},
}


def _num(x, lo, hi, what):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x or not lo <= x <= hi:
        raise ValueError(f"{what} must be a number from {lo:g} to {hi:g}.")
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
    return out


def validate(data):
    """The challenge, checked and cleaned; ValueError with a plain-English message if anything is wrong."""
    if not isinstance(data, dict) or data.get("v") != 1:
        raise ValueError("That isn't a challenge the tracker understands.")
    if data.get("preset") not in PRESET_KEYS:
        raise ValueError("Unknown kind of challenge.")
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
    if not isinstance(mini, list) or len(mini) > MAX_MINI:
        raise ValueError(f"At most {MAX_MINI} mini-challenges.")
    packs = data.get("packs")
    out = {
        "v": 1, "preset": data["preset"], "fam": fam, "founder": founder,
        "started": _num(data.get("started"), 0, 10**11, "The start time"),
        "ended": None if data.get("ended") is None else _num(data["ended"], 0, 10**11, "The end time"),
        "items": items,
        "manual": {_text(k, 8, "A count's item"): _num(v, -10_000, 10_000, "A count") for k, v in manual.items()},
        "checks": {_text(k, 8, "A tick's item"): bool(v) for k, v in checks.items()},
        "off": _ids(data.get("off") or [], "The points you switched off"),
        "confirm": _ids(data.get("confirm") or [], "The points you confirmed"),
        "friends_max": None if fm is None else {"n": _num(fm["n"], 0, 10_000, "Family friends"),
                                                "since": _num(fm["since"], 0, 10**11, "A time")},
        "mini": [{"name": _text((m or {}).get("name"), 80, "A mini-challenge's name"),
                  "points": _num((m or {}).get("points"), 0, 10, "A mini-challenge's points"),
                  "kept": bool((m or {}).get("kept"))} for m in mini],
        "packs": None if packs is None else _num(packs, 0, 50, "Packs"),
    }
    return out


PRESETS = {"core": [], "advanced": []}   # filled in below (the Legacy rules)


def new_challenge(fam_id, preset, founder, now):
    """A new challenge for a household: empty (Custom), or a copy of a preset's items."""
    if preset not in PRESET_KEYS:
        raise ValueError("Unknown kind of challenge.")
    return {"v": 1, "preset": preset, "fam": fam_id, "founder": founder, "started": now, "ended": None,
            "items": copy.deepcopy(PRESETS.get(preset, [])), "manual": {}, "checks": {}, "off": [], "confirm": [],
            "friends_max": None, "mini": [], "packs": None}
