"""Mods the tracker knows by their contents (audit TM1): the one place that recognises a mod from what's inside its
files, never from a file name, so a renamed or merged copy is still known.

Each entry says how to spot the mod (object GUIDs, or resource keys only it has), which of the game's own resources
it changes (to tell when a copy of the game doesn't have them: made for a pack that copy doesn't have), which other
mods do the same job (two of them can't both work), and plain words for the custom content check. Time mods change
what the tracker sees in saves, so `time_mod` marks them: the tracker reads such a copy's saves a little differently
(see db.py's away-from-home rules).

Decoded on 3 Dec 2026 from the mods themselves (Mod The Sims and the creators' own pages), read in memory only:
- Nopke's Community Time (core + config): its token object 0x008ED409, its own group 0x7F67E299;
- CJH's Community Time (stand-alone): its token object 0xEC191A3C;
- LD's TimeSync with CJ's Smarter EP Check and the season-sync and anti-late tokens.
Other mods (Part 3's game fixes) add entries here instead of keeping a list of their own. No mod code is ever run.
"""
BHAV, BCON = 0x42484156, 0x42434F4E

# How to spot each part: "guids" are OBJD GUIDs (offset 0x5C), "keys" are (type, group, instance) only that part has,
# "keys_most" game resources it changes, of which a file must have at least four in five (a mod with none of its own).
# "changes" are the game's own resources it replaces (checked against the Legacy Collection with every pack: the rest
# of each mod's resources in the game's groups are new ones), with a few words when one belongs to a single pack.
KNOWN = [
    {"id": "nopke_ct", "name": "Community Time by Nopke", "kind": "time mod", "time_mod": True, "job": "community time",
     "guids": {0x008ED409}, "keys": {(BHAV, 0x7F67E299, 0x1001)},
     "changes": {(BHAV, 0x7F4EA230, 0x203B): "", (BHAV, 0x7F4EA230, 0x2062): "", (BHAV, 0x7F4EA230, 0x20EC): "",
                 (BHAV, 0x7F4EA230, 0x2178): ""},
     "what": "Time spent on community lots counts: Sims come home at the hour they left the community lot, not the hour they left home.",
     "tracker": "Sims away from home carry its token in the save. The tracker uses it so ageing or a baby while they were out isn't put down to a story mod, and counts that time towards their household's days."},
    {"id": "nopke_ct_config", "name": "Community Time settings by Nopke", "kind": "time mod settings", "part_of": "nopke_ct",
     "keys": {(BCON, 0x7F67E299, 0x1001)},
     "what": "The settings file for Nopke's Community Time.",
     "tracker": "Nothing to do: it's only read by Nopke's Community Time."},
    {"id": "cjh_ct", "name": "Community Time by CJH (stand-alone)", "kind": "time mod", "time_mod": True, "job": "community time",
     "guids": {0xEC191A3C}, "keys": {(BHAV, 0x7F4EA230, 0x2222)},
     "changes": {(BHAV, 0x7F4EA230, 0x203B): "", (BHAV, 0x7F4EA230, 0x2031): "", (BHAV, 0x7F4EA230, 0x205B): "",
                 (BHAV, 0x7F4EA230, 0x2158): "", (BHAV, 0x7F4EA230, 0x21C4): ""},
     "what": "Time spent on community lots counts: Sims come home at the hour they left the community lot, not the hour they left home.",
     "tracker": "Sims away from home carry its token in the save. The tracker uses it so ageing or a baby while they were out isn't put down to a story mod, and counts that time towards their household's days."},
    {"id": "ld_timesync", "name": "TimeSync by LD", "kind": "time mod", "time_mod": True, "timesync": True,
     "guids": {0x8BBCB737, 0x0BAD7310, 0xA0511C3C, 0x6DD03315, 0x500D3795},
     "changes": {**{(BHAV, 0x7F8F4EB6, i): "" for i in (0x2001, 0x2009, 0x200E, 0x201C, 0x2028, 0x2075, 0x2099)},
                 **{(BHAV, 0x7FBE051B, i): "" for i in (0x200A, 0x200B, 0x201A, 0x2049)},
                 (BHAV, 0x7F2DCBC6, 0x1001): "", (BHAV, 0x7F647BAD, 0x1001): "", (BHAV, 0x7FD46CD0, 0x0634): ""},
     "needs": ["cj_ep_check"],
     "what": "Keeps the time, date, season and weather the same on every lot. Sims who miss work while you play another household are paid or docked, can take time off, and can be fired.",
     "tracker": "A job lost or a jump in money while the household wasn't being played may be TimeSync's doing: History says so."},
    {"id": "ld_timesync_season", "name": "TimeSync's season sync token", "kind": "time mod part", "part_of": "ld_timesync",
     "guids": {0x98E62FA5},
     "what": "Keeps seasons in step between lots, for TimeSync.", "tracker": "Nothing to do."},
    {"id": "ld_timesync_antilate", "name": "TimeSync's anti-late token", "kind": "time mod part", "part_of": "ld_timesync",
     "guids": {0xF42AC646},
     "what": "Stops Sims being marked late for work after a lot loads, for TimeSync.", "tracker": "Nothing to do."},
    {"id": "cj_ep_check", "name": "Smarter EP Check by CJ", "kind": "game fix", "keys": {(BHAV, 0x7FD46CD0, 0x0808)},
     "what": "Makes the game's check for which packs are installed work with any set of packs. TimeSync comes with it.",
     "tracker": "Nothing to do."},
    # MogHughson's "Apartments and Shopping, on the same Lot!" (2009-06-15; read 3 Dec 2026 from Mod The Sims, d/352602):
    # 15 changed behaviours of community objects, none of its own, so it's known by most of those together.
    {"id": "mog_apt_shop", "name": "Apartments and Shopping on the Same Lot by MogHughson", "kind": "gameplay mod",
     "keys_most": {(BHAV, g, i) for g, i in ((0x7F35AEAD, 0x1001), (0x7F35AEAD, 0x1002), (0x7F2C536A, 0x1001),
                                             (0x7F2C536A, 0x1002), (0x7FE10572, 0x200F), (0x7FA083E3, 0x2001),
                                             (0x7FA083E3, 0x2022), (0x7FE94D23, 0x1001), (0x7FA77411, 0x100D),
                                             (0x7F157590, 0x1001), (0x7F157590, 0x1002), (0x7FDFFE55, 0x20A4),
                                             (0x7F67FE05, 0x2026), (0x7F67FE05, 0x2035), (0x7F2C2FB1, 0x100D))},
     "what": "Lets shop objects such as cash registers and clothes racks work on apartment lots, with their staff.",
     "tracker": "Nothing to do: the lot stays an apartment lot in the save, and the tracker shows it that way."},
]
BY_ID = {m["id"]: m for m in KNOWN}

# The away-from-home tokens Sims carry while a community-time mod has them out (TM2): GUID -> mod id.
AWAY_TOKENS = {0x008ED409: "nopke_ct", 0xEC191A3C: "cjh_ct"}
# TimeSync's own tokens on a Sim: proof it's in that copy even without a custom content check (TM6).
TIMESYNC_TOKENS = {0x6DD03315, 0x500D3795, 0x98E62FA5, 0xF42AC646}


def find(files, game=None):
    """The known mods in a Downloads folder. `files` is {file: (behaviour keys {(type, group, instance)}, object GUIDs)}
    for every package the scan read; `game` a ready ccscan.GameIndex (or None). Returns one entry per known mod found:
    {id, name, kind, files, time_mod, job, missing (game parts it changes that this copy hasn't got), lacking (parts it
    comes with that aren't there), alone (a settings file without its mod)}."""
    out = []
    for m in KNOWN:
        hit = [f for f, (keys, guids) in files.items()
               if (m.get("guids") and guids & m["guids"]) or (m.get("keys") and keys & m["keys"])
               or (m.get("keys_most") and len(keys & m["keys_most"]) * 5 >= len(m["keys_most"]) * 4)]
        if not hit:
            continue
        e = {"id": m["id"], "name": m["name"], "kind": m["kind"], "files": hit, "time_mod": bool(m.get("time_mod")),
             "timesync": bool(m.get("timesync")), "job": m.get("job", ""), "missing": [], "missing_named": [], "lacking": [],
             "alone": False}
        if game is not None and getattr(game, "behaviour", None) is not None:
            gone = [(g, i, what) for (t, g, i), what in m.get("changes", {}).items() if not game.changes(t, g, i)]
            e["missing"] = ["%08X-%04X" % (g, i) for g, i, _ in gone]
            e["missing_named"] = [what for _, _, what in gone if what]
        out.append(e)
    found = {e["id"] for e in out}
    for e in out:
        m = BY_ID[e["id"]]
        e["lacking"] = [BY_ID[n]["name"] for n in m.get("needs", []) if n not in found]
        e["alone"] = bool(m.get("part_of")) and m["part_of"] not in found
    return out


def findings(known, order):
    """The custom content check's findings for the known mods: (kind, level, files, detail, what, extra) tuples.
    `order` is {file: load position}. Two mods doing the same job make one problem; each mod gets an info line."""
    out = []
    jobs = {}
    for e in known:
        if e["job"]:
            jobs.setdefault(e["job"], []).append(e)
    for job, mods in jobs.items():
        if len(mods) > 1:
            files = sorted({f for e in mods for f in e["files"]}, key=lambda f: order.get(f, 0))
            last = max(mods, key=lambda e: max(order.get(f, 0) for f in e["files"]))
            out.append(("same_job", "problem", files,
                        f"{' and '.join(e['name'] for e in mods)} do the same job ({job}), so they can't both work: you probably get {last['name']}, "
                        "and the two together can leave Sims stuck or travelling at the wrong time.",
                        "Keep one of them and remove the other's files (with the game closed).", {"items": [e["name"] for e in mods]}))
    for e in known:
        m = BY_ID[e["id"]]
        if e["alone"]:
            out.append(("known_part", "note", e["files"], f"{e['name']} is here, but not {BY_ID[m['part_of']]['name']} itself, so it does nothing.",
                        f"Add {BY_ID[m['part_of']]['name']}, or remove this file.", {}))
            continue
        if e["lacking"]:
            out.append(("known_part", "note", e["files"], f"{e['name']} usually comes with {', '.join(e['lacking'])}, which isn't in Downloads.",
                        "It may still work, but it was made to be used with it: add it back from the same download if things go wrong.", {}))
        if m.get("part_of"):
            continue
        detail = f"{e['name']}: {m['what']}"
        if e["missing"]:
            named = e.get("missing_named") or []
            n = len(e["missing"])
            detail += (f" {n} of the game parts it changes {'aren' if n > 1 else 'isn'}'t in this copy"
                       + (f" ({', '.join(named)})" if named else "") + ", so it was made for a pack this copy doesn't have. That part of it does nothing here.")
        out.append(("known_mod", "info", e["files"], detail, m["tracker"], {"items": ["Game part " + x for x in e["missing"][:12]]} if e["missing"] else {}))
    return out


def report_flags(report):
    """From a saved custom content check: {"time_mod": bool, "community": bool, "timesync": bool, "names": [...]}."""
    known = (report or {}).get("known") or []
    return {"time_mod": any(e.get("time_mod") for e in known),
            "community": any(e.get("job") == "community time" for e in known),
            "timesync": any(e.get("timesync") for e in known),
            "names": [e["name"] for e in known if e.get("time_mod")]}
